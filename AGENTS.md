# AGENTS.md — Quy tắc cho AI Agent (CD-PY / Odoo 18)

## 1. Tổng quan
- **Dự án:** Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo (Mã Jira: `ODOO`).
- **Stack:** Odoo 18 Community, Python 3.10–3.12, PostgreSQL 16+, đóng gói thành **Installable Module** trong `addons/` (tuyệt đối **không** sửa core Odoo).
- **Module kế thừa chính:** `event`, `website_event`, `im_livechat`, `mail` (Chatter/Thảo luận), `crm`.
- **Đọc trước khi làm:** `CONTRIBUTING.md`, `docs/GIT_FLOW.md`, `docs/KeHoach/README.md`, `docs/known-issues/`.

## 2. Git
- Luồng 4 tầng: `main` ← `develop` ← `feature/<module>` ← nhánh con `<module>-<JIRA-KEY>-<mô-tả>` (vd: `ai-livechat-ODOO-12-event-context`).
- Nhánh con **KHÔNG** đặt dưới tiền tố `feature/`.
- PR của nhánh con có base là `feature/<module>`, **không** phải `main` hay `develop`.

## 3. Phạm vi sửa code
- Chỉ sửa trong thư mục module (`addons/<tên_module>/`) thuộc phạm vi issue đang làm. Cần đụng module khác thì hỏi người dùng trước.
- Không sửa trực tiếp source core của Odoo; mọi mở rộng phải dùng cơ chế kế thừa (`_inherit`, `xpath`, QWeb inherit).
- Không hardcode API key (OpenAI/Gemini/...), mật khẩu DB, `admin_passwd`; đọc qua `.env` (hoặc `ir.config_parameter` nạp an toàn) và cập nhật `.env.example` khi thêm biến mới. Không đọc, in hay dán nội dung `.env`.

## 4. Quy trình bắt buộc
1. **Plan:** **Bắt buộc** mọi task trước khi code đều phải tạo file kế hoạch tại:
   `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<mô-tả>.md` (theo mẫu `docs/KeHoach/README.md`)
   và chờ người dùng duyệt trước khi sửa code (không có ngoại lệ).
2. Code trong phạm vi đã duyệt.
3. Kiểm tra trước khi báo xong:
   - Kiểm tra cú pháp Python (`python -m compileall addons`) và tính hợp lệ XML/Manifest.
   - Chạy test Odoo (`--test-enable --stop-after-init`) nếu môi trường có sẵn Odoo + PostgreSQL, hoặc nêu rõ bước cần chạy tay nếu chưa cài Odoo trên máy.
4. Không tự `git commit` / `git push` (ngoại lệ: tác vụ thiết lập repo do trưởng nhóm yêu cầu rõ).
   Người làm tự xem `git diff`, chạy thử trên Odoo, rồi commit theo `loại(module): <JIRA-KEY> mô tả ngắn`
   và **bắt buộc commit + push file kế hoạch lên cùng với code trong PR**.

## 5. Ghi chú kỹ thuật
- Lỗi đã gặp ghi vào `docs/known-issues/<module>.md` để lần sau không lặp lại.

## 6. Quy ước Nghiệp vụ, Dữ liệu & Bảo mật (Theo BRD)
1. **Dữ liệu thật từ Odoo ORM (`BR-01`):** Cấm để LLM tự đoán hoặc bịa số liệu vé, giá vé, lịch sự kiện, doanh thu. Mọi số liệu phải truy vấn trực tiếp từ Odoo ORM; gắn chặt `event_id` vào phiên chat để tránh nhầm các sự kiện trùng tên.
2. **Chống Lead rác (`BR-02`):** Chỉ tự động tạo Lead vào cột Mới (`crm.lead`) khi khách cung cấp đủ **Tên thật + Email/SĐT** và có nhu cầu rõ ràng.
3. **Phân tách quyền công khai & nội bộ (`BR-03`):** Chatbot công khai trên `/event` không được tiết lộ sự kiện ở trạng thái nháp/nội bộ, không tiết lộ danh sách hoặc SĐT/Email người tham dự khác.
4. **Human-in-the-loop (`BR-04`):** Chatbot không tự cấp vé, đổi lịch, hoàn tiền, sửa tồn kho hay tự ý gửi tin khuyến mãi hàng loạt; các thao tác này phải qua người xác nhận/duyệt.
5. **Handover & Fallback (`BR-05`):** Khi gặp khiếu nại, sự cố hoặc AI API lỗi/hết quota, bắt ngoại lệ an toàn và chuyển phiên ngay sang nhân viên trực Thảo luận (`im_livechat` / `mail`), đảm bảo `/event`, đăng ký vé và check-in vẫn hoạt động độc lập.
6. **An toàn Git:** Luôn kiểm tra `git status` trước khi `git add` (không `git add .` bừa bãi); không commit `.env`, `config/odoo.conf`, filestore, log hay API key.

