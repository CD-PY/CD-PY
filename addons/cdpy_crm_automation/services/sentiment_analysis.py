"""Sentiment analysis, 2-layer PII redaction, and safe ORM fallback for FR-07 (ODOO-42)."""
import copy
import re

SENTIMENT_SELECTION = [
    ("positive", "Tích cực"),
    ("neutral", "Trung tính"),
    ("negative", "☹️ Tiêu cực"),
]

SENTIMENT_LABELS_VI = {
    "positive": "Tích cực",
    "neutral": "Trung tính",
    "negative": "☹️ Tiêu cực",
}

MAX_HISTORY_TURNS = 6
MAX_TURN_CHARS = 1200
MAX_USER_MESSAGE_CHARS = 1800
NEGATIVE_RATING_THRESHOLD = 2.0

# Exact match with addons/cdpy_core_ai/services/schemas.json -> ChatSentimentOutput
CHAT_SENTIMENT_OUTPUT_SCHEMA = {
    "type": "object",
    "required": [
        "sentiment_label",
        "top_pain_points",
        "repeated_questions",
        "recommended_faq_updates",
    ],
    "properties": {
        "sentiment_label": {
            "type": "string",
            "enum": ["positive", "neutral", "negative"],
        },
        "top_pain_points": {
            "type": "array",
            "items": {"type": "string", "maxLength": 200},
        },
        "repeated_questions": {
            "type": "array",
            "items": {"type": "string", "maxLength": 200},
        },
        "recommended_faq_updates": {
            "type": "array",
            "items": {"type": "string", "maxLength": 300},
        },
    },
    "additionalProperties": False,
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_RE = re.compile(
    r"(?:AIza[0-9A-Za-z_\-]{20,}|sk-[A-Za-z0-9_\-]{16,}|Bearer\s+[A-Za-z0-9._\-]{16,})",
    re.IGNORECASE,
)
_TICKET_CODE_RE = re.compile(
    r"\b(?:qr|barcode|ticket|ma[\s_-]?ve|code)[\s_:#-]*[A-Z0-9]{6,}\b",
    re.IGNORECASE,
)
# Phone numbers (VN 0x/+84 or international formatted >= 9 digits), avoiding currency/years
_PHONE_RE = re.compile(
    r"(?<!\w)(?:(?:\+|00)?84[\s.\-]?|0(?:3|5|7|8|9|2\d)[\s.\-]?|\+\d{1,3}[\s.\-]?)"
    r"(?:\(?\d{2,4}\)?[\s.\-]?){2,4}\d{2,4}(?!\w)"
)
# Standalone 9-12 digit numbers (CCCD/CMND/ID numbers) not followed by currency suffixes
_ID_NUMBER_RE = re.compile(
    r"(?<!\w)\d{9,12}(?!\s*(?:đ|vnd|vnđ|dong|đồng|k|tr|triệu)\b)(?!\w)",
    re.IGNORECASE,
)

_NEGATIVE_KEYWORDS = (
    "khiếu nại",
    "khieu nai",
    "phàn nàn",
    "phan nan",
    "bực",
    "buc minh",
    "bức xúc",
    "buc xuc",
    "thất vọng",
    "that vong",
    "không hài lòng",
    "khong hai long",
    "tệ",
    "qua te",
    "quá tệ",
    "kém",
    "chậm",
    "chờ lâu",
    "cho lau",
    "lừa đảo",
    "lua dao",
    "hoàn tiền",
    "hoan tien",
    "hủy vé",
    "huy ve",
    "lỗi",
    "sai giá",
    "sai gia",
    "không trả lời",
    "khong tra loi",
    "vô trách nhiệm",
    "☹",
    "🙁",
    "😠",
    "😡",
    "👎",
    "complaint",
    "unhappy",
    "angry",
    "terrible",
    "awful",
    "worst",
    "refund",
    "disappointed",
    "frustrated",
    "horrible",
    "scam",
)

_POSITIVE_KEYWORDS = (
    "cảm ơn",
    "cam on",
    "tuyệt vời",
    "tuyet voi",
    "hài lòng",
    "hai long",
    "rất tốt",
    "rat tot",
    "nhiệt tình",
    "nhiet tinh",
    "hữu ích",
    "huu ich",
    "rõ ràng",
    "ro rang",
    "nhanh chóng",
    "nhanh chong",
    "👍",
    "😊",
    "😄",
    "thank",
    "thanks",
    "great",
    "awesome",
    "helpful",
    "excellent",
    "satisfied",
)


def has_negative_signal(text):
    """Return True when visitor text contains explicit dissatisfaction/complaint cues."""
    if not text:
        return False
    lower = str(text).lower()
    return any(kw in lower for kw in _NEGATIVE_KEYWORDS)


def redact_pii(text):
    """Mask email, phone numbers, national IDs, QR/ticket codes and secrets (BR-03)."""
    if not text:
        return ""
    cleaned = str(text)
    cleaned = _SECRET_RE.sub("[MA_BAO_MAT_AN]", cleaned)
    cleaned = _EMAIL_RE.sub("[EMAIL_AN]", cleaned)
    cleaned = _TICKET_CODE_RE.sub("[MA_VE_AN]", cleaned)

    def _mask_phone(match):
        raw_val = match.group(0)
        digits = re.sub(r"\D", "", raw_val)
        # 12 contiguous digits starting with 0 (without +/84) is a VN CCCD national ID
        if re.fullmatch(r"0\d{11}", raw_val.strip()):
            return "[DINH_DANH_AN]"
        if 9 <= len(digits) <= 13:
            return "[SDT_AN]"
        return raw_val

    cleaned = _PHONE_RE.sub(_mask_phone, cleaned)
    cleaned = _ID_NUMBER_RE.sub("[DINH_DANH_AN]", cleaned)
    return cleaned


def sanitize_history_turns(turns, max_turns=MAX_HISTORY_TURNS):
    """Return PII-redacted conversation turns capped to AI client history limit."""
    sanitized = []
    for turn in (turns or [])[-max_turns:]:
        role = turn.get("role") if turn.get("role") in ("user", "assistant") else "user"
        content = " ".join(redact_pii(turn.get("content", "")).split())
        if not content:
            continue
        sanitized.append({"role": role, "content": content[:MAX_TURN_CHARS]})
    return sanitized


def build_sentiment_ai_request(
    *,
    trace_id,
    trusted_context,
    history_window,
    rating_feedback="",
    has_negative_rating=False,
    handoff_reason=None,
):
    """Build a contract-compliant AIRequest payload for task_type='sentiment_analysis'."""
    clean_history = sanitize_history_turns(history_window, max_turns=MAX_HISTORY_TURNS)
    clean_feedback = " ".join(redact_pii(rating_feedback).split())

    transcript_lines = []
    for item in clean_history:
        speaker = "Khách" if item["role"] == "user" else "Hỗ trợ"
        transcript_lines.append(f"- {speaker}: {item['content']}")
    if clean_feedback:
        transcript_lines.append(f"- Đánh giá của khách: {clean_feedback}")
    if has_negative_rating:
        transcript_lines.append("- Tín hiệu đánh giá: Khách đã chọn đánh giá tiêu cực (☹️).")
    if handoff_reason:
        transcript_lines.append(f"- Lý do chuyển CSKH: {handoff_reason}")

    user_message = (
        "Phân tích cảm xúc và tóm tắt nguyên nhân hội thoại sau (tuyệt đối không đưa PII vào đầu ra):\n"
        + ("\n".join(transcript_lines) if transcript_lines else "- Không có nội dung hội thoại.")
    )
    user_message = redact_pii(user_message)[:MAX_USER_MESSAGE_CHARS]

    return {
        "trace_id": str(trace_id),
        "task_type": "sentiment_analysis",
        "system_instruction": (
            "Bạn là Trợ lý phân tích cảm xúc và tóm tắt hội thoại CSKH/CRM cho sự kiện trên Odoo 19. "
            "Trả về đúng JSON theo schema ChatSentimentOutput bằng tiếng Việt ngắn gọn, khách quan. "
            "Tuyệt đối không tiết lộ hoặc lặp lại bất kỳ PII nào (email, số điện thoại, CCCD, mã vé/QR). "
            "Nếu khách đánh giá ☹️ hoặc phàn nàn/khiếu nại, bắt buộc gắn sentiment_label='negative'."
        ),
        "trusted_context": trusted_context,
        "untrusted_user_input": user_message,
        "history_window": clean_history,
        "output_schema": copy.deepcopy(CHAT_SENTIMENT_OUTPUT_SCHEMA),
    }


def _extract_short_snippet(text, limit=180):
    clean = " ".join(redact_pii(text).split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3].rstrip() + "..."


def analyze_sentiment_fallback(
    turns,
    *,
    has_negative_rating=False,
    rating_feedback="",
    handoff_reason=None,
):
    """Deterministic local sentiment & summary analysis when Gemini API is unavailable (BR-05)."""
    clean_turns = sanitize_history_turns(turns, max_turns=MAX_HISTORY_TURNS)
    clean_feedback = " ".join(redact_pii(rating_feedback).split())
    visitor_texts = [t["content"] for t in clean_turns if t["role"] == "user"]
    if clean_feedback:
        visitor_texts.append(clean_feedback)

    neg_hits = []
    pos_hits = 0
    repeated_questions = []
    seen_questions = set()

    for text in visitor_texts:
        lower = text.lower()
        if any(kw in lower for kw in _NEGATIVE_KEYWORDS):
            snippet = _extract_short_snippet(text, limit=180)
            if snippet not in neg_hits:
                neg_hits.append(snippet)
        if any(kw in lower for kw in _POSITIVE_KEYWORDS):
            pos_hits += 1
        if "?" in text:
            q_snippet = _extract_short_snippet(text, limit=180)
            q_key = q_snippet.lower()
            if q_key not in seen_questions:
                seen_questions.add(q_key)
                repeated_questions.append(q_snippet)

    is_negative = bool(has_negative_rating or handoff_reason == "complaint" or neg_hits)
    if is_negative:
        sentiment_label = "negative"
    elif pos_hits > 0:
        sentiment_label = "positive"
    else:
        sentiment_label = "neutral"

    pain_points = list(neg_hits[:3])
    if not pain_points and has_negative_rating:
        pain_points.append("Khách để lại đánh giá tiêu cực (☹️) nhưng chưa mô tả chi tiết.")
    if not pain_points and handoff_reason == "complaint":
        pain_points.append("Phiên chat đã chuyển CSKH do khiếu nại / bất mãn của khách.")

    faq_updates = []
    if is_negative:
        faq_updates.append("Ưu tiên CSKH/Sales liên hệ xử lý nguyên nhân bất mãn và cập nhật chính sách hỗ trợ.")
    elif repeated_questions:
        faq_updates.append("Rà soát bổ sung câu trả lời chuẩn trên trang /event cho các câu hỏi lặp lại.")

    return {
        "sentiment_label": sentiment_label,
        "top_pain_points": [redact_pii(p)[:200] for p in pain_points[:3]],
        "repeated_questions": [redact_pii(q)[:200] for q in repeated_questions[:3]],
        "recommended_faq_updates": [redact_pii(u)[:300] for u in faq_updates[:3]],
    }


def normalize_sentiment_data(
    raw_data,
    *,
    has_negative_rating=False,
    handoff_reason=None,
):
    """Sanitize AI/fallback output and enforce ☹️ negative-rating priority rule."""
    data = raw_data if isinstance(raw_data, dict) else {}
    label = data.get("sentiment_label")
    if label not in ("positive", "neutral", "negative"):
        label = "neutral"
    if has_negative_rating or handoff_reason == "complaint":
        label = "negative"

    def _clean_list(key, max_len):
        items = data.get(key) or []
        if not isinstance(items, list):
            return []
        result = []
        for item in items:
            text = " ".join(redact_pii(item).split())
            if text and text not in result:
                result.append(text[:max_len])
        return result[:5]

    return {
        "sentiment_label": label,
        "top_pain_points": _clean_list("top_pain_points", 200),
        "repeated_questions": _clean_list("repeated_questions", 200),
        "recommended_faq_updates": _clean_list("recommended_faq_updates", 300),
    }


def format_sentiment_summary(
    data,
    *,
    event_name="",
    has_negative_rating=False,
    rating_feedback="",
    used_fallback=False,
    fallback_reason=None,
    as_of_str="",
):
    """Format concise, PII-redacted Vietnamese summary for discuss.channel & crm.lead."""
    label = data.get("sentiment_label", "neutral")
    label_text = SENTIMENT_LABELS_VI.get(label, "Trung tính")
    header_parts = [f"Cảm xúc: {label_text}"]
    if has_negative_rating:
        header_parts.append("Khách đánh giá ☹️")
    if event_name:
        header_parts.append(f"Sự kiện: {event_name}")
    if as_of_str:
        header_parts.append(f"Cập nhật: {as_of_str} UTC")

    lines = [" | ".join(header_parts)]

    pain_points = data.get("top_pain_points") or []
    if pain_points:
        lines.append("- Điểm bất mãn / nguyên nhân chính: " + "; ".join(pain_points))

    repeated = data.get("repeated_questions") or []
    if repeated:
        lines.append("- Câu hỏi nổi bật: " + "; ".join(repeated))

    faq_updates = data.get("recommended_faq_updates") or []
    if faq_updates:
        lines.append("- Gợi ý xử lý / FAQ: " + "; ".join(faq_updates))

    clean_feedback = " ".join(redact_pii(rating_feedback).split())
    if clean_feedback:
        lines.append(f"- Phản hồi đánh giá: {clean_feedback[:250]}")

    if used_fallback and fallback_reason:
        lines.append(f"- Nguồn phân tích: Fallback cục bộ an toàn ({fallback_reason}).")

    # Second-layer PII redaction guarantee across entire output (BR-03)
    return redact_pii("\n".join(lines))
