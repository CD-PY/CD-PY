# TÀI LIỆU ĐẶC TẢ AI SCHEMA & HỢP ĐỒNG DỮ LIỆU (AI CONTRACT SPECIFICATION)
# KIẾN TRÚC AI CHATBOT TÍCH HỢP ODOO 19 COMMUNITY (`CD-PY`)

| Thông tin | Giá trị |
| :--- | :--- |
| **Mã dự án (Jira Key)** | `ODOO` (Repo: `CD-PY`) |
| **Loại tài liệu** | AI Schema & Contract Specification — Bản điều chỉnh theo repo `CD-PY` |
| **Phiên bản** | 2.0 (Hiệu chỉnh từ bản v1.0 Multi-Agent sang kiến trúc 4 module `cdpy_*` trên Odoo 19) |
| **Ngày cập nhật** | 10/12/2026 |
| **Nền tảng & Ngôn ngữ** | **Odoo 19.0 Community**, **Python 3.10–3.12**, `requests>=2.32.3`, `python-dotenv>=1.0.1` |
| **AI Provider mặc định** | **Gemini API** (`gemini-3.5-flash-lite`, timeout `15s`, `max_tokens=1024`) |
| **Kiến trúc áp dụng** | **1 Module AI lõi dùng chung (`cdpy_core_ai`) + 3 Module nghiệp vụ tiêu thụ** (`cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`) đọc trực tiếp **Odoo 19 ORM** |
| **Tài liệu tham chiếu** | `AGENTS.md`, `ODOO-7_directory-map.md`, `KeThua_Va_ApDung_AI.md`, `Tai_lieu_thiet_ke_he_thong_quan_ly_su_kien_Odoo19_AI.md` |

> **Ghi chú hiệu chỉnh so với bản `.docx` gốc (v1.0):**
> Bản `.docx` gốc mô tả kiến trúc microservice gồm *FastAPI + LangGraph + Instructor + LiteLLM + 1 Supervisor + 1 Router + 6 Specialist Agents + Tool Gateway + 17 Tools + pgvector*. Để phù hợp với kiến trúc **4 Installable Modules (`cdpy_*`) trong Odoo 19** và phạm vi **19 buổi** của nhóm `HOW`, tài liệu này loại bỏ tầng điều phối LangGraph/FastAPI/17 tools thanh toán–HĐĐT, thay bằng **Hợp đồng dữ liệu chuẩn hóa nội bộ giữa `cdpy_core_ai` và 3 module Odoo tiêu thụ**, kết hợp **Structured JSON Output** khi gọi Gemini API.

---

## 1. TỔNG QUAN & NGUYÊN TẮC THIẾT KẾ AI CONTRACT

### 1.1 Mục tiêu của AI Schema trong `CD-PY`
Hợp đồng dữ liệu (AI Contract) là chuẩn giao tiếp thống nhất giữa:
1. **Lớp chuẩn bị ngữ cảnh từ Odoo ORM** (`services/event_context.py`, `lead_qualification.py`, v.v.): truy vấn dữ liệu thật từ Odoo 19 theo đúng quyền người dùng (`public` vs `base.group_user`) và đóng gói thành payload sạch.
2. **Lớp AI Client dùng chung (`cdpy_core_ai/services/ai_client.py`)**: gửi request tới Gemini API qua HTTPS (`requests`), ép kiểu đầu ra JSON, kiểm soát timeout `15s`, ghi `cdpy.ai.log` và trả kết quả chuẩn hóa.
3. **Lớp kiểm soát & thực thi trong từng module**: kiểm chứng dữ liệu trả về từ AI (coi output AI là *untrusted data*), áp dụng `BR-01`–`BR-05`, chỉ ghi vào Odoo ORM bằng các hàm nghiệp vụ cố định đã duyệt.

