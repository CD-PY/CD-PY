# Kế hoạch triển khai (Implementation Plans)

## Quy tắc bắt buộc (Không có ngoại lệ)
1. **Mọi task trước khi code đều bắt buộc phải tạo file kế hoạch** tại:
   `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<mô-tả>.md`
   *(Ví dụ: `docs/KeHoach/Sprint_1/ODOO-12_event-context.md`)*
2. Trình bày kế hoạch cho người phụ trách / reviewer duyệt **trước khi bắt đầu sửa code**.
3. **Bắt buộc commit và push file kế hoạch này lên cùng với code trong Pull Request.**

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
- Kế thừa model/view nào của Odoo (`event.event`, `im_livechat.channel`, `crm.lead`, `mail.channel`)?
- Có thêm quyền truy cập (`ir.model.access.csv` / record rule) không?
- Có thêm biến môi trường vào `.env.example` không?
- Đã đảm bảo Fallback khi AI API lỗi (`BR-05`) chưa?

## 5. Cách kiểm tra (Verification)
- [ ] `python -m compileall addons`
- [ ] Cài đặt / nâng cấp module trên Odoo 18 không lỗi
- [ ] Kiểm tra các Ca nghiệm thu liên quan (Ca 1–Ca 5 trong BRD)
```

