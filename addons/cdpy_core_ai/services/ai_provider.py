"""Gemini transport: one call, bounded caller wait, no ORM in worker threads."""
import json
from queue import Empty, Queue
from threading import BoundedSemaphore, Thread
from time import monotonic

import requests

_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
_SLOTS = BoundedSemaphore(20)
_MAX_RESPONSE_BYTES = 256 * 1024


class ProviderError(Exception):
    pass


def _read_response(key, model, body, deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise ProviderError("TIMEOUT")
    try:
        with requests.post(
            f"{_BASE_URL}{model}:generateContent",
            headers={"x-goog-api-key": key},
            json=body, timeout=(min(10, remaining), remaining),
            allow_redirects=False, stream=True,
        ) as response:
            code = response.status_code
            if code != 200:
                raise ProviderError({
                    400: "BAD_REQUEST", 401: "AUTH_ERROR", 403: "AUTH_ERROR",
                    429: "QUOTA_EXCEEDED",
                }.get(code, "UPSTREAM_ERROR"))
            data = bytearray()
            for chunk in response.iter_content(chunk_size=4096):
                if monotonic() >= deadline:
                    raise ProviderError("TIMEOUT")
                data.extend(chunk)
                if len(data) > _MAX_RESPONSE_BYTES:
                    raise ProviderError("INVALID_SCHEMA")
            return json.loads(data)
    except requests.Timeout:
        raise ProviderError("TIMEOUT") from None
    except requests.RequestException:
        suffix = "TIMEOUT" if monotonic() >= deadline else "UPSTREAM_ERROR"
        raise ProviderError(suffix) from None
    except (UnicodeError, ValueError, RecursionError):
        raise ProviderError("INVALID_SCHEMA") from None


def generate_content(key, model, body, deadline):
    # requests' read timeout bounds socket inactivity, not end-to-end elapsed time.
    # No shared Odoo environment crosses threads. Stalled sockets keep their slot
    # until released; there is deliberately no unbounded queue or retry.
    if not _SLOTS.acquire(blocking=False):
        raise ProviderError("BUSY")
    results = Queue(maxsize=1)

    def run():
        try:
            results.put((_read_response(key, model, body, deadline), None))
        except ProviderError as exc:
            results.put((None, str(exc)))
        except Exception:
            results.put((None, "UPSTREAM_ERROR"))
        finally:
            _SLOTS.release()

    try:
        Thread(target=run, daemon=True, name="cdpy-gemini").start()
    except RuntimeError:
        _SLOTS.release()
        raise ProviderError("BUSY") from None
    try:
        result, code = results.get(timeout=max(0, deadline - monotonic()))
    except Empty:
        raise ProviderError("TIMEOUT") from None
    if monotonic() >= deadline:
        raise ProviderError("TIMEOUT")
    if code:
        raise ProviderError(code)
    return result
