# CD-PY | Sơ đồ thư mục Repository và Kiến trúc Odoo

**Thẻ Jira:** `ODOO-7` (Phê duyệt bởi `ODOO-14`) · **Phiên bản:** `V4` · **Trạng thái:** **`Approved` (Đã phê duyệt)**.\
**Phạm vi:** Cấu trúc thư mục, phân quyền sở hữu, hướng phụ thuộc 1 chiều và ranh giới tích hợp đã được phê duyệt cho dự án Chatbot AI hỗ trợ quản lý Sự kiện & CRM trên **Odoo 19 Community** (chuẩn triển khai Giai đoạn 3; đồng bộ từ Odoo 18 theo `ADR-003` tại [decisions.md](decisions.md) và [ODOO-19-compat-check.md](../ODOO-19-compat-check.md)). Tài liệu đặc tả kỹ thuật đi kèm: [ODOO-14_architecture.md](ODOO-14_architecture.md), sơ đồ SVG Archify trong `img/`, và sơ đồ [ODOO-14_architecture.drawio](ODOO-14_architecture.drawio).

**Tóm tắt bản cập nhật đối chiếu**

- **Mục 1 & 2:** Bổ sung `docker-compose.yml`, `report/`, `docs/ODOO-5-notes.md`, `docs/ODOO-6-summary.md` và `odoo_addons/event_ai_assistant/`. Ghi rõ các tệp kiến trúc ODOO-14 và hai ảnh trong `img/` thuộc PR #5 `[P]`.
- **Mục 3:** Chốt `depends` theo phạm vi từng addon. Live Chat và CRM dùng `event_product` để đọc giá vé. `ODOO-15` chuẩn bị bản nền cài được trước khi đồng bộ xuống `feature/crm-automation` và các nhánh tính năng còn lại.
- **Mục 4 & 5:** Chốt `addons/cdpy_core_ai/models/ai_client.py` (`models.AbstractModel`, `_name = cdpy.ai.client`) là điểm vào duy nhất qua `env[...]`. Thư mục `services/` dành cho helper/adapter Python thuần. Ghi chú tùy chọn `models/promo_draft.py` + `security/ir.model.access.csv` nếu tách model nháp khuyến mãi.
- **Mục 8 & 10:** Đưa `docker-compose.yml` và `report/` vào cột Git-tracked. Ghi rõ quy tắc bỏ qua `.archify/` và hai ảnh SVG thuộc PR #5. Đồng bộ tên biến `AI_*` theo `.env.example` và cập nhật phần việc `ODOO-15`.
- **Liên kết tài liệu:** Bản Markdown dùng đường dẫn tương đối trong repo. Bản Google Docs dùng URL GitHub tương ứng.
- **Đồng bộ phiên bản Odoo 19 (`ODOO-18` / PR #9):** Cập nhật nhãn nền tảng mục tiêu từ Odoo 18 sang **Odoo 19 Community** (`odoo:19.0`) theo `ADR-003` ([decisions.md](decisions.md)) và kết quả kiểm chứng tương thích ở PR #6 ([ODOO-19-compat-check.md](../ODOO-19-compat-check.md)); giữ nguyên các ghi chú lịch sử `ODOO-5`, `ODOO-6` trên mốc Odoo 18 ban đầu.

---

## 1. Hiện trạng gốc repository đã kiểm chứng

Khảo sát ngày `2026-12-08` trên nhánh `main`, commit [`7cabbf413b8b68b94b83bc910f047d9c825c569a`](https://github.com/CD-PY/CD-PY/commit/7cabbf413b8b68b94b83bc910f047d9c825c569a). Toàn bộ 6 nhánh ban đầu trỏ về cùng một commit với cây thư mục theo dõi như sau:

```text
CD-PY/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug.md
│   │   └── feature.md
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml
├── addons/
│   └── .gitkeep
├── config/
│   └── odoo.conf.example
├── docs/
│   ├── GIT_FLOW.md
│   ├── KeHoach/
│   │   └── README.md
│   └── known-issues/
│       └── README.md
├── .env.example
├── .gitignore
├── AGENTS.md
├── CONTRIBUTING.md
├── README.md
└── requirements.txt
```

**Cập nhật ngày `2026-12-10` trên nhánh `develop` (`ODOO-3`, `ODOO-5`, `ODOO-6`, `ODOO-14`):** Nhánh `develop` hiện đã có thêm `docker-compose.yml`, `report/` (báo cáo tiến độ từ `ODOO-3`), `docs/ODOO-5-notes.md`, `docs/ODOO-6-summary.md`, và module thử nghiệm khả thi tạm thời `odoo_addons/event_ai_assistant/` dùng để kiểm chứng cơ chế `_inherit` trên Odoo 18 Community (`18.0-20261203`) với `event.event`, `crm.lead` và `event.registration`. Khi bước vào **Giai đoạn 3** (theo dõi tại thẻ `ODOO-15`), toàn bộ module cài đặt chính thức được chuẩn hóa vào `addons/cdpy_*`: đổi volume trong `docker-compose.yml` từ `./odoo_addons:/mnt/extra-addons` sang `./addons:/mnt/extra-addons`, chuẩn hóa `config/odoo.conf.example` (bỏ đường dẫn Windows cố định), gỡ cài đặt `event_ai_assistant` khỏi DB `odoo18` rồi xóa/lưu trữ rõ ràng `odoo_addons/`, và cài đặt/xác nhận `website_event`, `event_product`. Giữ nguyên toàn bộ các file cấu hình gốc ở thư mục root, đặc biệt là `AGENTS.md`.

---

## 2. Cấu trúc thư mục đã phê duyệt (Chuẩn Giai đoạn 3)

Chú thích: `[E]` đã tồn tại trên nhánh `origin/develop`; `[P]` thuộc nhánh `docs-ODOO-14-architecture`, đang chờ [PR #5](https://github.com/CD-PY/CD-PY/pull/5) vào `develop`; `[T]` tạm thời trên `origin/develop`, xử lý/dọn ở `ODOO-15`; `[A]` đã phê duyệt để triển khai ở Giai đoạn 3; `[C]` có điều kiện, chỉ tạo khi thực sự cần. Tên 4 module `cdpy_*`, cấu trúc thư mục và hướng phụ thuộc 1 chiều đã được chốt chính thức theo **`ODOO-14`**.

```text
CD-PY/
├── .github/                            [E] Mẫu PR / Issue / CI workflow
├── addons/                             [E] Chỉ chứa custom installable addons chính thức (Giai đoạn 3)
│   ├── .gitkeep                        [E] Giữ tạm đến khi có file addon thực tế
│   ├── cdpy_core_ai/                   [A] Lớp tích hợp AI dùng chung (feature/core-ai)
│   ├── cdpy_event_workflow/            [A] Vòng đời sự kiện 6 giai đoạn & cổng G1–G5 (feature/event-workflow)
│   ├── cdpy_ai_livechat/               [A] Trợ lý Live Chat công khai gắn event_id (feature/ai-livechat)
│   └── cdpy_crm_automation/            [A] Tự động hóa CRM & nháp khuyến mãi có duyệt (feature/crm-automation)
├── config/
│   └── odoo.conf.example               [E] Mẫu cấu hình Odoo an toàn (chuẩn hóa bỏ path cứng ở ODOO-15)
├── docs/
│   ├── README.md                       [C] Trang điều hướng tài liệu
│   ├── GIT_FLOW.md                     [E] Quy tắc chia nhánh và review PR
│   ├── ODOO-5-notes.md                 [E] Ghi chú dựng Docker Odoo 18 Community (ODOO-5)
│   ├── ODOO-6-summary.md               [E] Khảo sát model/view Odoo 18 & kiểm chứng _inherit (ODOO-6)
│   ├── KeHoach/
│   │   ├── README.md                   [E] Mẫu file kế hoạch (Plan) theo Jira
│   │   └── Sprint_<n>/                 [A] Các file kế hoạch Jira đã được duyệt
│   │       └── <JIRA-KEY>_<slug>.md
│   ├── requirements/
│   │   └── SRS.md                      [A] Tài liệu yêu cầu & tiêu chí nghiệm thu (ODOO-13)
│   ├── architecture/
│   │   ├── ODOO-7_directory-map.md     [E] Sơ đồ thư mục đã phê duyệt (tài liệu này; đang cập nhật ở ODOO-14)
│   │   ├── ODOO-14_architecture.md     [P] Kiến trúc 4 module & Contract AI ↔ Odoo ORM (Approved)
│   │   ├── ODOO-14_architecture.drawio [P] File sơ đồ Draw.io có thể chỉnh sửa (2 tab)
│   │   ├── img/                        [P] Hai ảnh SVG của ODOO-14 thuộc PR #5
│   │   └── adr/                        [C] Ghi chép quyết định kiến trúc quan trọng
│   ├── testing/
│   │   └── README.md                   [A] Kịch bản kiểm thử & chỉ mục minh chứng
│   ├── deployment/
│   │   └── README.md                   [C] Hướng dẫn cài đặt, phát hành & khôi phục
│   └── known-issues/
│       ├── README.md                   [E] Mẫu ghi chú lỗi kỹ thuật đã gặp
│       └── <module>.md                 [C] Chỉ tạo khi có lỗi đã tái hiện
├── odoo_addons/                        [T] Thư mục prototype ODOO-5/ODOO-6; dọn sau khi chuyển sang addons/ (ODOO-15)
│   └── event_ai_assistant/             [T] Gỡ cài đặt khỏi DB odoo18 trước khi xóa/lưu trữ
├── report/                             [E] Báo cáo tiến độ theo buổi (vd. report/Buoi3/)
├── .env.example                        [E] Biến môi trường chuẩn (không chứa key thật)
├── .gitignore                          [E] Loại trừ file tạm/cục bộ khỏi Git (quy tắc .archify/ thuộc PR #5 [P])
├── AGENTS.md                           [E] Quy tắc đang hiệu lực cho AI Agent
├── CONTRIBUTING.md                     [E] Quy tắc đóng góp mã nguồn của nhóm
├── docker-compose.yml                  [E] Môi trường dev Odoo 19 + PostgreSQL 16 (nâng lên odoo:19.0 & mount ./addons ở PR #6)
├── README.md                           [E] Điểm vào dự án & hướng dẫn chạy cục bộ
└── requirements.txt                    [E] Các thư viện Python bổ sung
```

Cấu trúc **4 addon** (`cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`) đã được phê duyệt chính thức theo `ODOO-14` nhằm hỗ trợ phân chia trách nhiệm song song trên 4 nhánh `feature/*`, cô lập phụ thuộc và cài đặt tăng dần. Không tạo sẵn cây thư mục rỗng và không sao chép core Odoo chỉ để khớp hình minh họa.

---

## 3. Ranh giới module & Hướng phụ thuộc 1 chiều đã phê duyệt

Mũi tên trỏ từ module **sử dụng (consumer)** đến module **cung cấp (provider)** khai báo trong `depends` của `__manifest__.py`. Mọi phụ thuộc đều là **1 chiều nghiêm ngặt (DAG — đồ thị có hướng không chu trình)**. Xem đầy đủ Contract `AI ↔ Odoo ORM` tại [ODOO-14_architecture.md](ODOO-14_architecture.md).

```mermaid
flowchart TD
    CRM["cdpy_crm_automation"] --> LC["cdpy_ai_livechat"]
    CRM --> CA["cdpy_core_ai"]
    LC --> CA
    EW["cdpy_event_workflow"] --> CA
    CA --> BASE["Odoo base / mail"]
    EW --> EVENT["Odoo event / website_event / mail"]
    LC --> CHAT["Odoo event / website_event / event_product / im_livechat / website_livechat / mail"]
    CRM --> OCRM["Odoo crm / event_crm / event / event_product / mail"]
    CA --> API["Nhà cung cấp AI bên ngoài (đã cấu hình)"]
```

| Addon đã phê duyệt | Nhánh chính | `depends` trực tiếp (Odoo 19 + `cdpy_*`) | Trách nhiệm / Ranh giới |
| --- | --- | --- | --- |
| `cdpy_core_ai` | `feature/core-ai` | `base`, `mail` | AI Client dùng chung, đọc cấu hình an toàn, timeout, che PII khi ghi log, chuẩn hóa lỗi và contract Fallback. Không chứa nghiệp vụ Event/CRM. |
| `cdpy_event_workflow` | `feature/event-workflow` | `cdpy_core_ai`, `event`, `website_event`, `mail` | Quy trình 6 giai đoạn, 5 cổng kiểm soát `G1–G5`, Dashboard đa sự kiện và AI trợ lý Chatter nội bộ. Model Odoo nắm trạng thái nghiệp vụ. |
| `cdpy_ai_livechat` | `feature/ai-livechat` | `cdpy_core_ai`, `event`, `website_event`, `event_product`, `im_livechat`, `website_livechat`, `mail` | Hỏi đáp công khai `/event`, gắn `event_id` vào phiên chat, đọc ORM theo lô đúng phân quyền, tách bạch công khai/nội bộ và Human Handover. Không tạo luồng bán vé/thanh toán riêng. |
| `cdpy_crm_automation` | `feature/crm-automation` | `cdpy_core_ai`, `cdpy_ai_livechat`, `crm`, `event_crm`, `event`, `event_product`, `mail` | Đọc `event_id` phiên chat và đánh giá `☹️` từ `cdpy_ai_livechat`, thẩm định và tạo `crm.lead`, đọc hạng vé và giá tham chiếu để soạn nháp tin khuyến mãi chờ người duyệt. Giữ quyền ghi CRM. |

Bảng trên chốt phụ thuộc trực tiếp cho bản nền `ODOO-15`. Trường `depends` trong `__manifest__.py` phải phản ánh đúng các câu lệnh `import`, kế thừa model (`_inherit`), tham chiếu XML và assets thực tế. Theo DAG 1 chiều của `ODOO-14`, hai chuỗi `cdpy_crm_automation → cdpy_ai_livechat → cdpy_core_ai` và `cdpy_event_workflow → cdpy_core_ai` tuyệt đối 1 chiều; **nghiêm cấm** phụ thuộc vòng và cấm `cdpy_core_ai` import ngược lên các addon nghiệp vụ cấp trên. **Thứ tự cài đặt:** `cdpy_core_ai` trước → `cdpy_event_workflow` và `cdpy_ai_livechat` → `cdpy_crm_automation`.

**Lưu ý triển khai phụ thuộc (`ODOO-15`):**
- Live Chat đọc giá vé trả lời khách theo `BR-01`. CRM đọc trực tiếp hạng vé và giá tham chiếu cho bản nháp khuyến mãi. Hai addon khai báo `event` cho model `event.event.ticket` và `event_product` cho trường `price`. Event Workflow dùng số liệu tồn vé từ `event` để kiểm tra cổng `G1–G5`. [Định nghĩa trường giá (tham chiếu nguồn Odoo 18)](https://github.com/odoo/odoo/blob/18.0/addons/event_product/models/event_type_ticket.py#L24); trường `price` trên `event.event.ticket` đã được xác nhận tồn tại (`float`, `store=True`) trên Odoo 19 tại [ODOO-19-compat-check.md](../ODOO-19-compat-check.md).
- `event_sale` phục vụ tích hợp đơn bán hàng cho vé và kéo theo `sale_management`. Chỉ thêm `event_sale` vào `depends` của addon có tính năng dùng trực tiếp luồng bán hàng này. [Manifest event_sale (tham chiếu nguồn Odoo 18)](https://github.com/odoo/odoo/blob/18.0/addons/event_sale/__manifest__.py#L21).
- Để nhánh `feature/crm-automation` không bị nghẽn đầu Sprint do phụ thuộc cứng vào `cdpy_core_ai` và `cdpy_ai_livechat`, nên dựng sẵn skeleton tối thiểu của 4 module (`__init__.py`, `__manifest__.py`, contract `cdpy.ai.client`, trường `cdpy_event_id` trên `discuss.channel`) trong `ODOO-15`, merge vào `develop` rồi đồng bộ xuống 4 nhánh `feature/*`. Bản nền `ODOO-15` được xác nhận khi Docker nạp từ `./addons` và cả bốn addon cài được trên cơ sở dữ liệu Odoo 19 mới.

---

## 4. Cấu trúc chuẩn của một Installable Addon (Odoo 19)

Cấu trúc tham chiếu theo chuẩn module Odoo 19; chỉ tạo các thư mục có điều kiện khi tính năng đã duyệt thực sự cần. Mọi package Python phải khai báo đầy đủ import trong `__init__.py`. Tên file ví dụ chỉ mang tính minh họa, không ép buộc thành tên model/API cố định.

```text
addons/<technical_addon_name>/
├── __init__.py                        # Điểm vào Python package
├── __manifest__.py                    # Metadata, depends, data, assets, installability
├── models/                            # Kế thừa ORM và ràng buộc nghiệp vụ
│   ├── __init__.py
│   └── <model>.py
├── security/                          # Tạo khi có model / phân quyền mới
│   ├── <module>_security.xml          # Nhóm quyền (groups) và record rules
│   └── ir.model.access.csv            # Ma trận quyền truy cập model
├── views/                             # View kế thừa UI, menu, QWeb template
│   └── <model>_views.xml
├── data/                              # Dữ liệu cấu hình, template, cron (nếu cần)
│   └── <purpose>_data.xml
├── controllers/                       # Chỉ tạo khi bắt buộc có HTTP endpoint riêng
│   ├── __init__.py
│   └── <route_group>.py
├── services/                          # Quy ước nhóm cho các helper tách gọn
│   ├── __init__.py
│   └── <service>.py
├── wizard/                            # Transient model workflow (tùy chọn)
├── static/
│   ├── src/                           # JS / XML / SCSS (chỉ khi cần)
│   └── tests/                         # Frontend test (nếu có asset UI)
├── i18n/                              # File dịch ngôn ngữ (khi cần)
├── demo/                              # Chỉ chứa dữ liệu demo giả lập (không PII thật)
└── tests/
    ├── __init__.py                    # Import các module test để Odoo tự nạp
    └── test_<behavior>.py
```

Khai báo các file XML/CSV trong `__manifest__.py` theo đúng thứ tự phụ thuộc (ví dụ: file định nghĩa `groups` trước `ir.model.access.csv` và `record rules`). Chỉ khai báo asset bundle khi cần thiết. Không tự tạo HTTP endpoint, wizard, cron job hay frontend bundle nếu cơ chế kế thừa có sẵn của Odoo đã đáp ứng đủ. Mọi điểm vào đăng ký trên Odoo registry (bao gồm `models.AbstractModel` gọi qua `env[...]`, như `cdpy.ai.client`) **phải đặt trong `models/`**; thư mục `services/` là quy ước riêng của dự án dành cho helper/adapter Python thuần không đăng ký trên Odoo registry, còn giao dịch nghiệp vụ và kiểm tra quyền vẫn thuộc về method của Odoo model. File test chỉ import trong `tests/__init__.py`, không import ở luồng runtime.

---

## 5. Phân bổ file theo tính năng (Minh họa)

Các tên file dưới đây minh họa mức tách trách nhiệm tối thiểu. Tên file, model và field chính thức sẽ được chốt trong từng file Plan Jira được duyệt; luôn ưu tiên kế thừa model có sẵn của Odoo thay vì tạo thực thể song song.

```text
addons/
├── cdpy_core_ai/
│   ├── __init__.py / __manifest__.py
│   ├── models/ai_client.py                  # AbstractModel "cdpy.ai.client" (điểm vào duy nhất qua env[...])
│   ├── models/res_config_settings.py        # Chỉ tạo nếu cần màn hình Settings
│   ├── services/ai_provider.py              # Adapter Python thuần nếu hỗ trợ nhiều nhà cung cấp AI
│   ├── views/res_config_settings_views.xml  # Giao diện cấu hình an toàn (tùy chọn)
│   └── tests/test_ai_client.py              # Mock provider cho ca thành công/lỗi
├── cdpy_event_workflow/
│   ├── __init__.py / __manifest__.py
│   ├── models/event_event.py                # Mở rộng trạng thái sự kiện & kiểm tra cổng G1–G5
│   ├── models/event_gate.py                 # Chỉ tạo nếu cần tách model cổng riêng
│   ├── security/                            # ACL và record rules cho sự kiện/cổng
│   ├── views/event_event_views.xml          # Giao diện BTC / Dashboard đa sự kiện
│   └── tests/test_event_workflow.py         # Test cổng kiểm soát, phân quyền, cô lập sự kiện
├── cdpy_ai_livechat/
│   ├── __init__.py / __manifest__.py
│   ├── models/                              # Mở rộng model phiên chat gốc (discuss.channel)
│   ├── services/event_context.py            # Tổng hợp ngữ cảnh sự kiện đã lọc theo quyền
│   ├── services/chat_response.py            # Điều phối phản hồi và fallback an toàn
│   ├── controllers/                         # Có điều kiện; ưu tiên tái sử dụng route gốc
│   ├── views/                               # Kế thừa template (nếu cần)
│   ├── static/src/                          # Asset giao diện chat (nếu cần)
│   └── tests/test_event_chat.py             # Test phạm vi publish, injection, handover, AI-off
└── cdpy_crm_automation/
    ├── __init__.py / __manifest__.py
    ├── models/crm_lead.py                   # Mở rộng / validate Lead gốc
    ├── models/promo_draft.py                # Tùy chọn nếu tách model nháp riêng (kèm ir.model.access.csv)
    ├── services/lead_qualification.py       # Kiểm tra tên thật, liên hệ & nhu cầu rõ ràng
    ├── services/marketing_draft.py          # Helper soạn bản nháp (chỉ lưu nháp, không tự gửi)
    ├── security/                            # Bắt buộc nếu tạo model nháp riêng (vd. cdpy.promo.draft)
    ├── views/crm_lead_views.xml             # Giao diện xem/duyệt (tùy chọn)
    └── tests/test_crm_automation.py         # Test lọc Lead, phân quyền, duyệt bản nháp
```

Mỗi thư mục Python thực tế (`models/`, `services/`, `controllers/`, `tests/`) đều phải có `__init__.py` tương ứng. Chỉ bổ sung file khi thẻ Jira tương ứng được duyệt, không tạo đồng loạt một lần. Tính năng phân tích cảm xúc và trợ lý Chatter cho BTC dùng chung `cdpy_core_ai` nhưng vẫn đặt đúng trong nhánh sở hữu của mình. Mọi cron job, field mới, model mới hoặc interface tích hợp đều phải giải trình rõ trong file Plan.

---

## 6. Ranh giới Runtime và Luồng dữ liệu

```mermaid
flowchart TD
    UI["Giao diện Khách / BTC / CRM"] --> ENTRY["Điểm vào gốc của Odoo hoặc controller đã duyệt"]
    ENTRY --> AUTH["Xác thực danh tính, vai trò, input và phạm vi event_id"]
    AUTH --> ORM["Đọc Odoo ORM theo quyền / luật nghiệp vụ"]
    ORM --> CTX["Ngữ cảnh tối thiểu được phép"]
    CTX --> CORE["Lớp AI adapter dùng chung (cdpy_core_ai)"]
    CORE --> PROVIDER["Nhà cung cấp AI bên ngoài"]
    PROVIDER --> CHECK["Kiểm chứng đầu ra / chặn hành động không an toàn"]
    CHECK --> RESULT["Câu trả lời hoặc bản nháp đề xuất"]
    CHECK --> FALLBACK["Chuyển nhân viên (Handover) hoặc phản hồi dự phòng"]
    RESULT --> HUMAN["Nhân viên có quyền duyệt (khi bắt buộc)"]
    HUMAN --> ORM
```

- **Odoo là nguồn chân lý duy nhất (System of Record)** cho sự kiện, đăng ký, check-in và giao dịch CRM. Đầu ra của AI là *untrusted data* — tuyệt đối không xem là lệnh có thẩm quyền hay câu lệnh SQL/ORM trực tiếp. Cấm gọi model/method động tùy ý, cấm truy cập chéo sự kiện và cấm vượt qua record rules. Tuân thủ nghiêm các quy tắc chống Prompt Injection và đọc ORM theo lô (batch) trong [ODOO-14_architecture.md](ODOO-14_architecture.md).
- **Ngữ cảnh tối thiểu & tách quyền:** Ngữ cảnh công khai chỉ chứa dữ liệu sự kiện đã xuất bản (`website_published = True`). Ngữ cảnh BTC và CRM yêu cầu phân quyền theo vai trò cụ thể. Chỉ gửi sang nhà cung cấp AI phần thông tin tối thiểu được phép — tuyệt đối không gửi API key/mật khẩu, bản ghi nội bộ thô hoặc dữ liệu cá nhân (PII) không cần thiết. Luôn kiểm tra `event_id` cả lúc đọc lẫn trước khi thực hiện thao tác được phép.
- **Tách vận chuyển AI khỏi nghiệp vụ:** Fail-safe khi hết quota, timeout, đầu ra sai định dạng hoặc tắt AI; trang `/event`, đăng ký vé và check-in gốc của Odoo vẫn hoạt động độc lập. Các thao tác gửi khuyến mãi hàng loạt, hoàn tiền, cấp vé và thanh toán bắt buộc có con người phê duyệt (`BR-04`).
- **Điều kiện tạo Lead CRM (`BR-02`):** Phải có tên thật hợp lệ, Email hoặc SĐT hợp lệ và nhu cầu rõ ràng. Yêu cầu thiếu thông tin hoặc bị từ chối tuyệt đối không được tạo Lead. Các quy tắc chống trùng/đồng thuận và ngoại lệ chi tiết sẽ đối chiếu thống nhất theo SRS (`ODOO-13`).

---

## 7. Phân bổ kiểm thử và nơi lưu minh chứng

| Hạng mục kiểm thử | Vị trí code / minh chứng |
| --- | --- |
| Kiểm tra cú pháp Python/XML và mã Jira CI | Workflow hiện có [.github/workflows/ci.yml](../../.github/workflows/ci.yml); chỉ sửa qua task CI được duyệt |
| Provider thành công, lỗi, timeout, JSON sai định dạng | `tests/` trong `cdpy_core_ai`, dùng mock provider; không dùng key thật hay gọi mạng ngoài |
| Kiểm soát cổng `G1–G5`, cô lập sự kiện, phân quyền | `tests/` trong `cdpy_event_workflow`; dùng dữ liệu giả lập nhiều sự kiện |
| Tách bạch công khai/nội bộ, Prompt Injection, Handover | `tests/` trong `cdpy_ai_livechat`; gồm cả injection trực tiếp/gián tiếp và ca tắt AI (`AI-off`) |
| Lọc Lead đạt chuẩn, khuyến mãi chỉ tạo nháp, chặn ghi trái phép | `tests/` trong `cdpy_crm_automation`; kiểm tra cả ca hợp lệ lẫn ca bị từ chối |
| Cài đặt/nâng cấp, phụ thuộc liên module, 5 Ca mẫu BRD | Database kiểm thử Odoo độc lập; minh chứng lưu tại `docs/testing/` và gắn vào Jira/PR |

Dùng cơ chế tự phát hiện test và test tag phù hợp của Odoo. CI hiện tại chỉ kiểm tra cú pháp Python, XML và mã Jira trên PR, chưa cài đặt Odoo thật hay chạy toàn bộ kịch bản nghiệm thu. Luôn ghi trung thực lệnh đã chạy, kết quả, các mục **chưa chạy** và phiên bản môi trường trong Plan/PR. Không commit bản dump DB test, lịch sử hội thoại thật của khách hay thông tin xác thực thật.

---

## 8. Ranh giới giữa file theo dõi trên Git và file cục bộ

| **Được theo dõi trên Git / review** | **Cục bộ / loại trừ khỏi Git** |
| --- | --- |
| Mã nguồn custom trong `addons/` và dữ liệu test/demo giả lập | Mã nguồn core Odoo ngoài dự án; database và filestore cục bộ |
| `docker-compose.yml`, `.env.example`, `config/odoo.conf.example` | `.env`, `config/odoo.conf`, secret và mật khẩu/API key thật |
| `requirements.txt` cho các gói Python bổ sung | `.venv/`, `__pycache__/`, `*.pyc`, file log cục bộ |
| Tài liệu Markdown (yêu cầu, kiến trúc, minh chứng) và `report/` không chứa PII | `.archify/` (quy tắc Git ignore thuộc PR #5 `[P]`), hội thoại thô, file export thật, bản sao lưu cục bộ và minh chứng riêng tư |

Môi trường phát triển chuẩn hiện dùng `docker-compose.yml` (khởi tạo ban đầu trên Odoo 18 ở `ODOO-5`, đã nâng lên **Odoo 19 Community** `odoo:19.0` + PostgreSQL 16 và mount `./addons:/mnt/extra-addons` ở `ODOO-15` / PR #6, kèm biến môi trường theo `.env.example`: `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_TIMEOUT_SECONDS`, `AI_MAX_TOKENS`, `AI_CHATBOT_ENABLED`, `AI_HANDOVER_FALLBACK_ENABLED`). Cần đối chiếu cấu hình nạp `.env` (`env_file`) và cách cài gói trong `requirements.txt` nếu dùng thư viện ngoài image `odoo:19.0` (chưa có `Dockerfile`). Hạ tầng phát hành/production ngoài phạm vi `docker-compose.yml` này không tự ý thêm khi chưa có thẻ Jira phê duyệt. Kiểm tra `.gitignore` trước khi tạo loại file cục bộ mới.

---

## 9. Luồng nhánh Git và điều hướng Pull Request

Cả 4 nhánh `feature/*` hiện đã tồn tại. Mũi tên bên dưới thể hiện **nhánh đích của Pull Request**, không phải triển khai tự động hay phụ thuộc addon.

```mermaid
flowchart LR
    T1["core-ai-ODOO-xx-slug"] --> F1["feature/core-ai"]
    T2["event-workflow-ODOO-xx-slug"] --> F2["feature/event-workflow"]
    T3["ai-livechat-ODOO-xx-slug"] --> F3["feature/ai-livechat"]
    T4["crm-automation-ODOO-xx-slug"] --> F4["feature/crm-automation"]
    F1 --> DEV["develop"]
    F2 --> DEV
    F3 --> DEV
    F4 --> DEV
    DEV --> MAIN["main"]
```

Mỗi nhánh con tương ứng 1 thẻ Jira và 1 file kế hoạch đã duyệt, mở PR về nhánh `feature/<module>` tương ứng. Team Leader phụ trách merge vào các nhánh dài hạn. Tuân thủ [GIT_FLOW.md](../GIT_FLOW.md) và [CONTRIBUTING.md](../../CONTRIBUTING.md), bao gồm **Squash and merge** và xóa nhánh con sau khi merge. Các tác vụ tài liệu dùng chung không thuộc riêng một module cần đi theo route PR được Team Leader phê duyệt (ví dụ: `docs-ODOO-14-architecture → develop`). Không commit trực tiếp vào `main` hay `develop`. Tại thời điểm khảo sát ban đầu (`2026-12-08`), GitHub đang để `main` là nhánh mặc định và `protected=false` cho mọi nhánh; cấu hình mục tiêu là đặt `develop` làm mặc định và bật bảo vệ cho `main` và `develop` (do maintainer có quyền thiết lập riêng).

---

## 10. Danh mục tài liệu tham chiếu & Tóm tắt phê duyệt

| Tài liệu hiện có | Mục đích |
| --- | --- |
| [README gốc](../../README.md) | Phạm vi dự án và hướng dẫn cài đặt |
| [AGENTS.md gốc](../../AGENTS.md) | Quy tắc đang áp dụng cho AI Agent |
| [Kiến trúc ODOO-14](ODOO-14_architecture.md) | Đặc tả kiến trúc 4 module & Contract `AI ↔ Odoo ORM` (Approved) |
| [Sơ đồ kiến trúc (SVG)](img/odoo14-modules-architecture.svg) (thuộc PR #5 `[P]`) | Sơ đồ SVG xuất từ Archify — 4 module `cdpy_*` & DAG 1 chiều |
| [Sơ đồ tuần tự (SVG)](img/odoo14-ai-orm-sequence.svg) (thuộc PR #5 `[P]`) | Sơ đồ SVG xuất từ Archify — Luồng Contract `AI ↔ Odoo ORM` |
| [Sơ đồ Draw.io](ODOO-14_architecture.drawio) | File sơ đồ kiến trúc & Contract `AI ↔ Odoo ORM` (2 tab) |
| [Ghi chú ODOO-5](../ODOO-5-notes.md) | Ghi chú cài đặt Docker ban đầu (Odoo 18 Community) |
| [Tổng kết ODOO-6](../ODOO-6-summary.md) | Khảo sát model/view gốc (Odoo 18 Community) & kiểm chứng `_inherit` |
| [Tương thích Odoo 19](../ODOO-19-compat-check.md) | Đối chiếu & kiểm chứng tương thích Odoo 18 vs Odoo 19 Community (`odoo:19.0`) |
| [Quyết định kiến trúc](decisions.md) | Các bản ghi ADR (`ADR-001`..`ADR-003`), gồm quyết định nâng lên Odoo 19 |
| [CONTRIBUTING.md](../../CONTRIBUTING.md) | Quy tắc đóng góp mã nguồn |
| [Git Flow](../GIT_FLOW.md) | Quy trình nhánh và review PR |
| [Mẫu kế hoạch](../KeHoach/README.md) | Định dạng chuẩn cho file Plan Jira |
| [Known Issues](../known-issues/README.md) | Ghi chú các lỗi kỹ thuật đã gặp |
| [Mẫu PR](../../.github/PULL_REQUEST_TEMPLATE.md) | Checklist khi mở Pull Request |
| [CI Workflow](../../.github/workflows/ci.yml) | Kiểm tra tự động trên GitHub Actions |
| [.env.example](../../.env.example) / [odoo.conf.example](../../config/odoo.conf.example) | Mẫu cấu hình an toàn không chứa bí mật |
| [requirements.txt](../../requirements.txt) | Thư viện Python bổ sung |

Tài liệu tham chiếu chính thức của Odoo (bản gốc đối chiếu 18.0; áp dụng tương ứng cho Odoo 19 Community): [coding guidelines](https://www.odoo.com/documentation/18.0/contributing/development/coding_guidelines.html), [module manifests](https://www.odoo.com/documentation/18.0/developer/reference/backend/module.html), [security](https://www.odoo.com/documentation/18.0/developer/reference/backend/security.html), [unit tests](https://www.odoo.com/documentation/18.0/developer/tutorials/unit_tests.html).

**Trạng thái phê duyệt (`ODOO-14`):** Tên 4 addon (`cdpy_core_ai`, `cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`), hướng phụ thuộc 1 chiều (DAG) và Contract `AI ↔ Odoo ORM` đã được **phê duyệt (`Approved`)** làm chuẩn triển khai cho Giai đoạn 3. Các công việc tiếp nối trước khi code tính năng gồm: chốt SRS và bộ Ca nghiệm thu (`ODOO-13`); hoàn tất `ODOO-15` (chuyển mount Docker sang `./addons`, gỡ `event_ai_assistant` khỏi DB rồi dọn `odoo_addons/`, chuẩn hóa `config/odoo.conf.example`, nạp `.env`/xử lý `requirements.txt` cho Docker, dựng skeleton 4 module `cdpy_*` và kiểm tra cài đặt trên DB mới với các phụ thuộc ở mục 3).
