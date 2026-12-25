#!/usr/bin/env python3
"""Expanded read-only hardware inventory for FLASH VAIN Viewer.

Uses documented Linux sysfs/procfs interfaces and fixed diagnostic commands.
It never writes hardware controls, MSRs, PCI configuration, EEPROMs or firmware.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Mapping

SENSOR_RE = re.compile(
    r"^(temp|fan|in|curr|power|energy|humidity|freq|pwm|intrusion)(\d+)_"
    r"(input|average|min|max|crit|lcrit|emergency|lowest|highest|label|alarm|"
    r"fault|offset|beep|enable|target|cap|cap_hyst|crit_hyst|average_interval)$"
)
SENSOR_SCALE = {
    "temp": (1000.0, "°C"),
    "in": (1000.0, "V"),
    "curr": (1000.0, "A"),
    "power": (1_000_000.0, "W"),
    "energy": (1_000_000.0, "J"),
    "humidity": (1000.0, "%"),
    "freq": (1.0, "Hz"),
    "fan": (1.0, "RPM"),
    "pwm": (1.0, "raw"),
    "intrusion": (1.0, "state"),
}
GPU_VENDOR_NAMES = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}


def read_value(path: str | Path, limit: int = 4096) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit].strip()
    except (OSError, PermissionError, UnicodeError):
        return ""


def _run(argv: list[str], timeout: float = 8.0) -> tuple[str, str]:
    """Run a fixed argv without a shell or inherited user-controlled environment."""
    try:
        completed = subprocess.run(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, check=False,
            env={"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                 "LANG": "C", "LC_ALL": "C"},
        )
        output = completed.stdout[:300_000]
        if completed.returncode:
            return output, completed.stderr.strip()[:4000] or f"exit status {completed.returncode}"
        return output, ""
    except FileNotFoundError:
        return "", f"{argv[0]} is not installed"
    except subprocess.TimeoutExpired:
        return "", f"{argv[0]} timed out"
    except OSError as exc:
        return "", str(exc)


def redact_identifiers(text: str, limit: int = 100_000) -> str:
    """Redact unique hardware/network identifiers while retaining model data."""
    sensitive = re.compile(
        r"(serial(?:\s+number)?|system\s+uuid|product\s+uuid|uuid|asset\s+tag|"
        r"wwn(?:\s+device\s+id)?|world\s+wide\s+name|eui-?64|nguid|"
        r"mac\s+address|ip\s+address|deviceuuid|driveruuid|pipelinecacheuuid)",
        re.IGNORECASE,
    )
    lines = []
    for line in text.splitlines():
        if sensitive.search(line):
            key = line.split(":", 1)[0].split("=", 1)[0].strip()
            separator = ":" if ":" in line else "=" if "=" in line else ":"
            lines.append(f"{key}{separator} [redacted]")
        else:
            lines.append(line[:2000])
        if len(lines) >= 3000:
            break
    return "\n".join(lines)[:limit]


def _format_sensor(kind: str, attribute: str, raw: str) -> str:
    scale, unit = SENSOR_SCALE.get(kind, (1.0, "raw"))
    if attribute not in {
        "input", "average", "min", "max", "crit", "lcrit",
        "emergency", "lowest", "highest", "target",
    }:
        return raw
    try:
        value = float(raw) / scale
    except ValueError:
        return raw
    precision = 3 if kind in {"temp", "in", "curr", "humidity"} else 2
    return f"{value:.{precision}f} {unit}"


def collect_hwmon_tree(root: str | Path = "/sys/class/hwmon") -> list[dict[str, Any]]:
    """Collect a bounded HWiNFO-style hierarchy from the Linux hwmon ABI."""
    root_path = Path(root)
    chips: list[dict[str, Any]] = []
    try:
        paths = sorted(root_path.glob("hwmon*"), key=lambda item: item.name)[:128]
    except OSError:
        return chips
    for chip_path in paths:
        chip_name = read_value(chip_path / "name", 256) or chip_path.name
        channels: dict[str, dict[str, Any]] = {}
        try:
            attributes = sorted(chip_path.iterdir(), key=lambda item: item.name)
        except OSError:
            attributes = []
        for attribute_path in attributes:
            match = SENSOR_RE.fullmatch(attribute_path.name)
            if not match or not attribute_path.is_file():
                continue
            kind, number, attribute = match.groups()
            raw = read_value(attribute_path, 256)
            if not raw:
                continue
            channel_id = f"{kind}{number}"
            channel = channels.setdefault(channel_id, {"type": kind, "index": int(number), "attributes": {}})
            if attribute == "label":
                channel["label"] = raw
            else:
                channel["attributes"][attribute] = raw
                if attribute in {
                    "input", "average", "min", "max", "crit", "lcrit",
                    "emergency", "lowest", "highest", "target",
                }:
                    channel.setdefault("formatted", {})[attribute] = _format_sensor(kind, attribute, raw)
        if channels:
            chips.append({
                "chip": chip_name,
                "sysfs": chip_path.name,
                "channels": [channels[key] for key in sorted(channels)],
            })
    return chips


def collect_drm_gpu_devices(root: str | Path = "/sys/class/drm") -> list[dict[str, Any]]:
    """Collect GPU-Z-style IDs, VBIOS, PCIe link and driver telemetry from DRM sysfs."""
    root_path = Path(root)
    result: list[dict[str, Any]] = []
    try:
        cards = sorted(
            (item for item in root_path.glob("card[0-9]*") if re.fullmatch(r"card\d+", item.name)),
            key=lambda item: item.name,
        )[:32]
    except OSError:
        return result
    attributes = (
        "vendor", "device", "subsystem_vendor", "subsystem_device", "class", "revision",
        "current_link_speed", "current_link_width", "max_link_speed", "max_link_width",
        "vbios_version", "product_name", "product_number", "gpu_busy_percent",
        "mem_info_vram_used", "mem_info_vram_total", "mem_info_gtt_used",
        "mem_info_gtt_total", "gpu_vram_type", "gpu_vram_vendor",
        "gt_cur_freq_mhz", "gt_min_freq_mhz", "gt_max_freq_mhz",
        "gt_RPn_freq_mhz", "gt_RP0_freq_mhz", "rc6_residency_ms",
    )
    for card in cards:
        device = card / "device"
        vendor_id = read_value(device / "vendor", 128)
        if not vendor_id:
            continue
        try:
            driver = (device / "driver").resolve(strict=True).name
        except OSError:
            driver = "unbound / not exposed"
        row: dict[str, Any] = {
            "card": card.name,
            "vendor": GPU_VENDOR_NAMES.get(vendor_id.lower(), "Unknown"),
            "vendor_id": vendor_id,
            "driver": driver,
            "attributes": {},
        }
        for name in attributes:
            value = read_value(device / name, 2048)
            if value:
                row["attributes"][name] = value
        device_id = row["attributes"].get("device", "")
        if device_id:
            row["device_id"] = device_id
        hwmon_root = device / "hwmon"
        row["sensors"] = collect_hwmon_tree(hwmon_root)
        result.append(row)
    return result


def _probe(
    name: str,
    arguments: list[str],
    which: Callable[[str], str | None],
    runner: Callable[..., tuple[str, str]],
    timeout: float = 8.0,
    max_chars: int = 100_000,
) -> dict[str, Any]:
    binary = which(name)
    if not binary:
        return {"available": False, "error": f"{name} is not installed", "output": ""}
    output, error = runner([binary, *arguments], timeout=timeout)
    return {
        "available": bool(output or not error),
        "output": redact_identifiers(output, max_chars),
        "error": error[:4000] if error else "",
    }


def collect_cpu_probes(
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Add CPU-Z-style structured lscpu data and optional CPUID decoding."""
    find_tool = which or shutil.which
    run = runner or _run
    lscpu = _probe("lscpu", ["-J"], find_tool, run, timeout=6, max_chars=50_000)
    if lscpu["output"]:
        try:
            lscpu["json"] = json.loads(lscpu["output"])
        except json.JSONDecodeError:
            lscpu["json"] = {}
    cpuid = _probe("cpuid", ["-1"], find_tool, run, timeout=8, max_chars=40_000)
    return {"lscpu": lscpu, "cpuid": cpuid, "read_only": True}


