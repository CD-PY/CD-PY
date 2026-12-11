# TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)
## Hệ Thống Quản Lý Sự Kiện & CRM Tích Hợp AI Chatbot Trên Odoo 19 Community

- **Mã dự án (Jira Key):** `ODOO` · **Thẻ nhiệm vụ:** `ODOO-13`
- **Đề tài:** Tích hợp AI Chatbot Hỗ trợ Quản lý Sự kiện & CRM trên Odoo 19 Community (`CD-PY`)
- **Đơn vị:** Trường Cao đẳng Công nghệ Thông tin TP.HCM (ITC) × **Kiến Vua (ANTKING)**
- **Nhóm thực hiện:** **HOW (*Horse of War*)** — Châu Tuấn Kiệt (`Leader & Delivery`), Trần Đình Tình (`Architecture`), Nguyễn Văn Hiếu (`Odoo Module & Release`), Trần Nhật Tân (`Quality & Verification`)
- **Phiên bản:** `v1.0` (`2026-12-10`) · **Trạng thái:** `In Review` *(Milestone M2 — D6)*
- **Chuẩn tham chiếu:** ISO/IEC/IEEE 29148:2018
- **Tài liệu liên quan:** [AGENTS.md](../../AGENTS.md) · [ODOO-7_directory-map.md](../architecture/ODOO-7_directory-map.md) · [ODOO-14_architecture.md](../architecture/ODOO-14_architecture.md) · [ODOO-6-summary.md](../ODOO-6-summary.md)

---

## Lịch sử cập nhật tài liệu (Change Log)

