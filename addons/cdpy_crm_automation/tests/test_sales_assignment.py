"""ODOO-46: route only a newly verified Live Chat Lead, once."""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..controllers.otp_lead import CdpyOtpLeadController
from .test_otp_and_lead import publish_otp_event


def _employee(env, name, group="sales_team.group_sale_salesman"):
    return env["res.users"].with_context(no_reset_password=True).create({
        "name": name, "login": name + "@example.invalid",
        "tz": "Asia/Ho_Chi_Minh",
        "group_ids": [Command.set([env.ref("base.group_user").id, env.ref(group).id])],
    })


def _event(env, name):
    now = fields.Datetime.now()
    return env["event.event"].create({
        "name": name, "date_begin": now + timedelta(days=5),
        "date_end": now + timedelta(days=6), "seats_limited": True, "seats_max": 50,
    })


@tagged("post_install", "-at_install")
class TestSalesAssignment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rule = cls.env["cdpy.crm.sales.assignment"]
        cls.manager = _employee(cls.env, "mgr46", "sales_team.group_sale_manager")
        cls.manager.write({"group_ids": [Command.link(cls.env.ref("event.group_event_user").id)]})
        cls.sales = _employee(cls.env, "sales46")
        cls.other = _employee(cls.env, "other46")
        cls.event = _event(cls.env, "Event 46")
        cls.livechat = cls.env["im_livechat.channel"].create({"name": "LC 46"})
        cls.rule_vals = {"event_id": cls.event.id, "user_id": cls.sales.id}

    def _lead(self, event=None, phone="0901234567", verified=True):
        event = event or self.event
        email = "synthetic46@example.invalid"
        channel = self.env["discuss.channel"].create({
            "name": "Synthetic session 46", "channel_type": "livechat",
            "livechat_channel_id": self.livechat.id,
            "livechat_operator_id": self.env.ref("base.user_admin").partner_id.id,
            "cdpy_event_id": event.id, "cdpy_email_verified": verified,
            "cdpy_verified_email": email if verified else False,
            "channel_member_ids": [Command.create({"guest_id": self.env["mail.guest"].create({
                "name": "Guest 46",
            }).id})],
        })
        return self.env["crm.lead"].create({
            "name": "Qualified Lead 46", "cdpy_ai_qualified": True, "type": "lead",
            "cdpy_livechat_channel_id": channel.id, "cdpy_event_id": event.id,
            "user_id": False, "phone": phone, "email_from": email,
        })

    def test_rule_access_and_company(self):
        portal = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Portal 46", "login": "portal46@example.invalid",
            "group_ids": [Command.set([self.env.ref("base.group_portal").id])],
        })
        for user in (self.env.ref("base.public_user"), portal, self.sales):
            with self.assertRaises(AccessError):
                self.rule.with_user(user).create(self.rule_vals)
            with self.assertRaises(AccessError):
                self.rule.with_user(user).search([])
        rule = self.rule.with_user(self.manager).create(self.rule_vals)
        with self.assertRaises(ValidationError):
            rule.write({"user_id": portal.id})
        with self.assertRaises(ValidationError):
            rule.write({"user_id": _employee(self.env, "event46", "event.group_event_user").id})
        other_company = self.env["res.company"].create({"name": "Company 46"})
        self.other.write({"company_ids": [Command.set([other_company.id])], "company_id": other_company.id})
        with self.assertRaises(ValidationError):
            rule.write({"user_id": self.other.id})

    def test_assignment_deadline_and_repeat(self):
        self.rule.create(self.rule_vals)
        other_event = _event(self.env, "Second event")
        self.rule.create({"event_id": other_event.id, "user_id": self.other.id})
        first = self._lead()
        second = self._lead(other_event, phone=False)
        for lead, owner, xmlid in (
            (first, self.sales, "mail.mail_activity_data_call"),
            (second, self.other, "mail.mail_activity_data_todo"),
        ):
            self.assertFalse(lead.activity_ids)
            lead._cdpy_assign_verified_lead()
            lead._cdpy_assign_verified_lead()
            self.assertEqual(lead.user_id, owner)
            self.assertEqual(len(lead.activity_ids), 1)
            activity = lead.activity_ids
            self.assertEqual(activity.user_id, owner)
            self.assertEqual(activity.activity_type_id, self.env.ref(xmlid))
            self.assertEqual(activity.date_deadline, fields.Date.context_today(
                lead.with_context(tz=owner.tz)
            ) + timedelta(days=1))
            self.assertTrue(activity.automated)
            activity.action_feedback()
            lead._cdpy_assign_verified_lead()
            self.assertFalse(lead.activity_ids)

    def test_skip_unconfigured_unverified_or_unqualified_and_manual_owner(self):
        unconfigured = self._lead()
        unconfigured._cdpy_assign_verified_lead()
        self.assertFalse(unconfigured.activity_ids)
        self.assertFalse(unconfigured.user_id)
        rule = self.rule.create(self.rule_vals)
        unverified = self._lead(verified=False)
        spam = self._lead()
        spam.cdpy_ai_qualified = False
        for lead in (unverified, spam):
            lead._cdpy_assign_verified_lead()
            self.assertFalse(lead.activity_ids)
            self.assertFalse(lead.user_id)
        manual = self._lead()
        manual.user_id = self.other
        manual._cdpy_assign_verified_lead()
        self.assertEqual(manual.user_id, self.other)
        self.assertFalse(manual.activity_ids)
        rule.user_id.active = False
        unconfigured._cdpy_assign_verified_lead()
        self.assertFalse(unconfigured.activity_ids)
        self.assertFalse(unconfigured.user_id)

    def test_failure_rolls_back_only_follow_up(self):
        self.rule.create(self.rule_vals)
        lead = self._lead()
        with patch.object(type(lead), "activity_schedule", side_effect=ValidationError("fixture")):
            with self.assertLogs("odoo.addons.cdpy_crm_automation.models.sales_assignment", level="WARNING") as logs:
                lead._cdpy_assign_verified_lead()
        self.assertNotIn(lead.email_from, str(logs.output))
        self.assertTrue(lead.exists())
        self.assertFalse(lead.user_id)
        self.assertFalse(lead.activity_ids)


