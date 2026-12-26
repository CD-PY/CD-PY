# ODOO-42: [FR-07] Phân tích cảm xúc tiêu cực ☹️ & Tóm tắt hội thoại (`cdpy_sentiment_label`, `cdpy_ai_chat_summary`)

- **Thẻ Jira:** [ODOO-42](https://chuyende-python-odoo.atlassian.net/browse/ODOO-42)
- **Sprint:** `Sprint_2`
- **Nhánh chính:** `feature/crm-automation`
- **Nhánh con:** `crm-automation-ODOO-42-sentiment-summary` *(PR `#43` đã merge vào `feature/crm-automation`)* & `crm-automation-ODOO-42-rag-pii-hardening` *(đợt vá PII `A1–A5` + Hybrid Few-shot RAG + `ir.cron`)*
- **Người thực hiện:** Trần Nhật Tân

---

## 1. Mục tiêu

Triển khai chức năng **Phân tích cảm xúc tiêu cực `☹️` & Tóm tắt hội thoại (`FR-07`, `AC-07.1`, `BR-03`, `BR-05`)** trong module `addons/cdpy_crm_automation/`, đồng bộ với `SRS.md`, `database-schema.md`, `ai-schema-contract.md`, `rbac-security.md` và `test-plan.md`:

- Mở rộng `discuss.channel` bổ sung các trường `cdpy_sentiment_label` (`positive` / `neutral` / `negative`), `cdpy_ai_conversation_summary` và trường liên kết chuẩn `cdpy_lead_id` (`Many2one` → `crm.lead`).
- Mở rộng `crm.lead` bổ sung `cdpy_ai_chat_summary`, trường liên kết chuẩn `cdpy_livechat_channel_id` (`Many2one` → `discuss.channel`) và `cdpy_sentiment_label` (đồng bộ hiển thị cảnh báo cảm xúc `☹️` ngay trên Lead).
- Xây dựng service phân tích cảm xúc & tóm tắt hội thoại gọi tập trung qua `env["cdpy.ai.client"].generate_structured(...)` với `task_type="sentiment_analysis"` và schema chuẩn `ChatSentimentOutput` (`sentiment_label`, `top_pain_points`, `repeated_questions`, `recommended_faq_updates`).
- Áp dụng **bộ lọc che PII 2 lớp** (trước khi gửi Gemini API và sau khi nhận kết quả trả về: Email, SĐT Việt Nam/quốc tế, CCCD/CMND, mã QR/barcode, API key/token) đảm bảo `0` rò rỉ PII trong bản tóm tắt (`BR-03`).
- Áp dụng **quy tắc ưu tiên `☹️` (`rating <= 2`)**: khi khách đã đánh giá tiêu cực trực tiếp, luôn ép `cdpy_sentiment_label = 'negative'` bất kể đầu ra LLM; khi Gemini API lỗi, timeout, tắt AI hoặc không có key, chuyển sang **Fallback cục bộ** phân tích từ khóa bất mãn & tổng hợp tóm tắt đã lọc PII an toàn (`BR-05`).
- Hỗ trợ **2 cơ chế kích hoạt kết hợp**:
  1. **Tự động an toàn (có try/except + fallback):** Khi phiên `discuss.channel` nhận đánh giá `☹️` (`rating <= 2`) hoặc chuyển sang `handed_off` với lý do khiếu nại/bất mãn (`complaint`).
  2. **Chủ động trên giao diện nội bộ:** Nút **Phân tích cảm xúc & Tóm tắt AI** trên form `discuss.channel` (CSKH / Live Chat / Sales nội bộ) và trên form `crm.lead` (Sales / CRM), đồng bộ `cdpy_ai_conversation_summary` ↔ `cdpy_ai_chat_summary` hai chiều.

> **Phân tách phạm vi tránh xung đột với `ODOO-34` (Nguyễn Văn Hiếu — `In Progress`) & `ODOO-35` (Trần Đình Tình — `Backlog`):**
> Toàn bộ logic của `ODOO-42` được đặt trong các file riêng (`models/discuss_channel_sentiment.py`, `models/crm_lead_sentiment.py`, `services/sentiment_analysis.py`, `views/sentiment_views.xml`, `tests/test_sentiment_summary.py`). Hai trường liên kết `cdpy_lead_id` (`discuss.channel`) và `cdpy_livechat_channel_id` (`crm.lead`) đặt đúng tên và kiểu `Many2one(..., ondelete="set null")` theo `database-schema.md` §3.1.4–3.1.5 để tương thích trực tiếp khi `ODOO-34` và `ODOO-35` merge vào `feature/crm-automation`.

---

## 2. Phạm vi & File dự kiến thay đổi (Cảnh báo "Vùng đỏ")

> **Lưu ý "Vùng đỏ" theo `AGENTS.md` §4:** Task này có chỉnh sửa `models/` (mở rộng schema `discuss.channel` và `crm.lead`) và `views/` dùng `xpath` trên `im_livechat.discuss_channel_view_form`, `im_livechat.discuss_channel_view_tree`, `crm.crm_lead_view_form`, `crm.crm_case_tree_view_leads`, `crm.crm_case_kanban_view_leads`, `crm.view_crm_case_leads_filter`. Checklist kiểm thử hồi quy bắt buộc được khai báo tại Mục 5.

- **Module Odoo:** `addons/cdpy_crm_automation/`
- **Files chỉnh sửa:**
  - `addons/cdpy_crm_automation/__init__.py` — import `models`, `services`.
  - `addons/cdpy_crm_automation/__manifest__.py` — bổ sung `"author": "CD-PY Group HOW"`, cập nhật `depends` thành `["cdpy_core_ai", "cdpy_ai_livechat", "crm", "event_crm", "event", "event_product", "mail"]` (đúng DAG `SRS.md` §2.1 & `ODOO-14_architecture.md`), khai báo `views/sentiment_views.xml` trong `data`.
  - `addons/cdpy_crm_automation/tests/__init__.py` — import `test_sentiment_summary` (giữ nguyên `test_demo_leads`).
- **Files tạo mới:**
  - `addons/cdpy_crm_automation/services/__init__.py`
  - `addons/cdpy_crm_automation/services/sentiment_analysis.py` — bộ lọc che PII 2 lớp (`redact_pii`), tách lịch sử hội thoại sạch, kiểm tra đánh giá `☹️` & từ khóa tiêu cực, dựng payload `ChatSentimentOutput` chuẩn `cdpy_core_ai`, định dạng bản tóm tắt tiếng Việt, và bộ phân tích Fallback cục bộ khi AI lỗi/tắt.
  - `addons/cdpy_crm_automation/models/__init__.py`
  - `addons/cdpy_crm_automation/models/discuss_channel_sentiment.py` *(Vùng đỏ)* — `_inherit = "discuss.channel"`, khai báo `cdpy_sentiment_label`, `cdpy_ai_conversation_summary`, `cdpy_lead_id`; thêm `action_cdpy_analyze_sentiment()`, đồng bộ sang `crm.lead` liên kết, và hook tự động an toàn khi `cdpy_trigger_handover(reason='complaint')` hoặc `rating_apply()` với điểm `<= 2`.
  - `addons/cdpy_crm_automation/models/crm_lead_sentiment.py` *(Vùng đỏ)* — `_inherit = "crm.lead"`, khai báo `cdpy_livechat_channel_id`, `cdpy_ai_chat_summary`, `cdpy_sentiment_label` (stored/computed đồng bộ từ phiên chat liên kết); thêm nút `action_cdpy_sync_chat_sentiment()` cho Sales/CRM cập nhật ngay từ phiên chat gắn kèm.
  - `addons/cdpy_crm_automation/views/sentiment_views.xml` *(Vùng đỏ — XPath)* — kế thừa view chuẩn Odoo 19 (`<list>`, không dùng `<tree>`):
    - `discuss.channel` form/list/search: badge cảnh báo `☹️ Tiêu cực` / `Trung tính` / `Tích cực`, trường `cdpy_lead_id`, khung tóm tắt `cdpy_ai_conversation_summary`, bộ lọc "Cảm xúc tiêu cực ☹️" và nút **Phân tích cảm xúc & Tóm tắt AI**.
    - `crm.lead` form/list/kanban/search: badge `☹️ Tiêu cực`, liên kết `cdpy_livechat_channel_id`, tab/khối `Tóm tắt hội thoại AI` (`cdpy_ai_chat_summary`), bộ lọc "Cảm xúc tiêu cực ☹️" và nút **Đồng bộ tóm tắt chat AI**.
  - `addons/cdpy_crm_automation/tests/test_sentiment_summary.py` — Unit & RBAC Test phủ `FR-07`, `AC-07.1`, lọc PII 2 lớp, ưu tiên `rating <= 2`, tự động kích hoạt khi `complaint`/handover, đồng bộ 2 chiều `discuss.channel` ↔ `crm.lead`, Fallback khi Gemini lỗi/timeout/`429`/tắt AI, và kiểm tra phân quyền (gắn `@tagged("post_install", "-at_install", "cdpy_crm_automation")`).
- **Files bổ sung ở đợt vá lỗi PII `A1–A5` & Hybrid Few-shot RAG (`crm-automation-ODOO-42-rag-pii-hardening`):**
  - `addons/cdpy_crm_automation/services/sentiment_rag.py` — bộ truy xuất Hybrid Few-shot RAG (BM25 unigram+bigram tiếng Việt + tối đa 2 mẫu neo cố định) và k-NN weighted voting cho Fallback cục bộ.
  - `addons/cdpy_crm_automation/models/sentiment_exemplar.py` *(Vùng đỏ)* — model `cdpy.sentiment.exemplar` lưu kho mẫu cảm xúc RAG (tự động lọc PII trong `create`/`write`).
  - `addons/cdpy_crm_automation/data/sentiment_exemplar_data.xml` — nạp sẵn 36 mẫu hội thoại sự kiện Việt–Anh (`noupdate="1"`).
  - `addons/cdpy_crm_automation/data/sentiment_cron.xml` — tác vụ nền `ir.cron` chạy mỗi 2 phút (`batch <= 10`, retry tối đa 2 lần).
  - `addons/cdpy_crm_automation/views/sentiment_exemplar_views.xml` *(Vùng đỏ)* — giao diện `<list>`/`<form>`/`<search>` & menu **CRM → Configuration → Kho mẫu cảm xúc AI (RAG)**.
  - `addons/cdpy_crm_automation/security/ir.model.access.csv` *(Vùng đỏ)* — phân quyền `cdpy.sentiment.exemplar` (Sales/CSKH/Event `read`, Sales Manager & Admin CRUD, chặn `public`/`portal`).
  - `addons/cdpy_crm_automation/tests/test_sentiment_rag_pii.py` — 7 bộ test phủ `A1–A5`, Hybrid RAG, Fallback k-NN (phủ định/chính sách/mỉa mai), `ir.cron` batch + retry cap và RBAC kho mẫu.

---

## 3. Các bước thực hiện

1. **Chuẩn hóa manifest & cấu trúc module (`__manifest__.py`, `__init__.py`):**
   - Cập nhật `depends` khớp `SRS.md` §2.1 (`cdpy_core_ai`, `cdpy_ai_livechat`, `crm`, `event_crm`, `event`, `event_product`, `mail`), thêm `author`, khai báo `views/sentiment_views.xml`.
   - Không sửa `demo/demo_leads.xml` và `tests/test_demo_leads.py` của `ODOO-32`.
2. **Xây dựng `services/sentiment_analysis.py`:**
   - Hàm `redact_pii(text)`: che triệt để Email, SĐT (VN 0x/+84 và số quốc tế), số CCCD/CMND (9–12 chữ số), mã vé/QR/token và chuỗi dạng API key (`AIza...`, `sk-...`) thành nhãn an toàn (`[EMAIL_AN]`, `[SDT_AN]`, `[DINH_DANH_AN]`, `[MA_BAO_MAT_AN]`).
   - Hàm `build_sentiment_ai_request(trace_id, trusted_context, history_window, user_message)`: tạo đúng payload hợp đồng `cdpy.ai.client` (`task_type="sentiment_analysis"`, `output_schema=_SCHEMAS["ChatSentimentOutput"]`, giới hạn tối đa 6 lượt `history_window` theo ràng buộc `_adapt()` trong `cdpy_core_ai/models/ai_client.py`).
   - Hàm `analyze_sentiment_fallback(turns, has_negative_rating, handoff_reason)`: phát hiện cảm xúc `negative` / `positive` / `neutral` theo quy tắc đánh giá `☹️`, `handoff_reason == 'complaint'`, từ khóa bất mãn/hài lòng tiếng Việt & Anh; trích các điểm bất mãn và câu hỏi lặp lại đã lọc PII.
   - Hàm `format_sentiment_summary(data, used_fallback=False, fallback_reason=None)`: định dạng văn bản tóm tắt ngắn gọn tiếng Việt từ `ChatSentimentOutput`, sau đó chạy lại `redact_pii()` lần 2 để đảm bảo `0` rò rỉ PII (kể cả khi LLM tự sinh chuỗi giống PII).
3. **Mở rộng `discuss.channel` (`models/discuss_channel_sentiment.py`):**
   - Khai báo `cdpy_sentiment_label` (`Selection`: `positive`, `neutral`, `negative`, default `'neutral'`, `index=True`), `cdpy_ai_conversation_summary` (`Text`), `cdpy_lead_id` (`Many2one("crm.lead", index=True, ondelete="set null")`).
   - Kiểm tra quyền nội bộ (`im_livechat.im_livechat_group_user` hoặc `sales_team.group_sale_salesman` hoặc `event.group_event_user`) trên nút `action_cdpy_analyze_sentiment()`, cấm `public`/`portal` gọi trực tiếp (`AccessError`).
   - Dùng truy vấn theo lô (`search` 1 lần cho `mail.message`, `rating.rating` và `crm.lead` liên kết) tránh N+1 query khi chạy trên nhiều phiên chat cùng lúc.
   - Override `cdpy_trigger_handover()` và `rating_apply()` (hoặc `rating.rating.create/write` nếu `rating_apply` chỉ được gọi qua controller) với `try/except` an toàn để tự động chạy phân tích cảm xúc + đồng bộ Lead khi khách đánh giá `☹️` (`rating <= 2`) hoặc handover vì `complaint` mà không bao giờ làm lỗi luồng public `/event`.
   - Đồng bộ `cdpy_ai_chat_summary` sang cả `channel.cdpy_lead_id` lẫn các `crm.lead` đang trỏ `cdpy_livechat_channel_id = channel.id` (chống bỏ sót khi liên kết chỉ gán từ 1 phía).
4. **Mở rộng `crm.lead` (`models/crm_lead_sentiment.py`):**
   - Khai báo `cdpy_livechat_channel_id` (`Many2one("discuss.channel", index=True, ondelete="set null")`), `cdpy_ai_chat_summary` (`Text`), `cdpy_sentiment_label` (`Selection`, đồng bộ từ phiên chat liên kết).
   - Khi gán/cập nhật `cdpy_livechat_channel_id` mà phiên chat đã có tóm tắt/cảm xúc → tự động kế thừa sang `crm.lead` nếu `cdpy_ai_chat_summary` đang trống.
   - Bổ sung nút `action_cdpy_sync_chat_sentiment()` (kiểm tra quyền `sales_team.group_sale_salesman`) để Sales chạy phân tích/đồng bộ trực tiếp từ form Lead.
5. **Xây dựng giao diện Odoo 19 (`views/sentiment_views.xml`):**
   - Dùng thẻ `<list>` chuẩn Odoo 19 (không dùng `<tree>`), không dùng trường `mobile` trên `crm.lead`.
   - Hiển thị rõ badge `☹️ Tiêu cực` (`decoration-danger`), `Trung tính` (`decoration-muted`), `Tích cực` (`decoration-success`), bộ lọc tìm kiếm nhanh phiên chat/Lead tiêu cực và khung tóm tắt hội thoại trên cả Discuss Live Chat và CRM Lead (Form, List, Kanban, Search).
6. **Viết & chạy Unit Test + Test thực tế (`tests/test_sentiment_summary.py`):**
   - Mock toàn bộ Gemini HTTP call bằng `cdpy_core_ai.tests.mock_gemini` (không gọi mạng thật trong unit test).
   - Kiểm chứng các ca: cảm xúc tiêu cực `☹️` qua Mock Gemini, ưu tiên ép `negative` khi `rating <= 2`, tự động kích hoạt khi `complaint` handover, lọc PII 2 lớp (`0` email/SĐT/CCCD trong input gửi AI lẫn output lưu DB), đồng bộ 2 chiều `discuss.channel` ↔ `crm.lead`, Fallback khi Gemini trả `429`/timeout/`invalid_output`/`AI_CHATBOT_ENABLED=False`, và chặn user `public`/`portal` gọi hàm nội bộ (`AccessError`).

---

## 4. Lưu ý kỹ thuật (Kế thừa Odoo 19 / Security / Env / Fallback)

- **Kế thừa Odoo 19:** Không sửa core Odoo; kế thừa `discuss.channel` và `crm.lead` qua `_inherit`; chỉ dùng `<list>`, `discuss.channel`, `crm.lead.phone` (tuyệt đối không dùng `<tree>`, `mail.channel`, `crm.lead.mobile`).
- **Tương thích `cdpy_core_ai` (`ODOO-28`):** Chú ý `_adapt()` trong `cdpy_core_ai/models/ai_client.py` giới hạn `len(history_window) <= 6` và so khớp chính xác `output_schema == _SCHEMAS["ChatSentimentOutput"]`. Kiểm tra `ai_client is not None` (không dùng `bool(ai_client)` vì `AbstractModel` empty recordset có `bool == False`).
- **Phân quyền & Hạn chế `sudo()` (`rbac-security.md` §6):**
  - Ở luồng nội bộ (`action_cdpy_analyze_sentiment`, `action_cdpy_sync_chat_sentiment`): giữ nguyên `self.env.user`, kiểm tra nhóm quyền hợp lệ trước khi thao tác; không cho `public`/`portal` gọi.
  - Ở hook tự động khi khách public gửi đánh giá `☹️` hoặc bị handover `complaint`: chỉ ghi đúng 2 trường `cdpy_sentiment_label`, `cdpy_ai_conversation_summary` trên chính kênh chat của phiên đó và đồng bộ `cdpy_ai_chat_summary` sang Lead đã gắn sẵn (không đọc dữ liệu khách/sự kiện khác, không làm gián đoạn phản hồi cho khách).
- **Tránh lỗi Known Issue (`docs/known-issues/cdpy_core_ai.md`):** Gắn `@tagged("post_install", "-at_install", "cdpy_crm_automation")` cho class test để không vấp `res_partner.autopost_bills` khi tạo `res.users` ở giai đoạn `at_install`.
- **Biến môi trường:** Không thêm biến mới vào `.env.example`; dùng cấu hình `cdpy_core_ai` sẵn có.

---

## 5. Cách kiểm tra (Verification & Regression Checklist)

- [x] Kiểm tra cú pháp Python: `python -m compileall -q addons/cdpy_crm_automation` (`0` lỗi).
- [x] Kiểm tra XML hợp lệ toàn bộ `addons/cdpy_crm_automation/**/*.xml` (`7/7` file hợp lệ, `0` `<tree>`, `0` `mail.channel`, `0` `crm.lead.mobile`).
- [x] Cài đặt / nâng cấp sạch `cdpy_crm_automation` và chạy bộ test trên Docker `odoo:19.0` + `postgres:16`:
  - `cdpy_odoo19_test` (`CDPY_EXPECT_DEMO=0`, `--test-tags /cdpy_crm_automation,/cdpy_ai_livechat`): **`0 failed, 0 error(s) of 27 tests`** (`26` stats `cdpy_crm_automation` + `13` stats `cdpy_ai_livechat`), `0 ERROR`, `0 CRITICAL`.
- [x] **Test hồi quy (Regression Test — Vùng đỏ):**
  - [x] `cdpy_ai_livechat` (`13` test stats, gồm `TC-LC-01..07` & Handover `ODOO-33`) pass 100%.
  - [x] Form/List/Kanban của `discuss.channel` (Live Chat Sessions), `crm.lead` và `cdpy.sentiment.exemplar` nâng cấp sạch trên DB `odoo19` (`UPGRADE_EXIT=0`).
  - [x] `demo/demo_leads.xml` và `TestDemoLeads` pass sạch.
- [x] **Kiểm thử thực tế trên giao diện Odoo 19 (`http://localhost:8069`, DB `odoo19`):**
  - [x] Kiểm thử 5 case PII `A1–A5` trên chatbox `/event` (`Visitor #72`, `id=73`) + bấm `☹️` + nút thủ công **Phân tích cảm xúc & Tóm tắt AI**: `A1` (`[MA_VE_AN]`), `A2` (`0` lộ `079 201 012 345`), `A3` (`[SDT_AN]`), `A4` (giữ `500000000`), `A5` (giữ `ticket online`) đều đạt, `0` lỗi JS/server.
  - [x] Kiểm thử câu mỉa mai (`Visitor #73`, `id=74`, *"Chờ 2 tiếng mới có người trả lời, dịch vụ quá đỉnh, tuyệt vời thật sự!"*): gắn đúng `☹️ Tiêu cực` (đối chiếu 4 mẫu RAG).
  - [x] Đồng bộ 2 chiều `discuss.channel` ↔ `crm.lead` sạch PII.

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)

