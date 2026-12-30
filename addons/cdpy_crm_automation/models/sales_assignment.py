"""ODOO-46: first follow-up on a qualified lead created by the OTP endpoint."""
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..services.otp_security import normalize_email

_logger = logging.getLogger(__name__)
_SALES = "sales_team.group_sale_salesman"


class SalesAssignment(models.Model):
    _name = "cdpy.crm.sales.assignment"
    _description = "Phân công Sales theo sự kiện"
    _rec_name = "event_id"
    _check_company_auto = True

    event_id = fields.Many2one(
        "event.event", string="Sự kiện", required=True, check_company=True, ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company", string="Công ty", default=lambda self: self.env.company, required=True,
    )
    user_id = fields.Many2one(
        "res.users", string="Sales phụ trách", required=True, check_company=True, ondelete="restrict",
        domain=lambda self: [
            ("share", "=", False), ("active", "=", True),
            ("all_group_ids", "in", self.env.ref(_SALES).ids),
        ],
    )
    active = fields.Boolean(string="Đang áp dụng", default=True)

    _one_assignment = models.Constraint(
        "UNIQUE(event_id, company_id)",
        "Sự kiện đã có phân công trong công ty này. Vui lòng kiểm tra cả quy tắc đã lưu trữ.",
    )

    def _is_eligible(self):
        self.ensure_one()
        owner = self.user_id
        return (
            self.active and self.event_id.company_id == self.company_id
            and owner.active and not owner.share
            and self.company_id in owner.company_ids and owner.has_group(_SALES)
        )

    @api.constrains("event_id", "company_id", "user_id", "active")
    def _check_recipient(self):
        self.event_id.check_access("read")
        for rule in self:
            if rule.active and not rule._is_eligible():
                raise ValidationError(_(
                    "Chọn sự kiện và nhân viên Sales đang hoạt động thuộc cùng công ty."
                ))


class CrmLead(models.Model):
    _inherit = "crm.lead"

    def _cdpy_assign_verified_lead(self):
        """Called only for a newly created OTP lead, in its existing creation context."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                self._cdpy_schedule_first_contact()
        except Exception as exc:
            # Preserve the verified lead. Mail/ORM exceptions may include customer data.
            _logger.warning("CDPY initial CRM follow-up rolled back (%s)", type(exc).__name__)

    def _cdpy_schedule_first_contact(self):
        self.ensure_one()
        channel = self.cdpy_livechat_channel_id
        event = self.cdpy_event_id
        if (
            not self.cdpy_ai_qualified or not event or not channel
            or channel.channel_type != "livechat" or channel.cdpy_event_id != event
            or not channel.cdpy_email_verified or not channel.cdpy_verified_email
            or normalize_email(channel.cdpy_verified_email) != normalize_email(self.email_from)
            or not event.company_id or event.company_id != self.env.company
            or (self.company_id and self.company_id != event.company_id)
        ):
            return

        # The OTP route may create a lead with the website visitor as Odoo's default owner.
        # Never replace an internal salesperson, including after a completed activity.
        if (self.user_id and not self.user_id.share) or not self.try_lock_for_update():
            return
        rule = self.env["cdpy.crm.sales.assignment"].search([
            ("event_id", "=", event.id), ("company_id", "=", event.company_id.id),
            ("active", "=", True),
        ], limit=1)
        if not rule or not rule._is_eligible():
            return

        owner = rule.user_id
        kind = "mail.mail_activity_data_call" if self.phone else "mail.mail_activity_data_todo"
        if self.activity_search([kind], user_id=owner.id):
            return
        # Discard request context defaults. Use the assignee's own rights for the activity.
        lead = self.with_context({}, allowed_company_ids=[rule.company_id.id])
        lead.with_context(tracking_disable=True).write({"user_id": owner.id})
        if lead.company_id != rule.company_id:
            raise ValidationError(_("Công ty của Lead đã thay đổi khi phân công."))
        assigned = lead.with_user(owner).with_context(tz=owner.tz or "UTC")
        assigned.check_access("read")
        assigned.activity_schedule(
            kind, user_id=owner.id, summary=_("Liên hệ khách hàng"),
            date_deadline=fields.Date.context_today(assigned) + timedelta(days=1),
        )
