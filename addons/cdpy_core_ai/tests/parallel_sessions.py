"""Opt-in Odoo shell smoke check; run only against a disposable test database."""
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier, Lock
from unittest.mock import patch
from uuid import uuid4

from odoo import api
from odoo.addons.cdpy_core_ai.services import ai_provider
from odoo.addons.cdpy_core_ai.services.ai_client import AIClient


def verify_parallel_sessions(shell_env):
    if not shell_env.cr.dbname.startswith("cdpy_odoo28_test"):
        raise RuntimeError("Use a disposable database prefixed cdpy_odoo28_test.")
    registry = shell_env.registry
    public_uid = shell_env.ref("base.public_user").id
    request_start = Barrier(20, timeout=10)
    simultaneous_http = Barrier(20, timeout=10)
    lock = Lock()
    http_count = 0
    reply = {
        "reply_text": "Có workshop.",
        "detected_intent": "event_qa",
        "needs_handover": False,
        "cited_event_ids": [],
    }

    @contextmanager
    def mock_post(*args, **kwargs):
        nonlocal http_count
        with lock:
            http_count += 1
        simultaneous_http.wait()
        yield MockReply()

    class MockReply:
        status_code = 200

        def iter_content(self, chunk_size):
            yield json.dumps({"candidates": [{"finishReason": "STOP",
                "content": {"parts": [{"text": json.dumps(reply)}]},
            }]}).encode()

    def request(_index):
        with registry.cursor() as cr:
            request_start.wait()
            caller = api.Environment(cr, public_uid, {})
            payload = {
                "correlation_id": uuid4().hex,
                "feature_module": "ai_livechat",
                "actor_scope": "public_visitor",
                "system_instruction": "Answer from synthetic facts.",
                "orm_context": {"name": "Synthetic workshop"},
                "user_message": "Mai có lớp nào?",
                "response_schema_name": "LiveChatAIOutput",
            }
            response = AIClient(caller).generate_structured(payload, session_key=uuid4().hex)
            return response["status"], response["error_code"], response["audit_logged"]

    with patch.dict("os.environ", {
        "AI_API_KEY": "synthetic-test-key",
        "AI_CHATBOT_ENABLED": "true",
        "AI_MODEL": "gemini-test",
        "AI_TIMEOUT_SECONDS": "15",
    }), patch.object(ai_provider.requests, "post", side_effect=mock_post):
        with ThreadPoolExecutor(max_workers=20) as pool:
            responses = list(pool.map(request, range(20)))

    assert responses == [("success", None, True)] * 20, responses
    assert http_count == 20, http_count
    print("PASS: 20/20 independent, simultaneous mocked requests; 20 audit entries.")

    bucket = uuid4().hex
    same_session_start = Barrier(23, timeout=10)

    def reserve(_index):
        with registry.cursor() as cr:
            same_session_start.wait()
            caller = api.Environment(cr, public_uid, {})
            return caller["cdpy.ai.rate.limit"]._reserve(bucket, 120)

    with ThreadPoolExecutor(max_workers=23) as pool:
        admissions = list(pool.map(reserve, range(23)))
    assert sum(admissions) == 10, admissions
    print("PASS: 10/23 simultaneous reservations admitted for one session; hard cap 10.")


if "env" in globals():
    verify_parallel_sessions(env)  # Odoo shell supplies env.