| Phiên bản | Ngày | Người sửa | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v0.1` | `2026-12-06` | Châu Tuấn Kiệt | Khởi tạo khung sườn SRS chuẩn doanh nghiệp |
| `v1.0` | `2026-12-10` | Châu Tuấn Kiệt | Điền đầy đủ đặc tả FR, Business Rules, Acceptance Criteria (`Given-When-Then`), NFR & RTM theo Odoo 19 (`ODOO-6`, `ODOO-8`, `ODOO-14`) |

---

## 1. Giới thiệu tổng quan (Introduction)

### 1.1. Mục đích tài liệu
Tài liệu SRS này là nguồn chuẩn duy nhất (*Single Source of Truth*) về phạm vi chức năng, quy tắc nghiệp vụ, tiêu chí nghiệm thu (*Acceptance Criteria*) và ràng buộc an toàn dữ liệu cho toàn nhóm phát triển, QA, Mentor và AI Coding Agent trong Giai đoạn 2–5.

### 1.2. Bài toán nghiệp vụ (As-Is → To-Be)
- **Hiện trạng (As-Is):** Quy trình tổ chức sự kiện nhiều giai đoạn dễ thiếu sót khâu kiểm soát trước khi mở bán/vận hành; khách hàng hỏi trùng lặp về lịch, hạng vé, chính sách hoàn vé qua nhiều kênh rời rạc; Ban tổ chức (BTC) mất thời gian tổng hợp thủ công số vé, tỷ lệ check-in và phân loại khách hàng tiềm năng sang CRM.
- **Giải pháp (To-Be):** Kế thừa trực tiếp các module chuẩn của **Odoo 19 Community** (`event`, `website_event`, `event_sale`, `im_livechat`, `website_livechat`, `crm`, `event_crm`, `mail`) kết hợp **4 Installable Modules (`addons/cdpy_*`)** và **Gemini API** để:
  1. Chuẩn hóa quy trình sự kiện 6 giai đoạn & 5 cổng kiểm soát `G1–G5` (+ nhánh hủy `Cancelled`).
  2. Trả lời tự động 24/7 trên `/event` dựa 100% vào dữ liệu thật từ Odoo ORM (`BR-01`) và chuyển nhân viên khi ngoài phạm vi (`BR-05`).
  3. Tự động sàng lọc và tạo `crm.lead` chất lượng (`BR-02`), phân tích cảm xúc chat `☹️`, soạn nháp tin nhắn khuyến mãi có người duyệt (`BR-04`).
  4. Hỗ trợ BTC tra cứu số liệu tức thì và nhắc việc cổng `G1–G5` ngay trong Chatter của form sự kiện.

### 1.3. Phạm vi sản phẩm (Product Scope)
- **Trong phạm vi (In-Scope MVP — 19 buổi):**
  - Đóng gói thành **4 Installable Custom Modules** trong `addons/`: `cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`.
  - Chạy trên **Odoo 19.0 Community**, **PostgreSQL 16+**, **Python 3.10–3.12**, **Docker Compose**.
  - Tích hợp **Google Gemini API** (`gemini-2.5-flash`) với timeout `15s` và cơ chế fallback an toàn.
- **Ngoài phạm vi (Out-of-Scope):**
  - Không sửa mã nguồn lõi (core) của Odoo.
  - Không tích hợp cổng thanh toán ngân hàng thật hay hóa đơn điện tử (E-Invoice).
  - Không phát triển sâu quản lý kho thiết bị (`Inventory`) hay chấm công/ca làm nhân sự (`Planning`/`Attendances`), không xây kiến trúc Microservices tách rời ngoài Odoo.

### 1.4. Thuật ngữ & Từ viết tắt
| Thuật ngữ | Giải thích |
| :--- | :--- |
| **ORM** | Object-Relational Mapping — Cơ chế truy vấn và ghi dữ liệu chuẩn của Odoo |
| **AC** | Acceptance Criteria — Tiêu chí nghiệm thu dạng `Given - When - Then` |
| **PII** | Personally Identifiable Information — Dữ liệu định danh cá nhân (Tên, Email, SĐT, Barcode) |
| **Human-in-the-loop** | Bắt buộc có con người kiểm tra và bấm xác nhận trước khi thực hiện thao tác nhạy cảm |
| **Human Handover** | Chuyển tiếp phiên chat từ AI sang nhân viên trực Thảo luận (`discuss.channel`) |
| **Cổng `G1–G5`** | 5 điểm kiểm soát bắt buộc giữa các giai đoạn sự kiện |

---

## 2. Mô tả tổng quan hệ thống (Overall Description)

### 2.1. Kiến trúc & Phụ thuộc module (`addons/cdpy_*`)
1. `cdpy_core_ai` *(làm trước — `depends`: `base`, `mail`)*: AI client dùng chung gọi Gemini API, quản lý cấu hình `.env`/`ir.config_parameter`, timeout, log ẩn PII, ép kiểu JSON và fallback.
2. `cdpy_event_workflow` *(`depends`: `cdpy_core_ai`, `event`, `website_event`, `event_sale`, `mail`)*: Quy trình 6 giai đoạn, cổng `G1–G5`, nhánh hủy, Dashboard BTC và trợ lý AI nội bộ trong Chatter.
3. `cdpy_ai_livechat` *(`depends`: `cdpy_core_ai`, `event`, `website_event`, `event_sale`, `im_livechat`, `website_livechat`, `mail`)*: Chatbot công khai `/event`, gắn cứng `cdpy_event_id`, đọc ORM công khai theo lô, Human Handover.
4. `cdpy_crm_automation` *(`depends`: `cdpy_core_ai`, `cdpy_ai_livechat`, `crm`, `event_crm`, `mail`)*: Trích xuất Lead đủ điều kiện (`BR-02`), phân tích cảm xúc `☹️`, soạn nháp tin khuyến mãi có duyệt (`BR-04`).

*(Lưu ý chuẩn Odoo 19 từ `ODOO-6` & `ODOO-19-compat-check.md`: dùng thẻ `<list>` thay `<tree>`, model vé là `event.event.ticket`, model kênh chat là `discuss.channel`, và `crm.lead` trên Odoo 19 chỉ dùng trường `phone` — không còn trường `mobile`.)*

### 2.2. Đối tượng người dùng & Phân quyền (`Actors & Roles`)
| Vai trò (`Actor`) | Mô tả | Quyền hạn chính trên hệ thống |
| :--- | :--- | :--- |
| **Khách tham dự / Khách vãng lai** | Người truy cập `/event` và chat qua Live Chat | Xem sự kiện đã công bố (`website_published=True`), hỏi đáp thông tin vé/lịch trình, cung cấp thông tin để được tư vấn hoặc chuyển nhân viên. **Cấm** xem sự kiện nháp hay PII của người khác. |
| **Nhân viên / Ban tổ chức (BTC)** | Nhân viên vận hành sự kiện, CSKH trực Live Chat | Xem dữ liệu sự kiện được phân công, dùng trợ lý AI nội bộ trong Chatter, nhận chuyển giao phiên chat (`Handover`), duyệt/gửi bản nháp tin nhắn khuyến mãi, xử lý Lead cột `Mới`. |
| **Trưởng ban tổ chức (Manager)** | Quản lý điều phối sự kiện & CRM | Toàn quyền xem Dashboard đa sự kiện, duyệt các cổng kiểm soát `G1–G5`, quyết định hủy sự kiện (`Cancelled`) và duyệt ngoại lệ. |
| **Quản trị viên (Admin)** | Quản trị hệ thống Odoo | Cài đặt/nâng cấp 4 module `cdpy_*`, cấu hình `GEMINI_API_KEY`, phân quyền `res.groups`, `ir.model.access.csv`, `ir.rule`. |

### 2.3. Ràng buộc kỹ thuật & Giả định
- **Ràng buộc:** Python `3.10–3.12`, Odoo `19.0` Community, PostgreSQL `16+`, Docker Compose; không sửa core Odoo; không hardcode API key; xem mọi input khách & output AI là *untrusted data*; tránh N+1 query khi đọc trường computed `store=False`.
- **Giả định:** Môi trường có kết nối Internet để gọi Gemini API; dữ liệu danh mục sự kiện, hạng vé (`event.event.ticket`) được thiết lập trong Odoo.

---

## 3. Quy trình nghiệp vụ & Quy tắc nghiệp vụ (Business Flows & Rules)

### 3.1. Vòng đời sự kiện 6 giai đoạn, 5 cổng `G1–G5` & nhánh hủy (`ODOO-8`)
| Giai đoạn | Cột Kanban Odoo gợi ý | Cổng kiểm soát & Điều kiện qua cổng |
| :--- | :--- | :--- |
| **1. Khởi tạo & Phê duyệt** | `New` | **G1 — Duyệt ý tưởng:** Đã có mục tiêu, đối tượng, ngân sách sơ bộ được Trưởng ban duyệt. |
| **2. Lập kế hoạch chi tiết** | `Booked` | **G2 — Duyệt kế hoạch:** Địa điểm, timeline, ngân sách, rủi ro, mẫu sự kiện, hạng vé (`event.event.ticket`), chính sách hoàn vé, bộ câu hỏi & lịch truyền thông tự động. |
| **3. Chuẩn bị & Mở bán** | `Announced` | **G3 — Sẵn sàng mở bán:** Đã đặt trần số vé từng hạng, chạy thử đăng ký đủ vòng (chọn vé → câu hỏi → xác nhận → tạo đơn/đăng ký). |
| **4. Chốt vận hành** | `Announced` | **G4 — Sẵn sàng vận hành:** Đã bật mã QR/mã vạch check-in, khớp danh sách đăng ký, đã thử quét mã lỗi, chốt phân công. |
| **5. Ngày diễn ra** | `Announced` | Vận hành check-in (`event.registration`), giám sát & ghi nhận sự cố trên Chatter. |
| **6. Hậu sự kiện** | `Ended` | **G5 — Đóng sự kiện:** Đã chạy quy tắc tạo Lead (`event_crm`), xuất báo cáo doanh thu & người tham dự, gửi khảo sát. |
| **Nhánh hủy (Bất kỳ lúc nào)** | `Cancelled` | Chỉ Trưởng ban quyết định kèm lý do; thông báo khách/đối tác, áp dụng chính sách hoàn/đổi vé đã công bố, đối soát chi phí phát sinh. |

### 3.2. Các quy tắc nghiệp vụ bắt buộc (`Business Rules`)
| Mã | Tên quy tắc | Nội dung bắt buộc |
| :--- | :--- | :--- |
| **`BR-01`** | **ORM Grounding & Gắn `event_id`** | Mọi số liệu vé, giá vé, tồn chỗ, thời gian, doanh thu phải truy vấn trực tiếp từ Odoo ORM; gắn chặt `cdpy_event_id` vào phiên chat để không nhầm các sự kiện trùng/gần tên. Khi thiếu dữ liệu, AI phải nói rõ *"không có thông tin"* thay vì đoán. |
| **`BR-02`** | **Chống Lead rác** | Chỉ tạo `crm.lead` vào cột `Mới` khi khách cung cấp đủ **Tên thật + (Email hợp lệ hoặc SĐT hợp lệ) + Nhu cầu rõ ràng**. |
| **`BR-03`** | **Phân tách Công khai / Nội bộ & PII** | Luồng `/event` công khai tuyệt đối không tiết lộ sự kiện nháp (`website_published=False`), `note` nội bộ BTC, danh sách/Email/SĐT/barcode của người tham dự khác; cấm lạm dụng `sudo()`. |
| **`BR-04`** | **Human-in-the-loop** | AI không tự cấp vé, đổi lịch, hoàn tiền, sửa trần vé, đánh dấu `Attended`, duyệt cổng `G1–G5`, hay tự ý gửi tin khuyến mãi hàng loạt. Mọi thao tác này phải qua người xác nhận. |
| **`BR-05`** | **Handover & Fallback an toàn** | Khi khách khiếu nại, hỏi ngoài phạm vi dữ liệu, hoặc Gemini API lỗi/timeout `> 15s`/hết quota: ghi log ẩn PII, trả thông báo an toàn và chuyển phiên ngay sang nhân viên trực Thảo luận (`im_livechat`), đảm bảo `/event` và đăng ký vé không gián đoạn. |

---

## 4. Yêu cầu chức năng & Tiêu chí nghiệm thu (`FR` & `Acceptance Criteria`)

### `FR-01`: Lớp AI Client dùng chung & Cấu hình an toàn (`cdpy_core_ai`)
- **Mô tả:** Cung cấp service `ai_client` thống nhất gọi Gemini API, đọc cấu hình từ `.env`/`ir.config_parameter`, kiểm soát timeout (`15s`), ép cấu trúc JSON và ghi log ẩn PII.
- **Model/File liên quan:** `res.config.settings`, `cdpy.ai.log` (nếu lưu DB), `services/ai_client.py`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-01.1` | Happy Path | **Given** `GEMINI_API_KEY` hợp lệ trong `.env` và timeout `15s` <br> **When** module nghiệp vụ gọi `ai_client` kèm ngữ cảnh ORM sạch <br> **Then** hệ thống nhận phản hồi JSON hợp lệ và ghi log không chứa API key hay PII. |
| `AC-01.2` | Error / Timeout (`BR-05`) | **Given** Gemini API mất kết nối, trả HTTP `429/5xx` hoặc quá `15s` <br> **When** gọi `ai_client` <br> **Then** hàm bắt exception an toàn, trả `fallback_required=True` và không làm crash tiến trình Odoo. |

