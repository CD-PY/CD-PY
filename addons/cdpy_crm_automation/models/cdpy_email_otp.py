"""Hashed Email OTP storage model with strict TTL, attempt cap, and GC cron (ODOO-34)."""
from datetime import timedelta

from odoo import api, fields, models

from ..services.otp_security import (
    OTP_MAX_ATTEMPTS,
    OTP_TTL_MINUTES,
    generate_otp_code,
    generate_salt,
    hash_identifier,
    hash_otp_code,
    normalize_email,
    verify_otp_hash,
)


class CdpyEmailOtp(models.Model):
    _name = "cdpy.email.otp"
    _description = "CDPY Hashed Email OTP Verification"
    _order = "id desc"

    channel_id = fields.Many2one(
        comodel_name="discuss.channel",
        string="Phiên Live Chat",
        required=True,
        ondelete="cascade",
        index=True,
    )
    email_normalized = fields.Char(
        string="Email chuẩn hóa",
        required=True,
        index=True,
    )
    code_hash = fields.Char(
        string="Mã OTP (SHA-256)",
        required=True,
        groups="base.group_system",
    )
    salt = fields.Char(
        string="Salt",
        required=True,
        groups="base.group_system",
    )
    expires_at = fields.Datetime(
        string="Hết hạn lúc",
        required=True,
        index=True,
    )
    attempts = fields.Integer(
        string="Số lần nhập sai",
        default=0,
        required=True,
    )
    state = fields.Selection(
        selection=[
            ("pending", "Chờ xác thực"),
            ("verified", "Đã xác thực"),
            ("expired", "Hết hạn"),
            ("blocked", "Đã khóa"),
        ],
        string="Trạng thái",
        default="pending",
        required=True,
        index=True,
    )
    request_ip_hash = fields.Char(string="IP Hash", index=True)
    session_token_hash = fields.Char(string="Session Hash", index=True)

    @api.model
    def _issue_otp(self, channel, email, ip_address="", session_token=""):
        """Invalidate previous pending OTPs for (channel, email) and store a new hashed 6-digit OTP."""
        email_norm = normalize_email(email)
        now = fields.Datetime.now()
        self.sudo().search(
            [
                ("channel_id", "=", channel.id),
                ("email_normalized", "=", email_norm),
                ("state", "=", "pending"),
            ]
        ).write({"state": "expired"})

        code = generate_otp_code()
        salt = generate_salt()
        record = self.sudo().create(
            {
                "channel_id": channel.id,
                "email_normalized": email_norm,
                "code_hash": hash_otp_code(code, salt),
                "salt": salt,
                "expires_at": now + timedelta(minutes=OTP_TTL_MINUTES),
                "attempts": 0,
                "state": "pending",
                "request_ip_hash": hash_identifier(ip_address) if ip_address else False,
                "session_token_hash": hash_identifier(session_token) if session_token else False,
            }
        )
        return record, code

    def _verify_code(self, code_input):
        """Constant-time OTP verification with TTL & brute-force lockout."""
        self.ensure_one()
        now = fields.Datetime.now()
        rec = self.sudo()
        if rec.state != "pending":
            return False, rec.state
        if rec.expires_at < now:
            rec.write({"state": "expired"})
            return False, "expired"
        if rec.attempts >= OTP_MAX_ATTEMPTS:
            rec.write({"state": "blocked"})
            return False, "blocked"
        if verify_otp_hash(code_input, rec.salt, rec.code_hash):
            rec.write({"state": "verified"})
            return True, "verified"

        new_attempts = rec.attempts + 1
        new_state = "blocked" if new_attempts >= OTP_MAX_ATTEMPTS else "pending"
        rec.write({"attempts": new_attempts, "state": new_state})
        return False, new_state

    @api.model
    def _cron_gc_expired_otps(self):
        """Delete OTP records expired/finished for more than 1 hour."""
        cutoff = fields.Datetime.now() - timedelta(hours=1)
        stale = self.sudo().search(
            [
                "|",
                ("expires_at", "<", cutoff),
                "&",
                ("state", "in", ("verified", "expired", "blocked")),
                ("write_date", "<", cutoff),
            ]
        )
        count = len(stale)
        stale.unlink()
        return count
