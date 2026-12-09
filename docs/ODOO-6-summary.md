# ODOO-6: Khảo sát kỹ thuật Model & View Odoo 18 Community và kiểm tra tính khả thi `_inherit`

## 1. Mục tiêu và phạm vi
- **Mục tiêu:** Khảo sát trực tiếp schema model, form view và thử nghiệm kế thừa `_inherit` trên **Odoo 18 Community** (`18.0-20261203`, DB `odoo18` chạy bằng Docker) làm cơ sở thiết kế `odoo_addons/event_ai_assistant` đọc dữ liệu Sự kiện/CRM qua ORM.
- **Hiện trạng module trong `odoo18`** *(nguồn: `docker compose exec -T db psql -U odoo -d odoo18 -c "select name, state from ir_module_module ..."`)*:
  - Đã cài (`installed`): `mail`, `event`, `crm`, `website`, `im_livechat`, `event_crm`, `website_livechat`, `event_ai_assistant`.
  - Chưa cài (`uninstalled`): `website_event`, `event_sale`.
- **Tên model vé chính xác:** `event.event.ticket` (26 trường) và mẫu vé `event.type.ticket` (12 trường); không có model `event.ticket` *(nguồn: `odoo shell` kiểm tra `env.registry.keys()`)*.

---

## 2. Khảo sát trường dữ liệu theo từng Model
*(Nguồn: `docker compose run --rm -T odoo odoo shell -d odoo18 --no-http` với `env[<model>].fields_get(attributes=['string','type','relation','store','readonly'])`)*

### 2.1. `event.event` (82 trường — chọn lọc trường nghiệp vụ chính)

| Tên trường | Nhãn | Kiểu | Quan hệ | Stored? | AI nên đọc? | Ghi chú |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| `name` | Event | `char` | — | Có | Có | Tên sự kiện (cần kèm `id`/`date_begin` tránh trùng tên — `BR-01`) |
| `date_begin` / `date_end` | Start / End Date | `datetime` | — | Có | Có | Lịch diễn ra sự kiện (kèm `date_tz`) |
| `address_id` / `address_inline` | Venue | `many2one` / `char` | `res.partner` | Có / Không | Có | Địa điểm tổ chức |
| `stage_id` / `active` | Stage / Active | `many2one` / `boolean` | `event.stage` | Có | Có | Lọc trạng thái; chú ý `website_published` **chưa xác nhận** do chưa cài `website_event` |
| `seats_limited` / `seats_max` | Limit / Maximum Attendees | `boolean` / `integer` | — | Có | Có | Sức chứa tối đa |
| `seats_available` / `seats_reserved` / `seats_used` | Available / Registrations / Attendees | `integer` | — | Không | Có | Computed realtime; đọc trực tiếp từ ORM để trả lời tồn vé |
| `event_registrations_open` / `event_registrations_sold_out` | Registration open / Sold Out | `boolean` | — | Không | Có | Trạng thái mở bán / hết vé |
| `event_ticket_ids` | Event Ticket | `one2many` | `event.event.ticket` | Có | Có | Danh sách loại vé của sự kiện |
| `description` / `ticket_instructions` | Description / Ticket Instructions | `html` | — | Có | Có | Nội dung mô tả công khai (cần strip HTML trước khi đưa vào prompt) |
| `note` | Note | `html` | — | Có | Chỉ nội bộ | Ghi chú nội bộ BTC; **cấm** lộ ra chatbot công khai (`BR-03`) |
| `organizer_id` / `user_id` | Organizer / Responsible | `many2one` | `res.partner` / `res.users` | Có | Có (hạn chế) | Chỉ đọc tên hiển thị; không lộ email/SĐT cá nhân |
| `registration_ids` / `lead_ids` | Attendees / Leads | `one2many` | `event.registration` / `crm.lead` | Có | Chỉ nội bộ | Chứa **PII**; chatbot công khai chỉ được đọc số đếm (`seats_*`), không đọc danh sách |

### 2.2. `event.event.ticket` (26 trường — model vé)

| Tên trường | Nhãn | Kiểu | Quan hệ | Stored? | AI nên đọc? | Ghi chú |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| `name` / `description` | Name / Description | `char` / `text` | — | Có | Có | Tên và mô tả hạng vé |
| `event_id` | Event | `many2one` | `event.event` | Có | Có | Khóa gắn vé với sự kiện |
| `start_sale_datetime` / `end_sale_datetime` | Registration Start / End | `datetime` | — | Có | Có | Khung thời gian mở/đóng bán vé |
| `seats_limited` / `seats_max` | Limit / Maximum Attendees | `boolean` / `integer` | — | Có | Có | Giới hạn số lượng vé |
| `seats_available` / `seats_reserved` / `seats_used` | Available / Reserved / Used Seats | `integer` | — | Không | Có | Computed realtime; dùng kiểm tra vé còn trống |
| `sale_available` / `is_launched` / `is_expired` / `is_sold_out` | Is Available / Launched / Expired / Sold Out | `boolean` | — | Không | Có | Cờ kiểm tra điều kiện bán vé tức thời |
| `registration_ids` | Registrations | `one2many` | `event.registration` | Có | Chỉ nội bộ | Liên kết người đăng ký (**PII**) |

