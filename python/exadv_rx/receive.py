#!/usr/bin/env python3
"""HackRF exadv receiver: fixed RF capture, optionally several in-band channels."""
from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time

import numpy as np

try:
    from .decoder import ChannelDecoder, IQDCBlocker
    from .protocol import DiagnosticEventMatcher, EventMatcher, channel_frequency
except ImportError:
    from decoder import ChannelDecoder, IQDCBlocker
    from protocol import DiagnosticEventMatcher, EventMatcher, channel_frequency

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment_tools.reporting import output_prefix, write_receiver_reports
from control_match.packet_adapter import control_payload
from control_match.protocol import control_record
from control_match.compact import BLEControlExtractor
from control_match.control_engine import EngineConfig
from control_match.live_control import ControlSession
from exadv_rx.arguments import parse_args




class Capture:
    """Drain stdout independently; abort explicitly on application queue overflow."""
    def __init__(self, args, save_file=None, stderr_file=None):
        self.args = args
        self.save_file = save_file
        self.stderr_file = stderr_file
        self.queue = queue.Queue(maxsize=args.queue_blocks)
        self.done = threading.Event()
        self.stop = threading.Event()
        self.error = None
        self.proc = None
        self.command = None
        self.stats = Counter()
        self.stderr_tail = deque(maxlen=40)
        self.thread = None
        self.stderr_thread = None

    def start(self):
        if self.args.iq_file:
            self.stream = self.args.iq_file.open("rb")
        else:
            executable = shutil.which("hackrf_transfer")
            if not executable:
                raise RuntimeError("hackrf_transfer not found; install HackRF tools or use --iq-file")
            a = self.args
            self.command = [executable, "-r", "-", "-f", str(round(a.center_hz)),
                            "-s", str(a.sample_rate), "-l", str(a.lna), "-g", str(a.vga),
                            "-a", str(int(a.amp)), "-p", "0"]
            if a.serial:
                self.command += ["-d", a.serial]
            if a.duration:
                self.command += ["-n", str(max(1, int(a.duration * a.sample_rate)))]
            self.proc = subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.stream = self.proc.stdout
            self.stderr_thread = threading.Thread(target=self._stderr, daemon=True)
            self.stderr_thread.start()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _stderr(self):
        for line in iter(self.proc.stderr.readline, b""):
            value = line.decode(errors="replace")
            self.stderr_tail.append(value.rstrip())
            if self.stderr_file:
                self.stderr_file.write(value)
                self.stderr_file.flush()

    def _read(self):
        width = 2 if self.args.format == "ci8" else 8
        remaining = int(self.args.duration * self.args.sample_rate) * width if self.args.duration else None
        try:
            while not self.stop.is_set() and (remaining is None or remaining > 0):
                size = self.args.block_samples * width
                if remaining is not None:
                    size = min(size, remaining)
                chunk = self.stream.read(size)
                if not chunk:
                    break
                if remaining is not None:
                    remaining -= len(chunk)
                self.stats["bytes_read"] += len(chunk)
                if self.save_file:
                    self.save_file.write(chunk)
                if self.proc:
                    try:
                        self.queue.put_nowait(chunk)
                    except queue.Full:
                        self.stats["queue_overflow"] += 1
                        self.error = "live decode queue overflow; capture incomplete, reduce CPU load or record/replay IQ"
                        break
                else:
                    # A file can be backpressured; do not label offline pacing as loss.
                    while not self.stop.is_set():
                        try:
                            self.queue.put(chunk, timeout=.1)
                            break
                        except queue.Full:
                            pass
                self.stats["queue_high_water"] = max(self.stats["queue_high_water"], self.queue.qsize())
        except Exception as exc:
            self.error = f"capture read failed: {exc}"
        finally:
            self.done.set()

    def close(self):
        self.stop.set()
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3)
        if self.thread:
            self.thread.join(timeout=3)
        if self.stderr_thread:
            self.stderr_thread.join(timeout=3)
        if hasattr(self, "stream"):
            self.stream.close()
        if self.proc:
            self.proc.stderr.close()


