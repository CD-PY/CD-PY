# ODOO-35: Soạn nháp khuyến mãi có người duyệt (FR-08)

- **Thẻ Jira:** [ODOO-35](https://chuyende-python-odoo.atlassian.net/browse/ODOO-35)
- **Sprint:** Sprint_2 — Handover, CRM Automation & MVP
- **Nhánh chính:** `feature/crm-automation`
- **Nhánh con:** `crm-automation-ODOO-35-promo-draft-approval`
- **Người thực hiện:** Trần Đình Tình (Architecture)
- **Ước tính:** 3 SP / 6 giờ; hạn 05/01/2027.
- **Trạng thái kế hoạch:** Tình duyệt 27/12/2026, cho phép triển khai riêng; đã thông báo Leader trên Jira, chưa có xác nhận từ Leader.
- **Vị trí khi đưa vào repo:** `docs/KeHoach/Sprint_2/ODOO-35_promo-draft-approval.md`.

## 1. Mục tiêu

Hoàn thành FR-08, BR-04, AC-08.1–08.2 và UC-03: nhân viên chọn sự kiện/mã ưu đãi, hệ thống lấy Lead hợp lệ từ CRM, AI sinh tiêu đề/nội dung email ở trạng thái nháp. Sales/Manager có quyền phải đọc, sửa và xác nhận trước khi gửi. Chặn gửi khi chưa duyệt, người không có quyền, hoặc đã gửi cho cùng Lead/chiến dịch. Không tự tạo vé, đổi giá, thay tồn kho, gửi hàng loạt, hoặc triển khai một hệ marketing mới.

**Nền thực tế (kiểm tra 26/12/2026):** Jira còn Backlog, 3 SP/6h, không có bình luận và chưa tìm thấy nhánh con hoặc file Plan trên remote. PR [#55](https://github.com/CD-PY/CD-PY/pull/55), [#56](https://github.com/CD-PY/CD-PY/pull/56), [#57](https://github.com/CD-PY/CD-PY/pull/57) đều đã merge vào develop. CRM feature ở `2fd75209`, develop tại `75b402d4`; [compare](https://github.com/CD-PY/CD-PY/compare/develop...feature/crm-automation) cho thấy feature 0 ahead / 24 behind, không còn phân kỳ. ODOO-34 và ODOO-42 có code trong CRM feature; không suy luận rằng mọi test tích hợp hoặc deploy đã pass. Nhờ Leader xác nhận đồng bộ feature với develop (fast-forward nếu vẫn phù hợp). Không tự ghi vào nhánh chung; kiểm tra lại refs trước khi tạo nhánh con. 

## 2. Phạm vi & File dự kiến thay đổi

Chỉ trong module `addons/cdpy_crm_automation/`, kèm Plan và minh chứng/tài liệu lỗi nếu cần:

- `models/promo_draft.py`: `cdpy.crm.promo.draft`, kế thừa mail.thread nếu phù hợp để audit; liên kết event/Lead/partner và mail; trạng thái và kiểm soát gửi.
- `wizard/promo_draft_wizard.py`, `wizard/__init__.py`, `views/promo_draft_wizard_views.xml`: Wizard chọn sự kiện, mã ưu đãi, Lead đủ điều kiện và sinh nháp.
- `views/promo_draft_views.xml`: list/form/search, nút Generate, Approve, Send, Cancel; menu CRM hạn chế theo nhóm; hiển thị người duyệt, thời gian gửi, trạng thái mail. Ưu tiên view riêng, tránh sửa xpath không cần thiết.
- `security/ir.model.access.csv`, `security/promo_draft_security.xml`: ACL và record rules; bổ sung chứ không thay quyền OTP/sentiment.
- `models/__init__.py`, `__init__.py`, `__manifest__.py`: đăng ký model, wizard, security/views; giữ toàn bộ depends, assets và data hiện có của ODOO-34/42.
- `tests/test_promo_draft.py`, `tests/__init__.py`: TC-CRM-04..06, test RBAC, fallback, idempotency và audit.
- `docs/testing/test-report.md`, `docs/known-issues/cdpy_crm_automation.md`: chỉ cập nhật kết quả test thực tế và lỗi lặp lại nếu phát sinh.

Không chỉnh `cdpy_core_ai`, `cdpy_ai_livechat`, `cdpy_event_workflow`, Odoo core, DB thật hay môi trường live. Không thêm API provider/key riêng.

## 3. Các bước thực hiện

### 3.1. Definition of Ready (trước khi code)
1. Tình đã duyệt Plan và cho phép bắt đầu triển khai; đã gửi Leader thông tin review trên Jira. Chuyển Jira Backlog → In Progress khi bắt đầu; kiểm tra mail/comment mới.
2. Kiểm tra worktree, pull remote, xác nhận CRM feature đã đồng bộ nền tích hợp theo Leader. Tách nhánh con từ `feature/crm-automation` (không có tiền tố feature/). Lưu đúng file Plan này. Không đụng nhánh chung hoặc code ngoài phạm vi đã duyệt.
3. Đọc lại AGENTS, CONTRIBUTING, GIT_FLOW, SRS, database-schema, rbac-security, test-plan, known-issues trên commit thực tế. Khi cần thay đổi scope, cập nhật Plan rồi xin duyệt lại.

### 3.2. Model & chống gửi trùng + RBAC — 2,5 giờ
- Theo schema §3.2.4: `event_id`, `lead_id`, `partner_id`, `draft_type`, `promo_code`, `recipient_email`, `subject`, `body_html`, `state`, `approved_by`, `sent_at`. FR-08 chỉ tạo promo từ Lead hợp lệ; lead/event phải khớp. Thêm liên kết mail và dấu nhận diện lần gửi khi cần; ghi rõ migration nếu thay schema.
- Luồng `draft → approved → sent`; hủy hợp lệ trước khi gửi; record pending mail vẫn là approved, không gắn sent_at khi mới enqueue. Không rollback trạng thái hoặc sửa/xóa record đã gửi; không gửi record cancelled. Thay đổi nội dung/người nhận/mã ưu đãi sau duyệt phải quay lại draft và duyệt lại trước khi gửi, hoặc khóa sửa sau duyệt.
- `action_approve()` và `action_send()` hoặc nút `action_approve_and_send()` thực hiện tuần tự cả hai kiểm tra. Kiểm tra ACL, record rule, group Sales ở backend; chặn RPC/write/create trực tiếp cố sửa state, approved_by, sent_at, mail id hoặc khóa gửi. Không chỉ ẩn nút UI. Người thao tác duyệt thực tế được ghi lại, không tin ID từ client.
- Salesman: bản nháp mình tạo hoặc Lead được giao/chưa phân công (RR-03), phải có quyền Lead; Sales Manager: toàn bộ theo RR-04 và phạm vi công ty. Event user không thuộc Sales có thể tạo nháp trong phạm vi được cấp (theo RBAC R4; không tự mở quyền đọc CRM), nhưng approve/send bị AccessError. Public/Portal và CSKH không có Sales không được gửi. Không dùng sudo() để nâng quyền người thao tác. PM/Admin nếu cần quyền gửi phải có nhóm Sales/Manager phù hợp; chốt khác biệt giữa mô tả schema và RBAC theo Jira với Leader.
- Đề xuất campaign key = event ID + promo code chuẩn hóa (trim/case), loại promo; chốt với Leader có cần campaign ID riêng không. Chặn gửi lại cho cùng lead + campaign, đồng thời không lặp cùng email + event + mã ưu đãi theo database-schema. Dùng khóa/ràng buộc DB trên reservation gửi có hiệu lực trước khi tạo mail, xử lý race hai transaction và roll back savepoint khi conflict; không dựa vào search/count đơn lẻ. Hai bản nháp có thể tồn tại nhưng chỉ một được tạo mail. Không chặn chiến dịch hợp lệ khác.
- Chỉ explicit Sales action mới được tạo bản ghi mail Odoo kèm nội dung đã duyệt; queue chỉ được tạo sau duyệt, có khóa chống lặp và link mail. Cập nhật sent/sent_at khi mail xác nhận gửi thành công, không gắn sent khi chỉ mới vào queue. Nếu mail lỗi: ghi trạng thái an toàn, không tạo bản gửi thứ hai; trường hợp chưa rõ SMTP đã gửi hay chưa cần người xử lý đối soát, không tự động resend. Xác nhận semantics này trong review; kiểm thử mô phỏng transport, không gửi thật.

### 3.3. Wizard + giao diện — 2 giờ
- Mở CRM → Promo Drafts → Generate; chọn sự kiện và promo_code do nhân viên nhập/kiểm tra, Lead hợp lệ của sự kiện (`cdpy_event_id`, `cdpy_ai_qualified`, `email_from` hoặc partner có email đã xác thực), lọc bằng ORM batch và quyền user. Lead thiếu email hoặc không khớp event bị bỏ qua kèm lý do. Không cho AI chọn arbitrarily recipient, promo code, giá hay event.
- Gọi `env["cdpy.ai.client"].generate_structured(request_payload)` trong backend, `task_type="promo_draft"`, `trace_id` UUID, `system_instruction`, `trusted_context`, `untrusted_user_input`, schema `PromoDraftOutput` có sẵn. Không gọi Gemini trực tiếp.
- Schema thực tế: `subject` (5–200 ký tự), `body_text` (20–2500 ký tự), `auto_send_allowed=false`; additionalProperties=false. Dùng schema đúng contract, không cho AI thực thi gửi. Chỉ đưa facts cần thiết đã kiểm tra, mô tả nhu cầu/tóm tắt đã khử PII vào input có giới hạn; không đưa email/SĐT/tên thật, full transcript hoặc token vào Gemini. Render body_text đã escape/sanitize thành body_html; chặn header injection/HTML không an toàn; số liệu lấy ORM. Người nhận được lấy từ DB, không lấy từ AI.
- Nếu AI disabled/401/429/timeout/JSON sai schema/fallback_required: báo lỗi an toàn, không tạo draft giả với nội dung rỗng, giữ dữ liệu cũ, không gửi mail; cho nhân viên thử lại thủ công hoặc soạn tay nếu được duyệt phạm vi. Không làm hỏng Live Chat, Event hay Lead.
- Demo: Lead synthetic `test@example.invalid`, sự kiện Demo Workshop, mã SAVE20 do nhân viên nhập. Screenshot 1 draft chưa gửi; đổi user Event thử approve/send chặn; đổi Sales duyệt, mock send một lần, chặn lần hai. Không dùng email thật.

### 3.4. Kiểm thử và minh chứng — 1,5 giờ
Thực hiện mục 5, ghi lại output thực tế (không claim Pass trước khi chạy). Đây là ước tính Jira; nếu tích hợp/queue cần thêm thời gian, báo Tình ngay thay vì bỏ kiểm thử.

## 4. Lưu ý kỹ thuật (Kế thừa Odoo / Security / Env / Fallback)

- **Vùng đỏ:** model/schema, ACL/record rules, state qua RPC, mail/queue, manifest và các XML view. Hồi quy quyền và luồng OTP, Lead, sentiment, Live Chat; test fresh install + upgrade trên Odoo 19.
- **Kế thừa Odoo:** `crm.lead`, `event.event`, `res.partner`, `mail.mail/mail.message`; dùng <list> thay <tree>, `crm.lead.phone` thay mobile; không sửa ORM core. Giữ depends hiện tại (cdpy_core_ai, cdpy_ai_livechat, auth_signup, crm, event_crm, event, event_product, mail).
- Chỉ gửi mock trong QA, tắt external SMTP/API thật, dữ liệu synthetic, không đọc/in .env, không commit credentials/log/dump DB/PII thật. Log mã lỗi sanitized, không lộ body/mail người thật. Dùng AI contract và cấu hình có sẵn.
- Đọc dữ liệu từ ORM theo lô; không search trong vòng lặp; validate quyền/lead trước khi tạo bản nháp; chống Prompt Injection, XSS và state bypass.
- Lưu ý known issue: Livechat form OWL bỏ qua header/sheet XML; không chỉnh view Live Chat của ODOO-42 vì task chỉ thêm màn hình CRM.
- **Hai điểm chốt trong review Plan:** (1) Campaign key (event + promo code) và phạm vi dedupe recipient/lead. (2) Queue/transport: state sent chỉ khi gửi thành công; không đồng nhất approved/queued/sent. Triển khai trên nhánh con theo phê duyệt của Tình, không sửa nhánh chung. Trước khi mở PR, xác nhận các quyết định này với nhóm nếu cần.

## 5. Cách kiểm tra (Verification)

| ID | Chuẩn bị | Thực hiện | Kết quả mong đợi |
|---|---|---|---|
| TC-CRM-04 / AC-08.1 | Sales, Lead synthetic được xác thực, event đúng, mock PromoDraftOutput, mock transport | Generate qua Wizard | draft + subject/body hợp lệ; email lấy ORM; không mail queue, 0 lần gọi transport |
| TC-CRM-05 / AC-08.1 | Event user không có Sales, draft từ 04, user khác/portal/public | Gọi approve/send qua ORM/RPC; thử đổi state trực tiếp | AccessError, giữ draft/approver rỗng, 0 mail; không thể bypass bằng direct write |
| TC-CRM-06 / AC-08.2 | Sales có quyền, draft hợp lệ, mock transport success | Duyệt + gửi; chạy mock xử lý mail; gửi lại | Chỉ 1 lần gửi mô phỏng, approved_by + sent_at đúng, state sent, lần hai bị chặn |
| TC-CRM-06 bổ sung | Hai draft cùng Lead/event/promo code (kể cả khác hoa/thường); cùng email trên Lead khác; 2 transaction | Gửi draft thứ nhất, thử gửi draft thứ hai đồng thời/lần lượt | Chỉ 1 reservation/mail cho cùng chiến dịch và người nhận; khác chiến dịch hợp lệ không bị chặn |
| RBAC hồi quy | Sales khác phụ trách, Manager, Event, Public/Portal | Đọc/sửa/gửi, tạo state=sent giả, đổi approver, xóa sent | RR-03/04, đúng quyền; audit sent bất biến |
| Fallback & mail error | Mock timeout/disabled/429/schema sai, SMTP lỗi | Generate và send có lỗi | Không tự gửi; báo lỗi an toàn; không ghi sent khi lỗi hoặc mới queue; không tạo mail trùng |
| TC-CRM-01..03 / ODOO-34 | OTP, lead synthetic | Tạo lead thiếu điều kiện, lead hợp lệ, lặp | Không lead rác, chống trùng và OTP luồng cũ vẫn pass |
| ODOO-42 | Mock sentiment, PII fixtures | Phân tích chat, tóm tắt, ghi lead | Phân quyền/sentiment/PII không regress |
| Core, Live Chat, Event | Nền tích hợp được Leader xác nhận | Chạy regression các test hiện có, đặc biệt handover/public context | Không thay đổi contract AI, CRM không phá đăng ký/Live Chat/Event |

- [ ] `python -m compileall -q addons`; kiểm tra XML/manifest/import/path, git diff/status; không secret/artefact.
- [ ] Odoo 19 Docker `odoo:19.0` + `postgres:16`, DB QA mới biệt lập: chạy fresh install `-i cdpy_crm_automation --test-enable --stop-after-init` và upgrade `-u cdpy_crm_automation --test-enable --stop-after-init` (chọn test tags theo thực tế).
- [ ] Pass 3/3 mã TC-CRM-04..06; ghi số test method thực chạy riêng, không đánh đồng với số mã TC; 0 ERROR/CRITICAL; chạy hồi quy liên quan. Nếu Docker/môi trường không khả dụng, ghi rõ chưa chạy và điều kiện còn thiếu; không đóng Done.
- [ ] Minh chứng UI: screenshot Wizard, draft state, Event AccessError, Sales approved/sent + audit, chặn gửi lại cùng Lead/campaign; log mock mail = 1; không chụp key/PII.
- [ ] Minh chứng cài mới và nâng cấp + log compile/TC/regression; cập nhật test-report nếu cần.
- [ ] Tình xem code, demo và kết quả thực tế trước khi cho phép push. Commit đúng `feat(crm-automation): ODOO-35 add human-approved promo drafts` (kèm Plan cùng PR); PR nhánh con → feature/crm-automation; dán link PR và 3 nhóm minh chứng trên vào Jira. Chuyển Review khi đủ điều kiện; Done chỉ sau review/merge của nhóm. Leader mở PR feature → develop.

**Nguồn kiểm tra:** [AGENTS.md](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/AGENTS.md), [Plan template](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/docs/KeHoach/README.md), [SRS](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/docs/requirements/SRS.md), [DB schema](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/docs/architecture/database-schema.md), [RBAC](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/docs/architecture/rbac-security.md), [test plan](https://github.com/CD-PY/CD-PY/blob/feature/crm-automation/docs/testing/test-plan.md), [PromoDraftOutput](https://github.com/CD-PY/CD-PY/blob/develop/addons/cdpy_core_ai/services/schemas.json), [Jira ODOO-35](https://chuyende-python-odoo.atlassian.net/browse/ODOO-35).

## 6. Nhật ký sửa lỗi / Cập nhật (Revision)
- 2026-12-26 (ODOO-35): khảo sát Jira/PR/branch và Plan draft. Chưa code, chưa chạy tests, chưa đổi Jira/commit/push. Chờ duyệt.


- 2026-12-27 (ODOO-35): Tình duyệt và yêu cầu thực hiện trên nhánh riêng. Jira In Progress. Leader đã nhận comment 10123; chưa xác nhận đồng bộ feature. Baseline feature 2fd75209, chạy hồi quy tích hợp trên develop nếu có thể; không ghi vào nhánh chung.

- 2026-12-27 (ODOO-35): Runtime Odoo 19/PostgreSQL 16.2 cài mới thành công; hai test lỗi do Odoo TransactionCase.assertRaises không nhận tuple. Đổi sang UserError (ValidationError kế thừa UserError), tắt signup mail của fixture; rerun upgrade 6/6 đã pass. Bổ sung kiểm tra tồn tại reservation theo khóa hash trước ràng buộc UNIQUE (ràng buộc DB vẫn bảo vệ race) để không log SQL ERROR với lần gửi trùng thông thường. Odoo 19 mail.mail có ACL system-only nên chỉ nâng quyền đúng thao tác tạo mail sau khi đã kiểm tra quyền Sales/record/recipient, reset context và không sudo CRM.

- 2026-12-27 (ODOO-35): Bản cuối kiểm tra Odoo 19 native, PostgreSQL 16.2: fresh install 6/6 và upgrade 6/6, hồi quy develop 75b402d4 + patch 22/22, cả ba log 0 ERROR/CRITICAL. Kiểm tra thêm form architecture đã render (Sales có nút duyệt, Event không có), Event action AccessError, 2 giao dịch đồng thời chỉ 1 reservation, mock send 1 lần và sent_at + approved_by đúng. Test race cố ý tạo unique violation trong log riêng, được bắt và trả lỗi nghiệp vụ; không có test failure. Cloud chưa có Docker và trình duyệt cloud không kết nối được server QA localhost; chưa có ảnh UI, sẽ bổ sung khi chạy Docker trên Windows. Chưa commit/push hay mở PR; chờ Tình xem kết quả.

### 2026-12-30 (ODOO-35) — Ba lỗi giao diện khuyến mãi

**Đã duyệt và triển khai local.** Chrome tiếng Việt trên `develop` tại `ec68523` hiển thị tiêu đề tiếng Anh, danh sách Lead trống thiếu hướng dẫn và lỗi tiếng Anh khi Core AI trả `CDPY_AI_AUTH_ERROR`. QA ghi nhận không phát sinh bản nháp hay email khi AI lỗi.

#### Thay đổi trong cdpy_crm_automation

1. **Danh sách bản nháp** — Trong `views/promo_draft_views.xml`, đặt nhãn rõ cho tám cột gồm Tiêu đề, Sự kiện, Khách hàng tiềm năng, Mã khuyến mãi, Trạng thái bản nháp, Trạng thái email, Người duyệt và Thời điểm gửi. Giữ cả `state` và `mail_state` để phân biệt phê duyệt với kết quả gửi. Giữ badge, tùy chọn hiển thị và giá trị kỹ thuật. Đã bổ sung bản dịch `vi_VN` cho các giá trị trạng thái bản nháp còn tiếng Anh qua `i18n/vi.po`.
2. **Chọn Lead** — Trong `views/promo_draft_wizard_views.xml`, Việt hóa nhãn và đặt hướng dẫn luôn thấy cạnh trường Lead. Đề xuất “Chỉ hiển thị Lead đủ điều kiện AI, có email và thuộc sự kiện đã chọn. Nếu danh sách trống, hãy kiểm tra sự kiện và kết quả xác thực OTP của khách.” Giữ nguyên domain, quyền truy cập và kiểm tra phía máy chủ.
3. **Lỗi AI** — Trong `wizard/promo_draft_wizard.py`, dùng thông báo có thể dịch “Chưa thể tạo bản nháp khuyến mãi an toàn. Vui lòng thử lại sau hoặc liên hệ quản trị viên. Chưa có email nào được gửi.” Giữ cơ chế chặn khi AI lỗi hoặc đầu ra không hợp lệ. Không hiển thị chi tiết cấu hình, không đổi Core AI hay luồng duyệt gửi.

#### Nghiệm thu và hồi quy sau khi sửa

- [x] Kiểm tra Chrome `vi_VN` với Sales và quản lý. Chụp đủ tám cột, phân biệt bản nháp đã duyệt với email chờ gửi hoặc gửi lỗi.
- [x] Thử sự kiện rỗng, Lead thiếu email, chưa đủ điều kiện, khác sự kiện và Lead hợp lệ. Đổi sự kiện và xác minh bộ lọc, quyền đọc, hướng dẫn và kiểm tra khi bấm tạo.
- [x] Trong `tests/test_promo_draft.py` và trên UI, kiểm tra thiếu khóa, timeout, kết quả sai cấu trúc. Lỗi hiển thị tiếng Việt, số bản nháp và email không tăng. AI thành công chỉ tạo nháp. Hồi quy phân quyền, phê duyệt, chống gửi trùng và đồng bộ trạng thái bằng email mô phỏng.
- [x] Kiểm tra Python, XML, manifest và bản dịch. Chạy cài mới và nâng cấp CRM trên Odoo 19 với `--test-enable --stop-after-init`, lưu log và ảnh ba tình huống. Kết quả bên dưới.

#### Kết quả QA ngày 30/12/2026

- Docker Odoo 19 và PostgreSQL 16, cài mới và nâng cấp đều đạt 51/51 test CRM. Sau khi chuyển hướng dẫn lên trên ô Lead để dropdown không che chữ, đã chạy lại nâng cấp 51/51 và Chrome tiếng Việt.
- Chrome với quản lý Sales xác nhận đủ tám nhãn, trạng thái Nháp, lọc sự kiện trống và Lead thiếu email hoặc chưa đủ điều kiện, chọn được Lead hợp lệ. Thiếu khóa AI hiện thông báo tiếng Việt, giữ nguyên 1 bản nháp và 0 email khuyến mãi.
- Kiểm tra phân quyền Sales bằng test Odoo. Mô phỏng hàng đợi và lỗi mail qua ORM, bản nháp vẫn ở trạng thái đã duyệt. Đã chụp cả Sales thường và quản lý trên Chrome với hai email QA mô phỏng, sau đó hủy cả hai trong hàng đợi. Không gửi email thật.

### ODOO-35 — Kiểm tra mã và nội dung email (đã duyệt và kiểm thử local)

Đã tái hiện trên DB Sprint 2 bằng ORM, sau đó rollback. Nhánh CRM `1de6353` vẫn cho đổi SAVE20 thành SAVE30 dù thư ghi SAVE20. Khóa chống trùng dùng SAVE30. Nội dung `<p><br></p>` vẫn qua duyệt.

**Phạm vi đã thực hiện trong cdpy_crm_automation**

1. Trong `models/promo_draft.py`, khóa mã sau khi tạo, cho phép ghi lại cùng mã đã chuẩn hóa. Đặt trường chỉ đọc trong `views/promo_draft_views.xml`. Nếu muốn đổi mã, tạo bản nháp mới. Giữ quyền sửa tiêu đề và nội dung trước duyệt.
2. Khi duyệt và trước khi xếp hàng, yêu cầu phần chữ hiển thị trong thân thư có đúng mã dưới dạng từ độc lập, không phân biệt hoa thường. SAVE200 không thay thế SAVE20. Kiểm tra cả bản nháp cũ. Nếu thiếu mã, hướng dẫn Sales bổ sung trước khi duyệt. Thư đã duyệt sai cần hủy và tạo lại. Sales vẫn kiểm tra thủ công các ưu đãi khác.
3. Khi tạo, sửa nội dung, duyệt và xếp hàng, loại thẻ HTML, giải mã thực thể và bỏ khoảng trắng, ký tự vô hình để kiểm tra có chữ hiển thị. Từ chối nội dung trống với thông báo tiếng Việt. Không thay đổi HTML gốc, schema, ACL, dữ liệu cũ hay hàng đợi hiện hữu.

**Hồi quy sau duyệt**

- [x] Bổ sung 4 test ORM trong `tests/test_promo_draft.py` và cập nhật dữ liệu giả của các ca gửi thành công, kể cả `tests/test_integration_br_traps.py`. Bao gồm sửa mã theo lô, mã thiếu, sai, trùng tiền tố, mã hợp lệ có định dạng HTML.
- [x] Kiểm tra thẻ rỗng, br, nbsp, ký tự vô hình, nội dung hợp lệ, bản nháp cũ và luồng duyệt kiêm gửi. Khi bị chặn không tạo mail hay giữ khóa gửi.
- [x] Chạy TC-CRM-04..06, phân quyền, chống gửi trùng, fallback AI và lỗi hàng đợi. Compile Python, kiểm tra XML và manifest, test Odoo 19 cài mới và nâng cấp DB QA, kiểm tra Chrome. Không gửi thư thật.

**Kết quả ngày 30/12/2026**

- Odoo 19 và PostgreSQL 16, cài mới và nâng cấp đều đạt 55/55 test CRM, gồm 10 test bản nháp. Google Gemini và SMTP được giả lập.
- Chrome trên DB nâng cấp xác nhận ô mã chỉ đọc. Hai bản nháp cũ sai mã hoặc rỗng bị chặn khi duyệt. Hai bản đã duyệt từ trước với cùng lỗi bị chặn khi xác nhận gửi. Bản có mã đúng được duyệt. Kiểm tra DB sau 5 ca cho thấy 0 thư khuyến mãi và không có khóa gửi nào được giữ.
