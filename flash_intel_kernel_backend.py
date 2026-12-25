#!/usr/bin/python3
"""Read Intel DRM/sysfs telemetry and make narrowly-scoped GPU control requests.

The module is read-only by default. Writable operations are limited to
documented, bounded sysfs controls: Xe GT min/max, i915 GT min/max/boost when
the running kernel explicitly exports them writable, amdgpu DPM/power caps,
NVIDIA board power limits, and named kernel backlight devices. It never writes
MMIO, MSRs, debugfs, module parameters, or raw GPU command buffers.
"""
from __future__ import annotations

import argparse
import json
import os
import pwd
import re
import stat
import time
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

INTEL_VENDOR = "0x8086"
DRM_ROOT = Path("/sys/class/drm")
PROC_ROOT = Path("/proc")
HWMON_ROOT = Path("/sys/class/hwmon")



OS_RELEASE_KEYS = {
    "NAME", "PRETTY_NAME", "ID", "ID_LIKE", "VERSION", "VERSION_ID",
    "VERSION_CODENAME", "BUILD_ID",
}
SYSTEM_INVENTORY_COMMANDS: tuple[tuple[str, tuple[str, ...], int], ...] = (
    ("hardware", ("lshw", "-sanitize", "-json"), 24000),
    ("pci_devices_and_drivers", ("lspci", "-nnk"), 14000),
    ("usb_devices", ("lsusb",), 5000),
    ("block_devices", ("lsblk", "-J", "-o",
                       "NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,MODEL,TRAN,ROTA,RO"), 12000),
    ("cpu_topology", ("lscpu",), 5000),
    ("memory", ("free", "-h"), 2000),
    ("loaded_kernel_modules", ("lsmod",), 10000),
    ("firmware_and_platform", ("dmidecode", "--type",
                               "bios,system,baseboard,chassis,processor,memory"), 12000),
    ("failed_system_units", ("systemctl", "--failed", "--no-pager", "--plain"), 5000),
)


def _redact_inventory_output(value: str, limit: int) -> str:
    """Remove common device identifiers from normal and escaped diagnostic text."""
    value = re.sub(
        r"(?im)((?:^|\\n|\\r|[\r\n])\s*(?:serial(?: number)?|system uuid|uuid|asset tag|service tag|"
        r"product serial number|chassis serial number)\s*:\s*)(.*?)(?=\\n|\\r|[\r\n,}]|$)",
        r"\1[redacted]",
        value,
    )
    value = re.sub(
        r"""(?i)(["']?(?:serial|serial_number|uuid|asset_tag|service_tag)["']?\s*:\s*)("[^"]*"|'[^']*'|[^,\r\n}]+)""",
        r'\1"[redacted]"',
        value,
    )
    value = re.sub(
        r"(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b",
        "[redacted-mac]",
        value,
    )
    if len(value) > limit:
        value = value[:limit] + "\n[FLASH] Output truncated for display.\n"
    return value

def collect_system_inventory(
    command_runner: Any = None,
    which_fn: Any = None,
) -> dict[str, Any]:
    """Collect a read-only OS/hardware report through a fixed command allowlist.

    This operation is intended to run from the root-owned helper after a
    pkexec authorization prompt. It does not accept caller-supplied commands,
    paths, shell fragments or write operations.
    """
    runner = command_runner or subprocess.run
    find_executable = which_fn or shutil.which
    os_values: dict[str, str] = {}
    for line in read_text(Path("/etc/os-release")).splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key in OS_RELEASE_KEYS:
            os_values[key] = value.strip().strip('"').strip("'")
    try:
        kernel = os.uname().release
        architecture = os.uname().machine
    except OSError:
        kernel = "unavailable"
        architecture = "unavailable"

    report: dict[str, Any] = {
        "os": {
            "distribution": os_values,
            "kernel": kernel,
            "architecture": architecture,
            "effective_uid": os.geteuid(),
        },
        "sections": {},
        "security": {
            "mode": "read-only",
            "redaction": "serial numbers, UUIDs, asset/service tags and MAC addresses are redacted",
            "command_policy": "fixed allowlist; no shell; no caller-supplied arguments",
        },
    }

    for name, arguments, limit in SYSTEM_INVENTORY_COMMANDS:
        executable = find_executable(arguments[0])
        if not executable:
            report["sections"][name] = {
                "status": "not-installed",
                "output": f"{arguments[0]} is not installed.",
            }
            continue
        command = [executable, *arguments[1:]]
        try:
            completed = runner(
                command,
                text=True,
                capture_output=True,
                timeout=25,
                check=False,
                shell=False,
                env={**os.environ, "LC_ALL": "C"},
            )
            output = (completed.stdout or "")
            if completed.returncode != 0 and completed.stderr:
                output = (output + "\\n" + completed.stderr).strip()
            report["sections"][name] = {
                "status": "ok" if completed.returncode == 0 else "error",
                "returncode": int(completed.returncode),
                "output": _redact_inventory_output(output, limit),
            }
        except subprocess.TimeoutExpired:
            report["sections"][name] = {
                "status": "timeout",
                "output": f"{arguments[0]} exceeded its 25-second timeout.",
            }
        except OSError as exc:
            report["sections"][name] = {
                "status": "error",
                "output": str(exc)[:1000],
            }
    return report


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def read_int(path: Path) -> int | None:
    raw = read_text(path)
    if not raw:
        return None
    match = re.fullmatch(r"[+-]?\d+", raw)
    return int(raw) if match else None


def read_int_auto(path: Path) -> int | None:
    """Parse decimal or 0x-prefixed integers from documented sysfs attributes."""
    raw = read_text(path)
    if not raw:
        return None
    try:
        return int(raw, 0)
    except ValueError:
        return None


def read_frequency_group(freq_dir: Path, driver: str = "xe") -> dict[str, Any]:
    """Read the documented Xe GT frequency directory without changing it."""
    values = {
        "minimum_mhz": read_int(freq_dir / "min_freq"),
        "maximum_mhz": read_int(freq_dir / "max_freq"),
        "actual_mhz": read_int(freq_dir / "act_freq"),
        "requested_mhz": read_int(freq_dir / "cur_freq"),
        "minimum_cap_mhz": read_int(freq_dir / "rpn_freq"),
        "efficient_mhz": read_int(freq_dir / "rpe_freq"),
        "maximum_cap_mhz": read_int(freq_dir / "rp0_freq"),
    }
    reasons = read_text(freq_dir / "throttle" / "reasons", "not exposed")
    values.update({
        "id": f"{freq_dir.parent.parent.name}/{freq_dir.parent.name}",
        "path": str(freq_dir),
        "driver": driver,
        "throttle_reasons": reasons or "not exposed",
        "write_supported": (
            driver == "xe" and freq_dir.name == "freq0"
            and values["minimum_mhz"] is not None
            and values["maximum_mhz"] is not None
            and values["minimum_cap_mhz"] is not None
            and values["maximum_cap_mhz"] is not None
        ),
    })
    return values


def read_i915_legacy_frequency(card_path: Path) -> dict[str, Any]:
    """Read i915 frequency/RC6 telemetry and detect explicitly writable controls.

    Kernel versions expose different subsets of these attributes. Frequency
    mutation is enabled only when the running kernel exposes writable min/max
    sysfs files and valid RPn/RP0 bounds; missing values are never inferred.
    """
    names = {
        "minimum_mhz": "gt_min_freq_mhz",
        "maximum_mhz": "gt_max_freq_mhz",
        "minimum_cap_mhz": "gt_RPn_freq_mhz",
        "efficient_mhz": "gt_RPe_freq_mhz",
        "maximum_cap_mhz": "gt_RP0_freq_mhz",
        "boost_mhz": "gt_boost_freq_mhz",
    }
    result: dict[str, Any] = {
        key: read_int(card_path / filename) for key, filename in names.items()
    }
    gt_path = card_path / "gt" / "gt0"
    requested = read_int(gt_path / "rps_cur_freq_mhz")
    actual = read_int(gt_path / "rps_act_freq_mhz")
    rc6 = read_int(gt_path / "rc6_residency_ms")
    rc6_enabled = read_int_auto(card_path / "gt_rc6_enable")
    result["requested_mhz"] = requested if requested is not None else read_int(card_path / "gt_cur_freq_mhz")
    result["actual_mhz"] = actual if actual is not None else read_int(card_path / "gt_act_freq_mhz")
    if result["actual_mhz"] is None:
        result["actual_mhz"] = result["requested_mhz"]
    if rc6 is None:
        rc6 = read_int(card_path / "power" / "rc6_residency_ms")
    result["rc6_residency_ms"] = rc6
    import stat

    minimum_path = card_path / "gt_min_freq_mhz"
    maximum_path = card_path / "gt_max_freq_mhz"
    boost_path = card_path / "gt_boost_freq_mhz"

    def sysfs_writable(path: Path) -> bool:
        try:
            return path.is_file() and bool(
                path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)
            )
        except OSError:
            return False

    caps_present = (
        result["minimum_cap_mhz"] is not None
        and result["maximum_cap_mhz"] is not None
        and result["maximum_cap_mhz"] > result["minimum_cap_mhz"]
    )
    current_present = result["minimum_mhz"] is not None and result["maximum_mhz"] is not None
    writable_pair = sysfs_writable(minimum_path) and sysfs_writable(maximum_path)
    boost_writable = sysfs_writable(boost_path) and result["boost_mhz"] is not None

    defaults = card_path / "gt" / "gt0" / "defaults"
    default_minimum = read_int(defaults / "rps_min_freq_mhz")
    default_maximum = read_int(defaults / "rps_max_freq_mhz")
    if default_minimum is None:
        default_minimum = result["minimum_cap_mhz"]
    if default_maximum is None:
        default_maximum = result["maximum_cap_mhz"]

    result.update({
        "id": "i915 GT",
        "path": str(card_path),
        "driver": "i915",
        "throttle_reasons": "not exposed through this interface",
        "default_minimum_mhz": default_minimum,
        "default_maximum_mhz": default_maximum,
        "boost_write_supported": boost_writable,
        "rc6_enabled": rc6_enabled,
        "rc6_write_supported": (
            rc6_enabled is not None and sysfs_writable(card_path / "gt_rc6_enable")
        ),
        "write_supported": bool(caps_present and current_present and writable_pair),
    })
    return result


