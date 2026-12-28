# KNOWN ISSUES — TỔNG HỢP LỖI ĐÃ BIẾT & RỦI RO KỸ THUẬT (`CD-PY`)

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`, liên quan `ODOO-9..12`) |
| **Loại tài liệu** | Known Issues & Technical Gotchas Registry (Odoo 19 Community + AI Integration) |
| **Ngày cập nhật** | 16/12/2026 |
| **Người duy trì** | Trần Nhật Tân *(Quality & Verification)* & toàn bộ thành viên nhóm `HOW` |
| **Tài liệu liên quan** | `docs/known-issues/README.md`, `docs/ODOO-6-summary.md`, `docs/architecture/database-schema.md`, `docs/architecture/rbac-security.md` |

> File này tổng hợp các lỗi kỹ thuật, khác biệt phiên bản Odoo 19, xung đột XPath/view inherit, bẫy phân quyền (`ir.model.access.csv` / `sudo()`) và lưu ý môi trường đã ghi nhận để thành viên và AI phiên sau **không lặp lại**. Khi lỗi phức tạp theo từng phân hệ phát sinh nhiều ở giai đoạn code, có thể tách thêm file chi tiết tại `docs/known-issues/<module>.md` (theo `docs/known-issues/README.md`).

---

## 1. BẢNG TRA CỨU NHANH

| Mã | Phân hệ | Mức độ | Trạng thái | Tóm tắt vấn đề |
| :--- | :--- | :---: | :---: | :--- |
| **KI-01** | `cdpy_ai_livechat` / `cdpy_event_workflow` | High | Resolved (Odoo 19) | Đã cài `website_event` và xác nhận tồn tại `website_published` trên Odoo 19 (`ODOO-15-install-report.md`, `ODOO-19-compat-check.md`). |
| **KI-02** | `cdpy_ai_livechat` / `cdpy_event_workflow` | Medium | Resolved (Odoo 19) | Đã xác nhận trường giá vé `price` (`float`, `store=True`) trên `event.event.ticket` do `event_product` cung cấp (`ODOO-14_architecture.md`, `ODOO-19-compat-check.md`). |
| **KI-03** | `cdpy_event_workflow` | Low | Open | Form `event.event.ticket` không có `<header>` và `<notebook>`, dễ lỗi XPath nếu copy mẫu từ `event.event`. |
| **KI-04** | `cdpy_ai_livechat` / Toàn hệ thống | Medium | Resolved (Spec) | Tên model Odoo 19 thay đổi so với bản cũ: `discuss.channel` (không phải `mail.channel`) và `event.event.ticket` (không phải `event.ticket`). |
| **KI-05** | `cdpy_core_ai` | Medium | Mitigated (Spec) | Tham chiếu `event.group_event_manager` trong `cdpy_core_ai` gây lỗi `External ID not found` khi cài độc lập. |
| **KI-06** | Toàn hệ thống (ORM) | Medium | Mitigated (Spec) | Trường tồn vé trên `event.event.ticket` là computed (`store=False`), dễ gây N+1 query hoặc lỗi nếu ghi SQL trực tiếp. |

---

## 2. CHI TIẾT CÁC VẤN ĐỀ ĐÃ GHI NHẬN

### [2026-12-28] ODOO-37 - Core AI từ chối tên Gemini có dấu chấm

Client chặn model mặc định trước HTTP. Xem [nguyên nhân và cách kiểm thử hồi quy](cdpy_core_ai.md) và [kết quả thử với Gemini thật](../KeHoach/Sprint_3/ODOO-37_injection-fallback-fix.md).

### [2026-12-09] `KI-01`: Thiếu module `website_event` trên DB khảo sát khiến `website_published` chưa khả dụng
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1, §2, §5).
- **Triệu chứng:** Khi khảo sát `event.event` bằng `odoo shell` trên DB `odoo18`, trường `website_published` chưa tồn tại vì `website_event` chưa được cài.
- **Nguyên nhân:** Module `event` lõi không cung cấp trang `/event` và cờ `website_published`; cờ này thuộc module `website_event`.
- **Cách xử lý (Đã giải quyết — `ODOO-15` & `ODOO-19`):**
  - Đã cài `website_event` và xác nhận trường `website_published` khả dụng trên `odoo19` (xem `docs/ODOO-15-install-report.md` và `docs/ODOO-19-compat-check.md`).
  - Khai báo `'website_event'` trong `depends` đích của `cdpy_ai_livechat` và `cdpy_event_workflow` (`ODOO-14_architecture.md`).

### [2026-12-09] `KI-02`: Thiếu module `event_sale` khiến trường giá vé (`price`) trên `event.event.ticket` chưa xác nhận
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1, §2, §5).
- **Triệu chứng:** `event.event.ticket` hiện chỉ có 26 trường cơ bản, chưa có trường `price` / `product_id`.
- **Nguyên nhân:** Tính năng bán vé có giá thuộc module `event_sale` (chưa cài trên DB khảo sát).
- **Cách xử lý (Đã giải quyết — `ODOO-14` & `ODOO-19`):**
  - Đã xác nhận trên Odoo 19 rằng trường `price` (`float`, `store=True`) trên `event.event.ticket` thuộc module **`event_product`** (`ODOO-14_architecture.md` §2.2 & `ODOO-19-compat-check.md`).
  - Khai báo `event_product` trong `depends` đích của `cdpy_ai_livechat` / `cdpy_crm_automation` (chỉ thêm `event_sale` tùy chọn nếu cần `sale.order`), đồng thời đọc an toàn bằng `getattr(ticket, 'price', 0.0)`.

### [2026-12-09] `KI-03`: XPath lỗi nếu chèn `<header>` hoặc `<notebook>` vào form `event.event.ticket`
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§3, §4).
- **Triệu chứng:** Nếu dùng XPath `//header/...` hoặc `//notebook` cho `event.event_event_ticket_form_view` (`id=578`), Odoo sẽ báo lỗi nâng cấp view (`Element cannot be located in parent view`).
- **Nguyên nhân:** Khác với `event.event`, `crm.lead` và `event.registration`, form view chuẩn của `event.event.ticket` chỉ có `<sheet><group>` (`has_header=False`, `has_notebook=False`).
- **Cách xử lý:** Sử dụng XPath `//sheet/group` với `position="after"` nếu cần mở rộng giao diện vé, và kiểm chứng bằng `odoo-bin -u <module> --stop-after-init`.

