import json
from unittest.mock import patch
from uuid import uuid4

import requests

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..services import ai_provider
from ..services.ai_client import AIClient, DEFAULT_MODEL


# Create test users only after optional addons have extended the registry.
@tagged("post_install", "-at_install")
class TestAIClient(TransactionCase):
    def setUp(self):
        super().setUp()
        self.config = patch.dict("os.environ", {
            "AI_API_KEY": "synthetic-test-key", "AI_CHATBOT_ENABLED": "true",
            "AI_MODEL": "gemini-test", "AI_TIMEOUT_SECONDS": "15",
        })
        self.config.start()
        self.addCleanup(self.config.stop)
        self.session = uuid4().hex
        self.payload = {
            "correlation_id": uuid4().hex, "feature_module": "ai_livechat",
            "actor_scope": "public_visitor", "system_instruction": "Answer from facts.",
            "orm_context": {"name": "Synthetic workshop"}, "user_message": "Mai có lớp nào?",
            "response_schema_name": "LiveChatAIOutput",
        }
        self.valid = {"reply_text": "Có workshop.", "detected_intent": "event_qa",
                      "needs_handover": False, "cited_event_ids": []}
        self.user = self.env.ref("base.public_user")

    def call(self, session_key=None):
        return AIClient(self.env(user=self.user)).generate_structured(
            self.payload, session_key=session_key or self.session,
        )

    def response(self, post, value=None, status=200):
        mock = post.return_value.__enter__.return_value
        mock.status_code = status
        mock.iter_content.return_value = [json.dumps({
            "candidates": [{"finishReason": "STOP",
                            "content": {"parts": [{"text": json.dumps(value)}]}}],
        }).encode()]

    def logs(self):
        return self.env["cdpy.ai.log"].sudo().search([
            ("correlation_id", "=", self.payload["correlation_id"]),
        ])

    def test_core_01_success_and_audit(self):
        with patch.object(ai_provider.requests, "post") as post:
            self.response(post, self.valid)
            result = self.call()
        self.assertEqual(result["structured_data"], self.valid)
        self.assertEqual(result["status"], "success")
        self.assertFalse(result["fallback_required"])
        self.assertTrue(result["audit_logged"])
        self.assertEqual(self.logs().status, "success")
        post.assert_called_once()

    def test_default_and_explicit_versioned_models_reach_gemini(self):
        self.env["ir.config_parameter"].set_param("cdpy_core_ai.ai_model", False)
        for model in ("", "gemini-2.5-flash", "gemini-3-flash-preview"):
            with self.subTest(model=model), patch.dict("os.environ", {"AI_MODEL": model}), \
                    patch.object(ai_provider.requests, "post") as post:
                self.payload["correlation_id"] = uuid4().hex
                self.response(post, self.valid)
                result = self.call()
                self.assertEqual(result["status"], "success", result["error_code"])
                post.assert_called_once()
                self.assertEqual(post.call_args.args[0],
                                 f"{ai_provider._BASE_URL}{model or DEFAULT_MODEL}:generateContent")

    def test_invalid_model_stops_before_transport(self):
        for model in ("gemini-.5", "gemini-3.", "gemini-3..5", "gemini-3/5",
                      "gemini-flash.5", "gemini-3.flash",
                      "gemini-3?x", "gemini-3.5#x", "gemini-" + "a" * 58):
            with self.subTest(model=model), patch.dict("os.environ", {"AI_MODEL": model}), \
                    patch.object(ai_provider.requests, "post") as post:
                self.payload["correlation_id"] = uuid4().hex
                result = self.call()
                self.assertEqual(result["error_code"], "CDPY_AI_BAD_REQUEST")
                self.assertTrue(result["fallback_required"])
                post.assert_not_called()

    def test_core_02_invalid_output(self):
        with patch.object(ai_provider.requests, "post") as post:
            self.response(post, {"reply_text": "insufficient"})
            result = self.call()
        self.assertEqual(result["status"], "invalid_output")
        self.assertEqual(result["error_code"], "CDPY_AI_INVALID_SCHEMA")
        self.assertTrue(result["fallback_required"])
        self.assertIsNone(result["structured_data"])

    def test_core_03_http_errors_and_no_secret_in_audit(self):
        for status, error in ((429, "QUOTA_EXCEEDED"), (401, "AUTH_ERROR"),
                              (403, "AUTH_ERROR"), (503, "UPSTREAM_ERROR")):
            self.payload["correlation_id"] = uuid4().hex
            with patch.object(ai_provider.requests, "post") as post:
                self.response(post, {"private": "synthetic-test-key"}, status)
                result = self.call()
                post.assert_called_once()
            self.assertTrue(result["fallback_required"])
            self.assertEqual(self.logs().error_summary, "CDPY_AI_" + error)

    def test_core_04_timeout(self):
        with patch.object(ai_provider.requests, "post", side_effect=requests.Timeout("secret")) as post:
            result = self.call()
        post.assert_called_once()
        self.assertEqual(result["status"], "timeout")
        self.assertTrue(result["fallback_required"])
        self.assertEqual(self.logs().error_summary, "CDPY_AI_TIMEOUT")

    def test_core_05_disabled(self):
        with patch.dict("os.environ", {"AI_CHATBOT_ENABLED": "False"}), \
             patch.object(ai_provider.requests, "post") as post:
            result = self.call()
        self.assertEqual(result["status"], "disabled")
        self.assertTrue(result["fallback_required"])
        post.assert_not_called()

    def test_core_06_non_admin_denied(self):
        event_group = (self.env.ref("event.group_event_user", raise_if_not_found=False)
                       or self.env.ref("base.group_user"))
        event_user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Synthetic Event User", "login": uuid4().hex,
            "group_ids": [(6, 0, [event_group.id])],
        })
        with patch.object(ai_provider.requests, "post") as post:
            self.response(post, self.valid)
            self.call()
            log = self.logs()
            post.reset_mock()
            # When Event is installed, exercise its real user group as well.
            for user in (self.user, event_user):
                with self.subTest(user=user.login):
                    with self.assertRaises(AccessError):
                        log.with_user(user).read(["status"])
                    with self.assertRaises(AccessError):
                        self.env["res.config.settings"].with_user(user).action_test_ai_connection()
                    with self.assertRaises(AccessError):
                        self.env["ir.config_parameter"].with_user(user).get_param(
                            "cdpy_core_ai.ai_api_key",
                        )
            post.assert_not_called()

    def test_core_07_admin_cannot_unlink(self):
        with patch.dict("os.environ", {"AI_CHATBOT_ENABLED": "False"}):
            self.call()
        admin = self.env.ref("base.user_admin")
        with self.assertRaises(UserError):
            self.logs().with_user(admin).unlink()
        self.assertTrue(self.logs())

    def test_quota_shared_by_session_and_isolated_between_sessions(self):
        self.env["ir.config_parameter"].sudo().set_param(
            "cdpy_core_ai.session_requests_per_minute", "2",
        )
        with patch.object(ai_provider.requests, "post") as post:
            self.response(post, self.valid)
            self.assertEqual(self.call()["status"], "success")
            self.assertEqual(self.call()["status"], "success")
            self.assertEqual(self.call()["error_code"], "CDPY_AI_RATE_LIMITED")
            self.assertEqual(self.call(uuid4().hex)["status"], "success")
            self.assertEqual(post.call_count, 3)

    def test_oversized_quota_clamps_12_requests_to_10(self):
        self.env["ir.config_parameter"].sudo().set_param(
            "cdpy_core_ai.session_requests_per_minute", "120",
        )
        with patch.object(ai_provider.requests, "post") as post:
            self.response(post, self.valid)
            results = [self.call() for _ in range(12)]
        self.assertEqual([item["status"] for item in results[:10]], ["success"] * 10)
        for item in results[10:]:
            self.assertEqual(item["error_code"], "CDPY_AI_RATE_LIMITED")
            self.assertTrue(item["fallback_required"])
            self.assertTrue(item["safe_fallback_message"])
        self.assertEqual(post.call_count, 10)

    def test_rolling_window_discards_only_expired_reservations(self):
        digest = uuid4().hex
        with self.env.registry.cursor() as cr:
            cr.execute("""
                INSERT INTO cdpy_ai_rate_limit (session_hash, recent_hits, last_hit)
                SELECT %s, jsonb_build_array(ts - 61, ts - 40), ts - 40
                FROM (SELECT extract(epoch FROM clock_timestamp())::double precision AS ts) AS t
            """, (digest,))
        try:
            limiter = self.env["cdpy.ai.rate.limit"]
            self.assertTrue(limiter._reserve(digest, 2))
            self.assertFalse(limiter._reserve(digest, 2))
        finally:
            with self.env.registry.cursor() as cr:
                cr.execute("DELETE FROM cdpy_ai_rate_limit WHERE session_hash = %s", (digest,))

    def test_missing_session_and_wrong_scope_stop_before_transport(self):
        with patch.object(ai_provider.requests, "post") as post:
            ai = AIClient(self.env(user=self.user))
            self.assertEqual(ai.generate_structured(self.payload)["error_code"], "CDPY_AI_INVALID_REQUEST")
            payload = dict(self.payload, response_schema_name="PromoDraftOutput")
            self.assertEqual(ai.generate_structured(payload, session_key=self.session)["error_code"],
                             "CDPY_AI_INVALID_REQUEST")
            post.assert_not_called()
