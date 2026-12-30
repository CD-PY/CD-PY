"""Server-authoritative ticket reservation & PayOS payment tracking model (ODOO-34)."""
from odoo import fields, models


class CdpyTicketOrder(models.Model):
    _name = "cdpy.ticket.order"
    _description = "CDPY Ticket Order (PayOS / VietQR)"
    _order = "id desc"

    order_code = fields.Char(string="PayOS Order Code", required=True, index=True, copy=False)
    ref_code = fields.Char(string="Mã tham chiếu", required=True, index=True, copy=False)
    channel_id = fields.Many2one("discuss.channel", string="Phiên chat", ondelete="set null", index=True)
    event_id = fields.Many2one("event.event", string="Sự kiện", required=True, ondelete="cascade", index=True)
    ticket_id = fields.Many2one("event.event.ticket", string="Hạng vé", required=True, ondelete="restrict")
    partner_id = fields.Many2one("res.partner", string="Khách hàng", ondelete="set null")
    lead_id = fields.Many2one("crm.lead", string="Lead CRM", ondelete="set null")
    quantity = fields.Integer(string="Số lượng", required=True, default=1)
    unit_price = fields.Integer(string="Đơn giá (VND)", required=True, default=0)
    subtotal_amount = fields.Integer(string="Tạm tính (VND)", default=0)
    discount_code_id = fields.Many2one("cdpy.discount.code", string="Mã giảm giá", ondelete="set null")
    discount_code_str = fields.Char(string="Mã đã áp")
    discount_amount = fields.Integer(string="Số tiền giảm (VND)", default=0)
    amount_expected = fields.Integer(string="Tổng cần thanh toán (VND)", required=True, default=0)
    amount_paid = fields.Integer(string="Đã thanh toán (VND)", default=0)
    provider = fields.Selection(
        [
            ("payos", "PayOS (Real)"),
            ("vietqr_demo", "VietQR DEMO"),
            ("free", "Miễn phí"),
        ],
        string="Kênh thanh toán",
        required=True,
        default="vietqr_demo",
    )
    state = fields.Selection(
        [
            ("pending", "Chờ thanh toán"),
            ("paid", "Đã thanh toán"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái",
        required=True,
        default="pending",
        index=True,
    )
    checkout_url = fields.Char(string="Link thanh toán PayOS")
    payment_link_id = fields.Char(string="PayOS Link ID")
    paid_at = fields.Datetime(string="Thời gian xác nhận")
    registrations_created = fields.Boolean(string="Đã tạo đăng ký vé", default=False)

    _order_code_unique = models.Constraint(
        "UNIQUE(order_code)",
        "Order code must be unique.",
    )

    def _sync_event_registrations(self):
        """Idempotently create event.registration seats so Odoo ticket availability decrements accurately."""
        self.ensure_one()
        if self.registrations_created or not self.event_id or not self.ticket_id or self.quantity <= 0:
            return
        partner = self.partner_id
        name = (partner.name if partner else "") or (self.lead_id.contact_name if self.lead_id else "") or "Khách hàng"
        email = (partner.email if partner else "") or (self.lead_id.email_from if self.lead_id else "") or False
        phone = (partner.phone if partner else "") or (self.lead_id.phone if self.lead_id else "") or False
        reg_vals = [
            {
                "event_id": self.event_id.id,
                "event_ticket_id": self.ticket_id.id,
                "partner_id": partner.id if partner else False,
                "name": name if self.quantity == 1 else f"{name} ({i + 1}/{self.quantity})",
                "email": email,
                "phone": phone,
                "state": "open",
            }
            for i in range(self.quantity)
        ]
        self.env["event.registration"].sudo().create(reg_vals)
        self.sudo().write({"registrations_created": True})

    def _mark_paid(self, amount_paid):
        """Idempotently mark order PAID when verified server-side via PayOS webhook/polling."""
        self.ensure_one()
        paid_int = int(round(float(amount_paid or 0)))
        if paid_int < self.amount_expected:
            return False
        if self.state == "paid":
            self._sync_event_registrations()
            return True
        self.sudo().write(
            {
                "state": "paid",
                "amount_paid": paid_int,
                "paid_at": fields.Datetime.now(),
            }
        )
        self._sync_event_registrations()
        if self.lead_id:
            note = (
                f"✅ Đã thanh toán qua PayOS | Mã: {self.ref_code} | "
                f"OrderCode: {self.order_code} | Số tiền: {paid_int:,} VND"
            )
            desc = (self.lead_id.description or "").strip()
            self.lead_id.sudo().write({"description": f"{desc}\n{note}".strip() if desc else note})
        return True
