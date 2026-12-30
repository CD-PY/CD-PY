"""ODOO-45: CRM analytics keep livechat, event and lead record boundaries."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models import ai_crm_dashboard


@tagged("post_install", "-at_install")
class TestAiCrmDashboard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def user(name, *groups):
            return cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": name,
                "login": name + "@example.invalid",
                "tz": "Asia/Ho_Chi_Minh",
                "group_ids": [Command.set([cls.env.ref(group).id for group in groups])],
            })

        cls.manager = user("manager45", "sales_team.group_sale_manager",
                           "im_livechat.im_livechat_group_user", "event.group_event_user")
        cls.sales = user("sales45", "sales_team.group_sale_salesman")
        cls.portal = user("portal45", "base.group_portal")
        cls.report = cls.env["cdpy.crm.ai.dashboard"].with_user(cls.manager)
        now = fields.Datetime.now()
        cls.event_a, cls.event_b, cls.empty = cls.env["event.event"].create([
            {"name": name, "date_begin": now, "date_end": now + timedelta(days=2)}
            for name in ("Hội thảo 45", "Hội thảo 45", "Sự kiện chưa có phiên")
        ])
        cls.livechat = cls.env["im_livechat.channel"].create({"name": "Test 45"})
        cls.guest = cls.env["mail.guest"].create({"name": "Anonymous 45"})

    def _session(self, event, **values):
        return self.env["discuss.channel"].create({
            "channel_type": "livechat",
            "livechat_channel_id": self.livechat.id,
            "livechat_operator_id": self.env.ref("base.user_admin").partner_id.id,
            "channel_member_ids": [Command.create({"guest_id": self.guest.id})],
            "name": "PRIVATE-CHAT-45",
            "cdpy_event_id": event.id,
            **values,
        })

    def _lead(self, session, event, qualified=True):
        return self.env["crm.lead"].create({
            "name": "PRIVATE-LEAD-45",
            "email_from": "private45@example.invalid",
            "cdpy_ai_qualified": qualified,
            "cdpy_livechat_channel_id": session.id,
            "cdpy_event_id": event.id,
            "company_id": self.env.company.id,
        })

    def test_conversion_counts_distinct_sessions_and_matches_events(self):
        channel = self._session(self.event_a, cdpy_sentiment_label="negative")
        self._lead(channel, self.event_a)
        self._lead(channel, self.event_a)
        self._session(self.event_a, cdpy_ai_mode="handed_off")
        self._lead(self._session(self.event_a), self.event_a, qualified=False)
        self._lead(self._session(self.event_a), self.event_b)
        self._session(self.event_b)
        self._session(self.event_b)
        result = self.report.get_metrics(event_id=self.event_a.id)
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["total"], {
            "sessions": 4, "leads": 2, "converted": 1, "rate": 25.0,
            "handed_off": 1, "negative": 1,
        })
        self.assertNotIn("PRIVATE-", str(result))
        self.assertNotIn("private45@", str(result))
        self.assertEqual(self.report.get_metrics(event_id=self.event_b.id)["total"]["rate"], 0)
        all_events = self.report.get_metrics()
        rows = {row["id"]: row for row in all_events["rows"]}
        self.assertEqual(rows[self.event_b.id]["sessions"], 2)
        self.assertEqual(all_events["total"]["rate"], round(
            100 * all_events["total"]["converted"] / all_events["total"]["sessions"], 2
        ))

    def test_empty_filters_and_local_day_boundary(self):
        data = self.report.get_metrics(event_id=self.empty.id)
        self.assertFalse(data["rows"])
        self.assertIsNone(data["total"]["rate"])
        with self.assertRaises(ValidationError):
            self.report.get_metrics("2026-06-02", "2026-06-01")
        with self.assertRaises(ValidationError):
            self.report.get_metrics("bad-date", "2026-06-01")
        with self.assertRaises(ValidationError):
            self.report.get_metrics(event_id=[self.event_a.id])
        sessions = [self._session(self.event_a) for _ in range(4)]
        self.env["discuss.channel"].flush_model(["create_date"])
        # Only fixture timestamps are moved, to bracket midnight in UTC+7.
        for channel, stamp in zip(sessions, (
            "2026-06-10 16:59:59", "2026-06-10 17:00:00",
            "2026-06-11 16:59:59", "2026-06-11 17:00:00",
        )):
            self.env.cr.execute(
                "UPDATE discuss_channel SET create_date = %s WHERE id = %s", (stamp, channel.id)
            )
        result = self.report.get_metrics("2026-06-11", "2026-06-11", self.event_a.id)
        self.assertEqual(result["total"]["sessions"], 2)

    def test_direct_rpc_and_company_isolation(self):
        for user in (self.env.ref("base.public_user"), self.portal, self.sales):
            with self.assertRaises(AccessError):
                self.report.with_user(user).get_metrics()
        other = self.env["res.company"].create({"name": "Other company 45"})
        self.empty.company_id = other
        with self.assertRaises(AccessError):
            self.report.get_metrics(event_id=self.empty.id)
        self.assertNotIn(self.empty.id, [ev["id"] for ev in self.report.get_metrics()["events"]])

    def test_manager_needs_livechat_even_as_member(self):
        manager = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Restricted manager", "login": "restricted45@example.invalid",
            "group_ids": [Command.set([self.env.ref(xmlid).id for xmlid in (
                "base.group_user", "sales_team.group_sale_manager", "event.group_event_user",
            )])],
        })
        self._session(self.event_a, livechat_operator_id=manager.partner_id.id,
                      channel_member_ids=[Command.create({"partner_id": manager.partner_id.id}),
                                          Command.create({"guest_id": self.guest.id})])
        self._session(self.event_a)
        self.assertFalse(manager.has_group("im_livechat.im_livechat_group_user"))
        with self.assertRaisesRegex(AccessError, "Live Chat"):
            self.report.with_user(manager).get_metrics(event_id=self.event_a.id)
        self.assertEqual(self.report.get_metrics(event_id=self.event_a.id)["total"]["sessions"], 2)

    def test_inclusive_period_limit(self):
        data = self.report.get_metrics("2024-01-01", "2024-12-30")
        self.assertEqual(data["date_to"], "2024-12-30")
        with self.assertRaisesRegex(ValidationError, "365"):
            self.report.get_metrics("2024-01-01", "2024-12-31")
        self.assertEqual(self.report.get_metrics(date_to="2026-06-30")["date_from"], "2026-06-01")

    def test_multiple_batches_keep_archived_and_distinct_conversions(self):
        first = self._session(self.event_a)
        self._lead(first, self.event_a)
        self._lead(first, self.event_a)
        self._session(self.event_b, cdpy_ai_mode="handed_off")
        self._lead(self._session(self.event_a), self.event_b)
        self._session(self.event_b)
        last = self._session(self.event_a, cdpy_sentiment_label="negative")
        self._lead(last, self.event_a).active = False
        with patch.object(ai_crm_dashboard, "_SESSION_BATCH_SIZE", 2):
            data = self.report.get_metrics()
        rows = {row["id"]: row for row in data["rows"]}
        self.assertEqual(rows[self.event_a.id]["sessions"], 3)
        self.assertEqual(rows[self.event_a.id]["negative"], 1)
        self.assertEqual(rows[self.event_a.id]["converted"], 2)
        self.assertEqual(rows[self.event_a.id]["leads"], 3)
        self.assertEqual(rows[self.event_b.id]["handed_off"], 1)
        self.assertEqual(rows[self.event_b.id]["converted"], 0)
