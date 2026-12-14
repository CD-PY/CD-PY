# ODOO-19 Compatibility Check (So sánh Odoo 18 vs Odoo 19 Community)

- **Ngày kiểm chứng:** 2026-12-10
- **Chuẩn đối chiếu:** `docs/ODOO-6-summary.md` (Odoo `18.0-20261203`, DB `odoo18`)
- **Môi trường đo thực tế:** `Odoo Server 19.0-20261203` (`odoo:19.0`) + PostgreSQL `16.15` (`postgres:16`), DB mới `odoo19` *(đã cài đủ 9 module nền + 4 skeleton `cdpy_*` + `event_ai_assistant`; DB `odoo18` giữ nguyên và đã sao lưu ngoài repo)*.
- **Nguồn lệnh kiểm chứng:**
  - `docker compose run --rm odoo odoo --version`
  - `docker compose run --rm -T odoo odoo shell -d odoo19 --no-http` (`env[<model>].fields_get(...)`, `env.ref(<xml_id>)`, `get_view(view_type='form')`)
  - `docker compose exec -T db psql -U odoo -d odoo19 -c "select name,state from ir_module_module ..."`

---

## 1. Bảng so sánh tương thích Odoo 18 vs Odoo 19

| Mục | Odoo 18 (ODOO-6) | Odoo 19 (đo được) | Khác biệt? | Ảnh hưởng đến thiết kế |
| :--- | :--- | :--- | :---: | :--- |
| **PostgreSQL 16** | `postgres:16` (`16.15`) chạy bình thường | `postgres:16` (`16.15`) chạy bình thường, 0 lỗi tương thích | Không | Giữ nguyên `postgres:16` trong `docker-compose.yml` |
| **9 module nền** | `mail`, `website`, `event`, `crm`, `im_livechat`, `event_crm`, `website_livechat`, `website_event`, `event_sale` | Cả 9 tên giữ nguyên, cài thành công (`installed`) | Không | Giữ nguyên danh sách `depends` của 4 module `cdpy_*` |
| **Tên 4 model chính** | `event.event`, `event.event.ticket` (+ `event.type.ticket`), `event.registration`, `crm.lead` | Cả 4 tên giữ nguyên (`event.event.ticket`, `event.type.ticket`) | Không | Không cần đổi `_inherit` hay tên model trong ORM |
| **Số trường `event.event`** | 82 *(chưa cài `website_event`/`event_sale`)* | 117 *(đã cài `website_event`, `event_sale`, `event_ai_assistant`)* | Tăng (+35) | Các trường AI đọc (`seats_*`, `date_*`, `address_*`, `website_published`, `is_published`, `website_url`, `ai_summary`) đều tồn tại & giữ nguyên kiểu |
| **Số trường `event.event.ticket`** | 26 *(chưa cài `event_sale`)* | 33 *(đã cài `event_sale`)* | Tăng (+7) | Đủ `seats_*`, `sale_available`, `is_sold_out`, `price` (`float`, `store=True`), `price_incl`, `price_reduce`, `price_reduce_taxinc`, `product_id`, `currency_id` |
| **Số trường `event.registration`** | 56 | 63 *(có thêm `ai_summary` & trường từ `event_sale`/`website_event`)* | Tăng (+7); `state` đổi `readonly=True` → `False` | Toàn bộ trường PII (`name`, `email`, `phone`, `partner_id`, `company_name`, `barcode`) giữ nguyên; tiếp tục cấm lộ công khai (`BR-03`) |
| **Số trường `crm.lead`** | 118 *(có cả `phone` và `mobile`)* | 126 — **KHÔNG CÒN trường `mobile`** | **CÓ (Breaking)** | `cdpy_crm_automation` (`BR-02`) bắt buộc ghi SĐT vào `phone` (không đọc/ghi `mobile` để tránh `KeyError`/lỗi field) |
| **Form `event.event`** | `event.view_event_form`, có `<header>` (`stage_id`), `<notebook>`, `<chatter/>` | `event.view_event_form` (`id=725`), còn đủ `<header>`, `//header/field[@name='stage_id']`, `<notebook>`, `<chatter/>`, tab `ai_assistant` & `ai_summary` | Không | Giữ nguyên xpath `//notebook` và đề xuất `//header/field[@name='stage_id']` |
| **Form `event.registration`** | `event.view_event_registration_form`, có `<header>`, `<notebook>`, `<chatter/>` | `event.view_event_registration_form` (`id=711`), còn đủ `<header>`, `<notebook>`, `<chatter/>`, tab `ai_assistant` & `ai_summary` | Không | Giữ nguyên xpath `//notebook` |
| **Form `event.event.ticket`** | `event.event_event_ticket_form_view`, không `<header>`/`<notebook>`/`<chatter/>`, có `//sheet/group` | `event.event_event_ticket_form_view` (`id=707`), vẫn không `<header>`/`<notebook>`/`<chatter/>`, còn `//sheet/group` | Không | Giữ nguyên xpath đề xuất `//sheet/group` *(chưa cài thử)* |
| **Form `crm.lead`** | `crm.crm_lead_view_form`, có `<header>` (`stage_id`), `<notebook>`, `<chatter/>` | `crm.crm_lead_view_form` (`id=1002`), còn đủ `<header>`, `//header/field[@name='stage_id']`, `<notebook>`, `<chatter/>`, tab `ai_assistant` & `ai_summary` | Không | Giữ nguyên xpath `//notebook` và đề xuất `//header/field[@name='stage_id']` |
| **Cài & nâng cấp `event_ai_assistant`** | Cài & `-u` sạch (0 lỗi) | Cài (`14s`) & `-u` (`16s`) sạch trên Odoo 19, không cần sửa code Python/XML nào | Không | Cơ chế `_inherit` và `<list>` view tương thích thẳng lên Odoo 19 |

