from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from ..services.sentiment_analysis import SENTIMENT_SELECTION, redact_pii


class CrmLeadSentiment(models.Model):
    _inherit = "crm.lead"

    cdpy_livechat_channel_id = fields.Many2one(
        comodel_name="discuss.channel",
        string="Phiên Live Chat gốc",
        index=True,
        ondelete="set null",
        help="Phiên Live Chat nguồn gắn với Lead CRM để đồng bộ cảm xúc & tóm tắt hội thoại (FR-07).",
    )
    cdpy_sentiment_label = fields.Selection(
        selection=SENTIMENT_SELECTION,
        string="Cảm xúc hội thoại",
        default="neutral",
        index=True,
        help="Nhãn cảm xúc đồng bộ từ phiên chat liên kết (cảnh báo ☹️ Tiêu cực cho Sales/CSKH).",
    )
    cdpy_ai_chat_summary = fields.Text(
        string="Tóm tắt hội thoại AI",
        help="Bản tóm tắt ngắn gọn đã lọc PII đồng bộ từ phiên Live Chat để Sales nắm nhanh bối cảnh (FR-07, BR-03).",
    )

    def _check_cdpy_crm_sales_access(self):
        user = self.env.user
        if user._is_public() or not user.has_group("sales_team.group_sale_salesman"):
            raise AccessError(
                _("Chỉ nhân viên Sales / CRM mới có quyền đồng bộ phân tích cảm xúc trên hồ sơ Lead.")
            )

    @api.model_create_multi
    def create(self, vals_list):
        cleaned_list = []
        channel_ids = set()
        for vals in vals_list:
            item = dict(vals)
            if item.get("cdpy_ai_chat_summary"):
                item["cdpy_ai_chat_summary"] = redact_pii(item["cdpy_ai_chat_summary"])
            if item.get("cdpy_livechat_channel_id"):
                channel_ids.add(item["cdpy_livechat_channel_id"])
            cleaned_list.append(item)

        channel_map = {}
        if channel_ids:
            channels = self.env["discuss.channel"].sudo().browse(list(channel_ids)).exists()
            channel_map = {ch.id: ch for ch in channels}

        for item in cleaned_list:
            ch = channel_map.get(item.get("cdpy_livechat_channel_id"))
            if ch:
                if not item.get("cdpy_ai_chat_summary") and ch.cdpy_ai_conversation_summary:
                    item["cdpy_ai_chat_summary"] = redact_pii(ch.cdpy_ai_conversation_summary)
                if not item.get("cdpy_sentiment_label") and ch.cdpy_sentiment_label:
                    item["cdpy_sentiment_label"] = ch.cdpy_sentiment_label

        leads = super().create(cleaned_list)
        if not self.env.context.get("cdpy_syncing_sentiment"):
            for lead in leads:
                ch = lead.cdpy_livechat_channel_id.sudo()
                if ch and not ch.cdpy_lead_id:
                    ch.with_context(cdpy_syncing_sentiment=True).write({"cdpy_lead_id": lead.id})
        return leads

    def write(self, vals):
        write_vals = dict(vals)
        if "cdpy_ai_chat_summary" in write_vals and write_vals["cdpy_ai_chat_summary"]:
            write_vals["cdpy_ai_chat_summary"] = redact_pii(write_vals["cdpy_ai_chat_summary"])

        if (
            not self.env.context.get("cdpy_syncing_sentiment")
            and "cdpy_livechat_channel_id" in write_vals
            and write_vals.get("cdpy_livechat_channel_id")
        ):
            ch = self.env["discuss.channel"].sudo().browse(write_vals["cdpy_livechat_channel_id"]).exists()
            if ch:
                if "cdpy_ai_chat_summary" not in write_vals and ch.cdpy_ai_conversation_summary:
                    write_vals["cdpy_ai_chat_summary"] = redact_pii(ch.cdpy_ai_conversation_summary)
                if "cdpy_sentiment_label" not in write_vals and ch.cdpy_sentiment_label:
                    write_vals["cdpy_sentiment_label"] = ch.cdpy_sentiment_label

        res = super().write(write_vals)

        if (
            not self.env.context.get("cdpy_syncing_sentiment")
            and "cdpy_livechat_channel_id" in write_vals
            and write_vals.get("cdpy_livechat_channel_id")
        ):
            ch = self.env["discuss.channel"].sudo().browse(write_vals["cdpy_livechat_channel_id"]).exists()
            if ch and not ch.cdpy_lead_id and len(self) == 1:
                ch.with_context(cdpy_syncing_sentiment=True).write({"cdpy_lead_id": self.id})
        return res

    def action_cdpy_sync_chat_sentiment(self):
        """Run sentiment analysis on linked livechat sessions and sync summary into CRM leads (FR-07)."""
        self._check_cdpy_crm_sales_access()
        self.check_access("write")
        channels = self.mapped("cdpy_livechat_channel_id")
        if not channels:
            # Also check reverse link channel.cdpy_lead_id in batch
            channels = self.env["discuss.channel"].sudo().search([("cdpy_lead_id", "in", self.ids)])
        if not channels:
            raise UserError(
                _("Hồ sơ Lead chưa liên kết với phiên Live Chat nào để phân tích cảm xúc và tóm tắt.")
            )
        return channels._cdpy_run_sentiment_analysis(
            allow_ai=True,
            use_sudo=False,
            post_internal_note=True,
        )
