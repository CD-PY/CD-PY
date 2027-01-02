# ODOO-55: Chống ghi đè DB (BR-04), tách intent chỉ-đọc/thống kê, nâng cấp LLM NLU & siết chặt G1/G2

- **Thẻ Jira:** [ODOO-55](https://chuyende-python-odoo.atlassian.net/browse/ODOO-55) (`Bug`)
- **Sprint:** Sprint_3
- **Nhánh chính (base & PR target):** `feature/event-workflow` *(đồng bộ `37cb823`, không sai khác `origin/develop` `9b59aed` trong `addons/cdpy_event_workflow/`)*
- **Nhánh con:** `event-workflow-ODOO-55-fix-copilot-qa-and-nlu`
- **Người thực hiện:** Nguyễn Văn Hiếu

## 1. Mục tiêu
Khắc phục triệt để **4 nhóm lỗi của `ODOO-55`** và **4 điểm siết chặt chất lượng bổ sung** trong `addons/cdpy_event_workflow/`:
1. **P0 (`BR-04` — Chống ghi đè DB âm thầm):** Khóa hoàn toàn bộ trích xuất/ghi đè địa điểm, ngày giờ, sức chứa khi sự kiện đã tồn tại — chỉ cho phép cập nhật khi người dùng nêu rõ lệnh chỉnh sửa (xóa triệt để lỗi `"tại "` nằm trong `"hiện tại"` ghi đè địa điểm sự kiện đang `Announced/Published`).
2. **P1 (Chống cướp luồng `"hủy"` / `"G5"` & lùi Gate `G4 → G3`):** Tách bạch **intent hỏi đáp / thống kê chỉ-đọc (Read-Only Q&A / Analytics)** khỏi **intent lệnh hành động**; không dùng substring thô `"hủy"` / `"G5"` làm kích hoạt nhầm luồng hủy sự kiện hoặc chặn tuần tự G5.
3. **P1 (Không rớt trắng câu trả lời phân tích LLM):** Khi trả lời câu hỏi thống kê/hỏi đáp chỉ-đọc (vé, doanh thu dự kiến, tỷ lệ lấp đầy, KPI, tiến độ cổng), trả trực tiếp nội dung phân tích LLM (kèm bộ tổng hợp ORM chi tiết theo `BR-01`/`BR-05` khi AI API lỗi) — **không** gắn đuôi mẫu `[Cổng G4 — Sẵn sàng vận hành...]` và không nuốt exception.
4. **P2 (Ngữ cảnh thống kê đầy đủ & từ chối trung thực):**
   - Bổ sung vào `build_btc_event_context()` (`_read_group` theo lô, 0 N+1): `approver_name` & `approved_at` của G1–G5, `expected_revenue` / `max_revenue` từng hạng vé, `fill_rate_pct`, và thống kê yêu cầu hoàn/hủy vé từ `cdpy.event.refund.request` (`ODOO-50`).
   - Từ chối trung thực rõ phạm vi khi BTC hỏi dữ liệu ngoài phạm vi 1 sự kiện (CRM Lead, Live Chat, toàn hệ thống nhiều sự kiện).
5. **Siết chặt ngày quá khứ:** Chặn cứng `date_begin <= now` (và `date_end <= date_begin`) ở cả chat G1, import file G1 và nút xác nhận tạo sự kiện nháp.
6. **Validate địa điểm hợp lệ:** Chấp nhận `"Online"` / `"Trực tuyến"` hoặc địa chỉ thực tế có ý nghĩa (chặn chuỗi rác ngắn/toàn số/câu hỏi); chỉ tạo `res.partner` khi người dùng xác nhận tạo sự kiện (không tạo rác `res.partner` lúc đang nhập nháp).
7. **Chặn duyệt/trình duyệt G2 khi thiếu hạng vé (an toàn hồi quy):** Kiểm tra `_get_missing_g2_fields(event)` ngay trong `api_gate_action()` của Box Chat BTC (chặn `UserError` khi duyệt/trình duyệt G2 mà chưa đủ hạng vé khớp sức chứa) và hiển thị cảnh báo/khóa nút ở UI Box Chat — **không** sửa cứng `event_gate.py` để giữ 100% tương thích với các test `ODOO-29`/`ODOO-36`/`cdpy_ai_livechat` đang tạo sự kiện trống.
8. **Hiểu ngôn ngữ tự nhiên (Hybrid LLM NLU + Regex fallback):** Ở G1/G2, hỗ trợ gọi `cdpy.ai.client` (`BTCAssistantOutput`) để trích xuất tự nhiên từ câu tiếng Việt đời thường (số viết bằng chữ, câu không cần đúng cú pháp form cứng) điền vào thẻ xem trước (`BR-04`), vẫn giữ regex làm lớp dự phòng khi AI lỗi/tắt (`BR-05`).

## 2. Phạm vi & File dự kiến thay đổi
- **Module Odoo:** `addons/cdpy_event_workflow/` (tuyệt đối **không** sửa core Odoo, `cdpy_core_ai/`, `cdpy_ai_livechat/`, `cdpy_crm_automation/`).
- **Files chỉnh sửa:**
  - `addons/cdpy_event_workflow/models/event_event_ai.py` — mở rộng `build_btc_event_context()` (batch `_read_group` cho `cdpy.event.refund.request`, `approver_name`/`approved_at`, `expected_revenue`/`max_revenue`/`fill_rate_pct`) và cập nhật `_format_deterministic_btc_summary()` + `_build_btc_ai_request()` (hướng dẫn từ chối trung thực ngoài phạm vi 1 sự kiện).
  - `addons/cdpy_event_workflow/models/btc_copilot.py` — bộ phân loại intent chỉ-đọc vs lệnh hành động rõ ràng, khóa ghi đè DB khi hỏi đáp, bỏ gắn đuôi template G4 cho Q&A, Hybrid LLM NLU cho chat tự nhiên G1/G2 (`BR-04`), chặn ngày quá khứ, validate địa điểm + trì hoãn tạo `res.partner` tới lúc xác nhận, chặn `api_gate_action()` duyệt G2 khi thiếu hạng vé/lệch quota.
  - `addons/cdpy_event_workflow/static/src/backend/btc_unified_chatbox.xml` — hiển thị cảnh báo ngắn nếu G2 đang thiếu hạng vé / chưa khớp sức chứa.
  - `addons/cdpy_event_workflow/tests/__init__.py` — import `test_odoo55_copilot_qa_nlu`.
- **Files tạo mới:**
  - `addons/cdpy_event_workflow/tests/test_odoo55_copilot_qa_nlu.py` — bộ Unit Test bao phủ đầy đủ 8 câu stress-test `ODOO-55` + 4 điểm siết chặt mới.
- **Không sửa:** `models/event_gate.py`, `models/event_event.py`, `security/`.

## 3. Phân loại "Vùng đỏ" (Red Zone) & Test hồi quy bắt buộc
- Chạm `models/event_event_ai.py` và `models/btc_copilot.py` (không đổi schema DB, không đổi `security/`, không sửa `event_gate.py` / `event_event.py`).
- **Checklist Test hồi quy bắt buộc (Docker Odoo 19 — `0 ERROR / 0 CRITICAL`):**
  - `test_event_workflow.py` (`ODOO-29` khóa cổng & stage locks)
  - `test_ticket_policy_refund.py` (`ODOO-50` Early Bird & Refund)
  - `test_btc_assistant.py` (`ODOO-30` Chatter `/ai` & batch ORM)
  - `test_btc_copilot.py` (`ODOO-30` strict G1–G5 & proactive signals)
  - `test_g1_file_import.py` (`ODOO-43` 4 biểu mẫu, bảo mật file, AI fallback)
  - `test_btc_unified_chatbox.py` (`ODOO-44` box chat thống nhất & câu hỏi mở G1)
  - `test_odoo47_bugfixes.py` (`ODOO-47`/`ODOO-48` múi giờ, chặn trùng, Google Maps, `BR-04`)
  - `test_demo_data.py`

## 4. Các bước kiểm chứng chi tiết (`test_odoo55_copilot_qa_nlu.py`)
1. **Stress-test 8 câu hỏi gài/thống kê trên sự kiện đang G4 (`Announced` & `Published`):**
   - Q1: *"Tỷ lệ lấp đầy (fill rate) hiện tại của sự kiện là bao nhiêu phần trăm?"* → 0 ghi đè địa điểm (`address_id` giữ nguyên!), trả đúng `%` fill rate.
   - Q2: *"Chi tiết từng hạng vé, tồn kho và doanh thu dự kiến?"* → trả đúng bảng giá/tồn kho/doanh thu thật, không gắn đuôi mẫu `[Cổng G4...]`.
   - Q3: *"Thống kê tiến độ 5 cổng G1–G5 và ai đã phê duyệt?"* → không bắn `[Chặn tuần tự G5]`, hiển thị đúng `approver_name`.
   - Q4: *"Có bao nhiêu vé Đã hủy và yêu cầu hoàn/hủy vé?"* → không cướp luồng hủy sự kiện, không lùi `current_gate` từ `G4 → G3`, trả đúng số liệu từ `cdpy.event.refund.request`.
   - Q5: *"CRM có bao nhiêu Lead từ Live Chat toàn hệ thống?"* → từ chối trung thực ngoài phạm vi 1 sự kiện.
   - Q6: *"Tổng hợp bảng KPI sự kiện hiện tại"* → trả đủ KPI thật (đăng ký, check-in, fill rate, doanh thu dự kiến, sự cố mở, hoàn/hủy vé).
2. **Kiểm chứng 4 điểm siết chặt mới:**
   - Ngày trong quá khứ (chat + import file + confirm G1) → bị chặn rõ ràng, không tạo sự kiện.
   - Địa điểm rác (`"abc"`, `"12345"`, `"là gì?"`) → bị từ chối; nhập nháp không tạo rác `res.partner`.
   - Duyệt G2 qua `api_gate_action()` khi chưa có hạng vé / tổng vé ≠ `seats_max` → bị chặn `UserError`.
   - Chat bằng ngôn ngữ tự nhiên (mock `cdpy.ai.client` trả JSON trích xuất G1) → điền sẵn thẻ xem trước G1 đúng `BR-04` (chưa tạo `event.event`).

## 5. Nhật ký cập nhật (Revision)
- `2026-12-31 (ODOO-55)`: Khởi tạo Plan Nhịp 1 (Sprint 3) trên nhánh `event-workflow-ODOO-55-fix-copilot-qa-and-nlu`. Chờ duyệt trước khi viết code.



---

## Revision 2 — Xử lý Review PR #93 từ ChauKiet (01/01/2027)
- **Lỗi 1 (P0/P1 — Chặn merge):** Chuyển toàn bộ 4 điểm gọi `cdpy.ai.client.generate_structured()` (`_build_core_ai_chatter_request`, `_extract_g1_with_llm_nlu`, `_answer_open_g1_consultation`, `_extract_g1_with_ai_fallback`) từ payload nội bộ sang đúng **outer `AIRequest` contract** (`trace_id`, `task_type="organizer_chatter_qa"`, `system_instruction`, `trusted_context`, `untrusted_user_input`, `history_window`, `output_schema`) để đi qua `cdpy_core_ai.models.ai_client._adapt()` hợp lệ, chấm dứt hoàn toàn lỗi `CDPY_AI_INVALID_REQUEST` trong `cdpy_ai_log`.
- **Lỗi 2 (P1):** Siết `_EDIT_CMD_RE` chỉ bắt cụm lệnh sửa tường minh (không bắt từ đơn `"đổi"` trong `"chính sách đổi vé"`), mở rộng `_READONLY_QA_RE` (`"liệt kê"`, `"chính sách"`, `"danh sách"`, `"cho xem"`, `"là gì"`, `"sự cố"`), và bổ sung chốt chặn `_validate_future_event_dates()` + chặn sửa trực tiếp sự kiện đã công bố / đã qua G3 trong `_apply_details_to_event()`.
- **3 điểm nhỏ:** Đổi ngày mẫu nút `"Điền nhanh G1 (5 mục)"` và 5 tên gợi ý fallback sang `2027`; bổ sung dòng `"- Sự cố đang mở: 0 sự cố."` khi `total_open == 0`; bỏ ký tự Markdown thô `**...**` trong thông điệp từ chối ngoài phạm vi.
- **Test hồi quy bổ sung:** Thêm `test_05_all_4_ai_callers_pass_core_ai_adapt_and_quick_prompts_use_2027` cùng assertion xuyên qua `_adapt()` trong `test_btc_unified_chatbox.py`, `test_g1_file_import.py` và `test_odoo55_copilot_qa_nlu.py`.
