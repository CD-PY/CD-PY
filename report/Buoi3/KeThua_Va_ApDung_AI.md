# Phương Án Kế Thừa Odoo Có Sẵn & Tích Hợp AI (Chuẩn Theo Giao Diện Thực Tế)

* **Sản phẩm:** Custom Module cài đặt trên **Odoo 18 Community** (`event_ai_assistant`)
* **Mục tiêu:** Tận dụng nguyên vẹn các màn hình có sẵn trên Odoo (`Trang web Sự kiện`, `Sự kiện`, `CRM`, `Trò chuyện trực tiếp`), chỉ tích hợp thêm **AI** để tự động hóa khâu trực chat, nhập liệu Lead vào CRM, soạn tin khuyến mãi và tra cứu số liệu cho Ban tổ chức.

---

## 1. Đối chiếu các màn hình có sẵn trên Odoo hiện tại

| Màn hình thực tế trên Odoo | Những gì đã có sẵn | AI sẽ tích hợp vào chỗ nào? |
| :--- | :--- | :--- |
| **1. Trang Sự kiện công khai** (`/event`) | Danh sách sự kiện, bộ lọc, trang đăng ký và **bong bóng Live Chat màu tím** ở góc dưới bên phải. | AI trực sẵn tại **bong bóng Live Chat** này để trả lời khách 24/7 dựa trên dữ liệu thật. |
| **2. Trò chuyện trực tiếp** (`/odoo/livechat`) | Kênh chat nối sẵn vào `Thảo luận`, lưu danh sách **Phiên (`Visitor #...`)**, thời lượng, đánh giá. | AI tự động chat vòng đầu; khi khách hỏi ca khó hoặc yêu cầu gặp người thật thì chuyển phiên sang nhân viên (`Mitchell Admin`, `Marc Demo`...). |
| **3. Chi tiết Sự kiện** (`/odoo/events/...`) | Có sẵn nút **`Tạo lead`**, nút **`Người tham dự`**, thanh trạng thái (`Mới → Đã đặt → Đã thông báo → Kết thúc → Đã hủy`) và 4 tab (`Phiếu hỗ trợ`, `Thông tin trao đổi`, `Câu hỏi`, `Ghi chú`). | Nhúng **AI Trợ lý** ngay trên màn hình này để BTC hỏi số liệu nhanh, kiểm tra điều kiện cổng `G1–G5`, ghi nhật ký sự cố và soạn tin khuyến mãi. |
| **4. Quy trình CRM** (`/odoo/crm`) | Có sẵn 4 cột (`Mới → Đủ điều kiện → Đề xuất → Đạt`) với các ô: **`Liên hệ`**, **`Cơ hội`**, **`Email`**, **`Điện thoại`**, **`Doanh thu dự kiến`**. | AI tự động điền các ô này để tạo thẻ mới vào cột **`Mới`** ngay khi khách để lại thông tin thật trong lúc chat. |

---

## 2. Chi tiết 3 luồng nghiệp vụ (Thủ công trên Odoo vs Có AI hỗ trợ)

### Luồng 1: Khách chat tại bong bóng góc phải `/event` → Tự động đẩy vào cột `Mới` của `CRM`
* **Làm thủ công trên Odoo gốc:** Khách bấm bong bóng chat → Nhân viên phải tự vào `Thảo luận` trả lời từng câu → Nếu khách muốn thuê tổ chức sự kiện hoặc đặt vé nhóm, nhân viên phải tự mở sang màn hình `CRM`, bấm **Mới** và gõ tay từng ô (`Liên hệ`, `Cơ hội`, `Email`, `Điện thoại`).
* **Khi có AI tích hợp:**
  1. **Bước 1 (AI trực chat trả lời ngay):** Khách hỏi lịch sự kiện, địa điểm, giá vé, số chỗ trống → AI đọc dữ liệu thật từ **`Sự kiện`** (`Phiếu hỗ trợ`, `Địa điểm`, `Ngày`) để trả lời chính xác.
  2. **Bước 2 (AI nhận diện nhu cầu & xin thông tin):** Khi khách có nhu cầu tư vấn/tổ chức sự kiện/tài trợ, AI hỏi thêm: **Tên thật**, **Email** hoặc **Số điện thoại**, **Nhu cầu cụ thể**.
  3. **Bước 3 (Tự động tạo thẻ vào cột `Mới` của `CRM`):** Ngay khi có đủ **Tên thật + (Email hoặc SĐT)**, AI tự tách thông tin điền sẵn vào **`Liên hệ`**, **`Cơ hội`** (vd: *"Tư vấn tổ chức hội thảo"*), **`Email`**, **`Điện thoại`**, kèm **tóm tắt đoạn chat** vào ghi chú → đẩy thẳng vào cột **`Mới`** trên bảng **CRM**.
  4. **Bước 4 (Chuyển nhân viên):** Nếu khách không để lại thông tin hoặc hỏi ngoài dữ liệu, AI chuyển phiên chat đó sang nhân viên trong `Thảo luận` để hỗ trợ trực tiếp.