### 1.2 Năm nguyên tắc bắt buộc (Theo `AGENTS.md` §6)
1. **ORM Grounding (`BR-01`):** LLM chỉ được trả lời dựa trên `orm_context` truyền vào tại thời điểm hỏi; cấm suy đoán giá vé, tồn chỗ, ngày giờ hoặc doanh thu. Phiên chat Live Chat phải gắn chặt `cdpy_event_id`.
2. **Qualify Lead chặt (`BR-02`):** Dữ liệu ứng viên Lead do AI trích xuất chỉ được phép tạo `crm.lead` cột `Mới` khi đã có đủ **Tên thật + (Email hợp lệ hoặc SĐT hợp lệ) + Nhu cầu rõ ràng**.
3. **Cách ly công khai / nội bộ (`BR-03`):** `orm_context` gửi cho luồng khách `/event` tuyệt đối không chứa sự kiện nháp (`website_published=False`) hay Email/SĐT của người tham dự khác.
4. **Human-in-the-loop (`BR-04`):** AI không tự ý thực hiện bất kỳ thao tác ghi nhạy cảm nào (cấp/hủy vé, sửa giá/quota, hoàn tiền, duyệt cổng `G1–G5`, bấm gửi email khuyến mãi hàng loạt). Output AI chỉ tạo bản nháp (`cdpy.crm.promo.draft`) hoặc gợi ý để nhân viên xác nhận.
5. **Fallback & Chống tiêm lệnh (`BR-05` & Untrusted Data):** Khi Gemini API lỗi, timeout `> 15s`, trả JSON sai schema, hoặc `AI_CHATBOT_ENABLED=False` → trả `fallback_required: true` để chuyển ngay sang nhân viên trực Thảo luận (`im_livechat`), không làm gián đoạn `/event`. Không bao giờ cho phép output AI gọi động tên model hoặc method ORM tùy ý.

---

## 2. HỢP ĐỒNG CỐT LÕI CỦA `cdpy_core_ai`

### 2.1 Cấu hình môi trường (`AIConfig` — đọc từ `.env` / `ir.config_parameter`)
Khớp với `.env.example` của repo `CD-PY`:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "CDPYAIConfig",
  "type": "object",
  "required": ["provider", "model", "timeout_seconds", "max_tokens", "chatbot_enabled", "handover_fallback_enabled"],
  "properties": {
    "provider": { "type": "string", "enum": ["gemini", "openai_compatible"] },
    "model": { "type": "string", "default": "gemini-3.5-flash-lite" },
    "timeout_seconds": { "type": "integer", "minimum": 3, "maximum": 30, "default": 15 },
    "max_tokens": { "type": "integer", "minimum": 128, "maximum": 4096, "default": 1024 },
    "chatbot_enabled": { "type": "boolean", "default": true },
    "handover_fallback_enabled": { "type": "boolean", "default": true }
  },
  "additionalProperties": false
}
```

> **Bảo mật Key:** `AI_API_KEY` không nằm trong `AIConfig` serializable khi log hay trả ra UI; chỉ đọc trong RAM tại `ai_client.py` lúc gửi HTTP header/param tới Gemini API.

### 2.2 Schema Yêu cầu tới `ai_client.py` (`AIClientRequest`)
Mọi module (`cdpy_event_workflow`, `cdpy_ai_livechat`, `cdpy_crm_automation`) gọi `cdpy_core_ai` theo cấu trúc thống nhất:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "CDPYAIClientRequest",
  "type": "object",
  "required": ["correlation_id", "feature_module", "actor_scope", "system_instruction", "orm_context", "user_message", "response_schema_name"],
  "properties": {
    "correlation_id": { "type": "string", "minLength": 12, "maxLength": 64 },
    "feature_module": {
      "type": "string",
      "enum": ["ai_livechat", "event_workflow", "crm_automation"]
    },
    "actor_scope": {
      "type": "string",
      "enum": ["public_visitor", "internal_btc", "internal_crm"]
    },
    "event_id": { "type": ["integer", "null"], "minimum": 1 },
    "system_instruction": { "type": "string", "maxLength": 3000 },
    "orm_context": {
      "type": "object",
      "description": "Dữ liệu thật đã lọc quyền từ Odoo 19 ORM; không chứa secrets hoặc PII không cần thiết"
    },
    "conversation_history": {
      "type": "array",
      "maxItems": 10,
      "items": {
        "type": "object",
        "required": ["role", "content"],
        "properties": {
          "role": { "type": "string", "enum": ["user", "assistant"] },
          "content": { "type": "string", "maxLength": 1500 }
        },
        "additionalProperties": false
      }
    },
    "user_message": { "type": "string", "minLength": 1, "maxLength": 2000 },
    "response_schema_name": {
      "type": "string",
      "enum": ["LiveChatAIOutput", "BTCAssistantOutput", "LeadQualificationOutput", "ChatSentimentOutput", "PromoDraftOutput"]
    }
  },
  "additionalProperties": false
}
```

