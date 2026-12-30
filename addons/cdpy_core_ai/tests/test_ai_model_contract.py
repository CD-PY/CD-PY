from copy import deepcopy
from unittest.mock import patch
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import TransactionCase

from ..services.ai_client import _SCHEMAS


class TestAIModelContract(TransactionCase):
    def setUp(self):
        super().setUp()
        self.client = self.env["cdpy.ai.client"]
        self.request = {
            "trace_id": str(uuid4()),
            "task_type": "organizer_chatter_qa",
            "system_instruction": "Answer from authorized facts only.",
            "trusted_context": {"event_id": 12, "seats_available": 8},
            "untrusted_user_input": "How many seats are left?",
            "history_window": [],
            # Mirrors the actual ODOO-30 caller's shape in PR #19.
            "output_schema": {
                "type": "object",
                "required": ["summary", "suggested_actions"],
                "properties": {
                    "summary": {"type": "string"},
                    "suggested_actions": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
        self.config = patch.dict("os.environ", {
            "AI_API_KEY": "mock-contract-test-key", "AI_CHATBOT_ENABLED": "true",
            "AI_MODEL": "gemini-test",
        })
        self.config.start()
        self.addCleanup(self.config.stop)

    @staticmethod
    def result(data):
        import json
        return {"candidates": [{"finishReason": "STOP", "content": {
            "parts": [{"text": json.dumps(data)}],
        }}]}

    @patch("odoo.addons.cdpy_core_ai.services.ai_client.generate_content")
    def test_btc_pr_19_exact_contract(self, transport):
        expected = {"summary": "8 seats left.", "suggested_actions": ["Verify before publishing."]}
        transport.return_value = self.result(expected)
        result = self.client.generate_structured(self.request)
        self.assertEqual(result["status"], "success")
        self.assertFalse(result["fallback_required"])
        self.assertEqual(result["structured_data"], expected)
        self.assertEqual(result["trace_id"], self.request["trace_id"])
        body = transport.call_args.args[2]
        self.assertEqual(body["generationConfig"]["responseJsonSchema"]["required"],
                         ["summary", "suggested_actions"])
        self.assertNotIn(self.request["untrusted_user_input"],
                         body["systemInstruction"]["parts"][0]["text"])

    @patch("odoo.addons.cdpy_core_ai.services.ai_client.generate_content")
    def test_invalid_request_does_not_call_provider(self, transport):
        for changes in ({"task_type": "arbitrary"}, {"trace_id": "invalid"},
                        {"output_schema": {"type": "object"}}, {"history_window": [{}] * 7}):
            res = self.client.generate_structured({**self.request, **changes})
            self.assertTrue(res["fallback_required"])
            self.assertEqual(res["error_code"], "CDPY_AI_INVALID_REQUEST")
        transport.assert_not_called()

    @patch("odoo.addons.cdpy_core_ai.services.ai_client.generate_content")
    def test_public_session_is_required_and_cannot_call_btc(self, transport):
        client = self.client.with_user(self.env.ref("base.public_user"))
        outgoing = {**self.request, "task_type": "public_event_qa",
                    "output_schema": _SCHEMAS["LiveChatAIOutput"]}
        self.assertTrue(client.generate_structured(outgoing)["fallback_required"])
        self.assertTrue(client.generate_structured(self.request)["fallback_required"])
        transport.assert_not_called()
        transport.return_value = self.result({
            "reply_text": "8 seats", "detected_intent": "event_qa",
            "needs_handover": False, "cited_event_ids": [12],
        })
        self.assertEqual(client.generate_structured(outgoing, session_key=uuid4().hex)["status"], "success")
        transport.assert_called_once()

    @patch("odoo.addons.cdpy_core_ai.services.ai_client.generate_content")
    def test_bad_btc_output_and_policy_constants_fail_closed(self, transport):
        transport.return_value = self.result({"summary": "Bad", "suggested_actions": [3]})
        self.assertEqual(self.client.generate_structured(self.request)["status"], "invalid_output")
        outgoing = {**self.request, "task_type": "promo_draft",
                    "output_schema": deepcopy(_SCHEMAS["PromoDraftOutput"])}
        transport.return_value = self.result({
            "subject": "Hello team", "body_text": "This is a synthetic promotion draft.",
            "auto_send_allowed": 0,
        })
        self.assertEqual(self.client.generate_structured(outgoing)["status"], "invalid_output")

    def test_log_display_name_uses_correlation_id(self):
        logs = self.env["cdpy.ai.log"].sudo().create([
            {"correlation_id": str(uuid4()), "feature_module": "core", "status": status}
            for status in ("success", "api_error")
        ])
        self.assertEqual(logs.mapped("display_name"), logs.mapped("correlation_id"))

    def test_method_cannot_be_called_over_odoo_rpc(self):
        with self.assertRaises(AccessError):
            get_public_method(self.client, "generate_structured")
