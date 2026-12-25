#!/usr/bin/env python3
"""Narrow privileged helper for FLASH VAIN Viewer.

Only fixed inventory/probe actions are exposed. They may load a fixed allow-list
of standard Linux telemetry modules (MSR and SPD EEPROM drivers), then read data
exported by those drivers. No arbitrary command, register write or raw I/O is exposed.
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

# The installer places the read-only collector in /opt/flash-vain-viewer.
# Tests and source-tree runs resolve it beside this helper.
_APP_DIR = Path("/opt/flash-vain-viewer")
sys.path.insert(0, str(_APP_DIR if _APP_DIR.is_dir() else Path(__file__).resolve().parent))
from flash_vain_viewer_advanced import collect_advanced_inventory
from flash_vain_safe_controls import (
    collect_safe_controls,
    set_cpufreq_policy,
    set_pci_runtime_power,
)
from flash_vain_driver_inventory import collect_driver_inventory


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


def load_supported_modules(module_names: list[str]) -> dict[str, str]:
    """Load only named, standard kernel modules when the running kernel provides them."""
    modprobe = shutil.which("modprobe")
    results: dict[str, str] = {}
    for module in module_names:
        if (Path("/sys/module") / module.replace("-", "_")).exists():
            results[module] = "already loaded"
            continue
        if not modprobe:
            results[module] = "unavailable: modprobe not found"
            continue
        check_code, _, check_error = run([modprobe, "-n", "-q", module], timeout=5)
        if check_code != 0:
            results[module] = "not available for this kernel"
            continue
        code, stdout, stderr = run([modprobe, module], timeout=8)
        results[module] = "loaded" if code == 0 else (
            "failed: " + (stderr.strip() or stdout.strip() or f"modprobe exit {code}")
        )
    return results


def read_spd_devices() -> list[dict[str, Any]]:
    """Read metadata from EEPROM/NVMEM files already exposed by bound kernel drivers."""
    generation_by_type = {
        0x0B: "DDR3",
        0x0C: "DDR4",
        0x0F: "LPDDR3",
        0x10: "LPDDR4",
        0x12: "DDR5",
        0x13: "LPDDR5",
    }
    candidates: list[tuple[Path, str, str]] = []
    i2c_root = Path("/sys/bus/i2c/devices")
    nvmem_root = Path("/sys/bus/nvmem/devices")
    try:
        candidates.extend((path, path.parent.name, "I2C EEPROM")
                          for path in sorted(i2c_root.glob("*/eeprom")))
    except OSError:
        pass
    try:
        candidates.extend((path, path.parent.name, "NVMEM")
                          for path in sorted(nvmem_root.glob("*/nvmem")))
    except OSError:
        pass

    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path, device_name, interface in candidates:
        try:
            resolved = str(path.resolve(strict=True))
            if resolved in seen:
                continue
            seen.add(resolved)
            with path.open("rb") as handle:
                raw = handle.read(4096)
            if not raw:
                continue
            memory_type = raw[2] if len(raw) > 2 else None
            driver = "not exposed"
            for driver_path in (path.parent / "driver", path.parent / "device" / "driver"):
                try:
                    if driver_path.exists():
                        driver = driver_path.resolve().name
                        break
                except OSError:
                    continue
            result.append({
                "device": device_name,
                "interface": interface,
                "driver": driver,
                "size_bytes": len(raw),
                "memory_type_code": f"0x{memory_type:02x}" if memory_type is not None else "Not exposed",
                "generation": generation_by_type.get(memory_type, "Unknown / not recognized"),
                "readable": True,
            })
        except (OSError, PermissionError) as exc:
            result.append({
                "device": device_name,
                "interface": interface,
                "driver": "not exposed",
                "size_bytes": 0,
                "memory_type_code": "Not exposed",
                "generation": "Unavailable",
                "readable": False,
                "error": str(exc),
            })
        if len(result) >= 32:
            break
    return result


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


def online_cpu_ids() -> list[int]:
    """Return bounded online CPU IDs from the kernel's online CPU-list ABI."""
    online = Path("/sys/devices/system/cpu/online")
    try:
        text = online.read_text(encoding="ascii").strip()
        result: list[int] = []
        for part in text.split(","):
            if "-" in part:
                first, last = (int(value) for value in part.split("-", 1))
                if first < 0 or last < first:
                    continue
                result.extend(range(first, last + 1))
            elif part.isdigit():
                result.append(int(part))
        return sorted(set(result))[:256]
    except (OSError, ValueError):
        return [0]


