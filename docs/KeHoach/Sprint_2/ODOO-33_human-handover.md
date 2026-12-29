# ODOO-33: Cơ chế Human Handover & Fallback an toàn (`FR-05`)

- **Thẻ Jira:** [`ODOO-33`](https://chuyende-python-odoo.atlassian.net/browse/ODOO-33)
- **Sprint:** `Sprint_2` (`31/12/2026 – 06/01/2027` — *lên Plan chuẩn bị trước, không thay đổi phạm vi Sprint 1*)
- **Nhánh chính:** `feature/ai-livechat`
- **Nhánh con:** `ai-livechat-ODOO-33-human-handover`
- **Người thực hiện:** Châu Tuấn Kiệt *(Team Leader & Delivery)*

---

## 1. Mục tiêu
Hoàn thiện cơ chế **Human Handover & Fallback an toàn** (`FR-05`, `AC-05.1`–`AC-05.2`, `BR-05`) trong `addons/cdpy_ai_livechat` dựa trên nền `ODOO-31` đã lên `develop`:
- **Chuyển tiếp chủ động (`TC-LC-05`, `TC-LC-05b`):** Khi khách hàng khiếu nại, **có dấu hiệu không hài lòng** (từ khóa/cảm xúc tiêu cực như *không hài lòng, thất vọng, quá tệ, bức xúc...* hoặc AI gắn `detected_intent='complaint'` / `needs_handover=True`), đòi hoàn tiền, hỏi ngoài phạm vi dữ liệu công khai hoặc yêu cầu gặp nhân viên → chuyển `discuss.channel.cdpy_ai_mode` sang `'handed_off'`, ghi nhận `cdpy_handoff_reason` (`customer_request`, `complaint`, `out_of_scope`) và `cdpy_handoff_at`, đồng thời gửi ghi chú nội bộ/thông báo cho nhân viên trực Thảo luận (`im_livechat`).
- **Ngừng AI phản hồi sau Handover:** Khi phiên đã ở `cdpy_ai_mode == 'handed_off'`, AI tuyệt đối không tự động sinh thêm phản hồi chen ngang nhân viên (`BR-05`) cho đến khi nhân viên chủ động chuyển lại nếu cần.
- **Fallback an toàn khi lỗi API / vượt Rate Limit / ngoài giờ (`TC-LC-06`):** Khi `cdpy.ai.client` trả `timeout`, `api_error` (`401/403/429/5xx`), `invalid_output`, `disabled` hoặc vượt Rate Limit → trả câu phản hồi an toàn + thông tin từ ORM công khai (không crash `/event` hay đăng ký vé), gắn cờ handover sang CSKH; nếu ngoài giờ không có nhân viên trực, bổ sung thông báo hướng dẫn để lại thông tin liên hệ (tên/email/SĐT qua kênh chat để CSKH xử lý và phục vụ luồng `FR-06` về sau).

---

## 2. Phạm vi & File dự kiến thay đổi *(Tác động "Vùng đỏ": `models/`, `controllers/`, `views/`)*
- **Module Odoo:** `addons/cdpy_ai_livechat/`
- **Files dự kiến chỉnh sửa / bổ sung:**
  - `addons/cdpy_ai_livechat/models/discuss_channel.py` *(mở rộng `cdpy_ask_public_assistant()`, bổ sung `cdpy_trigger_handover()`, kiểm tra trạng thái nhân viên trực trên `im_livechat.channel`, chặn AI tự trả lời khi `cdpy_ai_mode == 'handed_off'`, hỗ trợ nút/hành động cho nhân viên Thảo luận tiếp quản hoặc bật lại AI)*
  - `addons/cdpy_ai_livechat/models/im_livechat_channel.py` *(nếu cần cấu hình thông điệp ngoài giờ / kiểm tra operator khả dụng)*
  - `addons/cdpy_ai_livechat/services/event_context.py` *(chuẩn hóa phân loại lý do handover `customer_request` / `complaint` / `out_of_scope` / `ai_error` / `rate_limit` khớp `database-schema.md` & `schemas.json`, tạo thông điệp ngoài giờ an toàn không lộ PII)*
  - `addons/cdpy_ai_livechat/controllers/main.py` *(cập nhật `/cdpy_ai_livechat/ask` và nếu cần route `/cdpy_ai_livechat/handover` để khách chủ động bấm yêu cầu gặp nhân viên, vẫn bắt buộc kiểm tra `channel_uuid` & persona)*
  - `addons/cdpy_ai_livechat/views/discuss_channel_views.xml` *(thêm nút thao tác cho nhân viên Thảo luận xác nhận tiếp quản / khôi phục chế độ AI trong form phiên chat)*
  - `addons/cdpy_ai_livechat/tests/test_event_chat.py` *(bổ sung test `TC-LC-05` và `TC-LC-06`, kiểm tra chặn AI sau handover, kiểm tra luồng ngoài giờ và giữ nguyên toàn bộ `TC-LC-01..04`)*

---

## 3. Các bước thực hiện
1. Đọc lại chi tiết schema `LiveChatAIOutput` trong `addons/cdpy_core_ai/services/schemas.json` (`needs_handover`, `handover_reason`, `detected_intent`) và các trường `discuss.channel` đã có từ `ODOO-31`.
2. Bổ sung logic nhận diện handover & chuẩn hóa lý do bàn giao (`complaint`, `customer_request`, `out_of_scope`, `ai_error`) trong `services/event_context.py` (kèm phát hiện ý định/từ khóa khiếu nại hoặc yêu cầu gặp người trực tiếp làm lớp bảo vệ trước cả khi gọi AI).
3. Triển khai `cdpy_trigger_handover()` trên `discuss.channel`: cập nhật `cdpy_ai_mode='handed_off'`, `cdpy_handoff_reason`, `cdpy_handoff_at`, kiểm tra `livechat_channel_id.available_operator_ids` (phân biệt trong giờ vs ngoài giờ trực CSKH), đăng thông báo nội bộ lên `discuss.channel` cho nhân viên Thảo luận tiếp quản (giữ quyền hạn tối thiểu, không lộ PII sang các kênh khác).
4. Cập nhật `cdpy_ask_public_assistant()` và controller `/cdpy_ai_livechat/ask` (cùng route `/cdpy_ai_livechat/handover` nếu dùng) xử lý dứt điểm `TC-LC-05` & `TC-LC-06`, đảm bảo khi `cdpy_ai_mode == 'handed_off'` AI không trả lời chen ngang nữa.
5. Cập nhật `views/discuss_channel_views.xml` cho phép nhân viên (`im_livechat.im_livechat_group_user`) đánh dấu hoàn tất bàn giao hoặc chuyển lại `ai_active` khi cần.
6. Bổ sung unit & RBAC tests `TC-LC-05` và `TC-LC-06` vào `tests/test_event_chat.py`, chạy kiểm tra cả đơn lẻ lẫn ghép chung 3 module trên Docker Odoo 19.

---

## 4. Lưu ý kỹ thuật & Kế hoạch kiểm thử hồi quy ("Vùng đỏ")
- **Kế thừa Odoo 19:** Dùng đúng model `discuss.channel` và trường có sẵn của `im_livechat.channel` trong Odoo 19 (`available_operator_ids` / `user_ids`, tránh field cũ của Odoo 16/17; kiểm tra kỹ tên field thực tế trên `odoo:19.0` trước khi code).
- **Security & Chống `sudo()`:**
  - Mọi endpoint public (`auth="public"`) phải gọi `_check_cdpy_visitor_access(expected_channel_uuid=...)` trước khi đọc hoặc thay đổi trạng thái `cdpy_ai_mode`.
  - Khách công khai chỉ được chuyển `ai_active` → `handed_off` cho đúng phiên của chính mình; **không** cho khách tự gạt ngược về `ai_active` hay sửa dữ liệu sự kiện/đăng ký.
- **Checklist test hồi quy ("Vùng đỏ"):**
  - [ ] `TC-CORE-01..07` (`cdpy_core_ai`) & `TC-EW-01..07` (`cdpy_event_workflow`) vẫn pass 100% khi cài chung.
  - [ ] `TC-LC-01..04` (`RBAC-01..03`) của `ODOO-31` tiếp tục pass 100%.
  - [ ] Trang `/event`, đặt vé và Live Chat chuẩn Odoo khi tắt AI (`AI_CHATBOT_ENABLED=False` hoặc `cdpy_ai_enabled=False`) không bị lỗi hay treo.

---

## 5. Cách kiểm tra (Verification)
- [x] `python -m compileall -q addons` *(Pass, exit 0 — ngày 22/12/2026)*
- [x] Parse kiểm tra hợp lệ toàn bộ `*.xml` trong `addons/` (`16/16` file hợp lệ, `0` thẻ `<tree>`)
- [x] Chạy Docker Odoo 19 `-u cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat --test-enable --test-tags /cdpy_core_ai,/cdpy_event_workflow,/cdpy_ai_livechat` trên DB `cdpy_odoo19_int_test` *(Pass **`0 failed, 0 error(s) of 43 tests`** (`cdpy_ai_livechat` 12 + `cdpy_core_ai` 31 + `cdpy_event_workflow` 16, gồm `TC-LC-05`, `TC-LC-05b`, `TC-LC-06` & HTTP `TC-LC-07`))*
- [x] Kiểm tra thực tế E2E trên Chrome (`localhost:8069`): mở Chatbox `/event`, hỏi đáp Gemini API thật (`status: success`, không bị trùng popout), kích hoạt handover không hài lòng & bấm nút chuyển/khôi phục trên `.o_cdpy_session_bar` trong `/odoo/action-329` *(Pass 0 lỗi console/network/Owl)*

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision — dùng khi fix lỗi nhỏ)
- `2026-12-22 (ODOO-33)`: Châu Tuấn Kiệt khởi tạo file Plan cho `FR-05` (`cdpy_ai_livechat`) trên nhánh `ai-livechat-ODOO-33-human-handover` sau khi Sprint 1 hội tụ lên `develop` (`a7945c9`).
- `2026-12-22 (ODOO-33 — Triển khai & Kiểm thử Docker)`: Đã kiểm tra cấu trúc view `im_livechat.discuss_channel_view_form` trên Odoo 19 (`odoo shell` xác nhận không có `<header>` gốc nên dùng `xpath //sheet position="before"`, dùng `available_operator_ids` để phân biệt trong/ngoài giờ CSKH). Hoàn thiện `services/event_context.py`, `models/discuss_channel.py`, `controllers/main.py` (`/cdpy_ai_livechat/handover`), `views/discuss_channel_views.xml`, và `tests/test_event_chat.py` (`TC-LC-05`, `TC-LC-06`); chạy hồi quy toàn bộ 3 module đạt `0 failed, 0 error(s) of 41 tests`.
- `2026-12-22 (ODOO-33 — Bổ sung yêu cầu Tân)`: Bổ sung phát hiện dấu hiệu **khách hàng không hài lòng** (mở rộng `_COMPLAINT_KEYWORDS`, cập nhật `LIVECHAT_SYSTEM_INSTRUCTION` yêu cầu AI gắn `detected_intent='complaint'` + `needs_handover=True`, gắn `format_handover_reply()` cho nhánh AI handover ngoài giờ/trong giờ) và test `test_tc_lc_05b_dissatisfaction_triggers_handover`; chạy lại hồi quy Docker Odoo 19 đạt `0 failed, 0 error(s) of 42 tests` (`cdpy_ai_livechat: 9 tests`, `cdpy_core_ai: 31 tests`, `cdpy_event_workflow: 16 tests`).
- `2026-12-22 (ODOO-33 — Chatbox /event nổi & Session Bar Discuss)`: Triển khai Phương án 2 Chatbox AI nổi trực tiếp trên `/event` (`static/src/js/event_ai_chatbox.js`, `static/src/css/event_ai_chatbox.css`, `/cdpy_ai_livechat/session`, `/cdpy_ai_livechat/messages`), patch `LivechatSessionFormRenderer` (`static/src/backend/livechat_session_bar.*`, dùng `t-key` chống xung đột Google Translate), ẩn khung Odoo livechat trùng trên `/event` và bổ sung `test_tc_lc_07_http_chatbox_widget_and_session_routes`. Chạy hồi quy Docker Odoo 19 đạt `0 failed, 0 error(s) of 43 tests` và kiểm chứng E2E trên Chrome (`0` lỗi).
- `2026-12-24 (ODOO-33 — Ẩn Chatbox AI với nhân viên nội bộ)`: Sửa bug phân vai trên `/event` — trước đó `Administrator` / nhân viên nội bộ (`base.group_user`) vẫn thấy `#cdpy_livechat_root`, gửi tin nhắn qua khung khách hàng và bị gắn nhãn `CSKH` tự chat với AI. Cập nhật `views/website_event_templates.xml` thêm điều kiện `t-if="not request.env.user.has_group('base.group_user')"` để **chỉ khách hàng (`Public` chưa đăng nhập & `Portal`)** thấy widget chatbox AI trên `/event` (nhân viên nội bộ chỉ trao đổi qua Backend Live Chat / Discuss). Bổ sung test `test_tc_lc_07c_hide_chatbox_for_internal_user` trong `tests/test_event_chat.py` (tác động "Vùng đỏ": `views/`, `tests/` → chạy hồi quy `cdpy_ai_livechat` + `cdpy_core_ai`).
- `2026-12-25 (ODOO-33 — Cải thiện trả lời ngoài phạm vi, icon tròn & ẩn scrollbar)`:
  - Cập nhật `LIVECHAT_SYSTEM_INSTRUCTION` trong `services/event_context.py` hướng dẫn Gemini trả đúng JSON schema `LiveChatAIOutput` (fix lỗi `CDPY_AI_INVALID_SCHEMA` khi hỏi câu ngoài phạm vi như thanh toán ngoại tệ) và phản hồi lịch sự hỏi khách muốn bấm `'Gặp CSKH'` hay hỏi câu khác.
  - Cập nhật `models/discuss_channel.py` giữ `cdpy_ai_mode='ai_active'` (`needs_handover=False`) khi `detected_intent='out_of_scope'` với `handover_reason` là `None`/`out_of_scope`/`insufficient_orm_data`, không khóa nhầm phiên chat (vẫn chuyển `handed_off` ngay khi `complaint` như `"quá tệ"` hoặc khách bấm `'Gặp CSKH'`).
  - Đổi nút nổi `#cdpy_chatbox_launcher` trong `views/website_event_templates.xml` + `static/src/css/event_ai_chatbox.css` thành icon tròn `56×56 px` kèm chấm xanh online và ẩn 2 thanh cuộn (`.cdpy-chatbox-messages` và mép trang `/event` `#wrapwrap`, vẫn cuộn chuột/touchpad bình thường).
  - Bổ sung unit test `test_tc_lc_05c_out_of_scope_keeps_ai_active` trong `tests/test_event_chat.py` (kiểm chứng E2E trên Chrome: `"sự kiện này thanh toán bằng nhân dân tệ được không"` giữ **`AI trực`** với `status='success'`, `"quá tệ"` chuyển **`Đã chuyển CSKH`** `reason='complaint'`).
