# ODOO-45 — Dashboard hiệu quả AI và CRM theo sự kiện

- **Thẻ Jira** · [ODOO-45](https://chuyende-python-odoo.atlassian.net/browse/ODOO-45) · Epic [ODOO-26](https://chuyende-python-odoo.atlassian.net/browse/ODOO-26) · Trần Đình Tình đã duyệt phạm vi và hồi quy ngày 29/12/2026.
- **Sprint** · Sprint_2 — Handover, CRM Automation & MVP
- **Nhánh chính** · `feature/crm-automation` tại `40565b9`
- **Nhánh con** · `crm-automation-ODOO-45-ai-crm-dashboard`
- **Người thực hiện** · Trần Đình Tình

## 1. Mục tiêu

Quản lý Sales mở **CRM → Hiệu quả AI & CRM**, chọn khoảng ngày và sự kiện để biết bao nhiêu phiên Live Chat dẫn đến Lead đủ điều kiện. Hiển thị tổng số phiên, số Lead, tỷ lệ chuyển đổi, số phiên đang chuyển CSKH và số phiên tiêu cực. Dữ liệu lấy từ ORM theo quyền người xem (BR-01, BR-03).

[ODOO-30](https://chuyende-python-odoo.atlassian.net/browse/ODOO-30) đã hiển thị tiến độ sự kiện và tình hình vé. Báo cáo mới dùng dữ liệu của [ODOO-33](https://chuyende-python-odoo.atlassian.net/browse/ODOO-33), [ODOO-34](https://chuyende-python-odoo.atlassian.net/browse/ODOO-34) và [ODOO-42](https://chuyende-python-odoo.atlassian.net/browse/ODOO-42). Giữ nguyên Dashboard BTC, giao diện khách và luồng tạo Lead.

## 2. Phạm vi và file dự kiến thay đổi

Toàn bộ thay đổi nằm trong `addons/cdpy_crm_automation/`. Chỉ đọc dữ liệu đã có. Không tạo bảng lưu bản sao hội thoại.

| File trong module | Nội dung |
| --- | --- |
| `models/ai_crm_dashboard.py`, `models/__init__.py` | Dịch vụ ORM chỉ đọc trên `AbstractModel`, kiểm tra quyền, chuẩn hóa bộ lọc và tổng hợp theo lô. |
| `views/ai_crm_dashboard_views.xml`, `__manifest__.py` | Menu nội bộ, client action và khai báo tài nguyên backend. |
| `static/src/backend/ai_crm_dashboard.js`, `.xml`, `.scss` | Giao diện OWL tiếng Việt có bộ lọc, số liệu tổng, bảng theo sự kiện, trạng thái đang tải, trống và lỗi. |
| `tests/test_ai_crm_dashboard.py`, `tests/__init__.py` | Kiểm tra phép tính, phân quyền, công ty và hồi quy. |

## 3. Các bước thực hiện

1. Chọn phiên `discuss.channel` có `channel_type=livechat` và `cdpy_event_id` thuộc sự kiện được phép xem. Mặc định 30 ngày gần nhất, tính theo ngày tạo phiên và múi giờ người xem. Dùng khoảng từ đầu ngày đầu đến trước đầu ngày sau ngày cuối. Từ chối ngày đảo ngược.
2. Đếm các Lead `cdpy_ai_qualified=True` có `cdpy_livechat_channel_id` thuộc tập phiên trên và `cdpy_event_id` khớp. Đếm mỗi Lead một lần. Phiên đổi sự kiện không được mang Lead của sự kiện cũ sang sự kiện mới.
3. **Tỷ lệ chuyển đổi** = số phiên riêng biệt có ít nhất một Lead hợp lệ / tổng số phiên × 100. Dòng tổng dùng tổng tử số và mẫu số. Khi không có phiên, hiện “Chưa có dữ liệu”. Hai Lead trong một phiên chỉ tính một lần chuyển đổi.
4. Đếm “Đang chuyển CSKH” theo `cdpy_ai_mode=handed_off`. Đếm “Tiêu cực” theo `cdpy_sentiment_label=negative`. Ghi rõ trạng thái tại lúc xem. Khi bật lại AI, ODOO-33 xóa mốc chuyển nên dữ liệu hiện có không đủ để báo tổng số lần từng bàn giao.
5. Dùng `_read_group` và đọc theo lô, ghép theo ID. Không tìm kiếm trong từng dòng sự kiện. Đổi bộ lọc hoặc bấm làm mới sẽ cập nhật toàn bộ chỉ số trong cùng một lần tải.

## 4. Vùng đỏ, quyền và an toàn

- Tác động `models/`, menu và tài nguyên backend. Không sửa core, module Event/Live Chat, ACL nguồn hoặc cấu hình bí mật.
- Đề xuất chỉ mở cho Quản lý Sales nội bộ (`sales_team.group_sale_manager`) có quyền đọc dữ liệu nguồn. Kiểm tra cả menu và phương thức RPC. Áp dụng quyền trên sự kiện, phiên chat, Lead và công ty đang chọn. Không dùng `sudo()` để vượt quyền. Thiếu quyền đọc phải báo rõ.
- Chỉ trả tên sự kiện được phép xem và các số liệu tổng hợp. Không trả danh tính, email, SĐT, OTP, nội dung chat hay danh sách ID khách. Không gọi AI, gửi mail hoặc ghi dữ liệu nghiệp vụ.

## 5. Cách kiểm tra và hồi quy

| Ca | Kết quả cần đạt |
| --- | --- |
| A có 4 phiên, 2 Lead từ cùng 1 phiên, 1 phiên đang bàn giao và 1 tiêu cực | Hiện 4 phiên, 2 Lead, 25%, 1 đang chuyển và 1 tiêu cực. |
| Thêm B có 2 phiên, 0 Lead | Tổng 6 phiên, 2 Lead, 16,67%. Lọc B ra 0%. |
| Không có phiên, phiên trùng tên sự kiện, Lead sai sự kiện, biên ngày và múi giờ | Không chia cho 0, không lẫn sự kiện, không đếm gấp đôi. |
| Public, Portal, Sales thường, quản lý công ty khác và truy cập RPC trực tiếp | Không mở rộng quyền. Không có dữ liệu cá nhân trong phản hồi. |
| Hồi quy ODOO-30/33/34/35/42 | Kiểm tra bảng BTC trên bản tích hợp, chuyển CSKH và bật lại AI, OTP và chống trùng Lead, nhãn cảm xúc, duyệt nháp khuyến mãi. |

- [x] Chạy `python -m compileall addons`, kiểm tra XML, manifest, khai báo assets và `git diff --check`.
- [x] Trên DB QA Odoo 19 riêng, chạy cả cài mới `-i` và nâng cấp `-u cdpy_crm_automation` với `--test-enable --test-tags /cdpy_crm_automation,/cdpy_ai_livechat --stop-after-init`. Dùng dữ liệu giả và mock AI/mail.
- [x] Mở giao diện với tài khoản đúng và sai quyền, kiểm tra lọc, tải lại, đối chiếu ORM và lỗi trình duyệt. Chỉ ghi Pass khi có kết quả thật.
- [ ] Chờ nhóm xử lý lỗi hồi quy Live Chat và duyệt PR riêng vào `feature/crm-automation`.

## 6. Nhật ký sửa lỗi và cập nhật

- 29/12/2026 · Đối chiếu Jira và GitHub. Mã nguồn CRM trên `develop` tại `c533b92` trùng với nhánh CRM tại `40565b9`. Đã duyệt chỉ số, quyền và phạm vi. Tách nhánh từ CRM sau khi xác nhận mã ODOO-45.

### Kết quả local ngày 29/12/2026

- Trên nhánh CRM, chạy cài mới cùng Live Chat đạt 44/44 ca Python. Lượt cài đầu còn cảnh báo biên dịch SCSS do hàm `min` dùng lẫn px và %. Đã tách width và max-width, chạy nâng cấp CRM đạt 35/35 và kiểm tra lại bundle không còn lỗi này.
- Chrome trên bản tích hợp hiển thị đúng 50 phiên, 20 phiên có Lead, 40% chuyển đổi, 8 phiên đang bàn giao và 4 tiêu cực. Lọc riêng một sự kiện hiển thị 9/20 = 45%. Đã kiểm tra trạng thái trống, đặt lại bộ lọc, màn hình 390 px và chặn Sales thường gọi báo cáo qua RPC.
- Trên bản ghép thử với `develop` tại `c533b92`, cài đủ bốn module, chạy riêng `--test-tags /cdpy_crm_automation` sau nâng cấp CRM đạt **40/40** với Odoo 19 và PostgreSQL 16. Gồm cả 3 ca ODOO-45 và 5 ca ODOO-46. Dữ liệu thử riêng, không gửi mail cho khách thật.
- Toàn bộ bốn module chưa đạt. Odoo báo `0 failed, 4 error(s) of 103 tests`. Cả 4 lỗi ở bước chuẩn bị dữ liệu trong Live Chat, trình G2 khi sự kiện chưa sang Booked. Chạy đối chứng trên `develop` chưa có hai thay đổi cũng gặp 4 lỗi đó và thêm lỗi chuẩn bị ca OTP của CRM. Khi chạy thiếu Event Workflow, TC-LC-07c còn thấy khung chat khách trên trang của nhân viên. Đã tái hiện riêng trên bản gốc. Giữ nguyên mã Live Chat và Event Workflow.
- Đã kiểm tra cú pháp Python, XML, manifest, khai báo tài nguyên, ACL và `git diff --check`. Trạng thái local, chưa commit, push hoặc mở PR.
