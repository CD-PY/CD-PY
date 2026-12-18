import json
from threading import Event
from time import monotonic
from unittest.mock import MagicMock, patch

from odoo.tests import TransactionCase

from ..services import ai_provider
from ..services.ai_client import _parse_result, _request_body


class TestGeminiTransport(TransactionCase):
    def test_http_shape_and_body(self):
        reply = MagicMock(status_code=200)
        reply.__enter__.return_value = reply
        reply.iter_content.return_value = [b'{"candidates":[]}']
        with patch.object(ai_provider.requests, "post", return_value=reply) as post:
            result = ai_provider.generate_content("test-key", "gemini-test", {}, monotonic() + 2)
        self.assertEqual(result, {"candidates": []})
        args, kwargs = post.call_args
        self.assertTrue(args[0].endswith("/gemini-test:generateContent"))
        self.assertNotIn("test-key", args[0])
        self.assertEqual(kwargs["headers"], {"x-goog-api-key": "test-key"})
        self.assertFalse(kwargs["allow_redirects"])
        post.assert_called_once()
        reply.__exit__.assert_called_once()

    def test_no_redirect_and_no_error_body(self):
        for status, code in ((302, "UPSTREAM_ERROR"), (400, "BAD_REQUEST"),
                             (401, "AUTH_ERROR"), (403, "AUTH_ERROR"),
                             (429, "QUOTA_EXCEEDED"), (503, "UPSTREAM_ERROR")):
            with self.subTest(status=status):
                reply = MagicMock(status_code=status)
                reply.__enter__.return_value = reply
                with patch.object(ai_provider.requests, "post", return_value=reply) as post:
                    with self.assertRaisesRegex(ai_provider.ProviderError, f"^{code}$"):
                        ai_provider.generate_content("test-key", "gemini-test", {}, monotonic() + 2)
                post.assert_called_once()
                reply.iter_content.assert_not_called()

    def test_deadline_bounds_caller_when_transport_stalls(self):
        release = Event()
        entered = Event()

        def stall(*args, **kwargs):
            entered.set()
            release.wait(2)

        with patch.object(ai_provider, "_read_response", side_effect=stall):
            start = monotonic()
            try:
                with self.assertRaisesRegex(ai_provider.ProviderError, "^TIMEOUT$"):
                    ai_provider.generate_content("test-key", "gemini-test", {}, start + 0.1)
                self.assertTrue(entered.is_set())
                self.assertLess(monotonic() - start, 0.7)
            finally:
                release.set()

    def test_response_schema_checked_locally(self):
        good = dict(reply_text="Workshop begins at eight.", detected_intent="event_qa",
                    needs_handover=False, cited_event_ids=[1])

        def reply(text, finish="STOP"):
            return {"candidates": [{"content": {"parts": [
                {"text": "internal", "thought": True}, {"text": text},
            ]}, "finishReason": finish}]}

        self.assertEqual(_parse_result(reply(json.dumps(good)), "LiveChatAIOutput")[0], good)
        bad = (
            reply(json.dumps(dict(good, needs_handover="false"))),
            reply(json.dumps(dict(good, cited_event_ids=[0]))),
            reply(json.dumps(dict(good, execute_model="unexpected"))),
            reply(json.dumps(good), "MAX_TOKENS"),
            reply('{"reply_text":"one","reply_text":"two"}'),
        )
        for raw in bad:
            with self.assertRaisesRegex(ai_provider.ProviderError, "INVALID_SCHEMA"):
                _parse_result(raw, "LiveChatAIOutput")

    def test_request_data_and_system_instruction_are_separate(self):
        payload = dict(orm_context={"event": "Synthetic Workshop"},
                       user_message="When does it start?",
                       system_instruction="Use supplied facts.",
                       response_schema_name="LiveChatAIOutput")
        body = _request_body(payload, 1024)
        self.assertNotIn(payload["user_message"], body["systemInstruction"]["parts"][0]["text"])
        self.assertEqual(json.loads(body["contents"][0]["parts"][0]["text"])["orm_context"],
                         payload["orm_context"])
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertNotIn("tools", body)
