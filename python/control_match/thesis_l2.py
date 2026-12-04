"""L2 causal receiver-clock perturbation and M4 task-level policy scoring."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby
import math
from pathlib import Path
import random

from .control_engine import EngineConfig
from .n5_observation import ObservationClock
from .thesis_analysis import file_sha256, fraction, load_run, read_json
from .thesis_l1 import capture_input, distribution, require_calibration, require_decoder_settings

SIDES = ("ble", "ieee")


@dataclass(frozen=True)
class ClockTransform:
    """Monotone sample coordinates with a continuous integrated frequency ramp."""
    initial_samples: float
    initial_ppm: float
    delta_ppm: float
    ramp_start: float
    ramp_end: float

    def __post_init__(self):
        values = (self.initial_samples, self.initial_ppm, self.delta_ppm, self.ramp_start, self.ramp_end)
        if not all(map(math.isfinite, values)) or self.ramp_start < 0 or self.ramp_end < self.ramp_start or (
            self.delta_ppm and self.ramp_end == self.ramp_start
        ) or min(self.initial_ppm, self.initial_ppm + self.delta_ppm) <= -1e6:
            raise ValueError("invalid clock transform or nonpositive sample rate")

    def forward(self, sample: float) -> float:
        x = max(0.0, sample - self.ramp_start)
        width = self.ramp_end - self.ramp_start
        ramp = min(x, width)
        ramp_integral = (0.5 * ramp * ramp / width + x - ramp) if width else 0.0
        return self.initial_samples + sample * (1 + self.initial_ppm / 1e6) + self.delta_ppm * ramp_integral / 1e6

    def inverse(self, local_sample: float) -> float:
        y = local_sample - self.initial_samples
        slopes = (1 + self.initial_ppm / 1e6, 1 + (self.initial_ppm + self.delta_ppm) / 1e6)
        lo, hi = sorted((y / slopes[0], y / slopes[1]))
        for _ in range(52):
            mid = (lo + hi) / 2
            if self.forward(mid) < local_sample:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


def _configuration(cfg, settings, rng):
    fs = cfg["acquisition"]["sample_rate"]
    offset = settings.get("initial_offset_us", 0.0)
    if isinstance(offset, list):
        lo, hi = offset
        if not lo <= hi:
            raise ValueError("initial offset bounds must be ordered")
        offset = rng.uniform(lo, hi)
    ramp = settings.get("ramp_s", [0.0, 0.0])
    model = ClockTransform(offset * fs / 1e6, settings.get("initial_ppm", 0.0),
                           settings.get("delta_ppm", 0.0), ramp[0] * fs, ramp[1] * fs)
    windows = settings.get("mask_windows_s", [])
    prev = 0
    for begin, end in windows:
        if not (math.isfinite(begin) and math.isfinite(end) and prev <= begin < end):
            raise ValueError("L2 mask windows must be finite, ordered and disjoint")
        prev = end
    return model, windows


def _phase(seconds, mask_windows):
    if any(left <= seconds < right for left, right in mask_windows):
        return "masked"
    return "recovery" if mask_windows and seconds >= mask_windows[0][1] else "tracking"


def _reference_targets(cfg, attempts, axis_bias, explicit):
    """Keep observations at E on the scoring side; their slots never train the model."""
    p = cfg["board"]["period_ms"]
    fs = cfg["acquisition"]["sample_rate"]
    marker = cfg["layout"]["marker_offset_us"] * fs / 1e6
    by_slot = {row["slot"]: row for row in attempts}
    probes = set()
    truth = {}
    for task in cfg["tasks"]:
        cid = task["command_id"]
        at = task["execute_at_ms"]
        at_slot = at // p
        probes.add(at_slot)
        observed = by_slot.get(at_slot, {}).get("observations", {})
        truth[cid] = {}
        for side in SIDES:
            row = observed.get(side)
            if str(cid) in explicit:
                value = explicit[str(cid)]
                if not math.isfinite(value) or not 0 <= value < cfg["acquisition"]["samples_per_device"]:
                    raise ValueError("independent E reference must lie inside the common sample axis")
                truth[cid][side] = value
            elif at % p == 0 and row is not None:
                corrected = row["sample_start"] - axis_bias[side] - (marker if side == "ieee" else 0)
                truth[cid][side] = corrected
            else:
                truth[cid][side] = None
    return truth, probes


def side_replay(cfg: dict, attempts: list[dict], side: str, transform: ClockTransform,
                mask_windows: list, axis_bias: float, probes: set[int], policy: dict) -> dict:
    """The receiver sees local coordinates and release order; truth and inverse stay outside."""
    fs = cfg["acquisition"]["sample_rate"]
    period = cfg["board"]["period_ms"]
    settings = EngineConfig(side="zigbee" if side == "ieee" else "ble",
                            run_id=cfg["board"]["run_id"], sample_rate=fs,
                            target_ids=frozenset([2 if side == "ieee" else 1]),
                            uc1_config={"layout": cfg["layout"]})
    acquisition_spacing_ms = policy.get("candidate_min_interval_ms", 600)
    if type(acquisition_spacing_ms) is not int or acquisition_spacing_ms < 0:
        raise ValueError("invalid acquisition interval")
    clock = ObservationClock(settings, {"period_ms": period, "probes": probes,
                                        "candidate_min_interval_ms": acquisition_spacing_ms,
                                        "candidates": {settings.side: {r["slot"] for r in attempts} - probes}})
    margin = policy["local_margin_us"]
    tolerance = policy["side_tolerance_us"][side]
    drift_bound = policy["drift_bound_ppm"]
    if any(not math.isfinite(x) or x < 0 for x in (margin, tolerance, drift_bound)):
        raise ValueError("invalid L2 local envelope or tolerance")
    mode = policy["mode"]
    if mode not in ("local", "strict", "immediate"):
        raise ValueError("unknown L2 gate mode")
    tasks = {task["command_id"]: task for task in cfg["tasks"]}
    inputs = []
    for attempt in attempts:
        event = attempt["observations"].get(side)
        if event is None:
            continue
        start = event["sample_start"] - axis_bias
        available = event["available_sample"] - axis_bias
        phase = _phase(start / fs, mask_windows)
        hidden_update = phase == "masked"
        inputs.append((transform.forward(available), attempt["slot"], transform.forward(start),
                       hidden_update, phase, attempt["command_id"]))
    decisions = defaultdict(list)
    state_counts = Counter()
    # Independent sample progress checks holdover/stale even between decoded packets.
    progress_step = fs / 10
    next_progress = transform.forward(-axis_bias)

    def advance(available):
        nonlocal next_progress
        while next_progress < available:
            clock.advance(next_progress)
            next_progress += progress_step
        clock.advance(available)
        if next_progress == available:
            next_progress += progress_step

    # Updates released together share the model fitted before that decoder block.
    for available, group in groupby(sorted(inputs), key=lambda event: event[0]):
        advance(available)
        block = list(group)
        for _, slot, start, _, phase, command in block:
            if not command:
                continue
            task = tasks[command]
            target = task["execute_at_ms"]
            fitted = bool(clock.points)
            prediction = clock.predict_sample(target) if fitted else None
            target_age_ms = max(0.0, target - clock.latest_ref_ms) if fitted else None
            envelope = (margin + clock.residual_ms * 1000 + target_age_ms * drift_bound / 1000
                        if fitted else None)
            if mode == "immediate":
                accepted, reason = True, "immediate"
            elif mode == "strict":
                accepted, reason = False, "external_reference_unknown"
            elif not fitted:
                accepted, reason = False, "no_prediction"
            elif clock.state not in ("tracking", "holdover"):
                accepted, reason = False, clock.state
            elif prediction <= available:
                accepted, reason = False, "target_elapsed"
            elif envelope > tolerance:
                accepted, reason = False, "local_envelope_exceeds_tolerance"
            else:
                accepted, reason = True, "local_gate"
            sample = available if mode == "immediate" else prediction
            decisions[command].append(dict(slot=slot, accepted=accepted, reason=reason,
                                          available_local_sample=available, local_prediction=sample,
                                          state=clock.state, phase=phase, target_update_age_ms=target_age_ms,
                                          local_envelope_us=envelope, model_version=clock.version,
                                          training_slots=list(clock.points)))
        for _, slot, start, hidden, _, _ in block:
            if hidden:
                state_counts["masked_update"] += 1
                continue
            status = clock.observe(slot, slot * period, start)
            state_counts[status] += 1
    advance(transform.forward(cfg["acquisition"]["samples_per_device"] - axis_bias))
    return dict(decisions=dict(decisions), transitions=clock.transitions, update_counts=dict(state_counts))


def replay_run(run: Path, calibration: dict, spec: dict, *, source_mode="controlled_timestamp_replay") -> dict:
    cfg, data, _ = load_run(run)
    if cfg["mode"] != "JC":
        raise ValueError("thesis time-eligible replay currently requires JC")
    capture_input(run, cfg)
    offset = require_calibration(cfg, calibration)
    require_decoder_settings(run, cfg, calibration)
    fs = cfg["acquisition"]["sample_rate"]
    axis_bias = {"ble": 0.0, "ieee": offset * fs / 1e6}
    explicit = spec.get("target_truth_samples", {})
    if explicit and not spec.get("target_truth_source"):
        raise ValueError("explicit E references require evidence provenance")
    targets, probe_slots = _reference_targets(cfg, data["attempts"], axis_bias, explicit)
    probe_slots.update(spec.get("held_out_slots", []))
    rng = random.Random(spec.get("seed", 0))
    transforms = {}
    output = {}
    policy = spec["policy"]
    for side in SIDES:
        transform, windows = _configuration(cfg, spec["clocks"][side], rng)
        transforms[side] = transform
        output[side] = side_replay(cfg, data["attempts"], side, transform, windows,
                                  axis_bias[side], probe_slots, policy)
    rows = []
    required_sides = spec.get("required_sides", list(SIDES))
    if not required_sides or len(set(required_sides)) != len(required_sides) or not set(required_sides) <= set(SIDES):
        raise ValueError("required_sides must be a nonempty subset of BLE/IEEE")
    cross = spec.get("cross_tolerance_us")
    if cross is not None and (len(required_sides) != 2 or not math.isfinite(cross) or cross < 0):
        raise ValueError("cross-side tolerance requires both sides and a nonnegative threshold")
    for task in cfg["tasks"]:
        cid = task["command_id"]
        details = {}
        for side in SIDES:
            decisions = output[side]["decisions"].get(cid, [])
            # One decision per logical task, with retry allowed after an earlier rejection.
            chosen = next((d for d in decisions if d["accepted"]), decisions[-1] if decisions else None)
            prediction = chosen["local_prediction"] if chosen else None
            common = transforms[side].inverse(prediction) if prediction is not None else None
            truth = targets[cid][side]
            error = (common - truth) * 1e6 / fs if common is not None and truth is not None else None
            details[side] = dict(decoded=bool(decisions), decision=chosen, predicted_sample=common,
                                 truth_sample=truth, error_us=error,
                                 passes_local_tolerance=abs(error) <= policy["side_tolerance_us"][side]
                                 if error is not None else None)
        left, right = (details[side]["predicted_sample"] for side in SIDES)
        difference = (right - left) * 1e6 / fs if left is not None and right is not None else None
        scoped = [details[side] for side in required_sides]
        decoded = all(d["decoded"] for d in scoped)
        admitted = decoded and all(d["decision"]["accepted"] for d in scoped)
        missing = admitted and any(d["error_us"] is None for d in scoped)
        over = admitted and (any(d["passes_local_tolerance"] is False for d in scoped)
                             or (cross is not None and difference is not None and abs(difference) > cross))
        deadline = "unknown" if decoded else "not_decoded"
        status = ("not_decoded" if not decoded else "rejected" if not admitted else
                  "over_tolerance" if over else "unknown_truth" if missing else "usable")
        rows.append(dict(command_id=cid, execute_at_ms=task["execute_at_ms"], deadline=deadline,
                         status=status, cross_difference_us=difference,
                         scoped_phase={side: details[side]["decision"]["phase"]
                                       if details[side]["decision"] else None for side in required_sides},
                         ble=details["ble"], ieee=details["ieee"]))
    quality = {
        side: dict(planned=len(rows), decoded=sum(r[side]["decoded"] for r in rows),
                   no_prediction=sum(r[side]["decoded"] and r[side]["predicted_sample"] is None for r in rows),
                   no_truth=sum(r[side]["truth_sample"] is None for r in rows),
                   gated_out=sum(r[side]["decoded"] and not r[side]["decision"]["accepted"] for r in rows))
        for side in required_sides}
    return dict(run_id=cfg["board"]["run_id"], block=cfg["analysis"]["block"], policy=policy,
                required_side_quality=quality,
                manifest_sha256=cfg["sha256"], evidence=source_mode, required_sides=required_sides,
                cross_tolerance_us=cross, rows=rows, outcomes=dict(Counter(r["status"] for r in rows)),
                target_truth_source=spec.get("target_truth_source", "held-out observed RF marker at the target slot"),
                held_out_slots=sorted(probe_slots),
                transforms={side: vars(transform) for side, transform in transforms.items()}, sides=output)


def replay(spec: dict, base: Path) -> dict:
    cal_path = base / spec["calibration"]
    result = replay_run(base / spec["run"], read_json(cal_path), spec)
    result["calibration_sha256"] = file_sha256(cal_path)
    result["error_us_by_side_and_phase"] = {
        side: {phase: distribution([r[side]["error_us"] for r in result["rows"]
                                    if r["scoped_phase"].get(side) == phase and r[side]["error_us"] is not None])
               for phase in ("tracking", "masked", "recovery")}
        for side in result["required_sides"]}
    result["scoped_phase_counts"] = {
        side: dict(Counter((r["scoped_phase"].get(side) or "no_observation") + "/" + r["status"]
                           for r in result["rows"]))
        for side in result["required_sides"]
    }
    return result


def _idle_targets(cfg, minimum_idle_ms):
    previous = 0
    rows = []
    p = cfg["board"]["period_ms"]
    for task in cfg["tasks"]:
        first = task["first_slot"] * p
        if first - previous >= minimum_idle_ms:
            rows.append(task["command_id"])
        previous = (task["first_slot"] + task["attempts"] - 1) * p
    return rows


def score_strategy(spec: dict, base: Path) -> dict:
    """Compare paired no-beacon and fixed-grid runs using precisely the same policy."""
    cal_path = base / spec["calibration"]
    cal = read_json(cal_path)
    idle = spec["minimum_idle_ms"]
    if not math.isfinite(idle) or idle <= 0 or spec["policy"]["mode"] != "local":
        raise ValueError("M4 timing comparison needs a positive idle criterion and frozen local gate")
    common_fields = ("period_ms", "tasks", "ble_extra", "ieee_extra", "mode_code", "profile_code",
                     "task_spacing_slots", "valid_slots", "execute_slots", "aux_offset_us", "run_budget_us")
    used_runs = set()
    used_blocks = set()
    pairs = []
    rows = []
    totals = {"without": Counter(), "with": Counter()}
    common_grid = None
    for pair in spec["pairs"]:
        inputs = {arm: load_run(base / pair[arm], board=True) for arm in ("without", "with")}
        first, second = (inputs[arm][0] for arm in ("without", "with"))
        one, two = first["board"], second["board"]
        block = first["analysis"]["block"]
        if block is None or block != second["analysis"]["block"] or block in used_blocks:
            raise ValueError("M4 requires distinct independent blocks with both arms in each block")
        if (first["profile"] != "sparse" or second["profile"] != "sparse" or
                any(one[key] != two[key] for key in common_fields) or first["k"] != second["k"] or
                first["tasks"] != second["tasks"] or
                first["analysis"]["rf_condition"] != second["analysis"]["rf_condition"] or not one["run_budget_us"]):
            raise ValueError("M4 paired runs must share tasks, timing, RF conditions, K and a nonzero run budget")
        if first["beacon_candidates"] or not second["planned_time_updates"]:
            raise ValueError("M4 pair does not contain both the silent and fixed-beacon arms")
        grid = (two["beacon_start_slot"], two["beacon_interval_slots"])
        if common_grid is not None and common_grid != grid:
            raise ValueError("M4 uses one frozen beacon grid across the independent blocks")
        common_grid = grid
        used_blocks.add(block)
        idle_targets = _idle_targets(first, idle)
        if not idle_targets:
            raise ValueError("no planned task satisfies the predeclared idle criterion")
        pair_result = dict(block=block, first_after_idle_tasks=idle_targets)
        for arm, (cfg, _, ledger) in inputs.items():
            run_id = cfg["board"]["run_id"]
            if run_id in used_runs:
                raise ValueError("M4 requires different physical runs, not repeated scoring of one capture")
            used_runs.add(run_id)
            local_spec = dict(spec)
            evidence_ref = pair.get("target_references", {}).get(arm)
            if evidence_ref:
                reference = read_json(base / evidence_ref)
                local_spec["target_truth_samples"] = reference["target_truth_samples"]
                local_spec["target_truth_source"] = reference["target_truth_source"]
            else:
                local_spec["target_truth_samples"] = {}
            # M4 uses recorded conditions. The controlled distortion matrix belongs to L2.
            local_spec["clocks"] = {side: {} for side in SIDES}
            result = replay_run(base / pair[arm], cal, local_spec, source_mode="recorded_time_software_gate")
            success = result["outcomes"].get("usable", 0)
            initial = sum(row["status"] == "usable" for row in result["rows"]
                          if row["command_id"] in idle_targets)
            air = ledger["submitted_air_us"]
            summary = totals[arm]
            summary.update(initial_usable=initial, initial_planned=len(idle_targets), usable=success,
                           planned=len(cfg["tasks"]), submitted_waveform_us=air,
                           submitted_beacon_waveform_us=ledger["submitted_beacon_air_us"])
            pair_result[arm] = dict(run_id=run_id, manifest_sha256=cfg["sha256"],
                                    usable_first=fraction(initial, len(idle_targets)),
                                    usable_all=fraction(success, len(cfg["tasks"])),
                                    unit_success_waveform_us=air / success if success else None,
                                    submitted_waveform_us=air, planned_waveform_us=cfg["planned_waveform_us"],
                                    unused_submitted_budget_us=cfg["board"]["run_budget_us"] - air,
                                    planned_beacons=cfg["planned_time_updates"], outcomes=result["outcomes"],
                                    ledger=ledger)
            rows.extend(dict(run_id=run_id, block=block, arm=arm,
                             first_after_idle=row["command_id"] in idle_targets, **row)
                        for row in result["rows"])
        pair_result["first_usable_fraction_difference"] = (
            pair_result["with"]["usable_first"]["fraction"] - pair_result["without"]["usable_first"]["fraction"])
        pairs.append(pair_result)
    if not pairs:
        raise ValueError("no M4 pairs")
    pooled = {}
    for arm, counts in totals.items():
        pooled[arm] = dict(counts, first_usable=fraction(counts["initial_usable"], counts["initial_planned"]),
                           all_usable=fraction(counts["usable"], counts["planned"]),
                           unit_success_waveform_us=counts["submitted_waveform_us"] / counts["usable"]
                           if counts["usable"] else None)
    return dict(calibration_sha256=file_sha256(cal_path), policy=spec["policy"], pairs=pairs, rows=rows,
                pooled=pooled, required_sides=spec.get("required_sides", list(SIDES)),
                cross_tolerance_us=spec.get("cross_tolerance_us"),
                evidence="recorded_runs_with_offline_policy_scoring")
