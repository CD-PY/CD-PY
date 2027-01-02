"""Unit tests for Vietnamese HTML payment confirmation & e-ticket email on CdpyTicketOrder."""
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestPaymentConfirmationEmail(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        now = fields.Datetime.now()
        cls.venue = cls.env["res.partner"].create({
            "name": "Hội trường B — Quận 1",
            "street": "123 Nguyễn Huệ",
            "city": "TP.HCM",
        })
        cls.event = cls.env["event.event"].sudo().create({
            "name": "Hội thảo AI Thực chiến 2027",
            "date_tz": "Asia/Ho_Chi_Minh",
            "date_begin": fields.Datetime.to_datetime("2027-02-20 02:00:00"),
            "date_end": fields.Datetime.to_datetime("2027-02-20 10:00:00"),
            "address_id": cls.venue.id,
            "seats_limited": True,
            "seats_max": 100,
        })
        ticket_vals = {
            "event_id": cls.event.id,
            "name": "Vé Tiêu chuẩn",
            "seats_max": 50,
        }
        if "price" in cls.env["event.event.ticket"]._fields:
            ticket_vals["price"] = 150000.0
        cls.ticket = cls.env["event.event.ticket"].sudo().create(ticket_vals)
        cls.partner = cls.env["res.partner"].sudo().create({
            "name": "Nguyễn Minh Quân",
            "email": "quan.test@example.invalid",
            "phone": "0909123456",
        })
        cls.lead = cls.env["crm.lead"].sudo().create({
            "name": "[Test] Nguyễn Minh Quân",
            "contact_name": "Nguyễn Minh Quân",
            "email_from": "quan.test@example.invalid",
            "phone": "0909123456",
            "partner_id": cls.partner.id,
            "type": "lead",
        })
        cls.env["ir.config_parameter"].sudo().set_param("mail.default.from", "kietphuchau@gmail.com")

    def test_01_mark_paid_sends_single_vietnamese_eticket_email_with_barcodes_and_idempotency(self):
        """_mark_paid sends 1 Vietnamese HTML email with local VN time, discount, barcodes, and skips duplicate English after_sub mail."""
        order = self.env["cdpy.ticket.order"].sudo().create({
            "order_code": "99000111222",
            "ref_code": "CDPY-TEST-001",
            "event_id": self.event.id,
            "ticket_id": self.ticket.id,
            "partner_id": self.partner.id,
            "lead_id": self.lead.id,
            "quantity": 2,
            "unit_price": 150000,
            "subtotal_amount": 300000,
            "discount_code_str": "NOIBO",
            "discount_amount": 60000,
            "amount_expected": 240000,
            "provider": "payos",
            "state": "pending",
        })

        Mail = self.env["mail.mail"].sudo()
        before_ids = set(Mail.search([("email_to", "=", self.partner.email)]).ids)

        def fake_send(mail_self, *args, **kwargs):
            mail_self.write({"state": "sent"})
            return True

        with patch.object(type(Mail), "send", new=fake_send):
            ok1 = order._mark_paid(240000)
            # Second call (e.g., webhook + polling race) MUST NOT send a second email
            ok2 = order._mark_paid(240000)

        self.assertTrue(ok1)
        self.assertTrue(ok2)
        self.assertEqual(order.state, "paid")
        self.assertTrue(order.confirmation_email_sent)
        self.assertEqual(len(order.registration_ids), 2)

        sent_mails = Mail.search([
            ("email_to", "=", self.partner.email),
            ("id", "not in", list(before_ids)),
        ])
        self.assertEqual(len(sent_mails), 1, "Must send EXACTLY 1 consolidated Vietnamese confirmation email (no duplicate)")

        mail = sent_mails[0]
        self.assertIn("Xác nhận thanh toán thành công", mail.subject)
        self.assertIn("CDPY-TEST-001", mail.subject)
        self.assertIn("kietphuchau@gmail.com", mail.email_from or "")
        body = mail.body_html or ""
        self.assertIn("CDPY-TEST-001", body)
        self.assertIn("99000111222", body)
        self.assertIn("Hội thảo AI Thực chiến 2027", body)
        self.assertIn("09:00 – 17:00 ngày 20/02/2027 (giờ Việt Nam)", body)
        self.assertNotIn("2027-02-20T02:00:00", body)
        self.assertIn("NOIBO", body)
        self.assertIn("240.000 đ", body)
        self.assertIn("Vé Tiêu chuẩn × 2", body)
        for reg in order.registration_ids:
            self.assertIn(reg.barcode, body)

    def test_02_free_order_and_smtp_failure_do_not_break_paid_state(self):
        """Free order sends Vietnamese registration email; SMTP error never breaks _mark_paid()."""
        free_order = self.env["cdpy.ticket.order"].sudo().create({
            "order_code": "99000111223",
            "ref_code": "CDPY-FREE-002",
            "event_id": self.event.id,
            "ticket_id": self.ticket.id,
            "partner_id": self.partner.id,
            "quantity": 1,
            "unit_price": 0,
            "subtotal_amount": 0,
            "amount_expected": 0,
            "provider": "free",
            "state": "paid",
        })
        Mail = self.env["mail.mail"].sudo()

        def fake_send(mail_self, *args, **kwargs):
            mail_self.write({"state": "sent"})
            return True

        with patch.object(type(Mail), "send", new=fake_send):
            free_order._sync_event_registrations()
            sent = free_order._send_payment_confirmation_email()
        self.assertTrue(sent)
        self.assertTrue(free_order.confirmation_email_sent)

        # Now verify SMTP exception does NOT roll back PAID state or registrations
        fail_order = self.env["cdpy.ticket.order"].sudo().create({
            "order_code": "99000111224",
            "ref_code": "CDPY-FAIL-003",
            "event_id": self.event.id,
            "ticket_id": self.ticket.id,
            "partner_id": self.partner.id,
            "quantity": 1,
            "unit_price": 150000,
            "subtotal_amount": 150000,
            "amount_expected": 150000,
            "provider": "payos",
            "state": "pending",
        })
        with patch.object(type(Mail), "send", side_effect=RuntimeError("Temporary SMTP error")):
            paid_ok = fail_order._mark_paid(150000)

        self.assertTrue(paid_ok)
        self.assertEqual(fail_order.state, "paid")
        self.assertTrue(fail_order.registrations_created)
        self.assertFalse(fail_order.confirmation_email_sent)
