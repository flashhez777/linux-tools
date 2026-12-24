#!/usr/bin/env python3
"""Vendor-aware Linux GPU inventory, telemetry and capability discovery.

This module deliberately separates read-only discovery from privileged writes.
It does not load drivers, change kernel parameters, or assume Windows controls
exist on Linux. Only settings exposed by the active Linux driver are advertised.
"""
from __future__ import annotations

import csv
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

VENDORS = {
    "0x10de": "NVIDIA",
    "0x1002": "AMD",
    "0x8086": "Intel",
}
AMD_PERFORMANCE_LEVELS = ("auto", "low", "high")
NVIDIA_POWER_MIZER_MODES = {
    0: "Auto",
    1: "Adaptive",
    2: "Prefer maximum performance",
}
NVIDIA_QUERY_FIELDS = (
    "index,name,driver_version,pci.bus_id,pstate,temperature.gpu,"
    "utilization.gpu,utilization.memory,memory.used,memory.total,"
    "clocks.current.graphics,clocks.current.memory,power.draw,power.limit,fan.speed"
)
NVIDIA_POWER_FIELDS = "index,pci.bus_id,power.limit,power.min_limit,power.max_limit"


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None


def _number(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.casefold() in {"n/a", "na", "not supported", "[not supported]", "-"}:
        return None
    match = re.search(r"[-+]?(?:[0-9]+(?:\\.[0-9]*)?|\\.[0-9]+)(?:[eE][-+]?[0-9]+)?", text)
    if not match:
        return None
    try:
        result = float(match.group(0))
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def _run(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    args: list[str],
    timeout: int = 12,
) -> subprocess.CompletedProcess[str]:
    return runner(
        args, text=True, capture_output=True, timeout=timeout,
        check=False, shell=False, env={**os.environ, "LC_ALL": "C"},
    )


def parse_nvidia_smi_csv(output: str, fields: tuple[str, ...] | list[str]) -> list[dict[str, str]]:
    """Parse nvidia-smi CSV without treating commas in quoted model names as delimiters."""
    if not isinstance(output, str):
        return []
    rows: list[dict[str, str]] = []
    try:
        for record in csv.reader(output.splitlines(), skipinitialspace=True):
            if not record:
                continue
            values = [value.strip() for value in record]
            if len(values) != len(fields):
                continue
            rows.append({str(key): value for key, value in zip(fields, values)})
    except csv.Error:
        return []
    return rows


def parse_nvidia_settings_attribute(output: str, attribute: str) -> dict[str, Any] | None:
    """Parse a single nvidia-settings query and its driver-advertised values."""
    if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", attribute):
        return None
    current = re.search(
        rf"(?im)^\\s*Attribute ['\"]{re.escape(attribute)}['\"] \\([^)]*\\):\\s*(-?\\d+)\\.",
        output,
    )
    if not current:
        return None
    valid = re.search(
        rf"(?im)^\\s*Valid values for ['\"]{re.escape(attribute)}['\"] are:\\s*([^\\r\\n]+)",
        output,
    )
    supported: list[int] = []
    if valid:
        for token in re.findall(r"-?\\d+", valid.group(1)):
            try:
                supported.append(int(token))
            except ValueError:
                continue
    return {"current": int(current.group(1)), "supported": supported}


def _hwmon_records(device_path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    candidates: list[Path] = []
    for pattern in ("hwmon/hwmon*", "*/hwmon/hwmon*"):
        candidates.extend(device_path.glob(pattern))
    seen: set[str] = set()
    for hwmon in candidates:
        try:
            resolved = str(hwmon.resolve())
        except OSError:
            resolved = str(hwmon)
        if resolved in seen or not hwmon.is_dir():
            continue
        seen.add(resolved)
        values: dict[str, str] = {}
        for file in hwmon.iterdir():
            if not file.is_file() or file.name == "name":
                continue
            if re.fullmatch(r"(?:temp\\d+_(?:input|label)|fan\\d+_input|freq\\d+_input|power\\d+_(?:average|input|cap|cap_min|cap_max)|pwm\\d+(?:_enable|_min|_max)?)", file.name):
                value = _read(file)
                if value is not None:
                    values[file.name] = value
        records.append({"name": _read(hwmon / "name") or hwmon.name, "path": str(hwmon), "values": values})
    return records


def _metric_snapshot(hwmon_records: list[dict[str, Any]]) -> dict[str, Any]:
    snapshot: dict[str, Any] = {}
    power_caps: list[dict[str, Any]] = []
    for hwmon in hwmon_records:
        values = hwmon.get("values", {})
        if not isinstance(values, dict):
            continue
        for key, raw in values.items():
            value = _number(raw)
            if value is None:
                continue
            if re.fullmatch(r"temp\\d+_input", key):
                snapshot.setdefault("temperatures_c", []).append(value / 1000.0)
            elif re.fullmatch(r"fan\\d+_input", key):
                snapshot.setdefault("fans_rpm", []).append(value)
            elif re.fullmatch(r"power\\d+_(?:average|input)", key):
                snapshot.setdefault("power_w", []).append(value / 1_000_000.0)
            elif re.fullmatch(r"freq\\d+_input", key):
                snapshot.setdefault("frequencies_mhz", []).append(value / 1_000_000.0)
        if "power1_cap" in values:
            power_caps.append({
                "current_w": (_number(values.get("power1_cap")) or 0.0) / 1_000_000.0,
                "minimum_w": (_number(values.get("power1_cap_min")) or 0.0) / 1_000_000.0,
                "maximum_w": (_number(values.get("power1_cap_max")) or 0.0) / 1_000_000.0,
                "path": str(hwmon.get("path", "")),
            })
    if power_caps:
        snapshot["power_cap"] = power_caps[0]
    for key in ("temperatures_c", "fans_rpm", "power_w", "frequencies_mhz"):
        if key in snapshot:
            snapshot[key] = [round(item, 3) for item in snapshot[key]]
    return snapshot


def _pci_to_card_map(drm_root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not drm_root.exists():
        return result
    for card in drm_root.iterdir():
        if not re.fullmatch(r"card\\d+", card.name):
            continue
        device = card / "device"
        if not device.exists():
            continue
        try:
            result[str(device.resolve())] = card.name
        except OSError:
            continue
    return result


def detect_gpu_devices(
    *,
    pci_root: str | Path = "/sys/bus/pci/devices",
    drm_root: str | Path = "/sys/class/drm",
) -> list[dict[str, Any]]:
    """Discover PCI display-class GPUs and map each device to a DRM card."""
    pci_path, drm_path = Path(pci_root), Path(drm_root)
    card_map = _pci_to_card_map(drm_path)
    devices: list[dict[str, Any]] = []
    if not pci_path.exists():
        return devices
    try:
        entries = sorted(pci_path.iterdir(), key=lambda item: item.name)
    except OSError:
        return devices
    for entry in entries:
        vendor_id = (_read(entry / "vendor") or "").lower()
        class_id = (_read(entry / "class") or "").lower()
        if vendor_id not in VENDORS or not class_id.startswith("0x03"):
            continue
        device_id = _read(entry / "device") or "unknown"
        try:
            driver = (entry / "driver").resolve().name if (entry / "driver").exists() else "unbound"
        except OSError:
            driver = "unbound"
        card = card_map.get(str(entry.resolve()), "")
        hwmon = _hwmon_records(entry)
        vendor = VENDORS[vendor_id]
        performance_file = entry / "power_dpm_force_performance_level"
        intel_freq = sorted(entry.glob("tile*/gt*/freq0"))
        intel_freq.extend(sorted(entry.glob("gt*/freq0")))
        device: dict[str, Any] = {
            "id": entry.name,
            "pci_address": entry.name,
            "vendor_id": vendor_id,
            "device_id": device_id.lower(),
            "vendor": vendor,
            "name": f"{vendor} GPU ({device_id})",
            "driver": driver,
            "drm_card": card or None,
            "hwmon": hwmon,
            "telemetry": _metric_snapshot(hwmon),
            "controls": {
                "telemetry": bool(hwmon) or vendor == "NVIDIA",
                "application_profiles": driver in {"amdgpu", "i915", "xe", "nouveau", "nvidia"},
                "amd_power_profile": vendor == "AMD" and driver == "amdgpu" and performance_file.is_file(),
                "amd_power_cap": vendor == "AMD" and driver == "amdgpu" and any(
                    "power_cap" in item.get("values", {})
                    and "power_cap_min" in item.get("values", {})
                    and "power_cap_max" in item.get("values", {})
                    for item in hwmon
                ),
                "intel_xe_frequency": vendor == "Intel" and driver == "xe" and bool(intel_freq),
                "nvidia_settings": vendor == "NVIDIA" and bool(shutil.which("nvidia-settings")),
                "nvidia_smi": vendor == "NVIDIA" and bool(shutil.which("nvidia-smi")),
            },
        }
        devices.append(device)
    return devices


def collect_nvidia_telemetry(
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    nvidia_smi: str = "nvidia-smi",
) -> list[dict[str, Any]]:
    """Collect standard NVIDIA telemetry and optional supported power-limit bounds."""
    result = _run(
        runner,
        [nvidia_smi, f"--query-gpu={NVIDIA_QUERY_FIELDS}", "--format=csv,noheader,nounits"],
        timeout=15,
    )
    fields = NVIDIA_QUERY_FIELDS.split(",")
    if result.returncode != 0:
        fallback_fields = ["index", "name", "driver_version", "pci.bus_id", "pstate",
                           "temperature.gpu", "utilization.gpu", "memory.used", "memory.total"]
        fallback = _run(
            runner,
            [nvidia_smi, f"--query-gpu={','.join(fallback_fields)}", "--format=csv,noheader,nounits"],
            timeout=15,
        )
        if fallback.returncode != 0:
            return []
        rows = parse_nvidia_smi_csv(fallback.stdout, fallback_fields)
    else:
        rows = parse_nvidia_smi_csv(result.stdout, fields)

    output: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {
            "index": _number(row.get("index")),
            "pci_bus_id": row.get("pci.bus_id", ""),
            "name": row.get("name", "").strip(),
            "driver_version": row.get("driver_version", "").strip(),
            "performance_state": row.get("pstate", "").strip(),
            "temperature_c": _number(row.get("temperature.gpu")),
            "gpu_utilization_percent": _number(row.get("utilization.gpu")),
            "memory_utilization_percent": _number(row.get("utilization.memory")),
            "memory_used_mib": _number(row.get("memory.used")),
            "memory_total_mib": _number(row.get("memory.total")),
            "graphics_clock_mhz": _number(row.get("clocks.current.graphics")),
            "memory_clock_mhz": _number(row.get("clocks.current.memory")),
            "power_draw_w": _number(row.get("power.draw")),
            "power_limit_w": _number(row.get("power.limit")),
            "fan_percent": _number(row.get("fan.speed")),
        }
        output.append(item)

    power = _run(
        runner,
        [nvidia_smi, f"--query-gpu={NVIDIA_POWER_FIELDS}", "--format=csv,noheader,nounits"],
        timeout=15,
    )
    if power.returncode == 0:
        power_rows = parse_nvidia_smi_csv(power.stdout, NVIDIA_POWER_FIELDS.split(","))
        by_bus = {str(item.get("pci.bus_id", "")).casefold(): item for item in power_rows}
        for item in output:
            limits = by_bus.get(str(item.get("pci_bus_id", "")).casefold())
            if limits:
                item["power_min_w"] = _number(limits.get("power.min_limit"))
                item["power_max_w"] = _number(limits.get("power.max_limit"))
    return output


def collect_nvidia_powermizer(
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    nvidia_settings: str = "nvidia-settings",
    gpu_target: str = "[gpu:0]/GPUPowerMizerMode",
) -> dict[str, Any] | None:
    """Query PowerMizer only when the NVIDIA X control utility and display exist."""
    result = _run(runner, [nvidia_settings, "-q", gpu_target], timeout=10)
    if result.returncode != 0:
        return None
    parsed = parse_nvidia_settings_attribute(result.stdout, "GPUPowerMizerMode")
    if not parsed:
        return None
    supported = [value for value in parsed["supported"] if value in NVIDIA_POWER_MIZER_MODES]
    return {
        "current": parsed["current"],
        "supported": supported,
        "labels": {str(value): NVIDIA_POWER_MIZER_MODES[value] for value in supported},
        "session_scoped": True,
    }


def collect_snapshot(
    *,
    pci_root: str | Path = "/sys/bus/pci/devices",
    drm_root: str | Path = "/sys/class/drm",
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, Any]:
    """Return all detected GPUs, vendor telemetry and only exposed controls."""
    devices = detect_gpu_devices(pci_root=pci_root, drm_root=drm_root)
    nvidia = collect_nvidia_telemetry(runner=runner)
    by_bus = {
        str(item.get("pci_bus_id", "")).replace("00000000:", "").casefold(): item
        for item in nvidia
    }
    for device in devices:
        if device["vendor"] == "NVIDIA":
            telemetry = by_bus.get(str(device["pci_address"]).casefold())
            if telemetry:
                device["telemetry"].update(telemetry)
            device["controls"]["nvidia_smi"] = bool(telemetry)
            if telemetry and telemetry.get("power_min_w") is not None and telemetry.get("power_max_w") is not None:
                device["controls"]["nvidia_power_limit"] = True
            else:
                device["controls"]["nvidia_power_limit"] = False
        else:
            device["controls"]["nvidia_power_limit"] = False
    return {
        "devices": devices,
        "vendors": sorted({str(item["vendor"]) for item in devices}),
        "nvidia_telemetry": nvidia,
        "detected": bool(devices),
    }


def validate_amd_performance_level(value: str) -> str:
    level = str(value).strip().lower()
    if level not in AMD_PERFORMANCE_LEVELS:
        raise ValueError(f"AMD performance level must be one of: {', '.join(AMD_PERFORMANCE_LEVELS)}.")
    return level


def validate_power_cap_watts(value: object, minimum: object, maximum: object) -> float:
    try:
        watts, low, high = float(value), float(minimum), float(maximum)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("GPU power limit and supported range must be numeric.") from exc
    if not all(math.isfinite(item) for item in (watts, low, high)):
        raise ValueError("GPU power limit contains a non-finite value.")
    if low <= 0 or high < low or high > 2000:
        raise ValueError("The driver returned an invalid GPU power-cap range.")
    if watts < low or watts > high:
        raise ValueError(f"GPU power limit must be within the driver range {low:g}–{high:g} W.")
    return round(watts, 3)


if __name__ == "__main__":
    import json
    print(json.dumps(collect_snapshot(), indent=2))
