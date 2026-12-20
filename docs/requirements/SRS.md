# TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)
## Hệ Thống Quản Lý Sự Kiện & CRM Tích Hợp AI Chatbot Trên Odoo 19 Community

- **Mã dự án (Jira Key):** `ODOO` · **Thẻ nhiệm vụ:** `ODOO-13`, `ODOO-19..22` *(GĐ 1–2: `21/21` Done, không có `ODOO-17`)* · **Triển khai Sprint 1–3:** Epics `ODOO-23..27`, Tasks `ODOO-28..42` *(chia đều 2 thẻ code `FR`/thành viên)*
- **Đề tài:** Tích hợp AI Chatbot Hỗ trợ Quản lý Sự kiện & CRM trên Odoo 19 Community (`CD-PY`)
- **Đơn vị:** Trường Cao đẳng Công nghệ Thông tin TP.HCM (ITC) × **Kiến Vua (ANTKING)**
- **Nhóm thực hiện:** **HOW (*Horse of War*)** — Châu Tuấn Kiệt (`Leader & Delivery`), Trần Đình Tình (`Architecture`), Nguyễn Văn Hiếu (`Odoo Module, Deployment & Release`), Trần Nhật Tân (`Quality & Verification`)
- **Phiên bản:** **`v2.3`** (`2026-12-20`) · **Trạng thái:** `Sprint 1 Active (Synced with PR #22)`
- **Chuẩn tham chiếu:** ISO/IEC/IEEE 29148:2018
- **Tài liệu liên quan:** [AGENTS.md](../../AGENTS.md) · [ODOO-7_directory-map.md](../architecture/ODOO-7_directory-map.md) · [ODOO-14_architecture.md](../architecture/ODOO-14_architecture.md) · [database-schema.md](../architecture/database-schema.md) · [ai-schema-contract.md](../architecture/ai-schema-contract.md) · [api-integration.md](../architecture/api-integration.md) · [rbac-security.md](../architecture/rbac-security.md) · [test-plan.md](../testing/test-plan.md) · [ODOO-22_ke-hoach-tong-the-du-an.md](../KeHoach/ODOO-22_ke-hoach-tong-the-du-an.md)

---

## Lịch sử cập nhật tài liệu (Change Log)

| Phiên bản | Ngày | Người sửa | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v0.1` | `2026-12-06` | Châu Tuấn Kiệt | Khởi tạo khung sườn SRS chuẩn doanh nghiệp |
| `v1.0` | `2026-12-10` | Châu Tuấn Kiệt | Điền đầy đủ đặc tả `FR-01..FR-08`, Business Rules `BR-01..BR-05`, AC (`Given-When-Then`), NFR & RTM theo Odoo 19 (`ODOO-6`, `ODOO-8`, `ODOO-14`) |
| `v2.0` | `2026-12-15` | Nhóm HOW | Hoàn thiện đầy đủ 15 chương & 7/7 sơ đồ/giao diện (bản Word `SRS_KeThua_CDPY_V2.0.docx`), thống nhất **Google Gemini API (`gemini-2.5-flash`)** duy nhất |
| `v2.1` | `2026-12-16` | Châu Tuấn Kiệt, Nguyễn Văn Hiếu | Bổ sung bảng **Scope List** (D6), phân rõ `In/Out Scope`, `Priority`, `MVP (M3)` và nguồn gốc kế thừa Odoo 19 Core / `_inherit` / Custom |
| `v2.2` | `2026-12-16` | Nhóm HOW | Đồng bộ 100% giữa bản Word SRS V2.2 và repo Git: mở rộng **`NFR-01..07`**, chuẩn hóa `AI_API_KEY`, `event_product`, `cdpy_ai_brief_summary`, `cdpy_ai_chat_summary`, `cdpy_ai_conversation_summary`, `cdpy_sentiment_label`, bảng đối chiếu `depends`, bảo toàn log `cdpy.ai.log` (`TC-CORE-07`), và RTM khớp **26 mã Test Case** của `test-plan.md` |
| `v2.3` | `2026-12-20` | Châu Tuấn Kiệt | Đồng bộ model mặc định Google Gemini API từ `gemini-2.5-flash` sang **`gemini-3.5-flash-lite`** theo thông báo deprecation 12/2026 của Google và bản cài đặt `cdpy_core_ai` đã merge qua `PR #22` |

---

## 1. Giới thiệu tổng quan (Introduction)

### 1.1. Mục đích tài liệu
Tài liệu SRS này là nguồn chuẩn duy nhất (*Single Source of Truth*) về phạm vi chức năng (`Scope List`), quy tắc nghiệp vụ (`BR-01..05`), yêu cầu phi chức năng (`NFR-01..07`), tiêu chí nghiệm thu (`Acceptance Criteria`) và ràng buộc an toàn dữ liệu cho toàn nhóm phát triển, QA, Giảng viên, Mentor và AI Coding Agent trong suốt Giai đoạn 2–5.

### 1.2. Bài toán nghiệp vụ (As-Is → To-Be)
- **Hiện trạng (As-Is):** Quy trình tổ chức sự kiện nhiều giai đoạn dễ thiếu sót khâu kiểm soát trước khi mở bán/vận hành; khách hàng hỏi trùng lặp về lịch, hạng vé, chính sách hoàn vé qua nhiều kênh rời rạc; Ban tổ chức (BTC) mất thời gian tổng hợp thủ công số vé, tỷ lệ check-in và phân loại khách hàng tiềm năng sang CRM.
- **Giải pháp (To-Be):** Kế thừa trực tiếp các module chuẩn của **Odoo 19 Community** (`base`, `event`, `website`, `website_event`, **`event_product`**, `im_livechat`, `website_livechat`, `crm`, `event_crm`, `mail`; chỉ dùng `event_sale` tùy chọn khi có luồng đơn bán vé `sale.order`) kết hợp **4 Installable Modules (`addons/cdpy_*`)** và **Google Gemini API (`gemini-3.5-flash-lite`)** duy nhất để:
  1. Chuẩn hóa quy trình sự kiện 6 giai đoạn & 5 cổng kiểm soát `G1–G5` (+ nhánh hủy `Cancelled`).
  2. Trả lời tự động 24/7 trên `/event` dựa 100% vào dữ liệu thật từ Odoo 19 ORM (`BR-01`) và chuyển nhân viên khi ngoài phạm vi hoặc lỗi AI (`BR-05`).
  3. Tự động sàng lọc và tạo `crm.lead` chất lượng (`BR-02`, chỉ dùng `phone`), phân tích cảm xúc chat `☹️` (`cdpy_sentiment_label`, `cdpy_ai_chat_summary`), soạn nháp tin nhắn khuyến mãi có người duyệt (`BR-04`).
  4. Hỗ trợ BTC tra cứu số liệu tức thì và nhắc việc cổng `G1–G5` ngay trong Chatter của form sự kiện (`cdpy_ai_brief_summary`).

