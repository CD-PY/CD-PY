# KNOWN ISSUES — TỔNG HỢP LỖI ĐÃ BIẾT & RỦI RO KỸ THUẬT (`CD-PY`)

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`, liên quan `ODOO-9..12`, `ODOO-36`) |
| **Loại tài liệu** | Known Issues & Technical Gotchas Registry (Odoo 19 Community + AI Integration) |
| **Ngày cập nhật** | 29/12/2026 |
| **Người duy trì** | Trần Nhật Tân *(Quality & Verification)* & toàn bộ thành viên nhóm `HOW` |
| **Tài liệu liên quan** | `docs/known-issues/README.md`, `docs/known-issues/cdpy_core_ai.md`, `docs/known-issues/event-workflow.md`, `docs/known-issues/cdpy_ai_livechat.md`, `docs/testing/test-report.md` |

> File này tổng hợp các lỗi kỹ thuật, khác biệt phiên bản Odoo 19, xung đột XPath/view inherit, bẫy phân quyền (`ir.model.access.csv` / `sudo()`) và lưu ý môi trường đã ghi nhận để thành viên và AI phiên sau **không lặp lại**. Chi tiết sâu theo từng phân hệ có thể tra cứu thêm tại `docs/known-issues/<module>.md`.

---

## 1. BẢNG TRA CỨU NHANH

| Mã | Phân hệ | Mức độ | Trạng thái | Tóm tắt vấn đề |
| :--- | :--- | :---: | :---: | :--- |
| **KI-01** | `cdpy_ai_livechat` / `cdpy_event_workflow` | High | Resolved (Odoo 19) | Đã cài `website_event` và xác nhận tồn tại `website_published` trên Odoo 19 (`ODOO-15`, `ODOO-19`). |
| **KI-02** | `cdpy_ai_livechat` / `cdpy_event_workflow` | Medium | Resolved (Odoo 19) | Trường giá vé `price` (`float`, `store=True`) trên `event.event.ticket` do `event_product` cung cấp (`ODOO-14`, `ODOO-19`). |
| **KI-03** | `cdpy_event_workflow` | Low | Open (Documented) | Form `event.event.ticket` không có `<header>` và `<notebook>`, dùng XPath `//sheet/group` nếu mở rộng. |
| **KI-04** | `cdpy_ai_livechat` / Toàn hệ thống | Medium | Resolved (Spec & Code) | Odoo 19 đổi tên model: `discuss.channel` (không dùng `mail.channel`), `event.event.ticket` (không dùng `event.ticket`), và bỏ `crm.lead.mobile` (chỉ dùng `phone`). |
| **KI-05** | `cdpy_core_ai` | Medium | Resolved | Không tham chiếu `event.*` trong ACL của `cdpy_core_ai`; đặt quyền đọc `cdpy.ai.log` cho Event Manager ở `cdpy_event_workflow`. |
| **KI-06** | Toàn hệ thống (ORM) | Medium | Mitigated | Trường tồn vé `seats_available` là computed (`store=False`); dùng `search_read` / `_read_group`, không ghi SQL trực tiếp. |
| **KI-07** | Toàn hệ thống (Tests) | Medium | Mitigated | Tạo `res.users` trong test `at_install` lỗi `res_partner.autopost_bills` NOT NULL trên Odoo 19; gắn `@tagged("post_install", "-at_install")`. |
| **KI-08** | `cdpy_core_ai` / Callers | Medium | Resolved | `self.env["cdpy.ai.client"]` (`AbstractModel`) luôn là recordset rỗng (`bool == False`); kiểm tra `is not None`. |
| **KI-09** | `cdpy_ai_livechat` | High | Resolved (PR `#41`) | `TC-LC-07` lỗi `AccessError` trên DB không demo (`--without-demo=all`) do `public_user` đọc partner operator khi mở session Live Chat. |
| **KI-10** | `cdpy_crm_automation` | Medium | Mitigated (PR `#43`) | Form `im_livechat.discuss_channel_view_form` (`js_class="livechat_session_form"`) bỏ qua XML `<header>`/`<sheet>`; phải mở rộng bằng OWL patch trên `LivechatSessionFormRenderer`. |
| **KI-11** | `cdpy_core_ai` / `cdpy_crm_automation` | High | Mitigated (PR `#43`) | `cdpy.ai.client` kiểm tra `self.env.user` nên từ chối `scope="internal_crm"` khi gọi từ HTTP route public dù có `.sudo()`. |
| **KI-12** | Toàn hệ thống (Tests) | Low | Documented | `TransactionCase.assertRaises` trên Odoo 19 không nhận tuple ngoại lệ `(AccessError, UserError)` vì gọi `issubclass(exception, AccessError)`. |
| **KI-13** | `cdpy_ai_livechat` / `cdpy_crm_automation` (Tests) | Medium | Partially Fixed | Sau PR `#53` (`ODOO-29`) yêu cầu chuyển stage `Booked` trước khi duyệt `G2`, các test helper cũ gọi thẳng `G1→G2` bị `CDPY_GATE_NOT_APPROVED`. |

