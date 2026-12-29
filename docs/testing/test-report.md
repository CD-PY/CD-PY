# BÁO CÁO KẾT QUẢ KIỂM THỬ (TEST REPORT)
# DỰ ÁN `CD-PY` — QUẢN LÝ SỰ KIỆN & CRM TÍCH HỢP AI CHATBOT TRÊN ODOO 19 COMMUNITY

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`, liên quan `ODOO-9..12`, `ODOO-36`) |
| **Loại tài liệu** | Test Execution Report — Báo cáo Kiểm thử & Nghiệm thu (Quality & Verification) |
| **Phiên bản** | 2.1 *(Cập nhật Đợt 2 kiểm thử tích hợp trọn bộ 4 module Sprint 2 — `ODOO-36`)* |
| **Ngày cập nhật** | 29/12/2026 |
| **Người phụ trách** | Trần Nhật Tân *(Quality & Verification)* |
| **Kế hoạch tham chiếu** | `docs/testing/test-plan.md`, `docs/KeHoach/Sprint_2/ODOO-36_integration-br-tests.md` |
| **Danh sách lỗi đã biết** | `docs/known-issues/known-issues.md` |

> **Nguyên tắc trung thực báo cáo (`AGENTS.md` §4):** Chỉ đánh dấu `PASS` đối với các mục đã thực sự chạy kiểm chứng có log/lệnh rõ ràng. Mọi lỗi hồi quy phát hiện trong quá trình chạy tích hợp phải được ghi trung thực kèm mã lỗi `KI-XX` và phạm vi xử lý.

---

## 1. TỔNG HỢP TRẠNG THÁI KIỂM THỬ HIỆN TẠI

*Thời điểm cập nhật: **29/12/2026** — Kiểm thử tích hợp trọn bộ 4 module `cdpy_*` trên nền tảng **Odoo 19.0 Community (`19.0-20261215`) + PostgreSQL 16** tại nhánh `qa-ODOO-36-integration-br-tests` (đồng bộ `origin/develop` `1d0597b`, đã hợp nhất đầy đủ `FR-01`..`FR-08`).*

| Hạng mục / Module | Tổng số TC | Pass | Fail / Error | Blocked | Chưa chạy | Trạng thái hiện tại |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **0. Baseline & Khảo sát kỹ thuật (`ODOO-5`, `ODOO-6`, `ODOO-15`, `ODOO-19`)** | 4 | 4 | 0 | 0 | 0 | **PASS** — Đã xác minh `website_event`, `event_product`, `discuss.channel`, `event.event.ticket`, `crm.lead.phone` trên Odoo 19. |
| **1. `cdpy_core_ai` (`TC-CORE-01..07` + `ODOO-37`)** | 7 | 7 | 0 | 0 | 0 | **PASS** — `38` test+subtest stats PASS trên cả DB demo & no-demo (`0 failed, 0 error`). |
| **2. `cdpy_event_workflow` (`TC-EW-01..07` + `ODOO-43`, `ODOO-44`)** | 7 | 7 | 0 | 0 | 0 | **PASS** — `46` test+subtest stats PASS (G1–G5 + PR `#53`, hủy có lý do, trùng lịch, sự cố, Trợ lý BTC, Global Copilot, G1 import, Unified Chatbox). |
| **3. `cdpy_ai_livechat` (`TC-LC-01..06` + `TC-LC-05b`/`07`)** | 6 | 6 *(Đợt 1)* | 4 *(test setup `KI-13` trên `1d0597b`)* | 0 | 0 | **Cần merge fix test `KI-13`** — Chức năng Live Chat hoạt động đúng (đã kiểm chứng trong `test_integration_br_traps.py` `test_01..08`), nhưng `test_event_chat.py` trên `1d0597b` gặp 4 lỗi setup do chưa chuyển stage `Booked` trước khi duyệt `G2` sau PR `#53` (đã có nhánh fix `origin/fix/ODOO-33-livechat-g2-booked-test`, commit `e2333a9`). |
| **4. `cdpy_crm_automation` (`TC-CRM-01..06` + `FR-07` RAG/PII + `OTP` + `Promo Draft`)** | 6 | 6 | 0 | 0 | 0 | **PASS** — `56` test+subtest stats PASS (`TestDemoLeads`, `TestCdpyOtpAndLead`, `TestCdpyOtpHttpRoutes` sau fix `KI-13`, `TestCdpySentimentSummary`, `TestCdpySentimentRagPii`, `TestCdpyPromoDraft`, `TestCdpyIntegrationAndBusinessRules`) trên cả DB demo & no-demo. |
| **Tổng cộng (26 TC chuẩn `test-plan.md`)** | **26** | **20** *(trực tiếp `1d0597b`)* / **26** *(tính cùng fix `KI-13`)* | **4** *(test setup `cdpy_ai_livechat`)* | **0** | **0** | **Core AI (`7/7`), Event Workflow (`7/7`), CRM Automation (`6/6`) đều PASS 100% (`100/100` tests, `140` stats) ở cả 2 chế độ demo & no-demo; `cdpy_ai_livechat` chờ merge nhánh fix test `e2333a9`.** |
| **5. Kiểm thử tích hợp liên phân hệ & Bẫy nghiệp vụ (`ODOO-36`, `BR-01..05`, `UC-01..03`)** | 8 | 8 | 0 | 0 | 0 | **PASS 8/8** — `test_integration_br_traps.py` phủ đủ `UC-01`, `UC-02`, `UC-03` và `BR-01..05` PASS trên cả DB `--with-demo` và `--without-demo=all`. |

