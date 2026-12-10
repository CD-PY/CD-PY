# Hướng dẫn Cài đặt Môi trường & Module (Installation Guide)

- **Dự án:** CD-PY — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 18 Community (Nhóm HOW)
- **Tài liệu liên quan:** `docker-compose.yml`, `config/odoo.conf`, `docs/ODOO-5-notes.md`, `docs/ODOO-15-install-report.md`

---

## 1. Mục tiêu và phạm vi
Hướng dẫn cài đặt từ đầu môi trường phát triển/kiểm thử **Odoo 18 Community + PostgreSQL 16** bằng Docker và cài đặt đầy đủ các module nền cùng 4 module custom `cdpy_*` của dự án `CD-PY`.

## 2. Yêu cầu hệ thống
- **Docker** và **Docker Compose** (đã bật và chạy Docker Desktop trên Windows hoặc Docker Engine trên Linux).
- **Git** để clone mã nguồn.
- **Image sử dụng (đã kiểm chứng):**
  - `odoo:18.0` (đã kiểm chứng trên bản `18.0-20261203`)
  - `postgres:16` (đã kiểm chứng trên bản `16.15`)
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
├── docker-compose.yml    # Cấu hình 2 service: db (postgres:16) và odoo (odoo:18.0)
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

### Bước 4: Tạo database `odoo18` và cài các module nền
Các module nền cần có: `mail`, `event`, `crm`, `website`, `im_livechat`, `event_crm` *(tự cài kèm khi cài `event` + `crm`)*, `website_livechat` *(tự cài kèm khi cài `website` + `im_livechat`)*, `website_event`, `event_sale`.

```powershell
# Khởi tạo DB odoo18 và cài nhóm module nền 1
docker compose run --rm odoo odoo -d odoo18 -i mail,event,crm,website,im_livechat --stop-after-init

# Cài bổ sung website_event và event_sale
docker compose run --rm odoo odoo -d odoo18 -i website_event,event_sale --stop-after-init
```

## 4. Danh sách 4 module custom `cdpy_*`
*(Nguồn: `__manifest__.py` trên nhánh `core-ai-ODOO-15-addons-skeleton`)*

| Module | Tên hiển thị | Depends | Mô tả ngắn |
| :--- | :--- | :--- | :--- |
| `cdpy_core_ai` | CDPY Core AI | `base`, `mail`, `event`, `crm` | Skeleton, chưa có chức năng *(dự kiến: AI client, cấu hình, logging, fallback)* |
| `cdpy_event_workflow` | CDPY Event Workflow | `cdpy_core_ai`, `event`, `website_event`, `event_sale` | Skeleton, chưa có chức năng *(dự kiến: quy trình 6 giai đoạn, cổng G1–G5, Chatter BTC)* |
| `cdpy_ai_livechat` | CDPY AI Livechat | `cdpy_core_ai`, `im_livechat` | Skeleton, chưa có chức năng *(dự kiến: AI Livechat công khai `/event`, `event_id`, Handover)* |
| `cdpy_crm_automation` | CDPY CRM Automation | `cdpy_core_ai`, `crm`, `event_crm` | Skeleton, chưa có chức năng *(dự kiến: trích xuất Lead CRM, cảm xúc chat, nháp khuyến mãi)* |

## 5. Cài đặt, cập nhật và kiểm tra trạng thái 4 module `cdpy_*`

```powershell
# Cài mới 4 module
docker compose run --rm odoo odoo -d odoo18 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init

# Cập nhật 4 module sau khi sửa code
docker compose run --rm odoo odoo -d odoo18 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init

# Kiểm tra trạng thái installed trong PostgreSQL
docker compose exec -T db psql -U odoo -d odoo18 -c "select name,state from ir_module_module where name in ('mail','event','crm','website','im_livechat','event_crm','website_livechat','website_event','event_sale','cdpy_core_ai','cdpy_event_workflow','cdpy_ai_livechat','cdpy_crm_automation') order by name;"
```
Tất cả các module trên phải có `state = installed`. Sau đó truy cập giao diện web tại `http://localhost:8069`.

## 6. Lỗi thường gặp (ghi nhận thực tế từ ODOO-5 / ODOO-6 / ODOO-15)
- **Tải image Docker lần đầu lâu (~6 phút):** Do `odoo:18.0` và `postgres:16` có dung lượng lớn, không phải lỗi; chờ tải xong là container chạy bình thường (`docs/ODOO-5-notes.md`).
- **Trùng cổng `8069` trên Windows:** Nếu máy cài sẵn bản Odoo Windows Service chạy ngầm, cần gỡ/dừng service đó trước khi mở `http://localhost:8069` để tránh vào nhầm instance.
- **View Odoo 18 dùng `<list>` thay `<tree>`:** Khi viết view danh sách cho Odoo 18 Community, bắt buộc dùng thẻ `<list>` (`view_mode` là `list,form`).
- **Chưa cài `website_event` / `event_sale`:** Nếu bỏ qua bước cài 2 module này, `event.event` sẽ thiếu `website_published` và `event.event.ticket` sẽ thiếu trường giá vé `price` / `product_id` (`docs/ODOO-6-summary.md`).
- *(Các lỗi phát sinh ở các sprint tiếp theo: Chưa cập nhật — bổ sung thêm tại đây và trong `docs/known-issues/`).*