def _device_driver(device_path: Path) -> str:
    driver_link = device_path / "driver"
    try:
        if not driver_link.exists() and not driver_link.is_symlink():
            return "unbound"
        return driver_link.resolve(strict=False).name
    except OSError:
        return "unbound"


def discover_devices(drm_root: Path = DRM_ROOT) -> list[dict[str, Any]]:
    """Find Intel DRM cards by PCI vendor ID, not by card-number assumptions."""
    devices: list[dict[str, Any]] = []
    try:
        cards = sorted(
            (
                entry for entry in drm_root.iterdir()
                if re.fullmatch(r"card[0-9]+", entry.name)
            ),
            key=lambda entry: entry.name,
        )
    except OSError:
        return devices

    for card in cards:
        device_link = card / "device"
        try:
            device_path = device_link.resolve(strict=True)
        except OSError:
            continue
        if read_text(device_path / "vendor").lower() != INTEL_VENDOR:
            continue

        driver = _device_driver(device_path)
        pci_address = device_path.name if re.fullmatch(
            r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", device_path.name
        ) else ""
        frequency_groups: list[dict[str, Any]] = []
        for freq_dir in sorted(device_path.glob("tile[0-9]*/gt[0-9]*/freq0")):
            if freq_dir.is_dir():
                frequency_groups.append(read_frequency_group(freq_dir, driver=driver))

        legacy_frequency: dict[str, Any] | None = None
        if driver == "i915":
            legacy_frequency = read_i915_legacy_frequency(card)

        runtime_power_dir = device_path / "power"
        runtime_power = {
            "status": read_text(runtime_power_dir / "runtime_status", "not exposed"),
            "control": read_text(runtime_power_dir / "control", "not exposed"),
            "active_time_ms": read_int(runtime_power_dir / "runtime_active_time"),
            "suspended_time_ms": read_int(runtime_power_dir / "runtime_suspended_time"),
        }
        module_version = ""
        if driver in {"i915", "xe"}:
            version_file = Path("/sys/module") / driver / "version"
            module_version = read_text(version_file)
        devices.append({
            "card": card.name,
            "pci_address": pci_address or device_path.name,
            "vendor_id": INTEL_VENDOR,
            "device_id": read_text(device_path / "device", "unknown"),
            "driver": driver,
            "device_path": str(device_path),
            "module_version": module_version or "not reported",
            "runtime_power": runtime_power,
            "frequency_groups": frequency_groups,
            "legacy_frequency": legacy_frequency,
            "module_parameters": read_module_parameters(driver),
        })
    return devices


def _parse_metric(raw: str) -> float | None:
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]*)\s*", raw)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2)
    if unit == "ns":
        return value / 1_000_000.0
    if unit == "us":
        return value / 1_000.0
    if unit == "ms":
        return value
    if unit == "s":
        return value * 1000.0
    if unit == "KiB":
        return value / 1024.0
    if unit == "MiB":
        return value
    if unit == "GiB":
        return value * 1024.0
    if unit in {"", "B"}:
        return value / (1024.0 * 1024.0)
    return None


def parse_fdinfo(content: str) -> dict[str, Any]:
    """Parse documented DRM fdinfo engine and memory counters."""
    fields: dict[str, str] = {}
    for line in content.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    engines: dict[str, float] = {}
    memory: dict[str, float] = {}
    for key, value in fields.items():
        if key.startswith("drm-engine-"):
            metric = _parse_metric(value)
            if metric is not None:
                engines[key.removeprefix("drm-engine-")] = metric
        elif key.startswith(("drm-resident-", "drm-total-", "drm-active-", "drm-shared-")):
            metric = _parse_metric(value)
            if metric is not None:
                memory[key.removeprefix("drm-")] = metric
    return {
        "driver": fields.get("drm-driver", ""),
        "pci_address": fields.get("drm-pdev", ""),
        "client_id": fields.get("drm-client-id", ""),
        "client_name": fields.get("drm-client-name", ""),
        "engines_ms": engines,
        "memory_mib": memory,
    }


def collect_clients(
    proc_root: Path = PROC_ROOT,
    driver: str | None = None,
    pci_address: str | None = None,
    limit: int = 24,
) -> list[dict[str, Any]]:
    """Read per-DRM-client counters from /proc/*/fdinfo without elevated access."""
    clients: list[dict[str, Any]] = []
    try:
        process_dirs = sorted(
            (entry for entry in proc_root.iterdir() if entry.name.isdigit()),
            key=lambda entry: int(entry.name),
        )
    except OSError:
        return clients

    for process_dir in process_dirs:
        if len(clients) >= limit:
            break
        pid = process_dir.name
        process_name = read_text(process_dir / "comm", "unknown")[:80]
        try:
            fdinfo_paths = sorted((process_dir / "fdinfo").glob("*"))
        except OSError:
            continue
        for fdinfo_path in fdinfo_paths:
            if len(clients) >= limit:
                break
            info = parse_fdinfo(read_text(fdinfo_path))
            if not info["driver"]:
                continue
            if driver and info["driver"] != driver:
                continue
            if pci_address and info["pci_address"] and info["pci_address"] != pci_address:
                continue
            clients.append({
                "pid": int(pid),
                "process": process_name,
                "fd": fdinfo_path.name,
                **info,
            })
    clients.sort(
        key=lambda item: sum(item["engines_ms"].values()),
        reverse=True,
    )
    return clients


def collect_temperatures(hwmon_root: Path = HWMON_ROOT) -> list[dict[str, Any]]:
    """Read temperature sensors whose hwmon name identifies an Intel GPU."""
    sensors: list[dict[str, Any]] = []
    try:
        hwmons = sorted(hwmon_root.glob("hwmon*"))
    except OSError:
        return sensors
    for hwmon in hwmons:
        name = read_text(hwmon / "name").lower()
        if name not in {"i915", "xe", "intel_gpu", "gpu"} and "gpu" not in name:
            continue
        for input_path in sorted(hwmon.glob("temp*_input")):
            value = read_int(input_path)
            if value is None:
                continue
            label = read_text(
                hwmon / input_path.name.replace("_input", "_label"),
                input_path.name.removesuffix("_input"),
            )
            sensors.append({
                "name": name,
                "label": label,
                "celsius": round(value / 1000.0, 1),
            })
    return sensors




def collect_power(hwmon_root: Path = HWMON_ROOT) -> list[dict[str, Any]]:
    """Read GPU hwmon power/energy channels where the driver exports them."""
    readings: list[dict[str, Any]] = []
    try:
        hwmons = sorted(hwmon_root.glob("hwmon*"))
    except OSError:
        return readings
    for hwmon in hwmons:
        name = read_text(hwmon / "name").lower()
        if name not in {"i915", "xe", "intel_gpu", "gpu"} and "gpu" not in name:
            continue
        for input_path in sorted(hwmon.glob("power*_input")):
            value = read_int(input_path)
            if value is None:
                continue
            label = read_text(
                hwmon / input_path.name.replace("_input", "_label"),
                input_path.name.removesuffix("_input"),
            )
            readings.append({
                "name": name, "label": label,
                "watts": round(value / 1_000_000.0, 3),
            })
        for input_path in sorted(hwmon.glob("energy*_input")):
            value = read_int(input_path)
            if value is None:
                continue
            label = read_text(
                hwmon / input_path.name.replace("_input", "_label"),
                input_path.name.removesuffix("_input"),
            )
            readings.append({
                "name": name, "label": label,
                "joules": round(value / 1_000_000.0, 3),
            })
    return readings

def collect_backlights(backlight_root: Path = Path("/sys/class/backlight")) -> list[dict[str, Any]]:
    """Read kernel backlight devices; this is physical panel brightness, not gamma."""
    devices: list[dict[str, Any]] = []
    try:
        entries = sorted(backlight_root.iterdir())
    except OSError:
        return devices
    for entry in entries:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", entry.name):
            continue
        maximum = read_int(entry / "max_brightness")
        brightness = read_int(entry / "brightness")
        if maximum is None or brightness is None or maximum <= 0:
            continue
        devices.append({
            "name": entry.name,
            "type": read_text(entry / "type", "unknown"),
            "brightness": brightness,
            "actual_brightness": read_int(entry / "actual_brightness"),
            "maximum": maximum,
            "percent": round(brightness * 100.0 / maximum, 1),
            "path": str(entry),
        })
    return devices


