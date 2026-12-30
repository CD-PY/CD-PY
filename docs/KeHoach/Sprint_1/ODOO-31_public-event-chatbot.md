# ODOO-31: Chatbot hỏi đáp công khai trên trang `/event` (`FR-04`)

- **Thẻ Jira:** [`ODOO-31`](https://chuyende-python-odoo.atlassian.net/browse/ODOO-31)
- **Sprint:** `Sprint_1` (`17/12 – 30/12/2026`)
- **Nhánh chính:** `feature/ai-livechat`
- **Nhánh con:** `ai-livechat-ODOO-31-public-event-chatbot`
- **Người thực hiện:** Châu Tuấn Kiệt *(Team Leader & Delivery)*

---

## 1. Mục tiêu
Xây dựng tính năng **Chatbot hỏi đáp 24/7 công khai trên trang `/event`** trong module `addons/cdpy_ai_livechat` (`FR-04`), đáp ứng:
- **`BR-01` (ORM Grounding & Gắn chặt `cdpy_event_id`):** Mọi câu trả lời về lịch, địa điểm, giá vé (`event_product`), chỗ trống (`seats_available`, `is_sold_out`) phải truy vấn trực tiếp từ Odoo 19 ORM; phiên chat bắt buộc gắn đúng `cdpy_event_id` của trang `/event/<id>` để không nhầm các sự kiện tên gần giống.
- **`BR-03` (Cách ly công khai / nội bộ & Chống lộ PII):** Chỉ đọc sự kiện `website_published=True` bằng quyền người dùng công khai (cấm `sudo()` khi build ngữ cảnh `VisitorEventContext`), không đọc `event.registration` hay ghi chú nội bộ BTC, chống Prompt Injection và từ chối giả mạo `channel_uuid`.
- Chuẩn bị sẵn kiến trúc gọi contract `env["cdpy.ai.client"].generate_structured(...)` (khớp `ODOO-14_architecture.md` & `ai-schema-contract.md` `LiveChatAIOutput`) để ghép trơn tru với `ODOO-28` (`cdpy_core_ai`) khi Tình merge vào `develop`, đồng thời hỗ trợ fallback ORM an toàn khi `cdpy.ai.client` chưa sẵn sàng.

---

## 2. Phạm vi & File dự kiến thay đổi *(Tác động "Vùng đỏ": `models/`, `security/`, `views/`)*
- **Module Odoo:** `addons/cdpy_ai_livechat/`
- **Files tạo mới / chỉnh sửa:**
  - `addons/cdpy_ai_livechat/__manifest__.py` *(cập nhật `depends` đích: `cdpy_core_ai`, `event`, `website_event`, `event_product`, `im_livechat`, `website_livechat`, `mail` + khai báo data XML)*
  - `addons/cdpy_ai_livechat/__init__.py`
  - `addons/cdpy_ai_livechat/models/__init__.py`
  - `addons/cdpy_ai_livechat/models/discuss_channel.py` *(`_inherit = "discuss.channel"`, thêm `cdpy_event_id`, `cdpy_ai_mode`, `cdpy_handoff_reason`, `cdpy_handoff_at`, kiểm tra sở hữu phiên `channel_uuid` / persona, gọi `cdpy.ai.client`)*
  - `addons/cdpy_ai_livechat/models/im_livechat_channel.py` *(`_inherit = "im_livechat.channel"`, thêm `cdpy_ai_enabled`, `cdpy_ai_fallback_message`)*
  - `addons/cdpy_ai_livechat/services/__init__.py`
  - `addons/cdpy_ai_livechat/services/event_context.py` *(`build_public_event_context()`, lọc PII, chuẩn hóa payload `AIRequest` & `LiveChatAIOutput` schema)*
  - `addons/cdpy_ai_livechat/controllers/__init__.py`
  - `addons/cdpy_ai_livechat/controllers/main.py` *(mở rộng `WebsiteLivechat` gắn `cdpy_event_id` khi mở phiên từ `/event` và endpoint công khai kiểm chứng sở hữu `channel_uuid`)*
  - `addons/cdpy_ai_livechat/security/ir.model.access.csv` & `addons/cdpy_ai_livechat/security/livechat_security.xml` *(`ir.rule` tách `base.group_public`/`base.group_portal` chỉ thấy `website_published=True`)*
  - `addons/cdpy_ai_livechat/views/discuss_channel_views.xml` *(kế thừa `im_livechat.discuss_channel_view_form`)*
  - `addons/cdpy_ai_livechat/views/im_livechat_channel_views.xml` *(kế thừa `im_livechat.im_livechat_channel_view_form`)*
  - `addons/cdpy_ai_livechat/views/website_event_templates.xml` *(kế thừa `website_event.layout` nhúng `data-cdpy-event-id` công khai)*
  - `addons/cdpy_ai_livechat/tests/__init__.py` & `addons/cdpy_ai_livechat/tests/test_event_chat.py` *(`TC-LC-01`–`TC-LC-04` & `RBAC-01`–`RBAC-03`)*

---

## 3. Các bước thực hiện
1. Chuẩn hóa `__manifest__.py` theo `ODOO-14_architecture.md`.
2. Xây dựng tầng `services/event_context.py` truy vấn ORM công khai (`website_published=True`, batch prefetch `event_ticket_ids`, dùng `price` từ `event_product`, cấm `sudo()`, strip HTML an toàn, lọc bỏ PII khỏi output).
3. Mở rộng `discuss.channel` và `im_livechat.channel`: gắn chặt `cdpy_event_id`, kiểm tra quyền sở hữu phiên (`channel_uuid` & `_get_current_persona()`), và xây dựng hàm xử lý tin nhắn gọi `env["cdpy.ai.client"].generate_structured(...)` với JSON Schema `LiveChatAIOutput` khớp 100% `cdpy_core_ai/services/schemas.json`.
4. Kế thừa `WebsiteLivechat` controller (`_process_extra_channel_params` + `/cdpy_ai_livechat/bind_event`) và QWeb template `website_event.layout` trên trang `/event`.
5. Khai báo `security/livechat_security.xml` (`RR-01` cho `event.event` public/portal) và view mở rộng form Live Chat.
6. Viết Unit Test `TC-LC-01..04` (`RBAC-01..03`) trong `tests/test_event_chat.py` dùng Mock Gemini / Mock `cdpy.ai.client`.

---

## 4. Lưu ý kỹ thuật & Kế hoạch kiểm thử hồi quy ("Vùng đỏ")
- **Kế thừa Odoo 19:** Dùng `discuss.channel` (không dùng `mail.channel`), dùng trường `price` từ `event_product` (không dùng `event_sale` trừ khi cần đơn hàng), kiểm tra `<list>` thay `<tree>`.
- **Security & Chống `sudo()`:**
  - Tuyệt đối KHÔNG dùng `sudo()` khi truy vấn `event.event` hay `event.event.ticket` trong `build_public_event_context()`.
  - Chỉ cho phép visitor gắn `cdpy_event_id` vào phiên `discuss.channel` khi xác minh đúng `channel.uuid` và đúng `partner`/`mail.guest` hiện tại (`RBAC-03` / `TC-LC-04`).
- **Checklist test hồi quy ("Vùng đỏ"):**
  - [ ] Trang `/event` & `/event/<id>/register` hoạt động bình thường với khách Public khi bật/tắt AI.
  - [ ] Cổng Live Chat chuẩn (`im_livechat`) vẫn tạo/nhắn tin phiên chat bình thường khi không có `cdpy_event_id`.
  - [ ] Khách Public/Portal không thể đọc sự kiện nháp (`website_published=False`) hoặc `event.registration` của người khác.

---

## 5. Cách kiểm tra (Verification)
- [x] `python -m compileall -q addons/cdpy_ai_livechat` *(Pass, exit 0 — ngày 18/12/2026)*
- [x] Parse kiểm tra hợp lệ toàn bộ file XML (`views/*.xml`, `security/*.xml`) và `__manifest__.py` *(Pass 5/5 file, `0` thẻ `<tree>`)*
- [x] Cài đặt & chạy `odoo -c /etc/odoo/odoo.conf -d cdpy_odoo19_test -u cdpy_ai_livechat --test-enable --test-tags cdpy_ai_livechat --stop-after-init --without-demo=all` trên Docker Odoo 19 (`odoo:19.0` + `postgres:16`) *(Pass **`0 failed, 0 error(s) of 4 tests`** (`TC-LC-01`..`TC-LC-04` / `RBAC-01`..`RBAC-03`), **`0 ERROR/CRITICAL`**)*
- [x] Ghép chạy thật với `cdpy_core_ai` (`ODOO-28`) sau khi `PR #22` vào `develop` *(Pass trên Docker `odoo:19.0`: cài mới 3 module đạt **`0 failed, 0 error(s) of 32 tests`**, `odoo shell` gọi hợp đồng thật `cdpy.ai.client.generate_structured` từ `discuss.channel.cdpy_ask_public_assistant` qua schema validation và ghi `cdpy.ai.log` thành công)*

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- `2026-12-18 (ODOO-31)`: Châu Tuấn Kiệt khởi tạo file Plan Sprint 1 cho `FR-04` (`cdpy_ai_livechat`) trước khi triển khai code song song.
- `2026-12-18 (ODOO-31 — Test Odoo 19 Docker)`: Phát hiện `public_user` bị chặn `ir.rule` trên `res.partner` khi đọc `event.address_id.name` và ràng buộc `livechat_operator_id` trên `discuss.channel` Odoo 19. Đã bổ sung `_extract_public_venue()` đọc an toàn địa điểm chỉ sau khi xác minh `website_published=True` (không lộ PII) và chạy lại `--test-enable` trên `cdpy_odoo19_test` đạt `0 failed, 0 error(s) of 4 tests`.
- `2026-12-20 (ODOO-31 — Test ghép 3 module & Đồng bộ develop)`: Đã kiểm tra ghép chung `cdpy_core_ai` (`6fcd11d`) + `cdpy_event_workflow` (`c1245d9`) + `cdpy_ai_livechat` trên DB `cdpy_odoo19_int_test` (`32/32` test đạt, gọi thật `cdpy.ai.client` qua schema validation) và đồng bộ nhánh theo `origin/develop` (`a82a5ca`, sau khi merge `PR #22`).
- ODOO-31 · Trần Đình Tình nhận sửa lỗi BR-01 khi sự kiện còn 47 chỗ nhưng vé Tiêu chuẩn còn hạn mức 48. Trong dịch vụ ngữ cảnh và tuyến hỏi đáp công khai, áp dụng đồng thời giới hạn sự kiện và hạng vé, giữ giới hạn chung khi mua nhiều hạng. Kiểm thử 50 vé, hạng không giới hạn, hết chỗ, ngừng bán, phiên đã chuyển CSKH và hồi quy OTP/CRM. Không thay đổi tồn vé, phân quyền hoặc quy trình mua.
- Kiểm tra ODOO-31 trên Odoo 19/PostgreSQL 16 không demo. Ba ca TestTicketCapacity đạt. Nhánh module 5c0ba6a ghép bản sửa còn lỗi TC-LC-07 do operator_user.partner_id (thiếu 347dc06). Bản ghép thử với develop ec68523 đạt 125/125. Chạy riêng hàm với quyền Public, đọc cdpy_demo sự kiện 1 cho kết quả 47 chỗ chung, tối đa 47 Tiêu chuẩn và 10 VIP. Chưa triển khai máy demo.
- ODOO-31 · PR #78 ghép develop 4a0e4c2. Giữ dòng tổng chỗ chung cả khi không có hạng vé, bỏ dòng trùng, giữ nguyên hướng dẫn VND, VietQR và PayOS. Hồi quy giới hạn vé, thanh toán trong câu trả lời, bàn giao CSKH, OTP và CRM trên DB QA riêng.
- QA PR #78 trên Odoo 19 và PostgreSQL 16 không demo đạt 126/126 test của bốn module, gồm 4 ca TestTicketCapacity. Kiểm tra nội dung hướng dẫn thanh toán, không thực hiện giao dịch thật.
