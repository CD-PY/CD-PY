"""Odoo entry point for the AIRequest and AIResult contract (ODOO-14/28)."""
from math import isfinite
from uuid import UUID

from odoo import api, models

from ..services.ai_client import AIClient, _SCHEMAS

_TASKS = {
    "public_event_qa": ("ai_livechat", "public_visitor", ("LiveChatAIOutput",)),
    "organizer_chatter_qa": ("event_workflow", "internal_btc", ("BTCAssistantOutput", "BTCChatterOutput")),
    "lead_extraction": ("crm_automation", "internal_crm", ("LeadQualificationOutput",)),
    "sentiment_analysis": ("crm_automation", "internal_crm", ("ChatSentimentOutput",)),
    "promo_draft": ("crm_automation", "internal_crm", ("PromoDraftOutput",)),
}
# PR #19's calling schema is deliberately less restrictive than our validators.
_BTC_CALLER_SCHEMA = {
    "type": "object",
    "required": ["summary", "suggested_actions"],
    "properties": {
        "summary": {"type": "string"},
        "suggested_actions": {"type": "array", "items": {"type": "string"}},
    },
}
_REQUIRED = {"trace_id", "task_type", "system_instruction", "trusted_context",
             "untrusted_user_input", "output_schema"}
_OPTIONAL = {"history_window", "untrusted_context", "timeout_sec", "max_tokens"}


def _adapt(request):
    if type(request) is not dict or not _REQUIRED <= request.keys() or request.keys() - (_REQUIRED | _OPTIONAL):
        return {}
    task = request["task_type"]
    if not isinstance(task, str) or task not in _TASKS:
        return {}
    feature, scope, names = _TASKS[task]
    try:
        trace_id = str(UUID(request["trace_id"]))
    except (ValueError, TypeError, AttributeError):
        return {}
    context = request["trusted_context"]
    untrusted = request.get("untrusted_context", {})
    history = request.get("history_window", [])
    instruction = request["system_instruction"]
    if (type(context) is not dict or type(untrusted) is not dict or type(history) is not list
            or len(history) > 6 or not isinstance(instruction, str) or not instruction.strip()):
        return {}
    schema = request["output_schema"]
    if type(schema) is not dict:
        return {}
    # Never execute client-selected JSON Schema (e.g. references or custom logic).
    # The bundled policy schema is always used, even when the caller asks for
    # the more permissive but compatible BTC schema.
    try:
        name = next((item for item in names if schema == _SCHEMAS[item]), None)
        if not name and task == "organizer_chatter_qa" and schema == _BTC_CALLER_SCHEMA:
            name = "BTCChatterOutput"
    except RecursionError:
        return {}
    if not name:
        return {}
    event_id = context.get("event_id")
    if event_id is not None and (type(event_id) is not int or not 1 <= event_id <= 2_147_483_647):
        return {}
    payload = dict(correlation_id=trace_id, feature_module=feature, actor_scope=scope,
                   system_instruction=instruction, event_id=event_id, orm_context=context,
                   conversation_history=history, user_message=request["untrusted_user_input"],
                   response_schema_name=name)
    if untrusted:
        payload["untrusted_context"] = untrusted
    return payload


class CdpyAiClient(models.AbstractModel):
    _name = "cdpy.ai.client"
    _description = "CD-PY shared AI client"

    @api.model
    @api.private
    def generate_structured(self, request_payload, *, session_key=None):
        """Backend only. The caller authorizes context before invoking this model."""
        payload = _adapt(request_payload)
        timeout = request_payload.get("timeout_sec") if payload else None
        tokens = request_payload.get("max_tokens") if payload else None
        if (timeout is not None and (type(timeout) not in (float, int)
                                    or not 0 < timeout <= 30 or not isfinite(timeout))
                or tokens is not None and (type(tokens) is not int or not 1 <= tokens <= 8192)):
            payload, timeout, tokens = {}, None, None
        result = AIClient(self.env).generate_structured(
            payload, session_key=session_key, timeout_sec=timeout, max_tokens=tokens,
        )
        result["trace_id"] = result["correlation_id"]
        return result
