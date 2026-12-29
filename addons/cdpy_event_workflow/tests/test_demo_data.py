"""ODOO-32: verify the installed demo dataset through the ORM."""
import os

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "cdpy_event_workflow")
class TestCdpyDemoData(TransactionCase):
    def test_demo_dataset(self):
        ids = ("qa_event_public", "qa_event_draft", "qa_ticket_available",
               "qa_ticket_full", "qa_registration_standard", "qa_registration_vip",
               "qa_incident")
        records = [
            self.env.ref("cdpy_event_workflow." + xml_id, raise_if_not_found=False)
            for xml_id in ids
        ]
        demo_module = self.env["ir.module.module"].search([("name", "=", "cdpy_event_workflow")])
        expected = os.getenv("CDPY_EXPECT_DEMO")
        if expected in {"0", "1"}:
            self.assertEqual(bool(demo_module.demo), expected == "1", "Unexpected demo loading mode")
        if not demo_module.demo:
            self.assertFalse(any(records), "Demo XML IDs should not be installed without demo data")
            return
        self.assertTrue(all(records), "Incomplete demo installation")
        public, draft, available, full, reg_standard, reg_vip, incident = records
        self.assertTrue(public.website_published)
        self.assertFalse(draft.website_published)
        self.assertEqual(set(public.cdpy_gate_ids.mapped("gate_code")), {"G1", "G2", "G3", "G4", "G5"})
        self.assertEqual(set(public.cdpy_gate_ids.filtered(lambda g: g.state == "approved").mapped("gate_code")),
                         {"G1", "G2", "G3"})
        self.assertTrue(all(g.state == "pending" for g in draft.cdpy_gate_ids))
        self.assertEqual(available.seats_available, 4)
        self.assertEqual(full.seats_available, 0)
        self.assertTrue(full.is_sold_out)
        self.assertEqual(reg_standard.event_ticket_id, available)
        self.assertEqual(reg_vip.event_ticket_id, full)
        self.assertEqual(incident.event_id, public)
        self.assertTrue(public.name.startswith("[DEMO]"))
