"""P3 serial handoff and board-to-manifest reconciliation."""
from contextlib import nullcontext
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from python.control_match import thesis_config, thesis_run
from python.control_match.tests.test_uc1_board_send import FakeSerial


def make_log(cfg):
    board = cfg["board"]
    run = board["run_id"]

    def line(tag, **fields):
        return " ".join([tag, f"run_id={run}", *(f"{key}={value}" for key, value in fields.items())])

    return "\n".join([
        line("CONTROL_PLAN_START", state="armed"),
        line("THESIS_CONFIG", schema=1, mode=board["mode_code"], profile=board["profile_code"],
             period_ms=board["period_ms"], tasks=board["tasks"], slots=cfg["planned_slots"], k=cfg["k"],
             spacing=board["task_spacing_slots"], valid_slots=board["valid_slots"],
             execute_slots=board["execute_slots"], aux_offset_us=board["aux_offset_us"],
             ble_extra=board["ble_extra"], ieee_extra=board["ieee_extra"]),
        line("THESIS_PLAN", beacon_start=board["beacon_start_slot"], beacon_interval=board["beacon_interval_slots"],
             beacon_candidates=cfg["beacon_candidates"], beacon_skipped=cfg["beacon_skipped"],
             planned_time_updates=cfg["planned_time_updates"], planned_attempts=cfg["planned_attempts"],
             cost_per_attempt_us=cfg["cost_per_attempt_us"], planned_air_us=cfg["planned_waveform_us"],
             budget_enabled=0),
        line("CONTROL_PLAN_STATS", final=1, state="complete", reached_slots=cfg["planned_slots"]),
        *(line("THESIS_SLOT", slot=r["slot"], kind=r["kind"], beacon_candidate=int(r["beacon_candidate"]),
               command_id=r.get("command_id", 0), attempt=r.get("attempt") or 0,
               valid_offset_ms=r.get("valid_offset_ms", 0), execute_offset_ms=r.get("execute_offset_ms", 0))
          for r in cfg["slots"]),
        line("THESIS_STATS", final=1, planned_active_slots=cfg["planned_attempts"] + cfg["planned_time_updates"]),
        line("CONTROL_TIME_END"),
    ]) + "\n"


class ThesisRunTests(unittest.TestCase):
    def test_only_ready_capture_hands_off_board_and_then_decodes(self):
        cfg = thesis_config.generate(3013, mode="carried", tasks=1)
        serial = FakeSerial([make_log(cfg).encode()])

        def fake_capture(config, executable, raw, on_ready, check_health):
            self.assertFalse(serial.written)
            on_ready(3)
            return {"error": None}

        with tempfile.TemporaryDirectory() as tmp, (
            patch.object(thesis_run, "preflight", return_value={"error": None})
        ), patch.object(thesis_run, "open_serial_port", return_value=nullcontext(serial)), (
            patch.object(thesis_run, "capture", side_effect=fake_capture)
        ), patch.object(thesis_run.shutil, "which", return_value="hackrf_transfer"), (
            patch.object(thesis_run, "decode")
        ) as decode:
            root = Path(tmp) / "run"
            thesis_run.run(cfg, root, "test-port")
            self.assertEqual(serial.written.decode().strip(), cfg["board_command"])
            self.assertTrue((root / "board.json").is_file())
            decode.assert_called_once_with(cfg, root / "manifest.json", root / "raw", root / "decode")

    def test_plan_mismatch_retains_raw_log(self):
        cfg = thesis_config.generate(3013, profile="sparse", tasks=2, value=2, beacon_interval_slots=3)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "board.log"
            log = make_log(cfg)
            path.write_text(log.replace("slot=10 kind=command", "slot=10 kind=beacon"), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "board slot 10: kind"):
                thesis_run.verify_board(cfg, path)
            self.assertTrue(path.is_file())

    def test_large_slot_run_scales_serial_dump_margin(self):
        cfg = thesis_config.generate(3076, profile="sparse", tasks=16, period_ms=500,
                                     task_spacing_slots=60, beacon_interval_slots=12)
        seen = {}

        def fake_serial_run(serial, job, **kwargs):
            seen.update(kwargs)
            job["output_path"].write_text(make_log(cfg), encoding="utf-8")
            return {"run_id": job["run_id"], "output_path": str(job["output_path"])}

        def fake_capture(config, executable, raw, on_ready, check_health):
            on_ready(3)
            return {"error": None}

        with tempfile.TemporaryDirectory() as tmp, (
            patch.object(thesis_run, "preflight", return_value={"error": None})
        ), patch.object(thesis_run, "open_serial_port", return_value=nullcontext(FakeSerial([]))), (
            patch.object(thesis_run, "capture", side_effect=fake_capture)
        ), patch.object(thesis_run, "execute_serial_run", side_effect=fake_serial_run), (
            patch.object(thesis_run.shutil, "which", return_value="hackrf_transfer")
        ), patch.object(thesis_run, "decode"):
            thesis_run.run(cfg, Path(tmp) / "run", "test-port")
        self.assertGreaterEqual(seen["dump_timeout_margin_s"], 600.0)
