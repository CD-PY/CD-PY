import re

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from .event_gate import GATE_SELECTION, GATE_SEQUENCE

_NEW_STAGE_XMLIDS = ("event.event_stage_new",)
_BOOKED_STAGE_XMLIDS = ("event.event_stage_booked",)
_ANNOUNCED_STAGE_XMLIDS = ("event.event_stage_announced",)
_DONE_STAGE_XMLIDS = ("event.event_stage_done",)
_CANCEL_STAGE_XMLIDS = ("cdpy_event_workflow.event_stage_cancelled", "event.event_stage_cancelled")

_BOOKED_STAGE_RE = re.compile(
    r"(?:^|\b)(?:booked|đã\s+đặt|da\s+dat|lập\s+kế\s+hoạch|lap\s+ke\s+hoach)(?:\b|$)", re.IGNORECASE
)
_ANNOUNCED_STAGE_RE = re.compile(
    r"(?:^|\b)(?:announced|đã\s+thông\s+báo|da\s+thong\s+bao|mở\s+bán|mo\s+ban)(?:\b|$)", re.IGNORECASE
)
_DONE_STAGE_RE = re.compile(
    r"(?:^|\b)(?:ended|done|kết\s+thúc|ket\s+thuc|hậu\s+sự\s+kiện|hau\s+su\s+kien)(?:\b|$)", re.IGNORECASE
)
_CANCEL_STAGE_RE = re.compile(r"(?:^|\b)(?:cancel\w*|hủy|đã\s+hủy|da\s+huy)(?:\b|$)", re.IGNORECASE)

_STAGE_RANK_REQUIRED_GATE = {
    1: ("G1", "chuyển sang giai đoạn Booked (Lập kế hoạch)"),
    2: ("G3", "chuyển sang giai đoạn Announced (Đã thông báo / Mở bán)"),
    3: ("G4", "chuyển sang giai đoạn Ended (Kết thúc / Hậu sự kiện)"),
    3: ("G5", "chuyển sang giai đoạn Ended (Kết thúc / Đóng sự kiện)"),
}


