"""ODOO-32: offline HTTP fixture for all CD-PY consumers (test-only).

Patch at requests.post, the actual Gemini transport boundary. Do not use
this helper in production code. No real key, socket or provider quota.
"""
import json
from collections import deque
from contextlib import contextmanager
from threading import Lock
from unittest.mock import MagicMock, patch

import requests


def gemini_success(structured_data):
    return (200, json.dumps({
        "candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [{"text": json.dumps(structured_data)}]},
        }],
        "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1},
    }).encode("utf-8"))


def gemini_http_error(status):
    if status < 400:
        raise ValueError("Expected an HTTP error status")
    return (status, b'{"error":{"message":"synthetic failure"}}')


def gemini_invalid_json():
    return (200, b'not json')


def gemini_timeout():
    return requests.Timeout("synthetic timeout")


@contextmanager
def mock_gemini(*responses):
    """Yield the patched post; consume exactly one scripted response per call.

    Unexpected calls (including wrong URL/key) are blocked and fail the
    surrounding test even if the worker converts AssertionError to fallback.
    Supply zero responses to assert disabled/local rate limit never calls HTTP.
    """
    pending = deque(responses)
    unexpected = []
    lock = Lock()

    def post(url, **kwargs):
        with lock:
            if (
                not url.startswith("https://generativelanguage.googleapis.com/v1beta/models/")
                or not url.endswith(":generateContent")
                or kwargs.get("headers", {}).get("x-goog-api-key") != "cdpy-offline-test-key"
                or not pending
            ):
                unexpected.append("Unexpected Gemini HTTP call")
                raise AssertionError(unexpected[-1])
            response = pending.popleft()
        if isinstance(response, Exception):
            raise response
        status, body = response
        reply = MagicMock(status_code=status)
        reply.__enter__.return_value = reply
        reply.iter_content.return_value = [body]
        return reply

    with patch.dict("os.environ", {
        "AI_API_KEY": "cdpy-offline-test-key",
        "AI_CHATBOT_ENABLED": "true",
        "AI_MODEL": "gemini-test",
        "AI_TIMEOUT_SECONDS": "15",
    }), patch.object(requests, "post", side_effect=post) as patched:
        yield patched
        if unexpected or pending:
            raise AssertionError(
                f"Mock Gemini: {len(unexpected)} unexpected call(s), "
                f"{len(pending)} unused response(s)"
            )
