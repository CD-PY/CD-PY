from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

INCIDENT_SEVERITY_SELECTION = [
    ("low", "Thấp"),
    ("medium", "Trung bình"),
    ("critical", "Nghiêm trọng"),
]

INCIDENT_STATE_SELECTION = [
    ("open", "Mở"),
    ("investigating", "Đang xử lý"),
    ("resolved", "Đã khắc phục"),
    ("closed", "Đã đóng"),
]


class CdpyEventIncident(models.Model):
    _name = "cdpy.event.incident"
    _description = "Nhật ký sự cố sự kiện"
    _order = "occurred_at desc, id desc"
    _rec_name = "title"

    event_id = fields.Many2one(
        comodel_name="event.event",
        string="Sự kiện",
        required=True,
        ondelete="restrict",
        index=True,
    )
    title = fields.Char(
        string="Tiêu đề sự cố",
        required=True,
        size=255,
    )
    severity = fields.Selection(
        selection=INCIDENT_SEVERITY_SELECTION,
        string="Mức độ",
        required=True,
        default="medium",
        index=True,
    )
    occurred_at = fields.Datetime(
        string="Thời điểm xảy ra",
        required=True,
        default=fields.Datetime.now,
    )
    reported_by = fields.Many2one(
        comodel_name="res.users",
        string="Người ghi nhận",
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
    )
    owner_id = fields.Many2one(
        comodel_name="res.users",
        string="Người phụ trách xử lý",
    )
    description = fields.Text(
        string="Mô tả chi tiết",
        required=True,
    )
    action_taken = fields.Text(string="Biện pháp khắc phục")
    state = fields.Selection(
        selection=INCIDENT_STATE_SELECTION,
        string="Trạng thái",
        required=True,
        default="open",
        index=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        cleaned_list = []
        for vals in vals_list:
            item = dict(vals)
            if not self.env.su or not item.get("reported_by"):
                item["reported_by"] = self.env.user.id
            cleaned_list.append(item)
        incidents = super().create(cleaned_list)
        severity_labels = dict(INCIDENT_SEVERITY_SELECTION)
        for incident in incidents:
            body = Markup(
                "<p><strong>[Sự cố - %s]</strong> %s (Ghi nhận bởi %s)</p><p>%s</p>"
            ) % (
                severity_labels.get(incident.severity, incident.severity),
                incident.title,
                incident.reported_by.name,
                incident.description,
            )
            incident.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        return incidents

    def write(self, vals):
        if "reported_by" in vals and any(inc.reported_by.id != vals["reported_by"] for inc in self):
            raise AccessError(
                _("Không được phép thay đổi người ghi nhận (reported_by) của nhật ký sự cố.")
            )
        if "event_id" in vals and any(inc.event_id.id != vals["event_id"] for inc in self):
            raise UserError(
                _("Không được phép chuyển bản ghi nhật ký sự cố sang sự kiện khác.")
            )
        tracked = bool({"state", "severity", "owner_id", "action_taken"} & set(vals))
        res = super().write(vals)
        if tracked:
            state_labels = dict(INCIDENT_STATE_SELECTION)
            severity_labels = dict(INCIDENT_SEVERITY_SELECTION)
            for incident in self:
                parts = [
                    Markup("Trạng thái: <em>%s</em>")
                    % state_labels.get(incident.state, incident.state)
                ]
                if "severity" in vals:
                    parts.append(
                        Markup("Mức độ: <em>%s</em>")
                        % severity_labels.get(incident.severity, incident.severity)
                    )
                if "owner_id" in vals:
                    owner_name = incident.owner_id.name if incident.owner_id else _("Chưa phân công")
                    parts.append(Markup("Phụ trách: <em>%s</em>") % owner_name)
                summary = Markup(" · ").join(parts)
                body = Markup("<p><strong>[Cập nhật sự cố]</strong> %s — %s (bởi %s)</p>") % (
                    incident.title,
                    summary,
                    self.env.user.name,
                )
                if incident.action_taken and "action_taken" in vals:
                    body += Markup("<p>Biện pháp khắc phục: %s</p>") % incident.action_taken
                incident.event_id.message_post(body=body, subtype_xmlid="mail.mt_note")
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_except_audit_log(self):
        raise UserError(
            _("Nhật ký sự cố sự kiện là dữ liệu kiểm toán bất biến, không được phép xóa (RBAC-06).")
        )

    def _check_event_user_access(self):
        if not self.env.user.has_group("event.group_event_user"):
            raise AccessError(
                _("Chỉ nhân viên Ban tổ chức sự kiện mới có quyền cập nhật trạng thái sự cố.")
            )

    def action_start_investigating(self):
        self._check_event_user_access()
        return self.write({"state": "investigating"})

    def action_resolve(self):
        self._check_event_user_access()
        return self.write({"state": "resolved"})

    def action_close(self):
        self._check_event_user_access()
        return self.write({"state": "closed"})
