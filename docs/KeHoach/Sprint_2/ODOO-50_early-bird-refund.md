# ODOO-50: Chính sách vé Early Bird & Luồng hoàn/hủy vé cho khách

- **Thẻ Jira:** [ODOO-50](https://chuyende-python-odoo.atlassian.net/browse/ODOO-50)
- **Sprint:** Sprint_2 — Handover, CRM Automation & MVP
- **Nhánh chính:** `feature/event-workflow` (`f609de0`)
- **Nhánh con:** `event-workflow-ODOO-50-early-bird-refund`
- **Người thực hiện:** Nhật Tân

## 1. Mục tiêu
Mở rộng `addons/cdpy_event_workflow/` nhằm đáp ứng:
- Chính sách giá vé theo đợt (**Early Bird / Standard / VIP**) trên `event.event.ticket`, tự động xác định giá hiệu lực theo thời điểm thực tế (`BR-01`) để website/chatbot và nhân viên đều đọc cùng một nguồn dữ liệu ORM.
- Luồng **hoàn / hủy vé cho khách** đủ 2 chiều:
  1. Tự động sinh yêu cầu hoàn/hủy theo lô và xếp hàng email thông báo khi BTC hủy sự kiện qua `cdpy.event.cancel.wizard` (bọc an toàn `BR-05`).
  2. Tạo/xử lý yêu cầu hoàn/hủy lẻ cho từng đăng ký vé (`event.registration`), kiểm soát duyệt qua RBAC (`group_cdpy_gate_approver`, `BR-04`), không tự hoàn tiền ra ngoài, cấm xóa bản ghi kiểm toán (`unlink()`), đồng bộ hủy đăng ký để trả lại tồn kho (`BR-01`).
- **Không trùng lặp với PR #76 (`ChauKiet`):** Phần Voucher/Mã giảm giá đã hoàn thành tại `cdpy.discount.code` (`addons/cdpy_crm_automation/`). `ODOO-50` không tạo trùng model mã giảm giá và chỉ liên kết mềm với `cdpy.ticket.order` thông qua mã `ref_code` khi `cdpy_crm_automation` có mặt trong registry (tránh phụ thuộc cứng/vòng).

## 2. Phạm vi & File thay đổi *(Cảnh báo Vùng đỏ: `models/`, `security/`, `views/` XPath)*
- Module Odoo: `addons/cdpy_event_workflow/`
- Files tạo mới:
  - `docs/KeHoach/Sprint_2/ODOO-50_early-bird-refund.md`
  - `addons/cdpy_event_workflow/models/event_ticket_policy.py`
  - `addons/cdpy_event_workflow/models/event_refund_request.py`
  - `addons/cdpy_event_workflow/views/event_ticket_refund_views.xml`
  - `addons/cdpy_event_workflow/tests/test_ticket_policy_refund.py`
- Files chỉnh sửa:
  - `addons/cdpy_event_workflow/models/__init__.py`
  - `addons/cdpy_event_workflow/wizard/event_cancel_wizard.py`
  - `addons/cdpy_event_workflow/security/ir.model.access.csv`
  - `addons/cdpy_event_workflow/views/event_gate_views.xml` *(chỉ giữ nguyên nếu dùng XPath trong `event_ticket_refund_views.xml`)*
  - `addons/cdpy_event_workflow/__manifest__.py`
  - `addons/cdpy_event_workflow/tests/__init__.py`

## 3. Các bước thực hiện
1. Mở rộng `event.event.ticket` thêm phân loại `early_bird`/`standard`/`vip`, giá gốc, giá ưu đãi, khung thời gian áp dụng, `cdpy_tier_status`, `cdpy_effective_price` và ràng buộc hợp lệ.
2. Tạo model `cdpy.event.refund.request` (`mail.thread`) với quy trình `pending_review -> approved -> refunded / rejected`, kiểm soát quyền `group_cdpy_gate_approver`, liên kết mềm `cdpy.ticket.order`, tự hủy `event.registration` khi duyệt và chặn `unlink()`.
3. Nâng cấp `cdpy.event.cancel.wizard` bổ sung `create_refund_requests` và `notify_attendees` (batch, chống trùng, bọc lỗi gửi mail an toàn `BR-05`).
4. Bổ sung view `<list>`, `<form>`, `<search>`, menu `Events → Yêu cầu hoàn / hủy vé`, tab trên form Sự kiện và cột Early Bird trên bảng hạng vé.
5. Viết unit test bao phủ nghiệp vụ, RBAC, chống trùng, hủy audit log và chạy hồi quy toàn bộ `cdpy_event_workflow` trên DB sạch Docker Odoo 19.

## 4. Lưu ý kỹ thuật
- Tương thích khi cài độc lập `cdpy_event_workflow` (không giả định `event_product` hay `cdpy_crm_automation` đã cài; kiểm tra `"price" in self._fields` và `"cdpy.ticket.order" in self.env`).
- Chuẩn Odoo 19: dùng `<list>`, `models.Constraint`, `mail.thread`, `assertRaises(SingleExc)`.
- Chống N+1 query trong Cancel Wizard: truy vấn theo lô `event.registration`, `cdpy.event.refund.request` đã tồn tại và `cdpy.ticket.order` theo `event_id`.
- Chống rò PII trong log cảnh báo lỗi gửi mail (`BR-03`, `BR-05`).

## 5. Cách kiểm tra (Verification) & Hồi quy
- [x] `python -m compileall -q addons/cdpy_event_workflow` (`exit 0`)
- [x] Parse toàn bộ XML & kiểm tra manifest (`9/9` file XML hợp lệ)
- [x] Cài sạch trên Docker Odoo 19 (`cdpy_odoo50_test`) với `--with-demo --test-enable --test-tags /cdpy_event_workflow --stop-after-init` (`0 failed, 0 error(s) of 40 tests`, `58` stats)
- [x] Regression test toàn bộ test cũ của `cdpy_event_workflow` (`test_event_workflow`, `test_btc_copilot`, `test_g1_file_import`, `test_btc_unified_chatbox`, `test_odoo47_bugfixes`, `test_demo_data`)

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- `2026-12-30 (ODOO-50)`: Khởi tạo kế hoạch và triển khai theo chỉ đạo kế thừa `cdpy.discount.code` từ PR #76, tập trung vào Early Bird và luồng hoàn/hủy vé cho khách. Đã kiểm thử sạch trên DB tạm `cdpy_odoo50_test` (`0 failed, 0 error(s)`).
