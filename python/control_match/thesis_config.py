"""Build the shared run manifest and board reference vectors for thesis experiments."""
from __future__ import annotations

import argparse
import binascii
import json
from pathlib import Path
import struct

from .compact import uc1_extension
from .uc1_config import digest, uc1_burst_table

SCHEMA = "b2z_thesis_config_v1"
MODE_CODES = {"JC": 1, "SC": 2, "LC": 3, "pure": 5, "carried": 6}
PROFILE_CODES = {"core": 0, "sparse": 1}
POLICY_CODES = {"k": 0, "budget": 1}
DMA_MARGIN_US = 5000
POST_PAD_US = 10
SEPARATE_GAP_US = 1000
TICK_US = 1000
FIRST_SLOT = 10
MAX_SLOTS = 1024
MAX_DURATION_MS = 600000
MAX_COMMAND_CHARS = 190
SAMPLE_RATES = (4000000, 8000000, 12000000, 16000000, 20000000)
BENCH_SERIALS = ("000000000000000017c467dc3348a6c3", "000000000000000017c467dc2926a0c3")
BOARD_FIELDS = (
    "run_id", "period_ms", "tasks", "ble_extra", "ieee_extra", "mode_code",
    "policy_code", "value", "profile_code", "task_spacing_slots", "valid_slots",
    "execute_slots", "aux_offset_us", "beacon_start_slot", "beacon_interval_slots",
    "run_budget_us",
)
RECORD_HEADER = struct.Struct("<BBHIHIHBHHHB")


class ConfigError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        super().__init__(f"{code}: {detail}")