def apply_backlight(device: str, value: int,
                    backlight_root: Path = Path("/sys/class/backlight")) -> dict[str, int]:
    """Write only a named existing kernel backlight device, clamped to its range."""
    if (
        not isinstance(device, str)
        or device in {".", ".."}
        or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", device)
    ):
        raise ValueError("Invalid backlight device name.")
    entry = Path(backlight_root) / device
    maximum = read_int(entry / "max_brightness")
    current = read_int(entry / "brightness")
    if maximum is None or current is None or maximum <= 0:
        raise ValueError("The selected kernel backlight device is not available.")
    if value < 0 or value > maximum:
        raise ValueError(f"Brightness must be between 0 and {maximum}.")
    brightness_path = entry / "brightness"

    def restore_previous() -> None:
        _write_int(brightness_path, current)
        restored = read_int(brightness_path)
        if restored != current:
            raise OSError("The previous panel brightness could not be verified after rollback.")

    try:
        _write_int(brightness_path, int(value))
    except OSError as write_error:
        try:
            restore_previous()
        except OSError as rollback_error:
            raise OSError(
                f"Panel brightness write failed and rollback also failed: {rollback_error}"
            ) from write_error
        raise

    actual = read_int(brightness_path)
    if actual != value:
        try:
            restore_previous()
        except OSError as rollback_error:
            raise OSError(
                f"The kernel rejected the requested panel brightness and rollback failed: {rollback_error}"
            )
        raise OSError(
            "The kernel did not accept the requested panel brightness; previous value was restored."
        )
    return {"brightness": actual, "maximum": maximum}



RESTORE_PROFILE_NAME = "hardware-settings.json"
RESTORE_USERNAME_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
PCI_ADDRESS_RE = re.compile(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]")
BACKLIGHT_DEVICE_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")
XE_GT_ID_RE = re.compile(r"tile[0-9]{1,2}/gt[0-9]{1,2}")
MAX_RESTORE_PROFILE_BYTES = 65536


def _read_user_restore_profile(username: str) -> tuple[int, dict[str, Any]]:
    """Read a strictly user-owned restore document without following symlinks.

    The system service runs as root, so every path and owner check is explicit.
    The profile can request only fixed, bounded sysfs controls implemented below.
    """
    if not isinstance(username, str) or not RESTORE_USERNAME_RE.fullmatch(username):
        raise ValueError("Invalid desktop account name for hardware restore.")
    try:
        account = pwd.getpwnam(username)
    except KeyError as exc:
        raise ValueError(f"Desktop account {username!r} no longer exists.") from exc

    home = Path(account.pw_dir)
    if not home.is_absolute() or home == Path("/"):
        raise ValueError("The desktop account has an unsafe home directory.")
    config_dir = home / ".config" / "flash-intel-color"
    profile_path = config_dir / RESTORE_PROFILE_NAME
    try:
        home_info = home.lstat()
        config_parent = (home / ".config").lstat()
        config_info = config_dir.lstat()
        profile_info = profile_path.lstat()
    except OSError as exc:
        raise FileNotFoundError("No saved FLASH hardware restore profile was found.") from exc
    if (
        stat.S_ISLNK(home_info.st_mode)
        or stat.S_ISLNK(config_parent.st_mode)
        or stat.S_ISLNK(config_info.st_mode)
        or stat.S_ISLNK(profile_info.st_mode)
    ):
        raise PermissionError("The FLASH restore path contains a symbolic link; refusing privileged access.")
    if not stat.S_ISDIR(config_parent.st_mode) or not stat.S_ISDIR(config_info.st_mode):
        raise PermissionError("The FLASH restore configuration path is not a directory.")
    if home_info.st_uid != account.pw_uid or config_parent.st_uid != account.pw_uid or config_info.st_uid != account.pw_uid:
        raise PermissionError("The FLASH restore directories are not owned by the selected desktop account.")
    if (
        home_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
        or config_parent.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
        or config_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
    ):
        raise PermissionError("The FLASH restore directories are group/world writable.")
    if not stat.S_ISREG(profile_info.st_mode) or profile_info.st_uid != account.pw_uid:
        raise PermissionError("The FLASH hardware restore profile is not a regular file owned by the desktop account.")
    if profile_info.st_mode & 0o077 or profile_info.st_size > MAX_RESTORE_PROFILE_BYTES:
        raise PermissionError("The FLASH hardware restore profile must be private and at most 64 KiB.")
    descriptor = os.open(profile_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_uid != account.pw_uid
            or opened.st_ino != profile_info.st_ino
            or opened.st_size > MAX_RESTORE_PROFILE_BYTES
        ):
            raise PermissionError("The FLASH hardware restore profile changed during secure open.")
        raw_text = stream.read(MAX_RESTORE_PROFILE_BYTES + 1)
    if len(raw_text.encode("utf-8")) > MAX_RESTORE_PROFILE_BYTES:
        raise ValueError("The FLASH hardware restore profile is too large.")
    raw = json.loads(raw_text)
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise ValueError("The FLASH hardware restore profile has an unsupported format version.")
    if set(raw) - {"version", "intel_frequencies", "backlights", "updated_at"}:
        raise ValueError("The FLASH hardware restore profile contains unknown top-level fields.")

    frequencies = raw.get("intel_frequencies", [])
    backlights = raw.get("backlights", {})
    if not isinstance(frequencies, list) or len(frequencies) > 16:
        raise ValueError("The saved Intel frequency profile list is invalid.")
    if not isinstance(backlights, dict) or len(backlights) > 16:
        raise ValueError("The saved panel backlight profile is invalid.")

    validated_frequencies: list[dict[str, Any]] = []
    seen_pci: set[str] = set()
    for item in frequencies:
        if not isinstance(item, dict):
            raise ValueError("A saved Intel frequency entry is not an object.")
        pci_address = item.get("pci_address")
        driver = item.get("driver")
        if not isinstance(pci_address, str) or not PCI_ADDRESS_RE.fullmatch(pci_address):
            raise ValueError("A saved Intel frequency entry has an invalid PCI address.")
        if pci_address in seen_pci:
            raise ValueError("The saved Intel frequency profile contains duplicate PCI devices.")
        seen_pci.add(pci_address)
        if driver not in {"i915", "xe"}:
            raise ValueError("A saved Intel frequency entry has an unsupported driver.")
        if driver == "i915":
            if set(item) - {"pci_address", "driver", "minimum_mhz", "maximum_mhz", "boost_mhz"}:
                raise ValueError("The saved i915 frequency entry contains unsupported fields.")
            minimum = item.get("minimum_mhz")
            maximum = item.get("maximum_mhz")
            boost = item.get("boost_mhz")
            if (
                isinstance(minimum, bool) or not isinstance(minimum, int)
                or isinstance(maximum, bool) or not isinstance(maximum, int)
                or minimum < 0 or maximum <= minimum or maximum > 10000
            ):
                raise ValueError("The saved i915 frequency limits are invalid.")
            if boost is not None and (
                isinstance(boost, bool) or not isinstance(boost, int)
                or boost < minimum or boost > maximum
            ):
                raise ValueError("The saved i915 boost frequency is invalid.")
            validated_frequencies.append({
                "pci_address": pci_address, "driver": driver,
                "minimum_mhz": minimum, "maximum_mhz": maximum,
                "boost_mhz": boost,
            })
        else:
            if set(item) - {"pci_address", "driver", "groups"}:
                raise ValueError("The saved Xe frequency entry contains unsupported fields.")
            groups = item.get("groups")
            if not isinstance(groups, dict) or not groups or len(groups) > 32:
                raise ValueError("The saved Xe frequency groups are invalid.")
            validated_groups: dict[str, dict[str, int]] = {}
            for group_id, limits in groups.items():
                if not isinstance(group_id, str) or not XE_GT_ID_RE.fullmatch(group_id):
                    raise ValueError("A saved Xe GT identifier is invalid.")
                if not isinstance(limits, dict) or set(limits) != {"minimum_mhz", "maximum_mhz"}:
                    raise ValueError("A saved Xe GT frequency limit entry is invalid.")
                minimum, maximum = limits["minimum_mhz"], limits["maximum_mhz"]
                if (
                    isinstance(minimum, bool) or not isinstance(minimum, int)
                    or isinstance(maximum, bool) or not isinstance(maximum, int)
                    or minimum < 0 or maximum <= minimum or maximum > 10000
                ):
                    raise ValueError("A saved Xe GT frequency range is invalid.")
                validated_groups[group_id] = {
                    "minimum_mhz": minimum, "maximum_mhz": maximum,
                }
            validated_frequencies.append({
                "pci_address": pci_address, "driver": driver,
                "groups": validated_groups,
            })

    validated_backlights: dict[str, int] = {}
    for device, value in backlights.items():
        if not isinstance(device, str) or not BACKLIGHT_DEVICE_RE.fullmatch(device):
            raise ValueError("A saved backlight device name is invalid.")
        if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 100000:
            raise ValueError("A saved backlight value is invalid.")
        validated_backlights[device] = value

    return account.pw_uid, {
        "version": 1,
        "intel_frequencies": validated_frequencies,
        "backlights": validated_backlights,
    }


