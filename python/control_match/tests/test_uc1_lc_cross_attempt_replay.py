import binascii
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from control_match.compact import uc1_extension
from control_match.uc1_lc_cross_attempt_replay import (
    _describe_ci,
    _describe_unit_cost_comparison,
    _extract_c3_fragment,
    evaluate_task_fragments,
)


def _build_uc1_ble_record(
    *,
    run_id: int = 2742,
    slot_index: int = 10,
    period_ms: int = 500,
    command_id: int = 1,
    target_id: int = 1,
    opcode: int = 1,
    arg: int = 1,
    valid_until_ms: int = 7500,
    execute_at_ms: int = 8000,
    ble_extra: int = 26,
    extra_override: bytes | None = None,
    corrupt_crc: bool = False,
) -> bytes:
    ref_ms = slot_index * period_ms
    valid_off = valid_until_ms - ref_ms
    exec_off = execute_at_ms - ref_ms
    extra = extra_override if extra_override is not None else uc1_extension(run_id, command_id, "ble", ble_extra)
    header = struct.pack(
        "<BBHIHIHBHHHB",
        0xC1,
        0x11,
        run_id,
        slot_index,
        period_ms,
        command_id,
        target_id,
        opcode,
        arg,
        valid_off,
        exec_off,
        ble_extra,
    )
    body = header + extra
    crc = binascii.crc_hqx(body, 0xFFFF)
    if corrupt_crc:
        crc ^= 0x0001
    return body + struct.pack("<H", crc)


def _split_c3_fragments(
    record: bytes,
    *,
    sender: str = "C1:A2:A3:A4:A5:A6",
    run_id: int = 2742,
    slot_index: int = 10,
    command_id: int = 1,
    sample_time_s: float = 1.0,
) -> list[dict]:
    total = len(record)
    count = (total + 11) // 12
    out = []
    for idx in range(count):
        chunk = record[idx * 12 : min(total, (idx + 1) * 12)]
        out.append(
            {
                "sender": sender,
                "run_id": run_id,
                "slot_index": slot_index,
                "command_id": command_id,
                "fragment_index": idx,
                "fragment_count": count,
                "total_len": total,
                "chunk": chunk,
                "sample_time_s": sample_time_s + idx * 0.002,
            }
        )
    return out


LAYOUT_B_LC = {
    "wire_format": "UC1",
    "wire_version": 1,
    "run_id": 2742,
    "mode": "LC",
    "period_ms": 500,
    "ble_extra": 26,
    "ieee_extra": 0,
    "marker_offset_valid": False,
    "marker_offset_us": None,
}

EXPECTED_TASK_1 = {
    "command_id": 1,
    "first_slot": 10,
    "attempts": 2,
    "valid_until_ms": 7500,
    "execute_at_ms": 8000,
    "ble_target": 1,
    "ble_opcode": 1,
    "ble_arg": 1,
    "zigbee_target": 2,
    "zigbee_opcode": 1,
    "zigbee_arg": 2,
}