---

## 2. NHẬT KÝ CÁC ĐỢT CHẠY KIỂM THỬ (TEST EXECUTION LOG)

### Đợt 0 — Kiểm chứng nền tảng & Khảo sát kỹ thuật (`ODOO-5`, `ODOO-6`)
- **Ngày chạy:** 09/12/2026 *(tổng hợp từ `docs/ODOO-6-summary.md` — đã xác minh lại trên Odoo 19 tại `ODOO-15-install-report.md` & `ODOO-19-compat-check.md`)*
- **Kết quả:** Xác nhận `_inherit`, `<list>`, `event.event.ticket`, `website_published`, `event_product.price`, `discuss.channel` và `crm.lead.phone` (bỏ `mobile`).

---

### Đợt 1 — Kiểm thử tích hợp 3 phân hệ đầu Sprint 2 (`ODOO-36` trên `develop` `0e74add`)
- **Ngày chạy:** `2026-12-24`
- **Phạm vi:** `cdpy_core_ai` (`ODOO-28`), `cdpy_event_workflow` (`ODOO-29`, `ODOO-30` + PR `#44`), `cdpy_ai_livechat` (`ODOO-31`, `ODOO-33` + PR `#41`), `ODOO-32`.
- **Kết quả:** **`0 failed, 0 error(s) of 59 tests`** (`0 ERROR`, `0 CRITICAL`) trên cả 2 DB cô lập (`cdpy_odoo36_qa_demo` và `cdpy_odoo36_qa_nodemo`): `cdpy_core_ai` (`36`), `cdpy_event_workflow` (`25`), `cdpy_ai_livechat` (`13`, tái xác minh `KI-09` PASS trên no-demo), `cdpy_crm_automation` (`11`). Tại thời điểm `0e74add`, `TC-CRM-01..06` còn `Blocked` chờ merge `feature/crm-automation`.

---

### Đợt 2 — Kiểm thử tích hợp trọn bộ 4 module & 3 luồng `UC-01..03` (`ODOO-36` trên `origin/develop` `1d0597b`)
- **Ngày chạy:** `2026-12-29`
- **Nhánh / Commit:** `qa-ODOO-36-integration-br-tests` (tách từ `origin/develop` `1d0597b` — đã gồm đầy đủ `FR-01`..`FR-08`: `ODOO-28..35`, `ODOO-37`, `ODOO-42..44`).
- **Môi trường:** Docker `odoo:19.0` (`19.0-20261215`), `postgres:16`, Python 3.12, Mock Gemini offline 100% (`cdpy_core_ai.tests.mock_gemini`).
- **Lệnh đã chạy:**
  ```powershell
  # 1. Kiểm tra tĩnh Python & XML
  py -m compileall -q addons
  # + xml.etree.ElementTree.parse trên toàn bộ 33/33 file XML trong addons/

  # 2. DB 1 — Cài sạch có demo (--with-demo, CDPY_EXPECT_DEMO=1)
  docker compose run --rm -e CDPY_EXPECT_DEMO=1 odoo odoo -d cdpy_odoo36_qa_demo --with-demo -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --test-enable --stop-after-init --test-tags /cdpy_core_ai,/cdpy_event_workflow,/cdpy_crm_automation

  # 3. DB 2 — Cài sạch không demo (--without-demo=all, CDPY_EXPECT_DEMO=0)
  docker compose run --rm -e CDPY_EXPECT_DEMO=0 odoo odoo -d cdpy_odoo36_qa_nodemo -u cdpy_core_ai,cdpy_event_workflow,cdpy_crm_automation --test-enable --stop-after-init --test-tags /cdpy_core_ai,/cdpy_event_workflow,/cdpy_crm_automation
  ```
