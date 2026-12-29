from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_event_workflow")
class TestCdpyBtcAssistant(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.event_user = cls.env["res.users"].create(
            {
                "name": "BTC Event User (Test)",
                "login": "cdpy_btc_event_user_test",
                "email": "btc.user@example.com",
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
                "name": "Non-Event User (Test)",
                "login": "cdpy_non_event_user_test",
                "email": "basic.user@example.com",
                "group_ids": [(6, 0, [cls.env.ref("base.group_user").id])],
            }
        )
        cls.event_a = cls.env["event.event"].create(
            {
                "name": "[TEST] Hoi thao BTC A",
                "date_begin": "2026-12-25 02:00:00",
                "date_end": "2026-12-25 09:00:00",
                "seats_limited": True,
                "seats_max": 50,
            }
        )
        cls.event_b = cls.env["event.event"].create(
            {
                "name": "[TEST] Hoi thao BTC B",
                "date_begin": "2026-12-26 02:00:00",
                "date_end": "2026-12-26 09:00:00",
                "seats_limited": True,
                "seats_max": 20,
            }
        )
        cls.ticket_a = cls.env["event.event.ticket"].create(
            {
                "name": "Standard Test",
                "event_id": cls.event_a.id,
                "seats_max": 50,
            }
        )
        # 2 open + 1 done registrations on event_a
        cls.reg_open_1 = cls.env["event.registration"].create(
            {
                "name": "Attendee 1",
                "email": "a1@example.com",
                "event_id": cls.event_a.id,
                "event_ticket_id": cls.ticket_a.id,
                "state": "open",
            }
        )
        cls.reg_open_2 = cls.env["event.registration"].create(
            {
                "name": "Attendee 2",
                "email": "a2@example.com",
                "event_id": cls.event_a.id,
                "event_ticket_id": cls.ticket_a.id,
                "state": "open",
            }
        )
        cls.reg_done = cls.env["event.registration"].create(
            {
                "name": "Attendee 3",
                "email": "a3@example.com",
                "event_id": cls.event_a.id,
                "event_ticket_id": cls.ticket_a.id,
                "state": "done",
            }
        )

    def test_01_batch_orm_context_and_fallback_tc_ew_07(self):
        """AC-03.1 & TC-EW-07: Batch _read_group returns exact DB counts & safe ORM fallback."""
        events = (self.event_a | self.event_b).with_user(self.event_user)
        contexts = events.build_btc_event_context()

        ctx_a = contexts[self.event_a.id]
        self.assertEqual(ctx_a["seats_max"], 50)
        self.assertEqual(ctx_a["seats_reserved"], 2)
        self.assertEqual(ctx_a["seats_used"], 1)
        self.assertEqual(ctx_a["seats_available"], 47)
        self.assertEqual(ctx_a["registrations_by_state"]["open"], 2)
        self.assertEqual(ctx_a["registrations_by_state"]["done"], 1)
        self.assertTrue(ctx_a["as_of_utc"])

        ctx_b = contexts[self.event_b.id]
        self.assertEqual(ctx_b["seats_available"], 20)
        self.assertEqual(ctx_b["registrations_by_state"]["done"], 0)

        # Fallback path when cdpy.ai.client is unavailable
        before_published = self.event_a.website_published
        before_stage = self.event_a.stage_id.id
        before_msg_count = len(self.event_a.message_ids)

        with patch.object(type(self.event_a), "_get_ai_client", return_value=None):
            res = self.event_a.with_user(self.event_user).action_ask_btc_assistant(
                question="Con bao nhieu ve va ai da check-in?"
            )

        self.assertTrue(res[self.event_a.id]["fallback"])
        self.assertIn("47", self.event_a.cdpy_ai_brief_summary)
        self.assertIn("1", self.event_a.cdpy_ai_brief_summary)
        self.assertGreater(len(self.event_a.message_ids), before_msg_count)
        # BR-04: Must not mutate sensitive state
        self.assertEqual(self.event_a.website_published, before_published)
        self.assertEqual(self.event_a.stage_id.id, before_stage)
        self.assertEqual(self.reg_open_1.state, "open")

    def test_02_mocked_ai_client_success_and_error_fallback(self):
        """TC-EW-07: Uses cdpy.ai.client.generate_structured when available and falls back on error."""
        mock_client = MagicMock()
        # Simulate Odoo AbstractModel empty recordset where bool(env['cdpy.ai.client']) is False
        mock_client.__bool__.return_value = False
        self.assertFalse(bool(mock_client))
        mock_client.generate_structured.return_value = {
            "status": "success",
            "fallback_required": False,
            "structured_data": {
                "summary": "Su kien A con 47 ve trong va 1 nguoi da check-in.",
                "suggested_actions": ["Nhac truong ban duyet cong G3"],
            },
        }
        with patch.object(type(self.event_a), "_get_ai_client", return_value=mock_client):
            res = self.event_a.with_user(self.event_user).action_ask_btc_assistant(
                question="Tom tat nhanh tien do"
            )

        self.assertFalse(res[self.event_a.id]["fallback"])
        self.assertIn("Su kien A con 47 ve trong", self.event_a.cdpy_ai_brief_summary)
        self.assertIn("Nhac truong ban duyet cong G3", self.event_a.cdpy_ai_brief_summary)
        mock_client.generate_structured.assert_called_once()
        payload = mock_client.generate_structured.call_args[0][0]
        self.assertEqual(payload["task_type"], "organizer_chatter_qa")
        self.assertEqual(payload["trusted_context"]["seats_available"], 47)

        # Error fallback when Gemini returns timeout / fallback_required=True
        mock_client.generate_structured.return_value = {
            "status": "timeout",
            "fallback_required": True,
            "structured_data": {},
        }
        with patch.object(type(self.event_a), "_get_ai_client", return_value=mock_client):
            res_err = self.event_a.with_user(self.event_user).action_ask_btc_assistant(
                question="Kiem tra lai"
            )
        self.assertTrue(res_err[self.event_a.id]["fallback"])
        self.assertEqual(res_err[self.event_a.id]["fallback_reason"], "timeout")

    def test_03_rbac_blocks_unauthorized_user(self):
        """BR-03 & RBAC: Users without event.group_event_user cannot invoke BTC assistant."""
        with self.assertRaises(AccessError):
            self.event_a.with_user(self.basic_user).build_btc_event_context()
        with self.assertRaises(AccessError):
            self.event_a.with_user(self.basic_user).action_ask_btc_assistant()

    def test_04_wizard_submit_question(self):
        """Wizard submits BTC question and updates event brief summary."""
        wiz = (
            self.env["cdpy.btc.assistant.wizard"]
            .with_user(self.event_user)
            .create(
                {
                    "event_id": self.event_a.id,
                    "question": "Bao cao nhanh so ve con lai",
                }
            )
        )
        with patch.object(type(self.event_a), "_get_ai_client", return_value=None):
            action = wiz.action_submit_question()
        self.assertEqual(action["type"], "ir.actions.act_window_close")
        self.assertIn("Bao cao nhanh so ve con lai", self.event_a.cdpy_ai_brief_summary)

    def test_05_empty_recordset_ai_client_truthiness(self):
        """Regression for PR #19: self.env['cdpy.ai.client'] is an empty AbstractModel recordset (bool is False)."""
        fake_ok = {
            "status": "success",
            "fallback_required": False,
            "structured_data": {
                "summary": "Ket qua tu AbstractModel empty recordset (bool=False).",
                "suggested_actions": ["Kiem tra danh sach check-in"],
            },
        }
        if "cdpy.ai.client" in self.env:
            ai_client = self.event_a._get_ai_client()
            self.assertIsNotNone(ai_client)
            self.assertFalse(bool(ai_client))
            with patch.object(
                type(self.env["cdpy.ai.client"]),
                "generate_structured",
                return_value=fake_ok,
            ) as mocked_gen:
                res = self.event_a.with_user(self.event_user).action_ask_btc_assistant(
                    question="Test truc tiep cdpy.ai.client"
                )
            mocked_gen.assert_called_once()
        else:
            self.assertIsNone(self.event_a._get_ai_client())
            empty_recordset = self.env["cdpy.btc.assistant.wizard"].browse()
            self.assertFalse(bool(empty_recordset))
            with (
                patch.object(type(self.event_a), "_get_ai_client", return_value=empty_recordset),
                patch.object(
                    type(empty_recordset),
                    "generate_structured",
                    create=True,
                    return_value=fake_ok,
                ) as mocked_gen,
            ):
                res = self.event_a.with_user(self.event_user).action_ask_btc_assistant(
                    question="Test empty recordset bool=False"
                )
            mocked_gen.assert_called_once()

        self.assertFalse(res[self.event_a.id]["fallback"])
        self.assertIn(
            "Ket qua tu AbstractModel empty recordset",
            self.event_a.cdpy_ai_brief_summary,
        )

    def test_06_chatter_ai_command_and_history(self):
        """Log note starting with /ai triggers OdooBot reply and stores history in mail.message."""
        bot_partner = self.env.ref("base.partner_root")
        before_count = len(self.event_a.cdpy_ai_history_ids)

        # Regular note without /ai must NOT trigger AI reply
        self.event_a.with_user(self.event_user).message_post(
            body="Ghi chu noi bo binh thuong",
            subtype_xmlid="mail.mt_note",
            message_type="comment",
        )
        self.assertEqual(len(self.event_a.cdpy_ai_history_ids), before_count)

        # Send message (mt_comment) with /ai also triggers reply, always stored as internal Log note (BR-03)
        mt_note = self.env.ref("mail.mt_note")
        with patch.object(type(self.event_a), "_get_ai_client", return_value=None):
            self.event_a.with_user(self.event_user).message_post(
                body="/ai kiem tra tu send message",
                subtype_xmlid="mail.mt_comment",
                message_type="comment",
            )
        self.assertEqual(len(self.event_a.cdpy_ai_history_ids), before_count + 2)
        bot_reply = self.event_a.cdpy_ai_history_ids.filtered(
            lambda m: m.author_id.id == bot_partner.id
        )[:1]
        self.assertEqual(bot_reply.subtype_id.id, mt_note.id)

        # Internal Log note with /ai triggers AI reply authored by OdooBot
        with patch.object(type(self.event_a), "_get_ai_client", return_value=None):
            self.event_a.with_user(self.event_user).message_post(
                body="/ai con bao nhieu ve trong?",
                subtype_xmlid="mail.mt_note",
                message_type="comment",
            )
        history = self.event_a.cdpy_ai_history_ids
        self.assertEqual(len(history), before_count + 4)
        self.assertIn(bot_partner.id, history.mapped("author_id").ids)
        self.assertIn("con bao nhieu ve trong?", self.event_a.cdpy_ai_brief_summary)
        self.assertNotIn("ai_client_unavailable", self.event_a.cdpy_ai_brief_summary)


