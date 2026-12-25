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
    const SKIP_KEYWORDS = ["bỏ qua", "bo qua", "skip", "không", "khong"];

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
            .replace(/[^\p{L}\s]/gu, "")
            .replace(/\s{2,}/g, " ")
            .replace(/^\s+/, "");
    }

    function sanitizeEmail(value) {
        return String(value || "").replace(/\s+/g, "").toLowerCase();
    }

    function sanitizePhone(value) {
        const raw = String(value || "");
        const hasPlus = raw.startsWith("+");
        const digits = raw.replace(/\D/g, "").slice(0, hasPlus ? 11 : 10);
        return hasPlus ? "+" + digits : digits;
    }

    function sanitizeOtp(value) {
        return String(value || "").replace(/\D/g, "").slice(0, 6);
    }

    function isValidEmail(email) {
        return /^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}$/.test(email);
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
            step: "idle", // idle | ask_name | ask_email | ask_phone | ask_otp | verified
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
            if (flow.step === "ask_name") {
                chatInput.setAttribute("placeholder", "Nhập họ và tên của bạn...");
                chatInput.setAttribute("inputmode", "text");
            } else if (flow.step === "ask_email") {
                chatInput.setAttribute("placeholder", "Nhập email thật (vd: ten@gmail.com)...");
                chatInput.setAttribute("inputmode", "email");
            } else if (flow.step === "ask_phone") {
                chatInput.setAttribute("placeholder", "Nhập SĐT (09xxxxxxxx) hoặc bấm Bỏ qua...");
                chatInput.setAttribute("inputmode", "tel");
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
            flow.step = "ask_name";
            updatePlaceholder();
            appendBubble(
                "assistant",
                "Trợ lý AI",
                "Dạ để hỗ trợ đăng ký / mua vé, bạn cho mình xin Họ và tên nhé?",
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
                                  { label: "Đổi email", muted: true, onClick: function () { flow.step = "ask_email"; updatePlaceholder(); chatInput.focus(); } },
                                  { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                              ]
                            : [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                    );
                    if (retry) startResendCooldown(retry);
                    return;
                }
                flow.step = "ask_otp";
                updatePlaceholder();
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    res.message + " Bạn nhập mã OTP 6 số ngay vào ô chat bên dưới nhé (mã sẽ được tự động ẩn).",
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

            if (flow.step === "ask_name") {
                const name = sanitizeName(text).trim();
                appendBubble("user", "Bạn", text);
                if (name.length < 2) {
                    appendBubble(
                        "assistant",
                        "Trợ lý AI",
                        "Tên chưa hợp lệ ạ — bạn nhập giúp mình Họ và tên (chỉ gồm chữ cái, ít nhất 2 ký tự) nhé?",
                        [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                    );
                    return;
                }
                flow.name = name;
                flow.step = "ask_email";
                updatePlaceholder();
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Cảm ơn " + name + "! Bạn cho mình xin địa chỉ Email thật để mình gửi mã OTP xác thực nhé?",
                    [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                );
                return;
            }

            if (flow.step === "ask_email") {
                const email = sanitizeEmail(text);
                appendBubble("user", "Bạn", text);
                if (!isValidEmail(email)) {
                    appendBubble(
                        "assistant",
                        "Trợ lý AI",
                        "Email chưa đúng định dạng (ví dụ: ten@gmail.com). Bạn nhập lại giúp mình nhé?",
                        [{ label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } }]
                    );
                    return;
                }
                flow.email = email;
                flow.step = "ask_phone";
                updatePlaceholder();
                appendBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Bạn có muốn để lại Số điện thoại (9–11 số) để nhân viên liên hệ nhanh hơn không? (Hoặc bấm Bỏ qua để nhận mã OTP ngay.)",
                    [
                        {
                            label: "Bỏ qua & gửi OTP",
                            onClick: function () {
                                flow.phone = "";
                                dispatchOtpRequest();
                            },
                        },
                        { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                    ]
                );
                return;
            }

            if (flow.step === "ask_phone") {
                appendBubble("user", "Bạn", text);
                if (SKIP_KEYWORDS.includes(low)) {
                    flow.phone = "";
                    await dispatchOtpRequest();
                    return;
                }
                const phone = sanitizePhone(text);
                if (!isValidPhone(phone)) {
                    appendBubble(
                        "assistant",
                        "Trợ lý AI",
                        "Số điện thoại chưa hợp lệ (cần 9–11 chữ số, bắt đầu bằng 0 hoặc +84). Bạn nhập lại hoặc bấm Bỏ qua nhé?",
                        [
                            {
                                label: "Bỏ qua & gửi OTP",
                                onClick: function () {
                                    flow.phone = "";
                                    dispatchOtpRequest();
                                },
                            },
                            { label: "Hủy", muted: true, onClick: function () { cancelFlow(false); } },
                        ]
                    );
                    return;
                }
                flow.phone = phone;
                await dispatchOtpRequest();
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

        // Real-time character filtering right on the chat input during OTP steps.
        chatInput.addEventListener("input", function () {
            if (flow.step === "ask_name") {
                const clean = sanitizeName(chatInput.value);
                if (chatInput.value !== clean) chatInput.value = clean;
            } else if (flow.step === "ask_email") {
                const clean = sanitizeEmail(chatInput.value);
                if (chatInput.value !== clean) chatInput.value = clean;
            } else if (flow.step === "ask_phone") {
                const clean = sanitizePhone(chatInput.value);
                if (chatInput.value !== clean) chatInput.value = clean;
            } else if (flow.step === "ask_otp") {
                const clean = sanitizeOtp(chatInput.value);
                if (chatInput.value !== clean) chatInput.value = clean;
            }
        });

        // Capture-phase intercept keeps OTP/email/phone strictly out of Gemini & /ask!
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
