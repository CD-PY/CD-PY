"""Sentiment analysis, 2-layer PII redaction (A1-A5 hardened), Hybrid RAG payload & fallback (ODOO-42)."""
import copy
import re

from .sentiment_rag import (
    retrieve_hybrid_exemplars,
    strip_vietnamese_accents,
    vote_sentiment_from_exemplars,
)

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

SENTIMENT_SOURCE_SELECTION = [
    ("ai_rag", "Gemini AI + RAG"),
    ("fallback_rag", "Fallback cục bộ + RAG"),
]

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
# A1 + A5: Match accented ('mã vé') and unaccented ('ma ve'), and require >= 1 digit in the code
# so ordinary words like 'ticket online' are never falsely masked.
_TICKET_CODE_RE = re.compile(
    r"(?<!\w)(?:qr|barcode|ticket|mã[\s_-]?vé|ma[\s_-]?ve|code)[\s_:#-]*(?=[A-Z0-9_-]*\d)[A-Z0-9_-]{6,}(?!\w)",
    re.IGNORECASE,
)
# A3: Support parenthesized VN/international area/mobile prefixes like '(091) 234 5678', '(028) 3822 1234', '(+84) 912 345 678'
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\(\s*(?:(?:\+|00)?84|0(?:3|5|7|8|9)\d?|02\d{1,2}|\+\d{1,3})\s*\)|(?:(?:\+|00)?84|0(?:3|5|7|8|9)|02\d|\+\d{1,3}))"
    r"(?:[\s.\-]?\(?\d{2,4}\)?){2,4}(?!\w)"
)
# A2 + A4: Match contiguous or space/hyphen-grouped 9-digit (CMND) and 12-digit (CCCD) ID numbers;
# currency context and round million amounts are filtered in _mask_id_number.
_ID_GROUPED_RE = re.compile(
    r"(?<!\w)(?:\d{12}|\d{3}[\s\-]\d{3}[\s\-]\d{3}[\s\-]\d{3}|\d{4}[\s\-]\d{4}[\s\-]\d{4}|\d{3}[\s\-]\d{3}[\s\-]\d{6}"
    r"|\d{9}|\d{3}[\s\-]\d{3}[\s\-]\d{3})(?!\w)"
)
_CURRENCY_SUFFIX_RE = re.compile(r"^\s*(?:đ|vnd|vnđ|dong|đồng|k|tr|triệu|trieu|usd|\$)\b", re.IGNORECASE)
_CURRENCY_PREFIX_RE = re.compile(
    r"(?:giá|gia|phí|phi|tiền|tien|tổng|tong|khoảng|khoang|từ|tu|chỉ|chi|mất|mat|trả|tra|price|cost|fee|total|vnd|vnđ)\s*[:\-]?\s*$",
    re.IGNORECASE,
)
_EXPLICIT_ID_PREFIX_RE = re.compile(
    r"(?:cccd|cmnd|căn\s*cước|can\s*cuoc|chứng\s*minh|chung\s*minh|định\s*danh|dinh\s*danh|id\s*number|số\s*id|so\s*id)\s*[:#\-]?\s*$",
    re.IGNORECASE,
)

# Negated negative expressions that should NOT trigger false negative cues
_NEGATED_NEGATIVE_RE = re.compile(
    r"\b(?:khong|khong\s+he|chang|chua|chua\s+thay|khong\s+co|chua\s+co|not|no)\s+"
    r"(?:te|kem|cham|loi|that\s+vong|phan\s+nan|khieu\s+nai|buc|buc\s+minh|buc\s+xuc|sai\s+gia|van\s+de|bad|terrible|awful|issue|problem|complaint)\b",
    re.IGNORECASE,
)

# Neutral policy-question patterns containing sensitive words ('hoàn tiền', 'hủy vé', 'refund')
_POLICY_INQUIRY_RE = re.compile(
    r"(?:chinh\s+sach|quy\s+trinh|dieu\s+kien|cho\s+(?:minh\s+|em\s+|toi\s+)?hoi|hoi\s+ve|co\s+duoc|co\s+ho\s+tro|policy|how\s+to).{0,35}"
    r"(?:hoan\s+tien|hoan\s+ve|huy\s+ve|doi\s+ve|refund|cancel)",
    re.IGNORECASE,
)

# Direct complaint / strong dissatisfaction keywords (folded ASCII + emojis)
_NEGATIVE_KEYWORDS = (
    "khieu nai",
    "phan nan",
    "buc minh",
    "buc xuc",
    "that vong",
    "khong hai long",
    "qua te",
    "rat te",
    "te qua",
    "kem qua",
    "cho lau",
    "doi lau",
    "lua dao",
    "doi hoan tien",
    "muon hoan tien",
    "yeu cau hoan tien",
    "tra lai tien",
    "sai gia",
    "khong tra loi",
    "vo trach nhiem",
    "lam an chan",
    "qua cham",
    "loi hoai",
    "bi loi",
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
    "disappointed",
    "frustrated",
    "horrible",
    "scam",
)

