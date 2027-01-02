import { onWillUnmount, useState } from "@odoo/owl";
import { Thread } from "@mail/core/common/thread_model";
import {
    DiscussSidebarCategories,
    DiscussSidebarChannel,
} from "@mail/discuss/core/public_web/discuss_sidebar_categories";
import { fields } from "@mail/model/misc";
import { patch } from "@web/core/utils/patch";

const WARM_MINUTES = 5;
const URGENT_MINUTES = 15;
const CRITICAL_MINUTES = 30;
const TICK_INTERVAL_MS = 30000;

const TIER_TITLES = {
    critical: "Rất lâu (>30p) — ưu tiên xử lý ngay",
    urgent: "Chờ lâu (15–30p) — cần xử lý sớm",
    warm: "Chờ vừa (5–15p)",
    fresh: "Mới (<5p)",
    closed: "Phiên đã kết thúc",
};

const HANDOFF_REASON_LABELS = {
    customer_request: "Khách yêu cầu gặp CSKH",
    complaint: "Khiếu nại / Không hài lòng",
    out_of_scope: "Ngoài phạm vi AI",
    ai_error: "Sự cố / AI tạm tắt",
};

function formatWaitDuration(minutes) {
    const mins = Math.max(0, Math.floor(minutes || 0));
    if (mins < 1) {
        return "<1p";
    }
    if (mins < 60) {
        return `${mins}p`;
    }
    const hours = Math.floor(mins / 60);
    const remMins = mins % 60;
    if (hours < 24) {
        return remMins ? `${hours}g ${remMins}p` : `${hours}g`;
    }
    const days = Math.floor(hours / 24);
    const remHours = hours % 24;
    if (days < 7 && remHours) {
        return `${days}n ${remHours}g`;
    }
    return `${days} ngày`;
}

function getAnchorMillis(thread) {
    const dt = thread.cdpy_wait_anchor_dt || thread.cdpy_handoff_at;
    if (!dt) {
        return null;
    }
    if (typeof dt.toMillis === "function") {
        const ms = dt.toMillis();
        return Number.isFinite(ms) ? ms : null;
    }
    const parsed = Date.parse(String(dt).replace(" ", "T") + (String(dt).includes("Z") ? "" : "Z"));
    return Number.isFinite(parsed) ? parsed : null;
}

function computeThreadSla(thread, nowMs) {
    if (!thread || thread.channel_type !== "livechat") {
        return null;
    }
    if (thread.livechat_end_dt) {
        return {
            tier: "closed",
            label: "Đã đóng",
            minutes: 0,
            bucket: 2,
            anchorMs: getAnchorMillis(thread) || nowMs,
            isHandedOff: false,
            tooltip: TIER_TITLES.closed,
        };
    }
    const isHandedOff = thread.cdpy_ai_mode === "handed_off";
    const bucket = isHandedOff ? 0 : 1;
    const anchorMs = getAnchorMillis(thread);

    let tier = thread.cdpy_age_tier || "fresh";
    let label = thread.cdpy_age_label || "<1p";
    let minutes = 0;

    if (anchorMs !== null) {
        minutes = Math.max(0, Math.floor((nowMs - anchorMs) / 60000));
        if (minutes >= CRITICAL_MINUTES) {
            tier = "critical";
        } else if (minutes >= URGENT_MINUTES) {
            tier = "urgent";
        } else if (minutes >= WARM_MINUTES) {
            tier = "warm";
        } else {
            tier = "fresh";
        }
        label = formatWaitDuration(minutes);
    }

    const reasonCode = String(thread.cdpy_handoff_reason || "").trim().toLowerCase();
    const reasonText = HANDOFF_REASON_LABELS[reasonCode] || "";
    const modePrefix = isHandedOff
        ? (reasonText ? `Đang chờ CSKH (${reasonText})` : "Đang chờ CSKH")
        : "AI đang trực";
    return {
        tier,
        label,
        minutes,
        bucket,
        anchorMs: anchorMs !== null ? anchorMs : nowMs,
        isHandedOff,
        tooltip: `${modePrefix} · ${label} (${TIER_TITLES[tier] || ""})`,
    };
}

patch(Thread.prototype, {
    setup() {
        super.setup(...arguments);
        this.cdpy_ai_mode = undefined;
        this.cdpy_handoff_at = fields.Datetime();
        this.cdpy_wait_anchor_dt = fields.Datetime();
        this.cdpy_handoff_reason = undefined;
        this.cdpy_sla_sort_bucket = undefined;
        this.cdpy_age_tier = undefined;
        this.cdpy_age_label = undefined;
    },
});

patch(DiscussSidebarCategories.prototype, {
    setup() {
        super.setup(...arguments);
        this._cdpySlaClock = useState({ nowMs: Date.now() });
        const timer = window.setInterval(() => {
            this._cdpySlaClock.nowMs = Date.now();
        }, TICK_INTERVAL_MS);
        onWillUnmount(() => window.clearInterval(timer));
    },

    filteredThreads(threads) {
        const list = super.filteredThreads(threads);
        if (!list || list.length <= 1) {
            return list;
        }
        if (!list.some((t) => t.channel_type === "livechat")) {
            return list;
        }
        const nowMs = this._cdpySlaClock.nowMs;
        return [...list].sort((a, b) => {
            const slaA = computeThreadSla(a, nowMs);
            const slaB = computeThreadSla(b, nowMs);
            if (!slaA && !slaB) {
                return 0;
            }
            if (!slaA) {
                return 1;
            }
            if (!slaB) {
                return -1;
            }
            if (slaA.bucket !== slaB.bucket) {
                return slaA.bucket - slaB.bucket;
            }
            if (slaA.bucket < 2) {
                // Active sessions: oldest waiting first (critical >30p -> urgent -> warm -> fresh).
                if (slaA.anchorMs !== slaB.anchorMs) {
                    return slaA.anchorMs - slaB.anchorMs;
                }
            } else if (slaA.anchorMs !== slaB.anchorMs) {
                // Closed sessions: most recent first.
                return slaB.anchorMs - slaA.anchorMs;
            }
            return (a.id || 0) - (b.id || 0);
        });
    },
});

patch(DiscussSidebarChannel.prototype, {
    setup() {
        super.setup(...arguments);
        this._cdpyChannelClock = useState({ nowMs: Date.now() });
        const timer = window.setInterval(() => {
            this._cdpyChannelClock.nowMs = Date.now();
        }, TICK_INTERVAL_MS);
        onWillUnmount(() => window.clearInterval(timer));
    },

    get cdpySlaInfo() {
        return computeThreadSla(this.thread, this._cdpyChannelClock.nowMs);
    },

    get attClassContainer() {
        const classes = { ...super.attClassContainer };
        const sla = this.cdpySlaInfo;
        if (sla) {
            classes["o-cdpy-sidebar-sla"] = true;
            classes[`is-${sla.tier}`] = true;
            classes["is-handed-off"] = sla.isHandedOff;
        }
        return classes;
    },
});
