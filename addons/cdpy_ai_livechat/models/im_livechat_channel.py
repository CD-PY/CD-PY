from datetime import date

import os

from odoo import fields, models
from odoo.tools import misc

CHAT_ICON_THEME_SELECTION = [
    ("auto", "Tự động theo ngày lễ"),
    ("default", "Mặc định (icon tím)"),
    ("tet", "Tết Nguyên Đán"),
    ("valentine", "Valentine (14/02)"),
    ("womens_day_8_3", "Quốc tế Phụ nữ (08/03)"),
    ("reunification_30_4", "Giải phóng miền Nam (30/04)"),
    ("labour_day_1_5", "Quốc tế Lao động (01/05)"),
    ("celebration", "Tết Dương lịch / 1/6 / Khai mạc"),
    ("national_day", "Quốc khánh (02/09)"),
    ("mid_autumn", "Trung thu"),
    ("vn_womens_day_20_10", "Phụ nữ Việt Nam (20/10)"),
    ("christmas", "Giáng sinh / Noel (24–25/12)"),
]

_THEME_FILES = {
    "tet": "tet.png",
    "valentine": "valentine.png",
    "womens_day_8_3": "womens_day_8_3.png",
    "reunification_30_4": "national_day.png",
    "labour_day_1_5": "national_day.png",
    "national_day": "national_day.png",
    "celebration": "celebration.png",
    "mid_autumn": "mid_autumn.png",
    "vn_womens_day_20_10": "vn_womens_day_20_10.png",
    "christmas": "christmas.png",
}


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
    cdpy_chat_icon_theme = fields.Selection(
        selection=CHAT_ICON_THEME_SELECTION,
        string="Chủ đề icon Chatbox",
        default="auto",
        help="Chọn 'Tự động theo ngày lễ' hoặc chọn thủ công chủ đề icon bong bóng chat trên /event.",
    )

    def _cdpy_resolve_auto_theme(self, target_date=None):
        d = target_date or fields.Date.context_today(self) or date.today()
        m, day = d.month, d.day
        if (m == 12 and day == 31) or (m == 1 and day <= 3):
            return "celebration"
        if (m == 1 and day >= 25) or (m == 2 and day <= 7):
            return "tet"
        if m == 2 and 12 <= day <= 15:
            return "valentine"
        if m == 3 and 6 <= day <= 9:
            return "womens_day_8_3"
        if m == 4 and 28 <= day <= 30:
            return "reunification_30_4"
        if m == 5 and 1 <= day <= 2:
            return "labour_day_1_5"
        if (m == 5 and day == 31) or (m == 6 and day <= 2):
            return "celebration"
        if (m == 8 and day == 31) or (m == 9 and day <= 3):
            return "national_day"
        if m == 9 and 22 <= day <= 28:
            return "mid_autumn"
        if m == 10 and 18 <= day <= 21:
            return "vn_womens_day_20_10"
        if m == 12 and 20 <= day <= 26:
            return "christmas"
        return "default"

    def _cdpy_resolve_chat_theme_key(self, target_date=None):
        channel = self[:1]
        theme = (channel.cdpy_chat_icon_theme if channel else "auto") or "auto"
        if theme == "auto":
            theme = self._cdpy_resolve_auto_theme(target_date=target_date)
        return theme if theme in _THEME_FILES else "default"

    def _cdpy_resolve_chat_icon_url(self, target_date=None):
        theme = self._cdpy_resolve_chat_theme_key(target_date=target_date)
        filename = _THEME_FILES.get(theme)
        if not filename:
            return False
        return f"/cdpy_ai_livechat/static/src/img/chat_themes/{filename}"

    def _cdpy_resolve_bot_avatar_url(self, target_date=None):
        theme = self._cdpy_resolve_chat_theme_key(target_date=target_date)
        candidates = (
            (f"{theme}.png", f"{theme}.jpg")
            if theme in _THEME_FILES
            else ("default.png", "default.jpg")
        )
        for candidate in candidates:
            try:
                misc.file_path(f"cdpy_ai_livechat/static/src/img/bot_avatars/{candidate}")
                return f"/cdpy_ai_livechat/static/src/img/bot_avatars/{candidate}"
            except FileNotFoundError:
                continue
        theme_icon = _THEME_FILES.get(theme)
        if theme_icon:
            try:
                misc.file_path(f"cdpy_ai_livechat/static/src/img/chat_themes/{theme_icon}")
                return f"/cdpy_ai_livechat/static/src/img/chat_themes/{theme_icon}"
            except FileNotFoundError:
                pass
        return "/cdpy_ai_livechat/static/src/img/bot_avatars/default.png"
