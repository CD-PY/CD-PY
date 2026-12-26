# ODOO-29: [FR-02] Vòng đời sự kiện 6 giai đoạn, Cổng G1–G5, Nhánh Hủy & Nhật ký sự cố

- **Thẻ Jira:** [ODOO-29](https://chuyende-python-odoo.atlassian.net/browse/ODOO-29)
- **Sprint:** `Sprint_1`
- **Nhánh chính:** `feature/event-workflow` / `develop`
- **Nhánh con:** `event-workflow-ODOO-29-gates-cancel-incident` & `event-workflow-ODOO-29-fix-stage-gate-locks` *(đợt sửa 4 lỗi vòng đời cổng `G1–G5`, khóa `Ended`/`Đã hủy`, khóa cổng bị từ chối và chặn sự cố chưa xử lý)*
- **Người thực hiện:** Trần Nhật Tân

---

## 1. Mục tiêu

Triển khai chức năng **Vòng đời sự kiện 6 giai đoạn, 5 cổng kiểm soát `G1–G5`, Nhánh Hủy bắt buộc lý do & Nhật ký sự cố (`FR-02`, `BR-04`)** trong module `addons/cdpy_event_workflow/`, đồng bộ với `SRS.md` (`v2.2`), `database-schema.md`, `rbac-security.md` và `test-plan.md`:

- Mở rộng `event.event` theo dõi trạng thái cổng cao nhất (`cdpy_current_gate`), lý do hủy (`cdpy_cancel_reason`), cảnh báo trùng lịch (`cdpy_schedule_conflict_note`), danh sách cổng `G1–G5` (`cdpy_gate_ids`) và nhật ký sự cố (`cdpy_incident_ids`).
- Xây dựng model `cdpy.event.gate` quản lý 5 cổng kiểm soát `G1–G5` (tự khởi tạo khi tạo sự kiện mới, ràng buộc `UNIQUE(event_id, gate_code)`), tách quyền trình duyệt (`event.group_event_user`) và phê duyệt/từ chối (`cdpy_event_workflow.group_cdpy_gate_approver`, chặn tự duyệt theo `BR-04` / `RBAC-04`).
- Chặn bật `website_published=True` (và chặn chuyển giai đoạn công bố/mở bán khi áp dụng) nếu cổng `G3` chưa `approved` bằng `UserError` chứa mã `CDPY_GATE_NOT_APPROVED` (`RBAC-05`).
- Xây dựng nhánh Hủy qua Wizard `cdpy.event.cancel.wizard` bắt buộc nhập `cdpy_cancel_reason` (đồng thời chặn chuyển stage hủy trực tiếp nếu để trống lý do), lưu vết vào Chatter sự kiện.
- Xây dựng `action_check_schedule_conflict()` kiểm tra trùng khoảng thời gian và địa điểm (`address_id`) với các sự kiện hoạt động khác, ghi cảnh báo vào `cdpy_schedule_conflict_note`.
- Xây dựng model `cdpy.event.incident` ghi nhận nhật ký sự cố theo mức độ (`low`/`medium`/`critical`), đồng bộ Chatter và **chặn xóa (`unlink()`)** để bảo toàn dữ liệu kiểm toán (`TC-EW-06` / `RBAC-06`).
- Viết bộ Unit & RBAC Test phủ đầy đủ `TC-EW-01..06` (`RBAC-04..06`).

> **Phân tách phạm vi tránh xung đột với `ODOO-30` (Nguyễn Văn Hiếu — đang Review):**
> `ODOO-30` sử dụng các file riêng (`models/event_event_ai.py`, `wizard/btc_assistant_wizard.py`, `views/event_btc_assistant_views.xml`, `tests/test_btc_assistant.py`) và đọc động `cdpy.event.gate` (`event_id`, `gate_code`, `state`, `checklist_note`) cùng `cdpy.event.incident` (`event_id`, `state`, `severity`). `ODOO-29` đặt toàn bộ model, wizard, view và test ở các file tách biệt và bám sát đúng tên trường trong `database-schema.md` để tích hợp liền mạch khi cả 2 PR merge vào `feature/event-workflow`.

---

## 2. Phạm vi & File dự kiến thay đổi (Cảnh báo "Vùng đỏ")

> **Lưu ý "Vùng đỏ" theo `AGENTS.md` §4:** Task này có chỉnh sửa `models/`, `security/` (`res.groups`, `ir.model.access.csv`) và `views/` dùng `xpath` trên `event.view_event_form`. Checklist kiểm thử hồi quy bắt buộc được khai báo tại Mục 5.

- **Module Odoo:** `addons/cdpy_event_workflow/`
- **Files chỉnh sửa:**
  - `addons/cdpy_event_workflow/__init__.py` — import `models`, `wizard`.
  - `addons/cdpy_event_workflow/__manifest__.py` — bổ sung `"author": "CD-PY Group HOW"` (khử cảnh báo Odoo 19 theo `ODOO-19-compat-check.md`), khai báo file security và views theo đúng thứ tự (`security/cdpy_event_workflow_security.xml` trước `security/ir.model.access.csv`).
  - `addons/cdpy_event_workflow/security/ir.model.access.csv` *(Vùng đỏ)* — khai báo ACL cho `cdpy.event.gate`, `cdpy.event.incident` (`perm_unlink=0`) và `cdpy.event.cancel.wizard`.
- **Files tạo mới:**
  - `addons/cdpy_event_workflow/security/cdpy_event_workflow_security.xml` *(Vùng đỏ)* — định nghĩa nhóm `group_cdpy_gate_approver` (kế thừa `event.group_event_user`, gắn quyền cho `event.group_event_manager` / `base.group_system` theo `rbac-security.md` §2).
  - `addons/cdpy_event_workflow/models/__init__.py`
  - `addons/cdpy_event_workflow/models/event_gate.py` *(Vùng đỏ)* — model `cdpy.event.gate` (5 cổng `G1–G5`, `UNIQUE(event_id, gate_code)`, state machine `pending` → `submitted` → `approved`/`rejected`, kiểm tra quyền `group_cdpy_gate_approver`, không dùng `sudo()`).
  - `addons/cdpy_event_workflow/models/event_incident.py` *(Vùng đỏ)* — model `cdpy.event.incident` (`low`/`medium`/`critical`, `open`/`investigating`/`resolved`/`closed`, chặn `unlink()`, ghi log vào Chatter sự kiện).
  - `addons/cdpy_event_workflow/models/event_event.py` *(Vùng đỏ)* — `_inherit = "event.event"`, tự tạo 5 cổng `G1–G5` khi `create()`, chặn `website_published=True` khi `G3` chưa `approved` (`UserError: CDPY_GATE_NOT_APPROVED`), chặn chuyển stage hủy khi trống `cdpy_cancel_reason`, kiểm tra trùng lịch `action_check_schedule_conflict()`, mở Wizard hủy `action_open_cancel_wizard()`.
  - `addons/cdpy_event_workflow/wizard/__init__.py`
  - `addons/cdpy_event_workflow/wizard/event_cancel_wizard.py` — `TransientModel` `cdpy.event.cancel.wizard` nhập lý do hủy bắt buộc, kiểm tra quyền `group_cdpy_gate_approver`, cập nhật `cdpy_cancel_reason`, chuyển stage hủy và ghi vết Chatter.
  - `addons/cdpy_event_workflow/views/event_gate_views.xml` *(Vùng đỏ — XPath)* — kế thừa `event.view_event_form` (thêm nút kiểm tra trùng lịch & hủy sự kiện vào `//header/field[@name='stage_id']`, hiển thị `cdpy_current_gate`, `cdpy_schedule_conflict_note`, `cdpy_cancel_reason`, thêm 2 tab `Cổng kiểm soát (G1–G5)` và `Nhật ký sự cố` vào `//notebook`), đồng thời khai báo `<list>`, `<form>`, `<search>` chuẩn Odoo 19 cho `cdpy.event.gate`, `cdpy.event.incident`, Wizard hủy và menu quản lý.
  - `addons/cdpy_event_workflow/tests/__init__.py`
  - `addons/cdpy_event_workflow/tests/test_event_workflow.py` — Unit Test & RBAC Test cho `TC-EW-01`, `TC-EW-02` (`RBAC-04`), `TC-EW-03` (`RBAC-05`), `TC-EW-04`, `TC-EW-05`, `TC-EW-06` (`RBAC-06`), `TC-EW-07` (`action_reopen`), và `TC-EW-08..11` (khóa cổng `G5` khi sang `Ended`, khóa giai đoạn cuối `Ended`/`Đã hủy`, khóa cổng `rejected` với nhân viên, chặn duyệt `G5`/sang `Ended` khi còn sự cố mở).
- **Files đồng bộ thêm ở đợt sửa lỗi `event-workflow-ODOO-29-fix-stage-gate-locks` (trên nền `develop` `6e17ea5`):**
  - `addons/cdpy_event_workflow/models/btc_copilot.py` *(Vùng đỏ)* — không tự trình duyệt lại cổng `rejected` trong `_auto_submit_gate()` và đồng bộ chuyển giai đoạn hợp lệ (`G1 → Booked`, `G3 → Announced`) khi Manager phê duyệt trong luồng Global BTC Copilot (`ODOO-30`).

---

## 3. Các bước thực hiện

1. **Thiết lập Security (`security/`):**
   - Tạo `security/cdpy_event_workflow_security.xml` khai báo nhóm `cdpy_event_workflow.group_cdpy_gate_approver` (kiểm chứng tương thích trường của `res.groups` trên Odoo 19).
   - Cập nhật `security/ir.model.access.csv` khớp `rbac-security.md` §4.2:
     - `cdpy.event.gate`: `event.group_event_user` (`1,1,1,0`), `cdpy_event_workflow.group_cdpy_gate_approver` (`1,1,1,0`).
     - `cdpy.event.incident`: `base.group_user` (`1,0,0,0`), `event.group_event_user` (`1,1,1,0`), `event.group_event_manager` (`1,1,1,0`) — giữ `perm_unlink=0` ở mọi nhóm.
     - `cdpy.event.cancel.wizard`: `cdpy_event_workflow.group_cdpy_gate_approver` (`1,1,1,1`).
   - *Ghi chú phụ thuộc `ODOO-28`:* Trên nhánh `feature/event-workflow` hiện tại, `cdpy_core_ai` chưa có model `cdpy.ai.log` (đang triển khai ở `ODOO-28`), do đó dòng quyền đọc `cdpy_core_ai.model_cdpy_ai_log` cho `event.group_event_manager` sẽ không thêm trong PR này để tránh lỗi `External ID not found` khi cài đặt; sẽ bổ sung sau khi `ODOO-28` merge vào `develop` (hoặc tại `ODOO-38`).
2. **Xây dựng model `cdpy.event.gate` (`models/event_gate.py`):**
   - Khai báo đầy đủ các trường theo `database-schema.md` §3.2.2 (`event_id`, `gate_code` `G1..G5`, `state` `pending/submitted/approved/rejected`, `checklist_note`, `submitted_by`, `approver_id`, `approved_at`, `note`) và ràng buộc `UNIQUE(event_id, gate_code)` theo chuẩn Odoo 19.
   - Hiện thực `action_submit()` (yêu cầu `event.group_event_user`, chuyển `submitted`, ghi `submitted_by`, log Chatter), `action_approve()` và `action_reject()` (kiểm tra bắt buộc `self.env.user.has_group('cdpy_event_workflow.group_cdpy_gate_approver')`, ném `AccessError` nếu không đủ quyền, cấm `sudo()`, cập nhật `approver_id`, `approved_at`, đồng bộ `event_id.cdpy_current_gate` và ghi Chatter).
   - Chặn xóa (`unlink()`) để giữ lịch sử kiểm soát cổng (trừ khi sự kiện cha bị xóa theo `ondelete='cascade'`).
3. **Xây dựng model `cdpy.event.incident` (`models/event_incident.py`):**
   - Khai báo đầy đủ các trường theo `database-schema.md` §3.2.3 (`event_id` index, `title`, `severity` `low/medium/critical`, `occurred_at`, `reported_by`, `owner_id`, `description`, `action_taken`, `state` `open/investigating/resolved/closed` index).
   - Override `create()` và `write()` để ghi nhận thông báo vào Chatter của `event_id`.
   - Override `unlink()` luôn ném `UserError` để bảo toàn nhật ký sự cố (`TC-EW-06` / `RBAC-06`).
4. **Mở rộng `event.event` (`models/event_event.py`) & Wizard hủy (`wizard/event_cancel_wizard.py`):**
   - Khai báo các trường mở rộng theo `database-schema.md` §3.1.1: `cdpy_current_gate` (computed & stored từ `cdpy_gate_ids`), `cdpy_gate_ids`, `cdpy_incident_ids`, `cdpy_cancel_reason`, `cdpy_schedule_conflict_note`.
   - Override `create()`: tạo theo lô (`batch`) đủ 5 bản ghi `cdpy.event.gate` (`G1..G5`, `state='pending'`) cho tất cả sự kiện mới tạo.
   - Override `write(vals)`:
     - Nếu `vals.get('website_published') is True` (hoặc `vals.get('is_published') is True`): kiểm tra cổng `G3` đã `approved` (batch query trên `self.ids`); nếu chưa → `raise UserError("CDPY_GATE_NOT_APPROVED: ...")`.
     - Nếu `vals.get('stage_id')` trỏ tới stage hủy (xác định theo cờ `pipe_end`/tên `Cancelled`/`Đã hủy` của `event.stage`): kiểm tra quyền `group_cdpy_gate_approver` và bắt buộc có `cdpy_cancel_reason` khác rỗng (trong `vals` hoặc đã lưu trên bản ghi), nếu trống → `raise UserError(...)`.
   - Hiện thực `action_check_schedule_conflict()`: truy vấn theo lô các sự kiện khác có cùng `address_id`, chưa bị hủy và khoảng `[date_begin, date_end]` giao nhau; ghi kết quả cảnh báo (hoặc xóa cảnh báo nếu hết trùng) vào `cdpy_schedule_conflict_note`.
   - Tạo `cdpy.event.cancel.wizard` (`TransientModel`) cho phép Trưởng ban nhập lý do hủy, xác nhận chuyển sang stage hủy, lưu `cdpy_cancel_reason` và ghi log Chatter.
5. **Tạo XML Views chuẩn Odoo 19 (`views/event_gate_views.xml`):**
   - Kế thừa `event.view_event_form`: thêm nút **Kiểm tra trùng lịch** (`event.group_event_user`) và **Hủy sự kiện** (`group_cdpy_gate_approver`) tại `//header/field[@name='stage_id']` (`position="before"`), hiển thị badge/field `cdpy_current_gate`, khối cảnh báo `cdpy_schedule_conflict_note`, `cdpy_cancel_reason` (khi có), và 2 tab `Cổng kiểm soát (G1–G5)` + `Nhật ký sự cố` trong `//notebook` (`position="inside"`).
   - Tạo `<list>`, `<form>`, `<search>` chuẩn Odoo 19 (không dùng `<tree>`) cho `cdpy.event.gate`, `cdpy.event.incident`, form Wizard hủy và menu con dưới `event.event_main_menu`.
6. **Viết Unit Test & RBAC Test (`tests/test_event_workflow.py`):**
   - `TC-EW-01`: Tạo `event.event` tự sinh đủ 5 cổng `G1..G5` ở `pending` + kiểm tra ràng buộc `UNIQUE(event_id, gate_code)`.
   - `TC-EW-02` (`RBAC-04`): `event_user` trình duyệt `G1` thành công (`submitted`), thử tự gọi `action_approve()` bị ném `AccessError`; `pm_user` (`group_cdpy_gate_approver`) duyệt thành công và cập nhật `cdpy_current_gate`.
   - `TC-EW-03` (`RBAC-05`): `pm_user` bật `website_published=True` khi `G3` chưa `approved` bị ném `UserError` chứa `CDPY_GATE_NOT_APPROVED`; sau khi duyệt `G3` thì bật `website_published=True` thành công.
   - `TC-EW-04`: Chuyển stage hủy khi để trống `cdpy_cancel_reason` bị ném `UserError`; hủy qua `cdpy.event.cancel.wizard` với lý do hợp lệ thành công và lưu vết Chatter.
   - `TC-EW-05`: Tạo 2 sự kiện trùng khoảng ngày & cùng `address_id`, gọi `action_check_schedule_conflict()` ghi nhận cảnh báo vào `cdpy_schedule_conflict_note` và cô lập dữ liệu từng sự kiện.
   - `TC-EW-06` (`RBAC-06`): `pm_user` thử gọi `incident.unlink()` bị chặn (`AccessError` / `UserError`), bản ghi sự cố vẫn tồn tại.

---

## 4. Lưu ý kỹ thuật (Kế thừa Odoo 19 / Security / Env / Fallback)

- **Kế thừa Odoo 19:** Chỉ dùng `_inherit = "event.event"` và `xpath` trên `event.view_event_form` (đã xác nhận có `<header>`, `//header/field[@name='stage_id']`, `<notebook>`, `<chatter/>` tại `docs/ODOO-19-compat-check.md`); không sửa core Odoo; tuyệt đối dùng `<list>` thay `<tree>`.
- **Ràng buộc `UNIQUE` & `res.groups` trên Odoo 19:** Kiểm chứng trực tiếp khi chạy Docker `odoo:19.0` để đảm bảo `0 ERROR` và `0 CRITICAL` (tránh cảnh báo/lỗi deprecation của Odoo 19).
- **Phân quyền 3 lớp & Cấm `sudo()` (`rbac-security.md` §6.1):** Không dùng `sudo()` trong `action_approve()`, `action_reject()`, `write({'website_published': True})` và `cdpy.event.cancel.wizard`. Toàn bộ thao tác chạy đúng theo `self.env.user`.
- **Hiệu năng ORM (`AGENTS.md` §6.6):** Khởi tạo cổng `G1–G5` và kiểm tra điều kiện cổng `G3` / trùng lịch thực hiện theo lô (`batch`), tránh truy vấn `search()` lặp lại không cần thiết trong vòng lặp.
- **Biến môi trường & Fallback (`BR-05`):** Không thêm biến mới vào `.env.example`; `ODOO-29` không gọi Gemini API nên vận hành hoàn toàn độc lập với trạng thái AI.

---

## 5. Cách kiểm tra (Verification & Regression Checklist)

- [x] Kiểm tra cú pháp Python: `python -m compileall -q addons/cdpy_event_workflow` (`exit 0`).
- [x] Kiểm tra XML hợp lệ (`6/6` file XML trong `addons/cdpy_event_workflow/` hợp lệ, `0` `<tree>`, `0` `mail.channel`, `0` `crm.lead.mobile`).
- [x] Cài đặt / nâng cấp sạch `cdpy_event_workflow` và chạy test trên Docker `odoo:19.0` + `postgres:16`:
  - `cdpy_odoo19_test` (`CDPY_EXPECT_DEMO=0`, `--test-tags /cdpy_event_workflow`): **`0 failed, 0 error(s) of 22 tests`** (`30` test+subtest stats gồm `TC-EW-01..11`, `test_btc_assistant.py`, `test_btc_copilot.py`, `test_demo_data.py`), `0 ERROR`, `0 CRITICAL`.
- [x] **Test hồi quy (Regression Test — Vùng đỏ):**
  - [x] Tạo, chỉnh sửa tên/thời gian/hạng vé trên `event.event` chưa duyệt `G3` vẫn hoạt động bình thường; kéo tiến giữa các giai đoạn tuân thủ đủ cổng (`Booked` cần `G1`, `Announced`/mở bán cần `G3`, `Ended` cần `G5` + `0` sự cố mở).
  - [x] Khóa cứng kéo ngược từ `Ended` đối với mọi tài khoản; với `Đã hủy`, nhân viên thường (`event_user`) bị chặn `AccessError`, còn Trưởng ban / Admin (`group_cdpy_gate_approver`) được phép mở lại về giai đoạn hợp lệ (xóa `cdpy_cancel_reason` và ghi log Chatter); các giai đoạn đang chạy (`New`/`Booked`/`Announced`) vẫn điều chỉnh linh hoạt.
  - [x] Cổng bị Manager từ chối (`rejected`) bị khóa với nhân viên (`event_user`), chỉ `group_cdpy_gate_approver` mở lại qua `action_reopen()`.
  - [x] Toàn bộ test `ODOO-30` (`test_btc_assistant.py` 6/6 & `test_btc_copilot.py` 3/3) pass 100% không hồi quy.
  - [x] Nâng cấp sạch `-u cdpy_event_workflow` trên DB chạy thực tế `odoo19` (`UPGRADE_EXIT=0`).

---

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)

