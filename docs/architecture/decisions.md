# ODOO-18 · Quyết định kiến trúc

Các bản ghi quyết định kiến trúc (ADR) dưới đây ghi lại kiến trúc từ ODOO-14 và cập nhật phiên bản nền tảng theo yêu cầu của ChauKiet trên ODOO-18. Nền tảng mục tiêu hiện tại là **Odoo 19 Community** theo ADR-003. [Thẻ bàn giao ODOO-18](https://chuyende-python-odoo.atlassian.net/browse/ODOO-18) · [Phiên bản kiến trúc dùng làm căn cứ ban đầu](https://github.com/CD-PY/CD-PY/blob/e0cdc6f5c3057382d731d7700085b82656f7a906/docs/architecture/ODOO-14_architecture.md)

## ADR-001 · Chọn Odoo 18 Community và bốn addon cài đặt được

**Trạng thái.** Lựa chọn phiên bản Odoo 18 được thay thế bởi ADR-003. Bản ghi này lưu quyết định ban đầu cùng cách phân chia bốn addon.

**Bối cảnh.** Nhóm cần bổ sung trợ lý AI cho khách và ban tổ chức trong khi vẫn sử dụng luồng sự kiện, đăng ký vé, thảo luận và CRM sẵn có của Odoo.

**Quyết định.** Dùng Odoo 18 Community. Giữ nguyên mã nguồn core và mở rộng các model, view hiện có bằng cơ chế kế thừa của Odoo. Đóng gói phần phát triển của nhóm thành bốn addon trong `addons/`.

| Addon | Phần việc chịu trách nhiệm |
| --- | --- |
| `cdpy_core_ai` | Gọi nhà cung cấp AI, kiểm tra định dạng phản hồi và chuẩn hóa lỗi. |
| `cdpy_event_workflow` | Quản lý các giai đoạn sự kiện và trợ lý Chatter cho ban tổ chức. |
| `cdpy_ai_livechat` | Trả lời trên `/event` theo sự kiện của phiên chat và chuyển khách sang nhân viên khi cần. |
| `cdpy_crm_automation` | Kiểm tra điều kiện tạo Lead, phân tích đánh giá cuộc chat và soạn nháp khuyến mãi. |

**Lý do và hệ quả.** Cách chia này cho phép mỗi nhánh phát triển và kiểm thử phần mình phụ trách, đồng thời dùng chung một AI client. Nhóm phải duy trì phụ thuộc một chiều. Khi cài đặt, `cdpy_core_ai` đi trước Event Workflow và AI Livechat. CRM Automation cần AI Livechat để lấy ngữ cảnh phiên chat. [Bảng phụ thuộc và thứ tự cài đặt trong ODOO-14](https://github.com/CD-PY/CD-PY/blob/e0cdc6f5c3057382d731d7700085b82656f7a906/docs/architecture/ODOO-14_architecture.md#L90-L111)

## ADR-002 · Tách AI client và giao quyền ghi cho module nghiệp vụ

**Bối cảnh.** Giá vé, số chỗ và lịch thuộc về từng sự kiện trong Odoo. Tin nhắn của khách và dữ liệu do mô hình ngôn ngữ trả về đều có thể sai. Một kết quả AI hợp lệ về định dạng vẫn có thể thiếu điều kiện để tạo Lead hoặc gửi khuyến mãi.

**Quyết định.** Các addon nghiệp vụ gọi AI qua một điểm vào là `cdpy.ai.client` trong `cdpy_core_ai`. Addon gọi đọc dữ kiện qua Odoo ORM theo quyền của người dùng và `event_id` của phiên. AI trả về dữ liệu theo cấu trúc đã định. Chỉ backend của addon nghiệp vụ được chọn và thực hiện thao tác ghi đã cho phép, sau khi kiểm tra quyền và điều kiện nghiệp vụ. AI không được ghi trực tiếp vào Odoo hoặc cung cấp lệnh SQL/ORM để hệ thống thực thi.

**Lý do và hệ quả.** Khi đổi nhà cung cấp AI, nhóm cập nhật lớp tích hợp dùng chung. Quy tắc ghi dữ liệu vẫn do từng addon kiểm soát, như trong hai luồng CRM dưới đây.

- **Tạo Lead (BR-02).** AI trích xuất thông tin từ hội thoại. `cdpy_crm_automation` đối chiếu phiên sự kiện, kiểm tra tên thật, email hoặc số điện thoại hợp lệ và nhu cầu rõ ràng trước khi tạo `crm.lead` ở cột Mới. Thiếu một điều kiện thì dừng trước bước tạo.
- **Khuyến mãi (BR-04).** AI đề xuất nội dung. Backend lưu bản nháp để người phụ trách duyệt trước khi gửi.

Khi nhà cung cấp AI lỗi hoặc hết quota trong luồng công khai, Livechat chuyển phiên sang nhân viên theo BR-05. Đăng ký vé và check-in tiếp tục dùng luồng Odoo hiện có. [Quy tắc xử lý lỗi](https://github.com/CD-PY/CD-PY/blob/e0cdc6f5c3057382d731d7700085b82656f7a906/docs/architecture/ODOO-14_architecture.md#L184-L192) · [Kiểm tra đầu ra và quyền thực hiện thao tác](https://github.com/CD-PY/CD-PY/blob/e0cdc6f5c3057382d731d7700085b82656f7a906/docs/architecture/ODOO-14_architecture.md#L338-L347)

## ADR-003 · Nâng nền tảng từ Odoo 18 lên Odoo 19 Community

**Trạng thái.** Đã ghi nhận quyết định nâng phiên bản theo comment của ChauKiet trên ODOO-18. Việc triển khai và kiểm thử tương thích cần được xác nhận trong các task kỹ thuật liên quan.

**Bối cảnh.** ADR-001 ghi nhận nền tảng ban đầu là Odoo 18 Community. ChauKiet yêu cầu bổ sung quyết định nâng lên Odoo 19 Community trong phần bình luận của thẻ ODOO-18.

**Quyết định.** Chọn Odoo 19 Community làm nền tảng mục tiêu của dự án, thay thế lựa chọn phiên bản Odoo 18 tại ADR-001. Cấu trúc bốn addon `cdpy_*` và ranh giới quyền ghi theo ADR-002 tiếp tục là căn cứ khi triển khai trên phiên bản mới.

**Lý do và hệ quả.** Bản ghi này đồng bộ lựa chọn phiên bản với yêu cầu cập nhật của ChauKiet. Comment cung cấp quyết định nâng phiên bản, chưa nêu lý do kỹ thuật chi tiết. Các task triển khai cần đối chiếu môi trường chạy, phụ thuộc Python/PostgreSQL, manifest, model và view kế thừa với Odoo 19 trước khi xác nhận tương thích. Cần kiểm thử cài đặt/nâng cấp addon và hồi quy các luồng sự kiện, đăng ký vé, check-in, Livechat, Chatter và CRM. Kết quả chạy trên Odoo 18 cần được kiểm chứng lại trên Odoo 19.

**Nguồn.** Comment của ChauKiet yêu cầu ghi nhận việc nâng từ Odoo 18 lên Odoo 19 Community trên [thẻ ODOO-18](https://chuyende-python-odoo.atlassian.net/browse/ODOO-18).

## Mẫu ADR cho quyết định tiếp theo

Sao chép mẫu dưới đây, chọn số ADR kế tiếp và ghi nguồn phê duyệt khi cập nhật trạng thái.

```markdown
## ADR-NNN · <Tên quyết định>

**Trạng thái.** <Đề xuất / Đã chấp thuận / Đã được thay thế bởi ADR nào>

**Bối cảnh.** <Vấn đề, ràng buộc và luồng nghiệp vụ liên quan>

**Quyết định.** <Nhóm chọn cách nào và áp dụng ở đâu?>

**Lý do và hệ quả.** <Vì sao chọn? Lợi ích, chi phí hoặc ràng buộc phát sinh là gì?>

**Nguồn.** <Thẻ Jira, tài liệu kiến trúc hoặc PR ghi nhận quyết định>
```
