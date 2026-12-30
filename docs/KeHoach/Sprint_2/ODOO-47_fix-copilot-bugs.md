# ODOO-47: Vá lỗi lệch múi giờ +7h, trùng sự kiện, Google Maps rỗng & nút Công bố /event trong Box Chat

- **Thẻ Jira:** [ODOO-47](https://chuyende-python-odoo.atlassian.net/browse/ODOO-47) (`Bug`)
- **Sprint:** Sprint_2
- **Nhánh chính (base & PR target):** `feature/event-workflow`
- **Nhánh con:** `event-workflow-ODOO-47-fix-copilot-bugs`
- **Người thực hiện:** Nguyễn Văn Hiếu

## 1. Phân loại kết quả rà soát 5 mục trong ODOO-47
- **Bug thật #3 (Lệch múi giờ +7h):** `g1_file_parser.py` & `btc_copilot.py` lưu naive `datetime` trực tiếp vào `fields.Datetime` (UTC) → hiển thị theo `Asia/Ho_Chi_Minh` bị cộng +7h → **Vá triệt để** bằng quy đổi `user.tz` (mặc định `Asia/Ho_Chi_Minh`) → UTC và gán `date_tz` trên `event.event`.
- **Bug thật #4 (Google Maps *Get directions* rỗng):** `_resolve_venue_partner` chỉ gán `partner.name`, để trống `street`/`city` → **Vá triệt để** bằng cách điền `street` (và `city` nếu có) khi tạo/cập nhật đối tác địa điểm (trừ `Online`).
- **Bug thật #2 (Không chặn tạo sự kiện trùng lặp):** Trước đây chỉ in cảnh báo mềm sau khi đã tạo → **Vá triệt để** bằng kiểm tra `_find_duplicate_active_event` và chặn `UserError` khi tồn tại sự kiện đang hoạt động trùng tên & thời gian bắt đầu.
- **Hiểu nhầm thiết kế #1 (`Unpublished` sau duyệt G3):** Theo `BR-04` / `RBAC-05`, duyệt G3 chủ đích chỉ *mở khóa* quyền công bố (không tự động publish sau lưng Admin). **Giải pháp UX (Phương án A):** Giữ đúng `BR-04` và bổ sung nút **1-click "Công bố lên /event" / "Gỡ công khai"** ngay trong Box Chat thống nhất (chỉ hiện cho `group_cdpy_gate_approver` sau khi G3 đã `approved`).
- **Mục #5 (Thẻ 277 mất badge ngày & báo *Sold Out*):** Khả năng cao do dữ liệu/thao tác test bật `is_multi_slots` trên bản ghi 277 (ảnh chụp của chính tester cho thấy bản ghi bên cạnh vẫn hiện `NOV 29` và không bị `Sold Out`). Bổ sung khóa an toàn `is_multi_slots = False` khi Copilot tạo sự kiện để phòng ngừa tuyệt đối.
- **Cải thiện biểu mẫu G1:** Ghi rõ chú thích định dạng ngày giờ VN (`DD/MM/YYYY HH:MM — giờ VN`) và địa chỉ rõ ràng (số nhà/đường/TP) trên cả 4 biểu mẫu `.docx`, `.xlsx`, `.md`, `.pdf`, đảm bảo nhập file điền từ biểu mẫu nhận chính xác 100%.

## 2. Phạm vi & File thay đổi
- `addons/cdpy_event_workflow/services/g1_file_parser.py` — làm rõ chú thích hướng dẫn trên 4 biểu mẫu chuẩn (`.docx`, `.xlsx`, `.md`, `.pdf`) với địa chỉ đầy đủ.
- `addons/cdpy_event_workflow/models/btc_copilot.py` — quy đổi múi giờ local→UTC, điền `street`/`city` cho `res.partner` địa điểm, chặn tạo sự kiện trùng lặp, ép `is_multi_slots=False`, thêm `api_toggle_publish_event()`.
- `addons/cdpy_event_workflow/static/src/backend/btc_unified_chatbox.{js,xml}` — thêm nút 1-click **Công bố lên /event** / **Gỡ công khai** cho `Gate Approver` khi G3 đã duyệt.
- `addons/cdpy_event_workflow/tests/test_odoo47_bugfixes.py` + `tests/__init__.py` — Unit Test đầy đủ cho cả 5 hạng mục.

## 3. Phân loại "Vùng đỏ" & Test hồi quy
- Chạm `models/btc_copilot.py` và `static/src/backend/btc_unified_chatbox.*` (không đổi schema DB, không đổi `security/`, không sửa `event_gate.py` / `event_event.py`).
- Bắt buộc chạy test hồi quy toàn bộ `/cdpy_event_workflow` (`ODOO-29`, `ODOO-30`, `ODOO-43`, `ODOO-44`, `ODOO-47`) đạt `0 ERROR / 0 CRITICAL`.

## 4. Nhật ký sửa lỗi sau review (Revision)
- `2026-12-30 (ODOO-48 — Fix BR-04 & Local TZ theo review ODOO-44/ODOO-47)`:
  - Sửa lỗi `BR-04` trong `_execute_agent_turn`: khi chat hoặc bấm quick prompt *"Điền nhanh G1 (5 mục)"* đủ 5/5 mục, chỉ điền sẵn vào thẻ xem trước G1 (không tự tạo `event.event` hay tự trình duyệt G1 cho đến khi bấm xác nhận **"Tạo sự kiện nháp & Mở G1"**), đồng thời xóa nhánh thừa `if dup:`.
  - Sửa toàn bộ 4 vị trí còn gọi `.strftime('%d/%m/%Y %H:%M')` trên `datetime` UTC sang `self._format_local_dt(...)` để tin nhắn phản hồi & xác nhận của bot hiển thị đúng giờ địa phương (vd `09:00` thay vì `02:00` UTC).
  - Bổ sung test `test_04_quick_prompt_g1_does_not_auto_create_and_shows_local_time` và cập nhật `test_btc_copilot.py` theo đúng `BR-04`.

