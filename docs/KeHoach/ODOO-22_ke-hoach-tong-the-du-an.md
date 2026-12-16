# ODOO-22: Kế Hoạch Tổng Thể Dự Án, Phạm Vi Chức Năng (Scope List) & Lộ Trình Triển Khai

- **Dự án:** Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 19 Community (`CD-PY`)
- **Mã dự án Jira:** `ODOO` · **Nhóm thực hiện:** **HOW (*Horse of War*)**
- **Nền tảng kỹ thuật:** Odoo `19.0` Community · PostgreSQL `16` · Docker Compose · **Google Gemini API (`gemini-2.5-flash`)**
- **Người lập kế hoạch tổng & danh mục chức năng:** Châu Tuấn Kiệt *(Team Leader & Delivery)*
- **Người bổ sung Tiêu chí nghiệm thu (Acceptance Criteria & QA Sign-off):** Trần Nhật Tân *(Quality & Verification)*
- **Ngày lập:** `16/12/2026` · **Trạng thái:** Đang review PR `#11` *(đã chốt phạm vi & kế hoạch Sprint — bàn giao Mục 5 cho Tân hoàn thiện ở thẻ `ODOO-41`)*
- **Tài liệu liên quan:** [SRS.md](../requirements/SRS.md) *(`v2.2`)* · [ODOO-14_architecture.md](../architecture/ODOO-14_architecture.md) · [database-schema.md](../architecture/database-schema.md) · [rbac-security.md](../architecture/rbac-security.md) · [test-plan.md](../testing/test-plan.md)

---

## 1. Mục tiêu & Năng lực thực hiện của nhóm (Team Capacity)

Kế hoạch này tổng hợp toàn bộ **phạm vi chức năng chính của sản phẩm (`Scope List`)**, **phân loại kế thừa Odoo 19 vs thiết kế mới**, **lộ trình 5 giai đoạn / 3 Sprint** đồng bộ với [SRS.md](../requirements/SRS.md), [database-schema.md](../architecture/database-schema.md), [test-plan.md](../testing/test-plan.md), **Master Plan Excel** và **Jira Board (`ODOO`)**.

### 1.1. Chốt quỹ giờ thực tế của nhóm (4/4 thành viên đã xác nhận)

