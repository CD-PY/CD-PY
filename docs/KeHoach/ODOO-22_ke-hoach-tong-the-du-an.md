# ODOO-22: Kế Hoạch Tổng Thể Dự Án, Phạm Vi Chức Năng (Scope List) & Lộ Trình Triển Khai

- **Dự án:** Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 19 Community (`CD-PY`)
- **Mã dự án Jira:** `ODOO` · **Nhóm thực hiện:** **HOW (*Horse of War*)**
- **Nền tảng kỹ thuật:** Odoo `19.0` Community · PostgreSQL `16` · Docker Compose · **Google Gemini API (`gemini-2.5-flash`)**
- **Người lập kế hoạch tổng & danh mục chức năng:** Châu Tuấn Kiệt *(Team Leader & Delivery)*
- **Người bổ sung Tiêu chí nghiệm thu (Acceptance Criteria & QA Sign-off):** Trần Nhật Tân *(Quality & Verification)*
- **Ngày lập:** `16/12/2026` · **Trạng thái:** Đã chốt phạm vi & kế hoạch Sprint — Chờ Tân hoàn thiện Mục 5 (Tiêu chí nghiệm thu)
- **Tài liệu liên quan:** [SRS.md](../requirements/SRS.md) · [ODOO-14_architecture.md](../architecture/ODOO-14_architecture.md) · [database-schema.md](../architecture/database-schema.md) · [rbac-security.md](../architecture/rbac-security.md) · [test-plan.md](../testing/test-plan.md)

---

## 1. Mục tiêu & Năng lực thực hiện của nhóm (Team Capacity)

Kế hoạch này tổng hợp toàn bộ **phạm vi chức năng chính của sản phẩm (`Scope List`)**, **phân loại kế thừa Odoo 19 vs thiết kế mới**, **lộ trình 5 giai đoạn / 3 Sprint** khớp 1-1 với **SRS V2.0**, **Master Plan Excel** và **Jira Board (`ODOO`)**.

### 1.1. Chốt quỹ giờ thực tế của nhóm (4/4 thành viên đã xác nhận)

| STT | Thành viên | Vai trò chính | Cam kết / tuần | Quỹ giờ (4 tuần S1–S3) | Giờ giao (S1–S3) | Dự phòng | Lịch làm việc chính |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | **Châu Tuấn Kiệt** | Team Leader & Delivery *(SRS, Live Chat, Demo)* | `10h` | `40h` | `30h` | `10h` | Tối T2–T6 & cuối tuần |
| 2 | **Trần Đình Tình** | Architecture *(`cdpy_core_ai`, Workflow, AI Guardrails)* | `10h` | `40h` | `38h` | `2h` | Chiều tối T2–T6 *(bận T7–CN)* |
| 3 | **Nguyễn Văn Hiếu** | Odoo Module, Deployment & Release *(CRM, Docker, CI/CD)* | `10h` | `40h` | `30h` | `10h` | Chiều T7, CN, trưa T2 |
| 4 | **Trần Nhật Tân** | Quality & Verification *(QA, Test Case, Docs, DB)* | `10h` | `40h` | `28h` | `12h` | Sáng T2, T3, T7, CN |
| | **Tổng toàn nhóm** | **4 thành viên** | **`40h/tuần`** | **`160h`** | **`126h`** | **`34h` (~21%)** | **Không ai vượt 10h/tuần ở bất kỳ Sprint nào** |

---

## 2. Phạm vi sản phẩm & Danh mục các chức năng chính (`Scope List`)

Tổng cộng **22 hạng mục**, gồm **19 `In Scope`** (**7** Kế thừa có sẵn từ Odoo 19 Core · **6** Kế thừa & Mở rộng `_inherit` · **6** Thiết kế mới `Custom`) và **3 `Out of Scope`**:

