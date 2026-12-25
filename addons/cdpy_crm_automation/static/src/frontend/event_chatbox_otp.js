(function () {
    "use strict";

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

    function initEventChatboxOtp() {
        const root = document.getElementById("cdpy_livechat_root");
        const buyBtn = document.getElementById("cdpy_chatbox_buy_btn");
        const card = document.getElementById("cdpy_otp_card");
        if (!root || !buyBtn || !card || card.dataset.cdpyOtpBound === "1") {
            return;
        }
        card.dataset.cdpyOtpBound = "1";

        const cancelBtn = document.getElementById("cdpy_otp_cancel_btn");
        const stepEmail = document.getElementById("cdpy_otp_step_email");
        const stepCode = document.getElementById("cdpy_otp_step_code");
        const nameEl = document.getElementById("cdpy_otp_name");
        const emailEl = document.getElementById("cdpy_otp_email");
        const phoneEl = document.getElementById("cdpy_otp_phone");
        const codeEl = document.getElementById("cdpy_otp_code");
        const sendBtn = document.getElementById("cdpy_otp_send_btn");
        const verifyBtn = document.getElementById("cdpy_otp_verify_btn");
        const resendBtn = document.getElementById("cdpy_otp_resend_btn");
        const statusEl = document.getElementById("cdpy_otp_status");

        const rawEventId = (root.dataset.eventId || "").trim();
        const eventId = rawEventId ? parseInt(rawEventId, 10) : null;
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");
        let countdownTimer = null;

        function showEl(el, visible) {
            if (!el) return;
            el.classList.toggle("d-none", !visible);
            el.style.display = visible ? "" : "none";
        }

        function setStatus(text, kind) {
            if (!statusEl) return;
            statusEl.textContent = text || "";
            statusEl.classList.toggle("is-error", kind === "error");
            statusEl.classList.toggle("is-ok", kind === "ok");
        }

        function startCooldown(seconds) {
            if (countdownTimer) {
                window.clearInterval(countdownTimer);
            }
            let remain = Math.max(0, parseInt(seconds || 60, 10));
            resendBtn.disabled = remain > 0;
            resendBtn.textContent = remain > 0 ? "Gửi lại (" + remain + "s)" : "Gửi lại";
            if (remain <= 0) return;
            countdownTimer = window.setInterval(function () {
                remain -= 1;
                if (remain <= 0) {
                    window.clearInterval(countdownTimer);
                    countdownTimer = null;
                    resendBtn.disabled = false;
                    resendBtn.textContent = "Gửi lại";
                } else {
                    resendBtn.textContent = "Gửi lại (" + remain + "s)";
                }
            }, 1000);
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

        async function handleSendOtp() {
            const email = (emailEl.value || "").trim();
            const contactName = (nameEl.value || "").trim();
            const phone = (phoneEl.value || "").trim();
            if (!email) {
                setStatus("Vui lòng nhập email thật để nhận mã OTP.", "error");
                return;
            }
            sendBtn.disabled = true;
            resendBtn.disabled = true;
            setStatus("Đang gửi mã OTP...", "");
            try {
                const channelUuid = await ensureChannelUuid();
                const res = await jsonRpc("/cdpy_crm_automation/otp/request", {
                    channel_uuid: channelUuid,
                    email: email,
                    contact_name: contactName,
                    phone: phone,
                    need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                });
                if (!res || !res.ok) {
                    setStatus((res && res.message) || "Không thể gửi mã OTP.", "error");
                    if (res && res.retry_after) {
                        startCooldown(res.retry_after);
                    }
                    return;
                }
                showEl(stepEmail, false);
                showEl(stepCode, true);
                setStatus(res.message, "ok");
                startCooldown(res.retry_after || 60);
                if (codeEl) codeEl.focus();
            } catch (err) {
                setStatus(err.message || "Lỗi gửi mã OTP.", "error");
            } finally {
                sendBtn.disabled = false;
            }
        }

        async function handleVerifyOtp() {
            const email = (emailEl.value || "").trim();
            const otpCode = (codeEl.value || "").trim();
            if (!/^\d{6}$/.test(otpCode)) {
                setStatus("Vui lòng nhập đúng mã OTP 6 chữ số.", "error");
                return;
            }
            verifyBtn.disabled = true;
            setStatus("Đang xác thực OTP...", "");
            try {
                const channelUuid = await ensureChannelUuid();
                const res = await jsonRpc("/cdpy_crm_automation/otp/verify", {
                    channel_uuid: channelUuid,
                    email: email,
                    otp_code: otpCode,
                    contact_name: (nameEl.value || "").trim(),
                    phone: (phoneEl.value || "").trim(),
                    need_text: "Đăng ký mua vé / nhận tư vấn qua chatbox /event",
                });
                if (!res || !res.ok) {
                    setStatus((res && res.message) || "Mã OTP không hợp lệ.", "error");
                    return;
                }
                setStatus(res.message, "ok");
                showEl(stepCode, false);
                buyBtn.textContent = "Đã xác thực";
                buyBtn.disabled = true;
            } catch (err) {
                setStatus(err.message || "Lỗi xác thực OTP.", "error");
            } finally {
                verifyBtn.disabled = false;
            }
        }

        buyBtn.addEventListener("click", function () {
            showEl(card, true);
            setStatus("", "");
            if (nameEl) nameEl.focus();
        });
        cancelBtn.addEventListener("click", function () {
            showEl(card, false);
            setStatus("", "");
        });
        sendBtn.addEventListener("click", handleSendOtp);
        resendBtn.addEventListener("click", handleSendOtp);
        verifyBtn.addEventListener("click", handleVerifyOtp);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initEventChatboxOtp);
    } else {
        initEventChatboxOtp();
    }
})();