| STT | Thành viên | Vai trò chính | Cam kết / tuần | Quỹ giờ (4 tuần S1–S3) | Giờ giao (S1–S3) | Dự phòng | Lịch làm việc chính |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | **Châu Tuấn Kiệt** | Team Leader & Delivery *(SRS, Live Chat, Demo)* | `10h` | `40h` | `30h` | `10h` | Tối T2–T6 & cuối tuần |
| 2 | **Trần Đình Tình** | Architecture *(`cdpy_core_ai`, Workflow, AI Guardrails)* | `10h` | `40h` | `38h` | `2h` | Chiều tối T2–T6 *(bận T7–CN)* |
| 3 | **Nguyễn Văn Hiếu** | Odoo Module, Deployment & Release *(CRM, Docker, CI/CD)* | `10h` | `40h` | `30h` | `10h` | Chiều T7, CN, trưa T2 |
| 4 | **Trần Nhật Tân** | Quality & Verification *(QA, Test Case, Docs, DB)* | `10h` | `40h` | `30h` | `10h` | Sáng T2, T3, T7, CN |
| | **Tổng toàn nhóm** | **4 thành viên** | **`40h/tuần`** | **`160h`** | **`128h`** | **`32h` (20%)** | **Không ai vượt 10h/tuần ở bất kỳ Sprint nào** |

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
| 8 | **1. Core AI & Guardrails** | `FR-01` — AI Client Adapter *(Google Gemini API duy nhất)* | Xây dựng điểm gọi tập trung `cdpy.ai.client` kết nối HTTPS ép JSON Schema tới **Google Gemini API (`gemini-2.5-flash`)** qua `AI_API_KEY` trong ngân sách timeout `≤ 15s`, cấu hình qua `res.config.settings`. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `cdpy_core_ai` (`ODOO-23` / `ODOO-28`) |
| 9 | **1. Core AI & Guardrails** | `FR-01` — Rate Limit theo phiên & Nhật ký AI (`cdpy.ai.log`) | Tạo model mới `cdpy.ai.log`: giới hạn lượt hỏi (`≤ 10 req/phiên/phút`), lọc/che `AI_API_KEY` & PII trước khi gửi/ghi log, bảo toàn log kiểm toán (chặn `unlink()` theo `TC-CORE-07`, lưu giữ tối thiểu 30 ngày chỉ Admin xem — `BR-03`). | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` | `cdpy_core_ai` (`ODOO-23` / `ODOO-28`) |
| 10 | **2. Event Workflow** | `FR-02` — Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh Hủy | Kế thừa mở rộng `event.event` kết hợp model mới `cdpy.event.gate`: kiểm soát 5 cổng `G1–G5`, chặn vượt cổng khi thiếu điều kiện và bắt buộc lý do (`cdpy_cancel_reason`) qua Wizard khi hủy sự kiện. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-29`) |
| 11 | **2. Event Workflow** | `FR-03` — Trợ lý AI nội bộ trong Chatter & Dashboard BTC | Mở rộng form/Chatter `event.event` (`cdpy_ai_brief_summary`): đọc batch ORM (tránh N+1) để tóm tắt tiến độ bán vé, check-in và hạng mục thiếu của cổng `G1–G5` kèm mốc thời gian (`BR-01`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-30`) |
| 12 | **2. Event Workflow** | `FR-03` — Ghi nhận & theo dõi Nhật ký sự cố sự kiện | Thiết kế mới model `cdpy.event.incident` gắn vào sự kiện: lưu sự cố phân mức `low`/`medium`/`critical`, phân công xử lý và lưu vết vào Chatter. | Thiết kế mới (`Custom`) | `In Scope` | `Medium` | `No` | `cdpy_event_workflow` (`ODOO-24` / `ODOO-29,30`) |
| 13 | **3. Public Live Chat** | `FR-04` — Chatbot hỏi đáp 24/7 trên trang `/event` | Kế thừa mở rộng `discuss.channel` & `im_livechat.channel`: gắn cứng `cdpy_event_id` vào phiên chat, chỉ đọc sự kiện `website_published=True`, trả đúng lịch, giá (`event_product`), `seats_available`, `is_sold_out` (`BR-01`, `BR-03`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_ai_livechat` (`ODOO-25` / `ODOO-31`) |
| 14 | **3. Public Live Chat** | `FR-05` — Human Handover & Fallback an toàn | Mở rộng luồng `discuss.channel` / `im_livechat`: khi khách khiếu nại, vượt Rate Limit hoặc Gemini API lỗi/timeout → trả câu an toàn, gắn cờ Handover chuyển CSKH (kể cả ngoài giờ) không gián đoạn `/event` (`BR-05`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_ai_livechat` (`ODOO-25` / `ODOO-33`) |
| 15 | **4. CRM Automation** | `FR-06` — Trích xuất & tạo `crm.lead` chống Lead rác | Kế thừa mở rộng `crm.lead`: chỉ tạo Lead cột `Mới` khi khách đủ **Tên + Email/SĐT** *(chỉ dùng trường `phone` theo Odoo 19, bỏ `mobile`)* + **Nhu cầu rõ**; chống trùng theo phiên chat (`BR-02`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` | `cdpy_crm_automation` (`ODOO-26` / `ODOO-34`) |
| 16 | **4. CRM Automation** | `FR-07` — Phân tích cảm xúc tiêu cực `☹️` & tóm tắt hội thoại | Mở rộng `discuss.channel` (`cdpy_sentiment_label`, `cdpy_ai_conversation_summary`) & `crm.lead` (`cdpy_ai_chat_summary`): phát hiện phiên chat đánh giá tiêu cực, tự động tóm tắt nguyên nhân để CSKH ưu tiên xử lý *(khớp `database-schema.md`)*. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `Medium` | `No` | `cdpy_crm_automation` (`ODOO-26` / `ODOO-35`) |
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

### 4.1. Giai đoạn 1 & 2 — Khởi tạo, Phân tích & Thiết kế (`D1–D6` | `M1–M2` — `20/21` thẻ Done, `ODOO-22` đang review PR `#11`)
- **GĐ 1 — `ODOO-1..8` (8 thẻ — Done):** Khởi tạo Workspace, Jira, Git Flow 4 tầng, Docker Odoo 19 + PostgreSQL 16, chốt đề tài & 5 cổng `G1–G5`.
- **GĐ 2 — `ODOO-9..16`, `ODOO-18..21` (12 thẻ — Done; trên Jira không có mã `ODOO-17`):** Hoàn thiện bộ tài liệu thiết kế trên `develop`, kiểm tra tương thích Odoo 19 (`ODOO-19-compat-check.md`), cài sạch 4 skeleton `cdpy_*` và dựng 7/7 sơ đồ/ảnh SRS.
- **GĐ 2 — `ODOO-22` (1 thẻ — Đang mở PR `#11`):** Hoàn thiện kế hoạch tổng thể + Scope List 22 hạng mục, nâng cấp đồng bộ [docs/requirements/SRS.md](../requirements/SRS.md) lên **`v2.2`**, thiết lập 5 Epics & 3 Sprint trên Jira, và bàn giao tiếp phần Tiêu chí nghiệm thu (Mục 5 `[TODO]`) sang thẻ **`ODOO-41`** cho Trần Nhật Tân.

### 4.2. Kế hoạch 3 Sprint triển khai (`GĐ 3–5` | `17/12/2026 – 13/01/2027`)

| Sprint | Thời gian | Quỹ giờ | Effort giao | Story Points | Mục tiêu Sprint & Kết quả Demo cuối Sprint |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **Sprint 1** | `17/12 – 30/12/2026` *(2 tuần)* | `80h` | `54h` | `25 SP` | Hoàn thiện `cdpy_core_ai` (Gemini API + Rate Limit), `cdpy_event_workflow` (`G1–G5`, Chatter), chatbot `/event` (`FR-04`), bộ dữ liệu `[DEMO]` & chốt Tiêu chí nghiệm thu (`ODOO-41`). **Demo:** `ai_client` + Rate Limit, cổng `G1–G5`, AI Chatter (`UC-02`), chatbot trả lời ORM thật. |
| **Sprint 2** | `31/12/2026 – 06/01/2027` *(1 tuần)* | `40h` | `38h` | `18 SP` | Hoàn thiện Human Handover (`FR-05`), `cdpy_crm_automation` (`FR-06..08`: Lead dùng `phone`, cảm xúc `☹️`, nháp khuyến mãi có duyệt) & test tích hợp. **Demo (Milestone M3 — MVP):** Chạy thông suốt 3 luồng cốt lõi `UC-01`, `UC-02`, `UC-03`. |
| **Sprint 3** | `07/01 – 13/01/2027` *(1 tuần)* | `40h` | `36h` | `16 SP` | Test Prompt Injection/Fallback, rà soát RBAC 3 lớp, cài sạch Docker Odoo 19 từ đầu (`0 ERROR`), hoàn thiện tài liệu & Slide/Video Demo. **Demo (Milestone M5 — Final Delivery):** Nghiệm thu & bảo vệ cuối kỳ. |

### 4.3. Chi tiết 14 đầu việc triển khai (`ODOO-28..ODOO-41`)

| Mã Jira | Sprint | Module / Epic | Đầu việc chính | Phụ trách | Giờ | SP | Bắt đầu | Hạn xong |
| :---: | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `ODOO-28` | Sprint 1 | `cdpy_core_ai` (`ODOO-23`) | `[FR-01]` Xây dựng AI Client (Google Gemini API) & Rate Limit | Trần Đình Tình | `10h` | `5` | `17/12/2026` | `23/12/2026` |
| `ODOO-29` | Sprint 1 | `cdpy_event_workflow` (`ODOO-24`) | `[FR-02]` Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh Hủy | Trần Đình Tình | `10h` | `5` | `24/12/2026` | `30/12/2026` |
| `ODOO-30` | Sprint 1 | `cdpy_event_workflow` (`ODOO-24`) | `[FR-03]` Trợ lý AI nội bộ trong Chatter & Dashboard BTC | Nguyễn Văn Hiếu | `10h` | `5` | `20/12/2026` | `28/12/2026` |
| `ODOO-31` | Sprint 1 | `cdpy_ai_livechat` (`ODOO-25`) | `[FR-04]` Chatbot hỏi đáp công khai trên trang `/event` | Châu Tuấn Kiệt | `12h` | `5` | `22/12/2026` | `30/12/2026` |
| `ODOO-32` | Sprint 1 | `QA & Release` (`ODOO-27`) | `[QA]` Bộ dữ liệu `[DEMO]` & kịch bản `TC-CORE/EW/LC/CRM` + Mock Gemini | Trần Nhật Tân | `10h` | `3` | `18/12/2026` | `28/12/2026` |
| `ODOO-41` | Sprint 1 | `QA & Release` (`ODOO-27`) | `[QA]` Bổ sung Mục 5 (Tiêu chí nghiệm thu) vào Kế hoạch tổng thể | Trần Nhật Tân | `2h` | `2` | `16/12/2026` | `18/12/2026` |
| `ODOO-33` | Sprint 2 | `cdpy_ai_livechat` (`ODOO-25`) | `[FR-05]` Cơ chế Human Handover & Fallback an toàn | Châu Tuấn Kiệt | `8h` | `3` | `31/12/2026` | `04/01/2027` |
| `ODOO-34` | Sprint 2 | `cdpy_crm_automation` (`ODOO-26`) | `[FR-06]` Trích xuất & tạo `crm.lead` tự động *(chỉ dùng `phone`)* | Nguyễn Văn Hiếu | `10h` | `5` | `31/12/2026` | `05/01/2027` |
| `ODOO-35` | Sprint 2 | `cdpy_crm_automation` (`ODOO-26`) | `[FR-07, FR-08]` Cảm xúc `☹️` (`cdpy_sentiment_label`, `cdpy_ai_chat_summary`) & Nháp khuyến mãi có duyệt | Trần Đình Tình | `10h` | `5` | `31/12/2026` | `05/01/2027` |
| `ODOO-36` | Sprint 2 | `QA & Release` (`ODOO-27`) | `[QA]` Kiểm thử tích hợp & bẫy nghiệp vụ (`BR-01..05`, `TC-CORE/EW/LC/CRM`) | Trần Nhật Tân | `10h` | `5` | `02/01/2027` | `06/01/2027` |
| `ODOO-37` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[SEC]` Kiểm thử Prompt Injection, Timeout/429/5xx & Fix bug | Trần Đình Tình | `8h` | `5` | `07/01/2027` | `10/01/2027` |
| `ODOO-38` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[REL]` Rà soát RBAC 3 lớp, tối ưu ORM & Test cài sạch Docker | Nguyễn Văn Hiếu | `10h` | `3` | `07/01/2027` | `11/01/2027` |
| `ODOO-39` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[DOC]` Hoàn thiện `user-guide.md`, Báo cáo test cuối kỳ & RTM | Trần Nhật Tân | `8h` | `3` | `07/01/2027` | `11/01/2027` |
| `ODOO-40` | Sprint 3 | `QA & Release` (`ODOO-27`) | `[DEMO]` Slide bảo vệ, Video Demo dự phòng & Tổng duyệt | Châu Tuấn Kiệt | `10h` | `5` | `07/01/2027` | `12/01/2027` |

---

## 5. Tiêu chí nghiệm thu (`Acceptance Criteria` & `QA Sign-off`)

> **Phần dành cho Trần Nhật Tân (`Quality & Verification`) bổ sung chi tiết ở thẻ `ODOO-41`:**
> Tân điền tiếp các tiêu chí nghiệm thu cụ thể (dạng `Given – When – Then` / điều kiện Pass-Fail / ngưỡng đo lường) cho từng chức năng chính, quy tắc `BR-01..05`, bộ mã **`NFR-01..07`** (khớp 100% [SRS.md](../requirements/SRS.md) `v2.2`) và điều kiện đóng từng Sprint vào các khung bảng dưới đây rồi mở PR cập nhật lên `develop`.

### 5.1. Tiêu chí nghiệm thu theo nhóm chức năng chính (`FR-01` – `FR-08`, khớp [test-plan.md](../testing/test-plan.md))

| Mã YC | Chức năng chính | Mã TC chuẩn (`test-plan.md`) | Kịch bản nghiệm thu (`Given – When – Then`) | Điều kiện Đạt (`Pass`) / Không đạt (`Fail`) |
| :---: | :--- | :---: | :--- | :--- |
| `FR-01` | AI Client Gemini API, Timeout `≤ 15s`, Rate Limit, RBAC & `cdpy.ai.log` | `TC-CORE-01..07` *(gồm `TC-CORE-06` RBAC & `TC-CORE-07` chặn `unlink()`)* | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-02` | Vòng đời 6 giai đoạn, Cổng `G1–G5` & Wizard Hủy sự kiện | `TC-EW-01..05` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-03` | Trợ lý AI Chatter BTC, Dashboard & Nhật ký sự cố (`cdpy.event.incident`) | `TC-EW-06`, `TC-EW-07` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-04` | Chatbot hỏi đáp 24/7 trên `/event` gắn `cdpy_event_id` (đọc ORM thật, cách ly nháp/PII) | `TC-LC-01..04` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-05` | Human Handover & Fallback an toàn (khiếu nại/gặp nhân viên & lỗi API/timeout) | `TC-LC-05`, `TC-LC-06` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-06` | Trích xuất & tạo `crm.lead` chống Lead rác & chống trùng *(dùng `phone`, bỏ `mobile`)* | `TC-CRM-01..03` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-07` | Phân tích cảm xúc tiêu cực `☹️` (`cdpy_sentiment_label`, `cdpy_ai_conversation_summary`, `cdpy_ai_chat_summary`) | `TC-CRM-02` *(Tân bổ sung mã `TC-CRM-*` riêng cho cảm xúc nếu tách ca test)* | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |
| `FR-08` | Soạn nháp tin nhắn khuyến mãi (`cdpy.crm.promo.draft`) có người duyệt & chống gửi trùng | `TC-CRM-04..06` | *[TODO — Tân bổ sung]* | *[TODO — Tân bổ sung]* |

### 5.2. Tiêu chí nghiệm thu Quy tắc nghiệp vụ (`BR`) & Phi chức năng (`NFR-01..07` khớp [SRS.md](../requirements/SRS.md) `v2.2`)

| Hạng mục | Tiêu chuẩn mục tiêu (khớp 100% `docs/requirements/SRS.md` `v2.2`) | Phương pháp kiểm chứng & Tiêu chí Pass |
| :--- | :--- | :--- |
| **`BR-01` – `BR-05`** | 0 sai số vé/giá, 0 Lead rác, 0 rò rỉ nháp/PII, 0 thao tác ghi nhạy cảm không duyệt, 100% Fallback an toàn | *[TODO — Tân bổ sung kịch bản bẫy & kết quả kỳ vọng]* |
| **`NFR-01` — Hiệu năng & Độ trễ** | CRUD Odoo `< 2s`, batch ORM tránh N+1 cho `store=False`; độ trễ phản hồi chatbot trung bình `≤ 5s`; timeout cứng Gemini API `≤ 15s` | *[TODO — Tân bổ sung cách đo & ngưỡng Pass]* |
| **`NFR-02` — Rate Limit & Tải đồng thời** | Rate Limit theo phiên `≤ 10 req/phiên/phút`; chịu tải `≥ 20` phiên đồng thời; vượt ngưỡng chặn gọi API & trả câu an toàn | *[TODO — Tân bổ sung kịch bản vượt Rate Limit & tải]* |
| **`NFR-03` — Chất lượng & An toàn AI** | Trên 26 TC chuẩn (`test-plan.md`): `0` sai số vé/giá (`event_product` & ORM) và `0` rò PII / sự kiện nháp | *[TODO — Tân bổ sung ngưỡng đối chiếu ORM]* |
| **`NFR-04` — Bảo mật 3 lớp, PII & Audit Log** | Phân quyền 3 lớp (`res.groups`, `ir.model.access.csv`, `ir.rule` — `RBAC-01..10`), cấm lạm dụng `sudo()`; đọc `AI_API_KEY` từ `.env`/`ir.config_parameter`; chống Prompt Injection; `cdpy.ai.log` chỉ Admin xem & **chặn `unlink()`** (`TC-CORE-07`, lưu tối thiểu 30 ngày) | *[TODO — Tân bổ sung ma trận quyền & test Prompt Injection]* |
| **`NFR-05` — Khả dụng, Fallback & Ngoài giờ** | Gemini API lỗi (`401/403/429/5xx`), timeout `> 15s` hoặc tắt AI (`AI_CHATBOT_ENABLED=False`): `/event` chạy độc lập; chuyển CSKH mượt, hỗ trợ để lại liên hệ ngoài giờ | *[TODO — Tân bổ sung kịch bản lỗi mạng & ngoài giờ]* |
| **`NFR-06` — Tương thích & Ngôn ngữ** | Tương thích Odoo `19.0` Community, PostgreSQL `16`, Python `3.10–3.12`, chuẩn XML Odoo 19 (`<list>`, `discuss.channel`, `crm.lead.phone`) & giao diện Tiếng Việt | *[TODO — Tân bổ sung checklist trình duyệt & tương thích]* |
| **`NFR-07` — Khả chuyển & `"0 lỗi"`** | Cài sạch Docker Compose theo `installation-guide.md` `≤ 15 phút`; cài/nâng cấp/gỡ 4 module `cdpy_*` đạt **`0 ERROR/CRITICAL`**, pass `compileall` & `--test-enable` | *[TODO — Tân bổ sung lệnh cài sạch & điều kiện Pass]* |

### 5.3. Điều kiện nghiệm thu đóng từng Sprint (Definition of Done)

- **Đóng Sprint 1 (`30/12/2026`):** *[TODO — Tân bổ sung checklist nghiệm thu Sprint 1]*
- **Đóng Sprint 2 / Milestone M3 — MVP (`06/01/2027`):** *[TODO — Tân bổ sung checklist nghiệm thu MVP]*
- **Đóng Sprint 3 / Milestone M5 — Final Delivery (`13/01/2027`):** *[TODO — Tân bổ sung checklist bàn giao cuối kỳ]*

---

## 6. Nhật ký cập nhật (Revision)

- `2026-12-16 (ODOO-22)`: Châu Tuấn Kiệt khởi tạo Kế hoạch tổng thể dự án, Scope List 22 hạng mục (tách rõ 7 Kế thừa Odoo Core / 6 Mở rộng / 6 Thiết kế mới / 3 Out of Scope), lộ trình 3 Sprint (`128h` / `59 SP` gồm `ODOO-28..41`) và để sẵn Mục 5 cho Trần Nhật Tân bổ sung Tiêu chí nghiệm thu ở `ODOO-41`.
- `2026-12-16 (ODOO-22 — Fix review PR #11 & Sync SRS v2.2)`: Đồng bộ 100% với `docs/requirements/SRS.md` (`v2.2`), `docs/testing/test-plan.md` (`TC-CORE-01..07`, `TC-EW-01..07`, `TC-LC-01..06`, `TC-CRM-01..06`), `docs/architecture/database-schema.md` (`cdpy_ai_brief_summary`, `cdpy_ai_chat_summary`, `cdpy_ai_conversation_summary`, `cdpy_sentiment_label`), bộ mã `NFR-01..07`, `AI_API_KEY`, bảo toàn `cdpy.ai.log` (`TC-CORE-07`), và chuẩn hóa chính xác số đếm thẻ GĐ 1–2 (`20/21` Done + `ODOO-22` đang review PR `#11`, không tồn tại `ODOO-17`).