@tagged("post_install", "-at_install")
class TestOtpSalesAssignment(HttpCase):
    def _rpc(self, route, params):
        response = self.url_open(route, data=json.dumps({
            "jsonrpc": "2.0", "method": "call", "params": params, "id": 1,
        }), headers={"Content-Type": "application/json"}).json()
        self.assertNotIn("error", response)
        return response["result"]

    def test_new_otp_assigns_configured_sales_only(self):
        owner = _employee(self.env, "http_sales46")
        event = _event(self.env, "Public 46")
        publish_otp_event(event)
        self.env["cdpy.crm.sales.assignment"].create({"event_id": event.id, "user_id": owner.id})
        self.env["im_livechat.channel"].create({"name": "LC HTTP 46", "cdpy_ai_enabled": True})
        session = self._rpc("/cdpy_ai_livechat/session", {"event_id": event.id})
        contact = {"channel_uuid": session["channel_uuid"], "email": "buyer46@example.invalid",
                   "contact_name": "Test Buyer", "need_text": "Tôi muốn mua vé"}
        with patch.object(CdpyOtpLeadController, "_send_otp_email", return_value=True) as send:
            self.assertTrue(self._rpc("/cdpy_crm_automation/otp/request", contact)["ok"])
        code = send.call_args.args[1]
        check = "/cdpy_crm_automation/otp/verify"
        self.assertFalse(self._rpc(check, dict(contact, otp_code="invalid"))["ok"])
        with patch.object(type(self.env["mail.mail"]), "send", return_value=True):
            result = self._rpc(check, dict(contact, otp_code=code, user_id=self.env.ref("base.user_admin").id))
        self.assertTrue(result["lead_created"])
        lead = self.env["crm.lead"].browse(result["lead_id"])
        self.assertEqual(lead.user_id, owner)
        self.assertEqual(lead.activity_ids.user_id, owner)
        self.assertFalse(self._rpc(check, dict(contact, otp_code=code))["ok"])
        self.assertEqual(len(lead.activity_ids), 1)
