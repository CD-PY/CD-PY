(function () {
    "use strict";

    const BUY_INTENT_KEYWORDS = [
        "mua vé",
        "mua ve",
        "đặt vé",
        "dat ve",
        "đăng ký",
        "dang ky",
        "giữ chỗ",
        "giu cho",
        "buy ticket",
        "book ticket",
        "register",
    ];

    const CANCEL_KEYWORDS = ["hủy", "huy", "thoát", "thoat", "cancel", "stop", "dừng"];

    const EMAIL_EXTRACT_RE = /[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,24}/;
    const PHONE_EXTRACT_RE = /(?:\+84|0)[0-9.\-\s]{8,13}/;

    async function jsonRpc(route, params) {
        const resp = await fetch(route, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                jsonrpc: "2.0",
                method: "call",
                params: params || {},
                id: Date.now(),
            }),
        });
        if (!resp.ok) {
            throw new Error("HTTP " + resp.status);
        }
        const payload = await resp.json();
        if (payload.error) {
            const msg =
                (payload.error.data && payload.error.data.message) ||
                payload.error.message ||
                "Không thể kết nối máy chủ.";
            throw new Error(msg);
        }
        return payload.result;
    }

    function sanitizeName(value) {
        return String(value || "")
            .replace(/[^\p{L}\s]/gu, " ")
            .replace(/\s{2,}/g, " ")
            .trim();
    }

    function sanitizePhone(value) {
        const raw = String(value || "").trim();
        const hasPlus = raw.startsWith("+");
        const digits = raw.replace(/\D/g, "").slice(0, hasPlus ? 11 : 10);
        return hasPlus ? "+" + digits : digits;
    }

    function sanitizeOtp(value) {
        return String(value || "").replace(/\D/g, "").slice(0, 6);
    }

    function isValidPhone(phone) {
        return /^(?:0\d{8,10}|\+84\d{8,10})$/.test(phone);
    }

    function hasBuyIntent(text) {
        const low = String(text || "").trim().toLowerCase();
        if (!low) return false;
        return BUY_INTENT_KEYWORDS.some(function (kw) {
            return low.includes(kw);
        });
    }

    /**
     * Pure-JS local parser (zero data sent to Gemini).
     * Extracts name, email, and optional VN phone from a single message like:
     *   "Nguyen Van A, a@gmail.com, 0901234567"
     *   "Trần Thị B - b@gmail.com"
     *   or partial updates across multiple messages.
     */
    function parseContactFields(text) {
        let rest = String(text || "");
        let email = "";
        let phone = "";

        const emailMatch = rest.match(EMAIL_EXTRACT_RE);
        if (emailMatch) {
            email = emailMatch[0].toLowerCase();
            rest = rest.replace(emailMatch[0], " ");
        }

        const phoneMatch = rest.match(PHONE_EXTRACT_RE);
        if (phoneMatch) {
            const candidate = sanitizePhone(phoneMatch[0]);
            if (isValidPhone(candidate)) {
                phone = candidate;
                rest = rest.replace(phoneMatch[0], " ");
            }
        }

        // Strip common field labels before extracting the name.
        rest = rest.replace(/\b(?:họ\s*(?:và)?\s*tên|ho\s*ten|tên|ten|email|mail|sđt|sdt|điện\s*thoại|phone)\b\s*:?/gi, " ");
        const name = sanitizeName(rest);

        return {
            name: name.length >= 2 ? name : "",
            email: email,
            phone: phone,
        };
    }

    function initConversationalOtp() {
        const root = document.getElementById("cdpy_livechat_root");
        const buyBtn = document.getElementById("cdpy_chatbox_buy_btn");
        const messagesEl = document.getElementById("cdpy_chatbox_messages");
        const chatForm = document.getElementById("cdpy_chatbox_form");
        const chatInput = document.getElementById("cdpy_chatbox_input");
        if (!root || !buyBtn || !messagesEl || !chatForm || !chatInput || chatForm.dataset.cdpyConvOtp === "1") {
            return;
        }
        chatForm.dataset.cdpyConvOtp = "1";

        const defaultPlaceholder = chatInput.getAttribute("placeholder") || "Nhập câu hỏi về vé, lịch sự kiện...";
        const rawEventId = (root.dataset.eventId || "").trim();
        const eventId = rawEventId ? parseInt(rawEventId, 10) : null;
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");

        const flow = {
            step: "idle", // idle | collecting_info | ask_otp | verified
            name: "",
            email: "",
            phone: "",
            busy: false,
            resendRemain: 0,
            resendTimer: null,
            resendBtnEl: null,
        };

        function scrollToBottom() {
            messagesEl.scrollTop = messagesEl.scrollHeight;
        }

        function updatePlaceholder() {
            if (flow.step === "collecting_info") {
                if (!flow.name && !flow.email) {
                    chatInput.setAttribute("placeholder", "Vd: Nguyen Van A, a@gmail.com, 0901234567");
                } else if (!flow.email) {
                    chatInput.setAttribute("placeholder", "Nhập email thật (kèm SĐT nếu muốn)...");
                } else {
                    chatInput.setAttribute("placeholder", "Nhập họ và tên của bạn...");
                }
                chatInput.setAttribute("inputmode", "text");
            } else if (flow.step === "ask_otp") {
                chatInput.setAttribute("placeholder", "Nhập mã OTP 6 chữ số...");
                chatInput.setAttribute("inputmode", "numeric");
            } else {
                chatInput.setAttribute("placeholder", defaultPlaceholder);
                chatInput.setAttribute("inputmode", "text");
            }
        }

        function appendBubble(role, author, text, actions) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row " + (role === "user" ? "is-user" : "is-assistant");

            const meta = document.createElement("div");
            meta.className = "cdpy-msg-author";
            meta.textContent = author;

            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            bubble.textContent = text;

            if (actions && actions.length) {
                const actWrap = document.createElement("div");
                actWrap.className = "cdpy-otp-inline-actions";
                actions.forEach(function (act) {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "cdpy-otp-inline-btn" + (act.muted ? " is-muted" : "");
                    btn.textContent = act.label;
                    btn.disabled = !!act.disabled;
                    btn.addEventListener("click", act.onClick);
                    if (act.ref === "resend") {
                        flow.resendBtnEl = btn;
                    }
                    actWrap.appendChild(btn);
                });
                bubble.appendChild(actWrap);
            }

            row.appendChild(meta);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            scrollToBottom();
        }

        function clearResendTimer() {
            if (flow.resendTimer) {
                window.clearInterval(flow.resendTimer);
                flow.resendTimer = null;
            }
            flow.resendRemain = 0;
        }

        function startResendCooldown(seconds) {
            clearResendTimer();
            flow.resendRemain = Math.max(0, parseInt(seconds || 60, 10));
            const tick = function () {
                if (!flow.resendBtnEl) return;
                if (flow.resendRemain <= 0) {
                    flow.resendBtnEl.disabled = false;
                    flow.resendBtnEl.textContent = "Gửi lại OTP";
                } else {
                    flow.resendBtnEl.disabled = true;
                    flow.resendBtnEl.textContent = "Gửi lại (" + flow.resendRemain + "s)";
                }
            };
            tick();
            if (flow.resendRemain <= 0) return;
            flow.resendTimer = window.setInterval(function () {
                flow.resendRemain -= 1;
                tick();
                if (flow.resendRemain <= 0) {
                    clearResendTimer();
                }
            }, 1000);
        }

        function cancelFlow(silent) {
            clearResendTimer();
            flow.step = "idle";
            flow.name = "";
            flow.email = "";
            flow.phone = "";
            flow.resendBtnEl = null;
            updatePlaceholder();
            if (!silent) {
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Đã hủy bước đăng ký. Bạn cứ tiếp tục hỏi thông tin sự kiện bất cứ lúc nào nhé!"
                );
            }
        }

        function startFlow() {
            if (flow.step === "verified") {
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Email của bạn đã được xác thực thành công rồi ạ. Bạn cần hỗ trợ thêm thông tin gì khác không?"
                );
                return;
            }
            if (flow.step !== "idle") {
                chatInput.focus();
                return;
            }
            flow.step = "collecting_info";
            updatePlaceholder();
            appendBubble(
                "assistant",
                "Trợ lý AI",
                "Dạ để đăng ký / mua vé, bạn có thể nhắn gộp 1 lần gồm Họ tên, Email thật và SĐT (tùy chọn) — ví dụ: \"Nguyen Van A, a@gmail.com, 0901234567\" (hoặc nhập từng thông tin cũng được nhé!).",
                [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
            );
            chatInput.focus();
        }

        async function ensureChannelUuid() {
            let uuid = window.sessionStorage.getItem(storageKey);
            if (uuid) return uuid;
            const res = await jsonRpc("/cdpy_ai_livechat/session", { event_id: eventId });
            if (res && res.channel_uuid) {
                window.sessionStorage.setItem(storageKey, res.channel_uuid);
                return res.channel_uuid;
            }
            throw new Error("Không khởi tạo được phiên chat.");
        }

        async function dispatchOtpRequest() {
            if (flow.busy) return;
            flow.busy = true;
            try {
                const uuid = await ensureChannelUuid();
                const res = await jsonRpc("/cdpy_crm_automation/otp/request", {
                    channel_uuid: uuid,
                    email: flow.email,
                    contact_name: flow.name,
                    phone: flow.phone,
                    need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                });
                if (!res || !res.ok) {
                    const retry = res && res.retry_after;
                    appendBubble(
                        "assistant",
                        "Trợ lý AI",
                        (res && res.message) || "Chưa thể gửi mã OTP lúc này.",
                        retry
                            ? [
                                  { label: "Gửi lại (" + retry + "s)", ref: "resend", disabled: true, onClick: dispatchOtpRequest },
                                  {
                                      label: "Đổi email",
                                      muted: true,
                                      onClick: function () {
                                          flow.email = "";
                                          flow.step = "collecting_info";
                                          updatePlaceholder();
                                          chatInput.focus();
                                      },
                                  },
                                  { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                              ]
                            : [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                    );
                    if (retry) startResendCooldown(retry);
                    return;
                }
                flow.step = "ask_otp";
                updatePlaceholder();
                const infoParts = [flow.name, flow.phone].filter(Boolean).join(" · ");
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Mình đã ghi nhận (" + infoParts + "). " + res.message + " Bạn nhập mã OTP 6 số ngay vào ô chat nhé (mã sẽ được tự động ẩn).",
                    [
                        { label: "Gửi lại (" + (res.retry_after || 60) + "s)", ref: "resend", disabled: true, onClick: dispatchOtpRequest },
                        { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                    ]
                );
                startResendCooldown(res.retry_after || 60);
            } catch (err) {
                appendBubble("assistant", "Trợ lý AI", "Không gửi được mã OTP: " + err.message);
            } finally {
                flow.busy = false;
                chatInput.focus();
            }
        }

        async function handleStepMessage(rawText) {
            const text = rawText.trim();
            const low = text.toLowerCase();

            if (CANCEL_KEYWORDS.includes(low)) {
                appendBubble("user", "Bạn", text);
                cancelFlow(false);
                return;
            }

            if (flow.step === "collecting_info") {
                appendBubble("user", "Bạn", text);
                const parsed = parseContactFields(text);
                if (parsed.name) flow.name = parsed.name;
                if (parsed.email) flow.email = parsed.email;
                if (parsed.phone) flow.phone = parsed.phone;

                // If both required fields (name + email) are now captured, dispatch OTP immediately!
                if (flow.name && flow.email) {
                    await dispatchOtpRequest();
                    return;
                }

                updatePlaceholder();
                const missing = [];
                if (!flow.name) missing.push("Họ và tên");
                if (!flow.email) missing.push("Email thật");
                const captured = [];
                if (flow.name) captured.push("Tên: " + flow.name);
                if (flow.email) captured.push("Email: " + flow.email);
                if (flow.phone) captured.push("SĐT: " + flow.phone);

                const prefix = captured.length ? "Đã ghi nhận (" + captured.join(" · ") + "). " : "";
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    prefix + "Bạn vui lòng bổ sung giúp mình " + missing.join(" và ") + " để nhận mã OTP nhé?",
                    [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                );
                return;
            }

            if (flow.step === "ask_otp") {
                const otp = sanitizeOtp(text);
                // Mask OTP visually on the bubble so it is never exposed on screen.
                appendBubble("user", "Bạn", otp.length === 6 ? "••••••" : "[mã chưa đủ 6 số]");
                if (otp.length !== 6) {
                    appendBubble(
                        "assistant",
                        "Trợ lý AI",
                        "Mã OTP gồm đúng 6 chữ số. Bạn kiểm tra email và nhập lại giúp mình nhé?",
                        [
                            { label: "Gửi lại OTP", ref: "resend", disabled: flow.resendRemain > 0, onClick: dispatchOtpRequest },
                            { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                        ]
                    );
                    return;
                }
                if (flow.busy) return;
                flow.busy = true;
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/otp/verify", {
                        channel_uuid: uuid,
                        email: flow.email,
                        otp_code: otp,
                        contact_name: flow.name,
                        phone: flow.phone,
                        need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                    });
                    if (!res || !res.ok) {
                        appendBubble(
                            "assistant",
                            "Trợ lý AI",
                            (res && res.message) || "Mã OTP không đúng. Bạn thử lại nhé?",
                            [
                                { label: "Gửi lại OTP", ref: "resend", disabled: flow.resendRemain > 0, onClick: dispatchOtpRequest },
                                { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                            ]
                        );
                        return;
                    }
                    clearResendTimer();
                    flow.step = "verified";
                    updatePlaceholder();
                    buyBtn.textContent = "Đã xác thực";
                    buyBtn.disabled = true;
                    appendBubble("assistant", "Trợ lý AI", res.message);
                } catch (err) {
                    appendBubble("assistant", "Trợ lý AI", "Lỗi xác thực OTP: " + err.message);
                } finally {
                    flow.busy = false;
                    chatInput.focus();
                }
            }
        }

        // Strict digits-only filter when typing the 6-digit OTP code.
        chatInput.addEventListener("input", function () {
            if (flow.step === "ask_otp") {
                const clean = sanitizeOtp(chatInput.value);
                if (chatInput.value !== clean) chatInput.value = clean;
            }
        });

        // Capture-phase intercept keeps OTP/email/phone/name strictly out of Gemini & /ask!
        chatForm.addEventListener(
            "submit",
            function (ev) {
                const val = (chatInput.value || "").trim();
                if (!val) return;

                if (flow.step !== "idle" && flow.step !== "verified") {
                    ev.preventDefault();
                    ev.stopImmediatePropagation();
                    chatInput.value = "";
                    handleStepMessage(val);
                    return;
                }

                if (hasBuyIntent(val) && flow.step === "idle") {
                    window.setTimeout(function () {
                        startFlow();
                    }, 900);
                }
            },
            true
        );

        buyBtn.addEventListener("click", function () {
            startFlow();
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initConversationalOtp);
    } else {
        initConversationalOtp();
    }
})();
