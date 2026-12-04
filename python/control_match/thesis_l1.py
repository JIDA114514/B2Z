"""L1 receiver-axis calibration and independent JC/SC marker-spacing measurement."""
from __future__ import annotations

import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.signal import correlate

from .thesis_analysis import file_sha256, fraction, load_run, read_json
from .thesis_config import load
from .thesis_run import _observations, decode_commands

SIGN = "ieee_minus_ble"
DECODER_FIELDS = {
    "ble": ("dc_block_hz", "sync_threshold", "timing_retry", "channel_cutoff_hz"),
    "ieee": ("dc_block_hz", "cutoff_hz", "cfo_hz", "demod", "symbol_order", "soft_retry",
             "preamble_max_distance"),
}


def _dsp_settings(side, summary):
    return {field: summary["config"][field] for field in DECODER_FIELDS[side]}


def binding(cfg: dict) -> dict:
    a = cfg["acquisition"]
    return dict(sample_rate=a["sample_rate"], ble_serial=a["ble_serial"], ieee_serial=a["ieee_serial"],
                clock_master_serial=a["clock_master_serial"], lna=a["lna"], vga=a["vga"],
                center_hz=2410000000, sign_convention=SIGN)


def capture_input(run: Path, cfg: dict):
    file = run / "raw/capture.json"
    capture = read_json(file)
    expected = 2 * cfg["acquisition"]["samples_per_device"]
    if (capture["manifest_sha256"] != cfg["sha256"] or capture["error"] or
        capture["sample_rate"] != cfg["acquisition"]["sample_rate"] or capture["format"] != "ci8" or
        not capture["slave_armed"] or not capture["all_devices_ready"]):
        raise ValueError(f"{run}: L1 requires a completed common-trigger capture")
    for side in ("ble", "ieee"):
        meta = capture["sides"][side]
        if (meta["frequency_hz"] != 2410000000 or meta["first_sample_index"] != 0 or
                meta["returncode"] != 0 or meta["bytes"] != expected or
                (file.parent / f"{side}.ci8").stat().st_size != expected):
            raise ValueError(f"{run}: invalid {side} L1 sample file or center frequency")
    check = read_json(run / "preflight.json")
    if check["manifest_sha256"] != cfg["sha256"] or check["clock"] != "external_reference_verified_after_rx_probe" or check["error"]:
        raise ValueError(f"{run}: missing verified common frequency reference")
    return file.parent


def distribution(values):
    if not values:
        return dict(n=0, mean_us=None, sd_us=None, median_us=None, abs_p50_us=None,
                    abs_p95_us=None, abs_p99_us=None, min_us=None, max_us=None)
    abs_values = np.abs(values)
    return dict(n=len(values), mean_us=float(np.mean(values)),
                sd_us=float(np.std(values, ddof=1)) if len(values) > 1 else None,
                median_us=float(np.median(values)), abs_p50_us=float(np.quantile(abs_values, .5)),
                abs_p95_us=float(np.quantile(abs_values, .95)), abs_p99_us=float(np.quantile(abs_values, .99)),
                min_us=float(min(values)), max_us=float(max(values)))


def correlation_lag(reference, search) -> tuple[float, float]:
    """Search includes symmetric lag margins. Positive lag means IEEE arrives later."""
    count = len(reference)
    if count < 3 or len(search) < count or (len(search) - count) % 2:
        raise ValueError("invalid correlation windows")
    margin = (len(search) - count) // 2
    energy = float(np.vdot(reference, reference).real)
    totals = np.concatenate(([0.0], np.cumsum(np.abs(search) ** 2, dtype=np.float64)))
    window_energy = totals[count:] - totals[:-count]
    denom = np.sqrt(np.maximum(energy * window_energy, 0))
    amp = np.abs(correlate(search, reference, mode="valid", method="fft"))
    scores = np.divide(amp, denom, out=np.zeros_like(amp), where=denom > 0).clip(0, 1)
    peak = int(np.argmax(scores))
    if peak in (0, len(scores) - 1):
        raise ValueError("correlation peak is on the search boundary")
    left, center, right = scores[peak - 1:peak + 2]
    curvature = left - 2 * center + right
    fraction_sample = 0.5 * (left - right) / curvature if curvature < 0 else 0.0
    return peak - margin + float(fraction_sample), float(center)


