# TÀI LIỆU ĐẶC TẢ CƠ SỞ DỮ LIỆU (DATABASE SPECIFICATION)
# HỆ THỐNG QUẢN LÝ SỰ KIỆN & CRM TÍCH HỢP AI TRÊN ODOO 19 COMMUNITY (`CD-PY`)

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`) |
| **Loại tài liệu** | Database Design Specification (DDS) & Data Dictionary — Bản điều chỉnh theo repo `CD-PY` |
| **Phiên bản** | 2.0 (Hiệu chỉnh từ bản v1.0 bỏ PgBouncer/pgvector sang kiến trúc 4 module `cdpy_*` trên Odoo 19) |
| **Ngày cập nhật** | 10/12/2026 |
| **Hệ quản trị CSDL** | **PostgreSQL 16** (`postgres:16` / Local, quản lý qua **Odoo 19.0 ORM**) |
| **Connection Pooler** | Kết nối trực tiếp qua Odoo 19 DB pool (không dùng PgBouncer) |
| **Extensions bổ sung** | Không bắt buộc `pgvector` (chỉ dùng extension mặc định của PostgreSQL 16 cho Odoo 19) |
| **Tài liệu tham chiếu** | `Tai_lieu_thiet_ke_he_thong_quan_ly_su_kien_Odoo19_AI.md`, `AGENTS.md`, `ODOO-7_directory-map.md` |

> **Ghi chú hiệu chỉnh so với bản `.docx` gốc (v1.0):**
> 1. **Rút gọn hạ tầng CSDL:** Sử dụng **Odoo 19.0 Community + PostgreSQL 16**, loại bỏ PgBouncer và `pgvector` ngoài phạm vi triển khai.
> 2. **Đúng kiến trúc Installable Module (`cdpy_*`):** Loại bỏ hoàn toàn các schema tách rời (`ai_schema`, `integration_schema`, `reporting_schema`), các bảng microservices (`outbox_event`, `webhook_receipt`, `anomalous_order_queue`, `einvoice_record`, `ai_knowledge_chunk`), và các bảng ngoài phạm vi 19 buổi (`event_ticket_hold`, `event_qr_token`, `event_checkin_offline`, `event_booth_booking`, `event_sponsor_agreement`, `event_budget_line`). Toàn bộ dữ liệu nằm trong schema `public` và được quản lý 100% thông qua **Odoo 19 ORM**.

---

## 1. TỔNG QUAN KIẾN TRÚC DỮ LIỆU

### 1.1 Nguyên tắc thiết kế dữ liệu
1. **Odoo 19 ORM là nguồn sự thật duy nhất (Single Source of Truth):** Mọi bảng chuẩn và bảng mở rộng đều nằm trong schema `public` của database Odoo (`cdpy_odoo19_dev` hoặc tên DB local cấu hình trong `.env`).
2. **Truy cập qua ORM & Phân quyền chuẩn (`BR-03`):** Không kết nối SQL trực tiếp từ bên ngoài; mọi thao tác đọc/ghi của AI đều đi qua Odoo ORM trong tiến trình của 4 module `cdpy_*`, tuân thủ `ir.model.access.csv` và `ir.rule`, cấm lạm dụng `sudo()` ở luồng công khai.
3. **Kế thừa tối đa bảng chuẩn (`_inherit`):** Tái sử dụng `event_event`, `event_event_ticket`, `event_registration`, `res_partner`, `crm_lead`, `im_livechat_channel`, `discuss_channel`, `mail_message` của Odoo 19 Community; chỉ tạo bảng mới (`_name`) khi thực sự cần lưu trạng thái nghiệp vụ riêng (cổng `G1–G5`, nhật ký sự cố, log AI, bản nháp khuyến mãi).
4. **Chuẩn hóa kiểu dữ liệu Odoo 19 / PostgreSQL 16:**
   - Thời gian lưu UTC (`TIMESTAMP` / `Datetime` theo chuẩn ORM Odoo 19), hiển thị theo múi giờ người dùng (`Asia/Ho_Chi_Minh`).
   - Trường dịch đa ngôn ngữ trong Odoo 19 sử dụng kiểu `JSONB` (ví dụ `event_event.name`, `event_event_ticket.name`).
   - Tiền tệ theo chuẩn `res.currency` của Odoo (`NUMERIC`).

### 1.2 Cấu hình kết nối PostgreSQL 16 (Theo `.env.example` & `config/odoo.conf.example`)
| Tham số | Giá trị mặc định dev (`CD-PY`) | Ghi chú |
| :--- | :--- | :--- |
| `db_host` / `ODOO_DB_HOST` | `127.0.0.1` | PostgreSQL 16 local hoặc container `postgres:16` |
| `db_port` / `ODOO_DB_PORT` | `5432` | Cổng PostgreSQL mặc định |
| `db_user` / `ODOO_DB_USER` | `odoo` | User sở hữu database Odoo |
| `db_name` / `ODOO_DB_NAME` | `cdpy_odoo19_dev` | Database phát triển và kiểm thử riêng của dự án |

---

## 2. SƠ ĐỒ QUAN HỆ THỰC THỂ (ERD) TỔNG THỂ

```mermaid
erDiagram
    EVENT_STAGE ||--o{ EVENT_EVENT : "stage_id"
    EVENT_EVENT ||--o{ EVENT_EVENT_TICKET : "event_id"
    EVENT_EVENT ||--o{ EVENT_REGISTRATION : "event_id"
    EVENT_EVENT_TICKET ||--o{ EVENT_REGISTRATION : "event_ticket_id"
    RES_PARTNER ||--o{ EVENT_REGISTRATION : "partner_id"

    EVENT_EVENT ||--o{ CDPY_EVENT_GATE : "event_id (G1..G5)"
    EVENT_EVENT ||--o{ CDPY_EVENT_INCIDENT : "event_id"

    IM_LIVECHAT_CHANNEL ||--o{ DISCUSS_CHANNEL : "livechat_channel_id"
    EVENT_EVENT ||--o{ DISCUSS_CHANNEL : "cdpy_event_id"

    DISCUSS_CHANNEL ||--o{ CRM_LEAD : "cdpy_channel_id"
    RES_PARTNER ||--o{ CRM_LEAD : "partner_id"
    EVENT_EVENT ||--o{ CRM_LEAD : "cdpy_event_id"

    EVENT_EVENT ||--o{ CDPY_CRM_PROMO_DRAFT : "event_id"
    CRM_LEAD ||--o{ CDPY_CRM_PROMO_DRAFT : "lead_id"
    RES_PARTNER ||--o{ CDPY_CRM_PROMO_DRAFT : "partner_id"

    EVENT_EVENT ||--o{ CDPY_AI_LOG : "event_id"
    RES_USERS ||--o{ CDPY_AI_LOG : "actor_user_id"
```

---

## 3. TỪ ĐIỂN DỮ LIỆU CHI TIẾT (DATA DICTIONARY)

> **Quy ước đặt tên trường mở rộng:** Toàn bộ trường tùy chỉnh thêm vào model chuẩn Odoo 19 sử dụng tiền tố **`cdpy_`** để tránh xung đột với core Odoo và các module bên thứ ba.

### 3.1 Nhóm 1: Các Model chuẩn Odoo 19 được kế thừa (`_inherit`)

#### Bảng 3.1.1: `event_event` (Model `event.event` — mở rộng bởi `cdpy_event_workflow`)
Kế thừa model chuẩn `event.event` của Odoo 19 Community. Giữ nguyên các trường lõi (`name` JSONB, `stage_id`, `date_begin`, `date_end`, `seats_max`, `seats_limited`, `seats_available`, `website_published`, `address_id`), bổ sung các trường quản trị vòng đời 6 giai đoạn & `G1–G5`:

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Ràng buộc / Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` (PK) | Auto | Khóa chính chuẩn Odoo `event.event`. |
| `name` | `JSONB` (`fields.Char` translate) | `NOT NULL` | Tên sự kiện đa ngôn ngữ chuẩn Odoo 19. |
| `stage_id` | `INTEGER` FK → `event_stage(id)` | `ondelete='restrict'` | Trạng thái Kanban: `Mới`, `Đã đặt`, `Đã thông báo`, `Kết thúc`, `Đã hủy`. |
| `website_published` | `BOOLEAN` | `FALSE` | Cờ công khai lên `/event` (chỉ được bật khi cổng `G3` đạt `approved`). |
| `cdpy_current_gate` | `VARCHAR(8)` (`Selection`) | `'G1'`, `'G2'`, `'G3'`, `'G4'`, `'G5'`, `NULL` | Mã cổng kiểm soát cao nhất đã được phê duyệt. |
| `cdpy_gate_ids` | `One2many` → `cdpy.event.gate` | - | Danh sách 5 bản ghi cổng kiểm soát `G1–G5` của sự kiện. |
| `cdpy_incident_ids` | `One2many` → `cdpy.event.incident` | - | Nhật ký sự cố ghi nhận trong quá trình chuẩn bị/tổ chức. |
| `cdpy_cancel_reason` | `TEXT` | `NULL` | Lý do hủy sự kiện (bắt buộc nhập khi chuyển sang `Đã hủy`). |
| `cdpy_schedule_conflict_note` | `TEXT` | `NULL` | Cảnh báo trùng ngày/địa điểm với sự kiện khác đang hoạt động. |
| `cdpy_ai_brief_summary` | `TEXT` | `NULL` | Tóm tắt nhanh ngữ cảnh/tiến độ phục vụ AI Trợ lý BTC. |

#### Bảng 3.1.2: `event_event_ticket` (Model `event.event.ticket` — đọc qua ORM bởi `cdpy_ai_livechat` & `cdpy_event_workflow`)
Không thay đổi cấu trúc bảng chuẩn Odoo 19. Lưu ý quan trọng khi kiểm chứng trên Odoo 19:
- `seats_reserved`, `seats_used`, `seats_available` là **trường tính toán (`compute`)** của Odoo `event`; tuyệt đối **không** ghi đè trực tiếp cột `seats_reserved` bằng SQL.
- Khi AI cần trả lời tồn vé thời gian thực (`BR-01`), `services/event_context.py` đọc trực tiếp qua ORM:

| Tên cột / Field ORM | Kiểu | Mô tả sử dụng trong `CD-PY` |
| :--- | :--- | :--- |
| `id`, `event_id` | `INTEGER` | Định danh hạng vé thuộc sự kiện. |
| `name` | `JSONB` | Tên hạng vé (VIP, Standard, Miễn phí...). |
| `price` | `NUMERIC` | Giá vé công bố (cung cấp bởi `event_product` theo `ODOO-14_architecture.md`; hoặc 0 nếu miễn phí; chỉ cài `event_sale` tùy chọn khi cần luồng đơn bán hàng `sale.order`). |
| `seats_max` | `INTEGER` | Số lượng tối đa của hạng vé (`0` nếu không giới hạn). |
| `seats_available` | `INTEGER` (computed) | Số vé còn khả dụng thực tế tại thời điểm truy vấn ORM. |
| `start_sale_datetime`, `end_sale_datetime` | `TIMESTAMP` | Thời gian mở/đóng bán vé để AI thông báo chính xác. |

#### Bảng 3.1.3: `event_registration` (Model `event.registration` — dùng chuẩn Odoo 19)
Tái sử dụng hoàn toàn bảng chuẩn `event_registration` của Odoo 19 (`event_id`, `event_ticket_id`, `partner_id`, `name`, `email`, `phone`, `state`: `'draft'`, `'open'`, `'done'`, `'cancel'`).
- Phục vụ BTC hỏi số lượng người đăng ký/check-in (`_read_group` theo `state`) và nhân viên quầy tra cứu nhanh vé khách hàng.
- **Không** lộ trường `email`, `phone`, `name` của người tham dự khác ra chatbot công khai (`/event`) theo quy tắc **`BR-03`**.

#### Bảng 3.1.4: `discuss_channel` (Model `discuss.channel` — mở rộng bởi `cdpy_ai_livechat`)
> **Lưu ý phiên bản Odoo 19:** Từ Odoo 17–19, mô hình kênh thảo luận & Live Chat là `discuss.channel` (thay cho `mail.channel` ở các phiên bản cũ). Cần giữ đúng tên model `discuss.channel` khi `_inherit`.

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` (PK) | Auto | Khóa chính phiên chat Live Chat / Thảo luận. |
| `livechat_channel_id` | `INTEGER` FK → `im_livechat_channel` | `NULL` | Kênh Live Chat chuẩn trên website `/event`. |
| `cdpy_event_id` | `INTEGER` FK → `event_event(id)` | `NULL`, `index=True` | Sự kiện gắn chặt với phiên chat (`BR-01`) để không nhầm lẫn sự kiện trùng tên. |
| `cdpy_ai_mode` | `VARCHAR(16)` (`Selection`) | `'ai_active'` | `ai_active`, `handed_off`, `ai_disabled`. |
| `cdpy_handoff_reason` | `VARCHAR(64)` | `NULL` | Lý do chuyển nhân viên (`customer_request`, `complaint`, `out_of_scope`, `ai_error`). |
| `cdpy_handoff_at` | `TIMESTAMP` | `NULL` | Thời điểm bàn giao phiên sang nhân viên Thảo luận (`BR-05`). |
| `cdpy_sentiment_label` | `VARCHAR(16)` (`Selection`) | `'neutral'` | Kết quả phân tích cảm xúc phiên chat (`positive`, `neutral`, `negative`). |
| `cdpy_ai_conversation_summary` | `TEXT` | `NULL` | Tóm tắt ngắn gọn nội dung chat để gắn vào CRM Lead hoặc hỗ trợ nhân viên tiếp quản. |
| `cdpy_lead_id` | `INTEGER` FK → `crm_lead(id)` | `NULL` | Tham chiếu ngược tới Lead đã tạo từ phiên chat (chống tạo Lead trùng). |

#### Bảng 3.1.5: `crm_lead` (Model `crm.lead` — mở rộng bởi `cdpy_crm_automation`)
Kế thừa model chuẩn `crm.lead` (4 cột mặc định: `Mới → Đủ điều kiện → Đề xuất → Đạt`, cùng các trường chuẩn `contact_name`, `name` [Cơ hội], `email_from`, `phone`, `expected_revenue`, `priority`, `tag_ids`, `description`):

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `cdpy_event_id` | `INTEGER` FK → `event_event(id)` | `NULL`, `index=True` | Sự kiện mà khách quan tâm / phát sinh nhu cầu. |
| `cdpy_livechat_channel_id` | `INTEGER` FK → `discuss_channel(id)` | `NULL` | Phiên Live Chat gốc đã sinh ra Lead này. |
| `cdpy_ai_qualified` | `BOOLEAN` | `FALSE` | Đánh dấu Lead đã qua kiểm tra hợp lệ `BR-02` (Tên thật + Email/SĐT + nhu cầu). |
| `cdpy_ai_priority_reason` | `VARCHAR(255)` | `NULL` | Lý do AI gợi ý gắn sao ưu tiên (`1–3 sao`) và Tag (*Tài trợ*, *Vé nhóm*, *Thuê tổ chức*). |
| `cdpy_ai_chat_summary` | `TEXT` | `NULL` | Tóm tắt đoạn chat đính kèm giúp Sales nắm ngay bối cảnh khi nhận thẻ ở cột `Mới`. |

---

### 3.2 Nhóm 2: Các Model tùy chỉnh mới (`_name` trong 4 module `cdpy_*`)

#### Bảng 3.2.1: `cdpy_ai_log` (Model `cdpy.ai.log` — thuộc `cdpy_core_ai`)
Lưu vết kiểm toán mọi lần gọi Gemini API, phục vụ theo dõi chi phí, độ trễ và xử lý fallback (`BR-05`). Không lưu API key hay nội dung PII thô.

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Ràng buộc / Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` (PK) | Auto | Khóa chính. |
| `correlation_id` | `VARCHAR(64)` | `NOT NULL`, `index=True` | Mã truy vết cho mỗi lượt gọi AI. |
| `feature_module` | `VARCHAR(32)` | `NOT NULL` | `ai_livechat`, `event_workflow`, `crm_automation`. |
| `provider` | `VARCHAR(32)` | `'gemini'` | Nhà cung cấp AI đang cấu hình. |
| `model_name` | `VARCHAR(64)` | `'gemini-3.5-flash-lite'` | Tên model đã gọi. |
| `event_id` | `INTEGER` FK → `event_event(id)` | `NULL`, `ondelete='set null'` | Sự kiện ngữ cảnh (nếu có). |
| `actor_user_id` | `INTEGER` FK → `res_users(id)` | `NULL` | Người dùng kích hoạt (hoặc `Public user` với khách `/event`). |
| `status` | `VARCHAR(20)` | `NOT NULL` | `success`, `timeout`, `api_error`, `invalid_output`, `disabled`. |
| `fallback_triggered` | `BOOLEAN` | `FALSE` | Có kích hoạt chuyển nhân viên/fallback hay không. |
| `latency_ms` | `INTEGER` | `0` | Thời gian phản hồi tính bằng mili-giây. |
| `prompt_tokens` | `INTEGER` | `0` | Số token đầu vào (nếu API trả về). |
| `completion_tokens` | `INTEGER` | `0` | Số token đầu ra (nếu API trả về). |
| `error_summary` | `VARCHAR(500)` | `NULL` | Thông báo lỗi đã loại bỏ API key và dữ liệu nhạy cảm. |
| `create_date` | `TIMESTAMP` | Auto (`Odoo`) | Thời điểm gọi AI. |

#### Bảng 3.2.2: `cdpy_event_gate` (Model `cdpy.event.gate` — thuộc `cdpy_event_workflow`)
Quản lý 5 cổng kiểm soát `G1–G5` gắn với vòng đời sự kiện.

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Ràng buộc / Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` (PK) | Auto | Khóa chính. |
| `event_id` | `INTEGER` FK → `event_event(id)` | `NOT NULL`, `ondelete='cascade'` | Sự kiện được kiểm soát. |
| `gate_code` | `VARCHAR(4)` | `NOT NULL`, `'G1'..'G5'` | Mã cổng kiểm soát. |
| `state` | `VARCHAR(16)` | `NOT NULL`, `'pending'` | `pending`, `submitted`, `approved`, `rejected`. |
| `checklist_note` | `TEXT` | `NULL` | Tóm tắt điều kiện đạt/thiếu khi trình duyệt cổng. |
| `submitted_by` | `INTEGER` FK → `res_users(id)` | `NULL` | Nhân sự trình duyệt. |
| `approver_id` | `INTEGER` FK → `res_users(id)` | `NULL` | Trưởng ban / PM duyệt hoặc từ chối. |
| `approved_at` | `TIMESTAMP` | `NULL` | Thời điểm duyệt cổng. |
| `note` | `TEXT` | `NULL` | Ghi chú duyệt hoặc lý do từ chối. |

- **SQL Constraint:** `UNIQUE (event_id, gate_code)` — Mỗi sự kiện có đúng một bản ghi kiểm soát cho mỗi cổng `G1–G5`.

#### Bảng 3.2.3: `cdpy_event_incident` (Model `cdpy.event.incident` — thuộc `cdpy_event_workflow`)
Nhật ký sự cố của BTC trong quá trình chuẩn bị và ngày diễn ra sự kiện.

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Ràng buộc / Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` (PK) | Auto | Khóa chính. |
| `event_id` | `INTEGER` FK → `event_event(id)` | `NOT NULL`, `ondelete='cascade'`, `index=True` | Sự kiện phát sinh sự cố. |
| `title` | `VARCHAR(255)` | `NOT NULL` | Tiêu đề ngắn gọn của sự cố. |
| `severity` | `VARCHAR(16)` | `NOT NULL`, `'medium'` | `low`, `medium`, `critical`. |
| `occurred_at` | `TIMESTAMP` | `NOT NULL` | Thời điểm xảy ra sự cố. |
| `reported_by` | `INTEGER` FK → `res_users(id)` | `NOT NULL` | Người ghi nhận (hỗ trợ tạo nhanh qua AI Trợ lý BTC nhưng gắn user thật). |
| `owner_id` | `INTEGER` FK → `res_users(id)` | `NULL` | Người chịu trách nhiệm xử lý. |
| `description` | `TEXT` | `NOT NULL` | Mô tả chi tiết sự cố. |
| `action_taken` | `TEXT` | `NULL` | Biện pháp khắc phục đã thực hiện. |
| `state` | `VARCHAR(20)` | `NOT NULL`, `'open'` | `open`, `investigating`, `resolved`, `closed`. |

#### Bảng 3.2.4: `cdpy_crm_promo_draft` (Model `cdpy.crm.promo.draft` — thuộc `cdpy_crm_automation`)
Lưu bản nháp email/tin nhắn khuyến mãi hoặc nhắc lịch do AI soạn, đảm bảo nguyên tắc **`BR-04` (Con người duyệt trước khi gửi)** và chống gửi trùng.

| Tên cột / Field ORM | Kiểu PostgreSQL / Odoo | Ràng buộc / Mặc định | Mô tả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` (PK) | Auto | Khóa chính. |
| `event_id` | `INTEGER` FK → `event_event(id)` | `NOT NULL`, `ondelete='cascade'`, `index=True` | Sự kiện được quảng bá / nhắc lịch. |
| `lead_id` | `INTEGER` FK → `crm_lead(id)` | `NULL`, `ondelete='set null'` | Lead mục tiêu (nếu gửi từ CRM). |
| `partner_id` | `INTEGER` FK → `res_partner(id)` | `NULL`, `ondelete='set null'` | Khách hàng nhận tin (có Email hợp lệ). |
| `draft_type` | `VARCHAR(20)` | `NOT NULL`, `'promo'` | `promo` (khuyến mãi) hoặc `reminder` (nhắc lịch). |
| `promo_code` | `VARCHAR(32)` | `NULL` | Mã ưu đãi đính kèm (ví dụ: `GIAM20`). |
| `recipient_email` | `VARCHAR(255)` | `NOT NULL` | Email người nhận đã xác thực. |
| `subject` | `VARCHAR(255)` | `NOT NULL` | Tiêu đề email do AI gợi ý (nhân viên sửa được). |
| `body_html` | `TEXT` | `NOT NULL` | Nội dung cá nhân hóa do AI soạn dựa trên lịch sử hội thoại. |
| `state` | `VARCHAR(16)` | `NOT NULL`, `'draft'` | `draft` → `approved` → `sent` / `cancelled`. |
| `approved_by` | `INTEGER` FK → `res_users(id)` | `NULL` | Nhân viên bấm xác nhận duyệt gửi (`BR-04`). |
| `sent_at` | `TIMESTAMP` | `NULL` | Thời điểm gửi thành công qua Odoo `mail` và ghi vào Chatter. |

---

## 4. CHIẾN LƯỢC INDEX & HIỆU NĂNG ORM ODOO 19

### 4.1 Index trên PostgreSQL 16 (Khai báo qua `index=True` trong Python ORM)
| Bảng | Cột đánh Index | Mục đích truy vấn |
| :--- | :--- | :--- |
| `discuss_channel` | `cdpy_event_id` | Truy vấn nhanh toàn bộ phiên Live Chat theo từng sự kiện để phân tích `☹️` hoặc câu hỏi lặp. |
| `crm_lead` | `cdpy_event_id`, `email_from`, `phone` | Hỗ trợ kiểm tra trùng Lead theo sự kiện/Email/SĐT trước khi tạo thẻ vào cột `Mới`. |
| `cdpy_event_gate` | `(event_id, gate_code)` (Unique) | Tra cứu tức thời trạng thái cổng `G1–G5` khi chuyển stage hoặc bật mở bán. |
| `cdpy_event_incident` | `event_id`, `state` | Đếm sự cố còn mở khi kiểm tra cổng `G5` hoặc hiển thị Dashboard BTC. |
| `cdpy_ai_log` | `correlation_id`, `create_date` | Theo dõi lỗi API, tỷ lệ fallback và thống kê độ trễ. |
| `cdpy_crm_promo_draft` | `(event_id, recipient_email, promo_code)` | Kiểm tra tránh soạn/gửi trùng mã khuyến mãi cho cùng một khách. |

### 4.2 Quy tắc viết truy vấn ORM (Theo `AGENTS.md` §6.6)
- **Tránh N+1 Query:** Không gọi `search()` hoặc `search_count()` bên trong vòng lặp `for rec in records:`.
- **Dùng `_read_group` / `read_group`:** Khi tính tổng số người đăng ký theo trạng thái (`draft`, `open`, `done`) hoặc thống kê sự cố/phiên chat trên Dashboard và AI Trợ lý BTC, bắt buộc dùng `_read_group` một lần thay vì lặp từng sự kiện.
- **Giới hạn tập dữ liệu ngữ cảnh AI:** Khi nạp danh sách sự kiện hoặc hạng vé vào `cdpy_ai_livechat`, chỉ lấy các trường cần thiết (`search_read` với `fields=[...]`, `limit=...`) của sự kiện `website_published=True`.

---

## 5. TOÀN VẸN DỮ LIỆU & PHÂN TÁCH QUYỀN Ở TẦNG ORM

1. **Ràng buộc cổng `G1–G5` (`cdpy_event_workflow`):**
   - Không cho bật `website_published = True` hoặc chuyển sang trạng thái `Đã thông báo` (`Announced`) nếu cổng `G3` chưa có trạng thái `approved`.
   - Không cho chuyển sang `Đã hủy` (`Cancelled`) nếu `cdpy_cancel_reason` để trống.
2. **Chống Lead rác & Trùng lặp (`cdpy_crm_automation` — `BR-02`):**
   - Chỉ tạo `crm.lead` khi `contact_name` khác rỗng, có ít nhất `email_from` hợp lệ hoặc `phone` hợp lệ, và có `cdpy_ai_chat_summary` thể hiện nhu cầu rõ ràng.
   - Kiểm tra trước xem `discuss_channel.cdpy_lead_id` đã tồn tại chưa hoặc đã có Lead mở cùng `email_from`/`phone` cho cùng `cdpy_event_id` chưa để cập nhật thay vì tạo trùng.
3. **Cách ly công khai vs nội bộ (`BR-03`):**
   - Luồng public `/event` chỉ truy vấn `event.event` với domain `[('website_published', '=', True)]`; tuyệt đối không dùng `sudo()` để đọc `event.registration` của người khác hoặc sự kiện ở trạng thái nháp.
4. **Duyệt trước khi gửi (`BR-04`):**
   - Hàm gửi email trên `cdpy.crm.promo.draft` kiểm tra quyền `base.group_user` (nhân viên CRM/BTC) và chỉ thực thi khi người dùng bấm nút **Xác nhận gửi** trên giao diện Odoo.

---

## 6. QUẢN TRỊ DỮ LIỆU, BẢO MẬT & SAO LƯU

### 6.1 Bảo mật thông tin nhạy cảm
- **Không lưu secrets trong DB dưới dạng public log:** `AI_API_KEY` đọc từ `.env` (hoặc `ir.config_parameter` có quyền `base.group_system` và hiển thị dạng password). `cdpy.ai.log` chỉ lưu `error_summary` đã lọc bỏ chuỗi key và PII khách hàng.
- **Dữ liệu kiểm thử (`demo/` & `tests/`):** Chỉ dùng dữ liệu tổng hợp giả lập (*synthetic data*); không commit bản dump PostgreSQL hay transcript chat thật của khách lên Git (`AGENTS.md` §6.6).

### 6.2 Sao lưu & Khôi phục môi trường local / Docker (`PostgreSQL 16`)
```powershell
# Sao lưu database Odoo 19 (chỉ lưu cục bộ, không commit vào Git)
pg_dump -h 127.0.0.1 -p 5432 -U odoo -F c -f backup_cdpy_odoo19.dump cdpy_odoo19_dev

# Khôi phục trên môi trường mới trước khi test nâng cấp/cài sạch
pg_restore -h 127.0.0.1 -p 5432 -U odoo -d cdpy_odoo19_test --clean --if-exists backup_cdpy_odoo19.dump
```
*(Đồng thời sao lưu thư mục `filestore` tương ứng của Odoo 19 nếu có ảnh bìa sự kiện hoặc tệp đính kèm.)*
