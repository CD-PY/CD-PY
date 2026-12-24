import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { LivechatSessionFormRenderer } from "@im_livechat/views/livechat_form_renderer";

patch(LivechatSessionFormRenderer.prototype, {
    setup() {
        super.setup(...arguments);
        this.actionService = useService("action");
    },

    get cdpySentimentLabel() {
        return this.cdpySessionData.cdpy_sentiment_label || "neutral";
    },

    get cdpyConversationSummary() {
        return this.cdpySessionData.cdpy_ai_conversation_summary || "";
    },

    get cdpyLeadId() {
        const lead = this.cdpySessionData.cdpy_lead_id;
        if (!lead) {
            return false;
        }
        return lead.id || (Array.isArray(lead) ? lead[0] : false);
    },

    get cdpyLeadLabel() {
        const lead = this.cdpySessionData.cdpy_lead_id;
        if (!lead) {
            return "";
        }
        return lead.display_name || (Array.isArray(lead) ? lead[1] : String(lead));
    },

    async onCdpyAnalyzeSentiment() {
        const resId = this.props.record?.resId;
        if (!resId) {
            return;
        }
        await this.orm.call("discuss.channel", "action_cdpy_analyze_sentiment", [[resId]]);
        await this.props.record.model.load();
        await this.getChannel(this.props);
        const label = this.cdpySentimentLabel;
        const msg =
            label === "negative"
                ? "Phát hiện cảm xúc tiêu cực (☹️) và đã cập nhật tóm tắt hội thoại."
                : "Đã hoàn tất phân tích cảm xúc và cập nhật tóm tắt hội thoại AI.";
        this.notification.add(msg, { type: label === "negative" ? "warning" : "success" });
    },

    async onCdpyOpenLinkedLead() {
        const leadId = this.cdpyLeadId;
        if (!leadId) {
            return;
        }
        await this.actionService.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: leadId,
            views: [[false, "form"]],
            target: "current",
        });
    },
});
