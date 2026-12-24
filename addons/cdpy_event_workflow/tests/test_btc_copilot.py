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
        cls.venue = cls.env["res.partner"].create({"name": "[TEST] Hoi truong Copilot"})

    def test_01_full_g1_to_g5_flow_with_br04_and_calendar(self):
        """Global Copilot works with NO event, respects BR-04, creates Calendar reminders once, posts G5 report."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.event_user)
        session = Session.create({"draft_input": "Tạo sự kiện Workshop AI 2027 cho 150 người"})
        self.assertFalse(session.event_id)

        # G1: AI proposes draft event name & seats, MUST NOT create event yet (BR-04)
        session.action_send_message()
        self.assertFalse(session.event_id)
        self.assertEqual(session.current_gate, "G1")
        self.assertEqual(session.proposed_action, "create_event_g1")
        self.assertEqual(session.proposed_seats_max, 150)
        self.assertIn("Workshop AI 2027", session.proposed_event_name)
        self.assertEqual(len(session.message_ids), 2)

        # Admin clicks confirm -> creates event.event (New) + 5 gates G1-G5
        session.action_confirm_create_event_g1()
        self.assertTrue(session.event_id)
        self.assertFalse(session.event_id.is_published)
        self.assertEqual(len(session.event_id.cdpy_gate_ids), 5)
        self.assertEqual(session.current_gate, "G2")

        # G2: asks for missing details & suggests content, confirm updates event without publishing
        session.draft_input = "Bo sung chi tiet cho 200 nguoi"
        session.action_send_message()
        self.assertEqual(session.current_gate, "G2")
        self.assertEqual(session.proposed_seats_max, 200)
        session.proposed_venue_id = self.venue.id
        session.action_confirm_update_details_g2()
        self.assertEqual(session.event_id.seats_max, 200)
        self.assertEqual(session.event_id.address_id.id, self.venue.id)
        self.assertFalse(session.event_id.is_published)

        # G4: create Odoo calendar.event reminders (no duplicates on second click)
        session.draft_input = "Tao nhac lich calendar"
        session.action_send_message()
        self.assertEqual(session.current_gate, "G4")
        session.action_confirm_create_calendar_g4()
        self.assertEqual(len(session.calendar_event_ids), 2)
        session.action_confirm_create_calendar_g4()
        self.assertEqual(len(session.calendar_event_ids), 2)

        # G5: generate real ORM post-event report and post to Chatter
        session.draft_input = "Bao cao sau su kien"
        session.action_send_message()
        self.assertEqual(session.current_gate, "G5")
        session.action_confirm_post_report_g5()
        self.assertEqual(session.state, "completed")
        self.assertIn("G5", session.event_id.cdpy_ai_brief_summary)

    def test_02_g3_cancel_branch_requires_reason(self):
        """G3 cancel branch blocks empty reason and posts approval request note without auto-cancelling."""
        session = self.env["cdpy.btc.chat.session"].with_user(self.event_user).create(
            {"proposed_event_name": "[TEST] Su kien se huy"}
        )
        session.action_confirm_create_event_g1()
        event = session.event_id

        with self.assertRaises(UserError):
            session.action_confirm_request_cancel_g3()

        session.draft_input = "Hủy sự kiện vì thiếu diễn giả chính"
        session.action_send_message()
        self.assertEqual(session.current_gate, "G3")
        self.assertEqual(session.proposed_action, "request_cancel_g3")

        session.action_confirm_request_cancel_g3()
        self.assertEqual(session.state, "cancelled")
        self.assertFalse(event.cdpy_cancel_reason)  # Still waits for Gate Approver (BR-04)!

    def test_03_rbac_and_immutable_history(self):
        """Non-event user cannot access Copilot; chat history messages cannot be deleted."""
        with self.assertRaises(AccessError):
            self.env["cdpy.btc.chat.session"].with_user(self.basic_user).create(
                {"draft_input": "Hack"}
            )
        session = self.env["cdpy.btc.chat.session"].with_user(self.event_user).create(
            {"draft_input": "Tao su kien Test Immutable"}
        )
        session.action_send_message()
        with self.assertRaises(UserError):
            session.message_ids.unlink()

