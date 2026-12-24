#!/usr/bin/env python3
"""Bounded Linux-native hardware controls for FLASH VAIN Viewer.

This module deliberately replaces generic raw Ring-0 operations with named
kernel interfaces. It supports CPUFreq policy and PCI runtime-PM controls only
when the running kernel exposes those interfaces.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

POLICY_RE = re.compile(r"^(0|[1-9][0-9]{0,3})$")
PCI_BDF_RE = re.compile(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
FREQUENCY_MAX_KHZ = 20_000_000


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return ""


def _write(path: Path, value: str) -> None:
    with path.open("w", encoding="ascii") as handle:
        handle.write(value + "\n")


def _require_admin() -> None:
    if os.geteuid() != 0:
        raise PermissionError("Administrator authorization is required for hardware controls.")


def _policy_directory(policy_id: str, root: str | Path) -> Path:
    if not isinstance(policy_id, str) or not POLICY_RE.fullmatch(policy_id):
        raise ValueError("Invalid CPUFreq policy identifier.")
    base = Path(root)
    directory = base / f"policy{policy_id}"
    if not directory.is_dir():
        raise FileNotFoundError(f"CPUFreq policy{policy_id} is not exposed by the kernel.")
    return directory


def _integer_attribute(directory: Path, name: str) -> int:
    text = _read(directory / name)
    try:
        value = int(text, 10)
    except (TypeError, ValueError):
        raise ValueError(f"Kernel attribute {name} is unavailable or invalid.") from None
    if value < 0 or value > FREQUENCY_MAX_KHZ:
        raise ValueError(f"Kernel attribute {name} is outside the accepted safety bounds.")
    return value


def collect_cpufreq_policies(
    root: str | Path = "/sys/devices/system/cpu/cpufreq",
) -> list[dict[str, Any]]:
    """Discover policy values and bounds published by the cpufreq subsystem."""
    base = Path(root)
    try:
        entries = sorted(base.glob("policy[0-9]*"), key=lambda item: item.name)
    except OSError:
        return []
    result: list[dict[str, Any]] = []
    for directory in entries[:256]:
        match = re.fullmatch(r"policy([0-9]{1,4})", directory.name)
        if not match or not directory.is_dir():
            continue
        available = _read(directory / "scaling_available_governors").split()
        try:
            row = {
                "policy": match.group(1),
                "affected_cpus": _read(directory / "affected_cpus"),
                "related_cpus": _read(directory / "related_cpus"),
                "governor": _read(directory / "scaling_governor") or "Not exposed",
                "available_governors": available,
                "min_khz": _integer_attribute(directory, "scaling_min_freq"),
                "max_khz": _integer_attribute(directory, "scaling_max_freq"),
                "hardware_min_khz": _integer_attribute(directory, "cpuinfo_min_freq"),
                "hardware_max_khz": _integer_attribute(directory, "cpuinfo_max_freq"),
                "available": True,
            }
            result.append(row)
        except (ValueError, OSError) as exc:
            result.append({
                "policy": match.group(1),
                "available": False,
                "error": str(exc),
            })
    return result


def _set_frequency_pair(directory: Path, target_min: int, target_max: int) -> None:
    current_min = _integer_attribute(directory, "scaling_min_freq")
    current_max = _integer_attribute(directory, "scaling_max_freq")
    if target_min > target_max:
        raise ValueError("Requested minimum frequency exceeds maximum frequency.")

    # Use an order that keeps every intermediate range valid.
    if target_min < current_min:
        _write(directory / "scaling_min_freq", str(target_min))
        _write(directory / "scaling_max_freq", str(target_max))
    else:
        _write(directory / "scaling_max_freq", str(target_max))
        _write(directory / "scaling_min_freq", str(target_min))


def set_cpufreq_policy(
    policy_id: str,
    governor: str | None = None,
    min_khz: int | None = None,
    max_khz: int | None = None,
    root: str | Path = "/sys/devices/system/cpu/cpufreq",
) -> dict[str, Any]:
    """Change one kernel CPUFreq policy using only advertised values/bounds.

    The operation is administrator-only. If any step fails, the previous
    governor and frequency limits are restored best-effort.
    """
    try:
        _require_admin()
        directory = _policy_directory(policy_id, root)
        old_governor = _read(directory / "scaling_governor")
        old_min = _integer_attribute(directory, "scaling_min_freq")
        old_max = _integer_attribute(directory, "scaling_max_freq")
        hardware_min = _integer_attribute(directory, "cpuinfo_min_freq")
        hardware_max = _integer_attribute(directory, "cpuinfo_max_freq")

        available_governors = _read(directory / "scaling_available_governors").split()
        if governor is not None:
            if not isinstance(governor, str) or governor not in available_governors:
                raise ValueError(
                    "Requested governor is not in the kernel-advertised governor list."
                )
        new_min = old_min if min_khz is None else int(min_khz)
        new_max = old_max if max_khz is None else int(max_khz)
        if not (hardware_min <= new_min <= hardware_max):
            raise ValueError(
                f"Requested minimum frequency is outside the hardware range "
                f"{hardware_min}..{hardware_max} kHz."
            )
        if not (hardware_min <= new_max <= hardware_max):
            raise ValueError(
                f"Requested maximum frequency is outside the hardware range "
                f"{hardware_min}..{hardware_max} kHz."
            )
        if new_min > new_max:
            raise ValueError("Requested minimum frequency exceeds maximum frequency.")

        try:
            if governor is not None and governor != old_governor:
                _write(directory / "scaling_governor", governor)
            if new_min != old_min or new_max != old_max:
                _set_frequency_pair(directory, new_min, new_max)

            actual_governor = _read(directory / "scaling_governor")
            actual_min = _integer_attribute(directory, "scaling_min_freq")
            actual_max = _integer_attribute(directory, "scaling_max_freq")
            if (
                actual_governor != (governor if governor is not None else old_governor)
                or actual_min != new_min
                or actual_max != new_max
            ):
                raise OSError("CPUFreq read-back did not match the requested policy.")
        except OSError as write_error:
            rollback_errors: list[str] = []
            try:
                current_min = _integer_attribute(directory, "scaling_min_freq")
                current_max = _integer_attribute(directory, "scaling_max_freq")
                if current_min != old_min or current_max != old_max:
                    _set_frequency_pair(directory, old_min, old_max)
            except (OSError, ValueError) as rollback_error:
                rollback_errors.append(f"frequency rollback: {rollback_error}")
            try:
                if old_governor and _read(directory / "scaling_governor") != old_governor:
                    _write(directory / "scaling_governor", old_governor)
            except OSError as rollback_error:
                rollback_errors.append(f"governor rollback: {rollback_error}")
            suffix = (" Rollback issue: " + "; ".join(rollback_errors)) if rollback_errors else ""
            raise OSError(f"Kernel rejected the CPUFreq update: {write_error}.{suffix}") from write_error

        return {
            "success": True,
            "policy": policy_id,
            "governor": _read(directory / "scaling_governor"),
            "min_khz": _integer_attribute(directory, "scaling_min_freq"),
            "max_khz": _integer_attribute(directory, "scaling_max_freq"),
            "message": "CPUFreq policy updated through the Linux CPUFreq sysfs interface.",
        }
    except (OSError, PermissionError, ValueError, TypeError) as exc:
        return {"success": False, "error": str(exc)}


def collect_pci_runtime_power(
    root: str | Path = "/sys/bus/pci/devices",
) -> list[dict[str, str]]:
    """List PCI functions that expose the standard runtime-PM control attribute."""
    result: list[dict[str, str]] = []
    for directory in sorted(Path(root).glob("*"))[:512]:
        if not PCI_BDF_RE.fullmatch(directory.name):
            continue
        control_path = directory / "power" / "control"
        control = _read(control_path)
        if control not in {"auto", "on"}:
            continue
        result.append({
            "bdf": directory.name,
            "control": control,
            "runtime_status": _read(directory / "power" / "runtime_status") or "Not exposed",
            "driver": _driver_name(directory),
        })
    return result


def _driver_name(directory: Path) -> str:
    try:
        link = directory / "driver"
        return link.resolve(strict=True).name if link.exists() else "unbound"
    except OSError:
        return "unavailable"


def set_pci_runtime_power(
    bdf: str,
    control: str,
    root: str | Path = "/sys/bus/pci/devices",
) -> dict[str, Any]:
    """Set only the PCI runtime-PM 'auto' or 'on' policy for one valid BDF."""
    try:
        _require_admin()
        if not isinstance(bdf, str) or not PCI_BDF_RE.fullmatch(bdf):
            raise ValueError("Invalid PCI domain:bus:slot.function identifier.")
        if control not in {"auto", "on"}:
            raise ValueError("PCI runtime-PM control must be 'auto' or 'on'.")
        directory = Path(root) / bdf
        path = directory / "power" / "control"
        if not path.is_file():
            raise FileNotFoundError("PCI runtime-PM control is not exposed for this device.")
        old_value = _read(path)
        if old_value not in {"auto", "on"}:
            raise ValueError("PCI runtime-PM control returned an unknown current value.")
        try:
            _write(path, control)
        except OSError as exc:
            try:
                _write(path, old_value)
            except OSError:
                pass
            raise OSError(f"Kernel rejected PCI runtime-PM change: {exc}") from exc
        actual = _read(path)
        if actual != control:
            try:
                _write(path, old_value)
            except OSError:
                pass
            raise OSError("PCI runtime-PM read-back did not match the requested value.")
        return {
            "success": True,
            "bdf": bdf,
            "control": actual,
            "driver": _driver_name(directory),
            "message": "PCI runtime power policy updated through the Linux PCI sysfs interface.",
        }
    except (OSError, PermissionError, ValueError, TypeError) as exc:
        return {"success": False, "error": str(exc)}


def collect_safe_controls(
    cpufreq_root: str | Path = "/sys/devices/system/cpu/cpufreq",
    pci_root: str | Path = "/sys/bus/pci/devices",
) -> dict[str, Any]:
    """Describe only standard controls that the active kernel exposes."""
    return {
        "cpufreq": collect_cpufreq_policies(cpufreq_root),
        "pci_runtime_power": collect_pci_runtime_power(pci_root),
        "raw_hardware_access": {
            "msr_write": False,
            "io_ports": False,
            "physical_memory": False,
            "pci_config_write": False,
        },
        "policy": [
            "Only kernel-advertised CPUFreq governors and hardware frequency limits are accepted.",
            "Only PCI runtime-PM values 'auto' and 'on' are accepted.",
            "Raw register, port, physical-memory and PCI configuration writes are not exposed.",
        ],
    }
