import logging
import uuid

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

from ..services.sentiment_analysis import (
    MAX_HISTORY_TURNS,
    NEGATIVE_RATING_THRESHOLD,
    SENTIMENT_LABELS_VI,
    SENTIMENT_SELECTION,
    SENTIMENT_SOURCE_SELECTION,
    analyze_sentiment_fallback,
    build_sentiment_ai_request,
    format_sentiment_summary,
    has_negative_signal,
    normalize_sentiment_data,
    redact_pii,
    sanitize_history_turns,
)
from ..services.sentiment_rag import retrieve_hybrid_exemplars

_logger = logging.getLogger(__name__)

MAX_SENTIMENT_CRON_RETRIES = 2
_RETRYABLE_FALLBACK_REASONS = frozenset(
    {"api_error", "timeout", "invalid_output", "ai_client_exception", "invalid_response"}
)


class DiscussChannelSentiment(models.Model):
    _inherit = "discuss.channel"

    cdpy_sentiment_label = fields.Selection(
        selection=SENTIMENT_SELECTION,
        string="Cảm xúc hội thoại",
        default="neutral",
        required=True,
        index=True,
        help="Nhãn cảm xúc phân tích từ hội thoại và đánh giá ☹️ của khách (FR-07).",
    )
    cdpy_ai_conversation_summary = fields.Text(
        string="Tóm tắt hội thoại AI",
        help="Bản tóm tắt nguyên nhân & điểm bất mãn đã lọc PII phục vụ CSKH/Sales (FR-07, BR-03).",
    )
    cdpy_lead_id = fields.Many2one(
        comodel_name="crm.lead",
        string="Lead CRM liên kết",
        index=True,
        ondelete="set null",
        help="Hồ sơ CRM Lead gắn với phiên Live Chat này để đồng bộ tóm tắt hội thoại.",
    )
    cdpy_sentiment_pending = fields.Boolean(
        string="Chờ phân tích AI (RAG)",
        default=False,
        index=True,
        copy=False,
        help="Đánh dấu phiên Live Chat có tin nhắn/đánh giá mới chờ ir.cron chạy nền gọi Gemini + Hybrid RAG.",
    )
    cdpy_sentiment_retry_count = fields.Integer(
        string="Số lần thử lại AI",
        default=0,
        copy=False,
        help="Số lần ir.cron đã thử lại sau lỗi tạm thời từ Gemini API (tối đa 2 lần).",
    )
    cdpy_sentiment_source = fields.Selection(
        selection=SENTIMENT_SOURCE_SELECTION,
        string="Nguồn phân tích cảm xúc",
        readonly=True,
        copy=False,
        help="Cho biết kết quả cảm xúc gần nhất đến từ Gemini AI + Hybrid RAG hay Fallback cục bộ + RAG.",
    )

    def _check_cdpy_sentiment_staff_access(self):
        """Ensure only authorized internal CSKH/Sales/Event staff invoke manual sentiment analysis (BR-03)."""
        user = self.env.user
        if user._is_public() or not user.has_group("base.group_user"):
            raise AccessError(
                _("Chỉ nhân viên nội bộ CSKH / Sales / BTC mới có quyền phân tích cảm xúc hội thoại.")
            )
        allowed_groups = (
            "im_livechat.im_livechat_group_user",
            "sales_team.group_sale_salesman",
            "event.group_event_user",
        )
        if not any(user.has_group(xml_id) for xml_id in allowed_groups):
            raise AccessError(
                _("Bạn cần quyền CSKH (Live Chat), Sales hoặc BTC Sự kiện để thực hiện phân tích cảm xúc.")
            )

    def _cdpy_get_ai_client(self):
        return self.env["cdpy.ai.client"] if "cdpy.ai.client" in self.env else None

    def _cdpy_collect_batch_conversation_data(self, channels):
        """Batch-fetch messages, ratings, and linked CRM leads to avoid N+1 queries (AGENTS.md §6.6)."""
        channel_ids = channels.ids
        if not channel_ids:
            return {}, {}, {}

        # 1. Batch messages across all channels
        messages = self.env["mail.message"].sudo().search(
            [
                ("model", "=", "discuss.channel"),
                ("res_id", "in", channel_ids),
                ("message_type", "=", "comment"),
            ],
            order="id asc",
        )
        bot_partner = self.env.ref("base.partner_root", raise_if_not_found=False)
        operator_by_channel = {ch.id: ch.sudo().livechat_operator_id for ch in channels}

        turns_by_channel = {cid: [] for cid in channel_ids}
        for msg in messages:
            plain = " ".join(html2plaintext(msg.body or "").split())
            clean = redact_pii(plain)
            if not clean:
                continue
            cid = msg.res_id
            op_partner = operator_by_channel.get(cid)
            is_bot = bool(bot_partner and msg.author_id == bot_partner)
            is_staff = bool(op_partner and msg.author_id == op_partner and not msg.author_guest_id)
            role = "assistant" if (is_bot or is_staff) else "user"
            turns_by_channel[cid].append({"role": role, "content": clean})

        # 2. Batch ratings across all channels
        ratings = self.env["rating.rating"].sudo().search(
            [
                ("res_model", "=", "discuss.channel"),
                ("res_id", "in", channel_ids),
                ("consumed", "=", True),
                ("rating", ">", 0),
            ],
            order="write_date desc, id desc",
        )
        rating_by_channel = {}
        for rt in ratings:
            if rt.res_id not in rating_by_channel:
                rating_by_channel[rt.res_id] = {
                    "rating": float(rt.rating or 0.0),
                    "feedback": rt.feedback or "",
                }

        # 3. Batch linked CRM leads (both channel.cdpy_lead_id and lead.cdpy_livechat_channel_id)
        leads_by_channel = {cid: self.env["crm.lead"] for cid in channel_ids}
        for ch in channels:
            lead = ch.sudo().cdpy_lead_id
            if lead:
                leads_by_channel[ch.id] |= lead
        linked_leads = self.env["crm.lead"].sudo().search(
            [("cdpy_livechat_channel_id", "in", channel_ids)]
        )
        for lead in linked_leads:
            cid = lead.cdpy_livechat_channel_id.id
            if cid in leads_by_channel:
                leads_by_channel[cid] |= lead

        return turns_by_channel, rating_by_channel, leads_by_channel

    def _cdpy_sync_summary_to_leads(self, channel, leads, sentiment_label, summary_text, *, use_sudo=False):
        if not leads:
            return
        target_leads = leads.sudo() if use_sudo else leads
        vals = {
            "cdpy_ai_chat_summary": summary_text,
            "cdpy_sentiment_label": sentiment_label,
        }
        leads_missing_link = target_leads.filtered(lambda l: not l.cdpy_livechat_channel_id)
        leads_with_link = target_leads - leads_missing_link
        if leads_with_link:
            leads_with_link.with_context(cdpy_syncing_sentiment=True).write(vals)
        if leads_missing_link:
            leads_missing_link.with_context(cdpy_syncing_sentiment=True).write(
                {**vals, "cdpy_livechat_channel_id": channel.id}
            )

    def _cdpy_run_sentiment_analysis(
        self,
        *,
        allow_ai=True,
        use_sudo=False,
        override_negative_rating=False,
        override_feedback="",
        post_internal_note=False,
        from_cron=False,
        mark_pending=False,
    ):
        """Core batch sentiment analysis with Hybrid Few-shot RAG & PII-safe fallback (FR-07, BR-03, BR-05)."""
        if not self:
            return {}
        target_channels = self.sudo() if use_sudo else self
        turns_by_ch, rating_by_ch, leads_by_ch = self._cdpy_collect_batch_conversation_data(target_channels)
        ai_client = self._cdpy_get_ai_client() if allow_ai else None
        exemplars = (
            self.env["cdpy.sentiment.exemplar"]._cdpy_get_active_exemplars_payload()
            if "cdpy.sentiment.exemplar" in self.env
            else []
        )
        as_of_str = fields.Datetime.to_string(fields.Datetime.now())
        results = {}

        for ch in target_channels:
            ch_sudo = ch.sudo()
            raw_turns = turns_by_ch.get(ch.id, [])
            clean_turns = sanitize_history_turns(raw_turns, max_turns=MAX_HISTORY_TURNS)

            rating_info = rating_by_ch.get(ch.id) or {}
            rating_val = rating_info.get("rating") or float(getattr(ch_sudo, "rating_last_value", 0.0) or 0.0)
            has_negative_rating = bool(
                override_negative_rating or (0.0 < rating_val <= NEGATIVE_RATING_THRESHOLD)
            )
            rating_feedback = (
                override_feedback
                or rating_info.get("feedback")
                or (getattr(ch_sudo, "rating_last_feedback", "") or "")
            )
            handoff_reason = ch_sudo.cdpy_handoff_reason or None
            event_rec = ch_sudo.cdpy_event_id
            event_id = event_rec.id if event_rec else None
            event_name = event_rec.name if event_rec else ""

            visitor_query = " ".join(
                [t["content"] for t in clean_turns if t["role"] == "user"]
                + ([redact_pii(rating_feedback)] if rating_feedback else [])
            ).strip()
            rag_examples = retrieve_hybrid_exemplars(
                visitor_query,
                exemplars=exemplars,
                top_k=3,
                max_anchors=2,
                redact_fn=redact_pii,
            )

            used_fallback = False
            fallback_reason = None
            raw_data = None

            if allow_ai and ai_client is not None and hasattr(ai_client, "generate_structured"):
                trusted_context = {
                    "channel_id": ch.id,
                    "event_id": event_id,
                    "event_name": event_name,
                    "ai_mode": ch_sudo.cdpy_ai_mode,
                    "handoff_reason": handoff_reason,
                    "has_negative_rating": has_negative_rating,
                    "rating_value": rating_val if rating_val > 0 else None,
                    "turn_count": len(clean_turns),
                }
                payload = build_sentiment_ai_request(
                    trace_id=str(uuid.uuid4()),
                    trusted_context=trusted_context,
                    history_window=clean_turns,
                    rating_feedback=rating_feedback,
                    has_negative_rating=has_negative_rating,
                    handoff_reason=handoff_reason,
                    reference_examples=rag_examples,
                )
                session_key = f"sentiment-{ch_sudo.uuid or ch.id}"
                try:
                    ai_res = ai_client.generate_structured(payload, session_key=session_key)
                except Exception:
                    ai_res = None
                    used_fallback = True
                    fallback_reason = "ai_client_exception"

                if not used_fallback:
                    if (
                        isinstance(ai_res, dict)
                        and ai_res.get("status") == "success"
                        and not ai_res.get("fallback_required")
                        and isinstance(ai_res.get("structured_data"), dict)
                    ):
                        raw_data = ai_res["structured_data"]
                    else:
                        used_fallback = True
                        fallback_reason = (
                            (ai_res or {}).get("status", "api_error")
                            if isinstance(ai_res, dict)
                            else "invalid_response"
                        )
            else:
                used_fallback = True
                fallback_reason = "auto_local_fallback" if not allow_ai else "ai_client_unavailable"

            if raw_data is None:
                raw_data = analyze_sentiment_fallback(
                    clean_turns,
                    has_negative_rating=has_negative_rating,
                    rating_feedback=rating_feedback,
                    handoff_reason=handoff_reason,
                    exemplars=exemplars,
                )

            normalized = normalize_sentiment_data(
                raw_data,
                has_negative_rating=has_negative_rating,
                handoff_reason=handoff_reason,
            )
            summary_text = format_sentiment_summary(
                normalized,
                event_name=event_name,
                has_negative_rating=has_negative_rating,
                rating_feedback=rating_feedback,
                used_fallback=used_fallback,
                fallback_reason=fallback_reason,
                as_of_str=as_of_str,
                rag_count=len(rag_examples),
            )

            # Determine queue/retry state cleanly
            if from_cron:
                if not used_fallback:
                    next_pending = False
                    next_retry = 0
                elif fallback_reason in _RETRYABLE_FALLBACK_REASONS:
                    next_retry = (ch_sudo.cdpy_sentiment_retry_count or 0) + 1
                    next_pending = next_retry <= MAX_SENTIMENT_CRON_RETRIES
                else:
                    # Non-retryable (e.g., AI_CHATBOT_ENABLED=false) -> stop retrying
                    next_pending = False
                    next_retry = ch_sudo.cdpy_sentiment_retry_count or 0
            elif mark_pending:
                next_pending = True
                next_retry = 0
            else:
                next_pending = False
                next_retry = 0

            ch_sudo.with_context(cdpy_syncing_sentiment=True).write(
                {
                    "cdpy_sentiment_label": normalized["sentiment_label"],
                    "cdpy_ai_conversation_summary": summary_text,
                    "cdpy_sentiment_pending": next_pending,
                    "cdpy_sentiment_retry_count": next_retry,
                    "cdpy_sentiment_source": "fallback_rag" if used_fallback else "ai_rag",
                }
            )

            linked_leads = leads_by_ch.get(ch.id, self.env["crm.lead"])
            self._cdpy_sync_summary_to_leads(
                ch,
                linked_leads,
                normalized["sentiment_label"],
                summary_text,
                use_sudo=True,
            )

            if post_internal_note:
                label_text = SENTIMENT_LABELS_VI.get(normalized["sentiment_label"], "Trung tính")
                escaped_summary = Markup("<br/>").join(escape(line) for line in summary_text.splitlines())
                body = Markup(
                    "<p><strong>[CD-PY Phân tích cảm xúc: %s]</strong></p><p>%s</p>"
                ) % (label_text, escaped_summary)
                ch_sudo.message_post(
                    body=body,
                    message_type="notification",
                    subtype_xmlid="mail.mt_note",
                )

            results[ch.id] = {
                "sentiment_label": normalized["sentiment_label"],
                "summary": summary_text,
                "structured_data": normalized,
                "fallback": used_fallback,
                "fallback_reason": fallback_reason,
                "synced_lead_ids": linked_leads.ids,
                "rag_examples_used": len(rag_examples),
                "pending": next_pending,
                "retry_count": next_retry,
            }
        return results

    def action_cdpy_analyze_sentiment(self):
        """Manual trigger for CSKH/Sales/Event staff to run AI + Hybrid RAG sentiment analysis (FR-07)."""
        self._check_cdpy_sentiment_staff_access()
        return self._cdpy_run_sentiment_analysis(
            allow_ai=True,
            use_sudo=False,
            post_internal_note=True,
            from_cron=False,
            mark_pending=False,
        )

    @api.model
    def _cron_cdpy_process_pending_sentiment(self, limit=10):
        """Background ir.cron worker: analyze pending livechat sessions with Gemini + Hybrid RAG (batch <= 10)."""
        batch_limit = max(1, min(int(limit or 10), 25))
        candidates = self.sudo().search(
            [
                ("channel_type", "=", "livechat"),
                ("cdpy_sentiment_pending", "=", True),
            ],
            order="write_date desc, id desc",
            limit=batch_limit * 3,
        )
        if not candidates:
            return {}

        # Prioritize negative-rated or handed-off sessions first before general sessions
        prioritized = sorted(
            candidates,
            key=lambda c: (
                0 if (c.cdpy_sentiment_label == "negative" or c.cdpy_ai_mode == "handed_off") else 1,
                c.cdpy_sentiment_retry_count or 0,
                -c.id,
            ),
        )[:batch_limit]
        batch_records = self.sudo().browse([c.id for c in prioritized])
        return batch_records.with_context(cdpy_in_auto_sentiment=True)._cdpy_run_sentiment_analysis(
            allow_ai=True,
            use_sudo=True,
            post_internal_note=False,
            from_cron=True,
        )

    @api.model_create_multi
    def create(self, vals_list):
        channels = super().create(vals_list)
        if not self.env.context.get("cdpy_syncing_sentiment"):
            for ch in channels:
                lead = ch.sudo().cdpy_lead_id
                if lead and not lead.cdpy_livechat_channel_id:
                    sync_vals = {"cdpy_livechat_channel_id": ch.id}
                    if ch.sudo().cdpy_ai_conversation_summary:
                        sync_vals["cdpy_ai_chat_summary"] = ch.sudo().cdpy_ai_conversation_summary
                        sync_vals["cdpy_sentiment_label"] = ch.sudo().cdpy_sentiment_label
                    lead.sudo().with_context(cdpy_syncing_sentiment=True).write(sync_vals)
        return channels

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get("cdpy_syncing_sentiment") and "cdpy_lead_id" in vals and vals.get("cdpy_lead_id"):
            for ch in self:
                lead = ch.sudo().cdpy_lead_id
                if lead and not lead.cdpy_livechat_channel_id:
                    sync_vals = {"cdpy_livechat_channel_id": ch.id}
                    if ch.sudo().cdpy_ai_conversation_summary:
                        sync_vals["cdpy_ai_chat_summary"] = ch.sudo().cdpy_ai_conversation_summary
                        sync_vals["cdpy_sentiment_label"] = ch.sudo().cdpy_sentiment_label
                    lead.sudo().with_context(cdpy_syncing_sentiment=True).write(sync_vals)
        return res

    def _cdpy_record_chat_turn(
        self,
        user_message,
        reply_text=None,
        *,
        expected_channel_uuid=None,
        post_assistant=True,
    ):
        """Queue every new visitor turn for background AI+RAG cron; run immediate local RAG on urgent cues."""
        res = super()._cdpy_record_chat_turn(
            user_message,
            reply_text=reply_text,
            expected_channel_uuid=expected_channel_uuid,
            post_assistant=post_assistant,
        )
        if user_message and not self.env.context.get("cdpy_in_auto_sentiment"):
            ch_sudo = self.sudo()
            is_urgent = (
                ch_sudo.cdpy_handoff_reason == "complaint"
                or ch_sudo.cdpy_sentiment_label == "negative"
                or has_negative_signal(user_message)
            )
            if is_urgent:
                try:
                    self.with_context(cdpy_in_auto_sentiment=True)._cdpy_run_sentiment_analysis(
                        allow_ai=False,
                        use_sudo=True,
                        post_internal_note=False,
                        mark_pending=True,
                    )
                except Exception:
                    _logger.warning(
                        "CD-PY auto sentiment after _cdpy_record_chat_turn failed safely for channel %s",
                        self.ids,
                        exc_info=True,
                    )
            else:
                try:
                    ch_sudo.with_context(cdpy_syncing_sentiment=True).write(
                        {
                            "cdpy_sentiment_pending": True,
                            "cdpy_sentiment_retry_count": 0,
                        }
                    )
                except Exception:
                    _logger.warning(
                        "CD-PY failed to queue channel %s for background RAG sentiment",
                        self.ids,
                        exc_info=True,
                    )
        return res

    def cdpy_trigger_handover(self, reason="customer_request", expected_channel_uuid=None, note=None):
        """Auto-flag negative sentiment & queue for background AI+RAG on complaint handover without HTTP lag."""
        res = super().cdpy_trigger_handover(
            reason=reason,
            expected_channel_uuid=expected_channel_uuid,
            note=note,
        )
        if (
            res.get("cdpy_handoff_reason") == "complaint"
            and not self.env.context.get("cdpy_in_auto_sentiment")
        ):
            try:
                self.with_context(cdpy_in_auto_sentiment=True)._cdpy_run_sentiment_analysis(
                    allow_ai=False,
                    use_sudo=True,
                    post_internal_note=False,
                    mark_pending=True,
                )
            except Exception:
                _logger.warning("CD-PY auto sentiment on handover failed safely for channel %s", self.ids, exc_info=True)
        return res

    def rating_apply(self, rate, token=None, rating=None, feedback=None, subtype_xmlid=None, notify_delay_send=False):
        """Auto-analyze on low rating (<= 2) and queue all rated channels for AI+RAG review."""
        res = super().rating_apply(
            rate,
            token=token,
            rating=rating,
            feedback=feedback,
            subtype_xmlid=subtype_xmlid,
            notify_delay_send=notify_delay_send,
        )
        try:
            rate_val = float(rate) if rate is not None else 0.0
        except (TypeError, ValueError):
            rate_val = 0.0
        if 0.0 < rate_val <= NEGATIVE_RATING_THRESHOLD and not self.env.context.get("cdpy_in_auto_sentiment"):
            allow_ai = bool(not self.env.user._is_public() and self.env.user.has_group("base.group_user"))
            try:
                self.with_context(cdpy_in_auto_sentiment=True)._cdpy_run_sentiment_analysis(
                    allow_ai=allow_ai,
                    use_sudo=True,
                    override_negative_rating=True,
                    override_feedback=feedback or "",
                    post_internal_note=False,
                    mark_pending=not allow_ai,
                )
            except Exception:
                _logger.warning("CD-PY auto sentiment on rating_apply failed safely for channel %s", self.ids, exc_info=True)
        elif rate_val > NEGATIVE_RATING_THRESHOLD and not self.env.context.get("cdpy_in_auto_sentiment"):
            self.sudo().with_context(cdpy_syncing_sentiment=True).write(
                {"cdpy_sentiment_pending": True, "cdpy_sentiment_retry_count": 0}
            )
        return res