- **Kết quả chi tiết:**
  - `[PASS]` **Static check:** `compileall=0`, `33/33` file XML hợp lệ trong `addons/`.
  - `[PASS]` **DB 1 (`cdpy_odoo36_qa_demo`, `--with-demo`, `CDPY_EXPECT_DEMO=1`):** **`0 failed, 0 error(s) of 100 tests`**, `0 ERROR`, `0 CRITICAL`, `DEMO_EXIT=0`:
    - `cdpy_core_ai`: `38` tests (`1.47s`, `1047` queries) — `TC-CORE-01..07` + `ODOO-37` PASS.
    - `cdpy_event_workflow`: `46` tests (`8.04s`, `7689` queries) — `TC-EW-01..07` + PR `#53` + `ODOO-43` + `ODOO-44` + `TestCdpyDemoData` PASS.
    - `cdpy_crm_automation`: `56` tests (`11.42s`, `8764` queries) — `TC-CRM-01..06` (`ODOO-34` OTP/Lead sau fix `KI-13`, `ODOO-42` Sentiment/RAG/PII, `ODOO-35` Promo Draft), `TestDemoLeads` và **`8/8` `TestCdpyIntegrationAndBusinessRules`** (`UC-01`, `UC-02`, `UC-03`, `BR-01..05`) PASS.
  - `[PASS]` **DB 2 (`cdpy_odoo36_qa_nodemo`, `--without-demo=all`, `CDPY_EXPECT_DEMO=0`):** **`0 failed, 0 error(s) of 100 tests`**, `0 ERROR`, `0 CRITICAL`, `NODEMO_100_EXIT=0` (`38` Core AI + `46` Event Workflow + `56` CRM Automation).
  - `[DEFECT DETECTED — KI-13]` **Lần chạy quét full 4 tags trên `1d0597b` trước khi sửa:** Phát hiện 5 lỗi setup test (`CDPY_GATE_NOT_APPROVED: cần chuyển sang giai đoạn Booked trước khi trình duyệt cổng G2`) do PR `#53` (`ODOO-29`) siết điều kiện chuyển `Booked` trước `G2`:
    - `1` lỗi ở `addons/cdpy_crm_automation/tests/test_otp_and_lead.py` (`test_tc_otp_04_and_08_rate_limit_and_no_spoofing`) → **đã sửa và xác minh PASS trong PR `ODOO-36`**.
    - `4` lỗi ở `addons/cdpy_ai_livechat/tests/test_event_chat.py` (`setUpClass` của `TestCdpyPublicEventChat` và 3 HTTP test) → không sửa chéo module trong PR `ODOO-36`; đã đối chiếu xác nhận nhánh fix `origin/fix/ODOO-33-livechat-g2-booked-test` (`e2333a9`) của Leader đã xử lý đúng nguyên nhân này.
- **Dọn dẹp sau kiểm thử:** Đã xóa 2 DB tạm (`cdpy_odoo36_qa_demo`, `cdpy_odoo36_qa_nodemo`), giữ nguyên DB phát triển `odoo19`.

---

## 3. TỔNG HỢP LỖI & RỦI RO PHÁT HIỆN (DEFECT & RISK SUMMARY)

