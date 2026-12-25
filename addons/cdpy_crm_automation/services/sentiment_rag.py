"""Lightweight Hybrid Few-shot RAG retrieval (BM25 + fixed anchors) & k-NN voting for FR-07 (ODOO-42)."""
import math
import re
import unicodedata

_TOKEN_RE = re.compile(r"[a-z0-9]+|[☹🙁😠😡👎😊😄👍]")

_STOPWORDS = frozenset(
    {
        "la",
        "va",
        "cua",
        "cho",
        "toi",
        "minh",
        "em",
        "anh",
        "chi",
        "ban",
        "nay",
        "do",
        "nay",
        "thi",
        "co",
        "duoc",
        "voi",
        "ve",
        "the",
        "to",
        "a",
        "an",
        "is",
        "are",
        "of",
        "for",
        "in",
        "on",
        "at",
        "it",
        "this",
        "that",
    }
)

# Canonical fallback exemplars used if DB cdpy.sentiment.exemplar is empty.
DEFAULT_SENTIMENT_EXEMPLARS = [
    {
        "name": "Mỉa mai chờ lâu",
        "sample_text": "Chờ 2 tiếng mới thấy phản hồi, dịch vụ quá đỉnh, tuyệt vời thật sự.",
        "sentiment_label": "negative",
        "category": "sarcasm",
        "rationale": "Khen mỉa mai ('quá đỉnh', 'tuyệt vời') kèm trải nghiệm chờ đợi lâu là cảm xúc tiêu cực.",
        "is_anchor": True,
    },
    {
        "name": "Hỏi chính sách hoàn vé trung tính",
        "sample_text": "Cho mình hỏi chính sách hoàn tiền hoặc đổi tên vé nếu hôm đó bận đột xuất?",
        "sentiment_label": "neutral",
        "category": "policy_inquiry",
        "rationale": "Khách chỉ hỏi thông tin chính sách hoàn/đổi vé trước khi mua, không biểu hiện bức xúc.",
        "is_anchor": True,
    },
    {
        "name": "Phủ định từ tiêu cực (Khen)",
        "sample_text": "Sự kiện tổ chức không tệ chút nào, nhân viên hỗ trợ rất nhiệt tình.",
        "sentiment_label": "positive",
        "category": "negation",
        "rationale": "'Không tệ' là câu phủ định mang nghĩa tích cực, không được gán nhãn tiêu cực.",
        "is_anchor": False,
    },
    {
        "name": "Bức xúc đòi hoàn tiền",
        "sample_text": "Quá thất vọng, web lỗi không đặt được vé, tôi muốn khiếu nại và đòi hoàn tiền ngay!",
        "sentiment_label": "negative",
        "category": "complaint",
        "rationale": "Khách bức xúc trực tiếp do lỗi hệ thống và yêu cầu hoàn tiền/khiếu nại.",
        "is_anchor": False,
    },
    {
        "name": "Hỏi giá và lịch sự kiện",
        "sample_text": "Sự kiện cuối tuần này còn vé không và giá vé tiêu chuẩn bao nhiêu?",
        "sentiment_label": "neutral",
        "category": "general",
        "rationale": "Câu hỏi thông tin đơn thuần về giá vé và lịch tổ chức.",
        "is_anchor": False,
    },
    {
        "name": "Khen ngợi hỗ trợ nhanh",
        "sample_text": "Cảm ơn bạn đã tư vấn rất rõ ràng và nhanh chóng, mình đã đăng ký xong.",
        "sentiment_label": "positive",
        "category": "praise",
        "rationale": "Khách bày tỏ sự hài lòng và cảm ơn rõ ràng.",
        "is_anchor": False,
    },
]


def strip_vietnamese_accents(text):
    """Normalize Vietnamese text to lowercase ASCII-folded form while keeping key emojis."""
    if not text:
        return ""
    lowered = str(text).lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFKD", lowered)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def extract_rag_features(text):
    """Extract normalized unigrams + bigrams (weighted) for lightweight Vietnamese/English BM25."""
    folded = strip_vietnamese_accents(text)
    raw_tokens = _TOKEN_RE.findall(folded)
    if not raw_tokens:
        return []
    features = []
    filtered = [tok for tok in raw_tokens if tok not in _STOPWORDS or tok in ("khong", "chua", "chang")]
    for tok in filtered:
        features.append(tok)
    # Keep raw bigrams (including negation/policy phrases like 'khong_te', 'chinh_sach', 'hoan_tien')
    for idx in range(len(raw_tokens) - 1):
        bigram = f"{raw_tokens[idx]}_{raw_tokens[idx + 1]}"
        # Add bigram twice to give phrase matches stronger BM25 weight than isolated unigrams
        features.append(bigram)
        features.append(bigram)
    return features