def restore_user_hardware_profiles(
    username: str,
    *,
    drm_root: Path = DRM_ROOT,
    backlight_root: Path = Path("/sys/class/backlight"),
    sleeper: Any = time.sleep,
    attempts: int = 20,
    retry_interval: float = 1.0,
) -> dict[str, Any]:
    """Restore explicitly saved Intel GT frequency requests and panel brightness.

    This is designed for a root-owned systemd oneshot that runs after modules and
    udev. Devices are matched by PCI BDF, never by a remembered card0/card1 index.
    Every write goes through the same bounded, documented sysfs APIs as the UI.
    """
    if isinstance(attempts, bool) or not isinstance(attempts, int) or not 1 <= attempts <= 60:
        raise ValueError("Hardware restore attempts must be between 1 and 60.")
    if not isinstance(retry_interval, (int, float)) or not 0 <= retry_interval <= 10:
        raise ValueError("Hardware restore retry interval is outside the safe range.")
    try:
        _uid, profile = _read_user_restore_profile(username)
    except FileNotFoundError:
        return {"user": username, "status": "no-saved-hardware-settings", "results": []}
    frequency_profiles = profile["intel_frequencies"]
    backlight_profiles = profile["backlights"]
    if not frequency_profiles and not backlight_profiles:
        return {"user": username, "status": "no-saved-hardware-settings", "results": []}

    devices: list[dict[str, Any]] = []
    backlight_names: set[str] = set()
    for attempt in range(attempts):
        devices = discover_devices(Path(drm_root))
        try:
            backlight_names = {
                entry.name for entry in Path(backlight_root).iterdir()
                if BACKLIGHT_DEVICE_RE.fullmatch(entry.name)
            }
        except OSError:
            backlight_names = set()
        by_pci_now = {str(item.get("pci_address", "")).lower(): item for item in devices}
        all_gpus_ready = True
        for saved in frequency_profiles:
            current_device = by_pci_now.get(str(saved["pci_address"]).lower())
            if current_device is None:
                all_gpus_ready = False
                break
            active_driver = str(current_device.get("driver", "unbound"))
            if active_driver == "unbound":
                all_gpus_ready = False
                break
            if active_driver != saved["driver"]:
                # A different bound driver is a final mismatch, not a reason to
                # wait indefinitely for a driver that is not configured.
                continue
            if saved["driver"] == "i915":
                frequency = current_device.get("legacy_frequency") or {}
                if not frequency.get("write_supported"):
                    all_gpus_ready = False
                    break
            else:
                available_groups = {
                    str(group.get("id")): group
                    for group in current_device.get("frequency_groups", [])
                    if isinstance(group, dict)
                }
                if any(
                    group_id not in available_groups
                    or not available_groups[group_id].get("write_supported")
                    for group_id in saved["groups"]
                ):
                    all_gpus_ready = False
                    break
        all_backlights_ready = all(
            device in backlight_names
            and read_int(Path(backlight_root) / device / "brightness") is not None
            and read_int(Path(backlight_root) / device / "max_brightness") is not None
            for device in backlight_profiles
        )
        if all_gpus_ready and all_backlights_ready:
            break
        if attempt + 1 < attempts:
            sleeper(float(retry_interval))

    by_pci = {str(item.get("pci_address", "")).lower(): item for item in devices}
    results: list[dict[str, Any]] = []
    for saved in frequency_profiles:
        pci_address = str(saved["pci_address"])
        device = by_pci.get(pci_address.lower())
        if device is None:
            results.append({
                "pci_address": pci_address, "status": "device-not-present",
                "detail": "The saved Intel GPU was not detected before the bounded startup retry expired.",
            })
            continue
        if device.get("driver") != saved["driver"]:
            results.append({
                "pci_address": pci_address, "status": "driver-mismatch",
                "detail": f"Saved driver {saved['driver']} but active driver is {device.get('driver')}.",
            })
            continue
        try:
            if saved["driver"] == "i915":
                frequency = device.get("legacy_frequency") or {}
                if not frequency.get("write_supported"):
                    raise ValueError("The active i915 driver does not currently expose writable min/max controls.")
                saved_boost = saved.get("boost_mhz")
                apply_boost = saved_boost if frequency.get("boost_write_supported") else None
                result = apply_i915_frequency_limits(
                    Path(drm_root) / str(device["card"]),
                    saved["minimum_mhz"], saved["maximum_mhz"],
                    boost=apply_boost,
                )
                restored_entry: dict[str, Any] = {
                    "pci_address": pci_address, "driver": "i915",
                    "status": "restored", "frequency": result,
                }
                if saved_boost is not None and apply_boost is None:
                    restored_entry["warnings"] = [
                        "The saved optional boost value was not applied because the current i915 kernel does not expose a writable boost attribute."
                    ]
                results.append(restored_entry)
            else:
                available_groups = {
                    str(group.get("id")): group
                    for group in device.get("frequency_groups", [])
                    if isinstance(group, dict)
                }
                for group_id, limits in saved["groups"].items():
                    group = available_groups.get(group_id)
                    if group is None:
                        results.append({
                            "pci_address": pci_address, "driver": "xe",
                            "group": group_id, "status": "gt-not-present",
                        })
                        continue
                    if not group.get("write_supported"):
                        results.append({
                            "pci_address": pci_address, "driver": "xe",
                            "group": group_id, "status": "interface-read-only",
                        })
                        continue
                    result = apply_frequency_limits(
                        Path(str(group["path"])),
                        limits["minimum_mhz"], limits["maximum_mhz"],
                    )
                    results.append({
                        "pci_address": pci_address, "driver": "xe",
                        "group": group_id, "status": "restored",
                        "frequency": result,
                    })
        except (OSError, ValueError, KeyError, TypeError) as exc:
            results.append({
                "pci_address": pci_address, "driver": saved["driver"],
                "status": "restore-failed", "detail": str(exc)[:1000],
            })

    for device, value in backlight_profiles.items():
        try:
            result = apply_backlight(device, value, Path(backlight_root))
            results.append({
                "backlight": device, "status": "restored", "brightness": result,
            })
        except (OSError, ValueError) as exc:
            results.append({
                "backlight": device, "status": "restore-failed",
                "detail": str(exc)[:1000],
            })

    failures = [
        item for item in results
        if item["status"] not in {"restored"}
    ]
    return {
        "user": username,
        "status": "restored" if not failures else "partial",
        "results": results,
    }


def read_module_parameters(driver: str) -> dict[str, str]:
    """Read a small allowlist of Intel driver parameters; never write parameters."""
    if driver not in {"i915", "xe"}:
        return {}
    parameter_dir = Path("/sys/module") / driver / "parameters"
    allowed = ("enable_guc", "enable_fbc", "enable_psr", "enable_dc", "force_probe")
    return {
        name: read_text(parameter_dir / name)
        for name in allowed
        if (parameter_dir / name).is_file()
    }

def collect_snapshot(
    drm_root: Path = DRM_ROOT,
    proc_root: Path = PROC_ROOT,
    hwmon_root: Path = HWMON_ROOT,
) -> dict[str, Any]:
    devices = discover_devices(drm_root)
    primary = devices[0] if devices else None
    driver = primary["driver"] if primary else None
    pci_address = primary["pci_address"] if primary else None
    paranoid = read_text(Path("/proc/sys/kernel/perf_event_paranoid"), "unknown")
    return {
        "kernel": os.uname().release,
        "devices": devices,
        "temperatures": collect_temperatures(hwmon_root),
        "power": collect_power(hwmon_root),
        "backlights": collect_backlights(),
        "clients": collect_clients(proc_root, driver, pci_address),
        "tools": {
            "intel_gpu_top": shutil.which("intel_gpu_top") or "",
            "modetest": shutil.which("modetest") or "",
            "perf_event_paranoid": paranoid,
        },
    }



def resolve_intel_pci_device_path(
    pci_address: str,
    pci_root: Path = Path("/sys/bus/pci/devices"),
) -> Path:
    """Resolve a real Intel PCI device currently bound to i915 or Xe."""
    if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\\.[0-7]", pci_address):
        raise ValueError("Invalid Intel PCI address.")
    device = Path(pci_root) / pci_address.lower()
    try:
        resolved = device.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The Intel PCI device is not present.") from exc
    if read_text(resolved / "vendor").lower() != INTEL_VENDOR:
        raise ValueError("The selected PCI device is not Intel.")
    if _device_driver(resolved) not in {"i915", "xe"}:
        raise ValueError("The Intel GPU is not bound to a supported i915/Xe driver.")
    return resolved


def apply_runtime_power_control(
    pci_address: str,
    mode: str,
    *,
    pci_root: Path = Path("/sys/bus/pci/devices"),
) -> dict[str, str]:
    """Set documented PCI runtime PM for one verified Intel GPU."""
    if mode not in {"on", "auto"}:
        raise ValueError("Runtime power mode must be 'on' or 'auto'.")
    device = resolve_intel_pci_device_path(pci_address, pci_root=pci_root)
    control = device / "power" / "control"
    if not control.is_file():
        raise ValueError("The Intel device does not expose power/control.")
    previous = read_text(control)
    if previous not in {"on", "auto"}:
        raise ValueError("The Intel device returned an unknown power/control value.")
    if previous != mode:
        with control.open("w", encoding="ascii") as stream:
            stream.write(mode + "\\n")
    actual = read_text(control)
    if actual != mode:
        raise OSError(f"The kernel did not retain power/control={mode!r}.")
    return {"previous": previous, "current": actual}


