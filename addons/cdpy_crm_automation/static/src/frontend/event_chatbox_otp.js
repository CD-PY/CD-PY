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

    const BUY_EXCLUDE_KEYWORDS = [
        "đổi vé",
        "doi ve",
        "hoàn vé",
        "hoan ve",
        "hủy vé",
        "huy ve",
        "hoàn tiền",
        "hoan tien",
        "khiếu nại",
        "khieu nai",
        "gặp cskh",
        "gap cskh",
        "gặp nhân viên",
        "gap nhan vien",
        "chính sách",
        "chinh sach",
        "thanh toán",
        "thanh toan",
        "ngoại tệ",
        "ngoai te",
        "nhân dân tệ",
        "nhan dan te",
        "còn bao nhiêu",
        "con bao nhieu",
        "giá vé",
        "gia ve",
    ];

    const BUY_INTENT_FLEX_RE =
        /\b(?:mua|dat|book|buy|dang\s*ky)\b(?:\s+\S+){0,4}?\s+\b(?:ve|cho|ticket)\b/i;

    function hasBuyIntent(text) {
        const low = String(text || "").trim().toLowerCase();
        if (!low) return false;
        if (
            BUY_EXCLUDE_KEYWORDS.some(function (ex) {
                return low.includes(ex);
            })
        ) {
            return false;
        }
        if (
            BUY_INTENT_KEYWORDS.some(function (kw) {
                return low.includes(kw);
            })
        ) {
            return true;
        }
        return BUY_INTENT_FLEX_RE.test(stripAccents(low));
    }

    function extractRequestedTicketQty(text) {
        const raw = String(text || "");
        const beforeMatches = [];
        const beforeRe = /(?:^|[^\w.,])(\d{1,9})\s*(?:vé|ve|chỗ|cho)(?=$|[^\wÀ-ỹ])/gi;
        let m;
        while ((m = beforeRe.exec(raw)) !== null) {
            beforeMatches.push(parseInt(m[1], 10));
        }
        if (beforeMatches.length === 1 && beforeMatches[0] > 0) {
            return beforeMatches[0];
        }
        if (beforeMatches.length > 1) {
            return null;
        }
        const afterMatches = [];
        const afterRe =
            /(?:^|[^\wÀ-ỹ])(?:vé|ve)\s+(?:(?:vip|tiêu\s*chuẩn|tieu\s*chuan|thường|thuong)\s+)?(\d{1,9})(?!\s*(?:k|đ|d|vnd|vnđ|\.000|,000)\b)(?=$|[^\wÀ-ỹ])/gi;
        while ((m = afterRe.exec(raw)) !== null) {
            afterMatches.push(parseInt(m[1], 10));
        }
        if (afterMatches.length === 1 && afterMatches[0] > 0) {
            return afterMatches[0];
        }
        return null;
    }

    function stripAccents(str) {
        return String(str || "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .replace(/đ/g, "d")
            .replace(/Đ/g, "D")
            .toLowerCase();
    }

    function escapeRegExp(str) {
        return String(str || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function matchTicketFromText(text, tickets) {
        const norm = stripAccents(text);
        if (!norm || !tickets || !tickets.length) return null;
        let bestTicket = null;
        let bestScore = 0;

        for (const t of tickets) {
            const fullNorm = stripAccents(t.name || "").trim();
            if (!fullNorm) continue;
            const candidates = [fullNorm];
            const withoutVe = fullNorm.replace(/^ve\s+/, "").trim();
            if (withoutVe && withoutVe !== fullNorm) {
                candidates.push(withoutVe);
            }
            if (withoutVe.includes("tieu chuan") || withoutVe.includes("thuong")) {
                candidates.push("tieu chuan", "thuong", "ve thuong", "pho thong", "standard");
            }
            if (withoutVe.includes("vip")) {
                candidates.push("vip");
            }
            if (withoutVe.includes("early bird")) {
                candidates.push("early bird", "earlybird");
            }
            for (const cand of candidates) {
                if (!cand || cand.length < 2) continue;
                const re = new RegExp("(?:^|[^a-z0-9])" + escapeRegExp(cand) + "(?:$|[^a-z0-9])", "i");
                if (re.test(norm) && cand.length > bestScore) {
                    bestScore = cand.length;
                    bestTicket = t;
                }
            }
        }
        return bestTicket;
    }

    const VN_NUMBER_WORDS = {
        mot: 1,
        hai: 2,
        ba: 3,
        bon: 4,
        tu: 4,
        nam: 5,
        sau: 6,
        bay: 7,
        tam: 8,
        chin: 9,
        muoi: 10,
    };

    function extractQtyForDraft(text, inQtyStep) {
        const direct = extractRequestedTicketQty(text);
        if (direct) return direct;
        if (!inQtyStep) return null;
        const trimmed = stripAccents(text).trim();
        const plainNum = trimmed.match(
            /^(?:(?:mua|dat|chon|lay|doi|chuyen|sua|thay|giam|tang)(?:\s+(?:thanh|sang|xuong|len|lai))?)?\s*(\d{1,9})(?:\s*(?:ve|cho|cai|chiec))?$/
        );
        if (plainNum) {
            const n = parseInt(plainNum[1], 10);
            return n > 0 ? n : null;
        }
        for (const word in VN_NUMBER_WORDS) {
            const re = new RegExp("^(?:mua|dat|chon|lay)?\\s*" + word + "(?:\\s*(?:ve|cho|cai|chiec))?$");
            if (re.test(trimmed)) {
                return VN_NUMBER_WORDS[word];
            }
        }
        return null;
    }

    function extractDiscountFromText(text, inDiscountStep) {
        const raw = String(text || "").trim();
        const norm = stripAccents(raw).replace(/[.,!?]+$/g, "").trim();
        if (!norm) return null;

        const skipWords = [
            "khong",
            "ko",
            "k",
            "khong co",
            "ko co",
            "k co",
            "khong dung",
            "ko dung",
            "khong can",
            "bo qua",
            "skip",
            "no",
            "none",
            "khong ap ma",
            "khong co ma",
        ];
        if (inDiscountStep && skipWords.includes(norm)) {
            return { skip: true };
        }
        if (
            !inDiscountStep &&
            /(?:^|[^a-z])(?:khong\s+co\s+ma|khong\s+dung\s+ma|khong\s+ma|bo\s+ma|xoa\s+ma)(?:$|[^a-z])/i.test(norm)
        ) {
            return { skip: true };
        }

        const explicit = raw.match(
            /(?:mã|ma|code|voucher|coupon)\s*(?:giảm\s*giá|giam\s*gia)?\s*[:\-]?\s*([A-Za-z0-9_-]{2,40})\b/i
        );
        if (explicit && explicit[1]) {
            const candidate = explicit[1].toUpperCase();
            if (!["GIAM", "GIA", "VOUCHER", "COUPON", "KHONG", "NAO"].includes(candidate)) {
                return { code: candidate };
            }
        }

        if (inDiscountStep) {
            const cleaned = raw
                .replace(/^(?:áp\s*dụng|ap\s*dung|dùng|dung|nhập|nhap|mã|ma|code)\s+/i, "")
                .trim();
            if (/^[A-Za-z0-9_-]{2,40}$/.test(cleaned)) {
                return { code: cleaned.toUpperCase() };
            }
        }
        return null;
    }

    function isDraftCancelIntent(text) {
        const norm = stripAccents(text).replace(/[.,!?]+$/g, "").trim();
        return [
            "huy",
            "thoi",
            "bo",
            "huy chon ve",
            "khong mua nua",
            "ko mua nua",
            "cancel",
            "dung lai",
        ].includes(norm);
    }

    function isDraftBypassToAiIntent(text) {
        const norm = stripAccents(text);
        if (
            norm.includes("gap cskh") ||
            norm.includes("gap nhan vien") ||
            norm.includes("khieu nai") ||
            norm.includes("khong hai long") ||
            norm.includes("hoan tien")
        ) {
            return true;
        }
        return false;
    }

    const ACTIVE_FORM_MODIFY_VERB_RE =
        /\b(?:doi|chuyen|sua|thay|chon\s+lai|cap\s+nhat|ap\s*ma|dung\s*ma|them\s*ma|bo\s*ma|xoa\s*ma|giam\s*xuong|tang\s*len)\b/i;

    function isActiveFormModifyIntent(text, tickets) {
        const norm = stripAccents(text);
        if (!norm) return false;
        if (
            norm.includes("hoan tien") ||
            norm.includes("hoan ve") ||
            norm.includes("chinh sach") ||
            norm.includes("da mua") ||
            norm.includes("khieu nai") ||
            norm.includes("gap cskh")
        ) {
            return false;
        }
        if (!ACTIVE_FORM_MODIFY_VERB_RE.test(norm)) {
            return false;
        }
        return Boolean(
            matchTicketFromText(text, tickets) ||
                extractQtyForDraft(text, true) !== null ||
                extractDiscountFromText(text, false)
        );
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
            dismissActiveTicketForm: null,
            activeTicketFormApi: null,
            ticketDraft: null,
            busy: false,
            contact: { name: "", email: "", phone: "" },
            pendingSelection: null,
            resendTimer: null,
        };

        function hasActiveBubble() {
            if (state.activeBubble && !state.activeBubble.isConnected) {
                state.activeBubble = null;
                state.dismissActiveTicketForm = null;
                state.activeTicketFormApi = null;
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
            throw new Error("Chưa thể kết nối khung chat lúc này. Vui lòng tải lại trang và thử lại.");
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
            verifyBtn.textContent = state.pendingSelection ? "Xác nhận OTP & lấy mã QR" : "Xác nhận OTP";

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
                state.pendingSelection = null;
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
                    const sel = state.pendingSelection;
                    const needSummary = sel
                        ? "Mua vé " +
                          sel.ticketName +
                          " × " +
                          sel.quantity +
                          (sel.discountCode ? " (Mã " + sel.discountCode + ")" : "")
                        : "Đăng ký mua vé / nhận tư vấn qua chatbox /event";
                    const res = await jsonRpc("/cdpy_crm_automation/otp/verify", {
                        channel_uuid: uuid,
                        email: state.contact.email,
                        otp_code: otp,
                        contact_name: state.contact.name,
                        phone: state.contact.phone,
                        need_text: needSummary,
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
                    setStatusEl(statusEl, "✓ Đã xác thực thành công", "ok");
                    if (sel) {
                        state.pendingSelection = null;
                        appendTextBubble(
                            "assistant",
                            "Trợ lý AI",
                            "✓ Email đã xác thực thành công! Đang tạo mã QR thanh toán cho đơn của bạn..."
                        );
                        window.setTimeout(function () {
                            reserveSelectedTicket(sel);
                        }, 200);
                    } else {
                        appendTextBubble("assistant", "Trợ lý AI", res.message);
                        window.setTimeout(showTicketSelectionBubble, 300);
                    }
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
                                    st.ref_code +
                                    (st.email_sent
                                        ? " · Đã gửi vé điện tử tới " + (st.email_masked || "email của bạn") + "."
                                        : "");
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
                if (res.email_sent) {
                    rows.push(["Email vé điện tử", "Đã gửi tới " + (res.email_masked || "hộp thư của bạn")]);
                }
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

        async function reserveSelectedTicket(selection) {
            if (!selection || !selection.ticketId) {
                showTicketSelectionBubble();
                return;
            }
            const loadingRow = appendTextBubble("assistant", "Trợ lý AI", "Đang khởi tạo mã thanh toán VietQR...");
            try {
                const uuid = await ensureChannelUuid();
                const res = await jsonRpc("/cdpy_crm_automation/ticket/reserve", {
                    channel_uuid: uuid,
                    ticket_id: selection.ticketId,
                    quantity: selection.quantity || 1,
                    discount_code: selection.discountCode || "",
                });
                loadingRow.remove();
                if (!res || !res.ok) {
                    appendTextBubble(
                        "assistant",
                        "Trợ lý AI",
                        (res && res.message) || "Chưa thể tạo mã thanh toán. Bạn vui lòng chọn lại hạng vé bên dưới nhé!"
                    );
                    showTicketSelectionBubble();
                    return;
                }
                showPaymentQrBubble(res);
            } catch (err) {
                loadingRow.remove();
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Không thể tạo mã thanh toán: " + (err.message || err)
                );
                showTicketSelectionBubble();
            }
        }

        async function showTicketSelectionBubble(opts) {
            const options = opts || {};
            if (hasActiveBubble()) {
                if (state.dismissActiveTicketForm) {
                    state.dismissActiveTicketForm("Đã chuyển sang lựa chọn mới bên dưới.");
                } else {
                    scrollToBottom();
                    return;
                }
            }
            let data = options.prefetchedData || null;
            if (!data) {
                const loadingRow = appendTextBubble("assistant", "Trợ lý AI", "Đang tải danh sách hạng vé của sự kiện...");
                try {
                    const uuid = await ensureChannelUuid();
                    data = await jsonRpc("/cdpy_crm_automation/event/tickets", { channel_uuid: uuid });
                } catch (err) {
                    loadingRow.remove();
                    appendTextBubble("assistant", "Hệ thống", "Chưa tải được danh sách vé: " + (err.message || err));
                    return;
                }
                loadingRow.remove();
            }

            const tickets = (data && data.tickets) || [];
            if (!tickets.length) {
                if (isPortalVerified) {
                    showPortalConfirmBubble();
                } else if (!state.verified) {
                    showContactFormBubble();
                } else {
                    appendTextBubble("assistant", "Trợ lý AI", "Sự kiện này hiện chưa mở hạng vé công khai. CSKH sẽ hỗ trợ bạn sớm nhé!");
                }
                return;
            }

            const alreadyVerified = isPortalVerified || state.verified;
            const introMsg = options.fromGuidedChat
                ? alreadyVerified
                    ? "Mình đã điền sẵn đầy đủ thông tin vé bạn vừa chọn vào form bên dưới — bạn kiểm tra lại rồi bấm 'Xác nhận & lấy mã thanh toán' để nhận mã QR ngay nhé:"
                    : "Mình đã điền sẵn đầy đủ thông tin vé bạn vừa chọn vào form bên dưới — bạn kiểm tra lại rồi bấm 'Tiếp tục nhập Email & xác nhận' để xác thực OTP và quét mã QR nhé:"
                : isPortalVerified
                ? "Xin chào " +
                  (portalPartner.name || portalPartner.email) +
                  "! Bạn chọn hạng vé, số lượng và nhập mã giảm giá (nếu có) ngay bên dưới để lấy mã thanh toán nhé:"
                : alreadyVerified
                ? "Bạn chọn hạng vé, số lượng và nhập mã giảm giá (nếu có) ngay bên dưới để lấy mã thanh toán nhé:"
                : "Dạ để mua vé, bạn chọn loại vé, số lượng và nhập mã giảm giá (nếu có) trước, sau đó nhập email xác nhận OTP là lấy được mã QR thanh toán ngay nhé:";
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
            let matchedHintId = options.prefillTicketId || null;
            const hintTicket = !matchedHintId && options.prefillText ? matchTicketFromText(options.prefillText, tickets) : null;
            if (hintTicket && !hintTicket.is_sold_out) {
                matchedHintId = hintTicket.id;
            }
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
            if (matchedHintId !== null) {
                selectEl.value = String(matchedHintId);
            } else if (firstAvailableId !== null) {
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

            let qty = options.prefillQty && options.prefillQty >= 1 && options.prefillQty <= 10 ? options.prefillQty : 1;
            let appliedDiscount =
                options.prefillDiscountCheck && options.prefillDiscountCheck.ok
                    ? options.prefillDiscountCheck
                    : null; // { code, discount_amount, final_amount, message }
            if (appliedDiscount && appliedDiscount.code) {
                discountInput.value = appliedDiscount.code;
                discountInput.disabled = true;
                discountBtn.textContent = "Bỏ mã";
                discountStatusEl.className = "cdpy-discount-status is-ok";
                discountStatusEl.textContent = "✓ " + appliedDiscount.message;
            }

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
            function computeFinalAmount() {
                const t = getSelectedTicket();
                const subtotal = Math.round((t.price || 0) * qty);
                if (appliedDiscount && appliedDiscount.code) {
                    return Math.max(0, subtotal - Number(appliedDiscount.discount_amount || 0));
                }
                return subtotal;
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
            confirmBtn.textContent = alreadyVerified
                ? "Xác nhận & lấy mã thanh toán"
                : "Tiếp tục nhập Email & xác nhận";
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

            function lockTicketForm(msg, kind) {
                selectEl.disabled = true;
                minusBtn.disabled = true;
                plusBtn.disabled = true;
                discountInput.disabled = true;
                discountBtn.disabled = true;
                confirmBtn.disabled = true;
                cancelBtn.disabled = true;
                state.activeBubble = null;
                state.dismissActiveTicketForm = null;
                state.activeTicketFormApi = null;
                setStatusEl(statusEl, msg, kind || "");
            }

            state.dismissActiveTicketForm = function (reason) {
                lockTicketForm(reason || "Đã chuyển sang lựa chọn mới bên dưới.", "");
            };

            state.activeTicketFormApi = {
                getSnapshot: function () {
                    return {
                        ticketData: data,
                        ticket: getSelectedTicket(),
                        quantity: qty,
                        appliedDiscount: appliedDiscount,
                    };
                },
                dismiss: function (reason) {
                    lockTicketForm(reason || "Đã chuyển sang lựa chọn mới bên dưới.", "");
                },
            };

            cancelBtn.addEventListener("click", function () {
                state.pendingSelection = null;
                lockTicketForm("Đã đóng. Bạn cứ hỏi thông tin sự kiện tiếp nhé!", "");
            });

            confirmBtn.addEventListener("click", async function () {
                if (state.busy) return;
                const selectedTicket = getSelectedTicket();
                const selection = {
                    ticketId: parseInt(selectEl.value, 10),
                    ticketName: selectedTicket ? selectedTicket.name : "Vé sự kiện",
                    quantity: qty,
                    unitPrice: selectedTicket ? Number(selectedTicket.price || 0) : 0,
                    discountCode: appliedDiscount ? appliedDiscount.code : "",
                    discountAmount: appliedDiscount ? Number(appliedDiscount.discount_amount || 0) : 0,
                    finalAmount: computeFinalAmount(),
                };

                // If guest hasn't verified email/OTP yet -> lock selection and move directly to Email + OTP step!
                if (!isPortalVerified && !state.verified) {
                    state.pendingSelection = selection;
                    lockTicketForm(
                        "✓ Đã chọn: " +
                            selection.ticketName +
                            " × " +
                            selection.quantity +
                            " (" +
                            formatVnd(selection.finalAmount) +
                            (selection.discountCode ? ", mã " + selection.discountCode : "") +
                            ")",
                        "ok"
                    );
                    showContactFormBubble();
                    return;
                }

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
                        ticket_id: selection.ticketId,
                        quantity: selection.quantity,
                        discount_code: selection.discountCode,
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
                    state.dismissActiveTicketForm = null;
                    state.activeTicketFormApi = null;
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
                if (state.pendingSelection) {
                    const sel = state.pendingSelection;
                    state.pendingSelection = null;
                    reserveSelectedTicket(sel);
                } else {
                    showTicketSelectionBubble();
                }
                return;
            }
            if (hasActiveBubble()) {
                scrollToBottom();
                return;
            }

            const introText = state.pendingSelection
                ? "Bước tiếp theo: bạn nhập Họ tên và Email để nhận mã OTP xác nhận, xong hệ thống sẽ hiện ngay mã QR thanh toán nhé:"
                : "Dạ để đăng ký / mua vé, bạn điền nhanh thông tin ngay trong khung này để nhận mã OTP xác thực nhé:";
            const wrap = createAiBubbleContainer(introText);
            state.activeBubble = wrap.row;

            const fields = document.createElement("div");
            fields.className = "cdpy-inbubble-fields";

            if (state.pendingSelection) {
                const s = state.pendingSelection;
                const summary = document.createElement("div");
                summary.className = "cdpy-prev-orders-notice";
                summary.textContent =
                    "🎫 Đơn đã chọn: " +
                    s.ticketName +
                    " × " +
                    s.quantity +
                    " · Thành tiền: " +
                    formatVnd(s.finalAmount) +
                    (s.discountCode ? " (Mã " + s.discountCode + ")" : "");
                fields.appendChild(summary);
            }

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
                state.pendingSelection = null;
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

        function formatTicketLines(tickets) {
            return (tickets || []).map(function (t) {
                if (t.is_sold_out) {
                    return "- " + t.name + ": Hết vé";
                }
                if (t.unlimited) {
                    return "- " + t.name + ": Không giới hạn";
                }
                return "- " + t.name + ": Tối đa " + t.seats_available + " vé";
            });
        }

        function formatTicketOptionList(tickets) {
            return (tickets || [])
                .filter(function (t) {
                    return !t.is_sold_out;
                })
                .map(function (t) {
                    const avail = t.unlimited ? "còn vé" : "còn " + t.seats_available + " vé";
                    return "- " + t.name + ": " + formatVnd(t.price) + " (" + avail + ")";
                });
        }

        function checkDraftQuantityValidity(requestedQty, ticket, ticketData) {
            const tickets = (ticketData && ticketData.tickets) || [];
            const eventLimited = Boolean(ticketData && ticketData.event_seats_limited);
            const eventAvail = ticketData ? ticketData.event_seats_available : null;
            if (eventLimited && typeof eventAvail === "number" && requestedQty > eventAvail) {
                return eventAvail <= 0
                    ? "Sự kiện đã hết chỗ."
                    : [
                          "Sự kiện chỉ còn " +
                              eventAvail +
                              " chỗ cho tất cả các hạng vé, nên không đủ " +
                              requestedQty +
                              " vé dù kết hợp nhiều hạng.",
                      ]
                          .concat(formatTicketLines(tickets))
                          .join("\n");
            }
            if (ticket) {
                if (ticket.is_sold_out) {
                    return "Hạng vé " + ticket.name + " hiện đã hết vé rồi ạ.";
                }
                if (!ticket.unlimited && requestedQty > Number(ticket.seats_available || 0)) {
                    return (
                        "Hạng vé " +
                        ticket.name +
                        " hiện chỉ còn " +
                        ticket.seats_available +
                        " vé nên không đủ " +
                        requestedQty +
                        " vé. Bạn chọn số lượng nhỏ hơn nhé!"
                    );
                }
            } else {
                const openTickets = tickets.filter(function (t) {
                    return !t.is_sold_out;
                });
                const anyUnlimited = openTickets.some(function (t) {
                    return t.unlimited;
                });
                if (openTickets.length && !anyUnlimited) {
                    const totalAvail = openTickets.reduce(function (sum, t) {
                        return sum + Math.max(0, Number(t.seats_available || 0));
                    }, 0);
                    const maxTierAvail = openTickets.reduce(function (mx, t) {
                        return Math.max(mx, Math.max(0, Number(t.seats_available || 0)));
                    }, 0);
                    if (requestedQty > totalAvail) {
                        return [
                            "Tổng số vé còn lại của sự kiện chỉ còn " +
                                totalAvail +
                                " vé nên không đủ " +
                                requestedQty +
                                " vé.",
                        ]
                            .concat(formatTicketLines(tickets))
                            .join("\n");
                    }
                    if (requestedQty > maxTierAvail) {
                        return [
                            "Hiện không có hạng vé đơn lẻ nào đủ " +
                                requestedQty +
                                " vé (hạng còn nhiều nhất là " +
                                maxTierAvail +
                                " vé):",
                        ]
                            .concat(formatTicketLines(tickets))
                            .join("\n");
                    }
                }
            }
            if (requestedQty > 10) {
                return (
                    "Mỗi đơn đặt vé trực tuyến trong khung chat hỗ trợ tối đa 10 vé/lần. " +
                    "Với nhu cầu đặt " +
                    requestedQty +
                    " vé theo nhóm, bạn có thể nhắn 'gặp CSKH' để được nhân viên hỗ trợ trực tiếp hoặc chọn từ 1 đến 10 vé nhé!"
                );
            }
            return null;
        }

        async function advanceTicketDraft() {
            const draft = state.ticketDraft;
            if (!draft) return;
            const tickets = (draft.ticketData && draft.ticketData.tickets) || [];
            const openTickets = tickets.filter(function (t) {
                return !t.is_sold_out;
            });
            if (!openTickets.length) {
                state.ticketDraft = null;
                appendTextBubble("assistant", "Trợ lý AI", "Sự kiện này hiện đã hết vé hoặc chưa mở bán công khai ạ.");
                return;
            }

            // Auto-select if only 1 open ticket tier exists
            if (!draft.ticket && openTickets.length === 1) {
                draft.ticket = openTickets[0];
            }

            // Step 1: Need ticket tier
            if (!draft.ticket) {
                draft.step = "ticket";
                const qtyHint = draft.quantity ? " cho " + draft.quantity + " vé" : "";
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    ["Dạ bạn muốn chọn hạng vé nào" + qtyHint + " ạ?"]
                        .concat(formatTicketOptionList(tickets))
                        .join("\n")
                );
                return;
            }

            // Step 2: Need ticket quantity
            if (!draft.quantity) {
                draft.step = "quantity";
                const maxQty = draft.ticket.unlimited
                    ? 10
                    : Math.min(10, Math.max(1, Number(draft.ticket.seats_available || 1)));
                const availInfo = draft.ticket.unlimited
                    ? ""
                    : " — còn " + draft.ticket.seats_available + " vé";
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Dạ mình đã ghi nhận bạn chọn " +
                        draft.ticket.name +
                        " (" +
                        formatVnd(draft.ticket.price) +
                        availInfo +
                        "). Bạn muốn mua mấy vé ạ? (Từ 1 đến " +
                        maxQty +
                        " vé)"
                );
                return;
            }

            // Re-validate quantity against chosen ticket (in case user gave qty first, then chose a smaller tier)
            const qtyErr = checkDraftQuantityValidity(draft.quantity, draft.ticket, draft.ticketData);
            if (qtyErr) {
                draft.quantity = null;
                draft.step = "quantity";
                appendTextBubble("assistant", "Trợ lý AI", qtyErr);
                return;
            }

            // Step 3: Validate or ask discount code
            if (!draft.discountDone) {
                if (draft.discountCode) {
                    try {
                        const uuid = await ensureChannelUuid();
                        const chk = await jsonRpc("/cdpy_crm_automation/discount/check", {
                            channel_uuid: uuid,
                            ticket_id: draft.ticket.id,
                            quantity: draft.quantity,
                            code: draft.discountCode,
                        });
                        if (chk && chk.ok) {
                            draft.discountCheck = chk;
                            draft.discountDone = true;
                        } else {
                            const errMsg = (chk && chk.message) || "Mã giảm giá " + draft.discountCode + " không hợp lệ.";
                            draft.discountCode = "";
                            draft.discountCheck = null;
                            draft.step = "discount";
                            appendTextBubble(
                                "assistant",
                                "Trợ lý AI",
                                errMsg + " Bạn muốn nhập mã giảm giá khác hay nhắn 'không' để bỏ qua mã nhé?"
                            );
                            return;
                        }
                    } catch (err) {
                        draft.discountCode = "";
                        draft.discountCheck = null;
                        draft.step = "discount";
                        appendTextBubble(
                            "assistant",
                            "Trợ lý AI",
                            "Chưa kiểm tra được mã giảm giá (" +
                                (err.message || "lỗi kết nối") +
                                "). Bạn thử nhập lại hoặc nhắn 'không' để tiếp tục nhé!"
                        );
                        return;
                    }
                } else {
                    draft.step = "discount";
                    const subtotal = Math.round((draft.ticket.price || 0) * draft.quantity);
                    appendTextBubble(
                        "assistant",
                        "Trợ lý AI",
                        "Đã ghi nhận " +
                            draft.ticket.name +
                            " × " +
                            draft.quantity +
                            " (tạm tính " +
                            formatVnd(subtotal) +
                            "). Bạn có mã giảm giá nào muốn áp dụng không? Nếu có hãy nhắn mã (vd: GIAM20), nếu không hãy nhắn 'không' để mình điền sẵn vào form nhé!"
                    );
                    return;
                }
            }

            // All ticket details collected -> open Form pre-filled 100%!
            const completed = draft;
            state.ticketDraft = null;
            showTicketSelectionBubble({
                prefetchedData: completed.ticketData,
                prefillTicketId: completed.ticket.id,
                prefillQty: completed.quantity,
                prefillDiscountCheck: completed.discountCheck,
                fromGuidedChat: true,
            });
        }

        async function handleDraftFollowUp(val) {
            const draft = state.ticketDraft;
            if (!draft) return;
            const tickets = (draft.ticketData && draft.ticketData.tickets) || [];

            if (isDraftCancelIntent(val)) {
                state.ticketDraft = null;
                appendTextBubble("assistant", "Trợ lý AI", "Đã hủy yêu cầu chọn vé. Bạn cần hỗ trợ thêm thông tin gì về sự kiện cứ nhắn mình nhé!");
                return;
            }

            // Allow updating any slot opportunistically from user's follow-up message
            const matchedTicket = matchTicketFromText(val, tickets);
            if (matchedTicket) {
                if (matchedTicket.is_sold_out) {
                    appendTextBubble(
                        "assistant",
                        "Trợ lý AI",
                        ["Hạng vé " + matchedTicket.name + " hiện đã hết vé. Bạn vui lòng chọn hạng vé khác nhé:"]
                            .concat(formatTicketOptionList(tickets))
                            .join("\n")
                    );
                    return;
                }
                draft.ticket = matchedTicket;
            }

            const qty = extractQtyForDraft(val, draft.step === "quantity");
            if (qty !== null) {
                const qtyErr = checkDraftQuantityValidity(qty, draft.ticket, draft.ticketData);
                if (qtyErr) {
                    appendTextBubble("assistant", "Trợ lý AI", qtyErr);
                    return;
                }
                draft.quantity = qty;
            }

            const disc = extractDiscountFromText(val, draft.step === "discount");
            if (disc) {
                if (disc.skip) {
                    draft.discountCode = "";
                    draft.discountCheck = null;
                    draft.discountDone = true;
                } else if (disc.code) {
                    draft.discountCode = disc.code;
                    draft.discountDone = false;
                }
            }

            // If nothing matched for the expected step, re-prompt clearly without getting stuck
            if (draft.step === "ticket" && !draft.ticket) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    ["Mình chưa rõ hạng vé bạn chọn. Bạn gõ tên hạng vé bên dưới (hoặc nhắn 'hủy' để thoát) nhé:"]
                        .concat(formatTicketOptionList(tickets))
                        .join("\n")
                );
                return;
            }
            if (draft.step === "quantity" && !draft.quantity) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Bạn vui lòng nhập số lượng vé muốn mua (vd: 1, 2, 3... tối đa 10 vé) hoặc nhắn 'hủy' nếu muốn dừng nhé!"
                );
                return;
            }
            if (draft.step === "discount" && !draft.discountDone && !draft.discountCode) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    "Bạn vui lòng nhập mã giảm giá (vd: GIAM20), nhắn 'không' để bỏ qua mã, hoặc nhắn 'hủy' nếu muốn dừng chọn vé nhé!"
                );
                return;
            }

            await advanceTicketDraft();
        }

        async function handleActiveFormModify(val) {
            if (!state.activeTicketFormApi) return;
            const snap = state.activeTicketFormApi.getSnapshot();
            const ticketData = snap.ticketData;
            const tickets = (ticketData && ticketData.tickets) || [];

            const newTicket = matchTicketFromText(val, tickets);
            if (newTicket && newTicket.is_sold_out) {
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    ["Hạng vé " + newTicket.name + " hiện đã hết vé rồi ạ. Bạn chọn hạng vé khác nhé:"]
                        .concat(formatTicketOptionList(tickets))
                        .join("\n")
                );
                return;
            }
            const finalTicket = newTicket || snap.ticket;
            const parsedQty = extractQtyForDraft(val, true);
            const finalQty = parsedQty !== null ? parsedQty : snap.quantity || 1;
            const qtyErr = checkDraftQuantityValidity(finalQty, finalTicket, ticketData);
            if (qtyErr) {
                appendTextBubble("assistant", "Trợ lý AI", qtyErr);
                return;
            }

            const disc = extractDiscountFromText(val, false);
            let finalDiscountCheck = snap.appliedDiscount || null;
            if (disc && disc.skip) {
                finalDiscountCheck = null;
            } else if ((disc && disc.code) || (finalDiscountCheck && finalDiscountCheck.code)) {
                const codeToCheck = (disc && disc.code) || finalDiscountCheck.code;
                try {
                    const uuid = await ensureChannelUuid();
                    const chk = await jsonRpc("/cdpy_crm_automation/discount/check", {
                        channel_uuid: uuid,
                        ticket_id: finalTicket.id,
                        quantity: finalQty,
                        code: codeToCheck,
                    });
                    if (chk && chk.ok) {
                        finalDiscountCheck = chk;
                    } else if (disc && disc.code) {
                        appendTextBubble(
                            "assistant",
                            "Trợ lý AI",
                            ((chk && chk.message) || "Mã giảm giá " + codeToCheck + " không hợp lệ.") +
                                " Form vẫn giữ nguyên bên trên để bạn chỉnh sửa hoặc nhập mã khác nhé!"
                        );
                        return;
                    } else {
                        finalDiscountCheck = null;
                    }
                } catch (_err) {
                    if (disc && disc.code) {
                        finalDiscountCheck = null;
                    }
                }
            }

            state.activeTicketFormApi.dismiss("Đã chuyển sang lựa chọn mới bên dưới.");
            showTicketSelectionBubble({
                prefetchedData: ticketData,
                prefillTicketId: finalTicket.id,
                prefillQty: finalQty,
                prefillDiscountCheck: finalDiscountCheck,
                fromGuidedChat: true,
            });
        }

        async function handleBuyIntentSubmit(val) {
            if (!eventId) {
                showTicketSelectionBubble();
                return;
            }
            let ticketData = null;
            try {
                const uuid = await ensureChannelUuid();
                const res = await jsonRpc("/cdpy_crm_automation/event/tickets", {
                    channel_uuid: uuid,
                });
                if (res && res.ok) {
                    ticketData = res;
                }
            } catch (_err) {
                // Fall back to standard ticket form if lookup fails transiently.
            }

            const tickets = (ticketData && ticketData.tickets) || [];
            const matchedTicket = matchTicketFromText(val, tickets);
            const requestedQty = extractRequestedTicketQty(val);
            const disc = extractDiscountFromText(val, false);

            // Check capacity immediately when user specifies a quantity (preserves BUG-06 rejection!)
            if (requestedQty && ticketData) {
                const capErr = checkDraftQuantityValidity(requestedQty, matchedTicket, ticketData);
                if (capErr) {
                    state.ticketDraft = null;
                    appendTextBubble("assistant", "Trợ lý AI", capErr);
                    return;
                }
            }

            // Generic "mua vé" / "đặt vé" with NO specific ticket/qty/discount -> open 1-tap ticket form directly.
            const hasSpecificDetail = Boolean(matchedTicket || requestedQty || disc);
            if (!hasSpecificDetail || !tickets.length) {
                state.ticketDraft = null;
                showTicketSelectionBubble({ prefetchedData: ticketData });
                return;
            }

            // Close any previously open ticket selection form cleanly before starting guided collection.
            if (state.dismissActiveTicketForm) {
                state.dismissActiveTicketForm("Đã chuyển sang lựa chọn mới bên dưới.");
            }

            if (matchedTicket && matchedTicket.is_sold_out) {
                state.ticketDraft = {
                    step: "ticket",
                    ticketData: ticketData,
                    ticket: null,
                    quantity: requestedQty || null,
                    discountCode: disc && disc.code ? disc.code : "",
                    discountCheck: null,
                    discountDone: Boolean(disc && disc.skip),
                };
                appendTextBubble(
                    "assistant",
                    "Trợ lý AI",
                    ["Hạng vé " + matchedTicket.name + " hiện đã hết vé. Bạn muốn chọn hạng vé nào khác ạ?"]
                        .concat(formatTicketOptionList(tickets))
                        .join("\n")
                );
                return;
            }

            state.ticketDraft = {
                step: null,
                ticketData: ticketData,
                ticket: matchedTicket || null,
                quantity: requestedQty || null,
                discountCode: disc && disc.code ? disc.code : "",
                discountCheck: null,
                discountDone: Boolean(disc && disc.skip),
            };
            await advanceTicketDraft();
        }

        // Intercept buy intent & active guided ticket slot-filling without firing parallel AI /ask calls (BUG-05, BUG-06).
        chatForm.addEventListener(
            "submit",
            function (ev) {
                const modeBadge = document.getElementById("cdpy_chatbox_mode_badge");
                if (modeBadge && modeBadge.classList.contains("is-handed-off")) {
                    state.ticketDraft = null;
                    return;
                }
                const val = (chatInput.value || "").trim();
                if (!val) return;

                // 1. Active guided ticket slot-filling conversation (asking ticket -> qty -> discount -> prefill Form)
                if (state.ticketDraft) {
                    if (isDraftBypassToAiIntent(val)) {
                        state.ticketDraft = null;
                        return;
                    }
                    // Let unrelated general questions (with '?' and no ticket/qty/discount answer) pass through to AI
                    const draft = state.ticketDraft;
                    const tickets = (draft.ticketData && draft.ticketData.tickets) || [];
                    const looksLikeAnswer =
                        isDraftCancelIntent(val) ||
                        Boolean(matchTicketFromText(val, tickets)) ||
                        extractQtyForDraft(val, draft.step === "quantity") !== null ||
                        Boolean(extractDiscountFromText(val, draft.step === "discount"));
                    if (val.includes("?") && !looksLikeAnswer && !hasBuyIntent(val)) {
                        state.ticketDraft = null;
                        return;
                    }
                    ev.preventDefault();
                    ev.stopImmediatePropagation();
                    chatInput.value = "";
                    appendTextBubble("user", "Bạn", val);
                    handleDraftFollowUp(val);
                    return;
                }

                // 2. Modifying an currently open, unsubmitted ticket selection form (e.g. "ĐỔI VÉ THƯỜNG", "đổi 3 vé", "áp mã NOIBO")
                if (hasActiveBubble() && state.activeTicketFormApi) {
                    const snap = state.activeTicketFormApi.getSnapshot();
                    const openTickets = (snap && snap.ticketData && snap.ticketData.tickets) || [];
                    if (isActiveFormModifyIntent(val, openTickets)) {
                        ev.preventDefault();
                        ev.stopImmediatePropagation();
                        chatInput.value = "";
                        appendTextBubble("user", "Bạn", val);
                        handleActiveFormModify(val);
                        return;
                    }
                }

                // 3. New buy intent (even if an older ticket selection form is open above!)
                if (!hasBuyIntent(val)) return;
                if (hasActiveBubble() && !state.dismissActiveTicketForm) {
                    // Do not interrupt an active Email/OTP verification form.
                    return;
                }
                ev.preventDefault();
                ev.stopImmediatePropagation();
                chatInput.value = "";
                appendTextBubble("user", "Bạn", val);
                handleBuyIntentSubmit(val);
            },
            true
        );

        buyBtn.addEventListener("click", function () {
            state.ticketDraft = null;
            if (!hasActiveBubble()) {
                appendTextBubble("user", "Bạn", "Mua vé / Nhận tư vấn qua email");
            }
            showTicketSelectionBubble();
        });

        // Route the native /event "Register" button straight into the unified CD-PY ticket/PayOS flow
        // so visitors never bypass PayOS payment, Early Bird pricing, discount codes, or OTP verification.
        let ctaOpening = false;
        async function openUnifiedBuyFlowFromPageCta() {
            if (ctaOpening) {
                return;
            }
            ctaOpening = true;
            try {
                try {
                    if (typeof window.cdpyOpenEventChatbox === "function") {
                        await window.cdpyOpenEventChatbox();
                    } else {
                        const launcherEl = document.getElementById("cdpy_chatbox_launcher");
                        const panelEl = document.getElementById("cdpy_chatbox_panel");
                        if (launcherEl && panelEl && (panelEl.style.display === "none" || panelEl.classList.contains("d-none"))) {
                            launcherEl.click();
                        }
                        await ensureChannelUuid();
                    }
                } catch (_err) {
                    // showTicketSelectionBubble will handle session recovery or display an error cleanly.
                }
                state.ticketDraft = null;
                if (hasActiveBubble()) {
                    if (messagesEl) {
                        messagesEl.scrollTop = messagesEl.scrollHeight;
                    }
                    return;
                }
                appendTextBubble("user", "Bạn", "Đăng ký / Mua vé sự kiện");
                await showTicketSelectionBubble();
            } finally {
                ctaOpening = false;
            }
        }

        if (eventId) {
            const registerSelector =
                '[data-bs-target="#modal_ticket_registration"], [data-bs-target="#modal_slot_registration"]';
            document.querySelectorAll(registerSelector).forEach(function (btn) {
                btn.removeAttribute("data-bs-toggle");
                btn.setAttribute("data-cdpy-register-cta", "1");
            });

            document.addEventListener(
                "click",
                function (ev) {
                    const target = ev.target && ev.target.closest
                        ? ev.target.closest(registerSelector + ', [data-cdpy-register-cta="1"]')
                        : null;
                    if (!target) {
                        return;
                    }
                    ev.preventDefault();
                    ev.stopPropagation();
                    ev.stopImmediatePropagation();
                    openUnifiedBuyFlowFromPageCta();
                },
                true
            );

            ["modal_ticket_registration", "modal_slot_registration"].forEach(function (modalId) {
                const modalEl = document.getElementById(modalId);
                if (modalEl) {
                    modalEl.addEventListener("show.bs.modal", function (ev) {
                        ev.preventDefault();
                        openUnifiedBuyFlowFromPageCta();
                    });
                }
            });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initInBubbleOtp);
    } else {
        initInBubbleOtp();
    }
})();
