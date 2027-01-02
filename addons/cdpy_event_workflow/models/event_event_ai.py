import re
import uuid
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

AI_NOTE_MARKER = "[Trợ lý AI BTC]"
AI_COMMAND_RE = re.compile(r"^/ai(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)


class EventEventAiAssistant(models.Model):
    _inherit = "event.event"

    cdpy_ai_brief_summary = fields.Text(
        string="Tóm tắt AI cho BTC",
        readonly=True,
        help="Bản tóm tắt tiến độ vé, check-in và cổng kiểm soát do Trợ lý AI tạo cho BTC.",
    )
    cdpy_ai_history_ids = fields.Many2many(
        "mail.message",
        compute="_compute_cdpy_ai_history_ids",
        string="Lịch sử hỏi–đáp AI (BTC)",
        help="Danh sách câu hỏi /ai và phản hồi [Trợ lý AI BTC] lưu trực tiếp trong Chatter của sự kiện.",
    )

    @api.depends("message_ids")
    def _compute_cdpy_ai_history_ids(self):
        """Batch-load AI Q&A messages from mail.message (single source of truth with Chatter)."""
        event_ids = self.ids
        history_by_event = {eid: [] for eid in event_ids}
        if event_ids:
            mt_note = self.env.ref("mail.mt_note", raise_if_not_found=False)
            mt_comment = self.env.ref("mail.mt_comment", raise_if_not_found=False)
            subtype_ids = [s.id for s in (mt_note, mt_comment) if s]
            domain = [
                ("model", "=", "event.event"),
                ("res_id", "in", event_ids),
                ("message_type", "=", "comment"),
            ]
            if subtype_ids:
                domain.append(("subtype_id", "in", subtype_ids))
            messages = self.env["mail.message"].search(domain, order="date desc, id desc")
            for msg in messages:
                plain = (html2plaintext(msg.body or "") or "").strip()
                if AI_NOTE_MARKER in plain or AI_COMMAND_RE.match(plain):
                    history_by_event[msg.res_id].append(msg.id)
        for event in self:
            event.cdpy_ai_history_ids = [
                (6, 0, history_by_event.get(event.id, []))
            ]

    def _check_btc_assistant_access(self):
        """Ensure only internal event users (R4/R6/R7) can invoke BTC AI assistant (BR-03)."""
        if not self.env.user.has_group("event.group_event_user"):
            raise AccessError(
                _("Chỉ nhân viên Ban tổ chức sự kiện (Event User) mới có quyền sử dụng Trợ lý AI BTC.")
            )

    def build_btc_event_context(self):
        """Build batch ORM context for BTC assistant using _read_group to avoid N+1 queries (BR-01).

        Never uses sudo(); runs strictly under self.env.user permissions.
        Dynamically includes cdpy.event.gate and cdpy.event.incident if ODOO-29 models are installed.
        """
        self._check_btc_assistant_access()
        now_utc = fields.Datetime.now()
        as_of_str = fields.Datetime.to_string(now_utc)
        event_ids = self.ids

        # 1. Batch registration counts by (event_id, state) using _read_group (no N+1)
        reg_counts_by_event = {}
        if event_ids:
            reg_groups = self.env["event.registration"]._read_group(
                domain=[("event_id", "in", event_ids)],
                groupby=["event_id", "state"],
                aggregates=["__count"],
            )
            for event_rec, state, count in reg_groups:
                if not event_rec:
                    continue
                bucket = reg_counts_by_event.setdefault(
                    event_rec.id, {"draft": 0, "open": 0, "done": 0, "cancel": 0}
                )
                bucket[state or "draft"] = count

        # 2. Batch gate statuses (G1-G5) if ODOO-29 model cdpy.event.gate is available
        gates_by_event = {}
        if event_ids and "cdpy.event.gate" in self.env:
            gates = self.env["cdpy.event.gate"].search(
                [("event_id", "in", event_ids)],
                order="event_id, gate_code",
            )
            for gate in gates:
                gates_by_event.setdefault(gate.event_id.id, []).append(
                    {
                        "gate_code": gate.gate_code,
                        "state": gate.state,
                        "approver_name": gate.approver_id.name if gate.approver_id else "",
                        "approved_at": fields.Datetime.to_string(gate.approved_at) if gate.approved_at else "",
                        "submitted_by": gate.submitted_by.name if gate.submitted_by else "",
                        "checklist_note": gate.checklist_note or "",
                    }
                )

        # 3. Batch open incident counts if ODOO-29 model cdpy.event.incident is available
        incidents_by_event = {}
        if event_ids and "cdpy.event.incident" in self.env:
            inc_groups = self.env["cdpy.event.incident"]._read_group(
                domain=[("event_id", "in", event_ids), ("state", "in", ["open", "investigating"])],
                groupby=["event_id", "severity"],
                aggregates=["__count"],
            )
            for event_rec, severity, count in inc_groups:
                if not event_rec:
                    continue
                bucket = incidents_by_event.setdefault(
                    event_rec.id, {"low": 0, "medium": 0, "critical": 0, "total_open": 0}
                )
                if severity in bucket:
                    bucket[severity] = count
                bucket["total_open"] += count

        # 3b. Batch refund/cancel request stats if ODOO-50 model cdpy.event.refund.request is available
        refunds_by_event = {}
        if event_ids and "cdpy.event.refund.request" in self.env:
            ref_groups = self.env["cdpy.event.refund.request"]._read_group(
                domain=[("event_id", "in", event_ids)],
                groupby=["event_id", "state"],
                aggregates=["__count", "refund_amount:sum"],
            )
            for event_rec, state, count, amount_sum in ref_groups:
                if not event_rec:
                    continue
                bucket = refunds_by_event.setdefault(
                    event_rec.id,
                    {
                        "pending_review": 0,
                        "approved": 0,
                        "refunded": 0,
                        "rejected": 0,
                        "total_requests": 0,
                        "total_refund_amount": 0.0,
                    },
                )
                if state in bucket:
                    bucket[state] = count
                bucket["total_requests"] += count
                bucket["total_refund_amount"] = round(
                    bucket["total_refund_amount"] + float(amount_sum or 0.0), 2
                )

        # 4. Assemble per-event structured context (tickets prefetched via self.event_ticket_ids)
        contexts = {}
        for event in self:
            reg_stats = reg_counts_by_event.get(
                event.id, {"draft": 0, "open": 0, "done": 0, "cancel": 0}
            )
            tickets_data = []
            for ticket in event.event_ticket_ids:
                price = float(getattr(ticket, "price", 0.0) or 0.0)
                seats_sold = (ticket.seats_reserved or 0) + (ticket.seats_used or 0)
                tickets_data.append(
                    {
                        "ticket_id": ticket.id,
                        "name": ticket.name or "",
                        "price": price,
                        "seats_max": ticket.seats_max,
                        "seats_reserved": ticket.seats_reserved,
                        "seats_used": ticket.seats_used,
                        "seats_sold": seats_sold,
                        "seats_available": ticket.seats_available,
                        "expected_revenue": round(price * seats_sold, 2),
                        "max_revenue": round(price * (ticket.seats_max or 0), 2),
                        "is_sold_out": bool(ticket.is_sold_out),
                    }
                )

            gate_list = gates_by_event.get(event.id, [])
            pending_gates = [g["gate_code"] for g in gate_list if g["state"] != "approved"]
            incident_stats = incidents_by_event.get(
                event.id, {"low": 0, "medium": 0, "critical": 0, "total_open": 0}
            )
            refund_stats = refunds_by_event.get(
                event.id,
                {
                    "pending_review": 0,
                    "approved": 0,
                    "refunded": 0,
                    "rejected": 0,
                    "total_requests": 0,
                    "total_refund_amount": 0.0,
                },
            )
            seats_sold_total = (event.seats_reserved or 0) + (event.seats_used or 0)
            fill_rate_pct = (
                round((seats_sold_total / float(event.seats_max)) * 100.0, 2)
                if (event.seats_limited and event.seats_max)
                else 0.0
            )
            total_expected_revenue = round(sum(t["expected_revenue"] for t in tickets_data), 2)
            total_max_revenue = round(sum(t["max_revenue"] for t in tickets_data), 2)

            contexts[event.id] = {
                "as_of_utc": as_of_str,
                "event_id": event.id,
                "event_name": event.name or "",
                "stage": event.stage_id.name if event.stage_id else "",
                "website_published": bool(event.website_published),
                "date_begin": fields.Datetime.to_string(event.date_begin) if event.date_begin else "",
                "date_end": fields.Datetime.to_string(event.date_end) if event.date_end else "",
                "date_tz": event.date_tz or "UTC",
                "venue": event.address_id.name if event.address_id else "",
                "seats_limited": bool(event.seats_limited),
                "seats_max": event.seats_max,
                "seats_reserved": event.seats_reserved,
                "seats_used": event.seats_used,
                "seats_sold": seats_sold_total,
                "seats_available": event.seats_available,
                "fill_rate_pct": fill_rate_pct,
                "total_expected_revenue": total_expected_revenue,
                "total_max_revenue": total_max_revenue,
                "registrations_by_state": reg_stats,
                "tickets": tickets_data,
                "gates": gate_list,
                "pending_gates": pending_gates,
                "open_incidents": incident_stats,
                "refund_requests": refund_stats,
            }
        return contexts

    def _format_deterministic_btc_summary(self, ctx, question=None, fallback_reason=None):
        """Render a grounded, deterministic summary strictly from ORM context (BR-01, BR-05)."""
        reg = ctx["registrations_by_state"]
        lines = [
            f"Sự kiện: {ctx['event_name']} (ID #{ctx['event_id']}) — Đối chiếu lúc {ctx['as_of_utc']} UTC",
            f"- Trạng thái: {ctx['stage'] or 'Chưa đặt'} | Công khai /event: {'Có' if ctx['website_published'] else 'Nháp/Nội bộ'}",
            (
                f"- Vé & Chỗ ngồi: Tối đa {ctx['seats_max'] if ctx['seats_limited'] else 'Không giới hạn'} | "
                f"Đã giữ chỗ: {ctx['seats_reserved']} | Đã check-in (Attended): {reg['done']} | "
                f"Còn trống: {ctx['seats_available']} | Tỷ lệ lấp đầy (Fill rate): {ctx.get('fill_rate_pct', 0.0)}% "
                f"(Đang mở: {reg['open']}, Nháp: {reg['draft']}, Hủy: {reg['cancel']})"
            ),
        ]
        if ctx["tickets"]:
            ticket_parts = [
                (
                    f"{t['name']}: giá {t['price']:,.0f} đ, đã bán {t.get('seats_sold', 0)}/{t['seats_max'] or '∞'}, "
                    f"còn {t['seats_available']}, doanh thu dự kiến {t.get('expected_revenue', 0.0):,.0f} đ"
                )
                for t in ctx["tickets"]
            ]
            lines.append("- Chi tiết hạng vé: " + "; ".join(ticket_parts))
            lines.append(
                f"- Tổng doanh thu dự kiến: {ctx.get('total_expected_revenue', 0.0):,.0f} đ "
                f"(tối đa nếu bán hết: {ctx.get('total_max_revenue', 0.0):,.0f} đ)"
            )
        if ctx["gates"]:
            gate_parts = []
            for g in ctx["gates"]:
                approver_txt = f" — duyệt bởi {g['approver_name']}" if g.get("approver_name") else ""
                gate_parts.append(f"{g['gate_code']}: {g['state']}{approver_txt}")
            lines.append("- Tiến độ cổng G1–G5: " + " | ".join(gate_parts))
        ref = ctx.get("refund_requests") or {}
        if ref.get("total_requests", 0) > 0:
            lines.append(
                f"- Yêu cầu hoàn/hủy vé (ODOO-50): tổng {ref['total_requests']} "
                f"(Chờ duyệt: {ref['pending_review']}, Đã duyệt: {ref['approved']}, "
                f"Đã hoàn tiền: {ref['refunded']}, Từ chối: {ref['rejected']}; "
                f"tổng tiền hoàn dự kiến: {ref['total_refund_amount']:,.0f} đ)"
            )
        else:
            lines.append("- Yêu cầu hoàn/hủy vé (ODOO-50): 0 yêu cầu.")
        if ctx["open_incidents"]["total_open"] > 0:
            inc = ctx["open_incidents"]
            lines.append(
                f"- Sự cố đang mở: {inc['total_open']} "
                f"(Critical: {inc['critical']}, Medium: {inc['medium']}, Low: {inc['low']})"
            )
        else:
            lines.append("- Sự cố đang mở: 0 sự cố.")
        if question:
            lines.append(f"- Câu hỏi BTC: {question}")
        if fallback_reason:
            lines.append("- Đang hiển thị số liệu trực tiếp từ Odoo ORM (chế độ dự phòng).")
        lines.append("- Lưu ý BR-04: Mọi thao tác duyệt cổng, mở bán hoặc check-in đều cần nhân sự có quyền xác nhận.")
        return "\n".join(lines)

    def _build_core_ai_chatter_request(self, ctx, question):
        """Build outer AIRequest payload accepted by cdpy.ai.client._adapt() for BTCChatterOutput."""
        return {
            "trace_id": str(uuid.uuid4()),
            "task_type": "organizer_chatter_qa",
            "system_instruction": (
                "Bạn là Trợ lý AI nội bộ chuyên phân tích số liệu cho Ban tổ chức sự kiện (BTC) trên Odoo 19. "
                "CHỈ trả lời dựa trên dữ liệu thật trong trusted_context (tuyệt đối không bịa số liệu — BR-01). "
                "Trả lời trực tiếp, súc tích, đầy đủ số liệu theo đúng câu hỏi của BTC (tỷ lệ lấp đầy fill_rate_pct, "
                "chi tiết từng hạng vé, doanh thu dự kiến, tiến độ G1-G5 kèm người duyệt approver_name, "
                "yêu cầu hoàn/hủy vé refund_requests, sự cố mở). "
                "NẾU BTC hỏi dữ liệu NGOÀI phạm vi sự kiện hiện tại (ví dụ: CRM Lead, Live Chat, doanh thu/thống kê "
                "nhiều sự kiện hoặc toàn hệ thống), hãy TỪ CHỐI TRUNG THỰC và nêu rõ trợ lý hiện chỉ truy cập được "
                "dữ liệu của sự kiện này, tuyệt đối không lặp lại số ghế để trả lời lạc đề. "
                "Không tự nhận đã sửa dữ liệu hay duyệt cổng (BR-04)."
            ),
            "trusted_context": ctx,
            "untrusted_user_input": (
                question or "Tóm tắt KPI, tiến độ bán vé và các cổng kiểm soát của sự kiện."
            ).strip()[:2000],
            "history_window": [],
            "output_schema": {
                "type": "object",
                "required": ["summary", "suggested_actions"],
                "properties": {
                    "summary": {"type": "string"},
                    "suggested_actions": {"type": "array", "items": {"type": "string"}},
                },
            },
        }

    def _build_btc_ai_request(self, ctx, question):
        """Build standard AIRequest payload matching ODOO-14_architecture.md contract."""
        return {
            "trace_id": str(uuid.uuid4()),
            "task_type": "organizer_chatter_qa",
            "system_instruction": (
                "Bạn là Trợ lý AI nội bộ cho Ban tổ chức sự kiện trên Odoo 19. "
                "Chỉ trả lời dựa trên TRUSTED_ODOO_DATA, tuyệt đối không bịa số liệu (BR-01). "
                "Chỉ đưa ra tóm tắt và gợi ý hành động; tuyệt đối không khẳng định đã tự duyệt cổng G1-G5, "
                "bật mở bán hay thay đổi trạng thái vé/check-in (BR-04)."
            ),
            "trusted_context": ctx,
            "untrusted_user_input": question or "Tóm tắt tiến độ bán vé, check-in và các hạng mục còn thiếu của sự kiện.",
            "history_window": [],
            "output_schema": {
                "type": "object",
                "required": ["summary", "suggested_actions"],
                "properties": {
                    "summary": {"type": "string"},
                    "suggested_actions": {"type": "array", "items": {"type": "string"}},
                },
            },
        }

    def _get_ai_client(self):
        """Return cdpy.ai.client AbstractModel if ODOO-28 is installed, else None."""
        return self.env["cdpy.ai.client"] if "cdpy.ai.client" in self.env else None

    def action_ask_btc_assistant(self, question=None):
        """Generate grounded BTC summary via cdpy.ai.client (with ORM fallback) and post internal note.

        Strictly respects self.env.user (no sudo()), never modifies sensitive business fields (BR-04).
        """
        self._check_btc_assistant_access()
        contexts = self.build_btc_event_context()
        ai_client = self._get_ai_client()
        results = {}

        for event in self:
            ctx = contexts[event.id]
            summary_text = None
            suggested_actions = []
            used_fallback = False
            fallback_reason = None

            if ai_client is not None and hasattr(ai_client, "generate_structured"):
                try:
                    request_payload = self._build_btc_ai_request(ctx, question)
                    ai_res = ai_client.generate_structured(request_payload)
                    if (
                        isinstance(ai_res, dict)
                        and ai_res.get("status") == "success"
                        and not ai_res.get("fallback_required")
                        and isinstance(ai_res.get("structured_data"), dict)
                        and ai_res["structured_data"].get("summary")
                    ):
                        data = ai_res["structured_data"]
                        summary_text = (
                            f"{data['summary']}\n"
                            f"(Đối chiếu ORM lúc {ctx['as_of_utc']} UTC — Vé còn: {ctx['seats_available']}, "
                            f"Check-in: {ctx['registrations_by_state']['done']})"
                        )
                        suggested_actions = [
                            str(item) for item in (data.get("suggested_actions") or []) if item
                        ]
                    else:
                        used_fallback = True
                        fallback_reason = (ai_res or {}).get("status", "fallback") if isinstance(ai_res, dict) else "invalid_response"
                except Exception:
                    used_fallback = True
                    fallback_reason = "ai_client_error"
            else:
                used_fallback = True
                fallback_reason = "ai_client_unavailable"

            if not summary_text:
                summary_text = self._format_deterministic_btc_summary(
                    ctx, question=question, fallback_reason=fallback_reason
                )
            elif suggested_actions:
                summary_text += "\nGợi ý cho BTC (chờ người xác nhận):\n- " + "\n- ".join(suggested_actions)

            # Update readonly summary field & post internal note in Chatter (BR-04: no sensitive writes)
            event.write({"cdpy_ai_brief_summary": summary_text})

            escaped_lines = Markup("<br/>").join(escape(line) for line in summary_text.splitlines())
            note_body = Markup(
                "<p><strong>%s</strong></p><p>%s</p>"
            ) % (AI_NOTE_MARKER, escaped_lines)
            bot_partner = self.env.ref("base.partner_root", raise_if_not_found=False)
            post_kwargs = {
                "body": note_body,
                "subtype_xmlid": "mail.mt_note",
                "message_type": "comment",
            }
            if bot_partner:
                post_kwargs["author_id"] = bot_partner.id
            event.with_context(cdpy_skip_ai_hook=True).message_post(**post_kwargs)

            results[event.id] = {
                "summary": summary_text,
                "context": ctx,
                "fallback": used_fallback,
                "fallback_reason": fallback_reason,
            }

        return results

    def message_post(self, **kwargs):
        """Allow BTC users to chat directly in Chatter ('/ai <question>') from Log note or Send message.

        AI replies are always posted as internal Log notes (mail.mt_note) to avoid emailing internal data (BR-03).
        """
        message = super().message_post(**kwargs)
        if self.env.context.get("cdpy_skip_ai_hook"):
            return message
        if not self.env.user.has_group("event.group_event_user"):
            return message

        subtype_xmlid = kwargs.get("subtype_xmlid")
        mt_note = self.env.ref("mail.mt_note", raise_if_not_found=False)
        mt_comment = self.env.ref("mail.mt_comment", raise_if_not_found=False)
        allowed_subtype_ids = {s.id for s in (mt_note, mt_comment) if s}
        is_chat_message = (
            subtype_xmlid in ("mail.mt_note", "mail.mt_comment")
            or kwargs.get("subtype_id") in allowed_subtype_ids
        )
        if not is_chat_message:
            return message

        plain_body = (html2plaintext(kwargs.get("body") or "") or "").strip()
        match = AI_COMMAND_RE.match(plain_body)
        if match:
            question = (match.group(1) or "").strip() or None
            self.with_context(cdpy_skip_ai_hook=True).action_ask_btc_assistant(
                question=question
            )
        return message

    def action_open_btc_assistant_wizard(self):
        """Open modal wizard so BTC can type a custom question for this event."""
        self.ensure_one()
        self._check_btc_assistant_access()
        return {
            "type": "ir.actions.act_window",
            "name": _("Hỏi Trợ lý AI (BTC)"),
            "res_model": "cdpy.btc.assistant.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_event_id": self.id},
        }
