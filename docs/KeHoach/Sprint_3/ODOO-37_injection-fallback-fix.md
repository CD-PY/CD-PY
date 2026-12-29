# ODOO-37 - Sửa lỗi kiểm tra tên model Gemini

[Jira ODOO-37](https://chuyende-python-odoo.atlassian.net/browse/ODOO-37) · Sprint 3 · Trần Đình Tình

Nhánh `sec-ODOO-37-injection-fallback-fix` từ `develop` theo thẻ Jira.

## 1. Mục tiêu
Khắc phục lỗi nhỏ của [ODOO-28](../Sprint_1/ODOO-28_gemini-ai-client.md) phát hiện khi thử ODOO-35. Tên model mặc định phải đến được lớp gọi Google. Phạm vi này chỉ xử lý bug tên model trong ODOO-37.

## 2. Phạm vi
Sửa điều kiện trong `addons/cdpy_core_ai/services/ai_client.py` và bổ sung hồi quy ở `tests/test_ai_client.py` của cùng module.

## 3. Các bước
Tái hiện lỗi với model mặc định và cấu hình tường minh. Cho phép dấu chấm giữa các chữ số của phiên bản. Giữ giới hạn độ dài và chặn tên sai trước khi gọi API.

## 4. Lưu ý
Giữ nguyên endpoint, khóa, schema, quyền, quota và fallback. Không đổi models, security hoặc view. Chỉ dùng dữ liệu giả khi thử Gemini thật.

## 5. Kiểm tra
Chạy compile, parse XML/manifest, cài và nâng cấp trên Odoo 19/PostgreSQL 16. Kiểm tra URL ở lớp HTTP giả lập, đầu vào sai, quota và lỗi mạng. Báo riêng kết quả API thật.

## 6. Kết quả ngày 28/12/2026
- Trước sửa, hai trường hợp tên mặc định và `gemini-2.5-flash` trả lỗi trước HTTP. Sau sửa, cài mới và nâng cấp đều đạt 28/28. Compile, 28 XML và 5 manifest đạt.
- Kiểm thử qua Odoo shell với HTTP giả lập đạt 20/20 phiên độc lập và 20 bản ghi audit. Một phiên với 23 yêu cầu đồng thời chỉ được cấp 10 lượt.
- Odoo gọi thật Google Gemini qua chức năng kiểm tra kết nối, cả `gemini-flash-lite-latest` và `gemini-3.5-flash-lite` đều trả HTTP 200 và JSON hợp lệ. Gọi riêng `promo_draft` với model mặc định trả HTTP 200, đúng schema, không fallback, `auto_send_allowed=false`. Không gọi thao tác gửi email.
- Kết quả chỉ áp dụng cho bản sửa local. Chưa nghiệm thu toàn bộ ODOO-37 hay kiểm thử tải qua HTTP của website.
