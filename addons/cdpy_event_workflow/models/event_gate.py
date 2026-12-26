from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

GATE_SEQUENCE = ("G1", "G2", "G3", "G4", "G5")

GATE_SELECTION = [
    ("G1", "G1 — Duyệt ý tưởng"),
    ("G2", "G2 — Duyệt kế hoạch"),
    ("G3", "G3 — Sẵn sàng mở bán"),
    ("G4", "G4 — Sẵn sàng vận hành"),
    ("G5", "G5 — Đóng sự kiện"),
]

GATE_STATE_SELECTION = [
    ("pending", "Chờ trình duyệt"),
    ("submitted", "Đã trình duyệt"),
    ("approved", "Đã phê duyệt"),
    ("rejected", "Từ chối"),
]

_WORKFLOW_PROTECTED_FIELDS = frozenset({"state", "submitted_by", "approver_id", "approved_at", "is_unlocked"})
_APPROVER_ONLY_FIELDS = frozenset({"approver_id", "approved_at", "note"})

GATE_REQUIRED_STAGE_RANK = {
    "G1": 0,  # New (Khởi tạo & Phê duyệt ý tưởng)
    "G2": 1,  # Booked (Lập kế hoạch chi tiết)
    "G3": 1,  # Booked (Chuẩn bị mở bán — mở sau khi duyệt G2 ở Booked)
    "G4": 2,  # Announced (Mở bán, Chốt vận hành & Ngày diễn ra)
    "G5": 3,  # Ended (Hậu sự kiện & Đóng sự kiện)
    "G4": 2,  # Announced (Mở bán & Sẵn sàng vận hành)
    "G5": 2,  # Announced (Đóng sự kiện — mở sau khi duyệt G4 ở Announced để duyệt trước khi chuyển Ended)
}

GATE_REQUIRED_STAGE_LABEL = {
    "G1": "New (Khởi tạo)",
    "G2": "Booked (Lập kế hoạch)",
    "G3": "Booked (Chuẩn bị mở bán)",
    "G4": "Announced (Mở bán / Vận hành)",
    "G5": "Ended (Hậu sự kiện)",
    "G5": "Announced (Mở bán / Đóng sự kiện)",
}


