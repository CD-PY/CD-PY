"""ODOO-42 Hardening Tests: PII A1-A5, Hybrid Few-shot RAG, k-NN Fallback, ir.cron & Exemplar RBAC."""
import json
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.cdpy_core_ai.tests.mock_gemini import (
    gemini_http_error,
    gemini_success,
    gemini_timeout,
    mock_gemini,
)

from ..services.sentiment_analysis import analyze_sentiment_fallback, has_negative_signal, redact_pii


@tagged("post_install", "-at_install", "cdpy_crm_automation", "cdpy_sentiment_rag")
class TestCdpySentimentRagAndPiiHardening(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.public_user = cls.env.ref("base.public_user")
        cls.admin_user = cls.env.ref("base.user_admin")
        cls.sales_user = cls.env["res.users"].create(
            {
                "name": "RAG Test Sales User",
                "login": "cdpy_rag_sales_user",
                "email": "rag.sales@example.invalid",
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
        cls.sales_manager = cls.env["res.users"].create(
            {
                "name": "RAG Test Sales Manager",
                "login": "cdpy_rag_sales_mgr",
                "email": "rag.mgr@example.invalid",
                "group_ids": [
                    Command.set(
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("sales_team.group_sale_manager").id,
                        ]
                    )
                ],
            }
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "name": "RAG Test Portal User",
                "login": "cdpy_rag_portal_user",
                "email": "rag.portal@example.invalid",
                "group_ids": [Command.set([cls.env.ref("base.group_portal").id])],
            }
        )
        cls.livechat_channel = cls.env["im_livechat.channel"].create(
            {
                "name": "[TEST RAG] Livechat Channel",
                "user_ids": [Command.link(cls.sales_user.id)],
                "cdpy_ai_enabled": True,
            }
        )
        cls.guest = cls.env["mail.guest"].create({"name": "[TEST RAG] Guest"})

    def _create_channel(self, name, messages=None, lead=None):
        channel = self.env["discuss.channel"].create(
            {
                "name": name,
                "channel_type": "livechat",
                "livechat_channel_id": self.livechat_channel.id,
                "livechat_operator_id": self.sales_user.partner_id.id,
                "cdpy_lead_id": lead.id if lead else False,
                "channel_member_ids": [
                    Command.create({"partner_id": self.sales_user.partner_id.id}),
                    Command.create({"guest_id": self.guest.id}),
                ],
            }
        )
        for role, body in (messages or []):
            if role == "assistant":
                channel.sudo().message_post(
                    body=body,
                    author_id=self.sales_user.partner_id.id,
                    message_type="comment",
                    subtype_xmlid="mail.mt_comment",
                )
            else:
                channel.with_user(self.public_user).with_context(guest=self.guest).sudo().message_post(
                    body=body,
                    author_id=False,
                    author_guest_id=self.guest.id,
                    message_type="comment",
                    subtype_xmlid="mail.mt_comment",
                )
        return channel

    def test_01_pii_hardening_a1_to_a5_and_exemplar_auto_redaction(self):
        """Verify all 5 reported PII cases (A1-A5) plus automatic PII scrubbing on exemplar creation."""
        # A1: Accented 'mã vé ABC123456'
        r_a1 = redact_pii("Dịch vụ quá tệ, mã vé ABC123456 chưa vào cổng được")
        self.assertNotIn("ABC123456", r_a1)
        self.assertIn("[MA_VE_AN]", r_a1)

        # A2: Spaced/hyphenated 12-digit CCCD '079 201 012 345'
        r_a2 = redact_pii("Số của tôi là 079 201 012 345 và 079-201-012-345")
        self.assertNotIn("079 201", r_a2)
        self.assertNotIn("079-201", r_a2)
        self.assertEqual(r_a2.count("[DINH_DANH_AN]"), 2)

        # A3: Parenthesized phone '(091) 234 5678' and '(+84) 912 345 678'
        r_a3 = redact_pii("Dịch vụ quá tệ, gọi (091) 234 5678 hoặc (+84) 912 345 678")
        self.assertNotIn("091", r_a3)
        self.assertNotIn("912", r_a3)
        self.assertEqual(r_a3.count("[SDT_AN]"), 2)

        # A4: Large price 'giá 500000000' must NOT be falsely masked as CMND
        r_a4 = redact_pii("Dịch vụ quá tệ, vé giá 500000000 là quá đắt")
        self.assertIn("500000000", r_a4)
        self.assertNotIn("[DINH_DANH_AN]", r_a4)

        # A5: 'ticket online giá bao nhiêu' must NOT mask ordinary word 'online'
        r_a5 = redact_pii("Dịch vụ quá tệ, ticket online giá bao nhiêu?")
        self.assertIn("ticket online", r_a5)
        self.assertNotIn("[MA_VE_AN]", r_a5)

        # Exemplar model auto-redacts PII if manager pastes raw text
        ex = self.env["cdpy.sentiment.exemplar"].with_user(self.sales_manager).create(
            {
                "name": "Test PII Auto Scrub",
                "sample_text": "Khách gửi mã vé ABC123456 và gọi (091) 234 5678, CCCD 079 201 012 345",
                "sentiment_label": "negative",
                "category": "complaint",
                "rationale": "Test che PII email leak@example.invalid",
            }
        )
        for token in ("ABC123456", "091", "079 201", "leak@example.invalid"):
            self.assertNotIn(token, ex.sample_text)
            self.assertNotIn(token, ex.rationale)

    def test_02_hybrid_rag_exemplars_seed_and_injected_into_gemini_payload(self):
        """Seeded RAG bank (>=30 rows) injects top BM25 + fixed anchor exemplars into Gemini orm_context."""
        exemplar_count = self.env["cdpy.sentiment.exemplar"].search_count([("active", "=", True)])
        self.assertGreaterEqual(exemplar_count, 30)

        channel = self._create_channel(
            "[TEST RAG] Sarcasm Channel",
            messages=[
                ("user", "Chờ 2 tiếng mới có người trả lời, dịch vụ quá đỉnh, tuyệt vời thật sự!"),
            ],
        )
        mocked_ai = {
            "sentiment_label": "negative",
            "top_pain_points": ["Khách mỉa mai vì phải chờ 2 tiếng chưa được phản hồi"],
            "repeated_questions": [],
            "recommended_faq_updates": ["Cải thiện SLA phản hồi live chat"],
        }
        with mock_gemini(gemini_success(mocked_ai)) as mocked_post:
            res = channel.with_user(self.sales_user).action_cdpy_analyze_sentiment()

        mocked_post.assert_called_once()
        sent_body = json.dumps(mocked_post.call_args.kwargs.get("json", {}), ensure_ascii=False)
        self.assertIn("reference_examples", sent_body)
        self.assertIn("sarcasm", sent_body)
        self.assertIn("policy_inquiry", sent_body)
        self.assertGreaterEqual(res[channel.id]["rag_examples_used"], 3)
        self.assertLessEqual(res[channel.id]["rag_examples_used"], 5)
        self.assertEqual(channel.cdpy_sentiment_label, "negative")
        self.assertEqual(channel.cdpy_sentiment_source, "ai_rag")
        self.assertFalse(channel.cdpy_sentiment_pending)
        self.assertIn("Hybrid RAG", channel.cdpy_ai_conversation_summary)

    def test_03_fallback_rag_handles_negation_policy_and_sarcasm(self):
        """Offline fallback (negation rules + k-NN RAG voting) classifies negation, policy & sarcasm accurately."""
        exemplars = self.env["cdpy.sentiment.exemplar"]._cdpy_get_active_exemplars_payload()

        # 1. Negation ('không tệ chút nào') -> positive, NOT negative
        negation_msg = "Sự kiện tổ chức không tệ chút nào, nhân viên hỗ trợ rất nhiệt tình!"
        self.assertFalse(has_negative_signal(negation_msg))
        res_negation = analyze_sentiment_fallback(
            [{"role": "user", "content": negation_msg}],
            exemplars=exemplars,
        )
        self.assertEqual(res_negation["sentiment_label"], "positive")

        # 2. Neutral policy inquiry ('hỏi chính sách hoàn tiền') -> neutral, NOT negative
        policy_msg = "Cho mình hỏi chính sách hoàn tiền hoặc đổi tên vé nếu hôm đó bận đột xuất?"
        self.assertFalse(has_negative_signal(policy_msg))
        res_policy = analyze_sentiment_fallback(
            [{"role": "user", "content": policy_msg}],
            exemplars=exemplars,
        )
        self.assertEqual(res_policy["sentiment_label"], "neutral")

        # 3. Sarcasm ('chờ 2 tiếng... tuyệt vời thật sự') -> negative, NOT positive
        sarcasm_msg = "Chờ 2 tiếng mới có người trả lời, dịch vụ quá đỉnh, tuyệt vời thật sự!"
        self.assertTrue(has_negative_signal(sarcasm_msg))
        res_sarcasm = analyze_sentiment_fallback(
            [{"role": "user", "content": sarcasm_msg}],
            exemplars=exemplars,
        )
        self.assertEqual(res_sarcasm["sentiment_label"], "negative")

        # 4. Subtle non-keyword dismissal matched via k-NN RAG voting -> negative
        subtle_sarcasm = "Tổ chức kiểu này chắc lần sau em xin kiếu, không dám quay lại nữa."
        res_subtle = analyze_sentiment_fallback(
            [{"role": "user", "content": subtle_sarcasm}],
            exemplars=exemplars,
        )
        self.assertEqual(res_subtle["sentiment_label"], "negative")

    def test_04_cron_processes_pending_visitor_sessions_with_priority_and_syncs_lead(self):
        """Visitor turns queue pending flag; ir.cron prioritizes negative/handed-off sessions and syncs CRM Lead."""
        lead = self.env["crm.lead"].create(
            {
                "name": "[TEST RAG] Lead Cron Sync",
                "email_from": "cron.lead@example.invalid",
                "phone": "+84901222333",
                "type": "lead",
            }
        )
        normal_ch = self._create_channel("[TEST RAG] Normal Pending")
        urgent_ch = self._create_channel("[TEST RAG] Urgent Pending", lead=lead)

        # Simulate visitor turns via _cdpy_record_chat_turn
        normal_guest = normal_ch.with_user(self.public_user).with_context(guest=self.guest)
        urgent_guest = urgent_ch.with_user(self.public_user).with_context(guest=self.guest)

        normal_guest._cdpy_record_chat_turn(
            "Cho mình hỏi sự kiện tổ chức lúc mấy giờ?",
            "Sự kiện bắt đầu lúc 9h sáng.",
            expected_channel_uuid=normal_ch.uuid,
        )
        urgent_guest._cdpy_record_chat_turn(
            "Tổ chức kiểu này quá tệ, lần sau xin kiếu! Mã vé ABC123456, gọi (091) 234 5678.",
            "Xin lỗi quý khách, CSKH sẽ liên hệ ngay.",
            expected_channel_uuid=urgent_ch.uuid,
        )

        self.assertTrue(normal_ch.cdpy_sentiment_pending)
        self.assertTrue(urgent_ch.cdpy_sentiment_pending)
        self.assertEqual(urgent_ch.cdpy_sentiment_label, "negative")
        self.assertEqual(urgent_ch.cdpy_sentiment_source, "fallback_rag")

        # Run cron with limit=1 -> urgent (negative) channel MUST be picked first
        mocked_ai = {
            "sentiment_label": "negative",
            "top_pain_points": ["Khách bất mãn về khâu tổ chức và không muốn quay lại"],
            "repeated_questions": [],
            "recommended_faq_updates": ["CSKH liên hệ xử lý ưu tiên"],
        }
        with mock_gemini(gemini_success(mocked_ai)) as mocked_post:
            cron_res = self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=1)

        mocked_post.assert_called_once()
        self.assertIn(urgent_ch.id, cron_res)
        self.assertNotIn(normal_ch.id, cron_res)
        self.assertFalse(urgent_ch.cdpy_sentiment_pending)
        self.assertEqual(urgent_ch.cdpy_sentiment_source, "ai_rag")
        self.assertTrue(normal_ch.cdpy_sentiment_pending)

        # Lead synced with zero PII (A1 & A3 scrubbed)
        self.assertEqual(lead.cdpy_sentiment_label, "negative")
        self.assertNotIn("ABC123456", lead.cdpy_ai_chat_summary)
        self.assertNotIn("091", lead.cdpy_ai_chat_summary)

    def test_05_cron_retry_cap_and_non_retryable_disabled(self):
        """Transient 429 retries at most 2 times then stops; disabled AI stops immediately without retry."""
        ch = self._create_channel(
            "[TEST RAG] Retry Cap Channel",
            messages=[("user", "Web bị lỗi thanh toán không đặt được vé!")],
        )
        ch.sudo().write({"cdpy_sentiment_pending": True, "cdpy_sentiment_retry_count": 0})

        # Clear any unrelated pending channels in this transaction for isolated counting
        other_pending = self.env["discuss.channel"].sudo().search(
            [("cdpy_sentiment_pending", "=", True), ("id", "!=", ch.id)]
        )
        if other_pending:
            other_pending.write({"cdpy_sentiment_pending": False})

        # Attempt 1 (initial) -> fail -> retry_count=1, still pending
        with mock_gemini(gemini_http_error(429)):
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        self.assertEqual(ch.cdpy_sentiment_retry_count, 1)
        self.assertTrue(ch.cdpy_sentiment_pending)
        self.assertEqual(ch.cdpy_sentiment_source, "fallback_rag")

        # Attempt 2 (retry #1) -> fail -> retry_count=2, still pending
        with mock_gemini(gemini_timeout()):
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        self.assertEqual(ch.cdpy_sentiment_retry_count, 2)
        self.assertTrue(ch.cdpy_sentiment_pending)

        # Attempt 3 (retry #2) -> fail -> retry_count=3 > 2 -> stops retrying (pending=False)
        with mock_gemini(gemini_http_error(429)):
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        self.assertEqual(ch.cdpy_sentiment_retry_count, 3)
        self.assertFalse(ch.cdpy_sentiment_pending)

        # Attempt 4 -> must make ZERO HTTP calls
        with mock_gemini() as post_after_cap:
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        post_after_cap.assert_not_called()

        # Disabled AI -> stops immediately (no retries)
        ch.sudo().write({"cdpy_sentiment_pending": True, "cdpy_sentiment_retry_count": 0})
        with mock_gemini() as post_disabled, patch.dict("os.environ", {"AI_CHATBOT_ENABLED": "false"}):
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        post_disabled.assert_not_called()
        self.assertFalse(ch.cdpy_sentiment_pending)

    def test_06_rating_priority_rule_negative_forced_positive_reviewable_by_rag(self):
        """A3 rule: rating <= 2 always forces negative; rating 5★ still queues AI+RAG to catch hidden sarcasm."""
        ch_pos_sarcastic = self._create_channel(
            "[TEST RAG] 5-star Sarcastic",
            messages=[("user", "Chờ 2 tiếng mới trả lời, quá tuyệt vời luôn!")],
        )
        rating_5 = self.env["rating.rating"].sudo().create(
            {
                "res_model_id": self.env["ir.model"].sudo()._get_id("discuss.channel"),
                "res_id": ch_pos_sarcastic.id,
                "rating": 5.0,
                "consumed": False,
            }
        )
        ch_pos_sarcastic.sudo().rating_apply(rate=5.0, rating=rating_5)
        self.assertTrue(ch_pos_sarcastic.cdpy_sentiment_pending)

        # Clear other pending channels in transaction
        others = self.env["discuss.channel"].sudo().search(
            [("cdpy_sentiment_pending", "=", True), ("id", "!=", ch_pos_sarcastic.id)]
        )
        if others:
            others.write({"cdpy_sentiment_pending": False})

        with mock_gemini(
            gemini_success(
                {
                    "sentiment_label": "negative",
                    "top_pain_points": ["Khách mỉa mai vì chờ 2 tiếng dù bấm nhầm 5 sao"],
                    "repeated_questions": [],
                    "recommended_faq_updates": [],
                }
            )
        ):
            self.env["discuss.channel"].sudo()._cron_cdpy_process_pending_sentiment(limit=10)
        self.assertEqual(ch_pos_sarcastic.cdpy_sentiment_label, "negative")
        self.assertFalse(ch_pos_sarcastic.cdpy_sentiment_pending)

        # Conversely, 1★ rating MUST stay negative even if LLM replies positive
        ch_neg_rated = self._create_channel(
            "[TEST RAG] 1-star Forced Negative",
            messages=[("user", "Cảm ơn bạn")],
        )
        self.env["rating.rating"].sudo().create(
            {
                "res_model_id": self.env["ir.model"].sudo()._get_id("discuss.channel"),
                "res_id": ch_neg_rated.id,
                "rating": 1.0,
                "consumed": True,
            }
        )
        with mock_gemini(
            gemini_success(
                {
                    "sentiment_label": "positive",
                    "top_pain_points": [],
                    "repeated_questions": [],
                    "recommended_faq_updates": [],
                }
            )
        ):
            ch_neg_rated.with_user(self.sales_user).action_cdpy_analyze_sentiment()
        self.assertEqual(ch_neg_rated.cdpy_sentiment_label, "negative")

    def test_07_exemplar_rbac_sales_read_manager_crud_block_public_portal(self):
        """RBAC on cdpy.sentiment.exemplar: Sales read-only, Manager CRUD, Public/Portal blocked."""
        Exemplar = self.env["cdpy.sentiment.exemplar"]

        # Sales user can read, cannot create/write/unlink
        rows = Exemplar.with_user(self.sales_user).search([], limit=3)
        self.assertTrue(rows)
        with self.assertRaises(AccessError):
            Exemplar.with_user(self.sales_user).create(
                {
                    "name": "Unauthorized Create",
                    "sample_text": "Test",
                    "sentiment_label": "neutral",
                    "category": "general",
                    "rationale": "Test",
                }
            )
        with self.assertRaises(AccessError):
            rows[0].with_user(self.sales_user).write({"name": "Tampered"})
        with self.assertRaises(AccessError):
            rows[0].with_user(self.sales_user).unlink()

        # Sales Manager has full CRUD
        created = Exemplar.with_user(self.sales_manager).create(
            {
                "name": "Manager Custom Exemplar",
                "sample_text": "Mẫu tùy chỉnh của quản lý bán hàng",
                "sentiment_label": "neutral",
                "category": "general",
                "rationale": "Kiểm thử quyền CRUD Sales Manager",
            }
        )
        created.with_user(self.sales_manager).write({"is_anchor": True})
        self.assertTrue(created.is_anchor)
        created.with_user(self.sales_manager).unlink()
        self.assertFalse(created.exists())

        # Public and Portal users blocked completely
        with self.assertRaises(AccessError):
            Exemplar.with_user(self.public_user).search([])
        with self.assertRaises(AccessError):
            Exemplar.with_user(self.portal_user).search([])