- `2026-12-18 (ODOO-29)`: Khởi tạo Plan Sprint 1 cho `FR-02` (`cdpy_event_workflow`), chờ duyệt trước khi viết code.
- `2026-12-22 (ODOO-29)`: **Cập nhật hiển thị cổng G1–G5 tuần tự gắn chặt với giai đoạn `event.stage` (Phương án 1 — Vùng đỏ):**
  - **Lý do thay đổi:** Khi mới tạo sự kiện, giao diện trước đây hiện sẵn cả 5 cổng `G1–G5` và chưa ràng buộc chặt giữa giai đoạn `event.stage` với việc mở từng cổng. Cần đồng bộ quy trình 2 chiều giữa giai đoạn (`New` → `Booked` → `Announced` → `Ended` / `Đã hủy`) và 5 cổng kiểm soát `G1–G5`:
    - `New` (GĐ 1 — Khởi tạo): chỉ hiện `G1`; chặn chuyển sang `Booked` nếu `G1` chưa `approved`.
    - `Booked` (GĐ 2–3 — Lập kế hoạch & Chuẩn bị mở bán): mở `G2` sau khi `G1` duyệt + sang `Booked`; mở `G3` sau khi `G2` duyệt ở `Booked`; chặn chuyển sang `Announced` hoặc bật `website_published=True` nếu `G3` chưa `approved`.
    - `Announced` (GĐ 4–5 — Mở bán, Chốt vận hành & Ngày diễn ra): mở `G4` sau khi `G3` duyệt + sang `Announced`; chặn chuyển sang `Ended` nếu `G4` chưa `approved`.
    - `Ended` (GĐ 6 — Hậu sự kiện): mở `G5` sau khi `G4` duyệt + sang `Ended`.
    - `Đã hủy`: không mở thêm cổng mới và chặn thao tác trình/duyệt/từ chối cổng; vẫn giữ hiển thị các cổng đã duyệt trước đó để lưu vết kiểm toán.
  - **Phạm vi thay đổi (Vùng đỏ `models/` & `views/`):**
    - `addons/cdpy_event_workflow/models/event_gate.py`: Thêm trường `is_unlocked` (`Boolean`, `compute="_compute_is_unlocked"`, `store=True`, `index=True`, `readonly=True`, phụ thuộc `event_id.stage_id` và trạng thái cổng liền trước), bảo vệ khỏi ghi trực tiếp qua `write`/`create`; chặn `action_submit()`, `action_approve()`, `action_reject()` và sửa `checklist_note` khi cổng chưa đạt điều kiện mở hoặc sự kiện đã hủy bằng `UserError` (`CDPY_GATE_NOT_APPROVED`).
    - `addons/cdpy_event_workflow/models/event_event.py`: Giữ nguyên khởi tạo đủ 5 bản ghi `G1–G5` trong `cdpy_gate_ids` (bảo toàn `TC-EW-01` và ngữ cảnh `pending_gates` của Trợ lý AI BTC `ODOO-30`); bổ sung quan hệ hiển thị `cdpy_visible_gate_ids` (`One2many` với `domain=[("is_unlocked", "=", True)]`), helper ánh xạ thứ bậc stage (`_get_stage_rank_map`, `_get_stage_rank`), và ràng buộc chuyển giai đoạn (`Booked` cần `G1`, `Announced` cần `G3`, `Ended` cần `G4`) trong `create()` và `write()`.
    - `addons/cdpy_event_workflow/views/event_gate_views.xml`: Dùng `cdpy_visible_gate_ids` trong tab `Cổng kiểm soát (G1–G5)` của `event.view_event_form` và lọc `domain="[('is_unlocked', '=', True)]"` trên `action_cdpy_event_gate`.
    - `addons/cdpy_event_workflow/tests/test_event_workflow.py`: Cập nhật luồng chuyển stage đúng quy trình trong `TC-EW-02..04` và bổ sung test kiểm chứng đầy đủ vòng đời gắn chặt giai đoạn (`New` → `G1` → `Booked` → `G2` → `G3` → `Announced` → `G4` → `Ended` → `G5`), chặn vượt stage / vượt cổng / duyệt trên sự kiện đã hủy, và test hồi quy `build_btc_event_context()` (`ODOO-30`).
  - **Checklist test hồi quy bắt buộc:**
    - Toàn bộ test trong `test_event_workflow.py` (`TC-EW-01..06` + test gắn chặt giai đoạn) và `test_btc_assistant.py` (`TC-EW-07`) pass 100% với `0 ERROR` và `0 CRITICAL`.
    - Sự kiện mới ở `New` chỉ hiển thị `G1`; không thể sang `Booked` khi thiếu `G1`; duyệt `G1` rồi sang `Booked` mở `G2`; duyệt `G2` mở `G3`; duyệt `G3` rồi sang `Announced` mở `G4`; duyệt `G4` rồi sang `Ended` mở `G5`.
    - `build_btc_event_context()` (`ODOO-30`) vẫn đọc đủ 5 cổng `G1–G5` ngay khi sự kiện mới tạo.
    - Nâng cấp `-u cdpy_event_workflow` trên DB `odoo19` hiện có tự đồng bộ đúng `is_unlocked` cho toàn bộ bản ghi cổng cũ.
