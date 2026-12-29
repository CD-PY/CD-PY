"""Tests for ODOO-34 (FR-06): Email OTP security (TC-OTP-01..08) & CRM Lead extraction (TC-CRM-01..03)."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import HttpCase, TransactionCase, tagged

from ..services.otp_security import (
    OTP_MAX_ATTEMPTS,
    hash_otp_code,
    verify_otp_hash,
)


@tagged("post_install", "-at_install")
class TestCdpyOtpAndLead(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        now = fields.Datetime.now()
        cls.event_a = cls.env["event.event"].create(
            {
                "name": "ODOO-34 Test Conference A",
                "date_begin": now + timedelta(days=7),
                "date_end": now + timedelta(days=7, hours=3),
                "seats_limited": True,
                "seats_max": 100,
            }
        )
        cls.livechat_channel = cls.env["im_livechat.channel"].create(
            {
                "name": "ODOO-34 Livechat",
                "cdpy_ai_enabled": True,
            }
        )
        cls.guest = cls.env["mail.guest"].create({"name": "OTP Visitor"})
        cls.admin = cls.env.ref("base.user_admin")
        cls.channel = cls.env["discuss.channel"].create(
            {
                "name": "OTP Session A",
                "channel_type": "livechat",
                "livechat_channel_id": cls.livechat_channel.id,
                "livechat_operator_id": cls.admin.partner_id.id,
                "cdpy_event_id": cls.event_a.id,
                "channel_member_ids": [Command.create({"guest_id": cls.guest.id})],
            }
        )

    def test_tc_otp_01_hashed_storage_and_constant_time_verify(self):
        """OTP must be stored only as SHA-256 + salt hash, never plaintext code."""
        rec, code = self.env["cdpy.email.otp"]._issue_otp(
            channel=self.channel,
            email="Buyer.One@Example.COM",
            ip_address="127.0.0.1",
            session_token="sess-abc",
        )
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        self.assertEqual(rec.email_normalized, "buyer.one@example.com")
        self.assertNotEqual(rec.code_hash, code)
        self.assertNotIn(code, rec.code_hash)
        self.assertTrue(verify_otp_hash(code, rec.salt, rec.code_hash))
        self.assertEqual(rec.code_hash, hash_otp_code(code, rec.salt))

    def test_tc_otp_02_lockout_after_five_wrong_attempts(self):
        """After 5 wrong attempts, OTP becomes blocked and rejects even the real code."""
        rec, code = self.env["cdpy.email.otp"]._issue_otp(self.channel, "lockout@example.com")
        wrong = "000000" if code != "000000" else "999999"
        for i in range(OTP_MAX_ATTEMPTS):
            ok, state = rec._verify_code(wrong)
            self.assertFalse(ok)
            if i < OTP_MAX_ATTEMPTS - 1:
                self.assertEqual(state, "pending")
            else:
                self.assertEqual(state, "blocked")
        ok_after, state_after = rec._verify_code(code)
        self.assertFalse(ok_after)
        self.assertEqual(state_after, "blocked")

    def test_tc_otp_03_expired_otp_rejected(self):
        """Expired OTP (> 5 minutes) must be rejected and marked expired."""
        rec, code = self.env["cdpy.email.otp"]._issue_otp(self.channel, "expired@example.com")
        rec.sudo().write({"expires_at": fields.Datetime.now() - timedelta(seconds=1)})
        ok, state = rec._verify_code(code)
        self.assertFalse(ok)
        self.assertEqual(state, "expired")

    def test_tc_otp_05_block_internal_admin_email(self):
        """Internal/Admin users (base.group_user) must never be reset or converted to Portal."""
        admin = self.env.ref("base.user_admin")
        if not admin.login or "@" not in admin.login:
            admin.sudo().write({"login": "admin_internal@example.com", "email": "admin_internal@example.com"})
        partner, status, sent = self.env["crm.lead"].cdpy_provision_portal_user_via_signup(
            email=admin.login,
            contact_name="Attacker",
        )
        self.assertIsNone(partner)
        self.assertEqual(status, "internal_user_blocked")
        self.assertFalse(sent)

    def test_tc_otp_06_existing_portal_user_no_password_reset(self):
        """Existing Portal user is linked cleanly WITHOUT sending a password reset email."""
        portal_group = self.env.ref("base.group_portal")
        existing_partner = self.env["res.partner"].create(
            {"name": "Existing Portal", "email": "existing.portal@example.com"}
        )
        existing_user = self.env["res.users"].create(
            {
                "name": "Existing Portal",
                "login": "existing.portal@example.com",
                "email": "existing.portal@example.com",
                "partner_id": existing_partner.id,
                "group_ids": [(6, 0, [portal_group.id])],
            }
        )
        with patch.object(type(self.env["mail.template"]), "send_mail") as mock_send:
            partner, status, sent = self.env["crm.lead"].cdpy_provision_portal_user_via_signup(
                email="existing.portal@example.com",
                contact_name="Existing Portal",
            )
            mock_send.assert_not_called()
        self.assertEqual(partner.id, existing_user.partner_id.id)
        self.assertEqual(status, "existing_portal")
        self.assertFalse(sent)

    def test_tc_otp_07_new_portal_user_uses_auth_signup_no_plaintext_password(self):
        """New verified email creates Portal user and triggers auth_signup template (never plaintext password)."""
        with patch.object(type(self.env["mail.template"]), "send_mail", return_value=1) as mock_send:
            partner, status, sent = self.env["crm.lead"].cdpy_provision_portal_user_via_signup(
                email="new.buyer@example.com",
                contact_name="Nguyen Van A",
            )
        self.assertEqual(status, "portal_created")
        self.assertTrue(partner)
        self.assertTrue(sent)
        mock_send.assert_called_once()
        new_user = self.env["res.users"].sudo().search([("login", "=", "new.buyer@example.com")], limit=1)
        self.assertTrue(new_user.has_group("base.group_portal"))
        self.assertFalse(new_user.has_group("base.group_user"))

    def test_tc_crm_01_02_03_create_qualified_lead_phone_only_and_dedup(self):
        """TC-CRM-01..03: reject spam/unclear intent, create Lead (phone only, stage New), deduplicate."""
        lead_model = self.env["crm.lead"]

        # TC-CRM-02: Missing contact or unclear intent -> must NOT create spam Lead.
        l_spam, created_spam, reason_spam = lead_model.cdpy_create_or_get_qualified_lead(
            channel=self.channel,
            contact_name="Khach Hoi",
            email="hoi@example.com",
            phone="",
            need_text="hi",
        )
        self.assertFalse(l_spam)
        self.assertFalse(created_spam)
        self.assertEqual(reason_spam, "unclear_intent")

        # TC-CRM-01: Qualified buyer -> create Lead in stage New with phone & cdpy_event_id.
        lead1, created1, reason1 = lead_model.cdpy_create_or_get_qualified_lead(
            channel=self.channel,
            contact_name="Tran Thi B",
            email="buyer.b@example.com",
            phone="+84 909 123 456",
            need_text="Tôi muốn đăng ký mua vé VIP sự kiện này",
        )
        self.assertTrue(created1)
        self.assertEqual(reason1, "created")
        self.assertEqual(lead1.phone, "0909123456")
        self.assertEqual(lead1.cdpy_event_id.id, self.event_a.id)
        self.assertTrue(lead1.cdpy_ai_qualified)
        self.assertEqual(lead1.cdpy_livechat_channel_id.id, self.channel.id)
        self.assertNotIn("mobile", lead1._fields)

        # TC-CRM-03: Duplicate (email/phone, cdpy_event_id) -> reuse existing Lead.
        lead2, created2, reason2 = lead_model.cdpy_create_or_get_qualified_lead(
            channel=self.channel,
            contact_name="Tran Thi B",
            email="BUYER.B@example.com",
            phone="0909123456",
            need_text="Tôi muốn mua vé nhóm thêm",
        )
        self.assertFalse(created2)
        self.assertEqual(reason2, "duplicate")
        self.assertEqual(lead2.id, lead1.id)


@tagged("post_install", "-at_install")
class TestCdpyOtpHttpRoutes(HttpCase):

    def _jsonrpc(self, route, params):
        resp = self.url_open(
            route,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "params": params, "id": 1}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertNotIn("error", body, msg=f"JSON-RPC error: {body}")
        return body["result"]

    def test_tc_otp_04_and_08_rate_limit_and_no_spoofing(self):
        """TC-OTP-04 (60s cooldown 429) & TC-OTP-08 (ignore spoofed email_verified=true, no OTP in messages)."""
        now = fields.Datetime.now()
        ev = self.env["event.event"].create(
            {
                "name": "ODOO-34 HTTP Event",
                "date_begin": now + timedelta(days=5),
                "date_end": now + timedelta(days=5, hours=2),
                "seats_limited": True,
                "seats_max": 50,
            }
        )
        if "cdpy_gate_ids" in ev._fields:
            booked_stage = None
            get_booked = getattr(self.env["event.event"], "_get_booked_stage_ids", None)
            if callable(get_booked):
                booked_ids = get_booked()
                if booked_ids:
                    booked_stage = self.env["event.stage"].browse(next(iter(booked_ids)))
            for code in ("G1", "G2", "G3"):
                if code == "G2" and booked_stage:
                    ev.sudo().write({"stage_id": booked_stage.id})
                gate = ev.sudo().cdpy_gate_ids.filtered(lambda g: g.gate_code == code)
                if gate and gate.state != "approved":
                    if hasattr(gate, "action_submit"):
                        gate.action_submit()
                    if hasattr(gate, "action_approve"):
                        gate.action_approve()
        ev.sudo().write({"website_published": True})
        if not self.env["im_livechat.channel"].search([("cdpy_ai_enabled", "=", True)], limit=1):
            self.env["im_livechat.channel"].create({"name": "HTTP OTP LC", "cdpy_ai_enabled": True})

        session = self._jsonrpc("/cdpy_ai_livechat/session", {"event_id": ev.id})
        ch_uuid = session["channel_uuid"]

        # Request OTP (mock SMTP).
        with patch.object(type(self.env["mail.mail"]), "send", return_value=True):
            r1 = self._jsonrpc(
                "/cdpy_crm_automation/otp/request",
                {
                    "channel_uuid": ch_uuid,
                    "email": "http.buyer@example.com",
                    "contact_name": "HTTP Buyer",
                    "phone": "0912345678",
                },
            )
            self.assertTrue(r1["ok"])

            # Immediate resend must hit 60s cooldown (http_status=429).
            r2 = self._jsonrpc(
                "/cdpy_crm_automation/otp/request",
                {
                    "channel_uuid": ch_uuid,
                    "email": "http.buyer@example.com",
                },
            )
            self.assertFalse(r2["ok"])
            self.assertEqual(r2.get("http_status"), 429)
            self.assertEqual(r2.get("error"), "cooldown")

        # Spoofed email_verified=True flag with wrong OTP must FAIL.
        r_spoof = self._jsonrpc(
            "/cdpy_crm_automation/otp/verify",
            {
                "channel_uuid": ch_uuid,
                "email": "http.buyer@example.com",
                "otp_code": "111111",
                "email_verified": True,
            },
        )
        self.assertFalse(r_spoof["ok"])
        channel = self.env["discuss.channel"].sudo().search([("uuid", "=", ch_uuid)], limit=1)
        self.assertFalse(channel.cdpy_email_verified)
        # Ensure OTP code never leaked into mail.message.
        otp_rec = self.env["cdpy.email.otp"].sudo().search([("channel_id", "=", channel.id)], limit=1)
        self.assertTrue(otp_rec)
        msgs = self.env["mail.message"].sudo().search([("model", "=", "discuss.channel"), ("res_id", "=", channel.id)])
        for m in msgs:
            self.assertNotIn("111111", m.body or "")
