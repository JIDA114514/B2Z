"""P4 reference checks from sample coordinates through cost and policy summaries."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from python.control_match import thesis_analysis as analysis
from python.control_match import thesis_l1 as l1
from python.control_match import thesis_l2 as l2
from python.control_match.tests.test_thesis_run import make_log
from python.control_match.thesis_config import generate


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def write_run(path, cfg, missed=(), partial_slot=None):
    path.mkdir()
    write_json(path / "manifest.json", cfg)
    (path / "decode").mkdir()
    rate = cfg["acquisition"]["sample_rate"]
    attempts = []
    bursts = []
    submitted = 0
    active = 0
    for row in cfg["slots"]:
        slot = row["slot"]
        used = row["kind"] != "silent"
        if used:
            active += 1
            anchor = int((500 + slot * cfg["board"]["period_ms"]) * rate / 1000)
            sides = {"ieee": None}
            if cfg["layout"]["ble_application"]:
                sides["ble"] = None
            if slot not in missed:
                for side in sides:
                    start = anchor + (400 * rate // 1000000 if side == "ieee" and cfg["mode"] == "JC" else 0)
                    sides[side] = dict(sample_start=start, available_sample=start + 400, packet_no=slot)
            attempts.append({key: row[key] for key in ("slot", "kind", "command_id", "attempt")} |
                            {"observations": sides})
        for k, burst in enumerate(cfg["burst_table"]):
            sent = used and (slot != partial_slot or k == 0)
            air = burst["air_us"] if used else 0
            submitted += air if sent else 0
            bursts.append(f"UC1_BURST run_id={cfg['board']['run_id']} slot={slot} kind={burst['kind']} "
                          f"generated={int(used)} attempted={int(sent)} started={int(sent)} "
                          f"completed={int(sent)} timeout=0 air_us={air} pad_us=10 "
                          "prepared_us=0 submit_before_us=0 finish_us=0")
    data = dict(manifest_sha256=cfg["sha256"], sample_rate=rate, attempts=attempts)
    write_json(path / "decode/observations.json", data)
    (path / "raw").mkdir()
    write_json(path / "raw/capture.json", dict(
        manifest_sha256=cfg["sha256"], sample_rate=rate, error=None,
        all_devices_ready=True, sides={"ieee": {"bytes": cfg["acquisition"]["samples_per_device"] * 2,
                                                "returncode": 0}}))
    failed = int(partial_slot is not None)
    log = make_log(cfg).replace("state=complete", "state=complete deadline_miss=0 retune_failure=0").replace("budget_enabled=0", f"budget_enabled={int(bool(cfg['board']['run_budget_us']))}")
    if cfg["board"]["run_budget_us"]:
        seconds, micros = divmod(cfg["board"]["run_budget_us"], 1000000)
        unused_s, unused_us = divmod(cfg["unused_run_budget_us"], 1000000)
        log += (f"THESIS_BUDGET run_id={cfg['board']['run_id']} budget_s={seconds} budget_subsecond_us={micros} "
                f"unused_s={unused_s} unused_subsecond_us={unused_us}\n")
    log = log.replace(f"planned_active_slots={active}\n",
                      f"planned_active_slots={active} processed={active} completed={active-failed} "
                      f"failed={failed} skipped=0 beacon_submitted={cfg['planned_time_updates']} "
                      f"beacon_completed={cfg['planned_time_updates']} submitted_air_us={submitted}\n")
    (path / "board.board.log").write_text(log + "\n".join(bursts), encoding="utf-8")
    return data


def calibration(cfg, path):
    result = dict(schema="b2z_l1_calibration_v1", binding=l1.binding(cfg),
                  hardware_offset_us=0.0, decoder_offset_us=0.0, correlation={"dc_block_hz": 1000},
                  fit_run_ids=[3001], hardware_holdout=l1.distribution([]), decoder_holdout=l1.distribution([]))
    write_json(path, result)
    return result


class ThesisP4Tests(unittest.TestCase):
    def test_l1_signed_delay_and_holdout(self):
        rng = np.random.default_rng(5)
        rf = rng.normal(size=250) + 1j * rng.normal(size=250)
        padded = np.pad(rf, (11, 5))  # 8-sample margin, a +3 sample shift.
        lag, quality = l1.correlation_lag(rf, padded)
        self.assertAlmostEqual(lag, 3, places=2)
        self.assertAlmostEqual(quality, 1)
        cfg = generate(3011, tasks=2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            cal = calibration(cfg, path / "cal.json")
            cal["hardware_offset_us"] = .75
            cal["decoder_offset_us"] = -.25
            write_json(path / "cal.json", cal)
            raw = [dict(slot=10, command_id=1, kind="command", observed_gap_us=400.75,
                        corrected_gap_us=400.25)]
            with patch.object(l1, "_corrected", return_value=(cfg, raw)):
                scored = l1.score(dict(calibration="cal.json", runs=["evaluation"]), path)
            self.assertEqual(scored["rows"][0]["residual_us"], .25)
            self.assertEqual(scored["runs"][0]["paired_tasks"], analysis.fraction(1, 2))
            self.assertAlmostEqual(l1.require_calibration(cfg, cal), .5)
            with self.assertRaisesRegex(ValueError, "leak"):
                l1.require_calibration(generate(3001), cal)

    def test_l2_clock_integral_and_causal_gate(self):
        transform = l2.ClockTransform(-80, 50, -100, 3000, 9000)
        for sample in (-100, 0, 3000, 5000, 9000, 16000):
            self.assertAlmostEqual(transform.inverse(transform.forward(sample)), sample)
        cfg = generate(3051, profile="sparse", tasks=4, period_ms=500,
                       task_spacing_slots=24, beacon_interval_slots=1, run_budget_us=300000)
        policy = dict(mode="local", local_margin_us=0.0, drift_bound_ppm=0,
                      side_tolerance_us={"ble": 2, "ieee": 2})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            data = write_run(path / "run", cfg)
            cal = calibration(cfg, path / "cal.json")
            with patch.object(l2, "capture_input"), patch.object(l2, "require_decoder_settings"):
                spec = dict(policy=policy, clocks={side: {} for side in l2.SIDES})
                result = l2.replay_run(path / "run", cal, spec)
                self.assertGreater(result["outcomes"].get("usable", 0), 0)
                for row in result["rows"]:
                    choice = row["ble"]["decision"]
                    if choice:
                        self.assertTrue(all(slot < choice["slot"] for slot in choice["training_slots"]))
                spec["clocks"]["ble"] = {"mask_windows_s": [[10, 30]]}
                masked = l2.replay_run(path / "run", cal, spec)
                self.assertGreater(masked["sides"]["ble"]["update_counts"]["masked_update"], 0)
                self.assertIn("reacquiring", [t["state"] for t in masked["sides"]["ble"]["transitions"]])
                spec["policy"] = dict(policy, mode="strict")
                strict = l2.replay_run(path / "run", cal, spec)
                self.assertEqual(strict["outcomes"].get("usable", 0), 0)
                self.assertTrue(all(row["deadline"] == "unknown" for row in strict["rows"]))
            self.assertTrue(data["attempts"])

    def test_m2_rate_only_counts_window_and_partial_waveform(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            cfg = generate(3021, mode="pure", tasks=3, block=1)
            write_run(path / "run", cfg, missed=(16,), partial_slot=22)
            entry = dict(run="run", role="confirmation", planned_task_ids=[1, 2, 3],
                         window_samples=[4000000, 32000000])
            result = analysis.m2(dict(minimum_parse_fraction=.9, runs=[entry]), path)["runs"][0]
            self.assertEqual(result["ieee"], analysis.fraction(1, 3))
            self.assertFalse(result["stable"])
            self.assertEqual(result["ieee_record_bytes_per_s"], result["commands_per_s"] * 26)
            self.assertEqual(result["application_extra_bits_per_s"], 0)

    def test_m2_highest_stable_point_requires_confirmation_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            rows = []
            for index, offset in enumerate((300000, 30000)):
                for block in (1, 2, 3):
                    run_id = 3021 + 3 * index + block
                    cfg = generate(run_id, mode="carried", tasks=2, block=block, period_ms=500,
                                   aux_offset_us=offset)
                    write_run(path / str(run_id), cfg, missed=(16,) if offset == 30000 and block == 3 else ())
                    rows.append(dict(run=str(run_id), role="confirmation", planned_task_ids=[1, 2],
                                     window_samples=[0, 40000000]))
            spec = dict(minimum_parse_fraction=.99, runs=rows)
            result = analysis.m2(spec, path)
            points = result["highest_confirmed_points_by_aux_offset_us"]
            self.assertEqual(len(points[300000]["carried"]["run_ids"]), 3)
            self.assertNotIn(30000, points)
            write_json(path / "m2.json", spec)
            self.assertEqual(analysis.main(["m2", str(path / "m2.json"), "--output", str(path / "report")]), 0)
            self.assertTrue((path / "report/runs.csv").is_file())

    def test_m4_keeps_missing_tasks_and_zero_success_cost(self):
        policy = dict(mode="local", local_margin_us=0, drift_bound_ppm=0,
                      side_tolerance_us={"ble": 2, "ieee": 2})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            common = dict(profile="sparse", tasks=3, period_ms=500, task_spacing_slots=24,
                          run_budget_us=300000, block=1)
            without = generate(3051, **common)
            with_beacon = generate(3052, beacon_interval_slots=1, **common)
            write_run(path / "no", without, missed=(10,))
            write_run(path / "yes", with_beacon)
            calibration(without, path / "cal.json")
            spec = dict(calibration="cal.json", policy=policy, minimum_idle_ms=4000,
                        pairs=[dict(without="no", **{"with": "yes"})])
            with patch.object(l2, "capture_input"), patch.object(l2, "require_decoder_settings"):
                result = l2.score_strategy(spec, path)
            no = result["pairs"][0]["without"]
            yes = result["pairs"][0]["with"]
            self.assertIsNone(no["unit_success_waveform_us"])
            self.assertEqual(no["outcomes"]["not_decoded"], 1)
            self.assertGreater(yes["usable_first"]["n"], 0)
            self.assertGreater(yes["submitted_waveform_us"], no["submitted_waveform_us"])