class EventEvent(models.Model):
    _inherit = "event.event"

    cdpy_current_gate = fields.Selection(
        selection=GATE_SELECTION,
        string="Cổng kiểm soát hiện tại",
        compute="_compute_cdpy_current_gate",
        store=True,
        readonly=True,
    )
    cdpy_gate_ids = fields.One2many(
        comodel_name="cdpy.event.gate",
        inverse_name="event_id",
        string="Cổng kiểm soát (G1–G5)",
    )
    cdpy_visible_gate_ids = fields.One2many(
        comodel_name="cdpy.event.gate",
        inverse_name="event_id",
        domain=[("is_unlocked", "=", True)],
        string="Cổng kiểm soát đang mở (G1–G5)",
    )
    cdpy_incident_ids = fields.One2many(
        comodel_name="cdpy.event.incident",
        inverse_name="event_id",
        string="Nhật ký sự cố",
    )
    cdpy_cancel_reason = fields.Text(
        string="Lý do hủy sự kiện",
        copy=False,
    )
    cdpy_schedule_conflict_note = fields.Text(
        string="Cảnh báo trùng lịch",
        readonly=True,
        copy=False,
    )

    @api.depends("cdpy_gate_ids.gate_code", "cdpy_gate_ids.state")
    def _compute_cdpy_current_gate(self):
        order_index = {code: idx for idx, code in enumerate(GATE_SEQUENCE)}
        for event in self:
            approved_codes = [
                gate.gate_code
                for gate in event.cdpy_gate_ids
                if gate.state == "approved" and gate.gate_code in order_index
            ]
            if approved_codes:
                event.cdpy_current_gate = max(approved_codes, key=lambda c: order_index[c])
            else:
                event.cdpy_current_gate = False

    def _get_matching_stage_ids(self, xml_ids, pattern):
        matched_ids = set()
        for xml_id in xml_ids:
            ref_stage = self.env.ref(xml_id, raise_if_not_found=False)
            if ref_stage:
                matched_ids.add(ref_stage.id)
        stages = self.env["event.stage"].search([])
        en_stages = stages.with_context(lang="en_US")
        for stage, en_stage in zip(stages, en_stages):
            if stage.id in matched_ids:
                continue
            for candidate_name in (stage.name or "", en_stage.name or ""):
                if candidate_name and pattern.search(candidate_name.strip()):
                    matched_ids.add(stage.id)
                    break
        return matched_ids

    def _get_cancel_stage_ids(self):
        return self._get_matching_stage_ids(_CANCEL_STAGE_XMLIDS, _CANCEL_STAGE_RE)

    def _get_booked_stage_ids(self):
        return self._get_matching_stage_ids(_BOOKED_STAGE_XMLIDS, _BOOKED_STAGE_RE)

    def _get_announced_stage_ids(self):
        return self._get_matching_stage_ids(_ANNOUNCED_STAGE_XMLIDS, _ANNOUNCED_STAGE_RE)

    def _get_done_stage_ids(self):
        return self._get_matching_stage_ids(_DONE_STAGE_XMLIDS, _DONE_STAGE_RE)

    def _get_stage_rank_map(self):
        """Return {stage_id: rank} mapping Odoo event stages to CD-PY workflow phases.

        Ranks:
            -1: Cancelled / Đã hủy
             0: New (GĐ 1 — Khởi tạo & Phê duyệt ý tưởng, mở G1)
             1: Booked (GĐ 2–3 — Lập kế hoạch & Chuẩn bị mở bán, mở G2 -> G3)
             2: Announced (GĐ 4–5 — Mở bán, Chốt vận hành & Ngày diễn ra, mở G4)
             3: Ended / Done (GĐ 6 — Hậu sự kiện & Đóng sự kiện, mở G5)
            -1: Cancelled / Đã hủy (terminal — locked)
             0: New (GĐ 1 — Khởi tạo & Phê duyệt ý tưởng, mở G1)
             1: Booked (GĐ 2–3 — Lập kế hoạch & Chuẩn bị mở bán, mở G2 -> G3)
             2: Announced (GĐ 4–5 — Mở bán, Vận hành & Đóng sự kiện, mở G4 -> G5)
             3: Ended / Done (GĐ 6 — Đã kết thúc, terminal — locked, yêu cầu G5 + 0 sự cố mở)
        """
        stages = self.env["event.stage"].search([])
        if not stages:
            return {}

        def _ref_ids(xml_ids):
            found = set()
            for xml_id in xml_ids:
                rec = self.env.ref(xml_id, raise_if_not_found=False)
                if rec:
                    found.add(rec.id)
            return found

        new_ids = _ref_ids(_NEW_STAGE_XMLIDS)
        booked_ids = _ref_ids(_BOOKED_STAGE_XMLIDS)
        announced_ids = _ref_ids(_ANNOUNCED_STAGE_XMLIDS)
        done_ids = _ref_ids(_DONE_STAGE_XMLIDS)
        cancel_ids = _ref_ids(_CANCEL_STAGE_XMLIDS)

        en_stages = stages.with_context(lang="en_US")
        for stage, en_stage in zip(stages, en_stages):
            if stage.id in (new_ids | booked_ids | announced_ids | done_ids | cancel_ids):
                continue
            candidates = [c.strip() for c in (stage.name or "", en_stage.name or "") if c and c.strip()]
            if any(_CANCEL_STAGE_RE.search(c) for c in candidates):
                cancel_ids.add(stage.id)
            elif any(_DONE_STAGE_RE.search(c) for c in candidates):
                done_ids.add(stage.id)
            elif any(_ANNOUNCED_STAGE_RE.search(c) for c in candidates):
                announced_ids.add(stage.id)
            elif any(_BOOKED_STAGE_RE.search(c) for c in candidates):
                booked_ids.add(stage.id)

        booked_seqs = [s.sequence for s in stages if s.id in booked_ids]
        announced_seqs = [s.sequence for s in stages if s.id in announced_ids]
        done_seqs = [s.sequence for s in stages if s.id in done_ids]
        booked_seq = min(booked_seqs) if booked_seqs else None
        announced_seq = min(announced_seqs) if announced_seqs else None
        done_seq = min(done_seqs) if done_seqs else None

        rank_map = {}
        for stage in stages:
            if stage.id in cancel_ids:
                rank_map[stage.id] = -1
            elif stage.id in done_ids:
                rank_map[stage.id] = 3
            elif stage.id in announced_ids:
                rank_map[stage.id] = 2
            elif stage.id in booked_ids:
                rank_map[stage.id] = 1
            elif stage.id in new_ids:
                rank_map[stage.id] = 0
            elif stage.pipe_end:
                rank_map[stage.id] = 3
            elif done_seq is not None and stage.sequence >= done_seq:
                rank_map[stage.id] = 3
            elif announced_seq is not None and stage.sequence >= announced_seq:
                rank_map[stage.id] = 2
            elif booked_seq is not None and stage.sequence >= booked_seq:
                rank_map[stage.id] = 1
            else:
                rank_map[stage.id] = 0
        return rank_map

    def _is_cancel_stage(self, stage):
        return bool(stage and stage.id in self._get_cancel_stage_ids())

    def _is_announced_stage(self, stage):
        return bool(stage and stage.id in self._get_announced_stage_ids())

    def _get_cancel_stage(self):
        for xml_id in _CANCEL_STAGE_XMLIDS:
            cancel_stage = self.env.ref(xml_id, raise_if_not_found=False)
            if cancel_stage:
                return cancel_stage
        cancel_ids = self._get_cancel_stage_ids()
        if cancel_ids:
            return self.env["event.stage"].search([("id", "in", list(cancel_ids))], limit=1)
        return self.env["event.stage"]

    def _get_stage_by_rank(self, target_rank):
        """Return first matching event.stage record for a workflow rank (1=Booked, 2=Announced, 3=Ended)."""
        xml_map = {
            1: _BOOKED_STAGE_XMLIDS,
            2: _ANNOUNCED_STAGE_XMLIDS,
            3: _DONE_STAGE_XMLIDS,
        }
        for xml_id in xml_map.get(target_rank, ()):
            rec = self.env.ref(xml_id, raise_if_not_found=False)
            if rec:
                return rec
        rank_map = self._get_stage_rank_map()
        matching_ids = [sid for sid, rank in rank_map.items() if rank == target_rank]
        if matching_ids:
            return self.env["event.stage"].search([("id", "in", matching_ids)], order="sequence asc, id asc", limit=1)
        return self.env["event.stage"]

    def _check_approver_access(self, action_label):
        if not self.env.user.has_group("cdpy_event_workflow.group_cdpy_gate_approver"):
            raise AccessError(
                _("Chỉ Trưởng ban / Gate Approver mới có quyền %s (BR-04).", action_label)
            )

    def _check_gate_approved(self, gate_code, action_label):
        if not self:
            return
        gates = self.env["cdpy.event.gate"].search(
            [("event_id", "in", self.ids), ("gate_code", "=", gate_code)]
        )
        gate_state_by_event = {g.event_id.id: g.state for g in gates}
        for event in self:
            if gate_state_by_event.get(event.id) != "approved":
                raise UserError(
                    _(
                        "CDPY_GATE_NOT_APPROVED: Sự kiện '%s' chưa được phê duyệt cổng %s "
                        "nên không thể %s.",
                        event.name,
                        gate_code,
                        action_label,
                    )
                )

    def _check_no_open_incidents(self, action_label):
        """Block G5 approval or moving to Ended if any incident is still open/investigating."""
        if not self:
            return
        open_incidents = self.env["cdpy.event.incident"].search(
            [
                ("event_id", "in", self.ids),
                ("state", "in", ("open", "investigating")),
            ]
        )
        if not open_incidents:
            return
        by_event = {}
        for inc in open_incidents:
            by_event.setdefault(inc.event_id.id, []).append(inc)
        for event in self:
            unresolved = by_event.get(event.id)
            if unresolved:
                titles = ", ".join(inc.title for inc in unresolved[:3])
                suffix = "..." if len(unresolved) > 3 else ""
                raise UserError(
                    _(
                        "CDPY_OPEN_INCIDENTS_EXIST: Sự kiện '%s' vẫn còn %s sự cố chưa xử lý xong "
                        "(%s%s). Bắt buộc chuyển tất cả sự cố sang 'Đã khắc phục' hoặc 'Đã đóng' "
                        "trước khi %s.",
                        event.name,
                        len(unresolved),
                        titles,
                        suffix,
                        action_label,
                    )
                )

    def _check_cancel_requirements(self, vals):
        self._check_approver_access(_("hủy sự kiện"))
        for event in self:
            reason = (
                vals.get("cdpy_cancel_reason")
                if "cdpy_cancel_reason" in vals
                else event.cdpy_cancel_reason
            ) or ""
            if not reason.strip():
                raise UserError(
                    _(
                        "Bắt buộc nhập lý do hủy sự kiện (cdpy_cancel_reason) trước khi "
                        "chuyển sự kiện '%s' sang trạng thái Đã hủy.",
                        event.name,
                    )
                )

    @api.ondelete(at_uninstall=False)
    def _unlink_except_with_incidents(self):
        if not self:
            return
        incident_count = self.env["cdpy.event.incident"].search_count(
            [("event_id", "in", self.ids)]
        )
        if incident_count:
            raise UserError(
                _(
                    "Không thể xóa sự kiện đã phát sinh nhật ký sự cố (%s bản ghi kiểm toán). "
                    "Hãy chuyển sự kiện sang trạng thái Đã hủy thay vì xóa (RBAC-06).",
                    incident_count,
                )
            )

    def _is_module_data_load(self):
        # Allow Odoo XML/CSV data/demo loading (sudo + install_mode) without allowing RPC spoofing.
        return bool(self.env.su and self.env.context.get("install_mode"))

    @api.model_create_multi
    def create(self, vals_list):
        if not self._is_module_data_load():
            stage_rank_map = self._get_stage_rank_map()
            for vals in vals_list:
                if bool(vals.get("website_published")) or bool(vals.get("is_published")):
                    self._check_approver_access(_("công bố / mở bán sự kiện trên website"))
                    raise UserError(
                        _(
                            "CDPY_GATE_NOT_APPROVED: Sự kiện mới chưa được phê duyệt cổng G3 "
                            "nên không thể công bố / mở bán ngay khi khởi tạo."
                        )
                    )
                stage_id = vals.get("stage_id")
                if stage_id:
                    stage_rank = stage_rank_map.get(stage_id, 0)
                    if stage_rank in _STAGE_RANK_REQUIRED_GATE:
                        req_gate, action_label = _STAGE_RANK_REQUIRED_GATE[stage_rank]
                        raise UserError(
                            _(
                                "CDPY_GATE_NOT_APPROVED: Sự kiện mới chưa được phê duyệt cổng %s "
                                "nên không thể %s ngay khi khởi tạo.",
                                req_gate,
                                action_label,
                            )
                        )
                    if stage_rank < 0:
                        self._check_approver_access(_("hủy sự kiện"))
                        if not (vals.get("cdpy_cancel_reason") or "").strip():
                            raise UserError(
                                _(
                                    "Bắt buộc nhập lý do hủy sự kiện (cdpy_cancel_reason) khi tạo "
                                    "sự kiện ở trạng thái Đã hủy."
                                )
                            )

        events = super().create(vals_list)
        existing_gates = self.env["cdpy.event.gate"].search([("event_id", "in", events.ids)])
        existing_pairs = {(g.event_id.id, g.gate_code) for g in existing_gates}
        gate_vals = [
            {
                "event_id": event.id,
                "gate_code": gate_code,
                "state": "pending",
            }
            for event in events
            for gate_code in GATE_SEQUENCE
            if (event.id, gate_code) not in existing_pairs
        ]
        if gate_vals:
            self.env["cdpy.event.gate"].create(gate_vals)
        return events

    def write(self, vals):
        is_data_load = self._is_module_data_load()
        wants_publish = (bool(vals.get("website_published")) or bool(vals.get("is_published"))) and not is_data_load
        target_stage_id = vals.get("stage_id")
        stage_rank_map = self._get_stage_rank_map() if (wants_publish or (target_stage_id and not is_data_load)) else {}
        target_rank = stage_rank_map.get(target_stage_id, 0) if (target_stage_id and not is_data_load) else None
        moving_to_cancel = bool(target_stage_id and not is_data_load and target_rank < 0)

        if wants_publish:
            self._check_approver_access(_("công bố / mở bán sự kiện trên website"))
            if moving_to_cancel:
                raise UserError(
                    _("Không thể công bố / mở bán đồng thời với thao tác hủy sự kiện.")
                )
            if not target_stage_id and any(
                e.stage_id and stage_rank_map.get(e.stage_id.id, 0) < 0 for e in self
            ):
                raise UserError(
                    _("Không thể công bố / mở bán sự kiện đang ở trạng thái Đã hủy.")
                )
            self._check_gate_approved("G3", _("công bố / mở bán sự kiện trên website"))

        events_entering_cancel = self.browse()
        events_reopening_from_cancel = self.browse()
        reopen_prev_reasons = {}
        if target_stage_id and not is_data_load:
            if target_rank in _STAGE_RANK_REQUIRED_GATE:
                req_gate, action_label = _STAGE_RANK_REQUIRED_GATE[target_rank]
                self._check_gate_approved(req_gate, _(action_label))
            # Terminal lock on Ended (rank >= 3) for everyone; Cancelled (rank < 0) can only be reopened by Gate Approver/Admin
            for event in self:
                if event.stage_id and event.stage_id.id != target_stage_id:
                    current_rank = stage_rank_map.get(event.stage_id.id, 0)
                    if current_rank >= 3:
                        raise UserError(
                            _(
                                "CDPY_STAGE_LOCKED: Sự kiện '%s' đã ở giai đoạn Kết thúc (Ended), "
                                "không được phép chuyển ngược về giai đoạn trước đó hoặc sang trạng thái khác.",
                                event.name,
                            )
                        )
                    if current_rank < 0:
                        self._check_approver_access(_("mở lại sự kiện đã bị hủy"))
                        events_reopening_from_cancel |= event
                        reopen_prev_reasons[event.id] = event.cdpy_cancel_reason or ""

            # Enforce required gate & open-incident guard for forward stage transitions
            if target_rank in _STAGE_RANK_REQUIRED_GATE:
                moving_events = self.filtered(lambda e: not e.stage_id or e.stage_id.id != target_stage_id)
                if moving_events:
                    req_gate, action_label = _STAGE_RANK_REQUIRED_GATE[target_rank]
                    moving_events._check_gate_approved(req_gate, _(action_label))
                    if target_rank == 3:
                        moving_events._check_no_open_incidents(
                            _("chuyển sang giai đoạn Ended (Kết thúc sự kiện)")
                        )

            if moving_to_cancel:
                self._check_cancel_requirements(vals)
                events_entering_cancel = self.filtered(
                    lambda e: not e.stage_id or stage_rank_map.get(e.stage_id.id, 0) >= 0
                )

        write_vals = dict(vals)
        if moving_to_cancel:
            write_vals.pop("website_published", None)
            write_vals["is_published"] = False

        res = super().write(write_vals)

        if events_reopening_from_cancel:
            if "cdpy_cancel_reason" not in vals:
                super(EventEvent, events_reopening_from_cancel).write({"cdpy_cancel_reason": False})
            for event in events_reopening_from_cancel:
                prev_reason = reopen_prev_reasons.get(event.id, "")
                body = Markup(
                    "<p><strong>[Mở lại sự kiện]</strong> Sự kiện đã được mở lại từ trạng thái Đã hủy "
                    "sang giai đoạn <em>%s</em> bởi %s.</p>"
                ) % (event.stage_id.name or "", self.env.user.name)
                if prev_reason:
                    body += Markup("<p>Lý do hủy trước đó (lưu vết): %s</p>") % prev_reason
                event.message_post(body=body, subtype_xmlid="mail.mt_note")

        if events_entering_cancel and not self.env.context.get("cdpy_cancel_logged"):
            for event in events_entering_cancel:
                body = Markup(
                    "<p><strong>[Hủy sự kiện]</strong> Sự kiện đã chuyển sang trạng thái Đã hủy "
                    "bởi %s.</p><p>Lý do hủy: %s</p>"
                ) % (self.env.user.name, event.cdpy_cancel_reason or "")
                event.message_post(body=body, subtype_xmlid="mail.mt_note")
        return res

    def _format_event_dt(self, dt):
        self.ensure_one()
        tz_name = self.date_tz or self.env.user.tz or "UTC"
        local_dt = fields.Datetime.context_timestamp(self.with_context(tz=tz_name), dt)
        return local_dt.strftime("%Y-%m-%d %H:%M")

    def action_check_schedule_conflict(self):
        if not self.env.user.has_group("event.group_event_user"):
            raise AccessError(
                _("Chỉ nhân viên Ban tổ chức sự kiện mới có quyền kiểm tra trùng lịch.")
            )
        valid_events = self.filtered(lambda e: e.address_id and e.date_begin and e.date_end)
        invalid_events = self - valid_events
        if invalid_events:
            invalid_events.write({"cdpy_schedule_conflict_note": False})
        if not valid_events:
            return True

        cancel_stage_ids = self._get_cancel_stage_ids()
        address_ids = valid_events.mapped("address_id").ids
        min_begin = min(valid_events.mapped("date_begin"))
        max_end = max(valid_events.mapped("date_end"))

        domain = [
            ("address_id", "in", address_ids),
            ("date_begin", "<", max_end),
            ("date_end", ">", min_begin),
        ]
        if cancel_stage_ids:
            domain.append(("stage_id", "not in", list(cancel_stage_ids)))

        active_candidates = self.env["event.event"].search(domain)
        by_address = {}
        for cand in active_candidates:
            by_address.setdefault(cand.address_id.id, []).append(cand)

        for event in valid_events:
            if event.stage_id.id in cancel_stage_ids:
                event.cdpy_schedule_conflict_note = False
                continue
            conflicts = [
                other
                for other in by_address.get(event.address_id.id, [])
                if other.id != event.id
                and other.date_begin < event.date_end
                and other.date_end > event.date_begin
            ]
            if conflicts:
                lines = [
                    _(
                        "- Trùng địa điểm '%s' và khung giờ với sự kiện '%s' (%s → %s)",
                        event.address_id.display_name,
                        other.name,
                        event._format_event_dt(other.date_begin),
                        event._format_event_dt(other.date_end),
                    )
                    for other in conflicts
                ]
                event.cdpy_schedule_conflict_note = "\n".join(lines)
            else:
                event.cdpy_schedule_conflict_note = False
        return True

    def action_open_cancel_wizard(self):
        self.ensure_one()
        self._check_approver_access(_("hủy sự kiện"))
        stage_rank_map = self._get_stage_rank_map()
        current_rank = stage_rank_map.get(self.stage_id.id, 0) if self.stage_id else 0
        if current_rank >= 3:
            raise UserError(_("Sự kiện đã ở giai đoạn Kết thúc (Ended), không thể hủy."))
        if current_rank < 0:
            raise UserError(_("Sự kiện đã ở trạng thái Đã hủy."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Hủy sự kiện (Bắt buộc lý do)"),
            "res_model": "cdpy.event.cancel.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_event_id": self.id,
                "default_cancel_reason": self.cdpy_cancel_reason or "",
            },
        }
