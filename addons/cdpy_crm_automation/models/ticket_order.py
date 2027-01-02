"""Server-authoritative ticket reservation, PayOS payment tracking & Vietnamese e-ticket confirmation email (ODOO-34)."""
import html
import logging
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from odoo import _, fields, models

_logger = logging.getLogger(__name__)

DEFAULT_VN_TZ = "Asia/Ho_Chi_Minh"
_VN_EQUIVALENT_TZS = {"Asia/Ho_Chi_Minh", "Asia/Saigon", "Asia/Bangkok"}


class EventRegistration(models.Model):
    _inherit = "event.registration"

    def _update_mail_schedulers(self):
        """Skip Odoo's default English after_sub email when CD-PY sends its own Vietnamese confirmation email."""
        if self.env.context.get("cdpy_skip_after_sub_mail"):
            return
        return super()._update_mail_schedulers()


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
    registration_ids = fields.Many2many(
        "event.registration",
        string="Vé đăng ký đã cấp",
        copy=False,
    )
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
    confirmation_email_sent = fields.Boolean(string="Đã gửi email xác nhận vé", default=False)
    confirmation_email_sent_at = fields.Datetime(string="Thời gian gửi email xác nhận")

    _order_code_unique = models.Constraint(
        "UNIQUE(order_code)",
        "Order code must be unique.",
    )

    def _resolve_customer_contact(self):
        """Return (name, email, phone) resolved cleanly from partner, lead, or registrations."""
        self.ensure_one()
        partner = self.partner_id
        lead = self.lead_id
        first_reg = self.registration_ids[:1]
        name = (
            (partner.name if partner else "")
            or (lead.contact_name if lead else "")
            or (first_reg.name if first_reg else "")
            or "Quý khách"
        ).strip()
        email = (
            (partner.email if partner else "")
            or (lead.email_from if lead else "")
            or (first_reg.email if first_reg else "")
            or ""
        ).strip()
        phone = (
            (partner.phone if partner else "")
            or (lead.phone if lead else "")
            or (first_reg.phone if first_reg else "")
            or ""
        ).strip()
        return name, email, phone

    def _resolve_confirmation_sender(self):
        """Pick an SMTP-verified sender compatible with Brevo/Gmail from_filter."""
        icp = self.env["ir.config_parameter"].sudo()
        sender = (icp.get_param("mail.default.from") or "").strip()
        if not sender:
            smtp_server = self.env["ir.mail_server"].sudo().search(
                [("active", "=", True)], order="sequence, id", limit=1
            )
            if smtp_server:
                sender = (smtp_server.from_filter or smtp_server.smtp_user or "").strip()
                if "," in sender:
                    sender = sender.split(",", 1)[0].strip()
        if sender and "<" not in sender and "@" in sender:
            sender = f"Ban tổ chức Sự kiện CD-PY <{sender}>"
        return sender

    @staticmethod
    def _format_vnd(amount):
        val = int(round(float(amount or 0)))
        if val <= 0:
            return "Miễn phí (0 đ)"
        return f"{val:,}".replace(",", ".") + " đ"

    @staticmethod
    def _to_local_dt(dt_val, tz_name=DEFAULT_VN_TZ):
        if not dt_val:
            return None, "giờ Việt Nam"
        resolved_tz = (tz_name or DEFAULT_VN_TZ).strip()
        try:
            tz = ZoneInfo(resolved_tz)
        except ZoneInfoNotFoundError:
            resolved_tz = DEFAULT_VN_TZ
            tz = ZoneInfo(DEFAULT_VN_TZ)
        aware_utc = dt_val.replace(tzinfo=timezone.utc) if dt_val.tzinfo is None else dt_val
        tz_label = "giờ Việt Nam" if resolved_tz in _VN_EQUIVALENT_TZS else resolved_tz
        return aware_utc.astimezone(tz), tz_label

    def _format_event_schedule(self, event):
        if not event or not event.date_begin:
            return "Đang cập nhật"
        tz_name = event.date_tz or DEFAULT_VN_TZ
        begin_local, tz_label = self._to_local_dt(event.date_begin, tz_name)
        end_local, _ = self._to_local_dt(event.date_end, tz_name)
        if begin_local and end_local:
            if begin_local.date() == end_local.date():
                return (
                    f"{begin_local.strftime('%H:%M')} – {end_local.strftime('%H:%M')} "
                    f"ngày {begin_local.strftime('%d/%m/%Y')} ({tz_label})"
                )
            return (
                f"{begin_local.strftime('%H:%M %d/%m/%Y')} – "
                f"{end_local.strftime('%H:%M %d/%m/%Y')} ({tz_label})"
            )
        return f"{begin_local.strftime('%H:%M ngày %d/%m/%Y')} ({tz_label})"

    def _format_venue(self, event):
        if not event or not event.address_id:
            return "Đang cập nhật"
        addr = event.address_id
        parts = [
            p.strip()
            for p in (
                addr.name or "",
                addr.street or "",
                addr.city or "",
                addr.country_id.name if addr.country_id else "",
            )
            if p and p.strip()
        ]
        # Deduplicate adjacent identical segments (e.g. name already contains street)
        unique_parts = []
        for p in parts:
            if not any(p.lower() in existing.lower() for existing in unique_parts):
                unique_parts.append(p)
        return ", ".join(unique_parts) or "Đang cập nhật"

    def _sync_event_registrations(self):
        """Idempotently create event.registration seats without triggering duplicate English after_sub emails."""
        self.ensure_one()
        if self.registrations_created or not self.event_id or not self.ticket_id or self.quantity <= 0:
            return self.registration_ids
        name, email, phone = self._resolve_customer_contact()
        reg_vals = [
            {
                "event_id": self.event_id.id,
                "event_ticket_id": self.ticket_id.id,
                "partner_id": self.partner_id.id if self.partner_id else False,
                "name": name if self.quantity == 1 else f"{name} ({i + 1}/{self.quantity})",
                "email": email or False,
                "phone": phone or False,
                "state": "open",
            }
            for i in range(self.quantity)
        ]
        regs = self.env["event.registration"].with_context(cdpy_skip_after_sub_mail=True).sudo().create(reg_vals)

        # Mark any after_sub event.mail scheduler rows as already sent so background cron
        # does not send Odoo's default English registration email on top of our Vietnamese e-ticket.
        if regs and "event.mail" in self.env and "event.mail.registration" in self.env:
            after_sub_schedulers = self.env["event.mail"].sudo().search([
                ("event_id", "=", self.event_id.id),
                ("interval_type", "=", "after_sub"),
            ])
            if after_sub_schedulers:
                mail_reg_model = self.env["event.mail.registration"].sudo()
                now = fields.Datetime.now()
                existing_pairs = set(
                    mail_reg_model.search([
                        ("scheduler_id", "in", after_sub_schedulers.ids),
                        ("registration_id", "in", regs.ids),
                    ]).mapped(lambda r: (r.scheduler_id.id, r.registration_id.id))
                )
                to_mark = [
                    {
                        "scheduler_id": sched.id,
                        "registration_id": reg.id,
                        "scheduled_date": now,
                        "mail_sent": True,
                    }
                    for sched in after_sub_schedulers
                    for reg in regs
                    if (sched.id, reg.id) not in existing_pairs
                ]
                if to_mark:
                    mail_reg_model.create(to_mark)

        self.sudo().write({
            "registrations_created": True,
            "registration_ids": [(6, 0, regs.ids)],
        })
        return regs

    def _build_confirmation_email_html(self, customer_name, customer_email, customer_phone):
        """Render clean, responsive Vietnamese HTML payment confirmation & e-ticket email."""
        self.ensure_one()
        ev = self.event_id
        ticket = self.ticket_id
        is_free = self.provider == "free" or int(self.amount_expected or 0) <= 0
        paid_amount = int(self.amount_paid or self.amount_expected or 0)
        subtotal = int(self.subtotal_amount or (int(self.unit_price or 0) * int(self.quantity or 1)))
        discount_amt = int(self.discount_amount or 0)

        esc = html.escape
        ev_name = esc(ev.name if ev else "Sự kiện CD-PY")
        cust_name_esc = esc(customer_name or "Quý khách")
        cust_email_esc = esc(customer_email or "")
        cust_phone_esc = esc(customer_phone or "")
        ticket_name_esc = esc(ticket.name if ticket else "Vé tham dự")
        ref_esc = esc(self.ref_code or "")
        order_code_esc = esc(self.order_code or "")
        schedule_esc = esc(self._format_event_schedule(ev))
        venue_esc = esc(self._format_venue(ev))

        paid_local, paid_tz_label = self._to_local_dt(
            self.paid_at or fields.Datetime.now(),
            (ev.date_tz if ev else DEFAULT_VN_TZ) or DEFAULT_VN_TZ,
        )
        paid_at_esc = esc(
            f"{paid_local.strftime('%H:%M ngày %d/%m/%Y')} ({paid_tz_label})"
            if paid_local
            else ""
        )

        provider_labels = {
            "payos": "Chuyển khoản VietQR / PayOS",
            "vietqr_demo": "Chuyển khoản VietQR",
            "free": "Đăng ký miễn phí",
        }
        provider_esc = esc(provider_labels.get(self.provider, "Chuyển khoản ngân hàng"))

        banner_title = "Đăng ký vé thành công!" if is_free else "Thanh toán thành công!"
        banner_sub = (
            "Chỗ ngồi của bạn đã được xác nhận — dưới đây là thông tin vé điện tử"
            if is_free
            else "Đơn thanh toán đã được xác nhận — dưới đây là biên nhận & vé điện tử của bạn"
        )

        # Build individual attendee check-in ticket codes (barcodes)
        regs = self.registration_ids.sudo()
        barcode_items = []
        for idx, reg in enumerate(regs, start=1):
            code = esc(reg.barcode or f"{self.ref_code}-{idx}")
            attendee_label = esc(reg.name or customer_name)
            barcode_items.append(
                f"<tr>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #d1fae5;color:#065f46;font-size:13px;'>"
                f"Vé #{idx} ({attendee_label})</td>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #d1fae5;text-align:right;"
                f"font-family:Consolas,Menlo,monospace;font-weight:700;color:#047857;font-size:13px;'>"
                f"{code}</td>"
                f"</tr>"
            )
        barcode_block = ""
        if barcode_items:
            barcode_block = (
                "<div style='margin:14px 0 0;border-radius:10px;background:#ffffff;border:1px solid #a7f3d0;overflow:hidden;'>"
                "<div style='padding:7px 10px;background:#ecfdf5;font-size:12px;font-weight:700;color:#065f46;'>"
                "Mã vé điện tử / Check-in</div>"
                "<table style='width:100%;border-collapse:collapse;'>"
                + "".join(barcode_items)
                + "</table></div>"
            )

        discount_row = ""
        if discount_amt > 0:
            code_tag = f" ({esc(self.discount_code_str)})" if self.discount_code_str else ""
            discount_row = (
                f"<tr>"
                f"<td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Mã giảm giá{code_tag}</td>"
                f"<td style='padding:8px 0;text-align:right;font-weight:600;color:#059669;"
                f"border-bottom:1px solid #f1f5f9;'>-{esc(self._format_vnd(discount_amt))}</td>"
                f"</tr>"
            )

        phone_row = ""
        if cust_phone_esc:
            phone_row = (
                f"<tr>"
                f"<td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Số điện thoại</td>"
                f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>"
                f"{cust_phone_esc}</td>"
                f"</tr>"
            )

        order_code_meta = (
            f"<div style='margin-top:4px;font-size:12px;color:#047857;'>Mã giao dịch PayOS: "
            f"<strong style='font-family:Consolas,Menlo,monospace;'>{order_code_esc}</strong></div>"
            if (not is_free and order_code_esc)
            else ""
        )

        return (
            "<div style='margin:0;padding:28px 16px;background:#f1f5f9;"
            "font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Arial,sans-serif;'>"
            "<div style='max-width:580px;margin:0 auto;background:#ffffff;border-radius:16px;"
            "overflow:hidden;border:1px solid #e2e8f0;box-shadow:0 10px 28px rgba(15,23,42,0.07);'>"
            # Header
            "<div style='padding:26px 24px;background:linear-gradient(135deg,#059669,#10b981);text-align:center;'>"
            "<div style='display:inline-block;width:52px;height:52px;line-height:52px;"
            "border-radius:50%;background:rgba(255,255,255,0.22);font-size:26px;margin-bottom:10px;'>✅</div>"
            f"<div style='color:#ffffff;font-size:20px;font-weight:700;'>{banner_title}</div>"
            f"<div style='color:rgba(255,255,255,0.92);font-size:13px;margin-top:4px;'>{banner_sub}</div>"
            "</div>"
            # Body
            "<div style='padding:24px;color:#1e293b;font-size:14px;line-height:1.6;'>"
            f"<p style='margin:0 0 14px;'>Xin chào <strong>{cust_name_esc}</strong>,</p>"
            f"<p style='margin:0 0 18px;'>Cảm ơn bạn đã đăng ký tham dự sự kiện "
            f"<strong style='color:#0f172a;'>{ev_name}</strong>. Vé của bạn đã được xác nhận thành công.</p>"
            # E-Ticket Reference Box
            "<div style='margin:0 0 20px;padding:18px;border-radius:12px;background:#ecfdf5;"
            "border:1px dashed #34d399;text-align:center;'>"
            "<div style='font-size:12px;text-transform:uppercase;letter-spacing:0.8px;color:#047857;font-weight:600;'>"
            "Mã tham chiếu đặt vé</div>"
            f"<div style='margin-top:6px;font-family:Consolas,Menlo,monospace;font-size:24px;"
            f"font-weight:800;letter-spacing:2px;color:#065f46;'>{ref_esc}</div>"
            f"{order_code_meta}"
            f"{barcode_block}"
            "</div>"
            # Event info card
            "<div style='margin:0 0 20px;padding:14px 16px;border-radius:12px;background:#f8fafc;border:1px solid #e2e8f0;'>"
            "<div style='font-size:13px;font-weight:700;color:#0f172a;margin-bottom:8px;'>📅 Thông tin sự kiện</div>"
            f"<div style='font-size:13px;color:#334155;margin-bottom:4px;'><strong>Sự kiện:</strong> {ev_name}</div>"
            f"<div style='font-size:13px;color:#334155;margin-bottom:4px;'><strong>Thời gian:</strong> {schedule_esc}</div>"
            f"<div style='font-size:13px;color:#334155;'><strong>Địa điểm:</strong> {venue_esc}</div>"
            "</div>"
            # Payment breakdown table
            "<div style='font-size:13px;font-weight:700;color:#0f172a;margin-bottom:6px;'>🧾 Chi tiết đơn vé</div>"
            "<table style='width:100%;border-collapse:collapse;font-size:13px;margin-bottom:18px;'>"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Khách hàng</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;font-weight:600;border-bottom:1px solid #f1f5f9;'>{cust_name_esc}</td></tr>"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Email nhận vé</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>{cust_email_esc}</td></tr>"
            f"{phone_row}"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Hạng vé &amp; số lượng</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;font-weight:600;border-bottom:1px solid #f1f5f9;'>"
            f"{ticket_name_esc} × {int(self.quantity or 1)}</td></tr>"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Đơn giá</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>"
            f"{esc(self._format_vnd(self.unit_price))}</td></tr>"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Tạm tính</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>"
            f"{esc(self._format_vnd(subtotal))}</td></tr>"
            f"{discount_row}"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Hình thức</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>{provider_esc}</td></tr>"
            f"<tr><td style='padding:8px 0;color:#64748b;border-bottom:1px solid #f1f5f9;'>Thời điểm xác nhận</td>"
            f"<td style='padding:8px 0;text-align:right;color:#0f172a;border-bottom:1px solid #f1f5f9;'>{paid_at_esc}</td></tr>"
            f"<tr><td style='padding:10px 0 4px;font-weight:700;color:#0f172a;font-size:14px;'>Tổng đã thanh toán</td>"
            f"<td style='padding:10px 0 4px;text-align:right;font-weight:800;color:#059669;font-size:16px;'>"
            f"{esc(self._format_vnd(paid_amount))}</td></tr>"
            "</table>"
            "<p style='margin:0;font-size:12.5px;color:#475569;'>"
            "📌 Vui lòng lưu lại email này cùng <strong>mã tham chiếu / mã vé điện tử</strong> để xuất trình khi tham dự. "
            "Nếu cần hỗ trợ thêm, bạn có thể nhắn trực tiếp tại khung chat trên trang sự kiện.</p>"
            "</div>"
            # Footer
            "<div style='padding:14px 24px;background:#f8fafc;border-top:1px solid #e2e8f0;"
            "text-align:center;font-size:11px;color:#64748b;'>"
            "Email xác nhận tự động từ <strong>Ban tổ chức Sự kiện CD-PY</strong> · Vui lòng không trả lời trực tiếp email này."
            "</div></div></div>"
        )

    def _send_payment_confirmation_email(self, force=False):
        """Idempotently send Vietnamese HTML payment confirmation & e-ticket email via Brevo/Odoo SMTP."""
        self.ensure_one()
        if self.confirmation_email_sent and not force:
            return True
        customer_name, customer_email, customer_phone = self._resolve_customer_contact()
        if not customer_email or "@" not in customer_email:
            _logger.warning("CD-PY ticket order %s has no customer email; skipping confirmation email.", self.ref_code)
            return False

        is_free = self.provider == "free" or int(self.amount_expected or 0) <= 0
        ev_name = self.event_id.name if self.event_id else "Sự kiện CD-PY"
        subject = (
            _("[CD-PY] Xác nhận đăng ký thành công & Vé điện tử — %s (%s)", ev_name, self.ref_code)
            if is_free
            else _("[CD-PY] Xác nhận thanh toán thành công & Vé điện tử — %s (%s)", ev_name, self.ref_code)
        )
        body_html = self._build_confirmation_email_html(customer_name, customer_email, customer_phone)
        sender = self._resolve_confirmation_sender()

        mail_vals = {
            "subject": subject,
            "email_to": customer_email,
            "body_html": body_html,
            "auto_delete": False,
        }
        if sender:
            mail_vals["email_from"] = sender

        mail = self.env["mail.mail"].sudo().create(mail_vals)
        sent_ok = False
        try:
            mail.send()
            sent_ok = mail.state in ("sent", "outgoing") and not mail.failure_reason
        except Exception as exc:
            _logger.warning(
                "CD-PY confirmation email dispatch failed for order %s (mail #%s): %s",
                self.ref_code,
                mail.id,
                exc,
            )
            sent_ok = False

        if sent_ok:
            self.sudo().write({
                "confirmation_email_sent": True,
                "confirmation_email_sent_at": fields.Datetime.now(),
            })
        return sent_ok

    def action_resend_confirmation_email(self):
        """Allow internal staff/BTC to manually resend confirmation & e-ticket email for paid/free orders."""
        for order in self:
            if order.state == "paid" or order.provider == "free":
                order._sync_event_registrations()
                order._send_payment_confirmation_email(force=True)
        return True

    def _mark_paid(self, amount_paid):
        """Idempotently mark order PAID when verified server-side via PayOS webhook/polling and send e-ticket email."""
        self.ensure_one()
        paid_int = int(round(float(amount_paid or 0)))
        if paid_int < self.amount_expected:
            return False
        if self.state == "paid":
            self._sync_event_registrations()
            self._send_payment_confirmation_email()
            return True
        self.sudo().write(
            {
                "state": "paid",
                "amount_paid": paid_int,
                "paid_at": fields.Datetime.now(),
            }
        )
        self._sync_event_registrations()
        email_sent = self._send_payment_confirmation_email()
        if self.lead_id:
            mail_tag = " | Đã gửi email vé điện tử" if email_sent else " | Chờ gửi lại email vé"
            note = (
                f"✅ Đã thanh toán qua PayOS | Mã: {self.ref_code} | "
                f"OrderCode: {self.order_code} | Số tiền: {paid_int:,} VND{mail_tag}"
            )
            desc = (self.lead_id.description or "").strip()
            self.lead_id.sudo().write({"description": f"{desc}\n{note}".strip() if desc else note})
        return True
