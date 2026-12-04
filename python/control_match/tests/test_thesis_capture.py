"""Exercise trigger coordination with subprocesses that mimic HackRF transfers."""
from __future__ import annotations

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest
from unittest.mock import patch

from python.control_match import thesis_capture, thesis_config

FAKE_TOOL = textwrap.dedent("""
    import pathlib, sys, time

    path = pathlib.Path(sys.argv[1])
    trigger = path.parent / "trigger"
    if path.stem == "ble":
        if sys.argv[2] == "timeout":
            time.sleep(20)
        print("Waiting for trigger...", file=sys.stderr, flush=True)
        while not trigger.exists():
            time.sleep(.01)
    else:
        trigger.touch()
    path.write_bytes(bytes(8 if sys.argv[2] == "short" and path.stem == "ble" else 32))
    time.sleep(.4)
""")


class ThesisCaptureTests(unittest.TestCase):
    def test_order_timeout_and_output_isolation(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            script = directory / "fake.py"
            script.write_text(FAKE_TOOL, encoding="utf-8")
            cfg = thesis_config.generate(3013)
            cfg["acquisition"].update(samples_per_device=16, expected_iq_bytes=64)
            observed = []

            def fake_commands(config, executable, output):
                return {side: [sys.executable, str(script), str(output / f"{side}.ci8"),
                               executable, "-f", "2410000000", *flags]
                        for side, flags in [("ieee", []), ("ble", ["-H"])]}

            with patch.object(thesis_capture, "commands", side_effect=fake_commands):
                result = thesis_capture.capture(cfg, "normal", directory / "ok", ready_timeout_s=4,
                                                on_ready=lambda remaining: observed.append(remaining > 0))
                timeout = thesis_capture.capture(cfg, "timeout", directory / "timeout", ready_timeout_s=.5)
                short = thesis_capture.capture(cfg, "short", directory / "short")
                with self.assertRaises(FileExistsError):
                    thesis_capture.capture(cfg, "normal", directory / "ok")
            self.assertIsNone(result["error"])
            self.assertEqual(observed, [True])
            self.assertTrue(result["slave_armed"])
            self.assertTrue(result["all_devices_ready"])
            self.assertEqual(result["usb_drop_counter"], "unavailable_file_length_checks_sample_count_only")
            self.assertIn("slave arm", timeout["error"])
            self.assertIsNone(timeout["sides"]["ieee"]["returncode"])
            self.assertFalse((directory / "timeout" / "trigger").exists())
            self.assertIn("ble capture exited 0 with 8/32 bytes", short["error"])
            self.assertTrue((directory / "short" / "ble.stderr.log").is_file())
