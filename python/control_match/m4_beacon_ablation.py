"""Post-hoc M4 ablation on saved decoder events. Run as a single-process CLI."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

from . import thesis_l2 as l2
from .n5_observation import ObservationClock
from .thesis_analysis import file_sha256, load_run, read_json
from .thesis_l1 import require_calibration, require_decoder_settings

ROOT = Path(__file__).resolve().parents[1] / "experiments/phase4_m4_20261208"
# use beacon updates, candidate gap (including reacquisition), stale age, in seconds
ARMS = {"A": (True, 10, 10), "B": (False, 10, 10),
        "C": (False, 15, 10), "D": (False, 15, 15)}
STATUSES = ("usable", "rejected", "over_tolerance", "unknown_truth", "not_decoded")
SIDES = l2.SIDES


class GapClock(ObservationClock):
    """Vary the two timeouts without changing the frozen clock or its fit rules."""

    def __init__(self, *args, candidate_s, stale_s):
        super().__init__(*args)
        self.max_gap = candidate_s * self.config.sample_rate
        self.stale_ms = stale_s * 1000
        self.outliers = []

    def advance(self, sample):
        self.progress = sample
        if self.points and self.state in ("tracking", "holdover", "stale"):
            age = self.sender_ms(sample) - self.latest_ref_ms
            self.transition("stale" if age > self.stale_ms else "holdover" if age > 2000 else "tracking")
        if (self.state == "reacquiring" and self.last_candidate_available is not None
                and sample - self.last_candidate_available > self.max_gap):
            self.candidate = None
            self.transition("stale")

    def observe(self, slot, ref_ms, packet_start_sample):
        # Apply the candidate expiry here, then delegate all point acceptance,
        # fitting and model promotion to the original receiver. Suppress its
        # fixed 10 s recheck only while this candidate is still within budget.
        last = self.last_candidate_available
        if (self.state in ("acquiring", "reacquiring") and last is not None
                and self.progress - last <= self.max_gap):
            self.last_candidate_available = None
        try:
            status = super().observe(slot, ref_ms, packet_start_sample)
            if status == "clock_outlier":
                self.outliers.append(slot)
            return status
        finally:
            # Ignored/rejected points do not refresh the candidate timestamp.
            if self.last_candidate_available is None:
                self.last_candidate_available = last


def run_clocks(cfg, attempts, probes, bias, policy, settings, *, original=False):
    use_beacons, gap, stale = settings
    inputs = [a for a in attempts if a["slot"] not in probes and (a["command_id"] or use_beacons)]
    allowed = {a["slot"] for a in inputs}
    transform = l2.ClockTransform(0, 0, 0, 0, 0)
    clocks = {}
    outliers = {}
    # Scope the factory to this synchronous call. No modifications to the
    # archived L2 implementation, input verification or on-disk observations.
    def factory(settings, registration):
        if original:
            return ObservationClock(settings, registration)
        clock = GapClock(settings, registration, candidate_s=gap, stale_s=stale)
        outliers[settings.side] = clock.outliers
        return clock

    with patch.object(l2, "ObservationClock", factory):
        for side in SIDES:
            out = l2.side_replay(cfg, inputs, side, transform, [], bias[side], probes, policy)
            for decisions in out["decisions"].values():
                for d in decisions:
                    if not set(d["training_slots"]) <= allowed:
                        raise ValueError("forbidden training slot")
            clocks[side] = out
    return clocks, outliers


def score(decisions, truth, fs, tolerance):
    chosen = next((d for d in decisions if d["accepted"]), decisions[-1] if decisions else None)
    prediction = chosen["local_prediction"] if chosen else None
    error = (prediction - truth) * 1e6 / fs if prediction is not None and truth is not None else None
    return dict(decoded=bool(decisions), decision=chosen, predicted_sample=prediction,
                truth_sample=truth, error_us=error,
                passes_local_tolerance=None if error is None else abs(error) <= tolerance)


def classify(sides):
    if not all(s["decoded"] for s in sides):
        return "not_decoded"
    if not all(s["decision"]["accepted"] for s in sides):
        return "rejected"
    passes = [s["passes_local_tolerance"] for s in sides]
    if False in passes:
        return "over_tolerance"
    return "unknown_truth" if None in passes else "usable"


def tasks_for(cfg, clocks, truth, policy, idle):
    fs = cfg["acquisition"]["sample_rate"]
    for task in cfg["tasks"]:
        cid = task["command_id"]
        sides = {s: score(clocks[s]["decisions"].get(cid, []), truth[cid][s], fs,
                          policy["side_tolerance_us"][s]) for s in SIDES}
        left, right = [sides[s]["predicted_sample"] for s in SIDES]
        cross = (right - left) * 1e6 / fs if None not in (left, right) else None
        yield dict(command_id=cid, first_after_idle=cid in idle, status=classify(list(sides.values())),
                   cross_difference_us=cross, **sides)


def check_baseline(rows, frozen, run_id):
    for row in rows:
        ref = frozen[run_id, row["command_id"]]
        if (ref["status"] != row["status"] or ref["first_after_idle"] != str(row["first_after_idle"])
                or any(json.loads(ref[s]) != row[s] for s in SIDES)
                or (float(ref["cross_difference_us"]) if ref["cross_difference_us"] else None)
                != row["cross_difference_us"]):
            raise ValueError(f"frozen baseline differs: {run_id}, command {row['command_id']}")


def diagnostics(attempts, clocks, cfg, outliers):
    """Describe timestamp discontinuities without changing any inputs or decisions."""
    fs = cfg["acquisition"]["sample_rate"]
    period = cfg["board"]["period_ms"]
    for s in SIDES:
        events = [(a["slot"], a["observations"][s]["sample_start"]) for a in attempts
                  if a["observations"].get(s)]
        steps = [((y - x) * 1000 / fs - (j - i) * period, i, j)
                 for (i, x), (j, y) in zip(events, events[1:])]
        step, prev, curr = max(steps, key=lambda item: abs(item[0]))
        trans = clocks[s]["transitions"]
        first = next((t for t in trans if t["observation_state"] == "tracking"), None)
        yield dict(side=s, first_tracking_s=first["local_sample"] / fs if first else None,
                   first_fit_last_slot=first["training_slots"][-1] if first else None,
                   max_step_signed_ms=round(step, 6), previous_slot=prev, current_slot=curr,
                   clock_outliers=clocks[s]["update_counts"].get("clock_outlier", 0),
                   outlier_slots=" ".join(map(str, outliers["ble" if s == "ble" else "zigbee"])))


def summarize(rows):
    counts = Counter(r["status"] for r in rows)
    result = dict(n=len(rows), **{k: counts[k] for k in STATUSES},
                  admitted=sum(counts[k] for k in ("usable", "unknown_truth", "over_tolerance")))
    for s in SIDES:
        ds = [r[s]["decision"] or {} for r in rows]
        result[s + "_admitted"] = sum(d.get("accepted", False) for d in ds)
        result[s + "_predicted"] = sum(d.get("local_prediction") is not None for d in ds)
    for name, values in (("ble", [r["ble"]["error_us"] for r in rows]),
                         ("ieee", [r["ieee"]["error_us"] for r in rows]),
                         ("cross", [r["cross_difference_us"] for r in rows])):
        errors = [abs(v) for v in values if v is not None]
        result[name + "_n"] = len(errors)
        result[name + "_abs_p95_us"] = round(float(np.percentile(errors, 95)), 4) if errors else None
        result[name + "_abs_max_us"] = round(max(errors), 4) if errors else None
    return result


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, separators=(",", ":")) if isinstance(v, dict) else v
                             for k, v in row.items()})


def experiment(output):
    if output.exists() or ROOT in output.resolve().parents:
        raise ValueError("choose a new output directory outside the frozen batch")
    records, traces, files, checks = [], [], [], []
    compared = 0
    beacon_control = {}
    cal = ROOT / "l1_fit/summary.json"
    calibration = read_json(cal)
    files.append(cal)
    for block in (1, 2, 3):
        key = f"blk{block}_tol500_nocross"
        spec_file = ROOT / "m4_specs" / (key + ".json")
        baseline = ROOT / "analysis_m4" / key / "rows.csv"
        files.extend([spec_file, baseline])
        spec = read_json(spec_file)
        with baseline.open(encoding="utf-8") as f:
            frozen = {(int(r["run_id"]), int(r["command_id"])): r for r in csv.DictReader(f)}
        policy = spec["policy"]
        if (policy != dict(mode="local", local_margin_us=50, drift_bound_ppm=20,
                           side_tolerance_us=dict(ble=500, ieee=500)) or spec.get("cross_tolerance_us") is not None):
            raise ValueError("unexpected policy")
        for kind, source in (("with", "B4"), ("without", "silent")):
            path = (spec_file.parent / spec["pairs"][0][kind]).resolve()
            cfg, data, _ = load_run(path, board=True)
            run_id = cfg["board"]["run_id"]
            fs = cfg["acquisition"]["sample_rate"]
            files.extend(path / p for p in ["manifest.json", "decode/observations.json", "board.board.log",
                                             "decode/ble/rx.summary.json", "decode/ieee/rx.summary.json"])
            bias = {"ble": 0, "ieee": require_calibration(cfg, calibration) * fs / 1e6}
            require_decoder_settings(path, cfg, calibration)
            idle = l2._idle_targets(cfg, spec["minimum_idle_ms"])
            if (cfg["mode"] != "JC" or len(cfg["tasks"]) != 16 or idle != list(range(2, 17))
                    or cfg["analysis"]["block"] != block
                    or cfg["planned_time_updates"] != (99 if source == "B4" else 0)):
                raise ValueError("unexpected task plan")
            attempts = data["attempts"]
            truth, probes = l2._reference_targets(cfg, attempts, bias, {})
            for arm in ("ABCD" if source == "B4" else "BCD"):
                tags = dict(source=source, arm=arm, block=block, run_id=run_id)
                args = cfg, attempts, probes, bias, policy
                clocks, outliers = run_clocks(*args, ARMS[arm])
                if arm in "AB" and clocks != run_clocks(*args, ARMS[arm], original=True)[0]:
                    raise ValueError("10 s control diverges from original clock")
                if arm == "A":
                    # Ignore post-send stale transitions for this command-level control.
                    relaxed, _ = run_clocks(*args, (True, 15, 15))
                    beacon_control[run_id] = {
                        s: clocks[s]["decisions"] == relaxed[s]["decisions"] for s in SIDES}
                rows = list(tasks_for(cfg, clocks, truth, policy, idle))
                if arm == ("A" if source == "B4" else "B"):
                    check_baseline(rows, frozen, run_id)
                    compared += len(rows)
                records.extend(dict(**tags, **r) for r in rows)
                traces.append(dict(**tags, sides=clocks))
                checks.extend(dict(**tags, **d) for d in diagnostics(attempts, clocks, cfg, outliers))
    summaries = []
    for source, arm in dict.fromkeys((r["source"], r["arm"]) for r in records):
        for block in (1, 2, 3, "all"):
            pool = [r for r in records if r["source"] == source and r["arm"] == arm
                    and block in ("all", r["block"])]
            for scope, lower, upper in (("idle", 2, 16), ("full", 1, 16),
                                        ("early", 2, 7), ("late", 8, 16)):
                selected = [r for r in pool if lower <= r["command_id"] <= upper]
                summaries.append(dict(source=source, arm=arm, block=block, scope=scope, **summarize(selected)))
    output.mkdir(parents=True)
    write_csv(output / "tasks.csv", records)
    write_csv(output / "summary.csv", summaries)
    write_csv(output / "diagnostics.csv", checks)
    with (output / "traces.jsonl").open("x", encoding="utf-8") as f:
        for trace in traces:
            print(json.dumps(trace, separators=(",", ":"), allow_nan=False), file=f)
    provenance = dict(arms={arm: dict(beacons=b, candidate_s=g, stale_s=t) for arm, (b, g, t) in ARMS.items()},
                      baseline_tasks_checked=compared, policy=policy,
                      beacon_decisions_unchanged_at_15s=beacon_control,
                      inputs={p.relative_to(ROOT).as_posix(): file_sha256(p) for p in files},
                      code={name: file_sha256(Path(__file__).parent / name) for name in
                            [Path(__file__).name, "thesis_analysis.py", "thesis_l1.py", "thesis_l2.py",
                             "n5_observation.py", "control_engine.py", "thesis_config.py", "thesis_run.py"]})
    (output / "inputs.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    experiment(parser.parse_args().output_dir)
