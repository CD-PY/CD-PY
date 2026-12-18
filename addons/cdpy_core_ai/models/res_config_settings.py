from uuid import uuid4

from odoo import _, models
from odoo.exceptions import AccessError

from ..services.ai_client import AIClient


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    def action_test_ai_connection(self):
        if not (self.env.user.has_group("base.group_system") or
                self.env.user.has_group("cdpy_core_ai.group_cdpy_ai_admin")):
            raise AccessError(_("Only AI administrators may test this connection."))
        self.ensure_one()
        result = AIClient(self.env).generate_structured({
            "correlation_id": uuid4().hex,
            "feature_module": "crm_automation",
            "actor_scope": "internal_crm",
            "system_instruction": "Classify the synthetic test message using the output schema.",
            "orm_context": {},
            "user_message": "Buổi thử nghiệm rất tốt.",
            "response_schema_name": "ChatSentimentOutput",
        })
        if result["status"] != "success":
            # Return a notification so the audit log is not rolled back.
            message = _("Gemini connection test failed: %s", result["error_code"])
            kind = "warning"
        else:
            message = _("Gemini returned a valid structured response.")
            kind = "success"
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": _("Gemini test"), "message": message, "type": kind},
        }
