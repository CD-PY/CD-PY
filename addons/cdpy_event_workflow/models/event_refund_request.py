"""ODOO-50: Attendee refund / cancellation request audit workflow (BR-01, BR-04)."""
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

REFUND_SOURCE_SELECTION = [
    ("event_cancelled", "BTC hủy sự kiện"),
    ("attendee_request", "Khách yêu cầu lẻ"),
]

REFUND_STATE_SELECTION = [
    ("pending_review", "Chờ duyệt"),
    ("approved", "Đã duyệt hủy vé"),
    ("refunded", "Đã hoàn tiền"),
    ("rejected", "Từ chối"),
]


class CdpyEventRefundRequest(models.Model):
    _name = "cdpy.event.refund.request"
    _description = "Yêu cầu hoàn / hủy vé sự kiện"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(
        string="Mã yêu cầu",
        default="Mới",
        readonly=True,
        copy=False,
    )
    event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện",
        required=True,
        ondelete="cascade",
        index=True,
        tracking=True,
    )
    registration_id = fields.Many2one(
        comodel_name="event.registration",
        string="Đăng ký vé",
        ondelete="set null",
        index=True,
    )
    ticket_id = fields.Many2one(
        comodel_name="event.event.ticket",
        string="Hạng vé",
        ondelete="set null",
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Khách hàng",
        ondelete="set null",
    )
    attendee_name = fields.Char(
        string="Tên người tham dự",
        required=True,
    )
    attendee_email = fields.Char(
        string="Email liên hệ",
    )
    ticket_order_ref = fields.Char(
        string="Mã đơn thanh toán (PayOS/QR)",
        help="Liên kết mềm tới cdpy.ticket.order.ref_code khi có module CRM Automation.",
    )
    refund_amount = fields.Float(
        string="Số tiền hoàn dự kiến (VND)",
        default=0.0,
    )
    source = fields.Selection(
        selection=REFUND_SOURCE_SELECTION,
        string="Nguồn phát sinh",
        required=True,
        default="attendee_request",
        tracking=True,
    )
    reason = fields.Text(
        string="Lý do hoàn / hủy vé",
        required=True,
    )
    state = fields.Selection(
        selection=REFUND_STATE_SELECTION,
        string="Trạng thái",
        default="pending_review",
        required=True,
        index=True,
        tracking=True,
    )
    requested_by = fields.Many2one(
        comodel_name="res.users",
        string="Người tạo yêu cầu",
        default=lambda self: self.env.user,
        readonly=True,
    )
    approver_id = fields.Many2one(
        comodel_name="res.users",
        string="Người duyệt",
        readonly=True,
    )
    approved_at = fields.Datetime(
        string="Thời gian duyệt",
        readonly=True,
    )
    refunded_at = fields.Datetime(
        string="Thời gian hoàn tiền",
        readonly=True,
    )
    notified_at = fields.Datetime(
        string="Thời gian gửi email",
        readonly=True,
    )
    note = fields.Text(
        string="Ghi chú duyệt / Lý do từ chối",
    )

    @api.model_create_multi
    def create(self, vals_list):
        reg_ids = [
            int(v["registration_id"]) for v in vals_list if v.get("registration_id")
        ]
        if reg_ids:
            existing = self.search(
                [
                    ("registration_id", "in", reg_ids),
                    ("state", "!=", "rejected"),
                ]
            )
            if existing:
                taken = {r.registration_id.id for r in existing}
                for vals in vals_list:
                    rid = vals.get("registration_id")
                    if rid and int(rid) in taken:
                        raise UserError(
                            _("Đăng ký vé này đã có yêu cầu hoàn/hủy đang mở hoặc đã duyệt.")
                        )
        # Fill attendee metadata from registration when omitted
        reg_map = {}
        if reg_ids:
            regs = self.env["event.registration"].browse(list(set(reg_ids))).exists()
            reg_map = {r.id: r for r in regs}
        for vals in vals_list:
            if vals.get("registration_id") and int(vals["registration_id"]) in reg_map:
                reg = reg_map[int(vals["registration_id"])]
                vals.setdefault("event_id", reg.event_id.id)
                vals.setdefault("ticket_id", reg.event_ticket_id.id if reg.event_ticket_id else False)
                vals.setdefault("partner_id", reg.partner_id.id if reg.partner_id else False)
                vals.setdefault("attendee_name", reg.name or "Khách tham dự")
                vals.setdefault("attendee_email", reg.email or False)
            if vals.get("refund_amount", 0.0) and float(vals["refund_amount"]) < 0:
                raise UserError(_("Số tiền hoàn không được âm."))
        records = super().create(vals_list)
        for rec in records:
            if not rec.name or rec.name == "Mới":
                rec.sudo().write({"name": f"RF-{rec.id:05d}"})
        return records

    @api.constrains("refund_amount")
    def _check_refund_amount(self):
        for rec in self:
            if rec.refund_amount < 0:
                raise UserError(_("Số tiền hoàn không được âm."))

    def _check_approver_group(self, action_label):
        if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
            raise AccessError(
                _("Chỉ Trưởng ban / Gate Approver mới có quyền %s (BR-04).", action_label)
            )

    def _soft_cancel_linked_ticket_order(self):
        """Softly mark a pending cdpy.ticket.order as cancelled when CRM module is installed."""
        if "cdpy.ticket.order" not in self.env:
            return
        refs = [r.ticket_order_ref.strip() for r in self if r.ticket_order_ref]
        if not refs:
            return
        orders = self.env["cdpy.ticket.order"].sudo().search(
            [("ref_code", "in", refs), ("state", "=", "pending")]
        )
        if orders:
            orders.write({"state": "cancelled"})

    def action_approve(self):
        self._check_approver_group("duyệt yêu cầu hoàn / hủy vé")
        now = fields.Datetime.now()
        regs_to_cancel = self.env["event.registration"]
        for rec in self:
            if rec.state != "pending_review":
                raise UserError(_("Chỉ có thể duyệt yêu cầu đang ở trạng thái 'Chờ duyệt'."))
            rec.write(
                {
                    "state": "approved",
                    "approver_id": self.env.user.id,
                    "approved_at": now,
                }
            )
            if rec.registration_id and rec.registration_id.state != "cancel":
                regs_to_cancel |= rec.registration_id
            rec.message_post(
                body=Markup("<p><strong>[Duyệt hủy vé]</strong> %s đã phê duyệt yêu cầu.</p>")
                % escape(self.env.user.name),
                subtype_xmlid="mail.mt_note",
            )
        if regs_to_cancel:
            regs_to_cancel.write({"state": "cancel"})
        self._soft_cancel_linked_ticket_order()
        return True

    def action_mark_refunded(self):
        self._check_approver_group("xác nhận đã hoàn tiền")
        now = fields.Datetime.now()
        for rec in self:
            if rec.state != "approved":
                raise UserError(_("Chỉ có thể đánh dấu hoàn tiền cho yêu cầu đã duyệt."))
            rec.write(
                {
                    "state": "refunded",
                    "refunded_at": now,
                }
            )
            rec.message_post(
                body=Markup("<p><strong>[Hoàn tiền]</strong> %s đã xác nhận hoàn tiền (%s VND).</p>")
                % (escape(self.env.user.name), f"{rec.refund_amount:,.0f}"),
                subtype_xmlid="mail.mt_note",
            )
        return True

    def action_reject(self):
        self._check_approver_group("từ chối yêu cầu hoàn / hủy vé")
        for rec in self:
            if rec.state != "pending_review":
                raise UserError(_("Chỉ có thể từ chối yêu cầu đang ở trạng thái 'Chờ duyệt'."))
            if not (rec.note or "").strip():
                raise UserError(_("Vui lòng nhập lý do từ chối vào ô 'Ghi chú duyệt / Lý do từ chối'."))
            rec.write(
                {
                    "state": "rejected",
                    "approver_id": self.env.user.id,
                    "approved_at": fields.Datetime.now(),
                }
            )
            rec.message_post(
                body=Markup("<p><strong>[Từ chối]</strong> %s — Lý do: %s</p>")
                % (escape(self.env.user.name), escape(rec.note.strip())),
                subtype_xmlid="mail.mt_note",
            )
        return True

    def unlink(self):
        raise UserError(_("Không được xóa bản ghi yêu cầu hoàn / hủy vé (bảo toàn audit log BR-04)."))


class EventEventRefund(models.Model):
    _inherit = "event.event"

    cdpy_refund_request_ids = fields.One2many(
        comodel_name="cdpy.event.refund.request",
        inverse_name="event_id",
        string="Yêu cầu hoàn / hủy vé",
    )
