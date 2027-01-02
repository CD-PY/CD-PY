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
                "Không thể gửi đánh giá.";
            throw new Error(msg);
        }
        return payload.result;
    }

    function appendSystemNote(messagesEl, text) {
        if (!messagesEl || !text) {
            return;
        }
        const row = document.createElement("div");
        row.className = "cdpy-msg-row is-assistant";

        const authorEl = document.createElement("div");
        authorEl.className = "cdpy-msg-author";
        authorEl.textContent = "Hỗ trợ khách hàng";

        const bubble = document.createElement("div");
        bubble.className = "cdpy-msg-bubble";
        bubble.textContent = text;

        row.appendChild(authorEl);
        row.appendChild(bubble);
        messagesEl.appendChild(row);
        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function initChatboxRating() {
        const root = document.getElementById("cdpy_livechat_root");
        const bar = document.getElementById("cdpy_chatbox_rating_bar");
        if (!root || !bar || bar.dataset.cdpyRatingBound === "1") {
            return;
        }
        bar.dataset.cdpyRatingBound = "1";

        const statusEl = document.getElementById("cdpy_chatbox_rating_status");
        const messagesEl = document.getElementById("cdpy_chatbox_messages");
        const rawEventId = (root.dataset.eventId || "").trim();
        const eventId = rawEventId ? parseInt(rawEventId, 10) : null;
        const storageKey = "cdpy_chat_uuid_" + (eventId || "catalog");
        let busy = false;

        async function resolveChannelUuid() {
            let uuid = window.sessionStorage.getItem(storageKey);
            if (uuid) {
                return uuid;
            }
            const res = await jsonRpc("/cdpy_ai_livechat/session", {
                event_id: eventId,
                channel_uuid: null,
            });
            uuid = res && res.channel_uuid;
            if (uuid) {
                window.sessionStorage.setItem(storageKey, uuid);
            }
            return uuid;
        }

        bar.addEventListener("click", async function (ev) {
            const btn = ev.target.closest("[data-cdpy-rating]");
            if (!btn || busy) {
                return;
            }
            const rating = parseInt(btn.getAttribute("data-cdpy-rating"), 10);
            if (![1, 3, 5].includes(rating)) {
                return;
            }
            busy = true;
            if (statusEl) {
                statusEl.textContent = "Đang gửi...";
            }
            try {
                const uuid = await resolveChannelUuid();
                if (!uuid) {
                    throw new Error("Vui lòng mở khung chat trước khi gửi đánh giá.");
                }
                const res = await jsonRpc("/cdpy_crm_automation/rate", {
                    channel_uuid: uuid,
                    rating: rating,
                });
                bar.querySelectorAll(".cdpy-rate-btn").forEach(function (el) {
                    el.classList.toggle("is-active", el === btn);
                });
                if (statusEl) {
                    statusEl.textContent = rating === 1 ? "Đã gửi ☹️" : rating === 5 ? "Đã gửi 😊" : "Đã gửi 😐";
                }
                if (res && res.message) {
                    appendSystemNote(messagesEl, res.message);
                }
            } catch (err) {
                if (statusEl) {
                    statusEl.textContent = "Lỗi gửi đánh giá";
                }
                appendSystemNote(messagesEl, "Không thể ghi nhận đánh giá: " + err.message);
            } finally {
                busy = false;
            }
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initChatboxRating);
    } else {
        initChatboxRating();
    }
})();
