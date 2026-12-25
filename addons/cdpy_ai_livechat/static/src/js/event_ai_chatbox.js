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
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");

        const state = {
            channelUuid: window.sessionStorage.getItem(storageKey) || null,
            aiMode: "ai_active",
            busy: false,
            sessionReady: false,
            pollTimer: null,
        };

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

        function appendMessage(role, author, text) {
            const row = document.createElement("div");
            row.className = "cdpy-msg-row is-" + role;

            const authorEl = document.createElement("div");
            authorEl.className = "cdpy-msg-author";
            authorEl.textContent = author;

            const bubble = document.createElement("div");
            bubble.className = "cdpy-msg-bubble";
            bubble.textContent = text;

            row.appendChild(authorEl);
            row.appendChild(bubble);
            messagesEl.appendChild(row);
            messagesEl.scrollTop = messagesEl.scrollHeight;
            return row;
        }

        function renderHistory(messages) {
            messagesEl.textContent = "";
            if (!messages || !messages.length) {
                const greeting = eventName
                    ? 'Xin chào! Bạn đang xem "' + eventName + '". Hãy hỏi tôi về giá vé, số chỗ còn lại, lịch trình hoặc bấm "Gặp CSKH" nếu cần hỗ trợ trực tiếp.'
                    : "Xin chào! Hãy chọn sự kiện hoặc đặt câu hỏi về vé và lịch tổ chức sự kiện nhé.";
                appendMessage("assistant", "Trợ lý AI", greeting);
                return;
            }
            for (const msg of messages) {
                appendMessage(msg.role || "assistant", msg.author || "Trợ lý AI", msg.text || "");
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

        async function openPanel() {
            launcher.classList.add("d-none");
            launcher.style.display = "none";
            panel.classList.remove("d-none");
            panel.style.display = "flex";
            inputEl.focus();
            try {
                await ensureSession();
            } catch (err) {
                appendMessage("assistant", "Hệ thống", "Chưa khởi tạo được phiên chat: " + err.message);
            }
            syncPolling();
        }

        function closePanel() {
            panel.classList.add("d-none");
            panel.style.display = "none";
            launcher.classList.remove("d-none");
            launcher.style.display = "inline-flex";
            syncPolling();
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