def hardware_offsets(cfg, raw, entry, implementation):
    from ..zigbee_rx.dsp import IQDCBlocker

    fs = cfg["acquisition"]["sample_rate"]
    margin = implementation["search_radius_samples"]
    min_corr = implementation["min_correlation"]
    dc = implementation["dc_block_hz"]
    if type(margin) is not int or margin < 1 or not 0 < min_corr <= 1 or not 0 <= dc < fs / 2:
        raise ValueError("invalid L1 correlation parameters")
    buffers = {side: np.memmap(raw / f"{side}.ci8", mode="r", dtype=np.int8).reshape(-1, 2)
               for side in ("ble", "ieee")}
    rows = []
    # Process identical context on both axes, including the same DC blocker warm-up.
    warmup = math.ceil(8 * fs / (2 * math.pi * dc)) if dc else 0
    for start, end in entry["windows"]:
        lower = max(0, start - margin - warmup)
        if not (type(start) is type(end) is int and margin <= start < end <= len(buffers["ble"]) - margin):
            raise ValueError("L1 window including correlation margin must fit both captures")
        segments = {}
        for side, array in buffers.items():
            values = array[lower:end + margin].astype(np.float32)
            segments[side] = IQDCBlocker(fs, dc).feed((values[:, 0] + 1j * values[:, 1]) / 128)
        report = dict(start_sample=start, end_sample=end, delay_us=None, correlation=None)
        try:
            lag, peak = correlation_lag(segments["ble"][start-lower:end-lower],
                                        segments["ieee"][start-margin-lower:end+margin-lower])
            report["correlation"] = peak
            if peak >= min_corr:
                report["delay_us"] = lag * 1e6 / fs
            else:
                report["reason"] = "correlation_below_threshold"
        except ValueError as exc:
            report["reason"] = str(exc)
        rows.append(report)
    return rows


def decoder_offsets(run, cfg, raw, entry, implementation):
    """Use the same IQ file on both decoder chains, with external marker spacing."""
    if cfg["mode"] != "JC" or entry["source_side"] not in ("ble", "ieee"):
        raise ValueError("decoder calibration needs a JC vector and an identified IQ source")
    known = entry["known_marker_spacing_us"]
    evidence = entry["known_spacing_evidence"]
    if not math.isfinite(known) or known <= 0 or not evidence:
        raise ValueError("decoder calibration needs independently specified spacing and provenance")
    same_iq = raw / (entry["source_side"] + ".ci8")
    with tempfile.TemporaryDirectory(prefix="b2z-l1-vector-") as temp:
        directory = Path(temp)
        commands = decode_commands(cfg, run / "manifest.json", raw, directory)
        events = {}
        settings = {}
        for side, argv in commands.items():
            argv[argv.index("--iq-file") + 1] = str(same_iq)
            idx = argv.index("--control-target-id")
            del argv[idx:idx+2]
            argv += ["--dc-block-hz", str(implementation["dc_block_hz"])]
            result = subprocess.run(argv, capture_output=True, text=True)
            if result.returncode:
                raise RuntimeError(f"same IQ decode {side} failed: {result.stderr}")
            events[side] = _observations(cfg, side, directory / side / "rx.packets.jsonl")
            settings[side] = _dsp_settings(side, read_json(directory / side / "rx.summary.json"))
    slots = entry["slots"]
    if not slots or len(set(slots)) != len(slots) or not set(slots) <= {
        row["slot"] for row in cfg["slots"] if row["kind"] != "silent"
    }:
        raise ValueError("decoder vector needs unique preselected active slots")
    rows = []
    for slot in slots:
        ble = events["ble"].get(slot)
        ieee = events["ieee"].get(slot)
        delay = None if ble is None or ieee is None else (
            (ieee["sample_start"] - ble["sample_start"]) * 1e6 / cfg["acquisition"]["sample_rate"] - known)
        rows.append(dict(slot=slot, delay_us=delay, known_spacing_us=known, known_spacing_evidence=evidence))
    return rows, settings