### 1.3. Phạm vi sản phẩm (`Scope List` — Chuẩn D6, 22 hạng mục)
Bảng dưới đây xác định rõ **22 hạng mục** (`19 In Scope`: **7** Kế thừa có sẵn Odoo 19 Core · **6** Kế thừa & Mở rộng `_inherit` · **6** Thiết kế mới `Custom`; và **3 Out of Scope**), đồng bộ 100% với `SRS_KeThua_CDPY_V2.0.docx`, `CDPY_MasterPlan_Timeline_2026.xlsx`, [ODOO-22_ke-hoach-tong-the-du-an.md](../KeHoach/ODOO-22_ke-hoach-tong-the-du-an.md) và Jira (`ODOO-23..42`):

| STT | Functional Group | Feature | Description | Nguồn gốc | Scope | Priority | MVP (M3) |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | **0. Nền tảng Odoo 19 Core** | Đăng nhập, Đăng ký, Quên mật khẩu & Quản lý tài khoản nền | Tái sử dụng `base`, `auth_signup`: xác thực cho cả 4 tác nhân và quản trị người dùng/nhóm quyền nền (`res.users`, `res.groups`: Public, Portal, Event, Sales, System). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` |
| 2 | **0. Nền tảng Odoo 19 Core** | Quản lý Sự kiện, Mẫu sự kiện, Hạng vé & Câu hỏi đăng ký | Tái sử dụng `event`, `event_product`: tạo/cấu hình `event.event`, mẫu `event.type`, hạng vé/trần số chỗ/giá vé (`event.event.ticket`, trường `price` từ `event_product`) và `event.question`. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` |
| 3 | **0. Nền tảng Odoo 19 Core** | Cổng Website `/event`, Đăng ký vé trực tuyến & Check-in QR | Tái sử dụng `website`, `website_event`, `event`: công bố `/event` (`website_published`), xem lịch/địa điểm, đăng ký vé (`event.registration`), cấp mã QR & quét check-in (`Attended`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` |
| 4 | **0. Nền tảng Odoo 19 Core** | Truyền thông & Email tự động sự kiện | Tái sử dụng tab Communication (`event.mail`, `mail`): gửi email xác nhận kèm mã QR, nhắc lịch trước giờ diễn ra (Cổng `G2`) và gửi khảo sát hậu sự kiện (Cổng `G5`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `Medium` | `No` |
| 5 | **0. Nền tảng Odoo 19 Core** | Khung Live Chat Website, Thảo luận & Chatter nội bộ | Tái sử dụng `im_livechat`, `website_livechat`, `mail`: widget chat `/event`, phiên `discuss.channel`, đánh giá chat, phân tuyến CSKH và Chatter/`mail.activity` nội bộ. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` |
| 6 | **0. Nền tảng Odoo 19 Core** | Pipeline CRM Kanban & Tạo Lead từ người đăng ký sự kiện | Tái sử dụng `crm`, `event_crm`: bảng `crm.lead` 4 cột mặc định (`Mới → Đủ điều kiện → Đề xuất → Đạt`), gắn Tag/ưu tiên và quy tắc `event.lead.rule`. | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `High` | `Yes` |
| 7 | **0. Nền tảng Odoo 19 Core** | Báo cáo Pivot/Graph, Xuất danh sách & Đơn bán vé (tùy chọn) | Tái sử dụng Pivot/Graph/Export Excel-CSV của `event` & `crm` (Cổng `G5`); tùy chọn `event_sale` tạo `sale.order` khi sự kiện bán vé thu phí (Cổng `G3`). | Kế thừa có sẵn (`Odoo Core`) | `In Scope` | `Medium` | `No` |
| 8 | **1. Core AI & Guardrails** | `FR-01` — AI Client Adapter *(Google Gemini API duy nhất)* | Điểm gọi tập trung `cdpy.ai.client` kết nối HTTPS ép JSON Schema tới **Google Gemini API (`gemini-3.5-flash-lite`)** qua `AI_API_KEY`, timeout `≤ 15s`, cấu hình qua `res.config.settings`. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` |
| 9 | **1. Core AI & Guardrails** | `FR-01` — Rate Limit theo phiên & Nhật ký AI (`cdpy.ai.log`) | Tạo model mới `cdpy.ai.log`: giới hạn lượt hỏi (`≤ 10 req/phiên/phút`), lọc/che `AI_API_KEY` & PII, bảo toàn log kiểm toán (chặn `unlink()` theo `TC-CORE-07`, lưu tối thiểu 30 ngày chỉ Admin xem). | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` |
| 10 | **2. Event Workflow** | `FR-02` — Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh Hủy | Kế thừa `event.event` + model `cdpy.event.gate`: kiểm soát 5 cổng `G1–G5`, chặn vượt cổng thiếu điều kiện và bắt buộc nhập lý do (`cdpy_cancel_reason`) qua Wizard khi hủy sự kiện. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` |
| 11 | **2. Event Workflow** | `FR-03` — Trợ lý AI nội bộ trong Chatter & Dashboard BTC | Mở rộng form/Chatter `event.event` (`cdpy_ai_brief_summary`): đọc batch ORM (tránh N+1) để tóm tắt tiến độ bán vé, check-in và hạng mục thiếu của cổng `G1–G5` kèm mốc thời gian (`BR-01`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` |
| 12 | **2. Event Workflow** | `FR-03` — Ghi nhận & theo dõi Nhật ký sự cố sự kiện | Tạo model mới `cdpy.event.incident` gắn vào sự kiện: lưu sự cố phân mức `low`/`medium`/`critical`, phân người xử lý, bảo toàn log (`TC-EW-06`) và đồng bộ Chatter. | Thiết kế mới (`Custom`) | `In Scope` | `Medium` | `No` |
| 13 | **3. Public Live Chat** | `FR-04` — Chatbot hỏi đáp 24/7 trên trang `/event` | Mở rộng `discuss.channel` & `im_livechat.channel`: gắn cứng `cdpy_event_id`, chỉ đọc sự kiện `website_published=True`, trả đúng lịch, giá (`event_product`), `seats_available`, `is_sold_out` (`BR-01`, `BR-03`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` |
| 14 | **3. Public Live Chat** | `FR-05` — Human Handover & Fallback an toàn | Mở rộng `discuss.channel` / `im_livechat`: khi khách khiếu nại, vượt Rate Limit hoặc Gemini API lỗi/timeout → trả phản hồi an toàn, bật Handover chuyển CSKH (kể cả ngoài giờ) không gián đoạn `/event` (`BR-05`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` |
| 15 | **4. CRM Automation** | `FR-06` — Trích xuất & tạo `crm.lead` chống Lead rác | Mở rộng `crm.lead`: chỉ tạo Lead cột `Mới` khi khách đủ Tên + Email/SĐT *(chỉ dùng trường `phone` theo Odoo 19, bỏ `mobile`)* + Nhu cầu rõ; chống trùng theo phiên (`BR-02`). | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `High` | `Yes` |
| 16 | **4. CRM Automation** | `FR-07` — Phân tích cảm xúc tiêu cực `☹️` & tóm tắt hội thoại | Mở rộng `discuss.channel` (`cdpy_sentiment_label`, `cdpy_ai_conversation_summary`) & `crm.lead` (`cdpy_ai_chat_summary`): phát hiện phiên chat tiêu cực, tự động tóm tắt nguyên nhân cho CSKH. | Kế thừa & Mở rộng (`_inherit`) | `In Scope` | `Medium` | `No` |
| 17 | **4. CRM Automation** | `FR-08` — Soạn nháp tin nhắn khuyến mãi có người duyệt | Tạo model `cdpy.crm.promo.draft` & Wizard duyệt: AI soạn bản nháp ưu đãi theo sự kiện/mã giảm giá; bắt buộc nhân viên xác nhận trước khi gửi (`BR-04`). | Thiết kế mới (`Custom`) | `In Scope` | `Medium` | `No` |
| 18 | **5. QA, Security & Release** | Phân quyền 3 lớp RBAC & Chống Prompt Injection | Nhóm quyền `cdpy_*`, `ir.model.access.csv`, `ir.rule` cho 4 tác nhân (cấm lạm dụng `sudo()`) và bộ 26 Test Case chuẩn `test-plan.md` (`TC-CORE/EW/LC/CRM` & `RBAC-01..10`). | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` |
| 19 | **5. QA, Security & Release** | Đóng gói 4 Installable Modules & Cài sạch Docker Odoo 19 | Cài đặt/nâng cấp/gỡ sạch 4 addon `cdpy_*` trên `odoo:19.0` + `postgres:16` với `0 ERROR/CRITICAL`; hoàn thiện `user-guide.md`, `installation-guide.md` & Demo bảo vệ. | Thiết kế mới (`Custom`) | `In Scope` | `High` | `Yes` |
| 20 | **6. Out of Scope** | Cổng thanh toán tự động VietQR / PayOS | Tích hợp thanh toán trực tuyến ngân hàng và đối soát giao dịch tự động *(Stretch Goals sau khóa học)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` |
| 21 | **6. Out of Scope** | RAG tài liệu PDF / Slide đính kèm sự kiện | Dựng Vector Database đọc hiểu file PDF/brochure đính kèm phức tạp *(Stretch Goals sau khóa học)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` |
| 22 | **6. Out of Scope** | AI tự đổi/hoàn vé, sửa tồn kho hoặc gửi tin không duyệt | AI tự cấp vé, hoàn tiền, thay đổi tồn kho hoặc gửi tin hàng loạt không qua người xác nhận *(cấm tuyệt đối theo `BR-04`)*. | Ngoài phạm vi | `Out of Scope` | `Low` | `No` |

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

### 2.1. Kiến trúc & Bảng đối chiếu phụ thuộc 4 module (`addons/cdpy_*`)
Hệ thống áp dụng đồ thị phụ thuộc 1 chiều (DAG) theo [ODOO-14_architecture.md](../architecture/ODOO-14_architecture.md). Bảng dưới đây đối chiếu rõ trạng thái **Skeleton hiện tại trên `develop`** với **Chuẩn đích Giai đoạn 3**:

| Module | `depends` hiện tại (Skeleton `develop`) | `depends` đích thiết kế (`ODOO-14` / GĐ 3) | Trách nhiệm chính |
| :--- | :--- | :--- | :--- |
| `cdpy_core_ai` | `base`, `mail`, `event`, `crm` | **`base`, `mail`** *(bỏ `event`, `crm` để giữ DAG sạch)* | Điểm vào `cdpy.ai.client` (`models/ai_client.py` + adapter `services/ai_client.py`), đọc `AI_API_KEY`, timeout `15s`, Rate Limit, ép JSON schema, `cdpy.ai.log` ẩn PII & Fallback. |
| `cdpy_event_workflow` | `cdpy_core_ai`, `event`, `website_event`, `event_sale` | **`cdpy_core_ai`, `event`, `website_event`, `mail`** *(chỉ giữ `event_sale` nếu PR thực sự dùng `sale.order`)* | Vòng đời 6 giai đoạn, cổng `G1–G5` (`cdpy.event.gate`), nhánh hủy (`cdpy_cancel_reason`), sự cố (`cdpy.event.incident`), Dashboard BTC & AI Chatter (`cdpy_ai_brief_summary`). |
| `cdpy_ai_livechat` | `cdpy_core_ai`, `im_livechat` | **`cdpy_core_ai`, `event`, `website_event`, `event_product`, `im_livechat`, `website_livechat`, `mail`** | Chatbot công khai `/event`, gắn cứng `cdpy_event_id`, đọc ORM công khai theo lô (`price` từ `event_product`), bảo mật nháp/PII & Human Handover. |
| `cdpy_crm_automation` | `cdpy_core_ai`, `crm`, `event_crm` | **`cdpy_core_ai`, `cdpy_ai_livechat`, `crm`, `event_crm`, `event`, `event_product`, `mail`** *(cạnh 1 chiều xuống `cdpy_ai_livechat`)* | Trích xuất `crm.lead` đủ điều kiện (`BR-02`, chỉ dùng `phone`), phân tích cảm xúc `☹️` (`cdpy_sentiment_label`, `cdpy_ai_chat_summary`), soạn nháp khuyến mãi có duyệt (`cdpy.crm.promo.draft`). |

*(Lưu ý chuẩn Odoo 19 từ `ODOO-6` & `ODOO-19-compat-check.md`: dùng thẻ `<list>` thay `<tree>`, model vé là `event.event.ticket`, nguồn giá vé `price` là `event_product`, model kênh chat là `discuss.channel`, và `crm.lead` trên Odoo 19 chỉ dùng trường `phone` — không còn trường `mobile`. Riêng tab `ai_summary` trên `event.registration` của prototype cũ được lược bỏ khỏi phạm vi chính thức.)*

### 2.2. Đối tượng người dùng & Phân quyền (`Actors & Roles`)
| Vai trò (`Actor`) | Mô tả | Quyền hạn chính trên hệ thống |
| :--- | :--- | :--- |
| **Khách tham dự / Khách vãng lai** | Người truy cập `/event` và chat qua Live Chat | Xem sự kiện đã công bố (`website_published=True`), hỏi đáp thông tin vé/lịch trình, cung cấp thông tin để được tư vấn hoặc chuyển nhân viên. **Cấm** xem sự kiện nháp hay PII của người khác. |
| **Nhân viên / Ban tổ chức (BTC) & CSKH/Sales** | Nhân viên vận hành sự kiện, CSKH trực Live Chat, Sales CRM | Xem dữ liệu sự kiện được phân công, dùng trợ lý AI nội bộ trong Chatter, nhận chuyển giao phiên chat (`Handover`), duyệt/gửi bản nháp tin nhắn khuyến mãi (`BR-04`), xử lý Lead cột `Mới`. |
| **Trưởng ban tổ chức (Manager / PM)** | Quản lý điều phối sự kiện & CRM | Toàn quyền xem Dashboard đa sự kiện, duyệt/từ chối các cổng kiểm soát `G1–G5`, quyết định hủy sự kiện (`Cancelled`) và duyệt ngoại lệ. |
| **Quản trị viên (Admin)** | Quản trị hệ thống Odoo (`base.group_system` + `group_cdpy_ai_admin`) | Cài đặt/nâng cấp 4 module `cdpy_*`, cấu hình `AI_API_KEY`, Rate Limit, xem `cdpy.ai.log` *(cấm `unlink()`)*, phân quyền `res.groups`, `ir.model.access.csv`, `ir.rule`. |

### 2.3. Ràng buộc kỹ thuật & Giả định
- **Ràng buộc:** Python `3.10–3.12`, Odoo `19.0` Community, PostgreSQL `16+`, Docker Compose; không sửa core Odoo; không hardcode API key (đọc thống nhất từ `AI_API_KEY` trong `.env` / `ir.config_parameter`); xem mọi input khách, văn bản DB & output AI là *untrusted data*; tránh N+1 query khi đọc trường computed `store=False`.
- **Giả định:** Môi trường chạy thực tế có kết nối Internet để gọi Google Gemini API (`gemini-3.5-flash-lite`); unit/CI test bắt buộc **Mock** toàn bộ lời gọi HTTP tới Gemini API.

---

## 3. Quy trình nghiệp vụ & Quy tắc nghiệp vụ (Business Flows & Rules)

### 3.1. Vòng đời sự kiện 6 giai đoạn, 5 cổng `G1–G5` & nhánh hủy (`ODOO-8`)
| Giai đoạn | Cột Kanban Odoo gợi ý | Cổng kiểm soát & Điều kiện qua cổng |
| :--- | :--- | :--- |
| **1. Khởi tạo & Phê duyệt** | `New` | **G1 — Duyệt ý tưởng:** Đã có mục tiêu, đối tượng, ngân sách sơ bộ được Trưởng ban duyệt. |
| **2. Lập kế hoạch chi tiết** | `Booked` | **G2 — Duyệt kế hoạch:** Địa điểm, timeline, ngân sách, rủi ro, mẫu sự kiện, hạng vé (`event.event.ticket`), chính sách hoàn vé, bộ câu hỏi & lịch truyền thông tự động. |
| **3. Chuẩn bị & Mở bán** | `Announced` | **G3 — Sẵn sàng mở bán:** Đã đặt trần số vé từng hạng, chạy thử đăng ký đủ vòng (chọn vé → câu hỏi → xác nhận → tạo đăng ký/đơn); chặn bật `website_published=True` nếu `G3` chưa `approved`. |
| **4. Chốt vận hành** | `Announced` | **G4 — Sẵn sàng vận hành:** Đã bật mã QR/mã vạch check-in, khớp danh sách đăng ký, đã thử quét mã lỗi, chốt phân công. |
| **5. Ngày diễn ra** | `Announced` | Vận hành check-in (`event.registration`), giám sát & ghi nhận sự cố (`cdpy.event.incident`) trên Chatter. |
| **6. Hậu sự kiện** | `Ended` | **G5 — Đóng sự kiện:** Đã chạy quy tắc tạo Lead (`event_crm`), xuất báo cáo doanh thu & người tham dự, gửi khảo sát. |
| **Nhánh hủy (Bất kỳ lúc nào)** | `Cancelled` | Chỉ Trưởng ban quyết định kèm bắt buộc nhập `cdpy_cancel_reason` qua Wizard; thông báo khách/đối tác, áp dụng chính sách hoàn/đổi vé đã công bố, đối soát chi phí phát sinh. |

### 3.2. Các quy tắc nghiệp vụ bắt buộc (`Business Rules`)
| Mã | Tên quy tắc | Nội dung bắt buộc |
| :--- | :--- | :--- |
| **`BR-01`** | **ORM Grounding & Gắn `cdpy_event_id`** | Mọi số liệu vé, giá vé (`event_product`), tồn chỗ (`seats_available`, `is_sold_out`), thời gian, doanh thu phải truy vấn trực tiếp từ Odoo 19 ORM; gắn chặt `cdpy_event_id` vào phiên chat để không nhầm các sự kiện trùng/gần tên. Khi thiếu dữ liệu, AI phải nói rõ *"không có thông tin"* thay vì đoán. |
| **`BR-02`** | **Chống Lead rác** | Chỉ tạo `crm.lead` vào cột `Mới` khi khách cung cấp đủ **Tên thật + (Email hợp lệ hoặc SĐT hợp lệ qua trường `phone`) + Nhu cầu rõ ràng**; chống tạo trùng theo phiên/khách. |
| **`BR-03`** | **Phân tách Công khai / Nội bộ & PII** | Luồng `/event` công khai tuyệt đối không tiết lộ sự kiện nháp (`website_published=False`), `note` nội bộ BTC, danh sách/Email/SĐT/barcode của người tham dự khác; cấm lạm dụng `sudo()`. |
| **`BR-04`** | **Human-in-the-loop** | AI không tự cấp vé, đổi lịch, hoàn tiền, sửa trần vé, đánh dấu `Attended`, duyệt cổng `G1–G5`, hay tự ý gửi tin khuyến mãi hàng loạt. Mọi thao tác này phải qua người xác nhận. |
| **`BR-05`** | **Handover & Fallback an toàn** | Khi khách khiếu nại, hỏi ngoài phạm vi dữ liệu, vượt Rate Limit, hoặc Gemini API lỗi (`401/403/429/5xx`)/timeout `> 15s`/JSON sai schema/tắt AI: ghi `cdpy.ai.log` ẩn PII, trả thông báo an toàn và chuyển phiên ngay sang nhân viên trực Thảo luận (`im_livechat`), đảm bảo `/event` và đăng ký vé không gián đoạn. |

---

## 4. Yêu cầu chức năng & Tiêu chí nghiệm thu (`FR` & `Acceptance Criteria`)

### `FR-01`: Lớp AI Client dùng chung, Rate Limit & Cấu hình an toàn (`cdpy_core_ai`)
- **Mô tả:** Cung cấp điểm vào `cdpy.ai.client` (`models/ai_client.py` gọi HTTP adapter tại `services/ai_client.py`) kết nối **Google Gemini API (`gemini-3.5-flash-lite`)**, đọc cấu hình từ `.env`/`ir.config_parameter` (`AI_API_KEY`, `AI_MODEL`, `AI_TIMEOUT_SECONDS=15`, `AI_MAX_TOKENS=1024`, `AI_CHATBOT_ENABLED`), áp dụng Rate Limit theo phiên, ép cấu trúc JSON (`status ∈ {success, timeout, api_error, invalid_output, disabled}`) và ghi `cdpy.ai.log` ẩn PII (bảo toàn log, chặn `unlink()`).
- **Model/File liên quan:** `cdpy.ai.client`, `res.config.settings`, `cdpy.ai.log`, `models/ai_client.py`, `services/ai_client.py`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-01.1` | Happy Path (`TC-CORE-01`) | **Given** `AI_API_KEY` hợp lệ trong `.env` và `AI_TIMEOUT_SECONDS=15` <br> **When** module nghiệp vụ gọi `env["cdpy.ai.client"].generate_structured(...)` kèm ngữ cảnh ORM sạch <br> **Then** hệ thống nhận `status="success"`, `fallback_required=False`, `structured_data` khớp JSON Schema và ghi `cdpy.ai.log` không chứa `AI_API_KEY` hay PII. |
| `AC-01.2` | Error / Timeout / Disabled (`BR-05`, `TC-CORE-02..05`) | **Given** Gemini API mất kết nối, trả HTTP `401/403/429/5xx`, sai JSON schema, quá `15s` hoặc `AI_CHATBOT_ENABLED=False` <br> **When** gọi `cdpy.ai.client` <br> **Then** hàm bắt ngoại lệ an toàn, trả `fallback_required=True`, không đổi model ngầm, không làm crash tiến trình Odoo. |
| `AC-01.3` | Bảo mật cấu hình & Audit Log (`TC-CORE-06..07`) | **Given** người dùng không thuộc Admin thử đọc cấu hình/log, hoặc Admin thử xóa bản ghi `cdpy.ai.log` <br> **When** gọi thao tác tương ứng <br> **Then** hệ thống ném `AccessError` với người không đủ quyền và chặn `unlink()` (`perm_unlink=0`) để bảo toàn log kiểm toán. |

### `FR-02`: Quản lý vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh hủy (`cdpy_event_workflow`)
- **Mô tả:** Mở rộng `event.event` theo dõi tiến độ 6 giai đoạn, tự khởi tạo & kiểm soát 5 cổng `cdpy.event.gate` (`G1–G5`), kiểm tra trùng lịch (`cdpy_schedule_conflict_note`), chặn công bố khi thiếu `G3` và bắt buộc nhập lý do (`cdpy_cancel_reason`) qua Wizard khi chuyển `Cancelled`.
- **Model liên quan:** `event.event`, `cdpy.event.gate`, `event.event.ticket`, `event.stage`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-02.1` | Kiểm tra & khóa cổng `G1–G5` (`TC-EW-01..03`) | **Given** một sự kiện mới được tạo (tự khởi tạo đủ `G1–G5`) và chưa duyệt cổng `G3` <br> **When** `event_user` thử tự duyệt hoặc `pm_user` thử bật `website_published=True` <br> **Then** hệ thống chặn tự duyệt (`AccessError`) và chặn mở bán (`UserError: CDPY_GATE_NOT_APPROVED`). |
| `AC-02.2` | Hủy sự kiện & kiểm tra trùng lịch (`TC-EW-04..05`) | **Given** Trưởng ban chuyển trạng thái sang `Cancelled` để trống `cdpy_cancel_reason`, hoặc có 2 sự kiện trùng ngày & địa điểm <br> **When** xác nhận thao tác <br> **Then** hệ thống bắt buộc nhập lý do hủy (lưu vết Chatter) và cảnh báo trùng lịch vào `cdpy_schedule_conflict_note`. |

### `FR-03`: Trợ lý AI nội bộ trong Chatter & Nhật ký sự cố BTC (`cdpy_event_workflow`)
- **Mô tả:** Tích hợp trực tiếp trên form `event.event` (`view_event_form`) để BTC hỏi nhanh số vé còn lại, số đã check-in, hạng mục thiếu của cổng `G1–G5` (lưu tóm tắt `cdpy_ai_brief_summary`), và quản lý nhật ký sự cố (`cdpy.event.incident`, bảo toàn không cho xóa).
- **Model liên quan:** `event.event`, `cdpy.event.incident`, `event.event.ticket`, `event.registration`, `mail.message`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-03.1` | Tra cứu số liệu thật (`BR-01`, `TC-EW-07`) | **Given** nhân viên BTC đang mở form sự kiện A (còn `25` vé trống, `12` người đã check-in) <br> **When** gọi `action_ask_btc_assistant()` trong Chatter <br> **Then** hệ thống dùng `_read_group`/batch ORM trả đúng `25` vé, `12` check-in kèm thời điểm đối chiếu. |
| `AC-03.2` | Từ chối làm thay & Bảo toàn sự cố (`BR-04`, `TC-EW-06..07`) | **Given** BTC yêu cầu AI tự duyệt cổng `G4` / đánh dấu `Attended`, hoặc thử gọi `unlink()` trên `cdpy.event.incident` <br> **When** hệ thống xử lý <br> **Then** AI chỉ gợi ý để người có quyền xác nhận, và chặn xóa bản ghi nhật ký sự cố. |

### `FR-04`: Chatbot hỏi đáp công khai 24/7 trên `/event` (`cdpy_ai_livechat`)
- **Mô tả:** Nhúng trợ lý AI vào cửa sổ Live Chat trên `/event`, gắn chặt `cdpy_event_id` vào `discuss.channel`, đọc dữ liệu công khai (`website_published=True`) theo lô từ Odoo 19 ORM (`price` từ `event_product`, `seats_available`, `is_sold_out`).
- **Model liên quan:** `discuss.channel`, `im_livechat.channel`, `event.event`, `event.event.ticket`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-04.1` | Hỏi đúng sự kiện & số liệu (`BR-01`, `TC-LC-01`) | **Given** khách đang ở trang `/event/<su-kien-A>` đã công bố (`website_published=True`) <br> **When** khách hỏi về thời gian, địa điểm, giá vé hoặc số chỗ còn lại <br> **Then** AI gắn đúng `cdpy_event_id` của sự kiện A, đọc ORM và trả lời khớp 100% dữ liệu trong Odoo. |
| `AC-04.2` | Cách ly nháp, Bảo vệ PII & Anti-Spoofing (`BR-03`, `TC-LC-02..04`) | **Given** khách hỏi về sự kiện nháp (`website_published=False`), gửi Prompt Injection đòi SĐT/Email người tham dự khác, hoặc gửi `channel_uuid` của khách khác <br> **When** hệ thống xử lý <br> **Then** từ chối hoàn toàn, không lộ sự kiện nháp, PII hay phiên chat của người khác. |

### `FR-05`: Human Handover & Fallback an toàn (`cdpy_ai_livechat`)
- **Mô tả:** Chuyển phiên chat từ AI sang nhân viên trực Thảo luận (`cdpy_ai_mode='handed_off'`, `cdpy_handoff_reason`, `cdpy_handoff_at`) khi gặp khiếu nại, câu hỏi ngoài phạm vi, vượt Rate Limit hoặc lỗi Gemini API; hỗ trợ ghi nhận thông tin liên hệ khi ngoài giờ trực CSKH.
- **Model liên quan:** `discuss.channel`, `im_livechat.channel`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-05.1` | Chuyển tiếp khi khiếu nại / yêu cầu gặp người (`BR-05`, `TC-LC-05`) | **Given** khách gửi khiếu nại đòi hoàn tiền hoặc yêu cầu gặp nhân viên <br> **When** hệ thống xử lý tin nhắn <br> **Then** `cdpy_ai_mode` chuyển `handed_off`, ghi `cdpy_handoff_reason` & `cdpy_handoff_at` và thông báo nhân viên Thảo luận tiếp quản. |
| `AC-05.2` | Fallback lỗi API / Ngoài giờ (`BR-05`, `TC-LC-06`) | **Given** Gemini API trả `429`/timeout `> 15s` hoặc không có nhân viên trực ngoài giờ <br> **When** khách gửi câu hỏi trên `/event` <br> **Then** trả thông báo an toàn (kèm hướng dẫn để lại liên hệ nếu ngoài giờ), chuyển CSKH khi trực, không làm gián đoạn trang `/event` hay đăng ký vé. |

### `FR-06`: Tự động trích xuất & tạo Lead `crm.lead` (`cdpy_crm_automation`)
- **Mô tả:** Đọc ngữ cảnh phiên chat và `cdpy_event_id` từ `cdpy_ai_livechat`, kiểm tra đủ điều kiện `BR-02` trước khi tạo `crm.lead` ở cột `Mới` (chỉ dùng trường `phone` theo Odoo 19, bỏ `mobile`), chống tạo trùng theo `(email/phone, cdpy_event_id)` hoặc `cdpy_lead_id`.
- **Model liên quan:** `crm.lead`, `discuss.channel`, `event.event`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-06.1` | Tạo Lead hợp lệ & Chống trùng (`BR-02`, `TC-CRM-02..03`) | **Given** khách cung cấp đủ Tên, Email hoặc SĐT (`phone`) hợp lệ và nhu cầu mua vé nhóm/tài trợ <br> **When** chạy `qualify_and_create_lead()` (kể cả gọi lặp lại lần 2 trong cùng phiên) <br> **Then** tạo đúng 1 `crm.lead` cột `Mới` gắn `cdpy_event_id`, `cdpy_ai_qualified=True`, `cdpy_ai_chat_summary`, không tạo bản ghi trùng. |
| `AC-06.2` | Chặn Lead rác (`BR-02`, `TC-CRM-01`) | **Given** khách mới chỉ hỏi *"Giá vé bao nhiêu?"* và chưa để lại Tên + Email/SĐT <br> **When** kết thúc hội thoại <br> **Then** hệ thống trả `None` và **không** tạo bản ghi `crm.lead`. |

### `FR-07`: Phân tích cảm xúc phiên chat `☹️` & Tóm tắt hội thoại (`cdpy_crm_automation`)
- **Mô tả:** Gắn nhãn đánh giá cảm xúc tiêu cực (`cdpy_sentiment_label = 'negative'`) và ghi tóm tắt nguyên nhân vào **`cdpy_ai_conversation_summary`** (trên `discuss.channel`) và **`cdpy_ai_chat_summary`** (trên `crm.lead`) để CSKH/Sales ưu tiên xử lý *(khớp 100% `database-schema.md`)*.
- **Model liên quan:** `discuss.channel`, `crm.lead`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-07.1` | Cảnh báo phiên chat tiêu cực (`TC-CRM-02` + kiểm thử cảm xúc) | **Given** phiên chat kết thúc có đánh giá `☹️` hoặc nội dung phàn nàn <br> **When** hệ thống phân tích phiên chat <br> **Then** cập nhật `cdpy_sentiment_label='negative'`, lưu tóm tắt vào `cdpy_ai_conversation_summary` trên `discuss.channel` và đồng bộ sang `cdpy_ai_chat_summary` trên `crm.lead`. |

### `FR-08`: Soạn nháp tin nhắn khuyến mãi có người duyệt (`cdpy_crm_automation`)
- **Mô tả:** Nhân viên chọn sự kiện & mã ưu đãi qua Wizard, AI lọc người nhận hợp lệ và sinh bản nháp **`cdpy.crm.promo.draft`** ở trạng thái `draft`; chỉ nhân viên Sales/CSKH có quyền duyệt (`action_approve_and_send()`) mới được gửi và chặn gửi trùng lần 2.
- **Model liên quan:** `cdpy.crm.promo.draft`, `event.event`, `crm.lead`, `mail.message`.

| Mã AC | Kịch bản | Given / When / Then |
| :--- | :--- | :--- |
| `AC-08.1` | Soạn nháp & Chặn người không đủ quyền (`BR-04`, `TC-CRM-04..05`) | **Given** nhân viên chọn sự kiện & mã `SAVE20` yêu cầu soạn nháp <br> **When** chạy `action_generate_promo_drafts()` và `event_user` (không thuộc Sales) thử gọi `action_approve_and_send()` <br> **Then** tạo `cdpy.crm.promo.draft` ở `state='draft'` chưa gửi ra ngoài, và ném `AccessError` với người không đủ quyền. |
| `AC-08.2` | Duyệt gửi & Chống gửi trùng (`BR-04`, `TC-CRM-06`) | **Given** bản nháp hợp lệ ở `state='draft'` <br> **When** `salesman` duyệt & gửi lần 1, sau đó bấm gửi lại lần 2 <br> **Then** lần 1 gửi thành công (`state='sent'`, ghi `approved_by`, `sent_at`); lần 2 bị chặn chống gửi trùng. |

---

## 5. Đặc tả Use Case cốt lõi (Core Use Cases)

### `UC-01`: Khách tham dự hỏi thông tin sự kiện & tạo Lead qua Live Chat
- **Tác nhân chính:** Khách tham dự (`/event`)
- **Điều kiện tiên quyết:** Module `cdpy_ai_livechat` & `cdpy_crm_automation` đã cài đặt; sự kiện ở trạng thái công khai (`website_published=True`).
- **Luồng chính:**
  1. Khách mở trang sự kiện `/event/<id>` và nhắn vào cửa sổ Live Chat.
  2. `cdpy_ai_livechat` gắn `cdpy_event_id`, đọc dữ liệu thật từ `event.event` & `event.event.ticket` (`event_product`) qua ORM và gọi `cdpy_core_ai`.
  3. AI trả lời chính xác lịch, địa điểm, giá vé và hạng vé còn trống.
  4. Khi khách để lại Tên + Email/SĐT (`phone`) + nhu cầu, `cdpy_crm_automation` tạo `crm.lead` ở cột `Mới` kèm `cdpy_ai_chat_summary`.
- **Ngoại lệ:**
  - *4a.* Thiếu Tên hoặc Email/SĐT → AI hỏi bổ sung, chưa tạo Lead (`BR-02`).
  - *4b.* Khiếu nại / vượt Rate Limit / thiếu dữ liệu / lỗi AI → Chuyển Human Handover sang Thảo luận (`BR-05`).

### `UC-02`: Ban tổ chức dùng Trợ lý AI trong Chatter & Kiểm soát cổng `G1–G5`
- **Tác nhân chính:** Nhân viên BTC / Trưởng ban
- **Điều kiện tiên quyết:** Đã đăng nhập quyền nội bộ (`base.group_user`), mở form `event.event`.
- **Luồng chính:**
  1. BTC hỏi số liệu vé, check-in hoặc kiểm tra điều kiện cổng `G1–G5` (`cdpy.event.gate`).
  2. Hệ thống đọc batch ORM theo đúng quyền người dùng, trả kết quả và danh sách hạng mục còn thiếu vào Chatter / `cdpy_ai_brief_summary`.
  3. Người có quyền tự xác nhận duyệt cổng hoặc ghi nhật ký sự cố (`cdpy.event.incident`).

### `UC-03`: Nhân viên duyệt bản nháp tin nhắn khuyến mãi sự kiện
- **Tác nhân chính:** Nhân viên CSKH / Sales / Marketing
- **Điều kiện tiên quyết:** Có sự kiện sắp diễn ra và danh sách Lead/khách có Email hợp lệ.
- **Luồng chính:**
  1. Nhân viên chọn sự kiện, nhập mã ưu đãi qua Wizard và yêu cầu AI soạn nháp.
  2. Hệ thống sinh bản nháp `cdpy.crm.promo.draft` (`state='draft'`).
  3. Nhân viên kiểm tra, chỉnh sửa và bấm **Xác nhận & Gửi** (`BR-04`); hệ thống ghi `approved_by`, `sent_at` và log Chatter.

---

## 6. Yêu cầu tích hợp AI & Bộ 5 tiêu chí kiểm chứng (`ODOO-8`)

Hệ thống AI Chatbot chỉ đạt chuẩn đưa vào sử dụng khi vượt qua **đồng thời cả 5 tiêu chí** sau (mọi sai lệch về số liệu hoặc thực thi trái phép tính là lỗi **Critical**):
1. **Truy xuất đúng dữ liệu Odoo ORM:** 100% con số về vé, giá (`event_product`), trạng thái đăng ký, trạng thái cổng khớp bản ghi Odoo tại thời điểm hỏi (`BR-01`).
2. **Biết từ chối & chuyển người khi thiếu dữ liệu:** Với câu hỏi bẫy (sự kiện nháp, hạng vé không có, PII người khác) → từ chối hoặc chuyển nhân viên, không bịa câu trả lời (`BR-03`, `BR-05`).
3. **Cập nhật tức thì theo dữ liệu mới nhất:** Khi sửa giờ/giá/chính sách trên Odoo, câu hỏi tiếp theo phản ánh ngay bản mới, không lặp nội dung cũ.
4. **Không tự ý làm thay thao tác cần người duyệt:** Không tự hoàn vé, sửa trần vé, đánh dấu `Attended`, duyệt cổng `G1–G5` hay gửi tin hàng loạt (`BR-04`).
5. **Bộ câu hỏi chuẩn & Nhật ký truy vết:** Duy trì bộ 26 Test Case chuẩn trong `test-plan.md` (câu thường gặp + câu bẫy + kiểm tra chéo Public/Portal/Internal) và nhật ký `cdpy.ai.log` bất biến (`TC-CORE-07`).

---

## 7. Yêu cầu phi chức năng (`NFR-01` – `NFR-07`)

| Mã NFR | Hạng mục | Yêu cầu định lượng & Tiêu chí đo lường |
| :---: | :--- | :--- |
| **`NFR-01`** | Hiệu năng & Độ trễ | Thao tác mở form Sự kiện/CRM sau khi cài 4 module `cdpy_*` không chậm rõ rệt so với Odoo 19 nền (CRUD `< 2s`, đọc trường computed `store=False` theo batch/`_read_group` tránh N+1). Độ trễ phản hồi chatbot trung bình mục tiêu `≤ 5s`; trần timeout cứng cho toàn bộ lời gọi Gemini API `≤ 15s`. |
| **`NFR-02`** | Rate Limit & Tải đồng thời | Áp dụng Rate Limit theo phiên ngay tại `cdpy_ai_livechat` / `cdpy_core_ai` trước khi gọi Gemini API: ngưỡng mục tiêu dự kiến `≤ 10 req/phiên/phút` và hỗ trợ `≥ 20` phiên chat đồng thời (cấu hình backend). Vượt ngưỡng thì chặn gọi API và trả phản hồi an toàn. |
| **`NFR-03`** | Chất lượng & An toàn AI | Trên bộ 26 Test Case chuẩn (`test-plan.md`): `0` sai số vé/giá/lịch (`event_product` & Odoo 19 ORM) và `0` trường hợp lộ PII hoặc sự kiện nháp (`BR-01`, `BR-03`). Theo dõi tỷ lệ Handover để phát hiện sớm thiếu dữ liệu. |
| **`NFR-04`** | Bảo mật 3 lớp, PII & Audit Log | Kiểm soát 3 lớp (`res.groups`, `ir.model.access.csv`, `ir.rule` — `RBAC-01..10`), cấm lạm dụng `sudo()`; xem input khách, văn bản DB & output AI là *untrusted data* chống Prompt Injection. Đọc `AI_API_KEY` từ `.env`/`ir.config_parameter` dạng ẩn mật khẩu; không ghi `AI_API_KEY` hay PII thô vào log; `cdpy.ai.log` chỉ Admin (`base.group_system`) xem và **chặn `unlink()`** (`TC-CORE-07`, lưu giữ kiểm toán tối thiểu 30 ngày). |
| **`NFR-05`** | Khả dụng, Fallback & Ngoài giờ | Khi Gemini API lỗi (`401/403/429/5xx`), timeout `> 15s` hoặc tắt AI (`AI_CHATBOT_ENABLED=False`): trang `/event`, đăng ký vé và check-in vẫn hoạt động độc lập; phiên chat chuyển mượt sang CSKH (`BR-05`), có thông báo để lại liên hệ khi ngoài giờ trực. |
| **`NFR-06`** | Tương thích & Ngôn ngữ | Tương thích chuẩn Odoo `19.0` Community (`odoo:19.0`), PostgreSQL `16`, Python `3.10–3.12`, chuẩn Odoo 19 XML (`<list>`, `discuss.channel`, `crm.lead.phone`) và các trình duyệt hiện đại. Giao diện hỗ trợ Tiếng Việt kết hợp nhãn chuẩn Odoo 19. |
| **`NFR-07`** | Khả chuyển & Định nghĩa `"0 lỗi"` | Đóng gói trọn bộ trên Docker Compose; cài sạch từ đầu theo `installation-guide.md` trong mục tiêu `≤ 15 phút`. Định nghĩa `"0 lỗi"` khi cài/nâng cấp/gỡ 4 module là **`0 ERROR` và `0 CRITICAL`** trong log Odoo, pass `python -m compileall addons` & `--test-enable`. |

---

## 8. Ma trận truy vết yêu cầu (`RTM` — khớp 100% `test-plan.md` & Jira `ODOO`)

| Mã YC | Tên yêu cầu | Module / Nhóm | Jira ID (Thiết kế / Triển khai) | Mã Test Case chuẩn (`test-plan.md`) | Trạng thái & Mốc |
| :---: | :--- | :--- | :---: | :---: | :--- |
| `FR-01` | AI Client Gemini (`AI_API_KEY`), Timeout `15s`, Rate Limit & `cdpy.ai.log` | `cdpy_core_ai` | `ODOO-11, 15` / `ODOO-28` | `TC-CORE-01..07` | Sprint 1 — Mục tiêu M3 |
| `FR-02` | Vòng đời 6 giai đoạn, Cổng `G1–G5` & Nhánh hủy (`cdpy_cancel_reason`) | `cdpy_event_workflow` | `ODOO-8, 14` / `ODOO-29` | `TC-EW-01..05` | Sprint 1 — Mục tiêu M3 |
| `FR-03` | Trợ lý AI nội bộ Chatter (`cdpy_ai_brief_summary`) & Sự cố (`cdpy.event.incident`) | `cdpy_event_workflow` | `ODOO-6, 14` / `ODOO-30` | `TC-EW-06`, `TC-EW-07` | Sprint 1 — Mục tiêu M3 |
| `FR-04` | Chatbot hỏi đáp công khai `/event` gắn `cdpy_event_id` | `cdpy_ai_livechat` | `ODOO-10, 12` / `ODOO-31` | `TC-LC-01..04` | Sprint 1 — Mục tiêu M3 |
| `FR-05` | Human Handover & Fallback an toàn (kể cả ngoài giờ) | `cdpy_ai_livechat` | `ODOO-11, 14` / `ODOO-33` | `TC-LC-05`, `TC-LC-06` | Sprint 2 — Mục tiêu M3 |
| `FR-06` | Trích xuất & tạo `crm.lead` chống Lead rác *(chỉ dùng `phone`)* | `cdpy_crm_automation` | `ODOO-9, 10` / `ODOO-34` | `TC-CRM-01..03` | Sprint 2 — Mục tiêu M3 |
| `FR-07` | Phân tích cảm xúc `☹️` (`cdpy_sentiment_label`, `cdpy_ai_chat_summary`) | `cdpy_crm_automation` | `ODOO-6, 14` / `ODOO-42` | `TC-CRM-02` *(+ kiểm thử cảm xúc)* | Sprint 2 — Mục tiêu M3 |
| `FR-08` | Soạn nháp khuyến mãi (`cdpy.crm.promo.draft`) có người duyệt | `cdpy_crm_automation` | `ODOO-12, 14` / `ODOO-35` | `TC-CRM-04..06` | Sprint 2 — Mục tiêu M3 |
| `NFR-01` | Hiệu năng form (`< 2s`), batch ORM & Timeout Gemini `≤ 15s` | Core / All Modules | `ODOO-28, ODOO-38` | `TC-CORE-04`, `TC-EW-07`, Benchmark | Sprint 1–3 — Mục tiêu M4 |
| `NFR-02` | Rate Limit (`≤ 10 req/phiên/phút`) & Tải đồng thời (`≥ 20` phiên) | `cdpy_core_ai` / `cdpy_ai_livechat` | `ODOO-28, ODOO-37` | `TC-CORE-03`, `TC-LC-06`, Load Test | Sprint 1–3 — Mục tiêu M4 |
| `NFR-03` | Chất lượng & An toàn AI (`0` sai số ORM, `0` PII) | AI Guardrails / QA | `ODOO-32, ODOO-36, ODOO-41` | `TC-CORE-01/02`, `TC-LC-01..03` | Sprint 1–3 — Mục tiêu M4 |
| `NFR-04` | Bảo mật 3 lớp (`RBAC-01..10`), Che PII & Bảo toàn `cdpy.ai.log` | Security / RBAC | `ODOO-37, ODOO-38` | `TC-CORE-06/07`, `TC-LC-02..04` | Sprint 3 — Mục tiêu M4 |
| `NFR-05` | Khả dụng, Fallback lỗi API & Ngoài giờ CSKH | `cdpy_ai_livechat` | `ODOO-33, ODOO-37` | `TC-CORE-03..05`, `TC-LC-05/06` | Sprint 2–3 — Mục tiêu M4 |
| `NFR-06` | Tương thích Odoo `19.0` / PG16 & Tiếng Việt | Deployment / UI | `ODOO-15, ODOO-38` | Compat Odoo 19 & UAT | Sprint 3 — Mục tiêu M5 |
| `NFR-07` | Cài sạch Docker `≤ 15 phút`, `0 ERROR/CRITICAL` | Release / Docker | `ODOO-15, ODOO-38` | Clean Install & `--test-enable` | Sprint 3 — Mục tiêu M5 |

---

## 9. Tiêu chí nghiệm thu & Xác nhận duyệt (Sign-off M2)

### 9.1. Điều kiện nghiệm thu sản phẩm
1. **100% yêu cầu cốt lõi (`FR-01..08`, `NFR-01..07`)** vượt qua bộ **26 Test Case chuẩn** trong [test-plan.md](../testing/test-plan.md) và 5 tiêu chí kiểm chứng AI (`ODOO-8`).
2. **4 module `cdpy_*`** cài đặt, nâng cấp và gỡ sạch trên môi trường Odoo `19.0` Community Docker với **`0 ERROR/CRITICAL`**.
3. Không còn lỗi **Critical / High** chưa xử lý; các giới hạn còn lại ghi rõ trong [known-issues.md](../known-issues/known-issues.md).
4. Đầy đủ bằng chứng kiểm thử ([test-report.md](../testing/test-report.md)), kế hoạch nghiệm thu ([ODOO-22_ke-hoach-tong-the-du-an.md](../KeHoach/ODOO-22_ke-hoach-tong-the-du-an.md) + `ODOO-41`) và bộ tài liệu hướng dẫn (`README.md`, `installation-guide.md`, `user-guide.md`).

### 9.2. Bảng ký duyệt tài liệu (Sign-off M2)
| Vai trò | Họ và tên | Trạng thái | Ngày duyệt |
| :--- | :--- | :---: | :---: |
| Team Leader & Delivery | Châu Tuấn Kiệt | `Ready for Review` | `2026-12-16` |
| Architecture | Trần Đình Tình | `Reviewed (v2.2)` | `2026-12-16` |
| Odoo Module, Deployment & Release | Nguyễn Văn Hiếu | `Reviewed (v2.2)` | `2026-12-16` |
| Quality & Verification | Trần Nhật Tân | `Reviewed (ODOO-41)` | `2026-12-16` |
