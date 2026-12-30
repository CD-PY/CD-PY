"""ODOO-50: Early Bird / Standard / VIP ticket tier pricing policy (BR-01)."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

TICKET_TIER_SELECTION = [
    ("early_bird", "Early Bird"),
    ("standard", "Tiêu chuẩn (Standard)"),
    ("vip", "VIP"),
]

TICKET_TIER_STATUS_SELECTION = [
    ("standard", "Giá thường"),
    ("upcoming", "Sắp mở ưu đãi"),
    ("active", "Đang ưu đãi"),
    ("expired", "Hết hạn ưu đãi"),
]


class EventEventTicketPolicy(models.Model):
    _inherit = "event.event.ticket"

    cdpy_price_tier = fields.Selection(
        selection=TICKET_TIER_SELECTION,
        string="Đợt / Hạng giá",
        default="standard",
        required=True,
    )
    cdpy_regular_price = fields.Float(
        string="Giá gốc (VND)",
        default=0.0,
        help="Giá niêm yết ngoài khung thời gian ưu đãi Early Bird.",
    )
    cdpy_promo_price = fields.Float(
        string="Giá ưu đãi (VND)",
        default=0.0,
        help="Giá áp dụng trong khung thời gian ưu đãi (Early Bird / khuyến mãi theo đợt).",
    )
    cdpy_promo_date_start = fields.Datetime(
        string="Bắt đầu ưu đãi",
    )
    cdpy_promo_date_end = fields.Datetime(
        string="Kết thúc ưu đãi",
    )
    cdpy_tier_status = fields.Selection(
        selection=TICKET_TIER_STATUS_SELECTION,
        string="Trạng thái giá",
        compute="_compute_cdpy_effective_pricing",
    )
    cdpy_effective_price = fields.Float(
        string="Giá hiệu lực (VND)",
        compute="_compute_cdpy_effective_pricing",
        help="Giá tính động theo thời điểm thực tế từ Odoo ORM (BR-01).",
    )

    def _cdpy_resolve_pricing(self, at_dt=None):
        """Return (effective_price, tier_status) at a given UTC datetime."""
        self.ensure_one()
        now = at_dt or fields.Datetime.now()
        has_price_field = "price" in self._fields
        base_price = self.cdpy_regular_price
        if base_price <= 0 and has_price_field:
            base_price = float(getattr(self, "price", 0.0) or 0.0)

        promo_price = float(self.cdpy_promo_price or 0.0)
        start = self.cdpy_promo_date_start
        end = self.cdpy_promo_date_end

        if promo_price > 0 and (start or end):
            if start and now < start:
                return base_price, "upcoming"
            if end and now > end:
                return base_price, "expired"
            return promo_price, "active"

        if promo_price > 0:
            return promo_price, "active"

        return base_price, "standard"

    def cdpy_get_effective_price(self, at_dt=None):
        """Public ORM helper to fetch real-time ticket price (BR-01)."""
        self.ensure_one()
        effective, _status = self._cdpy_resolve_pricing(at_dt=at_dt)
        return effective

    @api.depends(
        "cdpy_price_tier",
        "cdpy_regular_price",
        "cdpy_promo_price",
        "cdpy_promo_date_start",
        "cdpy_promo_date_end",
    )
    def _compute_cdpy_effective_pricing(self):
        now = fields.Datetime.now()
        for ticket in self:
            effective, status = ticket._cdpy_resolve_pricing(at_dt=now)
            ticket.cdpy_effective_price = effective
            ticket.cdpy_tier_status = status

    @api.constrains(
        "cdpy_regular_price",
        "cdpy_promo_price",
        "cdpy_promo_date_start",
        "cdpy_promo_date_end",
    )
    def _check_cdpy_pricing_policy(self):
        for ticket in self:
            if ticket.cdpy_regular_price < 0:
                raise ValidationError(_("Giá gốc không được âm."))
            if ticket.cdpy_promo_price < 0:
                raise ValidationError(_("Giá ưu đãi không được âm."))
            if (
                ticket.cdpy_promo_price > 0
                and ticket.cdpy_regular_price > 0
                and ticket.cdpy_promo_price > ticket.cdpy_regular_price
            ):
                raise ValidationError(
                    _("Giá ưu đãi Early Bird không được lớn hơn giá gốc.")
                )
            if (
                ticket.cdpy_promo_date_start
                and ticket.cdpy_promo_date_end
                and ticket.cdpy_promo_date_start > ticket.cdpy_promo_date_end
            ):
                raise ValidationError(
                    _("Thời điểm bắt đầu ưu đãi phải trước hoặc bằng thời điểm kết thúc.")
                )