def calibrate(spec: dict, base: Path) -> dict:
    implementation = spec["correlation"]
    rows = []
    recognized = {}
    selected_binding = None
    estimates = {}
    decoder_settings = None
    holdout_ids = set()
    calibration_ids = set()
    for component, role in (("hardware", "fit"), ("decoder", "fit"),
                            ("hardware", "holdout"), ("decoder", "holdout")):
        vector_estimates = []
        key = component if role == "fit" else f"{component}_holdout"
        entries = spec.get(key, [])
        used = set()
        for entry in entries:
            run = base / entry["run"]
            cfg = load(run / "manifest.json")
            run_id = cfg["board"]["run_id"]
            if run_id in used:
                raise ValueError("aggregate calibration windows/slots once per run and component")
            used.add(run_id)
            recognized[run_id] = cfg["sha256"]
            (calibration_ids if role == "fit" else holdout_ids).add(run_id)
            selected_binding = selected_binding or binding(cfg)
            if selected_binding != binding(cfg):
                raise ValueError("calibration inputs use different acquisition settings or receiver roles")
            raw = capture_input(run, cfg)
            if component == "hardware":
                residuals = hardware_offsets(cfg, raw, entry, implementation)
            else:
                residuals, settings = decoder_offsets(run, cfg, raw, entry, implementation)
                if decoder_settings is None:
                    decoder_settings = settings
                elif decoder_settings != settings:
                    raise ValueError("decoder calibration runs use different DSP settings")
            for row in residuals:
                rows.append(dict(run_id=run_id, component=component, role=role, **row))
            valid = [r["delay_us"] for r in residuals if r["delay_us"] is not None]
            if role == "fit" and not valid:
                raise ValueError(f"no valid {key} calibration observation for run {run_id}")
            if valid:
                vector_estimates.append(float(np.median(valid)))
        if role == "fit":
            if not vector_estimates:
                raise ValueError(f"need independent vectors for {component} offset")
            estimates[component + "_offset_us"] = float(np.median(vector_estimates))
        else:
            corrected = [r["delay_us"] - estimates[component + "_offset_us"] for r in rows
                         if r["component"] == component and r["role"] == role and r["delay_us"] is not None]
            estimates[component + "_holdout"] = distribution(corrected)
    if calibration_ids & holdout_ids:
        raise ValueError("calibration fit and holdout runs must be disjoint")
    return dict(schema="b2z_l1_calibration_v1", binding=selected_binding, correlation=implementation,
                fit_run_ids=sorted(calibration_ids), holdout_run_ids=sorted(holdout_ids),
                input_hashes=recognized, decoder_settings=decoder_settings, rows=rows, **estimates)


def require_calibration(cfg, calibration):
    if calibration["schema"] != "b2z_l1_calibration_v1" or binding(cfg) != calibration["binding"]:
        raise ValueError("L1 calibration differs from the run's receiver roles/settings")
    if cfg["board"]["run_id"] in calibration["fit_run_ids"]:
        raise ValueError("scoring a calibration fit run would leak calibration data")
    return calibration["hardware_offset_us"] + calibration["decoder_offset_us"]


