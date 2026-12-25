#!/usr/bin/env python3
"""FLASH root-owned Linux hardware policy controller.

It inventories the OS and applies reversible block-I/O policy through documented
sysfs attributes. CPU/memory, PCI/USB, GPU and process controls remain owned by
their existing FLASH subsystem managers. This tool is not a raw kernel access
driver and never maps arbitrary physical memory or writes arbitrary registers.

Identity: FLASH_OS_HARDWARE_TUNER_V1
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.0.0"
INSTALL_ID = "FLASH_OS_HARDWARE_TUNER_V1"
PROFILES = {"balanced", "gaming", "low-latency", "throughput", "efficiency"}
BLOCK_RE = re.compile(r"^(?:sd[a-z]+|vd[a-z]+|xvd[a-z]+|nvme[0-9]+n[0-9]+|mmcblk[0-9]+)$")
POLICY_RE = re.compile(r"^policy[0-9]{1,4}$")
BDF_RE = re.compile(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
STATE_DIR = Path("/var/lib/flash-os-hardware-tuner")
STATE_FILE = STATE_DIR / "state.json"
PROFILE_FILE = STATE_DIR / "profile.json"


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _integer(path: Path) -> int | None:
    try:
        return int(_read(path), 10)
    except (TypeError, ValueError):
        return None


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or path.parent.is_symlink():
        return {"_invalid": True, "_reason": "journal path or parent is a symlink"}
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"_invalid": True, "_reason": "journal is unreadable or malformed"}
    return value if isinstance(value, dict) else {"_invalid": True, "_reason": "journal root is not an object"}


def _atomic_json(path: Path, value: dict[str, Any]) -> bool:
    if path.is_symlink() or path.parent.is_symlink():
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(path.parent, 0o700)
        fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        temp = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(value, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp, 0o600)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def parse_choice_list(raw: str) -> tuple[str | None, list[str]]:
    if not raw.strip():
        return None, []
    match = re.search(r"\[([A-Za-z0-9_-]+)\]", raw)
    values = list(dict.fromkeys(re.findall(r"\[?([A-Za-z][A-Za-z0-9_-]*)\]?", raw)))
    return (match.group(1) if match else (values[0] if values else None)), values


def _safe_sysfs_file(sys_root: Path, relative: str) -> Path | None:
    root = sys_root.resolve()
    candidate = sys_root / relative
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError):
        return None
    return candidate if resolved.is_file() else None


def _write_sysfs(path: Path, value: str) -> bool:
    try:
        with path.open("w", encoding="ascii") as handle:
            handle.write(value)
        return True
    except (OSError, UnicodeError):
        return False


def discover_storage(sys_root: Path = Path("/sys")) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    root = sys_root / "block"
    if not root.is_dir():
        return result
    for device in sorted(root.iterdir(), key=lambda item: item.name)[:256]:
        if not BLOCK_RE.fullmatch(device.name):
            continue
        queue = device / "queue"
        current, available = parse_choice_list(_read(queue / "scheduler"))
        rotational = _integer(queue / "rotational")
        if rotational not in {0, 1}:
            rotational = None
        ra = _integer(queue / "read_ahead_kb")
        if current is None and ra is None:
            continue
        size = _integer(device / "size")
        result.append({
            "device": device.name,
            "type": "rotational" if rotational == 1 else "non-rotational" if rotational == 0 else "unknown",
            "rotational": rotational,
            "size_bytes": size * 512 if size is not None else None,
            "scheduler": current or "unavailable",
            "available_schedulers": available,
            "read_ahead_kb": ra,
            "nr_requests": _integer(queue / "nr_requests"),
            "logical_block_size": _integer(queue / "logical_block_size"),
            "physical_block_size": _integer(queue / "physical_block_size"),
            "write_cache": _read(queue / "write_cache", "unavailable"),
        })
    return result


def _scheduler_target(available: list[str], rotational: int | None) -> str | None:
    candidates = (
        ("mq-deadline", "bfq", "deadline") if rotational == 1 else
        ("none", "mq-deadline", "kyber", "bfq", "deadline") if rotational == 0 else
        ("mq-deadline", "bfq", "deadline", "none", "kyber")
    )
    return next((choice for choice in candidates if choice in available), None)


def build_storage_plan(profile: str, sys_root: Path = Path("/sys")) -> dict[str, Any]:
    if profile not in PROFILES:
        raise ValueError(f"Unknown profile: {profile}")
    targets: list[dict[str, str]] = []
    skipped: list[str] = []
    for device in discover_storage(sys_root):
        name = device["device"]
        base = f"block/{name}/queue"
        if profile in {"balanced", "efficiency"}:
            skipped.append(f"{name}: {profile} leaves block-I/O settings unchanged.")
            continue
        scheduler = _scheduler_target(device["available_schedulers"], device["rotational"])
        if scheduler is None:
            skipped.append(f"{name}: no supported scheduler in kernel-advertised choices.")
        elif scheduler != device["scheduler"]:
            targets.append({
                "key": f"storage:{name}:scheduler", "kind": "scheduler",
                "relative_path": f"{base}/scheduler", "current": device["scheduler"],
                "target": scheduler, "device": name,
            })
        current_ra = device["read_ahead_kb"]
        if current_ra is not None and not 4 <= current_ra <= 4096:
            skipped.append(f"{name}: read-ahead outside reversible 4..4096 KiB bounds.")
            current_ra = None
        if current_ra is not None:
            if profile == "throughput":
                target_ra = 1024 if device["rotational"] == 1 else 512
            elif profile == "low-latency":
                target_ra = 256 if device["rotational"] == 1 else 128
            else:
                target_ra = 256 if device["rotational"] == 1 else 128
            if current_ra != target_ra:
                targets.append({
                    "key": f"storage:{name}:read-ahead", "kind": "integer",
                    "relative_path": f"{base}/read_ahead_kb", "current": str(current_ra),
                    "target": str(target_ra), "device": name,
                })
    return {
        "profile": profile, "targets": targets, "skipped": skipped,
        "can_apply": bool(targets), "read_only": True,
        "notes": [
            "CPU frequency, EPP, boost and memory/swap policy remain owned by FLASH Adaptive Performance Tuner.",
            "PCIe/USB/SATA/Ethernet device-power policy remains owned by FLASH Kali System Tuner.",
            "GPU, thermal, firmware and vendor-specific controls are inventory-only in this component.",
            "Storage scheduler/read-ahead are reversible workload hints, not performance guarantees.",
        ],
    }


def _read_control(record: dict[str, Any], sys_root: Path) -> str:
    relative = str(record.get("relative_path", ""))
    if not re.fullmatch(r"block/[A-Za-z0-9_-]{1,32}/queue/(?:scheduler|read_ahead_kb)", relative):
        return ""
    path = _safe_sysfs_file(sys_root, relative)
    if path is None:
        return ""
    if record.get("kind") == "scheduler":
        return parse_choice_list(_read(path))[0] or ""
    value = _integer(path)
    return str(value) if value is not None else ""


def _write_control(record: dict[str, Any], value: str, sys_root: Path) -> bool:
    relative = str(record.get("relative_path", ""))
    if not re.fullmatch(r"block/[A-Za-z0-9_-]{1,32}/queue/(?:scheduler|read_ahead_kb)", relative):
        return False
    path = _safe_sysfs_file(sys_root, relative)
    if path is None:
        return False
    if record.get("kind") == "scheduler":
        _current, available = parse_choice_list(_read(path))
        return value in available and _write_sysfs(path, value) and _read_control(record, sys_root) == value
    try:
        number = int(value, 10)
    except ValueError:
        return False
    return 4 <= number <= 4096 and _write_sysfs(path, str(number)) and _read_control(record, sys_root) == str(number)


def _require_root() -> None:
    if os.geteuid() != 0:
        raise PermissionError("Administrator authorization is required for hardware writes.")


def _restore_records(records: dict[str, Any], selected: set[str], sys_root: Path) -> tuple[list[str], list[str], list[str]]:
    restored: list[str] = []
    conflicts: list[str] = []
    missing: list[str] = []
    for key, record in list(records.items()):
        if key in selected or not isinstance(record, dict):
            continue
        current = _read_control(record, sys_root)
        original, applied = str(record.get("original", "")), str(record.get("applied", ""))
        if not current:
            missing.append(key)
        elif current == original:
            records.pop(key, None)
        elif current != applied:
            conflicts.append(f"{key}: changed outside FLASH; left untouched.")
        elif _write_control(record, original, sys_root):
            restored.append(key)
            records.pop(key, None)
        else:
            conflicts.append(f"{key}: kernel/driver rejected restoration.")
    return restored, conflicts, missing


def apply_profile(
    profile: str, sys_root: Path = Path("/sys"),
    state_file: Path = STATE_FILE, profile_file: Path = PROFILE_FILE,
) -> dict[str, Any]:
    _require_root()
    plan = build_storage_plan(profile, sys_root)
    state = _read_json(state_file)
    if state.get("_invalid"):
        return {"error": "Invalid recovery journal; no hardware values changed.", "conflicts": [state["_reason"]]}
    records = state.setdefault("controls", {})
    if not isinstance(records, dict):
        return {"error": "Invalid recovery mapping; no hardware values changed.", "conflicts": []}
    target_map = {item["key"]: item for item in plan["targets"]}
    restored, conflicts, missing = _restore_records(records, set(target_map), sys_root)
    applied: list[str] = []
    unchanged: list[str] = []
    skipped = list(plan["skipped"])
    for key, target in target_map.items():
        current = _read_control(target, sys_root)
        if not current:
            skipped.append(f"{key}: control is not available.")
            continue
        previous = records.get(key)
        if isinstance(previous, dict):
            original = str(previous.get("original", ""))
            old_applied = str(previous.get("applied", ""))
            if current not in {original, old_applied}:
                conflicts.append(f"{key}: changed outside FLASH; left untouched.")
                continue
            if current == target["target"]:
                unchanged.append(key)
                continue
            record = dict(previous)
        else:
            if current == target["target"]:
                unchanged.append(key)
                continue
            record = {
                "kind": target["kind"], "relative_path": target["relative_path"],
                "device": target["device"], "original": current,
                "applied": target["target"],
            }
        record["applied"] = target["target"]
        records[key] = record
        state.update({"version": 1, "profile": profile, "updated_at": int(time.time())})
        if not _atomic_json(state_file, state):
            skipped.append(f"{key}: journal write failed; control not changed.")
            continue
        if _write_control(record, target["target"], sys_root):
            applied.append(key)
        else:
            skipped.append(f"{key}: kernel/driver rejected requested value.")
            if record["original"] == current:
                records.pop(key, None)
            else:
                record["applied"] = current
            _atomic_json(state_file, state)
    if records:
        if not _atomic_json(state_file, state):
            conflicts.append("Could not refresh the recovery journal.")
    else:
        state_file.unlink(missing_ok=True)
    profile_saved = _atomic_json(profile_file, {"version": 1, "profile": profile, "updated_at": int(time.time())})
    if not profile_saved:
        skipped.append("Could not persist the profile for boot reconciliation.")
    return {
        "profile": profile, "applied": applied, "unchanged": unchanged,
        "restored": restored, "missing": missing, "skipped": skipped,
        "conflicts": conflicts, "boot_profile_saved": profile_saved,
        "state_file": str(state_file), "notes": plan["notes"],
    }


def restore_profile(
    sys_root: Path = Path("/sys"), state_file: Path = STATE_FILE,
    profile_file: Path = PROFILE_FILE,
) -> dict[str, Any]:
    _require_root()
    state = _read_json(state_file)
    if state.get("_invalid"):
        return {"error": "Invalid recovery journal; no hardware values changed.", "conflicts": [state["_reason"]]}
    records = state.get("controls", {})
    if not isinstance(records, dict):
        return {"error": "Invalid recovery journal format.", "conflicts": []}
    restored: list[str] = []
    already: list[str] = []
    missing: list[str] = []
    conflicts: list[str] = []
    for key, record in list(records.items()):
        if not isinstance(record, dict):
            conflicts.append(f"{key}: malformed record.")
            continue
        current = _read_control(record, sys_root)
        original, applied = str(record.get("original", "")), str(record.get("applied", ""))
        if not current:
            missing.append(key)
        elif current == original:
            already.append(key)
            records.pop(key, None)
        elif current != applied:
            conflicts.append(f"{key}: changed outside FLASH; not overwritten.")
        elif _write_control(record, original, sys_root):
            restored.append(key)
            records.pop(key, None)
        else:
            conflicts.append(f"{key}: kernel/driver rejected restoration.")
    if records:
        state["controls"] = records
        state["updated_at"] = int(time.time())
        if not _atomic_json(state_file, state):
            conflicts.append("Could not update journal; it was retained.")
    else:
        state_file.unlink(missing_ok=True)
    if not conflicts and not missing:
        profile_file.unlink(missing_ok=True)
    return {"restored": restored, "already_original": already, "missing": missing, "conflicts": conflicts}


def reconcile_profile(
    profile_file: Path = PROFILE_FILE, sys_root: Path = Path("/sys"),
    state_file: Path = STATE_FILE,
) -> dict[str, Any]:
    _require_root()
    config = _read_json(profile_file)
    if not config:
        return {"status": "no-persisted-profile", "message": "No profile selected; no changes made."}
    if config.get("_invalid") or config.get("profile") not in PROFILES:
        return {"status": "invalid-profile", "message": "Saved profile is malformed or unsupported; no changes made."}
    return apply_profile(str(config["profile"]), sys_root, state_file, profile_file)


def _service_active(name: str) -> bool:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return False
    try:
        return subprocess.run(
            [systemctl, "is-active", "--quiet", name], stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, check=False,
        ).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _cpu_inventory(sys_root: Path, proc_root: Path) -> dict[str, Any]:
    model = vendor = "unknown"
    for line in _read(proc_root / "cpuinfo").splitlines():
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if key.lower() in {"model name", "hardware"} and model == "unknown":
            model = value
        elif key.lower() == "vendor_id" and vendor == "unknown":
            vendor = value
    policies: list[dict[str, Any]] = []
    root = sys_root / "devices/system/cpu/cpufreq"
    for policy in sorted(root.glob("policy[0-9]*"))[:256] if root.is_dir() else []:
        if not POLICY_RE.fullmatch(policy.name):
            continue
        policies.append({
            "policy": policy.name, "affected_cpus": _read(policy / "affected_cpus"),
            "driver": _read(policy / "scaling_driver"), "governor": _read(policy / "scaling_governor"),
            "available_governors": _read(policy / "scaling_available_governors").split(),
            "epp": _read(policy / "energy_performance_preference", "unavailable"),
            "available_epp": _read(policy / "energy_performance_available_preferences").split(),
            "min_khz": _integer(policy / "scaling_min_freq"),
            "max_khz": _integer(policy / "scaling_max_freq"),
            "hardware_min_khz": _integer(policy / "cpuinfo_min_freq"),
            "hardware_max_khz": _integer(policy / "cpuinfo_max_freq"),
        })
    boost = {
        label: _read(sys_root / rel)
        for label, rel in {
            "cpufreq_boost": "devices/system/cpu/cpufreq/boost",
            "intel_pstate_no_turbo": "devices/system/cpu/intel_pstate/no_turbo",
            "amd_pstate_status": "devices/system/cpu/amd_pstate/status",
        }.items() if _read(sys_root / rel)
    }
    return {
        "model": model, "vendor": vendor,
        "online": _read(sys_root / "devices/system/cpu/online", "unknown"),
        "possible": _read(sys_root / "devices/system/cpu/possible", "unknown"),
        "cpufreq_policies": policies, "boost_controls_read_only": boost,
    }


def _proc_meminfo(proc_root: Path) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in _read(proc_root / "meminfo").splitlines():
        match = re.match(r"^(MemTotal|MemAvailable|SwapTotal|SwapFree|Cached|Buffers|Dirty|Writeback):\s+(\d+)", line)
        if match:
            result[match.group(1)] = int(match.group(2))
    return result


def _pci_inventory(sys_root: Path) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    root = sys_root / "bus/pci/devices"
    if not root.is_dir():
        return result
    for device in sorted(root.iterdir())[:512]:
        if not BDF_RE.fullmatch(device.name):
            continue
        try:
            driver = (device / "driver").resolve().name if (device / "driver").exists() else "unbound"
        except OSError:
            driver = "unknown"
        result.append({
            "bdf": device.name, "class": _read(device / "class"),
            "vendor": _read(device / "vendor"), "device": _read(device / "device"),
            "driver": driver, "runtime_pm": _read(device / "power/control", "unavailable"),
            "runtime_status": _read(device / "power/runtime_status", "unavailable"),
        })
    return result


def _gpu_inventory(sys_root: Path) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    root = sys_root / "class/drm"
    if not root.is_dir():
        return result
    for card in sorted(root.glob("card[0-9]*"))[:32]:
        if not re.fullmatch(r"card[0-9]+", card.name) or not (card / "device").exists():
            continue
        device = card / "device"
        try:
            driver = (device / "driver").resolve().name if (device / "driver").exists() else "unbound"
        except OSError:
            driver = "unknown"
        attrs = {
            name: _read(device / name) for name in (
                "power_dpm_force_performance_level", "gt_min_freq_mhz",
                "gt_max_freq_mhz", "gt_boost_freq_mhz",
                "mem_info_vram_total", "mem_info_vram_used",
            ) if _read(device / name)
        }
        result.append({
            "card": card.name, "vendor": _read(device / "vendor", "unknown"),
            "device": _read(device / "device", "unknown"), "driver": driver,
            "controls_read_only": attrs,
        })
    return result


def _network_inventory(sys_root: Path) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    root = sys_root / "class/net"
    if not root.is_dir():
        return result
    for interface in sorted(root.iterdir())[:128]:
        if interface.name == "lo":
            continue
        try:
            driver = (interface / "device/driver").resolve().name if (interface / "device/driver").exists() else "virtual/unbound"
        except OSError:
            driver = "unknown"
        result.append({
            "interface": interface.name, "type": _read(interface / "type"),
            "operstate": _read(interface / "operstate"),
            "carrier": _read(interface / "carrier", "unavailable"),
            "speed_mbps": _read(interface / "speed", "unavailable"),
            "mtu": _read(interface / "mtu"), "driver": driver,
        })
    return result


def _thermal_inventory(sys_root: Path) -> dict[str, Any]:
    zones: list[dict[str, Any]] = []
    root = sys_root / "class/thermal"
    if root.is_dir():
        for zone in sorted(root.glob("thermal_zone*"))[:128]:
            milli = _integer(zone / "temp")
            zones.append({
                "zone": zone.name, "type": _read(zone / "type", "unknown"),
                "temperature_c": round(milli / 1000, 1) if milli is not None else None,
                "mode": _read(zone / "mode", "unavailable"),
                "trip_points_read_only": [
                    {"type": _read(zone / item.name.replace("_temp", "_type")), "temperature_millic": _integer(item)}
                    for item in sorted(zone.glob("trip_point_*_temp"))[:32]
                ],
            })
    powercap: list[dict[str, Any]] = []
    cap = sys_root / "class/powercap"
    if cap.is_dir():
        for domain in sorted(cap.glob("*"))[:128]:
            powercap.append({
                "domain": domain.name, "name": _read(domain / "name", domain.name),
                "energy_uj": _integer(domain / "energy_uj"),
                "constraint_0_name": _read(domain / "constraint_0_name"),
                "constraint_0_power_limit_uw": _integer(domain / "constraint_0_power_limit_uw"),
            })
    return {"thermal_zones": zones, "powercap_domains": powercap, "policy": "read-only telemetry"}


def system_inventory(sys_root: Path = Path("/sys"), proc_root: Path = Path("/proc")) -> dict[str, Any]:
    pressure = {name: _read(proc_root / "pressure" / name, "unavailable") for name in ("cpu", "memory", "io")}
    sysctls = {
        name: _read(proc_root / f"sys/vm/{path}", "unavailable")
        for name, path in {
            "vm.swappiness": "swappiness", "vm.vfs_cache_pressure": "vfs_cache_pressure",
            "vm.dirty_background_ratio": "dirty_background_ratio", "vm.dirty_ratio": "dirty_ratio",
        }.items()
    }
    modules = ("msr", "intel_rapl_common", "k10temp", "coretemp", "i915", "xe", "amdgpu", "nvidia", "nvme", "zram", "flash_vain_ro")
    cmdline = _read(proc_root / "cmdline")
    return {
        "version": VERSION, "euid": os.geteuid(), "root_authorized": os.geteuid() == 0,
        "kernel": {
            "release": os.uname().release, "cmdline": cmdline,
            "cgroup_v2_controllers": _read(sys_root / "fs/cgroup/cgroup.controllers").split(),
            "lockdown": _read(sys_root / "kernel/security/lockdown", "unavailable"),
            "iommu_detected": any(token in cmdline for token in ("intel_iommu=on", "amd_iommu=on", "iommu=pt")) or (sys_root / "kernel/iommu_groups").exists(),
            "module_inventory": {name: (sys_root / "module" / name).exists() for name in modules},
            "kernel_policy": "No kernel parameters, modules, bootloader settings, IOMMU policy or thermal protections are modified.",
        },
        "cpu": _cpu_inventory(sys_root, proc_root),
        "memory": {
            "meminfo_kib": _proc_meminfo(proc_root), "pressure_stall_information": pressure,
            "sysctls_read_only": sysctls, "swap_devices": _read(proc_root / "swaps"),
        },
        "storage": discover_storage(sys_root), "gpu": _gpu_inventory(sys_root),
        "pci": _pci_inventory(sys_root), "network": _network_inventory(sys_root),
        "thermal_power": _thermal_inventory(sys_root),
        "flash_components": {
            name: _service_active(name) for name in (
                "flash-performance-tuner.service", "flash-qos-scheduler.service", "flash-mmcssd.service",
            )
        },
    }


def _capability_summary() -> dict[str, Any]:
    status = _read(Path("/proc/self/status"))
    match = re.search(r"(?m)^CapEff:\s*([0-9a-fA-F]+)", status)
    effective = int(match.group(1), 16) if match else 0
    names = {"CAP_SYS_RAWIO": 17, "CAP_SYS_MODULE": 16, "CAP_SYS_ADMIN": 21, "CAP_SYS_NICE": 23, "CAP_SYS_RESOURCE": 24}
    return {
        "euid": os.geteuid(), "is_root": os.geteuid() == 0,
        "effective_capabilities": {name: bool(effective & (1 << bit)) for name, bit in names.items()},
        "note": "Root authorization applies only to fixed validated sysfs operations. Raw I/O, arbitrary MSR writes and arbitrary kernel memory access are not implemented.",
    }


def _elevate(argv: Sequence[str]) -> None:
    sudo = shutil.which("sudo")
    if not sudo:
        raise PermissionError("sudo is required for this privileged operation.")
    os.execv(sudo, [sudo, sys.executable, str(Path(__file__).resolve()), *list(argv)])


def main(argv: Sequence[str] | None = None) -> int:
    actual = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="FLASH full-OS hardware and kernel-interface tuner.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Read-only CPU, memory, storage, GPU, PCI, network and thermal inventory")
    sub.add_parser("capabilities", help="Report root/capability state and access boundaries")
    plan = sub.add_parser("plan", help="Preview a kernel-advertised storage profile")
    plan.add_argument("--profile", choices=sorted(PROFILES), default="gaming")
    apply = sub.add_parser("apply", help="Apply a reversible system-wide storage queue profile")
    apply.add_argument("--profile", choices=sorted(PROFILES), default="gaming")
    sub.add_parser("restore", help="Restore original FLASH-owned storage settings")
    sub.add_parser("reconcile", help="Reapply the saved profile at boot")
    args = parser.parse_args(actual)
    if args.command in {"apply", "restore", "reconcile"} and os.geteuid() != 0:
        try:
            _elevate(actual)
        except PermissionError as exc:
            print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
            return 2
        return 2
    try:
        result = (
            system_inventory() if args.command == "status" else
            _capability_summary() if args.command == "capabilities" else
            build_storage_plan(args.profile) if args.command == "plan" else
            apply_profile(args.profile) if args.command == "apply" else
            restore_profile() if args.command == "restore" else
            reconcile_profile()
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 2 if isinstance(result, dict) and (result.get("error") or result.get("conflicts") or result.get("missing") or result.get("boot_profile_saved") is False) else 0
    except (OSError, PermissionError, ValueError, TypeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
