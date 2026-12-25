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
        if (!phone) return true;
        return /^(?:0\d{8,10}|\+84\d{8,10})$/.test(phone);
    }

    function hasBuyIntent(text) {
        const low = String(text || "").trim().toLowerCase();
        if (!low) return false;
        return BUY_INTENT_KEYWORDS.some(function (kw) {
            return low.includes(kw);
        });
    }

    function initInBubbleOtp() {
        const root = document.getElementById("cdpy_livechat_root");
        const buyBtn = document.getElementById("cdpy_chatbox_buy_btn");
        const messagesEl = document.getElementById("cdpy_chatbox_messages");
        const chatForm = document.getElementById("cdpy_chatbox_form");
        const chatInput = document.getElementById("cdpy_chatbox_input");
        if (!root || !buyBtn || !messagesEl || !chatForm || !chatInput || buyBtn.dataset.cdpyBubbleOtp === "1") {
            return;
        }
        buyBtn.dataset.cdpyBubbleOtp = "1";

        const rawEventId = (root.dataset.eventId || "").trim();
        const eventId = rawEventId ? parseInt(rawEventId, 10) : null;
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");

        const state = {
            verified: false,
            activeBubble: null,
            busy: false,
            contact: { name: "", email: "", phone: "" },
            resendTimer: null,
        };

        function scrollToBottom() {
            messagesEl.scrollTop = messagesEl.scrollHeight;
        }

        function appendTextBubble(role, author, text) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row " + (role === "user" ? "is-user" : "is-assistant");
            const meta = document.createElement("div");
            meta.className = "cdpy-msg-author";
            meta.textContent = author;
            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            bubble.textContent = text;
            row.appendChild(meta);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            scrollToBottom();
            return row;
        }

        function createAiBubbleContainer(introText) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row is-assistant";
            const meta = document.createElement("div");
            meta.className = "cdpy-msg-author";
            meta.textContent = "Trợ lý AI";
            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble cdpy-inbubble-form-wrap";
            const intro = document.createElement("div");
            intro.className = "cdpy-inbubble-intro";
            intro.textContent = introText;
            bubble.appendChild(intro);
            row.appendChild(meta);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            scrollToBottom();
            return { row: row, bubble: bubble };
        }

        function clearResendTimer() {
            if (state.resendTimer) {
                window.clearInterval(state.resendTimer);
                state.resendTimer = null;
            }
        }

        function setStatusEl(el, text, kind) {
            el.textContent = text || "";
            el.classList.toggle("is-error", kind === "error");
            el.classList.toggle("is-ok", kind === "ok");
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

        function showOtpCodeBubble(emailMasked, retrySeconds) {
            clearResendTimer();
            const wrap = createAiBubbleContainer(
                "Đã gửi mã OTP 6 số tới " + emailMasked + " (hiệu lực 5 phút). Bạn nhập mã vào ô bên dưới nhé:"
            );
            state.activeBubble = wrap.row;

            const fields = document.createElement("div");
            fields.className = "cdpy-inbubble-fields";
            const codeEl = document.createElement("input");
            codeEl.type = "text";
            codeEl.className = "cdpy-inbubble-input cdpy-inbubble-otp-input";
            codeEl.maxLength = 6;
            codeEl.inputMode = "numeric";
            codeEl.autocomplete = "one-time-code";
            codeEl.placeholder = "••••••";
            codeEl.addEventListener("input", function () {
                const clean = sanitizeOtp(codeEl.value);
                if (codeEl.value !== clean) codeEl.value = clean;
            });
            fields.appendChild(codeEl);

            const actions = document.createElement("div");
            actions.className = "cdpy-inbubble-actions";
            const verifyBtn = document.createElement("button");
            verifyBtn.type = "button";
            verifyBtn.className = "cdpy-inbubble-primary";
            verifyBtn.textContent = "Xác nhận OTP";

            const resendBtn = document.createElement("button");
            resendBtn.type = "button";
            resendBtn.className = "cdpy-inbubble-secondary";

            const cancelBtn = document.createElement("button");
            cancelBtn.type = "button";
            cancelBtn.className = "cdpy-inbubble-secondary";
            cancelBtn.textContent = "Hủy";

            actions.appendChild(verifyBtn);
            actions.appendChild(resendBtn);
            actions.appendChild(cancelBtn);

            const statusEl = document.createElement("div");
            statusEl.className = "cdpy-inbubble-status";

            wrap.bubble.appendChild(fields);
            wrap.bubble.appendChild(actions);
            wrap.bubble.appendChild(statusEl);
            scrollToBottom();
            codeEl.focus();

            function startCooldown(sec) {
                clearResendTimer();
                let remain = Math.max(0, parseInt(sec || 60, 10));
                const tick = function () {
                    if (remain <= 0) {
                        resendBtn.disabled = false;
                        resendBtn.textContent = "Gửi lại";
                    } else {
                        resendBtn.disabled = true;
                        resendBtn.textContent = remain + "s";
                    }
                };
                tick();
                if (remain <= 0) return;
                state.resendTimer = window.setInterval(function () {
                    remain -= 1;
                    tick();
                    if (remain <= 0) clearResendTimer();
                }, 1000);
            }
            startCooldown(retrySeconds || 60);

            resendBtn.addEventListener("click", async function () {
                if (state.busy) return;
                state.busy = true;
                resendBtn.disabled = true;
                setStatusEl(statusEl, "Đang gửi lại mã OTP...", "");
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/otp/request", {
                        channel_uuid: uuid,
                        email: state.contact.email,
                        contact_name: state.contact.name,
                        phone: state.contact.phone,
                        need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                    });
                    if (!res || !res.ok) {
                        setStatusEl(statusEl, (res && res.message) || "Chưa thể gửi lại mã OTP.", "error");
                        if (res && res.retry_after) startCooldown(res.retry_after);
                        return;
                    }
                    setStatusEl(statusEl, "Đã gửi lại mã OTP mới!", "ok");
                    startCooldown(res.retry_after || 60);
                    codeEl.value = "";
                    codeEl.focus();
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi gửi lại OTP.", "error");
                } finally {
                    state.busy = false;
                }
            });

            cancelBtn.addEventListener("click", function () {
                clearResendTimer();
                codeEl.disabled = true;
                verifyBtn.disabled = true;
                resendBtn.disabled = true;
                cancelBtn.disabled = true;
                state.activeBubble = null;
                setStatusEl(statusEl, "Đã hủy xác thực.", "");
            });

            verifyBtn.addEventListener("click", async function () {
                const otp = sanitizeOtp(codeEl.value);
                if (otp.length !== 6) {
                    setStatusEl(statusEl, "Vui lòng nhập đủ 6 chữ số.", "error");
                    codeEl.focus();
                    return;
                }
                if (state.busy) return;
                state.busy = true;
                verifyBtn.disabled = true;
                setStatusEl(statusEl, "Đang kiểm tra mã OTP...", "");
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/otp/verify", {
                        channel_uuid: uuid,
                        email: state.contact.email,
                        otp_code: otp,
                        contact_name: state.contact.name,
                        phone: state.contact.phone,
                        need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                    });
                    if (!res || !res.ok) {
                        setStatusEl(statusEl, (res && res.message) || "Mã OTP không đúng.", "error");
                        verifyBtn.disabled = false;
                        return;
                    }
                    clearResendTimer();
                    state.verified = true;
                    state.activeBubble = null;
                    codeEl.value = "••••••";
                    codeEl.disabled = true;
                    verifyBtn.disabled = true;
                    resendBtn.disabled = true;
                    cancelBtn.disabled = true;
                    buyBtn.textContent = "Đã xác thực";
                    buyBtn.disabled = true;
                    setStatusEl(statusEl, "✓ Đã xác thực thành công", "ok");
                    appendTextBubble("assistant", "Trợ lý AI", res.message);
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi xác thực OTP.", "error");
                    verifyBtn.disabled = false;
                } finally {
                    state.busy = false;
                }
            });
        }

        function showContactFormBubble() {
            if (state.verified) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Email của bạn đã được xác thực thành công rồi ạ. Bạn cần hỗ trợ thêm thông tin gì khác không?"
                );
                return;
            }
            if (state.activeBubble) {
                scrollToBottom();
                return;
            }

            const wrap = createAiBubbleContainer(
                "Dạ để đăng ký / mua vé, bạn điền nhanh thông tin ngay trong khung này để nhận mã OTP xác thực nhé:"
            );
            state.activeBubble = wrap.row;

            const fields = document.createElement("div");
            fields.className = "cdpy-inbubble-fields";

            const nameEl = document.createElement("input");
            nameEl.type = "text";
            nameEl.className = "cdpy-inbubble-input";
            nameEl.maxLength = 120;
            nameEl.placeholder = "Họ và tên";
            nameEl.addEventListener("input", function () {
                const clean = sanitizeName(nameEl.value);
                if (nameEl.value !== clean) nameEl.value = clean;
            });

            const emailEl = document.createElement("input");
            emailEl.type = "email";
            emailEl.className = "cdpy-inbubble-input";
            emailEl.maxLength = 254;
            emailEl.placeholder = "Email thật để nhận mã OTP";
            emailEl.addEventListener("input", function () {
                const clean = sanitizeEmail(emailEl.value);
                if (emailEl.value !== clean) emailEl.value = clean;
            });

            const phoneEl = document.createElement("input");
            phoneEl.type = "tel";
            phoneEl.className = "cdpy-inbubble-input";
            phoneEl.maxLength = 12;
            phoneEl.inputMode = "tel";
            phoneEl.placeholder = "Số điện thoại (tùy chọn)";
            phoneEl.addEventListener("input", function () {
                const clean = sanitizePhone(phoneEl.value);
                if (phoneEl.value !== clean) phoneEl.value = clean;
            });

            fields.appendChild(nameEl);
            fields.appendChild(emailEl);
            fields.appendChild(phoneEl);

            const actions = document.createElement("div");
            actions.className = "cdpy-inbubble-actions";
            const sendBtn = document.createElement("button");
            sendBtn.type = "button";
            sendBtn.className = "cdpy-inbubble-primary";
            sendBtn.textContent = "Gửi mã OTP";

            const cancelBtn = document.createElement("button");
            cancelBtn.type = "button";
            cancelBtn.className = "cdpy-inbubble-secondary";
            cancelBtn.textContent = "Hủy";

            actions.appendChild(sendBtn);
            actions.appendChild(cancelBtn);

            const statusEl = document.createElement("div");
            statusEl.className = "cdpy-inbubble-status";

            wrap.bubble.appendChild(fields);
            wrap.bubble.appendChild(actions);
            wrap.bubble.appendChild(statusEl);
            scrollToBottom();
            nameEl.focus();

            cancelBtn.addEventListener("click", function () {
                nameEl.disabled = true;
                emailEl.disabled = true;
                phoneEl.disabled = true;
                sendBtn.disabled = true;
                cancelBtn.disabled = true;
                state.activeBubble = null;
                setStatusEl(statusEl, "Đã đóng. Bạn cứ hỏi thông tin sự kiện tiếp nhé!", "");
            });

            sendBtn.addEventListener("click", async function () {
                const name = sanitizeName(nameEl.value).trim();
                const email = sanitizeEmail(emailEl.value);
                const phone = sanitizePhone(phoneEl.value);
                nameEl.value = name;
                emailEl.value = email;
                phoneEl.value = phone;

                if (name.length < 2) {
                    setStatusEl(statusEl, "Vui lòng nhập họ và tên hợp lệ (chỉ gồm chữ cái).", "error");
                    nameEl.focus();
                    return;
                }
                if (!isValidEmail(email)) {
                    setStatusEl(statusEl, "Email chưa đúng định dạng (vd: ten@gmail.com).", "error");
                    emailEl.focus();
                    return;
                }
                if (!isValidPhone(phone)) {
                    setStatusEl(statusEl, "Số điện thoại phải gồm 9–11 số (bắt đầu bằng 0 hoặc +84).", "error");
                    phoneEl.focus();
                    return;
                }

                if (state.busy) return;
                state.busy = true;
                sendBtn.disabled = true;
                setStatusEl(statusEl, "Đang gửi mã OTP...", "");
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/otp/request", {
                        channel_uuid: uuid,
                        email: email,
                        contact_name: name,
                        phone: phone,
                        need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                    });
                    if (!res || !res.ok) {
                        setStatusEl(statusEl, (res && res.message) || "Không thể gửi mã OTP.", "error");
                        sendBtn.disabled = false;
                        return;
                    }
                    state.contact = { name: name, email: email, phone: phone };
                    nameEl.disabled = true;
                    emailEl.disabled = true;
                    phoneEl.disabled = true;
                    sendBtn.disabled = true;
                    cancelBtn.disabled = true;
                    setStatusEl(statusEl, "✓ Đã ghi nhận thông tin & gửi OTP", "ok");
                    showOtpCodeBubble(res.email_masked, res.retry_after || 60);
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi gửi mã OTP.", "error");
                    sendBtn.disabled = false;
                } finally {
                    state.busy = false;
                }
            });
        }

        // Typing buy intent ("mua vé", "đặt vé", "đăng ký"...) drops the inline form bubble naturally.
        chatForm.addEventListener(
            "submit",
            function () {
                if (state.verified || state.activeBubble) return;
                const val = (chatInput.value || "").trim();
                if (hasBuyIntent(val)) {
                    window.setTimeout(showContactFormBubble, 900);
                }
            },
            true
        );

        buyBtn.addEventListener("click", showContactFormBubble);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initInBubbleOtp);
    } else {
        initInBubbleOtp();
    }
})();