---

## 2. CHI TIẾT CÁC VẤN ĐỀ ĐÃ GHI NHẬN

### [2026-12-28] ODOO-37 - Core AI từ chối tên Gemini có dấu chấm

Client chặn model mặc định trước HTTP. Xem [nguyên nhân và cách kiểm thử hồi quy](cdpy_core_ai.md) và [kết quả thử với Gemini thật](../KeHoach/Sprint_3/ODOO-37_injection-fallback-fix.md).

### [2026-12-09] `KI-01`: Thiếu module `website_event` trên DB khảo sát khiến `website_published` chưa khả dụng
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1, §2, §5).
- **Triệu chứng:** Khi khảo sát `event.event` bằng `odoo shell` trên DB `odoo18`, trường `website_published` chưa tồn tại vì `website_event` chưa được cài.
- **Nguyên nhân:** Module `event` lõi không cung cấp trang `/event` và cờ `website_published`; cờ này thuộc module `website_event`.
- **Cách xử lý (Đã giải quyết — `ODOO-15` & `ODOO-19`):**
  - Đã cài `website_event` và xác nhận `website_published` khả dụng trên `odoo19`.
  - Khai báo `'website_event'` trong `depends` của `cdpy_ai_livechat` và `cdpy_event_workflow`.

### [2026-12-09] `KI-02`: Thiếu module `event_sale` khiến trường giá vé (`price`) trên `event.event.ticket` chưa xác nhận
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1, §2, §5).
- **Triệu chứng:** `event.event.ticket` chỉ có 26 trường cơ bản, chưa có trường `price` / `product_id`.
- **Nguyên nhân:** Tính năng bán vé có giá thuộc module `event_product` / `event_sale`.
- **Cách xử lý (Đã giải quyết — `ODOO-14` & `ODOO-19`):**
  - Đã xác nhận trên Odoo 19 rằng `price` (`float`, `store=True`) trên `event.event.ticket` thuộc **`event_product`**.
  - Khai báo `event_product` trong `depends` và đọc an toàn bằng `getattr(ticket, 'price', 0.0)`.

### [2026-12-09] `KI-03`: XPath lỗi nếu chèn `<header>` hoặc `<notebook>` vào form `event.event.ticket`
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§3, §4).
- **Triệu chứng:** Dùng XPath `//header/...` hoặc `//notebook` cho `event.event_event_ticket_form_view` (`id=578`) gây lỗi `Element cannot be located in parent view`.
- **Nguyên nhân:** Form view chuẩn của `event.event.ticket` chỉ có `<sheet><group>` (`has_header=False`, `has_notebook=False`).
- **Cách xử lý:** Dùng XPath `//sheet/group` với `position="after"` nếu cần mở rộng giao diện vé và kiểm chứng bằng `odoo -u <module> --stop-after-init`.

### [2026-12-09] `KI-04`: Sai tên model / field chuẩn Odoo 19 (`mail.channel`, `event.ticket`, `crm.lead.mobile`)
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§1), `docs/architecture/database-schema.md`, `ODOO-19-compat-check.md`.
- **Triệu chứng:** Lỗi `KeyError` / `Invalid field` khi dùng `mail.channel`, `event.ticket`, `<tree>` hoặc `crm.lead.mobile`.
- **Nguyên nhân:** Odoo 19 chuẩn hóa `discuss.channel`, `event.event.ticket`, `<list>`, và loại bỏ trường `mobile` trên `crm.lead` (chỉ giữ `phone`).
- **Cách xử lý:** Đã kiểm chứng tự động bằng static scan và `test_06_crm_odoo19_compatibility_and_readiness` trong `ODOO-36` (`0` vi phạm trên toàn bộ 4 module).

