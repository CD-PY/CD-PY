import re
from datetime import datetime, timedelta

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from .event_gate import GATE_SELECTION, GATE_SEQUENCE

_CREATE_NAME_RE = re.compile(
    r"(?:tạo(?:\s+cho\s+tôi)?|khởi\s+tạo|lên\s+kế\s+hoạch|mở)(?:\s+(?:dự\s+án|sự\s+kiện|event))?\s*[:\-]?\s*(.+)",
    re.IGNORECASE,
)
_CANCEL_RE = re.compile(r"\b(hủy|huy|cancel|dừng|dung|bỏ sự kiện|bo su kien)\b", re.IGNORECASE)
_CALENDAR_RE = re.compile(r"\b(lịch|lich|nhắc lịch|nhac lich|calendar|reminder|tổng duyệt|tong duyet)\b", re.IGNORECASE)
_REPORT_RE = re.compile(r"\b(báo cáo|bao cao|tổng kết|tong ket|sau sự kiện|sau su kien|report|đóng sự kiện|dong su kien|g5)\b", re.IGNORECASE)
_SUBMIT_G3_RE = re.compile(r"\b(mở bán|mo ban|sẵn sàng|san sang|trình\s*(?:duyệt)?\s*g3|g3)\b", re.IGNORECASE)
_SEATS_RE = re.compile(r"\b(\d{1,5})\s*(?:người|nguoi|khách|khach|chỗ|attendee|seat)s?\b", re.IGNORECASE)
_DATE_RE = re.compile(
    r"(?:ngày|ngay)?\s*(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?(?:\s*(?:lúc|luc|từ|tu)?\s*(\d{1,2})(?:h|:)(\d{2})?)?",
    re.IGNORECASE,
)
_VENUE_RE = re.compile(
    r"(?:tại|tai|địa\s*điểm|dia\s*diem)\s*[:\-]?\s*([^,;\n\.]+)",
    re.IGNORECASE,
)
_DESC_RE = re.compile(
    r"(?:mô\s*tả|mo\s*ta|nội\s*dung|noi\s*dung)\s*[:\-]\s*([^\n]+)",
    re.IGNORECASE,
)
_TICKET_SEG_RE = re.compile(
    r"(?:hạng\s*vé|hang\s*ve|loại\s*vé|loai\s*ve|vé|ve)\s+([^,;\n]+)",
    re.IGNORECASE,
)
_PRICE_RE = re.compile(
    r"(miễn\s*phí|mien\s*phi|free|(\d+(?:[.,]\d+)?)\s*(tr|triệu|trieu|k|nghìn|nghin|ngàn|ngan|đ|vnd|d\b)?)",
    re.IGNORECASE,
)
_TICKET_QTY_RE = re.compile(
    r"(?:số\s*lượng|so\s*luong|sl)?\s*[:\-]?\s*(\d{1,5})\s*(?:vé|ve|chỗ|suất|suat|cái|cai)\b",
    re.IGNORECASE,
)

PROPOSED_ACTION_SELECTION = [
    ("none", "Đang theo dõi"),
    ("create_event_g1", "G1 — Đã tạo sự kiện nháp & Trình duyệt G1"),
    ("update_details_g2", "G2 — Đã cập nhật thông tin / vé"),
    ("submit_gate", "G3 — Đã trình duyệt G3 (Chờ Admin duyệt)"),
    ("request_cancel_g3", "G3 — Đã gửi yêu cầu hủy (Chờ Admin duyệt)"),
    ("create_calendar_g4", "G4 — Đã tạo lịch Calendar & Trình duyệt G4"),
    ("post_report_g5", "G5 — Đã lưu báo cáo & Trình duyệt G5"),
]


class CalendarEventCdpy(models.Model):
    _inherit = "calendar.event"

    cdpy_event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện liên quan (CDPY)",
        index=True,
        ondelete="set null",
        help="Liên kết lịch nhắc nhở G4 với sự kiện tương ứng.",
    )


class CdpyBtcChatMessage(models.Model):
    _name = "cdpy.btc.chat.message"
    _description = "Lịch sử tin nhắn Trợ lý AI BTC (Global Copilot)"
    _order = "id desc"

    session_id = fields.Many2one(
        comodel_name="cdpy.btc.chat.session",
        string="Phiên trò chuyện",
        required=True,
        ondelete="cascade",
        index=True,
    )
    role = fields.Selection(
        [("user", "BTC / Admin"), ("assistant", "Trợ lý AI (BTC)")],
        string="Vai trò",
        required=True,
    )
    author_name = fields.Char(string="Người gửi", required=True)
    gate_code = fields.Selection(selection=GATE_SELECTION, string="Cổng", default="G1")
    body = fields.Text(string="Nội dung", required=True)
    suggested_action = fields.Selection(
        selection=PROPOSED_ACTION_SELECTION,
        string="Kết quả thực thi",
        default="none",
    )
    created_at = fields.Datetime(
        string="Thời gian",
        default=fields.Datetime.now,
        readonly=True,
    )

    def unlink(self):
        raise UserError(
            _("Lịch sử trò chuyện Trợ lý AI BTC là dữ liệu kiểm toán nội bộ, không được xóa.")
        )


