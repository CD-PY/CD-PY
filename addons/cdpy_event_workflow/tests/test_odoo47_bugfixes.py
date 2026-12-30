import base64
from datetime import datetime

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..services.g1_file_parser import build_g1_template


@tagged("post_install", "-at_install", "cdpy_event_workflow", "odoo_47")
class TestOdoo47Bugfixes(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_event_user = cls.env.ref("event.group_event_user")
        cls.group_approver = cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver")

        cls.btc_user = cls.env["res.users"].create(
            {
                "name": "BTC User ODOO47",
                "login": "btc_user_odoo47",
                "email": "btc_user_odoo47@example.com",
                "tz": "Asia/Ho_Chi_Minh",
                "group_ids": [(6, 0, [cls.group_user.id, cls.group_event_user.id])],
            }
        )
        cls.approver_user = cls.env["res.users"].create(
            {
                "name": "Approver ODOO47",
                "login": "approver_odoo47",
                "email": "approver_odoo47@example.com",
                "tz": "Asia/Ho_Chi_Minh",
                "group_ids": [
                    (6, 0, [cls.group_user.id, cls.group_event_user.id, cls.group_approver.id])
                ],
            }
        )

    def test_01_timezone_conversion_and_google_maps_and_no_multi_slots(self):
        """ODOO-47 #3, #4, #5: local VN time stored as UTC (no +7h drift), partner street/city filled, is_multi_slots=False."""
        admin_user = self.env.ref("base.user_admin")
        admin_user.tz = "Asia/Ho_Chi_Minh"
        Session = self.env["cdpy.btc.chat.session"].with_user(admin_user)
        created = Session.api_create_session("Test TZ & Maps")
        session = Session.browse(created["id"])

        docx_bytes, filename, _ = build_g1_template("docx")
        res = session.api_import_g1_file(filename, base64.b64encode(docx_bytes).decode("ascii"))

        # Local VN 20/11/2027 08:30 -> UTC 2027-11-20 01:30:00 (NO +7h drift!)
        self.assertEqual(session.proposed_date_begin, datetime(2027, 11, 20, 1, 30, 0))
        self.assertEqual(session.proposed_date_end, datetime(2027, 11, 20, 10, 0, 0))
        self.assertEqual(res["g1_draft"]["date_begin"], "20/11/2027 08:30")
        self.assertEqual(res["g1_draft"]["date_end"], "20/11/2027 17:00")

        session.api_confirm_create_event_g1()
        event = session.event_id
        self.assertTrue(event)
        self.assertEqual(event.date_tz, "Asia/Ho_Chi_Minh")
        if "is_multi_slots" in event._fields:
            self.assertFalse(event.is_multi_slots)

        # Partner street & city populated -> Google Maps link is NOT empty q=%2C++%2C+
        self.assertTrue(event.address_id)
        self.assertTrue(event.address_id.street)
        self.assertEqual(event.address_id.city, "TP.HCM")
        map_url = event.google_map_link()
        self.assertNotIn("q=%2C++%2C+", map_url)
        self.assertIn("TP.HCM", map_url)

    def test_02_block_duplicate_active_event_creation(self):
        """ODOO-47 #2: block creating a duplicate active event with same name & start time."""
        admin_user = self.env.ref("base.user_admin")
        admin_user.tz = "Asia/Ho_Chi_Minh"
        Session = self.env["cdpy.btc.chat.session"].with_user(admin_user)
        xlsx_bytes, filename, _ = build_g1_template("xlsx")
        b64 = base64.b64encode(xlsx_bytes).decode("ascii")

        s1 = Session.browse(Session.api_create_session("Dup 1")["id"])
        s1.api_import_g1_file(filename, b64)
        s1.api_confirm_create_event_g1()
        self.assertTrue(s1.event_id)

        s2 = Session.browse(Session.api_create_session("Dup 2")["id"])
        s2.api_import_g1_file(filename, b64)
        with self.assertRaises(UserError) as err:
            s2.api_confirm_create_event_g1()
        self.assertIn("trùng lặp", str(err.exception))
        self.assertFalse(s2.event_id)

    def test_03_explicit_publish_toggle_after_g3_preserves_br04(self):
        """ODOO-47 #1 (Option A): G3 approval keeps BR-04 (not auto-published), unlocks 1-click publish for Approver."""
        admin_user = self.env.ref("base.user_admin")
        admin_user.tz = "Asia/Ho_Chi_Minh"
        Session = self.env["cdpy.btc.chat.session"].with_user(admin_user)
        md_bytes, filename, _ = build_g1_template("md")
        s = Session.browse(Session.api_create_session("Publish Flow")["id"])
        s.api_import_g1_file(filename, base64.b64encode(md_bytes).decode("ascii"))
        res = s.api_confirm_create_event_g1()

        # Before G3 approved: cannot publish
        self.assertFalse(res["can_publish_event"])
        with self.assertRaises(UserError):
            s.with_user(self.approver_user).api_toggle_publish_event(True)

        # Approve G1 -> G2 -> G3
        g1 = next(g for g in res["gates"] if g["gate_code"] == "G1")
        res = s.with_user(self.approver_user).api_gate_action(g1["id"], "approve")
        g2 = next(g for g in res["gates"] if g["gate_code"] == "G2")
        res = s.with_user(self.approver_user).api_gate_action(g2["id"], "approve")
        g3 = next(g for g in res["gates"] if g["gate_code"] == "G3")
        res = s.with_user(self.approver_user).api_gate_action(g3["id"], "approve")

        # BR-04: still Unpublished after G3 approval, but can_publish_event is now True for Approver
        self.assertFalse(res["event"]["is_published"])
        self.assertTrue(res["can_publish_event"])

        # Normal BTC user still blocked by RBAC-05
        with self.assertRaises(AccessError):
            s.with_user(self.btc_user).api_toggle_publish_event(True)

        # Approver clicks 1-click Publish -> Published!
        res_pub = s.with_user(self.approver_user).api_toggle_publish_event(True)
        self.assertTrue(res_pub["event"]["is_published"])
        self.assertTrue(s.event_id.is_published)

    def test_04_quick_prompt_g1_does_not_auto_create_and_shows_local_time(self):
        """Lead review: 5/5 chat quick prompt respects BR-04 (no auto-create) and displays 09:00 local (not 02:00 UTC)."""
        admin_user = self.env.ref("base.user_admin")
        admin_user.tz = "Asia/Ho_Chi_Minh"
        Session = self.env["cdpy.btc.chat.session"].with_user(admin_user)
        s = Session.browse(Session.api_create_session("Quick Prompt BR-04 & TZ")["id"])

        res = s.api_send_message(
            "Tạo sự kiện Workshop QuickPrompt 2027 ngày 25/12/2027 lúc 09h tại Hội trường A, "
            "200 người, mô tả: Kiểm thử BR-04 và múi giờ 09:00"
        )
        # BR-04: MUST NOT auto-create event.event when sending 5/5 via chat/quick prompt!
        self.assertFalse(res["event"])
        self.assertFalse(s.event_id)
        self.assertTrue(res["g1_draft"]["ready_to_create"])
        self.assertEqual(res["g1_draft"]["date_begin"], "25/12/2027 09:00")
        # Bot reply MUST display local 09:00 (NOT UTC 02:00)
        reply_draft = res["messages"][-1]["body"]
        self.assertIn("25/12/2027 09:00", reply_draft)
        self.assertNotIn("02:00", reply_draft)

        # After explicit confirmation button, confirmation message MUST also show local 09:00 (NOT 02:00 UTC)
        res_confirm = s.api_confirm_create_event_g1()
        self.assertTrue(res_confirm["event"])
        reply_confirm = res_confirm["messages"][-1]["body"]
        self.assertIn("25/12/2027 09:00", reply_confirm)
        self.assertNotIn("02:00", reply_confirm)

