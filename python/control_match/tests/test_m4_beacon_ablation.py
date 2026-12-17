"""Boundary and frozen-record regression tests for the offline M4 ablation."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from python.control_match import m4_beacon_ablation as ab


class M4AblationTests(unittest.TestCase):
    def test_candidate_gap_and_update_rejection(self):
        cfg = ab.l2.EngineConfig(side="ble", run_id=1, sample_rate=4000000,
                                 target_ids=frozenset([1]))
        reg = dict(period_ms=500, probes={4}, candidate_min_interval_ms=600,
                   candidates={"ble": {0, 1, 30, 61}})
        clock = ab.GapClock(cfg, reg, candidate_s=15, stale_s=10)
        for slot, status, size in [(0, "candidate_accumulating", 1),
                                   (1, "candidate_interval_not_due", 1),
                                   (4, "probe_held_out", 1),
                                   (30, "candidate_accumulating", 2),
                                   (61, "candidate_accumulating", 1)]:
            start = slot * 2000000
            clock.advance(start + 8000)
            self.assertEqual(clock.observe(slot, slot * 500, start), status)
            self.assertEqual(len(clock.candidate.points), size)
        self.assertFalse(clock.points)

    def test_committed_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "replay"
            ab.experiment(out)
            with self.assertRaises(ValueError):
                ab.experiment(out)
            meta = ab.read_json(out / "inputs.json")
            self.assertEqual(meta["baseline_tasks_checked"], 96)
            self.assertTrue(all(all(d.values()) for d in meta["beacon_decisions_unchanged_at_15s"].values()))
            with (out / "summary.csv").open() as f:
                pooled = {(r["source"], r["arm"], r["scope"]): r for r in csv.DictReader(f)
                          if r["block"] == "all"}
            for (source, arm, scope), row in pooled.items():
                n = int(row["n"])
                self.assertEqual(n, {"idle": 45, "full": 48, "early": 18, "late": 27}[scope])
                self.assertEqual(sum(int(row[k]) for k in ab.STATUSES), n)
                if scope == "idle":
                    expected = {"B4": dict(A=(44, 1), B=(0, 0), C=(5, 0), D=(26, 1)),
                                "silent": dict(B=(0, 0), C=(0, 5), D=(0, 23))}
                    self.assertEqual((int(row["usable"]), int(row["unknown_truth"])), expected[source][arm])
                    self.assertEqual(row["over_tolerance"], "0")
            with (out / "tasks.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 21 * 16)
            for row in rows:
                cid = int(row["command_id"])
                if row["source"] == "B4" and row["arm"] == "D":
                    self.assertEqual(row["status"] == "rejected", cid < 8)
                for side in ab.SIDES:
                    data = json.loads(row[side])
                    if row["source"] == "silent":
                        self.assertIsNone(data["truth_sample"])
                    d = data["decision"]
                    for slot in d["training_slots"]:
                        self.assertNotEqual(slot % 24, 16)
                        self.assertLess(slot, d["slot"])
                        if row["arm"] != "A":
                            self.assertIn(slot % 24, (10, 11))
            self.assertIs(ab.l2.ObservationClock, ab.ObservationClock)
