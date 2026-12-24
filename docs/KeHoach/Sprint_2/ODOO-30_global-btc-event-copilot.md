# ODOO-30 (Mở rộng): Global BTC Event Copilot xuyên suốt `G1 → G5` & `calendar`

- **Thẻ Jira:** [ODOO-30](https://chuyende-python-odoo.atlassian.net/browse/ODOO-30) *(đề xuất mở rộng sau buổi báo cáo Mentor 22/12/2026)*
- **Sprint:** `Sprint_2`
- **Nhánh gốc:** `event-workflow-ODOO-30-chatter-ui-fix` *(chứa sẵn bản sửa PR #35)*
- **Nhánh con:** `event-workflow-ODOO-30-global-btc-copilot`
- **Người thực hiện:** Nguyễn Văn Hiếu

---

## 1. Mục tiêu
Khắc phục hạn chế của phiên bản `ODOO-30` cũ (chỉ gắn trên `event.event` đã tạo), bổ sung **Global BTC Event Copilot** trong `addons/cdpy_event_workflow/`:
- Hoạt động ngay cả khi **chưa có sự kiện nào** qua menu riêng **`Events → Trợ lý AI (BTC)`**.
- **Giữ song song** tab `Trợ lý AI (BTC)` & lệnh `/ai` trong Chatter bên phải của từng `event.event` (tương thích 100% với PR #35).
- Dẫn dắt Admin/BTC theo đúng **5 cổng `G1 → G5`**, mỗi giai đoạn phản hồi **theo đúng ngữ cảnh & ý định** (không còn 1 mẫu duy nhất khi ở chế độ Fallback ORM) và **tự động lưu bền vững toàn bộ lịch sử chat**.
- Tuân thủ tuyệt đối **`BR-04` (Human-in-the-loop)**: mọi thao tác ghi DB nhạy cảm (tạo sự kiện, điền thông tin/trình duyệt cổng `G1–G5`, hủy ở `G3` có lý do cho Admin duyệt, tạo lịch nhắc `calendar.event`, lưu báo cáo `G5`) **chỉ thực thi khi người dùng có quyền bấm nút Xác nhận**.

---

## 2. Luồng nghiệp vụ theo 5 cổng `G1 → G5`
| Giai đoạn | Vai trò của Agent | Nút Xác nhận (`BR-04`) | Model / Tích hợp |
| :--- | :--- | :--- | :--- |
| **G1 — Khởi tạo** | Nhận **tên sự kiện** người dùng đưa ra, kiểm tra trùng tên & gợi ý khung ban đầu | **`Tạo sự kiện nháp & Mở G1`** *(tạo `event.event` `New` + tự sinh 5 cổng `G1–G5`)* | `event.event`, `cdpy.event.gate` |
| **G2 — Chi tiết & Gợi ý** | Đối chiếu trường còn thiếu (ngày giờ bắt đầu/kết thúc, sức chứa, vé, mô tả), **hỏi kỹ lại từng ý** và gợi ý nội dung mẫu | **`Điền thông tin gợi ý`** / **`Trình duyệt G2`** | `event.event`, `event.event.ticket` |
| **G3 — Hoàn tất / Nhánh Hủy** | • Hoàn tất: kiểm tra sẵn sàng, nhắc trùng lịch & gợi ý mốc `calendar`<br>• Thiếu thông tin / muốn hủy: **bắt buộc hỏi lý do hợp lý (`cdpy_cancel_reason`)** | • **`Trình duyệt G3`** *(duyệt xong mới mở khóa `website_published`)*<br>• **`Gửi yêu cầu hủy (Chờ Admin duyệt)`** → gọi `cdpy.event.cancel.wizard` | `cdpy.event.gate`, `cdpy.event.cancel.wizard` (`ODOO-29`) |
| **G4 — Nhắc lịch (`calendar`)** | Gợi ý các mốc nhắc lịch (tổng duyệt, khai mạc, kiểm tra vé) kèm nhắc trước (`calendar.alarm`) | **`Tạo lịch nhắc nhở (Calendar)`** *(chống tạo trùng qua `cdpy_event_id`)* | `calendar.event`, `calendar.alarm` |
| **G5 — Báo cáo sau sự kiện** | Đọc số liệu thật từ ORM (`_read_group`: đăng ký, check-in `done`, vé trống, sự cố `cdpy.event.incident`) và xuất báo cáo tổng kết | **`Lưu báo cáo vào Chatter`** / **`Trình duyệt G5`** | `event.registration`, `cdpy.event.incident`, `event.event` |

---

## 3. Phạm vi & File dự kiến thay đổi
- **Chỉ sửa trong `addons/cdpy_event_workflow/`** *(không đụng `cdpy_core_ai` để tránh xung đột với PR #20/#22)*:
  - `addons/cdpy_event_workflow/__manifest__.py` *(thêm `"calendar"` vào `depends`, thêm file view mới)*
  - `addons/cdpy_event_workflow/security/ir.model.access.csv` *(cấp quyền cho `cdpy.btc.chat.session`, `cdpy.btc.chat.message`)*
  - `addons/cdpy_event_workflow/models/__init__.py` *(import model mới)*
  - `addons/cdpy_event_workflow/models/btc_copilot.py` *(mới: `cdpy.btc.chat.session`, `cdpy.btc.chat.message`, `_inherit = "calendar.event"` thêm `cdpy_event_id`, bộ state machine + intent parser `G1 → G5`, gọi `cdpy.ai.client` với `is not None` và Fallback ngữ cảnh theo từng cổng)*
  - `addons/cdpy_event_workflow/views/btc_copilot_views.xml` *(mới: form/list/menu `Trợ lý AI (BTC)` toàn cục, action card nút bấm theo cổng `G1–G5` và lịch sử hội thoại bền vững)*
  - `addons/cdpy_event_workflow/tests/__init__.py` & `addons/cdpy_event_workflow/tests/test_btc_copilot.py` *(mới: unit test phủ trọn luồng `G1 → G5`, nhánh hủy bắt buộc lý do, tạo `calendar.event` chống trùng, RBAC & `BR-04`)*

---

## 4. Lưu ý "Vùng đỏ" Odoo & Kiểm thử hồi quy (Regression)
- **Vùng đỏ đụng tới:**
  - `models/`: 2 model mới (`cdpy.btc.chat.session`, `cdpy.btc.chat.message`) và thêm trường `cdpy_event_id` trên `calendar.event`.
  - `__manifest__.py`: thêm phụ thuộc module chuẩn **`calendar`**.
  - `security/ir.model.access.csv`: thêm ACL cho `event.group_event_user` (chỉ đọc/tạo/ghi phiên chat của BTC; không xóa lịch sử tin nhắn) và `group_cdpy_gate_approver` giữ quyền duyệt cổng/hủy.
- **Bảo mật:**
  - Không lạm dụng `sudo()`; mọi thao tác tạo/sửa `event.event`, duyệt cổng `G1–G5`, hủy `G3` và tạo `calendar.event` chạy dưới đúng quyền `self.env.user` (`event.group_event_user` / `cdpy_event_workflow.group_cdpy_gate_approver`).
  - Không tự gọi Gemini nếu chưa có key; luôn kiểm tra `if ai_client is not None:` (`docs/known-issues/event-workflow.md`).
- **Danh sách kiểm thử hồi quy (Regression):**
  - Toàn bộ **17 tests** hiện có của `ODOO-29` và `ODOO-30` (bao gồm `/ai` trong Chatter và tab `Trợ lý AI (BTC)`) phải tiếp tục pass `0 failed, 0 error(s)`.
  - Form `event.event` không xung đột XPath, không làm hỏng menu `Events`, `Cổng kiểm soát (G1–G5)`, `Nhật ký sự cố` và `Dashboard BTC (AI)`.
  - Đảm bảo module `calendar` cài/nâng cấp sạch trên Docker Odoo 19 (`0 ERROR/CRITICAL`).

---

## 5. Cách kiểm tra (Verification)
- [ ] `python -m compileall -q addons` và parse toàn bộ `*.xml` trong `addons/cdpy_event_workflow/`.
- [ ] Nâng cấp sạch & chạy toàn bộ test:
  `docker compose run --rm odoo odoo -d odoo19 -u cdpy_event_workflow --test-tags /cdpy_event_workflow --stop-after-init` (`0 failed, 0 error(s)`).
- [ ] Kiểm thử giao diện thật bằng Playwright headless trên `http://localhost:8069`: mở menu **`Events → Trợ lý AI (BTC)`**, tạo phiên chat từ con số 0 (chưa có `event_id`), đi qua `G1 → G2 → G3 → G4 (Calendar) → G5`, reload kiểm tra lưu lịch sử, `0 errors` JS/Console và chụp ảnh minh chứng.

---

## 6. Nhật ký cập nhật (Revision)
- `2026-12-24 (ODOO-30 — Nâng cấp Agentic Worker trên PR #44)`:
  - Chuyển sang cơ chế **nhờ AI làm việc thật sự** ngay trong 1 luồng chat: tự tạo `event.event` nháp, tự tách & tạo/cập nhật `event.event.ticket` (hiểu hạng vé + giá vé `500k` / `200.000đ` / `1.5tr` / `miễn phí`, số lượng vé, ngày giờ, địa điểm `res.partner` có kiểm tra `has_access("create")`), và tự động **Trình duyệt (`action_submit`)** các cổng `G1 → G5`.
  - Giữ nguyên tuyệt đối `BR-04`: AI không tự `action_approve()`, không tự bật `website_published`, không tự hủy sự kiện; Admin chỉ cần bấm `Mở Sự kiện & Cổng kiểm soát` để duyệt.
  - Tinh gọn giao diện `<header>` (bỏ dàn 6 nút thừa, bỏ ký tự `**` thô), bổ sung tab `Cổng kiểm soát (G1–G5)` và `Hạng vé & Giá vé` ngay trên màn hình Copilot.
  - Xác nhận pass `0 failed, 0 error(s) of 17 tests` (`25` stats tests) trên Docker Odoo 19 và Playwright E2E `GATE_ROWS: 5`, `TICKET_ROWS: 2`, `JS_ERRORS: 0`.
- `2026-12-24 (ODOO-30 — Chuẩn hóa chặt điều kiện 5/5 mục G1, tuần tự G1→G5 & Hoàn tác duyệt cổng)`:
  - Bổ sung `action_reopen()` (`Hoàn tác duyệt`) cho `group_cdpy_gate_approver` trên `cdpy.event.gate` (cascade hạ các cổng sau về `pending`, tự tắt `website_published` nếu hoàn tác từ `G1–G3`, ghi log Chatter) + nút trên `event_gate_views.xml` và `btc_copilot_views.xml`.
  - Chuẩn hóa G1 yêu cầu đủ 5/5 mục (Tên + Ngày giờ + Địa điểm/Online + Sức chứa + Mô tả ngắn) mới tạo `event.event` nháp & trình duyệt G1; siết tuần tự chặt `G1 → G2 → G3 → G4 → G5` (mỗi cổng chỉ trình duyệt khi cổng trước đã `approved`).
  - Bổ sung tab `Tiến độ thu thập G1 (5/5 mục)` và nút Duyệt/Từ chối/Hoàn tác trực tiếp trên tab `Cổng kiểm soát (G1–G5)` của Copilot.
  - Bổ sung ràng buộc chặt tổng số vé ở G2 phải bằng đúng sức chứa sự kiện (`sum(ticket.seats_max) == event.seats_max`, chặn tạo vé không giới hạn `seats_max = 0`).
  - Bổ sung cơ chế tín hiệu chủ động (Event-Driven `_notify_copilot_sessions` → `on_gate_state_changed`): khi Admin bấm Phê duyệt / Từ chối / Hoàn tác duyệt cổng, AI tự cập nhật cổng và chủ động nhắn gợi ý bước tiếp theo ngay trên khung chat.
  - Xác nhận pass `0 failed, 0 error(s) of 18 tests` (`26` stats tests) trên Docker Odoo 19 và Playwright E2E `PROACTIVE_AI_ON_APPROVE: True`, `UNLIMITED_TICKET_BLOCKED: True`, `JS_ERRORS: 0` (kèm xác minh gọi Gemini thật `gemini-flash-lite-latest`).