def apply_i915_rc6_enabled(card_path: Path, enabled: int) -> dict[str, int]:
    """Set documented i915 GT RC6 sysfs control using only its 0..7 bitmask."""
    import stat

    card_path = Path(card_path)
    if not re.fullmatch(r"card[0-9]+", card_path.name):
        raise ValueError("i915 RC6 writes require a named DRM card directory.")
    device_link = card_path / "device"
    try:
        device = device_link.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The i915 card is no longer connected to a PCI device.") from exc
    if read_text(device / "vendor").lower() != INTEL_VENDOR or _device_driver(device) != "i915":
        raise ValueError("RC6 control is restricted to an Intel device bound to i915.")
    if isinstance(enabled, bool) or not isinstance(enabled, int) or not 0 <= enabled <= 7:
        raise ValueError("i915 RC6 must be an integer bitmask from 0 to 7.")
    attribute = card_path / "gt_rc6_enable"
    if not attribute.is_file():
        raise ValueError("The active i915 driver does not expose gt_rc6_enable.")
    try:
        mode = attribute.stat().st_mode
    except OSError as exc:
        raise ValueError("The i915 RC6 control is unavailable.") from exc
    if not mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError("The i915 driver marks gt_rc6_enable as read-only.")
    previous = read_int_auto(attribute)
    if previous is None:
        raise ValueError("The i915 driver returned an invalid gt_rc6_enable value.")
    if previous != enabled:
        with attribute.open("w", encoding="ascii") as stream:
            stream.write(f"{enabled}\\n")
    actual = read_int_auto(attribute)
    if actual != enabled:
        raise OSError("The kernel did not retain the requested i915 RC6 bitmask.")
    return {"previous": previous, "current": actual}


def _write_int(path: Path, value: int) -> None:
    with path.open("w", encoding="ascii") as stream:
        stream.write(f"{value}\n")


def _write_pair_safely(freq_dir: Path, minimum: int, maximum: int) -> None:
    min_path = freq_dir / "min_freq"
    max_path = freq_dir / "max_freq"
    old_min = read_int(min_path)
    old_max = read_int(max_path)
    if old_min is None or old_max is None:
        raise ValueError("The kernel did not provide both current Xe frequency limits.")

    if minimum > old_max:
        operations = ((max_path, maximum), (min_path, minimum))
    elif maximum < old_min:
        operations = ((min_path, minimum), (max_path, maximum))
    else:
        operations = ((min_path, minimum), (max_path, maximum))

    try:
        for path, value in operations:
            _write_int(path, value)
    except OSError:
        # Best-effort restore of the original valid range if the second write fails.
        try:
            current_min = read_int(min_path)
            current_max = read_int(max_path)
            if current_min is not None and current_max is not None and old_min > current_max:
                _write_int(max_path, old_max)
                _write_int(min_path, old_min)
            elif current_min is not None and current_max is not None and old_max < current_min:
                _write_int(min_path, old_min)
                _write_int(max_path, old_max)
            else:
                _write_int(min_path, old_min)
                _write_int(max_path, old_max)
        except OSError:
            pass
        raise


def apply_frequency_limits(freq_dir: Path, minimum: int, maximum: int) -> dict[str, int]:
    """Apply validated Xe min/max requests to a discovered freq0 sysfs directory."""
    freq_dir = Path(freq_dir)
    if freq_dir.name != "freq0" or not freq_dir.is_dir():
        raise ValueError("Frequency writes are restricted to a discovered Xe freq0 directory.")
    required = ("min_freq", "max_freq", "rpn_freq", "rp0_freq")
    if any(not (freq_dir / item).is_file() for item in required):
        raise ValueError("This device does not expose the complete documented Xe frequency API.")

    low = read_int(freq_dir / "rpn_freq")
    high = read_int(freq_dir / "rp0_freq")
    if low is None or high is None or high <= low:
        raise ValueError("The kernel did not provide a valid supported frequency range.")
    if minimum < low or maximum > high or minimum > maximum:
        raise ValueError(
            f"Choose a minimum/maximum within {low}–{high} MHz, with minimum below maximum."
        )

    old_min = read_int(freq_dir / "min_freq")
    old_max = read_int(freq_dir / "max_freq")
    if old_min is None or old_max is None:
        raise ValueError("The kernel did not provide the previous frequency limits.")

    _write_pair_safely(freq_dir, int(minimum), int(maximum))
    actual_min = read_int(freq_dir / "min_freq")
    actual_max = read_int(freq_dir / "max_freq")
    if actual_min != minimum or actual_max != maximum:
        try:
            _write_pair_safely(freq_dir, old_min, old_max)
        except OSError as rollback_error:
            raise OSError(
                "The kernel rejected the requested limits and restoring the previous limits failed: "
                f"{rollback_error}"
            )
        raise OSError(
            "The kernel did not accept the requested frequency limits; previous limits were restored."
        )
    return {"minimum_mhz": actual_min, "maximum_mhz": actual_max}




def resolve_i915_card_path(
    card: str, drm_root: Path = DRM_ROOT
) -> Path:
    """Resolve a DRM card only when it is bound to an Intel i915 device."""
    if not re.fullmatch(r"card[0-9]+", str(card)):
        raise ValueError("Invalid DRM card identifier.")
    card_path = Path(drm_root) / str(card)
    try:
        device_path = (card_path / "device").resolve(strict=True)
    except OSError as exc:
        raise ValueError("The selected DRM card is not connected to a PCI device.") from exc
    if read_text(device_path / "vendor").lower() != INTEL_VENDOR:
        raise ValueError("The selected DRM card is not an Intel GPU.")
    if _device_driver(device_path) != "i915":
        raise ValueError("The selected Intel GPU is not bound to the i915 driver.")
    return card_path


def _write_i915_frequency_pair(
    minimum_path: Path, maximum_path: Path, minimum: int, maximum: int
) -> tuple[int, int]:
    old_minimum = read_int(minimum_path)
    old_maximum = read_int(maximum_path)
    if old_minimum is None or old_maximum is None:
        raise ValueError("The i915 driver did not expose both previous frequency limits.")
    if minimum > old_maximum:
        operations = ((maximum_path, maximum), (minimum_path, minimum))
    elif maximum < old_minimum:
        operations = ((minimum_path, minimum), (maximum_path, maximum))
    else:
        operations = ((minimum_path, minimum), (maximum_path, maximum))
    try:
        for path, value in operations:
            _write_int(path, value)
    except OSError:
        try:
            current_minimum = read_int(minimum_path)
            current_maximum = read_int(maximum_path)
            if current_minimum is not None and current_maximum is not None and old_minimum > current_maximum:
                _write_int(maximum_path, old_maximum)
                _write_int(minimum_path, old_minimum)
            elif current_minimum is not None and current_maximum is not None and old_maximum < current_minimum:
                _write_int(minimum_path, old_minimum)
                _write_int(maximum_path, old_maximum)
            else:
                _write_int(minimum_path, old_minimum)
                _write_int(maximum_path, old_maximum)
        except OSError:
            pass
        raise
    return old_minimum, old_maximum


def apply_i915_frequency_limits(
    card_path: Path,
    minimum: int,
    maximum: int,
    *,
    boost: int | None = None,
) -> dict[str, int | None]:
    """Apply validated i915 min/max/boost values using only documented sysfs attributes."""
    import stat

    card_path = Path(card_path)
    if not re.fullmatch(r"card[0-9]+", card_path.name):
        raise ValueError("i915 writes require a named DRM card directory.")
    device_link = card_path / "device"
    try:
        device_path = device_link.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The selected i915 DRM card no longer maps to a PCI device.") from exc
    if read_text(device_path / "vendor").lower() != INTEL_VENDOR:
        raise ValueError("The selected DRM card is not an Intel GPU.")
    if _device_driver(device_path) != "i915":
        raise ValueError("Frequency writes are restricted to a device bound to i915.")

    minimum_path = card_path / "gt_min_freq_mhz"
    maximum_path = card_path / "gt_max_freq_mhz"
    boost_path = card_path / "gt_boost_freq_mhz"
    low = read_int(card_path / "gt_RPn_freq_mhz")
    high = read_int(card_path / "gt_RP0_freq_mhz")
    old_minimum = read_int(minimum_path)
    old_maximum = read_int(maximum_path)
    old_boost = read_int(boost_path)
    if low is None or high is None or high <= low:
        raise ValueError("The i915 driver did not expose a valid RPn/RP0 frequency range.")
    if old_minimum is None or old_maximum is None:
        raise ValueError("The i915 driver did not expose writable min/max frequency values.")
    for path in (minimum_path, maximum_path):
        try:
            mode = path.stat().st_mode
        except OSError as exc:
            raise ValueError(f"The i915 frequency control {path.name} is unavailable.") from exc
        if not mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
            raise PermissionError(f"The i915 driver marks {path.name} as read-only.")
    if (
        isinstance(minimum, bool) or isinstance(maximum, bool)
        or not isinstance(minimum, int) or not isinstance(maximum, int)
    ):
        raise ValueError("i915 frequency requests must be integer MHz values.")
    if minimum < low or maximum > high or minimum > maximum:
        raise ValueError(
            f"Choose min/max within the driver's {low}–{high} MHz RPn/RP0 range, with min below max."
        )
    if boost is not None:
        if isinstance(boost, bool) or not isinstance(boost, int):
            raise ValueError("The i915 boost request must be an integer MHz value.")
        if old_boost is None or not boost_path.is_file():
            raise ValueError("This i915 driver does not expose a boost-frequency control.")
        try:
            boost_mode = boost_path.stat().st_mode
        except OSError as exc:
            raise ValueError("The i915 boost-frequency control is unavailable.") from exc
        if not boost_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
            raise PermissionError("The i915 driver marks gt_boost_freq_mhz as read-only.")
        if boost < minimum or boost > maximum:
            raise ValueError("The i915 boost request must be within the selected min/max range.")

    if minimum == old_minimum and maximum == old_maximum and (boost is None or boost == old_boost):
        return {
            "previous_minimum_mhz": old_minimum,
            "previous_maximum_mhz": old_maximum,
            "previous_boost_mhz": old_boost,
            "minimum_mhz": old_minimum,
            "maximum_mhz": old_maximum,
            "boost_mhz": old_boost,
        }

    try:
        _write_i915_frequency_pair(minimum_path, maximum_path, minimum, maximum)
        if boost is not None:
            _write_int(boost_path, boost)
    except OSError as write_error:
        try:
            current_minimum = read_int(minimum_path)
            current_maximum = read_int(maximum_path)
            if current_minimum is not None and current_maximum is not None:
                _write_i915_frequency_pair(
                    minimum_path, maximum_path, old_minimum, old_maximum
                )
            if boost is not None and old_boost is not None:
                _write_int(boost_path, old_boost)
        except OSError as rollback_error:
            raise OSError(
                "The i915 frequency update failed and restoring the previous values also failed: "
                f"{rollback_error}"
            ) from write_error
        raise

    actual_minimum = read_int(minimum_path)
    actual_maximum = read_int(maximum_path)
    actual_boost = read_int(boost_path)
    if (
        actual_minimum != minimum
        or actual_maximum != maximum
        or (boost is not None and actual_boost != boost)
    ):
        try:
            _write_i915_frequency_pair(
                minimum_path, maximum_path, old_minimum, old_maximum
            )
            if boost is not None and old_boost is not None:
                _write_int(boost_path, old_boost)
        except OSError as rollback_error:
            raise OSError(
                "The i915 driver rejected the request and rollback failed: "
                f"{rollback_error}"
            )
        raise OSError("The i915 driver did not retain the requested values; previous settings were restored.")
    return {
        "previous_minimum_mhz": old_minimum,
        "previous_maximum_mhz": old_maximum,
        "previous_boost_mhz": old_boost,
        "minimum_mhz": actual_minimum,
        "maximum_mhz": actual_maximum,
        "boost_mhz": actual_boost,
    }


