import logging

from markupsafe import Markup, escape

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)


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
    create_refund_requests = fields.Boolean(
        string="Tự động tạo yêu cầu hoàn/hủy vé cho khách đã đăng ký",
        default=True,
    )
    notify_attendees = fields.Boolean(
        string="Gửi email thông báo hủy sự kiện cho khách",
        default=True,
    )

    def _collect_paid_order_map(self, event):
        """Softly map partner_id/email -> paid cdpy.ticket.order when CRM Automation is installed."""
        if "cdpy.ticket.order" not in self.env:
            return {}, {}
        orders = self.env["cdpy.ticket.order"].sudo().search(
            [("event_id", "=", event.id), ("state", "=", "paid")],
            order="id desc",
        )
        by_partner = {}
        by_email = {}
        for order in orders:
            if order.partner_id and order.partner_id.id not in by_partner:
                by_partner[order.partner_id.id] = order
            email = (order.partner_id.email or "").strip().lower() if order.partner_id else ""
            if email and email not in by_email:
                by_email[email] = order
        return by_partner, by_email

    def _process_cancellation_follow_up(self, event, reason):
        """Batch-create refund requests (idempotent) and queue cancellation emails (BR-05 safe)."""
        regs = self.env["event.registration"].search(
            [("event_id", "=", event.id), ("state", "in", ("open", "done"))]
        )
        if not regs:
            return 0, 0

        created_requests = self.env["cdpy.event.refund.request"]
        if self.create_refund_requests:
            existing = self.env["cdpy.event.refund.request"].search(
                [
                    ("registration_id", "in", regs.ids),
                    ("state", "!=", "rejected"),
                ]
            )
            existing_reg_ids = {r.registration_id.id for r in existing}
            by_partner, by_email = self._collect_paid_order_map(event)

            vals_list = []
            for reg in regs:
                if reg.id in existing_reg_ids:
                    continue
                email_key = (reg.email or "").strip().lower()
                linked_order = (
                    by_partner.get(reg.partner_id.id) if reg.partner_id else None
                ) or (by_email.get(email_key) if email_key else None)
                if linked_order:
                    order_ref = linked_order.ref_code
                    refund_amount = float(linked_order.amount_paid or linked_order.amount_expected or 0.0)
                else:
                    order_ref = False
                    refund_amount = (
                        reg.event_ticket_id.cdpy_get_effective_price()
                        if reg.event_ticket_id
                        else 0.0
                    )
                vals_list.append(
                    {
                        "event_id": event.id,
                        "registration_id": reg.id,
                        "ticket_id": reg.event_ticket_id.id if reg.event_ticket_id else False,
                        "partner_id": reg.partner_id.id if reg.partner_id else False,
                        "attendee_name": reg.name or "Khách tham dự",
                        "attendee_email": reg.email or False,
                        "ticket_order_ref": order_ref,
                        "refund_amount": refund_amount,
                        "source": "event_cancelled",
                        "reason": reason,
                        "state": "pending_review",
                    }
                )
            if vals_list:
                created_requests = self.env["cdpy.event.refund.request"].create(vals_list)

        queued_emails = 0
        if self.notify_attendees:
            unique_emails = sorted(
                {
                    (reg.email or "").strip()
                    for reg in regs
                    if reg.email and "@" in reg.email
                }
            )
            if unique_emails:
                try:
                    body_html = (
                        f"<p>Kính gửi Quý khách,</p>"
                        f"<p>Sự kiện <strong>{escape(event.name)}</strong> đã được Ban tổ chức hủy.</p>"
                        f"<p><strong>Lý do:</strong> {escape(reason)}</p>"
                        f"<p>Yêu cầu hoàn / hủy vé của Quý khách đã được ghi nhận để Ban tổ chức xử lý theo quy định.</p>"
                    )
                    mail_vals = [
                        {
                            "subject": _("[Thông báo hủy sự kiện] %s", event.name),
                            "email_to": email_to,
                            "body_html": body_html,
                            "auto_delete": False,
                        }
                        for email_to in unique_emails
                    ]
                    self.env["mail.mail"].sudo().create(mail_vals)
                    queued_emails = len(mail_vals)
                    if created_requests:
                        created_requests.write({"notified_at": fields.Datetime.now()})
                except Exception as exc:
                    # Preserve event cancellation even if mail queueing fails (BR-05, no PII in log).
                    _logger.warning(
                        "CDPY cancellation mail queueing failed for event %s (%s)",
                        event.id,
                        type(exc).__name__,
                    )
        return len(created_requests), queued_emails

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
        refund_count, mail_count = self._process_cancellation_follow_up(self.event_id, reason)
        body = Markup(
            "<p><strong>[Hủy sự kiện]</strong> Sự kiện đã được hủy bởi %s.</p>"
            "<p>Lý do hủy: %s</p>"
            "<p>Đã tạo %s yêu cầu hoàn/hủy vé và xếp hàng %s email thông báo.</p>"
        ) % (escape(self.env.user.name), escape(reason), refund_count, mail_count)
        self.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        return {"type": "ir.actions.act_window_close"}
