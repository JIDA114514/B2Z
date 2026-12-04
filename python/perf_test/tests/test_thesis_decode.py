"""Run both actual P3 decoder entry points on firmware-generated thesis IQ."""
from pathlib import Path
import ctypes as C
import json
import tempfile
import unittest

import numpy as np
from scipy.signal import resample_poly

from python.control_match.thesis_config import digest, generate
from python.control_match import thesis_l1
from python.control_match.thesis_run import decode
from python.perf_test.tests import test_b2z_control_generator as generator_tests
from python.perf_test.tests.test_bluebee_gen_waveform import iq_complex


class ThesisDecoderTests(unittest.TestCase):
    setUpClass = classmethod(generator_tests.ControlGeneratorTests.setUpClass.__func__)
    tearDownClass = classmethod(generator_tests.ControlGeneratorTests.tearDownClass.__func__)

    def test_standard_receivers_and_carriage_isolation(self):
        build = self.lib.b2z_thesis_build
        build.argtypes = [C.POINTER(generator_tests.Packet), C.c_uint32, C.c_uint32, C.c_uint8, C.c_uint32]
        for mode in ("carried", "JC"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                self.check_receivers(Path(tmp), mode, build)

    def check_receivers(self, root, mode, build, run_id=3013):
        cfg = generate(run_id, mode=mode, tasks=2)
        task = cfg["tasks"][0]
        period = cfg["board"]["period_ms"]
        slot = task["first_slot"]
        packet = generator_tests.Packet(run_id, slot, slot * period, period, 1,
                                        task["execute_at_ms"], task["valid_until_ms"], 1, 1, 1, 2, 1, 2)
        self.assertEqual(build(C.byref(packet), 0, 0, cfg["board"]["mode_code"], 300000), 0)
        meta = self.lib.ble_exadv_secondary_gen_get_last_meta().contents
        iq_words = np.ctypeslib.as_array(meta.iq_words, shape=(meta.iq_word_count,))[::2]
        samples = resample_poly(iq_complex(iq_words), 25, 192)
        samples = np.concatenate((np.zeros(600), samples, np.zeros(1400)))
        amplitude = 80 / max(abs(samples))
        raw_iq = np.column_stack((samples.real, samples.imag))
        raw = root / "raw"
        raw.mkdir()
        cfg["acquisition"]["samples_per_device"] = len(samples)
        cfg["acquisition"]["expected_iq_bytes"] = len(samples) * 4
        cfg["sha256"] = digest(cfg)
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps(cfg), encoding="utf-8")
        for side in ("ble", "ieee"):
            np.round(raw_iq * amplitude).astype(np.int8).tofile(raw / f"{side}.ci8")
        (raw / "capture.json").write_text(json.dumps(dict(
            error=None, manifest_sha256=cfg["sha256"], sample_rate=4000000, format="ci8",
            slave_armed=True, all_devices_ready=True,
            sides={side: dict(bytes=len(samples) * 2, first_sample_index=0, returncode=0, frequency_hz=2410000000)
                   for side in ("ble", "ieee")},
        )), encoding="utf-8")
        (root / "preflight.json").write_text(json.dumps(dict(
            error=None, manifest_sha256=cfg["sha256"], clock="external_reference_verified_after_rx_probe",
        )), encoding="utf-8")
        out = root / "decode"
        try:
            result = decode(cfg, manifest, raw, out)
        except RuntimeError:
            self.fail("\n".join(log.read_text() for log in out.glob("*.decode.log")))
        self.assertEqual(result["ieee_decoded_tasks"], 1)
        ble = [json.loads(line) for line in (out / "ble/rx.packets.jsonl").read_text().splitlines()]
        if mode == "carried":
            self.assertTrue(any(row.get("carriage_disposition") == "length_match" for row in ble))
            self.assertTrue(all("control_error" not in row and "control_record" not in row for row in ble))
            self.assertIsNone(result["paired_task_counts"])
        else:
            self.assertEqual(result["paired_task_counts"], dict(both=1, ble_only=0, ieee_only=0, neither=1))


    def test_l1_calibration_distinct_firmware_vectors(self):
        build = self.lib.b2z_thesis_build
        build.argtypes = [C.POINTER(generator_tests.Packet), C.c_uint32, C.c_uint32, C.c_uint8, C.c_uint32]
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for number in (3013, 3014):
                run = base / str(number)
                run.mkdir()
                self.check_receivers(run, "JC", build, run_id=number)
            spec = dict(
                correlation={"search_radius_samples": 12, "min_correlation": .8, "dc_block_hz": 1000},
                hardware=[{"run": "3013", "windows": [[1200, 3000]]}],
                decoder=[{"run": "3013", "source_side": "ble", "slots": [10],
                          "known_marker_spacing_us": 400,
                          "known_spacing_evidence": "independent firmware fixture byte positions"}],
            )
            result = thesis_l1.calibrate(spec, base)
            (base / "cal.json").write_text(json.dumps(result), encoding="utf-8")
            self.assertAlmostEqual(result["hardware_offset_us"], 0.0, places=4)
            score = thesis_l1.score({"calibration": "cal.json", "runs": ["3014"]}, base)
            self.assertEqual(score["runs"][0]["paired_tasks"]["n"], 1)
            self.assertLess(score["runs"][0]["residual"]["abs_p95_us"], 2.0)
