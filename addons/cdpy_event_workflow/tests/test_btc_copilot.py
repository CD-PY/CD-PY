from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_event_workflow")
class TestCdpyBtcCopilot(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.event_user = cls.env["res.users"].create(
            {
                "name": "Copilot BTC User",
                "login": "cdpy_copilot_user_test",
                "email": "copilot.user@example.com",
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("event.group_event_user").id,
                        ],
                    )
                ],
            }
        )
        cls.basic_user = cls.env["res.users"].create(
            {
                "name": "Copilot Basic User",
                "login": "cdpy_copilot_basic_test",
                "email": "copilot.basic@example.com",
                "group_ids": [(6, 0, [cls.env.ref("base.group_user").id])],
            }
        )
        cls.venue = cls.env["res.partner"].create({"name": "Hội trường A"})

    def test_01_agentic_g1_to_g5_with_tickets_prices_and_auto_submit(self):
        """AI auto-creates draft event, parses tickets+prices+venue+date, auto-submits G1-G5, NEVER auto-approves."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.event_user)
        session = Session.create({"draft_input": "Tạo sự kiện Đón năm mới 2027"})
        self.assertFalse(session.event_id)

        # G1: AI auto-creates draft event (unpublished) and auto-submits G1
        session.action_send_message()
        self.assertTrue(session.event_id)
        self.assertEqual(session.event_id.name, "Đón năm mới 2027")
        self.assertFalse(session.event_id.is_published)
        self.assertEqual(len(session.event_id.cdpy_gate_ids), 5)
        g1 = session.event_id.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
        self.assertEqual(g1.state, "submitted")
        self.assertNotIn("**", session.last_ai_reply)

        # G2: Natural chat with venue, seats, multiple tickets + Vietnamese prices (500k, 200k)
        session.draft_input = (
            "ngày 31/12/2026 lúc 19h tại Hội trường A, 200 người, "
            "vé VIP 500k 50 vé, vé Thường 200k 150 vé"
        )
        session.action_send_message()
        event = session.event_id
        self.assertEqual(event.seats_max, 200)
        self.assertEqual(event.address_id.name, "Hội trường A")
        self.assertEqual(len(event.event_ticket_ids), 2)
        vip = event.event_ticket_ids.filtered(lambda t: "vip" in t.name.lower())
        std = event.event_ticket_ids.filtered(lambda t: "thường" in t.name.lower())
        self.assertEqual(vip.seats_max, 50)
        self.assertEqual(std.seats_max, 150)
        if "price" in event.event_ticket_ids._fields:
            self.assertEqual(vip.price, 500000.0)
            self.assertEqual(std.price, 200000.0)

        # Upsert existing ticket (same name updates instead of duplicating)
        session.draft_input = "vé VIP 600k 60 vé"
        session.action_send_message()
        self.assertEqual(len(event.event_ticket_ids), 2)
        self.assertEqual(vip.seats_max, 60)
        if "price" in event.event_ticket_ids._fields:
            self.assertEqual(vip.price, 600000.0)

        # G2 & G3 auto-submitted, NEVER auto-approved (BR-04!)
        g2 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G2")
        g3 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G3")
        self.assertEqual(g2.state, "submitted")
        self.assertEqual(g3.state, "submitted")
        self.assertFalse(event.is_published)

        # G4: auto-creates 2 non-duplicate Calendar reminders + auto-submits G4
        session.draft_input = "Tạo nhắc lịch calendar"
        session.action_send_message()
        self.assertEqual(len(session.calendar_event_ids), 2)
        g4 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G4")
        self.assertEqual(g4.state, "submitted")
        session.draft_input = "nhắc lịch lại"
        session.action_send_message()
        self.assertEqual(len(session.calendar_event_ids), 2)

        # G5: posts real ORM report + auto-submits G5
        session.draft_input = "Báo cáo sau sự kiện"
        session.action_send_message()
        self.assertEqual(session.state, "completed")
        self.assertIn("G5", event.cdpy_ai_brief_summary)
        g5 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G5")
        self.assertEqual(g5.state, "submitted")

    def test_02_g3_cancel_branch_requires_reason_and_never_auto_cancels(self):
        """G3 cancel branch requires valid reason and waits for Admin approval (BR-04)."""
        session = self.env["cdpy.btc.chat.session"].with_user(self.event_user).create(
            {"draft_input": "Tạo sự kiện Test Hủy"}
        )
        session.action_send_message()
        event = session.event_id

        # Cancel without reason -> AI asks for reason, does NOT cancel
        session.draft_input = "Hủy sự kiện"
        session.action_send_message()
        self.assertEqual(session.state, "active")
        self.assertFalse(session.proposed_cancel_reason)

        # Cancel with valid reason -> logs request for Admin, does NOT auto-cancel event
        session.draft_input = "Hủy sự kiện vì thiếu diễn giả chính"
        session.action_send_message()
        self.assertEqual(session.state, "cancelled")
        self.assertIn("thiếu diễn giả chính", session.proposed_cancel_reason)
        self.assertFalse(event.cdpy_cancel_reason)

    def test_03_rbac_and_immutable_history(self):
        """Non-event user cannot access Copilot; chat history messages cannot be deleted."""
        with self.assertRaises(AccessError):
            self.env["cdpy.btc.chat.session"].with_user(self.basic_user).create(
                {"draft_input": "Hack"}
            )
        session = self.env["cdpy.btc.chat.session"].with_user(self.event_user).create(
            {"draft_input": "Tạo sự kiện Test Immutable"}
        )
        session.action_send_message()
        with self.assertRaises(UserError):
            session.message_ids.unlink()