- `2026-12-18 (ODOO-29 — Triển khai & Hardening sau Code Review)`: Hoàn tất triển khai `cdpy.event.gate`, `cdpy.event.incident`, mở rộng `event.event`, `cdpy.event.cancel.wizard`, `security/`, XML views chuẩn Odoo 19 (`<list>`) và bộ test `TC-EW-01..06`; bổ sung rào chặn inline gate bypass khi `create()`, chặn publish bằng giá trị truthy (`1`) & kiểm tra quyền `group_cdpy_gate_approver`, bảo vệ dữ liệu sự cố bằng `ondelete="restrict"` + `@api.ondelete(at_uninstall=False)` và loại bỏ N+1 trong `action_check_schedule_conflict()`.
- `2026-12-18 (ODOO-29 — Kiểm chứng Docker Odoo 19)`: Xác nhận trên DB `odoo:19.0` rằng Odoo 19 lõi chỉ có 4 stage (`event.event_stage_new`, `event.event_stage_booked`, `event.event_stage_announced`, `event.event_stage_done`), chưa có stage `Đã hủy` → bổ sung `data/event_stage_data.xml` (`cdpy_event_workflow.event_stage_cancelled`, `sequence=99`, `pipe_end=True`, `fold=True`) và chuẩn hóa XML ID stage trong `event_event.py`.
- `2026-12-25 (ODOO-29 — Sửa 4 lỗi vòng đời cổng G1–G5, khóa Ended/Đã hủy, khóa cổng rejected & chặn sự cố mở)`: Trên nhánh `event-workflow-ODOO-29-fix-stage-gate-locks` (tách từ `origin/develop` `6e17ea5`, hợp nhất đầy đủ `is_unlocked` tuần tự theo giai đoạn với Global BTC Copilot & `action_reopen`):
  1. **Ràng buộc `G5` khi sang `Ended` (`event_event.py`, `event_gate.py`):** Chuyển ngưỡng mở cổng `G5` về giai đoạn `Announced` (sau khi duyệt `G4`) và đổi `_STAGE_RANK_REQUIRED_GATE[3]` thành `G5` → chặn triệt để kéo nhảy cóc từ `New`/`Booked`/`Announced` sang `Ended` khi chưa duyệt đủ `G1–G5`.
  2. **Khóa giai đoạn cuối & phân quyền mở lại `Đã hủy` (`event_event.py`, `event_gate.py`):** Chặn kéo ngược từ `Ended` sang bất kỳ giai đoạn nào khác với mọi tài khoản (`UserError: CDPY_STAGE_LOCKED`) và chặn `action_reopen()` / Wizard hủy trên sự kiện `Ended`; riêng trạng thái `Đã hủy`, nhân viên thường (`event_user`) bị chặn `AccessError`, còn Trưởng ban / Admin (`group_cdpy_gate_approver`) có quyền mở lại về giai đoạn hợp lệ (vẫn áp dụng đủ kiểm tra cổng `G1`/`G3`/`G5`, tự động xóa `cdpy_cancel_reason` và ghi vết `[Mở lại sự kiện]` kèm lý do hủy cũ vào Chatter).
  3. **Khóa cổng bị từ chối với nhân viên (`event_gate.py`, `event_gate_views.xml`, `btc_copilot.py`):** Chặn `action_submit()`, sửa `checklist_note` và tự trình duyệt lại từ Copilot khi cổng ở trạng thái `rejected` (`CDPY_GATE_REJECTED_LOCKED`); mở rộng `action_reopen()` (chỉ `group_cdpy_gate_approver`) cho phép Trưởng ban mở lại cổng từ `rejected` về `pending`.
  4. **Chặn đóng sự kiện khi còn sự cố chưa xử lý (`event_event.py`, `event_gate.py`):** Thêm `_check_no_open_incidents()` chặn cả `G5.action_approve()` lẫn chuyển `stage_id` sang `Ended` khi còn bất kỳ bản ghi `cdpy.event.incident` nào ở trạng thái `open`/`investigating` (`CDPY_OPEN_INCIDENTS_EXIST`).
  - **Kết quả kiểm chứng:** `compileall=0`, `6/6` XML hợp lệ, `22/22` tests (`30` stats) trên `cdpy_odoo19_test` PASS (`0 failed, 0 error(s)`, gồm 4 test mới `TC-EW-08..11` và hồi quy toàn bộ `ODOO-30`).