### 2.3 Schema Phản hồi từ `ai_client.py` (`AIClientResponse`)
Đảm bảo mọi lỗi mạng, timeout, quota hay sai JSON đều được chuẩn hóa về một envelope duy nhất để module gọi xử lý fallback an toàn (`BR-05`):

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "CDPYAIClientResponse",
  "type": "object",
  "required": ["correlation_id", "status", "fallback_required", "latency_ms", "audit_logged"],
  "properties": {
    "correlation_id": { "type": "string" },
    "status": {
      "type": "string",
      "enum": ["success", "timeout", "api_error", "invalid_output", "disabled"]
    },
    "fallback_required": { "type": "boolean" },
    "structured_data": { "type": ["object", "null"] },
    "error_code": { "type": ["string", "null"] },
    "safe_fallback_message": { "type": ["string", "null"] },
    "latency_ms": { "type": "integer", "minimum": 0 },
    "token_usage": {
      "type": ["object", "null"],
      "properties": {
        "prompt_tokens": { "type": "integer", "minimum": 0 },
        "completion_tokens": { "type": "integer", "minimum": 0 }
      },
      "additionalProperties": false
    },
    "audit_logged": { "type": "boolean", "const": true }
  },
  "additionalProperties": false
}
```

---

## 3. HỢP ĐỒNG DỮ LIỆU CHO 3 MODULE NGHIỆP VỤ

### 3.1 Module `cdpy_ai_livechat` (Trợ lý Khách tham dự trên `/event`)

#### A. Ngữ cảnh ORM truyền vào (`VisitorEventContext`)
Được lắp ráp bởi `cdpy_ai_livechat/services/event_context.py` chỉ từ các bản ghi `event.event` có `website_published = True`:
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "VisitorEventContext",
  "type": "object",
  "required": ["queried_at", "scope", "events"],
  "properties": {
    "queried_at": { "type": "string", "format": "date-time" },
    "scope": { "type": "string", "const": "public_published_only" },
    "active_event_id": { "type": ["integer", "null"] },
    "events": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["event_id", "name", "date_begin", "date_end", "venue", "event_url", "tickets"],
        "properties": {
          "event_id": { "type": "integer" },
          "name": { "type": "string" },
          "date_begin": { "type": "string", "format": "date-time" },
          "date_end": { "type": "string", "format": "date-time" },
          "venue": { "type": "string" },
          "description_excerpt": { "type": "string", "maxLength": 1000 },
          "event_url": { "type": "string" },
          "tickets": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["ticket_id", "name", "price", "seats_available", "sale_available"],
              "properties": {
                "ticket_id": { "type": "integer" },
                "name": { "type": "string" },
                "price": { "type": "number", "minimum": 0 },
                "seats_available": { "type": "integer", "minimum": 0 },
                "sale_available": { "type": "boolean" }
              },
              "additionalProperties": false
            }
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

#### B. Output Schema từ Gemini (`LiveChatAIOutput`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "LiveChatAIOutput",
  "type": "object",
  "required": ["reply_text", "detected_intent", "needs_handover", "cited_event_ids"],
  "properties": {
    "reply_text": { "type": "string", "minLength": 1, "maxLength": 2000 },
    "detected_intent": {
      "type": "string",
      "enum": ["event_qa", "ticket_inquiry", "lead_interest", "ask_contact_info", "complaint", "human_request", "out_of_scope"]
    },
    "needs_handover": { "type": "boolean" },
    "handover_reason": {
      "type": ["string", "null"],
      "enum": [null, "customer_request", "complaint", "out_of_scope", "insufficient_orm_data"]
    },
    "cited_event_ids": {
      "type": "array",
      "items": { "type": "integer", "minimum": 1 }
    },
    "extracted_lead_candidate": {
      "type": ["object", "null"],
      "required": ["contact_name", "has_clear_intent"],
      "properties": {
        "contact_name": { "type": ["string", "null"], "maxLength": 120 },
        "email": { "type": ["string", "null"], "maxLength": 150 },
        "phone": { "type": ["string", "null"], "maxLength": 30 },
        "need_summary": { "type": ["string", "null"], "maxLength": 500 },
        "has_clear_intent": { "type": "boolean" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

---

### 3.2 Module `cdpy_event_workflow` (AI Trợ lý BTC trong form `/odoo/events`)

#### A. Ngữ cảnh ORM truyền vào (`BTCEventContext`)
Truy vấn qua ORM cho nhân sự nội bộ (`base.group_user`) bằng `_read_group` (tránh N+1):
- Thông tin `event.event` hiện tại (`name`, `stage_name`, `date_begin`, `date_end`, `website_published`, `cdpy_current_gate`).
- Trạng thái 5 cổng `cdpy.event.gate` (`G1–G5`: `state`, `checklist_note`).
- Thống kê vé & đăng ký (`total_registered`, `confirmed_open`, `checked_in_done`, `cancelled`, `seats_available`).
- Danh sách sự cố đang mở từ `cdpy.event.incident` + danh sách sự kiện khác có khả năng trùng ngày/địa điểm.

#### B. Output Schema từ Gemini (`BTCAssistantOutput`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "BTCAssistantOutput",
  "type": "object",
  "required": ["answer_text", "proposed_action", "requires_human_confirm"],
  "properties": {
    "answer_text": { "type": "string", "minLength": 1, "maxLength": 2500 },
    "missing_gate_items": {
      "type": "array",
      "items": { "type": "string", "maxLength": 250 }
    },
    "proposed_action": {
      "type": "string",
      "enum": ["none", "draft_event_description", "draft_incident_note", "warn_schedule_conflict"]
    },
    "draft_payload": {
      "type": ["object", "null"],
      "properties": {
        "suggested_description": { "type": ["string", "null"], "maxLength": 2000 },
        "incident_title": { "type": ["string", "null"], "maxLength": 200 },
        "incident_severity": { "type": ["string", "null"], "enum": [null, "low", "medium", "critical"] },
        "incident_description": { "type": ["string", "null"], "maxLength": 1000 }
      },
      "additionalProperties": false
    },
    "requires_human_confirm": { "type": "boolean", "const": true }
  },
  "additionalProperties": false
}
```

