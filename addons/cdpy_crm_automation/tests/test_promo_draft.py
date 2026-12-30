"""ODOO-35: TC-CRM-04–06, state/permissions and campaign dedupe; no live transport."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestCdpyPromoDraft(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        def user(login, group):
            return cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": login, "login": login, "email": login + "@example.invalid",
                "group_ids": [Command.set([cls.env.ref(group).id, cls.env.ref("base.group_user").id])],
            })
        cls.sales = user("odo35_sales", "sales_team.group_sale_salesman")
        cls.other_sales = user("odo35_other_sales", "sales_team.group_sale_salesman")
        cls.event_user = user("odo35_event", "event.group_event_user")
        now = fields.Datetime.now()
        cls.event = cls.env["event.event"].create({
            "name": "ODOO-35 synthetic workshop",
            "date_begin": now + timedelta(days=7),
            "date_end": now + timedelta(days=7, hours=2),
        })
        cls.livechat = cls.env["im_livechat.channel"].create({"name": "ODOO-35 test"})
        cls.guest = cls.env["mail.guest"].create({"name": "Synthetic guest"})
        cls.channel = cls.env["discuss.channel"].create({
            "name": "ODOO-35 test session", "channel_type": "livechat",
            "livechat_channel_id": cls.livechat.id,
            "livechat_operator_id": cls.env.ref("base.user_admin").partner_id.id,
            "cdpy_event_id": cls.event.id,
            "cdpy_email_verified": True, "cdpy_verified_email": "promo@example.invalid",
            "channel_member_ids": [Command.create({"guest_id": cls.guest.id})],
        })
        cls.lead, created, _message = cls.env["crm.lead"].cdpy_create_or_get_qualified_lead(
            cls.channel, "Synthetic attendee", "promo@example.invalid", need_text="Đăng ký workshop"
        )
        assert created, "Test requires a newly qualified Lead"
        cls.lead.write({"user_id": cls.sales.id})
        cls.Draft = cls.env["cdpy.crm.promo.draft"]
        cls.Mail = cls.env["mail.mail"].sudo()

    def _generate(self, code="SAVE20", **output):
        wizard = self.env["cdpy.crm.promo.draft.wizard"].with_user(self.sales).create({
            "event_id": self.event.id, "lead_id": self.lead.id, "promo_code": code,
        })
        data = {
            "subject": "Workshop promotion",
            "body_text": "This is a synthetic promotion draft for human review.",
            "auto_send_allowed": False,
        }
        data.update(output)
        with patch.object(type(self.env["cdpy.ai.client"]), "generate_structured",
                          return_value={"status": "success", "fallback_required": False, "structured_data": data}) as ai:
            action = wizard.action_generate_promo_drafts()
            payload = ai.call_args.args[0]
            self.assertEqual(payload["task_type"], "promo_draft")
            self.assertNotIn(self.lead.email_from, str(payload))
        return self.Draft.browse(action["res_id"])

    def _mail_count(self):
        return self.Mail.search_count([("model", "=", self.Draft._name)])

    def _mock_successful_transport(self, draft):
        """Simulate Odoo transport acknowledgement; never contact SMTP."""
        mail = draft.mail_id.sudo()
        with patch.object(type(self.Mail), "send", autospec=True, side_effect=lambda rec, **kw: rec.write({"state": "sent"})) as send:
            mail.send()
            self.Draft.sudo()._cron_sync_promo_mail()
            send.assert_called_once()

    def test_tc_crm_04_generate_no_send(self):
        before = self._mail_count()
        with patch.object(type(self.Mail), "send") as send:
            draft = self._generate()
            self.assertEqual(draft.state, "draft")
            self.assertFalse(draft.approved_by)
            self.assertFalse(draft.mail_id)
            self.assertEqual(draft.recipient_email, self.lead.email_from)
            self.assertEqual(self._mail_count(), before)
            send.assert_not_called()

    def test_tc_crm_05_event_user_and_direct_write_denied(self):
        draft = self._generate()
        for user in (self.event_user, self.env.ref("base.public_user")):
            with self.assertRaises(AccessError):
                draft.with_user(user).action_approve_and_send()
            with self.assertRaises(AccessError):
                draft.with_user(user).action_send()
        with self.assertRaises(AccessError):
            draft.with_user(self.sales).write({"state": "sent"})
        with self.assertRaises(AccessError):
            draft.with_user(self.sales).write({"approved_by": self.sales.id})
        with self.assertRaises(AccessError):
            draft.with_user(self.other_sales).action_approve()
        self.assertEqual(draft.state, "draft")
        self.assertFalse(draft.approved_by)
        self.assertEqual(self._mail_count(), 0)

    def test_tc_crm_06_sales_approval_and_duplicate_campaign(self):
        first = self._generate()
        duplicate = self._generate(" save20 ")
        first_sales = first.with_user(self.sales)
        before = self._mail_count()
        with self.assertRaises(UserError):
            first_sales.action_send()
        first_sales.action_approve()
        self.assertEqual(first.approved_by, self.sales)
        with self.assertRaises(UserError):
            first_sales.write({"subject": "Changed without approval"})
        with patch.object(type(self.Mail), "send") as transport:
            first_sales.action_send()
            self.assertEqual(first.state, "approved")
            self.assertFalse(first.sent_at)
            self.assertEqual(self._mail_count(), before + 1)
            transport.assert_not_called()
        self._mock_successful_transport(first)
        self.assertEqual(first.state, "sent")
        self.assertTrue(first.sent_at)
        with self.assertRaises(UserError):
            first_sales.action_send()
        with self.assertRaises(UserError):
            duplicate.with_user(self.sales).action_approve_and_send()
        self.assertEqual(duplicate.state, "draft")
        self.assertEqual(self._mail_count(), before + 1)
        other = self._generate("SAVE30").with_user(self.sales)
        other.action_approve_and_send()
        self.assertEqual(self._mail_count(), before + 2)

    def test_fallback_and_ai_refuses_auto_send(self):
        wizard = self.env["cdpy.crm.promo.draft.wizard"].with_user(self.sales).create({
            "event_id": self.event.id, "lead_id": self.lead.id, "promo_code": "SAVE20",
        })
        before = self.Draft.search_count([])
        for result in (
            {"status": "api_error", "error_code": "CDPY_AI_AUTH_ERROR", "fallback_required": True},
            {"status": "timeout", "fallback_required": True},
            {"status": "success", "fallback_required": False, "structured_data": {
                "subject": "Bad subject", "body_text": "Do not auto send promotion email", "auto_send_allowed": True,
            }},
        ):
            with patch.object(type(self.env["cdpy.ai.client"]), "generate_structured", return_value=result):
                with self.assertRaisesRegex(UserError, "Chưa có email nào được gửi"):
                    wizard.action_generate_promo_drafts()
        self.assertEqual(self.Draft.search_count([]), before)
        self.assertEqual(self._mail_count(), 0)

    def test_queue_failure_not_marked_sent_and_no_second_mail(self):
        draft = self._generate().with_user(self.sales)
        draft.action_approve_and_send()
        draft.mail_id.sudo().write({"state": "exception"})
        self.Draft.sudo()._cron_sync_promo_mail()
        self.assertEqual(draft.state, "approved")
        self.assertFalse(draft.sent_at)
        with self.assertRaises(UserError):
            draft.action_send()
        with self.assertRaises(UserError):
            draft.action_cancel()
        self.assertEqual(self._mail_count(), 1)

    def test_different_lead_same_email_campaign_and_context_defaults(self):
        first = self._generate().with_user(self.sales)
        # A manually duplicated synthetic Lead represents legacy/imported data.
        second_lead = self.env["crm.lead"].create({
            "name": "Synthetic duplicate legacy Lead",
            "email_from": self.lead.email_from.upper(),
            "cdpy_event_id": self.event.id,
            "cdpy_ai_qualified": True,
            "user_id": self.sales.id,
        })
        duplicate = self.Draft.with_user(self.sales).create({
            "event_id": self.event.id, "lead_id": second_lead.id,
            "promo_code": "save20", "subject": "Synthetic duplicate draft",
            "body_html": "<p>Review only, no real email.</p>",
        })
        first.with_context(default_email_cc="unexpected@example.invalid").action_approve_and_send()
        mail = first.mail_id.sudo()
        self.assertFalse(mail.email_cc)
        self.assertFalse(mail.recipient_ids)
        self.assertEqual(mail.email_to, self.lead.email_from)
        with self.assertRaises(UserError):
            duplicate.action_approve_and_send()
        self.assertEqual(self._mail_count(), 1)