> **Lưu ý giá vé:** Trường `price` / `product_id` **chưa tồn tại** trên `event.event.ticket` trong DB `odoo18` hiện tại (chưa cài `event_sale`) — trạng thái: **chưa xác nhận** cho tới khi cài `event_sale`.

### 2.3. `event.registration` (56 trường — đăng ký tham dự)

| Tên trường | Nhãn | Kiểu | Quan hệ | Stored? | AI nên đọc? | Ghi chú |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| `name` | Attendee Name | `char` | — | Có | **Không (Công khai)** | **[NHẠY CẢM - PII]** Tên người tham dự; chỉ dùng cho BTC nội bộ (`BR-03`) |
| `email` / `phone` | Email / Phone | `char` | — | Có | **Không (Công khai)** | **[NHẠY CẢM - PII]** Thông tin liên hệ khách; tuyệt đối cấm lộ cho khách khác |
| `partner_id` / `company_name` | Booked by / Company Name | `many2one` / `char` | `res.partner` | Có | **Không (Công khai)** | **[NHẠY CẢM - PII]** Hồ sơ người đặt vé |
| `barcode` | Barcode | `char` | — | Có | **Không** | **[NHẠY CẢM]** Mã check-in duy nhất của từng vé |
| `event_id` / `event_ticket_id` | Event / Ticket Type | `many2one` | `event.event` / `event.event.ticket` | Có | Thống kê nội bộ | Dùng tổng hợp số lượng theo sự kiện/loại vé |
| `state` / `date_closed` | Status / Attended Date | `selection` / `datetime` | — | Có | Thống kê nội bộ | Trạng thái đăng ký & thời điểm check-in |
| `lead_ids` | Leads | `many2many` | `crm.lead` | Có | Chỉ nội bộ | Liên kết Lead do `event_crm` tạo |

### 2.4. `crm.lead` (118 trường — Lead / Cơ hội)

| Tên trường | Nhãn | Kiểu | Quan hệ | Stored? | AI nên đọc? | Ghi chú |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| `name` | Opportunity | `char` | — | Có | Chỉ nội bộ | Tiêu đề Lead/Cơ hội (AI có thể tạo mới khi đủ điều kiện `BR-02`) |
| `contact_name` / `partner_name` | Contact / Company Name | `char` | — | Có | Chỉ nội bộ | **[NHẠY CẢM - PII]** Tên khách / công ty |
| `email_from` / `phone` / `mobile` | Email / Phone / Mobile | `char` | — | Có | Chỉ nội bộ | **[NHẠY CẢM - PII]** Bắt buộc đủ Tên + Email/SĐT mới tạo Lead (`BR-02`) |
| `partner_id` | Customer | `many2one` | `res.partner` | Có | Chỉ nội bộ | **[NHẠY CẢM - PII]** Khách hàng liên kết |
| `event_id` / `registration_ids` | Source Event / Source Registrations | `many2one` / `many2many` | `event.event` / `event.registration` | Có | Chỉ nội bộ | Đã có sẵn nhờ module `event_crm` được cài tự động |
| `stage_id` / `type` / `priority` | Stage / Type / Priority | `many2one` / `selection` | `crm.stage` | Có | Chỉ nội bộ | Cột pipeline CRM & mức ưu tiên (sao) |
| `tag_ids` / `description` | Tags / Notes | `many2many` / `html` | `crm.tag` | Có | Chỉ nội bộ | Gắn tag nhu cầu & lưu tóm tắt hội thoại chat |
| `user_id` / `team_id` / `expected_revenue` | Salesperson / Sales Team / Expected Revenue | `many2one` / `monetary` | `res.users` / `crm.team` | Có | Chỉ nội bộ | Phân công nhân viên CSKH/Sales & doanh thu dự kiến |

---

## 3. Khảo sát vị trí mở rộng Form View (Odoo 18)
*(Nguồn: truy vấn `ir.ui.view` trong `odoo shell` và đọc file XML trong container `/usr/lib/python3/dist-packages/odoo/addons/`)*

