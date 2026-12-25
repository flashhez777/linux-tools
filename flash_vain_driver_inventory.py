#!/usr/bin/env python3
"""Read-only inventory of loaded, available and bound Linux hardware drivers.

This module enumerates kernel-exported sysfs bindings and the running kernel's
module index. It does not load modules or access device registers.
"""
from __future__ import annotations

import platform
import re
from pathlib import Path
from typing import Any, Mapping

TELEMETRY_MODULE_GROUPS: dict[str, tuple[str, ...]] = {
    "CPU temperature": ("coretemp", "k10temp"),
    "Board and DIMM sensors": ("nct6775", "it87", "jc42", "lm75", "thinkpad_acpi", "dell_smm_hwmon", "applesmc"),
    "Storage and NVMe": ("drivetemp", "nvme", "nvme_core", "ahci"),
    "Power and energy": ("intel_rapl_common", "intel_rapl_msr"),
    "Memory and ECC": ("ee1004", "spd5118", "at24", "eeprom", "amd64_edac", "edac_mce_amd", "skx_edac", "i10nm_edac"),
    "Graphics": ("amdgpu", "i915", "xe", "nvidia", "nouveau"),
    "CPU frequency": ("intel_pstate", "amd_pstate", "acpi_cpufreq"),
    "USB and HID": ("xhci_hcd", "usbhid", "hid_generic"),
}
SAFE_LOAD_MODULES = {
    "coretemp", "k10temp", "drivetemp", "intel_rapl_msr",
    "ee1004", "spd5118", "at24", "eeprom",
}
BUS_NAMES = (
    "pci", "usb", "i2c", "spi", "platform", "virtio",
    "nvme", "scsi", "ata", "thunderbolt", "hid",
)
_DRIVER_CONTROL_FILES = {
    "bind", "unbind", "uevent", "module", "new_id", "remove_id",
    "drivers_autoprobe", "drivers_probe",
}


def _read(path: Path, limit: int = 2_000_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except (OSError, PermissionError, UnicodeError):
        return ""


def _normal_module_name(value: str) -> str:
    name = Path(value).name
    name = re.sub(r"\.ko(?:\.(?:xz|zst|gz|bz2))?$", "", name)
    return name.replace("-", "_")


def _module_index(modules_root: Path, kernel_release: str) -> set[str]:
    """Parse modules.dep and modules.builtin for this kernel only."""
    base = modules_root / kernel_release
    result: set[str] = set()
    for filename in ("modules.dep", "modules.builtin"):
        for line in _read(base / filename, 24_000_000).splitlines():
            entry = line.split(":", 1)[0].strip()
            if entry:
                module = _normal_module_name(entry)
                if module:
                    result.add(module)
    return result


def _collect_bus_drivers(sys_root: Path, bus_names: tuple[str, ...],
                         limit: int = 512) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for bus_name in bus_names:
        root = sys_root / "bus" / bus_name / "drivers"
        try:
            driver_paths = sorted(root.iterdir(), key=lambda item: item.name)[:limit]
        except OSError:
            continue
        drivers: list[dict[str, Any]] = []
        for driver_path in driver_paths:
            name = driver_path.name
            if name.startswith("."):
                continue
            try:
                entries = sorted(driver_path.iterdir(), key=lambda item: item.name)
            except OSError:
                entries = []
            bound_devices = [
                item.name for item in entries
                if item.name not in _DRIVER_CONTROL_FILES
                and (item.is_symlink() or item.is_dir())
            ][:128]
            module_link = driver_path / "module"
            try:
                module = module_link.resolve(strict=True).name if module_link.exists() else "built-in / not exposed"
            except OSError:
                module = "not exposed"
            drivers.append({
                "name": name,
                "module": module,
                "bound_device_count": len(bound_devices),
                "bound_devices": bound_devices,
            })
        if drivers:
            result.append({"bus": bus_name, "drivers": drivers})
    return result


def collect_driver_inventory(
    sys_root: str | Path = "/sys",
    modules_root: str | Path = "/lib/modules",
    kernel_release: str | None = None,
    groups: Mapping[str, tuple[str, ...]] | None = None,
) -> dict[str, Any]:
    """Report driver bindings and a curated read-only telemetry module catalogue."""
    sys_path = Path(sys_root)
    module_path = Path(modules_root)
    release = kernel_release or platform.release()
    group_map = groups or TELEMETRY_MODULE_GROUPS
    try:
        loaded = {
            item.name.replace("-", "_")
            for item in (sys_path / "module").iterdir()
            if item.is_dir() or item.is_symlink()
        }
    except OSError:
        loaded = set()
    available = _module_index(module_path, release)
    telemetry: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for group, names in group_map.items():
        for name in names:
            normalized = name.replace("-", "_")
            if normalized in seen:
                continue
            seen.add(normalized)
            is_loaded = normalized in loaded
            is_available = is_loaded or normalized in available
            can_request = normalized in SAFE_LOAD_MODULES and is_available and not is_loaded
            telemetry[name] = {
                "group": group,
                "loaded": is_loaded,
                "available": is_available,
                "load_supported": normalized in SAFE_LOAD_MODULES,
                "loadable": can_request,
                "status": "loaded" if is_loaded else "available" if is_available else "not present for this kernel",
            }
    return {
        "kernel_release": release,
        "loaded_module_count": len(loaded),
        "telemetry_modules": telemetry,
        "bus_drivers": _collect_bus_drivers(sys_path, BUS_NAMES),
        "read_only": True,
    }
