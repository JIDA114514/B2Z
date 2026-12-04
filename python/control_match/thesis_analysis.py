"""Command-line entry for the four P4 thesis analysis and replay workflows."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from .thesis_config import load
from .thesis_run import verify_board


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fraction(numerator, denominator):
    return {"n": numerator, "N": denominator, "fraction": numerator / denominator if denominator else None}


def load_run(run: Path, *, board: bool = False):
    cfg = load(run / "manifest.json")
    data = read_json(run / "decode/observations.json")
    if data.get("manifest_sha256") != cfg["sha256"] or data.get("sample_rate") != cfg["acquisition"]["sample_rate"]:
        raise ValueError(f"{run}: observations do not match the manifest")
    active = [row for row in cfg["slots"] if row["kind"] != "silent"]
    if [(a["slot"], a["command_id"], a["kind"], a["attempt"]) for a in data["attempts"]] != [
        (r["slot"], r["command_id"], r["kind"], r["attempt"]) for r in active
    ]:
        raise ValueError(f"{run}: planned attempts and observations disagree")
    count = cfg["acquisition"]["samples_per_device"]
    for attempt in data["attempts"]:
        for event in attempt["observations"].values():
            if event is not None and not (0 <= event["sample_start"] <= event["available_sample"] <= count):
                raise ValueError(f"{run}: invalid sample coordinates in slot {attempt['slot']}")
    ledger = read_ledger(run / "board.board.log", cfg) if board else None
    return cfg, data, ledger


def read_ledger(path: Path, cfg: dict) -> dict:
    """Verify board plan and account for every started DMA burst, including failures."""
    headers = verify_board(cfg, path, require_complete=False)
    stats = headers["THESIS_STATS"]
    run_id = str(cfg["board"]["run_id"])
    expected = {row["kind"]: row["air_us"] for row in cfg["burst_table"]}
    bursts = {}
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if not line.startswith("UC1_BURST "):
                continue
            row = dict(part.split("=", 1) for part in line.split()[1:])
            if row["run_id"] != run_id:
                continue
            slot, kind = int(row["slot"]), row["kind"]
            key = slot, kind
            if key in bursts or not 0 <= slot < cfg["planned_slots"] or kind not in expected:
                raise ValueError(f"unexpected or duplicate board burst: {key}")
            for name in ("generated", "attempted", "started", "completed", "timeout",
                         "air_us", "pad_us", "prepared_us", "submit_before_us", "finish_us"):
                row[name] = int(row[name])
            if not 0 <= row["completed"] <= row["started"] <= row["attempted"] <= row["generated"] <= 1:
                raise ValueError(f"inconsistent board burst flags: {key}")
            if row["generated"] and (cfg["slots"][slot]["kind"] == "silent" or row["air_us"] != expected[kind]):
                raise ValueError(f"unexpected waveform in board slot: {key}")
            bursts[key] = row
    if len(bursts) != cfg["planned_slots"] * len(expected):
        raise ValueError("board burst ledger is incomplete")
    sent = [row for row in bursts.values() if row["started"]]
    air = sum(row["air_us"] for row in sent)
    if air != int(stats["submitted_air_us"]):
        raise ValueError("submitted waveform sum disagrees with board stats")
    total = {field: int(stats[field]) for field in ("planned_active_slots", "processed", "completed",
                                                    "failed", "skipped", "beacon_submitted", "beacon_completed")}
    if total["processed"] != total["completed"] + total["failed"] or (
        total["planned_active_slots"] != total["processed"] + total["skipped"]
    ):
        raise ValueError("board slot counters disagree")
    control = headers["CONTROL_PLAN_STATS"]
    return dict(**total, state=control["state"], reached_slots=int(control["reached_slots"]),
                deadline_misses=int(control["deadline_miss"]), retune_failures=int(control["retune_failure"]),
                submitted_air_us=air, submitted_pad_us=sum(row["pad_us"] for row in sent),
                submitted_beacon_air_us=sum(row["air_us"] for row in sent
                                           if cfg["slots"][int(row["slot"])]["kind"] == "beacon"),
                generated_bursts=sum(row["generated"] for row in bursts.values()),
                dma_timeouts=sum(row["timeout"] for row in bursts.values()),
                burst_log_sha256=file_sha256(path))


def _resolve(base: Path, path: str) -> Path:
    return base / path


def rate_run(path: Path, entry: dict, threshold: float) -> dict:
    cfg, data, ledger = load_run(path, board=True)
    captured = read_json(path / "raw/capture.json")
    acquisition = cfg["acquisition"]
    if (captured["manifest_sha256"] != cfg["sha256"] or captured["sample_rate"] != acquisition["sample_rate"]):
        raise ValueError("M2 capture provenance differs from the run manifest")
    capture_quality_passed = (
        captured["error"] is None and captured["all_devices_ready"] and
        captured["sides"]["ieee"]["bytes"] == acquisition["samples_per_device"] * 2 and
        captured["sides"]["ieee"]["returncode"] == 0 and not entry.get("capture_issue"))
    mode = cfg["mode"]
    if mode not in ("pure", "carried", "JC") or cfg["k"] != 1 or cfg["planned_time_updates"]:
        raise ValueError("M2 requires a pure/carried/JC core run with K=1")
    start, end = entry["window_samples"]
    acq = cfg["acquisition"]
    if not (type(start) is type(end) is int and 0 <= start < end <= acq["samples_per_device"]):
        raise ValueError("M2 requires a half-open IEEE sample window within the capture")
    planned = set(entry["planned_task_ids"])
    if not planned or len(planned) != len(entry["planned_task_ids"]) or (
        not planned <= {task["command_id"] for task in cfg["tasks"]}
    ):
        raise ValueError("M2 window needs an explicit unique list of planned tasks")
    decoded = set()
    outside = set()
    for attempt in data["attempts"]:
        command = attempt["command_id"]
        obs = attempt["observations"]["ieee"]
        if command in planned and obs:
            (decoded if start <= obs["sample_start"] < end else outside).add(command)
    seconds = (end - start) / acq["sample_rate"]
    rate = len(decoded) / seconds
    board = cfg["board"]
    config = cfg["analysis"]
    samples = data["attempts"]
    if mode == "JC":
        ble = {a["command_id"] for a in samples if a["command_id"] in planned and a["observations"].get("ble")}
    else:
        ble = None
    cost = cfg["cost_per_attempt_us"]
    return dict(run_id=board["run_id"], manifest_sha256=cfg["sha256"], mode=mode,
                block=config["block"], role=entry["role"], rf_condition=config["rf_condition"],
                period_ms=board["period_ms"], spacing=board["task_spacing_slots"],
                aux_offset_us=board["aux_offset_us"], planned_rate=1000 / (
                    board["period_ms"] * board["task_spacing_slots"]),
                ieee_record_bytes=26 + board["ieee_extra"], ble_extra=board["ble_extra"],
                application_extra_bytes=board["ieee_extra"],
                window_samples=[start, end], observation_seconds=seconds,
                ieee=fraction(len(decoded), len(planned)), decoded_outside_window=len(outside),
                ble=fraction(len(ble), len(planned)) if ble is not None else None,
                joint=fraction(len(decoded & ble), len(planned)) if ble is not None else None,
                commands_per_s=rate, ieee_record_bytes_per_s=rate * (26 + board["ieee_extra"]),
                application_extra_bits_per_s=rate * board["ieee_extra"] * 8,
                model_waveform_only_commands_per_s=1000000 / cost,
                submitted_cost_us=ledger["submitted_air_us"], ledger=ledger,
                capture_quality_passed=capture_quality_passed, capture_issue=entry.get("capture_issue"),
                stable=(capture_quality_passed and ledger["state"] == "complete" and
                        len(decoded) / len(planned) >= threshold and
                        not any(ledger[k] for k in ("failed", "skipped", "dma_timeouts",
                                                   "retune_failures", "deadline_misses"))))


def m2(spec: dict, base: Path) -> dict:
    threshold = spec["minimum_parse_fraction"]
    blocks = spec.get("minimum_blocks", 3)
    if not math.isfinite(threshold) or not 0 < threshold <= 1 or type(blocks) is not int or blocks < 1:
        raise ValueError("invalid M2 stability criteria")
    runs = [rate_run(_resolve(base, r["run"]), r, threshold) for r in spec["runs"]]
    if not runs or len({r["run_id"] for r in runs}) != len(runs):
        raise ValueError("M2 requires distinct physical runs")
    common = {(r["rf_condition"], r["ieee_record_bytes"]) for r in runs}
    if len(common) != 1:
        raise ValueError("compare throughput within a single RF condition and IEEE record length")
    schedule_points = {}
    schedules = {r["aux_offset_us"] for r in runs if r["mode"] != "pure"} or {0}
    for mode in ("pure", "carried", "JC"):
        points = {}
        for row in runs:
            if row["role"] not in ("scan", "confirmation"):
                raise ValueError("M2 role must be scan or confirmation")
            if row["mode"] != mode or row["role"] != "confirmation":
                continue
            if row["block"] is None:
                raise ValueError("M2 confirmation needs an independent block ID")
            key = (row["period_ms"], row["spacing"], row["aux_offset_us"], row["ble_extra"])
            points.setdefault(key, []).append(row)
        for rows in points.values():
            if (len({r["block"] for r in rows}) != len(rows)):
                raise ValueError("M2 confirmation contains multiple runs in one block at a point")
            if len(rows) < blocks or not all(r["stable"] for r in rows):
                continue
            goodput = sum(r["ieee"]["n"] for r in rows) / sum(r["observation_seconds"] for r in rows)
            point = dict(planned_rate=rows[0]["planned_rate"], effective_commands_per_s=goodput,
                         aux_offset_us=rows[0]["aux_offset_us"], run_ids=[r["run_id"] for r in rows])
            for offset in schedules if mode == "pure" else (rows[0]["aux_offset_us"],):
                selected = schedule_points.setdefault(offset, {})
                previous = selected.get(mode)
                if previous is None or (point["planned_rate"], point["effective_commands_per_s"]) > (
                    previous["planned_rate"], previous["effective_commands_per_s"]
                ):
                    selected[mode] = point.copy()
    for selected in schedule_points.values():
        baseline = selected.get("pure", {}).get("effective_commands_per_s")
        for mode in ("carried", "JC"):
            if baseline and mode in selected:
                selected[mode]["reduction_relative_to_pure"] = 1 - selected[mode]["effective_commands_per_s"] / baseline
    model = {}
    for mode in ("carried", "JC"):
        ratios = {1 - (136 + 4 * (r["ieee_record_bytes"] - 26)) * 8 *
                  r["model_waveform_only_commands_per_s"] / 1000000
                  for r in runs if r["mode"] == mode}
        model[mode] = sorted(ratios)
    return dict(runs=runs, minimum_parse_fraction=threshold, minimum_blocks=blocks,
                highest_confirmed_points_by_aux_offset_us=schedule_points, model_waveform_only_reduction_relative_to_pure=model)


def write_result(output: Path, result: dict) -> None:
    output.mkdir(exist_ok=False)
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for key in ("rows", "runs", "pairs"):
        rows = result.get(key)
        if not rows:
            continue
        fields = list(dict.fromkeys(field for row in rows for field in row))
        with (output / f"{key}.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({field: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict))
                                 else value for field, value in row.items()})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("l1-calibrate", "l1-score", "l2", "m2", "m4"))
    parser.add_argument("spec", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise FileExistsError(f"output exists: {args.output}")
        spec = read_json(args.spec)
        base = args.spec.parent
        if args.action.startswith("l1"):
            from .thesis_l1 import calibrate, score
            result = (calibrate if args.action == "l1-calibrate" else score)(spec, base)
        elif args.action == "l2":
            from .thesis_l2 import replay
            result = replay(spec, base)
        elif args.action == "m4":
            from .thesis_l2 import score_strategy
            result = score_strategy(spec, base)
        else:
            result = m2(spec, base)
        result.update(analysis=args.action, spec_sha256=file_sha256(args.spec))
        write_result(args.output, result)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
