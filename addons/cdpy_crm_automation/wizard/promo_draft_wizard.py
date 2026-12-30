"""Generate one promotion draft from CRM facts through the existing AI contract."""
from html import escape
from uuid import uuid4

from odoo import _, fields, models
from odoo.exceptions import UserError

from ..services.sentiment_analysis import redact_pii

PROMO_DRAFT_OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["subject", "body_text", "auto_send_allowed"],
    "properties": {
        "subject": {"type": "string", "minLength": 5, "maxLength": 200},
        "body_text": {"type": "string", "minLength": 20, "maxLength": 2500},
        "auto_send_allowed": {"type": "boolean", "const": False},
    },
    "additionalProperties": False,
}


class CdpyCrmPromoDraftWizard(models.TransientModel):
    _name = "cdpy.crm.promo.draft.wizard"
    _description = "Generate CD-PY promotion draft"

    event_id = fields.Many2one("event.event", required=True)
    lead_id = fields.Many2one("crm.lead", required=True)
    promo_code = fields.Char(required=True, size=32)

    def action_generate_promo_drafts(self):
        self.ensure_one()
        self.check_access("read")
        Draft = self.env["cdpy.crm.promo.draft"]
        Draft._check_staff()
        Draft._lead_recipient(self.event_id, self.lead_id)
        code = Draft._normalized_code(self.promo_code)
        result = self.env["cdpy.ai.client"].generate_structured({
            "trace_id": str(uuid4()),
            "task_type": "promo_draft",
            "system_instruction": (
                "Draft one Vietnamese promotional email. Return only the requested JSON. "
                "Use only provided event facts and the approved promo code; never invent discounts, "
                "prices or availability. No personal contact details, actions, links or automatic sends."
            ),
            "trusted_context": {
                "event_id": self.event_id.id,
                "event_name": redact_pii(self.event_id.name or "")[:160],
                "promo_code": code,
            },
            "untrusted_user_input": "Soạn bản nháp khuyến mãi để nhân viên xem và duyệt.",
            "history_window": [],
            "output_schema": PROMO_DRAFT_OUTPUT_SCHEMA,
        })
        output = result.get("structured_data") if result.get("status") == "success" and not result.get("fallback_required") else None
        if (not isinstance(output, dict) or set(output) != {"subject", "body_text", "auto_send_allowed"}
                or output.get("auto_send_allowed") is not False
                or not isinstance(output.get("subject"), str)
                or not 5 <= len(output["subject"]) <= 200
                or not isinstance(output.get("body_text"), str)
                or not 20 <= len(output["body_text"]) <= 2500):
            raise UserError(_(
                "Chưa thể tạo bản nháp khuyến mãi an toàn. Vui lòng thử lại sau "
                "hoặc liên hệ quản trị viên. Chưa có email nào được gửi."
            ))
        body_html = "<p>" + escape(output["body_text"]).replace("\n", "<br/>") + "</p>"
        draft = Draft.create({
            "event_id": self.event_id.id,
            "lead_id": self.lead_id.id,
            "promo_code": code,
            "subject": output["subject"],
            "body_html": body_html,
        })
        return {
            "type": "ir.actions.act_window", "res_model": draft._name,
            "view_mode": "form", "res_id": draft.id, "target": "current",
        }
