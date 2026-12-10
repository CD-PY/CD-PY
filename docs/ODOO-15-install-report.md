# Báo cáo cài đặt môi trường & Skeleton 4 Module `cdpy_*` (ODOO-15)

- **Dự án:** CD-PY — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 18 Community (Nhóm HOW)
- **Thẻ Jira:** `ODOO-15` — `[D4-D6] Chuẩn hóa thư mục addons/, cài website_event + event_sale & dựng Installable Skeleton 4 module cdpy_*`
- **Phiên bản môi trường:** Odoo `18.0-20261203` (`odoo:18.0`), PostgreSQL `16.15` (`postgres:16`), database `odoo18`
- **Ngày kiểm chứng:** 2026-12-10

## 1. Tóm tắt kết quả thực hiện
1. **Chuẩn hóa thư mục `addons/`:** Di chuyển `odoo_addons/event_ai_assistant` vào `addons/event_ai_assistant`, cập nhật `docker-compose.yml` mount `./addons:/mnt/extra-addons` và khởi động lại container Odoo.
2. **Cài bổ sung module nền:** Cài thành công `website_event` và `event_sale` trên DB `odoo18`. Đã xác nhận qua `odoo shell`:
   - `event.event` có thêm `website_published` (`boolean`, `store=False`), `is_published` (`boolean`, `store=True`), `website_url`, `website_id`.
   - `event.event.ticket` có thêm `price` (`float`, `store=True`), `price_incl`, `price_reduce`, `price_reduce_taxinc`, `product_id` (`many2one` → `product.product`, `store=True`), `currency_id`.
3. **Dựng & kiểm chứng 4 khung module `cdpy_*`:** Tạo `cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation` trong `addons/`; vượt qua toàn bộ chu trình **Cài (`-i`) → Cập nhật (`-u`) → Gỡ ngược phụ thuộc (`button_immediate_uninstall`) → Cài lại (`-i`)** với **0 lỗi**.

## 2. Các lệnh đã chạy & Kết quả

| Bước | Lệnh thực thi | Kết quả | Thời gian / Log cuối |
| :--- | :--- | :---: | :--- |
| 1. Khởi động lại Odoo | `docker compose up -d; docker compose restart odoo` | Thành công | Container `cd-py-odoo-1` & `cd-py-db-1` Running |
| 2. Cài module nền | `docker compose run --rm odoo odoo -d odoo18 -i website_event,event_sale --stop-after-init` | Thành công | `35s` (`Registry loaded in 32.190s`, 91 modules) |
| 3. Cài 4 skeleton | `docker compose run --rm odoo odoo -d odoo18 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init` | Thành công | `Registry loaded in 3.540s` (95 modules, 0 lỗi) |
| 4. Cập nhật 4 skeleton | `docker compose run --rm odoo odoo -d odoo18 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init` | Thành công | `Registry loaded in 4.035s` (95 modules, 0 lỗi) |
| 5. Gỡ thử ngược phụ thuộc | `odoo shell -d odoo18 --no-http` gọi `button_immediate_uninstall()` | Thành công | `12s` (cả 4 module về `uninstalled`) |
| 6. Cài lại 4 skeleton | `docker compose run --rm odoo odoo -d odoo18 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init` | Thành công | `Registry loaded in 3.666s` (95 modules, 0 lỗi) |

## 3. Bảng trạng thái module cuối cùng (PostgreSQL)
Lệnh kiểm tra:
```powershell
docker compose exec -T db psql -U odoo -d odoo18 -c "select name,state from ir_module_module where name in ('website_event','event_sale','cdpy_core_ai','cdpy_event_workflow','cdpy_ai_livechat','cdpy_crm_automation') order by name;"
```

| name | state |
| :--- | :--- |
| `cdpy_ai_livechat` | `installed` |
| `cdpy_core_ai` | `installed` |
| `cdpy_crm_automation` | `installed` |
| `cdpy_event_workflow` | `installed` |
| `event_sale` | `installed` |
| `website_event` | `installed` |

