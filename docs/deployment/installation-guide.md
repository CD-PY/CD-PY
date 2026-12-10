# Hướng dẫn Cài đặt Môi trường & Module (Installation Guide)

- **Dự án:** CD-PY — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 19 Community (Nhóm HOW)
- **Tài liệu liên quan:** `docker-compose.yml`, `config/odoo.conf`, `docs/ODOO-19-compat-check.md`, `docs/ODOO-15-install-report.md`

---

## 1. Mục tiêu và phạm vi
Hướng dẫn cài đặt từ đầu môi trường phát triển/kiểm thử **Odoo 19 Community + PostgreSQL 16** bằng Docker và cài đặt đầy đủ 9 module nền cùng 4 module custom `cdpy_*` của dự án `CD-PY`.

## 2. Yêu cầu hệ thống
- **Docker** và **Docker Compose** (đã bật và chạy Docker Desktop trên Windows hoặc Docker Engine trên Linux).
- **Git** để clone mã nguồn.
- **Image sử dụng (đã kiểm chứng):**
  - `odoo:19.0` (đã kiểm chứng trên bản `Odoo Server 19.0-20261203`)
  - `postgres:16` (đã kiểm chứng trên bản `16.15`, không lỗi tương thích với Odoo 19)
- **Cổng cần trống:** `8069` (Odoo HTTP). Nếu trên máy có sẵn Odoo Windows Service khác chiếm cổng `8069`, cần dừng service đó trước hoặc đổi port map trong `docker-compose.yml`.

## 3. Các bước cài đặt từ đầu (PowerShell / Windows)

### Bước 1: Clone repo và kiểm tra cấu trúc thư mục
```powershell
git clone https://github.com/CD-PY/CD-PY.git
cd CD-PY
```
Cấu trúc thư mục chính liên quan đến cài đặt (sau khi `ODOO-15` chuẩn hóa `addons/`):
```text
CD-PY/
├── addons/               # Chứa các Installable Module của nhóm (cdpy_* và event_ai_assistant)
├── config/               # Chứa config/odoo.conf (local, gitignored) và config/odoo.conf.example
├── docs/                 # Tài liệu kế hoạch, kiến trúc, cài đặt & triển khai
├── docker-compose.yml    # Cấu hình 2 service: db (postgres:16) và odoo (odoo:19.0)
└── .env.example          # Mẫu biến môi trường (copy sang .env cục bộ nếu dùng AI API key)
```

### Bước 2: Chuẩn bị `config/odoo.conf`
Tạo file `config/odoo.conf` *(được `.gitignore` bỏ qua, không commit lên Git)* với nội dung tối thiểu:
```ini
[options]
addons_path = /mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons
```

### Bước 3: Khởi chạy Docker Compose và chờ PostgreSQL sẵn sàng
```powershell
docker compose up -d
docker compose exec db pg_isready -U odoo
```
Kết quả mong đợi: `/var/run/postgresql:5432 - accepting connections`.

### Bước 4: Tạo database `odoo19` và cài 9 module nền
Các module nền đã kiểm chứng trên `odoo19`: `mail`, `website`, `event`, `crm`, `im_livechat`, `event_crm`, `website_livechat`, `website_event`, `event_sale`.

```powershell
# Tạo database mới odoo19
docker compose exec -T db createdb -U odoo odoo19

# Cài đầy đủ 9 module nền
docker compose run --rm odoo odoo -d odoo19 -i mail,website,event,crm,im_livechat,event_crm,website_livechat,website_event,event_sale --stop-after-init
```

## 4. Danh sách 4 module custom `cdpy_*`
*(Nguồn: `__manifest__.py` phiên bản `19.0.1.0.0` trên nhánh `core-ai-ODOO-15-addons-skeleton`)*

