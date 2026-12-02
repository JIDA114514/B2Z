#!/usr/bin/env python3
"""Read-only offline cross-attempt fragment recovery replay (LC-X) for UC1 C3 runs.

Evaluates archived P4 Point B LC captures (B-K1: 2739/2746/2761; B-Q6000: 2742/2743/2764)
without modifying any source experiment directory or frozen P5 summary.

For each planned task (command_id), independently tracks:
  - orig: original single-attempt C3 reassembly (CRC-16 + full task-plan & test-fill check)
  - index_union: raw index coverage (whether all F layout-matching indices {0..F-1} appeared)
  - conflicts: same-slot duplicate, C3 metadata (total/count), cross-slot projected content,
               and multi-sender conflicts (audited even on partially received tasks)
  - raw_invariant_only: raw cross-attempt splicing of invariant middle fragments (no projection)
  - lcx: slot-normalized cross-attempt recovery requiring zero conflicts, real terminal CRC-16
         validation via uc1_record() on received bytes, AND post-CRC command-plan & test-fill match

Strictly excludes background non-experiment BLE frame counts and undefined board software timings.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

try:
    from .compact import uc1_record
    from .uc1_config import digest as uc1_config_digest
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from control_match.compact import uc1_record
    from control_match.uc1_config import digest as uc1_config_digest

T_CRIT_DF2 = 4.302652729911275  # 95% two-sided t critical value for df=2
REPO_ROOT = Path(__file__).resolve().parents[2]
EXP_ROOT = REPO_ROOT / "python" / "experiments"
DEFAULT_P5_RUNS_CSV = EXP_ROOT / "p5_freeze_20261124" / "p5_p4_runs.csv"

P4_POINT_B_RUNS = {
    "k1": {
        "LC": (2739, 2746, 2761),
        "JC": (2737, 2748, 2765),
    },
    "q6000": {
        "LC": (2742, 2743, 2764),
        "JC": (2740, 2745, 2762),
    },
}


def _rel_or_str(path: Path) -> str:
    resolved = path.resolve()
    return str(resolved.relative_to(REPO_ROOT)) if resolved.is_relative_to(REPO_ROOT) else str(path)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def _exp_dir(run_id: int, exp_root: Path = EXP_ROOT) -> Path:
    matches = sorted(exp_root.glob(f"*_run{run_id}"))
    if len(matches) != 1:
        raise FileNotFoundError(f"expected 1 experiment dir for run {run_id}, found {matches}")
    return matches[0]


def _quadrant(ble_ok: bool, ieee_ok: bool) -> str:
    if ble_ok and ieee_ok:
        return "both"
    if ble_ok:
        return "ble_only"
    if ieee_ok:
        return "zigbee_only"
    return "neither"


def _unit_cost(submitted_us: int, joint_ok: int) -> float | None:
    if joint_ok <= 0:
        return None
    return submitted_us / joint_ok


def _mean_sd_pct(values: list[float]) -> tuple[float, float]:
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, 0.0
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    return mean, math.sqrt(var)


def _paired_t_ci_df2(diffs: list[float]) -> dict:
    if len(diffs) != 3:
        raise ValueError(f"expected 3 paired block differences for df=2, got {len(diffs)}")
    mean, sd = _mean_sd_pct(diffs)
    se = sd / math.sqrt(3.0)
    half = T_CRIT_DF2 * se
    return {
        "n_blocks": 3,
        "df": 2,
        "t_crit_95": T_CRIT_DF2,
        "block_diffs_pp": diffs,
        "mean_pp": mean,
        "sd_pp": sd,
        "se_pp": se,
        "min_pp": min(diffs),
        "max_pp": max(diffs),
        "ci95_low_pp": mean - half,
        "ci95_high_pp": mean + half,
        "crosses_zero": (mean - half) <= 0.0 <= (mean + half),
        "exceeds_plus_minus_100": (mean - half) < -100.0 or (mean + half) > 100.0,
    }


def _extract_c3_fragment(
    packet: dict,
    *,
    allowed_kinds: tuple[str, ...],
) -> tuple[dict | None, str | None]:
    """Parse one C3 fragment from a decoded BLE packet row without mutating input."""
    if not packet.get("crc_ok") or packet.get("kind") not in allowed_kinds:
        return None, None
    ext = packet.get("extended") or {}
    ads = ext.get("ad_structures") or []
    candidates = [
        bytes.fromhex(ad["data_hex"])[2:]
        for ad in ads
        if ad.get("type") == 255 and ad.get("company_id") == 65535 and len(ad.get("data_hex", "")) >= 4
    ]
    if not candidates:
        return None, None
    if len(candidates) != 1:
        return None, "multiple_manufacturer_ads"
    raw = candidates[0]
    if not raw or raw[0] != 0xC3:
        return None, None
    if len(raw) < 16:
        return None, "c3_fragment_header"
    if raw[1] != 1:
        return None, "c3_fragment_version"
    run_id, slot_index, command_id, frag_index, frag_count, total_len = struct.unpack(
        "<HIIBBB", raw[2:15]
    )
    expected_count = (total_len + 11) // 12
    expected_chunk = min(12, total_len - frag_index * 12)
    chunk = raw[15:]
    if (
        run_id == 0
        or not 28 <= total_len <= 52
        or frag_count != expected_count
        or frag_index >= frag_count
        or expected_chunk <= 0
        or len(chunk) != expected_chunk
    ):
        return None, "c3_fragment_shape"
    sender = (ext.get("adva") or "").upper()
    if not sender:
        return None, "fragment_sender"
    return (
        {
            "sender": sender,
            "run_id": run_id,
            "slot_index": slot_index,
            "command_id": command_id,
            "fragment_index": frag_index,
            "fragment_count": frag_count,
            "total_len": total_len,
            "chunk": chunk,
            "sample_time_s": float(packet["sample_time_s"]),
        },
        None,
    )


def _check_decoded_against_plan(
    decoded: dict,
    *,
    layout: dict,
    expected_task: dict | None,
) -> tuple[bool, str | None]:
    """Verify independently CRC-validated UC1 BLE record against planned task & test fill."""
    if (
        decoded.get("wire_format") != "UC1"
        or decoded.get("wire_version") != 1
        or decoded.get("version_type") != 0x11
    ):
        return False, "wire_format_mismatch"
    if decoded.get("extra_len") != int(layout["ble_extra"]):
        return False, "extra_len_mismatch"
    if decoded.get("period_ms") != int(layout["period_ms"]):
        return False, "period_mismatch"
    if not decoded.get("test_fill_ok", False):
        return False, "test_fill_mismatch"
    if expected_task is not None:
        if (
            decoded["target_id"] != int(expected_task["ble_target"])
            or decoded["opcode"] != int(expected_task["ble_opcode"])
            or decoded["arg"] != int(expected_task["ble_arg"])
            or decoded["valid_until_ms"] != int(expected_task["valid_until_ms"])
            or decoded["execute_at_ms"] != int(expected_task["execute_at_ms"])
        ):
            return False, "command_plan_mismatch"
    return True, None


def evaluate_task_fragments(
    fragments: list[dict],
    *,
    run_id: int,
    command_id: int,
    planned_slots: tuple[int, ...],
    frag_count: int,
    total_len: int,
    layout: dict,
    expected_task: dict | None = None,
) -> dict:
    """Evaluate original same-slot C3, index union, conflicts, raw splice, and LC-X for one task.

    Index coverage (index_union_ok), conflict flags (same-slot duplicate, C3 metadata,
    cross-slot projected content, multi-sender), and valid recovery (orig/raw_invariant/lcx)
    are tracked separately. Partial tasks still undergo full cross-slot conflict inspection.
    Never reconstructs missing bytes from deterministic test fill; command-plan and test-fill
    checks execute strictly after independent byte assembly and CRC-16/CCITT-FALSE pass.
    """
    if frag_count < 3 or total_len < 28 or total_len > 52:
        raise ValueError(f"unsupported fragmented UC1 C3 shape: count={frag_count}, total={total_len}")
    if total_len - (frag_count - 1) * 12 < 2:
        raise ValueError("terminal fragment must contain the 2-byte app_crc16")

    by_sender: dict[str, list[dict]] = {}
    for frag in fragments:
        by_sender.setdefault(frag["sender"], []).append(frag)

    if not by_sender:
        return {
            "senders": [],
            "fragments_received": 0,
            "metadata_mismatch_fragments": 0,
            "unique_indices_count": 0,
            "unique_indices": [],
            "slots_with_fragments": [],
            "same_slot_duplicate_conflict": False,
            "metadata_conflict": False,
            "projected_content_conflict": False,
            "multi_sender_conflict": False,
            "has_any_conflict": False,
            "crc_failure_after_projection": False,
            "plan_mismatch_after_crc": False,
            "test_fill_mismatch_after_crc": False,
            "orig_ble_ok": False,
            "orig_valid_slots": [],
            "index_union_ok": False,
            "raw_invariant_only_ok": False,
            "lcx_ble_ok": False,
            "lcx_verified_terminal_slots": [],
            "lcx_plan_match_ok": None,
            "lcx_test_fill_ok": None,
            "lcx_reason": "no_fragments",
        }

    sender_results = [
        _evaluate_single_sender_task(
            sender,
            s_frags,
            run_id=run_id,
            command_id=command_id,
            planned_slots=planned_slots,
            frag_count=frag_count,
            total_len=total_len,
            layout=layout,
            expected_task=expected_task,
        )
        for sender, s_frags in sorted(by_sender.items())
    ]

    multi_sender_conflict = len(sender_results) > 1
    same_slot_dup = any(r["same_slot_duplicate_conflict"] for r in sender_results)
    meta_conflict = any(r["metadata_conflict"] for r in sender_results)
    proj_conflict = any(r["projected_content_conflict"] for r in sender_results)
    crc_fail = any(r["crc_failure_after_projection"] for r in sender_results)
    plan_mismatch = any(r["plan_mismatch_after_crc"] for r in sender_results)
    fill_mismatch = any(r["test_fill_mismatch_after_crc"] for r in sender_results)
    orig_ok = any(r["orig_ble_ok"] for r in sender_results)
    orig_slots = sorted({s for r in sender_results for s in r["orig_valid_slots"]})
    # Raw index union requires one single sender to cover all F indices (never splice across senders)
    index_union_ok = any(r["index_union_ok"] for r in sender_results)

    if multi_sender_conflict:
        # Check if multiple senders recovered conflicting task semantics; fail closed on multi-sender conflict.
        recovered_semantics = {
            r["lcx_semantics"] for r in sender_results if r["lcx_ble_ok"] and r["lcx_semantics"] is not None
        }
        if len(recovered_semantics) > 1:
            proj_conflict = True
        best = max(
            sender_results,
            key=lambda r: (r["index_union_ok"], r["unique_indices_count"], r["fragments_received"]),
        )
        return {
            "senders": sorted(by_sender),
            "fragments_received": len(fragments),
            "metadata_mismatch_fragments": sum(r["metadata_mismatch_fragments"] for r in sender_results),
            "unique_indices_count": best["unique_indices_count"],
            "unique_indices": best["unique_indices"],
            "slots_with_fragments": sorted({s for r in sender_results for s in r["slots_with_fragments"]}),
            "same_slot_duplicate_conflict": same_slot_dup,
            "metadata_conflict": meta_conflict,
            "projected_content_conflict": proj_conflict,
            "multi_sender_conflict": True,
            "has_any_conflict": True,
            "crc_failure_after_projection": crc_fail,
            "plan_mismatch_after_crc": plan_mismatch,
            "test_fill_mismatch_after_crc": fill_mismatch,
            "orig_ble_ok": orig_ok,
            "orig_valid_slots": orig_slots,
            "index_union_ok": index_union_ok,
            "raw_invariant_only_ok": False,
            "lcx_ble_ok": False,
            "lcx_verified_terminal_slots": [],
            "lcx_plan_match_ok": None,
            "lcx_test_fill_ok": None,
            "lcx_reason": "multi_sender_conflict",
        }

    chosen = sender_results[0]
    has_any_conflict = same_slot_dup or meta_conflict or proj_conflict
    return {
        "senders": sorted(by_sender),
        "fragments_received": len(fragments),
        "metadata_mismatch_fragments": chosen["metadata_mismatch_fragments"],
        "unique_indices_count": chosen["unique_indices_count"],
        "unique_indices": chosen["unique_indices"],
        "slots_with_fragments": chosen["slots_with_fragments"],
        "same_slot_duplicate_conflict": same_slot_dup,
        "metadata_conflict": meta_conflict,
        "projected_content_conflict": proj_conflict,
        "multi_sender_conflict": False,
        "has_any_conflict": has_any_conflict,
        "crc_failure_after_projection": crc_fail,
        "plan_mismatch_after_crc": plan_mismatch,
        "test_fill_mismatch_after_crc": fill_mismatch,
        "orig_ble_ok": orig_ok,
        "orig_valid_slots": orig_slots,
        "index_union_ok": index_union_ok,
        "raw_invariant_only_ok": chosen["raw_invariant_only_ok"],
        "lcx_ble_ok": chosen["lcx_ble_ok"],
        "lcx_verified_terminal_slots": chosen["lcx_verified_terminal_slots"],
        "lcx_plan_match_ok": chosen["lcx_plan_match_ok"],
        "lcx_test_fill_ok": chosen["lcx_test_fill_ok"],
        "lcx_reason": chosen["lcx_reason"],
    }


def _evaluate_single_sender_task(
    sender: str,
    s_frags: list[dict],
    *,
    run_id: int,
    command_id: int,
    planned_slots: tuple[int, ...],
    frag_count: int,
    total_len: int,
    layout: dict,
    expected_task: dict | None,
) -> dict:
    # Step 1: Separate C3 metadata-mismatched fragments from layout-matching fragments.
    # Following C3 rules, any (total, count) mismatch within an attempt/task raises metadata_conflict
    # and invalidates that slot for same-attempt reassembly as well as LC-X recovery.
    matching_frags: list[dict] = []
    metadata_conflict_slots: set[int] = set()
    metadata_mismatch_count = 0
    for frag in s_frags:
        if frag["fragment_count"] != frag_count or frag["total_len"] != total_len:
            metadata_mismatch_count += 1
            metadata_conflict_slots.add(frag["slot_index"])
        else:
            matching_frags.append(frag)
    metadata_conflict = metadata_mismatch_count > 0

    # Step 2: Raw index coverage across planned attempts (independent of duplicate/metadata conflicts)
    observed_indices = sorted({f["fragment_index"] for f in matching_frags})
    index_union_ok = len(observed_indices) == frag_count
    slots_with_fragments = sorted({f["slot_index"] for f in s_frags})

    # Step 3: Group layout-matching fragments by (slot, idx) and detect same-slot duplicate conflicts
    by_slot_idx: dict[tuple[int, int], set[bytes]] = {}
    for frag in matching_frags:
        by_slot_idx.setdefault((frag["slot_index"], frag["fragment_index"]), set()).add(frag["chunk"])

    same_slot_conflict_slots: set[int] = set()
    same_slot_duplicate_conflict = False
    clean_by_slot: dict[int, dict[int, bytes]] = {}
    clean_by_idx: dict[int, list[tuple[int, bytes]]] = {}

    for (slot, idx), chunks in sorted(by_slot_idx.items()):
        if len(chunks) > 1:
            same_slot_duplicate_conflict = True
            same_slot_conflict_slots.add(slot)
        else:
            clean_by_slot.setdefault(slot, {})[idx] = next(iter(chunks))

    poisoned_slots = same_slot_conflict_slots | metadata_conflict_slots
    for slot, idx_map in sorted(clean_by_slot.items()):
        if slot in poisoned_slots:
            continue
        for idx, chunk in sorted(idx_map.items()):
            clean_by_idx.setdefault(idx, []).append((slot, chunk))

    # Step 4: Unconditionally audit cross-slot projected content conflicts across ALL received
    # clean fragments (even when some fragment indices are missing!).
    projected_conflict = False
    f0_invariants: set[tuple[bytes, bytes]] = set()
    periods: set[int] = set()
    if 0 in clean_by_idx:
        for s0, f0 in clean_by_idx[0]:
            embedded_slot = struct.unpack("<I", f0[4:8])[0]
            if embedded_slot != s0:
                projected_conflict = True
            periods.add(struct.unpack("<H", f0[8:10])[0])
            f0_invariants.add((f0[:4], f0[8:12]))
        if len(periods) != 1 or len(f0_invariants) != 1 or next(iter(periods)) == 0:
            projected_conflict = True

    period_for_check = (
        next(iter(periods))
        if (len(periods) == 1 and next(iter(periods)) > 0)
        else int(layout["period_ms"])
    )

    middle_chunks: dict[int, bytes] = {}
    for mid in range(2, frag_count - 1):
        if mid in clean_by_idx:
            vals = {chunk for _, chunk in clean_by_idx[mid]}
            if len(vals) != 1:
                projected_conflict = True
            else:
                middle_chunks[mid] = next(iter(vals))

    f1_invariants: set[tuple[bytes, bytes]] = set()
    abs_ve_set: set[tuple[int, int]] = set()
    if 1 in clean_by_idx:
        for s1, f1 in clean_by_idx[1]:
            f1_invariants.add((f1[:7], f1[11:12]))
            v_off, e_off = struct.unpack("<HH", f1[7:11])
            ref_ms = s1 * period_for_check
            abs_ve_set.add((ref_ms + v_off, ref_ms + e_off))
        if len(f1_invariants) != 1 or len(abs_ve_set) != 1:
            projected_conflict = True

    term_idx = frag_count - 1
    if term_idx in clean_by_idx:
        term_prefixes = {chunk[:-2] for _, chunk in clean_by_idx[term_idx]}
        if len(term_prefixes) != 1:
            projected_conflict = True

    # Step 5: Original single-attempt C3 reassembly (CRC-16 + identity + full command-plan check)
    orig_valid_slots: list[int] = []
    for slot in planned_slots:
        if slot in poisoned_slots:
            continue
        idx_map = clean_by_slot.get(slot, {})
        if len(idx_map) == frag_count:
            record = b"".join(idx_map[i] for i in range(frag_count))
            try:
                decoded = uc1_record(record, "ble", layout=layout)
            except ValueError:
                continue
            if (decoded["run_id"], decoded["slot_index"], decoded["command_id"]) != (
                run_id,
                slot,
                command_id,
            ):
                continue
            plan_ok, _ = _check_decoded_against_plan(decoded, layout=layout, expected_task=expected_task)
            if plan_ok:
                orig_valid_slots.append(slot)
    orig_ble_ok = len(orig_valid_slots) > 0

    has_any_conflict = same_slot_duplicate_conflict or metadata_conflict or projected_conflict
    clean_complete_indices = len(clean_by_idx) == frag_count

    # Step 6: Raw invariant-only cross-attempt splice (f0, f1, f_{F-1} all from one clean slot; borrow 2..F-2)
    raw_invariant_only_ok = False
    if index_union_ok and (not has_any_conflict) and clean_complete_indices:
        for slot in planned_slots:
            if slot in poisoned_slots:
                continue
            idx_map = clean_by_slot.get(slot, {})
            if 0 in idx_map and 1 in idx_map and term_idx in idx_map:
                parts = [idx_map[0], idx_map[1]]
                parts.extend(middle_chunks[mid] for mid in range(2, term_idx))
                parts.append(idx_map[term_idx])
                record = b"".join(parts)
                try:
                    decoded = uc1_record(record, "ble", layout=layout)
                except ValueError:
                    continue
                if (decoded["run_id"], decoded["slot_index"], decoded["command_id"]) != (
                    run_id,
                    slot,
                    command_id,
                ):
                    continue
                plan_ok, _ = _check_decoded_against_plan(decoded, layout=layout, expected_task=expected_task)
                if plan_ok:
                    raw_invariant_only_ok = True
                    break

    # Step 7: Full LC-X slot-normalized cross-attempt recovery (zero conflicts + real CRC-16 + plan match)
    if not index_union_ok:
        reason = (
            "metadata_conflict"
            if metadata_conflict
            else "same_slot_duplicate_conflict"
            if same_slot_duplicate_conflict
            else "projected_content_conflict"
            if projected_conflict
            else "missing_fragment_indices"
        )
        return {
            "sender": sender,
            "fragments_received": len(s_frags),
            "metadata_mismatch_fragments": metadata_mismatch_count,
            "unique_indices_count": len(observed_indices),
            "unique_indices": observed_indices,
            "slots_with_fragments": slots_with_fragments,
            "same_slot_duplicate_conflict": same_slot_duplicate_conflict,
            "metadata_conflict": metadata_conflict,
            "projected_content_conflict": projected_conflict,
            "crc_failure_after_projection": False,
            "plan_mismatch_after_crc": False,
            "test_fill_mismatch_after_crc": False,
            "orig_ble_ok": orig_ble_ok,
            "orig_valid_slots": orig_valid_slots,
            "index_union_ok": False,
            "raw_invariant_only_ok": False,
            "lcx_ble_ok": False,
            "lcx_verified_terminal_slots": [],
            "lcx_plan_match_ok": None,
            "lcx_test_fill_ok": None,
            "lcx_semantics": None,
            "lcx_reason": reason,
        }

    if has_any_conflict or not clean_complete_indices:
        reason = (
            "metadata_conflict"
            if metadata_conflict
            else "same_slot_duplicate_conflict"
            if same_slot_duplicate_conflict
            else "projected_content_conflict"
        )
        return {
            "sender": sender,
            "fragments_received": len(s_frags),
            "metadata_mismatch_fragments": metadata_mismatch_count,
            "unique_indices_count": len(observed_indices),
            "unique_indices": observed_indices,
            "slots_with_fragments": slots_with_fragments,
            "same_slot_duplicate_conflict": same_slot_duplicate_conflict,
            "metadata_conflict": metadata_conflict,
            "projected_content_conflict": projected_conflict,
            "crc_failure_after_projection": False,
            "plan_mismatch_after_crc": False,
            "test_fill_mismatch_after_crc": False,
            "orig_ble_ok": orig_ble_ok,
            "orig_valid_slots": orig_valid_slots,
            "index_union_ok": True,
            "raw_invariant_only_ok": raw_invariant_only_ok,
            "lcx_ble_ok": False,
            "lcx_verified_terminal_slots": [],
            "lcx_plan_match_ok": None,
            "lcx_test_fill_ok": None,
            "lcx_semantics": None,
            "lcx_reason": reason,
        }

    f0_head, f0_tail = next(iter(f0_invariants))
    f1_head, f1_tail = next(iter(f1_invariants))
    abs_v, abs_e = next(iter(abs_ve_set))
    period_ms = next(iter(periods))
    verified_slots: list[int] = []
    semantics_set = set()
    test_fill_results: set[bool] = set()
    crc_failed = False
    plan_mismatch = False
    fill_mismatch = False
    plan_failure_reason: str | None = None

    for s_t, f_t in clean_by_idx[term_idx]:
        ref_t = s_t * period_ms
        v_proj = abs_v - ref_t
        e_proj = abs_e - ref_t
        if not (0 <= v_proj <= 0xFFFF and 0 <= e_proj <= 0xFFFF):
            crc_failed = True
            break
        f0_proj = f0_head + struct.pack("<I", s_t) + f0_tail
        f1_proj = f1_head + struct.pack("<HH", v_proj, e_proj) + f1_tail
        parts = [f0_proj, f1_proj]
        parts.extend(middle_chunks[mid] for mid in range(2, term_idx))
        parts.append(f_t)
        record = b"".join(parts)
        try:
            decoded = uc1_record(record, "ble", layout=layout)
        except ValueError:
            crc_failed = True
            break
        if (
            decoded["run_id"] != run_id
            or decoded["slot_index"] != s_t
            or decoded["command_id"] != command_id
            or decoded["valid_until_ms"] != abs_v
            or decoded["execute_at_ms"] != abs_e
        ):
            crc_failed = True
            break
        test_fill_results.add(bool(decoded["test_fill_ok"]))
        plan_ok, p_reason = _check_decoded_against_plan(
            decoded, layout=layout, expected_task=expected_task
        )
        if not plan_ok:
            if p_reason == "test_fill_mismatch":
                fill_mismatch = True
            else:
                plan_mismatch = True
            plan_failure_reason = p_reason
            break
        verified_slots.append(s_t)
        semantics_set.add(
            (
                decoded["target_id"],
                decoded["opcode"],
                decoded["arg"],
                decoded["valid_until_ms"],
                decoded["execute_at_ms"],
                decoded["extra_hex"],
            )
        )

    lcx_ble_ok = (
        not crc_failed
        and not plan_mismatch
        and not fill_mismatch
        and len(verified_slots) == len(clean_by_idx[term_idx])
        and len(semantics_set) == 1
    )
    if lcx_ble_ok:
        lcx_reason = "ok"
        plan_match_flag: bool | None = True
    elif crc_failed:
        lcx_reason = "crc_or_semantic_failure"
        plan_match_flag = None
    elif fill_mismatch or plan_mismatch:
        lcx_reason = plan_failure_reason or "command_plan_mismatch"
        plan_match_flag = False
    else:
        lcx_reason = "inconsistent_terminal"
        plan_match_flag = False

    return {
        "sender": sender,
        "fragments_received": len(s_frags),
        "metadata_mismatch_fragments": metadata_mismatch_count,
        "unique_indices_count": len(observed_indices),
        "unique_indices": observed_indices,
        "slots_with_fragments": slots_with_fragments,
        "same_slot_duplicate_conflict": False,
        "metadata_conflict": False,
        "projected_content_conflict": False,
        "crc_failure_after_projection": crc_failed,
        "plan_mismatch_after_crc": plan_mismatch,
        "test_fill_mismatch_after_crc": fill_mismatch,
        "orig_ble_ok": orig_ble_ok,
        "orig_valid_slots": orig_valid_slots,
        "index_union_ok": True,
        "raw_invariant_only_ok": raw_invariant_only_ok,
        "lcx_ble_ok": lcx_ble_ok,
        "lcx_verified_terminal_slots": sorted(verified_slots),
        "lcx_plan_match_ok": plan_match_flag,
        "lcx_test_fill_ok": (all(test_fill_results) if test_fill_results else None),
        "lcx_semantics": next(iter(semantics_set)) if len(semantics_set) == 1 else None,
        "lcx_reason": lcx_reason,
    }


def replay_run_lcx(
    exp_dir: Path,
    *,
    analysis_subdir: str | None = None,
    allow_diagnostic_legacy: bool = False,
) -> dict:
    """Replay one archived fragmented LC run read-only and cross-check against original analysis."""
    if analysis_subdir:
        ana_dir = exp_dir / "analyses" / analysis_subdir
    else:
        candidates = sorted((exp_dir / "analyses").glob("uc1_*_core"))
        if len(candidates) != 1:
            raise FileNotFoundError(f"expected 1 uc1_*_core analysis dir in {exp_dir}, found {candidates}")
        ana_dir = candidates[0]

    cfg_path = ana_dir / "uc1.config.json"
    summary_path = ana_dir / "uc1.summary.json"
    tasks_path = ana_dir / "uc1.tasks.csv"
    pkt_path = exp_dir / "captures" / "ble" / "rx.packets.jsonl"

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("sha256") != uc1_config_digest(cfg):
        raise ValueError(f"uc1.config.json digest mismatch in {cfg_path}")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    layout = cfg["layout"]
    run_id = int(cfg["run_id"])
    frag_count = int(layout["ble_fragments_per_attempt"])
    total_len = int(layout["ble_record_bytes"])
    if frag_count < 3:
        raise ValueError(f"run {run_id} is not fragmented C3 (ble_fragments_per_attempt={frag_count})")

    task_manifest = {int(t["command_id"]): t for t in cfg["tasks"]}
    planned_tasks = {
        cid: tuple(range(int(t["first_slot"]), int(t["first_slot"]) + int(t["attempts"])))
        for cid, t in task_manifest.items()
    }
    use_diag = bool(allow_diagnostic_legacy or layout.get("diagnostic_nonstandard_rf"))
    allowed_kinds = (
        ("legacy", "secondary_channel_legacy_diagnostic")
        if use_diag
        else ("legacy",)
    )

    # Read original per-task IEEE and BLE outcomes from uc1.tasks.csv
    orig_tasks: dict[int, dict] = {}
    with tasks_path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            cid = int(row["command_id"])
            orig_tasks[cid] = {
                "first_slot": int(row["first_slot"]),
                "planned_attempts": int(row["planned_attempts"]),
                "ble_valid_attempts": int(row["ble_valid_attempts"]),
                "zigbee_valid_attempts": int(row["zigbee_valid_attempts"]),
                "orig_quadrant": row["within_planned_attempts_quadrant"],
            }
    if set(orig_tasks) != set(planned_tasks):
        raise ValueError(f"run {run_id}: uc1.tasks.csv task IDs disagree with manifest")

    # Stream rx.packets.jsonl and route valid C3 fragments (including layout-mismatched ones for C3
    # metadata-conflict auditing!) to their planned task & slot.
    frags_by_cmd: dict[int, list[dict]] = {cid: [] for cid in planned_tasks}
    admission_counts = Counter()
    senders_seen: set[str] = set()
    last_time: float | None = None

    with pkt_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            packet = json.loads(line)
            frag, err = _extract_c3_fragment(packet, allowed_kinds=allowed_kinds)
            if err is not None:
                admission_counts[f"rejected_{err}"] += 1
                continue
            if frag is None:
                continue
            now = frag["sample_time_s"]
            if not math.isfinite(now) or now < 0:
                admission_counts["rejected_invalid_time"] += 1
                continue
            if last_time is not None and now < last_time:
                admission_counts["rejected_time_regression"] += 1
                continue
            last_time = now
            if frag["run_id"] != run_id:
                admission_counts["foreign_run_fragment"] += 1
                continue
            cid = frag["command_id"]
            if cid not in planned_tasks:
                admission_counts["non_planned_command_fragment"] += 1
                continue
            if frag["slot_index"] not in planned_tasks[cid]:
                admission_counts["out_of_planned_slot_fragment"] += 1
                continue
            senders_seen.add(frag["sender"])
            frags_by_cmd[cid].append(frag)
            if frag["fragment_count"] != frag_count or frag["total_len"] != total_len:
                admission_counts["metadata_mismatch_c3_fragments"] += 1
            else:
                admission_counts["admitted_c3_fragments"] += 1

    # Evaluate every planned task
    task_rows = []
    q_orig = Counter()
    q_union = Counter()
    q_raw_inv = Counter()
    q_lcx = Counter()
    ble_counts = Counter()
    conflict_counts = Counter()
    plan_mismatch_tasks = 0
    test_fill_failures = 0
    orig_ble_mismatches = 0
    orig_quadrant_mismatches = 0

    for cid in sorted(planned_tasks):
        p_slots = planned_tasks[cid]
        res = evaluate_task_fragments(
            frags_by_cmd[cid],
            run_id=run_id,
            command_id=cid,
            planned_slots=p_slots,
            frag_count=frag_count,
            total_len=total_len,
            layout=layout,
            expected_task=task_manifest[cid],
        )
        ot = orig_tasks[cid]
        ieee_ok = ot["zigbee_valid_attempts"] > 0
        p5_ble_ok = ot["ble_valid_attempts"] > 0

        orig_q = _quadrant(res["orig_ble_ok"], ieee_ok)
        union_q = _quadrant(res["index_union_ok"], ieee_ok)
        raw_inv_q = _quadrant(res["raw_invariant_only_ok"], ieee_ok)
        lcx_q = _quadrant(res["lcx_ble_ok"], ieee_ok)

        if res["orig_ble_ok"] != p5_ble_ok:
            orig_ble_mismatches += 1
        if orig_q != ot["orig_quadrant"]:
            orig_quadrant_mismatches += 1

        q_orig[orig_q] += 1
        q_union[union_q] += 1
        q_raw_inv[raw_inv_q] += 1
        q_lcx[lcx_q] += 1

        ble_counts["orig"] += int(res["orig_ble_ok"])
        ble_counts["index_union"] += int(res["index_union_ok"])
        ble_counts["raw_invariant_only"] += int(res["raw_invariant_only_ok"])
        ble_counts["lcx"] += int(res["lcx_ble_ok"])
        ble_counts["ieee"] += int(ieee_ok)

        conflict_counts["same_slot_duplicate_conflict"] += int(res["same_slot_duplicate_conflict"])
        conflict_counts["metadata_conflict"] += int(res["metadata_conflict"])
        conflict_counts["projected_content_conflict"] += int(res["projected_content_conflict"])
        conflict_counts["multi_sender_conflict"] += int(res["multi_sender_conflict"])
        conflict_counts["crc_failure_after_projection"] += int(res["crc_failure_after_projection"])
        plan_mismatch_tasks += int(res["plan_mismatch_after_crc"])
        test_fill_failures += int(res["test_fill_mismatch_after_crc"])

        task_rows.append(
            {
                "run_id": run_id,
                "block": int(cfg["block"]) if cfg.get("block") is not None else "",
                "point": cfg["point"],
                "strategy": "k1" if cfg["policy"] == "k" else f"q{cfg['budget_us']}",
                "mode": cfg["mode"],
                "k": int(cfg["k"]),
                "command_id": cid,
                "planned_slots": ",".join(str(s) for s in p_slots),
                "fragments_received": res["fragments_received"],
                "metadata_mismatch_fragments": res["metadata_mismatch_fragments"],
                "unique_indices_count": res["unique_indices_count"],
                "unique_indices": ",".join(str(i) for i in res["unique_indices"]),
                "slots_with_fragments": ",".join(str(s) for s in res["slots_with_fragments"]),
                "ieee_valid": int(ieee_ok),
                "orig_ble_ok": int(res["orig_ble_ok"]),
                "index_union_ble_ok": int(res["index_union_ok"]),
                "raw_invariant_ble_ok": int(res["raw_invariant_only_ok"]),
                "lcx_ble_ok": int(res["lcx_ble_ok"]),
                "lcx_plan_match_ok": "" if res["lcx_plan_match_ok"] is None else int(res["lcx_plan_match_ok"]),
                "lcx_test_fill_ok": "" if res["lcx_test_fill_ok"] is None else int(res["lcx_test_fill_ok"]),
                "orig_quadrant": orig_q,
                "index_union_quadrant": union_q,
                "raw_invariant_quadrant": raw_inv_q,
                "lcx_quadrant": lcx_q,
                "lcx_gain_ble": int(res["lcx_ble_ok"] and not res["orig_ble_ok"]),
                "lcx_gain_joint": int((lcx_q == "both") and (orig_q != "both")),
                "same_slot_duplicate_conflict": int(res["same_slot_duplicate_conflict"]),
                "metadata_conflict": int(res["metadata_conflict"]),
                "projected_content_conflict": int(res["projected_content_conflict"]),
                "multi_sender_conflict": int(res["multi_sender_conflict"]),
                "has_any_conflict": int(res["has_any_conflict"]),
                "crc_failure_after_projection": int(res["crc_failure_after_projection"]),
                "plan_mismatch_after_crc": int(res["plan_mismatch_after_crc"]),
                "test_fill_mismatch_after_crc": int(res["test_fill_mismatch_after_crc"]),
                "lcx_verified_terminal_slots": ",".join(str(s) for s in res["lcx_verified_terminal_slots"]),
                "lcx_reason": res["lcx_reason"],
            }
        )

    if orig_ble_mismatches != 0 or orig_quadrant_mismatches != 0:
        raise AssertionError(
            f"run {run_id}: Tier-0 replay disagrees with P5 uc1.tasks.csv "
            f"(ble_mismatches={orig_ble_mismatches}, quadrant_mismatches={orig_quadrant_mismatches})"
        )

    submitted_us = int(summary["waveform_cost"]["submitted_waveform_us"])
    unused_us = int(summary["waveform_cost"]["unused_budget_total_us"])
    n_tasks = len(planned_tasks)

    run_summary = {
        "run_id": run_id,
        "experiment_dir": exp_dir.name,
        "block": int(cfg["block"]) if cfg.get("block") is not None else None,
        "point": cfg["point"],
        "mode": cfg["mode"],
        "policy": cfg["policy"],
        "strategy": "k1" if cfg["policy"] == "k" else f"q{cfg['budget_us']}",
        "k": int(cfg["k"]),
        "ble_channel": int(layout["ble_channel"]),
        "ieee_channel": int(layout["ieee_channel"]),
        "tasks_planned": n_tasks,
        "admitted_c3_fragments": admission_counts["admitted_c3_fragments"],
        "metadata_mismatch_c3_fragments": admission_counts["metadata_mismatch_c3_fragments"],
        "admission_counts": dict(sorted(admission_counts.items())),
        "c3_senders_observed": sorted(senders_seen),
        "orig_matches_p5_tasks_csv": True,
        "ieee_valid_tasks": ble_counts["ieee"],
        "orig_ble_tasks": ble_counts["orig"],
        "index_union_ble_tasks": ble_counts["index_union"],
        "raw_invariant_ble_tasks": ble_counts["raw_invariant_only"],
        "lcx_ble_tasks": ble_counts["lcx"],
        "orig_joint_tasks": q_orig["both"],
        "first_attempt_joint_tasks": int(summary["first_attempt"]["quadrants"]["both"]),
        "first_attempt_quadrants": {k: int(summary["first_attempt"]["quadrants"][k]) for k in ("both", "ble_only", "zigbee_only", "neither")},
        "index_union_joint_tasks": q_union["both"],
        "raw_invariant_joint_tasks": q_raw_inv["both"],
        "lcx_joint_tasks": q_lcx["both"],
        "lcx_gain_ble_tasks": ble_counts["lcx"] - ble_counts["orig"],
        "lcx_gain_joint_tasks": q_lcx["both"] - q_orig["both"],
        "orig_quadrants": {k: q_orig[k] for k in ("both", "ble_only", "zigbee_only", "neither")},
        "index_union_quadrants": {k: q_union[k] for k in ("both", "ble_only", "zigbee_only", "neither")},
        "raw_invariant_quadrants": {k: q_raw_inv[k] for k in ("both", "ble_only", "zigbee_only", "neither")},
        "lcx_quadrants": {k: q_lcx[k] for k in ("both", "ble_only", "zigbee_only", "neither")},
        "conflicts": dict(sorted(conflict_counts.items())),
        "tasks_with_any_conflict": sum(1 for r in task_rows if r["has_any_conflict"]),
        "lcx_plan_mismatch_tasks": plan_mismatch_tasks,
        "lcx_test_fill_failures": test_fill_failures,
        "submitted_waveform_us": submitted_us,
        "unused_budget_total_us": unused_us,
        "orig_unit_cost_us": _unit_cost(submitted_us, q_orig["both"]),
        "lcx_unit_cost_us": _unit_cost(submitted_us, q_lcx["both"]),
        "provenance": {
            "config_path": _rel_or_str(cfg_path),
            "config_sha256": _sha256(cfg_path),
            "summary_path": _rel_or_str(summary_path),
            "summary_sha256": _sha256(summary_path),
            "tasks_path": _rel_or_str(tasks_path),
            "tasks_sha256": _sha256(tasks_path),
            "ble_packets_path": _rel_or_str(pkt_path),
            "ble_packets_sha256": _sha256(pkt_path),
        },
    }
    return {"summary": run_summary, "tasks": task_rows}


def _load_jc_reference(run_id: int, exp_root: Path = EXP_ROOT) -> dict:
    exp = _exp_dir(run_id, exp_root=exp_root)
    sp = exp / "analyses" / "uc1_jc_core" / "uc1.summary.json"
    d = json.loads(sp.read_text(encoding="utf-8"))
    wp = d["within_planned_attempts"]
    wc = d["waveform_cost"]
    return {
        "run_id": run_id,
        "block": int(d["block"]),
        "point": d["point"],
        "mode": d["mode"],
        "strategy": "k1" if d["policy"] == "k" else f"q{wc['budget_per_task_us']}",
        "k": int(d["k"]),
        "ble_channel": int(d["layout"]["ble_channel"]),
        "ieee_channel": int(d["layout"]["ieee_channel"]),
        "tasks_planned": int(wp["joint"]["denominator"]),
        "first_attempt_joint_tasks": int(d["first_attempt"]["quadrants"]["both"]),
        "first_attempt_quadrants": {k: int(d["first_attempt"]["quadrants"][k]) for k in ("both", "ble_only", "zigbee_only", "neither")},
        "joint_tasks": int(wp["quadrants"]["both"]),
        "quadrants": {k: int(wp["quadrants"][k]) for k in ("both", "ble_only", "zigbee_only", "neither")},
        "submitted_waveform_us": int(wc["submitted_waveform_us"]),
        "unused_budget_total_us": int(wc["unused_budget_total_us"]),
        "summary_path": _rel_or_str(sp),
        "summary_sha256": _sha256(sp),
    }


def _verify_against_p5_frozen_runs(
    p5_runs_csv: Path | None,
    lc_runs: list[dict],
    jc_refs: list[dict],
) -> dict:
    """Cross-check original four-quadrant counts, C3 fragment counts, and waveform durations against P5 CSV."""
    if p5_runs_csv is None or not p5_runs_csv.is_file():
        return {
            "checked": False,
            "reason": "p5_runs_csv_not_provided_or_missing",
            "all_matched": None,
            "runs_checked": 0,
            "mismatches": [],
        }

    p5_by_run: dict[int, dict] = {}
    with p5_runs_csv.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            p5_by_run[int(row["run_id"])] = row

    mismatches: list[dict] = []
    checked_ids: list[int] = []

    for r in lc_runs:
        rid = int(r["run_id"])
        checked_ids.append(rid)
        p5 = p5_by_run.get(rid)
        if p5 is None:
            mismatches.append({"run_id": rid, "mode": "LC", "field": "row_missing"})
            continue
        pairs = (
            ("plan_both", r["orig_quadrants"]["both"], int(p5["plan_both"])),
            ("plan_ble_only", r["orig_quadrants"]["ble_only"], int(p5["plan_ble_only"])),
            ("plan_zigbee_only", r["orig_quadrants"]["zigbee_only"], int(p5["plan_zigbee_only"])),
            ("plan_neither", r["orig_quadrants"]["neither"], int(p5["plan_neither"])),
            ("submitted_waveform_us", r["submitted_waveform_us"], int(p5["submitted_waveform_us"])),
            ("unused_budget_total_us", r["unused_budget_total_us"], int(p5["unused_budget_total_us"])),
            ("c3_fragments", r["admitted_c3_fragments"] + r["metadata_mismatch_c3_fragments"], int(p5["c3_fragments"])),
        )
        for field, actual, expected in pairs:
            if actual != expected:
                mismatches.append(
                    {"run_id": rid, "mode": "LC", "field": field, "actual": actual, "p5_frozen": expected}
                )

    for j in jc_refs:
        rid = int(j["run_id"])
        checked_ids.append(rid)
        p5 = p5_by_run.get(rid)
        if p5 is None:
            mismatches.append({"run_id": rid, "mode": "JC", "field": "row_missing"})
            continue
        pairs = (
            ("plan_both", j["quadrants"]["both"], int(p5["plan_both"])),
            ("plan_ble_only", j["quadrants"]["ble_only"], int(p5["plan_ble_only"])),
            ("plan_zigbee_only", j["quadrants"]["zigbee_only"], int(p5["plan_zigbee_only"])),
            ("plan_neither", j["quadrants"]["neither"], int(p5["plan_neither"])),
            ("submitted_waveform_us", j["submitted_waveform_us"], int(p5["submitted_waveform_us"])),
            ("unused_budget_total_us", j["unused_budget_total_us"], int(p5["unused_budget_total_us"])),
        )
        for field, actual, expected in pairs:
            if actual != expected:
                mismatches.append(
                    {"run_id": rid, "mode": "JC", "field": field, "actual": actual, "p5_frozen": expected}
                )

    rel_path = (
        str(p5_runs_csv.relative_to(REPO_ROOT))
        if p5_runs_csv.resolve().is_relative_to(REPO_ROOT)
        else str(p5_runs_csv)
    )
    result = {
        "checked": True,
        "p5_runs_csv_path": rel_path,
        "p5_runs_csv_sha256": _sha256(p5_runs_csv),
        "runs_checked": len(checked_ids),
        "lc_runs_checked": len(lc_runs),
        "jc_runs_checked": len(jc_refs),
        "all_matched": len(mismatches) == 0,
        "mismatches": mismatches,
    }
    if mismatches:
        raise AssertionError(f"P5 frozen-table cross-check failed: {mismatches}")
    return result


def _fmt_cost(val: float | None) -> str:
    return "N/A" if val is None else f"{val:.1f}"


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_p4_point_b_replay(
    output_dir: Path,
    exp_root: Path = EXP_ROOT,
    p5_runs_csv: Path | None = DEFAULT_P5_RUNS_CSV,
) -> dict:
    """Execute read-only LC-X replay across P4 Point B (B-K1 and B-Q6000) and archive outputs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    all_runs = []
    all_jc_refs = []
    all_tasks = []
    cells = {}
    paired_rows = []

    for strategy in ("k1", "q6000"):
        lc_run_ids = P4_POINT_B_RUNS[strategy]["LC"]
        jc_run_ids = P4_POINT_B_RUNS[strategy]["JC"]
        lc_results = [replay_run_lcx(_exp_dir(rid, exp_root=exp_root)) for rid in lc_run_ids]
        jc_refs = [_load_jc_reference(rid, exp_root=exp_root) for rid in jc_run_ids]

        lc_summaries = [r["summary"] for r in lc_results]
        all_runs.extend(lc_summaries)
        all_jc_refs.extend(jc_refs)
        for r in lc_results:
            all_tasks.extend(r["tasks"])

        denom = sum(r["tasks_planned"] for r in lc_summaries)
        lc_sub = sum(r["submitted_waveform_us"] for r in lc_summaries)
        lc_unused = sum(r["unused_budget_total_us"] for r in lc_summaries)
        jc_sub = sum(r["submitted_waveform_us"] for r in jc_refs)
        jc_joint_blocks = [r["joint_tasks"] for r in jc_refs]
        jc_joint_pool = sum(jc_joint_blocks)
        jc_unit = _unit_cost(jc_sub, jc_joint_pool)

        orig_blocks = [r["orig_joint_tasks"] for r in lc_summaries]
        union_blocks = [r["index_union_joint_tasks"] for r in lc_summaries]
        raw_inv_blocks = [r["raw_invariant_joint_tasks"] for r in lc_summaries]
        lcx_blocks = [r["lcx_joint_tasks"] for r in lc_summaries]

        orig_pool = sum(orig_blocks)
        union_pool = sum(union_blocks)
        raw_inv_pool = sum(raw_inv_blocks)
        lcx_pool = sum(lcx_blocks)

        orig_mean, orig_sd = _mean_sd_pct([100.0 * x / r["tasks_planned"] for x, r in zip(orig_blocks, lc_summaries)])
        lcx_mean, lcx_sd = _mean_sd_pct([100.0 * x / r["tasks_planned"] for x, r in zip(lcx_blocks, lc_summaries)])
        jc_mean, jc_sd = _mean_sd_pct([100.0 * x / r["tasks_planned"] for x, r in zip(jc_joint_blocks, jc_refs)])

        orig_unit = _unit_cost(lc_sub, orig_pool)
        lcx_unit = _unit_cost(lc_sub, lcx_pool)

        paired_jc_minus_lc = _paired_t_ci_df2(
            [100.0 * j / jr["tasks_planned"] - 100.0 * l / lr["tasks_planned"]
             for j, jr, l, lr in zip(jc_joint_blocks, jc_refs, orig_blocks, lc_summaries)]
        )
        paired_jc_minus_lcx = _paired_t_ci_df2(
            [100.0 * j / jr["tasks_planned"] - 100.0 * l / lr["tasks_planned"]
             for j, jr, l, lr in zip(jc_joint_blocks, jc_refs, lcx_blocks, lc_summaries)]
        )
        paired_lcx_minus_lc = _paired_t_ci_df2(
            [100.0 * lx / lr["tasks_planned"] - 100.0 * l / lr["tasks_planned"]
             for lx, l, lr in zip(lcx_blocks, orig_blocks, lc_summaries)]
        )

        jc_vs_lc_cost_pct = (
            100.0 * (jc_unit - orig_unit) / orig_unit if jc_unit is not None and orig_unit is not None else None
        )
        jc_vs_lcx_cost_pct = (
            100.0 * (jc_unit - lcx_unit) / lcx_unit if jc_unit is not None and lcx_unit is not None else None
        )

        cells[strategy] = {
            "point": "B",
            "strategy": strategy,
            "k_lc": lc_summaries[0]["k"],
            "k_jc": jc_refs[0]["k"],
            "tasks_planned_total": denom,
            "lc_submitted_waveform_us": lc_sub,
            "lc_unused_budget_total_us": lc_unused,
            "jc_submitted_waveform_us": jc_sub,
            "lc_ble_orig_pooled": sum(r["orig_ble_tasks"] for r in lc_summaries),
            "lc_ble_index_union_pooled": sum(r["index_union_ble_tasks"] for r in lc_summaries),
            "lc_ble_raw_invariant_pooled": sum(r["raw_invariant_ble_tasks"] for r in lc_summaries),
            "lc_ble_lcx_pooled": sum(r["lcx_ble_tasks"] for r in lc_summaries),
            "lc_ieee_pooled": sum(r["ieee_valid_tasks"] for r in lc_summaries),
            "lc_orig_joint_blocks": orig_blocks,
            "lc_orig_joint_pooled": orig_pool,
            "lc_orig_mean_pct": orig_mean,
            "lc_orig_sd_pct": orig_sd,
            "lc_orig_unit_cost_us": orig_unit,
            "lc_index_union_joint_blocks": union_blocks,
            "lc_index_union_joint_pooled": union_pool,
            "lc_raw_invariant_joint_blocks": raw_inv_blocks,
            "lc_raw_invariant_joint_pooled": raw_inv_pool,
            "lcx_joint_blocks": lcx_blocks,
            "lcx_joint_pooled": lcx_pool,
            "lcx_mean_pct": lcx_mean,
            "lcx_sd_pct": lcx_sd,
            "lcx_unit_cost_us": lcx_unit,
            "lcx_gain_joint_pooled": lcx_pool - orig_pool,
            "lcx_gain_pp": 100.0 * (lcx_pool - orig_pool) / denom,
            "jc_joint_blocks": jc_joint_blocks,
            "jc_joint_pooled": jc_joint_pool,
            "jc_mean_pct": jc_mean,
            "jc_sd_pct": jc_sd,
            "jc_unit_cost_us": jc_unit,
            "jc_vs_lc_unit_cost_delta_pct": jc_vs_lc_cost_pct,
            "jc_vs_lcx_unit_cost_delta_pct": jc_vs_lcx_cost_pct,
            "paired_jc_minus_lc": paired_jc_minus_lc,
            "paired_jc_minus_lcx": paired_jc_minus_lcx,
            "paired_lcx_minus_lc": paired_lcx_minus_lc,
            "jc_references": jc_refs,
            "tasks_with_any_conflict": sum(r["tasks_with_any_conflict"] for r in lc_summaries),
            "conflict_breakdown": {
                k: sum(r["conflicts"].get(k, 0) for r in lc_summaries)
                for k in (
                    "same_slot_duplicate_conflict",
                    "metadata_conflict",
                    "projected_content_conflict",
                    "multi_sender_conflict",
                    "crc_failure_after_projection",
                )
            },
            "total_plan_mismatches": sum(r["lcx_plan_mismatch_tasks"] for r in lc_summaries),
            "total_test_fill_failures": sum(r["lcx_test_fill_failures"] for r in lc_summaries),
        }

        for label, channel_confounded, stats in (
            ("JC_minus_LC", True, paired_jc_minus_lc),
            ("JC_minus_LCX", True, paired_jc_minus_lcx),
            ("LCX_minus_LC", False, paired_lcx_minus_lc),
        ):
            paired_rows.append(
                {
                    "point": "B",
                    "strategy": strategy,
                    "comparison": label,
                    "channel_confounded": int(channel_confounded),
                    "b1_diff_pp": f"{stats['block_diffs_pp'][0]:+.1f}",
                    "b2_diff_pp": f"{stats['block_diffs_pp'][1]:+.1f}",
                    "b3_diff_pp": f"{stats['block_diffs_pp'][2]:+.1f}",
                    "mean_pp": f"{stats['mean_pp']:+.2f}",
                    "sd_pp": f"{stats['sd_pp']:.2f}",
                    "min_pp": f"{stats['min_pp']:+.1f}",
                    "max_pp": f"{stats['max_pp']:+.1f}",
                    "ci95_low_pp": f"{stats['ci95_low_pp']:+.2f}",
                    "ci95_high_pp": f"{stats['ci95_high_pp']:+.2f}",
                    "crosses_zero": int(stats["crosses_zero"]),
                }
            )

    p5_check = _verify_against_p5_frozen_runs(p5_runs_csv, all_runs, all_jc_refs)

    run_csv_rows = []
    for r in all_runs:
        run_csv_rows.append(
            {
                "run_id": r["run_id"],
                "block": r["block"],
                "point": r["point"],
                "strategy": r["strategy"],
                "mode": r["mode"],
                "k": r["k"],
                "ble_channel": r["ble_channel"],
                "ieee_channel": r["ieee_channel"],
                "tasks_planned": r["tasks_planned"],
                "admitted_c3_fragments": r["admitted_c3_fragments"],
                "metadata_mismatch_c3_fragments": r["metadata_mismatch_c3_fragments"],
                "ieee_valid_tasks": r["ieee_valid_tasks"],
                "orig_ble_tasks": r["orig_ble_tasks"],
                "index_union_ble_tasks": r["index_union_ble_tasks"],
                "raw_invariant_ble_tasks": r["raw_invariant_ble_tasks"],
                "lcx_ble_tasks": r["lcx_ble_tasks"],
                "orig_joint_tasks": r["orig_joint_tasks"],
                "index_union_joint_tasks": r["index_union_joint_tasks"],
                "raw_invariant_joint_tasks": r["raw_invariant_joint_tasks"],
                "lcx_joint_tasks": r["lcx_joint_tasks"],
                "lcx_gain_ble_tasks": r["lcx_gain_ble_tasks"],
                "lcx_gain_joint_tasks": r["lcx_gain_joint_tasks"],
                "orig_quadrants": "/".join(str(r["orig_quadrants"][k]) for k in ("both", "ble_only", "zigbee_only", "neither")),
                "lcx_quadrants": "/".join(str(r["lcx_quadrants"][k]) for k in ("both", "ble_only", "zigbee_only", "neither")),
                "tasks_with_any_conflict": r["tasks_with_any_conflict"],
                "lcx_plan_mismatch_tasks": r["lcx_plan_mismatch_tasks"],
                "lcx_test_fill_failures": r["lcx_test_fill_failures"],
                "submitted_waveform_us": r["submitted_waveform_us"],
                "unused_budget_total_us": r["unused_budget_total_us"],
                "orig_unit_cost_us": _fmt_cost(r["orig_unit_cost_us"]),
                "lcx_unit_cost_us": _fmt_cost(r["lcx_unit_cost_us"]),
            }
        )

    payload = {
        "schema": "b2z_uc1_lcx_cross_attempt_replay_v2",
        "evidence_type": "offline_cross_attempt_fragment_replay_on_archived_p4_captures",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": _git_head(),
        "script_path": str(Path(__file__).resolve().relative_to(REPO_ROOT)),
        "script_sha256": _sha256(Path(__file__).resolve()),
        "p5_freeze_cross_check": p5_check,
        "notes": [
            "Read-only replay of archived P4 Point B LC captures; P5 frozen summaries are untouched.",
            "Index coverage (index_union), conflict auditing (including partial tasks and C3 metadata mismatches), and valid recovery (orig/raw_invariant/lcx) are computed separately.",
            "LC-X requires zero conflicts, real received terminal CRC-16 validation via uc1_record(), and post-CRC verification of target_id, opcode, arg, period_ms, absolute V/E, and deterministic test fill against the task plan.",
            "Deterministic test fill is never used to reconstruct missing bytes.",
            "JC vs LC and JC vs LC-X compare BLE ch3 (2410 MHz) against BLE ch39 (2480 MHz) and remain configuration-level comparisons.",
            "Background non-experiment BLE frames and board software polling brackets are intentionally excluded.",
        ],
        "cells": cells,
        "runs": all_runs,
    }

    (output_dir / "lcx_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    _write_csv(output_dir / "lcx_runs.csv", run_csv_rows)
    _write_csv(output_dir / "lcx_tasks.csv", all_tasks)
    _write_csv(output_dir / "lcx_paired_blocks.csv", paired_rows)
    (output_dir / "lcx_report.md").write_text(_render_markdown(payload), encoding="utf-8")
    return payload


def _describe_ci(stats: dict) -> str:
    cross_str = "crosses zero" if stats["crosses_zero"] else "does not cross zero"
    bound_str = "exceeds ±100 pp" if stats["exceeds_plus_minus_100"] else "lies within ±100 pp"
    return f"`df={stats['df']}`, {cross_str}, {bound_str}"


def _describe_unit_cost_comparison(
    jc_unit: float | None,
    other_unit: float | None,
    delta_pct: float | None,
    other_label: str,
) -> str:
    if jc_unit is None or other_unit is None or delta_pct is None:
        return (
            f"pooled unit cost comparison (`JC`: `{_fmt_cost(jc_unit)}` vs `{other_label}`: "
            f"`{_fmt_cost(other_unit)}`) is `N/A` due to zero joint successes"
        )
    if abs(delta_pct) < 1e-9:
        relation = "equal to"
    elif delta_pct < 0:
        relation = f"`{abs(delta_pct):.1f}%` lower than"
    else:
        relation = f"`{delta_pct:.1f}%` higher than"
    return (
        f"pooled unit cost for ch3 `JC` (`{jc_unit:.1f} µs/task`) is {relation} "
        f"ch39 `{other_label}` (`{other_unit:.1f} µs/task`)"
    )


def _describe_index_vs_lcx(lcx_ble: int, union_ble: int, denom: int) -> str:
    if lcx_ble == union_ble:
        return f"matches all `{union_ble}/{denom}` index-union tasks"
    return f"validates `{lcx_ble}/{denom}` out of `{union_ble}/{denom}` index-union tasks"


def _render_markdown(payload: dict) -> str:
    p5_chk = payload.get("p5_freeze_cross_check") or {}
    if p5_chk.get("checked"):
        p5_line = (
            f"P5 frozen-table cross-check (`{p5_chk['p5_runs_csv_path']}`): "
            f"`all_matched={p5_chk['all_matched']}` across `{p5_chk['runs_checked']}` runs "
            f"(`{p5_chk['lc_runs_checked']}` LC + `{p5_chk['jc_runs_checked']}` JC: original 4 quadrants, "
            f"submitted/unused waveform durations, and C3 fragment counts)."
        )
    else:
        p5_line = "P5 frozen-table cross-check: not run (no P5 CSV provided)."

    lines = [
        "# UC1 Point B Cross-Attempt Fragment Recovery Replay (LC-X)",
        "",
        f"- **Generated UTC**: `{payload['generated_utc']}`",
        f"- **Git HEAD**: `{payload['git_head']}`",
        f"- **Script**: `{payload['script_path']}` (SHA-256 `{payload['script_sha256']}`)",
        f"- **Evidence Type**: `{payload['evidence_type']}`",
        f"- **P5 Cross-Check**: {p5_line}",
        "",
        "> Read-only offline replay on archived P4 Point B LC captures (`2739/2746/2761` for `K=1`; `2742/2743/2764` for `Q=6000 µs`).",
        "> Index coverage, conflict detection (including partial tasks and C3 metadata mismatches), and valid post-CRC+plan recovery are reported separately. `JC` (ch3) vs `LC`/`LC-X` (ch39) remains configuration-level.",
        "",
        "## 1. Per-Run Breakdown (Point B LC: `B-K1` & `B-Q6000`)",
        "",
        "| Run | Block | Strategy | K | Admitted C3 Frags | IEEE (`/100`) | BLE: Orig / RawInv / IndexUnion / LC-X | Joint: Orig / RawInv / IndexUnion / LC-X | Joint Gain | Conflict Tasks | Plan/Fill Reject | Orig Unit Cost (µs) | LC-X Unit Cost (µs) |",
        "| ---: | :-: | --- | :-: | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in payload["runs"]:
        ble_str = f"{r['orig_ble_tasks']} / {r['raw_invariant_ble_tasks']} / {r['index_union_ble_tasks']} / {r['lcx_ble_tasks']}"
        jnt_str = f"{r['orig_joint_tasks']} / {r['raw_invariant_joint_tasks']} / {r['index_union_joint_tasks']} / {r['lcx_joint_tasks']}"
        gain = r["lcx_gain_joint_tasks"]
        gain_str = f"{gain:+d}"
        pf_rej = r["lcx_plan_mismatch_tasks"] + r["lcx_test_fill_failures"]
        lines.append(
            f"| {r['run_id']} | B{r['block']} | {r['strategy']} | {r['k']} | {r['admitted_c3_fragments']} "
            f"| {r['ieee_valid_tasks']}/{r['tasks_planned']} | {ble_str} | {jnt_str} | {gain_str} "
            f"| {r['tasks_with_any_conflict']} | {pf_rej} | {_fmt_cost(r['orig_unit_cost_us'])} | {_fmt_cost(r['lcx_unit_cost_us'])} |"
        )

    lines.extend(
        [
            "",
            "## 2. Pooled Cell Summary & Paired Comparisons (`df=2`, $t_{0.975,2}=4.303$)",
            "",
            "| Strategy | Mode | K | Blocks (`/100`) | Pooled (`/300`) | Mean ± SD (%) | Pooled Unit Cost (µs/task) | Paired `JC − Mode` (B1/B2/B3; Mean; 95% t-CI, pp) |",
            "| --- | --- | :-: | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for strat in ("k1", "q6000"):
        c = payload["cells"][strat]
        denom = c["tasks_planned_total"]
        jc_b = "/".join(str(x) for x in c["jc_joint_blocks"])
        orig_b = "/".join(str(x) for x in c["lc_orig_joint_blocks"])
        lcx_b = "/".join(str(x) for x in c["lcx_joint_blocks"])
        p_lc = c["paired_jc_minus_lc"]
        p_lcx = c["paired_jc_minus_lcx"]
        lines.append(
            f"| {strat} | JC (ch3) | {c['k_jc']} | {jc_b} | {c['jc_joint_pooled']}/{denom} | "
            f"{c['jc_mean_pct']:.1f} ± {c['jc_sd_pct']:.1f} | {_fmt_cost(c['jc_unit_cost_us'])} | — |"
        )
        lines.append(
            f"| {strat} | LC orig (ch39) | {c['k_lc']} | {orig_b} | {c['lc_orig_joint_pooled']}/{denom} | "
            f"{c['lc_orig_mean_pct']:.1f} ± {c['lc_orig_sd_pct']:.1f} | {_fmt_cost(c['lc_orig_unit_cost_us'])} | "
            f"{p_lc['block_diffs_pp'][0]:+.0f}/{p_lc['block_diffs_pp'][1]:+.0f}/{p_lc['block_diffs_pp'][2]:+.0f} "
            f"({p_lc['mean_pp']:+.2f}; [{p_lc['ci95_low_pp']:+.2f}, {p_lc['ci95_high_pp']:+.2f}]) |"
        )
        lines.append(
            f"| {strat} | LC-X offline (ch39) | {c['k_lc']} | {lcx_b} | {c['lcx_joint_pooled']}/{denom} | "
            f"{c['lcx_mean_pct']:.1f} ± {c['lcx_sd_pct']:.1f} | {_fmt_cost(c['lcx_unit_cost_us'])} | "
            f"{p_lcx['block_diffs_pp'][0]:+.0f}/{p_lcx['block_diffs_pp'][1]:+.0f}/{p_lcx['block_diffs_pp'][2]:+.0f} "
            f"({p_lcx['mean_pp']:+.2f}; [{p_lcx['ci95_low_pp']:+.2f}, {p_lcx['ci95_high_pp']:+.2f}]) |"
        )

    lines.extend(["", "## 3. Dynamic Verification Summary", ""])
    for strat in ("k1", "q6000"):
        c = payload["cells"][strat]
        denom = c["tasks_planned_total"]
        p_lcx = c["paired_jc_minus_lcx"]
        p_gain = c["paired_lcx_minus_lc"]
        cb = c["conflict_breakdown"]
        conflict_detail = (
            f"`{c['tasks_with_any_conflict']}` task(s) with conflicts "
            f"(same_slot_dup={cb['same_slot_duplicate_conflict']}, "
            f"metadata={cb['metadata_conflict']}, "
            f"projected={cb['projected_content_conflict']}, "
            f"multi_sender={cb['multi_sender_conflict']}; "
            f"post_proj_crc_fail={cb['crc_failure_after_projection']}); "
            f"`{c['total_plan_mismatches']}` plan mismatch(es); "
            f"`{c['total_test_fill_failures']}` test-fill failure(s)"
        )
        lines.extend(
            [
                f"- **B-{strat} (`K_LC={c['k_lc']}`, `K_JC={c['k_jc']}`, `{denom}` planned tasks)**:",
                f"  - Original same-attempt C3: BLE `{c['lc_ble_orig_pooled']}/{denom}`, joint `{c['lc_orig_joint_pooled']}/{denom}` "
                f"(`{c['lc_orig_mean_pct']:.1f} ± {c['lc_orig_sd_pct']:.1f}%`, pooled unit cost `{_fmt_cost(c['lc_orig_unit_cost_us'])} µs/task`).",
                f"  - Raw invariant-only splicing (borrowing unchanged middle fragments without projection): "
                f"BLE `{c['lc_ble_raw_invariant_pooled']}/{denom}`, joint `{c['lc_raw_invariant_joint_pooled']}/{denom}`.",
                f"  - Slot-normalized LC-X (CRC-16 + full task-plan & test-fill check): "
                f"BLE {_describe_index_vs_lcx(c['lc_ble_lcx_pooled'], c['lc_ble_index_union_pooled'], denom)}; "
                f"audit counts: {conflict_detail}; "
                f"joint `{c['lcx_joint_pooled']}/{denom}` (`{c['lcx_mean_pct']:.1f} ± {c['lcx_sd_pct']:.1f}%`, "
                f"delta `{c['lcx_gain_joint_pooled']:+d}` tasks / `{c['lcx_gain_pp']:+.1f} pp`, "
                f"pooled unit cost `{_fmt_cost(c['lcx_unit_cost_us'])} µs/task`).",
                f"  - Paired `LC-X − LC`: `{p_gain['block_diffs_pp'][0]:+.0f} / {p_gain['block_diffs_pp'][1]:+.0f} / {p_gain['block_diffs_pp'][2]:+.0f} pp`, "
                f"mean `{p_gain['mean_pp']:+.2f} pp`, 95% t-CI `[{p_gain['ci95_low_pp']:+.2f}, {p_gain['ci95_high_pp']:+.2f}] pp` ({_describe_ci(p_gain)}).",
                f"  - Paired `JC (ch3) − LC-X (ch39)`: `{p_lcx['block_diffs_pp'][0]:+.0f} / {p_lcx['block_diffs_pp'][1]:+.0f} / {p_lcx['block_diffs_pp'][2]:+.0f} pp`, "
                f"mean `{p_lcx['mean_pp']:+.2f} pp`, 95% t-CI `[{p_lcx['ci95_low_pp']:+.2f}, {p_lcx['ci95_high_pp']:+.2f}] pp` ({_describe_ci(p_lcx)}); "
                f"{_describe_unit_cost_comparison(c['jc_unit_cost_us'], c['lcx_unit_cost_us'], c['jc_vs_lcx_unit_cost_delta_pct'], 'LC-X')}.",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def run_ch3_diagnostic_replay(
    output_dir: Path,
    triplets: list[tuple[int, int, int, int]],
    exp_root: Path = EXP_ROOT,
) -> dict:
    """Summarize 3-block Point B Q=6000 {JC, LC, LC-X, LC_CH3, LC_CH3-X} mechanism decomposition."""
    if len(triplets) != 3:
        raise ValueError("expected exactly 3 counterbalanced diagnostic blocks (df=2)")
    output_dir.mkdir(parents=True, exist_ok=True)
    triplets_sorted = sorted(triplets, key=lambda t: t[0])

    jc_refs = []
    lc_results = []
    lc_ch3_results = []
    for block_idx, jc_rid, lc_rid, lc_ch3_rid in triplets_sorted:
        jr = _load_jc_reference(jc_rid, exp_root=exp_root)
        lr = replay_run_lcx(_exp_dir(lc_rid, exp_root=exp_root))
        dr = replay_run_lcx(_exp_dir(lc_ch3_rid, exp_root=exp_root), allow_diagnostic_legacy=True)
        if jr["mode"] != "JC" or lr["summary"]["mode"] != "LC" or dr["summary"]["mode"] != "LC_CH3":
            raise ValueError(f"block {block_idx} mode mismatch: expected JC/LC/LC_CH3")
        jc_refs.append(jr)
        lc_results.append(lr)
        lc_ch3_results.append(dr)

    lc_sums = [r["summary"] for r in lc_results]
    dr_sums = [r["summary"] for r in lc_ch3_results]
    all_tasks = []
    for r in lc_results + lc_ch3_results:
        all_tasks.extend(r["tasks"])

    denom = sum(r["tasks_planned"] for r in jc_refs)
    jc_blocks = [r["joint_tasks"] for r in jc_refs]
    lc_orig_blocks = [r["orig_joint_tasks"] for r in lc_sums]
    lcx_blocks = [r["lcx_joint_tasks"] for r in lc_sums]
    dr_orig_blocks = [r["orig_joint_tasks"] for r in dr_sums]
    drx_blocks = [r["lcx_joint_tasks"] for r in dr_sums]

    jc_k1_blocks = [r["first_attempt_joint_tasks"] for r in jc_refs]
    lc_k1_blocks = [r["first_attempt_joint_tasks"] for r in lc_sums]
    dr_k1_blocks = [r["first_attempt_joint_tasks"] for r in dr_sums]

    def _pcts(blocks: list[int], refs: list[dict]) -> list[float]:
        return [100.0 * b / r["tasks_planned"] for b, r in zip(blocks, refs)]

    jc_pcts = _pcts(jc_blocks, jc_refs)
    lc_pcts = _pcts(lc_orig_blocks, lc_sums)
    lcx_pcts = _pcts(lcx_blocks, lc_sums)
    dr_pcts = _pcts(dr_orig_blocks, dr_sums)
    drx_pcts = _pcts(drx_blocks, dr_sums)

    jc_k1_pcts = _pcts(jc_k1_blocks, jc_refs)
    lc_k1_pcts = _pcts(lc_k1_blocks, lc_sums)
    dr_k1_pcts = _pcts(dr_k1_blocks, dr_sums)
    jc_k1_mean, jc_k1_sd = _mean_sd_pct(jc_k1_pcts)
    lc_k1_mean, lc_k1_sd = _mean_sd_pct(lc_k1_pcts)
    dr_k1_mean, dr_k1_sd = _mean_sd_pct(dr_k1_pcts)

    jc_mean, jc_sd = _mean_sd_pct(jc_pcts)
    lc_mean, lc_sd = _mean_sd_pct(lc_pcts)
    lcx_mean, lcx_sd = _mean_sd_pct(lcx_pcts)
    dr_mean, dr_sd = _mean_sd_pct(dr_pcts)
    drx_mean, drx_sd = _mean_sd_pct(drx_pcts)

    jc_sub = sum(r["submitted_waveform_us"] for r in jc_refs)
    lc_sub = sum(r["submitted_waveform_us"] for r in lc_sums)
    dr_sub = sum(r["submitted_waveform_us"] for r in dr_sums)

    comparisons = {
        "channel_effect_lc_ch3_minus_lc": _paired_t_ci_df2([a - b for a, b in zip(dr_pcts, lc_pcts)]),
        "channel_effect_lc_ch3x_minus_lcx": _paired_t_ci_df2([a - b for a, b in zip(drx_pcts, lcx_pcts)]),
        "reassembly_effect_lcx_minus_lc_ch39": _paired_t_ci_df2([a - b for a, b in zip(lcx_pcts, lc_pcts)]),
        "reassembly_effect_lc_ch3x_minus_lc_ch3": _paired_t_ci_df2([a - b for a, b in zip(drx_pcts, dr_pcts)]),
        "same_channel_jc_minus_lc_ch3": _paired_t_ci_df2([a - b for a, b in zip(jc_pcts, dr_pcts)]),
        "same_channel_jc_minus_lc_ch3x": _paired_t_ci_df2([a - b for a, b in zip(jc_pcts, drx_pcts)]),
        "baseline_jc_minus_lc_ch39": _paired_t_ci_df2([a - b for a, b in zip(jc_pcts, lc_pcts)]),
        "baseline_jc_minus_lcx_ch39": _paired_t_ci_df2([a - b for a, b in zip(jc_pcts, lcx_pcts)]),
        "first_attempt_channel_lc_ch3_minus_lc": _paired_t_ci_df2([a - b for a, b in zip(dr_k1_pcts, lc_k1_pcts)]),
        "first_attempt_same_channel_jc_minus_lc_ch3": _paired_t_ci_df2([a - b for a, b in zip(jc_k1_pcts, dr_k1_pcts)]),
        "first_attempt_baseline_jc_minus_lc": _paired_t_ci_df2([a - b for a, b in zip(jc_k1_pcts, lc_k1_pcts)]),
    }

    paired_rows = []
    for idx, (block_idx, _, _, _) in enumerate(triplets_sorted):
        paired_rows.append(
            {
                "block": block_idx,
                "jc_run_id": jc_refs[idx]["run_id"],
                "lc_run_id": lc_sums[idx]["run_id"],
                "lc_ch3_run_id": dr_sums[idx]["run_id"],
                "jc_joint": jc_blocks[idx],
                "lc_orig_joint": lc_orig_blocks[idx],
                "lcx_joint": lcx_blocks[idx],
                "lc_ch3_orig_joint": dr_orig_blocks[idx],
                "lc_ch3x_joint": drx_blocks[idx],
                "diff_lc_ch3_minus_lc_pp": round(dr_pcts[idx] - lc_pcts[idx], 4),
                "diff_lc_ch3x_minus_lc_ch3_pp": round(drx_pcts[idx] - dr_pcts[idx], 4),
                "diff_jc_minus_lc_ch3_pp": round(jc_pcts[idx] - dr_pcts[idx], 4),
                "diff_jc_minus_lc_ch3x_pp": round(jc_pcts[idx] - drx_pcts[idx], 4),
            }
        )

    payload = {
        "schema": "b2z_uc1_ch3_diagnostic_summary_v1",
        "diagnostic_scope_note": (
            "LC_CH3 transmits ch39-whitened ADV_NONCONN_IND C3 fragments on 2410 MHz (ch3) strictly as a "
            "controlled mechanism-isolation diagnostic; non-compliant with standard BLE advertising channels."
        ),
        "tasks_planned_per_mode": denom,
        "modes": {
            "JC": {
                "ble_channel": 3,
                "k": jc_refs[0]["k"],
                "blocks": jc_blocks,
                "pooled": sum(jc_blocks),
                "mean_pct": round(jc_mean, 4),
                "sd_pct": round(jc_sd, 4),
                "submitted_waveform_us": jc_sub,
                "unit_cost_us": _unit_cost(jc_sub, sum(jc_blocks)),
            },
            "LC": {
                "ble_channel": 39,
                "k": lc_sums[0]["k"],
                "blocks": lc_orig_blocks,
                "pooled": sum(lc_orig_blocks),
                "mean_pct": round(lc_mean, 4),
                "sd_pct": round(lc_sd, 4),
                "submitted_waveform_us": lc_sub,
                "unit_cost_us": _unit_cost(lc_sub, sum(lc_orig_blocks)),
                "conflicts": sum(r["tasks_with_any_conflict"] for r in lc_sums),
                "plan_mismatches": sum(r["lcx_plan_mismatch_tasks"] for r in lc_sums),
                "test_fill_failures": sum(r["lcx_test_fill_failures"] for r in lc_sums),
            },
            "LC-X": {
                "ble_channel": 39,
                "k": lc_sums[0]["k"],
                "blocks": lcx_blocks,
                "pooled": sum(lcx_blocks),
                "mean_pct": round(lcx_mean, 4),
                "sd_pct": round(lcx_sd, 4),
                "submitted_waveform_us": lc_sub,
                "unit_cost_us": _unit_cost(lc_sub, sum(lcx_blocks)),
            },
            "LC_CH3": {
                "ble_channel": 3,
                "ble_whitening_channel": 39,
                "standards_compliant": False,
                "k": dr_sums[0]["k"],
                "blocks": dr_orig_blocks,
                "pooled": sum(dr_orig_blocks),
                "mean_pct": round(dr_mean, 4),
                "sd_pct": round(dr_sd, 4),
                "submitted_waveform_us": dr_sub,
                "unit_cost_us": _unit_cost(dr_sub, sum(dr_orig_blocks)),
                "conflicts": sum(r["tasks_with_any_conflict"] for r in dr_sums),
                "plan_mismatches": sum(r["lcx_plan_mismatch_tasks"] for r in dr_sums),
                "test_fill_failures": sum(r["lcx_test_fill_failures"] for r in dr_sums),
            },
            "LC_CH3-X": {
                "ble_channel": 3,
                "ble_whitening_channel": 39,
                "standards_compliant": False,
                "k": dr_sums[0]["k"],
                "blocks": drx_blocks,
                "pooled": sum(drx_blocks),
                "mean_pct": round(drx_mean, 4),
                "sd_pct": round(drx_sd, 4),
                "submitted_waveform_us": dr_sub,
                "unit_cost_us": _unit_cost(dr_sub, sum(drx_blocks)),
            },
        },
        "first_attempt_slice": {
            "JC": {"blocks": jc_k1_blocks, "pooled": sum(jc_k1_blocks), "mean_pct": round(jc_k1_mean, 4), "sd_pct": round(jc_k1_sd, 4)},
            "LC": {"blocks": lc_k1_blocks, "pooled": sum(lc_k1_blocks), "mean_pct": round(lc_k1_mean, 4), "sd_pct": round(lc_k1_sd, 4)},
            "LC_CH3": {"blocks": dr_k1_blocks, "pooled": sum(dr_k1_blocks), "mean_pct": round(dr_k1_mean, 4), "sd_pct": round(dr_k1_sd, 4)},
        },
        "paired_comparisons": comparisons,
        "jc_runs": jc_refs,
        "lc_runs": lc_sums,
        "lc_ch3_runs": dr_sums,
    }

    md_lines = [
        "# Point B (`b=26, z=0`, `Q=6000 µs`) 2410 MHz Diagnostic Mechanism Decomposition",
        "",
        f"> Scope: {payload['diagnostic_scope_note']}",
        "",
        "## 1. Mode Summary (`3 blocks × 100 tasks = 300 tasks/mode`)",
        "",
        "| Mode | Carrier / Whitening | K | Blocks (`/100`) | Pooled (`/" + str(denom) + "`) | Mean ± SD (%) | Unit Cost (µs/task) |",
        "| --- | --- | :-: | --- | ---: | ---: | ---: |",
    ]
    for label, carrier in (
        ("JC", "2410 MHz (ch3 / w3, standard)"),
        ("LC", "2480 MHz (ch39 / w39, standard)"),
        ("LC-X", "2480 MHz (ch39 / w39, offline X-attempt)"),
        ("LC_CH3", "2410 MHz (ch3 / w39, diagnostic)"),
        ("LC_CH3-X", "2410 MHz (ch3 / w39, diagnostic + X-attempt)"),
    ):
        m = payload["modes"][label]
        b_str = "/".join(str(x) for x in m["blocks"])
        md_lines.append(
            f"| {label} | {carrier} | {m['k']} | {b_str} | {m['pooled']}/{denom} | "
            f"{m['mean_pct']:.1f} ± {m['sd_pct']:.1f} | {_fmt_cost(m['unit_cost_us'])} |"
        )
    md_lines.extend(
        [
            "",
            "## 2. Paired Mechanism Contrasts (`df=2`, $t_{0.975,2}=4.303$)",
            "",
            "| Contrast | Block Diffs (pp) | Mean (pp) | 95% t-CI (pp) | Direction / CI Check |",
            "| --- | --- | ---: | --- | --- |",
        ]
    )
    for key, title in (
        ("channel_effect_lc_ch3_minus_lc", "`LC_CH3 − LC` (2410 vs 2480 MHz carrier)"),
        ("channel_effect_lc_ch3x_minus_lcx", "`LC_CH3-X − LC-X` (carrier after X-attempt)"),
        ("reassembly_effect_lcx_minus_lc_ch39", "`LC-X − LC` (X-attempt on ch39)"),
        ("reassembly_effect_lc_ch3x_minus_lc_ch3", "`LC_CH3-X − LC_CH3` (X-attempt on ch3)"),
        ("same_channel_jc_minus_lc_ch3", "`JC − LC_CH3` (same 2410 MHz: co-packaged K=3 vs C3 K=2)"),
        ("same_channel_jc_minus_lc_ch3x", "`JC − LC_CH3-X` (same 2410 MHz after X-attempt)"),
        ("baseline_jc_minus_lc_ch39", "`JC − LC` (overall Q=6000 baseline gap)"),
        ("first_attempt_channel_lc_ch3_minus_lc", "First-attempt (`K=1` slice) `LC_CH3 − LC` (carrier)"),
        ("first_attempt_same_channel_jc_minus_lc_ch3", "First-attempt (`K=1` slice) `JC − LC_CH3` (1 PDU vs 5 frags on ch3)"),
        ("first_attempt_baseline_jc_minus_lc", "First-attempt (`K=1` slice) `JC − LC` (overall)"),
    ):
        p = comparisons[key]
        d_str = " / ".join(f"{x:+.1f}" for x in p["block_diffs_pp"])
        md_lines.append(
            f"| {title} | {d_str} | {p['mean_pp']:+.2f} | [{p['ci95_low_pp']:+.2f}, {p['ci95_high_pp']:+.2f}] | {_describe_ci(p)} |"
        )
    md_lines.append("")

    (output_dir / "ch3_diag_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "ch3_diag_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    _write_csv(output_dir / "ch3_diag_paired_blocks.csv", paired_rows)
    _write_csv(output_dir / "ch3_diag_tasks.csv", all_tasks)
    run_csv_rows = []
    for r in lc_sums + dr_sums:
        run_csv_rows.append(
            {
                "run_id": r["run_id"],
                "block": r["block"],
                "mode": r["mode"],
                "ble_channel": r["ble_channel"],
                "k": r["k"],
                "tasks_planned": r["tasks_planned"],
                "admitted_c3_fragments": r["admitted_c3_fragments"],
                "orig_joint_tasks": r["orig_joint_tasks"],
                "raw_invariant_joint_tasks": r["raw_invariant_joint_tasks"],
                "lcx_joint_tasks": r["lcx_joint_tasks"],
                "tasks_with_any_conflict": r["tasks_with_any_conflict"],
                "lcx_plan_mismatch_tasks": r["lcx_plan_mismatch_tasks"],
                "lcx_test_fill_failures": r["lcx_test_fill_failures"],
                "submitted_waveform_us": r["submitted_waveform_us"],
                "orig_unit_cost_us": r["orig_unit_cost_us"],
                "lcx_unit_cost_us": r["lcx_unit_cost_us"],
            }
        )
    _write_csv(output_dir / "ch3_diag_runs.csv", run_csv_rows)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=EXP_ROOT / "itca_revision_20261201_lcx",
        help="Destination directory for read-only LC-X replay artifacts",
    )
    parser.add_argument(
        "--exp-root",
        type=Path,
        default=EXP_ROOT,
        help="Root directory containing archived *_runNNNN experiment directories",
    )
    parser.add_argument(
        "--p5-runs-csv",
        type=Path,
        default=DEFAULT_P5_RUNS_CSV,
        help="Frozen P5 runs CSV for automated cross-check (pass --no-p5-check to disable)",
    )
    parser.add_argument(
        "--no-p5-check",
        action="store_true",
        help="Skip cross-checking against frozen p5_p4_runs.csv",
    )
    parser.add_argument(
        "--ch3-diagnostic-triplet",
        nargs=4,
        type=int,
        action="append",
        metavar=("BLOCK", "JC_RUN", "LC_RUN", "LC_CH3_RUN"),
        help="Evaluate 3-block {JC, LC, LC_CH3} mechanism-isolation matrix instead of P4 Point B",
    )
    args = parser.parse_args(argv)
    if args.ch3_diagnostic_triplet:
        triplets = [(b, j, l, d) for b, j, l, d in args.ch3_diagnostic_triplet]
        payload = run_ch3_diagnostic_replay(args.output_dir, triplets, exp_root=args.exp_root)
        print(f"Wrote 2410 MHz diagnostic replay artifacts to {args.output_dir}")
        for mode_name in ("JC", "LC", "LC-X", "LC_CH3", "LC_CH3-X"):
            m = payload["modes"][mode_name]
            print(
                f"  {mode_name:8s}: {m['pooled']}/{payload['tasks_planned_per_mode']} "
                f"({m['mean_pct']:.1f} ± {m['sd_pct']:.1f}%, unit_cost={_fmt_cost(m['unit_cost_us'])} us)"
            )
        return 0
    p5_csv = None if args.no_p5_check else args.p5_runs_csv
    payload = run_p4_point_b_replay(args.output_dir, exp_root=args.exp_root, p5_runs_csv=p5_csv)
    print(f"Wrote LC-X replay artifacts to {args.output_dir}")
    for strat in ("k1", "q6000"):
        c = payload["cells"][strat]
        print(
            f"  B-{strat}: orig={c['lc_orig_joint_pooled']}/300 -> "
            f"raw_inv={c['lc_raw_invariant_joint_pooled']}/300 -> "
            f"lcx={c['lcx_joint_pooled']}/300 "
            f"(BLE {c['lc_ble_orig_pooled']}->{c['lc_ble_lcx_pooled']}/300, "
            f"conflict_tasks={c['tasks_with_any_conflict']}, "
            f"plan_mismatch={c['total_plan_mismatches']}, fill_fail={c['total_test_fill_failures']})"
        )
    p5_chk = payload["p5_freeze_cross_check"]
    if p5_chk["checked"]:
        print(f"  P5 frozen check: all_matched={p5_chk['all_matched']} ({p5_chk['runs_checked']} runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