def main(argv=None):
    args = parse_args(argv)
    prefix = output_prefix(args, "ble")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    paths = {name: Path(str(prefix) + suffix) for name, suffix in
             (("packets", ".packets.jsonl"), ("events", ".events.jsonl"),
              ("summary", ".summary.json"), ("text", ".summary.txt"), ("report", ".report.md"),
              ("stderr", ".hackrf.log"))}
    if args.save_iq:
        paths["iq"] = Path(str(prefix) + "." + args.format)
    uc1_cfg = None
    if getattr(args, "uc1_config", None):
        from control_match.uc1_config import load as load_uc1
        uc1_cfg = load_uc1(args.uc1_config, args.run_id)
    thesis_cfg = None
    if getattr(args, "thesis_config", None):
        from control_match.thesis_config import load as load_thesis
        thesis_cfg = load_thesis(args.thesis_config)
    experiment_cfg = thesis_cfg or uc1_cfg
    uc1_layout = experiment_cfg["layout"] if experiment_cfg else None
    carried_ble = thesis_cfg is not None and not uc1_layout["ble_application"]
    control_config = None
    if args.control_target_id:
        from control_match.n5_config import load as load_n5
        from control_match.thesis_config import control_registration
        control_config = EngineConfig(
            n5_registration=load_n5(args.n5_config, args.run_id) if getattr(args, "n5_config", None) else None,
            uc1_config=control_registration(thesis_cfg) if thesis_cfg else uc1_cfg,
            side="ble",
            run_id=args.run_id,
            sample_rate=args.sample_rate,
            target_ids=frozenset(args.control_target_id),
            sender_id=args.control_sender_id,
            accept_broadcast=args.control_accept_broadcast,
            external_reference_bound_ms=args.control_assumed_reference_bound_ms,
        )
        paths.update(ControlSession.artifact_paths(prefix))
    for path in paths.values():
        if path.exists():
            raise FileExistsError(f"refusing to overwrite {path}")
    control = ControlSession(prefix, control_config, offline=bool(args.iq_file)) if control_config else None
    decoders = [ChannelDecoder(args.sample_rate, args.center_hz, channel, white, args.sync_threshold,
                               args.timing_retry, args.channel_cutoff_hz,
                               allow_diagnostic_legacy=args.diagnostic_legacy_on_secondary)
                for channel, white in zip(args.channels, args.whitening_channels)]
    matcher = EventMatcher(args.pair_tolerance_us)
    diagnostic_matcher = DiagnosticEventMatcher(args.diagnostic_pair_window_us)
    dc_blocker = IQDCBlocker(args.sample_rate, args.dc_block_hz)
    counts = Counter()
    processing = []
    pending_bytes = b""
    width = 2 if args.format == "ci8" else 8
    interrupted = False
    error = None
    started = time.monotonic()
    start_utc = datetime.now(timezone.utc).isoformat()
    save = paths["iq"].open("xb") if args.save_iq else None
    with paths["packets"].open("x") as packets_file, paths["events"].open("x") as events_file, paths["stderr"].open("x") as stderr_file:
        capture = Capture(args, save, stderr_file)

        frag_limits = uc1_cfg["fragment_limits"] if uc1_cfg else {}
        compact_extractor = BLEControlExtractor(
            timeout=frag_limits.get("timeout_s", 2.0),
            pending_limit=frag_limits.get("pending_limit"),
            closed_limit=frag_limits.get("closed_limit"),
            allowed_run_id=args.run_id if experiment_cfg else None,
            layout=uc1_layout,
            allow_diagnostic_legacy=bool(args.diagnostic_legacy_on_secondary),
        )
        legacy_kinds = ("legacy", "secondary_channel_legacy_diagnostic")

        def process(iq, final=False):
            before = time.monotonic()
            iq = dc_blocker.feed(iq)
            packets = []
            for decoder in decoders:
                packets.extend(decoder.feed(iq, final=final))
            for packet in sorted(packets, key=lambda value: value["sample_start"]):
                counts["packets"] += 1
                counts[packet["kind"]] += 1
                packet["packet_no"] = counts["packets"]
                packet["timeline"] = "one_continuous_iq_capture_nominal_sample_rate"
                packet["available_sample"] = counts["samples_processed"]
                aux = packet["extended"].get("aux_ptr")
                if aux and aux["phy"] != 0:
                    counts["aux_ptr_unsupported_phy"] += 1
                raw_control = None
                try:
                    if carried_ble:
                        if packet["kind"] == "auxiliary" and packet["crc_ok"]:
                            length_ok = packet["pdu_length"] == uc1_layout["secondary_payload_bytes"]
                            packet["carriage_disposition"] = "length_match" if length_ok else "other_length"
                            counts["carriage_" + packet["carriage_disposition"]] += 1
                    else:
                        raw_control = (compact_extractor(packet) if packet["kind"] in legacy_kinds
                                       else control_payload(packet, "ble", layout=uc1_layout))
                    if raw_control is not None:
                        record = control_record(raw_control, "ble", layout=uc1_layout)
                        packet["control_record"] = record
                        counts["valid_control_records"] += 1
                        if args.run_id is None or record["run_id"] == args.run_id:
                            counts["matching_control_records"] += 1
                except (ValueError, KeyError, TypeError) as exc:
                    packet["control_error"] = str(exc)
                    counts["invalid_control_records"] += 1
                for key, value in compact_extractor.counts.items():
                    counts["compact_" + key] = value
                counts["compact_pending"] = len(compact_extractor.pending)
                counts["compact_closed"] = len(compact_extractor.closed)
                packets_file.write(json.dumps(packet, ensure_ascii=False) + "\n")
                if control:
                    if packet["kind"] in legacy_kinds:
                        if raw_control is not None:
                            control.observe_packet(packet, raw_payload=raw_control, timing_eligible_override=False)
                    else:
                        control.observe_packet(packet)
                for event in matcher.feed(packet):
                    events_file.write(json.dumps(event) + "\n")
                if args.diagnostic_pairs:
                    for event in diagnostic_matcher.feed(packet):
                        events_file.write(json.dumps(event) + "\n")
                if not args.quiet:
                    ext = packet["extended"]
                    white_note = f" white_ch={packet['whitening_channel']}" if packet.get("whitening_channel") != packet["channel"] else ""
                    print(f"#{packet['packet_no']} ch{packet['channel']}{white_note} {packet['kind']} "
                          f"len={packet['pdu_length']} CRC=OK t={packet['sample_time_s']:.9f}s "
                          f"sample={packet['sample_start']:.3f} ref=ble_preamble "
                          f"CFO={packet['cfo_hz']:.0f}Hz ADI={ext.get('adi')} "
                          f"AuxPtr={ext.get('aux_ptr')} "
                          f"AdvData={ext['adv_data_hex']}", flush=True)
            if control:
                control.advance(counts["samples_processed"])
            packets_file.flush()
            events_file.flush()
            processing.append(time.monotonic() - before)
            # Bound timing memory for indefinite capture.
            if len(processing) > 10000:
                del processing[:5000]

        print(f"LE 1M exadv RX channels={args.channels} whitening={args.whitening_channels} "
              f"diagnostic_legacy_on_secondary={bool(args.diagnostic_legacy_on_secondary)} "
              f"center={args.center_hz / 1e6:.3f}MHz "
              f"Fs={args.sample_rate / 1e6:g}Msps output={prefix}", flush=True)
        last_data = last_status = time.monotonic()
        try:
            capture.start()
            while True:
                try:
                    chunk = capture.queue.get(timeout=.2)
                except queue.Empty:
                    if capture.done.is_set():
                        break
                    if time.monotonic() - last_data > args.stall_timeout:
                        raise RuntimeError("capture stalled: no IQ received within stall-timeout")
                    continue
                if control and capture.error:
                    control.timeline_event(capture.error)
                last_data = time.monotonic()
                raw = pending_bytes + chunk
                size = len(raw) // width * width
                pending_bytes = raw[size:]
                if args.format == "ci8":
                    values = np.frombuffer(raw[:size], dtype=np.int8).astype(np.float32).reshape(-1, 2)
                    iq = (values[:, 0] + 1j * values[:, 1]) / 128
                    counts["clipped_components"] += int(np.count_nonzero(np.abs(values) >= 127))
                else:
                    iq = np.frombuffer(raw[:size], dtype="<c8")
                if not np.all(np.isfinite(iq)):
                    raise RuntimeError("non-finite IQ in input")
                counts["samples_processed"] += len(iq)
                process(iq)
                if control:
                    control.progress(counts["samples_processed"], capture.queue.qsize())
                if time.monotonic() - last_status >= 5:
                    last_status = time.monotonic()
                    print(f"status samples={counts['samples_processed']} packets={counts['packets']} "
                          f"pairs={matcher.matched} diagnostic_pairs={diagnostic_matcher.matched} "
                          f"queue={capture.queue.qsize()}", flush=True)
            if capture.error:
                raise RuntimeError(capture.error)
        except KeyboardInterrupt:
            interrupted = True
        except Exception as exc:
            error = str(exc)
        finally:
            capture.close()
            if save:
                save.close()
            if capture.proc and capture.proc.returncode not in (0, -signal.SIGINT) and not interrupted:
                error = error or f"hackrf_transfer exited {capture.proc.returncode}"
            if pending_bytes:
                error = error or "truncated IQ sample at end of capture"
            if control and (error or interrupted):
                control.timeline_event(error or "capture_interrupted")
            if (args.duration and counts["samples_processed"] < int(args.duration * args.sample_rate)
                    and not interrupted):
                error = error or "capture shorter than requested duration"
                if control:
                    control.timeline_event(error)
            process(np.empty(0, np.complex64), final=True)
    compact_extractor.expire(counts["samples_processed"] / args.sample_rate)
    compact_extractor.finish()
    for key, value in compact_extractor.counts.items():
        counts["compact_" + key] = value
    counts["compact_pending"] = 0
    counts["compact_closed"] = len(compact_extractor.closed)
    wall = time.monotonic() - started
    here = Path(__file__).resolve().parent
    source_paths = [here / name for name in ("receive.py", "arguments.py", "decoder.py", "protocol.py")]
    source_paths += [here.parent / "experiment_tools" / name for name in ("receiver_defaults.py", "reporting.py")]
    source_paths += [here.parent / "control_match" / name for name in ("protocol.py", "analyze.py", "packet_adapter.py", "compact.py")]
    if uc1_cfg:
        source_paths.append(here.parent / "control_match" / "uc1_config.py")
    if thesis_cfg:
        source_paths.append(here.parent / "control_match" / "thesis_config.py")
    if control:
        source_paths += [here.parent / "control_match" / name for name in
                         ("control_engine.py", "live_control.py", "packet_adapter.py", "protocol.py",
                          "n5_observation.py", "n5_config.py", "n3_holdover.py")]
    receiver_status = "error" if error else "interrupted" if interrupted else "complete"
    control_result = control.finish(receiver_status) if control else None
    summary = {
        "schema": "exadv_rx_v3", "control_parser": "b243_v1_v2_c1_uc1_c3", "uc1_config_sha256": uc1_cfg["sha256"] if uc1_cfg else None, "receiver_version": "2026-10-26-window-retry1", "start_utc": start_utc,
        "thesis_config_sha256": thesis_cfg["sha256"] if thesis_cfg else None,
        "end_utc": datetime.now(timezone.utc).isoformat(),
        "status": receiver_status,
        "diagnostic_mode": "legacy_pdu_on_secondary_channel" if args.diagnostic_legacy_on_secondary else None,
        "error": error, "config": {key: str(value) if isinstance(value, Path) else value for key, value in vars(args).items()},
        "capture_command": capture.command, "capture_returncode": capture.proc.returncode if capture.proc else None,
        "capture_stats": dict(capture.stats), "counts": dict(counts),
        "channels": {str(d.channel): dict(d.stats) for d in decoders},
        "matched_events": matcher.matched, "expired_primary": matcher.expired,
        "diagnostic_pairs": diagnostic_matcher.matched,
        "diagnostic_expired_primary": diagnostic_matcher.expired,
        "diagnostic_pending_overflow": diagnostic_matcher.overflow,
        "pending_primary": len(matcher.pending),
        "wall_duration_s": wall, "processed_sample_duration_s": counts["samples_processed"] / args.sample_rate,
        "processing_ms_recent": {"samples": len(processing), "mean": float(np.mean(processing) * 1000) if processing else None,
                                 "p99": float(np.percentile(processing, 99) * 1000) if processing else None,
                                 "max": max(processing) * 1000 if processing else None},
        "stderr_tail": list(capture.stderr_tail), "files": {key: str(value) for key, value in paths.items()},
        "control_engine": ({"event_counts": control_result["event_counts"],
                            "tasks": control_result["tasks"],
                            "report": str(paths["control_report"])} if control_result else None),
        "sources_sha256": {str(path.relative_to(here.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths},
        "limitations": ["LE 1M only; fixed RF capture, no host-timed frequency hopping",
                        "DC blocker/filter and demodulation timing require calibration before synchronization claims",
                        "sample timestamps are relative to capture, not hardware/UTC timestamps",
                        "HackRF/USB sample losses may be unobservable in raw IQ; no guaranteed gap-free timeline",
                        "CRC-failure counts refer to sync candidates, not uniquely identified transmitted packets",
                        "no PRR without independently supplied TX counts and matched observation window"],
    }
    text_report = write_receiver_reports(summary, paths, args.experiment_dir)
    print(text_report, end="")
    if error and capture.stderr_tail:
        print("\n".join(capture.stderr_tail), file=sys.stderr)
    return 1 if error else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
