# Known Issues — Phân hệ `cdpy_event_workflow`

## [2026-12-18] Kiểm tra `if ai_client:` trên `AbstractModel` (`self.env["cdpy.ai.client"]`) luôn trả về `False` (`ODOO-30` / PR #19)
- **Triệu chứng:** Khi chạy tích hợp thật với `cdpy_core_ai` (`ODOO-28`), lệnh gọi `action_ask_btc_assistant()` luôn rơi vào nhánh fallback `ai_client_unavailable` dù `cdpy.ai.client` đã cài đặt thành công (unit test cũ không phát hiện vì `bool(MagicMock())` là `True`).
- **Nguyên nhân:** Trong Odoo ORM, `self.env["cdpy.ai.client"]` trả về một empty recordset (`len == 0`) của `AbstractModel`, nên `bool(self.env["cdpy.ai.client"])` luôn là `False` (trong khi `ai_client is not None` là `True`).
- **Cách xử lý:** Luôn kiểm tra bằng `if ai_client is not None and hasattr(ai_client, "generate_structured"):` (hoặc `"cdpy.ai.client" in self.env`), và trong unit test bắt buộc mô phỏng `bool(client) == False` hoặc dùng `patch.object(type(self.env["cdpy.ai.client"]), "generate_structured", ...)`.