def _integer(name: str, value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ConfigError("domain", f"{name} must be an integer in {low}..{high}")


def auxptr_units(offset_us: int) -> tuple[int, int]:
    """Return the exact unit and 13-bit offset adopted for a thesis primary."""
    for unit_us in (30, 300):
        value, remainder = divmod(offset_us, unit_us)
        if not remainder and 1 <= value <= 8191:
            return unit_us, value
    raise ConfigError("aux_offset", "expected an exact nonzero 13-bit AuxPtr offset")



def _command_fields(command: int, side: str) -> tuple[int, int, int]:
    target = 1 if side == "ble" else 2
    return target, 1, command + target - 1

def encode_record(run_id: int, period_ms: int, row: dict, side: str, extra: int) -> str:
    """Reference app bytes for board/host comparison, never receiver reconstruction."""
    command = row["command_id"]
    if command:
        target, opcode, arg = _command_fields(command, side)
        valid = row["valid_offset_ms"]
        execute = row["execute_offset_ms"]
        payload = uc1_extension(run_id, command, side, extra)
    else:
        target = opcode = arg = valid = execute = 0
        payload = bytes(extra)
    header = RECORD_HEADER.pack(
        0xC1, 0x11 if command else 0x10, run_id, row["slot"], period_ms,
        command, target, opcode, arg, valid, execute, extra,
    )
    record = header + payload
    return (record + binascii.crc_hqx(record, 0xFFFF).to_bytes(2, "little")).hex()


def generate(
    run_id: int,
    *,
    mode: str = "JC",
    profile: str = "core",
    period_ms: int = 500,
    tasks: int = 6,
    ble_extra: int = 0,
    ieee_extra: int = 0,
    policy: str = "k",
    value: int = 1,
    task_spacing_slots: int = 6,
    valid_slots: int | None = None,
    execute_slots: int | None = None,
    aux_offset_us: int | None = None,
    beacon_start_slot: int = 0,
    beacon_interval_slots: int = 0,
    run_budget_us: int = 0,
    sample_rate: int = 4000000,
    ble_serial: str = BENCH_SERIALS[1],
    ieee_serial: str = BENCH_SERIALS[0],
    clock_master_serial: str = BENCH_SERIALS[0],
    lna: int = 16,
    vga: int = 16,
    rf_condition: str = "R0",
    stage: str = "development",
    block: int | None = None,
    capture_lead_s: int = 5,
    capture_tail_s: int = 5,
    calibration_id: str | None = None,
    tolerance_us: int | None = None,
    iq_retention: str = "full",
) -> dict:
    for name, field, low, high in (
        ("run_id", run_id, 1, 65535), ("period_ms", period_ms, 1, 65535),
        ("tasks", tasks, 1, MAX_SLOTS), ("ble_extra", ble_extra, 0, 26),
        ("ieee_extra", ieee_extra, 0, 6), ("value", value, 1, 0xFFFFFFFF),
        ("task_spacing_slots", task_spacing_slots, 1, MAX_SLOTS),
        ("beacon_start_slot", beacon_start_slot, 0, MAX_SLOTS - 1),
        ("beacon_interval_slots", beacon_interval_slots, 0, MAX_SLOTS),
        ("run_budget_us", run_budget_us, 0, 0xFFFFFFFF),
    ):
        _integer(name, field, low, high)
    if mode not in MODE_CODES or profile not in PROFILE_CODES or policy not in POLICY_CODES:
        raise ConfigError("domain", "unknown mode, profile, or policy")
    if ble_extra + 4 * ieee_extra > 26 or (mode in ("pure", "carried") and ble_extra):
        raise ConfigError("layout", "outside the UC1 working layout or BLE bytes in IEEE-only mode")
    if profile == "sparse" and mode != "JC":
        raise ConfigError("profile", "the sparse signal pair uses JC")
    if not beacon_interval_slots and beacon_start_slot:
        raise ConfigError("beacon", "disabled grid requires start 0")
    if beacon_interval_slots and profile != "sparse":
        raise ConfigError("beacon", "the beacon grid requires the sparse profile")

    ieee_air_us = (136 + 4 * ieee_extra) * 8
    mapped_bytes = 136 + 4 * ieee_extra
    secondary_payload_bytes = {"JC": 43 + ble_extra + mapped_bytes, "SC": 43 + ble_extra,
                               "carried": 17 + mapped_bytes}.get(mode, 0)
    if mode == "pure":
        bursts = [("ieee", ieee_air_us)]
    elif mode == "carried":
        bursts = [("primary", 136), ("secondary", (secondary_payload_bytes + 10) * 8)]
    else:
        bursts = uc1_burst_table(ble_extra, ieee_extra, mode)
    uses_aux = bool(secondary_payload_bytes)
    if aux_offset_us is None:
        aux_offset_us = 300000 if uses_aux else 0
    _integer("aux_offset_us", aux_offset_us, 0, 8191 * 300)
    if uses_aux:
        aux_unit_us, aux_count = auxptr_units(aux_offset_us)
        if aux_offset_us < bursts[0][1] + POST_PAD_US + TICK_US:
            raise ConfigError("aux_offset", "primary and one scheduling tick must fit before secondary")
        slot_air_us = aux_offset_us + sum(air + POST_PAD_US for _, air in bursts[1:])
        if mode == "SC":
            slot_air_us += SEPARATE_GAP_US
    else:
        if aux_offset_us:
            raise ConfigError("aux_offset", "mode has no primary/secondary schedule")
        aux_unit_us = aux_count = 0
        slot_air_us = sum(air + POST_PAD_US for _, air in bursts)
        slot_air_us += (len(bursts) - 1) * SEPARATE_GAP_US
    # This is a static floor. Generation, retuning and actual jitter still need board validation.
    slot_floor_us = slot_air_us + DMA_MARGIN_US + TICK_US
    if period_ms * 1000 <= slot_floor_us:
        raise ConfigError("slot_guard", f"slot must exceed static floor {slot_floor_us} us")

    total_slots = FIRST_SLOT + task_spacing_slots * tasks
    duration_ms = total_slots * period_ms
    if total_slots > MAX_SLOTS:
        raise ConfigError("slot_capacity", f"{total_slots} slots exceeds {MAX_SLOTS}")
    if duration_ms > MAX_DURATION_MS:
        raise ConfigError("duration", f"{duration_ms} ms exceeds {MAX_DURATION_MS}")
    if beacon_interval_slots and beacon_start_slot >= total_slots:
        raise ConfigError("beacon", "grid starts beyond the plan")

    attempt_cost = sum(air for _, air in bursts)
    k = value if policy == "k" else value // attempt_cost
    if not 1 <= k <= 4:
        raise ConfigError("k", "resolved K must be 1..4")
    if k > task_spacing_slots:
        raise ConfigError("overlap", "command attempts overlap adjacent task slots")
    if valid_slots is None:
        valid_slots = max(1, task_spacing_slots - 1)
    if execute_slots is None:
        execute_slots = max(2, task_spacing_slots)
    for name, field in (("valid_slots", valid_slots), ("execute_slots", execute_slots)):
        _integer(name, field, 0, 65535)
    if not k - 1 <= valid_slots < execute_slots or execute_slots * period_ms > 65535:
        raise ConfigError("ve_offsets", "require K-1 <= valid < execute and uint16 millisecond offsets")

    task_rows = []
    command_slots = {}
    for command in range(1, tasks + 1):
        first = FIRST_SLOT + (command - 1) * task_spacing_slots
        valid = (first + valid_slots) * period_ms
        execute = (first + execute_slots) * period_ms
        task_rows.append(dict(command_id=command, first_slot=first, attempts=k,
                              valid_until_ms=valid, execute_at_ms=execute))
        for retry in range(k):
            slot = first + retry
            command_slots[slot] = dict(command_id=command, attempt=retry + 1,
                                       valid_offset_ms=valid - slot * period_ms,
                                       execute_offset_ms=execute - slot * period_ms)
    grid = set(range(beacon_start_slot, total_slots, beacon_interval_slots)) if beacon_interval_slots else set()
    beacons = grid.difference(command_slots)
    plan = []
    for slot in range(total_slots):
        event = command_slots.get(slot)
        kind = "command" if event else "beacon" if slot in beacons else "silent"
        row = dict(slot=slot, kind=kind, beacon_candidate=slot in grid,
                   waveform_us=attempt_cost if kind != "silent" else 0)
        if kind != "silent":
            row.update(event or dict(command_id=0, attempt=None, valid_offset_ms=0, execute_offset_ms=0))
            row["ieee_record_hex"] = encode_record(run_id, period_ms, row, "zigbee", ieee_extra)
            if mode not in ("pure", "carried"):
                row["ble_record_hex"] = encode_record(run_id, period_ms, row, "ble", ble_extra)
        plan.append(row)
    waveform_us = (len(command_slots) + len(beacons)) * attempt_cost
    if run_budget_us and waveform_us > run_budget_us:
        raise ConfigError("run_budget", f"plan costs {waveform_us} us, including beacons")

    for name, field in (("ble_serial", ble_serial), ("ieee_serial", ieee_serial)):
        if not isinstance(field, str) or not field or any(c not in "0123456789abcdef" for c in field):
            raise ConfigError("capture", f"invalid {name}: use full lowercase hexadecimal serial")
    if ble_serial.endswith(ieee_serial) or ieee_serial.endswith(ble_serial):
        raise ConfigError("capture", "distinct non-overlapping device serials required")
    if clock_master_serial not in (ble_serial, ieee_serial):
        raise ConfigError("capture", "clock master must be one of the selected devices")
    if sample_rate not in SAMPLE_RATES or type(sample_rate) is not int:
        raise ConfigError("capture", "unsupported HackRF sample rate")
    if type(lna) is not int or type(vga) is not int or lna not in range(0, 41, 8) or vga not in range(0, 63, 2):
        raise ConfigError("capture", "unsupported HackRF sample rate or gain")
    _integer("capture_lead_s", capture_lead_s, 1, 60)
    _integer("capture_tail_s", capture_tail_s, 1, 60)
    if block is not None:
        _integer("block", block, 1, 65535)
    if tolerance_us is not None:
        _integer("tolerance_us", tolerance_us, 0, 0xFFFFFFFF)
    if stage not in ("development", "calibration", "pilot", "held_out") or iq_retention not in ("full", "windows"):
        raise ConfigError("capture", "unsupported stage or IQ retention")

    board = dict(run_id=run_id, period_ms=period_ms, tasks=tasks, ble_extra=ble_extra,
                 ieee_extra=ieee_extra, mode_code=MODE_CODES[mode], policy_code=POLICY_CODES[policy],
                 value=value, profile_code=PROFILE_CODES[profile], task_spacing_slots=task_spacing_slots,
                 valid_slots=valid_slots, execute_slots=execute_slots, aux_offset_us=aux_offset_us,
                 beacon_start_slot=beacon_start_slot, beacon_interval_slots=beacon_interval_slots,
                 run_budget_us=run_budget_us)
    command = "b2z_thesis_start? " + " ".join(str(board[key]) for key in BOARD_FIELDS)
    if len(command) > MAX_COMMAND_CHARS:
        raise ConfigError("command_length", "UART command exceeds 190 characters")

    capture_ms = duration_ms + 1000 * (capture_lead_s + capture_tail_s)
    capture_samples = capture_ms * sample_rate // 1000
    has_ble_capture = mode != "pure"
    cfg = dict(schema=SCHEMA, mode=mode, profile=profile, policy=policy, board=board,
               board_command=command, k=k, duration_ms=duration_ms, planned_slots=total_slots,
               slot_floor_us=slot_floor_us, auxptr=dict(unit_us=aux_unit_us, count=aux_count),
               layout=dict(run_id=run_id, mode=mode, period_ms=period_ms,
                           ble_extra=ble_extra, ieee_extra=ieee_extra,
                           ble_channel=39 if mode == "LC" else 3, ieee_channel=12,
                           marker_offset_valid=mode == "JC",
                           ble_application=mode not in ("pure", "carried"),
                           secondary_payload_bytes=secondary_payload_bytes,
                           manufacturer_ad_length=3 + mapped_bytes if mode == "carried" else None,
                           mapped_offset=17 if mode == "carried" else 43 + ble_extra if mode == "JC" else None,
                           marker_offset_us=400 + 8 * ble_extra if mode == "JC" else None),
               burst_table=[dict(kind=kind, air_us=air) for kind, air in bursts],
               cost_per_attempt_us=attempt_cost, planned_attempts=len(command_slots),
               beacon_candidates=len(grid), beacon_skipped=len(grid.intersection(command_slots)),
               planned_time_updates=len(beacons), planned_waveform_us=waveform_us,
               unused_run_budget_us=run_budget_us - waveform_us if run_budget_us else None,
               acquisition=dict(sample_rate=sample_rate, samples_per_device=capture_samples,
                                expected_iq_bytes=2 * capture_samples * (2 if has_ble_capture else 1),
                                ble_serial=ble_serial, ieee_serial=ieee_serial, capture_ble=has_ble_capture,
                                clock_master_serial=clock_master_serial, lna=lna, vga=vga,
                                lead_s=capture_lead_s, tail_s=capture_tail_s, iq_retention=iq_retention),
               analysis=dict(rf_condition=rf_condition, stage=stage, block=block,
                             calibration_id=calibration_id, tolerance_us=tolerance_us,
                             observation_duration_ms=duration_ms, sign_convention="ieee_minus_ble"),
               tasks=task_rows, slots=plan)
    cfg["sha256"] = digest(cfg)
    return cfg


def load(path: Path) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict) or cfg.get("schema") != SCHEMA or cfg.get("sha256") != digest(cfg):
        raise ConfigError("manifest", "schema or SHA-256 mismatch")
    return cfg