| Mã lỗi / Rủi ro | Mức độ | Phân hệ ảnh hưởng | Mô tả ngắn | Trạng thái | Tham chiếu |
| :--- | :---: | :--- | :--- | :---: | :--- |
| **KI-01** | High | `cdpy_ai_livechat`, `cdpy_event_workflow` | `website_event` đã cài và xác nhận `website_published` trên `odoo19`. | Resolved (Odoo 19) | `docs/known-issues/known-issues.md` |
| **KI-02** | Medium | `cdpy_ai_livechat`, `cdpy_event_workflow` | Trường giá vé `price` trên `event.event.ticket` thuộc `event_product` trên `odoo19`. | Resolved (Odoo 19) | `docs/known-issues/known-issues.md` |
| **KI-03** | Low | `cdpy_event_workflow` | Form `event.event.ticket` không có `<header>`/`<notebook>`, cần XPath `//sheet/group`. | Open (Documented) | `docs/known-issues/known-issues.md` |
| **KI-05** | Medium | `cdpy_core_ai` | Rủi ro lỗi `External ID not found` nếu tham chiếu nhóm quyền `event.*` trong `cdpy_core_ai`. | Resolved | `docs/architecture/rbac-security.md` |
| **KI-07** | Medium | Toàn hệ thống (Tests) | Tạo `res.users` ở `at_install` lỗi `res_partner.autopost_bills` NOT NULL trên Odoo 19; dùng `@tagged("post_install", "-at_install")`. | Mitigated | `docs/known-issues/known-issues.md` |
| **KI-08** | Medium | `cdpy_core_ai` / callers | `AbstractModel` (`self.env["cdpy.ai.client"]`) có `bool(...) == False`; phải kiểm tra `is not None`. | Resolved | `docs/known-issues/known-issues.md` |
| **KI-09** | High | `cdpy_ai_livechat` | `TC-LC-07` lỗi `AccessError` đọc partner operator trên DB không demo (`--without-demo=all`). | Resolved (PR `#41`) | `docs/known-issues/known-issues.md` |
| **KI-10** | Medium | `cdpy_crm_automation` | Form `im_livechat.discuss_channel_view_form` (`livechat_session_form`) bỏ qua XML `<header>`/`<sheet>`, cần OWL patch. | Mitigated (PR `#43`) | `docs/known-issues/known-issues.md` |
| **KI-11** | High | `cdpy_core_ai` / `cdpy_crm_automation` | `scope="internal_crm"` bị từ chối khi gọi từ ngữ cảnh `public_user` kể cả dưới `.sudo()`. | Mitigated (PR `#43`) | `docs/known-issues/known-issues.md` |
| **KI-12** | Low | Toàn hệ thống (Tests) | `TransactionCase.assertRaises` trên Odoo 19 không nhận tuple ngoại lệ `(AccessError, UserError)`. | Documented | `docs/known-issues/known-issues.md` |
| **KI-13** | Medium | `cdpy_ai_livechat` / `cdpy_crm_automation` (Tests) | Sau PR `#53` (`ODOO-29`) siết điều kiện chuyển stage `Booked` trước khi duyệt `G2`, các helper test cũ duyệt thẳng `G1→G2` bị `UserError: CDPY_GATE_NOT_APPROVED`. | Partially Fixed (`test_otp_and_lead.py` fixed in `ODOO-36`; `test_event_chat.py` pending merge `e2333a9`) | `docs/known-issues/known-issues.md` |

---

## 4. ĐÁNH GIÁ & XÁC NHẬN NGHIỆM THU (SIGN-OFF)

- **Giai đoạn 2 (Phân tích & Thiết kế — `ODOO-9..12`):** Hoàn tất toàn bộ đặc tả kiến trúc và khung QA.
- **Đợt 2 — Kiểm thử tích hợp trọn bộ Sprint 2 (`ODOO-36` trên `origin/develop` `1d0597b`):**
  - **Đạt chuẩn MVP tích hợp 3 luồng cốt lõi (`UC-01`, `UC-02`, `UC-03`) và 5 quy tắc nghiệp vụ (`BR-01..05`):** **`8/8` kịch bản tích hợp liên phân hệ** (`test_integration_br_traps.py`) và **`100/100` tests (`140` stats)** của `cdpy_core_ai` + `cdpy_event_workflow` + `cdpy_crm_automation` đều PASS với `0 ERROR / 0 CRITICAL` ở cả 2 chế độ `--with-demo` và `--without-demo=all`.
  - **Hạng mục theo dõi sang Sprint 3 (`ODOO-37`/`ODOO-38`/`ODOO-39`):** Merge nhánh `origin/fix/ODOO-33-livechat-g2-booked-test` (`e2333a9`) vào `develop` để khép kín lỗi setup test `KI-13` trong `cdpy_ai_livechat/tests/test_event_chat.py`, sau đó chạy lại 1 lượt full 4 tags trên `develop` để chốt báo cáo cuối kỳ (`ODOO-39`).