def read_allowlisted_msr_all_cpus(rdmsr: str, address: str) -> dict[str, str]:
    """Read one vendor-approved per-logical-CPU MSR using rdmsr's all-CPU mode."""
    cpu_ids = online_cpu_ids()
    code, stdout, stderr = run([rdmsr, "-a", address], timeout=8)
    values = [line.strip() for line in stdout.splitlines() if line.strip()]
    if code != 0 and not values:
        return {str(cpu): "Unavailable: " + (stderr.strip() or f"rdmsr exit {code}") for cpu in cpu_ids}
    if len(values) != len(cpu_ids):
        message = stderr.strip() or f"Expected {len(cpu_ids)} CPU values, received {len(values)}."
        return {str(cpu): "Unavailable: " + message for cpu in cpu_ids}
    return {str(cpu): value for cpu, value in zip(cpu_ids, values)}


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
        code, stdout, stderr = run([rdmsr, "-p", "0", address], timeout=3)
        readings[label] = stdout.strip() if code == 0 and stdout.strip() else (
            "Unavailable: " + (stderr.strip() or f"rdmsr exit {code}")
        )

    if vendor == "GenuineIntel":
        per_cpu_allowlist = {
            "IA32_THERM_STATUS (0x19C)": "0x19C",
            "IA32_MPERF (0xE7)": "0xE7",
            "IA32_APERF (0xE8)": "0xE8",
        }
    else:
        per_cpu_allowlist = {
            "PSTATE_STATUS (0xC0010063)": "0xC0010063",
            "CPPC_STATUS (0xC00102B4)": "0xC00102B4",
            "APERF (0xC00000E8)": "0xC00000E8",
            "MPERF (0xC00000E7)": "0xC00000E7",
        }
    per_cpu = {
        label: read_allowlisted_msr_all_cpus(rdmsr, address)
        for label, address in per_cpu_allowlist.items()
    }

    return {
        "available": True,
        "cpu_vendor": vendor,
        "cpu_family": family,
        "scope": "Package/status readings on logical CPU 0; per_cpu contains allow-listed per-logical-CPU counters.",
        "online_cpus": online_cpu_ids(),
        "registers": readings,
        "per_cpu": per_cpu,
    }


def read_flash_vain_ro_driver(device_path: str | Path = "/dev/flash-vain-ro") -> dict[str, Any]:
    """Read the fixed, bounded FLASH VAIN kernel telemetry report."""
    from flash_vain_hardware_access import read_driver_snapshot
    return read_driver_snapshot(device_path)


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

    architecture = os.uname().machine if hasattr(os, "uname") else ""
    msr_module_status: dict[str, str] = {}
    if architecture in {"x86_64", "i386", "i486", "i586", "i686"}:
        msr_module_status = load_supported_modules(["msr"])
    spd_data = spd()
    flash_driver_status = load_supported_modules(["flash_vain_ro"])
    flash_driver_data = read_flash_vain_ro_driver()
    lshw_tree, lshw_error = read_sanitized_lshw_tree()
    return {
        "dmidecode": dmi_text,
        "dmi_error": dmi_error,
        "lshw_tree": lshw_tree,
        "lshw_error": lshw_error,
        "spd": spd_data,
        "msr_module_status": msr_module_status,
        "msr": read_allowlisted_msrs(),
        "flash_vain_ro_module_status": flash_driver_status,
        "flash_vain_ro_driver": flash_driver_data,
        "safe_controls": collect_safe_controls(),
        "advanced": collect_advanced_inventory(privileged=True),
    }


