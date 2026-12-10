# Hướng dẫn Triển khai & Vận hành (Deployment Guide)

- **Dự án:** CD-PY — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 18 Community (Nhóm HOW)
- **Trạng thái tài liệu:** Khung vận hành chuẩn bị cho các mốc triển khai tiếp theo (các mục môi trường staging/production chưa có server thật được đánh dấu *Chưa xác nhận*).

---

## 1. Cấu hình môi trường

### 1.1. `docker-compose.yml` (môi trường dev hiện tại)
*(Nguồn: `docker-compose.yml` trên nhánh `core-ai-ODOO-15-addons-skeleton`)*
- **Service `db` (`postgres:16`):**
  - Biến môi trường: `POSTGRES_DB=postgres`, `POSTGRES_USER=odoo`, `POSTGRES_PASSWORD=odoo`.
  - Volume: `db-data:/var/lib/postgresql/data`.
- **Service `odoo` (`odoo:18.0`, `depends_on: db`):**
  - Cổng mở: `8069:8069`.
  - Biến môi trường kết nối DB: `HOST=db`, `USER=odoo`, `PASSWORD=odoo`.
  - Volumes:
    - `odoo-data:/var/lib/odoo` (filestore & dữ liệu Odoo)
    - `./config:/etc/odoo` (chứa `odoo.conf`)
    - `./addons:/mnt/extra-addons` (chứa các module custom của nhóm)

> **Cảnh báo bảo mật:** Mật khẩu `odoo` trong `docker-compose.yml` **chỉ dùng cho môi trường dev cục bộ**. Khi triển khai môi trường thật (staging/production), bắt buộc đổi mật khẩu DB, đặt `admin_passwd` mạnh, tách bí mật (AI API key, DB password) vào `.env` hoặc secret manager và **tuyệt đối không commit** `.env` hay `config/odoo.conf` lên Git.

### 1.2. `config/odoo.conf`
```ini
[options]
addons_path = /mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons
```
- Cấu hình domain, HTTPS/reverse proxy (Nginx/Caddy), worker/limit memory cho production: **Chưa xác nhận** *(bổ sung khi có hạ tầng triển khai thật)*.

---

## 2. Quy trình nâng cấp (Upgrade)

1. **Sao lưu database trước khi nâng cấp:**
   ```powershell
   New-Item -ItemType Directory -Force -Path backups | Out-Null
   docker compose exec -T db pg_dump -U odoo -d odoo18 > backups/odoo18_before_upgrade.sql
   ```
   *(Lưu ý: không commit thư mục `backups/` hay file `.sql`/`.dump` lên Git).*
2. **Cập nhật mã nguồn mới nhất từ nhánh phát hành (`develop` hoặc `main`):**
   ```powershell
   git pull origin <nhanh_phat_hanh>
   ```
3. **Chạy nâng cấp module custom:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo18 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init
   docker compose restart odoo
   ```
4. **Kiểm tra log và trạng thái module sau nâng cấp:**
   ```powershell
   docker compose logs --tail=100 odoo
   docker compose exec -T db psql -U odoo -d odoo18 -c "select name,state from ir_module_module where name in ('website_event','event_sale','cdpy_core_ai','cdpy_event_workflow','cdpy_ai_livechat','cdpy_crm_automation') order by name;"
   ```

---

## 3. Quy trình Rollback (Khung đề xuất)

> **Lưu ý:** Quy trình dưới đây là khung đề xuất chuẩn — **chưa kiểm thử rollback trên môi trường này**.

1. **Dừng container Odoo** để tránh ghi dữ liệu mới vào DB:
   ```powershell
   docker compose stop odoo
   ```
2. **Khôi phục database từ bản sao lưu đã chụp ở bước Upgrade:**
   ```powershell
   docker compose exec -T db psql -U odoo -d postgres -c "DROP DATABASE IF EXISTS odoo18;"
   docker compose exec -T db psql -U odoo -d postgres -c "CREATE DATABASE odoo18 OWNER odoo;"
   Get-Content backups/odoo18_before_upgrade.sql | docker compose exec -T db psql -U odoo -d odoo18
   ```
3. **Quay lại commit/tag ổn định trước đó:**
   ```powershell
   git checkout <commit_hoac_tag_truoc>
   ```
4. **Cập nhật lại module và khởi động lại Odoo:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo18 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init
   docker compose up -d
   ```

---

## 4. Checklist Trước / Sau Triển khai

### Trước khi triển khai
- [ ] Đã merge đúng nhánh (`feature/*` → `develop` → `main`) và CI (`odoo-module-check`) pass.
- [ ] Đã sao lưu DB (`pg_dump`) và kiểm tra file backup khác 0 byte.
- [ ] Đã kiểm tra không có thay đổi bí mật/API key bị hardcode; `.env` và `config/odoo.conf` không bị commit.
- [ ] Đã thông báo thời gian downtime (nếu có) cho nhóm/người dùng thử nghiệm.

### Sau khi triển khai
- [ ] Lệnh `-u` hoàn tất với 0 lỗi, 0 traceback trong `docker compose logs odoo`.
- [ ] Truy vấn `ir_module_module` xác nhận toàn bộ module nền và 4 module `cdpy_*` đều `installed`.
- [ ] Kiểm tra nhanh các màn hình chính (`/event`, `/odoo/events`, `/odoo/crm`, `/odoo/livechat`) và cơ chế fallback khi AI API tắt (`BR-05`) — **Chưa xác nhận** *(kiểm thử khi có chức năng thực tế ở M3)*.
