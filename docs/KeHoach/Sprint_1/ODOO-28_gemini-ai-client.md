# ODOO-28: AI client Gemini và giới hạn theo phiên
- **Thẻ Jira:** [ODOO-28](https://chuyende-python-odoo.atlassian.net/browse/ODOO-28)
- **Sprint:** Sprint_1
- **Lịch Jira:** 17–23/12/2026 · 10 giờ
- **Nhánh chính:** `feature/core-ai`
- **Nhánh con dự kiến:** `core-ai-ODOO-28-gemini-ai-client`
- **Người thực hiện:** Trần Đình Tình
- **Trạng thái:** Tình đã duyệt triển khai ngày 16/12/2026.

## 1. Mục tiêu
FR-01, BR-05. Tạo một điểm gọi Gemini dùng chung trong Odoo; không xây chatbot hay cơ chế chuyển giữa hai nhà cung cấp.

## 2. Phạm vi & File dự kiến thay đổi
- `addons/cdpy_core_ai/`: ``services/ai_client.py`, `services/ai_provider.py`, cấu hình, model log/ACL và test tương ứng.
- `.env.example`: cập nhật ID model mẫu; không thêm biến chứa bí mật. Hợp đồng và cách chạy nằm trong README của addon.

## 3. Các bước thực hiện
1. 1h: Đối chiếu SRS và TC-CORE-01..07; chốt hợp đồng input/output, quota theo phiên và model thử nghiệm.
2. 3h: Viết adapter Gemini duy nhất; đọc key phía server, thời hạn chờ tối đa 15 giây, không retry.
3. 3h: Giới hạn lượt gọi theo phiên trước HTTP; kiểm tra JSON theo schema, trả mã lỗi và ghi metadata audit an toàn.
4. 3h: Chạy test mock, cài/nâng cấp Odoo 19 trên DB riêng, gọi thật một lần với dữ liệu giả nếu có key dev và mở PR đúng base khi nhánh chung đã đồng bộ.

## 4. Lưu ý kỹ thuật
- Jira đã chốt Gemini-only. Mặc định 6 lượt trong cửa sổ trượt 60 giây theo phiên; System Parameters chỉ điều chỉnh trong khoảng 1–10.
- `gemini-3.5-flash-lite` là ứng viên test, chưa xác nhận chạy bằng key dự án. Không mặc định giữ các tham số cũ. Timeout connect/read riêng không thay cho deadline 15 giây; bản đầu không retry để dễ giữ đúng ngân sách.
- Core trả lỗi có cấu trúc. Live Chat/ODOO-33 sở hữu handover; Core không đọc Event/CRM, không ghi nghiệp vụ, không log API key/PII.

## 5. Cách kiểm tra (Verification)
- [ ] JSON đúng schema → trả thành công. Sai JSON/schema, timeout, mất mạng, 429/5xx → lỗi an toàn, không đổi provider.
- [ ] Vượt quota → không gọi Gemini; hai phiên không dùng chung quota; yêu cầu song song không vượt giới hạn đã chốt.
- [ ] Đo elapsed time, kiểm tra log không lộ key/PII và cài/nâng cấp `cdpy_core_ai` trên Odoo 19 dev.
- [ ] Chạy `python -m compileall addons`, kiểm tra diff và chạy test addon Odoo 19 trên DB dev trước khi mở PR. Ghi rõ kết quả hoặc phần còn bị chặn.
- [ ] Đính kèm Plan + bằng chứng test trong PR có mã Jira, base đúng nhánh feature. Không đẩy trực tiếp main/develop.

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- 16/12/2026: Bản kế hoạch đầu tiên để duyệt.
- 16/12/2026: Cài mới và nâng cấp trên Odoo 19 + PostgreSQL 17 cô lập: 14/14 ca qua mỗi lượt. Kiểm thử quota qua nhiều kết nối đồng thời: 3 lượt được nhận trên 23 yêu cầu (giới hạn 3). Gemini thật (key dev) và Docker/PostgreSQL 16 chưa chạy.
- 17/12/2026: Đã xác nhận `feature/core-ai` ở `f7a206b`. Patch chỉ chứa thay đổi ODOO-28, không bao gồm commit nền. Giữ nguyên nhánh chung, chưa commit/push hay mở PR.
- 17/12/2026 (QA): Odoo 19.0 + PostgreSQL 16.16 cô lập, không dùng Docker: cài mới và nâng cấp đều 16/16 test đạt. Cấu hình 120 vẫn chỉ gọi Gemini giả lập 10 lần; lượt 11–12 bị chặn. Kiểm tra riêng bằng Odoo shell: 20/20 phiên độc lập gọi mock thành công và có log; 23 yêu cầu đồng thời cùng phiên chỉ nhận 10. Chưa kiểm thử Docker/HTTP Live Chat hay Gemini thật (chưa có dev key).
- 18/12/2026: Đã đẩy bản lõi v2 và Plan vào [PR nháp #20](https://github.com/CD-PY/CD-PY/pull/20) → `feature/core-ai` (không merge).

- 18/12/2026 (ODOO-28): PR #20 passed fresh installation but an upgrade with `account` and `event_product` already installed failed in two test cases creating `res.users` (`res_partner.autopost_bills` NOT NULL). Run `TestCoreAIAcceptanceUI` and `TestAIClient` at `post_install` after the full registry is loaded; retain all assertions and leave production code/dependencies unchanged. Verify `-i` on a clean Docker DB and `-u` on a Docker DB with these addons installed, using mocked Gemini; confirm both named tests actually run and pass. Docker rerun pending.

## 7. Bổ sung nghiệm thu theo Jira (18/12/2026)
- **Mục tiêu:** Có màn hình cấu hình và nhật ký AI để nghiệm thu FR-01/TC-CORE-07. Không đổi interface AI client, schema Gemini, timeout, quota, các quyền hiện có hoặc module khác.
- **Vùng đỏ:** Thêm view kế thừa Settings Odoo 19 và một trường tính toán *không lưu DB* để báo đã/chưa cấu hình khóa. Settings chỉ cho quản trị hệ thống và không gửi giá trị khóa về client. Khóa vẫn cấu hình phía máy chủ. Nhật ký dùng list/form/search chỉ đọc và menu giới hạn cho quản trị được phép; không đưa thông tin định danh người dùng, prompt hay khóa API lên các view. Backend giữ nguyên chặn `unlink()`, không thêm nút ghi/xóa.
- **Hồi quy:** Cài/nâng cấp addon trên DB test mới; Settings gốc không lỗi, người ngoài quyền không mở log; kiểm tra quyền đọc của hai nhóm được phép và thử xóa qua ORM kể cả admin; khóa giả chỉ làm đổi cờ trạng thái, không xuất hiện trong trình duyệt hoặc log. Chạy lại TC-CORE-01..07 với HTTP mock, compile Python và parse XML.
- **Minh chứng:** Ưu tiên Docker Odoo 19 + PostgreSQL 16; ghi đúng môi trường đã chạy. Chụp Settings (chỉ báo trạng thái khóa) và audit log với dữ liệu mẫu, kèm kết quả chặn xóa. Nếu thiếu Docker/ảnh thật, giữ PR nháp và nêu rõ phần còn thiếu; không chuyển Jira sang Review/Done trước khi đủ điều kiện.

### Kết quả kiểm tra 18/12
- Compile Python và parse 7 XML: đạt. Trên Odoo 19 Community + PostgreSQL 16.16 chạy trực tiếp, cài mới và nâng cấp đều đạt 18/18 (gồm TC-CORE-01..07 và 2 test UI/quyền mới); không có ERROR/CRITICAL ở hai lượt này.
- Kiểm tra riêng TC-CORE-07 trên DB cô lập: Admin gọi xóa nhận thông báo chặn và bản ghi còn nguyên. Không gọi Gemini thật. Chưa có log Docker: môi trường kiểm thử không khởi động được Docker daemon.

### 18/12/2026 — PR #20: đồng bộ contract dùng chung (vùng đỏ: models)
- Thêm AbstractModel `cdpy.ai.client` cho Python nội bộ; không mở RPC, không thêm quyền hoặc bảng, không đổi cơ chế quota/audit hay quyền ORM của module gọi.
- Chuyển AIRequest sang client hiện hữu theo bảng ánh xạ task/schema cố định. Hỗ trợ cấu trúc `summary/suggested_actions` của PR #19; không dùng schema tùy ý để nới ràng buộc, đặc biệt không bỏ khóa gửi tự động. Public Live Chat phải truyền khóa phiên do backend xác thực.
- Thay phụ thuộc `jsonschema` bằng kiểm tra cục bộ bằng thư viện chuẩn cho tập từ khóa dự án dùng; giữ chế độ lỗi an toàn và không thêm dependency cho Compose chuẩn.
- Hồi quy: contract Python từ PR #19, RPC bị chặn, scope public/phiên, schema sai, cấu hình/log, TC-CORE-01..07 và cài/nâng cấp trên Odoo 19 DB sạch; ghi riêng kết quả native và Docker.
- Docker Hub `odoo:19.0` (Linux amd64, manifest `sha256:739e150d5208139b300cd43133fd7b8520a2d6a8adbe80bc56383422cbfc3f52`): inventory dpkg của Odoo 19.0.20261215 có `python3-requests`, không có `python3-jsonschema`. Đây là kiểm tra image, không thay cho log chạy test trong container.

### 28/12/2026 - [ODOO-37](../Sprint_3/ODOO-37_injection-fallback-fix.md)
Tên mặc định `gemini-3.5-flash-lite` bị từ chối trước HTTP do regex thiếu dấu chấm. Cho phép dấu chấm trong phiên bản số và kiểm thử cả cấu hình mặc định, tên chỉ định và tên sai.