class TestUC1LCCrossAttemptReplay(unittest.TestCase):
    def setUp(self) -> None:
        self.rec_s10 = _build_uc1_ble_record(slot_index=10)
        self.rec_s11 = _build_uc1_ble_record(slot_index=11)
        self.frags_s10 = _split_c3_fragments(self.rec_s10, slot_index=10, sample_time_s=5.0)
        self.frags_s11 = _split_c3_fragments(self.rec_s11, slot_index=11, sample_time_s=5.5)

    def test_single_attempt_complete(self) -> None:
        res = evaluate_task_fragments(
            self.frags_s10,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["orig_ble_ok"])
        self.assertTrue(res["raw_invariant_only_ok"])
        self.assertTrue(res["lcx_ble_ok"])
        self.assertTrue(res["lcx_plan_match_ok"])
        self.assertTrue(res["lcx_test_fill_ok"])
        self.assertFalse(res["has_any_conflict"])
        self.assertEqual(res["orig_valid_slots"], [10])
        self.assertEqual(res["lcx_verified_terminal_slots"], [10])

    def test_invariant_middle_borrow_passes_raw_and_lcx(self) -> None:
        frags = [self.frags_s10[0], self.frags_s10[1], self.frags_s10[3], self.frags_s10[4], self.frags_s11[2]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertFalse(res["orig_ble_ok"])
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["raw_invariant_only_ok"])
        self.assertTrue(res["lcx_ble_ok"])
        self.assertTrue(res["lcx_plan_match_ok"])
        self.assertEqual(res["lcx_verified_terminal_slots"], [10])

    def test_forward_projection_f0_f1_s10_to_f4_s11(self) -> None:
        frags = [self.frags_s10[0], self.frags_s10[1], self.frags_s10[2], self.frags_s11[3], self.frags_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertFalse(res["orig_ble_ok"])
        self.assertFalse(res["raw_invariant_only_ok"])
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["lcx_ble_ok"])
        self.assertTrue(res["lcx_plan_match_ok"])
        self.assertEqual(res["lcx_verified_terminal_slots"], [11])

    def test_backward_projection_f0_f1_s11_to_f4_s10(self) -> None:
        frags = [self.frags_s10[2], self.frags_s10[4], self.frags_s11[0], self.frags_s11[1], self.frags_s11[3]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertFalse(res["orig_ble_ok"])
        self.assertFalse(res["raw_invariant_only_ok"])
        self.assertTrue(res["lcx_ble_ok"])
        self.assertTrue(res["lcx_plan_match_ok"])
        self.assertEqual(res["lcx_verified_terminal_slots"], [10])

    def test_valid_crc_but_command_mismatches_plan_rejected(self) -> None:
        # Both attempts carry a valid CRC-16 UC1 record, but ble_arg=99 disagrees with planned ble_arg=1.
        wrong_s10 = _split_c3_fragments(_build_uc1_ble_record(slot_index=10, arg=99), slot_index=10)
        wrong_s11 = _split_c3_fragments(_build_uc1_ble_record(slot_index=11, arg=99), slot_index=11)
        frags = [wrong_s10[0], wrong_s10[1], wrong_s10[2], wrong_s11[3], wrong_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["index_union_ok"])
        self.assertFalse(res["has_any_conflict"])
        self.assertFalse(res["crc_failure_after_projection"])
        self.assertTrue(res["plan_mismatch_after_crc"])
        self.assertFalse(res["lcx_ble_ok"])
        self.assertFalse(res["lcx_plan_match_ok"])
        self.assertEqual(res["lcx_reason"], "command_plan_mismatch")

    def test_valid_crc_but_test_fill_mismatch_rejected(self) -> None:
        bad_extra = bytes([0x55] * 26)
        wrong_s10 = _split_c3_fragments(_build_uc1_ble_record(slot_index=10, extra_override=bad_extra), slot_index=10)
        wrong_s11 = _split_c3_fragments(_build_uc1_ble_record(slot_index=11, extra_override=bad_extra), slot_index=11)
        frags = [wrong_s10[0], wrong_s10[1], wrong_s10[2], wrong_s11[3], wrong_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["test_fill_mismatch_after_crc"])
        self.assertFalse(res["lcx_ble_ok"])
        self.assertFalse(res["lcx_test_fill_ok"])
        self.assertEqual(res["lcx_reason"], "test_fill_mismatch")

    def test_corrupted_terminal_crc_rejected_by_lcx(self) -> None:
        bad_s11 = _split_c3_fragments(_build_uc1_ble_record(slot_index=11, corrupt_crc=True), slot_index=11)
        frags = [self.frags_s10[0], self.frags_s10[1], self.frags_s10[2], bad_s11[3], bad_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["index_union_ok"])
        self.assertFalse(res["lcx_ble_ok"])
        self.assertTrue(res["crc_failure_after_projection"])

    def test_projected_deadline_conflict_rejected(self) -> None:
        shifted_s11 = _split_c3_fragments(
            _build_uc1_ble_record(slot_index=11, valid_until_ms=8000, execute_at_ms=8500),
            slot_index=11,
        )
        frags = [self.frags_s10[0], self.frags_s10[1], self.frags_s10[2], self.frags_s10[3], shifted_s11[1], shifted_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["projected_content_conflict"])
        self.assertTrue(res["has_any_conflict"])
        self.assertFalse(res["lcx_ble_ok"])

    def test_partial_task_still_detects_cross_slot_conflict(self) -> None:
        # Missing f0 and f4 (index_union_ok=False), yet f1 in slot 10 vs slot 11 disagree in absolute V/E!
        shifted_s11 = _split_c3_fragments(
            _build_uc1_ble_record(slot_index=11, valid_until_ms=8000, execute_at_ms=8500),
            slot_index=11,
        )
        frags = [self.frags_s10[1], self.frags_s10[2], shifted_s11[1]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertFalse(res["index_union_ok"])
        self.assertTrue(res["projected_content_conflict"])
        self.assertTrue(res["has_any_conflict"])
        self.assertFalse(res["lcx_ble_ok"])

    def test_same_slot_duplicate_conflict_keeps_index_union_separate(self) -> None:
        bad_dup = dict(self.frags_s10[2], chunk=bytes([b ^ 0xFF for b in self.frags_s10[2]["chunk"]]))
        frags = list(self.frags_s10) + [bad_dup]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        # All 5 indices were observed, so raw index_union_ok is True while conflict & recovery fail.
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["same_slot_duplicate_conflict"])
        self.assertTrue(res["has_any_conflict"])
        self.assertFalse(res["orig_ble_ok"])
        self.assertFalse(res["lcx_ble_ok"])

    def test_c3_metadata_conflict_within_attempt_rejected(self) -> None:
        # Inject a structurally valid 3-fragment (total=28) C3 packet into slot 10 alongside valid 5-fragment C3 packets
        rec_28 = _build_uc1_ble_record(slot_index=10, ble_extra=2)
        bad_meta = _split_c3_fragments(rec_28, slot_index=10)[0]
        frags = list(self.frags_s10) + [bad_meta]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["index_union_ok"])
        self.assertTrue(res["metadata_conflict"])
        self.assertEqual(res["metadata_mismatch_fragments"], 1)
        self.assertTrue(res["has_any_conflict"])
        self.assertFalse(res["orig_ble_ok"])
        self.assertFalse(res["lcx_ble_ok"])
        self.assertEqual(res["lcx_reason"], "metadata_conflict")

    def test_multi_sender_not_spliced(self) -> None:
        other_s11 = _split_c3_fragments(self.rec_s11, sender="AA:BB:CC:DD:EE:FF", slot_index=11)
        frags = [self.frags_s10[0], self.frags_s10[1], self.frags_s10[2], other_s11[3], other_s11[4]]
        res = evaluate_task_fragments(
            frags,
            run_id=2742,
            command_id=1,
            planned_slots=(10, 11),
            frag_count=5,
            total_len=52,
            layout=LAYOUT_B_LC,
            expected_task=EXPECTED_TASK_1,
        )
        self.assertTrue(res["multi_sender_conflict"])
        self.assertTrue(res["has_any_conflict"])
        self.assertFalse(res["index_union_ok"])
        self.assertFalse(res["lcx_ble_ok"])

    def test_dynamic_report_helpers_handle_opposite_signs_and_na(self) -> None:
        self.assertIn("N/A", _describe_unit_cost_comparison(5000.0, None, None, "LC-X"))
        self.assertIn("higher than", _describe_unit_cost_comparison(6000.0, 5000.0, 20.0, "LC-X"))
        self.assertIn("lower than", _describe_unit_cost_comparison(4000.0, 5000.0, -20.0, "LC-X"))
        self.assertIn("does not cross zero", _describe_ci({"df": 2, "crosses_zero": False, "exceeds_plus_minus_100": False}))
        self.assertIn("lies within ±100 pp", _describe_ci({"df": 2, "crosses_zero": False, "exceeds_plus_minus_100": False}))

    def test_extract_c3_rejects_bad_shape_and_non_legacy(self) -> None:
        header = struct.pack("<BBHIIBBB", 0xC3, 1, 2742, 10, 1, 0, 5, 52)
        chunk = self.rec_s10[:12]
        pkt = {
            "crc_ok": True,
            "kind": "legacy",
            "sample_time_s": 5.0,
            "extended": {
                "adva": "C1:A2:A3:A4:A5:A6",
                "ad_structures": [{"type": 255, "company_id": 65535, "data_hex": (b"\xff\xff" + header + chunk).hex()}],
            },
        }
        frag, err = _extract_c3_fragment(pkt, allowed_kinds=("legacy",))
        self.assertIsNone(err)
        self.assertEqual(frag["command_id"], 1)
        pkt_aux = dict(pkt, kind="auxiliary")
        frag2, err2 = _extract_c3_fragment(pkt_aux, allowed_kinds=("legacy",))
        self.assertIsNone(frag2)
        self.assertIsNone(err2)


if __name__ == "__main__":
    unittest.main()
