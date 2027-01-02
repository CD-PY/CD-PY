import base64
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..services.g1_file_parser import build_g1_template


@tagged("post_install", "-at_install", "cdpy_event_workflow", "odoo_44")
class TestBtcUnifiedChatbox(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_event_user = cls.env.ref("event.group_event_user")
        cls.group_approver = cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver")

        cls.btc_user = cls.env["res.users"].create(
            {
                "name": "BTC Chatbox User",
                "login": "btc_chatbox_user_odoo44",
                "email": "btc_chatbox_user_odoo44@example.com",
                "group_ids": [(6, 0, [cls.group_user.id, cls.group_event_user.id])],
            }
        )
        cls.approver_user = cls.env["res.users"].create(
            {
                "name": "BTC Chatbox Approver",
                "login": "btc_chatbox_approver_odoo44",
                "email": "btc_chatbox_approver_odoo44@example.com",
                "group_ids": [
                    (6, 0, [cls.group_user.id, cls.group_event_user.id, cls.group_approver.id])
                ],
            }
        )
        cls.plain_user = cls.env["res.users"].create(
            {
                "name": "Plain Non-BTC User",
                "login": "plain_non_btc_odoo44",
                "email": "plain_non_btc_odoo44@example.com",
                "group_ids": [(6, 0, [cls.group_user.id])],
            }
        )

    def test_01_open_ended_g1_question_routes_to_llm_and_safe_fallback(self):
        """Comment #10124: open advisory question at G1 calls cdpy.ai.client instead of rigid 5/5 error."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.btc_user)
        state = Session.api_create_session("Tư vấn tên sự kiện")
        session = Session.browse(state["id"])

        captured = []

        def fake_generate_structured(_self, payload):
            captured.append(payload)
            return {
                "status": "success",
                "fallback_required": False,
                "structured_data": {
                    "answer_text": "Gợi ý 3 tên sự kiện: 1. AI Summit 2026, 2. TechConnect VN, 3. Future Ops Day.",
                    "proposed_action": "none",
                    "requires_human_confirm": True,
                },
            }

        ai_cls = type(self.env["cdpy.ai.client"])
        with patch.object(ai_cls, "generate_structured", new=fake_generate_structured):
            res = session.api_send_message("hãy cho tôi một số tên sự kiện để tôi chọn")

        self.assertEqual(len(captured), 1)
        from odoo.addons.cdpy_core_ai.models.ai_client import _adapt
        adapted = _adapt(captured[0])
        self.assertTrue(adapted, "Payload must pass cdpy_core_ai._adapt() without returning {}")
        self.assertEqual(adapted["feature_module"], "event_workflow")
        self.assertEqual(adapted["actor_scope"], "internal_btc")
        self.assertEqual(adapted["response_schema_name"], "BTCAssistantOutput")
        self.assertFalse(res["event"], "Open question must NOT auto-create event.event (BR-04)")
        last_body = res["messages"][-1]["body"]
        self.assertIn("AI Summit 2026", last_body)
        self.assertNotIn("Còn thiếu (5/5 mục bắt buộc", last_body)

        # Fallback when AI client returns error (BR-05) still gives helpful suggestions, not rigid error
        with patch.object(
            ai_cls,
            "generate_structured",
            return_value={"status": "error", "fallback_required": True},
        ):
            res_fb = session.api_send_message("gợi ý thêm tên sự kiện giúp tôi")
        fb_body = res_fb["messages"][-1]["body"]
        self.assertIn("5 gợi ý tên sự kiện", fb_body)
        self.assertNotIn("Còn thiếu (5/5 mục bắt buộc", fb_body)

    def test_02_unified_chatbox_api_import_confirm_and_gate_approve(self):
        """End-to-end API flow: create session -> import .xlsx (BR-04) -> confirm G1 -> approver approves G1."""
        SessionBtc = self.env["cdpy.btc.chat.session"].with_user(self.btc_user)
        created = SessionBtc.api_create_session("Phiên Box Chat Thống Nhất")
        session = SessionBtc.browse(created["id"])

        listed = SessionBtc.api_list_sessions()
        self.assertFalse(listed["is_gate_approver"])
        self.assertTrue(any(s["id"] == session.id for s in listed["sessions"]))

        # Import valid .xlsx -> fills G1 preview card, does NOT create event yet (BR-04)
        xlsx_bytes, filename, _ = build_g1_template("xlsx")
        res_imp = session.api_import_g1_file(filename, base64.b64encode(xlsx_bytes).decode("ascii"))
        self.assertFalse(res_imp["event"])
        self.assertTrue(res_imp["g1_draft"]["ready_to_create"])
        self.assertEqual(res_imp["g1_draft"]["seats_max"], 200)
        self.assertEqual(len(res_imp["g1_draft"]["tickets"]), 2)

        # Explicit human confirmation creates draft event & submits G1 only
        res_confirm = session.api_confirm_create_event_g1()
        self.assertTrue(res_confirm["event"])
        self.assertFalse(res_confirm["event"]["is_published"])
        g1 = next(g for g in res_confirm["gates"] if g["gate_code"] == "G1")
        self.assertEqual(g1["state"], "submitted")

        # Gate Approver approves G1 via api_gate_action -> proactively advances to G2
        res_app = session.with_user(self.approver_user).api_gate_action(g1["id"], "approve")
        self.assertEqual(res_app["current_gate"], "G2")
        g1_after = next(g for g in res_app["gates"] if g["gate_code"] == "G1")
        self.assertEqual(g1_after["state"], "approved")

    def test_03_unified_chatbox_rbac_and_gate_lock_enforcement(self):
        """Non-BTC users blocked; BTC user cannot self-approve; locked gates cannot be bypassed."""
        with self.assertRaises(AccessError):
            self.env["cdpy.btc.chat.session"].with_user(self.plain_user).api_list_sessions()
        with self.assertRaises(AccessError):
            self.env["cdpy.btc.chat.session"].with_user(self.plain_user).api_create_session()

        SessionBtc = self.env["cdpy.btc.chat.session"].with_user(self.btc_user)
        created = SessionBtc.api_create_session("RBAC Gate Test")
        session = SessionBtc.browse(created["id"])
        xlsx_bytes, filename, _ = build_g1_template("md")
        session.api_import_g1_file(filename, base64.b64encode(xlsx_bytes).decode("ascii"))
        res_confirm = session.api_confirm_create_event_g1()

        g1 = next(g for g in res_confirm["gates"] if g["gate_code"] == "G1")
        g2 = next(g for g in res_confirm["gates"] if g["gate_code"] == "G2")

        # Normal BTC user cannot approve G1
        with self.assertRaises(AccessError):
            session.api_gate_action(g1["id"], "approve")

        # Even Gate Approver cannot approve locked G2 before G1 is approved (ODOO-29 lock preserved)
        with self.assertRaises(UserError):
            session.with_user(self.approver_user).api_gate_action(g2["id"], "approve")