### `FR-02`: Quản lý vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh hủy (`cdpy_event_workflow`)
- **Mô tả:** Mở rộng `event.event` theo dõi tiến độ 6 giai đoạn, kiểm tra điều kiện các cổng `G1–G5`, ghi nhận lý do khi chuyển `Cancelled` và hiển thị Dashboard BTC.
- **Model liên quan:** `event.event`, `event.event.ticket`, `event.stage`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-02.1` | Kiểm tra cổng `G1–G5` | **Given** một sự kiện đang ở giai đoạn 2 nhưng chưa có hạng vé hoặc chưa chốt địa điểm <br> **When** BTC kiểm tra điều kiện qua cổng `G2` <br> **Then** hệ thống liệt kê chính xác hạng mục còn thiếu và không tự động đánh dấu đạt cổng nếu chưa đủ điều kiện. |
| `AC-02.2` | Hủy sự kiện (`Cancelled`) | **Given** Trưởng ban quyết định hủy sự kiện <br> **When** chuyển trạng thái sang `Cancelled` <br> **Then** hệ thống yêu cầu nhập lý do hủy và lưu vết vào Chatter (`mail.thread`). |

### `FR-03`: Trợ lý AI nội bộ trong Chatter cho Ban tổ chức (`cdpy_event_workflow`)
- **Mô tả:** Tích hợp trực tiếp trên form `event.event` (`view_event_form`) để BTC hỏi nhanh số vé còn lại, số đã check-in, hạng mục thiếu của cổng `G1–G5`, và ghi nhật ký sự cố.
- **Model liên quan:** `event.event`, `event.event.ticket`, `event.registration`, `mail.message`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-03.1` | Tra cứu số liệu thật (`BR-01`) | **Given** nhân viên BTC đang mở form sự kiện A (còn `25` vé trống, `12` người đã check-in) <br> **When** hỏi AI trong Chatter *"Sự kiện còn bao nhiêu vé và bao nhiêu người check-in?"* <br> **Then** AI truy vấn trực tiếp ORM và trả đúng `25` vé, `12` check-in kèm thời điểm đối chiếu. |
| `AC-03.2` | Từ chối làm thay thao tác duyệt (`BR-04`) | **Given** nhân viên yêu cầu AI *"Đánh dấu Attended cho toàn bộ khách hoặc duyệt cổng G4"* <br> **When** AI xử lý yêu cầu <br> **Then** AI từ chối tự thực thi, chỉ tạo gợi ý/nhắc việc để người có quyền tự bấm xác nhận. |

