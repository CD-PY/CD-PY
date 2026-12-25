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

_WORKFLOW_PROTECTED_FIELDS = frozenset({"state", "submitted_by", "approver_id", "approved_at"})
_APPROVER_ONLY_FIELDS = frozenset({"approver_id", "approved_at", "note"})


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

    _event_gate_unique = models.Constraint(
        "UNIQUE(event_id, gate_code)",
        "Mỗi sự kiện chỉ được có duy nhất một bản ghi cho mỗi cổng kiểm soát (G1–G5).",
    )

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
                    "Chỉ Trưởng ban / Gate Approver mới có quyền phê duyệt hoặc từ chối "
                    "cổng kiểm soát G1–G5 (BR-04)."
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
            if any(item.get(f) for f in ("submitted_by", "approver_id", "approved_at", "note")):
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
                    "vui lòng sử dụng các nút Trình duyệt / Phê duyệt / Từ chối để đảm bảo thứ tự G1–G5."
                )
            )
        if "checklist_note" in val_keys and any(gate.state == "approved" for gate in self):
            raise UserError(
                _("Không được chỉnh sửa ghi chú kiểm tra sau khi cổng đã được phê duyệt.")
            )
        return super().write(vals)

    def action_submit(self):
        self._check_event_user_access()
        for gate in self:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt, không cần trình duyệt lại.", gate.gate_code)
                )
            if gate.state == "submitted":
                raise UserError(
                    _("Cổng %s đang chờ phê duyệt.", gate.gate_code)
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

        ordered_gates = sorted(
            self,
            key=lambda g: (g.event_id.id, GATE_SEQUENCE.index(g.gate_code)),
        )
        for gate in ordered_gates:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt trước đó.", gate.gate_code)
                )
            gate_idx = GATE_SEQUENCE.index(gate.gate_code)
            if gate_idx > 0:
                prev_code = GATE_SEQUENCE[gate_idx - 1]
                prev_state = gate_states_by_event.get(gate.event_id.id, {}).get(prev_code)
                if prev_state != "approved":
                    raise UserError(
                        _(
                            "CDPY_GATE_NOT_APPROVED: Cần phê duyệt cổng %s trước khi phê duyệt cổng %s.",
                            prev_code,
                            gate.gate_code,
                        )
                    )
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
        for gate in self:
            if gate.state == "approved":
                raise UserError(
                    _("Cổng %s đã được phê duyệt, không thể chuyển sang trạng thái Từ chối.", gate.gate_code)
                )
            if gate.state == "rejected":
                raise UserError(
                    _("Cổng %s đang ở trạng thái Từ chối.", gate.gate_code)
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
        """Undo approval on a gate (Gate Approver only), cascading subsequent gates back to pending."""
        self._check_approver_access()
        for gate in self:
            if gate.state != "approved":
                raise UserError(
                    _("Chỉ có thể hoàn tác cổng %s đang ở trạng thái Đã phê duyệt.", gate.gate_code)
                )

        g3_idx = GATE_SEQUENCE.index("G3")
        for gate in self:
            gate_idx = GATE_SEQUENCE.index(gate.gate_code)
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