---

### Luồng 2: Có sự kiện mới / Khuyến mãi → AI soạn nội dung & Gửi mã ưu đãi
* **Làm thủ công trên Odoo gốc:** Khi mở sự kiện mới hoặc có mã giảm giá, nhân viên phải tự xem từng thẻ trong `CRM` / `Người tham dự`, tự viết email/tin nhắn riêng cho từng người rồi bấm gửi.
* **Khi có AI tích hợp:**
  1. **Bước 1:** Trên màn hình **`Sự kiện`** (hoặc `CRM`), nhân viên chọn sự kiện muốn quảng bá và nhập mã khuyến mãi (vd: `GIAM20`).
  2. **Bước 2:** Hệ thống lọc các khách hàng đã có **Email / SĐT thật** và có nhu cầu liên quan → AI dựa vào **tóm tắt hội thoại cũ** để **soạn sẵn nội dung cá nhân hóa** (chào đúng tên, nhắc đúng nhu cầu trước đây, chèn mã giảm giá và link `/event`).
  3. **Bước 3:** Hiển thị bản nháp cho nhân viên xem lại → nhân viên bấm **Xác nhận gửi** → lưu lịch sử đã gửi vào khung trao đổi của khách (tránh gửi trùng).

---

### Luồng 3: Ban tổ chức hỏi số liệu & Theo dõi sự kiện ngay trong màn hình `/odoo/events`
* **Cách hoạt động:** Nhúng khung **AI Trợ lý** ngay bên trong form chi tiết **Sự kiện** (tương tự vị trí Chatter):
  * BTC hỏi nhanh bằng tiếng Việt: *"Sự kiện OpenWood có bao nhiêu người đăng ký?"*, *"Cần chuẩn bị gì trước khi chuyển trạng thái sang Đã thông báo?"*.
  * AI đọc số liệu thật từ tab `Người tham dự`, `Phiếu hỗ trợ` để trả lời và hỗ trợ ghi chú nhanh sự cố phát sinh.

### Các điểm AI hỗ trợ mở rộng thêm (dựa trên tính năng sẵn có của Odoo)
1. **Tự gắn Tag & Chấm điểm ưu tiên Lead trong `CRM`:** Dựa vào nội dung chat (ngân sách, độ gấp), AI tự gắn nhãn (*Tài trợ*, *Vé nhóm*, *Thuê tổ chức*) và gợi ý số sao ưu tiên (`1–3 sao`) để Sales gọi đúng khách quan trọng trước.
2. **Hỗ trợ soạn nội dung sự kiện & Cảnh báo trùng lịch:** Khi BTC tạo sự kiện mới ở `/odoo/events`, AI gợi ý mô tả thu hút để đăng lên `/event` và kiểm tra trùng ngày/địa điểm với sự kiện khác.
3. **Phân tích phiên chat đánh giá kém (`☹️`) & Câu hỏi lặp lại:** Tổng hợp các phiên bị `☹️` ở `/odoo/livechat` và câu hỏi khách hỏi nhiều nhất để BTC bổ sung thông tin lên `/event`.
4. **Nhắc lịch trước giờ diễn ra & Tra cứu nhanh tại quầy:** Soạn nháp tin nhắc lịch cho `Người đăng ký` (duyệt trước khi gửi) và giúp nhân viên tìm nhanh vé khách hàng bằng một câu gõ.

---

## 3. Nguyên tắc kiểm soát & An toàn dữ liệu
1. **Không bịa số liệu:** Mọi thông tin vé, ngày giờ, số người đăng ký đều lấy trực tiếp từ database Odoo.
2. **Không tạo Lead rác:** Chỉ tự động đẩy vào cột `Mới` của `CRM` khi khách đã cung cấp **Tên thật + (Email hoặc SĐT)** và có nhu cầu rõ ràng.
3. **Con người duyệt trước khi gửi hàng loạt:** AI chỉ *soạn nháp* tin khuyến mãi, **nhân viên bấm xác nhận** mới gửi cho khách.
4. **Dự phòng khi AI lỗi:** Nếu AI API chậm hoặc lỗi, cuộc trò chuyện tự chuyển về nhân viên xử lý bình thường qua `Trò chuyện trực tiếp`.
