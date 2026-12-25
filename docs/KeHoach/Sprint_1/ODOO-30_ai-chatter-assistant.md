# ODOO-30: [FR-03] Trợ lý AI nội bộ trong Chatter & Dashboard BTC

- **Thẻ Jira:** [ODOO-30](https://chuyende-python-odoo.atlassian.net/browse/ODOO-30)
- **Sprint:** `Sprint_1`
- **Nhánh chính:** `feature/event-workflow`
- **Nhánh con:** `event-workflow-ODOO-30-ai-chatter-assistant`
- **Người thực hiện:** Nguyễn Văn Hiếu

---

## 1. Mục tiêu
Xây dựng tính năng **Trợ lý AI nội bộ trong Chatter & Dashboard BTC (`FR-03`, `UC-02`)** trong module `addons/cdpy_event_workflow/`:
- Cho phép nhân viên BTC (`event.group_event_user`) tra cứu số liệu thật thời gian thực của sự kiện (tồn vé `seats_available`, số đăng ký, số check-in `done`, trạng thái cổng `G1–G5` và sự cố mở nếu `ODOO-29` đã cài) bằng **batch ORM / `_read_group`** (tránh N+1 query — `BR-01`) kèm mốc thời gian đối chiếu.
- Gọi tập trung qua `env["cdpy.ai.client"].generate_structured(...)` (`task_type="organizer_chatter_qa"`) theo contract `ODOO-14_architecture.md`; có cơ chế **Fallback an toàn** sang bản tóm tắt ORM chuẩn khi `ODOO-28` (`cdpy.ai.client`) chưa merge hoặc khi Gemini API lỗi/timeout (`BR-05`).
- Ghi kết quả tóm tắt vào Chatter nội bộ (`mail.mt_note`) và trường `cdpy_ai_brief_summary` (readonly); **tuân thủ `BR-04` (Human-in-the-loop)**: chỉ gợi ý, tuyệt đối không tự duyệt cổng `G1–G5`, không tự bật `website_published` hay đổi trạng thái vé/check-in.
- Bổ sung **Dashboard BTC đa sự kiện** (dùng thẻ `<list>` chuẩn Odoo 19) giúp BTC theo dõi nhanh tiến độ vé & check-in trên nhiều sự kiện song song.

> **Tách phạm vi tránh xung đột với `ODOO-29` (Trần Nhật Tân):** `ODOO-29` phụ trách `cdpy.event.gate`, `cdpy_current_gate`, `cdpy_cancel_reason`, Wizard hủy và `cdpy.event.incident`. `ODOO-30` đặt model/view ở file riêng (`event_event_ai.py`, `event_btc_assistant_views.xml`), chỉ đọc động `cdpy.event.gate` và `cdpy.event.incident` khi chúng tồn tại trong `self.env` để chạy độc lập ngay từ bây giờ và tự động tích hợp khi `ODOO-29` merge.

---

## 2. Phạm vi & File dự kiến thay đổi
- **Module Odoo:** `addons/cdpy_event_workflow/`
- **Files chỉnh sửa:**
  - `addons/cdpy_event_workflow/__init__.py` (import `models`, `wizard`)
  - `addons/cdpy_event_workflow/__manifest__.py` (thêm `author`, khai báo file view mới trong `data`)
  - `addons/cdpy_event_workflow/security/ir.model.access.csv` (cấp quyền `cdpy.btc.assistant.wizard` cho `event.group_event_user`)
- **Files tạo mới:**
  - `addons/cdpy_event_workflow/models/__init__.py`
  - `addons/cdpy_event_workflow/models/event_event_ai.py` (`_inherit = "event.event"`, thêm `cdpy_ai_brief_summary`, `build_btc_event_context()`, `action_ask_btc_assistant()`, `action_open_btc_assistant_wizard()`)
  - `addons/cdpy_event_workflow/wizard/__init__.py`
  - `addons/cdpy_event_workflow/wizard/btc_assistant_wizard.py` (`TransientModel`: `cdpy.btc.assistant.wizard` cho phép BTC nhập câu hỏi và bấm gửi)
  - `addons/cdpy_event_workflow/views/event_btc_assistant_views.xml` (kế thừa `event.view_event_form` thêm nút `<header>` + tab `Trợ lý AI (BTC)` trong `//notebook`, form wizard và `<list>` Dashboard BTC)
  - `addons/cdpy_event_workflow/tests/__init__.py`
  - `addons/cdpy_event_workflow/tests/test_btc_assistant.py` (unit test `TC-EW-07`, `AC-03.1`, `AC-03.2`, phân quyền `event.group_event_user` vs `public_user`, mock `cdpy.ai.client` & fallback)

---

## 3. Các bước thực hiện
1. Mở rộng `event.event` trong `models/event_event_ai.py`:
   - Thêm trường `cdpy_ai_brief_summary = fields.Text(string="Tóm tắt AI cho BTC", readonly=True)`.
   - Viết `build_btc_event_context()` dùng `_read_group` trên `event.registration` (nhóm theo `event_id, state`) và đọc batch `event_ticket_ids`; nếu `cdpy.event.gate` và `cdpy.event.incident` có trong `self.env`, đọc batch thêm trạng thái cổng `G1–G5` và số sự cố đang mở.
   - Viết `action_ask_btc_assistant(question=None)` kiểm tra quyền `event.group_event_user` (không dùng `sudo()`), gọi `cdpy.ai.client.generate_structured(...)` với `task_type="organizer_chatter_qa"` nếu có, ngược lại dùng fallback tóm tắt từ ORM thật kèm mốc thời gian, đăng vào Chatter (`mail.mt_note`) và cập nhật `cdpy_ai_brief_summary`.
2. Tạo Wizard `cdpy.btc.assistant.wizard` trong `wizard/btc_assistant_wizard.py` và cấp quyền trong `security/ir.model.access.csv`.
3. Tạo giao diện `views/event_btc_assistant_views.xml` (chuẩn Odoo 19: `<list>`, không dùng `<tree>`):
   - Kế thừa `event.view_event_form`: nút **"Hỏi Trợ lý AI"** trong `//header/field[@name='stage_id']` (`before`), tab `cdpy_btc_ai` trong `//notebook` (`inside`).
   - Action & Menu **Dashboard BTC (AI)** dạng `<list>` dưới menu gốc `event.event_main_menu`.
4. Viết unit test `tests/test_btc_assistant.py` phủ `TC-EW-07`, `AC-03.1`, `AC-03.2` (mock Gemini/AI client, kiểm tra số liệu khớp 100% DB, không N+1, không tự sửa dữ liệu nhạy cảm, chặn user không đủ quyền).
5. Chạy kiểm tra cú pháp Python/XML và test thực tế trên Docker Odoo 19 (`odoo19`).

---

## 4. Lưu ý kỹ thuật ("Vùng đỏ" Odoo, Security & Fallback)
- **Vùng đỏ đụng tới:** `models/` (thêm trường `cdpy_ai_brief_summary` trên `event.event`), `security/ir.model.access.csv` (thêm quyền wizard), `views/` dùng `xpath` trên `event.view_event_form`.
- **Phân quyền & Chống `sudo()` (`rbac-security.md` §6.1):** `action_ask_btc_assistant()` và `build_btc_event_context()` chạy bằng đúng `self.env.user`, **tuyệt đối không gọi `sudo()`**; kiểm tra `self.env.user.has_group('event.group_event_user')`, ném `AccessError` nếu khách public/portal hoặc user không có quyền gọi.
- **Tương thích song song với `ODOO-28` & `ODOO-29`:** Không hard-dependency vào các model chưa merge (`cdpy.ai.client`, `cdpy.event.gate`, `cdpy.event.incident`); kiểm tra `if 'cdpy.ai.client' in self.env:` trước khi gọi và có fallback ORM rõ ràng (`BR-05`).
- **Biến môi trường:** Không thêm biến mới vào `.env.example`.

---

## 5. Cách kiểm tra (Verification) & Test hồi quy (Regression)
- [ ] `python -m compileall -q addons` (0 lỗi) và validate toàn bộ `*.xml` trong `addons/cdpy_event_workflow/`.
- [ ] Nâng cấp sạch trên Docker Odoo 19:
  `docker compose run --rm odoo odoo -d odoo19 -u cdpy_event_workflow --stop-after-init` (`0 ERROR/CRITICAL`).
- [ ] Chạy unit test tự động (`TC-EW-07`):
  `docker compose run --rm odoo odoo -d odoo19 -u cdpy_event_workflow --test-tags /cdpy_event_workflow --stop-after-init` (`0 ERROR`, 100% pass).
- [ ] **Test hồi quy (Regression — do đụng Vùng đỏ `event.view_event_form` & `security/`):**
  - Form `event.event` vẫn mở bình thường, không xung đột XPath với `event.view_event_form` hay `event_ai_assistant`.
  - Tạo/sửa sự kiện, tạo vé `event.event.ticket`, đăng ký `event.registration` hoạt động bình thường.
  - Không làm ảnh hưởng cài đặt/nâng cấp 3 module `cdpy_core_ai`, `cdpy_ai_livechat`, `cdpy_crm_automation`.
- [ ] Kiểm tra thủ công & chụp ảnh minh chứng trên `http://localhost:8069` (DB `odoo19`): nút **Hỏi Trợ lý AI**, tab **Trợ lý AI (BTC)**, ghi chú Chatter và menu **Dashboard BTC (AI)**.

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- `2026-12-18 (ODOO-30)`: Khởi tạo Plan Sprint 1 cho `FR-03` (`cdpy_event_workflow`), chờ duyệt trước khi viết code.
- `2026-12-18 (ODOO-30 — Fix review PR #19)`: Bỏ `"event_sale"` khỏi `depends` trong `__manifest__.py`, chuẩn hóa thành `["cdpy_core_ai", "event", "website_event", "mail"]` theo `ODOO-14_architecture.md`; đã chạy lại `compileall` và XML check (0 lỗi), chưa chạy lại Docker `--test-tags` do Docker Desktop đang tắt.
- `2026-12-18 (ODOO-30 — Fix review PR #19 lần 2)`: Sửa điều kiện kiểm tra `ai_client` trong `models/event_event_ai.py` từ `if ai_client and ...` sang `if ai_client is not None and hasattr(ai_client, "generate_structured"):` (do `self.env["cdpy.ai.client"]` là `AbstractModel` empty recordset nên `bool(ai_client)` luôn bằng `False`). Bổ sung kiểm tra `bool(...) == False` và `test_05_empty_recordset_ai_client_truthiness` (dùng `patch.object(type(self.env["cdpy.ai.client"]), "generate_structured", ...)` khi tích hợp cùng `cdpy_core_ai`) trong `tests/test_btc_assistant.py`.
- `2026-12-22 (ODOO-30 — Hotfix UX/UI & Lưu lịch sử chat theo góp ý khẩn Leader)`:
  - Bỏ nút popup `Hỏi Trợ lý AI (BTC)` thừa trên `<header>`; giữ lại wizard view chỉ để tương thích ngược.
  - Sửa Tab `Trợ lý AI (BTC)` sang layout full-width (bỏ `<group>` 2 cột gây ép dọc nút và chữ), gọn còn 1 nút `Làm mới tóm tắt`, card tóm tắt mới nhất và bảng `<list>` **Lịch sử hỏi–đáp AI** (`cdpy_ai_history_ids` computed từ `mail.message` — không tạo bảng mới, đồng bộ 1 nguồn dữ liệu với Chatter).
  - Thêm hook `message_post` trên `event.event`: gõ `/ai <câu hỏi>` trong **Log note** (`mail.mt_note`) ở Chatter bên phải sẽ trả lời ngay dưới tên `OdooBot` (chống đệ quy bằng `cdpy_skip_ai_hook`, chặn `Send message` ra ngoài và user không đủ quyền).
  - Ẩn mã kỹ thuật `ai_client_unavailable` khỏi nội dung hiển thị cho người dùng cuối.
  - Bổ sung `test_06_chatter_ai_command_and_history`.

