#!/usr/bin/env python3
# FLASH_MEMORY_ADAPTIVE_V1
"""Conservative, pressure-driven Linux swap policy controller for FLASH.

Never kills processes, changes cgroup limits, drops caches, resizes active
zram devices, or disables foreign swap devices.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

MIB = 1024 ** 2
GIB = 1024 ** 3
LEVELS = ("normal", "moderate", "high", "critical")
LEVEL_INDEX = {name: index for index, name in enumerate(LEVELS)}
STATE_DIR = Path("/var/lib/flash-memory-guardian")
STATE_FILE = STATE_DIR / "adaptive-state.json"
LOCK_FILE = STATE_DIR / "adaptive.lock"
SWAPFILE = STATE_DIR / "flash-memory-guardian.swap"
FSTAB = Path("/etc/fstab")
SWAP_MARKER = "# FLASH_MEMORY_GUARDIAN_SWAPFILE"
MANAGED_SYSCTLS = ("swappiness", "page-cluster")


def log(message: str) -> None:
    print(f"[FLASH][MEMORY][INFO] {message}", flush=True)


def warn(message: str) -> None:
    print(f"[FLASH][MEMORY][WARN] {message}", file=sys.stderr, flush=True)


def parse_meminfo(text: str) -> dict[str, int]:
    """Return meminfo values in bytes; unitless counters remain integers."""
    result: dict[str, int] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        fields = raw.split()
        if not fields:
            continue
        try:
            value = int(fields[0])
        except ValueError:
            continue
        result[key] = value * 1024 if len(fields) > 1 and fields[1] == "kB" else value
    if "MemAvailable" not in result:
        reclaimable = (
            result.get("MemFree", 0) + result.get("Buffers", 0)
            + result.get("Cached", 0) + result.get("SReclaimable", 0)
            - result.get("Shmem", 0)
        )
        result["MemAvailable"] = max(0, reclaimable)
    return result


def parse_psi(text: str) -> dict[str, float]:
    result = {"some": 0.0, "full": 0.0}
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0] not in result:
            continue
        for field in fields[1:]:
            if field.startswith("avg10="):
                try:
                    result[fields[0]] = float(field.split("=", 1)[1])
                except ValueError:
                    pass
    return result


def parse_counter_file(text: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 2:
            try:
                result[fields[0]] = int(fields[1])
            except ValueError:
                continue
    return result


def parse_swaps(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 5:
            continue
        try:
            size_kb, used_kb, priority = map(int, fields[2:5])
        except ValueError:
            continue
        name = fields[0]
        entries.append({
            "name": name,
            "size_bytes": size_kb * 1024,
            "used_bytes": used_kb * 1024,
            "priority": priority,
            "zram": name.startswith("/dev/zram") or "zram" in name.lower(),
        })
    return entries


def _read_process_inventory(proc_root: Path, limit: int = 20) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return rows
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            status = (entry / "status").read_text(encoding="utf-8", errors="replace")
            fields: dict[str, str] = {}
            for line in status.splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key] = value.strip()
            rss_kb = int(fields.get("VmRSS", "0 kB").split()[0])
            if rss_kb <= 0:
                continue
            stat = (entry / "stat").read_text(encoding="utf-8", errors="replace")
            end = stat.rfind(")")
            stat_fields = stat[end + 2:].split() if end >= 0 else []
            start_time = stat_fields[19] if len(stat_fields) > 19 else "unknown"
            rows.append({
                "pid": int(entry.name),
                "identity": f"{entry.name}:{start_time}",
                "name": fields.get("Name", "unknown")[:64],
                "rss_bytes": rss_kb * 1024,
            })
        except (OSError, ValueError, IndexError, PermissionError):
            continue
    rows.sort(key=lambda item: item["rss_bytes"], reverse=True)
    return rows[:limit]


def process_growth_bytes(previous: dict[str, int], current: list[dict[str, Any]]) -> int:
    growth = 0
    for process in current:
        old = previous.get(process["identity"])
        if old is not None:
            growth = max(growth, process["rss_bytes"] - old)
    return max(0, growth)


def classify_pressure(metrics: dict[str, Any]) -> str:
    total = max(1, int(metrics.get("mem_total_bytes", 1)))
    available = max(0, int(metrics.get("mem_available_bytes", 0)))
    ratio = available / total
    some = float(metrics.get("psi_some_avg10", 0.0))
    full = float(metrics.get("psi_full_avg10", 0.0))
    swap_out = int(metrics.get("swap_out_bytes", 0))
    process_growth = int(metrics.get("process_growth_bytes", 0))
    zram_util = float(metrics.get("zram_util_ratio", 0.0))

    if ratio <= 0.05 or full >= 2.0 or some >= 15.0:
        return "critical"
    if (
        ratio <= 0.10 or full >= 0.5 or some >= 5.0
        or swap_out >= 256 * MIB
        or (zram_util >= 0.95 and ratio <= 0.15)
    ):
        return "high"
    growth_limit = max(128 * MIB, int(total * 0.03))
    if (
        ratio <= 0.18 or full >= 0.1 or some >= 1.0
        or swap_out >= 64 * MIB
        or (ratio < 0.30 and process_growth >= growth_limit)
        or (zram_util >= 0.80 and ratio <= 0.25)
    ):
        return "moderate"
    return "normal"


def compute_targets(
    metrics: dict[str, Any], baseline_swappiness: int, baseline_page_cluster: int
) -> dict[str, int | None]:
    """Choose sysctl targets; leave swappiness alone when no swap is active."""
    level = classify_pressure(metrics)
    zram = bool(metrics.get("zram_active"))
    has_swap = zram or bool(metrics.get("disk_swap_active"))
    if not has_swap:
        return {"swappiness": None, "page_cluster": baseline_page_cluster}
    offsets = (
        {"normal": 0, "moderate": 20, "high": 40, "critical": 60}
        if zram else {"normal": 0, "moderate": 10, "high": 20, "critical": 30}
    )
    base = max(100, baseline_swappiness) if zram else baseline_swappiness
    target = max(1, min(200, base + offsets[level]))
    return {
        "swappiness": target,
        "page_cluster": 0 if zram else baseline_page_cluster,
    }


def advance_hysteresis(
    current: str, candidate: str, pending: str | None, count: int
) -> tuple[str, str | None, int]:
    """Require two samples to raise pressure and three to lower it."""
    if candidate == current:
        return current, None, 0
    if pending == candidate:
        count += 1
    else:
        pending, count = candidate, 1
    needed = 2 if LEVEL_INDEX[candidate] > LEVEL_INDEX[current] else 3
    if candidate == "critical":
        needed = 1
    if count >= needed:
        return candidate, None, 0
    return current, pending, count


def _read_int(path: Path, default: int = 0) -> int:
    try:
        return int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return default


def _read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def collect_snapshot(
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys"),
    previous_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    previous_state = previous_state or {}
    meminfo = parse_meminfo(_read_text(proc_root / "meminfo"))
    psi = parse_psi(_read_text(proc_root / "pressure" / "memory"))
    vmstat = parse_counter_file(_read_text(proc_root / "vmstat"))
    swaps = parse_swaps(_read_text(proc_root / "swaps"))
    processes = _read_process_inventory(proc_root)
    previous_processes = previous_state.get("processes", {})
    if not isinstance(previous_processes, dict):
        previous_processes = {}
    growth = process_growth_bytes(previous_processes, processes)

    page_size = os.sysconf("SC_PAGE_SIZE")
    previous_vmstat = previous_state.get("vmstat", {})
    if not isinstance(previous_vmstat, dict):
        previous_vmstat = {}
    # vmstat counters are cumulative since boot; the first sample is only a baseline.
    if "pswpout" in previous_vmstat:
        swap_out_pages = max(
            0, vmstat.get("pswpout", 0) - int(previous_vmstat["pswpout"])
        )
    else:
        swap_out_pages = 0
    swap_out_bytes = swap_out_pages * page_size

    zram_stats: list[dict[str, int | str]] = []
    zram_mem_used = 0
    zram_mem_limit = 0
    for mm_stat in (sys_root / "block").glob("zram*/mm_stat"):
        fields = _read_text(mm_stat).split()
        if len(fields) >= 3:
            try:
                mem_used = int(fields[2])
                mem_limit = _read_int(mm_stat.parent / "mem_limit", 0)
                zram_mem_used += mem_used
                zram_mem_limit += max(0, mem_limit)
                zram_stats.append({
                    "device": mm_stat.parent.name,
                    "orig_data_bytes": int(fields[0]),
                    "compr_data_bytes": int(fields[1]),
                    "mem_used_bytes": mem_used,
                    "mem_limit_bytes": mem_limit,
                })
            except ValueError:
                continue

    total = int(meminfo.get("MemTotal", 0))
    available = int(meminfo.get("MemAvailable", 0))
    return {
        "mem_total_bytes": total,
        "mem_available_bytes": available,
        "mem_used_ratio": (max(0, total - available) / total) if total else 0.0,
        "swap_total_bytes": int(meminfo.get("SwapTotal", 0)),
        "swap_free_bytes": int(meminfo.get("SwapFree", 0)),
        "psi_some_avg10": psi["some"],
        "psi_full_avg10": psi["full"],
        "swap_out_bytes": swap_out_bytes,
        "process_growth_bytes": growth,
        "zram_active": any(item["zram"] for item in swaps),
        "disk_swap_active": any(not item["zram"] for item in swaps),
        "active_swaps": swaps,
        "zram_stats": zram_stats,
        "zram_mem_used_bytes": zram_mem_used,
        "zram_mem_limit_bytes": zram_mem_limit,
        "zram_util_ratio": (zram_mem_used / zram_mem_limit) if zram_mem_limit > 0 else 0.0,
        "top_processes": processes[:5],
        "vmstat": {key: vmstat.get(key, 0) for key in ("pswpin", "pswpout", "pgmajfault")},
        "processes": {item["identity"]: item["rss_bytes"] for item in processes[:20]},
    }


def _boot_id(proc_root: Path = Path("/proc")) -> str:
    return _read_text(proc_root / "sys" / "kernel" / "random" / "boot_id", "unknown").strip()


def _load_state(state_file: Path) -> dict[str, Any]:
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(state_file: Path, state: dict[str, Any]) -> None:
    state_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(state_file.parent, 0o700)
    fd, temporary = tempfile.mkstemp(prefix=".adaptive-state-", dir=str(state_file.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, state_file)
        os.chmod(state_file, 0o600)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _sysctl_path(proc_root: Path, key: str) -> Path:
    return proc_root / "sys" / "vm" / key


def _init_state(state: dict[str, Any], boot_id: str, current: dict[str, int]) -> dict[str, Any]:
    if state.get("boot_id") != boot_id:
        # Keep the zram ownership allowlist across boots, but treat the device
        # configuration as freshly initialized by the FLASH boot service.
        zram_devices = state.get("zram_devices", {})
        if not isinstance(zram_devices, dict):
            zram_devices = {}
        for record in zram_devices.values():
            if isinstance(record, dict):
                record["last_applied_mem_limit"] = None
                record["user_override"] = False
        return {
            "version": 1,
            "boot_id": boot_id,
            "original": dict(current),
            "last_applied": {},
            "user_override": {},
            "level": "normal",
            "pending_level": None,
            "pending_count": 0,
            "processes": {},
            "vmstat": {},
            "zram_devices": zram_devices,
            "updated_at": 0,
        }
    state.setdefault("original", dict(current))
    state.setdefault("last_applied", {})
    state.setdefault("user_override", {})
    state.setdefault("level", "normal")
    state.setdefault("pending_level", None)
    state.setdefault("pending_count", 0)
    state.setdefault("processes", {})
    state.setdefault("vmstat", {})
    state.setdefault("zram_devices", {})
    return state


def register_owned_zram(
    devices: list[str],
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys"),
    state_file: Path = STATE_FILE,
) -> list[str]:
    """Record only active zram devices newly created by the FLASH installer."""
    active = {
        Path(item["name"]).name
        for item in parse_swaps(_read_text(proc_root / "swaps"))
        if item["zram"]
    }
    current = {
        "swappiness": _read_int(_sysctl_path(proc_root, "swappiness"), 60),
        "page-cluster": _read_int(_sysctl_path(proc_root, "page-cluster"), 3),
    }
    state = _init_state(_load_state(state_file), _boot_id(proc_root), current)
    owned = state.setdefault("zram_devices", {})
    registered: list[str] = []

    for device in sorted(set(devices)):
        if not re.fullmatch(r"zram[0-9]+", device):
            raise ValueError(f"Refusing invalid zram device name: {device}")
        if device not in active:
            raise ValueError(f"Refusing to register inactive or foreign device: {device}")
        device_dir = sys_root / "block" / device
        mem_limit_path = device_dir / "mem_limit"
        mm_stat_path = device_dir / "mm_stat"
        initstate_path = device_dir / "initstate"
        if not device_dir.is_dir() or not mem_limit_path.is_file() or not mm_stat_path.is_file():
            raise ValueError(f"Required zram sysfs controls are missing for {device}.")
        initstate = _read_text(initstate_path, "1").strip()
        if initstate != "1":
            raise ValueError(f"Refusing to register uninitialized zram device: {device}")
        original_limit = _read_int(mem_limit_path, -1)
        if original_limit < 0:
            raise ValueError(f"Cannot read the original mem_limit for {device}.")
        if device not in owned:
            owned[device] = {
                "original_mem_limit": original_limit,
                "last_applied_mem_limit": None,
                "user_override": False,
            }
            registered.append(device)

    _save_state(state_file, state)
    return registered


def _tune_owned_zram(
    snapshot: dict[str, Any],
    state: dict[str, Any],
    sys_root: Path = Path("/sys"),
) -> dict[str, int]:
    """Tune mem_limit only for devices explicitly registered by the installer."""
    owned = state.get("zram_devices", {})
    if not isinstance(owned, dict) or not owned:
        return {}

    active = {
        Path(item["name"]).name
        for item in snapshot.get("active_swaps", [])
        if item.get("zram")
    }
    stats = {
        str(item.get("device")): item
        for item in snapshot.get("zram_stats", [])
    }
    factors = {"normal": 1.00, "moderate": 0.92, "high": 0.82, "critical": 0.72}
    level = str(snapshot.get("pressure_level", "normal"))
    disk_swap = bool(snapshot.get("disk_swap_active"))
    total = max(0, int(snapshot.get("mem_total_bytes", 0)))
    headroom = max(64 * MIB, int(total * 0.02))
    applied: dict[str, int] = {}

    for device, record in owned.items():
        if not re.fullmatch(r"zram[0-9]+", device) or device not in active:
            continue
        if not isinstance(record, dict) or record.get("user_override"):
            continue
        original = int(record.get("original_mem_limit", 0))
        # A zero mem_limit means unlimited. Do not invent a cap for a
        # device whose owner explicitly configured it as unlimited.
        if original <= 0:
            continue

        mem_limit_path = sys_root / "block" / device / "mem_limit"
        current = _read_int(mem_limit_path, -1)
        if current < 0:
            warn(f"Cannot read {device}/mem_limit; leaving it unchanged.")
            continue

        previous = record.get("last_applied_mem_limit")
        if previous is not None and current != int(previous):
            record["user_override"] = True
            warn(f"{device}/mem_limit changed outside FLASH; adaptive control relinquished this device.")
            continue

        # Reducing the zram RAM ceiling is useful only when disk swap can
        # receive additional pages. Never tighten it without that fallback.
        target = original
        if disk_swap:
            target = int(original * factors.get(level, 1.0))
            used = int(stats.get(device, {}).get("mem_used_bytes", 0))
            target = max(target, min(original, used + headroom))
            target = min(original, target)

        if target != current:
            try:
                mem_limit_path.write_text(f"{target}\n", encoding="ascii")
            except OSError as exc:
                warn(f"Could not tune {device}/mem_limit: {exc}")
                continue
            verified = _read_int(mem_limit_path, -1)
            if verified != target:
                warn(f"{device}/mem_limit read-back mismatch; expected {target}, got {verified}.")
                continue
        record["last_applied_mem_limit"] = target
        applied[device] = target

    return applied


def _safe_apply_sysctl(
    key: str, target: int | None, state: dict[str, Any], proc_root: Path = Path("/proc")
) -> None:
    if target is None:
        return
    path = _sysctl_path(proc_root, key)
    current = _read_int(path, -1)
    if current < 0:
        warn(f"Cannot read vm.{key}; leaving it unchanged.")
        return
    overrides = state.setdefault("user_override", {})
    last_applied = state.setdefault("last_applied", {})
    if overrides.get(key):
        return
    previous_apply = last_applied.get(key)
    if previous_apply is not None and current != int(previous_apply):
        overrides[key] = True
        warn(f"vm.{key} changed outside FLASH; adaptive control relinquished this setting.")
        return
    if current != target:
        try:
            path.write_text(f"{target}\n", encoding="ascii")
        except OSError as exc:
            warn(f"Could not update vm.{key}: {exc}")
            return
    last_applied[key] = target


def _targets_for_level(
    metrics: dict[str, Any], level: str, baseline_swappiness: int, baseline_page_cluster: int
) -> dict[str, int | None]:
    zram = bool(metrics.get("zram_active"))
    has_swap = zram or bool(metrics.get("disk_swap_active"))
    if not has_swap:
        return {"swappiness": None, "page_cluster": baseline_page_cluster}
    offsets = (
        {"normal": 0, "moderate": 20, "high": 40, "critical": 60}
        if zram else {"normal": 0, "moderate": 10, "high": 20, "critical": 30}
    )
    base = max(100, baseline_swappiness) if zram else baseline_swappiness
    return {
        "swappiness": max(1, min(200, base + offsets[level])),
        "page_cluster": 0 if zram else baseline_page_cluster,
    }


def run_once(
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys"),
    state_file: Path = STATE_FILE,
) -> dict[str, Any]:
    state = _load_state(state_file)
    boot_id = _boot_id(proc_root)
    current = {
        "swappiness": _read_int(_sysctl_path(proc_root, "swappiness"), 60),
        "page-cluster": _read_int(_sysctl_path(proc_root, "page-cluster"), 3),
    }
    state = _init_state(state, boot_id, current)
    snapshot = collect_snapshot(proc_root, sys_root, state)
    candidate = classify_pressure(snapshot)
    current_level, pending, count = advance_hysteresis(
        state.get("level", "normal"), candidate,
        state.get("pending_level"), int(state.get("pending_count", 0)),
    )
    state["level"] = current_level
    state["pending_level"] = pending
    state["pending_count"] = count

    original = state.get("original", current)
    targets = _targets_for_level(
        snapshot, current_level,
        int(original.get("swappiness", current["swappiness"])),
        int(original.get("page-cluster", current["page-cluster"])),
    )
    _safe_apply_sysctl("swappiness", targets["swappiness"], state, proc_root)
    _safe_apply_sysctl("page-cluster", targets["page_cluster"], state, proc_root)
    snapshot["zram_mem_limit_targets"] = _tune_owned_zram(snapshot | {"pressure_level": current_level}, state, sys_root)
    state["processes"] = snapshot.get("processes", {})
    state["vmstat"] = snapshot.get("vmstat", {})
    state["updated_at"] = int(time.time())
    _save_state(state_file, state)
    snapshot["pressure_level"] = current_level
    snapshot["candidate_level"] = candidate
    snapshot["targets"] = targets
    log(
        f"level={current_level} available={snapshot['mem_available_bytes'] // MIB}MiB "
        f"swappiness={targets['swappiness']} zram={snapshot['zram_active']} "
        f"disk_swap={snapshot['disk_swap_active']}"
    )
    return snapshot


def _fstab_swap_entries(fstab: Path) -> list[str]:
    try:
        lines = fstab.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        stripped = line.split("#", 1)[0].split()
        if len(stripped) >= 3 and stripped[2] == "swap":
            entries.append(stripped[0])
    return entries


def _atomic_write_fstab(fstab: Path, lines: list[str]) -> None:
    if fstab.is_symlink():
        raise OSError("refusing to replace a symlinked fstab")
    fstab.parent.mkdir(parents=True, exist_ok=True)
    mode = fstab.stat().st_mode & 0o777 if fstab.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix=".fstab-flash-", dir=str(fstab.parent))
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines).rstrip("\n") + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, fstab)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, text=True, capture_output=True)


def _filesystem_type(path: Path) -> str:
    result = _run(["findmnt", "-n", "-o", "FSTYPE", "--target", str(path)])
    return result.stdout.strip().splitlines()[0] if result.returncode == 0 and result.stdout.strip() else "unknown"


def _swap_used_bytes(proc_root: Path, swap_path: Path) -> tuple[bool, int]:
    entries = parse_swaps(_read_text(proc_root / "swaps"))
    for item in entries:
        if os.path.realpath(item["name"]) == os.path.realpath(swap_path):
            return True, int(item["used_bytes"])
    return False, 0


def provision_swapfile(
    proc_root: Path = Path("/proc"),
    state_dir: Path = STATE_DIR,
    fstab: Path = FSTAB,
) -> str:
    """Provision disk-swap fallback only on a safe, supported filesystem."""
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state_dir.is_symlink():
        return "Skipped swapfile: state directory is a symlink."
    active = parse_swaps(_read_text(proc_root / "swaps"))
    active_disk = [item for item in active if not item["zram"]]
    configured = _fstab_swap_entries(fstab)
    configured_disk = [
        entry for entry in configured
        if not entry.startswith("/dev/zram") and "zram" not in entry.lower()
    ]
    fstab_text = _read_text(fstab)
    managed = any(SWAP_MARKER in line for line in fstab_text.splitlines())

    if active_disk:
        return "Existing disk swap detected; preserved it."
    if configured_disk and not managed:
        return "Disk swap is configured in fstab; left its activation to the system administrator."

    swap_path = state_dir / SWAPFILE.name
    if managed and swap_path.is_file():
        is_active, _ = _swap_used_bytes(proc_root, swap_path)
        if not is_active:
            result = _run(["swapon", "--priority", "10", str(swap_path)])
            if result.returncode == 0:
                return "Reactivated the existing FLASH fallback swapfile."
            return f"Managed swapfile exists but could not be activated: {result.stderr.strip()}"
        return "Managed fallback swapfile is already active."
    if configured:
        return "A swap entry already exists; no second disk swapfile was created."
    if swap_path.exists():
        return "Skipped swapfile: target path exists but is not FLASH-managed."

    filesystem = _filesystem_type(state_dir)
    if filesystem not in {"ext4", "xfs"}:
        return f"Skipped automatic swapfile: filesystem '{filesystem}' is not in the supported safe set (ext4, xfs)."

    mem_total = parse_meminfo(_read_text(proc_root / "meminfo")).get("MemTotal", 0)
    if mem_total < 512 * MIB:
        return "Skipped swapfile: physical memory inventory is unavailable or too small."
    size = min(max(mem_total // 4, GIB), 8 * GIB)
    size = (size // MIB) * MIB
    usage = shutil.disk_usage(state_dir)
    reserve = max(2 * GIB, int(usage.total * 0.10))
    if usage.free < size + reserve:
        return (
            f"Skipped automatic swapfile: need {size // MIB}MiB plus a "
            f"{reserve // MIB}MiB free-space reserve; only {usage.free // MIB}MiB is free."
        )

    try:
        fd = os.open(swap_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(fd)
        result = _run(["fallocate", "-l", str(size), str(swap_path)])
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "fallocate failed")
        os.chmod(swap_path, 0o600)
        result = _run(["mkswap", str(swap_path)])
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "mkswap failed")
        lines = fstab_text.splitlines()
        lines.append(f"{swap_path} none swap defaults,nofail,pri=10 0 0 {SWAP_MARKER}")
        _atomic_write_fstab(fstab, lines)
        result = _run(["swapon", "--priority", "10", str(swap_path)])
        if result.returncode != 0:
            rollback_lines = [line for line in _read_text(fstab).splitlines() if SWAP_MARKER not in line]
            _atomic_write_fstab(fstab, rollback_lines)
            swap_path.unlink(missing_ok=True)
            return f"Could not activate fallback swapfile; rolled back its fstab entry: {result.stderr.strip()}"
        return f"Created and activated FLASH disk-swap fallback ({size // MIB}MiB) on {filesystem}."
    except (OSError, RuntimeError) as exc:
        try:
            swap_path.unlink(missing_ok=True)
        except OSError:
            pass
        return f"Skipped automatic swapfile after safe provisioning failure: {exc}"


def restore_settings(
    proc_root: Path = Path("/proc"),
    state_file: Path = STATE_FILE,
    fstab: Path = FSTAB,
    swap_path: Path = SWAPFILE,
    sys_root: Path = Path("/sys"),
) -> list[str]:
    messages: list[str] = []
    state = _load_state(state_file)
    if state and state.get("boot_id") == _boot_id(proc_root):
        original = state.get("original", {})
        last_applied = state.get("last_applied", {})
        overrides = state.get("user_override", {})
        for key in MANAGED_SYSCTLS:
            if key not in last_applied or overrides.get(key):
                continue
            path = _sysctl_path(proc_root, key)
            current = _read_int(path, -1)
            if current == int(last_applied[key]) and key in original:
                try:
                    path.write_text(f"{int(original[key])}\n", encoding="ascii")
                    messages.append(f"Restored vm.{key} to {original[key]}.")
                except OSError as exc:
                    messages.append(f"Could not restore vm.{key}: {exc}")
            else:
                messages.append(f"Left vm.{key} unchanged because it no longer matches FLASH's last value.")
    elif state:
        messages.append("Kernel reboot detected; runtime sysctl values were left unchanged.")

    zram_devices = state.get("zram_devices", {})
    if isinstance(zram_devices, dict):
        for device, record in zram_devices.items():
            if not isinstance(record, dict) or record.get("user_override"):
                continue
            last = record.get("last_applied_mem_limit")
            if last is None:
                continue
            path = sys_root / "block" / device / "mem_limit"
            current = _read_int(path, -1)
            if current == int(last):
                original_limit = int(record.get("original_mem_limit", 0))
                try:
                    path.write_text(f"{original_limit}\\n", encoding="ascii")
                    messages.append(f"Restored {device}/mem_limit to {original_limit}.")
                except OSError as exc:
                    messages.append(f"Could not restore {device}/mem_limit: {exc}")
            else:
                messages.append(f"Left {device}/mem_limit unchanged because it no longer matches FLASH's last value.")

    is_active, used = _swap_used_bytes(proc_root, swap_path)
    if swap_path.exists() and SWAP_MARKER in _read_text(fstab):
        if used > 0:
            messages.append(f"Retained FLASH swapfile because it still contains {used // MIB}MiB of swapped pages.")
        else:
            if is_active:
                result = _run(["swapoff", str(swap_path)])
                if result.returncode != 0:
                    messages.append(f"Retained active FLASH swapfile; swapoff failed: {result.stderr.strip()}")
                    _save_state(state_file, state)
                    return messages
            lines = [line for line in _read_text(fstab).splitlines() if SWAP_MARKER not in line]
            try:
                _atomic_write_fstab(fstab, lines)
                swap_path.unlink(missing_ok=True)
                messages.append("Removed the unused FLASH-managed disk-swap fallback.")
            except OSError as exc:
                messages.append(f"Could not remove managed swapfile: {exc}")
    state_file.unlink(missing_ok=True)
    return messages


def status(proc_root: Path = Path("/proc"), sys_root: Path = Path("/sys")) -> dict[str, Any]:
    snapshot = collect_snapshot(proc_root, sys_root)
    snapshot["pressure_level"] = classify_pressure(snapshot)
    snapshot["swappiness"] = _read_int(_sysctl_path(proc_root, "swappiness"), -1)
    snapshot["page_cluster"] = _read_int(_sysctl_path(proc_root, "page-cluster"), -1)
    saved = _load_state(STATE_FILE)
    snapshot["root_mode"] = {
        "effective_uid": os.geteuid(),
        "is_root": os.geteuid() == 0,
        "managed_zram_devices": sorted(
            name for name in saved.get("zram_devices", {})
            if re.fullmatch(r"zram[0-9]+", name)
        ) if isinstance(saved.get("zram_devices", {}), dict) else [],
    }
    return snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Adaptive FLASH Linux memory policy controller")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true", help="sample pressure and adapt kernel swap policy")
    group.add_argument("--status", action="store_true", help="show memory, swap, PSI and top process usage")
    group.add_argument("--provision-swapfile", action="store_true", help="create a safe disk-swap fallback when none exists")
    group.add_argument("--restore", action="store_true", help="restore managed sysctls and remove an unused managed fallback")
    group.add_argument("--register-zram", nargs="+", metavar="DEVICE", help="register newly activated FLASH-owned zram devices for adaptive tuning")
    args = parser.parse_args(argv)

    if os.geteuid() != 0:
        warn("Run this command as root.")
        return 2

    if args.status:
        print(json.dumps(status(), indent=2, sort_keys=True))
        return 0
    if args.provision_swapfile:
        log(provision_swapfile())
        return 0
    if args.restore:
        for message in restore_settings():
            log(message)
        return 0
    if args.register_zram:
        try:
            registered = register_owned_zram(args.register_zram)
        except (OSError, ValueError) as exc:
            warn(str(exc))
            return 2
        if registered:
            log("Registered FLASH-owned zram device(s): " + ", ".join(registered))
        else:
            log("Requested zram devices were already registered; no ownership was changed.")
        return 0

    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(lock_fd)
        log("Another adaptive memory cycle is active; skipping this tick.")
        return 0
    try:
        run_once()
    finally:
        os.close(lock_fd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
