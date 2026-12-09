# Quy ước làm việc — CD-PY (Odoo 18 Event & CRM AI Chatbot)

Tài liệu tóm tắt quy tắc Git và phát triển module Odoo 18 Community cho đồ án. Xem hướng dẫn đầy đủ, ví dụ lệnh và quy trình review tại [docs/GIT_FLOW.md](docs/GIT_FLOW.md).

---

## 1. Luồng nhánh Git (4 tầng)

```text
main  ←  develop  ←  feature/<module>  ←  <module>-<JIRA-KEY>-<mô-tả>
```

- **`main`**: Bản ổn định (demo / nộp bài). Chỉ merge từ `develop` qua PR khi đã kiểm thử toàn bộ.
- **`develop`**: Nhánh tích hợp các module. Chỉ merge từ `feature/<module>` qua PR.
- **`feature/<module>`** (các nhánh chính tách từ `develop`):
  1. `feature/core-ai` *(lớp tích hợp AI Client, cấu hình `.env`/System Parameters, fallback & logging — làm trước để các phần sau dùng chung)*
  2. `feature/event-workflow` *(quy trình sự kiện 6 giai đoạn, 5 cổng kiểm soát `G1–G5`, Dashboard đa sự kiện & Chatter BTC)*
  3. `feature/ai-livechat` *(AI trực 24/7 trên `/event`, gắn `event_id`, truy vấn ORM thời gian thực, bảo mật nháp/PII, Handover)*
  4. `feature/crm-automation` *(tự động trích xuất & đẩy Lead vào CRM, phân tích cảm xúc chat ☹️, soạn nháp tin khuyến mãi có duyệt)*
- **Nhánh con theo thẻ Jira**: Tách từ `feature/<module>`, đặt tên `<module>-<JIRA-KEY>-<mô-tả-ngắn-không-dấu>` (ví dụ: `ai-livechat-ODOO-12-event-context`). **Không** đặt dưới tiền tố `feature/`.

---

## 2. Quy tắc Git & Pull Request

- **Không commit trực tiếp** vào `main` và `develop`.
- Mở PR từ nhánh con vào **`feature/<module>`** (không mở thẳng vào `main` hay `develop`).
- Dùng **Squash and merge** khi duyệt PR và xóa nhánh con sau khi merge.

---

## 3. Quy ước Commit Message

Dạng `loại(module): <JIRA-KEY> mô tả ngắn`:
- `feat(core-ai): ODOO-5 thêm service gọi AI API và cơ chế fallback`
- `feat(ai-livechat): ODOO-12 gắn event_id vào phiên livechat`
- `fix(crm-automation): ODOO-21 chặn tạo lead khi thiếu email hoặc sđt`
- `docs(event-workflow): ODOO-8 cập nhật kế hoạch cổng kiểm soát G1-G5`
- `chore: cập nhật .gitignore và .env.example`

---

## 4. Quy tắc phát triển Odoo 18

- Đóng gói mọi thay đổi thành **Installable Module** trong `addons/`; **không** sửa file core của Odoo.
- Mỗi nhánh chỉ sửa trong phạm vi module/thành phần của mình; cần sửa phần dùng chung phải báo nhóm trước.
- Trước khi tạo PR, pull nhánh chính của module về để tránh xung đột:
  ```powershell
  git pull origin feature/<module>
  ```
- Khai báo đầy đủ `security/ir.model.access.csv` và record rules cho mọi model mới; kiểm tra phân quyền công khai (`public`/`portal`) vs nội bộ (`base.group_user`).
- Không commit `.env`, `config/odoo.conf`, filestore, `*.pyc`, `__pycache__/`, file log.

---

## 5. Quy tắc khi dùng AI hỗ trợ & Kiểm thử trước PR

- **Quy tắc Kế hoạch (Plan) theo mức độ tác động**:
  - **Tính năng mới:** Bắt buộc tạo file kế hoạch tại `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<mô-tả>.md` (theo mẫu [docs/KeHoach/README.md](docs/KeHoach/README.md)), duyệt xong mới code và **commit + push file plan lên cùng với code trong PR**.
  - **Lỗi nhỏ của chức năng đã có:** Bổ sung dòng ghi lỗi & cách sửa vào đúng file Plan cũ (nếu khác Sprint/người sửa thì tạo file ngắn trỏ link về Plan gốc và ghi rõ trong PR).
  - **Xung đột chức năng cũ hoặc đụng "Vùng đỏ" (`models/`, `security/`, `xpath`):** Bắt buộc viết lại/cập nhật Plan (kèm checklist test hồi quy các luồng cũ bị ảnh hưởng) trước khi sửa.
  - Luôn tự review `git diff` trước khi commit, và chép các lỗi hệ thống dễ lặp lại sang `docs/known-issues/<module>.md`.
- **Không** để AI tự ý `git commit` hoặc `git push`.
- **Không** dán mật khẩu DB, `admin_passwd` hoặc AI API key vào công cụ AI.
- Cập nhật `.env.example` nếu thêm biến môi trường mới và ghi chú lỗi đã gặp vào `docs/known-issues/<module>.md` (nếu cần).
- Kiểm tra cú pháp và test trước khi mở PR vào `feature/<module>`:
  ```powershell
  python -m compileall addons
  ```

