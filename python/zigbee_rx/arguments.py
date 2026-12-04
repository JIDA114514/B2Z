"""Command-line options and validation, separate from the receive loop."""
from __future__ import annotations
import argparse
import math
from pathlib import Path

from experiment_tools.receiver_defaults import apply_defaults, resolve_input_defaults
from experiment_tools.reporting import add_output_arguments, validate_output_arguments
from zigbee_protocol import channel_frequency
from zigbee_decoder import ZigBeeDecoder


def parse_args(argv=None, *, control_mode=False):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--channel", type=int, help="802.15.4 channel 11..26, default26=2480MHz")
    p.add_argument("--serial", help="live HackRF device; defaults to the ZigBee bench SDR")
    p.add_argument("--sample-rate", type=int,
                   choices=[4000000, 8000000, 12000000, 16000000, 20000000], help="input sample rate in Hz")
    p.add_argument("--center-hz", type=float, help="actual capture center, default channel frequency")
    p.add_argument("--iq-file", type=Path, help="offline raw IQ; omit to use HackRF")
    p.add_argument("--format", choices=["ci8", "cf32"])
    p.add_argument("--lna", type=int, choices=range(0, 41, 8), help="LNA gain in dB")
    p.add_argument("--vga", type=int, choices=range(0, 63, 2), help="VGA gain in dB")
    p.add_argument("--amp", action="store_true")
    p.add_argument("--duration", type=float, help="seconds; auto: 40 live, EOF offline; 0 until Ctrl-C/EOF")
    p.add_argument("--block-samples", type=int)
    p.add_argument("--queue-blocks", type=int)
    p.add_argument("--stall-timeout", type=float)
    p.add_argument("--dc-block-hz", type=float)
    p.add_argument("--cutoff-hz", type=float, help="project BlueBee channel low-pass cutoff in Hz")
    p.add_argument("--cfo-hz", type=float, help="digital CFO correction, not a timestamp correction")
    p.add_argument("--demod", choices=["auto", "phase", "oqpsk"], help="PHY observation method")
    p.add_argument("--symbol-order", choices=["auto", "project", "ieee"], help="symbol representation")
    p.add_argument("--soft-retry", action=argparse.BooleanOptionalAction)
    p.add_argument("--preamble-max-distance", type=int, help="max errors over 8 preamble symbols")
    p.add_argument("--run-id", type=int, help="Run ID filter, after PHY decoding only")
    if control_mode:
        p.add_argument("--control-layout", choices=("joint", "separate"), default="joint",
                       help="separate IEEE preamble has no joint 472 us reference offset")
        p.add_argument("--command-id", type=int,
                       help="optional B2 43 command ID filter; omit for a multi-task run")
        p.add_argument("--n5-config", type=str, help="Frozen N5 registration JSON")
        p.add_argument("--uc1-config", type=str, help="Frozen UC1 manifest JSON")
        p.add_argument("--thesis-config", type=Path, help="Thesis manifest for offline CI8 decode")
        p.add_argument("--control-target-id", type=int, action="append",
                       help="enable B2 43 software-control processing for this node/group ID; repeatable")
        p.add_argument("--control-sender-id", default="configured_board")
        p.add_argument("--control-accept-broadcast", action="store_true")
        p.add_argument("--control-assumed-reference-bound-ms", type=float,
                       help="explicit functional assumption; not measured synchronization accuracy")
        p.set_defaults(payload_len=None)
    else:
        p.add_argument("--payload-len", type=int, help="test payload length filter, after FCS only")
    p.add_argument("--expected-packets", type=int, help="explicit planned range 0..N-1, never inferred from RX duration")
    p.add_argument("--board-log", type=Path, help="serial text containing matching final CONTROL_STATS" if control_mode else
                   "serial text containing matching final PERF_STATS")
    p.add_argument("--full-run-covered", action="store_true", help="explicit confirmation RX covers the entire board run")
    p.add_argument("--save-iq", action=argparse.BooleanOptionalAction, help="auto: save live IQ, do not copy offline input")
    add_output_arguments(p)
    p.add_argument("--quiet", action=argparse.BooleanOptionalAction, help="only periodic status and final summary; --no-quiet prints packets")
    apply_defaults(p, "zigbee")
    if control_mode:
        p.set_defaults(quiet=False)
    a = p.parse_args(argv)
    resolve_input_defaults(a)
    validate_output_arguments(p, a)
    try:
        if control_mode and a.control_layout == "separate" and a.control_target_id:
            raise ValueError("separate layout supports decoding/immediate replay only, not scheduled control")
        frequency = channel_frequency(a.channel)
        if a.center_hz is None:
            a.center_hz = frequency
        if not math.isfinite(a.center_hz) or not 1000000 <= a.center_hz <= 6000000000:
            raise ValueError("invalid center-hz")
        for name in ["duration", "stall_timeout", "dc_block_hz", "cutoff_hz", "cfo_hz"]:
            if not math.isfinite(getattr(a, name)):
                raise ValueError(f"{name} must be finite")
        if a.duration < 0 or a.stall_timeout <= 0 or not 0 <= a.dc_block_hz < a.sample_rate / 2:
            raise ValueError("invalid duration, stall timeout or DC cutoff")
        if a.block_samples < 1024 or a.queue_blocks < 1:
            raise ValueError("block-samples >=1024 and queue-blocks >=1 required")
        if not 0 <= a.preamble_max_distance <= 88:
            raise ValueError("preamble-max-distance must be in 0..88")
        if a.payload_len is not None and not 10 <= a.payload_len <= 46:
            raise ValueError("test payload-len must be 10..46; general PHY frames may be larger")
        if control_mode and (a.run_id is None or not 1 <= a.run_id <= 65535 or
                             (a.command_id is not None and
                              not 0 <= a.command_id <= 0x7fffffff)):
            raise ValueError("control mode requires --run-id 1..65535; --command-id, if given, must be 0..2147483647")
        if control_mode and a.board_log and a.command_id is None:
            raise ValueError("legacy --board-log parsing requires --command-id; plan logs need separate analysis")
        if control_mode:
            if a.control_target_id and any(not 1 <= value <= 0xfffe for value in a.control_target_id):
                raise ValueError("control target IDs must be in 1..65534")
            if not a.control_target_id and (a.control_assumed_reference_bound_ms is not None or
                                            a.control_accept_broadcast):
                raise ValueError("control options require --control-target-id")
            if (a.control_assumed_reference_bound_ms is not None and
                    (not math.isfinite(a.control_assumed_reference_bound_ms) or
                     a.control_assumed_reference_bound_ms < 0)):
                raise ValueError("control assumed reference bound must be finite and nonnegative")
        if a.expected_packets is not None and a.expected_packets < 0:
            raise ValueError("expected-packets must be nonnegative")
        if getattr(a, "n5_config", None) and getattr(a, "uc1_config", None):
            raise ValueError("cannot combine --n5-config and --uc1-config")
        if getattr(a, "n5_config", None):
            if not a.control_target_id or a.control_assumed_reference_bound_ms is not None:
                raise ValueError("N5 requires control-target-id and an unknown reference bound")
            if a.control_target_id != [2] or a.control_layout != "joint":
                raise ValueError("N5 preset requires its registered side target and joint layout")
            if a.command_id is not None:
                raise ValueError("N5 requires all commands; omit command-id")
        if getattr(a, "uc1_config", None):
            from control_match.uc1_config import load as load_uc1
            uc1 = load_uc1(a.uc1_config, a.run_id)
            expected_ch = uc1["layout"]["ieee_channel"]
            expected_layout = "joint" if uc1["mode"] == "JC" else "separate"
            if a.channel != expected_ch:
                raise ValueError(f"UC1 {uc1['mode']} requires IEEE channel {expected_ch}")
            if a.control_layout != expected_layout:
                raise ValueError(f"UC1 {uc1['mode']} requires --control-layout {expected_layout}")
            if a.command_id is not None:
                raise ValueError("UC1 requires all commands; omit --command-id")
            if uc1["profile"] == "time":
                if not a.control_target_id or a.control_assumed_reference_bound_ms is not None:
                    raise ValueError("UC1 time profile requires --control-target-id 2 and unknown reference bound")
                if a.control_target_id != [2]:
                    raise ValueError("UC1 time profile requires --control-target-id 2 on ZigBee side")
        if getattr(a, "thesis_config", None):
            from control_match.thesis_config import receiver_config
            receiver_config(a, "zigbee")
        if a.iq_file:
            if not a.iq_file.is_file():
                raise ValueError("iq-file not found")
        elif not a.serial:
            raise ValueError("live capture requires --serial; use hackrf_info to select the second HackRF")
        elif a.format != "ci8":
            raise ValueError("live HackRF input is ci8")
        if a.board_log and not a.board_log.is_file():
            raise ValueError("board-log not found")
        # Validate all DSP settings before opening files or starting USB capture.
        ZigBeeDecoder(a.sample_rate, a.center_hz, frequency, a.demod, a.symbol_order,
                      a.cutoff_hz, a.cfo_hz, a.soft_retry, a.preamble_max_distance)
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    return a

