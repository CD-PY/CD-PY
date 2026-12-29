from unittest.mock import patch
from uuid import uuid4

from lxml import etree

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


# Create test users only after optional addons have extended the registry.
@tagged("post_install", "-at_install")
class TestCoreAIAcceptanceUI(TransactionCase):
    def test_settings_presence_only(self):
        admin = self.env.ref("base.user_admin")
        settings = self.env["res.config.settings"].with_user(admin)
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("cdpy_core_ai.ai_api_key", "synthetic-key-never-rendered")
        for value, expected in (
            ("", True), ("change-me-in-local-env", False), ("synthetic-env-key", True),
        ):
            with patch.dict("os.environ", {"AI_API_KEY": value}):
                self.assertIs(settings.new().cdpy_ai_key_configured, expected)
        params.set_param("cdpy_core_ai.ai_api_key", False)
        with patch.dict("os.environ", {"AI_API_KEY": ""}):
            self.assertFalse(settings.new().cdpy_ai_key_configured)
        view = settings.get_view(view_id=self.env.ref("base.res_config_settings_view_form").id)
        arch = etree.fromstring(view["arch"])
        self.assertTrue(arch.xpath("//app[@name='cdpy_core_ai']//field[@name='cdpy_ai_key_configured']"))
        self.assertNotIn("synthetic-key-never-rendered", view["arch"])
        self.assertNotIn("synthetic-env-key", view["arch"])

    def test_log_views_and_permissions(self):
        admin = self.env.ref("base.user_admin")
        ai_group = self.env.ref("cdpy_core_ai.group_cdpy_ai_admin")
        users = self.env["res.users"].with_context(no_reset_password=True)
        ai_admin = users.create({
            "login": uuid4().hex, "name": "Synthetic AI Admin", "group_ids": [(6, 0, ai_group.ids)],
        })
        internal = users.create({
            "login": uuid4().hex, "name": "Synthetic Internal User",
            "group_ids": [(6, 0, self.env.ref("base.group_user").ids)],
        })
        log = self.env["cdpy.ai.log"].sudo().create({
            "correlation_id": uuid4().hex, "feature_module": "ai_livechat",
            "status": "api_error", "error_summary": "CDPY_AI_AUTH_ERROR",
        })
        for user in (admin, ai_admin):
            row = log.with_user(user)
            self.assertEqual(row.read(["error_summary"])[0]["error_summary"], "CDPY_AI_AUTH_ERROR")
            with self.assertRaises(AccessError):
                row.write({"error_summary": "changed"})
            with self.assertRaises(UserError):
                row.unlink()
            for kind in ("list", "form", "search"):
                view = row.get_view(
                    view_id=self.env.ref(f"cdpy_core_ai.view_cdpy_ai_log_{kind}").id, view_type=kind,
                )
                arch = etree.fromstring(view["arch"])
                self.assertFalse(arch.xpath("//field[@name='actor_user_id']"))
                if kind != "search":
                    self.assertEqual([arch.get(flag) for flag in ("create", "edit", "delete")], ["0"] * 3)
        with self.assertRaises(AccessError):
            log.with_user(internal).read(["status"])
        self.assertTrue(log.exists())
