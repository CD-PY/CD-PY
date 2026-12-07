Jira: [<JIRA-KEY>](https://<domain>.atlassian.net/browse/<JIRA-KEY>)

## Đã làm
-
-

## Cách kiểm tra
1.

## Ảnh chụp (nếu có giao diện Odoo / Live Chat / CRM)

## Checklist
- [ ] Đã tạo, duyệt và commit file kế hoạch trong `docs/KeHoach/Sprint_<x>/`
- [ ] Base là nhánh chính của module (`feature/<module>`), không phải `main`/`develop`
- [ ] Đã pull nhánh chính về và không còn xung đột
- [ ] Đóng gói trong `addons/`, không sửa core Odoo
- [ ] Đã cập nhật `security/ir.model.access.csv` (nếu thêm model mới) và tách quyền công khai vs nội bộ (`BR-03`)
- [ ] Đảm bảo dữ liệu lấy từ Odoo ORM (`BR-01`) và có cơ chế Fallback khi AI API lỗi (`BR-05`)
- [ ] `python -m compileall addons` pass và đã cài đặt/nâng cấp thử trên Odoo 18
- [ ] Không commit `.env`, `config/odoo.conf`, filestore, API key

## Lưu ý cho người review
<Chỗ cần soi kỹ, quyết định thiết kế đáng bàn.>