### [2026-12-10] `KI-05`: Lỗi `External ID not found` khi khai báo ACL phụ thuộc chéo trong `cdpy_core_ai`
- **Nguồn phát hiện:** `docs/architecture/rbac-security.md` (§4.1–§4.3).
- **Triệu chứng:** Khai báo `event.group_event_manager` trong `cdpy_core_ai/security/ir.model.access.csv` gây lỗi khi cài độc lập `cdpy_core_ai`.
- **Nguyên nhân:** Vi phạm chiều phụ thuộc một chiều (`cdpy_core_ai` chỉ phụ thuộc `base`, `mail`).
- **Cách xử lý:** `cdpy_core_ai` chỉ khai báo ACL cho `cdpy_core_ai.group_cdpy_ai_admin`; quyền đọc `cdpy.ai.log` cho Event Manager đặt tại `cdpy_event_workflow/security/ir.model.access.csv`.

### [2026-12-10] `KI-06`: Trường tồn vé `seats_available` là computed (`store=False`) — nguy cơ N+1 query
- **Nguồn phát hiện:** `docs/ODOO-6-summary.md` (§2, §5) và `docs/architecture/database-schema.md` (§3.1.2, §4.2).
- **Triệu chứng:** Truy vấn lặp từng sự kiện/vé gây N+1 query hoặc ghi SQL trực tiếp làm sai lệch tồn vé.
- **Nguyên nhân:** `seats_available`, `seats_reserved`, `seats_used`, `sale_available`, `is_sold_out` là computed (`store=False`).
- **Cách xử lý:** Dùng `search_read` giới hạn trường và `_read_group` trong `build_btc_event_context()` và `cdpy_build_public_event_context()`.

### [2026-12-18] `KI-07`: Lỗi `res_partner.autopost_bills` NOT NULL khi test `at_install` tạo `res.users`
- **Nguồn phát hiện:** `docs/known-issues/cdpy_core_ai.md` (`ODOO-28`).
- **Triệu chứng:** Tạo `res.users` trong `TransactionCase` chạy mặc định ở pha `at_install` gây lỗi `NotNullViolation` trên `res_partner.autopost_bills` khi `account` cài sau trong cùng phiên khởi tạo DB.
- **Nguyên nhân:** Cột `autopost_bills` do module `account` bổ sung có ràng buộc `NOT NULL` nhưng default chưa được nạp vào registry tại thời điểm `at_install` của module sớm hơn.
- **Cách xử lý:** Mọi class test tạo `res.users` bắt buộc gắn `@tagged("post_install", "-at_install", ...)`.

### [2026-12-19] `KI-08`: `bool(self.env["cdpy.ai.client"])` luôn trả về `False` trên `AbstractModel`
- **Nguồn phát hiện:** `docs/known-issues/event-workflow.md` (`ODOO-30`).
- **Triệu chứng:** `if ai_client:` luôn rơi vào nhánh fallback mặc dù `cdpy_core_ai` đã cài đặt.
- **Nguyên nhân:** `cdpy.ai.client` là `models.AbstractModel` nên `self.env["cdpy.ai.client"]` là recordset rỗng có `__bool__()` bằng `False`.
- **Cách xử lý:** Luôn kiểm tra `if ai_client is not None and hasattr(ai_client, "generate_structured"):`.

### [2026-12-20] `KI-09`: `TC-LC-07` lỗi `AccessError` trên DB không có dữ liệu mẫu (`--without-demo=all`)
- **Nguồn phát hiện:** `docs/known-issues/cdpy_ai_livechat.md` (`ODOO-33`, PR `#41`).
- **Triệu chứng:** Chạy HTTP test mở chatbox khách `/event` trên DB cài `--without-demo=all` bị `AccessError` khi `public_user` đọc thông tin partner của operator Live Chat.
- **Nguyên nhân:** DB không demo không có sẵn bản ghi operator công khai như bộ demo mặc định; truy cập trực tiếp không có quyền đọc `res.partner` tối thiểu.
- **Cách xử lý (Đã giải quyết — PR `#41`, `347dc06`):** Đã chuẩn hóa đọc thông tin operator tối thiểu trong `cdpy_ai_livechat` và tái xác minh **PASS** `13/13` test trên DB sạch `cdpy_odoo36_qa_nodemo` (`--without-demo=all`, `CDPY_EXPECT_DEMO=0`) trong `ODOO-36`.

### [2026-12-23] `KI-10`: Form `im_livechat.discuss_channel_view_form` (`livechat_session_form`) bỏ qua XML `<header>`/`<sheet>`
- **Nguồn phát hiện:** `ODOO-42` (`feature/crm-automation`, PR `#43`).
- **Triệu chứng:** XPath chèn nút/trường vào `<header>` hoặc `<sheet>` của `im_livechat.discuss_channel_view_form` không hiển thị trên giao diện Live Chat Session.
- **Nguyên nhân:** View này dùng `js_class="livechat_session_form"` với OWL renderer riêng (`LivechatSessionFormRenderer` / `im_livechat.LivechatDiscuss`) thay cho form renderer XML tiêu chuẩn.
- **Cách xử lý:** Kế thừa/patch OWL template `im_livechat.LivechatDiscuss` và `LivechatSessionFormRenderer` trong `web.assets_backend` (đã triển khai tại `cdpy_crm_automation` trên `feature/crm-automation` PR `#43`).