def resolve_xe_frequency_dir(
    card: str, tile: str, gt: str, drm_root: Path = DRM_ROOT
) -> Path:
    """Resolve user-supplied identifiers only; never accepts an arbitrary sysfs path."""
    if not re.fullmatch(r"card[0-9]+", card):
        raise ValueError("Invalid DRM card identifier.")
    if not re.fullmatch(r"tile[0-9]+", tile) or not re.fullmatch(r"gt[0-9]+", gt):
        raise ValueError("Invalid Xe tile/GT identifier.")
    device_link = drm_root / card / "device"
    device_path = device_link.resolve(strict=True)
    if read_text(device_path / "vendor").lower() != INTEL_VENDOR:
        raise ValueError("The selected DRM card is not an Intel GPU.")
    if _device_driver(device_path) != "xe":
        raise ValueError("Frequency writes are supported here only for the documented Xe sysfs API.")
    freq_dir = device_path / tile / gt / "freq0"
    if not freq_dir.is_dir():
        raise ValueError("The selected Xe tile/GT frequency interface is not present.")
    return freq_dir


AMD_VENDOR = "0x1002"
AMD_PERFORMANCE_LEVELS = {"auto", "low", "high"}


def _write_text(path: Path, value: str) -> None:
    with Path(path).open("w", encoding="ascii") as stream:
        stream.write(value + "\n")


def resolve_amd_performance_path(
    pci_address: str,
    pci_root: Path = Path("/sys/bus/pci/devices"),
) -> Path:
    """Resolve the bounded amdgpu performance-level sysfs attribute by PCI BDF."""
    if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", pci_address):
        raise ValueError("Invalid PCI address for AMD GPU.")
    device = Path(pci_root) / pci_address
    try:
        resolved = device.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The selected AMD PCI device is not present.") from exc
    if read_text(resolved / "vendor").lower() != AMD_VENDOR:
        raise ValueError("The selected PCI device is not an AMD GPU.")
    if _device_driver(resolved) != "amdgpu":
        raise ValueError("AMD performance controls require the active amdgpu kernel driver.")
    attribute = resolved / "power_dpm_force_performance_level"
    if not attribute.is_file():
        raise ValueError("The active amdgpu driver does not expose power_dpm_force_performance_level.")
    return attribute


def apply_amd_performance_level(attribute: Path, level: str) -> dict[str, str]:
    """Apply one documented, conservative amdgpu DPM policy and verify read-back."""
    attribute = Path(attribute)
    if attribute.name != "power_dpm_force_performance_level" or not attribute.is_file():
        raise ValueError("AMD performance writes are restricted to the documented DPM performance-level attribute.")
    requested = str(level).strip().lower()
    if requested not in AMD_PERFORMANCE_LEVELS:
        raise ValueError("AMD performance level must be auto, low, or high.")
    previous = read_text(attribute).lower()
    if previous not in AMD_PERFORMANCE_LEVELS:
        raise ValueError("The current AMD performance-level policy is not a supported value.")
    if requested == previous:
        return {"previous": previous, "current": previous}

    try:
        _write_text(attribute, requested)
    except OSError as write_error:
        try:
            _write_text(attribute, previous)
        except OSError as rollback_error:
            raise OSError(
                f"AMD performance-level write failed and restoring the previous policy failed: {rollback_error}"
            ) from write_error
        raise

    actual = read_text(attribute).lower()
    if actual != requested:
        try:
            _write_text(attribute, previous)
            restored = read_text(attribute).lower()
        except OSError as rollback_error:
            raise OSError(
                f"The AMD driver rejected the requested policy and rollback failed: {rollback_error}"
            )
        if restored != previous:
            raise OSError("The AMD driver rejected the requested policy and the previous policy could not be verified.")
        raise OSError("The AMD driver did not accept the requested performance policy; the previous policy was restored.")
    return {"previous": previous, "current": actual}


def resolve_amd_power_cap_paths(
    pci_address: str,
    pci_root: Path = Path("/sys/bus/pci/devices"),
) -> tuple[Path, Path, Path]:
    """Resolve the amdgpu hwmon power cap trio for one validated PCI device."""
    if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", pci_address):
        raise ValueError("Invalid PCI address for AMD GPU.")
    device = Path(pci_root) / pci_address
    try:
        resolved = device.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The selected AMD PCI device is not present.") from exc
    if read_text(resolved / "vendor").lower() != AMD_VENDOR:
        raise ValueError("The selected PCI device is not an AMD GPU.")
    if _device_driver(resolved) != "amdgpu":
        raise ValueError("AMD power-cap writes require the active amdgpu kernel driver.")
    for hwmon in sorted(resolved.glob("hwmon/hwmon*")):
        current = hwmon / "power1_cap"
        minimum = hwmon / "power1_cap_min"
        maximum = hwmon / "power1_cap_max"
        if current.is_file() and minimum.is_file() and maximum.is_file():
            low, high, value = read_int(minimum), read_int(maximum), read_int(current)
            if low is not None and high is not None and value is not None and 0 < low < high:
                return current, minimum, maximum
    raise ValueError("The active amdgpu driver does not expose a complete writable hwmon power-cap range.")


def apply_amd_power_cap(
    current_path: Path,
    minimum_path: Path,
    maximum_path: Path,
    watts: object,
) -> dict[str, float]:
    """Apply a bounded amdgpu hwmon power cap in microwatts with read-back and rollback."""
    current_path, minimum_path, maximum_path = map(Path, (current_path, minimum_path, maximum_path))
    if (
        current_path.name != "power1_cap"
        or minimum_path.name != "power1_cap_min"
        or maximum_path.name != "power1_cap_max"
        or current_path.parent != minimum_path.parent
        or current_path.parent != maximum_path.parent
    ):
        raise ValueError("AMD power-cap writes are restricted to one hwmon power1_cap trio.")
    old_value, low_value, high_value = (
        read_int(current_path), read_int(minimum_path), read_int(maximum_path)
    )
    if old_value is None or low_value is None or high_value is None or not 0 < low_value < high_value:
        raise ValueError("The AMD driver did not provide a valid current/minimum/maximum power cap.")
    try:
        requested_watts = float(watts)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("AMD GPU power cap must be a finite number of watts.") from exc
    import math
    if not math.isfinite(requested_watts):
        raise ValueError("AMD GPU power cap must be a finite number of watts.")
    requested_microwatts = int(round(requested_watts * 1_000_000))
    if requested_microwatts < low_value or requested_microwatts > high_value:
        raise ValueError(
            f"AMD GPU power cap must be within {low_value / 1_000_000:g}–{high_value / 1_000_000:g} W."
        )
    if requested_microwatts == old_value:
        return {"previous_w": old_value / 1_000_000.0, "current_w": old_value / 1_000_000.0}
    try:
        _write_int(current_path, requested_microwatts)
    except OSError as write_error:
        try:
            _write_int(current_path, old_value)
        except OSError as rollback_error:
            raise OSError(
                f"AMD power-cap write failed and restoring the previous limit failed: {rollback_error}"
            ) from write_error
        raise
    actual = read_int(current_path)
    if actual != requested_microwatts:
        try:
            _write_int(current_path, old_value)
            restored = read_int(current_path)
        except OSError as rollback_error:
            raise OSError(
                f"The AMD driver rejected the requested power cap and rollback failed: {rollback_error}"
            )
        if restored != old_value:
            raise OSError("The AMD driver rejected the requested power cap and the previous limit could not be verified.")
        raise OSError("The AMD driver did not accept the requested power cap; the previous limit was restored.")
    return {
        "previous_w": old_value / 1_000_000.0,
        "current_w": actual / 1_000_000.0,
    }


