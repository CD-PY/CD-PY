# ODOO-28: AI client Gemini và giới hạn theo phiên
- **Thẻ Jira:** [ODOO-28](https://chuyende-python-odoo.atlassian.net/browse/ODOO-28)
- **Sprint:** Sprint_1
- **Lịch Jira:** 17–23/12/2026 · 10 giờ
- **Nhánh chính:** `feature/core-ai`
- **Nhánh con dự kiến:** `core-ai-ODOO-28-gemini-ai-client`
- **Người thực hiện:** Trần Đình Tình
- **Trạng thái:** Tình đã duyệt triển khai ngày 16/12/2026.

## 1. Mục tiêu
FR-01, BR-05. Tạo một điểm gọi Gemini dùng chung trong Odoo; không xây chatbot hay cơ chế chuyển giữa hai nhà cung cấp.

## 2. Phạm vi & File dự kiến thay đổi
- `addons/cdpy_core_ai/`: ``services/ai_client.py`, `services/ai_provider.py`, cấu hình, model log/ACL và test tương ứng.
- `.env.example`: cập nhật ID model mẫu; không thêm biến chứa bí mật. Hợp đồng và cách chạy nằm trong README của addon.

## 3. Các bước thực hiện
1. 1h: Đối chiếu SRS và TC-CORE-01..07; chốt hợp đồng input/output, quota theo phiên và model thử nghiệm.
2. 3h: Viết adapter Gemini duy nhất; đọc key phía server, thời hạn chờ tối đa 15 giây, không retry.
3. 3h: Giới hạn lượt gọi theo phiên trước HTTP; kiểm tra JSON theo schema, trả mã lỗi và ghi metadata audit an toàn.
4. 3h: Chạy test mock, cài/nâng cấp Odoo 19 trên DB riêng, gọi thật một lần với dữ liệu giả nếu có key dev và mở PR đúng base khi nhánh chung đã đồng bộ.

## 4. Lưu ý kỹ thuật
- Jira đã chốt Gemini-only. Mặc định 6 lượt trong cửa sổ trượt 60 giây theo phiên; System Parameters chỉ điều chỉnh trong khoảng 1–10.
- `gemini-3.5-flash-lite` là ứng viên test, chưa xác nhận chạy bằng key dự án. Không mặc định giữ các tham số cũ. Timeout connect/read riêng không thay cho deadline 15 giây; bản đầu không retry để dễ giữ đúng ngân sách.
- Core trả lỗi có cấu trúc. Live Chat/ODOO-33 sở hữu handover; Core không đọc Event/CRM, không ghi nghiệp vụ, không log API key/PII.

## 5. Cách kiểm tra (Verification)
- [ ] JSON đúng schema → trả thành công. Sai JSON/schema, timeout, mất mạng, 429/5xx → lỗi an toàn, không đổi provider.
- [ ] Vượt quota → không gọi Gemini; hai phiên không dùng chung quota; yêu cầu song song không vượt giới hạn đã chốt.
- [ ] Đo elapsed time, kiểm tra log không lộ key/PII và cài/nâng cấp `cdpy_core_ai` trên Odoo 19 dev.
- [ ] Chạy `python -m compileall addons`, kiểm tra diff và chạy test addon Odoo 19 trên DB dev trước khi mở PR. Ghi rõ kết quả hoặc phần còn bị chặn.
- [ ] Đính kèm Plan + bằng chứng test trong PR có mã Jira, base đúng nhánh feature. Không đẩy trực tiếp main/develop.

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- 16/12/2026: Bản kế hoạch đầu tiên để duyệt.
- 16/12/2026: Cài mới và nâng cấp trên Odoo 19 + PostgreSQL 17 cô lập: 14/14 ca qua mỗi lượt. Kiểm thử quota qua nhiều kết nối đồng thời: 3 lượt được nhận trên 23 yêu cầu (giới hạn 3). Gemini thật (key dev) và Docker/PostgreSQL 16 chưa chạy.
- 17/12/2026: Đã xác nhận `feature/core-ai` ở `f7a206b`. Patch chỉ chứa thay đổi ODOO-28, không bao gồm commit nền. Giữ nguyên nhánh chung, chưa commit/push hay mở PR.
- 17/12/2026 (QA): Odoo 19.0 + PostgreSQL 16.16 cô lập, không dùng Docker: cài mới và nâng cấp đều 16/16 test đạt. Cấu hình 120 vẫn chỉ gọi Gemini giả lập 10 lần; lượt 11–12 bị chặn. Kiểm tra riêng bằng Odoo shell: 20/20 phiên độc lập gọi mock thành công và có log; 23 yêu cầu đồng thời cùng phiên chỉ nhận 10. Chưa kiểm thử Docker/HTTP Live Chat hay Gemini thật (chưa có dev key).
