# Kế Hoạch Phát Triển Hoàn Thiện Dự Án — Báo Cáo Buổi 3 (Mentor Review)

* **Môn học:** Chuyên đề Python (ITC × Kiến Vua / Antking)
* **Tên đề tài:** **Hệ thống Quản lý Sự kiện & Chăm sóc Khách hàng tích hợp AI Chatbot trên Odoo Community**
* **Loại sản phẩm:** **Installable Odoo Community Custom Module** *(kết hợp module `event` + `crm` + AI API)*
* **Nhóm thực hiện (4 thành viên):**
  * **Châu Tuấn Kiệt** — *Team Leader & Delivery*
  * **Trần Đình Tình** — *Architecture*
  * **Nguyễn Văn Hiếu** — *Odoo Module, Deployment & Release*
  * **Trần Nhật Tân** — *Quality & Verification*
* **Jira Board:** https://chuyende-python-odoo.atlassian.net/jira/software/projects/ODOO/boards/2

---

## 1. Khám phá nghiệp vụ & Lý do chọn đề tài (So sánh 3 mảng Odoo)

| Tiêu chí | 1. Quản lý Sự kiện + CRM (`event`, `crm`) ✅ *(Chọn)* | 2. Bán hàng & Kho (`sale_management`, `stock`) | 3. Hỗ trợ & Dự án (`project`, `website`) |
| :--- | :--- | :--- | :--- |
| **Bài toán thực tế** | Khách hỏi thông tin/vé sự kiện nhiều; BTC cần theo dõi check-in, thiết bị, sự cố và chuyển đổi khách VIP/nhà tài trợ sang CRM. | Tra cứu giá, tồn kho, báo giá sản phẩm. | Tiếp nhận yêu cầu hỗ trợ, tạo task dự án. |
| **Độ phù hợp Odoo Community** | **Cao:** Có sẵn `event` và `crm` miễn phí trên bản Community, cấu trúc dữ liệu rõ ràng (`event.event`, `event.registration`, `crm.lead`). | **Cao:** Có sẵn nhưng kịch bản chatbot bán hàng/kho khá phổ biến, ít điểm nhấn quy trình. | **Trung bình:** Module Helpdesk chuyên sâu nằm ở bản Enterprise, bản Community bị hạn chế. |
| **Đóng góp của AI Chatbot** | Phục vụ cả **2 nhóm**: Khách tham dự (hỏi lịch, giá vé, đăng ký) & Ban tổ chức (hỏi số liệu, nhắc cổng `G1–G5`, ghi nhận sự cố). | Chủ yếu hỗ trợ tra cứu tồn kho & báo giá. | Chủ yếu phân loại ticket đơn giản. |
| **Tính khả thi (19 buổi)** | **Rất phù hợp** nếu giới hạn scope tập trung vào `Events + CRM + AI Chatbot`. | Phù hợp nhưng dễ trùng lặp ý tưởng giữa các nhóm. | Cần tự viết lại nhiều phần của Helpdesk. |

> **Kết luận:** Chọn đề tài **Quản lý Sự kiện (`event`) + CRM (`crm`) + AI Chatbot**, kế thừa quy trình chuẩn 6 giai đoạn & 5 cổng kiểm soát (`G1–G5`) do nhóm đã khảo sát, thu gọn phạm vi để hoàn thiện trọn vẹn trong 19 buổi.

---

## 2. Định hướng sản phẩm & Tích hợp AI (Kiến trúc tổng thể)

### 2.1. Sản phẩm cài đặt trên Odoo Community
* **Module nền sử dụng:** `event` (Sự kiện, Loại vé, Người đăng ký, Check-in), `crm` (Lead, Opportunity, Pipeline chăm sóc khách VIP/tài trợ).
* **Custom Module của nhóm (dự kiến: `event_ai_assistant`):** Đóng gói chuẩn Odoo (`__manifest__.py`, `models/`, `views/`, `security/`, `controllers/` nếu cần), cài đặt/gỡ cài đặt sạch trên Odoo Community.

### 2.2. Hai luồng AI Chatbot cốt lõi
1. **Luồng 1 — Trợ lý cho Khách tham dự / Đối tác:**
   * Hỏi đáp tự nhiên về sự kiện (thời gian, địa điểm, lịch trình, loại vé còn trống, chính sách hoàn vé) → **truy vấn trực tiếp từ Odoo ORM**, không để AI tự bịa số liệu.
   * Thu thập nhu cầu & thông tin liên hệ → xác nhận lại với khách → tạo bản ghi đăng ký nháp hoặc `CRM Lead` trong Odoo.
   * Khi gặp câu hỏi ngoài dữ liệu hoặc khiếu nại → **Human Handover** (chuyển cho nhân viên tư vấn).
