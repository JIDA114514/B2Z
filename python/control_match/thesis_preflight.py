"""Record HackRF identity and verify the selected clock reference before P3 capture."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def preflight(cfg: dict, output: Path) -> dict:
    """Run bounded USB commands and archive raw output, including failed checks."""
    acq = cfg["acquisition"]
    serials = [acq["ieee_serial"]]
    if acq["capture_ble"]:
        serials.append(acq["ble_serial"])
    master = acq["clock_master_serial"]
    checks = []
    summary = {"manifest_sha256": cfg["sha256"], "devices": {}, "checks": checks,
               "clock": "single_device" if len(serials) == 1 else "pending", "error": None}

    def run(*args, required=True):
        entry = {"command": args}
        checks.append(entry)
        try:
            result = subprocess.run(args, capture_output=True, text=True, errors="replace",
                                    timeout=8)
        except (OSError, subprocess.TimeoutExpired) as exc:
            entry["error"] = str(exc)
            if required:
                raise RuntimeError(f"{args[0]} failed: {exc}") from exc
            return entry
        entry.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
        if required and result.returncode:
            raise RuntimeError(f"{' '.join(args)} failed: {(result.stderr or result.stdout).strip()}")
        return entry

    def register(serial, number):
        result = run("hackrf_debug", "-d", serial, "--si5351c", "-n", str(number), "-r")
        match = re.search(r"->\s*0x([0-9a-f]+)", result["stdout"], re.I)
        if not match:
            raise RuntimeError(f"unable to read Si5351C register {number} on {serial}")
        return int(match[1], 16)

    try:
        free = shutil.disk_usage(output).free
        summary["disk"] = {"free_bytes": free, "required_raw_bytes": acq["expected_iq_bytes"]}
        if free < acq["expected_iq_bytes"]:
            raise RuntimeError("insufficient free space for planned IQ")
        info = run("hackrf_info")["stdout"]
        serial_pattern = r"(?im)^\s*Serial number:\s*([0-9a-f]+)\s*$"
        matches = list(re.finditer(serial_pattern, info))
        for index, match in enumerate(matches):
            serial = match[1].lower()
            if serial not in serials:
                continue
            end = matches[index + 1].start() if index + 1 < len(matches) else len(info)
            block = info[match.end():end]
            firmware = re.search(r"(?im)^\s*Firmware Version:\s*(.+)$", block)
            board = re.search(r"(?im)^\s*Board ID Number:\s*.*\(HackRF One\)", block)
            if not board or not firmware:
                raise RuntimeError(f"{serial} requires an identified HackRF One and recorded firmware")
            summary["devices"][serial] = {"firmware": firmware[1].strip()}
        missing = set(serials) - summary["devices"].keys()
        if missing:
            raise RuntimeError(f"missing configured device(s): {', '.join(sorted(missing))}")
        if sys.platform.startswith("linux"):
            run("lsusb", "-t", required=False)

        if len(serials) == 2:
            slave = next(serial for serial in serials if serial != master)
            run("hackrf_clock", "-d", master, "-o", "1")
            response = run("hackrf_clock", "-d", slave, "-i", required=False)
            messages = (response.get("stdout", "") + response.get("stderr", "")).lower()
            if response.get("returncode") == 0:
                if "no clock signal detected" in messages or "clock signal detected" not in messages:
                    raise RuntimeError("slave CLKIN clock not detected")
            elif "not supported" not in messages:
                raise RuntimeError("unable to query slave CLKIN status")
            state = register(slave, 0)
            if state & 0x50 or not (register(slave, 15) & 0x08):
                raise RuntimeError("slave clock missing or PLL B not locked to CLKIN")
            # A receive-only probe selects the external reference in firmware.
            rate = acq["sample_rate"]
            run("hackrf_transfer", "-d", slave, "-r", os.devnull, "-f", "2410000000",
                "-s", str(rate), "-n", str(rate // 10), "-a", "0", "-p", "0")
            clocks = run("hackrf_clock", "-d", slave, "-a")["stdout"]
            for output_clock in (0, 4):
                prefix = rf"(?im)^[ \t]*MS{output_clock}(?:[ \t]*=|:[ \t]*\r?\n[ \t]*clock control[ \t]*=)"
                if not re.search(prefix + r"[^\r\n]*\bPLL\s+src\s+B\b", clocks):
                    raise RuntimeError(f"slave MS{output_clock} did not select PLL B after RX probe")
            summary["clock"] = "external_reference_verified_after_rx_probe"
    except RuntimeError as exc:
        summary["error"] = str(exc)
    (output / "preflight.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
