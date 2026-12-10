# ODOO-6: Khảo sát Model/View Odoo 18 Community & Thử nghiệm `_inherit`

## 1. Mục tiêu và phạm vi
- **Mục tiêu:** Khảo sát trực tiếp model, form view trên **Odoo 18 Community** (`18.0-20261203`, DB `odoo18` trong Docker) và thử kế thừa `_inherit` cho `addons/event_ai_assistant` *(đã chuẩn hóa từ `odoo_addons/` ở ODOO-15)*.
- **Hiện trạng DB `odoo18`** *(nguồn: `docker compose exec -T db psql -U odoo -d odoo18 -c "select name, state from ir_module_module ..."`)*:
  - Đã cài: `mail`, `event`, `crm`, `website`, `im_livechat`, `event_crm`, `website_livechat`, `event_ai_assistant`.
  - Chưa cài: `website_event`, `event_sale`.
- **Model vé đúng:** `event.event.ticket` (26 trường) và mẫu `event.type.ticket` (12 trường); không có `event.ticket` *(nguồn: `odoo shell` kiểm tra `env.registry.keys()`)*.

## 2. Khảo sát trường dữ liệu theo Model
*(Nguồn: `docker compose run --rm -T odoo odoo shell -d odoo18 --no-http` -> `env[<model>].fields_get(attributes=['string','type','relation','store','readonly'])`)*

### `event.event` (82 trường)
| Trường | Kiểu (Quan hệ) | Stored? | AI đọc? | Ghi chú |
| :--- | :--- | :---: | :---: | :--- |
| `name`, `date_begin`, `date_end`, `date_tz` | `char`, `datetime`, `selection` | Có | Có | Tên & lịch sự kiện (kèm `id` tránh trùng tên — `BR-01`) |
| `address_id` (`res.partner`), `address_inline` | `many2one`, `char` | Có / Không | Có | Địa điểm tổ chức |
| `stage_id` (`event.stage`), `active` | `many2one`, `boolean` | Có | Có | `website_published` **chưa xác nhận** (chưa cài `website_event`) |
| `seats_limited`, `seats_max` | `boolean`, `integer` | Có | Có | Sức chứa tối đa |
| `seats_available`, `seats_reserved`, `seats_used`, `event_registrations_open`, `event_registrations_sold_out` | `integer`, `boolean` | Không | Có | Computed realtime; đọc trực tiếp qua ORM |
| `event_ticket_ids` (`event.event.ticket`), `description`, `ticket_instructions` | `one2many`, `html` | Có | Có | Danh sách vé & mô tả công khai (strip HTML) |
| `note`, `registration_ids`, `lead_ids` | `html`, `one2many` | Có | Chỉ nội bộ | Chứa ghi chú BTC / **PII**; cấm lộ công khai (`BR-03`) |

### `event.event.ticket` (26 trường)
| Trường | Kiểu (Quan hệ) | Stored? | AI đọc? | Ghi chú |
| :--- | :--- | :---: | :---: | :--- |
| `name`, `description`, `event_id` (`event.event`) | `char`, `text`, `many2one` | Có | Có | Tên, mô tả hạng vé và sự kiện gắn kết |
| `start_sale_datetime`, `end_sale_datetime`, `seats_limited`, `seats_max` | `datetime`, `boolean`, `integer` | Có | Có | Thời gian mở/đóng bán & giới hạn vé |
| `seats_available`, `seats_reserved`, `seats_used`, `sale_available`, `is_launched`, `is_expired`, `is_sold_out` | `integer`, `boolean` | Không | Có | Computed realtime; kiểm tra tồn & trạng thái bán |
| `registration_ids` (`event.registration`) | `one2many` | Có | Chỉ nội bộ | Chứa **PII** người đăng ký |

*Lưu ý:* Trường giá vé (`price`/`product_id`) **chưa xác nhận** vì `event_sale` chưa cài.

