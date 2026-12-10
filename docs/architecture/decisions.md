# ODOO-18 · Quyết định kiến trúc

Hai bản ghi quyết định kiến trúc (ADR) dưới đây tóm lược kiến trúc mà tài liệu ODOO-14 ghi nhận ở trạng thái `Approved` cho Giai đoạn 3. [Thẻ bàn giao ODOO-18](https://chuyende-python-odoo.atlassian.net/browse/ODOO-18) · [Phiên bản kiến trúc dùng làm căn cứ](https://github.com/CD-PY/CD-PY/blob/e0cdc6f5c3057382d731d7700085b82656f7a906/docs/architecture/ODOO-14_architecture.md)

## ADR-001 · Chọn Odoo 18 Community và bốn addon cài đặt được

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