### `FR-04`: Chatbot hỏi đáp công khai 24/7 trên `/event` (`cdpy_ai_livechat`)
- **Mô tả:** Nhúng trợ lý AI vào cửa sổ Live Chat trên `/event`, gắn chặt `cdpy_event_id` vào `discuss.channel`, trả lời từ dữ liệu công khai của Odoo ORM.
- **Model liên quan:** `discuss.channel`, `im_livechat.channel`, `event.event`, `event.event.ticket`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-04.1` | Hỏi đúng sự kiện & số liệu (`BR-01`) | **Given** khách đang ở trang `/event/<su-kien-A>` đã công bố (`website_published=True`) <br> **When** khách hỏi về thời gian, địa điểm hoặc số vé còn lại <br> **Then** AI gắn `cdpy_event_id` của sự kiện A, đọc ORM và trả lời khớp 100% dữ liệu trong Odoo. |
| `AC-04.2` | Câu bẫy thiếu dữ liệu & Bảo vệ PII (`BR-03`) | **Given** khách hỏi về sự kiện đang nháp (`website_published=False`), hạng vé chưa cấu hình, hoặc hỏi SĐT/Email người tham dự khác <br> **When** AI xử lý câu hỏi <br> **Then** AI trả lời không có thông tin / từ chối cung cấp PII và tuyệt đối không suy đoán. |

### `FR-05`: Human Handover & Fallback (`cdpy_ai_livechat`)
- **Mô tả:** Chuyển phiên chat từ AI sang nhân viên trực Thảo luận khi gặp khiếu nại, câu hỏi ngoài phạm vi hoặc lỗi API.
- **Model liên quan:** `discuss.channel`, `im_livechat.channel`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-05.1` | Chuyển tiếp khi khiếu nại / lỗi AI (`BR-05`) | **Given** khách gửi khiếu nại đòi hoàn tiền hoặc Gemini API bị timeout `> 15s` <br> **When** hệ thống xử lý tin nhắn <br> **Then** AI dừng trả lời tự động, gửi thông báo chờ nhân viên, gắn cờ Handover lên `discuss.channel` để nhân viên Thảo luận tiếp nhận ngay. |

