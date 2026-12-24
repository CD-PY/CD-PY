import re
from datetime import timedelta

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
_SEATS_RE = re.compile(r"\b(\d{1,5})\s*(?:người|nguoi|khách|khach|vé|ve|chỗ|attendee|seat)s?\b", re.IGNORECASE)

PROPOSED_ACTION_SELECTION = [
    ("none", "Chưa có hành động đề xuất"),
    ("create_event_g1", "Tạo sự kiện nháp & Mở cổng G1"),
    ("update_details_g2", "Lưu thông tin chi tiết (G2)"),
    ("submit_gate", "Trình duyệt cổng hiện tại"),
    ("request_cancel_g3", "Gửi yêu cầu hủy (Chờ Admin duyệt)"),
    ("create_calendar_g4", "Tạo lịch nhắc nhở (Calendar - G4)"),
    ("post_report_g5", "Lưu báo cáo sau sự kiện (G5)"),
]


class CalendarEventCdpy(models.Model):
    _inherit = "calendar.event"

    cdpy_event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện liên quan (CDPY)",
        index=True,
        ondelete="set null",
        help="Liên kết lịch nhắc nhở G4 với sự kiện sự nghiệp tương ứng.",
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
        string="Đề xuất hành động",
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
    _description = "Phiên Trợ lý AI BTC toàn cục (G1–G5 & Calendar)"
    _order = "write_date desc, id desc"

    name = fields.Char(
        string="Tiêu đề phiên",
        required=True,
        default="Phiên lập kế hoạch sự kiện mới",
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
        help="Có thể để trống khi bắt đầu ở G1; sẽ tự gắn sau khi Admin xác nhận tạo sự kiện nháp.",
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
            ("cancelled", "Đã yêu cầu hủy / Đã hủy"),
        ],
        string="Trạng thái phiên",
        default="active",
        required=True,
    )
    draft_input = fields.Text(
        string="Tin nhắn cho Trợ lý AI",
        help="Ví dụ G1: 'Tạo sự kiện Workshop AI 2027' | G2: '200 người' | G3: 'Hủy sự kiện vì thiếu diễn giả' | G4: 'Tạo nhắc lịch' | G5: 'Báo cáo sau sự kiện'",
    )
    proposed_action = fields.Selection(
        selection=PROPOSED_ACTION_SELECTION,
        string="Hành động AI đề xuất",
        default="none",
        readonly=True,
    )
    proposed_event_name = fields.Char(string="Tên sự kiện đề xuất")
    proposed_date_begin = fields.Datetime(string="Bắt đầu (đề xuất)")
    proposed_date_end = fields.Datetime(string="Kết thúc (đề xuất)")
    proposed_seats_max = fields.Integer(string="Sức chứa tối đa (đề xuất)", default=100)
    proposed_venue_id = fields.Many2one(
        comodel_name="res.partner",
        string="Địa điểm (đề xuất)",
    )
    proposed_description = fields.Text(string="Mô tả chương trình (đề xuất)")
    proposed_cancel_reason = fields.Text(string="Lý do hủy (bắt buộc ở G3)")
    message_ids = fields.One2many(
        comodel_name="cdpy.btc.chat.message",
        inverse_name="session_id",
        string="Lịch sử trò chuyện",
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

    def _extract_event_name(self, text):
        cleaned = " ".join((text or "").split()).strip()
        match = _CREATE_NAME_RE.match(cleaned)
        if match:
            candidate = match.group(1).strip(" .,:;-'\"")
            if candidate:
                return candidate
        return cleaned

    def _plan_response(self, user_text):
        """Gate-aware state machine + intent parser (G1 -> G5), safe even without Gemini API key."""
        self.ensure_one()
        text = (user_text or "").strip()
        seats_match = _SEATS_RE.search(text)
        if seats_match:
            self.proposed_seats_max = max(1, int(seats_match.group(1)))

        # 1. Explicit cancel intent at any stage once an event exists (routes to G3 cancel approval)
        if self.event_id and _CANCEL_RE.search(text):
            self.current_gate = "G3"
            reason_guess = text
            for sep in ("vì", "do", "lý do", "reason"):
                idx = text.lower().find(sep)
                if idx != -1:
                    reason_guess = text[idx:].strip()
                    break
            if not self.proposed_cancel_reason:
                self.proposed_cancel_reason = reason_guess
            reply = (
                f"[Cổng G3 — Nhánh Hủy sự kiện '{self.event_id.name}']\n"
                "- Để đảm bảo BR-04, AI không tự hủy sự kiện.\n"
                "- Vui lòng kiểm tra / chỉnh sửa trường **Lý do hủy (bắt buộc ở G3)** ở khung Đề xuất bên dưới "
                "rồi bấm nút **Gửi yêu cầu hủy (Chờ Admin duyệt)** để chuyển tới Trưởng ban / Gate Approver phê duyệt."
            )
            return reply, "request_cancel_g3", "G3"

        # 2. Explicit G4 Calendar reminder intent
        if self.event_id and _CALENDAR_RE.search(text):
            self.current_gate = "G4"
            reply = (
                f"[Cổng G4 — Nhắc lịch bằng Odoo Calendar cho '{self.event_id.name}']\n"
                "- AI đề xuất tạo 2 lịch nhắc nhở trong module **Calendar** (có báo trước & chống tạo trùng):\n"
                "  1) Tổng duyệt & kiểm tra vận hành (trước 1 ngày).\n"
                "  2) Khai mạc sự kiện (theo đúng giờ bắt đầu trên bản ghi sự kiện).\n"
                "- Bấm nút **Tạo lịch nhắc nhở (Calendar - G4)** để xác nhận lưu."
            )
            return reply, "create_calendar_g4", "G4"

        # 3. Explicit G5 Post-event report intent
        if self.event_id and _REPORT_RE.search(text):
            self.current_gate = "G5"
            ctx = self.event_id.build_btc_event_context()[self.event_id.id]
            reg = ctx["registrations_by_state"]
            reply = (
                f"[Cổng G5 — Báo cáo sau sự kiện '{self.event_id.name}' (ORM lúc {ctx['as_of_utc']} UTC)]\n"
                f"- Tổng đăng ký mở: {reg['open']} | Đã check-in (Attended): {reg['done']} | Hủy: {reg['cancel']}\n"
                f"- Chỗ tối đa: {ctx['seats_max']} | Đã giữ chỗ: {ctx['seats_reserved']} | Còn trống: {ctx['seats_available']}\n"
                f"- Sự cố đang mở: {ctx['open_incidents']['total_open']}\n"
                "- Bấm **Lưu báo cáo sau sự kiện (G5)** để ghi vào Chatter & sẵn sàng trình duyệt đóng cổng G5."
            )
            return reply, "post_report_g5", "G5"

        # 4. G1: No event created yet -> extract name, check duplicates, propose draft creation
        if not self.event_id:
            event_name = self._extract_event_name(text) or self.proposed_event_name or ""
            self.proposed_event_name = event_name
            dup = self.env["event.event"].search([("name", "=ilike", event_name)], limit=1) if event_name else False
            dup_note = (
                f"\n- Cảnh báo: Đã có sự kiện trùng tên '{dup.name}' (ID #{dup.id}). Bạn nên đổi tên rõ ràng hơn."
                if dup
                else ""
            )
            now = fields.Datetime.now()
            if not self.proposed_date_begin:
                self.proposed_date_begin = now + timedelta(days=7)
            if not self.proposed_date_end:
                self.proposed_date_end = self.proposed_date_begin + timedelta(hours=3)
            reply = (
                f"[Cổng G1 — Khởi tạo dự án sự kiện]\n"
                f"- Tên dự kiến: **{event_name or '(chưa rõ)'}**{dup_note}\n"
                "- Nguyên tắc BR-04: AI chưa tạo dữ liệu. Hãy kiểm tra lại tên / ngày dự kiến ở khung **Đề xuất** bên dưới "
                "rồi bấm **Tạo sự kiện nháp & Mở cổng G1** để tạo bản ghi (trạng thái New) và sinh 5 cổng G1–G5."
            )
            return reply, "create_event_g1", "G1"

        # 5. Event exists -> inspect current gate progression (G2 -> G3 -> G4 -> G5)
        missing = self._get_missing_g2_fields(self.event_id)
        if missing:
            self.current_gate = "G2"
            if not self.proposed_date_begin:
                self.proposed_date_begin = self.event_id.date_begin or (fields.Datetime.now() + timedelta(days=7))
            if not self.proposed_date_end:
                self.proposed_date_end = self.event_id.date_end or (self.proposed_date_begin + timedelta(hours=3))
            if not self.proposed_description:
                self.proposed_description = (
                    f"Chương trình '{self.event_id.name}' dành cho {self.proposed_seats_max} khách tham dự. "
                    "Bao gồm phiên khai mạc, chia sẻ chuyên đề và giao lưu hỏi đáp."
                )
            reply = (
                f"[Cổng G2 — Hỏi kỹ thông tin chi tiết cho '{self.event_id.name}']\n"
                f"- Các mục còn thiếu trước khi mở bán: **{', '.join(missing)}**.\n"
                f"- Gợi ý nhanh đã điền sẵn bên dưới: sức chứa {self.proposed_seats_max} người và khung mô tả mẫu.\n"
                "- Bạn có thể nhập thêm thông tin (vd: '200 người'), hoặc bấm **Lưu thông tin chi tiết (G2)** để cập nhật; "
                "nếu thiếu thông tin không thể tổ chức, gõ **'Hủy sự kiện vì ...'** để sang nhánh hủy G3."
            )
            return reply, "update_details_g2", "G2"

        # All basic G2 info present -> guide G3 / G4 / G5 based on approved gate
        gate_states = {g.gate_code: g.state for g in self.event_id.cdpy_gate_ids}
        if gate_states.get("G3") != "approved":
            self.current_gate = "G3"
            reply = (
                f"[Cổng G3 — Sẵn sàng mở bán & gợi ý nhắc lịch cho '{self.event_id.name}']\n"
                "- Thông tin cơ bản đã đầy đủ! Sau khi duyệt G3 mới có thể bật công khai `/event`.\n"
                "- Bạn có 2 lựa chọn:\n"
                "  • Bấm **Trình duyệt cổng hiện tại** để gửi G3 chờ Trưởng ban duyệt.\n"
                "  • Hoặc gõ **'Hủy sự kiện vì <lý do>'** nếu cần hủy (bắt buộc lý do hợp lý cho Admin duyệt).\n"
                "- Gợi ý tiếp theo ở G4: gõ **'Tạo nhắc lịch'** để thêm sự kiện vào **Calendar**."
            )
            return reply, "submit_gate", "G3"

        if not self.calendar_event_ids:
            self.current_gate = "G4"
            reply = (
                f"[Cổng G4 — Nhắc lịch bằng Odoo Calendar]\n"
                f"- Cổng G3 của '{self.event_id.name}' đã duyệt. Bạn nên tạo lịch nhắc tổng duyệt & khai mạc trong **Calendar**.\n"
                "- Bấm **Tạo lịch nhắc nhở (Calendar - G4)** để đồng bộ ngay."
            )
            return reply, "create_calendar_g4", "G4"

        self.current_gate = "G5"
        ctx = self.event_id.build_btc_event_context()[self.event_id.id]
        reg = ctx["registrations_by_state"]
        reply = (
            f"[Cổng G5 — Báo cáo sau sự kiện '{self.event_id.name}' (ORM lúc {ctx['as_of_utc']} UTC)]\n"
            f"- Đang mở: {reg['open']} | Đã check-in: {reg['done']} | Hủy: {reg['cancel']} | Vé trống: {ctx['seats_available']}.\n"
            f"- Sự cố đang mở: {ctx['open_incidents']['total_open']}.\n"
            "- Bấm **Lưu báo cáo sau sự kiện (G5)** để ghi tổng kết vào Chatter và chuẩn bị đóng sự kiện."
        )
        return reply, "post_report_g5", "G5"

    def action_send_message(self):
        self.ensure_one()
        self._check_btc_access()
        user_text = (self.draft_input or "").strip()
        if not user_text:
            raise UserError(_("Vui lòng nhập yêu cầu hoặc tên sự kiện trước khi gửi."))

        self._log_message("user", user_text, gate_code=self.current_gate)
        reply_text, next_action, next_gate = self._plan_response(user_text)

        # Optional Gemini enrichment when cdpy.ai.client is installed and returns success (BR-05 fallback intact)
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
                    reply_text = (
                        f"{ai_res['structured_data']['summary']}\n\n"
                        f"{reply_text}"
                    )
            except Exception:
                pass

        self.proposed_action = next_action
        self.current_gate = next_gate
        self.draft_input = False
        self._log_message("assistant", reply_text, gate_code=next_gate, suggested_action=next_action)
        return True

    def action_confirm_create_event_g1(self):
        """G1 confirmation (BR-04): Create draft event.event (New) and auto-create G1-G5 gates."""
        self.ensure_one()
        self._check_btc_access()
        if self.event_id:
            raise UserError(_("Phiên này đã liên kết với sự kiện '%s'.", self.event_id.name))
        name = (self.proposed_event_name or "").strip()
        if not name:
            raise UserError(_("Vui lòng nhập Tên sự kiện đề xuất trước khi tạo bản nháp."))

        now = fields.Datetime.now()
        date_begin = self.proposed_date_begin or (now + timedelta(days=7))
        date_end = self.proposed_date_end or (date_begin + timedelta(hours=3))
        event_vals = {
            "name": name,
            "date_begin": date_begin,
            "date_end": date_end,
            "seats_limited": bool(self.proposed_seats_max > 0),
            "seats_max": max(0, self.proposed_seats_max),
            "is_published": False,
        }
        if self.proposed_venue_id:
            event_vals["address_id"] = self.proposed_venue_id.id
        if self.proposed_description:
            event_vals["description"] = self.proposed_description

        event = self.env["event.event"].create(event_vals)
        self.event_id = event.id
        self.name = f"Copilot — {event.name}"
        self.current_gate = "G2"
        self.proposed_action = "update_details_g2"

        event.with_context(cdpy_skip_ai_hook=True).message_post(
            body=Markup("<p><strong>[Copilot G1]</strong> Sự kiện nháp được khởi tạo theo xác nhận của %s.</p>")
            % escape(self.env.user.name),
            subtype_xmlid="mail.mt_note",
        )
        missing = self._get_missing_g2_fields(event)
        msg = (
            f"Đã tạo sự kiện nháp '{event.name}' (ID #{event.id}, tự sinh 5 cổng G1–G5, chưa công khai /event).\n"
            f"Chuyển sang **Cổng G2** — thông tin cần rà soát thêm: {', '.join(missing) or 'Đã đủ thông tin cơ bản'}."
        )
        self._log_message("assistant", msg, gate_code="G2", suggested_action="update_details_g2")
        return True

    def action_confirm_update_details_g2(self):
        """G2 confirmation (BR-04): Update event details without publishing."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào được tạo. Hãy hoàn tất bước G1 trước."))
        vals = {}
        if self.proposed_date_begin:
            vals["date_begin"] = self.proposed_date_begin
        if self.proposed_date_end:
            vals["date_end"] = self.proposed_date_end
        if self.proposed_seats_max > 0:
            vals["seats_limited"] = True
            vals["seats_max"] = self.proposed_seats_max
        if self.proposed_venue_id:
            vals["address_id"] = self.proposed_venue_id.id
        if self.proposed_description:
            vals["description"] = self.proposed_description
        if vals:
            self.event_id.write(vals)
            self.event_id.action_check_schedule_conflict()
        conflict = self.event_id.cdpy_schedule_conflict_note or "Không phát hiện trùng lịch."
        self.current_gate = "G3"
        self.proposed_action = "submit_gate"
        msg = (
            f"Đã lưu thông tin chi tiết vào '{self.event_id.name}' (Cổng G2).\n"
            f"- Kiểm tra trùng lịch: {conflict}\n"
            "- Chuyển sang **Cổng G3**: bạn có thể bấm **Trình duyệt cổng hiện tại**, "
            "hoặc gõ 'Hủy sự kiện vì <lý do>' để chuyển nhánh hủy chờ Admin duyệt."
        )
        self._log_message("assistant", msg, gate_code="G3", suggested_action="submit_gate")
        return True

    def action_confirm_submit_current_gate(self):
        """Submit the current gate via ODOO-29's CdpyEventGate.action_submit()."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện liên kết để trình duyệt cổng."))
        gate = self.env["cdpy.event.gate"].search(
            [("event_id", "=", self.event_id.id), ("gate_code", "=", self.current_gate)],
            limit=1,
        )
        if not gate:
            raise UserError(_("Không tìm thấy cổng %s của sự kiện này.", self.current_gate))
        if gate.state == "pending" or gate.state == "rejected":
            gate.action_submit()
        next_idx = min(GATE_SEQUENCE.index(self.current_gate) + 1, len(GATE_SEQUENCE) - 1)
        next_gate = GATE_SEQUENCE[next_idx]
        msg = (
            f"Đã trình duyệt cổng **{gate.gate_code}** cho '{self.event_id.name}' "
            f"(trạng thái: `{gate.state}`). Chờ Trưởng ban / Gate Approver phê duyệt."
        )
        self._log_message("assistant", msg, gate_code=self.current_gate, suggested_action="none")
        if self.current_gate == "G3":
            self.current_gate = "G4"
            self.proposed_action = "create_calendar_g4"
        elif self.current_gate == "G4":
            self.current_gate = next_gate
            self.proposed_action = "post_report_g5"
        else:
            self.proposed_action = "none"
        return True

    def action_confirm_request_cancel_g3(self):
        """G3 cancel branch: requires valid reason; opens Cancel Wizard for Approver or logs request."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào để yêu cầu hủy."))
        reason = (self.proposed_cancel_reason or "").strip()
        if not reason:
            raise UserError(
                _("Bắt buộc nhập **Lý do hủy (bắt buộc ở G3)** hợp lý trước khi gửi Admin duyệt.")
            )
        self.state = "cancelled"
        self.proposed_action = "none"
        self.event_id.with_context(cdpy_skip_ai_hook=True).message_post(
            body=Markup(
                "<p><strong>[Copilot G3 — Yêu cầu hủy sự kiện]</strong> Người gửi: %s</p>"
                "<p>Lý do hủy đề xuất: %s</p>"
                "<p><em>Chờ Trưởng ban / Gate Approver xác nhận qua nút Hủy sự kiện (BR-04).</em></p>"
            )
            % (escape(self.env.user.name), escape(reason)),
            subtype_xmlid="mail.mt_note",
        )
        self._log_message(
            "assistant",
            f"Đã ghi nhận yêu cầu hủy sự kiện '{self.event_id.name}' với lý do: '{reason}'. Chờ Admin / Gate Approver phê duyệt.",
            gate_code="G3",
        )
        if self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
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
        return True

    def action_confirm_create_calendar_g4(self):
        """G4 confirmation: Create non-duplicate Odoo calendar.event reminders linked to the event."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào để tạo lịch nhắc nhở."))
        if not self.event_id.date_begin or not self.event_id.date_end:
            raise UserError(_("Sự kiện cần có ngày bắt đầu và kết thúc trước khi tạo lịch Calendar."))

        reminders = [
            (
                f"[Tổng duyệt G4] {self.event_id.name}",
                self.event_id.date_begin - timedelta(days=1),
                self.event_id.date_begin - timedelta(days=1) + timedelta(hours=1),
            ),
            (
                f"[Khai mạc] {self.event_id.name}",
                self.event_id.date_begin,
                self.event_id.date_end,
            ),
        ]
        existing_names = set(
            self.env["calendar.event"]
            .search([("cdpy_event_id", "=", self.event_id.id)])
            .mapped("name")
        )
        created = []
        for cal_name, start_dt, stop_dt in reminders:
            if cal_name in existing_names:
                continue
            cal_vals = {
                "name": cal_name,
                "start": start_dt,
                "stop": stop_dt,
                "cdpy_event_id": self.event_id.id,
                "description": f"Nhắc lịch tự động từ Copilot G4 cho sự kiện '{self.event_id.name}'.",
            }
            created.append(self.env["calendar.event"].create(cal_vals))

        self.current_gate = "G5"
        self.proposed_action = "post_report_g5"
        if created:
            names = ", ".join(c.name for c in created)
            msg = f"Đã tạo {len(created)} lịch nhắc nhở trong **Odoo Calendar**: {names}."
        else:
            msg = "Các lịch nhắc nhở G4 cho sự kiện này đã tồn tại trên **Odoo Calendar** (không tạo trùng)."
        self._log_message("assistant", msg, gate_code="G4", suggested_action="post_report_g5")
        return True

    def action_confirm_post_report_g5(self):
        """G5 confirmation: Generate real ORM post-event report and post to event Chatter."""
        self.ensure_one()
        self._check_btc_access()
        if not self.event_id:
            raise UserError(_("Chưa có sự kiện nào để lập báo cáo sau sự kiện."))
        ctx = self.event_id.build_btc_event_context()[self.event_id.id]
        reg = ctx["registrations_by_state"]
        total_reg = reg["open"] + reg["done"]
        checkin_rate = round((reg["done"] / total_reg) * 100, 1) if total_reg else 0.0
        report_text = (
            f"Báo cáo tổng kết sau sự kiện (G5): {ctx['event_name']} (ID #{ctx['event_id']}) — {ctx['as_of_utc']} UTC\n"
            f"- Tổng đăng ký (open + done): {total_reg} | Đã check-in (Attended): {reg['done']} ({checkin_rate}%)\n"
            f"- Vé tối đa: {ctx['seats_max']} | Đã giữ chỗ: {ctx['seats_reserved']} | Còn trống: {ctx['seats_available']} | Hủy: {reg['cancel']}\n"
            f"- Sự cố đang mở: {ctx['open_incidents']['total_open']} "
            f"(Critical: {ctx['open_incidents']['critical']}, Medium: {ctx['open_incidents']['medium']}, Low: {ctx['open_incidents']['low']})\n"
            "- Gợi ý G5: Rà soát sự cố còn mở và trình Trưởng ban phê duyệt đóng cổng G5 (BR-04)."
        )
        self.event_id.write({"cdpy_ai_brief_summary": report_text})
        escaped = Markup("<br/>").join(escape(line) for line in report_text.splitlines())
        bot_partner = self.env.ref("base.partner_root", raise_if_not_found=False)
        post_kwargs = {
            "body": Markup("<p><strong>[Copilot G5 — Báo cáo sau sự kiện]</strong></p><p>%s</p>") % escaped,
            "subtype_xmlid": "mail.mt_note",
            "message_type": "comment",
        }
        if bot_partner:
            post_kwargs["author_id"] = bot_partner.id
        self.event_id.with_context(cdpy_skip_ai_hook=True).message_post(**post_kwargs)

        self.state = "completed"
        self.proposed_action = "none"
        self._log_message("assistant", report_text, gate_code="G5")
        return True
