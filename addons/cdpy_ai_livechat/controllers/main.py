from datetime import timedelta
from werkzeug.exceptions import Forbidden, NotFound

from odoo import Command, fields, http
from odoo.addons.mail.tools.discuss import add_guest_to_context
from odoo.addons.website_livechat.controllers.main import WebsiteLivechat
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from ..services.event_context import DEFAULT_PUBLIC_FALLBACK_MESSAGE, capacity_reply, format_handover_reply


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

    def _find_public_livechat_channel(self, channel_uuid):
        if not channel_uuid:
            raise Forbidden()
        # Look up matching livechat channel only; ownership is strictly validated in discuss.channel helpers.
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        return channel

    def _ensure_visitor_persona(self):
        partner, guest = request.env["res.partner"]._get_current_persona()
        if partner or guest:
            return partner, guest
        guest = request.env["mail.guest"].sudo()._get_or_create_guest(
            guest_name=self._get_guest_name(),
            country_code=request.geoip.country_code,
            timezone=request.env["mail.guest"]._get_timezone_from_request(request),
        )
        request.update_context(guest=guest)
        if hasattr(request, "future_response") and request.future_response:
            request.future_response.set_cookie(
                guest._cookie_name,
                guest.sudo()._format_auth_cookie(),
                httponly=True,
                samesite="Lax",
            )
        return request.env["res.partner"], guest

    def _select_livechat_channel(self):
        livechat_model = request.env["im_livechat.channel"].sudo()
        website = getattr(request, "website", None)
        if website and website.channel_id and website.channel_id.cdpy_ai_enabled:
            return website.channel_id
        enabled = livechat_model.search([("cdpy_ai_enabled", "=", True)], order="id asc", limit=1)
        if enabled:
            return enabled
        if website and website.channel_id:
            return website.channel_id
        return livechat_model.search([], order="id asc", limit=1)

    def _serialize_session_state(self, channel):
        channel_sudo = channel.sudo()
        ev = channel_sudo.cdpy_event_id if (channel_sudo.cdpy_event_id and channel_sudo.cdpy_event_id.website_published) else request.env["event.event"]
        return {
            "channel_id": channel.id,
            "channel_uuid": channel_sudo.uuid,
            "event_id": ev.id if ev else None,
            "event_name": ev.name if ev else "",
            "ai_mode": channel_sudo.cdpy_ai_mode,
            "handover_reason": channel_sudo.cdpy_handoff_reason or None,
            "operator_available": channel.with_env(request.env)._cdpy_has_available_operator(),
            "messages": channel.with_env(request.env).cdpy_get_public_messages(
                expected_channel_uuid=channel_sudo.uuid,
            ),
        }

    def _process_extra_channel_params(self, **kwargs):
        non_persisted, persisted = super()._process_extra_channel_params(**kwargs)
        event = self._resolve_published_event(kwargs.get("cdpy_event_id"))
        if event:
            non_persisted["cdpy_event_id"] = event.id
            persisted["cdpy_event_id"] = event.id
        return non_persisted, persisted

    @http.route("/cdpy_ai_livechat/session", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_session_route(self, event_id=None, channel_uuid=None):
        partner, guest = self._ensure_visitor_persona()
        event = self._resolve_published_event(event_id)

        if channel_uuid:
            existing = request.env["discuss.channel"].sudo().search(
                [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
                limit=1,
            )
            if existing:
                try:
                    existing.with_env(request.env)._check_cdpy_visitor_access(
                        expected_channel_uuid=channel_uuid,
                    )
                    if event and existing.sudo().cdpy_event_id != event:
                        existing.with_env(request.env).cdpy_bind_event(
                            event.id,
                            expected_channel_uuid=channel_uuid,
                        )
                    return self._serialize_session_state(existing)
                except AccessError:
                    pass

        livechat_channel = self._select_livechat_channel()
        if not livechat_channel:
            raise NotFound()

        # Anti-spam session reuse (BUG-01): reuse only a very recent session (last 30 minutes)
        # for the same visitor+event to stop multi-tab/storage-clear spam without resurrecting
        # old chat history or permanently trapping returning customers in stale handed-off chats.
        recent_cutoff = fields.Datetime.now() - timedelta(minutes=30)
        reuse_domain = [
            ("channel_type", "=", "livechat"),
            ("livechat_channel_id", "=", livechat_channel.id),
            ("cdpy_event_id", "=", event.id if event else False),
            ("write_date", ">=", recent_cutoff),
        ]
        if partner:
            reuse_domain.append(("channel_member_ids.partner_id", "=", partner.id))
        elif guest:
            reuse_domain.append(("channel_member_ids.guest_id", "=", guest.id))
        else:
            reuse_domain = None

        if reuse_domain:
            reusable = request.env["discuss.channel"].sudo().search(
                reuse_domain,
                order="id desc",
                limit=1,
            )
            if reusable:
                try:
                    reusable.with_env(request.env)._check_cdpy_visitor_access(
                        expected_channel_uuid=reusable.uuid,
                    )
                    return self._serialize_session_state(reusable)
                except AccessError:
                    pass

        operator_user = (
            livechat_channel.available_operator_ids[:1]
            or livechat_channel.user_ids[:1]
            or request.env.ref("base.user_admin").sudo()
        )
        # Narrow sudo: only read the fallback operator's partner ID without granting public res.users read (RBAC).
        operator_partner = operator_user.sudo().partner_id
        member_cmds = []
        if partner:
            member_cmds.append(Command.create({"partner_id": partner.id}))
        elif guest:
            member_cmds.append(Command.create({"guest_id": guest.id}))

        title = f"[AI Chat] {event.name[:45]}" if event else "[AI Chat] Sự kiện công khai"
        channel = request.env["discuss.channel"].sudo().create({
            "name": title,
            "channel_type": "livechat",
            "livechat_channel_id": livechat_channel.id,
            "livechat_operator_id": operator_partner.id if operator_partner else False,
            "cdpy_event_id": event.id if event else False,
            "cdpy_ai_mode": "ai_active" if livechat_channel.cdpy_ai_enabled else "ai_disabled",
            "channel_member_ids": member_cmds,
        })
        return self._serialize_session_state(channel)

    @http.route("/cdpy_ai_livechat/bind_event", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_bind_event_route(self, channel_uuid, event_id):
        channel = self._find_public_livechat_channel(channel_uuid)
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
        channel = self._find_public_livechat_channel(channel_uuid)
        was_handed_off = channel.sudo().cdpy_ai_mode == "handed_off"
        try:
            result = channel.with_env(request.env).cdpy_ask_public_assistant(
                user_message=message,
                expected_channel_uuid=channel_uuid,
            )
            result["reply_text"] = capacity_reply(str(message), result) or result["reply_text"]
            channel.with_env(request.env)._cdpy_record_chat_turn(
                message,
                result.get("reply_text"),
                expected_channel_uuid=channel_uuid,
                post_assistant=not was_handed_off,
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
            "show_quick_suggestions": bool(result.get("show_quick_suggestions")),
        }

    @http.route("/cdpy_ai_livechat/messages", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_messages_route(self, channel_uuid):
        channel = self._find_public_livechat_channel(channel_uuid)
        try:
            return self._serialize_session_state(channel)
        except AccessError as exc:
            raise Forbidden() from exc

    @http.route("/cdpy_ai_livechat/handover", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_handover_route(self, channel_uuid, reason="customer_request"):
        channel = self._find_public_livechat_channel(channel_uuid)
        channel_sudo = channel.sudo()
        was_handed_off = channel_sudo.cdpy_ai_mode == "handed_off"
        try:
            channel.with_env(request.env)._check_cdpy_visitor_access(
                expected_channel_uuid=channel_uuid,
            )
            # Idempotent guard (BUG-01): already handed off -> never bloat mail.message with duplicate notices.
            if was_handed_off:
                has_online = channel.with_env(request.env)._cdpy_has_available_operator()
                return {
                    "channel_id": channel.id,
                    "ai_mode": "handed_off",
                    "handover_reason": channel_sudo.cdpy_handoff_reason or "customer_request",
                    "operator_available": has_online,
                    "already_handed_off": True,
                    "show_quick_suggestions": False,
                    "reply_text": (
                        "Yêu cầu của bạn đã được kết nối tới nhân viên CSKH. "
                        "Bạn cứ nhắn tiếp nội dung cần hỗ trợ ngay tại đây nhé!"
                    ),
                }

            # 2-step confirmation for voluntary customer_request (BUG-01, BUG-02).
            if str(reason or "customer_request").strip().lower() in ("customer_request", "human_request"):
                orm_ctx = channel.with_env(request.env).cdpy_build_public_event_context()
                step_res = channel.with_env(request.env)._cdpy_handle_customer_handover_step(
                    orm_ctx,
                    expected_channel_uuid=channel_uuid,
                )
                channel.with_env(request.env)._cdpy_record_chat_turn(
                    "",
                    step_res["reply_text"],
                    expected_channel_uuid=channel_uuid,
                    post_assistant=True,
                )
                return {
                    "channel_id": channel.id,
                    "status": step_res["status"],
                    "ai_mode": step_res["ai_mode"],
                    "handover_reason": step_res["handover_reason"],
                    "operator_available": step_res["operator_available"],
                    "show_quick_suggestions": bool(step_res.get("show_quick_suggestions")),
                    "reply_text": step_res["reply_text"],
                }

            res = channel.with_env(request.env).cdpy_trigger_handover(
                reason=reason,
                expected_channel_uuid=channel_uuid,
            )
            fallback_msg = (
                (channel_sudo.livechat_channel_id.cdpy_ai_fallback_message or "").strip()
                or DEFAULT_PUBLIC_FALLBACK_MESSAGE
            )
            reply_text = format_handover_reply(
                fallback_msg,
                has_online_operator=res["operator_available"],
                reason=res["cdpy_handoff_reason"],
            )
            channel.with_env(request.env)._cdpy_record_chat_turn(
                "",
                reply_text,
                expected_channel_uuid=channel_uuid,
                post_assistant=True,
            )
        except AccessError as exc:
            raise Forbidden() from exc
        return {
            "channel_id": channel.id,
            "status": "handed_off",
            "ai_mode": res["cdpy_ai_mode"],
            "handover_reason": res["cdpy_handoff_reason"],
            "operator_available": res["operator_available"],
            "show_quick_suggestions": False,
            "reply_text": reply_text,
        }
