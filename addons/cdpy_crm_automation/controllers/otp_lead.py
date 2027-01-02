"""Public JSON-RPC routes for Email OTP verification & qualified CRM lead creation (ODOO-34)."""
import json
import secrets
import time
from datetime import timedelta
from urllib.parse import quote

from werkzeug.exceptions import Forbidden, NotFound

from odoo import _, fields, http
from odoo.addons.mail.tools.discuss import add_guest_to_context
from odoo.addons.website_event.controllers.main import WebsiteEventController
from odoo.exceptions import AccessError
from odoo.http import request

from ..services import payos_client

from ..services.otp_security import (
    OTP_MAX_ATTEMPTS,
    OTP_MAX_PER_EMAIL_PER_HOUR,
    OTP_MAX_PER_SESSION_PER_HOUR,
    OTP_RESEND_COOLDOWN_SECONDS,
    OTP_TTL_MINUTES,
    hash_identifier,
    mask_email,
    normalize_email,
    normalize_phone,
    validate_email_format,
)


class CdpyOtpLeadController(http.Controller):

    def _find_public_livechat_channel(self, channel_uuid):
        if not channel_uuid:
            raise Forbidden()
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        return channel

    def _send_otp_email(self, email_norm, otp_code, event_name=""):
        """Dispatch styled HTML 6-digit OTP email through Odoo Outgoing Mail Server (Brevo/Gmail SMTP)."""
        subject = _("[CD-PY] Mã xác thực OTP đăng ký sự kiện")
        event_block = (
            f"<div style='margin:0 0 18px;padding:10px 14px;border-radius:10px;"
            f"background:#f8fafc;border:1px solid #e2e8f0;font-size:13px;color:#334155;'>"
            f"Sự kiện: <strong style='color:#0f172a;'>{event_name}</strong></div>"
            if event_name
            else ""
        )
        body_html = (
            f"<div style='margin:0;padding:28px 16px;background:#f1f5f9;"
            f"font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Arial,sans-serif;'>"
            f"<div style='max-width:520px;margin:0 auto;background:#ffffff;border-radius:16px;"
            f"overflow:hidden;border:1px solid #e2e8f0;box-shadow:0 8px 24px rgba(15,23,42,0.06);'>"
            f"<div style='padding:22px 24px;background:linear-gradient(135deg,#4f46e5,#7c3aed);text-align:center;'>"
            f"<div style='display:inline-block;width:48px;height:48px;line-height:48px;"
            f"border-radius:14px;background:rgba(255,255,255,0.2);font-size:26px;margin-bottom:8px;'>🤖</div>"
            f"<div style='color:#ffffff;font-size:18px;font-weight:700;'>Trợ lý AI Sự kiện CD-PY</div>"
            f"<div style='color:rgba(255,255,255,0.88);font-size:12px;margin-top:3px;'>Xác thực email đăng ký &amp; đặt vé sự kiện</div>"
            f"</div>"
            f"<div style='padding:24px;color:#1e293b;font-size:14px;line-height:1.6;'>"
            f"<p style='margin:0 0 14px;'>Xin chào,</p>"
            f"{event_block}"
            f"<p style='margin:0 0 14px;'>Vui lòng nhập mã xác thực OTP 6 chữ số bên dưới vào khung chat để tiếp tục:</p>"
            f"<div style='margin:18px 0;padding:18px;border-radius:12px;background:#eef2ff;"
            f"border:1px dashed #818cf8;text-align:center;'>"
            f"<span style='font-family:Consolas,Menlo,monospace;font-size:32px;font-weight:800;"
            f"letter-spacing:10px;color:#3730a3;'>{otp_code}</span>"
            f"</div>"
            f"<p style='margin:0 0 8px;font-size:13px;color:#475569;'>"
            f"⏳ Mã có hiệu lực trong <strong>{OTP_TTL_MINUTES} phút</strong> (tối đa {OTP_MAX_ATTEMPTS} lần nhập sai).</p>"
            f"<p style='margin:0;font-size:12px;color:#64748b;'>"
            f"Nếu bạn không thực hiện yêu cầu này, hãy bỏ qua email. Tuyệt đối không chia sẻ mã OTP cho bất kỳ ai.</p>"
            f"</div>"
            f"<div style='padding:14px 24px;background:#f8fafc;border-top:1px solid #e2e8f0;"
            f"text-align:center;font-size:11px;color:#64748b;'>"
            f"Email tự động từ <strong>Trợ lý AI Sự kiện CD-PY</strong> · Vui lòng không trả lời email này."
            f"</div></div></div>"
        )
        icp = request.env["ir.config_parameter"].sudo()
        sender = (icp.get_param("mail.default.from") or "").strip()
        if not sender:
            smtp_server = request.env["ir.mail_server"].sudo().search(
                [("active", "=", True)], order="sequence, id", limit=1
            )
            sender = (smtp_server.smtp_user or "").strip() if smtp_server else ""
        if sender and "<" not in sender:
            sender = f"Trợ lý AI Sự kiện CD-PY <{sender}>"
        mail_vals = {
            "subject": subject,
            "email_to": email_norm,
            "body_html": body_html,
            "auto_delete": True,
        }
        if sender:
            mail_vals["email_from"] = sender
        mail = request.env["mail.mail"].sudo().create(mail_vals)
        mail.send()
        return True

    def _session_token(self):
        return request.session.sid or ""

    @http.route("/cdpy_crm_automation/otp/request", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_otp_request(self, channel_uuid, email, contact_name="", phone="", need_text=""):
        """Generate hashed 6-digit OTP, enforce dual rate limits, and send email via SMTP."""
        channel = self._find_public_livechat_channel(channel_uuid)
        try:
            channel.with_env(request.env)._check_cdpy_visitor_access(
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc

        email_norm = normalize_email(email)
        if not validate_email_format(email_norm):
            return {"ok": False, "error": "invalid_email", "message": _("Địa chỉ email không hợp lệ.")}

        # Block internal/Admin emails immediately without leaking extra info.
        existing_user = request.env["res.users"].sudo().search([("login", "=ilike", email_norm)], limit=1)
        if existing_user and existing_user.has_group("base.group_user"):
            return {
                "ok": False,
                "error": "internal_user_blocked",
                "message": _("Email này thuộc tài khoản nội bộ. Vui lòng dùng email khách hàng khác."),
            }

        now = fields.Datetime.now()
        one_hour_ago = now - timedelta(hours=1)
        otp_model = request.env["cdpy.email.otp"].sudo()
        sess_token = self._session_token()
        sess_hash = hash_identifier(sess_token) if sess_token else ""

        # Cooldown 60s for same (channel, email).
        last_rec = otp_model.search(
            [
                ("channel_id", "=", channel.id),
                ("email_normalized", "=", email_norm),
            ],
            order="id desc",
            limit=1,
        )
        if last_rec and last_rec.create_date:
            elapsed = (now - last_rec.create_date).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                wait_sec = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
                return {
                    "ok": False,
                    "http_status": 429,
                    "error": "cooldown",
                    "retry_after": wait_sec,
                    "message": _("Vui lòng chờ %s giây trước khi gửi lại mã OTP.", wait_sec),
                }

        # Hourly cap per email.
        email_hits = otp_model.search_count(
            [
                ("email_normalized", "=", email_norm),
                ("create_date", ">=", one_hour_ago),
            ]
        )
        if email_hits >= OTP_MAX_PER_EMAIL_PER_HOUR:
            return {
                "ok": False,
                "http_status": 429,
                "error": "email_rate_limit",
                "message": _("Email này đã yêu cầu quá số lần OTP cho phép trong 1 giờ. Vui lòng thử lại sau."),
            }

        # Hourly cap per session.
        if sess_hash:
            sess_hits = otp_model.search_count(
                [
                    ("session_token_hash", "=", sess_hash),
                    ("create_date", ">=", one_hour_ago),
                ]
            )
            if sess_hits >= OTP_MAX_PER_SESSION_PER_HOUR:
                return {
                    "ok": False,
                    "http_status": 429,
                    "error": "session_rate_limit",
                    "message": _("Bạn đã yêu cầu quá số mã OTP cho phép trong 1 giờ. Vui lòng thử lại sau nhé!"),
                }

        ip_addr = request.httprequest.remote_addr or ""
        _record, otp_code = otp_model._issue_otp(
            channel=channel,
            email=email_norm,
            ip_address=ip_addr,
            session_token=sess_token,
        )
        event_name = channel.sudo().cdpy_event_id.name if channel.sudo().cdpy_event_id else ""
        try:
            self._send_otp_email(email_norm, otp_code, event_name=event_name)
        except Exception:
            return {
                "ok": False,
                "error": "smtp_error",
                "message": _("Không thể gửi email OTP lúc này. Vui lòng kiểm tra cấu hình Outgoing Mail Server hoặc liên hệ CSKH."),
            }

        return {
            "ok": True,
            "email_masked": mask_email(email_norm),
            "ttl_minutes": OTP_TTL_MINUTES,
            "retry_after": OTP_RESEND_COOLDOWN_SECONDS,
            "message": _("Đã gửi mã OTP 6 số tới %s. Mã có hiệu lực trong %s phút.", mask_email(email_norm), OTP_TTL_MINUTES),
        }

    def _get_customer_event_orders(self, event, partner=None):
        """Return summary of previous ticket orders for this verified customer on this event."""
        if not event or not partner:
            return {
                "has_previous_orders": False,
                "paid_count": 0,
                "pending_count": 0,
                "total_tickets": 0,
                "orders": [],
            }
        orders = (
            request.env["cdpy.ticket.order"]
            .sudo()
            .search(
                [
                    ("event_id", "=", event.id),
                    ("partner_id", "=", partner.id),
                    ("state", "in", ("paid", "pending")),
                ],
                order="id desc",
                limit=5,
            )
        )
        paid_orders = orders.filtered(lambda o: o.state == "paid")
        pending_orders = orders.filtered(lambda o: o.state == "pending")
        return {
            "has_previous_orders": bool(orders),
            "paid_count": len(paid_orders),
            "pending_count": len(pending_orders),
            "total_tickets": sum(int(o.quantity or 0) for o in paid_orders),
            "orders": [
                {
                    "ref_code": o.ref_code,
                    "ticket_name": o.ticket_id.name if o.ticket_id else "",
                    "quantity": int(o.quantity or 0),
                    "amount_expected": int(o.amount_expected or 0),
                    "state": o.state,
                    "discount_code": o.discount_code_str or "",
                }
                for o in orders
            ],
        }

    @http.route("/cdpy_crm_automation/otp/verify", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_otp_verify(self, channel_uuid, email, otp_code, contact_name="", phone="", need_text="", **kwargs):
        """Verify OTP strictly in Python (hmac.compare_digest), link/create Portal user, and create crm.lead."""
        # Deliberately ignore any client-supplied email_verified / verified flags in kwargs.
        channel = self._find_public_livechat_channel(channel_uuid)
        try:
            channel.with_env(request.env)._check_cdpy_visitor_access(
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc

        email_norm = normalize_email(email)
        if not validate_email_format(email_norm):
            return {"ok": False, "error": "invalid_email", "message": _("Địa chỉ email không hợp lệ.")}

        otp_rec = request.env["cdpy.email.otp"].sudo().search(
            [
                ("channel_id", "=", channel.id),
                ("email_normalized", "=", email_norm),
                ("state", "=", "pending"),
            ],
            order="id desc",
            limit=1,
        )
        if not otp_rec:
            return {
                "ok": False,
                "error": "otp_not_found",
                "message": _("Không tìm thấy mã OTP đang chờ xác thực. Vui lòng gửi mã mới."),
            }

        ok, state = otp_rec._verify_code(otp_code)
        if not ok:
            if state == "expired":
                msg = _("Mã OTP đã hết hạn. Vui lòng gửi lại mã mới.")
            elif state == "blocked":
                msg = _("Bạn đã nhập sai quá %s lần. Mã OTP đã bị khóa, vui lòng gửi mã mới.", OTP_MAX_ATTEMPTS)
            else:
                remaining = max(0, OTP_MAX_ATTEMPTS - otp_rec.attempts)
                msg = _("Mã OTP không đúng. Bạn còn %s lần thử.", remaining)
            return {"ok": False, "error": state, "message": msg}

        lead_model = request.env["crm.lead"].sudo()
        partner, user_status, signup_mail_sent = lead_model.cdpy_provision_portal_user_via_signup(
            email=email_norm,
            contact_name=contact_name,
        )
        if user_status == "internal_user_blocked":
            return {
                "ok": False,
                "error": "internal_user_blocked",
                "message": _("Email thuộc tài khoản nội bộ, không thể cấp tài khoản Portal."),
            }

        sess_token = self._session_token()
        channel.sudo().write(
            {
                "cdpy_email_verified": True,
                "cdpy_verified_email": email_norm,
                "cdpy_verified_partner_id": partner.id if partner else False,
                "cdpy_verified_session_hash": hash_identifier(sess_token) if sess_token else False,
            }
        )

        lead, created, lead_status = lead_model.cdpy_create_or_get_qualified_lead(
            channel=channel,
            contact_name=contact_name or (partner.name if partner else email_norm.split("@")[0]),
            email=email_norm,
            phone=normalize_phone(phone),
            need_text=need_text or "Khách hàng đăng ký mua vé / nhận tư vấn qua chatbox /event",
            partner=partner,
        )
        if created:
            lead._cdpy_assign_verified_lead()
        order_summary = self._get_customer_event_orders(channel.sudo().cdpy_event_id, partner=partner)
        msg = (
            _("Xác thực thành công! Yêu cầu đã được ghi nhận.")
            + (
                _(" Link tự đặt mật khẩu tài khoản Portal đã gửi tới email của bạn.")
                if user_status == "portal_created"
                else ""
            )
        )
        return {
            "ok": True,
            "email_verified": True,
            "email_masked": mask_email(email_norm),
            "user_status": user_status,
            "signup_mail_sent": signup_mail_sent,
            "lead_created": created,
            "lead_status": lead_status,
            "lead_id": lead.id if lead else False,
            "previous_orders": order_summary,
            "message": msg,
        }

    @http.route("/cdpy_crm_automation/portal/lead", methods=["POST"], type="jsonrpc", auth="user")
    def cdpy_portal_create_lead(self, channel_uuid, need_text=""):
        """Create/deduplicate a qualified crm.lead directly for an already-authenticated Portal user (no re-OTP)."""
        user = request.env.user
        if user.has_group("base.group_user") or not user.has_group("base.group_portal"):
            raise Forbidden()

        channel = self._find_public_livechat_channel(channel_uuid)
        partner = user.sudo().partner_id
        email_norm = normalize_email(partner.email or user.login or "")
        if not email_norm:
            return {"ok": False, "error": "missing_email", "message": _("Tài khoản Portal chưa có email hợp lệ.")}

        sess_token = self._session_token()
        channel.sudo().write(
            {
                "cdpy_email_verified": True,
                "cdpy_verified_email": email_norm,
                "cdpy_verified_partner_id": partner.id,
                "cdpy_verified_session_hash": hash_identifier(sess_token) if sess_token else False,
            }
        )

        lead_model = request.env["crm.lead"].sudo()
        lead, created, lead_status = lead_model.cdpy_create_or_get_qualified_lead(
            channel=channel,
            contact_name=partner.name or email_norm.split("@")[0],
            email=email_norm,
            phone=normalize_phone(partner.phone or ""),
            need_text=need_text or "Khách hàng Portal đăng ký mua vé / nhận tư vấn qua chatbox /event",
            partner=partner,
        )
        return {
            "ok": True,
            "email_verified": True,
            "email_masked": mask_email(email_norm),
            "lead_created": created,
            "lead_status": lead_status,
            "lead_id": lead.id if lead else False,
            "message": (
                _("Đã ghi nhận yêu cầu đăng ký / tư vấn cho tài khoản %s. Nhân viên CSKH sẽ liên hệ bạn sớm nhé!", mask_email(email_norm))
                if created
                else _("Yêu cầu của tài khoản %s đã được ghi nhận trước đó rồi ạ. Nhân viên CSKH sẽ hỗ trợ bạn sớm nhé!", mask_email(email_norm))
            ),
        }

    def _resolve_ticket_unit_price(self, ticket):
        if hasattr(ticket, "cdpy_get_effective_price"):
            try:
                return float(ticket.cdpy_get_effective_price() or 0.0)
            except Exception:
                pass
        return float(getattr(ticket, "price", 0.0) or 0.0)

    def _serialize_event_tickets(self, event):
        if not event or not event.website_published:
            return []
        result = []
        for t in event.sudo().event_ticket_ids:
            seats_max = int(t.seats_max or 0)
            seats_avail = int(t.seats_available or 0)
            sold_out = bool(t.is_sold_out) or (seats_max > 0 and seats_avail <= 0)
            result.append(
                {
                    "id": t.id,
                    "name": t.name or _("Vé sự kiện"),
                    "price": self._resolve_ticket_unit_price(t),
                    "seats_max": seats_max,
                    "seats_available": seats_avail if seats_max > 0 else 10,
                    "unlimited": seats_max == 0,
                    "is_sold_out": sold_out,
                }
            )
        return result

    @http.route("/cdpy_crm_automation/event/tickets", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_event_tickets(self, channel_uuid):
        """Return public ticket catalog for the livechat channel's published event, plus prior orders if verified."""
        channel = self._find_public_livechat_channel(channel_uuid)
        ch_sudo = channel.sudo()
        event = ch_sudo.cdpy_event_id
        user = request.env.user
        is_portal = (
            not user._is_public()
            and user.has_group("base.group_portal")
            and not user.has_group("base.group_user")
        )
        partner = None
        if is_portal:
            partner = user.sudo().partner_id
        elif ch_sudo.cdpy_email_verified and ch_sudo.cdpy_verified_partner_id:
            partner = ch_sudo.cdpy_verified_partner_id
        return {
            "ok": True,
            "event_id": event.id if event else False,
            "event_name": event.name if event else "",
            "event_seats_limited": bool(event.seats_limited) if event else False,
            "event_seats_available": max(0, int(event.seats_available or 0)) if (event and event.seats_limited) else None,
            "tickets": self._serialize_event_tickets(event),
            "previous_orders": self._get_customer_event_orders(event, partner=partner),
        }

    @http.route("/cdpy_crm_automation/discount/check", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_discount_check(self, channel_uuid, ticket_id, quantity=1, code=""):
        """Validate a discount code strictly server-side and return preview discount amounts."""
        channel = self._find_public_livechat_channel(channel_uuid)
        event = channel.sudo().cdpy_event_id
        if not event or not event.website_published:
            return {"ok": False, "error": "no_event", "message": _("Chưa xác định được sự kiện.")}

        ticket = request.env["event.event.ticket"].sudo().browse(int(ticket_id or 0))
        if not ticket.exists() or ticket.event_id.id != event.id:
            return {"ok": False, "error": "invalid_ticket", "message": _("Hạng vé không hợp lệ.")}

        try:
            qty = max(1, min(10, int(quantity or 1)))
        except (TypeError, ValueError):
            qty = 1

        unit_price = self._resolve_ticket_unit_price(ticket)
        subtotal = int(round(unit_price * qty, 0))
        code_norm = (code or "").strip().upper()
        if not code_norm:
            return {"ok": False, "error": "empty_code", "message": _("Vui lòng nhập mã giảm giá.")}

        disc = (
            request.env["cdpy.discount.code"]
            .sudo()
            .with_context(active_test=False)
            .search([("code", "=", code_norm)], limit=1)
        )
        if not disc:
            return {"ok": False, "error": "not_found", "message": _("Không tìm thấy mã giảm giá %s.", code_norm)}

        ok, msg, discount_amount, final_amount = disc._evaluate(event, subtotal)
        if not ok:
            return {
                "ok": False,
                "error": "invalid_discount",
                "code": disc.code,
                "subtotal_amount": subtotal,
                "discount_amount": 0,
                "final_amount": subtotal,
                "message": msg,
            }
        return {
            "ok": True,
            "code": disc.code,
            "discount_type": disc.discount_type,
            "discount_value": disc.discount_value,
            "subtotal_amount": subtotal,
            "discount_amount": discount_amount,
            "final_amount": final_amount,
            "message": msg,
        }

    @http.route("/cdpy_crm_automation/ticket/reserve", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_ticket_reserve(self, channel_uuid, ticket_id, quantity=1, discount_code=""):
        """Validate verified customer, recompute total & discount strictly server-side, record Lead, and return VietQR payment info."""
        channel = self._find_public_livechat_channel(channel_uuid)
        user = request.env.user
        is_portal = (
            not user._is_public()
            and user.has_group("base.group_portal")
            and not user.has_group("base.group_user")
        )
        ch_sudo = channel.sudo()
        if not is_portal and not ch_sudo.cdpy_email_verified:
            return {
                "ok": False,
                "error": "not_verified",
                "message": _("Vui lòng xác thực email OTP trước khi đặt vé."),
            }

        event = ch_sudo.cdpy_event_id
        if not event or not event.website_published:
            return {"ok": False, "error": "no_event", "message": _("Chưa xác định được sự kiện cần đặt vé.")}

        ticket = request.env["event.event.ticket"].sudo().browse(int(ticket_id or 0))
        if not ticket.exists() or ticket.event_id.id != event.id:
            return {"ok": False, "error": "invalid_ticket", "message": _("Hạng vé không hợp lệ cho sự kiện này.")}

        try:
            qty = int(quantity)
        except (TypeError, ValueError):
            qty = 0
        if qty < 1 or qty > 10:
            return {"ok": False, "error": "invalid_qty", "message": _("Số lượng vé phải từ 1 đến 10.")}

        seats_max = int(ticket.seats_max or 0)
        seats_avail = int(ticket.seats_available or 0)
        if ticket.is_sold_out or (seats_max > 0 and qty > seats_avail):
            return {
                "ok": False,
                "error": "sold_out",
                "message": _("Hạng vé này chỉ còn %s chỗ trống.", max(0, seats_avail)),
            }

        partner = user.sudo().partner_id if is_portal else ch_sudo.cdpy_verified_partner_id
        email_norm = normalize_email(
            (partner.email if partner else "")
            or (user.login if is_portal else ch_sudo.cdpy_verified_email)
            or ""
        )
        contact_name = (partner.name if partner else "") or (email_norm.split("@")[0] if email_norm else "Khách hàng")
        phone_norm = normalize_phone(partner.phone if partner else "")

        unit_price = self._resolve_ticket_unit_price(ticket)
        subtotal_amount = int(round(unit_price * qty, 0))
        discount_rec = False
        discount_code_str = ""
        discount_amount = 0
        total_amount = subtotal_amount

        code_norm = (discount_code or "").strip().upper()
        if code_norm:
            discount_rec = (
                request.env["cdpy.discount.code"]
                .sudo()
                .with_context(active_test=False)
                .search([("code", "=", code_norm)], limit=1)
            )
            if not discount_rec:
                return {
                    "ok": False,
                    "error": "invalid_discount",
                    "message": _("Không tìm thấy mã giảm giá %s.", code_norm),
                }
            d_ok, d_msg, discount_amount, total_amount = discount_rec._evaluate(event, subtotal_amount)
            if not d_ok:
                return {"ok": False, "error": "invalid_discount", "message": d_msg}
            discount_code_str = discount_rec.code

        ref_code = f"CDPY-E{event.id}-{secrets.token_hex(3).upper()}"
        discount_note = (
            f" | Mã giảm giá: {discount_code_str} (-{int(discount_amount):,} VND)"
            if discount_code_str
            else ""
        )
        need_summary = (
            f"Đặt vé qua chatbox /event | Mã tham chiếu: {ref_code} | "
            f"Hạng vé: {ticket.name} | Số lượng: {qty}{discount_note} | Tổng tiền: {int(total_amount):,} VND"
        )

        lead_model = request.env["crm.lead"].sudo()
        lead, _created, _status = lead_model.cdpy_create_or_get_qualified_lead(
            channel=channel,
            contact_name=contact_name,
            email=email_norm,
            phone=phone_norm,
            need_text=need_summary,
            partner=partner,
        )
        if lead and not _created:
            existing_desc = (lead.description or "").strip()
            lead.sudo().write(
                {"description": f"{existing_desc}\n{need_summary}".strip() if existing_desc else need_summary}
            )

        is_free = total_amount <= 0
        order_code_int = int(time.time() * 1000) % 1000000000
        order_code_str = str(order_code_int)
        order_vals = {
            "order_code": order_code_str,
            "ref_code": ref_code,
            "channel_id": channel.id,
            "event_id": event.id,
            "ticket_id": ticket.id,
            "partner_id": partner.id if partner else False,
            "lead_id": lead.id if lead else False,
            "quantity": qty,
            "unit_price": int(unit_price),
            "subtotal_amount": int(subtotal_amount),
            "discount_code_id": discount_rec.id if discount_rec else False,
            "discount_code_str": discount_code_str or False,
            "discount_amount": int(discount_amount),
            "amount_expected": int(total_amount),
            "provider": "free" if is_free else "vietqr_demo",
            "state": "paid" if is_free else "pending",
        }

        payment = None
        if not is_free:
            icp = request.env["ir.config_parameter"].sudo()
            base_url = (icp.get_param("web.base.url") or "http://localhost:8069").rstrip("/")
            return_url = f"{base_url}/event/{event.id}"
            cancel_url = f"{base_url}/event/{event.id}"
            payos_res = payos_client.create_payment_link(
                request.env,
                order_code=order_code_int,
                amount=int(total_amount),
                description=ref_code,
                return_url=return_url,
                cancel_url=cancel_url,
            )
            if payos_res:
                order_vals["provider"] = "payos"
                order_vals["checkout_url"] = payos_res["checkout_url"]
                order_vals["payment_link_id"] = payos_res["payment_link_id"]
                bank_id = payos_res["bin"] or "970452"
                bin_names = {
                    "970452": "KienlongBank",
                    "970422": "MBBank",
                    "970436": "Vietcombank",
                    "970415": "VietinBank",
                    "970418": "BIDV",
                    "970407": "Techcombank",
                    "970416": "ACB",
                    "970432": "VPBank",
                    "970423": "TPBank",
                    "970403": "Sacombank",
                }
                bank_label = f"{bin_names[bank_id]} ({bank_id})" if bank_id in bin_names else bank_id
                account_no = payos_res["account_number"]
                account_name = payos_res["account_name"]
                transfer_content = payos_res["description"]
                qr_url = (
                    f"https://img.vietqr.io/image/{quote(bank_id)}-{quote(account_no)}-compact2.png"
                    f"?amount={int(total_amount)}&addInfo={quote(transfer_content)}&accountName={quote(account_name)}"
                )
                payment = {
                    "provider": "payos",
                    "order_code": order_code_str,
                    "bank_id": bank_label,
                    "account_no": account_no,
                    "account_name": account_name,
                    "amount": int(total_amount),
                    "transfer_content": transfer_content,
                    "checkout_url": payos_res["checkout_url"],
                    "qr_url": qr_url,
                    "is_demo": False,
                }
            else:
                bank_id = (icp.get_param("cdpy.vietqr_bank") or "MB").strip()
                account_no = (icp.get_param("cdpy.vietqr_account") or "0901234567").strip()
                account_name = (icp.get_param("cdpy.vietqr_account_name") or "DEMO CD-PY EVENT").strip()
                is_demo = not icp.get_param("cdpy.vietqr_account")
                qr_url = (
                    f"https://img.vietqr.io/image/{quote(bank_id)}-{quote(account_no)}-compact2.png"
                    f"?amount={int(total_amount)}&addInfo={quote(ref_code)}&accountName={quote(account_name)}"
                )
                payment = {
                    "provider": "vietqr_demo",
                    "order_code": order_code_str,
                    "bank_id": bank_id,
                    "account_no": account_no,
                    "account_name": account_name,
                    "amount": int(total_amount),
                    "transfer_content": ref_code,
                    "checkout_url": "",
                    "qr_url": qr_url,
                    "is_demo": is_demo,
                }

        order_rec = request.env["cdpy.ticket.order"].sudo().create(order_vals)
        free_email_sent = False
        if is_free:
            order_rec._sync_event_registrations()
            free_email_sent = order_rec._send_payment_confirmation_email()
        if discount_rec:
            discount_rec.sudo().write({"used_count": int(discount_rec.used_count or 0) + 1})

        _, customer_email, _ = order_rec._resolve_customer_contact()
        return {
            "ok": True,
            "is_free": is_free,
            "ref_code": ref_code,
            "order_code": order_code_str,
            "ticket_name": ticket.name,
            "quantity": qty,
            "unit_price": int(unit_price),
            "subtotal_amount": int(subtotal_amount),
            "discount_code": discount_code_str,
            "discount_amount": int(discount_amount),
            "total_amount": int(total_amount),
            "lead_id": lead.id if lead else False,
            "email_sent": bool(free_email_sent),
            "email_masked": mask_email(customer_email) if customer_email else "",
            "payment": payment,
            "message": (
                _(
                    "Đã giữ chỗ thành công (%s × %s — Miễn phí). Mã đăng ký: %s.%s",
                    qty,
                    ticket.name,
                    ref_code,
                    " Đã gửi email xác nhận & vé điện tử tới hộp thư của bạn." if free_email_sent else "",
                )
                if is_free
                else _(
                    "Đã tạo mã thanh toán %s cho %s × %s. Vui lòng quét QR để chuyển khoản (mã nội dung: %s).",
                    "PayOS" if (payment and payment["provider"] == "payos") else "VietQR DEMO",
                    qty,
                    ticket.name,
                    payment["transfer_content"] if payment else ref_code,
                )
            ),
        }

    @http.route("/cdpy_crm_automation/payos/status", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_payos_status(self, channel_uuid, order_code):
        """Poll PayOS server-side for order_code; never trusts client-supplied paid state."""
        channel = self._find_public_livechat_channel(channel_uuid)
        order = request.env["cdpy.ticket.order"].sudo().search(
            [("order_code", "=", str(order_code)), ("channel_id", "=", channel.id)],
            limit=1,
        )
        if not order:
            return {"ok": False, "status": "NOT_FOUND", "message": _("Không tìm thấy đơn vé.")}
        if order.state == "paid":
            order._sync_event_registrations()
            order._send_payment_confirmation_email()
            _, cust_email, _ = order._resolve_customer_contact()
            return {
                "ok": True,
                "status": "PAID",
                "amount_paid": order.amount_paid,
                "ref_code": order.ref_code,
                "email_sent": bool(order.confirmation_email_sent),
                "email_masked": mask_email(cust_email) if cust_email else "",
            }
        if order.provider != "payos":
            return {"ok": True, "status": "PENDING", "amount_paid": 0, "ref_code": order.ref_code}

        info = payos_client.get_payment_info(request.env, order.order_code)
        if info and info["status"] == "PAID" and info["amount_paid"] >= order.amount_expected:
            order._mark_paid(info["amount_paid"])
            _, cust_email, _ = order._resolve_customer_contact()
            return {
                "ok": True,
                "status": "PAID",
                "amount_paid": info["amount_paid"],
                "ref_code": order.ref_code,
                "email_sent": bool(order.confirmation_email_sent),
                "email_masked": mask_email(cust_email) if cust_email else "",
            }
        if info and info["status"] == "CANCELLED":
            order.sudo().write({"state": "cancelled"})
            return {"ok": True, "status": "CANCELLED", "amount_paid": 0, "ref_code": order.ref_code}
        return {"ok": True, "status": "PENDING", "amount_paid": 0, "ref_code": order.ref_code}

    @http.route("/cdpy_crm_automation/payos/webhook", methods=["POST"], type="http", auth="public", csrf=False)
    def cdpy_payos_webhook(self, **_kwargs):
        """Strict PayOS webhook: rejects invalid HMAC-SHA256 signatures with HTTP 403."""
        try:
            payload = json.loads(request.httprequest.get_data(as_text=True) or "{}")
        except ValueError:
            return request.make_json_response({"error": 1, "message": "Invalid JSON"}, status=400)

        data = payload.get("data")
        signature = payload.get("signature")
        if not payos_client.verify_webhook_signature(request.env, data, signature):
            return request.make_json_response({"error": 1, "message": "Invalid signature"}, status=403)

        order_code = str(data.get("orderCode") or "").strip()
        amount = int(round(float(data.get("amount") or 0)))
        if not order_code:
            return request.make_json_response({"error": 0, "message": "Ignored: missing orderCode"})

        order = request.env["cdpy.ticket.order"].sudo().search([("order_code", "=", order_code)], limit=1)
        if not order:
            return request.make_json_response({"error": 0, "message": "Ignored: unknown orderCode"})

        if order._mark_paid(amount):
            return request.make_json_response({"error": 0, "message": "Order marked PAID"})
        return request.make_json_response({"error": 1, "message": "Insufficient amount"}, status=400)


class CdpyPaidEventRegistrationGuardController(WebsiteEventController):
    """Block unpaid direct registration bypass on paid /event tickets (must pay via PayOS / VietQR)."""

    def _cdpy_ticket_effective_price(self, ticket):
        if hasattr(ticket, "cdpy_get_effective_price"):
            try:
                eff = float(ticket.cdpy_get_effective_price() or 0.0)
                if eff > 0.0:
                    return eff
            except Exception:
                pass
        return float(getattr(ticket, "price", 0.0) or 0.0)

    def _cdpy_requires_paid_checkout(self, event, ticket_ids=None):
        tickets = event.sudo().event_ticket_ids
        if not tickets:
            return False
        has_any_paid = any(self._cdpy_ticket_effective_price(t) > 0.0 for t in tickets)
        if not ticket_ids:
            return has_any_paid
        selected_ids = set(ticket_ids)
        if 0 in selected_ids and has_any_paid:
            return True
        selected = tickets.filtered(lambda t: t.id in selected_ids)
        if not selected and has_any_paid:
            return True
        return any(self._cdpy_ticket_effective_price(t) > 0.0 for t in selected)

    @http.route(
        ['/event/<model("event.event"):event>/registration/new'],
        type="jsonrpc",
        auth="public",
        methods=["POST"],
        website=True,
    )
    def registration_new(self, event, **post):
        selected_ids = []
        for key, val in (post or {}).items():
            if not str(key).startswith("nb_register-"):
                continue
            try:
                qty = int(val or 0)
                tid = int(str(key).split("-", 1)[1])
            except (TypeError, ValueError):
                continue
            if qty > 0:
                selected_ids.append(tid)
        if self._cdpy_requires_paid_checkout(event, selected_ids or None):
            raise Forbidden(
                _(
                    "Sự kiện có hạng vé thu phí — vui lòng đặt vé và thanh toán VietQR / PayOS "
                    "qua Trợ lý đặt vé trên trang sự kiện."
                )
            )
        return super().registration_new(event, **post)

    @http.route(
        ['/event/<model("event.event"):event>/registration/confirm'],
        type="http",
        auth="public",
        methods=["POST"],
        website=True,
    )
    def registration_confirm(self, event, **post):
        selected_ids = []
        for key, val in (post or {}).items():
            if "event_ticket_id" not in str(key):
                continue
            try:
                selected_ids.append(int(val or 0))
            except (TypeError, ValueError):
                continue
        if self._cdpy_requires_paid_checkout(event, selected_ids or None):
            return request.redirect(
                f"/event/{event.id}/register?registration_error_code=paid_ticket_requires_payos"
            )
        return super().registration_confirm(event, **post)
