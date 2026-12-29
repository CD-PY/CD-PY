# Known issue — cdpy_crm_automation (ODOO-42)

## Odoo 19 `im_livechat.discuss_channel_view_form` (`js_class="livechat_session_form"`) ignores standard XML `<header>`/`<sheet>` rendering

- **Observed:** 23 Dec 2026 during live E2E browser verification on Odoo 19 (`odoo19`). Standard XML inheritance on `im_livechat.discuss_channel_view_form` injects fields into `record.data`, but `LivechatSessionFormRenderer` replaces standard `<header>`/`<sheet>` DOM with its OWL template `im_livechat.LivechatDiscuss`.
- **Fix:** Keep XML `<field>` declarations in `views/sentiment_views.xml` so fields are loaded in `props.record.data`, and render interactive buttons, sentiment badges, alert banner and PII-redacted summary via OWL extension (`static/src/backend/livechat_sentiment_bar.js` & `livechat_sentiment_bar.xml`) under `web.assets_backend`, matching `cdpy_ai_livechat`'s `livechat_session_bar`.

## ODOO-35 — Odoo 19 TransactionCase.assertRaises accepts a class, not a tuple

- **Observed:** Native Odoo 19 fresh install of CRM Automation loaded successfully, but two ODOO-35 tests raised TypeError in the overridden assertRaises when passed (UserError, ValidationError).
- **Fix:** Assert UserError (ValidationError inherits from it); use SQL uniqueness as the authoritative reservation guard and a generic existence check for ordinary duplicate requests so expected business rejections do not emit SQL ERROR. Final tests use synthetic recipients and mocked AI/mail only.

## ODOO-45 — Đơn vị CSS trong hàm min của SCSS
- Docker Odoo 19 báo `Incompatible units: 'px' and '%'` khi biên dịch `width: min(100%, 1380px)` dù bộ test Python vẫn có thể chạy xong.
- Dùng `width: 100%` và `max-width: 1380px` riêng. Kiểm tra cảnh báo `assetsbundle` trên bản cài sạch và mở trang CRM trong trình duyệt.