### `event.registration` (56 trường) & `crm.lead` (118 trường)
| Model | Trường chính | Kiểu (Quan hệ) | Stored? | AI đọc? | Ghi chú |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `event.registration` | `name`, `email`, `phone`, `partner_id` (`res.partner`), `company_name`, `barcode` | `char`, `many2one` | Có | **Cấm công khai** | **[PII nhạy cảm]** Chỉ dùng nội bộ BTC (`BR-03`) |
| `event.registration` | `event_id`, `event_ticket_id`, `state`, `date_closed`, `lead_ids` | `many2one`, `selection`, `datetime`, `many2many` | Có | Nội bộ | Thống kê đăng ký/check-in |
| `crm.lead` | `contact_name`, `partner_name`, `email_from`, `phone`, `mobile`, `partner_id` | `char`, `many2one` | Có | Nội bộ | **[PII nhạy cảm]** Bắt buộc đủ Tên + Email/SĐT mới tạo Lead (`BR-02`) |
| `crm.lead` | `event_id` (`event.event`), `registration_ids`, `stage_id`, `priority`, `tag_ids`, `description`, `user_id`, `expected_revenue` | `many2one`, `many2many`, `selection`, `html`, `monetary` | Có | Nội bộ | `event_id`/`registration_ids` có sẵn từ `event_crm` |

## 3. Vị trí mở rộng giao diện
*(Nguồn: `ir.ui.view` trong `odoo shell` và XML tại `/usr/lib/python3/dist-packages/odoo/addons/{event,crm}/views/`)*

| Form | XML ID | Vị trí đề xuất | XPath | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| `event.event` | `event.view_event_form` | Nút `"Tóm tắt bằng AI"` trong `<header>`; tab `AI Assistant` trong `<notebook>` | `//header/field[@name='stage_id']` (`before`); `//notebook` (`inside`) | Tab: **đã thử**; nút header: đề xuất |
| `crm.lead` | `crm.crm_lead_view_form` | Nút `"AI gợi ý follow-up"` trong `<header>`; tab `AI Assistant` trong `<notebook>` | `//header/field[@name='stage_id']` (`before`); `//notebook` (`inside`) | Tab: **đã thử**; nút header: đề xuất |
| `event.registration` | `event.view_event_registration_form` | Tab `AI Assistant` trong `<notebook>` | `//notebook` (`inside`) | **Đã thử** |
| `event.event.ticket` | `event.event_event_ticket_form_view` | Không có `<header>`/`<notebook>`; chèn nhóm mới sau `<group>` trong `<sheet>` | `//sheet/group` (`after`) | **Đã xác nhận xpath, chưa cài thử** |

## 4. Kết quả thử `_inherit`
- **Code trong `addons/event_ai_assistant/`:** Thêm `_inherit` cho `event.event`, `crm.lead`, `event.registration` với trường `ai_summary = fields.Text(string="AI Summary", readonly=True)` (`models/event_event.py`, `models/crm_lead.py`, `models/event_registration.py`) và 3 view kế thừa chèn `<page name="ai_assistant" string="AI Assistant">` vào `//notebook`.
- **Nâng cấp:** `docker compose run --rm odoo odoo -d odoo18 -u event_ai_assistant --stop-after-init` → **Thành công** (`1.38s`, 0 lỗi).
- **Verify qua `odoo shell`:** Cả 3 model trả về `ai_summary` (`type='text'`, `store=True`, `readonly=True`) và `get_view(view_type='form')['arch']` đều chứa `ai_assistant` và `ai_summary`. Với `event.event_event_ticket_form_view` (`id=578`), `arch` xác nhận `has_sheet=True`, `has_sheet_group=True`, `has_header=False`, `has_notebook=False`.

## 5. Kết luận khả thi và Rủi ro
- **Kết luận:** Đã chứng minh khả năng mở rộng `_inherit` (model + form view) thành công trên `event.event`, `crm.lead` và `event.registration`; riêng form vé `event.event.ticket` không có `<header>`/`<notebook>` nên cần xpath riêng (`//sheet/group`) và **chưa cài thử**.
- **Rủi ro & lưu ý:**
  1. **`event_sale` chưa cài:** `event.event.ticket` hiện chưa có trường giá vé (`price` — **chưa xác nhận**); nhóm cần quyết định có cài `event_sale` hay không nếu AI phải trả lời giá vé.
  2. **`website_event` chưa cài:** `event.event` hiện chưa có `website_published` (**chưa xác nhận**) để lọc sự kiện nháp/công khai theo `BR-03`.
  3. **Bảo mật PII (`BR-03`):** `event.registration` và `crm.lead` chứa tên, email, SĐT, barcode; cấm dùng `sudo()` bừa bãi và không để luồng chatbot công khai truy vấn các model này.
  4. **Hiệu năng ORM:** Các trường computed `store=False` (`seats_available`, `is_sold_out`, `sale_available`) phải đọc theo batch qua ORM để tránh N+1 query.
