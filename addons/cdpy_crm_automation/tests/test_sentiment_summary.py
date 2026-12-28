"""Unit & RBAC tests for FR-07: Negative sentiment ☹️ & PII-safe chat summary (ODOO-42)."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import HttpCase, TransactionCase, tagged

from odoo.addons.cdpy_core_ai.tests.mock_gemini import (
    gemini_http_error,
    gemini_invalid_json,
    gemini_success,
    gemini_timeout,
    mock_gemini,
)
from odoo.addons.cdpy_crm_automation.services.sentiment_analysis import redact_pii


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestCdpySentimentSummary(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.public_user = cls.env.ref("base.public_user")
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "Portal Visitor (ODOO-42 Test)",
                "login": "cdpy_crm_portal_test",
                "email": "portal.test@example.invalid",
                "group_ids": [Command.set([cls.env.ref("base.group_portal").id])],
            }
        )
        cls.basic_user = cls.env["res.users"].create(
            {
                "name": "Internal No-Role User (ODOO-42 Test)",
                "login": "cdpy_crm_basic_test",
                "email": "basic.test@example.invalid",
                "group_ids": [Command.set([cls.env.ref("base.group_user").id])],
            }
        )
        cls.event_user = cls.env["res.users"].create(
            {
                "name": "Event Staff User (ODOO-42 Test)",
                "login": "cdpy_crm_event_test",
                "email": "event.test@example.invalid",
                "group_ids": [
                    Command.set(
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("event.group_event_user").id,
                        ]
                    )
                ],
            }
        )
        cls.sales_user = cls.env["res.users"].create(
            {
                "name": "CRM Sales User (ODOO-42 Test)",
                "login": "cdpy_crm_sales_test",
                "email": "sales.test@example.invalid",
                "group_ids": [
                    Command.set(
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("sales_team.group_sale_salesman").id,
                            cls.env.ref("im_livechat.im_livechat_group_user").id,
                        ]
                    )
                ],
            }
        )
        cls.livechat_channel = cls.env["im_livechat.channel"].create(
            {
                "name": "[TEST] CDPY Sentiment Livechat",
                "user_ids": [Command.link(cls.sales_user.id)],
                "cdpy_ai_enabled": True,
            }
        )
        cls.guest = cls.env["mail.guest"].create({"name": "[TEST] Khach tham du A"})

    def _create_livechat_session(self, name="[TEST] Livechat ODOO-42", messages=None, lead=None):
        channel = self.env["discuss.channel"].create(
            {
                "name": name,
                "channel_type": "livechat",
                "livechat_channel_id": self.livechat_channel.id,
                "livechat_operator_id": self.sales_user.partner_id.id,
                "channel_member_ids": [
                    Command.create({"partner_id": self.sales_user.partner_id.id}),
                    Command.create({"guest_id": self.guest.id}),
                ],
                "cdpy_lead_id": lead.id if lead else False,
            }
        )
        for role, text in (messages or []):
            if role == "user":
                channel.sudo().message_post(
                    body=text,
                    author_id=False,
                    author_guest_id=self.guest.id,
                    message_type="comment",
                    subtype_xmlid="mail.mt_comment",
                )
            else:
                channel.sudo().message_post(
                    body=text,
                    author_id=self.sales_user.partner_id.id,
                    message_type="comment",
                    subtype_xmlid="mail.mt_comment",
                )
        return channel

    def _create_sample_lead(self, name="[TEST] Lead ODOO-42", channel=None, user=None):
        return self.env["crm.lead"].create(
            {
                "name": name,
                "contact_name": "Khach Gia Lap",
                "email_from": "lead-synthetic@example.invalid",
                "phone": "+84901000999",
                "type": "lead",
                "user_id": user.id if user else self.sales_user.id,
                "cdpy_livechat_channel_id": channel.id if channel else False,
            }
        )

    def test_01_pii_redaction_two_layers(self):
        """PII filter masks email, phone, national ID, QR code and secrets without breaking normal numbers."""
        raw = (
            "Email: khach.vip@example.invalid, SĐT 0912.345.678 hoặc +84 988-777-666, "
            "CCCD 079201012345, mã vé QR-EVT998877, key AIzaSyD1234567890ABCDEFGHIJK. "
            "Tôi mua 2 vé giá 500.000đ cho hội thảo năm 2026 ở cổng G3."
        )
        cleaned = redact_pii(raw)
        self.assertNotIn("khach.vip@example.invalid", cleaned)
        self.assertNotIn("0912.345.678", cleaned)
        self.assertNotIn("988-777-666", cleaned)
        self.assertNotIn("079201012345", cleaned)
        self.assertNotIn("QR-EVT998877", cleaned)
        self.assertNotIn("AIzaSyD1234567890ABCDEFGHIJK", cleaned)
        self.assertIn("[EMAIL_AN]", cleaned)
        self.assertIn("[SDT_AN]", cleaned)
        self.assertIn("[DINH_DANH_AN]", cleaned)
        self.assertIn("[MA_VE_AN]", cleaned)
        self.assertIn("[MA_BAO_MAT_AN]", cleaned)
        # Normal non-PII domain facts remain intact
        self.assertIn("2 vé", cleaned)
        self.assertIn("500.000đ", cleaned)
        self.assertIn("2026", cleaned)
        self.assertIn("G3", cleaned)

    def test_02_ai_sentiment_negative_and_lead_sync_zero_pii(self):
        """FR-07 / AC-07.1: Mock Gemini labels negative sentiment, redacts PII before & after AI, syncs Lead."""
        lead = self._create_sample_lead(name="[TEST] Lead Negative Sync")
        channel = self._create_livechat_session(
            name="[TEST] Negative Chat With PII",
            lead=lead,
            messages=[
                (
                    "user",
                    "Tôi rất thất vọng và bức xúc vì chờ thanh toán quá lâu! "
                    "Email của tôi là sensitive.user@example.invalid, SĐT 0912345678, CCCD 079201012345.",
                ),
                ("assistant", "Xin lỗi quý khách, chúng tôi sẽ kiểm tra ngay."),
                (
                    "user",
                    "Mã vé QR-ABC123456 vẫn chưa gửi về, sao hỗ trợ chậm vậy?",
                ),
            ],
        )

        # Deliberately include leaked PII in mocked AI response to prove 2nd-layer output redaction (BR-03)
        mocked_output = {
            "sentiment_label": "negative",
            "top_pain_points": [
                "Khách bức xúc vì chờ thanh toán lâu và chưa nhận vé (email sensitive.user@example.invalid)",
                "Phản hồi chậm với SĐT 0912345678",
            ],
            "repeated_questions": ["Sao hỗ trợ chậm và chưa gửi mã vé QR-ABC123456?"],
            "recommended_faq_updates": ["Bổ sung hướng dẫn thời gian cấp mã vé sau thanh toán"],
        }

        with mock_gemini(gemini_success(mocked_output)) as mocked_post:
            res = channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()

        mocked_post.assert_called_once()
        # Layer-1 PII check: raw PII must NEVER leave Odoo in the HTTP payload to Gemini
        sent_body = json.dumps(mocked_post.call_args.kwargs.get("json", {}), ensure_ascii=False)
        for pii_token in ("sensitive.user@example.invalid", "0912345678", "079201012345", "QR-ABC123456"):
            self.assertNotIn(pii_token, sent_body)

        self.assertEqual(res[channel.id]["sentiment_label"], "negative")
        self.assertFalse(res[channel.id]["fallback"])
        self.assertIn(lead.id, res[channel.id]["synced_lead_ids"])

        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertTrue(channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertEqual(lead.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_livechat_channel_id, channel)

        # Layer-2 PII check: stored summaries on both discuss.channel and crm.lead have 0 PII
        for stored_text in (channel.cdpy_ai_conversation_summary, lead.cdpy_ai_chat_summary):
            self.assertIn("Tiêu cực", stored_text)
            for pii_token in ("sensitive.user@example.invalid", "0912345678", "079201012345", "QR-ABC123456"):
                self.assertNotIn(pii_token, stored_text)

    def test_03_negative_rating_overrides_llm_neutral_and_auto_triggers(self):
        """A ☹️ rating (<= 2) auto-triggers analysis and forces sentiment_label='negative' even if LLM says neutral."""
        lead = self._create_sample_lead(name="[TEST] Lead Rated Unhappy")
        channel = self._create_livechat_session(
            name="[TEST] Unhappy Rating Channel",
            lead=lead,
            messages=[
                ("user", "Hỏi lịch sự kiện thôi."),
                ("assistant", "Sự kiện diễn ra lúc 9h sáng."),
            ],
        )

        # Even if LLM predicts 'neutral', explicit ☹️ rating (1.0) MUST override to 'negative'
        llm_neutral = {
            "sentiment_label": "neutral",
            "top_pain_points": ["Thông tin trả lời còn chung chung"],
            "repeated_questions": [],
            "recommended_faq_updates": ["Bổ sung chi tiết lịch trình"],
        }
        with mock_gemini(gemini_success(llm_neutral)) as mocked_post:
            self.env["rating.rating"].create(
                {
                    "res_model_id": self.env["ir.model"]._get_id("discuss.channel"),
                    "res_id": channel.id,
                    "rating": 1.0,
                    "consumed": True,
                    "feedback": "Không hài lòng, gọi tôi 0987654321 hoặc test.unhappy@example.invalid",
                }
            )

        mocked_post.assert_called_once()
        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertIn("☹️", channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertEqual(lead.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)
        self.assertNotIn("0987654321", lead.cdpy_ai_chat_summary)
        self.assertNotIn("test.unhappy@example.invalid", lead.cdpy_ai_chat_summary)

    def test_04_complaint_handover_auto_flags_negative_without_extra_http(self):
        """Complaint handover immediately flags negative sentiment locally with 0 extra Gemini HTTP calls."""
        lead = self._create_sample_lead(name="[TEST] Lead Complaint Handover")
        channel = self._create_livechat_session(
            name="[TEST] Complaint Handover Channel",
            lead=lead,
            messages=[
                (
                    "user",
                    "Tôi muốn khiếu nại hoàn tiền gấp! Liên hệ complaint.user@example.invalid / 0909111222.",
                ),
            ],
        )
        channel_as_guest = channel.with_user(self.public_user).with_context(guest=self.guest)

        # Zero mocked HTTP responses -> asserts no Gemini call is made inside public handover path
        with mock_gemini() as mocked_post:
            channel_as_guest.cdpy_trigger_handover(
                reason="complaint",
                expected_channel_uuid=channel.uuid,
            )

        mocked_post.assert_not_called()
        self.assertEqual(channel.cdpy_ai_mode, "handed_off")
        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertTrue(channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertEqual(lead.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)
        self.assertNotIn("complaint.user@example.invalid", lead.cdpy_ai_chat_summary)
        self.assertNotIn("0909111222", lead.cdpy_ai_chat_summary)

    def test_05_fallback_on_429_timeout_invalid_json_and_disabled(self):
        """BR-05: 429, timeout, invalid JSON and AI_CHATBOT_ENABLED=False fall back safely to local analyzer."""
        channel = self._create_livechat_session(
            name="[TEST] Fallback Sentiment Channel",
            messages=[
                ("user", "Dịch vụ quá tệ và chậm, tôi rất thất vọng! Email fail@example.invalid"),
            ],
        )

        for label, resp in (
            ("429", gemini_http_error(429)),
            ("timeout", gemini_timeout()),
            ("invalid_json", gemini_invalid_json()),
        ):
            with self.subTest(case=label):
                with mock_gemini(resp) as mocked_post:
                    res = channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()
                mocked_post.assert_called_once()
                self.assertTrue(res[channel.id]["fallback"])
                self.assertEqual(channel.cdpy_sentiment_label, "negative")
                self.assertIn("Fallback", channel.cdpy_ai_conversation_summary)
                self.assertNotIn("fail@example.invalid", channel.cdpy_ai_conversation_summary)

        # AI_CHATBOT_ENABLED=False must NOT invoke HTTP at all
        with mock_gemini() as mocked_post, patch.dict("os.environ", {"AI_CHATBOT_ENABLED": "false"}):
            res_disabled = channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()
        mocked_post.assert_not_called()
        self.assertTrue(res_disabled[channel.id]["fallback"])
        self.assertEqual(res_disabled[channel.id]["fallback_reason"], "disabled")
        self.assertEqual(channel.cdpy_sentiment_label, "negative")

    def test_06_crm_lead_manual_sync_and_backlink_inheritance(self):
        """Sales can sync sentiment from crm.lead; new linked leads inherit summary and scrub manual PII."""
        channel = self._create_livechat_session(
            name="[TEST] Lead Sync Source Channel",
            messages=[
                ("user", "Tôi rất bức xúc vì sai giá vé trên trang sự kiện!"),
            ],
        )
        lead = self._create_sample_lead(name="[TEST] Lead Manual Sync", channel=channel)

        mocked_output = {
            "sentiment_label": "negative",
            "top_pain_points": ["Khách phản ánh sai giá vé trên trang sự kiện"],
            "repeated_questions": ["Giá vé chính xác là bao nhiêu?"],
            "recommended_faq_updates": ["Kiểm tra đồng bộ giá vé event_product"],
        }
        with mock_gemini(gemini_success(mocked_output)):
            lead.with_user(self.sales_user).action_cdpy_sync_chat_sentiment()

        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertIn("sai giá vé", lead.cdpy_ai_chat_summary)
        self.assertEqual(channel.cdpy_lead_id, lead)

        # Creating a second lead linked to the already-analyzed channel inherits summary automatically
        lead_2 = self._create_sample_lead(name="[TEST] Lead Inherit Summary", channel=channel)
        self.assertEqual(lead_2.cdpy_sentiment_label, "negative")
        self.assertEqual(lead_2.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)

        # Writing raw PII directly into cdpy_ai_chat_summary is scrubbed automatically
        lead_2.write({"cdpy_ai_chat_summary": "Liên hệ lại qua direct.pii@example.invalid hoặc 0911222333"})
        self.assertNotIn("direct.pii@example.invalid", lead_2.cdpy_ai_chat_summary)
        self.assertNotIn("0911222333", lead_2.cdpy_ai_chat_summary)

        # Lead without any linked livechat session raises clear UserError
        unlinked_lead = self._create_sample_lead(name="[TEST] Unlinked Lead")
        with self.assertRaises(UserError):
            unlinked_lead.with_user(self.sales_user).action_cdpy_sync_chat_sentiment()

    def test_07_rbac_blocks_public_portal_and_unauthorized_users(self):
        """BR-03 / RBAC: Public, Portal and non-role internal users cannot invoke sentiment actions."""
        channel = self._create_livechat_session(
            name="[TEST] RBAC Channel",
            messages=[("user", "Xin hỏi thông tin sự kiện")],
        )
        lead = self._create_sample_lead(name="[TEST] RBAC Lead", channel=channel)

        for bad_user in (self.public_user, self.portal_user, self.basic_user):
            with self.assertRaises(AccessError):
                channel.with_user(bad_user).action_cdpy_analyze_sentiment()

        for non_sales_user in (self.public_user, self.portal_user, self.basic_user, self.event_user):
            with self.assertRaises(AccessError):
                lead.with_user(non_sales_user).action_cdpy_sync_chat_sentiment()

        # Salesman (Own Documents Only) cannot sync a lead owned by another user
        other_lead = self._create_sample_lead(
            name="[TEST] Admin Owned Lead",
            channel=channel,
            user=self.env.ref("base.user_admin"),
        )
        with self.assertRaises(AccessError):
            other_lead.with_user(self.sales_user).action_cdpy_sync_chat_sentiment()

    def test_08_positive_and_neutral_sentiment_paths(self):
        """Positive and neutral conversations are classified accurately without false negative alerts."""
        pos_channel = self._create_livechat_session(
            name="[TEST] Positive Channel",
            messages=[("user", "Cảm ơn bạn tư vấn rất nhiệt tình và rõ ràng, tôi rất hài lòng!")],
        )
        pos_output = {
            "sentiment_label": "positive",
            "top_pain_points": [],
            "repeated_questions": [],
            "recommended_faq_updates": [],
        }
        with mock_gemini(gemini_success(pos_output)):
            pos_channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()
        self.assertEqual(pos_channel.cdpy_sentiment_label, "positive")
        self.assertIn("Tích cực", pos_channel.cdpy_ai_conversation_summary)

        # Local fallback on neutral conversation
        neu_channel = self._create_livechat_session(
            name="[TEST] Neutral Channel",
            messages=[("user", "Sự kiện tổ chức ở hội trường nào?")],
        )
        with mock_gemini(gemini_timeout()):
            neu_channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()
        self.assertEqual(neu_channel.cdpy_sentiment_label, "neutral")
        self.assertIn("Trung tính", neu_channel.cdpy_ai_conversation_summary)

    def test_09_public_ask_turn_ordering_captures_complaint_message(self):
        """Integration with cdpy_ai_livechat /ask: summary captures the exact complaint persisted in _cdpy_record_chat_turn."""
        lead = self._create_sample_lead(name="[TEST] Lead Public Ask Order")
        channel = self._create_livechat_session(
            name="[TEST] Public Ask Ordering Channel",
            lead=lead,
            messages=[],
        )
        channel_as_guest = channel.with_user(self.public_user).with_context(guest=self.guest)
        complaint_msg = (
            "Tôi muốn khiếu nại vì thanh toán xong vẫn chưa nhận vé! "
            "Email order.bug@example.invalid, SĐT 0912345678, CCCD 079201012345."
        )

        # Mirror exact call sequence of /cdpy_ai_livechat/ask: ask() first, then _cdpy_record_chat_turn()
        with mock_gemini() as mocked_post:
            ask_res = channel_as_guest.cdpy_ask_public_assistant(
                complaint_msg,
                expected_channel_uuid=channel.uuid,
            )
            channel_as_guest._cdpy_record_chat_turn(
                complaint_msg,
                ask_res.get("reply_text"),
                expected_channel_uuid=channel.uuid,
                post_assistant=True,
            )

        mocked_post.assert_not_called()
        self.assertEqual(channel.cdpy_ai_mode, "handed_off")
        self.assertEqual(channel.cdpy_handoff_reason, "complaint")
        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertIn("thanh toán xong vẫn chưa nhận vé", channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertEqual(lead.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)
        for pii in ("order.bug@example.invalid", "0912345678", "079201012345"):
            self.assertNotIn(pii, channel.cdpy_ai_conversation_summary)
            self.assertNotIn(pii, lead.cdpy_ai_chat_summary)


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestCdpyEventChatboxRatingHttp(HttpCase):
    def _jsonrpc_raw(self, route, params):
        return self.url_open(
            route,
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "params": params, "id": 1}),
            headers={"Content-Type": "application/json"},
        )

    def test_10_http_public_rating_triggers_negative_and_blocks_spoofing(self):
        """/event chatbox renders 😊/😐/☹️ rating bar; /rate triggers negative sync & blocks UUID spoofing (RBAC-03)."""
        now = fields.Datetime.now()
        admin = self.env.ref("base.user_admin")
        ev = self.env["event.event"].create(
            {
                "name": "[TEST] Event Chatbox Rating HTTP",
                "date_begin": now + timedelta(days=5),
                "date_end": now + timedelta(days=5, hours=3),
                "seats_limited": True,
                "seats_max": 50,
            }
        )
        # Approve G1-G3 through standard workflow if cdpy_event_workflow is installed
        if "cdpy.event.gate" in self.env:
            booked_ids = self.env["event.event"]._get_booked_stage_ids() if hasattr(ev, "_get_booked_stage_ids") else set()
            g1 = ev.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
            if g1:
                g1.with_user(admin).action_approve()
            if booked_ids:
                ev.with_user(admin).write({"stage_id": next(iter(booked_ids))})
            for code in ("G2", "G3"):
                gate = ev.cdpy_gate_ids.filtered(lambda g: g.gate_code == code)
                if gate:
                    gate.with_user(admin).action_approve()
        ev.with_user(admin).write({"website_published": True})

        self.env["im_livechat.channel"].create(
            {
                "name": "[TEST] HTTP Rating Support",
                "user_ids": [Command.link(admin.id)],
                "cdpy_ai_enabled": True,
            }
        )

        # 1. Public /event page renders the inherited rating bar
        page = self.url_open(ev.website_url)
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="cdpy_chatbox_rating_bar"', page.text)
        self.assertIn('data-cdpy-rating="1"', page.text)

        # 2. Visitor starts a livechat session on /event
        sess_resp = self._jsonrpc_raw("/cdpy_ai_livechat/session", {"event_id": ev.id})
        self.assertEqual(sess_resp.status_code, 200)
        sess_data = sess_resp.json()["result"]
        channel_uuid = sess_data["channel_uuid"]
        channel = self.env["discuss.channel"].sudo().browse(sess_data["channel_id"])

        # Attach a CRM Lead to verify end-to-end sync on ☹️ click
        lead = self.env["crm.lead"].sudo().create(
            {
                "name": "[TEST] HTTP Rating Sync Lead",
                "contact_name": "Khach HTTP",
                "email_from": "http.lead@example.invalid",
                "type": "lead",
                "cdpy_livechat_channel_id": channel.id,
            }
        )

        # 3. Visitor submits ☹️ rating (1) with PII in feedback.
        # Public route uses zero-latency local analysis (respecting internal_crm scope in cdpy_core_ai).
        with mock_gemini() as mocked_post:
            rate_resp = self._jsonrpc_raw(
                "/cdpy_crm_automation/rate",
                {
                    "channel_uuid": channel_uuid,
                    "rating": 1,
                    "feedback": "Chờ quá lâu, gọi lại 0912345678 hoặc leak.http@example.invalid",
                },
            )
        mocked_post.assert_not_called()
        self.assertEqual(rate_resp.status_code, 200)
        rate_payload = rate_resp.json()
        self.assertNotIn("error", rate_payload, rate_payload)
        self.assertTrue(rate_payload["result"]["ok"])
        self.assertEqual(rate_payload["result"]["rating"], 1)

        channel.invalidate_recordset()
        lead.invalidate_recordset()
        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertIn("Chờ quá lâu", channel.cdpy_ai_conversation_summary)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertEqual(lead.cdpy_ai_chat_summary, channel.cdpy_ai_conversation_summary)
        self.assertNotIn("0912345678", lead.cdpy_ai_chat_summary)
        self.assertNotIn("leak.http@example.invalid", lead.cdpy_ai_chat_summary)

        # 4. Invalid rating value is rejected safely
        bad_rate = self._jsonrpc_raw(
            "/cdpy_crm_automation/rate",
            {"channel_uuid": channel_uuid, "rating": 99},
        )
        self.assertIn("error", bad_rate.json())

        # 5. Another anonymous visitor (fresh cookie jar) cannot spoof channel_uuid (RBAC-03)
        self.opener.cookies.clear()
        spoof_resp = self._jsonrpc_raw(
            "/cdpy_crm_automation/rate",
            {"channel_uuid": channel_uuid, "rating": 5},
        )
        self.assertIn("error", spoof_resp.json())