2. **Luồng 2 — Trợ lý cho Ban tổ chức (BTC):**
   * Tra cứu nhanh số liệu bằng tiếng Việt (*"Sự kiện A còn bao nhiêu vé?"*, *"Có bao nhiêu khách đã check-in?"*).
   * Nhắc việc theo các cổng kiểm soát (`G1–G5`), hỗ trợ ghi nhận nhật ký sự cố và tổng hợp báo cáo nháp hậu sự kiện.
   * **Mở rộng nâng cao:** Tự gắn Tag & sao ưu tiên Lead trong CRM; gợi ý mô tả sự kiện & cảnh báo trùng lịch; phân tích phiên Live Chat bị `☹️` & câu hỏi lặp lại; soạn tin nhắc lịch trước giờ diễn ra.

### 2.3. Nguyên tắc an toàn AI (AI Guardrails)
* **Read-only mặc định:** AI chỉ đọc dữ liệu theo đúng quyền hạn của người dùng.
* **Human-in-the-loop:** Mọi thao tác ghi nhạy cảm (tạo Lead/đơn chính thức, sửa giá/số lượng vé, hủy vé, gửi thông báo hàng loạt) bắt buộc qua bước xác nhận của nhân viên.
* **Fallback & Logging:** Ghi log đầy đủ lịch sử hội thoại/lỗi API; khi AI API lỗi hoặc timeout (`> 15s`), trả thông báo an toàn và chuyển nhân viên, không làm crash Odoo.

---

## 3. Hiện trạng Workspace & Công cụ làm việc

| Hạng mục | Công cụ / Trạng thái | Ghi chú |
| :--- | :--- | :--- |
| **Task Management** | **Jira Cloud** (`ODOO` — Kanban 5 cột: `Backlog → In Progress → Review → Blocked → Done`) | Đã khởi tạo & lên danh sách task GĐ 1 |
| **Source Control** | **GitHub Repository** (3 tầng: `main ← develop ← <type>/<JIRA-ID>_<tên-ngắn>`) | Không push trực tiếp `main`/`develop`; PR cần review `git diff` |
| **Môi trường Odoo** | **Odoo Community** (Docker `odoo:18.0` + `postgres:16` / Local) | Đã cài chạy thử và kích hoạt module `Events` |
| **AI API** | **Gemini API** (Google AI Studio) qua biến môi trường `.env` | Không hardcode key; chỉ commit `.env.example` |
| **Tài liệu & Context** | `AGENTS.md`, `Team_Rules.md`, `SRS` (chuẩn ISO 29148 tinh gọn), `docs/` | Đã chuẩn bị sẵn khung chuẩn doanh nghiệp |

---

## 4. Lộ trình phát triển hoàn thiện dự án (19 Buổi — 5 Giai đoạn)

### Giai đoạn 1: Khởi tạo, Khám phá & Thiết lập Workspace (Buổi 1 – Buổi 3)
* **Mục tiêu:** Chốt đội hình, công cụ, quy tắc nhóm và đề tài duy nhất.
* **Đầu việc:** Cài đặt Odoo Community & thử AI API (D1); Lập nhóm, dựng Jira, khảo sát mảng nghiệp vụ (D2); Hoàn thiện Git repo, `AGENTS.md`, `Team_Rules.md`, Timeline 19 buổi và chốt đề tài (D3).
* **Milestone M1 (D3):** Mentor Review — Duyệt đề tài, Workspace và Kế hoạch 19 buổi.

### Giai đoạn 2: Phân tích yêu cầu (`SRS`) & Thiết kế kiến trúc (Buổi 4 – Buổi 6)
* **Mục tiêu:** Chốt phạm vi MVP, mô hình dữ liệu và dựng khung Custom Module.
* **Đầu việc:**
  * **Buổi 4:** Viết `SRS` chi tiết (Actors, Business Rules, Functional Requirements `FR-01..FR-xx` kèm Acceptance Criteria `Given-When-Then`).
  * **Buổi 5:** Thiết kế kiến trúc (`architecture.md`), ERD mở rộng của `event`/`crm`, và đặc tả API AI (`api-integration.md`).
  * **Buổi 6:** Khởi tạo khung module `odoo_addons/event_ai_assistant/` (`__manifest__.py`, `models/`, `views/`, `security/`) cài đặt thành công trên Odoo Community.
* **Milestone M2 (D6):** Duyệt `SRS`, `architecture.md` và khung module cài đặt được.

### Giai đoạn 3: Phát triển Module Odoo & Tích hợp AI Chatbot (Buổi 7 – Buổi 13)
*(Chia nhỏ thành từng thẻ Jira và từng PR độc lập; ưu tiên lõi Odoo trước, AI sau.)*
* **Buổi 7 – 8 (Lõi dữ liệu & Phân quyền Odoo):**
  * Kế thừa/mở rộng model `event.event`, `event.registration`, `crm.lead` (nếu cần).
  * Tạo model lưu phiên chat & lịch sử tin nhắn, cấu hình AI Prompt/API, nhật ký sự cố.
  * Thiết lập `ir.model.access.csv`, `ir.rule` và giao diện Views (Form/List/Kanban).
* **Buổi 9 – 10 (Tích hợp AI API & Truy vấn Odoo ORM):**
  * Viết service gọi AI API an toàn (timeout, retry, xử lý lỗi, không lộ API key).
  * Xây dựng lớp lấy ngữ cảnh dữ liệu sự kiện/vé/CRM từ Odoo ORM truyền vào prompt (chống ảo giác số liệu).
