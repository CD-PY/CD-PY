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
            busy: false,
            sessionReady: false,
            pollTimer: null,
            lastMsgDate: null,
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

        function updateModeBadge(mode) {
            state.aiMode = mode || "ai_active";
            if (!modeBadge) {
                return;
            }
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

        function renderQuickSuggestions() {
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
                    label: "Gặp nhân viên CSKH hỗ trợ trực tiếp",
                    action: function () {
                        triggerHandover();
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

        function renderQuickSuggestions() {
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
                    label: "Gặp nhân viên CSKH hỗ trợ trực tiếp",
                    action: function () {
                        triggerHandover();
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
            if (eventName) {
                bubble.appendChild(document.createTextNode("Xin chào! Bạn đang xem "));
                const evEl = document.createElement("strong");
                evEl.className = "cdpy-event-highlight";
                evEl.textContent = eventName;
                bubble.appendChild(evEl);
                bubble.appendChild(
                    document.createTextNode(". Hãy hỏi tôi về giá vé, số chỗ còn lại, lịch trình hoặc chọn nhanh mục bên dưới:")
                );
            } else {
                bubble.textContent =
                    "Xin chào! Hãy chọn sự kiện hoặc đặt câu hỏi về vé và lịch tổ chức sự kiện nhé.";
            }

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
            const res = await jsonRpc("/cdpy_ai_livechat/session", {
                event_id: eventId,
                channel_uuid: state.channelUuid,
            });
            state.channelUuid = res.channel_uuid;
            window.sessionStorage.setItem(storageKey, res.channel_uuid);
            state.sessionReady = true;
            updateModeBadge(res.ai_mode);
            renderHistory(res.messages);
            return state.channelUuid;
        }

        async function pollMessages() {
            if (!state.channelUuid || panel.style.display === "none" || state.busy) {
                return;
            }
            try {
                const res = await jsonRpc("/cdpy_ai_livechat/messages", {
                    channel_uuid: state.channelUuid,
                });
                updateModeBadge(res.ai_mode);
                if (res.messages && res.messages.length) {
                    renderHistory(res.messages);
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
                appendMessage("assistant", "Hệ thống", "Chưa khởi tạo được phiên chat: " + err.message);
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
            const typingRow = appendMessage("assistant", "Trợ lý AI", "Đang kiểm tra dữ liệu sự kiện...");
            try {
                const uuid = await ensureSession();
                const res = await jsonRpc("/cdpy_ai_livechat/ask", {
                    channel_uuid: uuid,
                    message: cleanText,
                });
                typingRow.remove();
                updateModeBadge(res.ai_mode);
                appendMessage(
                    res.ai_mode === "handed_off" && res.status === "handed_off" ? "operator" : "assistant",
                    res.ai_mode === "handed_off" ? "Hệ thống CSKH" : "Trợ lý AI",
                    res.reply_text || "Đã ghi nhận yêu cầu hỗ trợ của bạn."
                );
            } catch (err) {
                typingRow.remove();
                appendMessage("assistant", "Hệ thống", "Không thể gửi câu hỏi: " + err.message);
            } finally {
                setBusy(false);
                inputEl.focus();
            }
        }

        async function triggerHandover() {
            if (state.busy) {
                return;
            }
            setBusy(true);
            try {
                const uuid = await ensureSession();
                const res = await jsonRpc("/cdpy_ai_livechat/handover", {
                    channel_uuid: uuid,
                    reason: "customer_request",
                });
                updateModeBadge(res.ai_mode);
                appendMessage(
                    "operator",
                    "Hệ thống CSKH",
                    res.reply_text || "Phiên chat đã được chuyển cho nhân viên CSKH hỗ trợ."
                );
            } catch (err) {
                appendMessage("assistant", "Hệ thống", "Không thể chuyển CSKH: " + err.message);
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
