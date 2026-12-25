#!/usr/bin/env python3
"""FLASH VAIN Viewer - independent, read-only Linux hardware inventory GUI."""

from __future__ import annotations

import csv
import json
import os
import platform
import re
import shutil
import tempfile
import subprocess
import sys
import threading
import queue
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from flash_vain_viewer_core import (
        extract_dimm_records,
        format_bytes,
        infer_memory_generation,
        parse_cpuinfo,
        parse_dmi_sections,
        parse_key_value_lines,
        parse_meminfo,
        redact_sensitive_dmi,
        redact_cpuinfo,
        redact_kernel_cmdline,
    )
except ImportError:
    from pathlib import Path as _Path
    sys.path.insert(0, str(_Path(__file__).resolve().parent))
    from flash_vain_viewer_core import (
        extract_dimm_records,
        format_bytes,
        infer_memory_generation,
        parse_cpuinfo,
        parse_dmi_sections,
        parse_key_value_lines,
        parse_meminfo,
        redact_sensitive_dmi,
        redact_cpuinfo,
        redact_kernel_cmdline,
    )

try:
    from flash_vain_viewer_kernel import collect_kernel_hardware
except ImportError:
    from pathlib import Path as _KernelPath
    sys.path.insert(0, str(_KernelPath(__file__).resolve().parent))
    from flash_vain_viewer_kernel import collect_kernel_hardware

try:
    from flash_vain_viewer_profiles import (
        collect_hardware_profiles, serialize_snapshot_csv, serialize_snapshot_html,
    )
except ImportError:
    from pathlib import Path as _ProfilesPath
    sys.path.insert(0, str(_ProfilesPath(__file__).resolve().parent))
    from flash_vain_viewer_profiles import (
        collect_hardware_profiles, serialize_snapshot_csv, serialize_snapshot_html,
    )

try:
    from flash_vain_viewer_advanced import collect_advanced_inventory
except ImportError:
    from pathlib import Path as _AdvancedPath
    sys.path.insert(0, str(_AdvancedPath(__file__).resolve().parent))
    from flash_vain_viewer_advanced import collect_advanced_inventory

try:
    from flash_vain_safe_controls import collect_safe_controls
except ImportError:
    from pathlib import Path as _SafeControlsPath
    sys.path.insert(0, str(_SafeControlsPath(__file__).resolve().parent))
    from flash_vain_safe_controls import collect_safe_controls

try:
    from flash_vain_driver_inventory import collect_driver_inventory
except ImportError:
    from pathlib import Path as _DriverInventoryPath
    sys.path.insert(0, str(_DriverInventoryPath(__file__).resolve().parent))
    from flash_vain_driver_inventory import collect_driver_inventory

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog
    from tkinter.scrolledtext import ScrolledText
except ImportError:
    tk = None
    filedialog = None
    messagebox = None
    simpledialog = None
    ScrolledText = None


APP_NAME = "FLASH VAIN VIEWER"
APP_VERSION = "0.9.0"
BG = "#07090c"
SIDEBAR = "#0b0f13"
PANEL = "#10161c"
PANEL_2 = "#141c23"
BORDER = "#26333d"
TEXT = "#e7edf2"
MUTED = "#8795a1"
ACCENT = "#56d8cc"
GREEN = "#7ed6a3"
AMBER = "#e7bd72"
RED = "#e47e82"

PRIV_HELPER = Path("/usr/libexec/flash-vain-viewer/root-helper.py")
PRIV_HELPER_WRAPPER = Path("/usr/libexec/flash-vain-viewer/root-helper")


def read_text(path: str | Path, limit: int = 200_000) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit]
    except (OSError, PermissionError):
        return ""


def run_command(argv: list[str], timeout: float = 6.0) -> tuple[str, str]:
    """Run an installed tool without a shell; return (stdout, diagnostic)."""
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
            env={
                "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "LANG": "C",
                "LC_ALL": "C",
            },
        )
        output = completed.stdout[:1_000_000]
        if completed.returncode != 0:
            return output, completed.stderr.strip() or f"exit status {completed.returncode}"
        return output, ""
    except FileNotFoundError:
        return "", f"{argv[0]} is not installed"
    except subprocess.TimeoutExpired:
        return "", f"{argv[0]} timed out"
    except OSError as exc:
        return "", str(exc)


def collect_cpufreq() -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    cpu_root = Path("/sys/devices/system/cpu")
    for cpu_path in sorted(cpu_root.glob("cpu[0-9]*")):
        if not cpu_path.name[3:].isdigit():
            continue
        freq = cpu_path / "cpufreq"
        if not freq.is_dir():
            continue
        row = {"cpu": cpu_path.name}
        for key in ("scaling_driver", "scaling_governor", "scaling_cur_freq",
                    "cpuinfo_min_freq", "cpuinfo_max_freq", "bios_limit"):
            value = read_text(freq / key, 1000).strip()
            if value:
                if key.endswith("_freq") or key == "bios_limit":
                    try:
                        value = f"{int(value) / 1000:.0f} MHz"
                    except ValueError:
                        pass
                row[key] = value
        result.append(row)
    return result


def collect_cache_info() -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    cpu0 = Path("/sys/devices/system/cpu/cpu0/cache")
    for index in sorted(cpu0.glob("index*")):
        row: dict[str, str] = {"index": index.name}
        for key in ("level", "type", "size", "coherency_line_size", "ways_of_associativity",
                    "number_of_sets", "shared_cpu_list"):
            value = read_text(index / key, 1000).strip()
            if value:
                row[key] = value
        if len(row) > 1:
            result.append(row)
    return result


def collect_hwmon() -> list[dict[str, str]]:
    """Read only standard hwmon sysfs attributes; never write to sysfs."""
    result: list[dict[str, str]] = []
    for chip in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        chip_name = read_text(chip / "name", 256).strip() or chip.name
        for pattern in ("temp*_input", "fan*_input", "in*_input", "power*_input",
                        "curr*_input", "humidity*_input"):
            for value_path in sorted(chip.glob(pattern)):
                value = read_text(value_path, 256).strip()
                if not value:
                    continue
                label_path = value_path.with_name(value_path.name.replace("_input", "_label"))
                label = read_text(label_path, 256).strip()
                result.append({
                    "chip": chip_name,
                    "label": label or value_path.name.removesuffix("_input"),
                    "value": value,
                    "unit": "raw sysfs units",
                })
    return result[:500]


def collect_edac() -> list[dict[str, str]]:
    """Collect kernel-exported EDAC counters and labels without changing them."""
    root = Path("/sys/devices/system/edac")
    result: list[dict[str, str]] = []
    if not root.exists():
        return result
    allowed_names = {
        "mc_name", "size_mb", "seconds_since_reset", "ce_count", "ue_count",
        "dimm_label", "dimm_location", "dimm_mem_type", "dimm_dev_type",
        "dimm_edac_mode", "dimm_size", "dimm_ce_count", "dimm_ue_count",
        "ch0_dimm_label", "ch1_dimm_label",
    }
    for path in root.rglob("*"):
        if not path.is_file() or path.name not in allowed_names:
            continue
        value = read_text(path, 512).strip()
        if value:
            result.append({"path": str(path), "value": value})
        if len(result) >= 300:
            break
    return result


def parse_ethtool_key_values(output: str) -> dict[str, str]:
    """Parse ethtool's human-readable key/value output without leaking addresses."""
    result: dict[str, str] = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key and value:
            result[key] = value
    return result


def parse_ethtool_sections(output: str) -> dict[str, dict[str, str]]:
    """Parse ethtool channel/ring output grouped by its section headings."""
    sections: dict[str, dict[str, str]] = {}
    current = ""
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.endswith(":") and ":" not in stripped[:-1]:
            current = stripped[:-1]
            sections.setdefault(current, {})
            continue
        if ":" in stripped:
            key, value = stripped.split(":", 1)
            if current and key.strip() and value.strip():
                sections[current][key.strip()] = value.strip()
    return sections


def parse_nvidia_smi_csv(output: str) -> list[dict[str, str]]:
    """Parse a deliberately serial-free nvidia-smi query result."""
    columns = (
        "name", "driver_version", "temperature_c", "gpu_utilization_percent",
        "memory_utilization_percent", "memory_total_mib", "memory_used_mib",
        "graphics_clock_mhz", "memory_clock_mhz", "power_draw_w",
        "power_limit_w", "fan_percent",
    )
    rows: list[dict[str, str]] = []
    try:
        for values in csv.reader(output.splitlines(), skipinitialspace=True):
            if not values:
                continue
            values = [value.strip() for value in values]
            row = {
                columns[index]: value
                for index, value in enumerate(values[:len(columns)])
            }
            if row:
                rows.append(row)
    except csv.Error:
        return []
    return rows


def collect_nvidia_gpus() -> tuple[list[dict[str, str]], str]:
    command = shutil.which("nvidia-smi")
    if not command:
        return [], "nvidia-smi not installed"
    query = (
        "name,driver_version,temperature.gpu,utilization.gpu,utilization.memory,"
        "memory.total,memory.used,clocks.current.graphics,clocks.current.memory,"
        "power.draw,power.limit,fan.speed"
    )
    output, error = run_command([
        command, f"--query-gpu={query}", "--format=csv,noheader,nounits"
    ], timeout=8)
    if error and not output:
        return [], error
    return parse_nvidia_smi_csv(output), error


def collect_drm_gpus() -> list[dict[str, Any]]:
    """Read GPU identity and AMD/Intel DRM telemetry exported through sysfs."""
    root = Path("/sys/class/drm")
    devices: list[dict[str, Any]] = []
    try:
        cards = sorted(path for path in root.glob("card[0-9]*")
                       if path.name[4:].isdigit())
    except OSError:
        return devices
    for card in cards:
        device = card / "device"
        vendor = read_text(device / "vendor", 128).strip()
        device_id = read_text(device / "device", 128).strip()
        try:
            driver = (device / "driver").resolve().name
        except OSError:
            driver = "unbound"
        if vendor not in {"0x1002", "0x8086", "0x10de"}:
            continue
        telemetry: dict[str, str] = {}
        for name in (
            "gpu_busy_percent", "mem_info_vram_used", "mem_info_vram_total",
            "mem_info_gtt_used", "mem_info_gtt_total", "pp_dpm_sclk",
            "pp_dpm_mclk", "power_dpm_force_performance_level",
            "pp_power_profile_mode",
        ):
            value = read_text(device / name, 4000)
            if value:
                telemetry[name] = value
        hwmon_items: list[dict[str, str]] = []
        hwmon_root = card / "device" / "hwmon"
        try:
            hwmon_dirs = list(hwmon_root.glob("hwmon*"))
        except OSError:
            hwmon_dirs = []
        for hwmon in hwmon_dirs:
            for pattern in ("temp*_input", "fan*_input", "power*_average"):
                for value_path in hwmon.glob(pattern):
                    value = read_text(value_path, 256)
                    if value:
                        label = value_path.name.removesuffix("_input").removesuffix("_average")
                        hwmon_items.append({"sensor": label, "raw_value": value})
        devices.append({
            "card": card.name,
            "vendor_id": vendor,
            "device_id": device_id or "Not exposed",
            "driver": driver,
            "telemetry": telemetry,
            "hwmon": hwmon_items,
        })
    return devices


def collect_gpu_info() -> dict[str, Any]:
    nvidia, nvidia_error = collect_nvidia_gpus()
    drm = collect_drm_gpus()
    return {
        "nvidia_smi": nvidia,
        "nvidia_error": nvidia_error,
        "drm_devices": drm,
        "read_only": True,
    }