def control_registration(cfg: dict) -> dict:
    """Adapt the P1 task template for the existing side-local event logger."""
    tasks = []
    for task in cfg["tasks"]:
        row = task.copy()
        for side in ("ble", "zigbee"):
            target, opcode, arg = _command_fields(task["command_id"], side)
            row.update({f"{side}_target": target, f"{side}_opcode": opcode, f"{side}_arg": arg})
        tasks.append(row)
    return {"schema": SCHEMA, "profile": cfg["profile"], "layout": cfg["layout"],
            "tasks": tasks, "source_manifest_sha256": cfg["sha256"]}

def receiver_config(args, side: str) -> dict:
    """Require the manifest's actual channel and capture settings for offline decoding."""
    if args.uc1_config or args.n5_config:
        raise ConfigError("receiver", "thesis, UC1 and N5 manifests are mutually exclusive")
    cfg = load(Path(args.thesis_config))
    acquisition = cfg["acquisition"]
    layout = cfg["layout"]
    expected_layout = "joint" if cfg["mode"] == "JC" else "separate"
    if not args.iq_file or args.format != "ci8" or args.duration != 0:
        raise ConfigError("receiver", "thesis decoding requires full offline ci8 input")
    if (args.run_id != cfg["board"]["run_id"] or args.sample_rate != acquisition["sample_rate"]
            or args.control_layout != expected_layout):
        raise ConfigError("receiver", "run, sample rate and control layout must match the manifest")
    if side == "ble":
        channel = layout["ble_channel"]
        frequency = 2480000000 if channel == 39 else 2410000000
        if (not acquisition["capture_ble"] or args.channels != [channel] or
                args.whitening_channels != [channel] or args.diagnostic_legacy_on_secondary):
            raise ConfigError("receiver", "BLE capture and whitening must match the manifest")
    else:
        frequency = 2410000000
        if args.channel != layout["ieee_channel"] or args.command_id is not None:
            raise ConfigError("receiver", "IEEE capture channel and all-command filter must match the manifest")
    targets = [1 if side == "ble" else 2]
    if args.center_hz != frequency:
        raise ConfigError("receiver", "center frequency differs from the capture")
    if args.control_assumed_reference_bound_ms is not None:
        raise ConfigError("receiver", "external reference bound remains unknown")
    if args.control_target_id and (cfg["mode"] != "JC" or args.control_target_id != targets):
        raise ConfigError("receiver", "only planned JC targets can enable the control engine")
    return cfg

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="JSON object containing generate() keyword arguments")
    parser.add_argument("--output", type=Path, required=True, help="new manifest path")
    args = parser.parse_args(argv)
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        cfg = generate(**request)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(cfg, output, indent=2, ensure_ascii=False)
            output.write("\n")
    except (OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(cfg["board_command"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
