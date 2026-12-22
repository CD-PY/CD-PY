from werkzeug.exceptions import Forbidden, NotFound

from odoo import http
from odoo.addons.mail.tools.discuss import add_guest_to_context
from odoo.addons.website_livechat.controllers.main import WebsiteLivechat
from odoo.exceptions import AccessError, UserError
from odoo.http import request


class CdpyWebsiteLivechatController(WebsiteLivechat):

    def _resolve_published_event(self, cdpy_event_id):
        if not cdpy_event_id:
            return request.env["event.event"]
        try:
            event_id = int(cdpy_event_id)
        except (TypeError, ValueError):
            return request.env["event.event"]
        # Enforce public visibility without sudo() (BR-03).
        return request.env["event.event"].search(
            [("id", "=", event_id), ("website_published", "=", True)],
            limit=1,
        )

    def _process_extra_channel_params(self, **kwargs):
        non_persisted, persisted = super()._process_extra_channel_params(**kwargs)
        event = self._resolve_published_event(kwargs.get("cdpy_event_id"))
        if event:
            non_persisted["cdpy_event_id"] = event.id
            persisted["cdpy_event_id"] = event.id
        return non_persisted, persisted

    @http.route("/cdpy_ai_livechat/bind_event", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_bind_event_route(self, channel_uuid, event_id):
        if not channel_uuid:
            raise Forbidden()
        # Look up matching livechat channel only; ownership is strictly validated in cdpy_bind_event.
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        try:
            bound_id = channel.with_env(request.env).cdpy_bind_event(
                event_id=event_id,
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc
        except UserError as exc:
            raise NotFound() from exc
        return {"channel_id": channel.id, "cdpy_event_id": bound_id}

    @http.route("/cdpy_ai_livechat/ask", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_ask_route(self, channel_uuid, message):
        if not channel_uuid:
            raise Forbidden()
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        try:
            result = channel.with_env(request.env).cdpy_ask_public_assistant(
                user_message=message,
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc
        # Return only visitor-safe fields (never expose internal raw orm_context or internal IDs).
        return {
            "status": result["status"],
            "fallback_required": result["fallback_required"],
            "reply_text": result["reply_text"],
            "detected_intent": result["detected_intent"],
            "needs_handover": result["needs_handover"],
            "handover_reason": result.get("handover_reason"),
            "cited_event_ids": result["cited_event_ids"],
            "ai_mode": result.get("ai_mode"),
            "operator_available": bool(result.get("operator_available")),
        }

    @http.route("/cdpy_ai_livechat/handover", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_handover_route(self, channel_uuid, reason="customer_request"):
        if not channel_uuid:
            raise Forbidden()
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        try:
            res = channel.with_env(request.env).cdpy_trigger_handover(
                reason=reason,
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc
        return {
            "channel_id": channel.id,
            "ai_mode": res["cdpy_ai_mode"],
            "handover_reason": res["cdpy_handoff_reason"],
            "operator_available": res["operator_available"],
        }
