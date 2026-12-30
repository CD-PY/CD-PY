# ODOO-49 — Icon Settings và breadcrumb nhật ký AI

**Đã duyệt và kiểm thử local** · [ODOO-49](https://chuyende-python-odoo.atlassian.net/browse/ODOO-49) · Sprint_2 · Trần Đình Tình

Bổ sung cho [Plan ODOO-28](../Sprint_1/ODOO-28_gemini-ai-client.md). Nhánh dự kiến `core-ai-ODOO-49-fix-icon-breadcrumb` từ `feature/core-ai`.

## 1. Mục tiêu
Settings tải được icon CD-PY AI. Breadcrumb chi tiết log hiển thị mã đối chiếu của bản ghi.

## 2. Phạm vi và bằng chứng
Đã đối chiếu local `ae73e05`, develop `4a0e4c2` và feature/core-ai `a91db80`. Trong `addons/cdpy_core_ai/`:

- `views/res_config_settings_views.xml:8` khai báo app cdpy_core_ai nhưng thiếu `static/description/icon.png`.
- `models/ai_log.py:6-10` thiếu name và _rec_name, không tùy biến display_name. Trường correlation_id bắt buộc, chỉ đọc.

## 3. Các bước đã thực hiện
1. Tái hiện trên Odoo 19 QA và ghi nhận trước khi sửa.
2. Thêm PNG 128 × 128 tại đường dẫn trên, giữ nguyên XML.
3. Khai báo `_rec_name = "correlation_id"` trên CDAILog. Bổ sung kiểm tra display_name trong `tests/test_ai_model_contract.py`.

## 4. Lưu ý kỹ thuật
Tên hiển thị áp dụng cho toàn model. Kiểm tra log cũ có mã rỗng trước khi triển khai. Nếu có, báo lại để duyệt cách xử lý. Không sửa dữ liệu, schema, ACL, logic Gemini hay fallback.

## 5. Nghiệm thu và hồi quy
- [x] Chạy `python -m compileall addons`, kiểm tra XML và manifest.
- [x] Cài mới và nâng cấp cdpy_core_ai trên DB QA, chạy `--test-enable --test-tags /cdpy_core_ai --stop-after-init`.
- [x] Tải lại Settings khi tắt cache, xác nhận đúng request icon trả HTTP 200 và ảnh hiển thị.
- [x] Mở log thành công và lỗi, đối chiếu breadcrumb với correlation_id từng bản ghi. Kiểm tra log cũ, tìm kiếm và quay lại danh sách.
- [x] Kiểm tra phân quyền đọc, ghi log và fallback khi giả lập lỗi API. Lưu ảnh trước và sau.

## 6. Nhật ký
30/12/2026 · ODOO-49 · Đã kiểm tra source. Docker Engine chưa khả dụng nên chưa xác minh trên giao diện.
- 30/12/2026 · Odoo 19 QA cài mới 24/24, nâng cấp 24/24. Chrome xác nhận icon 404 → 200, hai log tạo trước nâng cấp hiển thị qa49-success và qa49-error thay cho tên kỹ thuật. Lọc theo mã thành công. Chỉ dùng dữ liệu QA và API giả lập.