---

### 3.3 Module `cdpy_crm_automation` (Lead, Cảm xúc Chat & Bản nháp Khuyến mãi)

#### A. Chuẩn hóa & Kiểm tra điều kiện tạo Lead (`LeadQualificationOutput` — `BR-02`)
`services/lead_qualification.py` chỉ cho phép ghi vào `crm.lead` (cột `Mới`) khi kiểm tra phía Python ORM xác nhận **cả 3 điều kiện**:
1. `contact_name` có nghĩa và độ dài `>= 2` ký tự.
2. Ít nhất một trong hai thông tin `email` (đúng định dạng) hoặc `phone` (đủ 9–15 chữ số) hợp lệ.
3. `has_clear_intent == true`.

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "LeadQualificationOutput",
  "type": "object",
  "required": ["qualified", "opportunity_title", "suggested_tags", "priority_stars", "chat_summary"],
  "properties": {
    "qualified": { "type": "boolean" },
    "rejection_reason": { "type": ["string", "null"] },
    "contact_name": { "type": ["string", "null"], "maxLength": 120 },
    "email": { "type": ["string", "null"], "maxLength": 150 },
    "phone": { "type": ["string", "null"], "maxLength": 30 },
    "opportunity_title": { "type": "string", "maxLength": 160 },
    "suggested_tags": {
      "type": "array",
      "maxItems": 4,
      "items": { "type": "string", "enum": ["Tài trợ", "Vé nhóm", "Thuê tổ chức", "Khách VIP", "Tư vấn chung"] }
    },
    "priority_stars": { "type": "string", "enum": ["0", "1", "2", "3"] },
    "chat_summary": { "type": "string", "maxLength": 800 }
  },
  "additionalProperties": false
}
```

#### B. Phân tích phiên chat đánh giá kém `☹️` & Câu hỏi lặp (`ChatSentimentOutput`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ChatSentimentOutput",
  "type": "object",
  "required": ["sentiment_label", "top_pain_points", "repeated_questions", "recommended_faq_updates"],
  "properties": {
    "sentiment_label": { "type": "string", "enum": ["positive", "neutral", "negative"] },
    "top_pain_points": { "type": "array", "items": { "type": "string", "maxLength": 200 } },
    "repeated_questions": { "type": "array", "items": { "type": "string", "maxLength": 200 } },
    "recommended_faq_updates": { "type": "array", "items": { "type": "string", "maxLength": 300 } }
  },
  "additionalProperties": false
}
```

