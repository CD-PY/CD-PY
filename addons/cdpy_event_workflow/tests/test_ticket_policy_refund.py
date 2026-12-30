"""ODOO-50: Unit & integration tests for Early Bird pricing and attendee refund/cancel workflow."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEventTicketPolicyAndRefund(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.event_user = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "BTC User ODOO-50",
                "login": "btc_user_odoo50@example.invalid",
                "group_ids": [Command.set([cls.env.ref("event.group_event_user").id])],
            }
        )
        cls.approver = cls.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Gate Approver ODOO-50",
                "login": "approver_odoo50@example.invalid",
                "group_ids": [
                    Command.set(
                        [
                            cls.env.ref("event.group_event_user").id,
                            cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver").id,
                        ]
                    )
                ],
            }
        )
        now = fields.Datetime.now()
        cls.event = cls.env["event.event"].create(
            {
                "name": "Hội thảo Early Bird ODOO-50",
                "date_begin": now + timedelta(days=10),
                "date_end": now + timedelta(days=11),
                "seats_limited": True,
                "seats_max": 100,
            }
        )

    def _create_early_bird_ticket(self, start_offset_days=-2, end_offset_days=3):
        now = fields.Datetime.now()
        return self.env["event.event.ticket"].create(
            {
                "name": "Vé Early Bird",
                "event_id": self.event.id,
                "cdpy_price_tier": "early_bird",
                "cdpy_regular_price": 500000.0,
                "cdpy_promo_price": 300000.0,
                "cdpy_promo_date_start": now + timedelta(days=start_offset_days),
                "cdpy_promo_date_end": now + timedelta(days=end_offset_days),
                "seats_max": 20,
            }
        )

    def test_01_early_bird_pricing_windows_and_constraints(self):
        ticket = self._create_early_bird_ticket(start_offset_days=-1, end_offset_days=2)
        self.assertEqual(ticket.cdpy_tier_status, "active")
        self.assertEqual(ticket.cdpy_effective_price, 300000.0)

        now = fields.Datetime.now()
        self.assertEqual(ticket.cdpy_get_effective_price(at_dt=now - timedelta(days=5)), 500000.0)
        self.assertEqual(ticket.cdpy_get_effective_price(at_dt=now + timedelta(days=5)), 500000.0)

        ticket.write(
            {
                "cdpy_promo_date_start": now + timedelta(days=2),
                "cdpy_promo_date_end": now + timedelta(days=5),
            }
        )
        self.assertEqual(ticket.cdpy_tier_status, "upcoming")
        self.assertEqual(ticket.cdpy_effective_price, 500000.0)

        ticket.write(
            {
                "cdpy_promo_date_start": now - timedelta(days=5),
                "cdpy_promo_date_end": now - timedelta(days=1),
            }
        )
        self.assertEqual(ticket.cdpy_tier_status, "expired")
        self.assertEqual(ticket.cdpy_effective_price, 500000.0)

        with self.assertRaises(ValidationError):
            ticket.write({"cdpy_promo_price": 600000.0})
        with self.assertRaises(ValidationError):
            ticket.write({"cdpy_regular_price": -1000.0})
        with self.assertRaises(ValidationError):
            ticket.write(
                {
                    "cdpy_promo_date_start": now + timedelta(days=5),
                    "cdpy_promo_date_end": now + timedelta(days=1),
                }
            )

    def test_02_attendee_refund_workflow_rbac_and_audit(self):
        ticket = self._create_early_bird_ticket()
        reg = self.env["event.registration"].create(
            {
                "event_id": self.event.id,
                "event_ticket_id": ticket.id,
                "name": "Khách A",
                "email": "khach_a@example.invalid",
                "state": "open",
            }
        )
        seats_before = ticket.seats_available

        req = self.env["cdpy.event.refund.request"].with_user(self.event_user).create(
            {
                "registration_id": reg.id,
                "refund_amount": 300000.0,
                "source": "attendee_request",
                "reason": "Khách bận công tác đột xuất.",
            }
        )
        self.assertTrue(req.name.startswith("RF-"))
        self.assertEqual(req.state, "pending_review")
        self.assertEqual(req.attendee_name, "Khách A")
        self.assertEqual(req.attendee_email, "khach_a@example.invalid")

        # Duplicate open request for same registration must be blocked
        with self.assertRaises(UserError):
            self.env["cdpy.event.refund.request"].create(
                {
                    "registration_id": reg.id,
                    "reason": "Tạo trùng",
                }
            )

        # Non-approver cannot approve / reject / mark refunded (BR-04)
        with self.assertRaises(AccessError):
            req.with_user(self.event_user).action_approve()
        with self.assertRaises(AccessError):
            req.with_user(self.event_user).action_reject()
        with self.assertRaises(AccessError):
            req.with_user(self.event_user).action_mark_refunded()

        # Approver approves -> registration cancelled -> seats returned (BR-01)
        req.with_user(self.approver).action_approve()
        self.assertEqual(req.state, "approved")
        self.assertEqual(req.approver_id, self.approver)
        self.assertEqual(reg.state, "cancel")
        self.assertEqual(ticket.seats_available, seats_before + 1)

        # Cannot approve twice
        with self.assertRaises(UserError):
            req.with_user(self.approver).action_approve()

        # Mark refunded
        req.with_user(self.approver).action_mark_refunded()
        self.assertEqual(req.state, "refunded")
        self.assertTrue(req.refunded_at)

        # Audit protection: unlink blocked (BR-04)
        with self.assertRaises(UserError):
            req.with_user(self.approver).unlink()

    def test_03_reject_requires_note_and_allows_resubmit(self):
        reg = self.env["event.registration"].create(
            {
                "event_id": self.event.id,
                "name": "Khách B",
                "email": "khach_b@example.invalid",
                "state": "open",
            }
        )
        req = self.env["cdpy.event.refund.request"].create(
            {
                "registration_id": reg.id,
                "reason": "Muốn hủy vé",
            }
        )
        with self.assertRaises(UserError):
            req.with_user(self.approver).action_reject()
        req.write({"note": "Quá hạn hỗ trợ hoàn vé theo quy định."})
        req.with_user(self.approver).action_reject()
        self.assertEqual(req.state, "rejected")
        self.assertEqual(reg.state, "open")

        # After rejection, a new request for the same registration is permitted
        req2 = self.env["cdpy.event.refund.request"].create(
            {
                "registration_id": reg.id,
                "reason": "Trình lại có chứng từ y tế",
            }
        )
        self.assertEqual(req2.state, "pending_review")

    def test_04_cancel_wizard_batch_refund_and_email_queue(self):
        ticket = self._create_early_bird_ticket()
        regs = self.env["event.registration"].create(
            [
                {
                    "event_id": self.event.id,
                    "event_ticket_id": ticket.id,
                    "name": "Khách 1",
                    "email": "k1_odoo50@example.invalid",
                    "state": "open",
                },
                {
                    "event_id": self.event.id,
                    "event_ticket_id": ticket.id,
                    "name": "Khách 2",
                    "email": "k2_odoo50@example.invalid",
                    "state": "open",
                },
                {
                    "event_id": self.event.id,
                    "event_ticket_id": ticket.id,
                    "name": "Khách đã hủy trước",
                    "email": "k3_odoo50@example.invalid",
                    "state": "cancel",
                },
            ]
        )
        wizard = self.env["cdpy.event.cancel.wizard"].with_user(self.approver).create(
            {
                "event_id": self.event.id,
                "cancel_reason": "Thời tiết bất khả kháng.",
                "create_refund_requests": True,
                "notify_attendees": True,
            }
        )
        wizard.action_confirm_cancel()

        self.assertEqual(self.event.cdpy_cancel_reason, "Thời tiết bất khả kháng.")
        self.assertFalse(self.event.is_published)

        refunds = self.env["cdpy.event.refund.request"].search(
            [("event_id", "=", self.event.id), ("source", "=", "event_cancelled")]
        )
        self.assertEqual(len(refunds), 2)
        self.assertEqual(set(refunds.mapped("registration_id").ids), {regs[0].id, regs[1].id})
        self.assertTrue(all(r.refund_amount == 300000.0 for r in refunds))
        self.assertTrue(all(r.notified_at for r in refunds))

        mails = self.env["mail.mail"].sudo().search(
            [("email_to", "in", ["k1_odoo50@example.invalid", "k2_odoo50@example.invalid"])]
        )
        self.assertEqual(len(mails), 2)

        # Idempotent: calling follow-up again creates zero duplicate refund requests
        created_again, _mails_again = wizard._process_cancellation_follow_up(
            self.event, "Gọi lặp"
        )
        self.assertEqual(created_again, 0)
