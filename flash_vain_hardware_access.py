#!/usr/bin/env python3
"""Clean-room Linux hardware access compatibility layer for FLASH.

The API maps safe diagnostic use-cases to Linux interfaces. It does not expose
arbitrary MSR selection, I/O ports, PCI configuration writes or physical memory.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

DRIVER_DEVICE = Path("/dev/flash-vain-ro")
DRIVER_FORMAT_PREFIX = "format=flash-vain-ro/"
MAX_DRIVER_REPORT = 65_536


def _parse_key_values(line: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for token in line.split():
        key, separator, value = token.partition("=")
        if separator and key:
            result[key] = value
    return result


def parse_driver_snapshot(raw: str) -> dict[str, Any]:
    """Parse only the fixed FLASH VAIN driver report; no caller addresses exist."""
    if len(raw.encode("utf-8", errors="replace")) > MAX_DRIVER_REPORT:
        return {
            "available": False,
            "reason": "Kernel driver report exceeded the 64 KiB safety limit.",
            "per_cpu": [],
        }
    if not raw.startswith(DRIVER_FORMAT_PREFIX):
        return {
            "available": False,
            "reason": "The kernel device returned an unknown report format.",
            "per_cpu": [],
        }

    result: dict[str, Any] = {"available": True, "raw": raw, "per_cpu": []}
    for line in raw.splitlines():
        if line.startswith("format="):
            result["format"] = line.partition("=")[2].strip()
        elif line.startswith("vendor="):
            result.update(_parse_key_values(line))
        elif line.startswith("cpu="):
            row = _parse_key_values(line)
            if "cpu" in row:
                result["per_cpu"].append(row)
        elif line.startswith("status="):
            result["status"] = line.partition("=")[2].strip()
        elif line.startswith("access="):
            result["access"] = line.partition("=")[2].strip()
    return result


def read_driver_snapshot(device_path: str | Path = DRIVER_DEVICE) -> dict[str, Any]:
    """Read the fixed root-only device in bounded, read-only mode."""
    path = Path(device_path)
    if not path.exists():
        return {
            "available": False,
            "reason": "The optional flash_vain_ro DKMS module is not installed or loaded.",
            "per_cpu": [],
        }
    try:
        with path.open("r", encoding="ascii", errors="replace") as handle:
            raw = handle.read(MAX_DRIVER_REPORT + 1)
    except OSError as exc:
        return {
            "available": False,
            "reason": f"Cannot read the read-only kernel telemetry device: {exc}",
            "per_cpu": [],
        }
    return parse_driver_snapshot(raw)


def capability_manifest() -> dict[str, dict[str, Any]]:
    """Describe the deliberately narrow Linux replacement surface."""
    return {
        "cpu_identity": {
            "supported": True,
            "interface": "/proc/cpuinfo, CPUID via the kernel and lscpu",
            "access": "read-only",
        },
        "msr_read": {
            "supported": True,
            "interface": str(DRIVER_DEVICE),
            "access": "read-only",
            "fixed_allowlist_only": True,
            "details": "APERF/MPERF per logical CPU; Intel thermal status where applicable.",
        },
        "msr_write": {
            "supported": False,
            "reason": "Register writes are not part of this diagnostics compatibility layer.",
        },
        "pci_identity": {
            "supported": True,
            "interface": "/sys/bus/pci/devices",
            "access": "read-only",
            "details": "Identity, driver binding, NUMA association and kernel-exposed link attributes.",
        },
        "pci_config_write": {
            "supported": False,
            "reason": "Raw PCI configuration writes are not exposed.",
        },
        "io_ports": {
            "supported": False,
            "reason": "Generic I/O-port access is not exposed; use a device-specific Linux kernel driver.",
        },
        "physical_memory": {
            "supported": False,
            "reason": "Physical-memory mapping and arbitrary memory reads are not exposed.",
        },
        "cpu_frequency_policy": {
            "supported": True,
            "interface": "/sys/devices/system/cpu/cpufreq/policy*",
            "access": "bounded writes",
            "details": "Only kernel-advertised governors and hardware min/max frequency bounds are accepted.",
        },
        "pci_runtime_power": {
            "supported": True,
            "interface": "/sys/bus/pci/devices/<BDF>/power/control",
            "access": "bounded writes",
            "details": "Only the standard 'auto' and 'on' runtime-PM values are accepted.",
        },
        "sensors": {
            "supported": True,
            "interface": "/sys/class/hwmon, /sys/class/thermal, /sys/bus/iio/devices",
            "access": "read-only",
        },
        "memory_spd": {
            "supported": True,
            "interface": "kernel EEPROM/NVMEM interfaces and decode-dimms",
            "access": "read-only",
        },
        "storage_health": {
            "supported": True,
            "interface": "NVMe sysfs and optional smartctl/nvme utilities",
            "access": "read-only queries only",
        },
    }


class FlashHardwareAccess:
    """Small, explicit interface for supported Linux hardware diagnostics."""

    def __init__(self, driver_path: str | Path = DRIVER_DEVICE) -> None:
        self.driver_path = Path(driver_path)

    def capabilities(self) -> dict[str, dict[str, Any]]:
        return capability_manifest()

    def cpu_telemetry(self) -> dict[str, Any]:
        return read_driver_snapshot(self.driver_path)

    def pci_inventory(self, root: str | Path = "/sys/bus/pci/devices") -> list[dict[str, str]]:
        # Import lazily so the compatibility module remains usable on its own.
        try:
            from flash_vain_viewer_profiles import collect_pci_devices
        except ImportError:
            from pathlib import Path as _Path
            import sys
            sys.path.insert(0, str(_Path(__file__).resolve().parent))
            from flash_vain_viewer_profiles import collect_pci_devices
        return collect_pci_devices(root)

    def safe_controls(self) -> dict[str, Any]:
        from flash_vain_safe_controls import collect_safe_controls
        return collect_safe_controls()

    def set_cpu_frequency_policy(
        self, policy_id: str, governor: str | None = None,
        min_khz: int | None = None, max_khz: int | None = None,
    ) -> dict[str, Any]:
        from flash_vain_safe_controls import set_cpufreq_policy
        return set_cpufreq_policy(policy_id, governor, min_khz, max_khz)

    def set_pci_runtime_power(self, bdf: str, control: str) -> dict[str, Any]:
        from flash_vain_safe_controls import set_pci_runtime_power
        return set_pci_runtime_power(bdf, control)