def collect_pci_usb_probes(
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
    privileged: bool | None = None,
) -> dict[str, Any]:
    """Collect verbose read-only PCI capabilities and USB topology summaries."""
    find_tool = which or shutil.which
    run = runner or _run
    is_root = os.geteuid() == 0 if privileged is None else privileged
    pci_args = ["-D", "-nnvv"] if is_root else ["-D", "-nnk"]
    pci = _probe("lspci", pci_args, find_tool, run, timeout=12, max_chars=180_000)
    usb = _probe("lsusb", ["-t"], find_tool, run, timeout=6, max_chars=30_000)
    usb_descriptors = _probe("lsusb", ["-v"], find_tool, run, timeout=12, max_chars=120_000)
    return {"pci": pci, "usb_topology": usb, "usb_descriptors": usb_descriptors, "read_only": True}


def collect_storage_health(
    privileged: bool | None = None,
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
    max_devices: int = 6,
) -> dict[str, Any]:
    """Read SMART/NVMe health on an explicit privileged scan; never issue writes."""
    is_root = os.geteuid() == 0 if privileged is None else privileged
    if not is_root:
        return {"available": False, "reason": "Administrator approval is required for storage health reads.", "devices": []}
    find_tool = which or shutil.which
    run = runner or _run
    smartctl = find_tool("smartctl")
    if not smartctl:
        return {"available": False, "reason": "smartctl is not installed.", "devices": []}
    scan, scan_error = run([smartctl, "--scan-open"], timeout=12)
    candidates: list[str] = []
    for line in scan.splitlines():
        fields = line.split()
        if not fields:
            continue
        path = fields[0]
        if re.fullmatch(r"/dev/(?:sd[a-z]+|nvme\d+(?:n\d+)?|mmcblk\d+|vd[a-z]+|xvd[a-z]+)", path):
            if path not in candidates:
                candidates.append(path)
    devices = []
    for path in candidates[:max(0, min(max_devices, 12))]:
        output, error = run([smartctl, "-x", path], timeout=8)
        devices.append({
            "device": path,
            "available": bool(output),
            "report": redact_identifiers(output, 40_000),
            "error": error[:3000] if error else "",
        })
    return {
        "available": any(item["available"] for item in devices),
        "scan_error": scan_error[:3000] if scan_error else "",
        "devices": devices,
        "read_only": True,
    }



