"""Reference vectors and boundary cases shared by the thesis tools."""
import unittest

from python.control_match.compact import uc1_record
from python.control_match.thesis_config import ConfigError, generate


class ThesisConfigTests(unittest.TestCase):
    def test_m2_common_payload_and_aux_units(self):
        records = set()
        for mode, cost in [("pure", 1088), ("carried", 1440), ("JC", 1648)]:
            cfg = generate(3013, mode=mode)
            self.assertEqual(cfg["cost_per_attempt_us"], cost)
            records.add(cfg["slots"][10]["ieee_record_hex"])
        self.assertEqual(len(records), 1)
        cfg = generate(3013, mode="carried", aux_offset_us=30000, period_ms=50)
        self.assertEqual(cfg["layout"]["secondary_payload_bytes"], 153)
        self.assertEqual(cfg["layout"]["manufacturer_ad_length"], 139)
        self.assertEqual(cfg["layout"]["mapped_offset"], 17)
        self.assertEqual(cfg["auxptr"], {"unit_us": 30, "count": 1000})
        self.assertEqual(len(cfg["board_command"].split()) - 1, 16)

    def test_signal_grid_and_absolute_deadlines(self):
        cfg = generate(3013, profile="sparse", tasks=1, value=2,
                       beacon_start_slot=2, beacon_interval_slots=4, run_budget_us=9000)
        self.assertEqual(cfg["beacon_skipped"], 1)
        self.assertEqual([r["slot"] for r in cfg["slots"] if r["kind"] == "beacon"], [2, 6, 14])
        self.assertEqual(cfg["planned_waveform_us"], 5 * 1648)
        records = [uc1_record(bytes.fromhex(row["ieee_record_hex"]), "zigbee", cfg["layout"],
                              verify_test_fill=True) for row in cfg["slots"] if row["kind"] != "silent"]
        commands = [record for record in records if record["command_id"]]
        self.assertEqual(len(commands), 2)
        self.assertEqual({r["valid_until_ms"] for r in commands}, {7500})
        self.assertEqual({r["execute_at_ms"] for r in commands}, {8000})
        self.assertTrue(all(r["valid_until_ms"] == 0 for r in records if not r["command_id"]))

    def test_boundary_and_rejection_codes(self):
        self.assertEqual(generate(3013, task_spacing_slots=1)["k"], 1)
        for code, kwargs in [
            ("overlap", {"task_spacing_slots": 1, "value": 2}),
            ("ve_offsets", {"valid_slots": 0, "value": 2}),
            ("slot_capacity", {"tasks": 170}),
            ("duration", {"tasks": 169, "period_ms": 600}),
            ("slot_guard", {"period_ms": 300}),
            ("aux_offset", {"aux_offset_us": 30001}),
            ("run_budget", {"run_budget_us": 1000}),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(ConfigError, f"^{code}:"):
                generate(3013, **kwargs)
