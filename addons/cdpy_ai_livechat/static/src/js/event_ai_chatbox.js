(function () {
    "use strict";

    async function jsonRpc(route, params) {
        const resp = await fetch(route, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
            },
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

    function initEventChatbox() {
        const root = document.getElementById("cdpy_livechat_root");
        if (!root || root.dataset.cdpyBound === "1") {
            return;
        }
        root.dataset.cdpyBound = "1";
        document.body.classList.add("cdpy-has-event-chatbox");

        const launcher = document.getElementById("cdpy_chatbox_launcher");
        const panel = document.getElementById("cdpy_chatbox_panel");
        const closeBtn = document.getElementById("cdpy_chatbox_close");
        const messagesEl = document.getElementById("cdpy_chatbox_messages");
        const formEl = document.getElementById("cdpy_chatbox_form");
        const inputEl = document.getElementById("cdpy_chatbox_input");
        const sendBtn = document.getElementById("cdpy_chatbox_send");
        const modeBadge = document.getElementById("cdpy_chatbox_mode_badge");
        const handoverBanner = document.getElementById("cdpy_chatbox_handover_banner");
        const handoverBtn = document.getElementById("cdpy_chatbox_handover_btn");
        const quickActions = document.getElementById("cdpy_chatbox_quick_actions");

        const rawEventId = (root.dataset.eventId || "").trim();
        const eventId = rawEventId ? parseInt(rawEventId, 10) : null;
        const eventName = (root.dataset.eventName || "").trim();
        const botAvatarUrl = (root.dataset.cdpyBotAvatar || "").trim();
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");

        const state = {
            channelUuid: window.sessionStorage.getItem(storageKey) || null,
            aiMode: "ai_active",
            operatorAvailable: false,
            busy: false,
            sessionReady: false,
            sessionPromise: null,
            pollTimer: null,
            lastMsgDate: null,
            lastServerCount: 0,
        };

        const DIVIDER_GAP_MS = 15 * 60 * 1000;

        function pad2(n) {
            return String(n).padStart(2, "0");
        }

        function parseMsgDate(raw) {
            if (!raw) return new Date();
            const d = raw instanceof Date ? raw : new Date(raw);
            return isNaN(d.getTime()) ? new Date() : d;
        }

        function formatTimeHHMM(d) {
            return pad2(d.getHours()) + ":" + pad2(d.getMinutes());
        }

        function isSameDay(a, b) {
            return (
                a.getFullYear() === b.getFullYear() &&
                a.getMonth() === b.getMonth() &&
                a.getDate() === b.getDate()
            );
        }

        function formatDividerLabel(d, includeTime) {
            const now = new Date();
            const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
            let dayLabel;
            if (isSameDay(d, now)) {
                dayLabel = "Hôm nay";
            } else if (isSameDay(d, yesterday)) {
                dayLabel = "Hôm qua";
            } else {
                dayLabel = pad2(d.getDate()) + "/" + pad2(d.getMonth() + 1) + "/" + d.getFullYear();
            }
            return includeTime ? formatTimeHHMM(d) + " " + dayLabel : dayLabel;
        }

        function maybeInsertTimeDivider(d) {
            if (!state.lastMsgDate) {
                const div = document.createElement("div");
                div.className = "cdpy-time-divider";
                div.textContent = formatDividerLabel(d, false);
                messagesEl.appendChild(div);
                state.lastMsgDate = d;
                return;
            }
            const differentDay = !isSameDay(state.lastMsgDate, d);
            const gap = d.getTime() - state.lastMsgDate.getTime();
            if (differentDay || gap >= DIVIDER_GAP_MS) {
                const div = document.createElement("div");
                div.className = "cdpy-time-divider";
                div.textContent = formatDividerLabel(d, true);
                messagesEl.appendChild(div);
            }
            state.lastMsgDate = d;
        }

        function updateHandoverBanner() {
            if (!handoverBanner) {
                return;
            }
            if (state.aiMode !== "handed_off") {
                handoverBanner.classList.add("d-none");
                handoverBanner.style.display = "none";
                return;
            }
            handoverBanner.classList.remove("d-none");
            handoverBanner.style.display = "block";
            if (state.operatorAvailable) {
                handoverBanner.classList.add("is-online");
                handoverBanner.textContent =
                    "💬 Đã kết nối với nhân viên hỗ trợ. Nhân viên đang xem tin nhắn và sẽ phản hồi bạn ngay!";
            } else {
                handoverBanner.classList.remove("is-online");
                handoverBanner.textContent =
                    "⏳ Hiện đang ngoài giờ trực CSKH. Tin nhắn của bạn đã được lưu lại — hãy để lại Họ tên & Email/SĐT để nhân viên liên hệ lại sớm nhất nhé!";
            }
        }

        function updateModeBadge(mode, operatorAvailable) {
            state.aiMode = mode || "ai_active";
            if (typeof operatorAvailable === "boolean") {
                state.operatorAvailable = operatorAvailable;
            }
            if (modeBadge) {
                if (state.aiMode === "handed_off") {
                    modeBadge.textContent = "Đã chuyển CSKH";
                    modeBadge.classList.add("is-handed-off");
                } else if (state.aiMode === "ai_disabled") {
                    modeBadge.textContent = "AI tạm tắt";
                    modeBadge.classList.remove("is-handed-off");
                } else {
                    modeBadge.textContent = "AI trực";
                    modeBadge.classList.remove("is-handed-off");
                }
            }
            updateHandoverBanner();
            syncPolling();
        }

        function appendMessage(role, author, text, rawDate) {
            const msgDate = parseMsgDate(rawDate);
            maybeInsertTimeDivider(msgDate);

            const row = document.createElement("div");
            row.className = "cdpy-msg-row is-" + role;

            const authorEl = document.createElement("div");
            authorEl.className = "cdpy-msg-author";
            if (role === "assistant" && botAvatarUrl) {
                const avatarEl = document.createElement("img");
                avatarEl.className = "cdpy-msg-avatar";
                avatarEl.src = botAvatarUrl;
                avatarEl.alt = "";
                authorEl.appendChild(avatarEl);
            }
            const nameEl = document.createElement("span");
            nameEl.textContent = author;
            authorEl.appendChild(nameEl);

            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            const textEl = document.createElement("div");
            textEl.textContent = text;
            const timeEl = document.createElement("div");
            timeEl.className = "cdpy-msg-time";
            timeEl.textContent = formatTimeHHMM(msgDate);
            bubble.appendChild(textEl);
            bubble.appendChild(timeEl);

            row.appendChild(authorEl);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            messagesEl.scrollTop = messagesEl.scrollHeight;
            return row;
        }

        function renderQuickSuggestions(confirmHandover) {
            const list = document.createElement("div");
            list.className = "cdpy-quick-list";

            const items = [
                {
                    label: "Giá vé & số chỗ còn trống?",
                    action: function () {
                        sendQuestion("Sự kiện này còn những hạng vé nào và giá bao nhiêu?");
                    },
                },
                {
                    label: "Thời gian và địa điểm tổ chức?",
                    action: function () {
                        sendQuestion("Thời gian và địa điểm tổ chức sự kiện?");
                    },
                },
                {
                    label: "Mua vé / Nhận tư vấn qua email",
                    action: function () {
                        const buyBtn = document.getElementById("cdpy_chatbox_buy_btn");
                        if (buyBtn) {
                            buyBtn.click();
                        } else {
                            sendQuestion("Tôi muốn đăng ký mua vé sự kiện.");
                        }
                    },
                },
                {
                    label: confirmHandover
                        ? "Xác nhận gặp nhân viên CSKH trực tiếp"
                        : "Gặp nhân viên CSKH hỗ trợ trực tiếp",
                    action: function () {
                        triggerHandover(Boolean(confirmHandover));
                    },
                },
            ];

            for (const item of items) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "cdpy-quick-item";

                const bolt = document.createElement("span");
                bolt.className = "cdpy-quick-bolt";
                bolt.textContent = "⚡";

                const text = document.createElement("span");
                text.textContent = item.label;

                btn.appendChild(bolt);
                btn.appendChild(text);
                btn.addEventListener("click", item.action);
                list.appendChild(btn);
            }

            messagesEl.appendChild(list);
            messagesEl.scrollTop = messagesEl.scrollHeight;
        }

        function appendGreetingMessage() {
            const msgDate = new Date();
            maybeInsertTimeDivider(msgDate);

            const row = document.createElement("div");
            row.className = "cdpy-msg-row is-assistant";

            const authorEl = document.createElement("div");
            authorEl.className = "cdpy-msg-author";
            if (botAvatarUrl) {
                const avatarEl = document.createElement("img");
                avatarEl.className = "cdpy-msg-avatar";
                avatarEl.src = botAvatarUrl;
                avatarEl.alt = "";
                authorEl.appendChild(avatarEl);
            }
            const nameEl = document.createElement("span");
            nameEl.textContent = "Trợ lý AI";
            authorEl.appendChild(nameEl);

            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            const textWrap = document.createElement("div");
            if (eventName) {
                textWrap.appendChild(document.createTextNode("Xin chào! Bạn đang xem "));
                const evEl = document.createElement("strong");
                evEl.className = "cdpy-event-highlight";
                evEl.textContent = eventName;
                textWrap.appendChild(evEl);
                textWrap.appendChild(
                    document.createTextNode(". Hãy hỏi tôi về giá vé, số chỗ còn lại, lịch trình hoặc chọn nhanh mục bên dưới:")
                );
            } else {
                textWrap.textContent =
                    "Xin chào! Hãy chọn sự kiện hoặc đặt câu hỏi về vé và lịch tổ chức sự kiện nhé.";
            }
            const timeEl = document.createElement("div");
            timeEl.className = "cdpy-msg-time";
            timeEl.textContent = formatTimeHHMM(msgDate);
            bubble.appendChild(textWrap);
            bubble.appendChild(timeEl);

            row.appendChild(authorEl);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            messagesEl.scrollTop = messagesEl.scrollHeight;
            return row;
        }

        function renderHistory(messages) {
            messagesEl.textContent = "";
            state.lastMsgDate = null;
            if (!messages || !messages.length) {
                appendGreetingMessage();
                renderQuickSuggestions();
                return;
            }
            for (const msg of messages) {
                appendMessage(
                    msg.role || "assistant",
                    msg.author || "Trợ lý AI",
                    msg.text || "",
                    msg.date || null
                );
            }
        }

        function setBusy(busy) {
            state.busy = busy;
            sendBtn.disabled = busy;
            inputEl.disabled = busy;
        }

        async function ensureSession() {
            if (state.sessionReady && state.channelUuid) {
                return state.channelUuid;
            }
            if (state.sessionPromise) {
                return state.sessionPromise;
            }
            state.sessionPromise = (async function () {
                const res = await jsonRpc("/cdpy_ai_livechat/session", {
                    event_id: eventId,
                    channel_uuid: state.channelUuid,
                });
                state.channelUuid = res.channel_uuid;
                window.sessionStorage.setItem(storageKey, res.channel_uuid);
                state.sessionReady = true;
                state.lastServerCount = (res.messages || []).length;
                updateModeBadge(res.ai_mode, res.operator_available);
                renderHistory(res.messages);
                return state.channelUuid;
            })();
            try {
                return await state.sessionPromise;
            } finally {
                state.sessionPromise = null;
            }
        }

        async function pollMessages() {
            if (!state.channelUuid || panel.style.display === "none" || state.busy) {
                return;
            }
            try {
                const res = await jsonRpc("/cdpy_ai_livechat/messages", {
                    channel_uuid: state.channelUuid,
                });
                updateModeBadge(res.ai_mode, res.operator_available);
                const msgs = res.messages || [];
                // Only re-render when the server actually has new persisted messages (e.g. human CSKH reply)
                // so ephemeral offline handover notices and open inline OTP/ticket forms are never wiped!
                if (msgs.length > state.lastServerCount) {
                    state.lastServerCount = msgs.length;
                    renderHistory(msgs);
                }
            } catch (_err) {
                // Keep quiet on transient polling failures.
            }
        }

        function syncPolling() {
            if (state.pollTimer) {
                window.clearInterval(state.pollTimer);
                state.pollTimer = null;
            }
            if (panel.style.display !== "none" && state.aiMode === "handed_off") {
                state.pollTimer = window.setInterval(pollMessages, 5000);
            }
        }

        let closeAnimTimer = null;

        async function openPanel() {
            if (closeAnimTimer) {
                window.clearTimeout(closeAnimTimer);
                closeAnimTimer = null;
            }
            const alreadyOpen =
                panel.style.display !== "none" && !panel.classList.contains("d-none");
            if (alreadyOpen) {
                try {
                    await ensureSession();
                } catch (_err) {
                    // Already handled during initial open.
                }
                syncPolling();
                return;
            }
            launcher.classList.remove("is-popping");
            launcher.classList.add("d-none");
            launcher.style.display = "none";
            panel.classList.remove("d-none", "is-closing", "is-opening");
            panel.style.display = "flex";
            // Trigger reflow so repeat opens always replay the spring animation.
            void panel.offsetWidth;
            panel.classList.add("is-opening");
            panel.addEventListener(
                "animationend",
                function onOpenDone() {
                    panel.classList.remove("is-opening");
                },
                { once: true }
            );
            window.setTimeout(function () {
                inputEl.focus();
            }, 120);
            try {
                await ensureSession();
            } catch (err) {
                appendMessage("assistant", "Trợ lý AI", "Chưa thể kết nối khung chat lúc này: " + err.message);
            }
            syncPolling();
        }

        function closePanel() {
            if (panel.classList.contains("is-closing")) {
                return;
            }
            panel.classList.remove("is-opening");
            panel.classList.add("is-closing");
            if (closeAnimTimer) {
                window.clearTimeout(closeAnimTimer);
            }
            closeAnimTimer = window.setTimeout(function () {
                closeAnimTimer = null;
                panel.classList.remove("is-closing");
                panel.classList.add("d-none");
                panel.style.display = "none";
                launcher.classList.remove("d-none", "is-popping");
                launcher.style.display = "inline-flex";
                void launcher.offsetWidth;
                launcher.classList.add("is-popping");
                syncPolling();
            }, 190);
        }

        async function sendQuestion(text) {
            const cleanText = String(text || "").trim();
            if (!cleanText || state.busy) {
                return;
            }
            appendMessage("user", "Bạn", cleanText);
            inputEl.value = "";
            setBusy(true);
            const typingRow = appendMessage(
                state.aiMode === "handed_off" ? "operator" : "assistant",
                state.aiMode === "handed_off" ? "Hỗ trợ khách hàng" : "Trợ lý AI",
                state.aiMode === "handed_off" ? "Đang gửi tin nhắn tới nhân viên hỗ trợ..." : "Đang kiểm tra dữ liệu sự kiện..."
            );
            try {
                const uuid = await ensureSession();
                const wasHandedOff = state.aiMode === "handed_off";
                const res = await jsonRpc("/cdpy_ai_livechat/ask", {
                    channel_uuid: uuid,
                    message: cleanText,
                });
                typingRow.remove();
                updateModeBadge(res.ai_mode, res.operator_available);
                if (wasHandedOff && res.status === "handed_off") {
                    state.lastServerCount += 1;
                    const followUpNotice = res.operator_available
                        ? "Đã gửi tin nhắn của bạn tới nhân viên hỗ trợ. Vui lòng đợi trong giây lát nhé!"
                        : "Đã ghi nhận tin nhắn của bạn. Hiện đang ngoài giờ trực CSKH — bạn vui lòng để lại Họ tên, Email hoặc Số điện thoại để nhân viên liên hệ lại sớm nhất nhé!";
                    appendMessage("operator", "Hỗ trợ khách hàng", followUpNotice);
                } else {
                    state.lastServerCount += 2;
                    const isHandedOffNow = res.ai_mode === "handed_off";
                    appendMessage(
                        isHandedOffNow ? "operator" : "assistant",
                        isHandedOffNow ? "Hỗ trợ khách hàng" : "Trợ lý AI",
                        res.reply_text || "Đã ghi nhận yêu cầu hỗ trợ của bạn."
                    );
                    if (res.show_quick_suggestions && !isHandedOffNow) {
                        renderQuickSuggestions(true);
                    }
                }
            } catch (err) {
                typingRow.remove();
                appendMessage("assistant", "Trợ lý AI", "Chưa thể gửi tin nhắn lúc này: " + err.message);
            } finally {
                setBusy(false);
                inputEl.focus();
            }
        }

        async function triggerHandover(isConfirm) {
            if (state.busy) {
                return;
            }
            appendMessage(
                "user",
                "Bạn",
                isConfirm
                    ? "Xác nhận gặp nhân viên CSKH trực tiếp"
                    : "Gặp nhân viên CSKH hỗ trợ trực tiếp"
            );
            setBusy(true);
            try {
                const uuid = await ensureSession();
                const res = await jsonRpc("/cdpy_ai_livechat/handover", {
                    channel_uuid: uuid,
                    reason: "customer_request",
                });
                if (!res.already_handed_off) {
                    state.lastServerCount += 1;
                }
                updateModeBadge(res.ai_mode, res.operator_available);
                const isHandedOffNow = res.ai_mode === "handed_off";
                appendMessage(
                    isHandedOffNow ? "operator" : "assistant",
                    isHandedOffNow ? "Hỗ trợ khách hàng" : "Trợ lý AI",
                    res.reply_text || "Yêu cầu của bạn đã được chuyển tới nhân viên hỗ trợ."
                );
                if (res.show_quick_suggestions && !isHandedOffNow) {
                    renderQuickSuggestions(true);
                }
            } catch (err) {
                appendMessage("assistant", "Trợ lý AI", "Chưa thể kết nối nhân viên hỗ trợ lúc này: " + err.message);
            } finally {
                setBusy(false);
            }
        }

        // Toggle 2x expand / restore size button in header
        const expandBtn = document.getElementById("cdpy_chatbox_expand");
        if (expandBtn) {
            expandBtn.addEventListener("click", function () {
                panel.classList.remove("is-opening", "is-closing");
                const isExpanded = panel.classList.toggle("is-expanded");
                expandBtn.textContent = isExpanded ? "⤡" : "⤢";
                expandBtn.title = isExpanded ? "Thu nhỏ về kích thước ban đầu" : "Phóng to gấp đôi";
                expandBtn.setAttribute("aria-label", isExpanded ? "Thu nhỏ khung chat" : "Phóng to khung chat");
                window.setTimeout(function () {
                    messagesEl.scrollTop = messagesEl.scrollHeight;
                }, 230);
            });
        }

        window.cdpyOpenEventChatbox = openPanel;

        launcher.addEventListener("click", openPanel);
        closeBtn.addEventListener("click", closePanel);
        formEl.addEventListener("submit", function (ev) {
            ev.preventDefault();
            sendQuestion(inputEl.value);
        });
        if (handoverBtn) {
            handoverBtn.addEventListener("click", triggerHandover);
        }
        if (quickActions) {
            quickActions.addEventListener("click", function (ev) {
                const btn = ev.target.closest("[data-prompt]");
                if (btn) {
                    sendQuestion(btn.getAttribute("data-prompt"));
                }
            });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initEventChatbox);
    } else {
        initEventChatbox();
    }
})();
