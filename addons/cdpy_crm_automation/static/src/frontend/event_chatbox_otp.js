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
        return String(value || "")
            .replace(/\s+/g, "")
            .toLowerCase()
            .replace(/[^a-z0-9._%+\-@]/g, "");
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
        const botAvatarUrl = (root.dataset.cdpyBotAvatar || "").trim();
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");

        const portalCtx = document.getElementById("cdpy_portal_user_ctx");
        const isPortalVerified = !!(portalCtx && portalCtx.dataset.portalVerified === "1");
        const portalPartner = isPortalVerified
            ? {
                  name: (portalCtx.dataset.partnerName || "").trim(),
                  email: (portalCtx.dataset.partnerEmail || "").trim(),
                  phone: (portalCtx.dataset.partnerPhone || "").trim(),
              }
            : null;

        const state = {
            verified: isPortalVerified,
            portalLeadSubmitted: false,
            activeBubble: null,
            busy: false,
            contact: { name: "", email: "", phone: "" },
            resendTimer: null,
        };

        function hasActiveBubble() {
            if (state.activeBubble && !state.activeBubble.isConnected) {
                state.activeBubble = null;
            }
            return !!state.activeBubble;
        }

        function scrollToBottom() {
            messagesEl.scrollTop = messagesEl.scrollHeight;
        }

        function buildAuthorEl(role, author) {
            const meta = document.createElement("div");
            meta.className = "cdpy-msg-author";
            if (role !== "user" && botAvatarUrl) {
                const avatarEl = document.createElement("img");
                avatarEl.className = "cdpy-msg-avatar";
                avatarEl.src = botAvatarUrl;
                avatarEl.alt = "";
                meta.appendChild(avatarEl);
            }
            const nameEl = document.createElement("span");
            nameEl.textContent = author;
            meta.appendChild(nameEl);
            return meta;
        }

        function makeNowTimeEl() {
            const d = new Date();
            const hh = String(d.getHours()).padStart(2, "0");
            const mm = String(d.getMinutes()).padStart(2, "0");
            const el = document.createElement("div");
            el.className = "cdpy-msg-time";
            el.textContent = hh + ":" + mm;
            return el;
        }

        function appendTextBubble(role, author, text) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row " + (role === "user" ? "is-user" : "is-assistant");
            const meta = buildAuthorEl(role, author);
            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            const textEl = document.createElement("div");
            textEl.textContent = text;
            bubble.appendChild(textEl);
            bubble.appendChild(makeNowTimeEl());
            row.appendChild(meta);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            scrollToBottom();
            return row;
        }

        function createAiBubbleContainer(introText) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row is-assistant";
            const meta = buildAuthorEl("assistant", "Trợ lý AI");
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
                    window.setTimeout(showTicketSelectionBubble, 300);
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi xác thực OTP.", "error");
                    verifyBtn.disabled = false;
                } finally {
                    state.busy = false;
                }
            });
        }

        function showPortalConfirmBubble() {
            if (state.portalLeadSubmitted) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Yêu cầu đăng ký / tư vấn của bạn đã được ghi nhận rồi ạ. Bạn cần hỗ trợ thêm thông tin gì về sự kiện không?"
                );
                return;
            }
            if (hasActiveBubble()) {
                scrollToBottom();
                return;
            }
            const infoParts = [];
            if (portalPartner.name) infoParts.push(portalPartner.name);
            if (portalPartner.email) infoParts.push(portalPartner.email);
            if (portalPartner.phone) infoParts.push(portalPartner.phone);
            const wrap = createAiBubbleContainer(
                "Bạn đã đăng nhập và xác thực email (" +
                    infoParts.join(" · ") +
                    "). Bấm nút dưới để ghi nhận nhu cầu mua vé / tư vấn mà không cần nhập lại OTP nhé:"
            );
            state.activeBubble = wrap.row;

            const actions = document.createElement("div");
            actions.className = "cdpy-inbubble-actions";
            const confirmBtn = document.createElement("button");
            confirmBtn.type = "button";
            confirmBtn.className = "cdpy-inbubble-primary";
            confirmBtn.textContent = "Ghi nhận đăng ký / tư vấn";

            const cancelBtn = document.createElement("button");
            cancelBtn.type = "button";
            cancelBtn.className = "cdpy-inbubble-secondary";
            cancelBtn.textContent = "Để sau";

            actions.appendChild(confirmBtn);
            actions.appendChild(cancelBtn);

            const statusEl = document.createElement("div");
            statusEl.className = "cdpy-inbubble-status";

            wrap.bubble.appendChild(actions);
            wrap.bubble.appendChild(statusEl);
            scrollToBottom();

            cancelBtn.addEventListener("click", function () {
                confirmBtn.disabled = true;
                cancelBtn.disabled = true;
                state.activeBubble = null;
                setStatusEl(statusEl, "Đã đóng. Bạn cứ hỏi thông tin sự kiện tiếp nhé!", "");
            });

            confirmBtn.addEventListener("click", async function () {
                if (state.busy) return;
                state.busy = true;
                confirmBtn.disabled = true;
                cancelBtn.disabled = true;
                setStatusEl(statusEl, "Đang ghi nhận yêu cầu...", "");
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/portal/lead", {
                        channel_uuid: uuid,
                        need_text: "Khách hàng Portal đăng ký mua vé / nhận tư vấn qua chatbox /event",
                    });
                    if (!res || !res.ok) {
                        setStatusEl(statusEl, (res && res.message) || "Chưa thể ghi nhận yêu cầu.", "error");
                        confirmBtn.disabled = false;
                        cancelBtn.disabled = false;
                        return;
                    }
                    state.portalLeadSubmitted = true;
                    state.activeBubble = null;
                    setStatusEl(statusEl, "✓ Đã ghi nhận yêu cầu thành công", "ok");
                    appendTextBubble("assistant", "Trợ lý AI", res.message);
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi kết nối máy chủ.", "error");
                    confirmBtn.disabled = false;
                    cancelBtn.disabled = false;
                } finally {
                    state.busy = false;
                }
            });
        }

        function formatVnd(amount) {
            const n = Math.round(Number(amount || 0));
            if (n <= 0) return "Miễn phí";
            return n.toLocaleString("vi-VN") + " đ";
        }

        function showPaymentQrBubble(res) {
            const wrap = createAiBubbleContainer(res.message || "Thông tin đặt vé của bạn:");
            const card = document.createElement("div");
            card.className = "cdpy-qr-card";

            if (!res.is_free && res.payment) {
                const p = res.payment;
                if (p.provider === "payos") {
                    const badge = document.createElement("div");
                    badge.style.cssText =
                        "display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;background:#ecfdf5;border:1px solid #6ee7b7;color:#047857;font-size:11px;font-weight:700;margin:0 auto 4px;";
                    badge.textContent = "✓ QR payOS trực tiếp — quét ngay bên dưới";
                    card.appendChild(badge);
                }
                const qrImg = document.createElement("img");
                qrImg.className = "cdpy-qr-img";
                qrImg.style.maxWidth = "190px";
                qrImg.style.margin = "0 auto";
                qrImg.src = p.qr_url;
                qrImg.alt = "Mã QR thanh toán VietQR " + p.transfer_content;
                card.appendChild(qrImg);

                const meta = document.createElement("div");
                meta.className = "cdpy-qr-meta";
                const rows = [
                    ["Hạng vé", res.ticket_name + " × " + res.quantity],
                ];
                if (res.discount_code && Number(res.discount_amount || 0) > 0) {
                    rows.push(["Tạm tính", formatVnd(res.subtotal_amount)]);
                    rows.push(["Mã giảm giá", res.discount_code + " (-" + formatVnd(res.discount_amount) + ")"]);
                }
                rows.push(
                    ["Số tiền", formatVnd(p.amount)],
                    ["Ngân hàng", p.bank_id],
                    ["Số tài khoản", p.account_no],
                    ["Chủ TK", p.account_name],
                    ["Nội dung CK", p.transfer_content]
                );
                for (const pair of rows) {
                    const r = document.createElement("div");
                    r.className = "cdpy-qr-meta-row";
                    const lbl = document.createElement("span");
                    lbl.textContent = pair[0];
                    const val = document.createElement("strong");
                    val.textContent = pair[1];
                    r.appendChild(lbl);
                    r.appendChild(val);
                    meta.appendChild(r);
                }
                card.appendChild(meta);

                if (p.provider === "payos" && p.order_code) {
                    const pollStatus = document.createElement("div");
                    pollStatus.className = "cdpy-inbubble-status";
                    pollStatus.textContent = "⏳ Đang chờ hệ thống PayOS xác nhận thanh toán...";
                    card.appendChild(pollStatus);

                    let pollCount = 0;
                    const pollTimer = window.setInterval(async function () {
                        pollCount += 1;
                        if (pollCount > 90) {
                            window.clearInterval(pollTimer);
                            pollStatus.textContent = "Hết thời gian chờ tự động. Bạn vẫn có thể chuyển khoản, hệ thống sẽ đối soát.";
                            return;
                        }
                        try {
                            const uuid = await ensureChannelUuid();
                            const st = await jsonRpc("/cdpy_crm_automation/payos/status", {
                                channel_uuid: uuid,
                                order_code: p.order_code,
                            });
                            if (st && st.status === "PAID") {
                                window.clearInterval(pollTimer);
                                pollStatus.className = "cdpy-inbubble-status is-ok";
                                pollStatus.textContent =
                                    "✅ Đã thanh toán thành công (" +
                                    formatVnd(st.amount_paid) +
                                    ")! Mã: " +
                                    st.ref_code;
                            } else if (st && st.status === "CANCELLED") {
                                window.clearInterval(pollTimer);
                                pollStatus.className = "cdpy-inbubble-status is-error";
                                pollStatus.textContent = "Đơn thanh toán đã bị hủy.";
                            }
                        } catch (_err) {
                            // Keep polling silently on transient network glitches.
                        }
                    }, 4000);
                }

                if (p.is_demo) {
                    const note = document.createElement("div");
                    note.className = "cdpy-qr-demo-note";
                    note.textContent =
                        "Lưu ý DEMO: Đây là tài khoản mẫu VietQR. Sau khi chuyển khoản thật, BTC sẽ đối soát và xác nhận vé qua email.";
                    card.appendChild(note);
                }
            } else {
                const meta = document.createElement("div");
                meta.className = "cdpy-qr-meta";
                const rows = [
                    ["Mã đăng ký", res.ref_code],
                    ["Hạng vé", res.ticket_name + " × " + res.quantity],
                    ["Tổng tiền", "Miễn phí"],
                ];
                for (const pair of rows) {
                    const r = document.createElement("div");
                    r.className = "cdpy-qr-meta-row";
                    const lbl = document.createElement("span");
                    lbl.textContent = pair[0];
                    const val = document.createElement("strong");
                    val.textContent = pair[1];
                    r.appendChild(lbl);
                    r.appendChild(val);
                    meta.appendChild(r);
                }
                card.appendChild(meta);
            }

            wrap.bubble.appendChild(card);
            scrollToBottom();
        }

        async function showTicketSelectionBubble() {
            if (hasActiveBubble()) {
                scrollToBottom();
                return;
            }
            const loadingRow = appendTextBubble("assistant", "Trợ lý AI", "Đang tải danh sách hạng vé của sự kiện...");
            let data;
            try {
                const uuid = await ensureChannelUuid();
                data = await jsonRpc("/cdpy_crm_automation/event/tickets", { channel_uuid: uuid });
            } catch (err) {
                loadingRow.remove();
                appendTextBubble("assistant", "Hệ thống", "Chưa tải được danh sách vé: " + (err.message || err));
                return;
            }
            loadingRow.remove();

            const tickets = (data && data.tickets) || [];
            if (!tickets.length) {
                if (isPortalVerified) {
                    showPortalConfirmBubble();
                } else {
                    appendTextBubble("assistant", "Trợ lý AI", "Sự kiện này hiện chưa mở hạng vé công khai. CSKH sẽ hỗ trợ bạn sớm nhé!");
                }
                return;
            }

            const introMsg = isPortalVerified
                ? "Xin chào " +
                  (portalPartner.name || portalPartner.email) +
                  "! Bạn chọn hạng vé và số lượng ngay bên dưới để lấy mã thanh toán nhé:"
                : "Email đã được xác thực! Bạn chọn hạng vé và số lượng ngay bên dưới để lấy mã thanh toán nhé:";
            const wrap = createAiBubbleContainer(introMsg);
            state.activeBubble = wrap.row;

            const fields = document.createElement("div");
            fields.className = "cdpy-inbubble-fields";

            const prev = data && data.previous_orders;
            if (prev && prev.has_previous_orders) {
                const notice = document.createElement("div");
                notice.className = "cdpy-prev-orders-notice";
                const parts = [];
                if (prev.paid_count > 0) {
                    parts.push(prev.paid_count + " đơn đã thanh toán (" + prev.total_tickets + " vé)");
                }
                if (prev.pending_count > 0) {
                    parts.push(prev.pending_count + " đơn chờ thanh toán");
                }
                notice.textContent = "ℹ️ Bạn đã có lịch sử mua vé sự kiện này: " + parts.join(" · ");
                fields.appendChild(notice);
            }

            const selectEl = document.createElement("select");
            selectEl.className = "cdpy-ticket-select";
            let firstAvailableId = null;
            for (const t of tickets) {
                const opt = document.createElement("option");
                opt.value = String(t.id);
                const availText = t.is_sold_out
                    ? "Hết vé"
                    : t.unlimited
                    ? "Còn vé"
                    : "Còn " + t.seats_available;
                opt.textContent = t.name + " — " + formatVnd(t.price) + " (" + availText + ")";
                if (t.is_sold_out) {
                    opt.disabled = true;
                } else if (firstAvailableId === null) {
                    firstAvailableId = t.id;
                }
                selectEl.appendChild(opt);
            }
            if (firstAvailableId !== null) {
                selectEl.value = String(firstAvailableId);
            }

            const qtyRow = document.createElement("div");
            qtyRow.className = "cdpy-ticket-qty-row";
            const qtyLabel = document.createElement("span");
            qtyLabel.textContent = "Số lượng vé:";
            const stepper = document.createElement("div");
            stepper.className = "cdpy-qty-stepper";
            const minusBtn = document.createElement("button");
            minusBtn.type = "button";
            minusBtn.className = "cdpy-qty-btn";
            minusBtn.textContent = "−";
            const qtyVal = document.createElement("span");
            qtyVal.className = "cdpy-qty-val";
            qtyVal.textContent = "1";
            const plusBtn = document.createElement("button");
            plusBtn.type = "button";
            plusBtn.className = "cdpy-qty-btn";
            plusBtn.textContent = "+";
            stepper.appendChild(minusBtn);
            stepper.appendChild(qtyVal);
            stepper.appendChild(plusBtn);
            qtyRow.appendChild(qtyLabel);
            qtyRow.appendChild(stepper);

            const discountRow = document.createElement("div");
            discountRow.className = "cdpy-discount-row";
            const discountInput = document.createElement("input");
            discountInput.type = "text";
            discountInput.className = "cdpy-discount-input";
            discountInput.placeholder = "Mã giảm giá (nếu có)";
            discountInput.maxLength = 40;
            discountInput.autocomplete = "off";
            const discountBtn = document.createElement("button");
            discountBtn.type = "button";
            discountBtn.className = "cdpy-discount-btn";
            discountBtn.textContent = "Áp dụng";
            discountRow.appendChild(discountInput);
            discountRow.appendChild(discountBtn);

            const discountStatusEl = document.createElement("div");
            discountStatusEl.className = "cdpy-discount-status";

            const discountSummaryRow = document.createElement("div");
            discountSummaryRow.className = "cdpy-ticket-discount-line";
            discountSummaryRow.style.display = "none";
            const discountSummaryLbl = document.createElement("span");
            const discountSummaryVal = document.createElement("span");
            discountSummaryRow.appendChild(discountSummaryLbl);
            discountSummaryRow.appendChild(discountSummaryVal);

            const totalRow = document.createElement("div");
            totalRow.className = "cdpy-ticket-total";
            const totalLbl = document.createElement("span");
            totalLbl.textContent = "Tổng thanh toán:";
            const totalVal = document.createElement("span");
            totalRow.appendChild(totalLbl);
            totalRow.appendChild(totalVal);

            let qty = 1;
            let appliedDiscount = null; // { code, discount_amount, final_amount, message }

            function clearAppliedDiscount(msg, cls) {
                appliedDiscount = null;
                discountBtn.textContent = "Áp dụng";
                discountInput.disabled = false;
                discountSummaryRow.style.display = "none";
                discountStatusEl.className = cls ? "cdpy-discount-status " + cls : "cdpy-discount-status";
                discountStatusEl.textContent = msg || "";
            }

            function getSelectedTicket() {
                const tid = parseInt(selectEl.value, 10);
                return tickets.find(function (t) { return t.id === tid; }) || tickets[0];
            }
            function syncTotal() {
                const t = getSelectedTicket();
                const maxQty = t.unlimited ? 10 : Math.min(10, Math.max(1, t.seats_available));
                if (qty > maxQty) qty = maxQty;
                if (qty < 1) qty = 1;
                qtyVal.textContent = String(qty);
                minusBtn.disabled = qty <= 1;
                plusBtn.disabled = qty >= maxQty;
                const subtotal = Math.round((t.price || 0) * qty);
                if (appliedDiscount && appliedDiscount.code) {
                    const finalAmt = Math.max(0, subtotal - Number(appliedDiscount.discount_amount || 0));
                    discountSummaryRow.style.display = "flex";
                    discountSummaryLbl.textContent = "Giảm (" + appliedDiscount.code + "):";
                    discountSummaryVal.textContent = "-" + formatVnd(appliedDiscount.discount_amount);
                    totalVal.textContent = formatVnd(finalAmt);
                } else {
                    discountSummaryRow.style.display = "none";
                    totalVal.textContent = formatVnd(subtotal);
                }
            }

            async function revalidateAppliedDiscount() {
                if (!appliedDiscount || !appliedDiscount.code) return;
                try {
                    const uuid = await ensureChannelUuid();
                    const chk = await jsonRpc("/cdpy_crm_automation/discount/check", {
                        channel_uuid: uuid,
                        ticket_id: parseInt(selectEl.value, 10),
                        quantity: qty,
                        code: appliedDiscount.code,
                    });
                    if (!chk || !chk.ok) {
                        clearAppliedDiscount((chk && chk.message) || "Mã không còn phù hợp với đơn hàng.", "is-error");
                    } else {
                        appliedDiscount = chk;
                        discountStatusEl.className = "cdpy-discount-status is-ok";
                        discountStatusEl.textContent = "✓ " + chk.message;
                    }
                } catch (_err) {
                    // Keep last state; server will always re-validate on reserve.
                }
                syncTotal();
            }

            discountBtn.addEventListener("click", async function () {
                if (appliedDiscount) {
                    discountInput.value = "";
                    clearAppliedDiscount("", "");
                    syncTotal();
                    return;
                }
                const rawCode = (discountInput.value || "").trim().toUpperCase();
                if (!rawCode) {
                    clearAppliedDiscount("Vui lòng nhập mã giảm giá.", "is-error");
                    discountInput.focus();
                    return;
                }
                discountInput.value = rawCode;
                discountBtn.disabled = true;
                discountStatusEl.className = "cdpy-discount-status";
                discountStatusEl.textContent = "Đang kiểm tra mã...";
                try {
                    const uuid = await ensureChannelUuid();
                    const chk = await jsonRpc("/cdpy_crm_automation/discount/check", {
                        channel_uuid: uuid,
                        ticket_id: parseInt(selectEl.value, 10),
                        quantity: qty,
                        code: rawCode,
                    });
                    if (!chk || !chk.ok) {
                        clearAppliedDiscount((chk && chk.message) || "Mã giảm giá không hợp lệ.", "is-error");
                        syncTotal();
                        return;
                    }
                    appliedDiscount = chk;
                    discountInput.disabled = true;
                    discountBtn.textContent = "Bỏ mã";
                    discountStatusEl.className = "cdpy-discount-status is-ok";
                    discountStatusEl.textContent = "✓ " + chk.message;
                    syncTotal();
                } catch (err) {
                    clearAppliedDiscount(err.message || "Lỗi kiểm tra mã giảm giá.", "is-error");
                } finally {
                    discountBtn.disabled = false;
                }
            });

            discountInput.addEventListener("keydown", function (ev) {
                if (ev.key === "Enter") {
                    ev.preventDefault();
                    discountBtn.click();
                }
            });

            minusBtn.addEventListener("click", function () { qty -= 1; syncTotal(); revalidateAppliedDiscount(); });
            plusBtn.addEventListener("click", function () { qty += 1; syncTotal(); revalidateAppliedDiscount(); });
            selectEl.addEventListener("change", function () { syncTotal(); revalidateAppliedDiscount(); });
            syncTotal();

            fields.appendChild(selectEl);
            fields.appendChild(qtyRow);
            fields.appendChild(discountRow);
            fields.appendChild(discountStatusEl);
            fields.appendChild(discountSummaryRow);
            fields.appendChild(totalRow);

            const actions = document.createElement("div");
            actions.className = "cdpy-inbubble-actions";
            const confirmBtn = document.createElement("button");
            confirmBtn.type = "button";
            confirmBtn.className = "cdpy-inbubble-primary";
            confirmBtn.textContent = "Xác nhận & lấy mã thanh toán";
            confirmBtn.disabled = firstAvailableId === null;

            const cancelBtn = document.createElement("button");
            cancelBtn.type = "button";
            cancelBtn.className = "cdpy-inbubble-secondary";
            cancelBtn.textContent = "Để sau";

            actions.appendChild(confirmBtn);
            actions.appendChild(cancelBtn);

            const statusEl = document.createElement("div");
            statusEl.className = "cdpy-inbubble-status";

            wrap.bubble.appendChild(fields);
            wrap.bubble.appendChild(actions);
            wrap.bubble.appendChild(statusEl);
            scrollToBottom();

            cancelBtn.addEventListener("click", function () {
                selectEl.disabled = true;
                minusBtn.disabled = true;
                plusBtn.disabled = true;
                confirmBtn.disabled = true;
                cancelBtn.disabled = true;
                state.activeBubble = null;
                setStatusEl(statusEl, "Đã đóng. Bạn cứ hỏi thông tin sự kiện tiếp nhé!", "");
            });

            confirmBtn.addEventListener("click", async function () {
                if (state.busy) return;
                state.busy = true;
                confirmBtn.disabled = true;
                cancelBtn.disabled = true;
                selectEl.disabled = true;
                minusBtn.disabled = true;
                plusBtn.disabled = true;
                discountInput.disabled = true;
                discountBtn.disabled = true;
                setStatusEl(statusEl, "Đang tạo mã thanh toán...", "");
                try {
                    const uuid = await ensureChannelUuid();
                    const res = await jsonRpc("/cdpy_crm_automation/ticket/reserve", {
                        channel_uuid: uuid,
                        ticket_id: parseInt(selectEl.value, 10),
                        quantity: qty,
                        discount_code: appliedDiscount ? appliedDiscount.code : "",
                    });
                    if (!res || !res.ok) {
                        setStatusEl(statusEl, (res && res.message) || "Chưa thể tạo mã thanh toán.", "error");
                        confirmBtn.disabled = false;
                        cancelBtn.disabled = false;
                        selectEl.disabled = false;
                        discountBtn.disabled = false;
                        discountInput.disabled = !!appliedDiscount;
                        syncTotal();
                        return;
                    }
                    state.activeBubble = null;
                    setStatusEl(statusEl, "✓ Đã ghi nhận đơn giữ vé", "ok");
                    showPaymentQrBubble(res);
                } catch (err) {
                    setStatusEl(statusEl, err.message || "Lỗi kết nối máy chủ.", "error");
                    confirmBtn.disabled = false;
                    cancelBtn.disabled = false;
                    selectEl.disabled = false;
                    discountBtn.disabled = false;
                    discountInput.disabled = !!appliedDiscount;
                    syncTotal();
                } finally {
                    state.busy = false;
                }
            });
        }

        function showContactFormBubble() {
            if (isPortalVerified || state.verified) {
                showTicketSelectionBubble();
                return;
            }
            if (hasActiveBubble()) {
                scrollToBottom();
                return;
            }

            const wrap = createAiBubbleContainer(
                "Dạ để đăng ký / mua vé, bạn điền nhanh thông tin ngay trong khung này để nhận mã OTP xác thực nhé:"
            );
            state.activeBubble = wrap.row;

            const fields = document.createElement("div");
            fields.className = "cdpy-inbubble-fields";

            function makeFieldErr() {
                const el = document.createElement("div");
                el.className = "cdpy-inbubble-field-err";
                el.style.display = "none";
                return el;
            }

            const nameErr = makeFieldErr();
            const emailErr = makeFieldErr();
            const phoneErr = makeFieldErr();

            const nameEl = document.createElement("input");
            nameEl.type = "text";
            nameEl.className = "cdpy-inbubble-input";
            nameEl.maxLength = 120;
            nameEl.placeholder = "Họ và tên";

            const emailEl = document.createElement("input");
            emailEl.type = "email";
            emailEl.className = "cdpy-inbubble-input";
            emailEl.maxLength = 254;
            emailEl.placeholder = "Email thật để nhận mã OTP";

            const phoneEl = document.createElement("input");
            phoneEl.type = "tel";
            phoneEl.className = "cdpy-inbubble-input";
            phoneEl.maxLength = 12;
            phoneEl.inputMode = "tel";
            phoneEl.placeholder = "Số điện thoại VN (09... — tùy chọn)";

            fields.appendChild(nameEl);
            fields.appendChild(nameErr);
            fields.appendChild(emailEl);
            fields.appendChild(emailErr);
            fields.appendChild(phoneEl);
            fields.appendChild(phoneErr);

            const actions = document.createElement("div");
            actions.className = "cdpy-inbubble-actions";
            const sendBtn = document.createElement("button");
            sendBtn.type = "button";
            sendBtn.className = "cdpy-inbubble-primary";
            sendBtn.textContent = "Gửi mã OTP";
            sendBtn.disabled = true;

            function setFieldState(inputEl, errEl, message, isValidValue) {
                if (message) {
                    inputEl.classList.add("is-invalid");
                    inputEl.classList.remove("is-valid");
                    errEl.textContent = message;
                    errEl.style.display = "";
                } else {
                    inputEl.classList.remove("is-invalid");
                    inputEl.classList.toggle("is-valid", !!isValidValue);
                    errEl.textContent = "";
                    errEl.style.display = "none";
                }
            }

            function validateAllFields(showEmptyErrors) {
                const name = sanitizeName(nameEl.value).trim();
                const email = sanitizeEmail(emailEl.value);
                const phone = sanitizePhone(phoneEl.value);

                let nameOk = name.length >= 2;
                if (nameEl.value.length > 0 || showEmptyErrors) {
                    setFieldState(
                        nameEl,
                        nameErr,
                        nameOk ? "" : "Họ và tên phải có ít nhất 2 chữ cái.",
                        nameOk
                    );
                } else {
                    setFieldState(nameEl, nameErr, "", false);
                }

                let emailOk = isValidEmail(email);
                if (emailEl.value.length > 0 || showEmptyErrors) {
                    setFieldState(
                        emailEl,
                        emailErr,
                        emailOk ? "" : "Email chưa đúng định dạng (vd: ten@gmail.com).",
                        emailOk
                    );
                } else {
                    setFieldState(emailEl, emailErr, "", false);
                }

                let phoneOk = true;
                if (phone.length > 0) {
                    if (!phone.startsWith("0") && !phone.startsWith("+84")) {
                        phoneOk = false;
                        setFieldState(phoneEl, phoneErr, "SĐT phải bắt đầu bằng 0 hoặc +84.", false);
                    } else if (!isValidPhone(phone)) {
                        phoneOk = false;
                        setFieldState(phoneEl, phoneErr, "SĐT Việt Nam phải gồm 9–11 chữ số.", false);
                    } else {
                        setFieldState(phoneEl, phoneErr, "", true);
                    }
                } else {
                    setFieldState(phoneEl, phoneErr, "", false);
                }

                const allOk = nameOk && emailOk && phoneOk;
                if (!state.busy) {
                    sendBtn.disabled = !allOk;
                }
                return allOk;
            }

            nameEl.addEventListener("input", function () {
                const clean = sanitizeName(nameEl.value);
                if (nameEl.value !== clean) nameEl.value = clean;
                validateAllFields(false);
            });
            emailEl.addEventListener("input", function () {
                const clean = sanitizeEmail(emailEl.value);
                if (emailEl.value !== clean) emailEl.value = clean;
                validateAllFields(false);
            });
            phoneEl.addEventListener("input", function () {
                const clean = sanitizePhone(phoneEl.value);
                if (phoneEl.value !== clean) phoneEl.value = clean;
                validateAllFields(false);
            });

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

        // Typing buy intent ("mua vé", "đặt vé", "đăng ký"...) drops the inline form or ticket bubble naturally.
        chatForm.addEventListener(
            "submit",
            function () {
                if (hasActiveBubble()) return;
                const val = (chatInput.value || "").trim();
                if (hasBuyIntent(val)) {
                    window.setTimeout(function () {
                        if (isPortalVerified || state.verified) {
                            showTicketSelectionBubble();
                        } else {
                            showContactFormBubble();
                        }
                    }, 900);
                }
            },
            true
        );

        buyBtn.addEventListener("click", function () {
            if (!hasActiveBubble()) {
                appendTextBubble("user", "Bạn", "Mua vé / Nhận tư vấn qua email");
            }
            showContactFormBubble();
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initInBubbleOtp);
    } else {
        initInBubbleOtp();
    }
})();