class CdpyBtcChatSession(models.Model):
    _name = "cdpy.btc.chat.session"
    _description = "Phiên Trợ lý AI BTC toàn cục (Agentic Copilot G1–G5 & Calendar)"
    _order = "write_date desc, id desc"

    name = fields.Char(
        string="Tiêu đề phiên",
        required=True,
        default="Phiên làm việc AI mới",
    )
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Người phụ trách",
        default=lambda self: self.env.user,
        required=True,
        readonly=True,
    )
    event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện liên kết",
        ondelete="set null",
        index=True,
        help="Để trống khi bắt đầu ở G1; AI tự tạo sự kiện nháp và gắn vào đây.",
    )
    current_gate = fields.Selection(
        selection=GATE_SELECTION,
        string="Cổng hiện tại",
        default="G1",
        required=True,
    )
    state = fields.Selection(
        [
            ("active", "Đang làm việc"),
            ("completed", "Đã hoàn tất"),
            ("cancelled", "Chờ duyệt hủy / Đã hủy"),
        ],
        string="Trạng thái phiên",
        default="active",
        required=True,
    )
    draft_input = fields.Text(
        string="Nhắn yêu cầu cho Trợ lý AI",
        help="Ví dụ: 'Tạo sự kiện Đón năm mới ngày 31/12 lúc 19h tại Hội trường A, 200 người, vé VIP 500k 50 vé, vé Thường 200k 150 vé'",
    )
    proposed_action = fields.Selection(
        selection=PROPOSED_ACTION_SELECTION,
        string="Trạng thái thực thi gần nhất",
        default="none",
        readonly=True,
    )
    proposed_event_name = fields.Char(string="Tên sự kiện")
    proposed_date_begin = fields.Datetime(string="Bắt đầu")
    proposed_date_end = fields.Datetime(string="Kết thúc")
    proposed_seats_max = fields.Integer(string="Sức chứa tối đa", default=100)
    proposed_venue_id = fields.Many2one(
        comodel_name="res.partner",
        string="Địa điểm",
    )
    proposed_description = fields.Text(string="Mô tả chương trình")
    proposed_cancel_reason = fields.Text(string="Lý do hủy (G3)")
    message_ids = fields.One2many(
        comodel_name="cdpy.btc.chat.message",
        inverse_name="session_id",
        string="Lịch sử trò chuyện",
    )
    gate_ids = fields.Many2many(
        comodel_name="cdpy.event.gate",
        compute="_compute_related_event_views",
        string="Cổng kiểm soát (G1–G5)",
    )
    ticket_ids = fields.Many2many(
        comodel_name="event.event.ticket",
        compute="_compute_related_event_views",
        string="Hạng vé đã tạo",
    )
    ticket_summary = fields.Text(
        string="Tóm tắt hạng vé & giá vé",
        compute="_compute_related_event_views",
    )
    calendar_event_ids = fields.Many2many(
        comodel_name="calendar.event",
        compute="_compute_calendar_event_ids",
        string="Lịch nhắc nhở (Calendar - G4)",
    )
    last_ai_reply = fields.Text(
        string="Phản hồi gần nhất của AI",
        readonly=True,
    )

    @api.depends("event_id", "event_id.cdpy_gate_ids.state", "event_id.event_ticket_ids")
    def _compute_related_event_views(self):
        for session in self:
            if session.event_id:
                session.gate_ids = [(6, 0, session.event_id.cdpy_gate_ids.ids)]
                tickets = session.event_id.event_ticket_ids
                session.ticket_ids = [(6, 0, tickets.ids)]
                if tickets:
                    lines = []
                    for t in tickets:
                        price = getattr(t, "price", 0.0) or 0.0
                        price_txt = f"{price:,.0f} đ" if price > 0 else "Miễn phí"
                        qty_txt = f"{t.seats_max} vé" if t.seats_max else "Không giới hạn"
                        lines.append(f"- {t.name}: {price_txt} ({qty_txt})")
                    session.ticket_summary = "\n".join(lines)
                else:
                    session.ticket_summary = "Chưa có hạng vé nào."
            else:
                session.gate_ids = [(6, 0, [])]
                session.ticket_ids = [(6, 0, [])]
                session.ticket_summary = "Chưa liên kết sự kiện."

    @api.depends("event_id")
    def _compute_calendar_event_ids(self):
        event_ids = self.mapped("event_id").ids
        by_event = {eid: [] for eid in event_ids}
        if event_ids:
            cal_events = self.env["calendar.event"].search(
                [("cdpy_event_id", "in", event_ids)],
                order="start asc, id asc",
            )
            for cal in cal_events:
                by_event[cal.cdpy_event_id.id].append(cal.id)
        for session in self:
            ids = by_event.get(session.event_id.id, []) if session.event_id else []
            session.calendar_event_ids = [(6, 0, ids)]

    def _check_btc_access(self):
        if not self.env.user.has_group("event.group_event_user"):
            raise AccessError(
                _("Chỉ nhân viên Ban tổ chức sự kiện (Event User) mới có quyền dùng Trợ lý AI BTC.")
            )

    def _log_message(self, role, body, gate_code=None, suggested_action="none"):
        self.ensure_one()
        author = self.env.user.name if role == "user" else "OdooBot (Trợ lý AI BTC)"
        msg = self.env["cdpy.btc.chat.message"].create(
            {
                "session_id": self.id,
                "role": role,
                "author_name": author,
                "gate_code": gate_code or self.current_gate,
                "body": body,
                "suggested_action": suggested_action,
            }
        )
        if role == "assistant":
            self.last_ai_reply = body
        return msg

    def _get_missing_g2_fields(self, event):
        missing = []
        if not event.date_begin or not event.date_end:
            missing.append("ngày giờ bắt đầu / kết thúc")
        if not event.address_id:
            missing.append("địa điểm tổ chức")
        if not event.seats_limited or not event.seats_max:
            missing.append("sức chứa tối đa")
        if not event.event_ticket_ids:
            missing.append("hạng vé & giá vé")
        if not event.description:
            missing.append("mô tả nội dung chương trình")
        return missing

    def _auto_submit_gate(self, event, gate_code):
        """Auto-submit a gate (never auto-approve: BR-04 strictly enforced)."""
        gate = self.env["cdpy.event.gate"].search(
            [("event_id", "=", event.id), ("gate_code", "=", gate_code)],
            limit=1,
        )
        if not gate:
            return None
        if gate.state in ("pending", "rejected"):
            gate.action_submit()
        return gate

    # ------------------------------------------------------------------
    # Vietnamese Natural Language Parsers (Tickets, Prices, Dates, Venue)
    # ------------------------------------------------------------------
    def _parse_price_value(self, segment):
        if re.search(r"miễn\s*phí|mien\s*phi|\bfree\b", segment, re.IGNORECASE):
            return 0.0
        # Remove ticket quantities ("50 vé") before extracting price so qty is not mistaken for price
        cleaned = _TICKET_QTY_RE.sub(" ", segment)
        # Match explicit k / tr / đ / vnd OR standalone >= 4-digit numbers (e.g. 200000 or 200.000)
        m_unit = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(tr|triệu|trieu|k|nghìn|nghin|ngàn|ngan|đ|vnd)\b",
            cleaned,
            re.IGNORECASE,
        )
        if m_unit:
            raw_num = m_unit.group(1)
            unit = (m_unit.group(2) or "").lower()
            if unit in ("tr", "triệu", "trieu"):
                return float(raw_num.replace(",", ".")) * 1_000_000.0
            if unit in ("k", "nghìn", "nghin", "ngàn", "ngan"):
                return float(raw_num.replace(",", ".")) * 1_000.0
            return float(raw_num.replace(".", "").replace(",", ""))
        m_plain = re.search(r"\b(\d{1,3}(?:[.,]\d{3})+|\d{4,9})\b", cleaned)
        if m_plain:
            return float(m_plain.group(1).replace(".", "").replace(",", ""))
        return None

    def _parse_tickets(self, text):
        """Extract list of dicts [{name, price, seats_max}] from natural Vietnamese text."""
        tickets = []
        # Split on comma, semicolon, newline, or " và " when followed by "vé"
        parts = re.split(r"[,;\n]+|\s+và\s+(?=(?:hạng\s*vé|loại\s*vé|vé|ve)\b)", text or "", flags=re.IGNORECASE)
        for part in parts:
            m_seg = _TICKET_SEG_RE.search(part)
            if not m_seg:
                continue
            seg = m_seg.group(1).strip()
            if not seg:
                continue
            qty_match = _TICKET_QTY_RE.search(seg)
            seats_max = int(qty_match.group(1)) if qty_match else 0
            price = self._parse_price_value(seg)
            if price is None and not qty_match:
                continue

            # Extract clean ticket name by stripping price/qty phrases
            name_part = _TICKET_QTY_RE.sub("", seg)
            name_part = re.sub(
                r"(?:giá|gia)\s*[:\-]?\s*",
                "",
                name_part,
                flags=re.IGNORECASE,
            )
            name_part = re.sub(
                r"(?:miễn\s*phí|mien\s*phi|\bfree\b|\d+(?:[.,]\d+)?\s*(?:tr|triệu|trieu|k|nghìn|nghin|ngàn|ngan|đ|vnd)\b|\b\d{1,3}(?:[.,]\d{3})+\b|\b\d{4,9}\b)",
                "",
                name_part,
                flags=re.IGNORECASE,
            )
            name_part = re.sub(r"[:\-–]+", " ", name_part)
            name_part = " ".join(name_part.split()).strip(" .,:;-'\"")
            if not name_part:
                name_part = "Miễn phí" if (price == 0.0) else "Tiêu chuẩn"
            ticket_name = name_part if name_part.lower().startswith(("vé ", "ve ")) else f"Vé {name_part}"
            tickets.append(
                {
                    "name": ticket_name,
                    "price": price if price is not None else 0.0,
                    "seats_max": seats_max,
                }
            )
        return tickets

    def _upsert_tickets(self, event, tickets):
        """Create or update event.event.ticket records safely (handles optional event_product price field)."""
        Ticket = self.env["event.event.ticket"]
        has_price_field = "price" in Ticket._fields
        has_seats_limited = "seats_limited" in Ticket._fields
        summary_items = []
        for item in tickets:
            existing = Ticket.search(
                [("event_id", "=", event.id), ("name", "=ilike", item["name"])],
                limit=1,
            )
            vals = {"name": item["name"]}
            if item["seats_max"] > 0:
                vals["seats_max"] = item["seats_max"]
                if has_seats_limited:
                    vals["seats_limited"] = True
            if has_price_field:
                vals["price"] = item["price"]
            if existing:
                existing.write(vals)
                action_label = "cập nhật"
            else:
                vals["event_id"] = event.id
                Ticket.create(vals)
                action_label = "tạo mới"
            price_str = f"{item['price']:,.0f} đ" if item["price"] > 0 else "Miễn phí"
            qty_str = f"{item['seats_max']} vé" if item["seats_max"] > 0 else "không giới hạn"
            summary_items.append(f"{item['name']} ({price_str}, {qty_str} — {action_label})")
        return summary_items

    def _parse_datetime(self, text):
        m = _DATE_RE.search(text or "")
        if not m:
            return None, None
        day = int(m.group(1))
        month = int(m.group(2))
        year_raw = m.group(3)
        now = fields.Datetime.now()
        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
        else:
            year = now.year
        hour = int(m.group(4)) if m.group(4) else 9
        minute = int(m.group(5)) if m.group(5) else 0
        try:
            begin_dt = datetime(year, month, day, min(hour, 23), min(minute, 59))
            if not year_raw and begin_dt < now - timedelta(days=1):
                begin_dt = datetime(year + 1, month, day, min(hour, 23), min(minute, 59))
            return begin_dt, begin_dt + timedelta(hours=3)
        except ValueError:
            return None, None

    def _resolve_venue_partner(self, text):
        m = _VENUE_RE.search(text or "")
        if not m:
            return None
        venue_name = m.group(1).strip(" .,:;-'\"")
        # Stop if venue phrase accidentally includes seats/ticket clauses
        venue_name = re.split(r"\b(?:cho\s+\d+|hạng\s*vé|vé\s+|ngày\s+\d+)", venue_name, maxsplit=1, flags=re.IGNORECASE)[0].strip(" .,:;-'\"")
        if not venue_name or len(venue_name) < 2:
            return None
        Partner = self.env["res.partner"]
        partner = Partner.search([("name", "=ilike", venue_name)], limit=1)
        if not partner and Partner.has_access("create"):
            partner = Partner.create({"name": venue_name})
        return partner

    def _extract_event_name(self, text):
        cleaned = " ".join((text or "").split()).strip()
        match = _CREATE_NAME_RE.match(cleaned)
        candidate = match.group(1).strip() if match else cleaned
        # Strip trailing detail clauses (ngày, tại, cho X người, vé ...)
        candidate = re.split(
            r"\b(?:ngày|ngay|lúc|luc|tại|tai|địa\s*điểm|cho\s+\d+|hạng\s*vé|vé\s+|mô\s*tả)\b|[,;\n]",
            candidate,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip(" .,:;-'\"")
        return candidate or cleaned

    def _apply_details_to_event(self, event, text):
        """Parse & immediately apply details + tickets to draft event (never publishes)."""
        changes = []
        vals = {}
        begin_dt, end_dt = self._parse_datetime(text)
        if begin_dt and end_dt:
            vals["date_begin"] = begin_dt
            vals["date_end"] = end_dt
            self.proposed_date_begin = begin_dt
            self.proposed_date_end = end_dt
            changes.append(f"thời gian {begin_dt.strftime('%d/%m/%Y %H:%M')}")

        venue = self._resolve_venue_partner(text)
        if venue:
            vals["address_id"] = venue.id
            self.proposed_venue_id = venue.id
            changes.append(f"địa điểm '{venue.name}'")

        seats_match = _SEATS_RE.search(text or "")
        if seats_match:
            seats = max(1, int(seats_match.group(1)))
            vals["seats_limited"] = True
            vals["seats_max"] = seats
            self.proposed_seats_max = seats
            changes.append(f"sức chứa {seats} người")

        desc_match = _DESC_RE.search(text or "")
        if desc_match:
            desc_val = desc_match.group(1).strip()
            vals["description"] = desc_val
            self.proposed_description = desc_val
            changes.append("mô tả chương trình")
        elif not event.description:
            auto_desc = f"Chương trình '{event.name}' dành cho {vals.get('seats_max', event.seats_max or 100)} khách tham dự."
            vals["description"] = auto_desc
            self.proposed_description = auto_desc

        if vals:
            event.write(vals)
            event.action_check_schedule_conflict()

        tickets = self._parse_tickets(text)
        if tickets:
            ticket_msgs = self._upsert_tickets(event, tickets)
            changes.append("hạng vé: " + "; ".join(ticket_msgs))
            # If seats_max was not explicitly set yet, infer total seats from ticket quotas
            if not seats_match and not event.seats_max:
                total_ticket_seats = sum(t["seats_max"] for t in tickets if t["seats_max"] > 0)
                if total_ticket_seats > 0:
                    event.write({"seats_limited": True, "seats_max": total_ticket_seats})
                    self.proposed_seats_max = total_ticket_seats
                    changes.append(f"tổng sức chứa {total_ticket_seats} chỗ")
        return changes

    # ------------------------------------------------------------------
    # Main Agentic Chat Entrypoint (Auto-does draft work + Auto-submits)
    # ------------------------------------------------------------------
    def action_send_message(self):
        """Agentic Worker: parses natural chat, executes draft work + auto-submits G1-G5.

        BR-04 strictly enforced: AI NEVER calls action_approve(), NEVER publishes, NEVER cancels.
        Admin only needs to review & Approve/Reject gates in Cổng kiểm soát (G1-G5).
        """
        self.ensure_one()
        self._check_btc_access()
        user_text = (self.draft_input or "").strip()
        if not user_text:
            raise UserError(_("Vui lòng nhập yêu cầu trước khi gửi."))

        self._log_message("user", user_text, gate_code=self.current_gate)

        reply_text, action_done, next_gate = self._execute_agent_turn(user_text)

        # Optional Gemini commentary when cdpy.ai.client is installed and returns success
        ai_client = self.env["cdpy.ai.client"] if "cdpy.ai.client" in self.env else None
        if self.event_id and ai_client is not None and hasattr(ai_client, "generate_structured"):
            try:
                ctx = self.event_id.build_btc_event_context()[self.event_id.id]
                ctx["copilot_gate"] = next_gate
                req = self.event_id._build_btc_ai_request(ctx, user_text)
                ai_res = ai_client.generate_structured(req)
                if (
                    isinstance(ai_res, dict)
                    and ai_res.get("status") == "success"
                    and not ai_res.get("fallback_required")
                    and isinstance(ai_res.get("structured_data"), dict)
                    and ai_res["structured_data"].get("summary")
                ):
                    reply_text = f"{ai_res['structured_data']['summary']}\n\n{reply_text}"
            except Exception:
                pass

        self.proposed_action = action_done
        self.current_gate = next_gate
        self.draft_input = False
        self._log_message("assistant", reply_text, gate_code=next_gate, suggested_action=action_done)
        return True

    def _execute_agent_turn(self, text):
        self.ensure_one()

        # 1. Cancel intent (G3 branch) — requires valid reason, NEVER auto-cancels (BR-04)
        if self.event_id and _CANCEL_RE.search(text):
            reason = ""
            for sep in ("vì ", "do ", "lý do ", "ly do ", "reason "):
                idx = text.lower().find(sep)
                if idx != -1:
                    reason = text[idx + len(sep):].strip(" .,:;-")
                    break
            if not reason:
                return (
                    f"[Cổng G3 — Yêu cầu lý do hủy cho '{self.event_id.name}']\n"
                    "- Để gửi Admin duyệt hủy, bạn bắt buộc nêu rõ lý do hợp lý.\n"
                    "- Ví dụ: 'Hủy sự kiện vì thiếu diễn giả chính'.",
                    "none",
                    "G3",
                )
            self.proposed_cancel_reason = reason
            self.state = "cancelled"
            self.event_id.with_context(cdpy_skip_ai_hook=True).message_post(
                body=Markup(
                    "<p><strong>[Copilot G3 — Yêu cầu hủy sự kiện]</strong> Người đề xuất: %s</p>"
                    "<p>Lý do hủy: %s</p>"
                    "<p><em>AI không tự hủy sự kiện. Chờ Admin / Gate Approver xác nhận qua nút Hủy sự kiện (BR-04).</em></p>"
                )
                % (escape(self.env.user.name), escape(reason)),
                subtype_xmlid="mail.mt_note",
            )
            return (
                f"[Cổng G3 — Đã gửi yêu cầu hủy '{self.event_id.name}']\n"
                f"- Lý do hủy đã ghi vào Chatter: {reason}\n"
                "- AI không tự hủy sự kiện (BR-04). Admin chỉ cần bấm 'Mở Sự kiện & Cổng kiểm soát' hoặc 'Admin duyệt hủy (G3)' để phê duyệt.",
                "request_cancel_g3",
                "G3",
            )

        # 2. G4 Calendar reminder intent — auto-creates 2 non-duplicate calendar.event + auto-submits G4
        if self.event_id and _CALENDAR_RE.search(text):
            created_names = self._create_calendar_reminders(self.event_id)
            self._auto_submit_gate(self.event_id, "G4")
            cal_line = (
                f"Đã tự động tạo {len(created_names)} lịch nhắc trong Odoo Calendar: {', '.join(created_names)}."
                if created_names
                else "Các lịch nhắc nhở G4 đã tồn tại trong Odoo Calendar (không tạo trùng)."
            )
            return (
                f"[Cổng G4 — Đã hoàn tất nhắc lịch Calendar]\n"
                f"- {cal_line}\n"
                "- Đã tự động Trình duyệt cổng G4. Admin chỉ cần vào Cổng kiểm soát bấm Phê duyệt.\n"
                "- Sau khi sự kiện diễn ra, nhắn 'Báo cáo sau sự kiện' để sang cổng G5.",
                "create_calendar_g4",
                "G4",
            )

        # 3. G5 Post-event report intent — reads real ORM, posts report, auto-submits G5
        if self.event_id and _REPORT_RE.search(text):
            report_text = self._post_g5_report(self.event_id)
            self._auto_submit_gate(self.event_id, "G5")
            self.state = "completed"
            return (
                f"{report_text}\n"
                "- Đã tự động ghi báo cáo vào Chatter và Trình duyệt cổng G5. Admin chỉ cần vào Cổng kiểm soát bấm Phê duyệt đóng sự kiện.",
                "post_report_g5",
                "G5",
            )

        # 4. G1 — No event yet: auto-create draft event (New, unpublished) + auto-submit G1!
        if not self.event_id:
            event_name = self._extract_event_name(text)
            if not event_name:
                return (
                    "[Cổng G1 — Khởi tạo sự kiện]\n"
                    "- Vui lòng cho biết tên sự kiện bạn muốn tạo (ví dụ: 'Tạo sự kiện Đón năm mới').",
                    "none",
                    "G1",
                )
            dup = self.env["event.event"].search([("name", "=ilike", event_name)], limit=1)
            now = fields.Datetime.now()
            begin_dt, end_dt = self._parse_datetime(text)
            date_begin = begin_dt or (now + timedelta(days=7))
            date_end = end_dt or (date_begin + timedelta(hours=3))
            seats_match = _SEATS_RE.search(text)
            seats_max = max(1, int(seats_match.group(1))) if seats_match else 0

            event_vals = {
                "name": event_name,
                "date_begin": date_begin,
                "date_end": date_end,
                "is_published": False,
            }
            if seats_max > 0:
                event_vals["seats_limited"] = True
                event_vals["seats_max"] = seats_max

            event = self.env["event.event"].create(event_vals)
            self.event_id = event.id
            self.name = f"Copilot — {event.name}"
            self.proposed_event_name = event.name
            self.proposed_date_begin = date_begin
            self.proposed_date_end = date_end
            if seats_max > 0:
                self.proposed_seats_max = seats_max

            # Also apply any venue / tickets / description included in the first message!
            extra_changes = self._apply_details_to_event(event, text)
            self._auto_submit_gate(event, "G1")

            event.with_context(cdpy_skip_ai_hook=True).message_post(
                body=Markup(
                    "<p><strong>[Copilot G1]</strong> AI đã tự động khởi tạo sự kiện nháp theo yêu cầu của %s và trình duyệt cổng G1.</p>"
                )
                % escape(self.env.user.name),
                subtype_xmlid="mail.mt_note",
            )

            missing = self._get_missing_g2_fields(event)
            lines = [
                f"[Cổng G1 — Đã tạo sự kiện nháp '{event.name}' (ID #{event.id}) & Trình duyệt G1]",
            ]
            if dup:
                lines.append(f"- Lưu ý: Hệ thống đã có sự kiện cùng tên '{dup.name}' (ID #{dup.id}).")
            if extra_changes:
                lines.append(f"- Đã tự động cập nhật sẵn: {', '.join(extra_changes)}.")
            if not missing:
                self._auto_submit_gate(event, "G2")
                self._auto_submit_gate(event, "G3")
                lines.append("- Toàn bộ thông tin G2 (ngày, địa điểm, sức chứa, hạng vé & giá vé) đã đầy đủ!")
                lines.append("- Đã tự động Trình duyệt G1, G2, G3. Admin chỉ cần vào tab Cổng kiểm soát bấm Phê duyệt từng cổng.")
                return "\n".join(lines), "submit_gate", "G3"

            lines.append(f"- Chuyển sang Cổng G2 — còn thiếu: {', '.join(missing)}.")
            lines.append("- Bạn cứ nhắn tiếp tự nhiên (ví dụ: 'tại Hội trường A, 200 người, vé VIP 500k 50 vé, vé Thường 200k 150 vé'), AI sẽ tự điền giúp!")
            return "\n".join(lines), "create_event_g1", "G2"

        # 5. G2 / G3 — Event already exists: parse & apply any new details / tickets immediately
        changes = self._apply_details_to_event(self.event_id, text)
        missing = self._get_missing_g2_fields(self.event_id)
        conflict = self.event_id.cdpy_schedule_conflict_note

        if changes or missing:
            lines = [f"[Cổng G2 — Đã cập nhật sự kiện '{self.event_id.name}']"]
            if changes:
                lines.append(f"- Đã lưu tự động: {', '.join(changes)}.")
            if conflict:
                lines.append(f"- Cảnh báo trùng lịch: {conflict}")
            if missing:
                lines.append(f"- Còn thiếu trước khi hoàn tất G2: {', '.join(missing)}.")
                lines.append("- Nhắn bổ sung trực tiếp (ví dụ: 'tại Hội trường A, vé VIP 500k 50 vé, vé Thường 200k 150 vé') hoặc nhắn 'Hủy sự kiện vì <lý do>'.")
                return "\n".join(lines), "update_details_g2", "G2"

            # All G2 items complete -> auto-submit G2 & G3!
            self._auto_submit_gate(self.event_id, "G2")
            self._auto_submit_gate(self.event_id, "G3")
            lines.append("- Đã đủ toàn bộ thông tin chi tiết và hạng vé!")
            lines.append("- AI đã tự động Trình duyệt cổng G2 và G3. Admin chỉ cần vào Cổng kiểm soát bấm Phê duyệt (duyệt xong G3 mới mở bán `/event`).")
            lines.append("- Bước tiếp theo: nhắn 'Tạo nhắc lịch' để tạo lịch trên Odoo Calendar (G4).")
            return "\n".join(lines), "submit_gate", "G3"

        # 6. Explicit G3 readiness or next-step guidance
        if _SUBMIT_G3_RE.search(text):
            self._auto_submit_gate(self.event_id, "G3")
            return (
                f"[Cổng G3 — Đã trình duyệt G3 cho '{self.event_id.name}']\n"
                "- Admin chỉ cần vào Cổng kiểm soát bấm Phê duyệt G3 để mở khóa công khai /event.\n"
                "- Hoặc nhắn 'Tạo nhắc lịch' (G4) / 'Hủy sự kiện vì <lý do>'.",
                "submit_gate",
                "G3",
            )

        # Fallback contextual status summary
        gate_states = {g.gate_code: g.state for g in self.event_id.cdpy_gate_ids}
        if gate_states.get("G3") != "approved":
            self._auto_submit_gate(self.event_id, "G3")
            return (
                f"[Cổng G3 — '{self.event_id.name}' đã sẵn sàng chờ Admin duyệt]\n"
                "- Trạng thái các cổng: " + ", ".join(f"{c}: {gate_states.get(c, 'pending')}" for c in GATE_SEQUENCE) + ".\n"
                "- Bạn có thể nhắn thêm/sửa vé (vd: 'vé VIP 500k 50 vé'), nhắn 'Tạo nhắc lịch' (G4), hoặc 'Hủy sự kiện vì <lý do>'.",
                "submit_gate",
                "G3",
            )
        if not self.calendar_event_ids:
            return (
                f"[Cổng G4 — Nhắc lịch Odoo Calendar cho '{self.event_id.name}']\n"
                "- Cổng G3 đã được duyệt! Nhắn 'Tạo nhắc lịch' để AI tự tạo lịch tổng duyệt & khai mạc vào Odoo Calendar.",
                "none",
                "G4",
            )
        return (
            f"[Cổng G5 — Báo cáo sau sự kiện '{self.event_id.name}']\n"
            "- Nhắn 'Báo cáo sau sự kiện' để AI tổng hợp số liệu thật từ ORM và trình duyệt đóng cổng G5.",
            "none",
            "G5",
        )

    # ------------------------------------------------------------------
    # Internal Helpers & Convenience Actions
    # ------------------------------------------------------------------
    def _create_calendar_reminders(self, event):
        if not event.date_begin or not event.date_end:
            raise UserError(_("Sự kiện cần có ngày bắt đầu và kết thúc trước khi tạo lịch Calendar."))
        reminders = [
            (
                f"[Tổng duyệt G4] {event.name}",
                event.date_begin - timedelta(days=1),
                event.date_begin - timedelta(days=1) + timedelta(hours=1),
            ),
            (
                f"[Khai mạc] {event.name}",
                event.date_begin,
                event.date_end,
            ),
        ]
        existing_names = set(
            self.env["calendar.event"]
            .search([("cdpy_event_id", "=", event.id)])
            .mapped("name")
        )
        created_names = []
        for cal_name, start_dt, stop_dt in reminders:
            if cal_name in existing_names:
                continue
            self.env["calendar.event"].create(
                {
                    "name": cal_name,
                    "start": start_dt,
                    "stop": stop_dt,
                    "cdpy_event_id": event.id,
                    "description": f"Nhắc lịch tự động từ Copilot G4 cho sự kiện '{event.name}'.",
                }
            )
            created_names.append(cal_name)
        return created_names

    def _post_g5_report(self, event):
        ctx = event.build_btc_event_context()[event.id]
        reg = ctx["registrations_by_state"]
        total_reg = reg["open"] + reg["done"]
        checkin_rate = round((reg["done"] / total_reg) * 100, 1) if total_reg else 0.0
        report_text = (
            f"Báo cáo tổng kết sau sự kiện (G5): {ctx['event_name']} (ID #{ctx['event_id']}) — {ctx['as_of_utc']} UTC\n"
            f"- Tổng đăng ký (open + done): {total_reg} | Đã check-in (Attended): {reg['done']} ({checkin_rate}%)\n"
            f"- Vé tối đa: {ctx['seats_max']} | Đã giữ chỗ: {ctx['seats_reserved']} | Còn trống: {ctx['seats_available']} | Hủy: {reg['cancel']}\n"
            f"- Sự cố đang mở: {ctx['open_incidents']['total_open']} "
            f"(Critical: {ctx['open_incidents']['critical']}, Medium: {ctx['open_incidents']['medium']}, Low: {ctx['open_incidents']['low']})"
        )
        event.write({"cdpy_ai_brief_summary": report_text})
        escaped = Markup("<br/>").join(escape(line) for line in report_text.splitlines())
        bot_partner = self.env.ref("base.partner_root", raise_if_not_found=False)
        post_kwargs = {
            "body": Markup("<p><strong>[Copilot G5 — Báo cáo sau sự kiện]</strong></p><p>%s</p>") % escaped,
            "subtype_xmlid": "mail.mt_note",
            "message_type": "comment",
        }
        if bot_partner:
            post_kwargs["author_id"] = bot_partner.id
        event.with_context(cdpy_skip_ai_hook=True).message_post(**post_kwargs)
        return report_text

    def action_open_event_gates(self):
        """Open the linked event.event form directly so Admin can review & approve G1-G5."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào được tạo trong phiên này."))
        return {
            "type": "ir.actions.act_window",
            "name": self.event_id.name,
            "res_model": "event.event",
            "res_id": self.event_id.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_confirm_request_cancel_g3(self):
        """Admin / Gate Approver opens Cancel Wizard pre-filled with G3 reason."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào để yêu cầu hủy."))
        reason = (self.proposed_cancel_reason or "").strip()
        if not reason:
            raise UserError(_("Bắt buộc có lý do hủy sự kiện hợp lý ở G3 trước khi gửi Admin duyệt."))
        if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
            raise AccessError(_("Chỉ Trưởng ban / Gate Approver mới có quyền duyệt hủy sự kiện (BR-04)."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Admin duyệt hủy sự kiện (G3)"),
            "res_model": "cdpy.event.cancel.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_event_id": self.event_id.id,
                "default_cancel_reason": reason,
            },
        }
