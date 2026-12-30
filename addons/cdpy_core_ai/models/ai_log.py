from odoo import _, fields, models
from odoo.exceptions import UserError


class CDAILog(models.Model):
    _name = "cdpy.ai.log"
    _description = "CD-PY AI call audit"
    _rec_name = "correlation_id"
    _order = "id desc"

    correlation_id = fields.Char(required=True, index=True, size=64, readonly=True)
    feature_module = fields.Char(required=True, size=32, readonly=True)
    provider = fields.Char(default="gemini", required=True, size=32, readonly=True)
    model_name = fields.Char(size=64, readonly=True)
    # Scalar reference: the core must install without the event addon.
    event_id = fields.Integer(readonly=True)
    actor_user_id = fields.Many2one("res.users", ondelete="set null", readonly=True)
    status = fields.Selection(
        [(v, v) for v in ("success", "timeout", "api_error", "invalid_output", "disabled")],
        required=True, readonly=True,
    )
    fallback_triggered = fields.Boolean(readonly=True)
    latency_ms = fields.Integer(readonly=True)
    prompt_tokens = fields.Integer(readonly=True)
    completion_tokens = fields.Integer(readonly=True)
    error_summary = fields.Char(size=500, readonly=True)

    def unlink(self):
        raise UserError(_("AI audit entries cannot be deleted."))
