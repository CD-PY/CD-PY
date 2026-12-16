# Kế hoạch triển khai (Implementation Plans)

## Quy tắc lưu & cập nhật file Plan

### 1. Vị trí & Đặt tên file chuẩn
* **Bắt buộc gắn mã nhiệm vụ Jira (`ODOO-<số>`):** Mọi **tên file Plan**, **tên nhánh Git**, **commit message** và **tiêu đề PR** đều **bắt buộc phải chứa mã thẻ Jira** tương ứng (ví dụ: `ODOO-12`). Không có mã Jira → không duyệt Plan / không merge PR.
* **Đường dẫn bắt buộc:** `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<mo-ta-ngan-khong-dau>.md`
  *(Ví dụ: `docs/KeHoach/Sprint_1/ODOO-12_event-context.md`)*
* **Quy ước đặt tên:** Chỉ dùng chữ thường, số, dấu gạch ngang `-` hoặc gạch dưới `_` (riêng mã Jira viết hoa `ODOO-12`); **không** dùng tiếng Việt có dấu, khoảng trắng hay ngoặc đơn `()`.
* **Phân loại thư mục:** `docs/KeHoach/` chỉ chứa các file Plan theo Sprint. Tài liệu yêu cầu (`BRD`, `SRS`) để ở `docs/requirements/`; tài liệu kiến trúc để ở `docs/architecture/`.

### 2. Phân loại theo mức độ tác động
1. **Tính năng mới:** Tạo file Plan mới tại `Sprint_<x>/`, trình bày duyệt **trước khi sửa code**, và **commit + push file Plan lên cùng với code trong PR**.
2. **Lỗi nhỏ của chức năng đã có:** Không cần tạo Plan mới — bổ sung ghi chú lỗi & cách sửa vào mục `## 6. Nhật ký sửa lỗi (Revision)` trong **chính file Plan cũ** của chức năng đó (nếu sửa ở Sprint sau bởi người khác, có thể tạo file ngắn trỏ link về Plan gốc và ghi rõ trong mô tả PR để tránh conflict).
3. **Xung đột chức năng cũ hoặc đụng "Vùng đỏ" (`models/`, `security/`, `xpath`):** Bắt buộc **viết lại / cập nhật Plan** (kèm danh sách luồng cũ cần **test hồi quy**) và duyệt lại trước khi sửa code.
4. **Lỗi hệ thống dễ lặp lại:** Ngoài việc ghi vào Plan, chép tóm tắt 2–3 dòng sang `docs/known-issues/<module>.md` để cả team và AI tránh lặp lại.

---

## Mẫu file kế hoạch chuẩn

```markdown
# <JIRA-KEY>: <Tên task ngắn gọn>

- **Thẻ Jira:** <JIRA-KEY> (gắn link Jira nếu có)
- **Sprint:** Sprint_<x>
- **Nhánh chính:** `feature/<module>`
- **Nhánh con:** `<module>-<JIRA-KEY>-<mô-tả>`
- **Người thực hiện:** <Tên>

## 1. Mục tiêu
<Mô tả ngắn gọn task này giải quyết yêu cầu gì theo BRD/SRS (vd: BR-01, Ca 1).>

## 2. Phạm vi & File dự kiến thay đổi
- Module Odoo: `addons/<module_name>/`
- Files tạo mới / chỉnh sửa:
  - `addons/<module_name>/models/...`
  - `addons/<module_name>/views/...`
  - `addons/<module_name>/security/ir.model.access.csv`

## 3. Các bước thực hiện
1. ...
2. ...
3. ...

## 4. Lưu ý kỹ thuật (Kế thừa Odoo / Security / Env / Fallback)
- Kế thừa model/view nào của Odoo 19 (`event.event`, `im_livechat.channel`, `crm.lead`, `discuss.channel`)?
- Có thêm quyền truy cập (`ir.model.access.csv` / record rule) không?
- Có thêm biến môi trường vào `.env.example` không?
- Đã đảm bảo Fallback khi AI API lỗi (`BR-05`) chưa?

## 5. Cách kiểm tra (Verification)
- [ ] `python -m compileall addons`
- [ ] Cài đặt / nâng cấp module trên Odoo 19 không lỗi
- [ ] Kiểm tra các Ca nghiệm thu liên quan (Ca 1–Ca 5 trong BRD)
- [ ] Test hồi quy (Regression Test) các chức năng cũ bị ảnh hưởng *(nếu có xung đột)*

## 6. Nhật ký sửa lỗi / Cập nhật (Revision — dùng khi fix lỗi nhỏ)
- `<YYYY-MM-DD> (<JIRA-KEY>)`: Mô tả lỗi ngắn → Cách sửa → Kết quả kiểm tra lại.
```

