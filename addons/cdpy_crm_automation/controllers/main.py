from werkzeug.exceptions import BadRequest, Forbidden, NotFound

from odoo import http
from odoo.addons.mail.tools.discuss import add_guest_to_context
from odoo.exceptions import AccessError
from odoo.http import request

from ..services.sentiment_analysis import NEGATIVE_RATING_THRESHOLD, redact_pii

_ALLOWED_RATINGS = {1, 3, 5}


class CdpyCrmSentimentController(http.Controller):

    def _find_public_livechat_channel(self, channel_uuid):
        if not channel_uuid:
            raise Forbidden()
        channel = request.env["discuss.channel"].sudo().search(
            [("uuid", "=", str(channel_uuid)), ("channel_type", "=", "livechat")],
            limit=1,
        )
        if not channel:
            raise NotFound()
        return channel

    @http.route("/cdpy_crm_automation/rate", methods=["POST"], type="jsonrpc", auth="public")
    @add_guest_to_context
    def cdpy_rate_livechat_route(self, channel_uuid, rating, feedback=""):
        """Allow verified /event chatbox visitor to submit a 1/3/5 rating (☹️/😐/😊) safely (FR-07, RBAC-03)."""
        channel = self._find_public_livechat_channel(channel_uuid)
        try:
            channel.with_env(request.env)._check_cdpy_visitor_access(
                expected_channel_uuid=channel_uuid,
            )
        except AccessError as exc:
            raise Forbidden() from exc

        try:
            rating_val = int(rating)
        except (TypeError, ValueError) as exc:
            raise BadRequest("Invalid rating value.") from exc
        if rating_val not in _ALLOWED_RATINGS:
            raise BadRequest("Rating must be one of 1, 3, or 5.")

        clean_feedback = " ".join(redact_pii(feedback or "").split())[:500]
        partner, _guest = request.env["res.partner"]._get_current_persona()
        channel_sudo = channel.sudo()
        operator_partner = channel_sudo.livechat_operator_id

        # Create consumed rating.rating record; RatingRatingSentiment hook auto-analyzes when rating <= 2 (☹️).
        request.env["rating.rating"].sudo().create(
            {
                "res_model_id": request.env["ir.model"].sudo()._get_id("discuss.channel"),
                "res_id": channel.id,
                "rating": float(rating_val),
                "consumed": True,
                "feedback": clean_feedback or False,
                "partner_id": partner.id if partner else False,
                "rated_partner_id": operator_partner.id if operator_partner else False,
            }
        )

        # For neutral/positive ratings, keep tentative label in sync locally AND queue for background AI+RAG
        # review so sarcasm or hidden complaints in chat text are still caught (A3 rule).
        if rating_val > NEGATIVE_RATING_THRESHOLD:
            update_vals = {
                "cdpy_sentiment_pending": True,
                "cdpy_sentiment_retry_count": 0,
            }
            if channel_sudo.cdpy_sentiment_label != "negative":
                update_vals["cdpy_sentiment_label"] = "positive" if rating_val >= 5 else "neutral"
            channel_sudo.with_context(cdpy_syncing_sentiment=True).write(update_vals)

        if rating_val <= NEGATIVE_RATING_THRESHOLD:
            reply_msg = (
                "Rất tiếc vì trải nghiệm chưa như mong đợi. Đánh giá ☹️ của bạn đã được ghi nhận "
                "và ưu tiên chuyển tới bộ phận CSKH/Sales để xử lý."
            )
        elif rating_val >= 5:
            reply_msg = "Cảm ơn bạn đã đánh giá tích cực (😊)!"
        else:
            reply_msg = "Cảm ơn bạn đã gửi đánh giá (😐)."

        return {
            "ok": True,
            "rating": rating_val,
            "message": reply_msg,
        }