class CdpyEventGate(models.Model):
    _name = "cdpy.event.gate"
    _description = "Cổng kiểm soát sự kiện (G1–G5)"
    _order = "event_id, gate_code"
    _rec_name = "gate_code"

    event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện",
        required=True,
        ondelete="cascade",
        index=True,
    )
    gate_code = fields.Selection(
        selection=GATE_SELECTION,
        string="Mã cổng",
        required=True,
        index=True,
    )
    state = fields.Selection(
        selection=GATE_STATE_SELECTION,
        string="Trạng thái",
        required=True,
        default="pending",
        index=True,
    )
    checklist_note = fields.Text(string="Ghi chú kiểm tra điều kiện")
    submitted_by = fields.Many2one(
        comodel_name="res.users",
        string="Người trình duyệt",
        readonly=True,
    )
    approver_id = fields.Many2one(
        comodel_name="res.users",
        string="Người phê duyệt",
        readonly=True,
    )
    approved_at = fields.Datetime(
        string="Thời điểm phê duyệt",
        readonly=True,
    )
    note = fields.Text(string="Ghi chú duyệt / Lý do từ chối")
    is_unlocked = fields.Boolean(
        string="Đã mở cổng",
        compute="_compute_is_unlocked",
        store=True,
        index=True,
        readonly=True,
    )

    _event_gate_unique = models.Constraint(
        "UNIQUE(event_id, gate_code)",
        "Mỗi sự kiện chỉ được có duy nhất một bản ghi cho mỗi cổng kiểm soát (G1–G5).",
    )

    @api.depends(
        "gate_code",
        "state",
        "event_id.stage_id",
        "event_id.cdpy_gate_ids.gate_code",
        "event_id.cdpy_gate_ids.state",
    )
    def _compute_is_unlocked(self):
        events = self.mapped("event_id")
        all_gates = events.mapped("cdpy_gate_ids")
        states_by_event = {}
        for g in all_gates:
            if g.event_id:
                states_by_event.setdefault(g.event_id.id, {})[g.gate_code] = g.state

        stage_rank_map = self.env["event.event"]._get_stage_rank_map()

        for gate in self:
            if not gate.gate_code or gate.gate_code not in GATE_SEQUENCE:
                gate.is_unlocked = False
                continue
            if gate.state == "approved":
                gate.is_unlocked = True
                continue
            stage_rank = (
                stage_rank_map.get(gate.event_id.stage_id.id, 0)
                if gate.event_id and gate.event_id.stage_id
                else 0
            )
            if stage_rank < 0:
                gate.is_unlocked = False
                continue
            if stage_rank < GATE_REQUIRED_STAGE_RANK[gate.gate_code]:
                gate.is_unlocked = False
                continue
            idx = GATE_SEQUENCE.index(gate.gate_code)
            if idx == 0:
                gate.is_unlocked = True
            else:
                prev_code = GATE_SEQUENCE[idx - 1]
                prev_state = states_by_event.get(gate.event_id.id, {}).get(prev_code)
                gate.is_unlocked = prev_state == "approved"

    @api.depends("gate_code", "event_id.name")
    def _compute_display_name(self):
        for gate in self:
            if gate.event_id and gate.event_id.name:
                gate.display_name = f"{gate.gate_code} — {gate.event_id.name}"
            else:
                gate.display_name = gate.gate_code or ""

    def _check_approver_access(self):
        if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
            raise AccessError(
                _(
                    "Chỉ Trưởng ban / Gate Approver mới có quyền phê duyệt, từ chối "
                    "hoặc mở lại cổng kiểm soát G1–G5 (BR-04)."
                )
            )

    def _check_event_user_access(self):
        if not self.env.user.has_group("event.group_event_user"):
            raise AccessError(
                _("Chỉ nhân viên Ban tổ chức sự kiện mới có quyền trình duyệt cổng G1–G5.")
            )

    @api.model_create_multi
    def create(self, vals_list):
        cleaned_list = []
        for vals in vals_list:
            item = dict(vals)
            initial_state = item.get("state", "pending")
            if initial_state != "pending":
                if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
                    raise AccessError(
                        _(
                            "Không được khởi tạo cổng kiểm soát với trạng thái '%s' "
                            "khi chưa qua phê duyệt (BR-04).",
                            initial_state,
                        )
                    )
                raise UserError(
                    _(
                        "Mọi cổng kiểm soát G1–G5 bắt buộc khởi tạo ở trạng thái 'pending' "
                        "và chuyển trạng thái qua quy trình trình duyệt/phê duyệt."
                    )
                )
            if any(item.get(f) for f in ("submitted_by", "approver_id", "approved_at", "note", "is_unlocked")):
                raise AccessError(
                    _("Không được ghi trực tiếp thông tin trình duyệt/phê duyệt khi khởi tạo cổng.")
                )
            item["state"] = "pending"
            cleaned_list.append(item)
        return super().create(cleaned_list)

    def write(self, vals):
        val_keys = set(vals)
        if ("event_id" in val_keys and any(g.event_id.id != vals["event_id"] for g in self)) or (
            "gate_code" in val_keys and any(g.gate_code != vals["gate_code"] for g in self)
        ):
            raise UserError(
                _("Không được phép thay đổi sự kiện hoặc mã cổng kiểm soát sau khi khởi tạo.")
            )
        if val_keys & _APPROVER_ONLY_FIELDS or vals.get("state") in ("approved", "rejected"):
            self._check_approver_access()
        if val_keys & _WORKFLOW_PROTECTED_FIELDS:
            if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
                raise AccessError(
                    _(
                        "Không được thay đổi trực tiếp trạng thái cổng kiểm soát; "
                        "vui lòng sử dụng thao tác Trình duyệt / Phê duyệt / Từ chối."
                    )
                )
            raise UserError(
                _(
                    "Không được ghi trực tiếp trạng thái cổng kiểm soát; "
                    "vui lòng sử dụng các nút Trình duyệt / Phê duyệt / Từ chối / Mở lại để đảm bảo thứ tự G1–G5."
                )
            )
        if "checklist_note" in val_keys:
            if any(gate.state == "approved" for gate in self):
                raise UserError(
                    _("Không được chỉnh sửa ghi chú kiểm tra sau khi cổng đã được phê duyệt.")
                )
            if any(gate.state == "rejected" for gate in self):
                raise UserError(
                    _(
                        "Cổng đã bị Trưởng ban từ chối; không thể chỉnh sửa ghi chú kiểm tra "
                        "cho tới khi Trưởng ban mở lại cổng."
                    )
                )
            if any(not gate.is_unlocked for gate in self):
                raise UserError(
                    _(
                        "CDPY_GATE_NOT_APPROVED: Cổng kiểm soát chưa được mở theo giai đoạn; "
                        "cần phê duyệt cổng trước và chuyển đúng giai đoạn sự kiện."
                    )
                )
        return super().write(vals)

    def _validate_gate_unlock_condition(self, gate, gate_states_by_event, stage_rank_map, action_label):
        stage_rank = (
            stage_rank_map.get(gate.event_id.stage_id.id, 0)
            if gate.event_id and gate.event_id.stage_id
            else 0
        )
        if stage_rank < 0:
            raise UserError(
                _(
                    "Không thể %s cổng %s vì sự kiện '%s' đã ở trạng thái Đã hủy.",
                    action_label,
                    gate.gate_code,
                    gate.event_id.name,
                )
            )
        if "checklist_note" in val_keys:
            if any(gate.state == "approved" for gate in self):
                raise UserError(
                    _("Không được chỉnh sửa ghi chú kiểm tra sau khi cổng đã được phê duyệt.")
                )
            if any(not gate.is_unlocked for gate in self):
                raise UserError(
                    _(
                        "CDPY_GATE_NOT_APPROVED: Cổng kiểm soát chưa được mở theo giai đoạn; "
                        "cần phê duyệt cổng trước và chuyển đúng giai đoạn sự kiện."
                    )
                )
        return super().write(vals)

    def _validate_gate_unlock_condition(self, gate, gate_states_by_event, stage_rank_map, action_label):
        stage_rank = (
            stage_rank_map.get(gate.event_id.stage_id.id, 0)
            if gate.event_id and gate.event_id.stage_id
            else 0
        )
        if stage_rank < 0:
            raise UserError(
                _(
                    "Không thể %s cổng %s vì sự kiện '%s' đã ở trạng thái Đã hủy.",
        if stage_rank >= 3:
            raise UserError(
                _(
                    "CDPY_STAGE_LOCKED: Không thể %s cổng %s vì sự kiện '%s' đã ở giai đoạn Kết thúc (Ended).",
                    action_label,
                    gate.gate_code,
                    gate.event_id.name,
                )
            )
        gate_idx = GATE_SEQUENCE.index(gate.gate_code)
        if gate_idx > 0:
            prev_code = GATE_SEQUENCE[gate_idx - 1]
            prev_state = gate_states_by_event.get(gate.event_id.id, {}).get(prev_code)
            if prev_state != "approved":
                raise UserError(
                    _(
                        "CDPY_GATE_NOT_APPROVED: Cần phê duyệt cổng %s trước khi %s cổng %s.",
                        prev_code,
                        action_label,
                        gate.gate_code,
                    )
                )
        required_rank = GATE_REQUIRED_STAGE_RANK[gate.gate_code]
        if stage_rank < required_rank:
            raise UserError(
                _(
                    "CDPY_GATE_NOT_APPROVED: Sự kiện '%s' cần chuyển sang giai đoạn %s "
                    "trước khi %s cổng %s.",
                    gate.event_id.name,
                    GATE_REQUIRED_STAGE_LABEL[gate.gate_code],
                    action_label,
                    gate.gate_code,
                )
            )

    def action_submit(self):
        self._check_event_user_access()
        event_ids = self.mapped("event_id").ids
        existing_gates = self.search([("event_id", "in", event_ids)]) if event_ids else self.browse()
        gate_states_by_event = {}
        for g in existing_gates:
            gate_states_by_event.setdefault(g.event_id.id, {})[g.gate_code] = g.state
        stage_rank_map = self.env["event.event"]._get_stage_rank_map()

        for gate in self:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt, không cần trình duyệt lại.", gate.gate_code)
                )
            if gate.state == "submitted":
                raise UserError(
                    _("Cổng %s đang chờ phê duyệt.", gate.gate_code)
                )
            if gate.state == "rejected":
                raise UserError(
                    _(
                        "CDPY_GATE_REJECTED_LOCKED: Cổng %s đã bị Trưởng ban từ chối; "
                        "nhân viên không được tự trình duyệt lại. Chỉ Trưởng ban / Gate Approver "
                        "mới có quyền mở lại cổng về Chờ trình duyệt (BR-04).",
                        gate.gate_code,
                    )
                )
            self._validate_gate_unlock_condition(
                gate, gate_states_by_event, stage_rank_map, _("trình duyệt")
            )
        res = super(CdpyEventGate, self).write(
            {
                "state": "submitted",
                "submitted_by": self.env.user.id,
            }
        )
        for gate in self:
            body = Markup("<p><strong>[%s]</strong> Đã được trình duyệt bởi %s.</p>") % (
                gate.gate_code,
                self.env.user.name,
            )
            if gate.checklist_note:
                body += Markup("<p>Ghi chú kiểm tra: %s</p>") % gate.checklist_note
            gate.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        return res

    def action_approve(self):
        self._check_approver_access()
        event_ids = self.mapped("event_id").ids
        existing_gates = self.search([("event_id", "in", event_ids)]) if event_ids else self.browse()
        gate_states_by_event = {}
        for g in existing_gates:
            gate_states_by_event.setdefault(g.event_id.id, {})[g.gate_code] = g.state
        stage_rank_map = self.env["event.event"]._get_stage_rank_map()

        ordered_gates = sorted(
            self,
            key=lambda g: (g.event_id.id, GATE_SEQUENCE.index(g.gate_code)),
        )
        for gate in ordered_gates:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt trước đó.", gate.gate_code)
                )
            self._validate_gate_unlock_condition(
                gate, gate_states_by_event, stage_rank_map, _("phê duyệt")
            )
            if gate.state == "rejected":
                raise UserError(
                    _(
                        "CDPY_GATE_REJECTED_LOCKED: Cổng %s đang ở trạng thái Từ chối; "
                        "cần bấm 'Mở lại cổng' trước khi phê duyệt.",
                        gate.gate_code,
                    )
                )
            self._validate_gate_unlock_condition(
                gate, gate_states_by_event, stage_rank_map, _("phê duyệt")
            )
            if gate.gate_code == "G5":
                gate.event_id._check_no_open_incidents(_("phê duyệt cổng G5 (Đóng sự kiện)"))
            gate_states_by_event.setdefault(gate.event_id.id, {})[gate.gate_code] = "approved"

        now = fields.Datetime.now()
        res = super(CdpyEventGate, self).write(
            {
                "state": "approved",
                "approver_id": self.env.user.id,
                "approved_at": now,
            }
        )
        for gate in ordered_gates:
            body = Markup("<p><strong>[%s]</strong> Đã được phê duyệt bởi %s.</p>") % (
                gate.gate_code,
                self.env.user.name,
            )
            if gate.note:
                body += Markup("<p>Ghi chú duyệt: %s</p>") % gate.note
            gate.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        self._notify_copilot_sessions(ordered_gates, "approved")
        return res

    def action_reject(self):
        self._check_approver_access()
        event_ids = self.mapped("event_id").ids
        existing_gates = self.search([("event_id", "in", event_ids)]) if event_ids else self.browse()
        gate_states_by_event = {}
        for g in existing_gates:
            gate_states_by_event.setdefault(g.event_id.id, {})[g.gate_code] = g.state
        stage_rank_map = self.env["event.event"]._get_stage_rank_map()

        for gate in self:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt, không thể chuyển sang trạng thái Từ chối.", gate.gate_code)
                )
            if gate.state == "rejected":
                raise UserError(
                    _("Cổng %s đang ở trạng thái Từ chối.", gate.gate_code)
                )
            self._validate_gate_unlock_condition(
                gate, gate_states_by_event, stage_rank_map, _("từ chối")
            )
        res = super(CdpyEventGate, self).write(
            {
                "state": "rejected",
                "approver_id": self.env.user.id,
                "approved_at": False,
            }
        )
        for gate in self:
            body = Markup("<p><strong>[%s]</strong> Đã bị từ chối bởi %s.</p>") % (
                gate.gate_code,
                self.env.user.name,
            )
            if gate.note:
                body += Markup("<p>Lý do từ chối: %s</p>") % gate.note
            gate.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        self._notify_copilot_sessions(self, "rejected")
        return res

    def action_reopen(self):
        """Reopen an approved or rejected gate back to pending (Gate Approver only; blocked on Ended/Cancelled)."""
        self._check_approver_access()
        stage_rank_map = self.env["event.event"]._get_stage_rank_map()
        for gate in self:
            stage_rank = (
                stage_rank_map.get(gate.event_id.stage_id.id, 0)
                if gate.event_id and gate.event_id.stage_id
                else 0
            )
            if stage_rank >= 3:
                raise UserError(
                    _(
                        "CDPY_STAGE_LOCKED: Sự kiện '%s' đã ở giai đoạn Kết thúc (Ended), "
                        "không thể mở lại hay hoàn tác cổng %s.",
                        gate.event_id.name,
                        gate.gate_code,
                    )
                )
            if stage_rank < 0:
                raise UserError(
                    _(
                        "CDPY_STAGE_LOCKED: Sự kiện '%s' đã ở trạng thái Đã hủy, "
                        "không thể mở lại hay hoàn tác cổng %s.",
                        gate.event_id.name,
                        gate.gate_code,
                    )
                )
            if gate.state not in ("approved", "rejected"):
                raise UserError(
                    _(
                        "Chỉ có thể mở lại / hoàn tác cổng %s đang ở trạng thái Đã phê duyệt hoặc Từ chối.",
                        gate.gate_code,
                    )
                )

        g3_idx = GATE_SEQUENCE.index("G3")
        for gate in self:
            prev_state = gate.state
            gate_idx = GATE_SEQUENCE.index(gate.gate_code)
            if prev_state == "rejected":
                super(CdpyEventGate, gate).write(
                    {
                        "state": "pending",
                        "submitted_by": False,
                        "approver_id": False,
                        "approved_at": False,
                    }
                )
                body = Markup(
                    "<p><strong>[%s]</strong> Đã được Trưởng ban (%s) mở lại từ trạng thái Từ chối về Chờ trình duyệt.</p>"
                ) % (gate.gate_code, self.env.user.name)
                if gate.note:
                    body += Markup("<p>Ghi chú: %s</p>") % gate.note
                gate.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
                continue

            affected_codes = list(GATE_SEQUENCE[gate_idx:])
            gates_to_reset = self.search(
                [
                    ("event_id", "=", gate.event_id.id),
                    ("gate_code", "in", affected_codes),
                    ("state", "in", ("approved", "submitted")),
                ]
            )
            reset_codes = sorted(gates_to_reset.mapped("gate_code"), key=lambda c: GATE_SEQUENCE.index(c))
            if gates_to_reset:
                super(CdpyEventGate, gates_to_reset).write(
                    {
                        "state": "pending",
                        "submitted_by": False,
                        "approver_id": False,
                        "approved_at": False,
                    }
                )
            unpublished = False
            if gate_idx <= g3_idx and (gate.event_id.is_published or gate.event_id.website_published):
                gate.event_id.write({"is_published": False})
                unpublished = True

            body = Markup(
                "<p><strong>[%s]</strong> Đã được hoàn tác phê duyệt về Chờ trình duyệt bởi %s "
                "(các cổng đặt lại: %s).</p>"
            ) % (gate.gate_code, self.env.user.name, ", ".join(reset_codes))
            if unpublished:
                body += Markup(
                    "<p><em>Hệ thống đã tự động gỡ công khai trên Website (/event) do hoàn tác từ cổng %s (RBAC-05).</em></p>"
                ) % gate.gate_code
            if gate.note:
                body += Markup("<p>Ghi chú: %s</p>") % gate.note
            gate.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        self._notify_copilot_sessions(self, "reopened")
        return True

    def _notify_copilot_sessions(self, gates, action_type):
        """Proactively notify linked Global BTC Event Copilot sessions when a gate changes state."""
        if "cdpy.btc.chat.session" not in self.env or not gates:
            return
        Session = self.env["cdpy.btc.chat.session"]
        for gate in gates:
            sessions = Session.search(
                [("event_id", "=", gate.event_id.id), ("state", "in", ("active", "completed"))]
            )
            if sessions:
                sessions.on_gate_state_changed(gate, action_type)