def collect_network_info(net_root: Path | None = None) -> dict[str, Any]:
    """Inventory link, driver, channels, rings, coalescing and offloads read-only."""
    ethtool = shutil.which("ethtool")
    root = net_root or Path("/sys/class/net")
    interfaces: list[dict[str, Any]] = []
    try:
        names = sorted(path.name for path in root.iterdir())
    except OSError:
        names = []
    for name in names:
        if name == "lo":
            continue
        interface = root / name
        device = interface / "device"
        try:
            driver = (device / "driver").resolve().name if (device / "driver").exists() else "virtual / not exposed"
        except OSError:
            driver = "not exposed"
        try:
            rx_queues = len(list((interface / "queues").glob("rx-*")))
            tx_queues = len(list((interface / "queues").glob("tx-*")))
        except OSError:
            rx_queues = tx_queues = 0

        row: dict[str, Any] = {
            "name": name,
            "operstate": (read_text(interface / "operstate", 128).strip() or "Not exposed"),
            "carrier": (read_text(interface / "carrier", 128).strip() or "Not exposed"),
            "mtu": (read_text(interface / "mtu", 128).strip() or "Not exposed"),
            "speed_mbps": (str(read_text(interface / "speed", 128)).strip() or "Not exposed"),
            "duplex": (str(read_text(interface / "duplex", 128)).strip() or "Not exposed"),
            "driver": driver,
            "rx_queues": rx_queues,
            "tx_queues": tx_queues,
            "bus_device": str(device.resolve()) if device.exists() else "virtual / not exposed",
            "ethtool_available": bool(ethtool),
            "driver_info": {},
            "features": {},
            "channels": {},
            "rings": {},
            "coalescing": {},
            "pause": {},
            "eee": {},
        }
        if ethtool:
            probes = (
                ("driver_info", ["-i"]),
                ("features", ["-k"]),
                ("channels", ["-l"]),
                ("rings", ["-g"]),
                ("coalescing", ["-c"]),
                ("pause", ["-a"]),
                ("eee", ["--show-eee"]),
            )
            for field, flags in probes:
                output, error = run_command([ethtool, *flags, name], timeout=5)
                if error and not output:
                    row[field + "_error"] = error
                    continue
                if field in {"channels", "rings"}:
                    row[field] = parse_ethtool_sections(output)
                else:
                    row[field] = parse_ethtool_key_values(output)
        interfaces.append(row)
    return {
        "ethtool_available": bool(ethtool),
        "ethtool_error": "" if ethtool else "Install ethtool to inspect driver, rings, coalescing and offloads.",
        "interfaces": interfaces,
        "read_only": True,
    }


def collect_vulnerabilities() -> dict[str, str]:
    result: dict[str, str] = {}
    root = Path("/sys/devices/system/cpu/vulnerabilities")
    if not root.exists():
        return result
    for path in sorted(root.iterdir()):
        if path.is_file():
            value = read_text(path, 4000).strip()
            if value:
                result[path.name] = value
    return result


def collect_acpi_tables() -> list[str]:
    root = Path("/sys/firmware/acpi/tables")
    try:
        return sorted(item.name for item in root.iterdir() if item.is_file())
    except OSError:
        return []


PROCESS_PROFILES = {
    "responsive", "performance", "throughput", "balanced", "background", "efficiency",
}


def process_rules_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home).expanduser() if config_home else Path.home() / ".config"
    return base / "flash-performance-tuner" / "process-rules.json"


