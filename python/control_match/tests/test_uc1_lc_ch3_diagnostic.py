"""Offline verification tests for diagnostic LC_CH3 (ch3 RF + ch39 whitening) receive & analysis."""
from __future__ import annotations

import contextlib
import ctypes as C
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from scipy.signal import resample_poly

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "python"))

import python.perf_test.tests.test_b2z_control_generator as _gen
from python.perf_test.tests.test_bluebee_gen_waveform import iq_complex
from python.perf_test.tests.test_compact_generator import CompactMeta
from python.exadv_rx.arguments import parse_args as parse_ble_args
from python.exadv_rx.decoder import ChannelDecoder, SYNC_BYTES
from python.exadv_rx.protocol import crc24, whiten
from python.exadv_rx.receive import main as ble_receive_main
from python.zigbee_rx.control_receive import main as zigbee_control_receive_main
from python.control_match.analyze import read_side
from python.control_match.compact import BLEControlExtractor
from python.control_match.uc1_analyze import run_analysis
from python.control_match.uc1_config import (
    export_commands,
    generate as generate_uc1_config,
    load as load_uc1_config,
    uc1_cost,
)
from python.control_match.uc1_lc_cross_attempt_replay import replay_run_lcx

Packet = _gen.Packet


def _synth_ble_waveform(packet: bytes, whitening_channel: int = 39, fs: int = 4000000, noise: float = 0.005) -> np.ndarray:
    encoded = whiten(packet + crc24(packet), whitening_channel)
    raw = SYNC_BYTES + encoded
    bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8), bitorder="little")
    sps = fs // 1000000
    nrz = np.repeat(bits.astype(float) * 2 - 1, sps)
    t = np.arange(-2 * sps, 2 * sps) / sps
    alpha = np.sqrt(np.log(2) / 2) / 0.5
    taps = np.exp(-(np.pi * t / alpha) ** 2)
    taps /= taps.sum()
    freq = np.convolve(nrz, taps, mode="same") * 250000
    iq = np.exp(1j * np.cumsum(freq * 2 * np.pi / fs))
    iq = np.concatenate((np.zeros(973), iq, np.zeros(4003)))
    rng = np.random.default_rng(123)
    iq += noise * (rng.normal(size=len(iq)) + 1j * rng.normal(size=len(iq)))
    return iq.astype(np.complex64)


def _write_ci8(path: Path, iq: np.ndarray, scale: float = 0.65) -> None:
    peak = float(np.max(np.abs(iq))) if len(iq) else 1.0
    norm = iq * (scale / peak) if peak > 0 else iq
    vals = np.column_stack([norm.real, norm.imag])
    np.clip(np.round(vals * 127), -127, 127).astype(np.int8).tofile(path)


