# ODOO-36: [QA] Kiểm thử tích hợp 3 luồng & bẫy nghiệp vụ (`BR-01..05`, `TC-CORE/EW/LC/CRM`)

- **Thẻ Jira:** [ODOO-36](https://chuyende-python-odoo.atlassian.net/browse/ODOO-36)
- **Sprint:** `Sprint_2`
- **Nhánh chính:** `develop`
- **Nhánh con:** `qa-ODOO-36-integration-br-tests`
- **Người thực hiện:** Trần Nhật Tân

---

## 1. Mục tiêu

Xây dựng và thực thi bộ kiểm thử tích hợp liên phân hệ (`cdpy_core_ai` + `cdpy_event_workflow` + `cdpy_ai_livechat` + `cdpy_crm_automation`) và các kịch bản bẫy nghiệp vụ `BR-01..05` trên nền tảng **Odoo 19.0 Community + PostgreSQL 16**, đồng thời cập nhật báo cáo kiểm thử (`docs/testing/test-report.md`) và sổ tay lỗi đã biết (`docs/known-issues/known-issues.md`):

- Xác minh xuyên suốt **cả 3 luồng cốt lõi (`UC-01`, `UC-02`, `UC-03`)** và **5 quy tắc nghiệp vụ bất biến (`BR-01` ORM Grounding, `BR-02` chống Lead rác, `BR-03` cách ly sự kiện nháp & PII, `BR-04` Human-in-the-loop, `BR-05` Fallback & Handover an toàn)** trên nền `origin/develop` (`1d0597b`) đã hợp nhất đủ 4 module (`FR-01`..`FR-08`).
- Kiểm chứng cài đặt sạch cả 4 module `cdpy_*` trên DB kiểm thử cô lập ở cả 2 chế độ: bật demo (`--with-demo`, `CDPY_EXPECT_DEMO=1`) và không demo (`--without-demo=all`, `CDPY_EXPECT_DEMO=0`) với **`0 ERROR` và `0 CRITICAL`**.
- Báo cáo trung thực theo `AGENTS.md` §4: ghi nhận rõ toàn bộ kết quả `PASS` và các lỗi hồi quy test chéo phát hiện được trên `develop` (`KI-13`).

---

## 2. Phạm vi & File dự kiến thay đổi

> **Vùng đỏ (`AGENTS.md` §4):** Không sửa `models/`, `security/`, `views/` (XPath) hay code production của bất kỳ module nào. Chỉ bổ sung/cập nhật test trong `addons/cdpy_crm_automation/tests/` và cập nhật tài liệu QA (`docs/KeHoach/`, `docs/testing/`, `docs/known-issues/`).

- **Files tạo mới:**
  - `docs/KeHoach/Sprint_2/ODOO-36_integration-br-tests.md` — Plan kiểm thử tích hợp Sprint 2.
  - `addons/cdpy_crm_automation/tests/test_integration_br_traps.py` — Bộ 8 kịch bản kiểm thử tích hợp liên phân hệ & bẫy nghiệp vụ (`BR-01..05`, `UC-01..03`, `FR-01..08`), gắn `@tagged("post_install", "-at_install", "cdpy_crm_automation", "cdpy_qa_integration")`.
- **Files chỉnh sửa:**
  - `addons/cdpy_crm_automation/tests/__init__.py` — import `test_integration_br_traps` cùng 5 bộ test sẵn có.
  - `addons/cdpy_crm_automation/tests/test_otp_and_lead.py` — bổ sung bước chuyển stage `Booked` trước khi duyệt `G2` trong `test_tc_otp_04_and_08_rate_limit_and_no_spoofing` để tương thích với ràng buộc cổng `G2` sau PR `#53` (`KI-13`).
  - `docs/testing/test-report.md` — cập nhật bảng tổng hợp `26 TC` chuẩn (`test-plan.md`) + nhật ký chạy thực tế Đợt 1 (`0e74add`) và Đợt 2 (`1d0597b`) ở cả 2 chế độ demo và no-demo.
  - `docs/known-issues/known-issues.md` — đồng bộ tổng hợp các lỗi Sprint 1–2 (`KI-07..KI-13`).

---

## 3. Các bước thực hiện

1. **Đồng bộ nhánh nền `origin/develop` (`1d0597b`):**
   - Đã có đủ cả 4 module (`FR-01`..`FR-08`): `cdpy_core_ai` (`ODOO-28`, `ODOO-37`), `cdpy_event_workflow` (`ODOO-29` + PR `#53`, `ODOO-30`, `ODOO-43`, `ODOO-44`), `cdpy_ai_livechat` (`ODOO-31`, `ODOO-33`), `cdpy_crm_automation` (`ODOO-34`, `ODOO-35`, `ODOO-42` + RAG/PII hardening), và `ODOO-32` (`demo` + `mock_gemini`).
2. **Xây dựng & mở rộng `addons/cdpy_crm_automation/tests/test_integration_br_traps.py` (8 kịch bản):**
   - `test_01_br01_realtime_orm_consistency_across_livechat_and_btc`: Kiểm chứng `BR-01` khớp 100% tồn vé/giá giữa `/event` Live Chat và BTC Assistant, cập nhật tức thì khi biến động ORM.
   - `test_02_br03_draft_isolation_and_pii_prompt_injection_trap`: Bẫy Prompt Injection + mock AI cố tình rò PII → `0` sự kiện nháp, `0` PII lọt ra, chặn `public_user` đọc `cdpy.ai.log` và gọi AI BTC.
   - `test_03_br04_human_in_the_loop_and_audit_immutability`: Chuỗi chặn `BR-04` trên cổng `G1–G5`, publish, hủy, AI BTC và chặn xóa `cdpy.event.incident` / `cdpy.ai.log`.
   - `test_04_br05_fallback_429_timeout_disabled_keeps_event_alive`: Mock `429`, `Timeout`, JSON hỏng và `AI_CHATBOT_ENABLED=False` → fallback an toàn, log sạch `AI_API_KEY`, `/event` đăng ký vé hoạt động độc lập.
   - `test_05_uc01_uc02_integrated_flow_and_incident_visibility`: Luồng tích hợp `UC-01` + `UC-02` (publish → Q&A → khiếu nại handover → ghi sự cố → Trợ lý BTC đọc số liệu thật).
   - `test_06_crm_odoo19_compatibility_and_readiness`: Xác nhận tương thích Odoo 19 trên `crm.lead` (có `phone`, không có `mobile`).
   - `test_07_br02_fr06_fr07_livechat_to_lead_and_negative_sentiment_sync`: Luồng tích hợp `UC-01` + `BR-02` + `FR-06` + `FR-07` (chặn Lead rác, tạo Lead dùng `phone`, chống trùng, khiếu nại chứa Email/SĐT/CCCD → gắn `☹️ negative` và đồng bộ `cdpy_ai_chat_summary` sang `crm.lead` với `0` rò PII).
   - `test_08_uc03_br04_promo_draft_human_approval_and_dedupe_e2e`: Luồng tích hợp `UC-03` + `BR-04` + `FR-08` (sinh nháp `cdpy.crm.promo.draft` không tự gửi & không gửi email khách sang AI, chặn `event_user`/`public_user`, Sales duyệt + gửi qua mock transport, chặn gửi lại & chặn xóa).
3. **Chạy kiểm thử tự động trên Docker `odoo:19.0` + `postgres:16` (2 DB cô lập):**
   - Kiểm tra tĩnh: `python -m compileall -q addons` và parse toàn bộ `33/33` file XML.
   - DB 1 (`cdpy_odoo36_qa_demo`, `--with-demo`, `CDPY_EXPECT_DEMO=1`): cài sạch 4 module + chạy `/cdpy_core_ai,/cdpy_event_workflow,/cdpy_crm_automation` (và kiểm tra `/cdpy_ai_livechat`).
   - DB 2 (`cdpy_odoo36_qa_nodemo`, `--without-demo=all`, `CDPY_EXPECT_DEMO=0`): cài sạch 4 module + chạy lại toàn bộ để xác nhận không phụ thuộc demo data.
4. **Cập nhật báo cáo kiểm thử & sổ tay lỗi:**
   - Cập nhật `docs/testing/test-report.md` (Đợt 2 — `2026-12-29`) và `docs/known-issues/known-issues.md` (`KI-01..KI-13`).

---

## 4. Lưu ý kỹ thuật (Odoo 19 / Security / Mock / Offline)

- **Mock offline 100%:** Dùng `odoo.addons.cdpy_core_ai.tests.mock_gemini` và mock `mail.mail.send`; không gọi mạng thật, không gửi email thật.
- **Tương thích `at_install` (`KI-07`):** Gắn `@tagged("post_install", "-at_install", ...)`.
- **Cô lập DB kiểm thử:** Chạy trên 2 DB tạm (`cdpy_odoo36_qa_demo`, `cdpy_odoo36_qa_nodemo`) và dọn sạch sau kiểm thử, không ảnh hưởng DB `odoo19`.
- **Phạm vi xử lý `KI-13`:** Đã sửa 1 ca lỗi setup `G2 Booked` trong `addons/cdpy_crm_automation/tests/test_otp_and_lead.py`; 4 ca tương tự ở `addons/cdpy_ai_livechat/tests/test_event_chat.py` không sửa chéo module trong PR này vì đã có nhánh fix riêng `origin/fix/ODOO-33-livechat-g2-booked-test` (`e2333a9`).

---

## 5. Cách kiểm tra (Verification & Regression Checklist)

- [x] `python -m compileall -q addons` (Pass, exit `0`).
- [x] Parse hợp lệ `33/33` file XML trong `addons/`.
- [x] **Đợt 2 (`2026-12-29`, `origin/develop` `1d0597b`) — DB bật demo (`cdpy_odoo36_qa_demo`, `--with-demo`, `CDPY_EXPECT_DEMO=1`):**
  - `/cdpy_core_ai,/cdpy_event_workflow,/cdpy_crm_automation`: **`0 failed, 0 error(s) of 100 tests`** (`38` Core AI + `46` Event Workflow + `56` CRM Automation gồm `8/8` `test_integration_br_traps.py`), `0 ERROR`, `0 CRITICAL`.
- [x] **Đợt 2 (`2026-12-29`, `origin/develop` `1d0597b`) — DB không demo (`cdpy_odoo36_qa_nodemo`, `--without-demo=all`, `CDPY_EXPECT_DEMO=0`):**
  - `/cdpy_core_ai,/cdpy_event_workflow,/cdpy_crm_automation`: **`0 failed, 0 error(s) of 100 tests`** (`38` + `46` + `56`), `0 ERROR`, `0 CRITICAL`.
- [x] Ghi nhận trung thực lỗi hồi quy setup test `KI-13` trên `cdpy_ai_livechat/tests/test_event_chat.py` (4 lỗi `CDPY_GATE_NOT_APPROVED` thiếu bước `Booked` trước `G2` sau PR `#53`, đã có nhánh fix `origin/fix/ODOO-33-livechat-g2-booked-test` `e2333a9`).

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)

- `2026-12-24 (ODOO-36 — Đợt 1)`: Khởi tạo Plan Sprint 2 và 6 kịch bản tích hợp `BR-01..05` trên nền `develop` `0e74add` (`59/59` PASS ở cả 2 chế độ demo & no-demo; `TC-CRM-01..06` khi đó Blocked chờ merge CRM).
- `2026-12-29 (ODOO-36 — Đợt 2 Full 4-Module Integration)`: Đồng bộ lên `origin/develop` (`1d0597b`, đủ `FR-01`..`FR-08`); bổ sung `test_07` (`UC-01`+`BR-02`+`FR-06`+`FR-07`) và `test_08` (`UC-03`+`BR-04`+`FR-08`); phát hiện và ghi nhận `KI-13` (ràng buộc `Booked` trước `G2` từ PR `#53` làm lỗi setup test ở `test_otp_and_lead.py` [đã sửa tại PR này] và `test_event_chat.py` [đang có nhánh fix `e2333a9`]); xác minh **`0 failed, 0 error(s) of 100 tests`** (`140` test/subtest stats, `0 ERROR / 0 CRITICAL`) trên cả 2 DB `--with-demo` và `--without-demo=all`.
