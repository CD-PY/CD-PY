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

## 4. MÔI TRƯỜNG, DỮ LIỆU KIỂM THỬ & TIÊU CHÍ NGHIỆM THU

### 4.1 Môi trường & Dữ liệu kiểm thử
- **CSDL kiểm thử riêng:** Dùng DB tách biệt (ví dụ `cdpy_odoo19_test` trên PostgreSQL 16), cài đặt theo đúng thứ tự phụ thuộc trong `ODOO-7_directory-map.md`.
- **Dữ liệu giả lập (*Synthetic Data*):** Toàn bộ khách hàng, sự kiện, vé, đoạn chat trong `demo/` và `tests/` phải là dữ liệu giả lập; **tuyệt đối không** dùng transcript chat thật, dữ liệu cá nhân thật hay commit dump DB lên Git.

### 4.2 Tiêu chí Đạt (Exit Criteria) trước khi merge PR
1. **CI xanh 100%:** `python -m compileall addons` pass, XML hợp lệ, tiêu đề PR / tên nhánh có mã Jira `ODOO-<số>`.
2. **Unit & RBAC Test:** 100% ca kiểm thử trong phạm vi PR đều pass (nếu máy local không có Odoo + PostgreSQL, bắt buộc ghi rõ mục **chưa chạy** trong `docs/testing/test-report.md` và mô tả PR — cấm báo "pass" khi chưa chạy).
3. **Không còn lỗi mức Critical / High** (lộ sự kiện nháp, lộ PII, lọt API key vào log/Git, AI tự gửi email hoặc tự duyệt cổng, lỗi cài đặt/nâng cấp module).
4. **Cập nhật tài liệu:** Mọi lỗi hệ thống gặp phải trong quá trình test phải ghi vào `docs/known-issues/known-issues.md` (hoặc `docs/known-issues/<module>.md`).
