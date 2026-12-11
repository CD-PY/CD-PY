# User Guide (`user-guide.md`)

- **Dự án:** `CD-PY` — Hệ thống Quản lý Sự kiện & CRM tích hợp AI Chatbot trên Odoo 19 Community (Nhóm HOW)
- **Liên kết Jira:** `ODOO-13`
- **Mục đích:** Hướng dẫn sử dụng dành cho người dùng cuối (Khách tham dự & Ban tổ chức sự kiện).
- **Trạng thái:** Khung tài liệu *(sẽ bổ sung ảnh chụp màn hình thực tế hoàn chỉnh ở Giai đoạn 5 — Bàn giao)*.

---

## 1. Dành cho Khách tham dự (Trên Website `/event`)
1. **Xem danh sách & chi tiết sự kiện:** Truy cập `/event` để xem lịch trình, địa điểm và các hạng vé đã mở bán.
2. **Hỏi đáp với Trợ lý AI 24/7 (Live Chat):** Mở bong bóng chat trên trang chi tiết sự kiện để hỏi về thời gian, số vé còn trống, giá vé, chính sách hoàn vé *(số liệu đối chiếu trực tiếp từ Odoo 19 ORM — `BR-01`)*.
3. **Để lại thông tin tư vấn / Chuyển nhân viên:**
   - Cung cấp **Tên thật + Email hoặc SĐT + nhu cầu** khi cần tư vấn đặt vé/tài trợ để hệ thống ghi nhận vào CRM (`BR-02`).
   - Yêu cầu gặp nhân viên trực nếu cần hỗ trợ đặc biệt hoặc khiếu nại (`BR-05`).

## 2. Dành cho Ban tổ chức (Trên Odoo 19 Backend)
1. **Quản lý sự kiện theo 6 giai đoạn & Cổng kiểm soát `G1–G5`:** Mở menu *Events* (`/odoo/events`), theo dõi tiến độ từng giai đoạn và kiểm tra điều kiện sẵn sàng trước khi qua cổng.
2. **Dùng Trợ lý AI nội bộ trong Chatter:** Mở form sự kiện (`event.event`), trao đổi với trợ lý AI để tra cứu nhanh số vé còn lại, số khách đã check-in, nhắc hạng mục còn thiếu của cổng `G1–G5`, hoặc ghi nhận nhật ký sự cố.
3. **Chăm sóc khách hàng & Duyệt tin khuyến mãi (`CRM`):**
   - Mở `/odoo/crm` để theo dõi các Lead mới tự động trích xuất từ Live Chat (cột `Mới`) và các phiên chat có cảnh báo cảm xúc `☹️`.
   - Kiểm tra bản nháp tin nhắn khuyến mãi do AI soạn, chỉnh sửa (nếu cần) và bấm **Xác nhận & Gửi** (`Human-in-the-loop` — `BR-04`).
4. **Trực Thảo luận khi AI chuyển giao (`Human Handover`):** Mở `/odoo/livechat` hoặc *Discuss* (`discuss.channel`) để tiếp nhận và xử lý các phiên chat được AI bàn giao.