def _score_bm25_corpus(query_features, exemplars):
    """Compute BM25 similarity scores for each exemplar dict against query_features."""
    if not query_features or not exemplars:
        return []

    docs = []
    df = {}
    total_len = 0
    for ex in exemplars:
        text = f"{ex.get('sample_text') or ''} {ex.get('rationale') or ''}"
        feats = extract_rag_features(text)
        tf = {}
        for f in feats:
            tf[f] = tf.get(f, 0) + 1
        for f in tf:
            df[f] = df.get(f, 0) + 1
        doc_len = len(feats) or 1
        total_len += doc_len
        docs.append((ex, tf, doc_len))

    num_docs = len(docs)
    avgdl = (total_len / num_docs) if num_docs else 1.0
    k1 = 1.5
    b = 0.75

    q_terms = {}
    for f in query_features:
        q_terms[f] = q_terms.get(f, 0) + 1

    scored = []
    for ex, tf, doc_len in docs:
        score = 0.0
        for term, q_freq in q_terms.items():
            f_d = tf.get(term, 0)
            if not f_d:
                continue
            n_q = df.get(term, 0)
            idf = math.log(((num_docs - n_q + 0.5) / (n_q + 0.5)) + 1.0)
            denom = f_d + k1 * (1.0 - b + b * (doc_len / avgdl))
            score += idf * ((f_d * (k1 + 1.0)) / denom) * (1.0 + 0.15 * min(q_freq - 1, 3))
        if score > 0.0:
            scored.append((score, ex))

    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


def retrieve_hybrid_exemplars(
    query_text,
    exemplars=None,
    *,
    top_k=3,
    max_anchors=2,
    redact_fn=None,
):
    """Select top-k BM25-matched exemplars plus up to max_anchors fixed policy/sarcasm anchors."""
    pool = list(exemplars) if exemplars else list(DEFAULT_SENTIMENT_EXEMPLARS)
    clean_fn = redact_fn if callable(redact_fn) else (lambda x: str(x or ""))
    query_features = extract_rag_features(query_text)
    scored = _score_bm25_corpus(query_features, pool)

    selected = []
    seen_keys = set()

    def _pack(ex, score_val, is_anchor_slot=False):
        sample = " ".join(clean_fn(ex.get("sample_text") or "").split())[:200]
        rationale = " ".join(clean_fn(ex.get("rationale") or "").split())[:160]
        label = ex.get("sentiment_label") or "neutral"
        if label not in ("positive", "neutral", "negative"):
            label = "neutral"
        return {
            "label": label,
            "category": ex.get("category") or "general",
            "sample": sample,
            "rationale": rationale,
            "score": round(float(score_val), 3),
            "anchor": bool(is_anchor_slot or ex.get("is_anchor")),
        }

    for score_val, ex in scored[:top_k]:
        key = (ex.get("id") or ex.get("name") or ex.get("sample_text"))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        selected.append(_pack(ex, score_val, is_anchor_slot=False))

    # Append fixed anchors (prioritize sarcasm & policy_inquiry) not already in selected
    anchor_candidates = [ex for ex in pool if ex.get("is_anchor")]
    priority_order = {"sarcasm": 0, "policy_inquiry": 1, "negation": 2, "complaint": 3}
    anchor_candidates.sort(key=lambda e: priority_order.get(e.get("category") or "general", 9))

    added_anchors = 0
    for ex in anchor_candidates:
        if added_anchors >= max_anchors:
            break
        key = (ex.get("id") or ex.get("name") or ex.get("sample_text"))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        selected.append(_pack(ex, 0.0, is_anchor_slot=True))
        added_anchors += 1

    return selected


def vote_sentiment_from_exemplars(
    query_text,
    exemplars=None,
    *,
    top_k=5,
    min_top_score=1.4,
    min_confidence_ratio=0.52,
):
    """Weighted k-NN voting over RAG exemplars for offline/fallback sentiment classification."""
    pool = list(exemplars) if exemplars else list(DEFAULT_SENTIMENT_EXEMPLARS)
    query_features = extract_rag_features(query_text)
    scored = _score_bm25_corpus(query_features, pool)
    if not scored:
        return None

    top_matches = scored[:top_k]
    best_score = top_matches[0][0]
    if best_score < min_top_score:
        return None

    weights = {"positive": 0.0, "neutral": 0.0, "negative": 0.0}
    for score_val, ex in top_matches:
        lbl = ex.get("sentiment_label")
        if lbl in weights:
            weights[lbl] += score_val

    total_weight = sum(weights.values())
    if total_weight <= 0.0:
        return None

    ranked = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    winner_label, winner_weight = ranked[0]
    runner_weight = ranked[1][1] if len(ranked) > 1 else 0.0
    confidence = winner_weight / total_weight

    # Require clear confidence and separation over runner-up to avoid noisy votes
    if confidence < min_confidence_ratio or (winner_weight - runner_weight) < 0.6:
        return None

    top_ex = top_matches[0][1]
    return {
        "sentiment_label": winner_label,
        "confidence": round(confidence, 3),
        "best_score": round(best_score, 3),
        "matched_category": top_ex.get("category") or "general",
        "matched_rationale": top_ex.get("rationale") or "",
    }