class TestUC1LCCh3DiagnosticOffline(unittest.TestCase):
    setUpClass = classmethod(_gen.ControlGeneratorTests.setUpClass.__func__)
    tearDownClass = classmethod(_gen.ControlGeneratorTests.tearDownClass.__func__)

    def setUp(self) -> None:
        self.build = self.lib.b2z_uc1_build
        self.build.argtypes = [C.POINTER(Packet), C.c_uint32, C.c_uint32, C.c_uint8]
        self.lib.b2z_compact_get_meta.restype = C.POINTER(CompactMeta)

    def test_all_archived_uc1_manifests_remain_valid_and_unchanged(self) -> None:
        cfg_dir = REPO_ROOT / "python" / "control_match" / "configs"
        files = sorted(cfg_dir.glob("uc1_*.json"))
        self.assertGreaterEqual(len(files), 50)
        for path in files:
            raw = json.loads(path.read_text(encoding="utf-8"))
            validated = load_uc1_config(path, run_id=raw["run_id"])
            self.assertEqual(validated["sha256"], raw["sha256"])

    def test_lc_ch3_manifest_and_cli_gates(self) -> None:
        cfg = generate_uc1_config(
            2899,
            mode="LC_CH3",
            ble_extra=26,
            ieee_extra=0,
            tasks=10,
            policy="budget",
            value=6000,
            phase="ITCA_REV",
            stage="diagnostic",
            rf_condition="R1_diag",
            provenance=False,
        )
        self.assertEqual(cfg["mode"], "LC_CH3")
        self.assertEqual(cfg["mode_code"], 4)
        self.assertEqual(cfg["cost_per_attempt_us"], 2904)
        self.assertEqual(uc1_cost(26, 0, "LC_CH3"), 2904)
        self.assertEqual(cfg["k"], 2)
        self.assertEqual(cfg["unused_per_task_us"], 192)
        layout = cfg["layout"]
        self.assertEqual(layout["ble_channel"], 3)
        self.assertEqual(layout["ble_whitening_channel"], 39)
        self.assertTrue(layout["diagnostic_nonstandard_rf"])
        self.assertEqual(layout["rf_mode"], "diagnostic_legacy_ch3_w39")
        self.assertEqual(layout["ble_fragments_per_attempt"], 5)
        self.assertFalse(layout["marker_offset_valid"])

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "uc1_2899.json"
            cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            loaded = load_uc1_config(cfg_path, 2899)
            self.assertEqual(loaded["sha256"], cfg["sha256"])
            cmds = export_commands(cfg, cfg_path, experiment_dir=Path(tmp) / "exp")
            self.assertIn("--channels 3 --whitening-channels 39 --diagnostic-legacy-on-secondary", cmds["ble_rx"])

            # Valid LC_CH3 args pass
            ok_args = parse_ble_args(
                [
                    "--run-id",
                    "2899",
                    "--uc1-config",
                    str(cfg_path),
                    "--channels",
                    "3",
                    "--whitening-channels",
                    "39",
                    "--diagnostic-legacy-on-secondary",
                    "--control-layout",
                    "separate",
                ]
            )
            self.assertEqual(ok_args.channels, [3])
            self.assertEqual(ok_args.whitening_channels, [39])
            self.assertTrue(ok_args.diagnostic_legacy_on_secondary)

            # Missing --diagnostic-legacy-on-secondary or wrong whitening/channel must fail
            for bad_argv in (
                ["--run-id", "2899", "--uc1-config", str(cfg_path), "--channels", "3", "--whitening-channels", "39", "--control-layout", "separate"],
                ["--run-id", "2899", "--uc1-config", str(cfg_path), "--channels", "3", "--whitening-channels", "3", "--diagnostic-legacy-on-secondary", "--control-layout", "separate"],
                ["--run-id", "2899", "--uc1-config", str(cfg_path), "--channels", "39", "--whitening-channels", "39", "--diagnostic-legacy-on-secondary", "--control-layout", "separate"],
            ):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    parse_ble_args(bad_argv)

            # Standard LC manifest must reject --diagnostic-legacy-on-secondary
            std_lc = generate_uc1_config(2898, mode="LC", ble_extra=26, ieee_extra=0, tasks=10, provenance=False)
            std_path = Path(tmp) / "uc1_2898.json"
            std_path.write_text(json.dumps(std_lc, indent=2) + "\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                parse_ble_args(
                    [
                        "--run-id",
                        "2898",
                        "--uc1-config",
                        str(std_path),
                        "--channels",
                        "39",
                        "--diagnostic-legacy-on-secondary",
                        "--control-layout",
                        "separate",
                    ]
                )

    def test_c_generated_ch39_whitened_fragments_offline_accept_vs_standard_reject(self) -> None:
        """Feed C-firmware-generated ch39-whitened 5-fragment IQ on ch3 (2410 MHz) into receive.py."""
        cfg = generate_uc1_config(
            2897,
            mode="LC_CH3",
            ble_extra=26,
            ieee_extra=0,
            tasks=1,
            policy="budget",
            value=6000,
            provenance=False,
        )
        task = cfg["tasks"][0]
        # Build slot 10 (attempt 1 of command_id=1) using the real C generator (mode=3 C3 waveform)
        pkt = Packet(
            2897,
            task["first_slot"],
            task["first_slot"] * 500,
            500,
            task["command_id"],
            task["execute_at_ms"],
            task["valid_until_ms"],
            task["ble_target"],
            task["ble_opcode"],
            task["ble_arg"],
            task["zigbee_target"],
            task["zigbee_opcode"],
            task["zigbee_arg"],
        )
        self.assertEqual(self.build(C.byref(pkt), 26, 0, 3), 0)
        lc = self.lib.b2z_compact_get_meta().contents
        meta = self.lib.ble_exadv_secondary_gen_get_last_meta().contents
        self.assertEqual(lc.ble_count, 5)

        fs = 4000000
        gap = np.zeros(int(0.002 * fs), dtype=np.complex64)
        lead = np.zeros(int(0.020 * fs), dtype=np.complex64)
        tail = np.zeros(int(0.020 * fs), dtype=np.complex64)
        ble_chunks = [lead]
        for k in range(lc.ble_count):
            iq30 = iq_complex(np.ctypeslib.as_array(lc.iq[k], shape=(lc.iq_bytes[k] // 4,))[::2])
            iq4 = resample_poly(iq30, 25, 192).astype(np.complex64)
            ble_chunks.extend([iq4, gap])
        ble_chunks.append(tail)
        ble_iq = np.concatenate(ble_chunks)

        ieee30 = iq_complex(np.ctypeslib.as_array(meta.ieee_iq_words, shape=(meta.ieee_iq_byte_count // 4,))[::2])
        ieee4 = np.concatenate([lead, resample_poly(ieee30, 25, 192).astype(np.complex64), tail])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "uc1_2897.json"
            cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            ble_iq_path = root / "ble_ch3_w39.ci8"
            ieee_iq_path = root / "ieee_ch12.ci8"
            _write_ci8(ble_iq_path, ble_iq)
            _write_ci8(ieee_iq_path, ieee4)

            # 1) Standard mode on ch3 + whitening 39 MUST reject all 5 legacy fragments
            with contextlib.redirect_stdout(io.StringIO()):
                rc_std = ble_receive_main(
                    [
                        "--iq-file",
                        str(ble_iq_path),
                        "--sample-rate",
                        "4000000",
                        "--channels",
                        "3",
                        "--whitening-channels",
                        "39",
                        "--center-hz",
                        "2410000000",
                        "--duration",
                        "0",
                        "--output",
                        str(root / "std_ble"),
                        "--quiet",
                    ]
                )
            self.assertEqual(rc_std, 0)
            std_sum = json.loads((root / "std_ble.summary.json").read_text(encoding="utf-8"))
            self.assertEqual(std_sum["counts"].get("packets", 0), 0)
            self.assertEqual(
                std_sum["channels"]["3"].get("rejected_candidates", 0)
                + std_sum["channels"]["3"].get("crc_failure_candidates", 0),
                5,
            )
            self.assertGreaterEqual(std_sum["channels"]["3"]["malformed_crc_valid"], 5)
            self.assertEqual(std_sum["counts"].get("valid_control_records", 0), 0)

            # 2) Diagnostic LC_CH3 mode MUST recover all 5 fragments & validate expected UC1 fields
            exp_dir = root / "20261201_run2897"
            (exp_dir / "captures" / "ble").mkdir(parents=True)
            (exp_dir / "captures" / "zigbee").mkdir(parents=True)
            with contextlib.redirect_stdout(io.StringIO()):
                rc_diag = ble_receive_main(
                    [
                        "--iq-file",
                        str(ble_iq_path),
                        "--run-id",
                        "2897",
                        "--uc1-config",
                        str(cfg_path),
                        "--sample-rate",
                        "4000000",
                        "--channels",
                        "3",
                        "--whitening-channels",
                        "39",
                        "--diagnostic-legacy-on-secondary",
                        "--control-layout",
                        "separate",
                        "--duration",
                        "0",
                        "--output",
                        str(exp_dir / "captures" / "ble" / "rx"),
                        "--quiet",
                    ]
                )
            self.assertEqual(rc_diag, 0)
            diag_sum = json.loads((exp_dir / "captures" / "ble" / "rx.summary.json").read_text(encoding="utf-8"))
            self.assertEqual(diag_sum["status"], "complete")
            self.assertEqual(diag_sum["config"]["center_hz"], 2410000000.0)
            self.assertEqual(diag_sum["config"]["channels"], [3])
            self.assertEqual(diag_sum["config"]["whitening_channels"], [39])
            self.assertTrue(diag_sum["config"]["diagnostic_legacy_on_secondary"])
            self.assertEqual(diag_sum["diagnostic_mode"], "legacy_pdu_on_secondary_channel")
            self.assertEqual(diag_sum["counts"]["secondary_channel_legacy_diagnostic"], 5)
            self.assertEqual(diag_sum["counts"]["compact_c3_fragments"], 5)
            self.assertEqual(diag_sum["counts"]["compact_diagnostic_legacy_packets"], 5)
            self.assertEqual(diag_sum["counts"]["compact_complete"], 1)
            self.assertEqual(diag_sum["counts"]["matching_control_records"], 1)

            pkt_rows = [
                json.loads(line)
                for line in (exp_dir / "captures" / "ble" / "rx.packets.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(len(pkt_rows), 5)
            for row in pkt_rows:
                self.assertEqual(row["channel"], 3)
                self.assertEqual(row["whitening_channel"], 39)
                self.assertEqual(row["kind"], "secondary_channel_legacy_diagnostic")
                self.assertFalse(row["standards_compliant"])
                self.assertEqual(row["diagnostic"], "legacy_pdu_on_secondary_channel")
            rec = pkt_rows[-1]["control_record"]
            self.assertEqual(rec["wire_format"], "UC1")
            self.assertEqual(rec["run_id"], 2897)
            self.assertEqual(rec["slot_index"], 10)
            self.assertEqual(rec["command_id"], 1)
            self.assertEqual(rec["target_id"], 1)
            self.assertEqual(rec["opcode"], 1)
            self.assertEqual(rec["arg"], 1)
            self.assertEqual(rec["valid_until_ms"], 7500)
            self.assertEqual(rec["execute_at_ms"], 8000)
            self.assertEqual(rec["extra_len"], 26)
            self.assertTrue(rec["test_fill_ok"])

            # 3) Standard layout must reject diagnostic packet rows if fed into read_side / BLEControlExtractor
            std_lc_layout = generate_uc1_config(2897, mode="LC", ble_extra=26, ieee_extra=0, tasks=1, provenance=False)["layout"]
            rej_side = read_side(
                exp_dir / "captures" / "ble" / "rx.packets.jsonl",
                "ble",
                2897,
                None,
                layout=std_lc_layout,
                fragment_limits=cfg["fragment_limits"],
                allowed_run_id=2897,
            )
            self.assertEqual(rej_side["counts"]["valid_records"], 0)
            self.assertEqual(rej_side["counts"]["invalid"].get("unexpected_diagnostic_legacy_packet"), 5)

            # 4) Decode IEEE side and run full uc1_analyze + replay_run_lcx on LC_CH3
            with contextlib.redirect_stdout(io.StringIO()):
                rc_zb = zigbee_control_receive_main(
                    [
                        "--iq-file",
                        str(ieee_iq_path),
                        "--run-id",
                        "2897",
                        "--uc1-config",
                        str(cfg_path),
                        "--control-layout",
                        "separate",
                        "--sample-rate",
                        "4000000",
                        "--channel",
                        "12",
                        "--duration",
                        "0",
                        "--output",
                        str(exp_dir / "captures" / "zigbee" / "rx"),
                        "--quiet",
                    ]
                )
            self.assertEqual(rc_zb, 0)

            # Build matching complete board log for 16 slots (task 1 at slots 10, 11; attempt 10 received, 11 missed at RX)
            board_lines = [
                f"CONTROL_PLAN_START state=armed run_id=2897 period_ms=500 tasks=1 slots=16 duration_s=8 rf_mode=diagnostic_legacy_ch3_w39 aux_channel=3 aux_offset_us=0 primary_mhz=2410 secondary_mhz=2410",
                f"UC1_CONFIG run_id=2897 version=1 mode=4 profile=0 tasks=1 slots=16 k=2 budget_us=6000 cost_per_attempt_us=2904 unused_per_task_us=192 ble_extra=26 ieee_extra=0 period_ms=500 marker_offset_us=0 marker_offset_valid=0 reference_epoch_offset_us=0 fill=lcg_uc1_command_seed reference=planned_not_rf",
                f"CONTROL_PLAN_ENTRY run_id=2897 entry=0 command_id=1 first_slot=10 repeats=2 execute_at_ms=8000 valid_until_ms=7500 ble_target=1 ble_opcode=1 ble_arg=1 zigbee_target=2 zigbee_opcode=1 zigbee_arg=2",
                f"CONTROL_PLAN_STATS final=1 state=complete run_id=2897 period_ms=500 tasks=1 planned_slots=16 reached_slots=16 elapsed_us=8000000 generated=2 primary_started=0 primary_completed=0 tx_started=2 tx_completed=2 deadline_miss=0 dma_timeout=0 secondary_dma_late_samples=0 secondary_dma_late_max_us=0 secondary_dma_late_avg_us=0 time_reference=planned_legacy_slot_start rf_mode=diagnostic_legacy_ch3_w39 aux_offset_us=0 auxptr_dma_window_miss=0 auxptr_dma_delta_samples=0 auxptr_dma_delta_min_us=0 auxptr_dma_delta_max_us=0 auxptr_dma_delta_avg_us=0 retune_failure=0 retune_secondary_max_us=0",
                f"UC1_CONFIG run_id=2897 version=1 mode=4 profile=0 tasks=1 slots=16 k=2 budget_us=6000 cost_per_attempt_us=2904 unused_per_task_us=192 ble_extra=26 ieee_extra=0 period_ms=500 marker_offset_us=0 marker_offset_valid=0 reference_epoch_offset_us=0 fill=lcg_uc1_command_seed reference=planned_not_rf",
                f"UC1_STATS final=1 run_id=2897 planned_attempts=2 processed_attempts=2 completed_attempts=2 failed_attempts=0 planned_silent_slots=14 planned_air_us=5808 completion=dma_all_bursts_and_restore",
                f"CONTROL_PLAN_TASK run_id=2897 entry=0 command_id=1 first_slot=10 repeats=2 reached=2 generated=2 execute_at_ms=8000 valid_until_ms=7500 ble_target=1 ble_opcode=1 ble_arg=1 zigbee_target=2 zigbee_opcode=1 zigbee_arg=2 primary_started=0 primary_completed=0 tx_started=2 tx_completed=2 deadline_miss=0 dma_timeout=0 auxptr_dma_window_miss=0",
            ]
            burst_defs = [("fragment0", 376, 94864), ("fragment1", 376, 94864), ("fragment2", 376, 94864), ("fragment3", 376, 94864), ("fragment4", 312, 79136), ("ieee", 1088, 269848)]
            for s in range(16):
                active = s in (10, 11)
                board_lines.append(
                    f"COMPACT_SLOT run_id=2897 slot={s} command_id={1 if active else 0} built={int(active)} "
                    f"ble_record_bytes={52 if active else 0} ieee_record_bytes={26 if active else 0} "
                    f"mapped_bytes={136 if active else 0} secondary_payload_bytes=0"
                )
            for s in range(16):
                if s in (10, 11):
                    board_lines.append(
                        f"CONTROL_PLAN_SLOT run_id=2897 slot={s} entry={s} command_id=1 flags=25 generated=1 primary_started=0 primary_completed=0 tx_started=1 tx_completed=1 deadline_miss=0 dma_timeout=0 secondary_dma_late_us=0 auxptr_dma_delta_us=0 retune_secondary_us=0 auxptr_dma_window_miss=0"
                    )
                else:
                    board_lines.append(f"CONTROL_PLAN_SLOT run_id=2897 slot={s} silent=1 invalid_plan=0")
            for s in range(16):
                active = s in (10, 11)
                t_cursor = 5000000 + s * 500000
                for b_kind, b_air, b_iq in burst_defs:
                    if active:
                        prep = t_cursor
                        sub_b = t_cursor + 20
                        sub_a = sub_b + 100
                        fin = sub_a + b_air
                        t_cursor = fin + 1200
                        board_lines.append(
                            f"UC1_BURST run_id=2897 slot={s} kind={b_kind} generated=1 attempted=1 started=1 completed=1 timeout=0 iq_bytes={b_iq} air_us={b_air} pad_us=10 prepared_us={prep} submit_before_us={sub_b} submit_after_us={sub_a} finish_us={fin}"
                        )
                    else:
                        board_lines.append(
                            f"UC1_BURST run_id=2897 slot={s} kind={b_kind} generated=0 attempted=0 started=0 completed=0 timeout=0 iq_bytes=0 air_us=0 pad_us=0 prepared_us=0 submit_before_us=0 submit_after_us=0 finish_us=0"
                        )
            board_lines.append(
                "UC1_COST_STATS run_id=2897 logical_slots=16 ble_tx_completed=2 ieee_tx_completed=2 burst_attempted=12 burst_started=12 burst_completed=12 separate_gap_us=0 reference=dma_software_brackets"
            )
            board_lines.append("COMPACT_TIME_END run_id=2897 trace=burst_brackets_only")
            (exp_dir / "board.board.log").write_text("\r\n".join(board_lines) + "\r\n", encoding="utf-8")

            ana_res = run_analysis(exp_dir, cfg_path, exp_dir / "analyses" / "uc1_lc_ch3_core")
            self.assertEqual(ana_res["mode"], "LC_CH3")
            self.assertEqual(ana_res["within_planned_attempts"]["joint"]["numerator"], 1)
            self.assertEqual(ana_res["waveform_cost"]["submitted_waveform_us"], 5808)
            self.assertTrue(any("LC_CH3 is a non-standard SDR diagnostic" in x for x in ana_res["limitations"]))

            lcx_res = replay_run_lcx(exp_dir)
            self.assertEqual(lcx_res["summary"]["orig_joint_tasks"], 1)
            self.assertEqual(lcx_res["summary"]["lcx_joint_tasks"], 1)
            self.assertEqual(lcx_res["summary"]["tasks_with_any_conflict"], 0)

    def test_archived_air_captured_c3_fragments_from_run2742_shifted_to_ch3(self) -> None:
        """Modulate 5 real over-the-air C3 fragment PDUs from run 2742 onto ch3 w/ ch39 whitening."""
        pkt_file = REPO_ROOT / "python" / "experiments" / "20261123_run2742" / "captures" / "ble" / "rx.packets.jsonl"
        cfg_2742 = load_uc1_config(REPO_ROOT / "python" / "control_match" / "configs" / "uc1_2742.json", 2742)
        slot10_pdus = {}
        with pkt_file.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if not row.get("crc_ok"):
                    continue
                for ad in (row.get("extended") or {}).get("ad_structures") or []:
                    if ad.get("type") == 255 and ad.get("company_id") == 65535:
                        raw = bytes.fromhex(ad["data_hex"])[2:]
                        if raw[:2] == b"\xc3\x01":
                            slot = int.from_bytes(raw[4:8], "little")
                            cid = int.from_bytes(raw[8:12], "little")
                            idx = raw[12]
                            if slot == 10 and cid == 1:
                                slot10_pdus[idx] = bytes.fromhex(row["pdu_hex"])
                if len(slot10_pdus) == 5:
                    break
        self.assertEqual(len(slot10_pdus), 5)

        iq = np.concatenate(
            [_synth_ble_waveform(slot10_pdus[i], whitening_channel=39, fs=4000000, noise=0.005) for i in range(5)]
        )
        # Standard ChannelDecoder on ch3 + whitening 39 rejects all 5
        dec_std = ChannelDecoder(4000000, 2410000000, 3, whitening_channel=39, allow_diagnostic_legacy=False)
        out_std = dec_std.feed(iq) + dec_std.feed(np.empty(0, np.complex64), final=True)
        self.assertEqual(out_std, [])
        self.assertEqual(
            dec_std.stats.get("rejected_candidates", 0) + dec_std.stats.get("crc_failure_candidates", 0),
            5,
        )
        self.assertGreaterEqual(dec_std.stats["malformed_crc_valid"], 5)

        # Diagnostic ChannelDecoder on ch3 + whitening 39 recovers all 5 and reassembles task 1
        dec_diag = ChannelDecoder(4000000, 2410000000, 3, whitening_channel=39, allow_diagnostic_legacy=True)
        out_diag = dec_diag.feed(iq) + dec_diag.feed(np.empty(0, np.complex64), final=True)
        self.assertEqual(len(out_diag), 5)
        diag_layout = dict(cfg_2742["layout"], ble_channel=3, ble_whitening_channel=39, diagnostic_nonstandard_rf=True)
        extractor = BLEControlExtractor(allowed_run_id=2742, layout=diag_layout)
        recovered = [extractor(p) for p in out_diag]
        self.assertIsNone(recovered[0])
        self.assertIsNotNone(recovered[-1])
        self.assertEqual(len(recovered[-1]), 52)


if __name__ == "__main__":
    unittest.main()
