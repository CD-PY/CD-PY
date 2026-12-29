# ODOO-34: Xác thực Email OTP, tài khoản Portal (`auth_signup`) & tạo `crm.lead` tự động (`FR-06`)

- **Thẻ Jira:** [`ODOO-34`](https://chuyende-python-odoo.atlassian.net/browse/ODOO-34)
- **Sprint:** `Sprint_2` (`31/12/2026 – 06/01/2027`)
- **Nhánh gốc:** `feature/crm-automation` (`bf580fe` — đã gồm `ODOO-42` `PR #43`)
- **Nhánh con:** `crm-automation-ODOO-34-lead-extraction`
- **Người thực hiện:** Châu Tuấn Kiệt (`ChauKiet`)

---

## 1. Mục tiêu
Hoàn thiện luồng **FR-06 mở rộng** trong `addons/cdpy_crm_automation` (tách biệt hoàn toàn OTP khỏi AI, không sửa core Odoo):
1. Khách trên trang `/event` hỏi đáp công khai (`FR-04`) bình thường — **không bị khóa chatbox**.
2. Khi khách bấm **`Đăng ký mua vé`** (hoặc có nhu cầu mua vé/nhận tư vấn), mở **form xác thực Email + OTP 6 số** nhỏ ngay trong `#cdpy_chatbox_panel` (luôn có nút **Hủy** & **Gặp CSKH**).
3. Backend Odoo tự sinh/lưu **hash SHA-256 + salt** của OTP (`cdpy.email.otp`), gửi mail qua **Outgoing Mail Server** của Odoo (kế thừa **Brevo SMTP** hoặc **Gmail SMTP `smtp.gmail.com:587`** từ dự án `06_Javaspring2`; tuyệt đối không commit secret).
4. Kiểm tra OTP **100% bằng Python (`hmac.compare_digest`)** — tuyệt đối không gửi OTP cho Gemini.
5. Khi xác thực thành công:
   - Nếu email thuộc **nhân viên nội bộ (`base.group_user`)**: chặn tạo/reset tài khoản (chống takeover).
   - Nếu email đã là **Portal user (`base.group_portal`)**: không reset mật khẩu, chỉ gắn `cdpy_verified_partner_id`.
   - Nếu email **mới**: tạo `res.partner` + Portal user và kích hoạt **`auth_signup`** gửi **link tự đặt mật khẩu** (không gửi mật khẩu thô).
   - Tự động tạo / chống trùng **`crm.lead`** cột đầu tiên (`New`) với **`cdpy_event_id`**, **`phone`** *(bỏ `mobile` theo Odoo 19)*, **`cdpy_ai_qualified=True`**, gắn **`cdpy_livechat_channel_id`** để `ODOO-42` tự đồng bộ cảm xúc & tóm tắt hội thoại lọc PII.

---

## 2. Phạm vi & File thay đổi *(Tác động "Vùng đỏ": `models/`, `security/`, `controllers/`, `views/`, `data/`)*
- `addons/cdpy_crm_automation/__manifest__.py` *(thêm `auth_signup`, đăng ký cron/views/assets mới)*
- `addons/cdpy_crm_automation/security/ir.model.access.csv` *(ACL `cdpy.email.otp`: Public không có quyền; `base.group_system` đọc/xóa audit)*
- `addons/cdpy_crm_automation/services/otp_security.py` *(hàm thuần Python: validate email, `secrets.randbelow`, SHA-256+salt, `hmac.compare_digest`, chuẩn hóa SĐT VN, che email, kiểm tra nhu cầu mua vé rõ ràng)*
- `addons/cdpy_crm_automation/models/cdpy_email_otp.py` *(model `cdpy.email.otp` + cron dọn OTP quá hạn > 1 giờ)*
- `addons/cdpy_crm_automation/models/crm_lead_extraction.py` *(mở rộng `discuss.channel` thêm `cdpy_email_verified`, `cdpy_verified_email`, `cdpy_verified_partner_id`, `cdpy_verified_session_hash`; mở rộng `crm.lead` thêm `cdpy_event_id`, `cdpy_ai_qualified`, hàm `cdpy_create_or_get_qualified_lead()` dùng `phone` & chống trùng)*
- `addons/cdpy_crm_automation/controllers/otp_lead.py` *(2 JSON-RPC route: `/cdpy_crm_automation/otp/request` và `/cdpy_crm_automation/otp/verify` kèm rate limit kép 60s / 3 email/giờ / 5 session/giờ)*
- `addons/cdpy_crm_automation/data/ir_cron_data.xml` *(cron mỗi 15 phút dọn OTP quá hạn)*
- `addons/cdpy_crm_automation/views/lead_otp_views.xml` *(hiển thị `cdpy_event_id`, `cdpy_ai_qualified`, `phone` trên `crm.lead` Kanban/List/Form và view audit `cdpy.email.otp`)*
- `addons/cdpy_crm_automation/views/website_event_otp_templates.xml` *(kế thừa `cdpy_ai_livechat.website_event_livechat_context` thêm nút `Đăng ký mua vé` + form Email/OTP nhúng)*
- `addons/cdpy_crm_automation/static/src/frontend/event_chatbox_otp.js` & `.css` *(UI form Email/OTP, đếm ngược gửi lại 60s, nút Hủy & Gặp CSKH)*
- `addons/cdpy_crm_automation/tests/test_otp_and_lead.py` *(`TC-OTP-01..08` & `TC-CRM-01..03`, mock SMTP)*

---

## 3. Checklist 8 chốt bảo mật
1. Không gửi mật khẩu thô qua email (chỉ dùng `auth_signup` gửi link đặt mật khẩu 1 lần).
2. 100% Python kiểm tra OTP (`hmac.compare_digest`), tuyệt đối không gửi OTP vào Gemini.
3. Chặn `base.group_user`; không reset mật khẩu Portal user cũ.
4. Sinh OTP 6 số bằng `secrets.randbelow`, lưu hash SHA-256 + salt, TTL 5 phút, max 5 lần sai → `blocked`.
5. Rate limit kép: cooldown 60s, max 3 mã / email / giờ, max 5 mã / session / giờ.
6. Gắn cờ xác thực với `request.session` server-side; bỏ qua mọi cờ `email_verified=true` từ client; kiểm tra `channel_uuid`.
7. Không lưu OTP thô trong `discuss.channel`, `mail.message`, hay `cdpy.ai.log`.
8. Không khóa hỏi đáp công khai (`FR-04`); chỉ chặn tạo Lead / đăng ký mua vé khi chưa xác thực.

---

## 4. Kế hoạch kiểm thử (Verification)
- `python -m compileall -q addons/cdpy_crm_automation` & parse XML (`0` thẻ `<tree>`, `0` `crm.lead.mobile`).
- Docker `odoo:19.0` + `postgres:16`: `-u cdpy_crm_automation --test-enable --test-tags /cdpy_crm_automation,/cdpy_ai_livechat --stop-after-init` — pass **`TC-OTP-01..08`**, **`TC-CRM-01..03`**, và hồi quy `ODOO-42` + `TC-LC-01..07`.
- Kiểm thử giao diện thực tế `/event` → form Email/OTP → CRM Lead cột Mới trên `localhost:8069`.

## 6. Nhật ký sửa lỗi và cập nhật

- 29/12/2026 · Hồi quy [ODOO-46](ODOO-46_sales-follow-up.md) khi cài cùng Event Workflow. Dữ liệu thử của TC-OTP-04/08 trình G2 ngay sau G1 nên bị chặn trước khi kiểm tra OTP. Dùng chung bước tạo sự kiện cho hai ca HTTP của CRM, chuyển sự kiện sang Booked sau khi duyệt G1 nếu có luồng giai đoạn. Giữ nguyên điều kiện duyệt cổng và các kiểm tra OTP.