NVIDIA_POWER_QUERY_FIELDS = "power.limit,power.min_limit,power.max_limit"


def resolve_nvidia_smi_binary() -> Path:
    """Find a system-owned NVIDIA utility from fixed paths before root execution."""
    candidates = (
        Path("/usr/bin/nvidia-smi"),
        Path("/usr/local/bin/nvidia-smi"),
        Path("/bin/nvidia-smi"),
    )
    for candidate in candidates:
        try:
            resolved = candidate.resolve(strict=True)
            metadata = resolved.stat()
        except OSError:
            continue
        if (
            resolved.is_file()
            and metadata.st_uid == 0
            and not metadata.st_mode & 0o022
            and metadata.st_mode & 0o111
        ):
            return resolved
    raise FileNotFoundError("A root-owned, protected nvidia-smi executable was not found in standard system paths.")


def read_nvidia_power_bounds(
    gpu_index: int,
    *,
    binary: Path | str | None = None,
    runner: Any = subprocess.run,
) -> dict[str, float]:
    """Read the selected NVIDIA GPU's live power range, without guessing limits."""
    if isinstance(gpu_index, bool) or not isinstance(gpu_index, int) or not 0 <= gpu_index <= 15:
        raise ValueError("NVIDIA GPU index must be between 0 and 15.")
    executable = str(binary or resolve_nvidia_smi_binary())
    result = runner(
        [executable, "-i", str(gpu_index), f"--query-gpu={NVIDIA_POWER_QUERY_FIELDS}",
         "--format=csv,noheader,nounits"],
        text=True, capture_output=True, timeout=12, check=False, shell=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    if result.returncode != 0:
        raise OSError((result.stderr or result.stdout).strip() or "nvidia-smi could not query this GPU's power range.")
    rows = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(rows) != 1:
        raise ValueError("nvidia-smi did not return exactly one power-range record.")
    parts = [item.strip() for item in rows[0].split(",")]
    if len(parts) != 3:
        raise ValueError("nvidia-smi returned an incomplete power-range record.")
    try:
        current, minimum, maximum = (float(item) for item in parts)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("The NVIDIA driver reported an unsupported or invalid power range.") from exc
    import math
    if not all(math.isfinite(value) for value in (current, minimum, maximum)):
        raise ValueError("The NVIDIA driver reported a non-finite power range.")
    if not 0 < minimum <= current <= maximum <= 2000:
        raise ValueError("The NVIDIA driver reported an invalid GPU power-cap range.")
    return {"current_w": current, "minimum_w": minimum, "maximum_w": maximum}


def apply_nvidia_power_limit(
    gpu_index: int,
    watts: object,
    *,
    binary: Path | str | None = None,
    runner: Any = subprocess.run,
) -> dict[str, float]:
    """Set a driver-bounded NVIDIA board power limit and verify/rollback read-back."""
    executable = str(binary or resolve_nvidia_smi_binary())
    info = read_nvidia_power_bounds(gpu_index, binary=executable, runner=runner)
    try:
        requested = float(watts)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("NVIDIA GPU power limit must be a finite number of watts.") from exc
    import math
    if not math.isfinite(requested):
        raise ValueError("NVIDIA GPU power limit must be a finite number of watts.")
    requested = round(requested, 1)
    if requested < info["minimum_w"] or requested > info["maximum_w"]:
        raise ValueError(
            f"NVIDIA GPU power limit must be within {info['minimum_w']:g}–{info['maximum_w']:g} W."
        )
    previous = float(info["current_w"])
    if abs(requested - previous) < 0.05:
        return {"previous_w": previous, "current_w": previous}
    applied = runner(
        [executable, "-i", str(gpu_index), "-pl", f"{requested:g}"],
        text=True, capture_output=True, timeout=15, check=False, shell=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    if applied.returncode != 0:
        raise OSError((applied.stderr or applied.stdout).strip() or "nvidia-smi rejected the GPU power-limit request.")
    try:
        verified = read_nvidia_power_bounds(gpu_index, binary=executable, runner=runner)
    except (OSError, ValueError, TypeError):
        verified = {}
    if verified and abs(verified["current_w"] - requested) <= 0.51:
        return {"previous_w": previous, "current_w": verified["current_w"]}
    rollback = runner(
        [executable, "-i", str(gpu_index), "-pl", f"{previous:g}"],
        text=True, capture_output=True, timeout=15, check=False, shell=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    try:
        restored = read_nvidia_power_bounds(gpu_index, binary=executable, runner=runner)
    except (OSError, ValueError, TypeError):
        restored = {}
    if rollback.returncode != 0 or not restored or abs(restored["current_w"] - previous) > 0.51:
        raise OSError("NVIDIA power-limit read-back failed and the previous limit could not be restored.")
    raise OSError("The NVIDIA driver did not retain the requested power limit; the previous limit was restored.")


EVDI_MODPROBE_CONFIG = Path("/etc/modprobe.d/flash-intel-evdi.conf")
EVDI_MODULES_LOAD_CONFIG = Path("/etc/modules-load.d/flash-intel-evdi.conf")
EVDI_CONFIG_MARKER = "# Managed by FLASH Intel Display Control Center"
EVDI_MAX_VIRTUAL_DISPLAYS = 8


def _resolve_evdi_sysfs_root(sys_devices_root: Path) -> Path:
    candidates = (
        Path(sys_devices_root) / "evdi",
        Path(sys_devices_root) / "platform" / "evdi",
    )
    return next((candidate for candidate in candidates if candidate.exists()), candidates[0])


def _write_managed_config(path: Path, content: str) -> None:
    """Atomically write a FLASH-owned config without replacing unrelated admin files."""
    path = Path(path)
    if path.is_symlink():
        raise OSError(f"Refusing to replace symbolic-link configuration: {path}")
    if path.exists():
        existing = read_text(path)
        if EVDI_CONFIG_MARKER not in existing:
            raise OSError(f"Refusing to overwrite an unmanaged configuration file: {path}")
    if path.parent.is_symlink():
        raise OSError(f"Refusing to write through a symbolic-link configuration directory: {path.parent}")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.flash-", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="ascii") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _root_owned_modprobe_binary() -> Path:
    for candidate in (Path("/usr/sbin/modprobe"), Path("/sbin/modprobe"), Path("/usr/bin/modprobe")):
        try:
            resolved = candidate.resolve(strict=True)
            metadata = resolved.stat()
        except OSError:
            continue
        if resolved.is_file() and metadata.st_uid == 0 and not metadata.st_mode & 0o022 and metadata.st_mode & 0o111:
            return resolved
    raise FileNotFoundError("A root-owned modprobe executable was not found in standard system paths.")


def configure_evdi_virtual_displays(
    count: object,
    *,
    persist: bool = True,
    modprobe_config: Path = EVDI_MODPROBE_CONFIG,
    modules_load_config: Path = EVDI_MODULES_LOAD_CONFIG,
    evdi_root: Path | None = None,
    module_root: Path = Path("/sys/module"),
    runner: Any = subprocess.run,
    writer: Any = _write_text,
    modprobe_binary: Path | str | None = None,
) -> dict[str, Any]:
    """Create EVDI DRM virtual displays and optionally make their count boot-persistent.

    Only the documented EVDI sysfs add interface is written. Existing displays
    are never removed or reconfigured; lowering the saved count affects the
    next module load only.
    """
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= EVDI_MAX_VIRTUAL_DISPLAYS:
        raise ValueError(f"Virtual display count must be an integer from 1 to {EVDI_MAX_VIRTUAL_DISPLAYS}.")
    if persist:
        intel_driver = "xe" if Path("/sys/module/xe").exists() else "i915"
        modprobe_text = (
            f"{EVDI_CONFIG_MARKER}\n"
            f"options evdi initial_device_count={count}\n"
            f"softdep evdi pre: drm_kms_helper {intel_driver}\n"
        )
        modules_text = f"{EVDI_CONFIG_MARKER}\nevdi\n"
        _write_managed_config(modprobe_config, modprobe_text)
        _write_managed_config(modules_load_config, modules_text)

    loaded = (Path(module_root) / "evdi").exists()
    if not loaded:
        executable = str(modprobe_binary or _root_owned_modprobe_binary())
        command = [executable, "evdi"]
        if not persist:
            command.append(f"initial_device_count={count}")
        result = runner(
            command, text=True, capture_output=True, timeout=30, check=False,
            shell=False, env={**os.environ, "LC_ALL": "C"},
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise OSError(detail or "modprobe could not load EVDI. Check kernel headers, DKMS build status and Secure Boot.")
        loaded = True

    if evdi_root is None:
        evdi_root = _resolve_evdi_sysfs_root(Path("/sys/devices"))
    evdi_root = Path(evdi_root)
    current = read_int(evdi_root / "count")
    if current is None:
        raise OSError(
            "EVDI was loaded but its documented sysfs count attribute is unavailable. "
            "The module may be incompatible with this kernel."
        )
    added = 0
    if current < count:
        add_attribute = evdi_root / "add"
        if not add_attribute.is_file():
            raise OSError("EVDI is loaded but its documented sysfs add attribute is unavailable.")
        writer(add_attribute, str(count - current))
        verified = read_int(evdi_root / "count")
        if verified is None or verified < count:
            raise OSError("EVDI did not create the requested virtual display count.")
        added = verified - current
        current = verified

    return {
        "provider": "evdi",
        "configured_count": count,
        "current_count": current,
        "added_now": added,
        "persistent": bool(persist),
        "status": "ready" if current >= count else "partial",
        "note": (
            "EVDI outputs are DRM connectors. Desktop/compositor support determines whether they join the current session; "
            "a userspace consumer is required to stream or export their rendered frames."
        ),
    }


def disable_evdi_persistence(
    *,
    modprobe_config: Path = EVDI_MODPROBE_CONFIG,
    modules_load_config: Path = EVDI_MODULES_LOAD_CONFIG,
) -> dict[str, Any]:
    """Remove only FLASH-owned EVDI boot config; leave the loaded module and outputs untouched."""
    removed: list[str] = []
    for path in (Path(modprobe_config), Path(modules_load_config)):
        if path.is_symlink():
            raise OSError(f"Refusing to remove symbolic-link configuration: {path}")
        if not path.exists():
            continue
        if EVDI_CONFIG_MARKER not in read_text(path):
            raise OSError(f"Refusing to remove an unmanaged configuration file: {path}")
        path.unlink()
        removed.append(str(path))
    return {
        "provider": "evdi",
        "persistent": False,
        "removed": removed,
        "note": "The currently loaded EVDI module and active virtual outputs were not unloaded. Changes take effect after a future reboot.",
    }


def collect_virtual_display_snapshot(
    *,
    drm_root: Path = DRM_ROOT,
    sys_devices_root: Path = Path("/sys/devices"),
    module_root: Path = Path("/sys/module"),
    modules_root: Path = Path("/lib/modules"),
) -> dict[str, Any]:
    """Read EVDI/VKMS state and identify DRM connector outputs backed by EVDI."""
    evdi_root = _resolve_evdi_sysfs_root(Path(sys_devices_root))
    evdi_loaded = (Path(module_root) / "evdi").exists()
    vkms_loaded = (Path(module_root) / "vkms").exists()
    evdi_count = read_int(evdi_root / "count") if evdi_loaded else None
    evdi_version = read_text(evdi_root / "version") if evdi_loaded else ""
    evdi_module_available = any(Path(modules_root).glob("**/evdi.ko*"))
    outputs: list[dict[str, str]] = []
    try:
        entries = sorted(Path(drm_root).glob("card*-*"))
    except OSError:
        entries = []
    for entry in entries:
        try:
            driver = (entry / "device" / "driver").resolve(strict=True).name
        except OSError:
            driver = ""
        if driver != "evdi":
            continue
        outputs.append({
            "connector": entry.name.split("-", 1)[1],
            "card": entry.name.split("-", 1)[0],
            "status": read_text(entry / "status", "unknown"),
            "modes": ", ".join(
                line.strip() for line in read_text(entry / "modes").splitlines()
                if re.fullmatch(r"\d{2,5}x\d{2,5}", line.strip())
            ),
        })
    return {
        "providers": {
            "evdi": {
                "module_available": bool(evdi_module_available or evdi_loaded),
                "module_loaded": evdi_loaded,
                "version": evdi_version,
                "device_count": evdi_count,
                "outputs": outputs,
            },
            "vkms": {
                "module_loaded": vkms_loaded,
                "role": "headless KMS testing; not a general-purpose extra desktop monitor",
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Intel kernel graphics backend")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("probe", help="Read Intel GPU kernel and DRM telemetry")
    sub.add_parser("inventory", help="Read a sanitized OS and hardware inventory (no writes)")
    sub.add_parser("virtual-display-status", help="Read EVDI and VKMS virtual display status")
    evdi = sub.add_parser("configure-evdi", help="Create EVDI virtual displays and persist them at boot")
    evdi.add_argument("--count", required=True, type=int)
    evdi.add_argument("--no-persist", action="store_true")
    sub.add_parser("disable-evdi-persistence", help="Remove only FLASH-owned EVDI boot configuration")
    write = sub.add_parser("write-frequency", help="Apply documented Xe frequency limits")
    write.add_argument("--card", required=True)
    write.add_argument("--tile", required=True)
    write.add_argument("--gt", required=True)
    write.add_argument("--min", required=True, type=int, dest="minimum")
    write.add_argument("--max", required=True, type=int, dest="maximum")
    i915_write = sub.add_parser("write-i915-frequency", help="Apply bounded i915 GT frequency limits")
    i915_write.add_argument("--card", required=True)
    i915_write.add_argument("--min", required=True, type=int, dest="minimum")
    i915_write.add_argument("--max", required=True, type=int, dest="maximum")
    i915_write.add_argument("--boost", type=int, default=None)
    amd_policy = sub.add_parser("write-amd-performance-level", help="Set a documented amdgpu DPM performance level")
    amd_policy.add_argument("--pci-address", required=True)
    amd_policy.add_argument("--level", required=True, choices=sorted(AMD_PERFORMANCE_LEVELS))
    nvidia_power = sub.add_parser("write-nvidia-power-limit", help="Set a driver-bounded NVIDIA board power limit")
    nvidia_power.add_argument("--gpu-index", required=True, type=int)
    nvidia_power.add_argument("--watts", required=True, type=float)
    amd_power = sub.add_parser("write-amd-power-cap", help="Set the bounded amdgpu hwmon board power cap")
    amd_power.add_argument("--pci-address", required=True)
    amd_power.add_argument("--watts", required=True, type=float)
    backlight = sub.add_parser("write-backlight", help="Set physical panel backlight brightness")
    backlight.add_argument("--device", required=True)
    backlight.add_argument("--value", required=True, type=int)
    restore_profile = sub.add_parser(
        "restore-user-profiles",
        help="Restore validated per-user Intel frequency and panel-brightness profiles at boot",
    )
    restore_profile.add_argument("--user", required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "probe":
            print(json.dumps(collect_snapshot(), indent=2))
            return 0
        if args.command == "inventory":
            print(json.dumps(collect_system_inventory(), indent=2))
            return 0
        if args.command == "virtual-display-status":
            print(json.dumps(collect_virtual_display_snapshot(), indent=2))
            return 0
        if args.command == "configure-evdi":
            if os.geteuid() != 0:
                raise PermissionError("Creating EVDI virtual displays requires administrator authorization.")
            result = configure_evdi_virtual_displays(args.count, persist=not args.no_persist)
        elif args.command == "disable-evdi-persistence":
            if os.geteuid() != 0:
                raise PermissionError("Disabling EVDI boot configuration requires administrator authorization.")
            result = disable_evdi_persistence()
        elif args.command == "write-frequency":
            freq_dir = resolve_xe_frequency_dir(args.card, args.tile, args.gt)
            if os.geteuid() != 0 and not os.access(freq_dir / "min_freq", os.W_OK):
                raise PermissionError("Writing GPU frequency limits requires authorization.")
            result = apply_frequency_limits(freq_dir, args.minimum, args.maximum)
        elif args.command == "write-i915-frequency":
            card_path = resolve_i915_card_path(args.card)
            result = apply_i915_frequency_limits(
                card_path, args.minimum, args.maximum, boost=args.boost,
            )
        elif args.command == "write-amd-performance-level":
            attribute = resolve_amd_performance_path(args.pci_address)
            if os.geteuid() != 0 and not os.access(attribute, os.W_OK):
                raise PermissionError("Changing AMD GPU performance policy requires authorization.")
            result = apply_amd_performance_level(attribute, args.level)
        elif args.command == "write-nvidia-power-limit":
            if os.geteuid() != 0:
                raise PermissionError("Changing the NVIDIA GPU power limit requires authorization.")
            result = apply_nvidia_power_limit(args.gpu_index, args.watts)
        elif args.command == "write-amd-power-cap":
            current, minimum, maximum = resolve_amd_power_cap_paths(args.pci_address)
            if os.geteuid() != 0 and not os.access(current, os.W_OK):
                raise PermissionError("Changing the AMD GPU power cap requires authorization.")
            result = apply_amd_power_cap(current, minimum, maximum, args.watts)
        elif args.command == "write-backlight":
            entry = Path("/sys/class/backlight") / args.device
            if os.geteuid() != 0 and not os.access(entry / "brightness", os.W_OK):
                raise PermissionError("Writing panel brightness requires authorization.")
            result = apply_backlight(args.device, args.value)
        elif args.command == "restore-user-profiles":
            if os.geteuid() != 0:
                raise PermissionError("Automatic hardware profile restoration must run through the root-owned system service.")
            result = restore_user_hardware_profiles(args.user)
        else:
            raise ValueError(f"Unsupported kernel helper command: {args.command}")
        print(json.dumps(result))
        if args.command == "restore-user-profiles" and result.get("status") == "partial":
            failures = [
                item for item in result.get("results", [])
                if isinstance(item, dict) and item.get("status") != "restored"
            ]
            print(
                "[FLASH][WARN] Hardware profile restore was partial "
                f"({len(failures)} item(s) skipped or not restored). "
                "The detailed result above records each unsupported or unavailable control.",
                file=sys.stderr,
            )
            # Missing or changed kernel interfaces are expected capability
            # outcomes, not a failed installation or a broken systemd unit.
            # Keep the JSON status as "partial" for diagnostics.
            return 0
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FLASH kernel backend: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
