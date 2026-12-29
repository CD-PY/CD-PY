"""Public JSON-RPC routes for Email OTP verification & qualified CRM lead creation (ODOO-34)."""
from datetime import timedelta

from werkzeug.exceptions import Forbidden, NotFound

from odoo import _, fields, http
from odoo.addons.mail.tools.discuss import add_guest_to_context
from odoo.exceptions import AccessError
from odoo.http import request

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
        """Dispatch 6-digit OTP email through Odoo Outgoing Mail Server (Brevo/Gmail SMTP)."""
        subject = _("[CD-PY] Mã xác thực OTP đăng ký sự kiện")
        event_line = f"<p>Sự kiện: <strong>{event_name}</strong></p>" if event_name else ""
        body_html = (
            f"<p>Xin chào,</p>"
            f"{event_line}"
            f"<p>Mã xác thực OTP của bạn là: "
            f"<strong style='font-size:20px;letter-spacing:3px;'>{otp_code}</strong></p>"
            f"<p>Mã có hiệu lực trong <strong>{OTP_TTL_MINUTES} phút</strong> "
            f"(tối đa {OTP_MAX_ATTEMPTS} lần nhập sai). "
            f"Vui lòng nhập mã này vào ô xác thực trên khung chat.</p>"
            f"<p>Nếu bạn không thực hiện yêu cầu này, hãy bỏ qua email.</p>"
        )
        mail = request.env["mail.mail"].sudo().create(
            {
                "subject": subject,
                "email_to": email_norm,
                "body_html": body_html,
                "auto_delete": True,
            }
        )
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
                    "message": _("Phiên chat này đã gửi quá số mã OTP cho phép trong 1 giờ."),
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
        return {
            "ok": True,
            "email_verified": True,
            "email_masked": mask_email(email_norm),
            "user_status": user_status,
            "signup_mail_sent": signup_mail_sent,
            "lead_created": created,
            "lead_status": lead_status,
            "lead_id": lead.id if lead else False,
            "message": (
                _("Xác thực thành công! Yêu cầu đã được ghi nhận.")
                + (
                    _(" Link tự đặt mật khẩu tài khoản Portal đã gửi tới email của bạn.")
                    if user_status == "portal_created"
                    else ""
                )
            ),
        }