- `2026-12-23 (ODOO-42)`: Khởi tạo Plan Sprint 2 cho `FR-07` (`cdpy_crm_automation`) trên nhánh `crm-automation-ODOO-42-sentiment-summary`, chờ duyệt trước khi viết code.
- `2026-12-23 (ODOO-42 — Fix UI Odoo 19 livechat_session_form)`: Trong Odoo 19, `im_livechat.discuss_channel_view_form` dùng `js_class="livechat_session_form"` nên OWL renderer thay thế `<header>`/`<sheet>` XML truyền thống. Đã bổ sung OWL patch `static/src/backend/livechat_sentiment_bar.js` + `livechat_sentiment_bar.xml` (khai báo trong `web.assets_backend`) kế thừa `im_livechat.LivechatDiscuss` để hiển thị nút **Phân tích cảm xúc & Tóm tắt AI**, badge `☹️ Tiêu cực`, liên kết `Lead CRM`, cảnh báo đỏ và khung tóm tắt đã lọc PII trực tiếp trên phiên Live Chat; đồng thời bổ sung đồng bộ `cdpy_livechat_channel_id` ngay trong `DiscussChannelSentiment.create()`.
- `2026-12-24 (ODOO-42 — Fix tích hợp thứ tự /cdpy_ai_livechat/ask)`: Override `_cdpy_record_chat_turn()` trong `models/discuss_channel_sentiment.py` để đồng bộ lại nhãn cảm xúc và bản tóm tắt lọc PII ngay sau khi tin nhắn phàn nàn của khách trên `/event` được lưu vào `mail.message` (tránh thiếu nội dung tin nhắn cuối khi `cdpy_trigger_handover` chạy trước `_cdpy_record_chat_turn`), kèm unit test `test_09_public_ask_turn_ordering_captures_complaint_message`.
- `2026-12-24 (ODOO-42 — Tích hợp thanh đánh giá 😊/😐/☹️ trên chatbox /event)`: Kế thừa QWeb `cdpy_ai_livechat.website_event_livechat_context` (`views/website_event_rating_templates.xml`) + frontend assets (`static/src/frontend/event_chatbox_rating.js`, `.css`) + route public `/cdpy_crm_automation/rate` (`controllers/main.py`, xác minh `_check_cdpy_visitor_access` chống giả mạo UUID `RBAC-03`, chỉ nhận điểm `1/3/5`, lọc PII feedback) để khách trên `/event` bấm trực tiếp `☹️` kích hoạt phân tích cảm xúc và đồng bộ `crm.lead`; kèm HTTP & security test `test_10_http_public_rating_triggers_negative_and_blocks_spoofing`.
- `2026-12-25 (ODOO-42 — Vá 5 lỗi PII A1–A5 & Nâng cấp Hybrid Few-shot RAG + ir.cron)`: Trên nhánh `crm-automation-ODOO-42-rag-pii-hardening`:
  - Vá triệt để 5 lỗi PII trong `services/sentiment_analysis.py`: A1 (`mã vé ABC123456` có dấu), A2 (`079 201 012 345` CCCD có dấu cách/gạch nối), A3 (`(091) 234 5678` đầu số SĐT trong ngoặc), A4 (`giá 500000000` không che nhầm số tiền 9 chữ số), A5 (`ticket online` không che nhầm chữ thường thiếu chữ số).
  - Bổ sung Hybrid Few-shot RAG (`services/sentiment_rag.py` BM25 unigram+bigram + 2 mẫu neo mỉa mai/hỏi chính sách, model `cdpy.sentiment.exemplar`, 36 mẫu seed tại `data/sentiment_exemplar_data.xml`, menu **CRM → Configuration → Kho mẫu cảm xúc AI (RAG)**, RBAC: Sales/CSKH/Event `read`, Sales Manager/Admin CRUD, chặn `public`/`portal`).
  - Nâng cấp Fallback cục bộ kết hợp luật phủ định + k-NN voting trên kho mẫu RAG, và bổ sung `ir.cron` chạy nền mỗi 2 phút (`batch <= 10`, ưu tiên phiên `☹️`/Handover, retry tối đa 2 lần khi gặp lỗi tạm `429`/timeout, dừng ngay khi tắt AI).
  - Xác minh `27/27` tests (`0 failed, 0 error(s)`, gồm `10` test FR-07 + `7` test RAG/PII mới + `1` `TestDemoLeads` + `9` test hồi quy `cdpy_ai_livechat`) và kiểm thử E2E thực tế trên Chrome (`Visitor #72` cho `A1–A5`, `Visitor #73` cho câu mỉa mai RAG — `0` lỗi JS/server).