class RatingRatingSentiment(models.Model):
    _inherit = "rating.rating"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._cdpy_trigger_channel_negative_sentiment()
        return records

    def write(self, vals):
        res = super().write(vals)
        if any(k in vals for k in ("rating", "consumed", "feedback")):
            self._cdpy_trigger_channel_negative_sentiment()
        return res

    def _cdpy_trigger_channel_negative_sentiment(self):
        if self.env.context.get("cdpy_in_auto_sentiment"):
            return
        channel_ratings = self.sudo().filtered(
            lambda r: r.res_model == "discuss.channel"
            and r.res_id
            and r.consumed
            and float(r.rating or 0.0) > 0.0
        )
        if not channel_ratings:
            return
        neg_ratings = channel_ratings.filtered(lambda r: float(r.rating or 0.0) <= NEGATIVE_RATING_THRESHOLD)
        other_ratings = channel_ratings - neg_ratings

        if neg_ratings:
            channel_ids = list({r.res_id for r in neg_ratings})
            channels = self.env["discuss.channel"].sudo().browse(channel_ids).exists()
            if channels:
                allow_ai = bool(not self.env.user._is_public() and self.env.user.has_group("base.group_user"))
                try:
                    channels.with_context(cdpy_in_auto_sentiment=True)._cdpy_run_sentiment_analysis(
                        allow_ai=allow_ai,
                        use_sudo=True,
                        override_negative_rating=True,
                        post_internal_note=False,
                        mark_pending=not allow_ai,
                    )
                except Exception:
                    _logger.warning(
                        "CD-PY auto sentiment from rating.rating failed safely for channels %s",
                        channel_ids,
                        exc_info=True,
                    )

        if other_ratings:
            other_ids = list({r.res_id for r in other_ratings} - {r.res_id for r in neg_ratings})
            if other_ids:
                other_channels = self.env["discuss.channel"].sudo().browse(other_ids).exists()
                if other_channels:
                    other_channels.with_context(cdpy_syncing_sentiment=True).write(
                        {"cdpy_sentiment_pending": True, "cdpy_sentiment_retry_count": 0}
                    )
