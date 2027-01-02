import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { LivechatSessionFormRenderer } from "@im_livechat/views/livechat_form_renderer";

const HANDOFF_REASON_LABELS = {
    customer_request: "Khách yêu cầu gặp CSKH",
    complaint: "Khiếu nại / Không hài lòng",
    out_of_scope: "Ngoài phạm vi AI",
    ai_error: "Sự cố / AI tạm tắt",
};

const HANDOFF_REASON_BADGE_CLASSES = {
    customer_request: "badge text-bg-info",
    complaint: "badge text-bg-danger",
    out_of_scope: "badge text-bg-secondary",
    ai_error: "badge text-bg-warning",
};

patch(LivechatSessionFormRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        this.orm = useService("orm");
        this.notification = useService("notification");
    },

    get cdpySessionData() {
        return this.props.record?.data || {};
    },

    get cdpyEventLabel() {
        const ev = this.cdpySessionData.cdpy_event_id;
        if (!ev) {
            return "";
        }
        return ev.display_name || (Array.isArray(ev) ? ev[1] : String(ev));
    },

    get cdpyHandoffReasonLabel() {
        const raw = String(this.cdpySessionData.cdpy_handoff_reason || "").trim().toLowerCase();
        if (!raw) {
            return "";
        }
        return HANDOFF_REASON_LABELS[raw] || this.cdpySessionData.cdpy_handoff_reason;
    },

    get cdpyHandoffReasonBadgeClass() {
        const raw = String(this.cdpySessionData.cdpy_handoff_reason || "").trim().toLowerCase();
        return HANDOFF_REASON_BADGE_CLASSES[raw] || "badge text-bg-info";
    },

    async onCdpyHandoverToHuman() {
        const resId = this.props.record?.resId;
        if (!resId) {
            return;
        }
        await this.orm.call("discuss.channel", "action_cdpy_handover_to_human", [[resId]]);
        await this.props.record.model.load();
        await this.getChannel(this.props);
        this.notification.add("Đã chuyển phiên chat sang CSKH thủ công.", { type: "warning" });
    },

    async onCdpyResumeAi() {
        const resId = this.props.record?.resId;
        if (!resId) {
            return;
        }
        await this.orm.call("discuss.channel", "action_cdpy_resume_ai", [[resId]]);
        await this.props.record.model.load();
        await this.getChannel(this.props);
        this.notification.add("Đã kích hoạt lại Trợ lý AI cho phiên chat.", { type: "success" });
    },
});
