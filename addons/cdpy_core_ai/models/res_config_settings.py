import os
from uuid import uuid4

from odoo import _, fields, models
from odoo.exceptions import AccessError

from ..services.ai_client import AIClient


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    cdpy_ai_key_configured = fields.Boolean(
        string="Gemini API key configured",
        compute="_compute_cdpy_ai_key_configured",
        groups="base.group_system",
    )

    def _compute_cdpy_ai_key_configured(self):
        # Only a presence flag leaves the server; never put the key in a view.
        key = None
        if self.env.user.has_group("base.group_system"):
            key = os.getenv("AI_API_KEY") or self.env["ir.config_parameter"].get_param(
                "cdpy_core_ai.ai_api_key",
            )
        configured = bool(key and key != "change-me-in-local-env")
        for settings in self:
            settings.cdpy_ai_key_configured = configured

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