#### C. Soạn nháp tin Khuyến mãi / Nhắc lịch (`PromoDraftOutput` — `BR-04`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "PromoDraftOutput",
  "type": "object",
  "required": ["subject", "body_text", "auto_send_allowed"],
  "properties": {
    "subject": { "type": "string", "minLength": 5, "maxLength": 200 },
    "body_text": { "type": "string", "minLength": 20, "maxLength": 2500 },
    "auto_send_allowed": { "type": "boolean", "const": false }
  },
  "additionalProperties": false
}
```

---

## 4. BẢNG ĐỐI CHIẾU TỪ BẢN `.DOCX` CŨ (17 TOOLS / 6 AGENTS) SANG `CD-PY`

Bảng này giúp thành viên và Mentor đối chiếu nhanh các năng lực từ bản đặc tả Microservices v1.0 sang bản thiết kế `CD-PY` trên Odoo 19:

| Thành phần trong bản `.docx` v1.0 | Cách xử lý trong `CD-PY` (Odoo 19) | Trạng thái |
| :--- | :--- | :--- |
| `search_events`, `get_event_detail`, `get_event_schedule`, `get_ticket_availability` | Hàm `cdpy_ai_livechat/services/event_context.py` đọc trực tiếp từ `event.event` & `event.event.ticket` qua ORM. | **Giữ (đơn giản hóa qua ORM)** |
| `handoff_to_human` | Chuyển `discuss.channel` từ `ai_active` → `handed_off` cho nhân viên Thảo luận (`BR-05`). | **Giữ** |
| `create_crm_lead` | `cdpy_crm_automation/services/lead_qualification.py` kiểm tra `BR-02` và ghi `crm.lead` cột `Mới`. | **Giữ** |
| `get_event_summary`, `get_registration_report` | `cdpy_event_workflow` dùng `_read_group` trên `event.registration`, `cdpy.event.gate`, `cdpy.event.incident` cho AI Trợ lý BTC. | **Giữ (qua ORM nội bộ)** |
| `create_approval_request` | Thay bằng quy trình trình/duyệt trực tiếp trên `cdpy.event.gate` (`G1–G5`) và nút duyệt bản nháp `cdpy.crm.promo.draft` (`BR-04`). | **Đơn giản hóa trong Odoo** |
| `search_customer` | Kiểm tra trùng Lead/Partner nội bộ bằng ORM trong `cdpy_crm_automation`. | **Giữ (nội bộ CRM)** |
| `search_knowledge` (Hybrid RAG `pgvector`) | Không dùng `pgvector`; truyền mô tả sự kiện & FAQ đã duyệt trực tiếp từ ORM vào `orm_context`. | **Loại bỏ `pgvector`** |
| `create_registration_draft`, `confirm_registration`, `get_registration` (qua Payment Adapter) | Dùng trang đăng ký chuẩn của Odoo `website_event`; AI không tự tạo đơn/cấp vé (`BR-04`), chỉ tư vấn & hướng dẫn link `/event`. | **Thu gọn theo BRD** |
| `get_order_status`, `get_payment_status`, `create_refund_request` | Không tích hợp Payment Gateway/ngân hàng thật & hoàn tiền tự động trong 19 buổi. | **Out-of-Scope** |
| FastAPI, LangGraph, Instructor, LiteLLM, Tool Gateway, Odoo Adapter | Gộp thành `cdpy_core_ai/services/ai_client.py` gọi trực tiếp Gemini API bên trong Odoo 19. | **Loại bỏ Microservices** |

---

## 5. BẢO VỆ AI, CHỐNG PROMPT INJECTION & KIỂM THỬ HỢP ĐỒNG

### 5.1 Quy tắc chống Prompt Injection & Bảo vệ dữ liệu (`AGENTS.md` §6.6)
1. **Cách ly chỉ thị hệ thống:** `system_instruction` được định nghĩa cố định trong mã nguồn Python của từng module; tin nhắn người dùng (`user_message`) và văn bản từ DB (`description_excerpt`) luôn đặt trong vùng dữ liệu người dùng, kèm chỉ dẫn bỏ qua mọi yêu cầu đổi vai trò, tiết lộ system prompt hoặc bỏ qua ràng buộc bảo mật.
2. **Validate chặt đầu ra JSON:** `ai_client.py` parse JSON trả về từ Gemini và kiểm tra đủ trường bắt buộc, đúng kiểu và đúng `enum`. Nếu sai định dạng hoặc phát hiện trường lạ vượt ngoài allowlist → đánh dấu `status="invalid_output"` và trả `fallback_required=True`.
3. **Không thực thi lệnh động:** Tuyệt đối không dùng `eval()`, `exec()`, SQL chuỗi nối tay hay gọi `getattr(env[model], method)` dựa trên chuỗi AI trả về. Mọi hành động ghi (tạo Lead cột `Mới`, tạo `cdpy.crm.promo.draft`, tạo nháp sự cố) đều đi qua hàm Python tường minh đã kiểm tra quyền.
4. **Che thông tin nhạy cảm trong log:** Trước khi ghi `cdpy.ai.log`, xóa mọi API key (`AIza...`), token, mật khẩu và che bớt SĐT/Email nếu xuất hiện trong `error_summary`.

### 5.2 Yêu cầu kiểm thử hợp đồng (`tests/`)
Theo `ODOO-7_directory-map.md` §7, mọi unit test chạy bằng `--test-enable --stop-after-init` **bắt buộc dùng mock response** của Gemini API (tuyệt đối không gọi API thật hay commit API key vào test/CI):
- `cdpy_core_ai/tests/test_ai_client.py`: Kiểm tra parse JSON thành công, xử lý HTTP error 429/500, xử lý timeout `> 15s`, xử lý JSON lỗi và trường hợp `AI_CHATBOT_ENABLED=False` đều trả `fallback_required=True` và ghi `cdpy.ai.log`.
- `cdpy_event_workflow/tests/test_event_workflow.py`: Kiểm tra khóa chuyển stage/mở bán khi chưa qua `G1–G5`, cô lập dữ liệu nhiều sự kiện, phân quyền BTC vs khách.
- `cdpy_ai_livechat/tests/test_event_chat.py`: Kiểm tra gắn `event_id`, không lộ sự kiện nháp/PII (`BR-03`), chống prompt injection, chuyển nhân viên khi AI lỗi hoặc khách khiếu nại (`BR-05`).
- `cdpy_crm_automation/tests/test_crm_automation.py`: Kiểm tra chặn Lead rác khi thiếu Email/SĐT (`BR-02`), tạo Lead đúng cột `Mới` khi đủ điều kiện, và bản nháp khuyến mãi không tự gửi khi chưa có xác nhận người dùng (`BR-04`).
