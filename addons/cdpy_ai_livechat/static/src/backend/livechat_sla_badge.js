import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const TIER_LABELS = {
    critical: "Rất lâu",
    urgent: "Chờ lâu",
    warm: "Chờ vừa",
    fresh: "Mới",
    closed: "Đã đóng",
};

const TIER_TOOLTIPS = {
    critical: "Rất lâu (>30p) — ưu tiên xử lý ngay",
    urgent: "Chờ lâu (15–30p) — cần xử lý sớm",
    warm: "Chờ vừa (5–15p)",
    fresh: "Mới (<5p)",
    closed: "Phiên đã đóng",
};

export class CdpySlaBadgeField extends Component {
    static template = "cdpy_ai_livechat.CdpySlaBadgeField";
    static props = { ...standardFieldProps };

    get tier() {
        const data = this.props.record?.data || {};
        const raw = data.cdpy_age_tier || (this.props.name === "cdpy_age_tier" ? data[this.props.name] : "");
        return raw || "";
    }

    get isHandedOff() {
        return this.props.record?.data?.cdpy_ai_mode === "handed_off";
    }

    get displayText() {
        const raw = this.props.record?.data?.[this.props.name];
        if (!raw) {
            return "";
        }
        if (this.props.name === "cdpy_age_tier") {
            return TIER_LABELS[raw] || String(raw);
        }
        return String(raw);
    }

    get tooltipText() {
        const tierLabel = TIER_TOOLTIPS[this.tier] || TIER_LABELS[this.tier] || "";
        const ageLabel = this.props.record?.data?.cdpy_age_label || "";
        const modeText = this.isHandedOff ? "Đang chờ CSKH" : "Phiên Live Chat";
        if (!tierLabel && !ageLabel) {
            return modeText;
        }
        return `${modeText} · ${ageLabel ? ageLabel + " · " : ""}${tierLabel}`;
    }
}

export const cdpySlaBadgeField = {
    component: CdpySlaBadgeField,
    supportedTypes: ["char", "selection"],
};

registry.category("fields").add("cdpy_sla_badge", cdpySlaBadgeField);