---

## 2. Cảnh báo & hành vi mới phát hiện trên Odoo 19
1. **Manifest thiếu key `author`:** Odoo 19 in cảnh báo `WARNING odoo.modules.module: Missing 'author' key in manifest for '<module>', defaulting to ''` cho cả 5 module (`cdpy_*` và `event_ai_assistant`). Không chặn cài đặt, nhưng nên bổ sung `"author": "CD-PY Group HOW"` ở sprint tiếp theo để log sạch.
2. **Cảnh báo cấu hình HTTP interface:** `WARNING odoo.tools.config: missing --http-interface/http_interface, using 0.0.0.0 by default, will change to 127.0.0.1 in 20.0` (chỉ là thông báo chuẩn bị cho Odoo 20).
3. **Khóa `ir_cron` khi gỡ module qua `odoo shell`:** Khi container `cd-py-odoo-1` đang chạy nền, gọi `button_immediate_uninstall()` từ `docker compose run --rm odoo odoo shell` gặp `UserError: Odoo is currently processing a scheduled action` (`SELECT FROM ir_cron FOR UPDATE`). Khắc phục bằng cách `docker compose stop odoo` trước khi gỡ qua CLI/shell rồi `docker compose start odoo` lại.

## 3. Kết luận
- Toàn bộ 9 module nền, 4 skeleton `cdpy_*` và `event_ai_assistant` cài, nâng cấp (`-u`), gỡ ngược phụ thuộc và cài lại sạch trên **Odoo 19.0 + PostgreSQL 16** (0 lỗi, không cần sửa code view/model).
- **Lưu ý thiết kế quan trọng nhất:** Trường `crm.lead.mobile` đã bị loại bỏ trong Odoo 19 — mọi logic trích xuất SĐT Lead ở `cdpy_crm_automation` phải dùng duy nhất trường `phone`.
- Giao diện web trực quan trên trình duyệt (`http://localhost:8069`, DB `odoo19`) **Chưa xác nhận** (mới kiểm chứng ở tầng CLI/ORM/`psql`).
