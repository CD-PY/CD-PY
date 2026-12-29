# ODOO-46 — Tự phân công Sales và hẹn chăm sóc Lead từ Live Chat

- **Thẻ Jira** · [ODOO-46](https://chuyende-python-odoo.atlassian.net/browse/ODOO-46) · Epic [ODOO-26](https://chuyende-python-odoo.atlassian.net/browse/ODOO-26) · Trần Đình Tình đã duyệt phạm vi và hồi quy ngày 29/12/2026.
- **Sprint** · Sprint_2 — Handover, CRM Automation & MVP
- **Nhánh chính** · `feature/crm-automation` tại `40565b9`
- **Nhánh con** · `crm-automation-ODOO-46-sales-follow-up`
- **Người thực hiện** · Trần Đình Tình

## 1. Mục tiêu

Sau khi [ODOO-34](https://chuyende-python-odoo.atlassian.net/browse/ODOO-34) xác thực OTP và tạo Lead đủ điều kiện, giao Lead cho Sales mà quản lý đã chọn cho sự kiện. Tạo đúng một hoạt động nội bộ “Liên hệ khách hàng” đến hạn ngày hôm sau theo múi giờ của Sales. Nhân viên tự liên hệ và đánh dấu hoàn tất trong CRM.

Phạm vi chỉ gồm phân công và hẹn chăm sóc. Giữ nguyên điều kiện tạo và chống trùng Lead (BR-02), Tag và mức ưu tiên của TC-CRM-02, cảm xúc [ODOO-42](https://chuyende-python-odoo.atlassian.net/browse/ODOO-42), phê duyệt khuyến mãi [ODOO-35](https://chuyende-python-odoo.atlassian.net/browse/ODOO-35). Không tự gửi tin, cấp vé hay thay đổi tồn kho (BR-04).

## 2. Phạm vi và file dự kiến thay đổi

Chỉ làm trong `addons/cdpy_crm_automation/`. Các đường dẫn dưới đây tính từ module này.

| File | Nội dung |
| --- | --- |
| `models/sales_assignment.py`, `models/__init__.py` | Cấu hình theo sự kiện, kiểm tra công ty và Sales, phương thức nội bộ để phân công và lập lịch qua ORM. |
| `controllers/otp_lead.py` | Sau nhánh xác thực thành công và tạo mới Lead, gọi phương thức nội bộ. Giữ nguyên API công khai, xác thực OTP và dữ liệu phản hồi. |
| `security/ir.model.access.csv`, `security/sales_assignment_security.xml` | Giới hạn quyền cấu hình và phạm vi công ty. |
| `views/sales_assignment_views.xml`, `__manifest__.py` | Menu **CRM → Phân công theo sự kiện**, danh sách và form riêng. Tận dụng mục hoạt động sẵn có trên Lead. |
| `tests/test_sales_assignment.py`, `tests/__init__.py` | Kiểm tra phân công, hạn, hoạt động trùng, lỗi và quyền. |
| `tests/test_otp_and_lead.py` | Dùng chung bước chuẩn bị sự kiện công khai cho kiểm thử HTTP của ODOO-34 và ODOO-46 khi cài thêm Event Workflow. |

## 3. Các bước thực hiện

1. Quản lý Sales chọn một sự kiện và một Sales mặc định. Model `cdpy.crm.sales.assignment` có `event_id`, `company_id`, `user_id` và `active`. Ràng buộc duy nhất theo sự kiện và công ty, sửa hoặc bật lại cấu hình cũ khi cần. Không tự chọn nhân viên bất kỳ.
2. Tại `cdpy_otp_verify`, chỉ xử lý khi ODOO-34 trả `created=True`, Lead đủ điều kiện, phiên đã xác thực và liên kết đúng sự kiện. Không tự động xử lý hàng loạt Lead cũ, Lead tạo tay, Lead từ nguồn khác hay kết quả trùng.
3. Kiểm tra lại cấu hình khi thực thi. Người nhận phải là nhân viên Sales nội bộ còn hoạt động, thuộc đúng công ty và có thể đọc Lead sau khi giao. Không thay đổi người đã được giao thủ công. Nếu thiếu cấu hình, sai công ty hoặc nhân viên bị khóa, giữ nguyên Lead và luồng OTP, không tạo lịch sai người.
4. Dùng `crm.lead.user_id` và `mail.activity` chuẩn. Hẹn gọi nếu có SĐT, nếu chỉ có email thì tạo việc cần làm. Hạn là ngày kế tiếp theo lịch địa phương của người nhận. Nội dung hoạt động chỉ dẫn đến Lead, không chép email, số điện thoại hoặc nội dung chat vào tiêu đề.
5. Chỉ lập lịch trong nhánh tạo mới. Kiểm tra hoạt động tự động hiện có trước khi tạo, đồng thời bảo vệ thao tác lặp trên cùng Lead. Không tạo lại khi khách xác thực lần nữa hoặc Sales đã hoàn thành. Không sửa lịch thủ công.
6. Đặt riêng bước giao và lập lịch trong savepoint. Nếu bước này lỗi, hoàn nguyên cả hai thay đổi, giữ Lead và tài khoản đã tạo. Ghi cảnh báo kỹ thuật đã loại dữ liệu cá nhân. Không để ngoại lệ phụ làm gián đoạn `/event` (BR-05).

## 4. Vùng đỏ, quyền và an toàn

- Tác động `models/`, `security/`, controller OTP và view CRM. Chỉ quản lý Sales nội bộ được quản lý quy tắc, có record rule theo công ty. Sales xem hoạt động của mình theo quyền CRM sẵn có. Cấm Public/Portal đọc hoặc ghi cấu hình kể cả gọi RPC trực tiếp.
- Dữ liệu do máy chủ quyết định. Không nhận ID Sales, hạn, công ty hoặc quyền từ khách, nội dung hội thoại hay AI. Chỉ tận dụng ngữ cảnh tạo Lead đã xác minh của ODOO-34 cho đúng Lead mới. Không cấp quyền mới trên Lead/Activity cho Public và không mở route mới.
- Không gọi Gemini, gửi thư cho khách, thay đổi nhóm quyền, sửa core hoặc đụng module khác. Giữ nguyên phân quyền bản nháp theo người phụ trách Lead của ODOO-35.
- Truy vấn cấu hình và hoạt động theo lô nếu xử lý nhiều bản ghi. Không truy vấn từng Lead trong vòng lặp.

## 5. Cách kiểm tra và hồi quy

| Ca | Kết quả cần đạt |
| --- | --- |
| Hai sự kiện có hai Sales khác nhau | Từng Lead về đúng Sales, mỗi Lead có một hoạt động, hạn đúng ngày kể cả gần nửa đêm. |
| OTP sai, hết hạn, thiếu liên hệ hoặc nhu cầu, khách chỉ hỏi giá | Không thêm Lead đủ điều kiện, không giao việc. |
| Gửi lại cùng liên hệ và sự kiện, gọi lặp, trùng lịch, đã hoàn thành hoặc đã đổi Sales thủ công | Không thêm hoạt động tự động, không ghi đè chủ sở hữu hay lịch cũ. |
| Chưa cấu hình, nhân viên bị khóa, khác công ty, lỗi tạo hoạt động | Luồng OTP và tạo Lead vẫn hoạt động. Không giao nhầm hoặc tạo lịch dở dang. |
| Public, Portal, Sales thường, quản lý từ công ty khác, dữ liệu tự chọn người nhận | Không thể sửa quy tắc trái phép hoặc chọn Sales qua chat. |
| Hồi quy ODOO-33/34/35/42 | Giữ nguyên chuyển CSKH, liên kết Portal, chống trùng, tóm tắt và quyền duyệt bản nháp sau khi đổi Sales. |

- [x] Chạy `python -m compileall addons`, kiểm tra XML, manifest, CSV quyền, record rules và `git diff --check`.
- [x] Trên DB QA riêng, cài mới và nâng cấp `cdpy_crm_automation` với `--test-enable --test-tags /cdpy_crm_automation,/cdpy_ai_livechat --stop-after-init`. Kiểm tra TC-OTP-01..08 và TC-CRM-01..06. Giả lập Gemini và mail, chỉ dùng dữ liệu thử.
- [x] Kiểm tra giao diện bằng tài khoản quản lý, Sales được giao và Sales khác. Đối chiếu một Lead, một hoạt động và thời hạn trên CRM.
- [ ] Chờ nhóm xử lý lỗi hồi quy Live Chat và duyệt PR riêng vào `feature/crm-automation`.

## 6. Nhật ký sửa lỗi và cập nhật

- 29/12/2026 · Đối chiếu nhánh CRM `40565b9` với `develop` tại `c533b92`. Đã duyệt một Sales theo sự kiện và hạn ngày hôm sau. Tách nhánh từ CRM sau khi xác nhận mã ODOO-46.

### Kết quả local ngày 29/12/2026

- Trên nhánh CRM, cài mới cùng Live Chat đạt 46/46, nâng cấp CRM đạt 37/37. Ca HTTP kiểm tra cấp Lead sau OTP, bỏ qua ID Sales do khách gửi, gửi lại OTP không sinh lịch thứ hai. Đã kiểm tra lỗi tạo lịch hoàn nguyên riêng, tài khoản bị khóa và quyền cấu hình.
- Khi kiểm thử đủ bốn module, bổ sung bước Booked trong dữ liệu thử OTP dùng chung cho ODOO-34 và ODOO-46. Không thay đổi trình tự nghiệp vụ ngoài bộ test.
- Chrome xác nhận Quản lý Sales xem được quy tắc. Người nhận thấy đúng một hoạt động “Liên hệ khách hàng” đến hạn ngày hôm sau. Sales khác không truy vấn được Lead này và Sales thường không đọc được cấu hình.
- Trên bản ghép thử với `develop` tại `c533b92`, cài đủ bốn module, chạy riêng `--test-tags /cdpy_crm_automation` sau nâng cấp CRM đạt **40/40** với Odoo 19 và PostgreSQL 16. Gồm cả 3 ca ODOO-45 và 5 ca ODOO-46. Dữ liệu thử riêng, không gửi mail cho khách thật.
- Toàn bộ bốn module chưa đạt. Odoo báo `0 failed, 4 error(s) of 103 tests`. Cả 4 lỗi ở bước chuẩn bị dữ liệu trong Live Chat, trình G2 khi sự kiện chưa sang Booked. Chạy đối chứng trên `develop` chưa có hai thay đổi cũng gặp 4 lỗi đó và thêm lỗi chuẩn bị ca OTP của CRM. Khi chạy thiếu Event Workflow, TC-LC-07c còn thấy khung chat khách trên trang của nhân viên. Đã tái hiện riêng trên bản gốc. Giữ nguyên mã Live Chat và Event Workflow.
- Đã kiểm tra cú pháp Python, XML, manifest, khai báo tài nguyên, ACL và `git diff --check`. Trạng thái local, chưa commit, push hoặc mở PR.
