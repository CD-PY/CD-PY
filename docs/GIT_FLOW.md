# Git Flow — CD-PY (Odoo 18 Event & CRM AI Chatbot)

Đồ án môn Chuyên đề Python (19 buổi) — Tích Hợp AI Chatbot Hỗ Trợ Quản Lý Sự Kiện & CRM Trên Odoo 18 Community.
Cơ sở chia nhánh: Tài liệu BRD chuẩn IIBA BABOK® (`ODOO`) và kiến trúc kế thừa Odoo (`event`, `website_event`, `im_livechat`, `mail`, `crm`).

---

## 1. Tổng quan luồng

```text
main  ←  develop  ←  feature/<module>  ←  <module>-<JIRA-KEY>-<mô-tả>
 ▲          ▲              ▲                       ▲
 │          │              │                       └─ nhánh con: 1 thẻ Jira = 1 nhánh
 │          │              └─ nhánh chính của module (4 nhánh)
 │          └─ nhánh tích hợp
 └─ bản ổn định (demo / nộp bài)
```

```mermaid
gitGraph
    commit id: "init"
    branch develop
    checkout develop
    branch feature/ai-livechat
    checkout feature/ai-livechat
    branch ai-livechat-ODOO-12-event-context
    commit id: "feat: event context"
    checkout feature/ai-livechat
    merge ai-livechat-ODOO-12-event-context
    checkout develop
    merge feature/ai-livechat
    checkout main
    merge develop tag: "v1.0"
```

**Các bước:**

1. Team Leader (`K`) tạo thẻ **Jira (`ODOO-xx`)** / Issue và giao cho thành viên.
2. Người nhận tách **nhánh con** từ nhánh chính của module (`feature/<module>`).
3. Tạo file kế hoạch tại `docs/KeHoach/Sprint_<x>/<JIRA-KEY>_<mô-tả>.md`, duyệt xong mới code.
4. Làm xong → mở **PR từ nhánh con vào `feature/<module>`**.
5. Module hoàn thành → PR `feature/<module>` vào `develop`.
6. `develop` đã nghiệm thu theo 5 Ca mẫu (BRD mục 6.2) → PR `develop` vào `main`.

---

## 2. Cấu trúc nhánh

### 2.1. Hai nhánh dài hạn

| Nhánh | Vai trò | Ai được merge |
|---|---|---|
| `main` | Bản ổn định, dùng để demo và nộp bài | Team Leader (`K`), qua PR từ `develop` |
| `develop` | Nhánh tích hợp các module | Team Leader (`K`), qua PR từ `feature/*` |

Không commit trực tiếp vào `main` và `develop`.

### 2.2. Bốn nhánh chính theo phân hệ (tách từ `develop`)

| Nhánh | Phạm vi & Thành phần Odoo | Yêu cầu BRD liên quan |
|---|---|---|
| `feature/core-ai` | Cấu trúc Installable Module nền, AI Client, đọc cấu hình `.env`, logging, cơ chế Fallback khi AI API lỗi | BR-01, BR-05, Ca 5 |
| `feature/event-workflow` | Quy trình 6 giai đoạn & 5 cổng kiểm soát `G1–G5`, Dashboard đa sự kiện, AI trợ lý kiểu Chatter cho BTC | KPI-02, Mục 3.1 & 5.1 |
| `feature/ai-livechat` | Tích hợp AI vào Live Chat (`/event`), gắn `event_id` từ Odoo ORM, chặn lộ bản nháp & PII, Handover sang Thảo luận | BR-01, BR-03, BR-05, Ca 1–5 |
| `feature/crm-automation` | Tự động trích xuất Tên + Email/SĐT đẩy Lead vào CRM cột Mới, phân tích cảm xúc chat ☹️, soạn nháp khuyến mãi có duyệt | BR-02, BR-04, KPI-03, KPI-05 |

