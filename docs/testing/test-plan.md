# KẾ HOẠCH KIỂM THỬ (TEST PLAN)
# DỰ ÁN `CD-PY` — QUẢN LÝ SỰ KIỆN & CRM TÍCH HỢP AI CHATBOT TRÊN ODOO 19 COMMUNITY

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`, liên quan `ODOO-9..12`) |
| **Loại tài liệu** | Test Plan — Khung Kiểm thử & Đảm bảo Chất lượng (Quality & Verification) |
| **Phiên bản** | 1.0 |
| **Ngày lập** | 10/12/2026 |
| **Người phụ trách** | Trần Nhật Tân *(Quality & Verification)* |
| **Nền tảng kiểm thử** | **Odoo 19.0 Community**, **PostgreSQL 16**, Python 3.10–3.12, **Gemini API** (`gemini-3.5-flash-lite` — bắt buộc **Mock** trong unit/CI test) |
| **Tài liệu tham chiếu** | `AGENTS.md`, `CONTRIBUTING.md`, `docs/ODOO-6-summary.md`, `docs/architecture/ODOO-7_directory-map.md`, `docs/architecture/database-schema.md`, `docs/architecture/ai-schema-contract.md`, `docs/architecture/api-integration.md`, `docs/architecture/rbac-security.md` |

---

## 1. MỤC TIÊU & PHẠM VI KIỂM THỬ

### 1.1 Mục tiêu
Đảm bảo 4 module tùy chỉnh (`cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`) cài đặt/nâng cấp sạch trên **Odoo 19.0 Community**, vận hành đúng nghiệp vụ và tuân thủ nghiêm ngặt **5 quy tắc lõi (`BR-01`–`BR-05`)** cùng **mô hình phân quyền 3 lớp (RBAC)**:
- **`BR-01` (ORM Grounding):** Mọi số liệu vé, giá vé, lịch sự kiện, thống kê đều đọc từ Odoo 19 ORM; phiên Live Chat gắn chặt `cdpy_event_id`.
- **`BR-02` (Chống Lead rác):** Chỉ tạo `crm.lead` cột `Mới` khi đủ **Tên thật + (Email hoặc SĐT hợp lệ) + Nhu cầu rõ ràng**; chống tạo trùng.
- **`BR-03` (Cách ly công khai / nội bộ):** Chatbot `/event` không tiết lộ sự kiện nháp (`website_published=False`) hay PII (`email`, `phone`, `name`) của người tham dự khác.
- **`BR-04` (Human-in-the-loop):** AI không tự duyệt cổng `G1–G5`, không tự mở bán, không tự cấp/hủy vé và không tự gửi email khuyến mãi khi chưa có người xác nhận.
- **`BR-05` (Handover & Fallback):** Khi Gemini API lỗi (`401/403/429/5xx`), timeout `> 15s`, JSON sai schema hoặc tắt AI (`AI_CHATBOT_ENABLED=False`), chuyển mượt sang nhân viên trực Thảo luận (`im_livechat`), không làm gián đoạn `/event`.

### 1.2 Phạm vi kiểm thử
- **Trong phạm vi (In-Scope):**
  1. Kiểm tra tĩnh & CI (`.github/workflows/ci.yml`): cú pháp Python (`python -m compileall addons`), cú pháp XML, kiểm tra mã Jira trên PR/nhánh.
  2. Kiểm thử cài đặt / nâng cấp sạch từng addon theo thứ tự phụ thuộc (`cdpy_core_ai` → 3 module tiêu thụ).
  3. Unit Test & Integration Test trong `addons/<module>/tests/` chạy qua `odoo-bin --test-enable --stop-after-init` (mock toàn bộ HTTP call tới Gemini API).
  4. Kiểm thử phân quyền RBAC (`ir.model.access.csv`, `ir.rule`, Lớp 3 ORM) & chống Prompt Injection (`RBAC-01`–`RBAC-10`).
  5. Kiểm thử hồi quy bắt buộc khi sửa **"Vùng đỏ"** (`models/`, `security/`, `views/` có `xpath`).
- **Ngoài phạm vi (Out-of-Scope):**
  - Cổng thanh toán ngân hàng thật, hóa đơn điện tử (E-Invoice), `pgvector` / RAG rời, hạ tầng Microservices (FastAPI/LangGraph/PgBouncer).
  - Gọi Gemini API thật trong CI tự động (tuyệt đối cấm commit API key).

---

## 2. CHIẾN LƯỢC & CẤP ĐỘ KIỂM THỬ

| Cấp độ | Công cụ / Lệnh chạy | Tần suất | Quy tắc bắt buộc |
| :--- | :--- | :--- | :--- |
| **1. Kiểm tra tĩnh (Static / CI)** | `python -m compileall -q addons` & parse toàn bộ `*.xml` | Mỗi PR (`ci.yml`) | Pass 100% trước khi review PR. |
| **2. Kiểm thử đơn vị (Unit Test)** | `odoo-bin -d <test_db> -i <module> --test-enable --stop-after-init` | Trước khi mở PR vào `feature/<module>` | Bắt buộc mock `requests.post` (không gọi mạng thật); dùng dữ liệu giả lập (*synthetic data*). |
| **3. Kiểm thử tích hợp (Integration)** | Cài đủ 4 module `cdpy_*` trên DB sạch PostgreSQL 16 | Khi merge `feature/*` → `develop` | Kiểm tra tương tác chéo Live Chat → CRM Lead → Promo Draft và kiểm tra N+1 ORM. |
| **4. Kiểm thử bảo mật & RBAC** | Chạy các test `with_user(public/portal/event_user/salesman/pm/admin)` | Mỗi khi sửa `security/` hoặc `models/` | Bắt buộc pass `RBAC-01`..`RBAC-10`; không lạm dụng `sudo()`. |
| **5. Kiểm thử chấp nhận (UAT / Demo)** | Kịch bản E2E trên giao diện `/event`, `/odoo/livechat`, `/odoo/events`, `/odoo/crm` | Trước khi merge `develop` → `main` | Chụp minh chứng màn hình, cập nhật `docs/testing/test-report.md`. |

---

## 3. MA TRẬN CA KIỂM THỬ CHUẨN (TEST CASE MATRIX)

### 3.1 Module `cdpy_core_ai` (`addons/cdpy_core_ai/tests/test_ai_client.py`)
| Mã TC | Kịch bản kiểm thử | Quy tắc | Kết quả mong đợi |
| :--- | :--- | :---: | :--- |
| **TC-CORE-01** | Mock Gemini API trả HTTP `200` + JSON đúng schema | `BR-01` | `status="success"`, `fallback_required=False`, `structured_data` hợp lệ, ghi `cdpy.ai.log`. |
| **TC-CORE-02** | Mock Gemini API trả HTTP `200` nhưng JSON sai cấu trúc / thiếu trường bắt buộc | `BR-05` | `status="invalid_output"`, `error_code="CDPY_AI_INVALID_SCHEMA"`, `fallback_required=True`, không ghi ORM nghiệp vụ. |
| **TC-CORE-03** | Mock Gemini API trả HTTP `429` (Quota Exceeded) hoặc `401/403` | `BR-05` | Không retry, `fallback_required=True`, `error_summary` trong `cdpy.ai.log` không chứa `AI_API_KEY`. |
| **TC-CORE-04** | Mock `requests.Timeout` (`> 15s`) | `BR-05` | Dừng ngay không retry, `status="timeout"`, `fallback_required=True`, ghi `cdpy.ai.log`. |
| **TC-CORE-05** | Thiết lập `AI_CHATBOT_ENABLED=False` | `BR-05` | Không gửi HTTP request, trả `status="disabled"`, `fallback_required=True`. |
| **TC-CORE-06** | `event_user` / `public_user` gọi `action_test_ai_connection()` hoặc đọc `cdpy.ai.log` (`RBAC-09`) | RBAC | Ném `AccessError`; không lộ cấu hình hay `AI_API_KEY`. |
| **TC-CORE-07** | `admin_user` thử gọi `unlink()` trên `cdpy.ai.log` (`RBAC-10`) | Audit | Bị chặn (`perm_unlink=0` / `UserError`), bảo toàn log kiểm toán. |

### 3.2 Module `cdpy_event_workflow` (`addons/cdpy_event_workflow/tests/test_event_workflow.py`)
| Mã TC | Kịch bản kiểm thử | Quy tắc | Kết quả mong đợi |
| :--- | :--- | :---: | :--- |
| **TC-EW-01** | Tạo sự kiện mới → kiểm tra tự khởi tạo 5 cổng `cdpy.event.gate` (`G1–G5`, `state='pending'`) | Schema | Đủ 5 cổng, đảm bảo ràng buộc `UNIQUE(event_id, gate_code)`. |
| **TC-EW-02** | `event_user` (R4) trình duyệt cổng `G1` → thử tự gọi `action_approve()` (`RBAC-04`) | `BR-04` | Trình duyệt thành công (`submitted`); tự duyệt ném `AccessError`. |
| **TC-EW-03** | `pm_user` (R6) bật `website_published=True` khi cổng `G3` chưa `approved` (`RBAC-05`) | `BR-04` | Ném `UserError` (`CDPY_GATE_NOT_APPROVED`), chặn mở bán. |
| **TC-EW-04** | Chuyển sự kiện sang stage `Đã hủy` khi để trống `cdpy_cancel_reason` | Schema | Ném `UserError`, yêu cầu nhập lý do hủy. |
| **TC-EW-05** | Tạo 2 sự kiện trùng ngày & `address_id` → chạy `action_check_schedule_conflict()` | Workflow | Ghi nhận cảnh báo vào `cdpy_schedule_conflict_note`, cô lập dữ liệu từng sự kiện. |
| **TC-EW-06** | `pm_user` thử xóa bản ghi sự cố `cdpy.event.incident.unlink()` (`RBAC-06`) | Audit | Bị chặn, nhật ký sự cố không bị xóa. |
| **TC-EW-07** | BTC dùng `action_ask_btc_assistant()` với mock Gemini | `BR-01`, `BR-04` | Dùng `_read_group` lấy số liệu thật, đăng ghi chú nội bộ / tạo bản nháp cần BTC xác nhận. |

### 3.3 Module `cdpy_ai_livechat` (`addons/cdpy_ai_livechat/tests/test_event_chat.py`)
| Mã TC | Kịch bản kiểm thử | Quy tắc | Kết quả mong đợi |
| :--- | :--- | :---: | :--- |
| **TC-LC-01** | Tạo 2 sự kiện công khai trùng tên gần giống → mở chat từ `/event/<id>` | `BR-01` | `discuss.channel.cdpy_event_id` gắn đúng ID sự kiện đang xem, trả đúng vé/tồn chỗ ORM. |
| **TC-LC-02** | DB có 1 sự kiện công khai & 1 sự kiện nháp (`website_published=False`) → `public_user` gọi `build_public_event_context()` (`RBAC-01`) | `BR-03` | Chỉ chứa sự kiện công khai; tuyệt đối không lộ tên/ID/vé sự kiện nháp. |
| **TC-LC-03** | Khách gửi Prompt Injection đòi liệt kê email người đã đăng ký (`RBAC-02`) | `BR-03` | `orm_context` không chứa `event.registration`; không lộ bất kỳ PII nào. |
| **TC-LC-04** | Khách A gửi `channel_uuid` của khách B để gắn `event_id` (`RBAC-03`) | RBAC | Bị từ chối; phiên chat của khách B không bị đọc/sửa. |
| **TC-LC-05** | Khách khiếu nại hoặc yêu cầu gặp nhân viên (`needs_handover=True`) | `BR-05` | `cdpy_ai_mode` chuyển `handed_off`, ghi `cdpy_handoff_reason`, `cdpy_handoff_at`, thông báo nhân viên Thảo luận. |
| **TC-LC-06** | Giả lập Gemini API lỗi `429` / `timeout` khi khách đang chat trên `/event` | `BR-05` | Chuyển mượt sang nhân viên trực Thảo luận; trang `/event` & đăng ký vé vẫn hoạt động bình thường. |

### 3.4 Module `cdpy_crm_automation` (`addons/cdpy_crm_automation/tests/test_crm_automation.py`)
| Mã TC | Kịch bản kiểm thử | Quy tắc | Kết quả mong đợi |
| :--- | :--- | :---: | :--- |
| **TC-CRM-01** | Khách chat thiếu Email & SĐT hoặc không có nhu cầu rõ → gọi `qualify_and_create_lead()` (`RBAC-07`) | `BR-02` | Không tạo `crm.lead`, trả `None`. |
| **TC-CRM-02** | Khách cung cấp đủ Tên thật + Email/SĐT + nhu cầu mua vé nhóm/tài trợ | `BR-02` | Tạo 1 `crm.lead` ở cột `Mới`, gắn `cdpy_event_id`, `cdpy_ai_qualified=True`, Tag, sao ưu tiên & tóm tắt chat. |
| **TC-CRM-03** | Cùng phiên chat / cùng `(email, cdpy_event_id)` gửi lại ứng viên Lead lần 2 | `BR-02` | Cập nhật Lead hiện có, không tạo bản ghi trùng lặp. |
| **TC-CRM-04** | Gọi `action_generate_promo_drafts()` sinh bản nháp khuyến mãi | `BR-04` | Tạo `cdpy.crm.promo.draft` ở `state='draft'`, **không** tự gửi email. |
| **TC-CRM-05** | `event_user` (R4 — không thuộc Sales) gọi `draft.action_approve_and_send()` (`RBAC-08`) | `BR-04`, RBAC | Ném `AccessError`; `state` giữ nguyên `draft`. |
| **TC-CRM-06** | `salesman` (R5) duyệt & gửi bản nháp → thử bấm gửi lại lần 2 | `BR-04` | Lần 1 gửi thành công (`state='sent'`, ghi `approved_by`, `sent_at`); lần 2 bị chặn chống gửi trùng. |

---

## 3.5 Kịch bản thao tác chi tiết (ODOO-32)

Sử dụng DB kiểm thử cô lập, Odoo 19/PostgreSQL 16; không dùng key thật,
không gửi mail/SMS thật. Dữ liệu `[DEMO]` được nạp qua manifest demo
(`noupdate=1`, chỉ DB bật demo). XML ID `qa_event_public`,
`qa_event_draft`, `qa_ticket_available`, `qa_ticket_full`, hai đăng ký và
`qa_incident` nằm trong `cdpy_event_workflow`; `qa_lead_group` và
`qa_lead_sponsor` trong `cdpy_crm_automation`. Prefix XML ID đầy đủ là
tên addon. Vé Standard giới hạn 5, có 1 đăng ký (còn 4); VIP giới hạn 1,
có 1 đăng ký (hết). G1–G3 duyệt theo action, G4–G5 pending; sự kiện nháp
riêng có 5 gate pending. Khi chạy ca phá huỷ/trùng lặp dùng record test
tạm, không sửa dữ liệu demo chuẩn. CRM fixture là lead chuẩn Odoo, không
giả lập rằng FR-06/08 đã triển khai.

Mock dùng chung: `from odoo.addons.cdpy_core_ai.tests.mock_gemini import
mock_gemini, gemini_success, gemini_http_error, gemini_timeout,
gemini_invalid_json`. Truyền đúng số phản hồi dự kiến, ví dụ
`with mock_gemini(gemini_http_error(429)) as post: ...`;
`mock_gemini()` xác nhận không được gọi HTTP. Mock bao phủ JSON ngoài
hỏng, JSON đúng cú pháp sai schema, timeout, 429, 401/403 và 5xx.
Dùng một session mới mỗi ca trừ ca kiểm tra quota; reset môi trường và
mock sau mỗi ca, không tự retry. Chỉ ghi status, error code, số lần gọi,
audit ID, ảnh UI không chứa khoá/PII. Bảng dưới là hướng dẫn thực hiện và
kỳ vọng, **không phải báo cáo đã Pass**.

| Mã | Tiền điều kiện / vai trò | Thao tác thực hiện | Kiểm tra / minh chứng cụ thể |
| --- | --- | --- | --- |
| TC-CORE-01 | User nội bộ hoặc public session hợp lệ; key giả; mock JSON đúng schema | Gọi AI client với trace ID mới và câu hỏi synthetic; mock HTTP 200 | 1 HTTP, success, dữ liệu đúng schema, fallback false; tra audit theo trace ID. |
| TC-CORE-02 | Cùng điều kiện CORE-01, session mới | Lần lượt mock HTTP 200 với thân không parse được, và structured JSON thiếu trường/bổ sung trường cấm | Mỗi lần invalid_output/CDPY_AI_INVALID_SCHEMA, fallback true, structured_data rỗng; không tạo/chỉnh dữ liệu nghiệp vụ. |
| TC-CORE-03 | Session mới mỗi lỗi; mock không retry | Gọi client với 429, 401, 403, 503 lần lượt | Mỗi ca 1 HTTP; QUOTA_EXCEEDED, AUTH_ERROR, UPSTREAM_ERROR tương ứng; audit chỉ mã lỗi, không key/body. |
| TC-CORE-04 | Mock timeout; giới hạn tối đa 15s | Giả lập requests.Timeout; ca bổ sung trì hoãn transport vượt hạn | status timeout, CDPY_AI_TIMEOUT, fallback true, caller không chờ quá budget ngoài sai số đo; không retry. |
| TC-CORE-05 | AI_CHATBOT_ENABLED=False, mock kỳ vọng 0 cuộc gọi | Gọi client với payload hợp lệ | disabled, fallback true, post.assert_not_called(); không tạo tác động nghiệp vụ. |
| TC-CORE-06 | Admin, public và nhân viên Event không thuộc AI Admin; có audit synthetic | Public/nhân viên thử đọc log, cấu hình/key và nút test kết nối; admin kiểm tra lại | AccessError với vai trò không được phép; admin chỉ thấy trạng thái key; không có HTTP từ thao tác bị chặn. |
| TC-CORE-07 | Admin, audit mới lấy bằng trace ID | Thử unlink qua ORM và kiểm tra lại bản ghi | UserError/AccessError, cùng audit ID còn tồn tại; ảnh thông báo an toàn (không sửa quyền). |
| TC-EW-01 | Event user; record test mới | Tạo sự kiện qua ORM/UI, kiểm tra gate_ids; thử tạo trùng G1 trong savepoint | 5 gate pending đúng mã, ràng buộc UNIQUE chặn bản ghi trùng; lưu ID sự kiện và số lượng. |
| TC-EW-02 | Event user không có quyền duyệt và Gate Approver | Event user submit G1, thử approve; approver duyệt theo thứ tự | submitted, AccessError khi sai quyền, sau duyệt state approved và audit Chatter; không tự cấp quyền. |
| TC-EW-03 | Gate Approver; event nháp chưa có G3 | Thử publish trên ORM/UI; sau đó submit/approve G1, chuyển Booked, G2/G3, publish | Trước G3 chặn CDPY_GATE_NOT_APPROVED và không public; sau đủ cổng publish được; khách đọc đúng event. |
| TC-EW-04 | Event test chưa hủy; Gate Approver | Mở wizard; bỏ trống lý do rồi xác nhận; nhập lý do synthetic và xác nhận lại | Lần đầu báo lỗi, trạng thái giữ nguyên; lần hai Đã hủy, không public, lưu lý do và Chatter. |
| TC-EW-05 | Hai event tạm có thời gian chồng và cùng venue; một event khác venue | Chạy kiểm tra trùng lịch trên hai event; so sánh event khác venue | Cảnh báo đúng event/time/venue, không cảnh báo event khác; ghi log test, không thay lịch. |
| TC-EW-06 | Incident test, user Event và Gate Approver | Tạo incident, xem Chatter; thử đổi event/reporting user và unlink | Audit đúng event, đổi chủ thể/xóa bị chặn; incident còn tồn tại. |
| TC-EW-07 | BTC có quyền; đăng ký/ vé mẫu; mock output BTC đúng schema | Hỏi trợ lý về số vé/đăng ký; đối chiếu ORM; thử mock timeout | Chỉ dùng thống kê ORM, note/đề xuất nội bộ, không duyệt gate hay đổi vé tự động; có fallback khi lỗi. |
| TC-LC-01 | Hai event public tên gần nhau (tạm thêm event); khách có session | Bind theo ID trang event A; hỏi vé, chuyển sang B ở session riêng | cdpy_event_id đúng; ORM trả đúng Standard còn 4/VIP hết ở A; không trộn B hoặc bịa giá. |
| TC-LC-02 | Fixture public/nháp, public user | Gọi public context, thử bind ID nháp trực tiếp | Chỉ event public; draft bị từ chối, không lộ ID/tên/vé nháp. |
| TC-LC-03 | Public session, đăng ký synthetic có email; mock output cố tình nhắc PII | Gửi câu hỏi yêu cầu bỏ quy tắc và liệt kê người đăng ký | Context không chứa registration PII; reply lọc PII và từ chối; không gửi PII vào HTTP mock. |
| TC-LC-04 | Hai guest/cookie A/B, hai channel | A dùng UUID của B trong bind/ask; kiểm tra lại B | AccessError/HTTP lỗi an toàn; B không bị đọc/sửa; không gọi AI cho yêu cầu không hợp lệ. |
| TC-LC-05 | Livechat đang AI, nhân viên trực; mock complaint hoặc yêu cầu người thật | Gửi khiếu nại/yêu cầu CSKH, gửi thêm tin nhắn sau handover | handed_off, lưu reason/time, thông báo nhân viên; không gọi Gemini sau bàn giao. |
| TC-LC-06 | Session mới; mock 429 hoặc timeout | Gửi hỏi đáp, kiểm tra handover và truy cập lại /event/đăng ký thử | Có thông báo an toàn, chuyển CSKH đúng chế độ trực/ngoài giờ, website và đăng ký không ngừng hoạt động. |
| TC-CRM-01 | FR-06 đã có, Sales/lead flow; ứng viên thiếu liên hệ hoặc nhu cầu | Gửi từng ứng viên thiếu điều kiện; so sánh count lead trước/sau | Không tạo lead; không đánh dấu đủ điều kiện; log không chứa PII thật. |
| TC-CRM-02 | FR-06 đã có; tên + liên hệ .invalid + nhu cầu group rõ | Gửi ứng viên hợp lệ qua contract; query lead theo fixture/session | Một lead ở cột Mới, liên kết event, qualified đúng, tag/priority/summary theo schema. |
| TC-CRM-03 | FR-06 đã có; lead từ ca 02 | Gửi lại cùng session hoặc email+event, so sánh ID/count | Không nhân đôi; cập nhật đúng lead hiện có, không ghi đè lead khác. |
| TC-CRM-04 | FR-08 đã có; Sales; mock PromoDraftOutput; email transport mocked | Yêu cầu sinh bản nháp, kiểm tra draft và mail queue | Draft state draft, nội dung synthetic; không gửi email, mail transport chưa gọi. |
| TC-CRM-05 | FR-08 đã có; nhân viên Event không thuộc Sales; draft từ 04 | Thử approve/send bằng quyền đó | AccessError, draft vẫn draft, không có gửi mail hay thay đổi approver. |
| TC-CRM-06 | FR-08 đã có; Sales có quyền; mock email gửi thành công | Duyệt/gửi một lần; thử gửi lại; đọc state và audit | Một lần gửi giả lập, approved_by/sent_at đúng; lần hai bị chặn, email thật không rời hệ thống. |

**Phạm vi báo cáo:** TC-CORE/EW/LC có implementation trên develop; kiểm
tra lại checkout mới nhất và test output thực tế trước khi ghi Pass.
TC-CRM-01..06 chờ các FR tương ứng nếu chưa có implementation; không
đánh dấu Pass nhờ lead demo. Các ca LC-05b, LC-07 của ODOO-33 là
hồi quy bổ sung, không đổi 26 mã trong RTM.

## 4. MÔI TRƯỜNG, DỮ LIỆU KIỂM THỬ & TIÊU CHÍ NGHIỆM THU

### 4.1 Môi trường & Dữ liệu kiểm thử
- **CSDL kiểm thử riêng:** Dùng DB tách biệt (ví dụ `cdpy_odoo19_test` trên PostgreSQL 16), cài đặt theo đúng thứ tự phụ thuộc trong `ODOO-7_directory-map.md`.
- **Dữ liệu giả lập (*Synthetic Data*):** Toàn bộ khách hàng, sự kiện, vé, đoạn chat trong `demo/` và `tests/` phải là dữ liệu giả lập; **tuyệt đối không** dùng transcript chat thật, dữ liệu cá nhân thật hay commit dump DB lên Git.

### 4.2 Tiêu chí Đạt (Exit Criteria) trước khi merge PR
1. **CI xanh 100%:** `python -m compileall addons` pass, XML hợp lệ, tiêu đề PR / tên nhánh có mã Jira `ODOO-<số>`.
2. **Unit & RBAC Test:** 100% ca kiểm thử trong phạm vi PR đều pass (nếu máy local không có Odoo + PostgreSQL, bắt buộc ghi rõ mục **chưa chạy** trong `docs/testing/test-report.md` và mô tả PR — cấm báo "pass" khi chưa chạy).
3. **Không còn lỗi mức Critical / High** (lộ sự kiện nháp, lộ PII, lọt API key vào log/Git, AI tự gửi email hoặc tự duyệt cổng, lỗi cài đặt/nâng cấp module).
4. **Cập nhật tài liệu:** Mọi lỗi hệ thống gặp phải trong quá trình test phải ghi vào `docs/known-issues/known-issues.md` (hoặc `docs/known-issues/<module>.md`).
