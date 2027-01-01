from types import SimpleNamespace
from odoo.tests import TransactionCase, tagged

from ..services.event_context import (
    _serialize_public_event,
    capacity_reply,
    format_deterministic_public_reply,
)


@tagged("post_install", "-at_install")
class TestTicketCapacity(TransactionCase):
    def context(self, remaining=47):
        def ticket(name, limit, available, sale=True):
            return SimpleNamespace(
                id=limit, name=name, price=100, seats_max=limit, seats_limited=bool(limit),
                seats_available=available, sale_available=sale, is_sold_out=False,
            )

        event = SimpleNamespace(
            id=1, name="Design Fair", date_begin=False, date_end=False,
            address_inline="Venue", description="", subtitle="",
            seats_limited=remaining is not None, seats_available=remaining or 0,
            event_ticket_ids=[
                ticket("Standard", 50, 48), ticket("VIP", 10, 10),
                ticket("Free", 0, 0), ticket("Closed", 5, 5, False),
            ],
        )
        return {"active_event_id": 1, "events": [_serialize_public_event(event)]}

    def test_shared_limit(self):
        ctx = self.context()
        tickets = ctx["events"][0]["tickets"]
        self.assertEqual([t["seats_available"] for t in tickets], [47, 10, 47, 0])
        text = format_deterministic_public_reply(ctx)
        self.assertNotIn("48", text)
        self.assertIn("Không mở bán", text)
        result = dict(status="success", orm_context=ctx)
        reply = capacity_reply("t muốn mua 50 vé được kh", result)
        self.assertIn("47 chỗ", reply)
        self.assertIn("không đủ 50 vé", reply)
        self.assertNotIn("48", reply)
        self.assertIsNone(capacity_reply("47 vé", result))
        self.assertIsNone(capacity_reply("50 vé", dict(result, needs_handover=True)))
        self.assertIsNone(capacity_reply("50 vé", dict(result, status="disabled")))

    def test_fallback_capacity_and_payment_with_or_without_ticket_tiers(self):
        ctx = self.context()
        event = ctx["events"][0]
        for tickets in (event["tickets"], []):
            event["tickets"] = tickets
            text = format_deterministic_public_reply(ctx)
            self.assertEqual(text.count("Còn 47 chỗ"), 1)
            self.assertIn("VNĐ / VND", text)
            self.assertIn("VietQR / PayOS", text)
            self.assertIn("Không hỗ trợ thanh toán bằng ngoại tệ", text)

    def test_sold_out(self):
        tickets = self.context(0)["events"][0]["tickets"]
        self.assertTrue(all(t["is_sold_out"] and not t["sale_available"] for t in tickets))
        self.assertEqual([t["seats_available"] for t in tickets], [0] * 4)

    def test_unlimited(self):
        ctx = self.context(None)
        self.assertEqual([t["seats_available"] for t in ctx["events"][0]["tickets"]], [48, 10, None, 0])
        self.assertIn("Không giới hạn", format_deterministic_public_reply(ctx))

    def test_bug06_unaccented_and_after_noun_and_per_ticket_limits(self):
        """BUG-06: Catch 'mua ve 100', '100 ve', ignore prices '150k', and enforce per-ticket caps when event is unlimited."""
        ctx_shared = self.context(47)
        result_shared = dict(status="success", orm_context=ctx_shared)
        reply_after = capacity_reply("mua ve 100", result_shared)
        self.assertIsNotNone(reply_after)
        self.assertIn("không đủ 100 vé", reply_after)
        reply_unaccented = capacity_reply("toi muon dat 50 ve", result_shared)
        self.assertIsNotNone(reply_unaccented)
        self.assertIn("không đủ 50 vé", reply_unaccented)
        # Prices like "mua ve 150k" must NOT be mistaken for 150 tickets.
        self.assertIsNone(capacity_reply("mua ve 150k", result_shared))

        # Event with seats_limited=False but all open tickets have finite caps (Standard 98, VIP 30).
        def limited_ticket(tid, name, max_seats, avail):
            return SimpleNamespace(
                id=tid, name=name, price=150000, seats_max=max_seats, seats_limited=True,
                seats_available=avail, sale_available=True, is_sold_out=False,
            )

        ev_per_tier = SimpleNamespace(
            id=279, name="Demo 2027", date_begin=False, date_end=False,
            address_inline="Venue", description="", subtitle="",
            seats_limited=False, seats_available=0,
            event_ticket_ids=[
                limited_ticket(1, "Vé Tiêu chuẩn", 100, 98),
                limited_ticket(2, "Vé VIP", 30, 30),
            ],
        )
        ctx_tier = {"active_event_id": 279, "events": [_serialize_public_event(ev_per_tier)]}
        res_tier = dict(status="success", orm_context=ctx_tier)
        reply_100 = capacity_reply("mua ve 100", res_tier)
        self.assertIsNotNone(reply_100)
        self.assertIn("98", reply_100)
        reply_200 = capacity_reply("mua ve 200", res_tier)
        self.assertIsNotNone(reply_200)
        self.assertIn("128", reply_200)
        self.assertIsNone(capacity_reply("mua ve 5", res_tier))