**Ghi chú:**
- Làm `feature/core-ai` trước để các phân hệ còn lại dùng chung lớp AI Client, xử lý ngoại lệ và cấu hình.

### 2.3. Nhánh con (theo thẻ Jira)

Git không cho tồn tại cùng lúc `feature/ai-livechat` và `feature/ai-livechat/ODOO-12-xxx`, vì nhánh trước chiếm mất "thư mục" của nhánh sau. Vì vậy nhánh con **không đặt dưới tiền tố `feature/`**.

Quy ước đặt tên:

```text
<module>-<JIRA-KEY>-<mô-tả-ngắn-không-dấu>
```

Ví dụ:

```text
core-ai-ODOO-5-ai-client-fallback
ai-livechat-ODOO-12-event-context
crm-automation-ODOO-18-lead-extraction
event-workflow-ODOO-22-gate-g1-g5
```

---

## 3. Thiết lập ban đầu (làm một lần)

```powershell
# 1. Tạo nhánh develop từ main
git checkout -b develop main

# 2. Tạo 4 nhánh phân hệ từ develop
foreach ($b in @("core-ai", "event-workflow", "ai-livechat", "crm-automation")) {
    git branch "feature/$b" develop
}

# 3. Đẩy lên remote
git push -u origin main develop
foreach ($b in @("core-ai", "event-workflow", "ai-livechat", "crm-automation")) {
    git push -u origin "feature/$b"
}
```

Trên GitHub: đặt `develop` làm **nhánh mặc định** và bật bảo vệ nhánh (Settings → Branches) cho `main` và `develop` (bắt buộc PR, ít nhất 1 review).

---

## 4. Quy trình làm một việc

```powershell
# Bắt đầu thẻ ODOO-12
git checkout feature/ai-livechat
git pull origin feature/ai-livechat
git checkout -b ai-livechat-ODOO-12-event-context

# 1. Tạo & duyệt file kế hoạch trong docs/KeHoach/Sprint_1/ODOO-12_event-context.md
# 2. Code trong phạm vi module, kiểm tra git status & git diff
git add addons/ docs/KeHoach/
git commit -m "feat(ai-livechat): ODOO-12 gắn event_id vào phiên livechat"

# Cập nhật nhánh chính về trước khi mở PR
git pull origin feature/ai-livechat

# Đẩy lên và mở PR vào feature/ai-livechat
git push -u origin ai-livechat-ODOO-12-event-context
```

---

## 5. Quy ước commit

Dạng `loại(module): <JIRA-KEY> mô tả ngắn`:

| Loại | Dùng cho |
|---|---|
| `feat` | Thêm tính năng |
| `fix` | Sửa lỗi |
| `docs` | Tài liệu / Kế hoạch |
| `refactor` | Sửa cấu trúc code, không đổi hành vi |
| `test` | Thêm hoặc sửa unit test / kịch bản nghiệm thu |
| `chore` | Việc vặt (cấu hình, dependency, CI) |

Ví dụ: `feat(crm-automation): ODOO-18 tự động tạo lead khi đủ thông tin`.

---

## 6. Quy tắc Pull Request & Review

- **Base branch là nhánh chính của module** (`feature/<module>`), không phải `main` hay `develop`.
- Tiêu đề PR theo quy ước commit và **bắt buộc chứa mã Jira** (`ODOO-xx`).
- Mỗi PR chỉ làm **một thẻ Jira**, kèm file kế hoạch trong `docs/KeHoach/Sprint_<x>/`.
- Dùng **Squash and merge** khi duyệt PR và xóa nhánh con sau khi merge.
- Kiểm tra trước khi merge:
  1. Không sửa core Odoo; chỉ đóng gói trong `addons/`.
  2. Tuân thủ `BR-01`..`BR-05` (không lộ dữ liệu nháp/PII, có Fallback khi AI API lỗi, không tự cấp vé/hoàn tiền).
  3. Không commit `.env`, `config/odoo.conf`, filestore, API key.