def spd() -> dict[str, Any]:
    """Load supported SPD kernel drivers and read only kernel-exposed SPD EEPROMs."""
    module_status = load_supported_modules(["ee1004", "spd5118", "at24", "eeprom"])
    devices = read_spd_devices()
    decoder = shutil.which("decode-dimms")
    if not decoder:
        return {
            "spd": "",
            "spd_error": "decode-dimms is not installed. Install i2c-tools.",
            "spd_devices": devices,
            "spd_modules": module_status,
        }

    code, stdout, stderr = run([decoder], timeout=45)
    decoded = sanitize(stdout)
    if code == 0 and decoded.strip():
        error = ""
    elif devices:
        error = stderr.strip() or "Raw SPD EEPROMs were readable, but decode-dimms returned no decoded output."
    else:
        error = stderr.strip() or "No kernel-exposed SPD EEPROMs were detected."
    return {
        "spd": decoded,
        "spd_error": error,
        "spd_devices": devices,
        "spd_modules": module_status,
    }




# Explicitly loadable, standard telemetry modules. More hardware-specific
# modules remain visible in the driver catalogue but are not auto-probed.
TELEMETRY_DRIVER_ALLOWLIST = {
    "coretemp": "GenuineIntel",
    "k10temp": "AuthenticAMD",
    "drivetemp": None,
    "intel_rapl_msr": "GenuineIntel",
    "ee1004": None,
    "spd5118": None,
    "at24": None,
    "eeprom": None,
}


def load_telemetry_driver(module_name: str) -> dict[str, Any]:
    """Load one explicitly selected allow-listed read-only telemetry driver."""
    if os.geteuid() != 0:
        return {"success": False, "error": "Administrator authorization is required."}
    required_vendor = TELEMETRY_DRIVER_ALLOWLIST.get(module_name)
    if module_name not in TELEMETRY_DRIVER_ALLOWLIST:
        return {"success": False, "error": "That kernel driver is not on the telemetry allow-list."}
    vendor, _family = cpu_identity()
    if required_vendor and vendor != required_vendor:
        return {
            "success": False,
            "error": f"{module_name} requires CPU vendor {required_vendor}; detected {vendor}.",
        }
    module_path = Path("/sys/module") / module_name.replace("-", "_")
    if module_path.exists():
        return {"success": True, "module": module_name, "status": "already loaded"}
    modprobe = shutil.which("modprobe")
    if not modprobe:
        return {"success": False, "error": "modprobe is not installed."}
    code, stdout, stderr = run([modprobe, module_name], timeout=15)
    if code != 0:
        return {
            "success": False,
            "module": module_name,
            "error": stderr.strip() or stdout.strip() or f"modprobe exited with {code}",
        }
    if not module_path.exists():
        return {
            "success": False,
            "module": module_name,
            "error": "modprobe returned success but the module is not present in /sys/module.",
        }
    return {
        "success": True,
        "module": module_name,
        "status": "loaded for this boot session",
        "drivers": collect_driver_inventory(),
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

    args = sys.argv[1:]
    if args == ["inventory"]:
        result = inventory()
    elif args == ["spd"]:
        result = spd()
    elif args == ["enable-msr"]:
        result = enable_msr()
    elif len(args) == 2 and args[0] == "load-telemetry-driver":
        result = load_telemetry_driver(args[1])
    elif args == ["safe-controls"]:
        result = {"success": True, "safe_controls": collect_safe_controls()}
    elif len(args) == 5 and args[0] == "set-cpufreq-policy":
        _, policy_id, governor_arg, min_arg, max_arg = args
        try:
            min_value = None if min_arg == "-" else int(min_arg, 10)
            max_value = None if max_arg == "-" else int(max_arg, 10)
        except ValueError:
            print(json.dumps({"success": False, "error": "CPU frequency values must be integer kHz or '-'."}))
            return 2
        result = set_cpufreq_policy(
            policy_id,
            governor=None if governor_arg == "-" else governor_arg,
            min_khz=min_value,
            max_khz=max_value,
        )
    elif len(args) == 3 and args[0] == "set-pci-runtime-power":
        _, bdf, control = args
        result = set_pci_runtime_power(bdf, control)
    else:
        print(json.dumps({
            "error": (
                "Allowed actions: inventory, spd, enable-msr, load-telemetry-driver MODULE, safe-controls, "
                "set-cpufreq-policy POLICY GOVERNOR|- MIN_KHZ|- MAX_KHZ|-, "
                "set-pci-runtime-power BDF auto|on."
            )
        }))
        return 2

    print(json.dumps(result, ensure_ascii=False))
    return 0 if not isinstance(result, dict) or result.get("success", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
