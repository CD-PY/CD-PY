"""Regression tests ensuring paid /event tickets cannot bypass PayOS via native website_event routes."""
import json
import re
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestPaidEventRegisterGuard(HttpCase):

    def _create_published_event(self, name, price):
        now = fields.Datetime.now()
        admin = self.env.ref("base.user_admin")
        ev = self.env["event.event"].with_user(admin).create({
            "name": name,
            "date_begin": now + timedelta(days=10),
            "date_end": now + timedelta(days=10, hours=3),
            "seats_limited": True,
            "seats_max": 50,
        })
        ticket_vals = {
            "event_id": ev.id,
            "name": "Vé Có Phí" if price > 0 else "Vé Miễn Phí",
            "seats_max": 20,
        }
        if "price" in self.env["event.event.ticket"]._fields:
            ticket_vals["price"] = price
        ticket = self.env["event.event.ticket"].with_user(admin).create(ticket_vals)
        if "cdpy.event.gate" in self.env:
            gates = self.env["cdpy.event.gate"].with_user(admin).search([
                ("event_id", "=", ev.id),
                ("gate_code", "in", ("G1", "G2", "G3")),
            ])
            gates_by_code = {g.gate_code: g for g in gates}
            booked_stage = (
                self.env["event.event"]._get_stage_by_rank(1)
                if hasattr(self.env["event.event"], "_get_stage_by_rank")
                else self.env["event.stage"]
            )
            for code in ("G1", "G2", "G3"):
                gate = gates_by_code.get(code)
                if gate and gate.state != "approved":
                    if gate.state in ("pending", "rejected"):
                        gate.action_submit()
                    gate.action_approve()
                if code == "G1" and booked_stage and ev.stage_id != booked_stage:
                    ev.with_user(admin).write({"stage_id": booked_stage.id})
        ev.with_user(admin).write({"website_published": True})
        return ev, ticket

    def _fetch_csrf_token(self, url):
        resp = self.url_open(url)
        self.assertEqual(resp.status_code, 200)
        match = re.search(r'csrf_token["\']?\s*[:=]\s*["\']([^"\']+)', resp.text)
        if not match:
            match = re.search(r'name="csrf_token"\s+value="([^"]+)"', resp.text)
        self.assertTrue(match, "Could not locate CSRF token on /event register page")
        return match.group(1)

    def test_01_block_unpaid_direct_registration_on_paid_event(self):
        """Paid tickets MUST be blocked on /registration/new and /registration/confirm (zero free bypass)."""
        ev, ticket = self._create_published_event("CDPY Paid Guard Event", price=150000.0)
        reg_url = f"/event/{ev.id}/register"
        csrf = self._fetch_csrf_token(reg_url)

        # 1. Direct JSON-RPC POST to /registration/new must NOT return attendee registration form
        new_resp = self.url_open(
            f"/event/{ev.id}/registration/new",
            data=json.dumps({
                "jsonrpc": "2.0",
                "method": "call",
                "params": {f"nb_register-{ticket.id}": 1},
                "id": 1,
            }),
            headers={"Content-Type": "application/json"},
        )
        self.assertNotIn("attendee_registration", new_resp.text)

        # 2. Direct HTTP POST to /registration/confirm must redirect with error code and create 0 registrations
        before_count = self.env["event.registration"].sudo().search_count([("event_id", "=", ev.id)])
        confirm_resp = self.url_open(
            f"/event/{ev.id}/registration/confirm",
            data={
                "csrf_token": csrf,
                "1-name": "Bypass Tester",
                "1-email": "bypass.test@example.invalid",
                "1-phone": "0909000111",
                "1-event_ticket_id": str(ticket.id),
            },
            allow_redirects=False,
        )
        self.assertIn(confirm_resp.status_code, (302, 303))
        self.assertIn("paid_ticket_requires_payos", confirm_resp.headers.get("Location", ""))
        after_count = self.env["event.registration"].sudo().search_count([("event_id", "=", ev.id)])
        self.assertEqual(after_count, before_count, "Paid event registration bypass MUST create 0 registrations")

    def test_02_allow_free_event_direct_registration(self):
        """Genuinely free (0 VND) tickets still pass through native website_event registration."""
        ev, ticket = self._create_published_event("CDPY Free Event Check", price=0.0)
        reg_url = f"/event/{ev.id}/register"
        csrf = self._fetch_csrf_token(reg_url)

        confirm_resp = self.url_open(
            f"/event/{ev.id}/registration/confirm",
            data={
                "csrf_token": csrf,
                "1-name": "Free Attendee",
                "1-email": "free.attendee@example.invalid",
                "1-phone": "0909000222",
                "1-event_ticket_id": str(ticket.id),
            },
            allow_redirects=False,
        )
        self.assertIn(confirm_resp.status_code, (302, 303))
        self.assertIn("/registration/success", confirm_resp.headers.get("Location", ""))
        created = self.env["event.registration"].sudo().search([("event_id", "=", ev.id)])
        self.assertEqual(len(created), 1)
