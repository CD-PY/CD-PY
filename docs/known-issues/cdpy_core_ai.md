# Core AI known issues

### ODOO-28 — `res_partner.autopost_bills` during test user creation

With `account`/`event_product` already installed, creating test users during the Core AI `at_install` phase can hit the Accounting NOT NULL constraint before the full registry is ready. Run the affected test classes with `@tagged("post_install", "-at_install")`; confirm both cases execute when upgrading with `--test-tags /cdpy_core_ai`. Do not change accounting schema or production defaults to make the tests pass.

### ODOO-49 — Icon Settings và tên log (2026-12-30)
- Settings đọc icon theo tên app. Giữ `static/description/icon.png` trong module và kiểm tra HTTP 200 khi tắt cache.
- Model nhật ký không có trường name. Dùng `_rec_name = "correlation_id"` để breadcrumb hiển thị mã tra cứu.
