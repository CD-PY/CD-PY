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
        cls.pm_user = cls.env["res.users"].create(
            {
                "name": "Copilot Gate Approver",
                "login": "cdpy_copilot_pm_test",
                "email": "copilot.pm@example.com",
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("event.group_event_user").id,
                            cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver").id,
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

    def _gate(self, event, code):
        return event.cdpy_gate_ids.filtered(lambda g: g.gate_code == code)

    def test_01_g1_blocks_until_all_5_fields_collected(self):
        """G1 MUST NOT create event.event when only the event name is given; requires all 5/5 items."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.event_user)
        session = Session.create({"draft_input": "Tạo sự kiện Gala Cuối Năm"})

        session.action_send_message()
        self.assertFalse(session.event_id)
        self.assertEqual(session.proposed_event_name, "Gala Cuối Năm")
        self.assertEqual(session.current_gate, "G1")
        self.assertIn("4/5", session.last_ai_reply)

        session.draft_input = "ngày 31/12/2027 lúc 19h tại Hội trường A"
        session.action_send_message()
        self.assertFalse(session.event_id)
        self.assertIn("2/5", session.last_ai_reply)

        session.draft_input = "200 người, mô tả: Chương trình giao lưu tổng kết năm"
        session.action_send_message()
        # BR-04: even with 5/5 items collected via chat, MUST NOT auto-create event.event before human confirms!
        self.assertFalse(session.event_id)
        self.assertIn("CHƯA tự tạo sự kiện", session.last_ai_reply)

        # Explicit human confirmation creates draft event & submits G1
        session.action_create_event_from_g1_draft()
        self.assertTrue(session.event_id)
        self.assertEqual(session.event_id.name, "Gala Cuối Năm")
        self.assertFalse(session.event_id.is_published)
        self.assertEqual(self._gate(session.event_id, "G1").state, "submitted")
        self.assertEqual(self._gate(session.event_id, "G2").state, "pending")

    def test_02_strict_ticket_quota_and_proactive_gate_signals(self):
        """Ticket sum MUST equal seats_max (no unlimited tickets); Gate approve/reopen proactively updates chat."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.event_user)
        session = Session.create(
            {
                "draft_input": (
                    "Tạo sự kiện Đón năm mới 2027 ngày 31/12/2027 lúc 19h tại Hội trường A, "
                    "200 người, mô tả: Đêm nhạc đón giao thừa"
                )
            }
        )
        session.action_send_message()
        self.assertFalse(session.event_id)
        session.action_create_event_from_g1_draft()
        event = session.event_id
        self.assertTrue(event)
        self.assertEqual(self._gate(event, "G1").state, "submitted")

        # Admin approves G1 -> AI PROACTIVELY updates current_gate to G2 & prompts for 200 tickets (no user msg!)
        before_msgs = len(session.message_ids)
        self._gate(event, "G1").with_user(self.pm_user).action_approve()
        self.assertEqual(session.current_gate, "G2")
        self.assertGreater(len(session.message_ids), before_msgs)
        self.assertIn("PHÊ DUYỆT cổng G1", session.last_ai_reply)

        # Ticket WITHOUT quantity -> rejected (no unlimited ticket created!)
        session.draft_input = "vé VIP 500k"
        session.action_send_message()
        self.assertEqual(len(event.event_ticket_ids), 0)
        self.assertIn("thiếu số lượng vé", session.last_ai_reply)

        # Under-allocated tickets (50 + 100 = 150 < 200) -> G2 NOT submitted!
        session.draft_input = "vé VIP 500k 50 vé, vé Thường 200k 100 vé"
        session.action_send_message()
        self.assertEqual(len(event.event_ticket_ids), 2)
        self.assertEqual(self._gate(event, "G2").state, "pending")
        self.assertIn("còn thiếu 50 vé", session.last_ai_reply)

        # Over-allocated tickets (50 + 200 = 250 > 200) -> G2 NOT submitted!
        session.draft_input = "vé Thường 200k 200 vé"
        session.action_send_message()
        self.assertEqual(self._gate(event, "G2").state, "pending")
        self.assertIn("đang dư 50 vé", session.last_ai_reply)

        # Exact allocation (50 + 150 = 200 == seats_max) -> G2 auto-submitted!
        session.draft_input = "vé Thường 200k 150 vé"
        session.action_send_message()
        self.assertEqual(self._gate(event, "G2").state, "submitted")

        # Admin approves G2 -> AI PROACTIVELY checks conflict & auto-submits G3 (no user msg needed!)
        self._gate(event, "G2").with_user(self.pm_user).action_approve()
        self.assertEqual(session.current_gate, "G3")
        self.assertEqual(self._gate(event, "G3").state, "submitted")
        self.assertIn("PHÊ DUYỆT cổng G2", session.last_ai_reply)

        # Admin reopens G2 -> AI PROACTIVELY rolls back current_gate to G2 & notifies!
        self._gate(event, "G2").with_user(self.pm_user).action_reopen()
        self.assertEqual(session.current_gate, "G2")
        self.assertIn("HOÀN TÁC DUYỆT từ cổng G2", session.last_ai_reply)

        # Re-approve G2 & G3 -> AI PROACTIVELY prompts G4 Calendar
        self._gate(event, "G2").with_user(self.event_user).action_submit()
        self._gate(event, "G2").with_user(self.pm_user).action_approve()
        self._gate(event, "G3").with_user(self.pm_user).action_approve()
        self.assertEqual(session.current_gate, "G4")
        self.assertIn("PHÊ DUYỆT cổng G3", session.last_ai_reply)

        # G4 Calendar -> Admin approves G4 -> AI PROACTIVELY prompts G5
        session.draft_input = "Tạo nhắc lịch calendar"
        session.action_send_message()
        self.assertEqual(len(session.calendar_event_ids), 2)
        self.assertEqual(self._gate(event, "G4").state, "submitted")
        self._gate(event, "G4").with_user(self.pm_user).action_approve()
        self.assertEqual(session.current_gate, "G5")
        self.assertIn("PHÊ DUYỆT cổng G4", session.last_ai_reply)

        # G5 report -> Admin approves G5 -> session completed!
        session.draft_input = "Báo cáo sau sự kiện"
        session.action_send_message()
        self.assertEqual(self._gate(event, "G5").state, "submitted")
        self._gate(event, "G5").with_user(self.pm_user).action_approve()
        self.assertEqual(session.state, "completed")
        self.assertIn("PHÊ DUYỆT cổng G5", session.last_ai_reply)

    def test_03_g3_cancel_branch_and_rbac_immutable_history(self):
        """Cancel requires valid reason & waits for Admin; non-event user blocked; history immutable."""
        with self.assertRaises(AccessError):
            self.env["cdpy.btc.chat.session"].with_user(self.basic_user).create(
                {"draft_input": "Hack"}
            )
        session = self.env["cdpy.btc.chat.session"].with_user(self.event_user).create(
            {
                "draft_input": (
                    "Tạo sự kiện Test Hủy ngày 30/12/2027 lúc 14h Online, 50 người, "
                    "mô tả: Kiểm thử luồng hủy sự kiện"
                )
            }
        )
        session.action_send_message()
        self.assertFalse(session.event_id)
        session.action_create_event_from_g1_draft()
        event = session.event_id
        self.assertTrue(event)

        session.draft_input = "Hủy sự kiện"
        session.action_send_message()
        self.assertEqual(session.state, "active")

        session.draft_input = "Hủy sự kiện vì thiếu diễn giả chính"
        session.action_send_message()
        self.assertEqual(session.state, "cancelled")
        self.assertFalse(event.cdpy_cancel_reason)

        with self.assertRaises(UserError):
            session.message_ids.unlink()