| STT | Functional Group (Nhóm chức năng) | Feature (Chức năng cụ thể) | Mô tả ngắn gọn & Kết quả mong đợi | Nguồn gốc | Scope | Priority | MVP (M3) | Module / Jira |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | **0. Nền tảng Odoo 19 Core** | Đăng nhập, Đăng ký, Quên mật khẩu & Quản lý tài khoản nền | Tái sử dụng `base`, `auth_signup`: xác thực cho cả 4 tác nhân và quản trị người dùng/nhóm quyền nền (`res.users`, `res.groups`: Public, Portal, Event, Sales, System). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` | `base`, `auth_signup` |
| 2 | **0. Nền tảng Odoo 19 Core** | Quản lý Sự kiện, Mẫu sự kiện, Hạng vé & Câu hỏi đăng ký | Tái sử dụng `event`, `event_product`: tạo/cấu hình `event.event`, mẫu `event.type`, hạng vé/trần số chỗ/giá vé (`event.event.ticket`, trường `price` từ `event_product`) và `event.question`. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` | `event`, `event_product` |
| 3 | **0. Nền tảng Odoo 19 Core** | Cổng Website `/event`, Đăng ký vé trực tuyến & Check-in QR | Tái sử dụng `website`, `website_event`, `event`: công bố trang `/event` (`website_published`), xem lịch/địa điểm, đăng ký vé (`event.registration`), sinh mã QR & quét check-in (`Attended`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` | `website`, `website_event`, `event` |
| 4 | **0. Nền tảng Odoo 19 Core** | Truyền thông & Email tự động sự kiện | Tái sử dụng tab Communication (`event.mail`, `mail`): gửi email xác nhận kèm mã QR, nhắc lịch trước giờ diễn ra (Cổng `G2`) và gửi khảo sát hậu sự kiện (Cổng `G5`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `Medium` | `No` | `event`, `mail` |
| 5 | **0. Nền tảng Odoo 19 Core** | Khung Live Chat Website, Thảo luận & Chatter nội bộ | Tái sử dụng `im_livechat`, `website_livechat`, `mail`: widget chat `/event`, phiên `discuss.channel`, đánh giá chat, phân tuyến CSKH và Chatter/`mail.activity` nội bộ. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` | `im_livechat`, `website_livechat`, `mail` |
| 6 | **0. Nền tảng Odoo 19 Core** | Pipeline CRM Kanban & Tạo Lead từ người đăng ký sự kiện | Tái sử dụng `crm`, `event_crm`: bảng `crm.lead` 4 cột mặc định (`Mới → Đủ điều kiện → Đề xuất → Đạt`), gắn Tag/ưu tiên và quy tắc `event.lead.rule`. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` | `crm`, `event_crm` |
| 7 | **0. Nền tảng Odoo 19 Core** | Báo cáo Pivot/Graph, Xuất danh sách & Đơn bán vé (tùy chọn) | Tái sử dụng Pivot/Graph/Export Excel-CSV của `event` & `crm` (Cổng `G5`); tùy chọn `event_sale` tạo `sale.order` cho sự kiện bán vé thu phí (Cổng `G3`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `Medium` | `No` | `event`, `crm` *(tùy chọn `event_sale`)* |
| 8 | **1. Core AI & Guardrails** | `FR-01` — AI Client Adapter *(Google Gemini API duy nhất)* | Xây dựng điểm gọi tập trung `cdpy.ai.client` kết nối HTTPS ép JSON Schema tới **Google Gemini API (`gemini-2.5-flash`)** trong ngân sách timeout `≤ 15s`, cấu hình qua `res.config.settings`. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `cdpy_core_ai` (`ODOO-23` / `ODOO-28`) |
| 9 | **1. Core AI & Guardrails** | `FR-01` — Rate Limit theo phiên & Nhật ký AI (`cdpy.ai.log`) | Tạo model mới `cdpy.ai.log`: giới hạn lượt hỏi (`≤ 10 req/phiên/phút`), lọc/che API key & PII trước khi gửi/ghi log, lưu giữ 30 ngày chỉ Admin xem (`BR-03`). | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `cdpy_core_ai` (`ODOO-23` / `ODOO-28`) |
| 10 | **2. Event Workflow** | `FR-02` — Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh Hủy | Kế thừa mở rộng `event.event` kết hợp model mới `cdpy.event.gate`: kiểm soát 5 cổng `G1–G5`, chặn vượt cổng khi thiếu điều kiện và bắt buộc lý do qua Wizard khi hủy sự kiện. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-29`) |
| 11 | **2. Event Workflow** | `FR-03` — Trợ lý AI nội bộ trong Chatter & Dashboard BTC | Mở rộng form/Chatter `event.event`: đọc batch ORM (tránh N+1) để tóm tắt tiến độ bán vé, check-in và hạng mục thiếu của cổng `G1–G5` kèm mốc thời gian (`BR-01`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-30`) |
| 12 | **2. Event Workflow** | `FR-03` — Ghi nhận & theo dõi Nhật ký sự cố sự kiện | Thiết kế mới model `cdpy.event.incident` gắn vào sự kiện: lưu sự cố phân mức `low`/`medium`/`critical`, phân công xử lý và lưu vết vào Chatter. | Thiết kế mới (`Custom`) | `In Scope` | `Medium` | `No` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-29,30`) |
| 13 | **3. Public Live Chat** | `FR-04` — Chatbot hỏi đáp 24/7 trên trang `/event` | Kế thừa mở rộng `discuss.channel` & `im_livechat.channel`: gắn cứng `cdpy_event_id` vào phiên chat, chỉ đọc sự kiện `website_published=True`, trả đúng lịch, giá (`event_product`), `seats_available`, `is_sold_out` (`BR-01`, `BR-03`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_ai_livechat` (`ODOO-25` / `ODOO-31`) |
| 14 | **3. Public Live Chat** | `FR-05` — Human Handover & Fallback an toàn | Mở rộng luồng `discuss.channel` / `im_livechat`: khi khách khiếu nại, vượt Rate Limit hoặc Gemini API lỗi/timeout → trả câu an toàn, gắn cờ Handover chuyển CSKH (kể cả ngoài giờ) không gián đoạn `/event` (`BR-05`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_ai_livechat` (`ODOO-25` / `ODOO-33`) |
| 15 | **4. CRM Automation** | `FR-06` — Trích xuất & tạo `crm.lead` chống Lead rác | Kế thừa mở rộng `crm.lead`: chỉ tạo Lead cột `Mới` khi khách đủ **Tên + Email/SĐT** *(chỉ dùng trường `phone` theo Odoo 19, bỏ `mobile`)* + **Nhu cầu rõ**; chống trùng theo phiên chat (`BR-02`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_crm_automation` (`ODOO-26` / `ODOO-34`) |
| 16 | **4. CRM Automation** | `FR-07` — Phân tích cảm xúc tiêu cực `☹️` & `ai_summary` | Mở rộng `discuss.channel` & `crm.lead`: phát hiện phiên chat đánh giá tiêu cực, tự động tóm tắt nguyên nhân vào `ai_summary` trên `crm.lead` để CSKH ưu tiên xử lý. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `Medium` | `No` | `cdpy_crm_automation` (`ODOO-26` / `ODOO-35`) |
| 17 | **4. CRM Automation** | `FR-08` — Soạn nháp tin nhắn khuyến mãi có người duyệt | Thiết kế mới model `cdpy.crm.promo.draft` & Wizard duyệt: AI soạn bản nháp ưu đãi theo sự kiện/mã giảm giá; bắt buộc nhân viên xác nhận trước khi gửi (`BR-04`). | Thiết kế mới (`Custom`) | `In Scope` | `Medium` | `No` | `cdpy_crm_automation` (`ODOO-26` / `ODOO-35`) |
| 18 | **5. QA, Security & Release** | Phân quyền 3 lớp RBAC & Chống Prompt Injection | Thiết kế mới nhóm quyền `cdpy_*`, `ir.model.access.csv`, `ir.rule` cho 4 tác nhân (cấm lạm dụng `sudo()`) và bộ test tự động bẫy `BR-01..05`, Prompt Injection & Public/Portal. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `QA & Release` (`ODOO-27` / `ODOO-36..38`) |
| 19 | **5. QA, Security & Release** | Đóng gói 4 Installable Modules & Cài sạch Docker Odoo 19 | Cài đặt/nâng cấp/gỡ sạch 4 addon `cdpy_*` trên `odoo:19.0` + `postgres:16` với `0 ERROR/CRITICAL`; hoàn thiện `user-guide.md`, `installation-guide.md` & Demo bảo vệ. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `QA & Release` (`ODOO-27` / `ODOO-38..40`) |
| 20 | **6. Out of Scope** | Cổng thanh toán tự động VietQR / PayOS | Tích hợp thanh toán trực tuyến và đối soát giao dịch tự động *(Stretch Goals sau khóa học)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` | Ngoài phạm vi 19 buổi |
| 21 | **6. Out of Scope** | RAG tài liệu PDF / Slide đính kèm sự kiện | Dựng Vector Database đọc hiểu file PDF/brochure phức tạp *(Stretch Goals sau khóa học)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` | Ngoài phạm vi 19 buổi |
| 22 | **6. Out of Scope** | AI tự đổi/hoàn vé, sửa tồn kho hoặc gửi tin không duyệt | AI tự cấp vé, hoàn tiền, thay đổi tồn kho hoặc gửi tin hàng loạt không qua người xác nhận *(cấm tuyệt đối theo `BR-04`)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` | Ngoài phạm vi (`BR-04`) |

---

## 3. Các quy tắc nghiệp vụ cốt lõi (`BR-01..BR-05`)

Mọi tính năng mở rộng & thiết kế mới đều bắt buộc tuân thủ 5 quy tắc bất biến sau:

1. **`BR-01` — ORM Grounding & Gắn chặt `cdpy_event_id`:** Mọi số liệu vé, giá (`event_product`), tồn chỗ (`seats_available`, `is_sold_out`), thời gian, check-in phải truy vấn thật từ Odoo 19 ORM; cấm AI tự đoán.
2. **`BR-02` — Chống Lead rác:** Chỉ tạo `crm.lead` cột `Mới` khi khách cung cấp đủ **Tên thật + (Email hợp lệ hoặc SĐT hợp lệ qua trường `phone`) + Nhu cầu rõ ràng**; chống tạo trùng theo phiên chat.
3. **`BR-03` — Phân tách Công khai / Nội bộ & Bảo vệ PII:** Chatbot `/event` tuyệt đối không lộ sự kiện nháp (`website_published=False`), ghi chú nội bộ BTC hay Email/SĐT/QR của người tham dự khác; cấm lạm dụng `sudo()`.
4. **`BR-04` — Human-in-the-loop:** AI không tự cấp/hủy/hoàn vé, không tự sửa tồn chỗ, không tự duyệt cổng `G1–G5` và không tự gửi tin khuyến mãi hàng loạt khi chưa có nhân viên xác nhận.
5. **`BR-05` — Handover & Fallback an toàn:** Khi khách khiếu nại, vượt Rate Limit hoặc Gemini API lỗi (`401/403/429/5xx`, timeout `> 15s`, sai JSON schema, tắt AI) → trả thông báo an toàn và chuyển phiên sang CSKH, không làm gián đoạn `/event`.

---

## 4. Lộ trình triển khai 5 Giai đoạn & 3 Sprint (`Jira ODOO`)

### 4.1. Giai đoạn 1 & 2 — Khởi tạo, Phân tích & Thiết kế (`D1–D6` | `M1–M2` — Đã hoàn tất 21/21 thẻ)
- `ODOO-1..8` (GĐ 1 — Done): Khởi tạo Workspace, Jira, Git Flow 4 tầng, Docker Odoo 19 + PostgreSQL 16, chốt đề tài & 5 cổng `G1–G5`.
- `ODOO-9..22` (GĐ 2 — Done): Hoàn thiện bộ 11 tài liệu thiết kế, kiểm tra tương thích Odoo 19 (`ODOO-19-compat-check.md`), cài sạch 4 skeleton `cdpy_*`, hoàn thiện SRS V2.0 (7/7 hình + Scope List 22 hạng mục) và setup 5 Epics + 3 Sprint trên Jira.

### 4.2. Kế hoạch 3 Sprint triển khai (`GĐ 3–5` | `17/12/2026 – 13/01/2027`)

| Sprint | Thời gian | Quỹ giờ | Effort giao | Story Points | Mục tiêu Sprint & Kết quả Demo cuối Sprint |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **Sprint 1** | `17/12 – 30/12/2026` *(2 tuần)* | `80h` | `52h` | `23 SP` | Hoàn thiện `cdpy_core_ai` (Gemini API + Rate Limit), `cdpy_event_workflow` (`G1–G5`, Chatter), chatbot `/event` (`FR-04`) & dữ liệu `[DEMO]`. **Demo:** `ai_client` + Rate Limit, cổng `G1–G5`, AI Chatter (`UC-02`), chatbot trả lời ORM thật. |
| **Sprint 2** | `31/12/2026 – 06/01/2027` *(1 tuần)* | `40h` | `38h` | `18 SP` | Hoàn thiện Human Handover (`FR-05`), `cdpy_crm_automation` (`FR-06..08`: Lead dùng `phone`, cảm xúc `☹️`, nháp khuyến mãi có duyệt) & test tích hợp. **Demo (Milestone M3 — MVP):** Chạy thông suốt 3 luồng cốt lõi `UC-01`, `UC-02`, `UC-03`. |
| **Sprint 3** | `07/01 – 13/01/2027` *(1 tuần)* | `40h` | `36h` | `16 SP` | Test Prompt Injection/Fallback, rà soát RBAC 3 lớp, cài sạch Docker Odoo 19 từ đầu (`0 ERROR`), hoàn thiện tài liệu & Slide/Video Demo. **Demo (Milestone M5 — Final Delivery):** Nghiệm thu & bảo vệ cuối kỳ. |

### 4.3. Chi tiết 13 đầu việc triển khai (`ODOO-28..ODOO-40`)

| Mã Jira | Sprint | Module / Epic | Đầu việc chính | Phụ trách | Giờ | SP | Bắt đầu | Hạn xong |
| :---: | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `ODOO-28` | Sprint 1 | `cdpy_core_ai` (`ODOO-23`) | `[FR-01]` Xây dựng AI Client (Google Gemini API) & Rate Limit | Trần Đình Tình | `10h` | `5` | `17/12/2026` | `23/12/2026` |
| `ODOO-29` | Sprint 1 | `cdpy_event_workflow` (`ODOO-24`) | `[FR-02]` Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh Hủy | Trần Đình Tình | `10h` | `5` | `24/12/2026` | `30/12/2026` |
| `ODOO-30` | Sprint 1 | `cdpy_event_workflow` (`ODOO-24`) | `[FR-03]` Trợ lý AI nội bộ trong Chatter & Dashboard BTC | Nguyễn Văn Hiếu | `10h` | `5` | `20/12/2026` | `28/12/2026` |
| `ODOO-31` | Sprint 1 | `cdpy_ai_livechat` (`ODOO-25`) | `[FR-04]` Chatbot hỏi đáp công khai trên trang `/event` | Châu Tuấn Kiệt | `12h` | `5` | `22/12/2026` | `30/12/2026` |
| `ODOO-32` | Sprint 1 | `QA & Release` (`ODOO-27`) | `[QA]` Bộ dữ liệu `[DEMO]` & Test Plan `TC-01..06` + Mock Gemini | Trần Nhật Tân | `10h` | `3` | `18/12/2026` | `28/12/2026` |
| `ODOO-33` | Sprint 2 | `cdpy_ai_livechat` (`ODOO-25`) | `[FR-05]` Cơ chế Human Handover & Fallback an toàn | Châu Tuấn Kiệt | `8h` | `3` | `31/12/2026` | `04/01/2027` |
| `ODOO-34` | Sprint 2 | `cdpy_crm_automation` (`ODOO-26`) | `[FR-06]` Trích xuất & tạo `crm.lead` tự động *(chỉ dùng `phone`)* | Nguyễn Văn Hiếu | `10h` | `5` | `31/12/2026` | `05/01/2027` |
| `ODOO-35` | Sprint 2 | `cdpy_crm_automation` (`ODOO-26`) | `[FR-07, FR-08]` Cảm xúc `☹️`, `ai_summary` & Nháp khuyến mãi có duyệt | Trần Đình Tình | `10h` | `5` | `31/12/2026` | `05/01/2027` |
| `ODOO-36` | Sprint 2 | `QA & Release` (`ODOO-27`) | `[QA]` Kiểm thử tích hợp & bẫy nghiệp vụ (`BR-01..05`, `TC-01..06`) | Trần Nhật Tân | `10h` | `5` | `02/01/2027` | `06/01/2027` |
| `ODOO-37` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[SEC]` Kiểm thử Prompt Injection, Timeout/429/5xx & Fix bug | Trần Đình Tình | `8h` | `5` | `07/01/2027` | `10/01/2027` |
| `ODOO-38` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[REL]` Rà soát RBAC 3 lớp, tối ưu ORM & Test cài sạch Docker | Nguyễn Văn Hiếu | `10h` | `3` | `07/01/2027` | `11/01/2027` |
| `ODOO-39` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[DOC]` Hoàn thiện `user-guide.md`, Báo cáo test cuối kỳ & RTM | Trần Nhật Tân | `8h` | `3` | `07/01/2027` | `11/01/2027` |
| `ODOO-40` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[DEMO]` Slide bảo vệ, Video Demo dự phòng & Tổng duyệt | Châu Tuấn Kiệt | `10h` | `5` | `07/01/2027` | `12/01/2027` |

---

## 5. Tiêu chí nghiệm thu (`Acceptance Criteria` & `QA Sign-off`)

> **Phần dành cho Trần Nhật Tân (`Quality & Verification`) bổ sung chi tiết:**
> Tân điền tiếp các tiêu chí nghiệm thu cụ thể (dạng `Given – When – Then` / điều kiện Pass-Fail / ngưỡng đo lường) cho từng chức năng chính, quy tắc `BR-01..05`, `NFR-01..07` và điều kiện đóng từng Sprint vào các khung bảng dưới đây rồi mở PR cập nhật lên `develop`.

### 5.1. Tiêu chí nghiệm thu theo nhóm chức năng chính (`FR-01` – `FR-08`)

| Mã YC | Chức năng chính | Mã TC liên quan | Kịch bản nghiệm thu (`Given – When – Then`) | Điều kiện Đạt (`Pass`) / Không đạt (`Fail`) |
| :---: | :--- | :---: | :--- | :--- |
| `FR-01` | AI Client Gemini API, Timeout `≤ 15s`, Rate Limit & `cdpy.ai.log` | `TC-CORE-01..05` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-02` | Vòng đời 6 giai đoạn, Cổng `G1–G5` & Wizard Hủy sự kiện | `TC-02` / `TC-EV-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-03` | Trợ lý AI Chatter BTC, Dashboard & Nhật ký sự cố (`cdpy.event.incident`) | `TC-02` / `TC-EV-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-04` | Chatbot hỏi đáp 24/7 trên `/event` gắn `cdpy_event_id` (đọc ORM thật) | `TC-01` / `TC-LC-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-05` | Human Handover & Fallback an toàn khi lỗi API / khiếu nại / ngoài giờ | `TC-04` / `TC-LC-06` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-06` | Trích xuất & tạo `crm.lead` chống Lead rác *(dùng `phone`, bỏ `mobile`)* | `TC-03` / `TC-CRM-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-07` | Phân tích cảm xúc tiêu cực `☹️` & tóm tắt `ai_summary` | `TC-05` / `TC-CRM-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-08` | Soạn nháp tin nhắn khuyến mãi (`cdpy.crm.promo.draft`) có người duyệt | `TC-06` / `TC-CRM-*` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |

### 5.2. Tiêu chí nghiệm thu Quy tắc nghiệp vụ (`BR`), Bảo mật & Phi chức năng (`NFR`)

| Hạng mục | Tiêu chuẩn mục tiêu (tham chiếu SRS V2.0) | Phương pháp kiểm chứng & Tiêu chí Pass |
| :--- | :--- | :--- |
| **`BR-01` – `BR-05`** | 0 sai số vé/giá, 0 Lead rác, 0 rò rỉ nháp/PII, 0 thao tác ghi nhạy cảm không duyệt, 100% Fallback an toàn | *[TODO — Tân bổ sung kịch bản bẫy & kết quả kỳ vọng]* |
| **Hiệu năng (`NFR-01`, `NFR-02`)** | Độ trễ phản hồi bình thường `≤ 5s`, timeout cứng `≤ 15s`; Rate Limit `≤ 10 req/phiên/phút`, chịu tải `≥ 20` phiên đồng thời | *[TODO — Tân bổ sung cách đo & ngưỡng Pass]* |
| **Bảo mật & RBAC (`NFR-03`, `NFR-04`)** | Phân quyền 3 lớp (`res.groups`, `ir.model.access.csv`, `ir.rule`) cho Public/Portal/Internal/Manager/Admin; ẩn API key/PII trong `cdpy.ai.log` (lưu 30 ngày) | *[TODO — Tân bổ sung test ma trận quyền & Prompt Injection]* |
| **Cài đặt sạch (`NFR-07`)** | Cài đặt/nâng cấp/gỡ sạch 4 module `cdpy_*` trên Docker `odoo:19.0` + `postgres:16` với `0 ERROR/CRITICAL`, pass `--test-tags` | *[TODO — Tân bổ sung lệnh test & điều kiện nghiệm thu]* |

### 5.3. Điều kiện nghiệm thu đóng từng Sprint (Definition of Done)

- **Đóng Sprint 1 (`30/12/2026`):** *[TODO — Tân bổ sung checklist nghiệm thu Sprint 1]*
- **Đóng Sprint 2 / Milestone M3 — MVP (`06/01/2027`):** *[TODO — Tân bổ sung checklist nghiệm thu MVP]*
- **Đóng Sprint 3 / Milestone M5 — Final Delivery (`13/01/2027`):** *[TODO — Tân bổ sung checklist bàn giao cuối kỳ]*

---

## 6. Nhật ký cập nhật (Revision)

- `2026-12-16 (ODOO-22)`: Châu Tuấn Kiệt khởi tạo Kế hoạch tổng thể dự án, Scope List 22 hạng mục (tách rõ 7 Kế thừa Odoo Core / 6 Mở rộng / 6 Thiết kế mới / 3 Out of Scope), lộ trình 3 Sprint (`126h` / `57 SP`) và để sẵn Mục 5 cho Trần Nhật Tân bổ sung Tiêu chí nghiệm thu.