def require_decoder_settings(path, cfg, calibration):
    for side in ("ble", "ieee"):
        rx = read_json(path / f"decode/{side}/rx.summary.json")
        if (rx["thesis_config_sha256"] != cfg["sha256"] or rx["status"] != "complete" or
                _dsp_settings(side, rx) != calibration["decoder_settings"][side] or
                rx["config"]["sample_rate"] != cfg["acquisition"]["sample_rate"]):
            raise ValueError("decode processing differs from L1 calibration settings")


def _corrected(path, calibration):
    cfg, data, _ = load_run(path)
    capture_input(path, cfg)
    if cfg["mode"] not in ("JC", "SC"):
        raise ValueError("L1 marker scores require JC or SC on the same carrier")
    fs = cfg["acquisition"]["sample_rate"]
    correction = require_calibration(cfg, calibration)
    require_decoder_settings(path, cfg, calibration)
    rows = []
    for attempt in data["attempts"]:
        pair = attempt["observations"]
        both = bool(pair["ieee"] and pair["ble"])
        gap = (pair["ieee"]["sample_start"] - pair["ble"]["sample_start"]) * 1e6 / fs if both else None
        rows.append(dict(slot=attempt["slot"], command_id=attempt["command_id"], kind=attempt["kind"],
                         observed_gap_us=gap, corrected_gap_us=gap - correction if both else None))
    return cfg, rows


def score(spec: dict, base: Path) -> dict:
    cal_path = base / spec["calibration"]
    calibration = read_json(cal_path)
    sc_nominals = {}
    rows = []
    summaries = []
    used = set()

    def sc_key(cfg):
        v = cfg["board"]
        return tuple(v[field] for field in ("ble_extra", "ieee_extra", "aux_offset_us", "period_ms"))

    for run in spec.get("sc_pilot_runs", []):
        cfg, raw = _corrected(base / run, calibration)
        run_id = cfg["board"]["run_id"]
        values = [row["corrected_gap_us"] for row in raw if row["corrected_gap_us"] is not None]
        if cfg["mode"] != "SC" or not values or run_id in used:
            raise ValueError("SC nominal needs distinct pilot runs and matched markers")
        used.add(run_id)
        sc_nominals.setdefault(sc_key(cfg), []).append((run_id, float(np.median(values))))
    for run in spec["runs"]:
        cfg, measured = _corrected(base / run, calibration)
        run_id = cfg["board"]["run_id"]
        if run_id in used:
            raise ValueError("L1 pilot and evaluated runs must be distinct")
        used.add(run_id)
        pilots = sc_nominals.get(sc_key(cfg), [])
        nominal = (cfg["layout"]["marker_offset_us"] if cfg["mode"] == "JC" else
                   float(np.median([value for _, value in pilots])) if pilots else None)
        for row in measured:
            gap = row["corrected_gap_us"]
            rows.append(dict(run_id=run_id, **row, nominal_us=nominal,
                             residual_us=gap - nominal if gap is not None and nominal is not None else None))
        valid = [r for r in measured if r["corrected_gap_us"] is not None]
        gaps = [r["corrected_gap_us"] for r in valid]
        summaries.append(dict(run_id=run_id, manifest_sha256=cfg["sha256"], mode=cfg["mode"],
                              block=cfg["analysis"]["block"], nominal_us=nominal,
                              nominal_pilot_runs=[rid for rid, _ in pilots] if cfg["mode"] == "SC" else [],
                              paired_active_slots=fraction(len(valid), len(measured)),
                              paired_tasks=fraction(len({r["command_id"] for r in valid if r["command_id"]}),
                                                    len(cfg["tasks"])),
                              unmatched_active_slots=len(measured)-len(valid),
                              corrected_gap=distribution(gaps), residual=distribution(
                                  [gap - nominal for gap in gaps] if nominal is not None else [])))
    return dict(calibration_sha256=file_sha256(cal_path), runs=summaries, rows=rows,
                sign_convention=SIGN, evidence="common_reference_independent_receivers",
                uncertainty_reference={key: calibration[key] for key in ("hardware_holdout", "decoder_holdout")})