### [2026-12-09] `KI-04`: Sai tên model chuẩn Odoo 19 (`mail.channel`, `event.ticket`)
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1) và rà soát đặc tả `docs/architecture/database-schema.md`.
- **Triệu chứng:** Lỗi `KeyError` / `Model does not exist` khi kế thừa `mail.channel` hoặc `event.ticket` (tên model cũ hoặc tự suy đoán).
- **Nguyên nhân:** Từ Odoo 17–19, kênh thảo luận & Live Chat đã đổi tên thành **`discuss.channel`**; model hạng vé sự kiện là **`event.event.ticket`**.
- **Cách xử lý:** Luôn kiểm tra tên model trực tiếp trong `env.registry.keys()` trước khi viết `_inherit`; chuẩn hóa dùng `discuss.channel` và `event.event.ticket` xuyên suốt 4 module `cdpy_*`.

### [2026-12-10] `KI-05`: Lỗi `External ID not found` khi khai báo ACL phụ thuộc chéo trong `cdpy_core_ai`
- **Nguồn phát hiện:** Rà soát kiến trúc phân quyền `docs/architecture/rbac-security.md` (§4.1–§4.3).
- **Triệu chứng:** Nếu `cdpy_core_ai/security/ir.model.access.csv` tham chiếu `event.group_event_manager` trong khi `__manifest__.py` đích chỉ khai báo `depends: ['base', 'mail']`, cài độc lập `cdpy_core_ai` sẽ lỗi `External ID not found`.
- **Nguyên nhân:** Vi phạm chiều phụ thuộc một chiều (`cdpy_core_ai` không phụ thuộc `event`, `im_livechat`, `crm`).
- **Cách xử lý:** Giữ `cdpy_core_ai` chỉ khai báo quyền cho `cdpy_core_ai.group_cdpy_ai_admin`; quyền đọc `cdpy.ai.log` cho `event.group_event_manager` được đặt ở `cdpy_event_workflow/security/ir.model.access.csv`.

### [2026-12-10] `KI-06`: Trường tồn vé `seats_available` là computed (`store=False`) — nguy cơ N+1 query
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§2, §5) và `docs/architecture/database-schema.md` (§3.1.2, §4.2).
- **Triệu chứng:** Truy vấn từng vé/sự kiện trong vòng lặp `for` gây chậm trang hoặc gọi SQL update trực tiếp làm sai lệch số liệu.
- **Nguyên nhân:** Các trường `seats_available`, `seats_reserved`, `seats_used`, `sale_available`, `is_sold_out` được Odoo tính động (`compute`, `store=False`).
- **Cách xử lý:** Tuyệt đối không ghi trực tiếp bằng SQL; dùng `search_read` giới hạn trường và `_read_group` khi tổng hợp thống kê cho Dashboard và AI Trợ lý BTC (`AGENTS.md` §6.6).

---

## 3. MẪU BỔ SUNG LỖI MỚI

```markdown
### [YYYY-MM-DD] `KI-XX`: Mô tả ngắn lỗi
- **Nguồn phát hiện:** `<module / PR / Jira key>`
- **Triệu chứng:** ...
- **Nguyên nhân:** ...
- **Cách xử lý:** ...
```