def validate_process_rules(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, dict) or value.get("version") != 1:
        raise ValueError("Process rules must be a version 1 JSON object.")
    raw_rules = value.get("rules")
    if not isinstance(raw_rules, list):
        raise ValueError("The rules field must be an array.")
    result: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(raw_rules, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Rule {index} must be an object.")
        match = item.get("match")
        profile = item.get("profile")
        if not isinstance(match, str) or not match or len(match) > 128:
            raise ValueError(f"Rule {index} has an invalid executable name.")
        if match.strip() != match or match in {".", ".."} or "/" in match or "\\" in match:
            raise ValueError(f"Rule {index} must match an executable name, not a path.")
        if not isinstance(profile, str) or profile not in PROCESS_PROFILES:
            raise ValueError(f"Rule {index} has an unsupported CPU profile.")
        if match in seen:
            raise ValueError(f"Duplicate rule for {match}.")
        seen.add(match)
        result.append({"match": match, "profile": profile})
    return result


def load_process_rules() -> tuple[list[dict[str, str]], str]:
    path = process_rules_path()
    if path.parent.is_symlink() or path.is_symlink():
        return [], "Process rules path is a symbolic link; refusing to follow it."
    if not path.exists():
        return [], "No saved rules file. Add a rule to create it."
    try:
        info = path.stat()
        if info.st_uid != os.getuid():
            return [], "Rules file is not owned by the current user."
        if info.st_mode & 0o022:
            return [], "Rules file is group/world writable; refusing to load it."
        value = json.loads(path.read_text(encoding="utf-8"))
        return validate_process_rules(value), ""
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        return [], f"Could not load process rules: {exc}"


def save_process_rules(rules: list[dict[str, str]]) -> tuple[bool, str]:
    path = process_rules_path()
    if path.parent.is_symlink() or path.is_symlink():
        return False, "Process rules path is a symbolic link; refusing to write it."
    try:
        validated = validate_process_rules({"version": 1, "rules": rules})
        if path.exists():
            info = path.stat()
            if info.st_uid != os.getuid() or info.st_mode & 0o022:
                return False, "Existing rules file ownership or permissions are unsafe."
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary_name = tempfile.mkstemp(
            prefix=".process-rules.", suffix=".tmp", dir=str(path.parent)
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump({"version": 1, "rules": validated}, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return True, f"Saved {len(validated)} process rule(s) to {path}."
    except (OSError, ValueError, TypeError) as exc:
        return False, f"Could not save process rules: {exc}"


def parse_proc_stat(raw: str) -> dict[str, Any] | None:
    match = re.match(r"^\d+\s+\((.*)\)\s+(.*)$", raw)
    if not match:
        return None
    fields = match.group(2).split()
    if len(fields) <= 36:
        return None
    try:
        return {
            "state": fields[0],
            "priority": int(fields[15]),
            "nice": int(fields[16]),
            "threads": int(fields[17]),
            "start_time": fields[19],
            "processor": int(fields[36]),
        }
    except (ValueError, IndexError):
        return None


def proc_status_fields(path: Path) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in read_text(path, 32_000).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def collect_process_governor_snapshot(
    proc_root: Path | None = None,
    process_limit: int = 150,
    thread_limit: int = 16,
) -> dict[str, Any]:
    """Read current-user process/thread placement without changing scheduler state."""
    root = proc_root or Path("/proc")
    uid = os.getuid()
    rules, rules_error = load_process_rules()
    rule_map = {rule["match"]: rule["profile"] for rule in rules}
    processes: list[dict[str, Any]] = []
    try:
        directories = list(root.iterdir())
    except OSError as exc:
        return {
            "uid": uid, "rules_file": str(process_rules_path()), "rules": rules,
            "rules_error": rules_error, "processes": [], "error": str(exc),
        }

    for proc_dir in directories:
        if not proc_dir.name.isdigit():
            continue
        status = proc_status_fields(proc_dir / "status")
        uid_field = status.get("Uid", "").split()
        if not uid_field or not uid_field[0].isdigit() or int(uid_field[0]) != uid:
            continue
        stat = parse_proc_stat(read_text(proc_dir / "stat", 8192))
        if not stat:
            continue
        comm = read_text(proc_dir / "comm", 512).strip()
        if not comm:
            continue
        allowed = status.get("Cpus_allowed_list", "Not exposed")
        try:
            executable = Path(os.readlink(proc_dir / "exe")).name
        except OSError:
            executable = comm
        rule_profile = rule_map.get(executable) or rule_map.get(comm)
        io_fields = proc_status_fields(proc_dir / "io")
        oom_score = read_text(proc_dir / "oom_score", 128) or "Not exposed"
        oom_adjust = read_text(proc_dir / "oom_score_adj", 128) or "Not exposed"
        thread_rows: list[dict[str, Any]] = []
        task_root = proc_dir / "task"
        try:
            task_dirs = list(task_root.iterdir())
        except OSError:
            task_dirs = []
        for task_dir in task_dirs[:max(1, thread_limit)]:
            if not task_dir.name.isdigit():
                continue
            thread_stat = parse_proc_stat(read_text(task_dir / "stat", 8192))
            if not thread_stat:
                continue
            thread_status = proc_status_fields(task_dir / "status")
            thread_rows.append({
                "tid": int(task_dir.name),
                "state": thread_stat["state"],
                "priority": thread_stat["priority"],
                "nice": thread_stat["nice"],
                "processor": thread_stat["processor"],
                "affinity": thread_status.get("Cpus_allowed_list", "Not exposed"),
            })
        processes.append({
            "pid": int(proc_dir.name),
            "name": comm,
            "executable": executable,
            "state": stat["state"],
            "priority": stat["priority"],
            "nice": stat["nice"],
            "threads": stat["threads"],
            "processor": stat["processor"],
            "affinity": allowed,
            "rule_profile": rule_profile or "not assigned",
            "oom_score": oom_score,
            "oom_score_adj": oom_adjust,
            "read_bytes": io_fields.get("read_bytes", "Not exposed"),
            "write_bytes": io_fields.get("write_bytes", "Not exposed"),
            "thread_details": thread_rows,
        })
    processes.sort(key=lambda item: (item["name"].lower(), item["pid"]))
    return {
        "uid": uid,
        "rules_file": str(process_rules_path()),
        "rules": rules,
        "rules_error": rules_error,
        "processes": processes[:max(1, process_limit)],
        "read_only": True,
    }


def collect_basic_snapshot() -> dict[str, Any]:
    cpuinfo_text = read_text("/proc/cpuinfo", 500_000)
    lscpu_text, lscpu_error = run_command(["lscpu"])
    meminfo_text = read_text("/proc/meminfo", 30_000)

    dmi_text, dmi_error = run_command([
        "dmidecode", "--quiet", "--type", "0,1,2,4,16,17,19,20"
    ], timeout=9)
    dmi_text = redact_sensitive_dmi(dmi_text)

    sensors_json, sensors_json_error = run_command(["sensors", "-j"], timeout=7)
    sensors_text, sensors_text_error = run_command(["sensors"], timeout=7)
    try:
        sensors_parsed = json.loads(sensors_json) if sensors_json.strip() else {}
    except json.JSONDecodeError:
        sensors_parsed = {}

    pci_text, pci_error = run_command(["lspci", "-nnk"], timeout=8)
    usb_text, usb_error = run_command(["lsusb"], timeout=5)
    modules_text, modules_error = run_command(["lsmod"], timeout=5)
    numa_text, numa_error = run_command(["numactl", "-H"], timeout=5)

    cpu = parse_cpuinfo(cpuinfo_text)
    cpuinfo_safe = redact_cpuinfo(cpuinfo_text)
    lscpu_fields = parse_key_value_lines(lscpu_text)
    meminfo = parse_meminfo(meminfo_text)
    dmi_records = parse_dmi_sections(dmi_text)
    dimms = extract_dimm_records(dmi_text)
    kernel_hardware = collect_kernel_hardware()

    return {
        "app": {"name": APP_NAME, "version": APP_VERSION},
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "host": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "architecture": platform.architecture()[0],
            "distribution": read_text("/etc/os-release", 5000),
            "kernel_cmdline": redact_kernel_cmdline(read_text("/proc/cmdline", 8000).strip()),
            "efi_present": Path("/sys/firmware/efi").exists(),
        },
        "cpu": {
            "identity": cpu,
            "lscpu": lscpu_text,
            "lscpu_error": lscpu_error,
            "lscpu_fields": lscpu_fields,
            "cpuinfo": cpuinfo_safe,
            "cpufreq": collect_cpufreq(),
            "cache": collect_cache_info(),
            "topology": kernel_hardware.get("cpu_topology", []),
        },
        "memory": {
            "meminfo": meminfo,
            "dmi_dimms": dimms,
            "generation": infer_memory_generation(dimms),
            "edac": collect_edac(),
            "numa": numa_text,
            "numa_error": numa_error,
            "spd_text": "",
            "spd_error": "Not scanned. Use the Read SPD button to request a read-only SPD scan.",
        },
        "platform": {
            "dmi_text": dmi_text,
            "dmi_error": dmi_error,
            "dmi_records": dmi_records,
            "acpi_tables": collect_acpi_tables(),
        },
        "gpu": collect_gpu_info(),
        "hardware": kernel_hardware,
        "drivers": collect_driver_inventory(),
        "profiles": collect_hardware_profiles(),
        "advanced": collect_advanced_inventory(privileged=False),
        "safe_controls": collect_safe_controls(),
        "network": collect_network_info(),
        "processes": collect_process_governor_snapshot(),
        "sensors": {
            "json": sensors_parsed,
            "text": sensors_text,
            "error": sensors_text_error or sensors_json_error,
            "hwmon": collect_hwmon(),
        },
        "kernel": {
            "pci": pci_text,
            "pci_error": pci_error,
            "usb": usb_text,
            "usb_error": usb_error,
            "modules": modules_text,
            "modules_error": modules_error,
            "vulnerabilities": collect_vulnerabilities(),
        },
        "msr": {
            "available": False,
            "reason": "Not scanned. The standard Linux msr module is configured to load at boot where available; use Deep Probe for allow-listed read-only telemetry.",
            "registers": {},
        },
        "diagnostics": [],
    }


def helper_path() -> Path:
    """Prefer the fixed PolicyKit executable; source-tree runs use the Python helper."""
    if PRIV_HELPER_WRAPPER.is_file():
        return PRIV_HELPER_WRAPPER
    if PRIV_HELPER.is_file():
        return PRIV_HELPER
    return Path(__file__).resolve().with_name("flash_vain_viewer_root.py")


def run_privileged_action(action: str, *arguments: str, timeout: int = 30) -> dict[str, Any]:
    """Run a fixed helper action; pkexec authorizes only the installed wrapper path."""
    helper = helper_path()
    if not helper.is_file():
        return {"error": f"Privileged helper not found: {helper}"}

    if helper.name == "root-helper":
        argv = [str(helper), action, *[str(item) for item in arguments]]
    else:
        python = "/usr/bin/python3"
        if not Path(python).exists():
            python = sys.executable
        argv = [python, str(helper), action, *[str(item) for item in arguments]]

    if os.geteuid() != 0:
        pkexec = shutil.which("pkexec")
        if not pkexec:
            return {"error": "pkexec is unavailable. Install polkitd and pkexec. The normal GUI does not require root."}
        argv.insert(0, pkexec)

    try:
        result = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"error": "The privileged probe timed out."}
    except OSError as exc:
        return {"error": str(exc)}

    if result.returncode != 0 and not result.stdout.strip():
        reason = result.stderr.strip() or "Authorization cancelled or the hardware helper failed."
        return {"error": reason}
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": result.stderr.strip() or "Privileged helper returned invalid JSON."}
    if result.returncode != 0 and not data.get("error"):
        data["error"] = result.stderr.strip() or f"Helper exited with {result.returncode}."
    return data


def format_dmi_summary(records: list[dict[str, Any]]) -> list[str]:
    titles = {0: "BIOS", 1: "System", 2: "Baseboard", 4: "Processor", 16: "Physical Memory Array"}
    lines: list[str] = []
    for record in records:
        type_id = record.get("type_id")
        if type_id not in titles:
            continue
        fields = record.get("fields", {})
        lines.append(f"[{titles[type_id]}]")
        lines.append(f"  {record.get('title', 'Information')}")
        preferred = (
            "Vendor", "Version", "Release Date", "Manufacturer", "Product Name",
            "Family", "Socket Designation", "Processor Family", "Max Capacity",
            "Number Of Devices", "Location", "Use", "Error Correction Type",
        )
        for key in preferred:
            value = fields.get(key)
            if value and value.lower() not in {"unknown", "not specified", "not applicable"}:
                lines.append(f"  {key}: {value}")
    return lines


def format_memory(snapshot: dict[str, Any]) -> list[str]:
    memory = snapshot.get("memory", {})
    meminfo = memory.get("meminfo", {})
    lines = [
        f"Detected memory generation: {memory.get('generation', 'Not exposed')}",
        "",
        "[Kernel memory totals]",
    ]
    for key in ("MemTotal", "MemAvailable", "MemFree", "Buffers", "Cached", "SwapTotal", "SwapFree"):
        if key in meminfo:
            lines.append(f"  {key}: {meminfo[key]}")
    dimms = memory.get("dmi_dimms", [])
    lines.extend(["", f"[SMBIOS DIMM devices: {len(dimms)}]"])
    if not dimms:
        lines.append("  No populated DIMMs were reported by SMBIOS.")
    for index, dimm in enumerate(dimms, 1):
        lines.extend([
            f"  DIMM {index} — {dimm.get('locator', 'Slot not identified')}",
            f"    Capacity: {dimm.get('size')}",
            f"    Type: {dimm.get('type')}",
            f"    SPD/firmware speed: {dimm.get('speed')}",
            f"    Configured speed: {dimm.get('configured_speed')}",
            f"    Manufacturer: {dimm.get('manufacturer')}",
            f"    Part number: {dimm.get('part_number')}",
            f"    Rank: {dimm.get('rank')}",
            f"    Configured voltage: {dimm.get('configured_voltage')}",
            f"    Form factor: {dimm.get('form_factor')}",
        ])
    spd_devices = memory.get("spd_devices", [])
    if spd_devices:
        lines.extend(["", f"[Kernel-exposed SPD EEPROM devices: {len(spd_devices)}]"])
        for item in spd_devices:
            lines.append(
                "  {device} | {generation} | {size_bytes} bytes | driver: {driver}".format(
                    device=item.get("device", "device not identified"),
                    generation=item.get("generation", "Unknown"),
                    size_bytes=item.get("size_bytes", 0),
                    driver=item.get("driver", "not exposed"),
                )
            )
    if memory.get("spd_modules"):
        lines.extend(["", "[SPD kernel module status]"])
        for module, status in sorted(memory["spd_modules"].items()):
            lines.append(f"  {module}: {status}")
    if memory.get("spd_text"):
        lines.extend(["", "[SPD decoder output]", memory["spd_text"]])
    else:
        lines.extend(["", "[SPD]", f"  {memory.get('spd_error', 'Not scanned')}"])
    lines.extend([
        "",
        "[Memory timing interpretation]",
        "  SMBIOS speed fields are firmware inventory, not guaranteed live controller timings.",
        "  decode-dimms reads module SPD data when the kernel exposes the EEPROM.",
        "  Active IMC timings, PMIC values and termination settings are platform-specific;",
        "  they are shown only when a supported kernel interface or decoder exposes them.",
    ])
    if memory.get("edac"):
        lines.extend(["", "[EDAC kernel memory-controller counters]"])
        for entry in memory["edac"]:
            lines.append(f"  {entry['path']}: {entry['value']}")
    if memory.get("numa"):
        lines.extend(["", "[NUMA topology]", memory["numa"]])
    elif memory.get("numa_error"):
        lines.extend(["", "[NUMA]", f"  {memory['numa_error']}"])
    return lines


def format_lshw_summary(tree: Any, max_nodes: int = 500) -> list[str]:
    """Render a compact, privacy-conscious summary of a sanitized lshw tree."""
    lines: list[str] = []
    visited = 0
    truncated = False
    shown_configuration = {"driver", "speed", "width", "cores", "threads", "latency", "clock", "firmware"}
    shown_fields = ("product", "vendor", "version", "businfo", "slot", "size", "capacity", "width", "clock")

    def walk(node: Any, depth: int) -> None:
        nonlocal visited, truncated
        if visited >= max_nodes:
            truncated = True
            return
        if isinstance(node, list):
            for child in node:
                walk(child, depth)
                if visited >= max_nodes:
                    truncated = True
                    break
            return
        if not isinstance(node, dict):
            return

        visited += 1
        indent = "  " * min(depth, 12)
        node_class = str(node.get("class") or "device")
        descriptor = node.get("description") or node.get("product") or node.get("vendor") or node_class
        lines.append(f"{indent}[{node_class}] {descriptor}")

        for key in shown_fields:
            value = node.get(key)
            if value not in (None, "", "unknown", "Unknown", "Not Specified"):
                lines.append(f"{indent}  {key}: {value}")

        configuration = node.get("configuration")
        if isinstance(configuration, dict):
            for key in sorted(shown_configuration):
                value = configuration.get(key)
                if value not in (None, ""):
                    lines.append(f"{indent}  {key}: {value}")

        children = node.get("children")
        if isinstance(children, list):
            for child in children:
                walk(child, depth + 1)
                if visited >= max_nodes:
                    truncated = True
                    break

    walk(tree, 0)
    if not lines:
        return ["No sanitized lshw hardware tree was returned."]
    if truncated:
        lines.append(f"... hardware tree limited to {max_nodes} nodes.")
    return lines


def render_report(snapshot: dict[str, Any], page: str) -> str:
    cpu = snapshot.get("cpu", {})
    identity = cpu.get("identity", {})
    host = snapshot.get("host", {})
    sections: list[str] = []

    def section(title: str, body: list[str] | str) -> None:
        content = body.splitlines() if isinstance(body, str) else body
        sections.append(f"━━━━━━━━━━  {title}  ━━━━━━━━━━")
        sections.extend(content or ["Not exposed"])

    if page == "Overview":
        mem = snapshot.get("memory", {})
        dimms = mem.get("dmi_dimms", [])
        total = mem.get("meminfo", {}).get("MemTotal", "Not exposed")
        section("SYSTEM", [
            f"OS: {host.get('system')} {host.get('release')}",
            f"Architecture: {host.get('machine')}",
            f"Kernel: {host.get('release')}",
            f"Firmware boot: {'UEFI directory present' if host.get('efi_present') else 'Legacy / not exposed'}",
        ])
        section("PROCESSOR", [
            f"Vendor: {identity.get('vendor')}",
            f"Model: {identity.get('model_name')}",
            f"Family / model / stepping: {identity.get('family')} / {identity.get('model')} / {identity.get('stepping')}",
            f"Microcode: {identity.get('microcode')}",
            f"Logical CPUs: {cpu.get('lscpu_fields', {}).get('CPU(s)', 'Not exposed')}",
            f"CPU architecture: {cpu.get('lscpu_fields', {}).get('Architecture', host.get('machine'))}",
        ])
        section("MEMORY", [
            f"Installed total: {total}",
            f"Detected generation: {mem.get('generation')}",
            f"Reported DIMM devices: {len(dimms)}",
            f"SMBIOS configured speed: {', '.join(sorted({d.get('configured_speed', '') for d in dimms if d.get('configured_speed') != 'Not exposed'})) or 'Not exposed'}",
        ])
        section("TELEMETRY STATUS", [
            f"Sensors: {'available' if snapshot.get('sensors', {}).get('text') else 'not exposed'}",
            f"PCI inventory: {'available' if snapshot.get('kernel', {}).get('pci') else 'not installed'}",
            f"SPD scan: {'complete' if mem.get('spd_text') else 'not scanned'}",
            f"MSR telemetry: {'available' if snapshot.get('msr', {}).get('available') else snapshot.get('msr', {}).get('reason', 'not scanned')}",
            "Access mode: read-only; administrator elevation is requested only for selected probes.",
        ])
        sections.append("Independent community viewer. Not affiliated with the VAIN website or its authors.")
    elif page == "CPU":
        section("CPU IDENTIFICATION", [
            f"Vendor: {identity.get('vendor')}",
            f"Vendor ID: {identity.get('vendor_id')}",
            f"Model: {identity.get('model_name')}",
            f"Family: {identity.get('family')}",
            f"Model: {identity.get('model')}",
            f"Stepping: {identity.get('stepping')}",
            f"Microcode: {identity.get('microcode')}",
        ])
        section("LSCPU", cpu.get("lscpu") or cpu.get("lscpu_error", "lscpu not installed"))
        advanced_cpu = snapshot.get("advanced", {}).get("cpu", {})
        cpuid_probe = advanced_cpu.get("cpuid", {})
        section("CPU-Z / CPUID EXTENDED IDENTIFICATION",
                cpuid_probe.get("output") or cpuid_probe.get("error", "CPUID utility or access not available."))
        feature_profile = snapshot.get("profiles", {}).get("cpu_features", {})
        feature_lines = [
            f"Logical CPU records: {feature_profile.get('logical_cpu_count', 0)}",
            f"Common feature flags: {len(feature_profile.get('common_features', []))}",
            f"Union of exposed flags: {len(feature_profile.get('union_features', []))}",
            "Common: " + " ".join(feature_profile.get("common_features", [])),
            "Union: " + " ".join(feature_profile.get("union_features", [])),
        ]
        for cpu_row in feature_profile.get("per_cpu", [])[:128]:
            feature_lines.append(
                f"CPU {cpu_row.get('cpu')}: {cpu_row.get('model_name')} | "
                f"{cpu_row.get('current_mhz')} MHz | {cpu_row.get('feature_count')} flags"
            )
        section("CPUID FEATURE FLAGS / PER-CPU IDENTITY", feature_lines)
        freq_lines: list[str] = []
        for row in cpu.get("cpufreq", []):
            freq_lines.append("  " + " | ".join(f"{key}: {value}" for key, value in row.items()))
        section("CPU FREQUENCY POLICY", freq_lines or "No cpufreq sysfs policy exposed.")
        cache_lines: list[str] = []
        for row in cpu.get("cache", []):
            cache_lines.append("  " + " | ".join(f"{key}: {value}" for key, value in row.items()))
        section("CACHE TOPOLOGY", cache_lines or "No cache topology exposed in sysfs.")
        topology_lines: list[str] = []
        for item in cpu.get("topology", []):
            details = item.get("topology", {})
            topology_lines.append(
                f"CPU {item.get('cpu')} | online={item.get('online')} | "
                f"package={details.get('physical_package_id', 'N/A')} | "
                f"die={details.get('die_id', 'N/A')} | cluster={details.get('cluster_id', 'N/A')} | "
                f"core={details.get('core_id', 'N/A')} | threads={details.get('thread_siblings_list', 'N/A')}"
            )
            for state in item.get("cpuidle", []):
                topology_lines.append(
                    f"  {state.get('name', state.get('state'))}: latency={state.get('latency', 'N/A')} µs | "
                    f"residency={state.get('residency', 'N/A')} µs | usage={state.get('usage', 'N/A')} | "
                    f"time={state.get('time', 'N/A')}"
                )
        section("LOGICAL CPU / HYBRID TOPOLOGY + IDLE STATES",
                topology_lines or "No CPU topology / cpuidle details exposed.")
    elif page == "Memory":
        section("MEMORY / DIMM / SPD", format_memory(snapshot))
        timing = snapshot.get("advanced", {}).get("memory_timing", {})
        section("VAIN VIEWER / LIVE MEMORY-CONTROLLER TIMINGS", [
            f"Status: {timing.get('status', 'Not exposed')}",
            timing.get("note", "Active primary/secondary/tertiary timings are not available through a generic Linux ABI."),
            "SPD data describes module capabilities and programmed profiles; it is not proof of the timings currently applied by the memory controller.",
            "DDR5 PMIC temperature/voltage channels appear only where firmware and a bound kernel driver expose them through hwmon.",
        ])
    elif page == "Governor":
        governor = snapshot.get("processes", {})
        process_lines: list[str] = []
        for item in governor.get("processes", []):
            process_lines.extend([
                f"{item['name']}  PID {item['pid']}  state={item['state']}  threads={item['threads']}",
                f"  CPU={item['processor']}  affinity={item['affinity']}  priority={item['priority']}  nice={item['nice']}",
                f"  I/O bytes: read={item['read_bytes']}  write={item['write_bytes']}",
                f"  OOM: score={item['oom_score']}  adjustment={item['oom_score_adj']}  saved rule={item['rule_profile']}",
            ])
            for thread in item.get("thread_details", []):
                process_lines.append(
                    f"    TID {thread['tid']} state={thread['state']} CPU={thread['processor']} "
                    f"priority={thread['priority']} nice={thread['nice']} affinity={thread['affinity']}"
                )
        section("CURRENT USER PROCESSES AND THREADS",
                process_lines or "No process/thread telemetry was returned for the current user.")
        rule_lines = [
            f"{rule['match']} → {rule['profile']}" for rule in governor.get("rules", [])
        ]
        section("SAVED PER-APPLICATION RULES",
                rule_lines or "No saved rules. Add a rule to create a per-user profile.")
        section("PROCESS DIRECTOR", [
            f"Rules file: {governor.get('rules_file', 'Not available')}",
            governor.get("rules_error", "") or "Rules file loaded and validated.",
            "The live process list is read-only. Adding/removing rules writes only this user's JSON file.",
            "The separate Process Director service applies saved rules to this user's new and existing threads.",
            "CPU priority and affinity are reversible; I/O and OOM metrics below are observations, not settings.",
        ])
    elif page == "GPU":
        gpu = snapshot.get("gpu", {})
        nvidia_lines: list[str] = []
        for index, row in enumerate(gpu.get("nvidia_smi", []), 1):
            nvidia_lines.append(f"GPU {index}: {row.get('name', 'Not exposed')}")
            for key, value in row.items():
                if key != "name":
                    nvidia_lines.append(f"  {key}: {value}")
        section("NVIDIA DRIVER TELEMETRY", nvidia_lines or
                gpu.get("nvidia_error", "No NVIDIA GPU or nvidia-smi telemetry exposed."))
        drm_lines: list[str] = []
        for item in gpu.get("drm_devices", []):
            drm_lines.extend([
                f"{item.get('card')} — {item.get('vendor_id')}:{item.get('device_id')}",
                f"  Driver: {item.get('driver')}",
            ])
            for key, value in item.get("telemetry", {}).items():
                drm_lines.append(f"  {key}: {value}")
            for sensor in item.get("hwmon", []):
                drm_lines.append(f"  {sensor['sensor']}: {sensor['raw_value']} (raw sysfs units)")
        section("KERNEL DRM GPU TELEMETRY", drm_lines or
                "No supported DRM GPU telemetry was exposed by the kernel.")
        advanced_gpu = snapshot.get("advanced", {})
        nvidia_advanced = advanced_gpu.get("nvidia_smi", {})
        nvidia_gpu_lines = []
        for index, row in enumerate(nvidia_advanced.get("gpus", []), 1):
            nvidia_gpu_lines.append(f"NVIDIA GPU {index}: " + row.get("name", "Not exposed"))
            nvidia_gpu_lines.extend(f"  {key}: {value}" for key, value in row.items() if key != "name")
        section("GPU-Z EXTENDED NVIDIA / VBIOS / VRAM / PCIE",
                nvidia_gpu_lines or nvidia_advanced.get("error", "Extended NVIDIA telemetry unavailable."))
        drm_gpu_lines = []
        for item in advanced_gpu.get("gpus", []):
            drm_gpu_lines.append(
                f"{item.get('card')} | {item.get('vendor')} {item.get('vendor_id')}:{item.get('device_id', 'N/A')} "
                f"| driver={item.get('driver', 'N/A')}"
            )
            drm_gpu_lines.extend(f"  {key}: {value}" for key, value in item.get("attributes", {}).items())
        section("DRM GPU IDENTITY / VBIOS / VRAM / FREQUENCY",
                drm_gpu_lines or "No additional DRM GPU data exposed.")
        profiles_data = snapshot.get("profiles", {})
        gpu_pci = [
            item for item in profiles_data.get("pci_devices", [])
            if str(item.get("class", "")).lower().startswith("0x03")
        ]
        gpu_pci_lines = []
        for item in gpu_pci:
            gpu_pci_lines.append(
                f"{item.get('bdf')} | {item.get('vendor', 'N/A')}:{item.get('device', 'N/A')} | "
                f"driver={item.get('driver', 'N/A')}"
            )
            gpu_pci_lines.append(
                f"  PCIe current: {item.get('current_link_speed', 'N/A')} {item.get('current_link_width', '')} | "
                f"maximum: {item.get('max_link_speed', 'N/A')} {item.get('max_link_width', '')}"
            )
            for key in ("subsystem_vendor", "subsystem_device", "revision", "numa_node"):
                if item.get(key):
                    gpu_pci_lines.append(f"  {key}: {item[key]}")
        section("GPU PCI ID / PCI EXPRESS LINK", gpu_pci_lines or
                "No class-03 PCI display devices with readable sysfs identity were exposed.")
        api_lines = []
        for api, detail in profiles_data.get("graphics_apis", {}).items():
            api_lines.append(f"{api}: {'available' if detail.get('available') else 'not installed'}")
            if detail.get("summary"):
                api_lines.extend("  " + line for line in detail["summary"].splitlines()[:60])
            if detail.get("error"):
                api_lines.append("  diagnostic: " + detail["error"])
        section("GRAPHICS API / COMPUTE RUNTIMES", api_lines or
                "No OpenGL, Vulkan or OpenCL utility results are available.")
        section("CONTROL BOUNDARY", [
            "This page reads GPU inventory, clocks, temperature, utilization, VRAM and power telemetry where supported.",
            "It does not set clocks, voltage, fan curves, power limits, driver registry options or display modes.",
            "GPU control interfaces are vendor- and driver-specific; unsupported values remain unavailable.",
        ])
    elif page == "Hardware Profiles":
        profile = snapshot.get("profiles", {})
        cpu_features = profile.get("cpu_features", {})
        cpu_lines = [
            f"Logical CPUs parsed: {cpu_features.get('logical_cpu_count', 0)}",
            f"Common CPU flags: {len(cpu_features.get('common_features', []))}",
            f"Union CPU flags: {len(cpu_features.get('union_features', []))}",
            "Common flags: " + " ".join(cpu_features.get("common_features", [])),
            "Union flags: " + " ".join(cpu_features.get("union_features", [])),
        ]
        for feature, cpu_ids in cpu_features.get("heterogeneous_features", {}).items():
            cpu_lines.append(f"{feature}: present on CPU(s) {', '.join(map(str, cpu_ids))}")
        section("CPU CAPABILITIES / CPUID FEATURE MATRIX", cpu_lines)

        pci_lines = []
        for item in profile.get("pci_devices", [])[:256]:
            pci_lines.append(
                f"{item.get('bdf')} | class={item.get('class', 'N/A')} | "
                f"{item.get('vendor', 'N/A')}:{item.get('device', 'N/A')} | "
                f"subsystem={item.get('subsystem_vendor', 'N/A')}:{item.get('subsystem_device', 'N/A')} | "
                f"driver={item.get('driver', 'N/A')}"
            )
            link_fields = (
                ("current", item.get("current_link_speed"), item.get("current_link_width")),
                ("maximum", item.get("max_link_speed"), item.get("max_link_width")),
            )
            for label, speed, width in link_fields:
                if speed or width:
                    pci_lines.append(f"  PCIe {label}: {speed or 'N/A'} {width or ''}")
            for key in ("revision", "numa_node", "local_cpulist", "power_state", "runtime_status"):
                if item.get(key):
                    pci_lines.append(f"  {key}: {item[key]}")
        section("PCI DEVICE / SUBVENDOR / NEGOTIATED LINK INVENTORY",
                pci_lines or "No PCI sysfs device entries were exposed.")

        audio = profile.get("audio", {})
        audio_lines = [
            f"ALSA cards: {audio.get('card_count', 0)}",
            f"PCM endpoints: {audio.get('pcm_count', 0)}",
        ]
        for item in audio.get("cards", []):
            audio_lines.append(
                f"Card {item.get('index')} [{item.get('id')}] | {item.get('driver')} | {item.get('name')}"
            )
        for item in audio.get("pcm_devices", []):
            audio_lines.append(
                f"  PCM {item.get('device')} | {item.get('name')} | {item.get('capabilities')}"
            )
        section("AUDIO / ALSA CONTROLLER INVENTORY",
                audio_lines if audio.get("available") else "No ALSA card or PCM inventory exposed.")

        api_lines = []
        for api, detail in profile.get("graphics_apis", {}).items():
            api_lines.append(f"{api}: {'available' if detail.get('available') else 'not installed'}")
            if detail.get("summary"):
                api_lines.extend("  " + line for line in detail["summary"].splitlines()[:80])
            if detail.get("error"):
                api_lines.append("  diagnostic: " + detail["error"])
        section("OPENGL / VULKAN / OPENCL RUNTIME INVENTORY",
                api_lines or "No graphics runtime diagnostics available.")

        tools = [
            f"{item.get('name')}: {'installed' if item.get('available') else 'not installed'}"
            + (f" ({item.get('path')})" if item.get("path") else "")
            for item in profile.get("optional_tools", [])
        ]
        section("OPTIONAL HARDWARE / DIAGNOSTIC TOOLS", tools)
        section("DATA SOURCE / SAFETY", [
            "CPU flags are parsed per logical CPU; common and union sets expose hybrid or feature differences.",
            "PCIe link speed and width come from kernel sysfs attributes, not raw PCI configuration-space reads.",
            "Audio inventory comes from /proc/asound. It does not open capture/playback streams.",
            "OpenGL, Vulkan and OpenCL summaries use fixed read-only diagnostic commands when installed.",
            "Unique serial numbers, UUIDs, MAC addresses and IP addresses are excluded from these summaries.",
            "No benchmark or stress workload is started automatically. Optional tools are shown as available only.",
        ])
    elif page == "Safe Controls":
        safe_controls = snapshot.get("safe_controls", {})
        cpu_lines = []
        for policy in safe_controls.get("cpufreq", []):
            cpu_lines.append(
                f"policy{policy.get('policy')} | CPUs={policy.get('affected_cpus', 'N/A')} | "
                f"governor={policy.get('governor', 'N/A')} | "
                f"frequency={policy.get('min_khz', 'N/A')}..{policy.get('max_khz', 'N/A')} kHz"
            )
            if policy.get("available"):
                cpu_lines.append(
                    "  hardware range="
                    f"{policy.get('hardware_min_khz', 'N/A')}..{policy.get('hardware_max_khz', 'N/A')} kHz | "
                    "governors=" + " ".join(policy.get("available_governors", []))
                )
            elif policy.get("error"):
                cpu_lines.append("  " + policy["error"])
        section("CPU FREQUENCY POLICY — KERNEL-VALIDATED SETTINGS",
                cpu_lines or "No CPUFreq policy controls are exposed by the active kernel.")
        pci_lines = [
            f"{item.get('bdf')} | driver={item.get('driver', 'N/A')} | "
            f"runtime={item.get('runtime_status', 'N/A')} | control={item.get('control', 'N/A')}"
            for item in safe_controls.get("pci_runtime_power", [])
        ]
        section("PCI RUNTIME POWER MANAGEMENT — AUTO / ON ONLY",
                pci_lines or "No PCI runtime-PM control attributes are exposed.")
        section("RAW HARDWARE ACCESS BOUNDARY", [
            "MSR writes: not provided. CPU performance is controlled through kernel CPUFreq policies.",
            "Generic I/O-port access: not provided. Use the bound serial/GPIO/SPI/I2C device driver.",
            "Physical-memory mapping: not provided. Device memory is owned by its specific Linux driver.",
            "Raw PCI configuration writes: not provided. This page offers only PCI runtime-PM auto/on.",
            "Changes require administrator authentication and are limited to interfaces advertised by the running kernel.",
            "CPU frequency values are validated against the policy's hardware min/max; governors must be advertised by that policy.",
            "PCI runtime power control accepts only 'auto' or 'on'. It does not detach drivers, reset devices or change PCI config space.",
        ])
        section("CONTROL CHANGE SAFETY", safe_controls.get("policy", [
            "Only explicit, validated Linux subsystem settings are writable.",
            "No arbitrary register, I/O-port, PCI or physical-memory addresses are accepted.",
        ]))
    elif page == "Network":
        network = snapshot.get("network", {})
        interfaces = network.get("interfaces", [])
        overview: list[str] = []
        details: list[str] = []
        for item in interfaces:
            overview.extend([
                f"{item['name']} — {item['driver']}",
                f"  Link: {item['operstate']} | carrier={item['carrier']} | speed={item['speed_mbps']} Mb/s | duplex={item['duplex']}",
                f"  MTU: {item['mtu']} | RX queues: {item['rx_queues']} | TX queues: {item['tx_queues']}",
            ])
            details.append(f"[{item['name']}]")
            for title, field in (
                ("DRIVER", "driver_info"),
                ("CHANNELS", "channels"),
                ("RINGS", "rings"),
                ("INTERRUPT COALESCING", "coalescing"),
                ("PAUSE", "pause"),
                ("ENERGY EFFICIENT ETHERNET", "eee"),
                ("OFFLOAD FEATURES", "features"),
            ):
                value = item.get(field, {})
                details.append(f"  {title}")
                if isinstance(value, dict) and value:
                    for key, setting in value.items():
                        details.append(f"    {key}: {setting}")
                else:
                    details.append(f"    {item.get(field + '_error', 'Not exposed')}")
        section("NETWORK ADAPTERS", overview or "No network interfaces were found.")
        section("DRIVER FEATURES AND DEVICE QUEUES",
                details or network.get("ethtool_error", "No ethtool data is available."))
        section("CONTROL BOUNDARY", [
            "This page inventories current driver settings only.",
            "It does not disable offloads, change interrupt moderation, resize rings, alter RSS or reset a network link.",
            "Blank/unsupported properties are driver limitations, not missing universal settings.",
            "MAC and IP addresses are intentionally omitted from the report.",
        ])
    elif page == "Platform":
        platform_info = snapshot.get("platform", {})
        section("BIOS / BOARD / PROCESSOR / MEMORY FIRMWARE DATA",
                format_dmi_summary(platform_info.get("dmi_records", [])))
        section("SMBIOS DIAGNOSTIC", platform_info.get("dmi_error", "") or
                "SMBIOS table decoded.")
        lshw_tree = platform_info.get("lshw_tree", {})
        section("ROOT HARDWARE INVENTORY (SANITIZED LSHW)",
                format_lshw_summary(lshw_tree) if lshw_tree else
                platform_info.get("lshw_error", "Run Deep Probe to request the full sanitized hardware tree."))
        section("ACPI TABLES", platform_info.get("acpi_tables", []) or
                "ACPI table directory unavailable.")
    elif page == "Sensors":
        sensor = snapshot.get("sensors", {})
        section("LM-SENSORS", sensor.get("text") or sensor.get("error", "lm-sensors not installed"))
        hwmon_lines = [
            f"{item['chip']} | {item['label']}: {item['value']} ({item['unit']})"
            for item in sensor.get("hwmon", [])
        ]
        section("KERNEL HWMON SYSFS", hwmon_lines or
                "No standard hwmon readings are currently exposed by loaded kernel drivers.")
        section("RAW SENSORS JSON", json.dumps(sensor.get("json", {}), indent=2, ensure_ascii=False))
        tree_lines = []
        for chip in snapshot.get("advanced", {}).get("hwmon", []):
            tree_lines.append(f"[{chip.get('chip')} / {chip.get('sysfs')}]")
            for channel in chip.get("channels", []):
                label = channel.get("label") or f"{channel.get('type')}{channel.get('index')}"
                tree_lines.append(f"  {label} ({channel.get('type')})")
                for key, value in channel.get("formatted", {}).items():
                    tree_lines.append(f"    {key}: {value}")
                for key, value in channel.get("attributes", {}).items():
                    if key not in {"input", "average"}:
                        tree_lines.append(f"    {key}: {value}")
        section("HWiNFO-STYLE HIERARCHICAL SENSOR TREE", tree_lines or
                "No additional hwmon channels are exposed by the loaded kernel drivers.")
    elif page == "PCI / Kernel":
        kernel = snapshot.get("kernel", {})
        section("PCI DEVICES / DRIVER BINDINGS", kernel.get("pci") or kernel.get("pci_error", "pciutils not installed"))
        section("USB DEVICES", kernel.get("usb") or kernel.get("usb_error", "usbutils not installed"))
        section("LOADED KERNEL MODULES", kernel.get("modules") or kernel.get("modules_error", "lsmod unavailable"))
        section("CPU SECURITY VULNERABILITY STATUS",
                [f"{key}: {value}" for key, value in kernel.get("vulnerabilities", {}).items()] or
                "Kernel vulnerability status interface unavailable.")
        section("AUTOMATIC TELEMETRY DRIVER STATUS",
                [f"{name}: {status}" for name, status in sorted(kernel.get("telemetry_modules", {}).items())] or
                "No additional telemetry module status was returned.")
        section("EDAC / MEMORY CONTROLLER", format_memory(snapshot)[-30:])
    elif page == "HWiNFO":
        advanced = snapshot.get("advanced", {})
        access = advanced.get("kernel_access", {})
        section("KERNEL / PRIVILEGE / HARDWARE ACCESS", [
            f"Effective UID: {access.get('effective_uid', 'Not exposed')}",
            f"Root process: {access.get('is_root', False)}",
            f"Effective capabilities: {access.get('cap_eff', 'Not exposed')}",
            *[f"{name}: {'available' if enabled else 'not granted'}"
              for name, enabled in access.get("capabilities", {}).items()],
            f"Kernel lockdown: {access.get('lockdown', 'Not exposed')}",
            *[f"{name}: {'present' if present else 'not present'}"
              for name, present in access.get("interfaces", {}).items()],
            *[f"Kernel module {name}: {'loaded' if loaded else 'not loaded'}"
              for name, loaded in access.get("loaded_modules", {}).items()],
            access.get("access_note", ""),
        ])
        cpu_probe = advanced.get("cpu", {})
        section("CPU-Z / PROCESSOR IDENTIFICATION", [
            "lscpu JSON:",
            json.dumps(cpu_probe.get("lscpu", {}).get("json", {}), indent=2, ensure_ascii=False),
            "CPUID:",
            cpu_probe.get("cpuid", {}).get("output") or cpu_probe.get("cpuid", {}).get("error", "Not exposed"),
        ])
        sensor_lines = []
        for chip in advanced.get("hwmon", []):
            sensor_lines.append(f"[{chip.get('chip')} / {chip.get('sysfs')}]")
            for channel in chip.get("channels", []):
                sensor_lines.append(
                    f"  {channel.get('label') or channel.get('type') + str(channel.get('index'))}"
                )
                sensor_lines.extend(
                    f"    {key}: {value}" for key, value in channel.get("formatted", {}).items()
                )
                sensor_lines.extend(
                    f"    {key}: {value}" for key, value in channel.get("attributes", {}).items()
                    if key not in {"input", "average"}
                )
        section("HWiNFO / HIERARCHICAL HARDWARE SENSOR TREE",
                sensor_lines or "No additional hwmon channels exposed.")
        nvidia = advanced.get("nvidia_smi", {})
        gpu_lines = []
        for index, device in enumerate(nvidia.get("gpus", []), 1):
            gpu_lines.append(f"NVIDIA GPU {index}: {device.get('name', 'Not exposed')}")
            gpu_lines.extend(f"  {key}: {value}" for key, value in device.items() if key != "name")
        for device in advanced.get("gpus", []):
            gpu_lines.append(
                f"{device.get('card')} | {device.get('vendor')} {device.get('vendor_id')}:{device.get('device_id', 'N/A')} "
                f"| driver={device.get('driver', 'N/A')}"
            )
            gpu_lines.extend(f"  {key}: {value}" for key, value in device.get("attributes", {}).items())
        section("GPU-Z / GPU IDENTITY / VBIOS / PCIe / VRAM",
                gpu_lines or nvidia.get("error", "No GPU telemetry exposed."))
        pci_usb = advanced.get("pci_usb", {})
        section("PCI EXPRESS / DEVICE CAPABILITIES",
                pci_usb.get("pci", {}).get("output") or pci_usb.get("pci", {}).get("error", "lspci data unavailable."))
        section("USB TOPOLOGY",
                pci_usb.get("usb_topology", {}).get("output") or
                pci_usb.get("usb_topology", {}).get("error", "USB topology unavailable."))
        storage = advanced.get("storage_health", {})
        storage_lines = []
        for device in storage.get("devices", []):
            storage_lines.append(f"[{device.get('device')}]")
            storage_lines.append(device.get("report") or device.get("error", "SMART report unavailable."))
        section("STORAGE / SMART / NVME HEALTH",
                storage_lines or storage.get("reason", "No privileged storage health report returned."))
        timing = advanced.get("memory_timing", {})
        section("VAIN VIEWER / LIVE MEMORY CONTROLLER",
                [f"Status: {timing.get('status', 'Not exposed')}",
                 timing.get("note", "Platform-specific memory-controller interfaces are required.")])
        section("ACCESS MODEL", [
            "This page combines read-only kernel sysfs/procfs telemetry with fixed diagnostic probes.",
            "Administrator access expands the available read-only inventory; it does not bypass kernel lockdown or missing drivers.",
            "The application does not perform arbitrary PCI/MSR writes, raw port I/O, /dev/mem access, SPD writes, DMA remapping or driver detachment.",
            "Missing metrics remain Not exposed; they are never simulated.",
        ])
    elif page == "MSR":
        msr = snapshot.get("msr", {})
        section("ALLOW-LISTED MSR READINGS", [
            f"Status: {msr.get('reason', 'readings available')}",
            f"CPU vendor: {msr.get('cpu_vendor', identity.get('vendor', 'Not exposed'))}",
            f"CPU family: {msr.get('cpu_family', identity.get('family', 'Not exposed'))}",
            f"Scope: {msr.get('scope', 'Not scanned')}",
            "",
            *[f"{name}: {value}" for name, value in msr.get("registers", {}).items()],
        ])
        per_cpu_lines: list[str] = []
        for register_name, cpu_values in msr.get("per_cpu", {}).items():
            per_cpu_lines.append(f"[{register_name}]")
            if isinstance(cpu_values, dict):
                per_cpu_lines.extend(
                    f"  CPU {cpu_id}: {value}" for cpu_id, value in sorted(
                        cpu_values.items(), key=lambda item: int(item[0]) if item[0].isdigit() else 10**9
                    )
                )
        section("PER-LOGICAL-CPU MSR TELEMETRY",
                per_cpu_lines or "No per-logical-CPU MSR readings were returned.")
        section("BOUNDARY", [
            "The helper issues reads only for a fixed vendor-gated register allow-list.",
            "Package/status readings are shown for CPU 0; approved per-core counters are sampled on online logical CPUs.",
            "No arbitrary MSR address input, wrmsr, PCI writes, port I/O or /dev/mem access is provided.",
            "If a register is unsupported or blocked, it is reported as unavailable.",
        ])
    elif page == "Kernel Access":
        hardware = snapshot.get("hardware", {})
        driver_data = snapshot.get("flash_vain_ro_driver", {})
        driver_lines = [
            f"Availability: {'loaded' if driver_data.get('available') else 'unavailable'}",
            f"Device: /dev/flash-vain-ro",
            f"Report format: {driver_data.get('format', 'Not exposed')}",
            f"CPU vendor: {driver_data.get('vendor', 'Not exposed')}",
            f"Family / model / stepping: {driver_data.get('family', 'N/A')} / "
            f"{driver_data.get('model', 'N/A')} / {driver_data.get('stepping', 'N/A')}",
        ]
        for row in driver_data.get("per_cpu", [])[:256]:
            driver_lines.append(
                f"CPU {row.get('cpu', 'N/A')}: APERF={row.get('aperf', 'N/A')} | "
                f"MPERF={row.get('mperf', 'N/A')} | "
                f"thermal={row.get('thermal_status', 'not applicable')}"
            )
        if not driver_data.get("available"):
            driver_lines.append(driver_data.get("reason", "No driver report was returned."))
        if driver_data.get("status"):
            driver_lines.append(f"Driver status: {driver_data['status']}")
        section("FLASH VAIN READ-ONLY KERNEL DRIVER", driver_lines)
        thermal = hardware.get("thermal", {})
        thermal_lines: list[str] = []
        for zone in thermal.get("zones", []):
            temperature = (
                f"{zone['temperature_c']} °C" if "temperature_c" in zone
                else f"{zone.get('temp_millidegrees_c', 'N/A')} m°C"
            )
            thermal_lines.append(
                f"{zone.get('zone')} | {zone.get('type', 'unknown')} | {temperature} | "
                f"mode={zone.get('mode', 'N/A')} | policy={zone.get('policy', 'N/A')}"
            )
            for trip in zone.get("trip_points", []):
                thermal_lines.append(
                    f"  trip {trip.get('index')}: {trip.get('type', 'unknown')} "
                    f"{trip.get('temp_millidegrees_c', 'N/A')} m°C | hysteresis={trip.get('hyst', 'N/A')}"
                )
        section("THERMAL ZONES / TRIP POINTS", thermal_lines or "No thermal-zone attributes exposed.")
        cooling_lines = [
            f"{item.get('device')} | {item.get('type', 'unknown')} | state={item.get('cur_state', 'N/A')}/{item.get('max_state', 'N/A')}"
            for item in thermal.get("cooling_devices", [])
        ]
        section("COOLING DEVICES", cooling_lines or "No cooling devices exposed.")

        powercap_lines: list[str] = []
        for zone in hardware.get("powercap", []):
            powercap_lines.append(
                f"{zone.get('path')} | {zone.get('name', zone.get('zone'))} | "
                f"energy={zone.get('energy_uj', 'N/A')} µJ | range={zone.get('max_energy_range_uj', 'N/A')} µJ | "
                f"power={zone.get('power_uw', 'N/A')} µW"
            )
            for constraint in zone.get("constraints", []):
                powercap_lines.append(
                    f"  {constraint.get('name', 'constraint')} | limit={constraint.get('power_limit_uw', 'N/A')} µW | "
                    f"window={constraint.get('time_window_us', 'N/A')} µs"
                )
        section("POWER CAPPING / RAPL ENERGY COUNTERS", powercap_lines or "No powercap/RAPL zones exposed.")
        storage_lines: list[str] = []
        for device in hardware.get("storage", []):
            storage_lines.append(
                f"{device.get('device')} | {device.get('model', 'model not exposed')} | "
                f"{device.get('driver', 'driver not exposed')} | capacity={device.get('capacity_bytes', 'N/A')} bytes"
            )
            if device.get("queue"):
                storage_lines.append("  queue: " + ", ".join(
                    f"{key}={value}" for key, value in device["queue"].items()
                ))
        section("BLOCK DEVICES / QUEUE GEOMETRY", storage_lines or "No block device sysfs entries exposed.")
        nvme_lines = [
            f"{item.get('controller')} | model={item.get('model', 'N/A')} | firmware={item.get('firmware_rev', 'N/A')} | "
            f"type={item.get('cntrltype', 'N/A')} | transport={item.get('transport', 'N/A')}"
            for item in hardware.get("nvme", [])
        ]
        section("NVME CONTROLLERS (SERIAL OMITTED)", nvme_lines or "No NVMe controller metadata exposed.")
        supply_lines = []
        for supply in hardware.get("power_supplies", []):
            values = supply.get("properties", {})
            supply_lines.append(f"{supply.get('supply')} | " + " | ".join(
                f"{name}={item.get('value')} {item.get('unit', '')}".strip()
                for name, item in values.items()
            ))
        section("POWER SUPPLIES / BATTERY TELEMETRY", supply_lines or "No power-supply devices exposed.")
        iio_lines = []
        for device in hardware.get("iio", []):
            iio_lines.append(f"{device.get('device')} | {device.get('name', 'unnamed IIO device')}")
            iio_lines.extend(f"  {key}: {value}" for key, value in device.get("attributes", {}).items())
        section("INDUSTRIAL I/O SENSORS", iio_lines or "No IIO devices/channels exposed.")
        pmu_lines = []
        for pmu in hardware.get("pmus", []):
            pmu_lines.append(
                f"{pmu.get('pmu')} | type={pmu.get('type', 'N/A')} | cpus={pmu.get('cpus', pmu.get('cpumask', 'N/A'))}"
            )
            pmu_lines.extend(f"  event {key}: {value}" for key, value in pmu.get("events", {}).items())
            pmu_lines.extend(f"  format {key}: {value}" for key, value in pmu.get("format", {}).items())
        section("PERFORMANCE MONITORING UNITS (DISCOVERY ONLY)", pmu_lines or "No PMU sysfs devices exposed.")
        bus_lines = []
        for bus in hardware.get("buses", []):
            bus_lines.append(f"{bus.get('bus')}: {bus.get('device_count')} device(s)")
            for device in bus.get("devices", []):
                bus_lines.append(
                    f"  {device.get('name')} | driver={device.get('driver', 'unbound / not exposed')} | "
                    f"vendor={device.get('vendor', 'N/A')} | device={device.get('device_id', device.get('product_id', 'N/A'))}"
                )
        section("KERNEL BUS ENUMERATION / DRIVER BINDINGS", bus_lines or "No additional bus device entries exposed.")
        iommu_lines = []
        for group in hardware.get("iommu_groups", []):
            iommu_lines.append(f"IOMMU group {group.get('group')}: {len(group.get('devices', []))} device(s)")
            iommu_lines.extend(
                f"  {device.get('device')} | {device.get('driver', 'unbound')} | "
                f"{device.get('vendor', 'N/A')}:{device.get('device_id', 'N/A')}"
                for device in group.get("devices", [])
            )
        section("IOMMU GROUP TOPOLOGY (NO DMA MAPPING)", iommu_lines or "No IOMMU groups exposed.")
        numa_lines = []
        for node in hardware.get("numa", []):
            numa_lines.append(
                f"{node.get('node')} | CPUs={node.get('cpulist', 'N/A')} | distance={node.get('distance', 'N/A')}"
            )
            numa_lines.extend("  " + line for line in node.get("meminfo", "").splitlines())
            for huge in node.get("hugepages", []):
                numa_lines.append("  hugepages " + huge.get("page_size", "") + " | " +
                                  ", ".join(f"{key}={value}" for key, value in huge.items() if key != "page_size"))
        section("NUMA NODES / MEMORY LOCALITY", numa_lines or "No NUMA node attributes exposed.")
        interrupt_info = hardware.get("interrupts", {})
        interrupt_lines = []
        for title, field in (("HARDWARE IRQ", "interrupts"), ("SOFTIRQ", "softirqs")):
            interrupt_lines.append(f"[{title}]")
            for row in interrupt_info.get(field, [])[:160]:
                interrupt_lines.append(
                    f"{row.get('label')}: total={row.get('total')} | "
                    + " ".join(f"{cpu}={count}" for cpu, count in row.get("counts", {}).items())
                    + f" | {row.get('description', '')}"
                )
        section("INTERRUPT / SOFTIRQ COUNTERS", interrupt_lines or "No interrupt counters exposed.")
        pressure = hardware.get("pressure", {})
        pressure_lines = [f"{name}: {value}" for name, value in pressure.items()]
        section("PRESSURE STALL INFORMATION", pressure_lines or "PSI not exposed by this kernel.")
        connectors = []
        for item in hardware.get("display_connectors", []):
            connectors.append(
                f"{item.get('connector')} | status={item.get('status')} | enabled={item.get('enabled', 'N/A')} | "
                f"DPMS={item.get('dpms', 'N/A')}"
            )
            connectors.extend(f"  mode: {mode}" for mode in item.get("modes", []))
        section("DISPLAY CONNECTORS / MODE LIST", connectors or "No DRM display connector sysfs attributes exposed.")
        env = hardware.get("kernel_environment", {})
        env_lines = [
            f"Lockdown: {env.get('lockdown', 'Not exposed')}",
            f"Kernel taint flags: {env.get('kernel_tainted', 'Not exposed')}",
            f"perf_event_paranoid: {env.get('perf_event_paranoid', 'Not exposed')}",
            f"Kernel config source: {env.get('config_file', 'Not exposed')}",
        ]
        env_lines.extend(f"{key}: {value}" for key, value in env.get("config_options", {}).items())
        section("KERNEL CONFIGURATION / ACCESS RESTRICTIONS", env_lines)
        section("ACCESS MODEL", [
            "The kernel uses subsystem-specific ABIs, not one universal hardware-access API.",
            "This page reads selected sysfs/procfs attributes. It does not write sysfs controls or open MMIO/device nodes.",
            "PMU discovery lists advertised events only; it does not start counters or collect process performance data.",
            "IOMMU groups are topology metadata; the Viewer does not map DMA memory or detach device drivers.",
            "Values depend on firmware, kernel configuration, driver binding, hardware support and permissions.",
            "Unstable debugfs internals, raw MMIO, PCI configuration writes, port I/O and /dev/mem are not used.",
            "arbitrary MSR selection is not exposed; the optional FLASH module reads only its compiled-in CPU telemetry allow-list.",
            "I/O-port access and physical-memory mapping are not provided by the compatibility layer.",
        ])
    else:
        return json.dumps(snapshot, indent=2, ensure_ascii=False)
    return "\n".join(sections)


if tk is not None:

    class VainViewerApp(tk.Tk):
        def __init__(self) -> None:
            super().__init__()
            self.title(f"{APP_NAME} {APP_VERSION}")
            self.geometry("1280x820")
            self.minsize(1000, 660)
            self.configure(bg=BG)
            self.snapshot: dict[str, Any] = {}
            self.current_page = "Overview"
            self.busy = False
            self._worker_results: queue.Queue[tuple[Any, str | None]] = queue.Queue()
            self.status_var = tk.StringVar(value="INITIALIZING")
            self._build_ui()
            # Poll results from the main Tk event loop. Worker threads never touch Tk,
            # including during the interval before mainloop() has started.
            self.after(80, self._drain_worker_results)
            self.start_scan()

        def _build_ui(self) -> None:
            self.grid_columnconfigure(1, weight=1)
            self.grid_rowconfigure(0, weight=1)

            sidebar = tk.Frame(self, bg=SIDEBAR, width=228, highlightthickness=1,
                               highlightbackground=BORDER)
            sidebar.grid(row=0, column=0, sticky="ns")
            sidebar.grid_propagate(False)

            logo = tk.Frame(sidebar, bg=SIDEBAR)
            logo.pack(fill="x", padx=20, pady=(22, 8))
            tk.Label(logo, text="FLASH", bg=SIDEBAR, fg=ACCENT,
                     font=("DejaVu Sans", 10, "bold")).pack(anchor="w")
            tk.Label(logo, text="VAIN VIEWER", bg=SIDEBAR, fg=TEXT,
                     font=("DejaVu Sans", 19, "bold")).pack(anchor="w", pady=(1, 0))
            tk.Label(logo, text="LINUX HARDWARE TELEMETRY", bg=SIDEBAR, fg=MUTED,
                     font=("DejaVu Sans", 8)).pack(anchor="w", pady=(4, 0))

            tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=16, pady=(16, 14))
            self.nav_buttons: dict[str, tk.Button] = {}
            for page in ("Overview", "CPU", "GPU", "Memory", "Hardware Profiles", "HWiNFO", "Network", "Safe Controls", "Governor", "Platform", "Sensors", "PCI / Kernel", "Kernel Access", "MSR", "Raw Report"):
                button = tk.Button(
                    sidebar, text="   " + page.upper(), anchor="w",
                    command=lambda selected=page: self.show_page(selected),
                    relief="flat", borderwidth=0, padx=10, pady=11,
                    bg=SIDEBAR, fg=MUTED, activebackground=PANEL_2,
                    activeforeground=TEXT, font=("DejaVu Sans", 9, "bold"),
                    cursor="hand2",
                )
                button.pack(fill="x", padx=10, pady=2)
                self.nav_buttons[page] = button

            spacer = tk.Frame(sidebar, bg=SIDEBAR)
            spacer.pack(fill="both", expand=True)
            tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=16, pady=(8, 10))
            tk.Label(sidebar, text="READ-ONLY TELEMETRY", bg=SIDEBAR, fg=GREEN,
                     font=("DejaVu Sans", 8, "bold")).pack(anchor="w", padx=20)
            tk.Label(sidebar, text="Independent community build", bg=SIDEBAR, fg=MUTED,
                     font=("DejaVu Sans", 8)).pack(anchor="w", padx=20, pady=(4, 16))

            main = tk.Frame(self, bg=BG)
            main.grid(row=0, column=1, sticky="nsew")
            main.grid_columnconfigure(0, weight=1)
            main.grid_rowconfigure(2, weight=1)

            header = tk.Frame(main, bg=BG)
            header.grid(row=0, column=0, sticky="ew", padx=26, pady=(20, 12))
            header.grid_columnconfigure(0, weight=1)
            left = tk.Frame(header, bg=BG)
            left.grid(row=0, column=0, sticky="w")
            self.page_title = tk.Label(left, text="HARDWARE OVERVIEW", bg=BG, fg=TEXT,
                                       font=("DejaVu Sans", 18, "bold"))
            self.page_title.pack(anchor="w")
            tk.Label(left, text="CPU  /  MEMORY  /  FIRMWARE  /  KERNEL  /  SENSORS",
                     bg=BG, fg=MUTED, font=("DejaVu Sans", 8)).pack(anchor="w", pady=(4, 0))

            actions = tk.Frame(header, bg=BG)
            actions.grid(row=0, column=1, sticky="e")
            self._button(actions, "REFRESH", self.start_scan, ACCENT, BG).pack(side="left", padx=4)
            self.hardware_action_buttons = [
                self._button(actions, "DEEP PROBE  ROOT", self.deep_probe, PANEL_2, TEXT),
                self._button(actions, "READ SPD", self.read_spd, PANEL_2, TEXT),
                self._button(actions, "LOAD MSR", self.load_msr, PANEL_2, AMBER),
            ]
            for button in self.hardware_action_buttons:
                button.pack(side="left", padx=4)
            self.governor_action_buttons = [
                self._button(actions, "ADD RULE", self.add_process_rule, PANEL_2, TEXT),
                self._button(actions, "REMOVE RULE", self.remove_process_rule, PANEL_2, TEXT),
                self._button(actions, "APPLY RULES", self.apply_process_rules, AMBER, BG),
            ]
            self.safe_control_action_buttons = [
                self._button(actions, "SET CPU POLICY", self.set_cpu_policy, PANEL_2, TEXT),
                self._button(actions, "SET PCI RUNTIME PM", self.set_pci_runtime_power, AMBER, BG),
            ]
            self._button(actions, "EXPORT", self.export_report, PANEL_2, TEXT).pack(side="left", padx=4)

            self.status_bar = tk.Frame(main, bg=PANEL, highlightthickness=1,
                                       highlightbackground=BORDER)
            self.status_bar.grid(row=1, column=0, sticky="ew", padx=26, pady=(0, 0))
            tk.Label(self.status_bar, textvariable=self.status_var, bg=PANEL, fg=GREEN,
                     font=("DejaVu Sans", 8, "bold")).pack(side="left", padx=12, pady=8)
            tk.Label(self.status_bar, text="INVENTORY: READ-ONLY   ·   SAFE CONTROLS: KERNEL-VALIDATED   ·   PRIVILEGE: POLICYKIT",
                     bg=PANEL, fg=MUTED, font=("DejaVu Sans", 8)).pack(side="right", padx=12, pady=8)

            self.output = ScrolledText(
                main, wrap="none", bg=PANEL, fg=TEXT, insertbackground=TEXT,
                selectbackground="#26494b", relief="flat", borderwidth=0,
                font=("DejaVu Sans Mono", 9), padx=18, pady=16,
            )
            self.output.grid(row=2, column=0, sticky="nsew", padx=26, pady=(12, 24))
            self.output.tag_configure("section", foreground=ACCENT, font=("DejaVu Sans Mono", 9, "bold"))
            self.output.tag_configure("notice", foreground=AMBER)
            self.output.tag_configure("muted", foreground=MUTED)
            self.output.tag_configure("good", foreground=GREEN)
            self.show_page("Overview")

        @staticmethod
        def _button(parent: tk.Widget, text: str, command: Any, bg: str, fg: str) -> tk.Button:
            return tk.Button(
                parent, text=text, command=command, bg=bg, fg=fg,
                activebackground=PANEL_2, activeforeground=TEXT,
                relief="flat", borderwidth=0, padx=12, pady=9,
                font=("DejaVu Sans", 8, "bold"), cursor="hand2",
            )

        def set_status(self, text: str, color: str = GREEN) -> None:
            self.status_var.set(text.upper())
            for child in self.status_bar.winfo_children():
                if isinstance(child, tk.Label) and child.cget("textvariable"):
                    child.configure(fg=color)

        def show_page(self, page: str) -> None:
            self.current_page = page
            self.page_title.configure(text=page.upper())
            for name, button in self.nav_buttons.items():
                selected = name == page
                button.configure(
                    bg=PANEL_2 if selected else SIDEBAR,
                    fg=ACCENT if selected else MUTED,
                )
            if page == "Governor":
                for button in self.hardware_action_buttons + self.safe_control_action_buttons:
                    button.pack_forget()
                for button in self.governor_action_buttons:
                    button.pack(side="left", padx=4)
            elif page == "Safe Controls":
                for button in self.hardware_action_buttons + self.governor_action_buttons:
                    button.pack_forget()
                for button in self.safe_control_action_buttons:
                    button.pack(side="left", padx=4)
            else:
                for button in self.governor_action_buttons + self.safe_control_action_buttons:
                    button.pack_forget()
                for button in self.hardware_action_buttons:
                    button.pack(side="left", padx=4)
            self.render()

        def render(self) -> None:
            if not self.snapshot:
                content = "Scanning hardware interfaces. No settings are being changed."
            else:
                content = render_report(self.snapshot, self.current_page)
            self.output.configure(state="normal")
            self.output.delete("1.0", "end")
            for line in content.splitlines():
                tag = None
                if line.startswith("━━━━━━━━━━"):
                    tag = "section"
                elif line.startswith("  ") and ("Unavailable" in line or "not " in line.lower()):
                    tag = "notice"
                elif line.startswith("Independent community"):
                    tag = "muted"
                self.output.insert("end", line + "\n", tag)
            self.output.configure(state="disabled")

        def start_scan(self) -> None:
            if self.busy:
                return
            self._start_worker("Scanning documented kernel and userspace interfaces…",
                               self._scan_worker)

        def _scan_worker(self) -> None:
            return collect_basic_snapshot()

        def _start_worker(self, status: str, function: Any) -> None:
            if self.busy:
                return
            self.busy = True
            self.set_status(status, AMBER)

            def worker() -> None:
                try:
                    result = function()
                    error = None
                except Exception as exc:
                    result = None
                    error = str(exc)
                # Queue is thread-safe; only the Tk main thread drains it.
                self._worker_results.put((result, error))

            threading.Thread(target=worker, daemon=True, name="vain-hardware-probe").start()

        def _drain_worker_results(self) -> None:
            try:
                while True:
                    result, error = self._worker_results.get_nowait()
                    self._finish_worker(result, error)
            except queue.Empty:
                pass
            try:
                self.after(80, self._drain_worker_results)
            except tk.TclError:
                # The window was closed while a hardware scan was still running.
                return

        def _finish_worker(self, result: Any, error: str | None) -> None:
            self.busy = False
            if error:
                self.set_status("Probe failed: " + error, RED)
                messagebox.showerror(APP_NAME, error)
                return
            if result is not None:
                if not self.snapshot or result.get("_replace_snapshot"):
                    result.pop("_replace_snapshot", None)
                    self.snapshot = result
                else:
                    self.snapshot.update(result)
                self.set_status("Hardware snapshot updated", GREEN)
                self.render()

        def deep_probe(self) -> None:
            if not messagebox.askyesno(
                APP_NAME,
                "Request administrator approval for a read-only SMBIOS, sanitized full hardware inventory, SPD scan and allow-listed MSR telemetry?\n\n"
                "The helper uses a fixed PolicyKit action and fixed read-only operations. It does not write SPD, MSRs, PCI configuration, ports, ACPI tables or memory. "
                "The normal GUI and live monitoring remain unprivileged. Continue?",
                parent=self,
            ):
                return

            def work() -> dict[str, Any]:
                data = run_privileged_action("inventory", timeout=75)
                if data.get("error"):
                    raise RuntimeError(data["error"])
                dmi = redact_sensitive_dmi(data.get("dmidecode", ""))
                records = parse_dmi_sections(dmi)
                spd_data = data.get("spd", {}) if isinstance(data.get("spd"), dict) else {}
                memory = dict(self.snapshot.get("memory", {}))
                memory.update({
                    "dmi_dimms": extract_dimm_records(dmi),
                    "spd_text": spd_data.get("spd", ""),
                    "spd_error": spd_data.get("spd_error", "SPD scan did not return a status."),
                    "spd_devices": spd_data.get("spd_devices", []),
                    "spd_modules": spd_data.get("spd_modules", {}),
                })
                memory["generation"] = infer_memory_generation(
                    memory["dmi_dimms"], memory["spd_text"]
                )
                kernel = dict(self.snapshot.get("kernel", {}))
                kernel["telemetry_modules"] = {
                    **spd_data.get("spd_modules", {}),
                    **data.get("msr_module_status", {}),
                    **data.get("flash_vain_ro_module_status", {}),
                }
                return {
                    "platform": {
                        **self.snapshot.get("platform", {}),
                        "dmi_text": dmi,
                        "dmi_error": data.get("dmi_error", ""),
                        "dmi_records": records,
                        "lshw_tree": data.get("lshw_tree", {}),
                        "lshw_error": data.get("lshw_error", ""),
                    },
                    "memory": memory,
                    "kernel": kernel,
                    "msr": data.get("msr", {}),
                    "flash_vain_ro_driver": data.get("flash_vain_ro_driver", {}),
                    "advanced": data.get("advanced", {}),
                }

            self._start_worker(
                "Waiting for PolicyKit authorization for read-only hardware probes…",
                work,
            )

        def read_spd(self) -> None:
            if not messagebox.askyesno(
                APP_NAME,
                "Read SPD EEPROM data exposed by Linux i2c/eeprom drivers?\n\n"
                "This runs decode-dimms in read-only mode. It does not write SPD, change memory "
                "timings or configure SMBus. Some boards do not expose SPD data to Linux.",
            ):
                return

            def work() -> dict[str, Any]:
                data = run_privileged_action("spd", timeout=30)
                if data.get("error"):
                    raise RuntimeError(data["error"])
                memory = dict(self.snapshot.get("memory", {}))
                memory["spd_text"] = data.get("spd", "")
                memory["spd_error"] = data.get("spd_error", "")
                memory["spd_devices"] = data.get("spd_devices", [])
                memory["spd_modules"] = data.get("spd_modules", {})
                dmi_dimms = memory.get("dmi_dimms", [])
                memory["generation"] = infer_memory_generation(dmi_dimms, memory["spd_text"])
                return {"memory": memory}

            self._start_worker("Reading module SPD data (read-only)…", work)

        def load_msr(self) -> None:
            if not messagebox.askyesno(
                APP_NAME,
                "Load the standard Linux msr kernel module for this boot session?\n\n"
                "The installer configures the standard Linux module to load automatically at boot where available. This action retries loading it in the current session. "
                "The viewer itself still performs only vendor-gated MSR reads. Continue?",
            ):
                return

            def work() -> dict[str, Any]:
                result = run_privileged_action("enable-msr", timeout=15)
                if not result.get("success"):
                    raise RuntimeError(result.get("message", "Could not load msr module."))
                inventory = run_privileged_action("inventory", timeout=25)
                if inventory.get("error"):
                    raise RuntimeError(inventory["error"])
                return {"msr": inventory.get("msr", {})}

            self._start_worker("Loading optional read-only MSR interface…", work)

        def set_cpu_policy(self) -> None:
            if simpledialog is None or messagebox is None:
                return
            policies = [
                item for item in self.snapshot.get("safe_controls", {}).get("cpufreq", [])
                if item.get("available")
            ]
            if not policies:
                messagebox.showinfo(APP_NAME, "The kernel does not expose a writable CPUFreq policy on this system.")
                return
            options = "\n".join(
                f"policy{item['policy']}: {item['governor']} | "
                f"{item['min_khz']}..{item['max_khz']} kHz | "
                f"governors: {', '.join(item.get('available_governors', []))}"
                for item in policies
            )
            policy_id = simpledialog.askstring(
                APP_NAME, "CPUFreq policy ID (number only):\n" + options,
                initialvalue=str(policies[0]["policy"]), parent=self,
            )
            if policy_id is None:
                return
            selected = next((item for item in policies if item["policy"] == policy_id), None)
            if selected is None:
                messagebox.showerror(APP_NAME, "That CPUFreq policy is not in the discovered policy list.")
                return
            governor_text = simpledialog.askstring(
                APP_NAME,
                "Governor (blank keeps current). Available: "
                + ", ".join(selected.get("available_governors", [])),
                initialvalue=(selected.get("governor", "") if selected.get("available_governors") else ""),
                parent=self,
            )
            if governor_text is None:
                return
            min_text = simpledialog.askstring(
                APP_NAME,
                "Minimum frequency in kHz (blank keeps current). Hardware range: "
                f"{selected.get('hardware_min_khz')}..{selected.get('hardware_max_khz')}",
                initialvalue=str(selected.get("min_khz", "")), parent=self,
            )
            if min_text is None:
                return
            max_text = simpledialog.askstring(
                APP_NAME, "Maximum frequency in kHz (blank keeps current).",
                initialvalue=str(selected.get("max_khz", "")), parent=self,
            )
            if max_text is None:
                return
            governor_arg = governor_text.strip() or "-"
            min_arg = min_text.strip() or "-"
            max_arg = max_text.strip() or "-"
            if not messagebox.askyesno(
                APP_NAME,
                f"Apply CPUFreq policy{policy_id}?\n\n"
                f"Governor: {governor_arg}\nMinimum: {min_arg} kHz\nMaximum: {max_arg} kHz\n\n"
                "The kernel-advertised governor list and hardware frequency limits will be enforced. "
                "Administrator authentication is required. Continue?",
                parent=self,
            ):
                return

            def work() -> dict[str, Any]:
                result = run_privileged_action(
                    "set-cpufreq-policy", policy_id, governor_arg, min_arg, max_arg, timeout=20,
                )
                if not result.get("success"):
                    raise RuntimeError(result.get("error", "CPUFreq policy change failed."))
                refreshed = run_privileged_action("safe-controls", timeout=15)
                return {"safe_controls": refreshed.get("safe_controls", self.snapshot.get("safe_controls", {}))}

            self._start_worker("Applying validated CPUFreq policy…", work)

        def set_pci_runtime_power(self) -> None:
            if simpledialog is None or messagebox is None:
                return
            devices = self.snapshot.get("safe_controls", {}).get("pci_runtime_power", [])
            if not devices:
                messagebox.showinfo(
                    APP_NAME,
                    "No PCI device currently exposes the standard runtime-PM control attribute.",
                    parent=self,
                )
                return
            device_text = "\n".join(
                f"{item['bdf']} | {item.get('driver', 'N/A')} | "
                f"{item.get('runtime_status', 'N/A')} | control={item.get('control', 'N/A')}"
                for item in devices
            )
            bdf = simpledialog.askstring(
                APP_NAME, "PCI BDF to change:\n" + device_text,
                initialvalue=devices[0]["bdf"], parent=self,
            )
            if bdf is None:
                return
            if bdf not in {item["bdf"] for item in devices}:
                messagebox.showerror(APP_NAME, "That PCI BDF is not in the discovered runtime-PM list.")
                return
            mode = simpledialog.askstring(
                APP_NAME, "Runtime power policy: 'auto' or 'on'.",
                initialvalue="on", parent=self,
            )
            if mode is None:
                return
            mode = mode.strip().lower()
            if mode not in {"auto", "on"}:
                messagebox.showerror(APP_NAME, "Only 'auto' and 'on' are supported.")
                return
            if not messagebox.askyesno(
                APP_NAME,
                f"Set PCI device {bdf} runtime-PM control to '{mode}'?\n\n"
                "'auto' permits runtime power management; 'on' keeps the device active. "
                "This does not change PCI configuration space or detach the driver. "
                "Administrator authentication is required. Continue?",
                parent=self,
            ):
                return

            def work() -> dict[str, Any]:
                result = run_privileged_action(
                    "set-pci-runtime-power", bdf, mode, timeout=15,
                )
                if not result.get("success"):
                    raise RuntimeError(result.get("error", "PCI runtime power change failed."))
                refreshed = run_privileged_action("safe-controls", timeout=15)
                return {"safe_controls": refreshed.get("safe_controls", self.snapshot.get("safe_controls", {}))}

            self._start_worker("Applying validated PCI runtime power policy…", work)

        def refresh_governor_page(self) -> None:
            if not self.snapshot:
                return
            self.snapshot["processes"] = collect_process_governor_snapshot()
            self.render()

        def add_process_rule(self) -> None:
            if simpledialog is None:
                return
            executable = simpledialog.askstring(
                APP_NAME,
                "Exact executable name (for example: firefox, steam, blender):",
                parent=self,
            )
            if not executable:
                return
            profile = simpledialog.askstring(
                APP_NAME,
                "CPU profile: responsive, performance, throughput, balanced, background, efficiency",
                initialvalue="responsive",
                parent=self,
            )
            if not profile:
                return
            rules, error = load_process_rules()
            if error and not error.startswith("No saved rules file"):
                messagebox.showerror(APP_NAME, error)
                return
            new_rule = {"match": executable, "profile": profile}
            existing_index = next(
                (index for index, item in enumerate(rules)
                 if item.get("match") == executable),
                None,
            )
            if existing_index is not None:
                if not messagebox.askyesno(
                    APP_NAME,
                    f"A rule for {executable} already exists. Replace its profile?",
                    parent=self,
                ):
                    return
                rules[existing_index] = new_rule
            else:
                rules.append(new_rule)
            try:
                validated = validate_process_rules({"version": 1, "rules": rules})
            except ValueError as exc:
                messagebox.showerror(APP_NAME, str(exc), parent=self)
                return
            ok, result = save_process_rules(validated)
            if not ok:
                messagebox.showerror(APP_NAME, result, parent=self)
                return
            self.refresh_governor_page()
            self.set_status(result + " Process Director checks rules every five seconds.", GREEN)

        def remove_process_rule(self) -> None:
            if simpledialog is None:
                return
            rules, error = load_process_rules()
            if error and not error.startswith("No saved rules file"):
                messagebox.showerror(APP_NAME, error, parent=self)
                return
            if not rules:
                messagebox.showinfo(APP_NAME, "There are no saved process rules.", parent=self)
                return
            executable = simpledialog.askstring(
                APP_NAME,
                "Exact executable name to remove:\n" + ", ".join(item["match"] for item in rules),
                parent=self,
            )
            if not executable:
                return
            updated = [item for item in rules if item["match"] != executable]
            if len(updated) == len(rules):
                messagebox.showinfo(APP_NAME, f"No rule matched {executable}.", parent=self)
                return
            if not messagebox.askyesno(
                APP_NAME,
                f"Remove the saved CPU profile rule for {executable}?",
                parent=self,
            ):
                return
            ok, result = save_process_rules(updated)
            if not ok:
                messagebox.showerror(APP_NAME, result, parent=self)
                return
            self.refresh_governor_page()
            self.set_status(result + " Unchanged FLASH settings will be restored by Process Director.", GREEN)

        def apply_process_rules(self) -> None:
            if os.geteuid() == 0:
                messagebox.showwarning(
                    APP_NAME,
                    "The Process Director must run as your normal desktop user, not as root.",
                    parent=self,
                )
                return
            command = shutil.which("flash-process-director")
            if not command:
                messagebox.showwarning(
                    APP_NAME,
                    "The Process Director CLI is not installed. Install the FLASH Adaptive Performance Tuner first.",
                    parent=self,
                )
                return
            try:
                result = subprocess.run(
                    [command, "apply"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                messagebox.showerror(APP_NAME, f"Could not apply process rules: {exc}", parent=self)
                return
            if result.returncode != 0:
                messagebox.showerror(
                    APP_NAME,
                    result.stderr.strip() or result.stdout.strip() or "Process Director returned an error.",
                    parent=self,
                )
                return
            self.refresh_governor_page()
            self.set_status("Process rules applied to matching current-user threads.", GREEN)

        def export_report(self) -> None:
            if not self.snapshot:
                messagebox.showinfo(APP_NAME, "Run a hardware scan before exporting.")
                return
            path = filedialog.asksaveasfilename(
                title="Export hardware report",
                defaultextension=".json",
                filetypes=[
                    ("JSON report", "*.json"),
                    ("CSV spreadsheet", "*.csv"),
                    ("HTML report", "*.html"),
                    ("Text report", "*.txt"),
                ],
                initialfile="flash-vain-viewer-report.json",
            )
            if not path:
                return
            try:
                extension = Path(path).suffix.lower()
                if extension == ".csv":
                    output = serialize_snapshot_csv(self.snapshot)
                elif extension == ".html":
                    output = serialize_snapshot_html(self.snapshot)
                elif extension == ".txt":
                    pages = (
                        "Overview", "CPU", "GPU", "Memory", "Hardware Profiles", "HWiNFO",
                        "Safe Controls", "Network", "Platform", "Sensors", "PCI / Kernel",
                        "Kernel Access", "MSR",
                    )
                    output = "\n\n".join(
                        f"========== {page.upper()} ==========\n"
                        + render_report(self.snapshot, page)
                        for page in pages
                    )
                else:
                    output = json.dumps(self.snapshot, indent=2, ensure_ascii=False)
                # The collectors and serializers redact serial numbers, UUIDs,
                # MAC/IP addresses and asset tags before writing reports.
                Path(path).write_text(output, encoding="utf-8")
                messagebox.showinfo(APP_NAME, f"Report saved:\n{path}")
            except OSError as exc:
                messagebox.showerror(APP_NAME, f"Could not save report:\n{exc}")


def main() -> int:
    if tk is None:
        print("Tkinter is missing. On Kali/Debian install it with: sudo apt install python3-tk",
              file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        print("FLASH VAIN Viewer must run as the desktop user, not as root. Start it normally; privileged probes request PolicyKit authorization only when you select them.",
              file=sys.stderr)
        return 4
    try:
        app = VainViewerApp()
        app.mainloop()
    except tk.TclError as exc:
        print(f"FLASH VAIN Viewer could not initialize its desktop window: {exc}. Check DISPLAY/XWayland and python3-tk.",
              file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
