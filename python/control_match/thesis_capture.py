"""Record raw HackRF IQ with bounded dual-device trigger coordination."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import subprocess
import threading
import time

from .thesis_config import load

TRIGGER_READY = b"waiting for trigger"


def commands(cfg: dict, executable: str, output: Path) -> dict[str, list[str]]:
    acquisition = cfg["acquisition"]
    sides = {"ieee": 2410000000}
    if acquisition["capture_ble"]:
        sides["ble"] = 2480000000 if cfg["layout"]["ble_channel"] == 39 else 2410000000
    result = {}
    for side, frequency in sides.items():
        serial = acquisition[f"{side}_serial"]
        command = [
            executable, "-r", str(output / f"{side}.ci8"), "-d", serial,
            "-f", str(frequency), "-s", str(acquisition["sample_rate"]),
            "-l", str(acquisition["lna"]), "-g", str(acquisition["vga"]),
            "-a", "0", "-p", "0", "-n", str(acquisition["samples_per_device"]),
        ]
        if len(sides) == 2 and serial != acquisition["clock_master_serial"]:
            command.append("-H")
        result[side] = command
    return result


def _wait_ready(processes, condition, deadline, description):
    while True:
        for side, process in processes.items():
            if process.poll() is not None:
                raise RuntimeError(f"{side} exited {process.returncode} before {description}")
        if condition():
            return
        if time.monotonic() >= deadline:
            raise RuntimeError(f"timeout waiting for {description}")
        time.sleep(0.025)


def _stop(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def capture(cfg: dict, executable: str, output: Path, *, ready_timeout_s: float = 10.0,
            on_ready=None, check_health=None) -> dict:
    """Capture from sample zero. on_ready is an optional board-start handoff."""
    acquisition = cfg["acquisition"]
    argv = commands(cfg, executable, output)
    # Check space before creating output. Capture may run against a different disk than the repo.
    if shutil.disk_usage(output.parent).free < acquisition["expected_iq_bytes"]:
        raise RuntimeError("insufficient free space for raw capture")
    output.mkdir(exist_ok=False)
    processes = {}
    armed = threading.Event()
    error = None
    ready = False

    def start(side, cleanup):
        process = subprocess.Popen(argv[side], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        processes[side] = process
        cleanup.callback(process.stderr.close)

        def drain():
            with (output / f"{side}.stderr.log").open("wb") as log:
                for line in process.stderr:
                    log.write(line)
                    log.flush()
                    if TRIGGER_READY in line.lower() and "-H" in argv[side]:
                        armed.set()

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        cleanup.callback(reader.join)
        cleanup.callback(_stop, process)

    def has_samples():
        paths = [output / f"{side}.ci8" for side in argv]
        return all(path.exists() and path.stat().st_size >= 2 for path in paths)

    try:
        with ExitStack() as cleanup:
            slave = next((side for side, command in argv.items() if "-H" in command), None)
            master = next(side for side in argv if side != slave)
            if slave is not None:
                start(slave, cleanup)
                _wait_ready(processes, armed.is_set, time.monotonic() + ready_timeout_s, "slave arm")
            capture_start = time.monotonic()
            start(master, cleanup)
            _wait_ready(processes, has_samples, capture_start + min(ready_timeout_s, acquisition["lead_s"]),
                        "IQ from all devices")
            ready = True
            if on_ready is not None:
                remaining_lead = capture_start + acquisition["lead_s"] - time.monotonic()
                if remaining_lead <= 0:
                    raise RuntimeError("capture lead expired before board handoff")
                on_ready(remaining_lead)
            # The planned sample count includes lead and tail; process waits share one deadline.
            duration = acquisition["samples_per_device"] / acquisition["sample_rate"]
            deadline = capture_start + duration + ready_timeout_s
            expected_bytes = 2 * acquisition["samples_per_device"]
            progress = {side: (0, time.monotonic()) for side in processes}
            while True:
                if check_health is not None:
                    check_health()
                now = time.monotonic()
                complete = True
                for side, process in processes.items():
                    code = process.poll()
                    byte_count = (output / f"{side}.ci8").stat().st_size
                    if code is None:
                        complete = False
                        previous, last_write = progress[side]
                        if byte_count != previous:
                            progress[side] = (byte_count, now)
                        elif now - last_write >= ready_timeout_s:
                            raise RuntimeError(f"{side} IQ stalled")
                    elif code != 0 or byte_count != expected_bytes:
                        raise RuntimeError(f"{side} capture exited {code} with {byte_count}/{expected_bytes} bytes")
                if complete:
                    break
                if now >= deadline:
                    raise RuntimeError("timeout waiting for capture to finish")
                time.sleep(0.025)
    except KeyboardInterrupt:
        error = "capture interrupted"
        raise
    except (OSError, RuntimeError) as exc:
        error = str(exc)
    finally:
        per_side = {
            side: dict(
                command=command, first_sample_index=0, frequency_hz=int(command[command.index("-f") + 1]),
                bytes=(output / f"{side}.ci8").stat().st_size if (output / f"{side}.ci8").exists() else 0,
                returncode=processes[side].returncode if side in processes else None,
            )
            for side, command in argv.items()
        }
        expected_bytes = 2 * acquisition["samples_per_device"]
        if error is None and any(info["bytes"] != expected_bytes for info in per_side.values()):
            error = f"unexpected file length, expected {expected_bytes} bytes per side"
        summary = dict(manifest_sha256=cfg["sha256"], sample_rate=acquisition["sample_rate"],
                       format="ci8", slave_armed=armed.is_set(), all_devices_ready=ready,
                       error=error, sides=per_side, expected_bytes_per_side=expected_bytes,
                       usb_drop_counter="unavailable_file_length_checks_sample_count_only")
        (output / "capture.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new raw capture directory")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        cfg = load(args.manifest)
        if args.dry_run:
            print(json.dumps(commands(cfg, "hackrf_transfer", args.output), indent=2))
            return 0
        executable = shutil.which("hackrf_transfer")
        if not executable:
            raise RuntimeError("hackrf_transfer is not installed")
        result = capture(cfg, executable, args.output, on_ready=lambda remaining: print("Capture ready", flush=True))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"{error}\n")
    if result["error"]:
        parser.exit(1, f"{result['error']}\n")
    print(args.output / "capture.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
