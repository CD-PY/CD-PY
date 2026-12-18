# CD-PY Core AI (ODOO-28)

## Calling the service

Call `AIClient(self.env).generate_structured(payload, session_key=channel_identifier)`
on the Odoo server. See `docs/architecture/ai-schema-contract.md` for the
request fields and the five named output schemas. Use a random correlation ID
and a stable, server-resolved session ID for public Live Chat. Never accept the
caller scope, session key, prompt instruction, or ORM context from the client.
Internal callers can omit the session key and get a per-user quota.

The return envelope includes `status`, `structured_data`, `error_code`,
`fallback_required`, `safe_fallback_message`, `audit_logged`, `latency_ms`
and optional token counts. Local quota exhaustion is `CDPY_AI_RATE_LIMITED`;
Gemini HTTP 429 is `CDPY_AI_QUOTA_EXCEEDED`. Both require fallback. Core does
not perform the handover or authorize actions from the model output. UUID-like
correlation IDs are searchable in the audit log; other IDs are hashed there.

## Setup and limits

- Use the included Dockerfile to build a test image:
  `docker build -t cdpy-odoo19-core-ai -f addons/cdpy_core_ai/Dockerfile .`.
  Set this image for the `odoo` service using a local Compose override. The
  plain upstream image does not declare the Python `jsonschema` dependency.
  For a non-Docker setup, install `jsonschema` in the Odoo Python runtime.
- Pass `AI_API_KEY` into the **Odoo process environment** or set the restricted
  `cdpy_core_ai.ai_api_key` System Parameter. Compose's implicit `.env` is
  not automatically passed into the container; explicitly inject only the
  AI settings you need. Never paste the key into chat or source control.
- Supported settings use environment first, then `cdpy_core_ai.<lowercase name>`:
  `AI_MODEL` (default `gemini-3.5-flash-lite`), `AI_TIMEOUT_SECONDS` (max 15),
  `AI_MAX_TOKENS` (default 1024), and `AI_CHATBOT_ENABLED`.
- `cdpy_core_ai.session_requests_per_minute` defaults to 6, clamped to
  1–10 attempts in a rolling 60-second window. Crossing a wall-clock minute does
  not reset the allowance. This is separate from Google's quota.
  Reservations are atomic across workers; a provider failure does not refund them.
- The caller deadline bounds waiting for Gemini, including HTTP body read.
  Timed-out network workers may finish later; responses are discarded and no
  more than 20 transport workers per process are active. No automatic retries.
  The audit log records fallback eligibility, not that CSKH has accepted the chat.
- `action_test_ai_connection()` is an admin-only server action using synthetic
  data. The PR is not a chatbot or a new public endpoint.

## Admin UI

- **Settings → CD-PY AI** (system administrators): shows a read-only key
  presence flag, not the key. The connection-test button sends a fixed
  synthetic message only; do not click it in CI or when using a dummy key.
- **CD-PY AI → AI Audit Log** (AI administrators and system administrators):
  read-only list, form and search. No prompt, reply, API key or actor name
  is displayed. Creation, edits, deletion and spreadsheet export are disabled
  in the UI; the existing ORM access checks and unlink guard still apply.

## Check on an isolated Odoo 19 test database

```sh
odoo -d cdpy_odoo28_test -i cdpy_core_ai \
  --test-enable --test-tags /cdpy_core_ai --stop-after-init
```

No Gemini key is required for the mocked tests. A real smoke request is separate,
with a developer key and synthetic data only. Rerun with `-u cdpy_core_ai` to
verify upgrade. Do not target an existing shared development or production DB.

For the mocked parallel check, run after installation with the same Odoo
configuration and a **disposable** database whose name starts with
`cdpy_odoo28_test`:

```sh
odoo shell -d cdpy_odoo28_test --no-http < addons/cdpy_core_ai/tests/parallel_sessions.py
```

The check sends 20 independent requests through the shared client using a
mock Gemini transport and real database connections. It also verifies that
one session admits exactly 10 of 23 simultaneous attempts at the maximum
setting. It does not exercise a Live Chat HTTP route.
