#!/usr/bin/env python3
"""Narrow privileged helper for FLASH VAIN Viewer.

Only fixed, read-only inventory operations are exposed. The sole state-changing
action requests loading the standard Linux msr module; the installer configures
boot-time loading where supported.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


TIMEOUT = 15
CPUINFO = Path("/proc/cpuinfo")


def run(argv: list[str], timeout: int = TIMEOUT) -> tuple[int, str, str]:
    """Run a fixed argv without a shell and with a minimal environment."""
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "LANG": "C",
        "LC_ALL": "C",
    }
    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=env,
        )
        return completed.returncode, completed.stdout[:2_000_000], completed.stderr[:12000]
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def sanitize(text: str) -> str:
    """Remove serial identifiers from DMI and SPD command output."""
    output: list[str] = []
    sensitive = re.compile(
        r"(?i)^(\s*(?:module\s+)?serial\s+number|"
        r"\s*serial\s+number|"
        r"\s*asset\s+tag|"
        r"\s*uuid)\s*([:=]).*$"
    )
    for line in text.splitlines():
        match = sensitive.match(line)
        if match:
            output.append(f"{match.group(1).strip()}{match.group(2)} [redacted]")
        else:
            output.append(line)
    return "\n".join(output)


def cpu_identity() -> tuple[str, int | None]:
    vendor = "unknown"
    family: int | None = None
    try:
        for line in CPUINFO.read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" not in line:
                continue
            key, value = (part.strip() for part in line.split(":", 1))
            if key == "vendor_id":
                vendor = value
            elif key == "cpu family":
                try:
                    family = int(value, 0)
                except ValueError:
                    family = None
            if vendor != "unknown" and family is not None:
                break
    except OSError:
        pass
    return vendor, family


def read_sanitized_lshw_tree() -> tuple[dict[str, Any] | list[Any], str]:
    """Collect a root-level, sanitized hardware inventory using lshw."""
    code, stdout, stderr = run(
        ["lshw", "-json", "-sanitize", "-notime", "-quiet"],
        timeout=20,
    )
    if code != 0:
        return {}, stderr.strip() or "lshw is unavailable or could not read the hardware tree."
    try:
        tree = json.loads(stdout)
    except json.JSONDecodeError:
        return {}, "lshw returned invalid or incomplete JSON."
    if not isinstance(tree, (dict, list)):
        return {}, "lshw returned an unsupported JSON structure."
    return tree, ""


def read_allowlisted_msrs() -> dict[str, Any]:
    """Read only a small vendor-gated set of telemetry/status MSRs."""
    if not Path("/dev/cpu/0/msr").exists():
        return {
            "available": False,
            "reason": "The Linux msr driver is not loaded or /dev/cpu/0/msr is unavailable. The installer configures boot-time loading on supported x86 systems; use LOAD MSR to retry in this session.",
            "registers": {},
        }

    rdmsr = shutil.which("rdmsr")
    if not rdmsr:
        return {"available": False, "reason": "msr-tools (rdmsr) is not installed.", "registers": {}}

    vendor, family = cpu_identity()
    if vendor == "GenuineIntel":
        registers = {
            "IA32_PLATFORM_INFO (0xCE)": "0xCE",
            "MSR_RAPL_POWER_UNIT (0x606)": "0x606",
            "MSR_PKG_ENERGY_STATUS (0x611)": "0x611",
            "MSR_DRAM_ENERGY_STATUS (0x619)": "0x619",
            "IA32_TEMPERATURE_TARGET (0x1A2)": "0x1A2",
            "IA32_THERM_STATUS (0x19C)": "0x19C",
            "IA32_MPERF (0xE7)": "0xE7",
            "IA32_APERF (0xE8)": "0xE8",
        }
    elif vendor == "AuthenticAMD" and family is not None and 0x17 <= family <= 0x1A:
        registers = {
            "PSTATE_STATUS (0xC0010063)": "0xC0010063",
            "CORE_ENERGY_STATUS (0xC001029A)": "0xC001029A",
            "PACKAGE_ENERGY_STATUS (0xC001029B)": "0xC001029B",
            "CPPC_CAP1 (0xC00102B0)": "0xC00102B0",
            "CPPC_STATUS (0xC00102B4)": "0xC00102B4",
            "APERF (0xC00000E8)": "0xC00000E8",
            "MPERF (0xC00000E7)": "0xC00000E7",
        }
    else:
        return {
            "available": False,
            "reason": "No vendor-specific MSR allow-list is defined for this CPU family.",
            "registers": {},
        }

    readings: dict[str, str] = {}
    for label, address in registers.items():
        code, stdout, stderr = run([rdmsr, "-p", "0", address], timeout=2)
        readings[label] = stdout.strip() if code == 0 and stdout.strip() else (
            "Unavailable: " + (stderr.strip() or f"rdmsr exit {code}")
        )

    return {
        "available": True,
        "cpu_vendor": vendor,
        "cpu_family": family,
        "scope": "Logical CPU 0; values are raw hexadecimal readings.",
        "registers": readings,
    }


def inventory() -> dict[str, Any]:
    dmidecode = shutil.which("dmidecode")
    if dmidecode:
        code, stdout, stderr = run([
            dmidecode, "--quiet", "--type", "0,1,2,4,16,17,19,20"
        ])
        dmi_text = sanitize(stdout)
        dmi_error = "" if code == 0 else (stderr.strip() or f"dmidecode exit {code}")
    else:
        dmi_text = ""
        dmi_error = "dmidecode is not installed."

    lshw_tree, lshw_error = read_sanitized_lshw_tree()
    return {
        "dmidecode": dmi_text,
        "dmi_error": dmi_error,
        "lshw_tree": lshw_tree,
        "lshw_error": lshw_error,
        "msr": read_allowlisted_msrs(),
    }


def spd() -> dict[str, Any]:
    decoder = shutil.which("decode-dimms")
    if not decoder:
        return {
            "spd": "",
            "spd_error": "decode-dimms is not installed. Install the i2c-tools package.",
        }
    code, stdout, stderr = run([decoder], timeout=20)
    return {
        "spd": sanitize(stdout),
        "spd_error": "" if code == 0 else (stderr.strip() or f"decode-dimms exit {code}"),
    }


def enable_msr() -> dict[str, Any]:
    """Retry loading the standard MSR driver after an explicit GUI request."""
    modprobe = shutil.which("modprobe")
    if not modprobe:
        return {"success": False, "message": "modprobe was not found."}
    code, stdout, stderr = run([modprobe, "msr"], timeout=8)
    if code == 0 and Path("/dev/cpu/0/msr").exists():
        return {
            "success": True,
            "message": "The standard Linux msr module is loaded for this boot session. The viewer will issue allow-listed reads only.",
        }
    return {
        "success": False,
        "message": stderr.strip() or stdout.strip() or f"modprobe msr exited with {code}.",
    }


def main() -> int:
    if os.geteuid() != 0:
        print(json.dumps({"error": "This helper must be run through pkexec or as root."}))
        return 1
    if len(sys.argv) != 2 or sys.argv[1] not in {"inventory", "spd", "enable-msr"}:
        print(json.dumps({"error": "Allowed actions: inventory, spd, enable-msr."}))
        return 2

    action = sys.argv[1]
    result = inventory() if action == "inventory" else spd() if action == "spd" else enable_msr()
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
