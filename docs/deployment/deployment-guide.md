# Hướng dẫn Triển khai & Vận hành (Deployment Guide)

- **Dự án:** CD-PY — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 19 Community (Nhóm HOW)
- **Trạng thái tài liệu:** Khung vận hành cho **Odoo 19 Community (`odoo:19.0`)** chuẩn bị cho các mốc triển khai tiếp theo (các mục môi trường staging/production chưa có server thật được đánh dấu *Chưa xác nhận*).

---

## 1. Cấu hình môi trường

### 1.1. `docker-compose.yml` (môi trường dev hiện tại)
*(Nguồn: `docker-compose.yml` trên nhánh `core-ai-ODOO-15-addons-skeleton`)*
- **Service `db` (`postgres:16`):**
  - Biến môi trường: `POSTGRES_DB=postgres`, `POSTGRES_USER=odoo`, `POSTGRES_PASSWORD=odoo`.
  - Volume: `db-data:/var/lib/postgresql/data`.
- **Service `odoo` (`odoo:19.0`, `depends_on: db`):**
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

## 2. Nâng cấp từ Odoo 18 lên Odoo 19

> **Cảnh báo:** **KHÔNG mở trực tiếp database Odoo 18 (`odoo18`) bằng image Odoo 19 (`odoo:19.0`)** vì schema core giữa hai phiên bản lớn khác nhau (có thể làm hỏng DB). Tuyệt đối không chạy `docker compose down -v` và không drop DB cũ trước khi sao lưu an toàn.

**Quy trình khuyến nghị (đã thực hiện thực tế ở môi trường nhóm):**
1. **Sao lưu DB `odoo18` ra ngoài repo bằng `pg_dump -Fc`** *(không dùng toán tử redirect `>` của PowerShell vì làm hỏng file dump nhị phân)*:
   ```powershell
   New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\odoo18-backup" | Out-Null
   docker compose exec -T db pg_dump -U odoo -Fc odoo18 -f /tmp/odoo18.dump
   docker compose cp db:/tmp/odoo18.dump "$env:USERPROFILE\odoo18-backup\odoo18.dump"
   ```
   *(Ở môi trường nhóm đã sao lưu thành công ra `C:\Users\lenovo\odoo18-backup\odoo18.dump`, dung lượng ~5.20 MB, giữ nguyên DB `odoo18`).*
2. **Đổi nền tảng:** Cập nhật `docker-compose.yml` sang `image: odoo:19.0`, nâng `version` các module trong `addons/*/__manifest__.py` lên `19.0.1.0.0`, rồi chạy `docker compose pull odoo; docker compose up -d; docker compose restart odoo`.
3. **Tạo DB mới `odoo19` và cài sạch module:**
   ```powershell
   docker compose exec -T db createdb -U odoo odoo19
   docker compose run --rm odoo odoo -d odoo19 -i mail,website,event,crm,im_livechat,event_crm,website_livechat,website_event,event_sale --stop-after-init
   docker compose run --rm odoo odoo -d odoo19 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init
   ```
4. **Kiểm tra tương thích** theo `docs/ODOO-19-compat-check.md` (lưu ý `crm.lead.mobile` đã bị loại bỏ trong Odoo 19).

---

## 3. Quy trình nâng cấp module (Upgrade trên Odoo 19)

1. **Sao lưu database `odoo19` ra ngoài repo trước khi nâng cấp:**
   ```powershell
   New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\odoo19-backup" | Out-Null
   docker compose exec -T db pg_dump -U odoo -Fc odoo19 -f /tmp/odoo19_before_upgrade.dump
   docker compose cp db:/tmp/odoo19_before_upgrade.dump "$env:USERPROFILE\odoo19-backup\odoo19_before_upgrade.dump"
   ```
   *(Không lưu file `.dump`/`.sql` trong repo Git).*
2. **Cập nhật mã nguồn mới nhất từ nhánh phát hành (`develop` hoặc `main`):**
   ```powershell
   git pull origin <nhanh_phat_hanh>
   ```
3. **Chạy nâng cấp 4 module custom:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo19 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init
   docker compose restart odoo
   ```
4. **Kiểm tra log và trạng thái module sau nâng cấp:**
   ```powershell
   docker compose logs --tail=100 odoo
   docker compose exec -T db psql -U odoo -d odoo19 -c "select name,state from ir_module_module where name in ('website_event','event_sale','cdpy_core_ai','cdpy_event_workflow','cdpy_ai_livechat','cdpy_crm_automation') order by name;"
   ```

---

## 4. Quy trình Rollback (Khung đề xuất)

> **Lưu ý:** Quy trình dưới đây là khung đề xuất chuẩn — **chưa kiểm thử rollback trên môi trường này**.

1. **Dừng container Odoo** để tránh ghi dữ liệu mới vào DB và tránh khóa `ir_cron`:
   ```powershell
   docker compose stop odoo
   ```
2. **Khôi phục database từ bản sao lưu `.dump` đã chụp ở bước Upgrade:**
   ```powershell
   docker compose cp "$env:USERPROFILE\odoo19-backup\odoo19_before_upgrade.dump" db:/tmp/odoo19_restore.dump
   docker compose exec -T db psql -U odoo -d postgres -c "DROP DATABASE IF EXISTS odoo19;"
   docker compose exec -T db psql -U odoo -d postgres -c "CREATE DATABASE odoo19 OWNER odoo;"
   docker compose exec -T db pg_restore -U odoo -d odoo19 /tmp/odoo19_restore.dump
   ```
3. **Quay lại commit/tag ổn định trước đó:**
   ```powershell
   git checkout <commit_hoac_tag_truoc>
   ```
4. **Cập nhật lại module và khởi động lại Odoo:**
   ```powershell
   docker compose run --rm odoo odoo -d odoo19 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init
   docker compose up -d
   ```

---

## 5. Checklist Trước / Sau Triển khai

### Trước khi triển khai
- [ ] Đã merge đúng nhánh (`feature/*` → `develop` → `main`) và CI (`odoo-module-check`) pass.
- [ ] Đã sao lưu DB (`pg_dump -Fc`) ra ngoài repo và kiểm tra file backup khác 0 byte.
- [ ] Đã kiểm tra không có thay đổi bí mật/API key bị hardcode; `.env` và `config/odoo.conf` không bị commit.
- [ ] Đã thông báo thời gian downtime (nếu có) cho nhóm/người dùng thử nghiệm.

### Sau khi triển khai
- [ ] Lệnh `-u` hoàn tất với 0 lỗi, 0 traceback trong `docker compose logs odoo`.
- [ ] Truy vấn `ir_module_module` trên `odoo19` xác nhận toàn bộ module nền và 4 module `cdpy_*` đều `installed`.
- [ ] Kiểm tra nhanh các màn hình chính (`/event`, `/odoo/events`, `/odoo/crm`, `/odoo/livechat`) và cơ chế fallback khi AI API tắt (`BR-05`) — **Chưa xác nhận** *(kiểm thử khi có chức năng thực tế ở M3)*.
