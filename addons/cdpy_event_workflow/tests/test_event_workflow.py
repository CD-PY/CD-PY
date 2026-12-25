import psycopg2

from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install", "cdpy_event_workflow")
class TestCdpyEventWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.event_user = cls.env["res.users"].create(
            {
                "name": "BTC Event User (ODOO-29 Test)",
                "login": "cdpy_ew_event_user_test",
                "email": "ew.user@example.com",
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("event.group_event_user").id,
                        ],
                    )
                ],
            }
        )
        cls.pm_user = cls.env["res.users"].create(
            {
                "name": "PM Gate Approver (ODOO-29 Test)",
                "login": "cdpy_ew_pm_user_test",
                "email": "ew.pm@example.com",
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("event.group_event_manager").id,
                            cls.env.ref("cdpy_event_workflow.group_cdpy_gate_approver").id,
                        ],
                    )
                ],
            }
        )
        cls.venue_a = cls.env["res.partner"].create({"name": "[TEST] Hoi truong A"})
        cls.venue_b = cls.env["res.partner"].create({"name": "[TEST] Hoi truong B"})
        cls.cancel_stage = cls.env["event.event"]._get_cancel_stage()
        if not cls.cancel_stage:
            cls.cancel_stage = cls.env["event.stage"].create(
                {"name": "Cancelled", "sequence": 99, "pipe_end": True, "fold": True}
            )
        booked_ids = cls.env["event.event"]._get_booked_stage_ids()
        if booked_ids:
            cls.booked_stage = cls.env["event.stage"].browse(next(iter(booked_ids)))
        else:
            cls.booked_stage = cls.env["event.stage"].create({"name": "Booked", "sequence": 2})
        announced_ids = cls.env["event.event"]._get_announced_stage_ids()
        if announced_ids:
            cls.announced_stage = cls.env["event.stage"].browse(next(iter(announced_ids)))
        else:
            cls.announced_stage = cls.env["event.stage"].create({"name": "Announced", "sequence": 3})
        done_ids = cls.env["event.event"]._get_done_stage_ids()
        if done_ids:
            cls.done_stage = cls.env["event.stage"].browse(next(iter(done_ids)))
        else:
            cls.done_stage = cls.env["event.stage"].create(
                {"name": "Ended", "sequence": 5, "pipe_end": True, "fold": True}
            )

    def _create_sample_event(self, name="[TEST] Su kien ODOO-29", address=None, begin=None, end=None):
        return self.env["event.event"].with_user(self.event_user).create(
            {
                "name": name,
                "date_begin": begin or "2026-12-28 02:00:00",
                "date_end": end or "2026-12-28 09:00:00",
                "address_id": (address or self.venue_a).id,
            }
        )

    @staticmethod
    def _joined_chatter_bodies(event):
        return " ".join(str(body or "") for body in event.message_ids.mapped("body"))

    def test_tc_ew_01_auto_create_five_gates_and_unique_constraint(self):
        """TC-EW-01: Creating an event initializes 5 pending gates G1-G5 with UNIQUE(event_id, gate_code)."""
        event = self._create_sample_event(name="[TEST] TC-EW-01 Gates")
        gate_codes = sorted(event.cdpy_gate_ids.mapped("gate_code"))
        self.assertEqual(gate_codes, ["G1", "G2", "G3", "G4", "G5"])
        self.assertTrue(all(g.state == "pending" for g in event.cdpy_gate_ids))
        self.assertFalse(event.cdpy_current_gate)

        # Inline gate creation with pre-approved state by R4 must be blocked
        with self.assertRaises(AccessError):
            self.env["event.event"].with_user(self.event_user).create(
                {
                    "name": "[TEST] Bypass Inline Gate",
                    "date_begin": "2026-12-28 02:00:00",
                    "date_end": "2026-12-28 09:00:00",
                    "cdpy_gate_ids": [(0, 0, {"gate_code": "G3", "state": "approved"})],
                }
            )

        with mute_logger("odoo.sql_db"):
            with self.assertRaises(psycopg2.IntegrityError):
                with self.cr.savepoint():
                    self.env["cdpy.event.gate"].create(
                        {
                            "event_id": event.id,
                            "gate_code": "G1",
                            "state": "pending",
                        }
                    )

    def test_tc_ew_01b_stage_bound_sequential_gate_unlock(self):
        """Gates unlock strictly by phase (New->G1, Booked->G2/G3, Announced->G4, Ended->G5) while preserving all 5 rows for AI."""
        # Cannot create event directly in Booked / Ended stage before gates are approved
        with self.assertRaises(UserError) as err_booked_create:
            self.env["event.event"].with_user(self.event_user).create(
                {
                    "name": "[TEST] Skip New Stage",
                    "date_begin": "2026-12-28 02:00:00",
                    "date_end": "2026-12-28 09:00:00",
                    "stage_id": self.booked_stage.id,
                }
            )
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_booked_create.exception))

        event = self._create_sample_event(name="[TEST] Stage-Bound Gates")
        # DB keeps all 5 gates for AI/reporting (ODOO-30), UI visible list only shows G1 in New stage
        self.assertEqual(sorted(event.cdpy_gate_ids.mapped("gate_code")), ["G1", "G2", "G3", "G4", "G5"])
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1"])

        # Regression ODOO-30: BTC AI context still sees all 5 pending gates
        btc_ctx = event.with_user(self.event_user).build_btc_event_context()[event.id]
        self.assertEqual(btc_ctx["pending_gates"], ["G1", "G2", "G3", "G4", "G5"])

        gate_by_code = {g.gate_code: g for g in event.cdpy_gate_ids}

        # Cannot move to Booked before G1 is approved
        with self.assertRaises(UserError) as err_to_booked:
            event.with_user(self.event_user).write({"stage_id": self.booked_stage.id})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_to_booked.exception))

        # Cannot edit checklist_note or submit locked G2
        with self.assertRaises(UserError) as err_note_g2:
            gate_by_code["G2"].with_user(self.event_user).write({"checklist_note": "Truoc han"})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_note_g2.exception))

        with self.assertRaises(UserError) as err_submit_g2:
            gate_by_code["G2"].with_user(self.event_user).action_submit()
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_submit_g2.exception))

        # Approve G1 while still in New -> G2 remains locked until event moves to Booked
        gate_by_code["G1"].with_user(self.event_user).action_submit()
        gate_by_code["G1"].with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1"])
        with self.assertRaises(UserError) as err_g2_before_booked:
            gate_by_code["G2"].with_user(self.event_user).action_submit()
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_g2_before_booked.exception))

        # Move to Booked -> G2 unlocks automatically; G3 stays locked until G2 is approved
        event.with_user(self.event_user).write({"stage_id": self.booked_stage.id})
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2"])

        # Rejecting G2 keeps G2 visible for resubmission and keeps G3 locked
        gate_by_code["G2"].with_user(self.event_user).action_submit()
        gate_by_code["G2"].with_user(self.pm_user).action_reject()
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2"])

        # Resubmit & approve G2 -> G3 unlocks inside Booked; G4 stays locked
        gate_by_code["G2"].with_user(self.event_user).action_submit()
        gate_by_code["G2"].with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3"])

        # Approve G3 while in Booked -> G4 stays locked until moving to Announced
        gate_by_code["G3"].with_user(self.event_user).action_submit()
        gate_by_code["G3"].with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3"])

        # Move to Announced -> G4 unlocks; cannot move to Ended before G4 is approved
        event.with_user(self.pm_user).write({"stage_id": self.announced_stage.id})
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3", "G4"])
        with self.assertRaises(UserError) as err_to_ended:
            event.with_user(self.pm_user).write({"stage_id": self.done_stage.id})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_to_ended.exception))

        # Approve G4 and move to Ended -> G5 unlocks and can be approved
        gate_by_code["G4"].with_user(self.event_user).action_submit()
        gate_by_code["G4"].with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3", "G4"])

        event.with_user(self.pm_user).write({"stage_id": self.done_stage.id})
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3", "G4", "G5"])

        gate_by_code["G5"].with_user(self.event_user).action_submit()
        gate_by_code["G5"].with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_current_gate, "G5")

    def test_tc_ew_02_rbac_04_submit_and_block_self_approve(self):
        """TC-EW-02 / RBAC-04: event_user submits G1, self-approve/bypass fails; pm_user approves in order."""
        event = self._create_sample_event(name="[TEST] TC-EW-02 RBAC")
        gate_g1 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
        gate_g3 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G3")

        gate_g1.with_user(self.event_user).write({"checklist_note": "Hoan thanh muc tieu & ngan sach"})
        gate_g1.with_user(self.event_user).action_submit()
        self.assertEqual(gate_g1.state, "submitted")
        self.assertEqual(gate_g1.submitted_by, self.event_user)

        with self.assertRaises(AccessError):
            gate_g1.with_user(self.event_user).action_approve()
        self.assertEqual(gate_g1.state, "submitted")

        with self.assertRaises(AccessError):
            gate_g1.with_user(self.event_user).write({"state": "approved"})
        self.assertEqual(gate_g1.state, "submitted")

        with self.assertRaises(AccessError):
            gate_g1.with_user(self.event_user).write({"note": "Gia mao ghi chu duyet"})

        gate_g1.with_user(self.pm_user).action_approve()
        self.assertEqual(gate_g1.state, "approved")
        self.assertEqual(gate_g1.approver_id, self.pm_user)
        self.assertTrue(gate_g1.approved_at)
        self.assertEqual(event.cdpy_current_gate, "G1")

        # R4 cannot downgrade an already approved gate via direct write
        with self.assertRaises(AccessError):
            gate_g1.with_user(self.event_user).write({"state": "pending"})
        self.assertEqual(gate_g1.state, "approved")

        # Cannot reject an already approved gate
        with self.assertRaises(UserError):
            gate_g1.with_user(self.pm_user).action_reject()

        # Cannot skip G2 to approve G3 directly
        with self.assertRaises(UserError) as err:
            gate_g3.with_user(self.pm_user).action_approve()
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err.exception))

        # Move event to Booked after G1, then batch approve in unsorted order [G3, G2] succeeds sequentially
        event.with_user(self.event_user).write({"stage_id": self.booked_stage.id})
        gate_g2 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G2")
        (gate_g3 | gate_g2).with_user(self.pm_user).action_approve()
        self.assertEqual(event.cdpy_current_gate, "G3")

    def test_tc_ew_03_rbac_05_block_publish_without_g3(self):
        """TC-EW-03 / RBAC-05: Publishing or announcing without G3 raises CDPY_GATE_NOT_APPROVED; R4 cannot publish."""
        event = self._create_sample_event(name="[TEST] TC-EW-03 Publish Gate")

        # Regression: normal edits work while G3 is pending
        event.with_user(self.event_user).write({"name": "[TEST] TC-EW-03 Updated"})
        self.assertEqual(event.name, "[TEST] TC-EW-03 Updated")

        with self.assertRaises(UserError) as err:
            event.with_user(self.pm_user).write({"website_published": True})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err.exception))
        self.assertFalse(event.website_published)

        # Truthy integer 1 must NOT bypass the G3 check
        with self.assertRaises(UserError) as err_int:
            event.with_user(self.pm_user).write({"is_published": 1})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_int.exception))

        # Moving to Announced stage without G3 must be blocked
        with self.assertRaises(UserError) as err_stage:
            event.with_user(self.pm_user).write({"stage_id": self.announced_stage.id})
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err_stage.exception))

        gate_g1 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
        gate_g1.with_user(self.event_user).action_submit()
        gate_g1.with_user(self.pm_user).action_approve()
        event.with_user(self.event_user).write({"stage_id": self.booked_stage.id})

        for code in ("G2", "G3"):
            gate = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == code)
            gate.with_user(self.event_user).action_submit()
            gate.with_user(self.pm_user).action_approve()

        self.assertEqual(event.cdpy_current_gate, "G3")

        # R4 is forbidden from publishing even after G3 is approved (rbac-security.md §3.1)
        with self.assertRaises(AccessError):
            event.with_user(self.event_user).write({"website_published": True})
        self.assertFalse(event.website_published)

        # PM / Approver can publish after G3 is approved
        event.with_user(self.pm_user).write({"website_published": True})
        self.assertTrue(event.website_published)

    def test_tc_ew_04_cancel_requires_reason_and_wizard_logs_chatter(self):
        """TC-EW-04: Cancel requires reason & approver; wizard cancels, unpublishes, logs Chatter; copy resets note."""
        event = self._create_sample_event(name="[TEST] TC-EW-04 Cancel")

        with self.assertRaises(UserError):
            event.with_user(self.pm_user).write({"stage_id": self.cancel_stage.id})

        with self.assertRaises(AccessError):
            event.with_user(self.event_user).write(
                {"stage_id": self.cancel_stage.id, "cdpy_cancel_reason": "Tu y huy"}
            )

        with self.assertRaises(AccessError):
            event.with_user(self.event_user).action_open_cancel_wizard()

        # Approve G1 -> move Booked -> approve G2-G3 and publish first, then cancel via wizard
        gate_g1 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
        gate_g1.with_user(self.pm_user).action_approve()
        event.with_user(self.pm_user).write({"stage_id": self.booked_stage.id})
        for code in ("G2", "G3"):
            gate = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == code)
            gate.with_user(self.pm_user).action_approve()
        event.with_user(self.pm_user).write({"website_published": True})

        wizard = (
            self.env["cdpy.event.cancel.wizard"]
            .with_user(self.pm_user)
            .create(
                {
                    "event_id": event.id,
                    "cancel_reason": "Thay doi ke hoach tai tro tu don vi dong hanh",
                }
            )
        )
        wizard.action_confirm_cancel()
        self.assertEqual(event.stage_id, self.cancel_stage)
        self.assertEqual(
            event.cdpy_cancel_reason,
            "Thay doi ke hoach tai tro tu don vi dong hanh",
        )
        self.assertFalse(event.website_published)
        self.assertIn(
            "Thay doi ke hoach tai tro tu don vi dong hanh",
            self._joined_chatter_bodies(event),
        )

        # Cannot re-publish a cancelled event even though G3 was approved
        with self.assertRaises(UserError):
            event.with_user(self.pm_user).write({"website_published": True})

        # Cancelled event keeps approved G1-G3 visible for audit but locks & blocks G4/G5
        self.assertEqual(event.cdpy_visible_gate_ids.mapped("gate_code"), ["G1", "G2", "G3"])
        gate_g4 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G4")
        with self.assertRaises(UserError):
            gate_g4.with_user(self.event_user).action_submit()
        with self.assertRaises(UserError):
            gate_g4.with_user(self.pm_user).action_approve()

        # Duplicating a cancelled event does not copy cancel reason
        copied = event.with_user(self.event_user).copy({"stage_id": False})
        self.assertFalse(copied.cdpy_cancel_reason)
        self.assertFalse(copied.cdpy_schedule_conflict_note)

    def test_tc_ew_05_schedule_conflict_detection_and_isolation(self):
        """TC-EW-05: Overlapping events at same address record conflict note; other venues remain isolated."""
        event_1 = self._create_sample_event(
            name="[TEST] Hoi thao Sang",
            address=self.venue_a,
            begin="2026-12-29 01:00:00",
            end="2026-12-29 05:00:00",
        )
        event_2 = self._create_sample_event(
            name="[TEST] Hoi thao Trung Gio",
            address=self.venue_a,
            begin="2026-12-29 03:00:00",
            end="2026-12-29 07:00:00",
        )
        event_3 = self._create_sample_event(
            name="[TEST] Hoi thao Khac Dia Diem",
            address=self.venue_b,
            begin="2026-12-29 02:00:00",
            end="2026-12-29 06:00:00",
        )

        (event_1 | event_2 | event_3).with_user(self.event_user).action_check_schedule_conflict()

        self.assertTrue(event_1.cdpy_schedule_conflict_note)
        self.assertIn("[TEST] Hoi thao Trung Gio", event_1.cdpy_schedule_conflict_note)
        self.assertNotIn("[TEST] Hoi thao Khac Dia Diem", event_1.cdpy_schedule_conflict_note)

        self.assertTrue(event_2.cdpy_schedule_conflict_note)
        self.assertIn("[TEST] Hoi thao Sang", event_2.cdpy_schedule_conflict_note)
        self.assertFalse(event_3.cdpy_schedule_conflict_note)

    def test_tc_ew_06_rbac_06_incident_creation_and_block_unlink(self):
        """TC-EW-06 / RBAC-06: Incident logs to Chatter; unlink() on incident and parent event is blocked."""
        event = self._create_sample_event(name="[TEST] TC-EW-06 Incident")
        incident = (
            self.env["cdpy.event.incident"]
            .with_user(self.event_user)
            .create(
                {
                    "event_id": event.id,
                    "title": "Mat ket noi may quet QR cong chinh",
                    "severity": "critical",
                    "description": "Mang Wi-Fi khu vuc check-in bi gian doan 5 phut.",
                }
            )
        )
        self.assertEqual(incident.reported_by, self.event_user)
        self.assertEqual(incident.state, "open")
        self.assertIn(
            "Mat ket noi may quet QR cong chinh",
            self._joined_chatter_bodies(event),
        )

        with self.assertRaises(AccessError):
            incident.with_user(self.pm_user).unlink()
        self.assertTrue(incident.exists())

        with self.assertRaises(UserError):
            incident.sudo().unlink()
        self.assertTrue(incident.exists())

        # Deleting parent event with incidents must also be blocked to preserve audit trail
        with self.assertRaises(UserError):
            event.with_user(self.pm_user).unlink()
        self.assertTrue(incident.exists())

    def test_install_mode_requires_superuser_for_demo_data(self):
        """PR #26 review fix: install_mode allows su XML demo loading while blocking non-su spoofing."""
        vals = {
            "name": "[TEST] Demo XML Event",
            "date_begin": "2026-12-29 02:00:00",
            "date_end": "2026-12-29 09:00:00",
            "address_id": self.venue_a.id,
            "website_published": True,
        }
        with self.assertRaises(AccessError):
            self.env["event.event"].with_user(self.event_user).with_context(install_mode=True).create(vals)

        with self.assertRaises(UserError) as err:
            self.env["event.event"].with_user(self.pm_user).with_context(install_mode=True).create(vals)
        self.assertIn("CDPY_GATE_NOT_APPROVED", str(err.exception))

        demo_event = self.env["event.event"].sudo().with_context(install_mode=True).create(vals)
        self.assertTrue(demo_event.website_published)
        self.assertEqual(sorted(demo_event.cdpy_gate_ids.mapped("gate_code")), ["G1", "G2", "G3", "G4", "G5"])

    def test_tc_ew_07_reopen_approved_gate_cascades_and_unpublishes(self):
        """Gate Approver can undo approval; cascades subsequent gates to pending and unpublishes if <= G3."""
        event = self._create_sample_event(name="[TEST] Reopen Gate Event")
        g1 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G1")
        g2 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G2")
        g3 = event.cdpy_gate_ids.filtered(lambda g: g.gate_code == "G3")

        g1.with_user(self.event_user).action_submit()
        g1.with_user(self.pm_user).action_approve()
        booked_ids = event._get_booked_stage_ids()
        if booked_ids:
            event.with_user(self.event_user).write({"stage_id": min(booked_ids)})
        g2.with_user(self.event_user).action_submit()
        g2.with_user(self.pm_user).action_approve()
        g3.with_user(self.event_user).action_submit()
        g3.with_user(self.pm_user).action_approve()
        event.with_user(self.pm_user).write({"website_published": True})
        self.assertTrue(event.website_published)

        # Normal event_user cannot reopen an approved gate
        with self.assertRaises(AccessError):
            g2.with_user(self.event_user).action_reopen()

        # Gate Approver reopens G2 -> cascades G2 & G3 back to pending and unpublishes website_published
        g2.with_user(self.pm_user).action_reopen()
        self.assertEqual(g1.state, "approved")
        self.assertEqual(g2.state, "pending")
        self.assertEqual(g3.state, "pending")
        self.assertEqual(event.cdpy_current_gate, "G1")
        self.assertFalse(event.website_published)
        self.assertIn("hoàn tác phê duyệt", self._joined_chatter_bodies(event))
