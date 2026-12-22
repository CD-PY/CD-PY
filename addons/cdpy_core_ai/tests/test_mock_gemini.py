"""Regression tests for the shared ODOO-32 HTTP fixture and real AI client."""
from unittest.mock import patch
from uuid import uuid4

from odoo.tests import TransactionCase, tagged

from ..services.ai_client import AIClient
from .mock_gemini import (
    gemini_http_error, gemini_invalid_json, gemini_success, gemini_timeout,
    mock_gemini,
)


@tagged("post_install", "-at_install")
class TestSharedGeminiMock(TransactionCase):
    def call(self, session=None):
        payload = {
            "correlation_id": uuid4().hex,
            "feature_module": "ai_livechat",
            "actor_scope": "public_visitor",
            "system_instruction": "Answer with the supplied facts.",
            "orm_context": {},
            "user_message": "Synthetic query",
            "response_schema_name": "LiveChatAIOutput",
        }
        env = self.env(user=self.env.ref("base.public_user"))
        return AIClient(env).generate_structured(payload, session_key=session or uuid4().hex)

    def test_offline_success_errors_and_schema(self):
        valid = {
            "reply_text": "Synthetic answer",
            "detected_intent": "event_qa",
            "needs_handover": False,
            "cited_event_ids": [],
        }
        cases = [
            (gemini_success(valid), "success", None),
            (gemini_timeout(), "timeout", "CDPY_AI_TIMEOUT"),
            (gemini_http_error(429), "api_error", "CDPY_AI_QUOTA_EXCEEDED"),
            (gemini_http_error(503), "api_error", "CDPY_AI_UPSTREAM_ERROR"),
            (gemini_invalid_json(), "invalid_output", "CDPY_AI_INVALID_SCHEMA"),
            (gemini_success({"reply_text": "missing fields"}), "invalid_output", "CDPY_AI_INVALID_SCHEMA"),
        ]
        for response, status, error in cases:
            with self.subTest(status=status, error=error):
                with mock_gemini(response) as post:
                    result = self.call()
                post.assert_called_once()
                self.assertEqual(result["status"], status)
                self.assertEqual(result["error_code"], error)
                self.assertEqual(result["fallback_required"], error is not None)
                self.assertTrue(result["audit_logged"])
                self.assertEqual(result["structured_data"], valid if error is None else None)

    def test_disabled_does_not_call_provider(self):
        with mock_gemini() as post, patch.dict("os.environ", {"AI_CHATBOT_ENABLED": "false"}):
            result = self.call()
        post.assert_not_called()
        self.assertEqual(result["status"], "disabled")
        self.assertTrue(result["fallback_required"])

    def test_mock_rejects_unplanned_call(self):
        with self.assertRaisesRegex(AssertionError, "unexpected call"):
            with mock_gemini():
                # Client safely converts the worker exception; helper still fails the test.
                self.assertTrue(self.call()["fallback_required"])