| Model | XML ID (Primary Form) | File nguồn trong container | `<header>` / `<notebook>` | XPath đề xuất |
| :--- | :--- | :--- | :--- | :--- |
| `event.event` | `event.view_event_form` | `event/views/event_event_views.xml` | Có `<header>` (`stage_id`), `<notebook>` (4 tab: `tickets`, `event_communication`, `questions`, `event_notes`), `<chatter/>` | Nút: `//header/field[@name='stage_id']` (`before`); Tab: `//notebook` (`inside`); Trường: `//field[@name='tag_ids']` (`after`) |
| `event.registration` | `event.view_event_registration_form` | `event/views/event_registration_views.xml` | Có `<header>` (`state`), `<notebook>` (1 tab: `questions`), `<chatter/>` | Nút: `//header/field[@name='state']` (`before`); Tab: `//notebook` (`inside`); Trường: `//field[@name='event_ticket_id']` (`after`) |
| `event.event.ticket` | `event.event_event_ticket_form_view` *(ngoài ra có `event.event_event_ticket_view_form_from_event` priority 20)* | `event/views/event_ticket_views.xml` | **Không có** `<header>`, **không có** `<notebook>`, **không có** `<chatter/>` | Trường: `//field[@name='seats_max']` (`after`); Nhóm mới: `//sheet/group` (`after`) |
| `crm.lead` | `crm.crm_lead_view_form` | `crm/views/crm_lead_views.xml` | Có `<header>` (`stage_id`), `<notebook>` (3 tab: `internal_notes`, `extra`, `lead`), `<chatter/>` | Nút: `//header/field[@name='stage_id']` (`before`); Tab: `//notebook` (`inside`); Trường: `//field[@name='tag_ids']` (`after`) |

---

## 4. Kết quả thử nghiệm tính khả thi `_inherit`
- **Thay đổi trong `odoo_addons/event_ai_assistant/`:**
  - `models/event_event.py`: kế thừa `_inherit = "event.event"`, thêm `ai_summary = fields.Text(string="AI Summary")`.
  - `views/event_event_views.xml`: kế thừa `event.view_event_form`, chèn `<page name="ai_assistant" string="AI Assistant">` chứa `ai_summary` vào `//notebook`.
  - Cập nhật `models/__init__.py` và `__manifest__.py`.
- **Lệnh nâng cấp & kết quả:**
  - Chạy `docker compose run --rm odoo odoo -d odoo18 -u event_ai_assistant --stop-after-init` → **Thành công** (exit code `0`, nạp `event_ai_assistant` trong `0.60s`, không lỗi XML/Python).
- **Kiểm tra trong `odoo shell -d odoo18 --no-http`:**
  - `env['event.event'].fields_get(['ai_summary'])` → `{'ai_summary': {'readonly': False, 'store': True, 'string': 'AI Summary', 'type': 'text'}}`.
  - `'ai_assistant' in env['event.event'].get_view(view_type='form')['arch']` → `True` (chứa đủ `<page name="ai_assistant" string="AI Assistant">` và `<field name="ai_summary"/>`).

---

## 5. Kết luận khả thi và Rủi ro
- **Kết luận:** **Khả thi hoàn toàn** trên Odoo 18 Community. Cơ chế `_inherit` model và kế thừa QWeb/XML view hoạt động ổn định, đồng thời `event_crm` đã nối sẵn `crm.lead.event_id` và `crm.lead.registration_ids` nên không cần tự xây lại liên kết Sự kiện–CRM.
- **Rủi ro & lưu ý kỹ thuật:**
  1. **Thiếu module `website_event` và `event_sale` trong DB hiện tại:** Cần cài thêm `website_event` (để có trang `/event` và cờ `website_published` lọc sự kiện nháp/nội bộ theo `BR-03`) và `event_sale` (nếu cần đọc giá vé `price` trên `event.event.ticket`).
  2. **Rò rỉ PII (`BR-03`):** `event.registration` và `crm.lead` chứa trực tiếp tên, email, SĐT, barcode. Luồng chatbot công khai bắt buộc chỉ truy vấn whitelist trường an toàn của `event.event` / `event.event.ticket`, tuyệt đối không cấp quyền đọc `event.registration` hay `crm.lead` và không lạm dụng `sudo()`.
  3. **Trường computed `store=False`:** Các trường tồn vé (`seats_available`, `is_sold_out`, `sale_available`) không lưu DB nên không thể dùng trực tiếp trong SQL thô; phải đọc qua Odoo ORM theo lô (batch) để tránh N+1 query.
  4. **Form `event.event.ticket` không có `<header>`/`<notebook>`:** Nếu mở rộng giao diện vé, cần kế thừa vào `<group>` và lưu ý cả 2 view (`event_event_ticket_form_view` và `event_event_ticket_view_form_from_event`).

