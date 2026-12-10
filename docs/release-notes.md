# Release Notes — CD-PY (Odoo 19 Event & CRM AI Chatbot)

Tài liệu theo dõi lịch sử phát hành qua 5 mốc dự án (**M1–M5**) theo kế hoạch 19 buổi (`report/Buoi3/KeHoach_PhatTrien_DuAn_Buoi3.md`).

---

## 1. Bảng lịch sử phiên bản theo Mốc (M1–M5)

| Mốc | Phiên bản | Ngày | Nội dung chính | Thẻ Jira |
| :--- | :--- | :--- | :--- | :--- |
| **M1 (D3)** | Chưa cập nhật | Chưa cập nhật | Mentor Review — Duyệt đề tài, Workspace và Kế hoạch 19 buổi | Chưa cập nhật |
| **M2 (D6)** | Chưa cập nhật | Chưa cập nhật | Duyệt `SRS`, `architecture.md` và khung module cài đặt được | Chưa cập nhật |
| **M3 (D13)** | Chưa cập nhật | Chưa cập nhật | Demo bản MVP chạy xuyên suốt end-to-end | Chưa cập nhật |
| **M4 (D16)** | Chưa cập nhật | Chưa cập nhật | Code Freeze — Đạt 100% yêu cầu Must-have, không còn bug nghiêm trọng | Chưa cập nhật |
| **M5 (D19)** | Chưa cập nhật | Chưa cập nhật | Final Delivery — Bàn giao trọn gói (Source Code + Installable Module + Docs + Demo) | Chưa cập nhật |

*(Cột Phiên bản, Ngày và Thẻ Jira của từng mốc sẽ được nhóm chốt và cập nhật khi chính thức đóng mốc/gắn tag phát hành).*

---

## 2. Ghi chú đã biết (Các thẻ Jira & thay đổi đã hoàn thành trên repo)
- **ODOO-3:** Bổ sung bộ slide & tài liệu thuyết trình Buổi 3 tại `report/Buoi3/` (đã merge PR #2).
- **ODOO-5:** Dựng môi trường Docker Odoo Community + PostgreSQL 16 và khung module thử nghiệm `event_ai_assistant`.
- **ODOO-6:** Khảo sát 4 model/view (`event.event`, `event.event.ticket`, `event.registration`, `crm.lead`), thử `_inherit` và tổng hợp `docs/ODOO-6-summary.md` (đã merge PR #4).
- **ODOO-7:** Chuẩn hóa quy tắc Agent (`AGENTS.md`), mẫu kế hoạch và sơ đồ thư mục kiến trúc `docs/architecture/ODOO-7_directory-map.md` (đã merge PR #1).
- **ODOO-15:** Gom thư mục `addons/`, cài `website_event` + `event_sale`, dựng và verify cài/cập nhật/gỡ 4 skeleton `cdpy_*` (nhánh `core-ai-ODOO-15-addons-skeleton`).
- **Nâng nền tảng lên Odoo 19 Community (`odoo:19.0`):** Chuyển image sang `odoo:19.0` (`19.0-20261203`), nâng manifest lên `19.0.1.0.0`, kiểm chứng cài/nâng cấp/gỡ sạch trên DB `odoo19` và ghi nhận tương thích tại `docs/ODOO-19-compat-check.md` (lưu ý `crm.lead.mobile` đã bị loại bỏ trong Odoo 19).
- **ODOO-16:** Tạo và cập nhật khung tài liệu Cài đặt (`docs/deployment/installation-guide.md`), Triển khai (`docs/deployment/deployment-guide.md`) và `docs/release-notes.md` theo Odoo 19 Community.

---

## 3. Mẫu định dạng cho các bản phát hành sau

```markdown
## [vX.Y.Z] — YYYY-MM-DD (Mốc M<n>)

### Added
- <Tính năng / module mới thêm kèm mã Jira ODOO-xx>

### Changed
- <Thay đổi cấu hình, quy trình hoặc cải tiến chức năng hiện có>

### Fixed
- <Lỗi đã sửa kèm mã Jira ODOO-xx>

### Known issues
- <Vấn đề đã biết chưa xử lý trong bản này hoặc lưu ý vận hành>
```
