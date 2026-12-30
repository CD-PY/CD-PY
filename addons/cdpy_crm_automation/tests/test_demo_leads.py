"""ODOO-32 only: verify standard demo lead records, not FR-06/08."""
import os

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_crm_automation")
class TestDemoLeads(TransactionCase):
    def test_demo_leads(self):
        records = [
            self.env.ref("cdpy_crm_automation." + xml_id, raise_if_not_found=False)
            for xml_id in ("qa_lead_group", "qa_lead_sponsor")
        ]
        module = self.env["ir.module.module"].search([("name", "=", "cdpy_crm_automation")])
        expected = os.getenv("CDPY_EXPECT_DEMO")
        if expected in {"0", "1"}:
            self.assertEqual(bool(module.demo), expected == "1", "Unexpected demo loading mode")
        if not module.demo:
            self.assertFalse(any(records))
            return
        self.assertTrue(all(records), "CRM demo data incomplete")
        self.assertEqual(len({r.id for r in records}), 2)
        for record in records:
            self.assertEqual(record.type, "lead")
            self.assertTrue(record.name.startswith("[DEMO]"))
            self.assertTrue(record.email_from.endswith("@example.invalid"))
