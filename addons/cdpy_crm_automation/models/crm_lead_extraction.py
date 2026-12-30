"""CRM Lead extraction (phone only, anti-spam, anti-duplicate) & Portal auth_signup hook (ODOO-34)."""
import logging

from odoo import _, api, fields, models

from ..services.otp_security import (
    has_clear_buy_intent,
    normalize_email,
    normalize_phone,
)

_logger = logging.getLogger(__name__)


class DiscussChannelOtpState(models.Model):
    _inherit = "discuss.channel"

    cdpy_email_verified = fields.Boolean(
        string="Email đã xác thực OTP",
        default=False,
        readonly=True,
        copy=False,
    )
    cdpy_verified_email = fields.Char(
        string="Email xác thực",
        readonly=True,
        copy=False,
        index=True,
    )
    cdpy_verified_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Khách hàng đã xác thực",
        readonly=True,
        copy=False,
        ondelete="set null",
    )
    cdpy_verified_session_hash = fields.Char(
        string="Session hash đã xác thực",
        readonly=True,
        copy=False,
        groups="base.group_system",
    )


class CrmLeadQualification(models.Model):
    _inherit = "crm.lead"

    cdpy_event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện liên quan",
        index=True,
        ondelete="set null",
        help="Sự kiện nguồn từ phiên chat /event (FR-06, BR-01).",
    )
    cdpy_ai_qualified = fields.Boolean(
        string="Lead AI đã xác thực",
        default=False,
        index=True,
        help="Đánh dấu Lead được tạo từ phiên chat đã xác thực OTP & đủ nhu cầu rõ ràng (FR-06).",
    )

    @api.model
    def cdpy_find_duplicate_lead(self, email="", phone="", event_id=None):
        """Deduplicate leads by (email_from or phone) + cdpy_event_id."""
        email_norm = normalize_email(email)
        phone_norm = normalize_phone(phone)
        if not email_norm and not phone_norm:
            return self.browse()

        contact_domain = []
        if email_norm and phone_norm:
            contact_domain = ["|", ("email_from", "=ilike", email_norm), ("phone", "=", phone_norm)]
        elif email_norm:
            contact_domain = [("email_from", "=ilike", email_norm)]
        else:
            contact_domain = [("phone", "=", phone_norm)]

        event_domain = [("cdpy_event_id", "=", int(event_id))] if event_id else [("cdpy_event_id", "=", False)]
        return self.sudo().search(event_domain + contact_domain, order="id desc", limit=1)

    @api.model
    def cdpy_create_or_get_qualified_lead(
        self,
        channel,
        contact_name,
        email,
        phone="",
        need_text="",
        partner=None,
    ):
        """Create a qualified crm.lead (stage New, using phone only — zero mobile field) or return existing one."""
        clean_name = " ".join(str(contact_name or "").split())[:120]
        email_norm = normalize_email(email)
        phone_norm = normalize_phone(phone)
        clean_need = " ".join(str(need_text or "").split())[:1000]

        if not clean_name or (not email_norm and not phone_norm):
            return self.browse(), False, "missing_contact"
        if not has_clear_buy_intent(clean_need):
            return self.browse(), False, "unclear_intent"

        event = channel.sudo().cdpy_event_id
        existing = self.cdpy_find_duplicate_lead(
            email=email_norm,
            phone=phone_norm,
            event_id=event.id if event else None,
        )
        if existing:
            if not existing.cdpy_livechat_channel_id:
                existing.sudo().write({"cdpy_livechat_channel_id": channel.id})
            return existing, False, "duplicate"

        stage_new = self.env["crm.stage"].sudo().search([], order="sequence asc, id asc", limit=1)
        lead_title = (
            _("[%(event)s] %(name)s — Đăng ký / Tư vấn vé")
            % {"event": event.name[:60], "name": clean_name}
            if event
            else _("%(name)s — Quan tâm sự kiện") % {"name": clean_name}
        )
        vals = {
            "name": lead_title,
            "type": "lead",
            "contact_name": clean_name,
            "email_from": email_norm or False,
            "phone": phone_norm or False,
            "partner_id": partner.id if partner else False,
            "cdpy_event_id": event.id if event else False,
            "cdpy_ai_qualified": True,
            "cdpy_livechat_channel_id": channel.id,
            "description": clean_need,
            "stage_id": stage_new.id if stage_new else False,
        }
        lead = self.sudo().create(vals)
        return lead, True, "created"

    @api.model
    def cdpy_provision_portal_user_via_signup(self, email, contact_name=""):
        """Safely link existing Portal user or create new Portal user and send auth_signup link.

        Security invariants:
        - Internal users (base.group_user) are strictly rejected (no takeover/reset).
        - Existing Portal users are linked WITHOUT resetting their password.
        - New Portal users receive an auth_signup password-set link (NEVER plaintext password).
        """
        email_norm = normalize_email(email)
        users_sudo = self.env["res.users"].sudo()
        partners_sudo = self.env["res.partner"].sudo()

        existing_user = users_sudo.search([("login", "=ilike", email_norm)], limit=1)
        if existing_user:
            if existing_user.has_group("base.group_user"):
                return None, "internal_user_blocked", False
            return existing_user.partner_id, "existing_portal", False

        partner = partners_sudo.search([("email", "=ilike", email_norm)], limit=1)
        if not partner:
            partner = partners_sudo.create(
                {
                    "name": (" ".join(str(contact_name or "").split())[:120]) or email_norm.split("@")[0],
                    "email": email_norm,
                }
            )

        portal_group = self.env.ref("base.group_portal")
        new_user = users_sudo.with_context(no_reset_password=True).create(
            {
                "name": partner.name,
                "login": email_norm,
                "email": email_norm,
                "partner_id": partner.id,
                "group_ids": [(6, 0, [portal_group.id])],
            }
        )
        # Send Odoo standard auth_signup password setup link (zero plaintext password in email).
        mail_sent = False
        try:
            partner.signup_prepare(signup_type="signup")
            template = self.env.ref("auth_signup.set_password_email", raise_if_not_found=False)
            if template:
                icp = self.env["ir.config_parameter"].sudo()
                sender = (icp.get_param("mail.default.from") or "").strip()
                if not sender:
                    smtp_server = self.env["ir.mail_server"].sudo().search(
                        [("active", "=", True)], order="sequence, id", limit=1
                    )
                    sender = (smtp_server.smtp_user or "").strip() if smtp_server else ""
                if sender and "<" not in sender:
                    sender = f"Trợ lý AI Sự kiện CD-PY <{sender}>"
                email_values = {"email_from": sender} if sender else None
                template.sudo().send_mail(new_user.id, force_send=True, email_values=email_values)
                mail_sent = True
        except Exception as exc:
            _logger.warning("CDPY auth_signup mail dispatch failed for user %s: %s", new_user.id, exc)
        return partner, "portal_created", mail_sent