* **Buổi 11 – 12 (Luồng Chatbot hoàn chỉnh & Human-in-the-loop):**
  * Hoàn thiện luồng Khách hỏi đáp → Thu thập thông tin → Xác nhận tạo Lead/Đăng ký.
  * Hoàn thiện luồng BTC hỏi số liệu nhanh & nhắc việc theo cổng kiểm soát.
  * Xây dựng nút/trạng thái **Human Handover** và **Human Approval**.
* **Buổi 13 (Tích hợp & Chạy thử End-to-End):**
  * Ghép toàn bộ luồng từ giao diện Odoo ↔ Service AI ↔ Odoo ORM.
* **Milestone M3 (D13):** Demo bản **MVP** chạy xuyên suốt end-to-end.

### Giai đoạn 4: Kiểm thử, Sửa lỗi & Tối ưu (Buổi 14 – Buổi 16)
* **Buổi 14:** Lập `test-plan.md`, viết test case (happy path, validation, phân quyền, lỗi mất mạng/AI API timeout).
* **Buổi 15:** Chạy test thực tế, log bug lên Jira (*Tóm tắt → Bước tái hiện → Ảnh/Log → Nguyên nhân*), tổng hợp `known-issues.md` và sửa bug.
* **Buổi 16:** Kiểm tra lại toàn bộ Acceptance Criteria, hoàn thiện `test-report.md` và thực hiện **Code Freeze**.
* **Milestone M4 (D16):** Đạt 100% yêu cầu `Must-have`, không còn bug nghiêm trọng.

### Giai đoạn 5: Đóng gói, Triển khai & Bàn giao (Buổi 17 – Buổi 19)
* **Buổi 17:** Hoàn thiện bộ tài liệu: `README.md`, `installation-guide.md`, `user-guide.md`, `deployment-guide.md`, `release-notes.md`.
* **Buổi 18:** Test cài đặt sạch (fresh install) và nâng cấp (upgrade) module trên môi trường Docker/Odoo mới; tổng duyệt kịch bản demo & slide thuyết trình.
* **Buổi 19:** Bảo vệ đồ án & bàn giao sản phẩm cuối kỳ (`60%` điểm môn học).
* **Milestone M5 (D19):** Bàn giao trọn gói (Source Code + Installable Module + Docs + Demo).

---

## 5. Phân công trách nhiệm & Kiểm soát rủi ro

### 5.1. Ma trận phân công (Ownership)
| Thành viên | Vai trò chính | Đầu mối công việc xuyên suốt |
| :--- | :--- | :--- |
| **Châu Tuấn Kiệt** | Team Leader & Delivery | Điều phối Jira, bám sát tiến độ 19 buổi, tháo gỡ blockers, phụ trách `SRS` & báo cáo tổng hợp. |
| **Trần Đình Tình** | Architecture | Thiết kế kiến trúc module Odoo, luồng AI ORM, review cấu trúc code & quyết định kỹ thuật. |
| **Nguyễn Văn Hiếu** | Odoo Module & Release | Dựng Git repo, Docker/Odoo env, cấu trúc `__manifest__.py`, kiểm chứng cài đặt, đóng gói & release. |
| **Trần Nhật Tân** | Quality & Verification | Rà soát Acceptance Criteria, lập `test-plan.md`, test thực tế, log bug & `known-issues.md`. |

> *Nguyên tắc phối hợp:* Tác vụ code module Odoo và tích hợp AI API được chia đều cho cả 4 thành viên theo từng thẻ Jira; mọi PR đều phải qua `git diff` và ít nhất 1 thành viên khác review trước khi merge.

### 5.2. Quản trị rủi ro dự án
| Rủi ro | Biện pháp phòng ngừa | Phương án xử lý khi xảy ra |
| :--- | :--- | :--- |
| **Phạm vi quá rộng (Over-scope)** | Cắt gọn ngay từ `SRS` (`Out-of-Scope`), ưu tiên xong MVP ở D13 trước khi làm tính năng phụ. | Đưa tính năng phụ sang phần mở rộng (`Stretch Goals`), giữ vững luồng chính. |
| **AI trả lời sai số liệu (Hallucination)** | Bắt buộc đọc dữ liệu thật từ Odoo ORM; không cho AI tự suy đoán giá/tồn vé. | Khóa prompt chặt hơn, bổ sung fallback chuyển nhân viên khi không chắc chắn. |
| **Xung đột code / migration / `.env`** | Chia nhánh theo thẻ Jira, review PR, chặn `.env` bằng `.gitignore`. | Pull `develop` thường xuyên; xử lý conflict theo cặp (`Author + Reviewer`). |
| **Lỗi AI API (hết quota / timeout)** | Set timeout rõ ràng, ghi log lỗi, chuẩn bị sẵn key dự phòng. | Hiển thị thông báo thân thiện và tự động chuyển luồng sang nhân viên xử lý. |
