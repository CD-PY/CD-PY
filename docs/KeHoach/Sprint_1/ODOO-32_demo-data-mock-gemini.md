# ODOO-32: Dữ liệu DEMO, Mock Gemini và 26 kịch bản kiểm thử

- **Thẻ Jira:** [ODOO-32](https://chuyende-python-odoo.atlassian.net/browse/ODOO-32)
- **Sprint:** Sprint_1
- **Nhánh chính:** `develop` (QA liên module, theo DoR/DoD của thẻ)
- **Nhánh con:** `qa-ODOO-32-demo-data-mock-gemini`
- **Người thực hiện:** Trần Đình Tình
- **Trạng thái:** Tình đã duyệt hướng thực hiện; ODOO-28 đã vào `develop`. Tình xác nhận Kiệt đã duyệt Plan ngày 22/12; triển khai nhánh QA.

## 1. Mục tiêu
Chuẩn bị dữ liệu giả và mô phỏng Gemini để nhóm chạy kiểm thử Odoo 19 offline, lặp lại được. Hoàn thiện các bước và kết quả kỳ vọng cho 26 mã TC đã có trong SRS v2.3 và test-plan; không đánh dấu Pass chỉ vì đã viết kịch bản.

## 2. Phạm vi & file dự kiến thay đổi
- `docs/testing/test-plan.md`: bổ sung chi tiết trên các mã hiện hữu; không đổi mã hoặc ghi đè bao phủ RTM.
- `addons/cdpy_core_ai/tests/`: mock HTTP dùng chung và test riêng cho helper; không bổ sung runtime dependency hoặc import các module nghiệp vụ vào Core AI.
- Dữ liệu thử dạng XML/Python hoặc fixture theo module sở hữu model; chốt đường dẫn sau khi đối chiếu registry/manifest trên `develop`. Dữ liệu demo chỉ nạp khi chọn demo hoặc qua lệnh/test rõ ràng trên DB thử.
- **Vùng đỏ:** Không sửa `models/`, ACL, record rules hoặc XPath. Nếu phải mở rộng schema, thay đổi quyền hoặc can thiệp luồng cũ, dừng để cập nhật và duyệt lại Plan.

## 3. Các bước thực hiện
1. Đối chiếu SRS v2.3, ODOO-14, database-schema, RBAC, test-plan và ODOO-41. Kiểm tra `cdpy.ai.client` đã vào `develop` và vị trí mock ổn định. Tách nhánh QA từ `develop` đã cập nhật; không commit trực tiếp lên `develop`/ `main`.
2. Tạo fixture: sự kiện public và nháp, vé còn chỗ/hết chỗ (từ dữ liệu đăng ký để ORM tự tính), đăng ký, lead CRM và sự cố/cổng G1–G5. Dùng tiền tố [DEMO], XML ID cố định và `noupdate="1"` khi phù hợp. Tạo cổng bằng luồng chính thức nếu module đã tự sinh. Không tạo email/số điện thoại thật. Nếu model/field từ ODOO-29 hay thẻ khác chưa có, ghi phụ thuộc và không tự tạo model thay module đó.
3. Viết mock bằng `unittest.mock` ở lớp vận chuyển HTTP thực tế của ODOO-28: JSON hợp lệ, timeout, 429, 5xx, JSON hỏng và sai schema. Phân biệt bị giới hạn tại app (không gọi provider) với HTTP 429 từ provider. Mock yêu cầu bất ngờ phải fail thay vì rơi về mạng thật; reset mock giữa các test.
4. Bổ sung tiền điều kiện, user/role, dữ liệu, bước chạy, kết quả kỳ vọng và minh chứng cho TC-CORE-01..07, TC-EW-01..07, TC-LC-01..06, TC-CRM-01..06. Tách rõ ca đã chạy và ca chờ module; phối hợp ODOO-36 cho test tích hợp.

## 4. Lưu ý kỹ thuật
Giữ hướng phụ thuộc một chiều và quyền hiện có. Không để demo xuất hiện trong cơ sở dữ liệu không bật demo, không thêm API key thật hoặc sửa `.env`. Kiểm tra hợp đồng fallback BR-05 bằng mock; không tự thực hiện luồng chuyển CSKH tại Core AI. Không thay đổi quy tắc business hoặc gửi email/SMS thật.

## 5. Cách kiểm tra
- [ ] Python compileall và XML/manifest hợp lệ.
- [ ] Docker `odoo:19.0` + `postgres:16`, DB cô lập; cài sạch có demo và nâng cấp lại, 0 ERROR/CRITICAL; xác nhận không sinh trùng khi nâng cấp. Cài không demo không sinh bản ghi [DEMO].
- [ ] Chạy `--test-enable --stop-after-init`, xác nhận mock offline và đúng hành vi quota/fallback; lưu log.
- [ ] 26/26 mã có bước và kết quả kỳ vọng, đối chiếu RTM; ca chưa có module được đánh dấu chưa chạy.
- [ ] Hồi quy: Core AI cài độc lập; public không thấy dữ liệu nháp/PII; CRM không phát sinh gửi thật; cổng không đổi trạng thái ngoài điều kiện nghiệp vụ.
- [ ] Chụp danh sách sự kiện và vé còn/hết; đính log và link PR vào Jira. Đẩy Plan cùng code vào nhánh QA và mở PR vào `develop` theo chỉ định Jira sau khi được duyệt; không tự merge hoặc kéo Done.

## 6. Nhật ký sửa lỗi / cập nhật
- 2026-12-18 (ODOO-32): Lập bản dự thảo; chưa sửa code hoặc trạng thái Jira.
- 2026-12-22 (ODOO-32): Kiểm tra Jira: ODOO-28, 29, 30, 31 và 41 đã Done; ODOO-32 In Progress. Core AI đã lên develop. PR #38 (ODOO-33, Sprint 2) cũng đã merge; test bàn giao là minh chứng của nhóm, không thay thế chạy QA của ODOO-32. Trước khi code, kiểm tra lại develop và quy tắc gate mới (PR #34 nếu đã tích hợp): G1 → Booked → G2/G3 → publish; giữ một sự kiện nháp riêng. Đối với CRM, dùng fixture `crm.lead` chuẩn nếu addon chưa có FR-06/08, ghi rõ các ca nghiệp vụ CRM chưa chạy, không tự làm thay thẻ Sprint 2. Không tự tạo schema hoặc thay đổi quyền. Giữ 26 mã TC gốc; TC-LC bổ sung được ghi riêng. Chưa chạy test; chờ Leader/nhóm duyệt.

- 2026-12-22 (ODOO-32): Bổ sung demo XML theo hai addon sở hữu model, có noupdate IDs, gates qua action thật; mock HTTP dùng chung trong Core AI tests; bổ sung 26 TC thao tác chi tiết. Chưa xác nhận Docker cho commit này.

### Minh chứng kiểm tra trước khi chạy Docker
- Static: compileall PASS; 18 XML parse hợp lệ; tất cả manifest data/demo trỏ file tồn tại; 26/26 ID chi tiết không trùng.
- Mock HTTP: 7 tình huống chạy trực tiếp qua transport thật với mock offline PASS (success, invalid JSON, timeout, 429, 503, 403, unexpected call). Chưa chạy ORM hoặc Odoo Docker trong lần kiểm tra này.

### Chạy kiểm thử trên DB cô lập
Cài 4 addon trên DB riêng tên `cdpy_odoo32_test_demo` (bật demo),
với image `odoo:19.0` và `postgres:16`, không gắn key Gemini thật:
```sh
CDPY_EXPECT_DEMO=1 odoo -d cdpy_odoo32_test_demo --with-demo -i cdpy_core_ai,cdpy_event_workflow,cdpy_ai_livechat,cdpy_crm_automation --test-enable --test-tags /cdpy_core_ai,/cdpy_event_workflow,/cdpy_ai_livechat,/cdpy_crm_automation --stop-after-init
```
Nâng cấp cùng DB bằng `-u`, kiểm tra số lượng XML ID và gate/registration/lead
không tăng. Cài mới DB khác với `--without-demo=all` và `CDPY_EXPECT_DEMO=0` và cùng danh sách
test tags để bảo đảm không nạp record demo. Chỉ chạy trên DB disposable.
Minh chứng UI: Events mở record [DEMO], tab Tickets hiện Standard còn 4
và VIP hết chỗ; CRM hiển thị hai lead giả lập. Không chạy kịch bản gửi thật.