| Module | Tên hiển thị | Version | Depends | Mô tả ngắn |
| :--- | :--- | :--- | :--- | :--- |
| `cdpy_core_ai` | CDPY Core AI | `19.0.1.0.0` | `base`, `mail`, `event`, `crm` | Skeleton, chưa có chức năng *(dự kiến: AI client, cấu hình, logging, fallback)* |
| `cdpy_event_workflow` | CDPY Event Workflow | `19.0.1.0.0` | `cdpy_core_ai`, `event`, `website_event`, `event_sale` | Skeleton, chưa có chức năng *(dự kiến: quy trình 6 giai đoạn, cổng G1–G5, Chatter BTC)* |
| `cdpy_ai_livechat` | CDPY AI Livechat | `19.0.1.0.0` | `cdpy_core_ai`, `im_livechat` | Skeleton, chưa có chức năng *(dự kiến: AI Livechat công khai `/event`, `event_id`, Handover)* |
| `cdpy_crm_automation` | CDPY CRM Automation | `19.0.1.0.0` | `cdpy_core_ai`, `crm`, `event_crm` | Skeleton, chưa có chức năng *(dự kiến: trích xuất Lead CRM, cảm xúc chat, nháp khuyến mãi)* |

## 5. Cài đặt, cập nhật và kiểm tra trạng thái 4 module `cdpy_*`

```powershell
# Cài mới 4 module
docker compose run --rm odoo odoo -d odoo19 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init

# Cập nhật 4 module sau khi sửa code
docker compose run --rm odoo odoo -d odoo19 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init

# Kiểm tra trạng thái installed trong PostgreSQL
docker compose exec -T db psql -U odoo -d odoo19 -c "select name,state from ir_module_module where name in ('mail','website','event','crm','im_livechat','event_crm','website_livechat','website_event','event_sale','cdpy_core_ai','cdpy_event_workflow','cdpy_ai_livechat','cdpy_crm_automation') order by name;"
```
Tất cả các module trên phải có `state = installed`. Giao diện web chạy tại `http://localhost:8069` *(trạng thái hiển thị trình duyệt trên DB `odoo19`: Chưa xác nhận — mới kiểm chứng qua CLI/ORM/`psql`)*.

## 6. Khác biệt Odoo 18 so với Odoo 19
*(Tóm tắt từ `docs/ODOO-19-compat-check.md` — đo thực tế trên `Odoo Server 19.0-20261203`)*
- **Breaking change trên `crm.lead`:** Trường **`mobile` đã bị loại bỏ trong Odoo 19** — mọi logic đọc/ghi SĐT Lead (`cdpy_crm_automation`, `BR-02`) bắt buộc dùng duy nhất trường `phone`.
- **Tên model & Form view giữ nguyên:** 4 model (`event.event`, `event.event.ticket`, `event.registration`, `crm.lead`), 4 primary form XML ID (`event.view_event_form`, `event.view_event_registration_form`, `event.event_event_ticket_form_view`, `crm.crm_lead_view_form`) và các XPath (`//notebook`, `//header/field[@name='stage_id']`, `//sheet/group`) đều khớp 100%; `event.registration.state` đổi `readonly=True` → `False`.
- **Cảnh báo mới của Odoo 19:** Manifest thiếu key `author` sẽ in `WARNING: Missing 'author' key in manifest` (không chặn cài đặt); ngoài ra có warning `missing --http-interface/http_interface` (chuẩn bị cho bản 20.0).

## 7. Lỗi thường gặp (ghi nhận thực tế khi cài & nâng lên Odoo 19)
- **Lỗi khóa `ir_cron` khi gỡ module qua `odoo shell`:** Khi container `cd-py-odoo-1` đang chạy nền, gọi `button_immediate_uninstall()` từ `docker compose run --rm odoo odoo shell` gây `UserError: Odoo is currently processing a scheduled action` (`SELECT FROM ir_cron FOR UPDATE`). **Cách xử lý:** chạy `docker compose stop odoo` trước khi gỡ bằng shell/CLI, sau đó `docker compose start odoo` lại.
- **Trùng cổng `8069` trên Windows:** Nếu máy cài sẵn bản Odoo Windows Service chạy ngầm, cần gỡ/dừng service đó trước khi mở `http://localhost:8069`.
- **View danh sách dùng `<list>` thay `<tree>`:** Bắt buộc dùng `<list>` (`view_mode` là `list,form`).
- *(Các lỗi phát sinh ở các sprint tiếp theo: Chưa cập nhật — bổ sung tại đây và trong `docs/known-issues/`).*