### [2026-12-23] `KI-11`: `cdpy_core_ai` từ chối `scope="internal_crm"` khi gọi từ route public dù đã `.sudo()`
- **Nguồn phát hiện:** `ODOO-42` (`feature/crm-automation`, PR `#43`).
- **Triệu chứng:** Hook đồng bộ cảm xúc từ endpoint công khai (`/cdpy_crm_automation/rate`) gọi `cdpy.ai.client` với `scope="internal_crm"` bị từ chối phân quyền ngay cả khi bọc `.sudo()`.
- **Nguyên nhân:** Trong Odoo, `.sudo()` bật cờ `su=True` nhưng giữ nguyên `self.env.user` là `base.public_user`; `cdpy_core_ai` kiểm tra `self.env.user.has_group("base.group_user")` để chặn leo thang đặc quyền `BR-03`.
- **Cách xử lý:** Hook công khai chỉ chạy bộ phân tích cục bộ không gọi LLM (`allow_ai=False`), còn gọi LLM `internal_crm` chỉ thực hiện từ ngữ cảnh nhân viên nội bộ (`base.group_user`).

### [2026-12-24] `KI-12`: `TransactionCase.assertRaises` trên Odoo 19 không nhận tuple ngoại lệ
- **Nguồn phát hiện:** `ODOO-36` (`addons/cdpy_crm_automation/tests/test_integration_br_traps.py`).
- **Triệu chứng:** Gọi `self.assertRaises((AccessError, UserError))` trong `TransactionCase` gây lỗi `TypeError: issubclass() arg 1 must be a class` tại `odoo/tests/common.py`.
- **Nguyên nhân:** Odoo 19 ghi đè `_assertRaises` và kiểm tra trực tiếp `issubclass(exception, AccessError)` mà không tách trường hợp `exception` là `tuple`.
- **Cách xử lý:** Luôn truyền một class ngoại lệ cụ thể duy nhất cho mỗi `self.assertRaises(...)` (ví dụ `AccessError` cho chặn ACL, `UserError` cho chặn nghiệp vụ ở tầng model).

### [2026-12-29] `KI-13`: Test helper duyệt cổng `G1→G2→G3` lỗi `CDPY_GATE_NOT_APPROVED` sau PR `#53` (`ODOO-29`)
- **Nguồn phát hiện:** `ODOO-36` Đợt 2 (chạy tích hợp 4 module trên `origin/develop` `1d0597b`).
- **Triệu chứng:** 4 test trong `addons/cdpy_ai_livechat/tests/test_event_chat.py` và `test_tc_otp_04_and_08_rate_limit_and_no_spoofing` trong `addons/cdpy_crm_automation/tests/test_otp_and_lead.py` báo `UserError: CDPY_GATE_NOT_APPROVED: ... cần chuyển sang giai đoạn Booked (Lập kế hoạch) trước khi trình duyệt cổng G2`.
- **Nguyên nhân:** PR `#53` (`event-workflow-ODOO-29-fix-stage-gate-locks`) siết quy tắc bắt buộc chuyển `stage_id` sang `Booked` giữa bước phê duyệt `G1` và trình duyệt `G2`, trong khi helper mở bán ở các bộ test cũ vẫn lặp thẳng `for code in ("G1", "G2", "G3")`.
- **Cách xử lý:**
  - Chuyển sự kiện sang stage `Booked` (lấy qua `_get_booked_stage_ids()`) ngay trước khi trình duyệt `G2` trong mọi helper test liên phân hệ.
  - Đã sửa `test_otp_and_lead.py` trong PR `ODOO-36` (pass 56/56 `cdpy_crm_automation`); phần `test_event_chat.py` đang có nhánh fix riêng `origin/fix/ODOO-33-livechat-g2-booked-test` (`e2333a9`) chờ merge vào `develop`.

---

## 3. MẪU BỔ SUNG LỖI MỚI

```markdown
### [YYYY-MM-DD] `KI-XX`: Mô tả ngắn lỗi
- **Nguồn phát hiện:** `<module / PR / Jira key>`
- **Triệu chứng:** ...
- **Nguyên nhân:** ...
- **Cách xử lý:** ...
```