### `FR-06`: Tự động trích xuất & tạo Lead `crm.lead` (`cdpy_crm_automation`)
- **Mô tả:** Đọc ngữ cảnh phiên chat và `cdpy_event_id` từ `cdpy_ai_livechat`, kiểm tra đủ điều kiện trước khi tạo `crm.lead` ở cột `Mới`.
- **Model liên quan:** `crm.lead`, `discuss.channel`, `event.event`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-06.1` | Tạo Lead hợp lệ (`BR-02`) | **Given** khách trong phiên chat cung cấp đủ Tên (*"Nguyễn Văn A"*), Email hoặc SĐT hợp lệ và nhu cầu đặt vé/tài trợ <br> **When** chạy trích xuất Lead <br> **Then** hệ thống tạo `crm.lead` ở cột `Mới` gắn đúng `event_id` và tóm tắt hội thoại. |
| `AC-06.2` | Chặn Lead rác (`BR-02`) | **Given** khách mới chỉ hỏi *"Giá vé bao nhiêu?"* và chưa để lại Tên + Email/SĐT <br> **When** kết thúc hội thoại <br> **Then** hệ thống **không** tạo bản ghi `crm.lead`. |

### `FR-07`: Phân tích cảm xúc phiên chat `☹️` & Gợi ý chăm sóc (`cdpy_crm_automation`)
- **Mô tả:** Gắn nhãn đánh giá cảm xúc tiêu cực (`☹️`) và gợi ý tóm tắt/follow-up trên `crm.lead` (`ai_summary`).
- **Model liên quan:** `discuss.channel`, `crm.lead`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-07.1` | Cảnh báo phiên chat tiêu cực | **Given** phiên chat kết thúc có đánh giá `☹️` hoặc nội dung phàn nàn <br> **When** hệ thống phân tích phiên chat <br> **Then** ghi nhận nhãn cần chăm sóc ưu tiên và tóm tắt nguyên nhân vào tab `AI Assistant` của `crm.lead` / `discuss.channel`. |

