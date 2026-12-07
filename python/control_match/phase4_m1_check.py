"""Check the receiver-axis offset using independently decoded IEEE markers."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

from .thesis_analysis import load_run
from .thesis_l1 import capture_input, hardware_offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--reference-us", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.reference_us):
        parser.error("reference must be finite")
    cfg, observations, ledger = load_run(args.run, board=True)
    raw = capture_input(args.run, cfg)
    settings = dict(dc_block_hz=1000, search_radius_samples=4000, min_correlation=0.70)
    windows, slots, rows = [], [], []
    for attempt in observations["attempts"]:
        event = attempt["observations"]["ieee"]
        if event is None:
            rows.append(dict(slot=attempt["slot"], reason="no_ieee_marker"))
            continue
        start = int(event["sample_start"]) - 2000
        end = start + 6000
        if start < 4000 or end + 4000 > cfg["acquisition"]["samples_per_device"]:
            rows.append(dict(slot=attempt["slot"], reason="window_outside_capture"))
            continue
        windows.append([start, end])
        slots.append(attempt["slot"])
    for slot, row in zip(slots, hardware_offsets(cfg, raw, {"windows": windows}, settings)):
        rows.append(dict(slot=slot, **row))
    valid = [r["delay_us"] for r in rows if r.get("delay_us") is not None]
    offset = median(valid) if valid else None
    difference = abs(offset - args.reference_us) if valid else None
    status = "insufficient_markers"
    if len(valid) >= 10:
        status = "offset_anomaly" if difference > 2 else "pass"
    board_pass = (ledger["state"] == "complete" and ledger["completed"] == ledger["planned_active_slots"]
                  and not any(ledger[k] for k in ("failed", "skipped", "dma_timeouts",
                                                  "retune_failures", "deadline_misses")))
    report = dict(run_id=cfg["board"]["run_id"], manifest_sha256=cfg["sha256"],
                  parameters=settings, reference_us=args.reference_us, median_us=offset,
                  absolute_difference_us=difference, minimum_valid_windows=10, threshold_us=2,
                  planned_attempts=len(rows), candidate_windows=len(windows), valid_windows=len(valid),
                  sign_convention="ieee_minus_ble", timing_status=status, board_pass=board_pass,
                  rows=sorted(rows, key=lambda r: r["slot"]))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"run {report['run_id']}: {status}, {len(valid)}/{len(windows)} windows, board_pass={board_pass}")
    return 0 if status == "pass" and board_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
