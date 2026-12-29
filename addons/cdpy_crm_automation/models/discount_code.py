"""Server-authoritative ticket discount / promo codes for CD-PY chatbox & PayOS."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class CdpyDiscountCode(models.Model):
    _name = "cdpy.discount.code"
    _description = "CDPY Ticket Discount Code"
    _order = "id desc"

    code = fields.Char(string="Mã giảm giá", required=True, index=True, copy=False)
    name = fields.Char(string="Tên chương trình", required=True)
    active = fields.Boolean(string="Đang hoạt động", default=True)
    discount_type = fields.Selection(
        [
            ("percent", "Theo phần trăm (%)"),
            ("fixed", "Số tiền cố định (VND)"),
        ],
        string="Loại giảm",
        required=True,
        default="percent",
    )
    discount_value = fields.Float(string="Giá trị giảm", required=True, default=10.0)
    event_id = fields.Many2one(
        "event.event",
        string="Áp dụng cho sự kiện",
        help="Để trống nếu áp dụng cho tất cả sự kiện.",
        ondelete="set null",
    )
    date_start = fields.Datetime(string="Hiệu lực từ")
    date_end = fields.Datetime(string="Hết hạn lúc")
    min_amount = fields.Integer(string="Đơn tối thiểu (VND)", default=0)
    max_uses = fields.Integer(
        string="Số lượt tối đa",
        default=0,
        help="Nhập 0 nếu không giới hạn số lượt sử dụng.",
    )
    used_count = fields.Integer(string="Đã sử dụng", default=0, readonly=True)

    _code_unique = models.Constraint(
        "UNIQUE(code)",
        "Mã giảm giá đã tồn tại. Vui lòng chọn mã khác.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = str(vals["code"]).strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("code"):
            vals["code"] = str(vals["code"]).strip().upper()
        return super().write(vals)

    @api.constrains("discount_type", "discount_value", "max_uses", "min_amount")
    def _check_discount_values(self):
        for rec in self:
            if rec.discount_value <= 0:
                raise ValidationError(_("Giá trị giảm phải lớn hơn 0."))
            if rec.discount_type == "percent" and rec.discount_value > 100:
                raise ValidationError(_("Phần trăm giảm giá không được vượt quá 100%."))
            if rec.max_uses < 0:
                raise ValidationError(_("Số lượt tối đa không được âm."))
            if rec.min_amount < 0:
                raise ValidationError(_("Đơn tối thiểu không được âm."))

    def _evaluate(self, event, subtotal_amount):
        """Return (ok, message, discount_amount, final_amount) strictly server-side."""
        self.ensure_one()
        subtotal = max(0, int(round(float(subtotal_amount or 0))))
        now = fields.Datetime.now()

        if not self.active:
            return False, _("Mã giảm giá này đã tạm ngưng."), 0, subtotal
        if self.event_id and (not event or self.event_id.id != event.id):
            return False, _("Mã %s chỉ áp dụng cho sự kiện: %s.", self.code, self.event_id.name), 0, subtotal
        if self.date_start and now < self.date_start:
            return False, _("Mã %s chưa đến thời gian áp dụng.", self.code), 0, subtotal
        if self.date_end and now > self.date_end:
            return False, _("Mã %s đã hết hạn sử dụng.", self.code), 0, subtotal
        if self.max_uses > 0 and self.used_count >= self.max_uses:
            return False, _("Mã %s đã hết lượt sử dụng.", self.code), 0, subtotal
        if self.min_amount > 0 and subtotal < self.min_amount:
            return (
                False,
                _("Đơn tối thiểu để dùng mã %s là %s đ.", self.code, f"{self.min_amount:,}"),
                0,
                subtotal,
            )

        if self.discount_type == "percent":
            discount = int(round(subtotal * (self.discount_value / 100.0)))
        else:
            discount = int(round(self.discount_value))

        discount = max(0, min(discount, subtotal))
        final_amount = max(0, subtotal - discount)
        label = (
            f"{self.discount_value:g}%"
            if self.discount_type == "percent"
            else f"{int(round(self.discount_value)):,} đ"
        )
        msg = _("Đã áp dụng mã %s (giảm %s = -%s đ).", self.code, label, f"{discount:,}")
        return True, msg, discount, final_amount