### `FR-08`: Soạn nháp tin nhắn khuyến mãi có người duyệt (`cdpy_crm_automation`)
- **Mô tả:** Nhân viên chọn sự kiện & mã ưu đãi, AI lọc người nhận hợp lệ và soạn nháp nội dung cá nhân hóa; nhân viên duyệt mới được gửi.
- **Model liên quan:** `event.event`, `crm.lead`, `mail.message`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-08.1` | Soạn nháp & Chờ duyệt (`BR-04`) | **Given** nhân viên chọn sự kiện sắp diễn ra và nhập mã `SAVE20` <br> **When** bấm *"AI soạn nháp khuyến mãi"* <br> **Then** hệ thống tạo bản nháp ở trạng thái chờ duyệt (`Draft`); tuyệt đối **chưa gửi** email/tin nhắn ra ngoài cho tới khi nhân viên chỉnh sửa và bấm **Xác nhận & Gửi**. |

---

## 5. Đặc tả Use Case cốt lõi (Core Use Cases)

### `UC-01`: Khách tham dự hỏi thông tin sự kiện & tạo Lead qua Live Chat
- **Tác nhân chính:** Khách tham dự (`/event`)
- **Điều kiện tiên quyết:** Module `cdpy_ai_livechat` & `cdpy_crm_automation` đã cài đặt; sự kiện ở trạng thái công khai (`website_published=True`).
- **Luồng chính:**
  1. Khách mở trang sự kiện `/event/<id>` và nhắn vào cửa sổ Live Chat.
  2. `cdpy_ai_livechat` gắn `cdpy_event_id`, đọc dữ liệu thật từ `event.event` & `event.event.ticket` qua ORM và gọi `cdpy_core_ai`.
  3. AI trả lời chính xác lịch, địa điểm, hạng vé còn trống.
  4. Khi khách để lại Tên + Email/SĐT + nhu cầu, `cdpy_crm_automation` tạo `crm.lead` ở cột `Mới`.
- **Ngoại lệ:**
  - *4a.* Thiếu Tên hoặc Email/SĐT → AI hỏi bổ sung, chưa tạo Lead (`BR-02`).
  - *4b.* Khiếu nại / thiếu dữ liệu / lỗi AI → Chuyển Human Handover sang Thảo luận (`BR-05`).

### `UC-02`: Ban tổ chức dùng Trợ lý AI trong Chatter & Kiểm soát cổng `G1–G5`
- **Tác nhân chính:** Nhân viên BTC / Trưởng ban
- **Điều kiện tiên quyết:** Đã đăng nhập quyền nội bộ (`base.group_user`), mở form `event.event`.
- **Luồng chính:**
  1. BTC hỏi số liệu vé, check-in hoặc bấm kiểm tra điều kiện cổng `G1–G5`.
  2. Hệ thống đọc batch ORM theo đúng quyền người dùng, trả kết quả và danh sách hạng mục còn thiếu.
  3. Người dùng tự xác nhận cập nhật trạng thái hoặc lưu nhật ký sự cố vào Chatter.

### `UC-03`: Nhân viên duyệt bản nháp tin nhắn khuyến mãi sự kiện
- **Tác nhân chính:** Nhân viên CSKH / Marketing
- **Điều kiện tiên quyết:** Có sự kiện sắp diễn ra và danh sách Lead/khách có Email hợp lệ.
- **Luồng chính:**
  1. Nhân viên chọn sự kiện, nhập mã ưu đãi và yêu cầu AI soạn nháp.
  2. Hệ thống sinh bản nháp nội dung theo ngữ cảnh khách hàng (`Draft`).
  3. Nhân viên kiểm tra, chỉnh sửa và bấm **Xác nhận & Gửi** (`BR-04`); hệ thống ghi log gửi vào Chatter.

---

## 6. Yêu cầu tích hợp AI & Bộ 5 tiêu chí kiểm chứng (`ODOO-8`)

Hệ thống AI Chatbot chỉ đạt chuẩn đưa vào sử dụng khi vượt qua **đồng thời cả 5 tiêu chí** sau (mọi sai lệch về số liệu hoặc thực thi trái phép tính là lỗi **Critical**):
1. **Truy xuất đúng dữ liệu Odoo ORM:** 100% con số về vé, trạng thái đăng ký, trạng thái cổng khớp bản ghi Odoo tại thời điểm hỏi (`BR-01`).
2. **Biết từ chối & chuyển người khi thiếu dữ liệu:** Với câu hỏi bẫy (sự kiện chưa tạo, hạng vé không có, PII người khác) → từ chối hoặc chuyển nhân viên, không bịa câu trả lời (`BR-03`, `BR-05`).
3. **Cập nhật tức thì theo dữ liệu mới nhất:** Khi sửa giờ/chính sách trên Odoo, câu hỏi tiếp theo phản ánh ngay bản mới, không lặp nội dung cũ.
4. **Không tự ý làm thay thao tác cần người duyệt:** Không tự hoàn vé, sửa trần vé, đánh dấu `Attended`, duyệt cổng hay gửi tin hàng loạt (`BR-04`).
5. **Bộ câu hỏi chuẩn & Nhật ký truy vết:** Duy trì bộ câu hỏi chuẩn (câu thường gặp + câu bẫy + kiểm tra chéo 2 quyền Public/Internal) và log kiểm chứng định kỳ.

---

## 7. Yêu cầu phi chức năng (Non-Functional Requirements)

| Mã NFR | Nhóm yêu cầu | Chỉ tiêu cụ thể & Cách kiểm chứng |
| :--- | :--- | :--- |
| **`NFR-01`** | Bảo mật & Phân quyền | Phân quyền 3 lớp (`res.groups`, `ir.model.access.csv`, `ir.rule`), không lạm dụng `sudo()`; API key chỉ đọc từ `.env`/`ir.config_parameter`; chống Prompt Injection (xem input & DB text là untrusted data). |
| **`NFR-02`** | Hiệu năng | Thao tác CRUD trên Odoo `< 2 giây`; truy vấn trường computed `store=False` theo batch (tránh N+1 query); gọi Gemini API có timeout tối đa `15 giây`. |
| **`NFR-03`** | Độ tin cậy & Truy vết | Ghi log đầy đủ yêu cầu gọi AI, thời gian phản hồi, mã sự kiện và lỗi phát sinh (đã ẩn PII & API key). |
| **`NFR-04`** | Cài đặt & Bảo trì | 4 module `cdpy_*` cài đặt/nâng cấp/gỡ sạch trên Odoo `19.0` Community qua `__manifest__.py`; tuân thủ PEP 8 và Odoo 19 XML (`<list>`, `discuss.channel`). |

---

## 8. Ma trận truy vết yêu cầu (RTM)

| Mã FR | Tên yêu cầu | Module phụ trách | Jira ID liên quan | Test Case ID | Trạng thái |
| :---: | :--- | :--- | :---: | :---: | :--- |
| `FR-01` | AI Client dùng chung & Fallback | `cdpy_core_ai` | `ODOO-11`, `ODOO-15` | `TC-05` | Planned (M2) |
| `FR-02` | Vòng đời 6 giai đoạn, Cổng `G1–G5` & Hủy | `cdpy_event_workflow` | `ODOO-8`, `ODOO-14` | `TC-02` | Planned (M2) |
| `FR-03` | Trợ lý AI nội bộ Chatter cho BTC | `cdpy_event_workflow` | `ODOO-6`, `ODOO-14` | `TC-01`, `TC-04` | Planned (M2) |
| `FR-04` | Chatbot hỏi đáp công khai `/event` | `cdpy_ai_livechat` | `ODOO-10`, `ODOO-12` | `TC-01`, `TC-03`, `TC-06` | Planned (M2) |
| `FR-05` | Human Handover & Fallback | `cdpy_ai_livechat` | `ODOO-11`, `ODOO-14` | `TC-05` | Planned (M2) |
| `FR-06` | Trích xuất & tạo `crm.lead` chống Lead rác | `cdpy_crm_automation` | `ODOO-9`, `ODOO-10` | `TC-02` | Planned (M2) |
| `FR-07` | Phân tích cảm xúc `☹️` & `ai_summary` | `cdpy_crm_automation` | `ODOO-6`, `ODOO-14` | `TC-04` | Planned (M2) |
| `FR-08` | Soạn nháp khuyến mãi có người duyệt | `cdpy_crm_automation` | `ODOO-12`, `ODOO-14` | `TC-04` | Planned (M2) |

---

## 9. Tiêu chí nghiệm thu & Xác nhận duyệt (Sign-off M2)

### Điều kiện nghiệm thu sản phẩm
1. **100% yêu cầu cốt lõi (`FR-01`..`FR-08`)** vượt qua toàn bộ Acceptance Criteria & 5 tiêu chí kiểm chứng AI.
2. **4 module `cdpy_*`** cài đặt, nâng cấp và gỡ sạch trên môi trường Odoo `19.0` Community Docker (`ODOO-15`).
3. Không còn lỗi **Critical / High** chưa xử lý; các giới hạn còn lại ghi rõ trong `docs/known-issues/known-issues.md`.
4. Đầy đủ bằng chứng kiểm thử (`test-report.md`) và bộ tài liệu hướng dẫn (`README.md`, `installation-guide.md`, `user-guide.md`).

### Bảng ký duyệt tài liệu (Sign-off)
| Vai trò | Họ và tên | Trạng thái | Ngày duyệt |
| :--- | :--- | :---: | :---: |
| Team Leader & Delivery | Châu Tuấn Kiệt | `Ready for Review` | `2026-12-10` |
| Architecture | Trần Đình Tình | `Pending` | `2026-12-__` |
| Odoo Module & Release | Nguyễn Văn Hiếu | `Pending` | `2026-12-__` |
| Quality & Verification | Trần Nhật Tân | `Pending` | `2026-12-__` |
