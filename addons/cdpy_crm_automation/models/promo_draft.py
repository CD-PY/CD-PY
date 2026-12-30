"""FR-08: human-approved promotion drafts and durable, unique mail reservations."""
import hashlib
import re
import unicodedata

from lxml import html
from psycopg2 import IntegrityError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..services.otp_security import normalize_email, validate_email_format

_PROMO_CODE = re.compile(r"[A-Za-z0-9_-]{1,32}\Z")
_HIDDEN_STYLE = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important\s*)?(?:;|$)", re.I,
)
_PROTECTED = {"state", "approved_by", "sent_at", "mail_id", "send_lead_key", "send_recipient_key",
              "create_uid", "create_date", "write_uid", "write_date"}
_SALES = "sales_team.group_sale_salesman"
_MANAGER = "sales_team.group_sale_manager"


def _body_text(body):
    """Read text from a detached HTML tree, never from attributes or comments."""
    root = html.fragment_fromstring(str(body or ""), create_parent=True)
    for node in list(root.iterdescendants("*")):
        if (node.tag in {"script", "style", "template", "head", "noscript"}
                or "hidden" in node.attrib or _HIDDEN_STYLE.search(node.get("style", ""))):
            node.drop_tree()
        elif node.tag == "br" or node.tag in html.defs.block_tags:
            # Separate paragraphs, but keep a code split by inline formatting intact.
            node.text = " " + (node.text or "")
            node.tail = " " + (node.tail or "")
    return "".join(c for c in root.text_content() if c.isprintable() or c.isspace()).strip()


