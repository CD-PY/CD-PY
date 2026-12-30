"""RAG Sentiment Exemplar knowledge bank model for FR-07 Hybrid Few-shot RAG (ODOO-42)."""
from odoo import api, fields, models

from ..services.sentiment_analysis import SENTIMENT_SELECTION, redact_pii

EXEMPLAR_CATEGORY_SELECTION = [
    ("sarcasm", "Mỉa mai / Khen ngược"),
    ("negation", "Phủ định"),
    ("policy_inquiry", "Hỏi chính sách"),
    ("complaint", "Khiếu nại / Bất mãn"),
    ("praise", "Khen ngợi / Hài lòng"),
    ("general", "Thông tin chung"),
]


class CdpySentimentExemplar(models.Model):
    _name = "cdpy.sentiment.exemplar"
    _description = "Kho mẫu cảm xúc hội thoại AI (RAG)"
    _order = "is_anchor desc, category, id"

    name = fields.Char(
        string="Tiêu đề mẫu",
        required=True,
        size=120,
    )
    sample_text = fields.Text(
        string="Hội thoại mẫu (Đã ẩn danh PII)",
        required=True,
        help="Câu thoại mẫu chuẩn hóa để truy xuất Hybrid Few-shot RAG; hệ thống tự động lọc PII khi lưu.",
    )
    sentiment_label = fields.Selection(
        selection=SENTIMENT_SELECTION,
        string="Nhãn cảm xúc chuẩn",
        required=True,
        default="neutral",
        index=True,
    )
    category = fields.Selection(
        selection=EXEMPLAR_CATEGORY_SELECTION,
        string="Nhóm tình huống",
        required=True,
        default="general",
        index=True,
    )
    rationale = fields.Char(
        string="Giải thích tiêu chuẩn (Rationale)",
        required=True,
        size=255,
        help="Lý do gán nhãn để Gemini AI giữ nhất quán ranh giới giữa neutral / negative / positive.",
    )
    is_anchor = fields.Boolean(
        string="Mẫu neo cố định",
        default=False,
        index=True,
        help="Ưu tiên luôn đính kèm tối đa 2 mẫu neo (ví dụ: mỉa mai & hỏi chính sách) vào ngữ cảnh RAG.",
    )
    active = fields.Boolean(default=True)

    @api.model_create_multi
    def create(self, vals_list):
        cleaned = []
        for vals in vals_list:
            item = dict(vals)
            if item.get("sample_text"):
                item["sample_text"] = redact_pii(item["sample_text"])
            if item.get("rationale"):
                item["rationale"] = redact_pii(item["rationale"])
            cleaned.append(item)
        return super().create(cleaned)

    def write(self, vals):
        write_vals = dict(vals)
        if write_vals.get("sample_text"):
            write_vals["sample_text"] = redact_pii(write_vals["sample_text"])
        if write_vals.get("rationale"):
            write_vals["rationale"] = redact_pii(write_vals["rationale"])
        return super().write(write_vals)

    @api.model
    def _cdpy_get_active_exemplars_payload(self):
        """Batch-read active exemplars as lightweight dicts for Hybrid BM25 retrieval (zero N+1)."""
        return self.sudo().search_read(
            domain=[("active", "=", True)],
            fields=["id", "name", "sample_text", "sentiment_label", "category", "rationale", "is_anchor"],
            order="is_anchor desc, id asc",
        )
