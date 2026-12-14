# ODOO-5: Chuẩn bị môi trường Odoo 18 Community và cấu trúc Custom Module (`odoo_addons/`)

- **Thẻ Jira:** `ODOO-5` — `[D2-D3] Chuẩn bị môi trường Odoo Community và cấu trúc Custom Module (odoo_addons/)`
- **Ngày thực hiện:** 2026-12-09

## 1. Phiên bản đã sử dụng

| Thành phần | Phiên bản | Ghi chú |
| :--- | :--- | :--- |
| **Odoo Community** | `18.0-20261203` (`odoo:18.0`) | Chạy qua Docker, cổng `8069:8069` |
| **PostgreSQL** | `16.15` (`postgres:16`) | Database `odoo18`, user dev `odoo` |
| **Custom Module** | `event_ai_assistant` (`18.0.1.0.0`) | Mount tại `./addons:/mnt/extra-addons` *(từ ODOO-15; ban đầu là `./odoo_addons`)* |

## 2. Các bước chạy từ đầu (PowerShell / Windows)

1. **Khởi tạo cấu hình & khung module:**
   - Tạo `docker-compose.yml` (2 service `db` và `odoo`, volume `db-data`, `odoo-data`).
   - Tạo `config/odoo.conf` với `addons_path = /mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons`.
   - Tạo khung module `addons/event_ai_assistant/` *(ban đầu là `odoo_addons/event_ai_assistant/`)* (`__init__.py`, `__manifest__.py`, `models/`, `security/ir.model.access.csv`, `views/event_ai_assistant_views.xml`).

2. **Khởi chạy Docker Compose và chờ PostgreSQL sẵn sàng:**
   ```powershell
   docker compose up -d
   docker compose exec db pg_isready -U odoo
   ```

3. **Tạo database `odoo18` và cài các module nền:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo18 -i mail,event,crm,website,im_livechat --stop-after-init
   ```
   *(Nạp thành công 60 module trong ~32s).*

4. **Cài đặt custom module `event_ai_assistant`:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo18 -i event_ai_assistant --stop-after-init
   ```
   *(Nạp thành công 61 module, `event_ai_assistant` load trong ~0.62s).*

## 3. Lệnh kiểm tra trạng thái module

```powershell
docker compose exec db psql -U odoo -d odoo18 -c "select name,state from ir_module_module where name in ('mail','event','crm','website','im_livechat','event_ai_assistant') order by name;"
```

## 4. Lỗi đã gặp và cách xử lý

- **Tải image Docker lần đầu:** Lệnh `docker compose up -d` mất khoảng 6 phút để tải image `odoo:18.0` và `postgres:16` lần đầu tiên; sau khi tải xong container khởi chạy bình thường.
- **Lỗi cấu hình / module:** Không phát sinh lỗi Python, XML hay CSV trong quá trình cài đặt vì đã dùng thẻ `<list>` chuẩn Odoo 18 (thay cho `<tree>`) và khai báo đầy đủ `security/ir.model.access.csv`.

## 5. Kết quả cuối (Bảng trạng thái module)

| Module | Trạng thái (`state`) |
| :--- | :--- |
| `crm` | `installed` |
| `event` | `installed` |
| `event_ai_assistant` | `installed` |
| `im_livechat` | `installed` |
| `mail` | `installed` |
| `website` | `installed` |