def collect_nvidia_smi(
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Collect GPU-Z-style NVIDIA board, VBIOS, PCIe, VRAM and live telemetry."""
    find_tool = which or shutil.which
    run = runner or _run
    binary = find_tool("nvidia-smi")
    if not binary:
        return {"available": False, "error": "nvidia-smi is not installed", "gpus": []}
    fields = (
        "name,driver_version,vbios_version,pci.bus_id,"
        "pcie.link.gen.current,pcie.link.gen.max,pcie.link.width.current,pcie.link.width.max,"
        "memory.total,memory.used,memory.free,utilization.gpu,utilization.memory,"
        "temperature.gpu,power.draw,power.limit,fan.speed,"
        "clocks.current.graphics,clocks.current.memory"
    )
    output, error = run(
        [binary, f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
        timeout=10,
    )
    selected_fields = fields.split(",")
    if error and not output:
        fallback_fields = (
            "name,driver_version,temperature.gpu,utilization.gpu,utilization.memory,"
            "memory.total,memory.used,clocks.current.graphics,clocks.current.memory,"
            "power.draw,power.limit,fan.speed"
        )
        output, error = run(
            [binary, f"--query-gpu={fallback_fields}", "--format=csv,noheader,nounits"],
            timeout=10,
        )
        selected_fields = fallback_fields.split(",")
    rows: list[dict[str, str]] = []
    try:
        for values in csv.reader(output.splitlines(), skipinitialspace=True):
            if values:
                rows.append({
                    key: value.strip()
                    for key, value in zip(selected_fields, values)
                })
    except csv.Error:
        return {"available": False, "error": "nvidia-smi returned malformed CSV", "gpus": []}
    return {
        "available": bool(rows),
        "gpus": rows,
        "error": error[:4000] if error else "",
        "read_only": True,
    }


def collect_kernel_access() -> dict[str, Any]:
    """Report actual privilege/capability and kernel-interface availability."""
    status = read_value("/proc/self/status", 40_000)
    values = {}
    for line in status.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    try:
        effective_caps = int(values.get("CapEff", "0"), 16)
    except ValueError:
        effective_caps = 0
    capability_bits = {
        "CAP_SYS_MODULE": 16,
        "CAP_SYS_RAWIO": 17,
        "CAP_SYS_ADMIN": 21,
        "CAP_SYS_NICE": 23,
        "CAP_SYS_RESOURCE": 24,
    }
    modules = ("msr", "ee1004", "spd5118", "coretemp", "k10temp", "nct6775",
               "amdgpu", "i915", "xe", "nvidia")
    nodes = ("/dev/cpu/0/msr", "/dev/i2c-0", "/dev/dri", "/dev/nvidiactl")
    return {
        "effective_uid": os.geteuid(),
        "is_root": os.geteuid() == 0,
        "cap_eff": values.get("CapEff", "Not exposed"),
        "capabilities": {
            name: bool(effective_caps & (1 << bit))
            for name, bit in capability_bits.items()
        },
        "lockdown": read_value("/sys/kernel/security/lockdown", 512) or "Not exposed",
        "interfaces": {path: Path(path).exists() for path in nodes},
        "loaded_modules": {
            name: (Path("/sys/module") / name).exists() for name in modules
        },
        "access_note": (
            "Root identity does not override kernel lockdown, container capability limits, "
            "driver policy, firmware restrictions or missing kernel interfaces."
        ),
    }


def collect_advanced_inventory(
    privileged: bool | None = None,
    roots: Mapping[str, str | Path] | None = None,
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Aggregate HWiNFO/GPU-Z/CPU-Z-class read-only hardware information."""
    roots = roots or {}
    find_tool = which or shutil.which
    run = runner or _run
    is_root = os.geteuid() == 0 if privileged is None else privileged
    memory_timing_note = (
        "SPD/SMBIOS describes module identity and supported profiles; it is not a live "
        "memory-controller timing readout. Active tCL/tRCD/tRP/tRAS and subtimings remain "
        "Not exposed unless a supported platform-specific driver exports them."
    )
    return {
        "cpu": collect_cpu_probes(which=find_tool, runner=run),
        "nvidia_smi": collect_nvidia_smi(which=find_tool, runner=run),
        "gpus": collect_drm_gpu_devices(roots.get("drm", "/sys/class/drm")),
        "hwmon": collect_hwmon_tree(roots.get("hwmon", "/sys/class/hwmon")),
        "pci_usb": collect_pci_usb_probes(which=find_tool, runner=run, privileged=is_root),
        "storage_health": collect_storage_health(
            privileged=is_root, which=find_tool, runner=run,
        ),
        "kernel_access": collect_kernel_access(),
        "memory_timing": {
            "live_available": False,
            "status": "Not exposed by a generic Linux hardware-monitoring ABI",
            "source": "SPD / SMBIOS only; live controller registers are platform-specific",
            "note": memory_timing_note,
        },
        "read_only": True,
    }
