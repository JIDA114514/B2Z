"""Run thesis preflight, triggered RF capture, UART logging and independent offline decode."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading

from .compact import uc1_record
from .thesis_capture import capture
from .thesis_config import load
from .thesis_preflight import preflight
from .uc1_board_send import execute_serial_run, open_serial_port

ROOT = Path(__file__).resolve().parents[2]
SIGNATURE_FIELDS = ("wire_format", "run_id", "slot_index", "command_id", "period_ms", "target_id",
                    "opcode", "arg", "valid_until_ms", "execute_at_ms", "app_crc16", "extra_hex")


def _write_json(path: Path, value) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def verify_board(cfg: dict, log_path: Path, *, require_complete: bool = True) -> dict:
    """Check the P2 record of plan, slots and terminal state using the P1 manifest."""
    run = str(cfg["board"]["run_id"])
    rows = {}
    headers = {}
    keys = {"THESIS_CONFIG", "THESIS_PLAN", "THESIS_BUDGET", "THESIS_STATS", "CONTROL_PLAN_STATS"}
    with log_path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            kind, _, fields = line.partition(" ")
            if kind not in keys and kind != "THESIS_SLOT":
                continue
            row = dict(item.split("=", 1) for item in fields.split() if "=" in item)
            if row.get("run_id") != run:
                continue
            if kind == "THESIS_SLOT":
                slot = int(row["slot"])
                if slot in rows:
                    raise RuntimeError(f"duplicate board slot {slot}")
                rows[slot] = row
            else:
                headers[kind] = row

    def require(row, expected, location):
        for field, value in expected.items():
            if row.get(field) != str(value):
                raise RuntimeError(f"{location}: {field} expected {value}, got {row.get(field)}")

    final = headers.get("CONTROL_PLAN_STATS", {})
    require(final, {"final": 1}, "board completion")
    if require_complete or final.get("state") == "complete":
        require(final, {"state": "complete", "reached_slots": cfg["planned_slots"]}, "board completion")
    elif final.get("state") not in ("error", "stopped") or not 0 <= int(final["reached_slots"]) <= cfg["planned_slots"]:
        raise RuntimeError("invalid final board state or reached-slot count")
    board = cfg["board"]
    require(headers.get("THESIS_CONFIG", {}),
            {"schema": 1, "mode": board["mode_code"], "profile": board["profile_code"],
             "period_ms": board["period_ms"], "tasks": board["tasks"], "slots": cfg["planned_slots"],
             "k": cfg["k"], "spacing": board["task_spacing_slots"], "valid_slots": board["valid_slots"],
             "execute_slots": board["execute_slots"], "aux_offset_us": board["aux_offset_us"],
             "ble_extra": board["ble_extra"], "ieee_extra": board["ieee_extra"]}, "board config")
    expected_plan = {key: cfg[key] for key in ("planned_attempts", "beacon_candidates",
                                               "beacon_skipped", "planned_time_updates", "cost_per_attempt_us")}
    expected_plan.update(planned_air_us=cfg["planned_waveform_us"],
                         beacon_start=board["beacon_start_slot"], beacon_interval=board["beacon_interval_slots"],
                         budget_enabled=int(bool(board["run_budget_us"])))
    require(headers.get("THESIS_PLAN", {}), expected_plan, "board plan")
    if board["run_budget_us"]:
        budget_s, budget_us = divmod(board["run_budget_us"], 1000000)
        unused_s, unused_us = divmod(cfg["unused_run_budget_us"], 1000000)
        require(headers.get("THESIS_BUDGET", {}),
                {"budget_s": budget_s, "budget_subsecond_us": budget_us,
                 "unused_s": unused_s, "unused_subsecond_us": unused_us}, "board budget")
    if len(rows) != cfg["planned_slots"]:
        raise RuntimeError(f"expected {cfg['planned_slots']} board slots, got {len(rows)}")
    for row in cfg["slots"]:
        slot = row["slot"]
        require(rows.get(slot, {}),
                {"kind": row["kind"], "beacon_candidate": int(row["beacon_candidate"]),
                 "command_id": row.get("command_id", 0), "attempt": row.get("attempt") or 0,
                 "valid_offset_ms": row.get("valid_offset_ms", 0),
                 "execute_offset_ms": row.get("execute_offset_ms", 0)}, f"board slot {slot}")
    require(headers.get("THESIS_STATS", {}),
            {"final": 1, "planned_active_slots": cfg["planned_attempts"] + cfg["planned_time_updates"]},
            "board stats")
    return headers


def decode_commands(cfg: dict, manifest: Path, raw: Path, output: Path) -> dict[str, list[str]]:
    acquisition = cfg["acquisition"]
    result = {}
    for side, module, channel_opt, channel in (
        ("ble", "exadv_rx/receive.py", "--channels", cfg["layout"]["ble_channel"]),
        ("ieee", "zigbee_rx/control_receive.py", "--channel", cfg["layout"]["ieee_channel"]),
    ):
        if side == "ble" and not acquisition["capture_ble"]:
            continue
        argv = [sys.executable, str(ROOT / "python" / module),
                "--thesis-config", str(manifest), "--run-id", str(cfg["board"]["run_id"]),
                "--control-layout", "joint" if cfg["mode"] == "JC" else "separate",
                "--sample-rate", str(acquisition["sample_rate"]), channel_opt, str(channel),
                "--format", "ci8", "--iq-file", str(raw / f"{side}.ci8"),
                "--output", str(output / side / "rx"), "--no-save-iq", "--quiet"]
        if cfg["mode"] == "JC":
            argv.extend(["--control-target-id", "1" if side == "ble" else "2"])
        result[side] = argv
    return result


def _observations(cfg: dict, side: str, packets_path: Path) -> dict:
    field = f"{side}_record_hex"
    wire_side = "ble" if side == "ble" else "zigbee"
    expected = {row["slot"]: uc1_record(bytes.fromhex(row[field]), wire_side, cfg["layout"])
                for row in cfg["slots"] if field in row}
    observations = {}
    conflicts = set()
    with packets_path.open(encoding="utf-8") as stream:
        for line in stream:
            packet = json.loads(line)
            record = packet.get("control_record")
            if not record or record.get("run_id") != cfg["board"]["run_id"]:
                continue
            slot = record["slot_index"]
            reference = expected.get(slot)
            if reference is None:
                continue
            if any(record.get(key) != reference.get(key) for key in SIGNATURE_FIELDS):
                conflicts.add(slot)
                continue
            observations.setdefault(slot, dict(sample_start=packet["sample_start"],
                                               available_sample=packet["available_sample"],
                                               packet_no=packet["packet_no"]))
    return {slot: event for slot, event in observations.items() if slot not in conflicts}



def _quadrants(tasks: list[dict], field: str) -> dict:
    counts = dict(both=0, ble_only=0, ieee_only=0, neither=0)
    keys = {(True, True): "both", (True, False): "ble_only",
            (False, True): "ieee_only", (False, False): "neither"}
    for task in tasks:
        decoded = task[field]
        counts[keys[decoded["ble"], decoded["ieee"]]] += 1
    return counts

def decode(cfg: dict, manifest: Path, raw: Path, output: Path) -> dict:
    raw_summary = json.loads((raw / "capture.json").read_text(encoding="utf-8"))
    acq = cfg["acquisition"]
    if (raw_summary["error"] or raw_summary["manifest_sha256"] != cfg["sha256"]
            or raw_summary["sample_rate"] != acq["sample_rate"] or raw_summary["format"] != "ci8"):
        raise RuntimeError("capture failed or its manifest/format does not match")
    argv = decode_commands(cfg, manifest, raw, output)
    for side in argv:
        metadata = raw_summary["sides"].get(side, {})
        expected = 2 * acq["samples_per_device"]
        if (metadata.get("first_sample_index") != 0 or metadata.get("bytes") != expected
                or metadata.get("returncode") != 0 or (raw / f"{side}.ci8").stat().st_size != expected):
            raise RuntimeError(f"{side} raw input length or origin does not match")
    output.mkdir(exist_ok=False)
    observations = {}
    for side, command in argv.items():
        with (output / f"{side}.decode.log").open("x", encoding="utf-8") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(f"{side} decoding failed, see {log.name}")
        summary = json.loads((output / side / "rx.summary.json").read_text(encoding="utf-8"))
        if (summary["status"] != "complete" or summary["thesis_config_sha256"] != cfg["sha256"]
                or summary["counts"]["samples_processed"] != acq["samples_per_device"]):
            raise RuntimeError(f"{side} did not decode the complete manifest-bound sample stream")
        if side == "ble" and not cfg["layout"]["ble_application"]:
            continue
        observations[side] = _observations(cfg, side, output / side / "rx.packets.jsonl")

    attempts = []
    attempted = {}
    for row in cfg["slots"]:
        if row["kind"] == "silent":
            continue
        slot = row["slot"]
        sides = {side: events.get(slot) for side, events in observations.items()}
        attempt = dict(slot=slot, kind=row["kind"], command_id=row["command_id"],
                       attempt=row["attempt"], observations=sides)
        attempts.append(attempt)
        if row["command_id"]:
            attempted.setdefault(row["command_id"], []).append(sides)
    tasks = []
    paired = "ble" in observations
    for planned in cfg["tasks"]:
        command = planned["command_id"]
        on_air = attempted[command]
        tasks.append(dict(command_id=command,
                          decoded={side: any(row[side] is not None for row in on_air) for side in observations},
                          first_attempt_decoded={side: on_air[0][side] is not None for side in observations},
                          any_same_attempt_joint=(any(all(event is not None for event in row.values())
                                                      for row in on_air) if paired else None)))
    result = dict(manifest_sha256=cfg["sha256"], sample_rate=acq["sample_rate"], attempts=attempts,
                  tasks=tasks, paired_task_counts=_quadrants(tasks, "decoded") if paired else None,
                  first_attempt_paired_task_counts=_quadrants(tasks, "first_attempt_decoded") if paired else None,
                  same_attempt_joint_tasks=sum(task["any_same_attempt_joint"] for task in tasks) if paired else None,
                  ieee_decoded_tasks=sum(task["decoded"]["ieee"] for task in tasks),
                  evidence="independently_decoded_offline")
    _write_json(output / "observations.json", result)
    return result


def run(cfg: dict, output: Path, port: str) -> None:
    output.mkdir(exist_ok=False)
    manifest = output / "manifest.json"
    _write_json(manifest, cfg)
    checked = preflight(cfg, output)
    if checked["error"]:
        raise RuntimeError(checked["error"])
    executable = shutil.which("hackrf_transfer")
    if executable is None:
        raise RuntimeError("hackrf_transfer is not installed")
    board_log = output / "board.board.log"
    job = dict(run_id=cfg["board"]["run_id"], command=cfg["board_command"], output_path=board_log,
               board_duration_s=(cfg["duration_ms"] + 999) // 1000)
    cancel = threading.Event()
    future = None
    raw = output / "raw"
    with open_serial_port(port) as serial, ThreadPoolExecutor(max_workers=1) as workers:
        serial.write_timeout = 1.0

        def on_ready(remaining):
            nonlocal future
            dump_margin_s = max(300.0, 0.5 * cfg["planned_slots"] + 120.0)
            future = workers.submit(execute_serial_run, serial, job, start_timeout_s=remaining,
                                    dump_timeout_margin_s=dump_margin_s,
                                    verify_log=False, cancel_requested=cancel.is_set)

        def check_health():
            if future is not None and future.done():
                future.result()

        captured = None
        try:
            captured = capture(cfg, executable, raw, on_ready=on_ready, check_health=check_health)
            if captured["error"]:
                raise RuntimeError(captured["error"])
        finally:
            if captured is None or captured["error"]:
                cancel.set()
        if future is None:
            raise RuntimeError("capture never handed off to the serial sender")
        board_result = future.result()
    board_result["plan"] = verify_board(cfg, board_log)
    _write_json(output / "board.json", board_result)
    decode(cfg, manifest, raw, output / "decode")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "record", "decode"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--port", help="serial port for record")
    parser.add_argument("--raw", type=Path, help="raw directory for decode")
    args = parser.parse_args(argv)
    try:
        cfg = load(args.manifest)
        if args.action == "preflight":
            args.output.mkdir(exist_ok=False)
            checked = preflight(cfg, args.output)
            if checked["error"]:
                raise RuntimeError(checked["error"])
        elif args.action == "record":
            if not args.port:
                parser.error("record requires --port")
            run(cfg, args.output, args.port)
        else:
            if args.raw is None:
                parser.error("decode requires --raw")
            decode(cfg, args.manifest, args.raw, args.output)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
