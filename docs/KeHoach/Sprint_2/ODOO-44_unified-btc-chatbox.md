# ODOO-44: Tích hợp toàn bộ chức năng Trợ lý AI (BTC) vào một box chat thống nhất

- **Thẻ Jira:** [ODOO-44](https://chuyende-python-odoo.atlassian.net/browse/ODOO-44) (`[FE/UI]`)
- **Sprint:** Sprint_2
- **Nhánh chính (base & PR target):** `feature/event-workflow` *(đã đồng bộ `origin/develop` `75b402d`)*
- **Nhánh con:** `event-workflow-ODOO-44-unified-btc-chatbox`
- **Người thực hiện:** Nguyễn Văn Hiếu

## 1. Mục tiêu
Thay thế giao diện form nhập liệu & nút bấm rời rạc hiện tại của Trợ lý AI (BTC) trong `addons/cdpy_event_workflow/` bằng **MỘT khung box chat hội thoại OWL thống nhất, hiện đại, co giãn được kích thước**, gom trọn vẹn toàn bộ luồng nghiệp vụ `ODOO-30` (G1–G5, vé, Calendar, báo cáo) và `ODOO-43` (tải 4 biểu mẫu chuẩn + upload file G1):
- **Bong bóng hội thoại 2 chiều** (BTC ↔ Trợ lý AI BTC) kèm lịch sử tin nhắn, trạng thái đang xử lý (loading) và mốc thời gian.
- **Co giãn kích thước linh hoạt:** hỗ trợ kéo thả cạnh/góc (resize) và nút phóng to / thu nhỏ toàn màn hình trên desktop, không vỡ bố cục.
- **Thanh nhập tin nhắn ghim đáy:** hỗ trợ `Enter` gửi nhanh (`Shift+Enter` xuống dòng), các nút gợi ý nhanh theo từng cổng `G1–G5`, nút đính kèm file (`.docx`, `.xlsx`, `.md`, `.pdf`, `<= 5MB`) và menu tải 4 biểu mẫu chuẩn ngay trong khung chat.
- **Thẻ xem trước đề xuất & thao tác thủ công ngay trong khung chat:** hiển thị tiến độ G1 (5/5 mục + hạng vé đề xuất), cổng kiểm soát G1–G5, hạng vé/quota, lịch Calendar và nút xác nhận thủ công (**tuân thủ tuyệt đối `BR-04`**, không tự tạo/tự duyệt sự kiện).
- **Xử lý góp ý thực tế (Comment `#10124`):** Khi BTC hỏi mở / nhờ tư vấn ở G1 (vd: *"hãy cho tôi một số tên sự kiện để tôi chọn"*, gợi ý ý tưởng, mô tả, kịch bản...), định tuyến gọi `cdpy_core_ai` LLM để trả lời tự nhiên (có fallback gợi ý an toàn khi AI API lỗi theo `BR-05`) thay vì ép template cứng báo thiếu 5/5 mục; chỉ áp checklist đủ 5/5 mục G1 khi BTC xác nhận tạo sự kiện nháp.
- **Phân tách tuyệt đối nội bộ / công khai (`BR-03`):** Chỉ nạp trong `web.assets_backend` và chỉ hiển thị cho `event.group_event_user`, không đụng hay rò rỉ sang chatbox khách hàng `/event` (`cdpy_ai_livechat`).

## 2. Phạm vi & File dự kiến thay đổi
- **Module Odoo:** `addons/cdpy_event_workflow/` (tuyệt đối **không** sửa core Odoo, `cdpy_core_ai/`, `cdpy_ai_livechat/`, `cdpy_crm_automation/`).
- **Files tạo mới:**
  - `addons/cdpy_event_workflow/static/src/backend/btc_unified_chatbox.js` — OWL 2 Client Action (`cdpy_btc_unified_chatbox`): quản lý danh sách phiên, bong bóng hội thoại 2 chiều, kéo thả co giãn kích thước & phóng to/thu nhỏ, phím `Enter`, gợi ý nhanh theo cổng G1–G5, tải 4 mẫu & upload file G1, thẻ xem trước đề xuất & nút duyệt thủ công.
  - `addons/cdpy_event_workflow/static/src/backend/btc_unified_chatbox.xml` — QWeb template chuẩn OWL cho giao diện box chat thống nhất.
  - `addons/cdpy_event_workflow/static/src/backend/btc_unified_chatbox.css` — CSS hiện đại, responsive trên desktop, hỗ trợ resize handle & chế độ fullscreen, không xung đột style core Odoo.
  - `addons/cdpy_event_workflow/tests/test_btc_unified_chatbox.py` — Unit Test kiểm chứng:
    1. Câu hỏi mở / tư vấn ở G1 (vd: *"hãy cho tôi một số tên sự kiện để tôi chọn"*) gọi qua `cdpy.ai.client` trả về gợi ý tự nhiên (và fallback hữu ích khi AI lỗi), **không** trả template cứng báo thiếu 5/5 mục và **không** tự tạo `event.event`.
    2. Toàn bộ API cho box chat thống nhất (`api_list_sessions`, `api_create_session`, `api_get_session_state`, `api_send_message`, `api_import_g1_file`, `api_confirm_create_event_g1`, `api_gate_action`).
    3. Phân quyền RBAC: chặn user thường (`base.group_user` không có `event.group_event_user`), chặn `event_user` tự duyệt cổng qua `api_gate_action` (`AccessError`), giữ nguyên khóa cổng tuần tự `ODOO-29`.
- **Files chỉnh sửa:**
  - `addons/cdpy_event_workflow/__manifest__.py` — khai báo `assets["web.assets_backend"]` cho JS/XML/CSS của `btc_unified_chatbox`.
  - `addons/cdpy_event_workflow/models/btc_copilot.py` — bổ sung định tuyến câu hỏi mở/tư vấn G1 qua `cdpy.ai.client` (`BTCAssistantOutput`, luôn kiểm tra `ai_client is not None`) và các method `api_*` an toàn cho giao diện box chat OWL.
  - `addons/cdpy_event_workflow/views/btc_copilot_views.xml` — thêm `ir.actions.client` (`action_cdpy_btc_unified_chatbox`) gắn vào menu `Events -> Trợ lý AI (BTC)`, giữ nguyên form/list view `action_cdpy_btc_copilot` làm fallback & xem chi tiết.
  - `addons/cdpy_event_workflow/tests/__init__.py` — import `test_btc_unified_chatbox`.
- **Không đụng tới:** `cdpy_core_ai/`, `cdpy_ai_livechat/`, `cdpy_crm_automation/`, `report/README.md`, `.agents/`.

## 3. Phân loại "Vùng đỏ" (Red Zone)
Task này có chạm vào các vùng sau (cần test hồi quy kỹ ở Nhịp 2):
- `models/btc_copilot.py`: thêm định tuyến câu hỏi mở ở G1 và các method `api_*` (không thay đổi schema DB, không sửa `event_event.py` hay `event_gate.py`).
- `views/btc_copilot_views.xml` & `__manifest__.py`: thêm `ir.actions.client` và bundle `web.assets_backend`.
- `security/`: không thay đổi ACL cũ; toàn bộ API mới kiểm tra `event.group_event_user` và thao tác duyệt cổng gọi trực tiếp `cdpy.event.gate` (giữ nguyên kiểm tra `group_cdpy_gate_approver` của `ODOO-29`).

## 4. Các bước thực hiện chi tiết
1. **Backend — Định tuyến câu hỏi mở G1 & API cho Box chat (`models/btc_copilot.py`):**
   - Thêm `_is_open_consultation_request(text)` nhận diện câu hỏi mở/nhờ tư vấn (gợi ý tên sự kiện, ý tưởng, mô tả, nội dung, kịch bản, slogan...) khi chưa có `event_id` và tin nhắn không mang lệnh khởi tạo với dữ liệu cụ thể.
   - Gọi `cdpy.ai.client.generate_structured` (`feature_module="event_workflow"`, `actor_scope="internal_btc"`, `response_schema_name="BTCAssistantOutput"`) để trả về câu trả lời tư vấn tự nhiên; nếu AI client không khả dụng/lỗi (`BR-05`), trả về gợi ý tên/ý tưởng mẫu thân thiện kèm hướng dẫn bước tiếp theo.
   - Bổ sung các method `api_list_sessions`, `api_create_session`, `api_get_session_state`, `api_send_message`, `api_import_g1_file`, `api_confirm_create_event_g1`, `api_gate_action` — tất cả trả về JSON sạch, kiểm tra `_check_btc_access()`, không lạm dụng `sudo()`.
2. **Frontend — OWL 2 Unified Box Chat (`static/src/backend/btc_unified_chatbox.*`):**
   - Sidebar danh sách phiên + nút `+ Phiên mới` (có thể thu gọn).
   - Khung chat chính co giãn kích thước mượt mà (kéo thả cạnh phải/dưới/góc bằng pointer events + nút Phóng to / Thu nhỏ toàn màn hình).
   - Bong bóng hội thoại 2 chiều (BTC bên phải, AI bên trái kèm avatar, badge cổng, mốc thời gian) + trạng thái loading khi AI đang phản hồi / đọc file.
   - Thẻ xem trước đề xuất ngay trong khung chat:
     - G1 (khi chưa có event): hiển thị 5/5 mục đề xuất + danh sách hạng vé đọc được + nút **"Tạo sự kiện nháp & Mở G1"** (`BR-04`).
     - G1–G5 (khi đã có event): thẻ cổng kiểm soát (hiển thị nút Phê duyệt / Từ chối / Hoàn tác chỉ cho `Gate Approver`), thẻ hạng vé & quota, thẻ lịch Calendar (G4), nút mở sự kiện & nút Admin duyệt hủy (G3).
   - Thanh nhập ghim đáy: nút gợi ý nhanh theo cổng hiện tại, dropdown tải 4 biểu mẫu chuẩn (`.docx`, `.xlsx`, `.md`, `.pdf`), nút đính kèm file upload (`<= 5MB`), textarea hỗ trợ `Enter` gửi nhanh / `Shift+Enter` xuống dòng.
3. **Khai báo Assets & Menu (`__manifest__.py`, `views/btc_copilot_views.xml`):**
   - Đăng ký 3 file static trong `web.assets_backend`.
   - Khai báo `action_cdpy_btc_unified_chatbox` (`tag: cdpy_btc_unified_chatbox`) và trỏ `menu_cdpy_btc_copilot` vào action này.
4. **Unit Tests & Kiểm thử UI Playwright Headless:**
   - Viết `tests/test_btc_unified_chatbox.py`.
   - Chạy `compileall`, XML check, `docker compose run --rm odoo odoo -d odoo19 -u cdpy_event_workflow --test-tags /cdpy_event_workflow --stop-after-init` (pass 100% test mới + toàn bộ hồi quy `ODOO-29`, `ODOO-30`, `ODOO-43`).
   - Test UI ngầm bằng Playwright headless (`1440x900`, `JS_ERRORS: 0`): chụp ảnh giao diện box chat thống nhất, hỏi mở gợi ý tên sự kiện, tải 4 mẫu + upload file G1 điền thẻ xem trước (chưa tạo event), kéo giãn / phóng to khung chat, và xuất báo cáo `ODOO-44-BaoCao-Nop.pdf`.

## 5. Lưu ý kỹ thuật
- Chuẩn Odoo 19 OWL (`@odoo-module` không bắt buộc nhưng tuân thủ ES module chuẩn trong `web.assets_backend`, dùng `Component`, `useState`, `useRef`, `onWillStart`, `onMounted`, `useService("orm")`, `useService("action")`, `useService("notification")`).
- Luôn kiểm tra `ai_client is not None` (không dùng `if ai_client:`).
- Không rò rỉ dữ liệu nội bộ ra `/event`; chỉ người dùng thuộc `event.group_event_user` mới truy cập được.
- Giữ nguyên `<list>`, `role="status"` và không sửa các ràng buộc khóa cổng của `ODOO-29`.

## 6. Cách kiểm tra (Verification) & Test hồi quy
- [ ] `python -m compileall -q addons`
- [ ] Parse toàn bộ XML trong `addons/cdpy_event_workflow/` (chuẩn Odoo 19)
- [ ] Unit Test mới (`test_btc_unified_chatbox.py`) + **Test hồi quy toàn bộ `cdpy_event_workflow`** trên Docker `odoo:19.0`:
  - [ ] `test_event_workflow.py` (`ODOO-29` khóa cổng & stage locks)
  - [ ] `test_btc_assistant.py` (`ODOO-30` Chatter `/ai`)
  - [ ] `test_btc_copilot.py` (`ODOO-30` strict G1–G5 & proactive signals)
  - [ ] `test_g1_file_import.py` (`ODOO-43` 4 biểu mẫu, bảo mật file, AI fallback)
  - [ ] `test_demo_data.py`
- [ ] Test UI thực tế bằng Playwright headless (`JS_ERRORS: 0`):
  - [ ] Mở `Events -> Trợ lý AI (BTC)` thấy box chat thống nhất, bong bóng 2 chiều, thanh nhập ghim đáy.
  - [ ] Gửi câu hỏi mở *"hãy cho tôi một số tên sự kiện để tôi chọn"* → AI trả lời gợi ý tự nhiên (không ép thiếu 5/5 mục).
  - [ ] Tải 4 biểu mẫu & upload file `.xlsx` ngay trong box chat → thẻ xem trước G1 hiện đầy đủ (chưa tạo event — `BR-04`).
  - [ ] Thao tác kéo giãn kích thước & bấm phóng to/thu nhỏ toàn màn hình mượt mà, không vỡ layout.

## 7. Checklist Nghiệm thu (AC) theo Jira ODOO-44
- [ ] **AC1:** Toàn bộ luồng chat AI, tải 4 biểu mẫu, upload file G1, xem đề xuất & bấm duyệt thao tác trọn vẹn trong 1 box chat duy nhất.
- [ ] **AC2:** Khung chat co giãn kích thước mượt mà (kéo thả hoặc phóng to/thu nhỏ) trên màn hình desktop.
- [ ] **AC3:** Câu hỏi mở / tư vấn ở G1 được định tuyến qua `cdpy_core_ai` LLM trả lời tự nhiên (comment `#10124`).
- [ ] **AC4:** Không phá vỡ khóa cổng G1–G5 / RBAC của `ODOO-29`, không lộ ra `/event`, và giữ nguyên toàn bộ test `cdpy_event_workflow` pass CI (`0 ERROR / 0 CRITICAL`).

## 8. Nhật ký sửa lỗi / Cập nhật (Revision)
- `2026-12-27 (ODOO-44)`: Khởi tạo Plan Nhịp 1 trên nhánh `event-workflow-ODOO-44-unified-btc-chatbox` (tách từ `feature/event-workflow` đã đồng bộ `origin/develop` `75b402d`). Chờ duyệt trước khi viết code.