class CdpyCrmPromoDraft(models.Model):
    _name = "cdpy.crm.promo.draft"
    _description = "CD-PY Promotion Draft"
    _rec_name = "subject"
    _order = "create_date desc, id desc"

    event_id = fields.Many2one("event.event", required=True, index=True, ondelete="restrict")
    lead_id = fields.Many2one("crm.lead", required=True, index=True, ondelete="restrict")
    partner_id = fields.Many2one("res.partner", readonly=True, ondelete="set null")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)
    draft_type = fields.Selection([("promo", "Promotion"), ("reminder", "Reminder")], default="promo", required=True)
    promo_code = fields.Char(required=True, size=32, index=True)
    recipient_email = fields.Char(required=True, readonly=True, size=255)
    subject = fields.Char(required=True, size=255)
    body_html = fields.Html(required=True, sanitize=True)
    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("sent", "Sent"), ("cancelled", "Cancelled")],
        default="draft", required=True, readonly=True, copy=False, index=True,
    )
    approved_by = fields.Many2one("res.users", readonly=True, copy=False, ondelete="restrict")
    sent_at = fields.Datetime(readonly=True, copy=False)
    mail_id = fields.Many2one("mail.mail", readonly=True, copy=False, ondelete="restrict")
    mail_state = fields.Selection(related="mail_id.state", readonly=True, compute_sudo=True)
    send_lead_key = fields.Char(readonly=True, copy=False)
    send_recipient_key = fields.Char(readonly=True, copy=False)

    _unique_lead_send = models.Constraint("UNIQUE(send_lead_key)", "Lead already has a reserved send for this campaign.")
    _unique_email_send = models.Constraint("UNIQUE(send_recipient_key)", "Email already has a reserved send for this campaign.")

    @api.model
    def _check_staff(self):
        user = self.env.user
        if not (user.has_group(_SALES) or user.has_group(_MANAGER) or user.has_group("event.group_event_user")):
            raise AccessError(_("Only authorized CRM or Event staff may prepare promotions."))

    @api.model
    def _check_sales(self):
        user = self.env.user
        if not (user.has_group(_SALES) or user.has_group(_MANAGER)):
            raise AccessError(_("Only Sales or Sales Manager may approve and send promotions."))

    @api.model
    def _normalized_code(self, value):
        code = str(value or "").strip().upper()
        if not _PROMO_CODE.fullmatch(code):
            raise ValidationError(_("Enter a valid promotion code (1–32 letters, digits, _ or -)."))
        return code

    @api.model
    def _lead_recipient(self, event, lead):
        # Read both records as the actual user; never expand CRM access via sudo.
        event.check_access("read")
        lead.check_access("read")
        if not event.exists() or not lead.exists() or lead.cdpy_event_id != event or not lead.cdpy_ai_qualified:
            raise ValidationError(_("Select a qualified Lead associated with this event."))
        email = normalize_email(lead.email_from)
        if not validate_email_format(email):
            raise ValidationError(_("The qualified Lead needs a valid email address."))
        company = lead.company_id or event.company_id or self.env.company
        if company not in self.env.companies or (event.company_id and event.company_id != company):
            raise AccessError(_("The Lead and event must belong to your allowed company."))
        return email, company

    @api.model
    def _validate_content(self, vals, *, promo_code=None):
        if "subject" in vals:
            subject = str(vals["subject"] or "").strip()
            if not subject or len(subject) > 255 or any(ch in subject for ch in "\r\n\x00"):
                raise ValidationError(_("Enter a valid single-line email subject."))
            vals["subject"] = subject
        if "body_html" in vals:
            text = _body_text(vals["body_html"])
            if not any(unicodedata.category(c)[0] not in "MZC" for c in text):
                raise ValidationError(_("Nội dung email không được để trống."))
            if promo_code and not re.search(rf"(?<![\w-]){re.escape(promo_code)}(?![\w-])", text, re.I):
                raise ValidationError(_(
                    "Hãy thêm đúng mã %(code)s vào nội dung email trước khi duyệt. "
                    "Nếu bản nháp đã được duyệt, hãy hủy và tạo lại.", code=promo_code,
                ))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_staff()
        cleaned = []
        for values in vals_list:
            vals = dict(values)
            if _PROTECTED & vals.keys():
                raise AccessError(_("Workflow and send audit fields cannot be set directly."))
            if vals.get("draft_type", "promo") != "promo":
                raise ValidationError(_("This wizard supports promotions only."))
            if not vals.get("subject") or not vals.get("body_html"):
                raise ValidationError(_("Vui lòng nhập tiêu đề và nội dung email."))
            if not vals.get("event_id") or not vals.get("lead_id"):
                raise ValidationError(_("Event and Lead are required."))
            event = self.env["event.event"].browse(vals["event_id"])
            lead = self.env["crm.lead"].browse(vals["lead_id"])
            recipient, company = self._lead_recipient(event, lead)
            self._validate_content(vals)
            # Explicit values prevent client-controlled default_* context bypass.
            vals.update(
                draft_type="promo", promo_code=self._normalized_code(vals.get("promo_code")),
                recipient_email=recipient, company_id=company.id, partner_id=lead.partner_id.id,
                state="draft", approved_by=False, sent_at=False, mail_id=False,
                send_lead_key=False, send_recipient_key=False,
            )
            cleaned.append(vals)
        return super().create(cleaned)

    def _lock_for_action(self):
        self.ensure_one()
        self.check_access("write")
        # Serialize competing operations on the same draft, then discard stale state.
        self.flush_recordset()
        self.env.cr.execute("SELECT id FROM cdpy_crm_promo_draft WHERE id = %s FOR UPDATE", [self.id])
        self.invalidate_recordset()
        self.check_access("write")

    def write(self, vals):
        if _PROTECTED & vals.keys():
            raise AccessError(_("Workflow and send audit fields cannot be changed directly."))
        self._check_sales()
        values = dict(vals)
        # Identity is immutable even while draft; generate another draft for a different target.
        if set(values) - {"subject", "body_html", "promo_code"}:
            raise AccessError(_("Draft recipient and campaign identity cannot be changed directly."))
        if "promo_code" in values:
            values["promo_code"] = self._normalized_code(values["promo_code"])
        self._validate_content(values)
        for draft in self.sorted("id"):
            draft._lock_for_action()
            if draft.state != "draft":
                raise UserError(_("Only unapproved drafts may be edited."))
            if "promo_code" in values and values["promo_code"] != draft.promo_code:
                raise ValidationError(_("Không thể đổi mã khuyến mãi. Hãy tạo bản nháp mới cho mã khác."))
        return super().write(values)

    def unlink(self):
        self._check_sales()
        # The manager ACL allows delete for an unused draft, never after a send reservation.
        self.check_access("unlink")
        for draft in self.sorted("id"):
            draft._lock_for_action()
            if draft.state not in ("draft", "cancelled") or draft.mail_id or draft.send_lead_key:
                raise UserError(_("Approved or sent promotion records cannot be deleted."))
        return super().unlink()

    def _revalidate_for_delivery(self):
        self.ensure_one()
        email, company = self._lead_recipient(self.event_id, self.lead_id)
        if email != self.recipient_email or company != self.company_id:
            raise UserError(_("Recipient changed. Cancel the draft and generate a new one."))
        self._validate_content({"subject": self.subject, "body_html": self.body_html}, promo_code=self.promo_code)

    def action_approve(self):
        self.ensure_one()
        self._check_sales()
        self._lock_for_action()
        if self.state != "draft":
            raise UserError(_("Only a draft may be approved."))
        self._revalidate_for_delivery()
        return super(CdpyCrmPromoDraft, self).write({
            "state": "approved", "approved_by": self.env.uid,
        })

    def _campaign_keys(self):
        self.ensure_one()
        campaign = f"{self.event_id.id}:{self.draft_type}:{self._normalized_code(self.promo_code)}"
        def key(target):
            return hashlib.sha256(f"{campaign}:{target}".encode()).hexdigest()
        return key(f"lead:{self.lead_id.id}"), key(f"email:{normalize_email(self.recipient_email)}")

    def action_send(self):
        self.ensure_one()
        self._check_sales()
        self._lock_for_action()
        if self.state != "approved" or not self.approved_by:
            raise UserError(_("A Sales-approved draft is required before sending."))
        if self.mail_id or self.send_lead_key or self.send_recipient_key:
            raise UserError(_("A send is already reserved for this draft."))
        self._revalidate_for_delivery()
        lead_key, email_key = self._campaign_keys()
        # Generic existence check across ACL scopes: no recipient or draft data
        # is returned. Normal duplicates are rejected without SQL exception
        # noise; unique constraints remain the authoritative race guard.
        self.env.cr.execute(
            "SELECT 1 FROM cdpy_crm_promo_draft "
            "WHERE send_lead_key = %s OR send_recipient_key = %s LIMIT 1",
            [lead_key, email_key],
        )
        if self.env.cr.fetchone():
            raise UserError(_("A send is already reserved for this Lead or recipient in this campaign."))
        try:
            with self.env.cr.savepoint():
                # Both uniqueness constraints are checked before any queue entry exists.
                super(CdpyCrmPromoDraft, self).write({
                    "send_lead_key": lead_key, "send_recipient_key": email_key,
                })
                self.flush_recordset(["send_lead_key", "send_recipient_key"])
                # Odoo's mail.mail ACL is system-only. Elevate exactly the queue
                # creation after Sales, record and target checks; no CRM sudo.
                mail = self.env["mail.mail"].with_context({}).sudo().create({
                    "subject": self.subject,
                    "body_html": self.body_html,
                    "email_to": self.recipient_email,
                    "email_cc": False,
                    "recipient_ids": [],
                    "state": "outgoing",
                    "auto_delete": False,
                    "model": self._name,
                    "res_id": self.id,
                })
                super(CdpyCrmPromoDraft, self).write({"mail_id": mail.id})
        except IntegrityError as exc:
            if "unique_lead_send" not in str(exc.diag.constraint_name) and "unique_email_send" not in str(exc.diag.constraint_name):
                raise
            raise UserError(_("A send is already reserved for this Lead or recipient in this campaign.")) from exc
        return True

    def action_approve_and_send(self):
        self.ensure_one()
        self._check_sales()
        with self.env.cr.savepoint():
            self.action_approve()
            self.action_send()
        return True

    def action_cancel(self):
        self.ensure_one()
        self._check_sales()
        self._lock_for_action()
        if self.state not in ("draft", "approved") or self.mail_id or self.send_lead_key:
            raise UserError(_("Only a draft with no reserved mail may be cancelled."))
        return super(CdpyCrmPromoDraft, self).write({"state": "cancelled"})

    @api.model
    def _cron_sync_promo_mail(self, limit=100):
        """Reconcile successful standard mail queue sends; never send or retry mail."""
        drafts = self.search([("state", "=", "approved"), ("mail_id.state", "=", "sent")], limit=limit)
        for draft in drafts:
            draft._lock_for_action()
            if draft.state == "approved" and draft.mail_id.state == "sent":
                super(CdpyCrmPromoDraft, draft).write({
                    "state": "sent", "sent_at": draft.mail_id.write_date or fields.Datetime.now(),
                })