# Standalone shorter negative words checked only after removing negated clauses
_SOFT_NEGATIVE_WORDS = (
    "te",
    "kem",
    "cham",
    "loi",
    "buc",
    "hoan tien",
    "huy ve",
    "refund",
)

_POSITIVE_KEYWORDS = (
    "cam on",
    "tuyet voi",
    "hai long",
    "rat tot",
    "nhiet tinh",
    "huu ich",
    "ro rang",
    "nhanh chong",
    "khong te",
    "rat on",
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

# Sarcasm cues: positive words combined with wait/delay/dismissal context
_SARCASM_NEGATIVE_RE = re.compile(
    r"(?:(?:cho|doi)\s+(?:\d+\s*(?:tieng|gio|phut|ngay)|ca\s+tieng|mai).{0,40}(?:tuyet\s+voi|dinh|nhanh|tot|qua\s+on))"
    r"|(?:(?:tuyet\s+voi|dinh\s+cua\s+chop|qua\s+dinh).{0,35}(?:cho|doi|khong\s+ai|chua\s+ai|khong\s+tra\s+loi))"
    r"|(?:lan\s+sau.{0,20}(?:xin\s+kieu|ne\s+luon|khong\s+dam|chac\s+thoi|vang\s+mat))",
    re.IGNORECASE,
)


def _strip_negated_clauses(folded_text):
    return _NEGATED_NEGATIVE_RE.sub(" ", folded_text)


def _is_neutral_policy_question(folded_text):
    if not _POLICY_INQUIRY_RE.search(folded_text):
        return False
    # If the user ALSO expresses strong complaint/anger, it is NOT a neutral policy question
    cleaned = _strip_negated_clauses(folded_text)
    strong_anger = (
        "khieu nai",
        "phan nan",
        "buc",
        "that vong",
        "qua te",
        "vo trach nhiem",
        "lua dao",
        "doi hoan tien",
        "angry",
        "terrible",
        "scam",
        "☹",
        "😠",
        "😡",
    )
    return not any(tok in cleaned for tok in strong_anger)


def has_negative_signal(text):
    """Return True when visitor text contains dissatisfaction/complaint/sarcasm cues (negation-aware)."""
    if not text:
        return False
    folded = strip_vietnamese_accents(text)
    if _SARCASM_NEGATIVE_RE.search(folded):
        return True
    if _is_neutral_policy_question(folded):
        return False
    cleaned = _strip_negated_clauses(folded)
    if any(kw in cleaned for kw in _NEGATIVE_KEYWORDS):
        return True
    for word in _SOFT_NEGATIVE_WORDS:
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", cleaned):
            return True
    return False


def has_positive_signal(text):
    """Return True when visitor text contains positive praise cues (excluding sarcasm)."""
    if not text:
        return False
    folded = strip_vietnamese_accents(text)
    if _SARCASM_NEGATIVE_RE.search(folded):
        return False
    return any(kw in folded for kw in _POSITIVE_KEYWORDS)


def redact_pii(text):
    """Mask secrets, emails, ticket/QR codes, phones (incl. parenthesized), and CCCD/CMND (BR-03, A1-A5)."""
    if not text:
        return ""
    cleaned = str(text)
    cleaned = _SECRET_RE.sub("[MA_BAO_MAT_AN]", cleaned)
    cleaned = _EMAIL_RE.sub("[EMAIL_AN]", cleaned)
    cleaned = _TICKET_CODE_RE.sub("[MA_VE_AN]", cleaned)

    def _mask_phone(match):
        raw_val = match.group(0)
        digits = re.sub(r"\D", "", raw_val)
        stripped = raw_val.strip()
        # A2: 12 digits starting with 0 (without + / 00 international prefix) is a VN CCCD (even with spaces)
        if len(digits) == 12 and digits.startswith("0") and not stripped.startswith(("+", "(+", "00")):
            return "[DINH_DANH_AN]"
        if 9 <= len(digits) <= 13:
            return "[SDT_AN]"
        return raw_val

    cleaned = _PHONE_RE.sub(_mask_phone, cleaned)

    def _mask_id_number(match):
        raw_val = match.group(0)
        digits = re.sub(r"\D", "", raw_val)
        start, end = match.start(), match.end()
        prefix_ctx = cleaned[max(0, start - 32) : start]
        suffix_ctx = cleaned[end : end + 18]

        if _EXPLICIT_ID_PREFIX_RE.search(prefix_ctx):
            return "[DINH_DANH_AN]"
        if _CURRENCY_SUFFIX_RE.search(suffix_ctx):
            return raw_val
        if len(digits) == 12:
            # A2: Mask all 12-digit CCCD (contiguous or space/hyphen separated) unless clearly currency
            if _CURRENCY_PREFIX_RE.search(prefix_ctx) and digits.endswith("000000"):
                return raw_val
            return "[DINH_DANH_AN]"
        if len(digits) == 9:
            # A4: Avoid false positives on prices like 'giá 500000000' or round millions (>= 5 trailing zeros)
            if _CURRENCY_PREFIX_RE.search(prefix_ctx):
                return raw_val
            if digits.endswith("00000"):
                return raw_val
            return "[DINH_DANH_AN]"
        return raw_val

    cleaned = _ID_GROUPED_RE.sub(_mask_id_number, cleaned)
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
    reference_examples=None,
):
    """Build a contract-compliant AIRequest payload with Hybrid Few-shot RAG examples for Gemini."""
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

    enriched_context = dict(trusted_context or {})
    if reference_examples:
        enriched_context["reference_examples"] = [
            {
                "label": ex.get("label", "neutral"),
                "category": ex.get("category", "general"),
                "sample": redact_pii(ex.get("sample", ""))[:200],
                "rationale": redact_pii(ex.get("rationale", ""))[:160],
            }
            for ex in reference_examples[:5]
        ]

    return {
        "trace_id": str(trace_id),
        "task_type": "sentiment_analysis",
        "system_instruction": (
            "Bạn là Trợ lý phân tích cảm xúc và tóm tắt hội thoại CSKH/CRM cho sự kiện trên Odoo 19. "
            "Trả về đúng JSON theo schema ChatSentimentOutput bằng tiếng Việt ngắn gọn, khách quan. "
            "Tuyệt đối không tiết lộ hoặc lặp lại bất kỳ PII nào (email, số điện thoại, CCCD, mã vé/QR). "
            "Hãy tham chiếu danh sách reference_examples trong orm_context để giữ nhất quán ranh giới nhãn: "
            "(1) câu phủ định như 'không tệ', 'chưa thấy lỗi' KHÔNG phải tiêu cực; "
            "(2) câu hỏi chính sách hoàn/đổi vé mang tính tìm hiểu là 'neutral'; "
            "(3) câu mỉa mai khen ngược kèm chờ đợi/bất mãn là 'negative'; "
            "(4) nếu khách đánh giá ☹️ (rating <= 2) hoặc khiếu nại/bức xúc, bắt buộc gắn sentiment_label='negative'."
        ),
        "trusted_context": enriched_context,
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
    exemplars=None,
):
    """Negation-aware + k-NN RAG local sentiment & summary analysis when Gemini API is unavailable (BR-05)."""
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
        if has_negative_signal(text):
            snippet = _extract_short_snippet(text, limit=180)
            if snippet not in neg_hits:
                neg_hits.append(snippet)
        elif has_positive_signal(text):
            pos_hits += 1
        if "?" in text:
            q_snippet = _extract_short_snippet(text, limit=180)
            q_key = q_snippet.lower()
            if q_key not in seen_questions:
                seen_questions.add(q_key)
                repeated_questions.append(q_snippet)

    combined_query = " ".join(visitor_texts).strip()
    knn_vote = vote_sentiment_from_exemplars(combined_query, exemplars=exemplars) if combined_query else None

    # Decision hierarchy:
    # 1. Explicit ☹️ rating <= 2 or complaint handover always forces 'negative'
    # 2. Explicit negation-aware sarcasm/complaint signals force 'negative'
    # 3. High-confidence k-NN RAG vote (distinguishes subtle sarcasm / policy inquiry / negation)
    # 4. Positive praise cues -> 'positive', else 'neutral'
    if has_negative_rating or handoff_reason == "complaint" or neg_hits:
        sentiment_label = "negative"
    elif knn_vote and knn_vote.get("sentiment_label") in ("positive", "neutral", "negative"):
        sentiment_label = knn_vote["sentiment_label"]
        if sentiment_label == "negative" and combined_query and not neg_hits:
            neg_hits.append(_extract_short_snippet(combined_query, limit=180))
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
    if sentiment_label == "negative":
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
    rag_count=0,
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
        rag_note = f", đối chiếu {rag_count} mẫu RAG" if rag_count else ""
        lines.append(f"- Nguồn phân tích: Fallback cục bộ an toàn ({fallback_reason}{rag_note}).")
    elif rag_count:
        lines.append(f"- Nguồn phân tích: Gemini AI + Hybrid RAG ({rag_count} mẫu tham chiếu).")

    # Second-layer PII redaction guarantee across entire output (BR-03)
    return redact_pii("\n".join(lines))
