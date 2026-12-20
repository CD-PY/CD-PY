import hmac
import uuid

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html2plaintext

from ..services.event_context import (
    DEFAULT_PUBLIC_FALLBACK_MESSAGE,
    MAX_HISTORY_TURNS,
    build_public_ai_request,
    build_public_event_context,
    format_deterministic_public_reply,
    sanitize_public_reply,
)


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    cdpy_event_id = fields.Many2one(
        "event.event",
        string="Sự kiện ngữ cảnh",
        index=True,
        ondelete="set null",
        help="Sự kiện công khai mà khách đang xem khi mở phiên Live Chat (BR-01).",
    )
    cdpy_ai_mode = fields.Selection(
        [
            ("ai_active", "AI đang trực"),
            ("handed_off", "Đã chuyển CSKH"),
            ("ai_disabled", "Đã tắt AI"),
        ],
        string="Chế độ AI",
        default="ai_active",
        required=True,
    )
    cdpy_handoff_reason = fields.Char(string="Lý do chuyển CSKH", size=64)
    cdpy_handoff_at = fields.Datetime(string="Thời điểm bàn giao CSKH")

    def _is_cdpy_livechat_operator(self):
        return (
            not self.env.user._is_public()
            and self.env.user.has_group("im_livechat.im_livechat_group_user")
        )

    def _check_cdpy_visitor_access(self, expected_channel_uuid=None):
        """Ensure visitor/caller owns this channel and prevent cross-channel spoofing (RBAC-03)."""
        self.ensure_one()
        # Use sudo() only after comparing token/persona membership so public callers cannot probe UUIDs.
        channel_sudo = self.sudo()
        if expected_channel_uuid is not None:
            actual_uuid = channel_sudo.uuid or ""
            if not actual_uuid or not hmac.compare_digest(str(expected_channel_uuid), str(actual_uuid)):
                raise AccessError(_("Token phiên chat không khớp hoặc không hợp lệ."))

        if self._is_cdpy_livechat_operator():
            return

        partner, guest = self.env["res.partner"]._get_current_persona()
        is_member = bool(
            channel_sudo.channel_member_ids.filtered(
                lambda m: (partner and m.partner_id == partner)
                or (guest and m.guest_id == guest)
            )
        )
        if not is_member:
            raise AccessError(_("Bạn không có quyền truy cập hoặc gắn ngữ cảnh vào phiên chat này."))

    def cdpy_bind_event(self, event_id, expected_channel_uuid=None):
        """Bind a published event to this livechat session after ownership verification."""
        self.ensure_one()
        self._check_cdpy_visitor_access(expected_channel_uuid=expected_channel_uuid)
        if not event_id:
            raise UserError(_("Thiếu mã sự kiện công khai để gắn vào phiên chat."))

        # Never use sudo() when resolving target event so draft events remain inaccessible (BR-03).
        event = self.env["event.event"].search(
            [("id", "=", int(event_id)), ("website_published", "=", True)],
            limit=1,
        )
        if not event:
            raise AccessError(_("Sự kiện không tồn tại hoặc chưa được công bố công khai."))

        # Narrow whitelisted field update after strict persona + event checks (RBAC §6.2).
        self.sudo().write({"cdpy_event_id": event.id})
        return event.id

    def cdpy_build_public_event_context(self):
        """Build public VisitorEventContext scoped to `cdpy_event_id` without sudo."""
        self.ensure_one()
        channel_sudo = self.sudo()
        event_id = channel_sudo.cdpy_event_id.id if channel_sudo.cdpy_event_id else None
        return build_public_event_context(self.env, active_event_id=event_id)

    def _cdpy_collect_history_window(self):
        """Collect up to last N plain-text chat turns without leaking metadata."""
        self.ensure_one()
        messages = self.env["mail.message"].sudo().search(
            [
                ("model", "=", "discuss.channel"),
                ("res_id", "=", self.id),
                ("message_type", "=", "comment"),
            ],
            order="id desc",
            limit=MAX_HISTORY_TURNS,
        )
        operator_partner = self.sudo().livechat_operator_id
        turns = []
        for msg in reversed(messages):
            text = " ".join(html2plaintext(msg.body or "").split())
            if not text:
                continue
            role = "assistant" if (operator_partner and msg.author_id == operator_partner) else "user"
            turns.append({"role": role, "content": text})
        return turns

    def _cdpy_fallback_result(self, orm_context, reason, status="fallback"):
        channel_sudo = self.sudo()
        fallback_msg = (
            (channel_sudo.livechat_channel_id.cdpy_ai_fallback_message or "").strip()
            or DEFAULT_PUBLIC_FALLBACK_MESSAGE
        )
        if orm_context.get("events"):
            reply_text = f"{format_deterministic_public_reply(orm_context)}\n\n{fallback_msg}"
        else:
            reply_text = fallback_msg
        return {
            "status": status,
            "fallback_required": True,
            "reply_text": sanitize_public_reply(reply_text),
            "detected_intent": "out_of_scope",
            "needs_handover": False,
            "handover_reason": reason,
            "cited_event_ids": [ev["event_id"] for ev in orm_context.get("events", [])],
            "orm_context": orm_context,
        }

    def cdpy_ask_public_assistant(self, user_message, expected_channel_uuid=None):
        """Process a visitor question on /event strictly grounded on published ORM data."""
        self.ensure_one()
        self._check_cdpy_visitor_access(expected_channel_uuid=expected_channel_uuid)
        clean_msg = str(user_message or "").strip()
        if not clean_msg:
            raise UserError(_("Nội dung câu hỏi không được để trống."))

        orm_context = self.cdpy_build_public_event_context()
        channel_sudo = self.sudo()
        if channel_sudo.cdpy_ai_mode != "ai_active":
            return self._cdpy_fallback_result(orm_context, reason=channel_sudo.cdpy_ai_mode, status="disabled")
        if channel_sudo.livechat_channel_id and not channel_sudo.livechat_channel_id.cdpy_ai_enabled:
            return self._cdpy_fallback_result(orm_context, reason="channel_ai_disabled", status="disabled")

        ai_client = self.env["cdpy.ai.client"] if "cdpy.ai.client" in self.env else None
        if ai_client is None or not hasattr(ai_client, "generate_structured"):
            return self._cdpy_fallback_result(orm_context, reason="ai_client_unavailable", status="disabled")

        payload = build_public_ai_request(
            trace_id=str(uuid.uuid4()),
            orm_context=orm_context,
            user_message=clean_msg,
            history_window=self._cdpy_collect_history_window(),
        )
        session_key = channel_sudo.uuid or str(self.id)
        try:
            ai_res = ai_client.generate_structured(payload, session_key=session_key)
        except Exception:
            return self._cdpy_fallback_result(orm_context, reason="ai_client_exception", status="api_error")

        if (
            not isinstance(ai_res, dict)
            or ai_res.get("status") != "success"
            or ai_res.get("fallback_required")
            or not isinstance(ai_res.get("structured_data"), dict)
        ):
            status = ai_res.get("status", "api_error") if isinstance(ai_res, dict) else "api_error"
            return self._cdpy_fallback_result(orm_context, reason="ai_fallback", status=status)

        data = ai_res["structured_data"]
        allowed_event_ids = {ev["event_id"] for ev in orm_context.get("events", [])}
        cited_ids = [
            int(eid) for eid in (data.get("cited_event_ids") or [])
            if isinstance(eid, int) and eid in allowed_event_ids
        ]
        reply_text = sanitize_public_reply(data.get("reply_text"))
        if not reply_text:
            return self._cdpy_fallback_result(orm_context, reason="empty_reply", status="invalid_output")

        return {
            "status": "success",
            "fallback_required": False,
            "reply_text": reply_text,
            "detected_intent": data.get("detected_intent", "event_qa"),
            "needs_handover": bool(data.get("needs_handover")),
            "handover_reason": data.get("handover_reason"),
            "cited_event_ids": cited_ids,
            "orm_context": orm_context,
        }
