from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError


class CdpyEventCancelWizard(models.TransientModel):
    _name = "cdpy.event.cancel.wizard"
    _description = "Wizard hủy sự kiện bắt buộc nhập lý do"

    event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện",
        required=True,
        readonly=True,
    )
    cancel_reason = fields.Text(
        string="Lý do hủy sự kiện",
        required=True,
    )

    def action_confirm_cancel(self):
        self.ensure_one()
        if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
            raise AccessError(
                _("Chỉ Trưởng ban / Gate Approver mới có quyền xác nhận hủy sự kiện (BR-04).")
            )
        reason = (self.cancel_reason or "").strip()
        if not reason:
            raise UserError(
                _("Bắt buộc nhập lý do hủy sự kiện trước khi xác nhận.")
            )
        cancel_stage = self.event_id._get_cancel_stage()
        if not cancel_stage:
            raise UserError(
                _(
                    "Không tìm thấy giai đoạn 'Đã hủy' (Cancelled) trong cấu hình Event Stage "
                    "để hoàn tất hủy sự kiện."
                )
            )
        self.event_id.with_context(cdpy_cancel_logged=True).write(
            {
                "cdpy_cancel_reason": reason,
                "stage_id": cancel_stage.id,
                "is_published": False,
            }
        )
        body = Markup(
            "<p><strong>[Hủy sự kiện]</strong> Sự kiện đã được hủy bởi %s.</p>"
            "<p>Lý do hủy: %s</p>"
        ) % (self.env.user.name, reason)
        self.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        return {"type": "ir.actions.act_window_close"}
