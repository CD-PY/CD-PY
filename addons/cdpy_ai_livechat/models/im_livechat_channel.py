from odoo import fields, models


class ImLivechatChannel(models.Model):
    _inherit = "im_livechat.channel"

    cdpy_ai_enabled = fields.Boolean(
        string="Bật trợ lý AI CD-PY",
        default=True,
        help="Bật/tắt phản hồi tự động của Trợ lý AI trên kênh Live Chat sự kiện.",
    )
    cdpy_ai_fallback_message = fields.Char(
        string="Thông báo bàn giao mặc định",
        default="Hiện trợ lý AI chưa thể giải đáp trực tiếp. Phiên chat đã được chuyển sang nhân viên hỗ trợ.",
    )
