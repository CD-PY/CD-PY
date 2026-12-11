# ODOO-15: Chuẩn hóa thư mục `addons/`, cài `website_event` + `event_sale` & dựng 4 skeleton `cdpy_*`

- **Thẻ Jira:** `ODOO-15` — `[D4-D6] Chuẩn hóa thư mục addons/, cài website_event + event_sale & dựng Installable Skeleton 4 module cdpy_*`
- **Sprint:** `Sprint_2`
- **Nhánh con:** `core-ai-ODOO-15-addons-skeleton` (tách từ `core-ai-ODOO-6-event-crm-feasibility`)
- **Môi trường kiểm chứng:** Odoo `18.0-20261203` (`odoo:18.0`) + PostgreSQL `16.15` (`postgres:16`), DB `odoo18`

## 1. Mục tiêu
Chuẩn hóa toàn bộ custom module về 1 thư mục duy nhất `addons/`, cài bổ sung `website_event` và `event_sale`, và dựng sẵn 4 khung module cài/gỡ sạch (`cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`) để 4 nhánh tính năng của nhóm phát triển song song mà không xung đột cấu trúc.

## 2. Các bước đã thực hiện
1. **Gom thư mục `addons/`:** Di chuyển `odoo_addons/event_ai_assistant` sang `addons/event_ai_assistant` bằng `git mv` (do `addons/.gitkeep` đã tồn tại), xóa thư mục rỗng `odoo_addons/`, cập nhật volume trong `docker-compose.yml` thành `./addons:/mnt/extra-addons`, cập nhật tham chiếu đường dẫn trong `docs/ODOO-5-notes.md` và `docs/ODOO-6-summary.md`, rồi `docker compose up -d` và `docker compose restart odoo`.
2. **Cài bổ sung `website_event` và `event_sale`:** Chạy `-i website_event,event_sale --stop-after-init` trên DB `odoo18`, kiểm tra trạng thái qua `psql` và kiểm chứng trường mới trên `event.event` và `event.event.ticket` bằng `odoo shell`.
3. **Dựng 4 skeleton `cdpy_*`:** Tạo `__init__.py`, `__manifest__.py` (`version 18.0.1.0.0`, `license LGPL-3`, `installable True`, `application False`), và `security/ir.model.access.csv` (chỉ dòng tiêu đề cột) cho cả 4 module.
4. **Kiểm chứng vòng đời cài/cập nhật/gỡ/cài lại:** Chạy `-i`, `-u`, `button_immediate_uninstall()` theo thứ tự ngược phụ thuộc trong `odoo shell`, rồi cài lại `-i` và kiểm tra cuối qua `psql`.

## 3. Cấu trúc thư mục `addons/` mới

```text
addons/
├── .gitkeep
├── event_ai_assistant/        # Prototype thử nghiệm từ ODOO-5 / ODOO-6
├── cdpy_core_ai/
│   ├── __init__.py
│   ├── __manifest__.py
│   └── security/ir.model.access.csv
├── cdpy_event_workflow/
│   ├── __init__.py
│   ├── __manifest__.py
│   └── security/ir.model.access.csv
├── cdpy_ai_livechat/
│   ├── __init__.py
│   ├── __manifest__.py
│   └── security/ir.model.access.csv
└── cdpy_crm_automation/
    ├── __init__.py
    ├── __manifest__.py
    └── security/ir.model.access.csv
```

## 4. Bảng phụ thuộc (`depends`) của 4 module `cdpy_*`

| Module | Tên hiển thị | Category | Depends |
| :--- | :--- | :--- | :--- |
| `cdpy_core_ai` | CDPY Core AI | `Tools` | `base`, `mail`, `event`, `crm` |
| `cdpy_event_workflow` | CDPY Event Workflow | `Marketing/Events` | `cdpy_core_ai`, `event`, `website_event`, `event_sale` |
| `cdpy_ai_livechat` | CDPY AI Livechat | `Website/Live Chat` | `cdpy_core_ai`, `im_livechat` |
| `cdpy_crm_automation` | CDPY CRM Automation | `Sales/CRM` | `cdpy_core_ai`, `crm`, `event_crm` |

## 5. Lệnh verify & Kết quả thực tế
- `docker compose run --rm odoo odoo -d odoo18 -i website_event,event_sale --stop-after-init` → **Thành công** (`35s`, `91 modules loaded in 27.37s`, `Registry loaded in 32.190s`).
  - Xác nhận trên `event.event` (qua `odoo shell`): có `website_published` (`boolean`, `store=False`), `is_published` (`boolean`, `store=True`), `website_url` (`char`), `website_id` (`many2one` → `website`).
  - Xác nhận trên `event.event.ticket` (qua `odoo shell`): có `price` (`float`, `store=True`), `price_incl` (`float`, `store=False`), `price_reduce` (`float`), `price_reduce_taxinc` (`float`), `product_id` (`many2one` → `product.product`, `store=True`), `currency_id` (`many2one` → `res.currency`).
- `docker compose run --rm odoo odoo -d odoo18 -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init` → **Thành công** (`Registry loaded in 3.540s`, `95 modules loaded in 0.83s`, 0 lỗi).
- `docker compose run --rm odoo odoo -d odoo18 -u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --stop-after-init` → **Thành công** (`Registry loaded in 4.035s`, `95 modules loaded in 1.48s`, 0 lỗi, 0 warning đáng ngại).
- Gỡ theo thứ tự ngược (`cdpy_crm_automation` → `cdpy_ai_livechat` → `cdpy_event_workflow` → `cdpy_core_ai`) qua `button_immediate_uninstall()` trong `odoo shell` → **Thành công** (`12s`, cả 4 về `uninstalled`).
- Cài lại `-i` 4 module `cdpy_*` → **Thành công** (`Registry loaded in 3.666s`, `95 modules loaded in 0.88s`); kiểm tra `psql` cả 6 module (`website_event`, `event_sale`, 4 `cdpy_*`) đều `installed`.

## 6. Lỗi đã gặp & Cách sửa
- **Lưu ý khi dùng `git mv`:** Thư mục `addons/` đã có sẵn `addons/.gitkeep`, nên chạy `git mv odoo_addons/event_ai_assistant addons/event_ai_assistant` rồi xóa thư mục rỗng `odoo_addons/` thay vì `git mv odoo_addons addons` (tránh tạo lồng `addons/odoo_addons`).
- **CSV chỉ có dòng tiêu đề & `depends`:** Odoo 18 nạp sạch `security/ir.model.access.csv` chỉ gồm dòng header và không phát sinh lỗi `depends` nào; không cần workaround.

## 7. Điểm chưa xác nhận
- Trạng thái hiển thị trực quan trên giao diện web `/event` và giỏ hàng bán vé (trình duyệt) **chưa xác nhận** (mới kiểm chứng ở tầng ORM/DB qua `odoo shell` và `psql`).
- Tham chiếu lịch sử `odoo_addons` trong `report/Buoi3/KeHoach_PhatTrien_DuAn_Buoi3.md:75` được giữ nguyên vì là tài liệu thuyết trình Buổi 3.

