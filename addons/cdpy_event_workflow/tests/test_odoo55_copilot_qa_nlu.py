import base64
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_event_workflow", "odoo_55")
class TestOdoo55CopilotQaNlu(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin_user = cls.env.ref("base.user_admin")
        cls.admin_user.tz = "Asia/Ho_Chi_Minh"
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_event_user = cls.env.ref("event.group_event_user")
        cls.group_approver = cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver")

        cls.approver_user = cls.env["res.users"].create(
            {
                "name": "Trưởng ban ODOO55",
                "login": "approver_odoo55",
                "email": "approver_odoo55@example.com",
                "tz": "Asia/Ho_Chi_Minh",
                "group_ids": [
                    (6, 0, [cls.group_user.id, cls.group_event_user.id, cls.group_approver.id])
                ],
            }
        )

    def _create_g4_published_session(self):
        Session = self.env["cdpy.btc.chat.session"].with_user(self.admin_user)
        s = Session.browse(Session.api_create_session("Stress Test ODOO-55")["id"])
        s.api_send_message(
            "Tạo sự kiện Diễn đàn AI Quốc gia 2027 ngày 20/11/2027 lúc 08h30 tại Trung tâm Hội nghị Quốc gia, "
            "200 người, mô tả: Diễn đàn công nghệ AI toàn quốc"
        )
        s.api_confirm_create_event_g1()
        event = s.event_id

        # Add 2 tickets summing to 200
        self.env["event.event.ticket"].create(
            [
                {"name": "Vé VIP", "event_id": event.id, "seats_limited": True, "seats_max": 50, "price": 500000.0},
                {"name": "Vé Thường", "event_id": event.id, "seats_limited": True, "seats_max": 150, "price": 200000.0},
            ]
        )
        vip_ticket = event.event_ticket_ids.filtered(lambda t: "VIP" in t.name)[:1]
        std_ticket = event.event_ticket_ids.filtered(lambda t: "Thường" in t.name)[:1]

        # Approve G1 -> G2 -> G3 -> Publish (now at G4 Announced/Published!)
        state = s.api_get_session_state()
        for code in ("G1", "G2", "G3"):
            g = next(x for x in state["gates"] if x["gate_code"] == code)
            state = s.with_user(self.approver_user).api_gate_action(g["id"], "approve")
        s.with_user(self.approver_user).api_toggle_publish_event(True)

        # Create 2 open + 1 done registrations (3/200 = 1.5% fill rate)
        self.env["event.registration"].create(
            [
                {"name": "Khách 1", "email": "k1@example.com", "event_id": event.id, "event_ticket_id": vip_ticket.id, "state": "open"},
                {"name": "Khách 2", "email": "k2@example.com", "event_id": event.id, "event_ticket_id": std_ticket.id, "state": "open"},
                {"name": "Khách 3", "email": "k3@example.com", "event_id": event.id, "event_ticket_id": std_ticket.id, "state": "done"},
            ]
        )
        if "cdpy.event.refund.request" in self.env:
            self.env["cdpy.event.refund.request"].create(
                {
                    "event_id": event.id,
                    "attendee_name": "Khách Hoàn Vé",
                    "attendee_email": "refund@example.com",
                    "refund_amount": 200000.0,
                    "source": "attendee_request",
                    "reason": "Bận lịch đột xuất",
                }
            )
        return s, event

    def test_01_stress_test_g4_tricky_questions_no_db_overwrite_no_gate_hijack(self):
        """ODOO-55 P0/P1/P2: 0 DB overwrite on 'hiện tại', 0 hijack on 'hủy'/'G5', real LLM & honest scope refusal."""
        session, event = self._create_g4_published_session()
        orig_venue_id = event.address_id.id
        orig_venue_name = event.address_id.name
        self.assertEqual(session.current_gate, "G4")

        ai_cls = type(self.env["cdpy.ai.client"])

        # Q1 (P0): "hiện tại" MUST NOT overwrite venue; fallback returns exact fill_rate_pct (1.5%)
        with patch.object(ai_cls, "generate_structured", return_value={"status": "error", "fallback_required": True}):
            res1 = session.api_send_message("Tỷ lệ lấp đầy (fill rate) hiện tại của sự kiện là bao nhiêu phần trăm?")
        event.invalidate_recordset()
        self.assertEqual(event.address_id.id, orig_venue_id)
        self.assertEqual(event.address_id.name, orig_venue_name)
        self.assertEqual(res1["current_gate"], "G4")
        reply1 = res1["messages"][-1]["body"]
        self.assertIn("1.5%", reply1)
        self.assertNotIn("[Cổng G4 — Sẵn sàng vận hành", reply1)

        # Q2 (P1): LLM receives valid CDPYAIClientRequest (BTCChatterOutput) & reply is NOT overwritten by G4 template
        captured = []

        def fake_chatter_llm(_self, payload):
            captured.append(payload)
            return {
                "status": "success",
                "fallback_required": False,
                "structured_data": {
                    "summary": "Doanh thu dự kiến hiện tại là 900,000 đ (1 vé VIP + 2 vé Thường).",
                    "suggested_actions": ["Đẩy mạnh truyền thông vé VIP"],
                },
            }

        with patch.object(ai_cls, "generate_structured", new=fake_chatter_llm):
            res2 = session.api_send_message("Chi tiết từng hạng vé, tồn kho và doanh thu dự kiến?")
        self.assertEqual(len(captured), 1)
        from odoo.addons.cdpy_core_ai.models.ai_client import _adapt
        adapted2 = _adapt(captured[0])
        self.assertTrue(adapted2, "Chatter Q&A payload MUST pass cdpy_core_ai._adapt()")
        self.assertEqual(adapted2["feature_module"], "event_workflow")
        self.assertEqual(adapted2["actor_scope"], "internal_btc")
        self.assertEqual(adapted2["response_schema_name"], "BTCChatterOutput")
        self.assertEqual(adapted2["orm_context"]["total_expected_revenue"], 900000.0)
        reply2 = res2["messages"][-1]["body"]
        self.assertIn("900,000 đ", reply2)
        self.assertNotIn("[Cổng G4 — Sẵn sàng vận hành", reply2)

        # Q3 (P1/P2): "G1–G5" MUST NOT hijack into [Chặn tuần tự G5], and context includes approver_name
        with patch.object(ai_cls, "generate_structured", return_value={"status": "error", "fallback_required": True}):
            res3 = session.api_send_message("Thống kê tiến độ 5 cổng G1–G5 và ai đã phê duyệt?")
        self.assertEqual(res3["current_gate"], "G4")
        reply3 = res3["messages"][-1]["body"]
        self.assertNotIn("Chặn tuần tự G5", reply3)
        self.assertIn("Trưởng ban ODOO55", reply3)

        # Q4 (P1/P2): "Đã hủy" / "hoàn/hủy vé" MUST NOT hijack cancel flow or roll gate G4 -> G3!
        with patch.object(ai_cls, "generate_structured", return_value={"status": "error", "fallback_required": True}):
            res4 = session.api_send_message("Có bao nhiêu vé Đã hủy và yêu cầu hoàn/hủy vé?")
        self.assertEqual(res4["current_gate"], "G4")
        self.assertEqual(res4["state"], "active")
        reply4 = res4["messages"][-1]["body"]
        self.assertNotIn("Yêu cầu lý do hủy", reply4)
        self.assertIn("Yêu cầu hoàn/hủy vé", reply4)

        # Q5 (P2): Out-of-scope question (CRM Lead / Live Chat / all events) -> honest scope refusal (plain text, no **)
        res5 = session.api_send_message("CRM có bao nhiêu Lead từ Live Chat toàn hệ thống?")
        self.assertEqual(res5["current_gate"], "G4")
        reply5 = res5["messages"][-1]["body"]
        self.assertIn("ngoài phạm vi", reply5)
        self.assertNotIn("**", reply5)

        # Q6 (ChauKiet L6): "Liệt kê chính sách đổi vé và hoàn tiền của sự kiện" (no ?, has "đổi") -> read-only Q&A!
        with patch.object(ai_cls, "generate_structured", return_value={"status": "error", "fallback_required": True}):
            res6 = session.api_send_message("Liệt kê chính sách đổi vé và hoàn tiền của sự kiện")
        reply6 = res6["messages"][-1]["body"]
        self.assertNotIn("[Cổng G4 — Sẵn sàng vận hành", reply6)
        self.assertIn("Sự cố đang mở: 0 sự cố.", reply6)

        # Q7 (ChauKiet L2): Explicit edit command on published G4 event MUST be blocked without mutating DB!
        orig_seats = event.seats_max
        res7 = session.api_send_message("Đổi sức chứa 999 người")
        event.invalidate_recordset()
        self.assertEqual(event.seats_max, orig_seats)
        self.assertIn("không cho phép chỉnh sửa trực tiếp", res7["messages"][-1]["body"])

    def test_02_block_past_dates_and_invalid_venues_and_no_draft_partner_junk(self):
        """Past dates rejected in chat & file import; gibberish venue rejected; no res.partner created during draft."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.admin_user)
        s = Session.browse(Session.api_create_session("Validate Past & Venue")["id"])
        partners_before = self.env["res.partner"].search_count([])

        # Past date + gibberish venue in chat -> rejected, no partner created
        res = s.api_send_message("Tạo sự kiện Test Quá Khứ ngày 01/01/2020 lúc 09h tại abc, 100 người, mô tả: Test")
        self.assertFalse(s.proposed_date_begin)
        self.assertFalse(s.proposed_venue_name)
        self.assertEqual(self.env["res.partner"].search_count([]), partners_before)
        self.assertIn("đã qua", res["messages"][-1]["body"])

        # Past date in uploaded .md file -> raises UserError
        past_md = (
            "# Đề xuất\n"
            "- **Tên sự kiện:** Sự kiện Quá Khứ\n"
            "- **Ngày bắt đầu (giờ VN):** 01/01/2020 09:00\n"
            "- **Ngày kết thúc (giờ VN):** 01/01/2020 17:00\n"
            "- **Địa điểm / Online:** Hội trường A - 123 Nguyễn Huệ, Q1, TP.HCM\n"
            "- **Sức chứa tối đa:** 100\n"
            "- **Mục tiêu / Mô tả ngắn:** Kiểm thử ngày quá khứ\n"
        ).encode("utf-8")
        with self.assertRaises(UserError) as err:
            s.api_import_g1_file("past.md", base64.b64encode(past_md).decode("ascii"))
        self.assertIn("quá khứ", str(err.exception))

    def test_03_block_g2_approve_without_tickets_in_box_chat(self):
        """Approving G2 via Box Chat api_gate_action MUST fail if event has no tickets or quota mismatch."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.admin_user)
        s = Session.browse(Session.api_create_session("G2 Ticket Guard")["id"])
        s.api_send_message(
            "Tạo sự kiện Test G2 No Tickets ngày 18/11/2027 lúc 09h tại Hội trường B Quận 1, "
            "100 người, mô tả: Kiểm thử chặn duyệt G2 thiếu vé"
        )
        res = s.api_confirm_create_event_g1()
        g1 = next(g for g in res["gates"] if g["gate_code"] == "G1")
        res = s.with_user(self.approver_user).api_gate_action(g1["id"], "approve")
        self.assertTrue(res["g2_missing_fields"])

        g2 = next(g for g in res["gates"] if g["gate_code"] == "G2")
        with self.assertRaises(UserError) as err:
            s.with_user(self.approver_user).api_gate_action(g2["id"], "approve")
        self.assertIn("G2", str(err.exception))

        # Add exact 100 tickets -> G2 approve now succeeds!
        s.api_send_message("vé Tiêu chuẩn 150k 100 vé")
        res_ok = s.with_user(self.approver_user).api_gate_action(g2["id"], "approve")
        g2_after = next(g for g in res_ok["gates"] if g["gate_code"] == "G2")
        self.assertEqual(g2_after["state"], "approved")

    def test_04_hybrid_llm_nlu_natural_language_g1_respects_br04(self):
        """Natural-language Vietnamese message at G1 extracts fields via LLM NLU into draft preview (BR-04)."""
        Session = self.env["cdpy.btc.chat.session"].with_user(self.admin_user)
        s = Session.browse(Session.api_create_session("Hybrid NLU G1")["id"])

        def fake_nlu(_self, payload):
            return {
                "status": "success",
                "fallback_required": False,
                "structured_data": {
                    "answer_text": "Đã hiểu yêu cầu sự kiện.",
                    "proposed_action": "draft_event_description",
                    "requires_human_confirm": True,
                    "draft_payload": {
                        "suggested_description": json.dumps(
                            {
                                "event_name": "Giao lưu Công nghệ Sinh viên 2027",
                                "date_begin": "15/10/2027 09:00",
                                "date_end": "15/10/2027 16:00",
                                "venue_name": "Nhà văn hóa Thanh niên, Quận 1, TP.HCM",
                                "seats_max": 150,
                                "description": "Kết nối sinh viên và doanh nghiệp công nghệ",
                                "tickets": [{"name": "Vé Thường", "price": 200000, "seats_max": 150}],
                            },
                            ensure_ascii=False,
                        )
                    },
                },
            }

        ai_cls = type(self.env["cdpy.ai.client"])
        with patch.object(ai_cls, "generate_structured", new=fake_nlu):
            res = s.api_send_message(
                "Cuối năm sau mình muốn làm buổi giao lưu công nghệ tầm trăm rưỡi khách ở Nhà văn hóa Thanh niên Q1"
            )

        # Draft populated via NLU, event NOT auto-created (BR-04)
        self.assertFalse(res["event"])
        self.assertTrue(res["g1_draft"]["ready_to_create"])
        self.assertEqual(res["g1_draft"]["event_name"], "Giao lưu Công nghệ Sinh viên 2027")
        self.assertEqual(res["g1_draft"]["seats_max"], 150)
        self.assertEqual(res["g1_draft"]["date_begin"], "15/10/2027 09:00")

    def test_05_all_4_ai_callers_pass_core_ai_adapt_and_quick_prompts_use_2027(self):
        """PR #93 review: verify ALL 4 AI callers produce valid payloads accepted by cdpy_core_ai._adapt()."""
        from odoo.addons.cdpy_core_ai.models.ai_client import _adapt

        Session = self.env["cdpy.btc.chat.session"].with_user(self.admin_user)
        s = Session.browse(Session.api_create_session("Adapt Contract Check")["id"])

        # Quick prompts at G1 must use 2027 (not past year 2026)
        prompts = s._build_quick_prompts()
        quick_g1 = next(p["text"] for p in prompts if "Điền nhanh G1" in p["label"])
        self.assertIn("2027", quick_g1)
        self.assertNotIn("2026", quick_g1)

        # Verify all 3 BTCAssistantOutput callers in btc_copilot.py pass _adapt()
        captured = []

        def capture_only(_self, payload):
            captured.append(payload)
            return {"status": "error", "fallback_required": True}

        ai_cls = type(self.env["cdpy.ai.client"])
        with patch.object(ai_cls, "generate_structured", new=capture_only):
            s._extract_g1_with_llm_nlu("Cuối năm 2027 làm sự kiện AI 100 người")
            s._answer_open_g1_consultation("Gợi ý 5 tên sự kiện Robotics 2027")
            s._extract_g1_with_ai_fallback("Nội dung file tự do", {}, "md", ["event_name"])

        self.assertEqual(len(captured), 3)
        for idx, req in enumerate(captured, start=1):
            adapted = _adapt(req)
            self.assertTrue(adapted, f"Caller #{idx} payload rejected by cdpy_core_ai._adapt()")
            self.assertEqual(adapted["feature_module"], "event_workflow")
            self.assertEqual(adapted["actor_scope"], "internal_btc")
            self.assertEqual(adapted["response_schema_name"], "BTCAssistantOutput")

        # Verify 4th caller: event_event_ai._build_core_ai_chatter_request passes _adapt()
        session_g4, event_g4 = self._create_g4_published_session()
        ctx = event_g4.build_btc_event_context()[event_g4.id]
        chatter_req = event_g4._build_core_ai_chatter_request(ctx, "Liệt kê chi tiết vé")
        adapted_chatter = _adapt(chatter_req)
        self.assertTrue(adapted_chatter, "Chatter Q&A payload rejected by cdpy_core_ai._adapt()")
        self.assertEqual(adapted_chatter["feature_module"], "event_workflow")
        self.assertEqual(adapted_chatter["actor_scope"], "internal_btc")
        self.assertEqual(adapted_chatter["response_schema_name"], "BTCChatterOutput")

