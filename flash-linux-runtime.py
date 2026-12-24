#!/usr/bin/env python3
# FLASH_LINUX_RUNTIME_V1
"""FLASH Linux-native boot/session compatibility runtime and adaptive service-host planner.

Linux PID 1 remains the init/service manager. FLASH never replaces init, merges
unrelated daemons into one process, injects fake kernel processes, or rewrites
/proc or /sys. The Windows-inspired names describe compatibility roles only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
DEFAULT_SPLIT_THRESHOLD_KIB = 3_670_016  # 3.5 GiB, matching the Windows client split boundary.
PROC_ROOT = Path("/proc")
MEMINFO_FILE = PROC_ROOT / "meminfo"
LOGIND_SESSIONS_ROOT = Path("/run/systemd/sessions")
SYSTEMD_ROOT = Path("/etc/systemd/system")
STATE_DIR = Path("/var/lib/flash-linux-runtime")
STATE_FILE = STATE_DIR / "host-layout.json"
RUNTIME_DIR = Path("/run/flash-linux-runtime")
SESSION_STATE_FILE = RUNTIME_DIR / "sessions.json"
PARENT_SLICE = "flash-hosts.slice"
MANAGED_SYSTEM_SERVICES = {
    "flash-performance-tuner.service": "performance",
    "flash-linux-csrss.service": "session",
}
SLICE_MARKER = "# FLASH_SVCHOST_SLICE_V1"
DROPIN_MARKER = "# FLASH_SVCHOST_GROUPING_V1"
STATE_MARKER = "FLASH_LINUX_RUNTIME_HOST_LAYOUT_V1"


def parse_memtotal_kib(meminfo: str) -> int | None:
    """Parse one unambiguous MemTotal value from procfs meminfo."""
    matches = re.findall(r"(?m)^\s*MemTotal:\s*(\d+)\s*kB\s*$", meminfo)
    if len(matches) != 1:
        return None
    value = int(matches[0])
    return value if value > 0 else None


def read_memtotal_kib(path: Path = MEMINFO_FILE) -> int:
    try:
        value = parse_memtotal_kib(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        value = None
    if value is None:
        raise ValueError(f"Could not read a valid MemTotal value from {path}")
    return value


def choose_host_mode(total_kib: int, threshold_kib: int = DEFAULT_SPLIT_THRESHOLD_KIB) -> str:
    """Use one shared service cgroup at <=3.5 GiB and per-service slices above it."""
    if total_kib <= 0 or threshold_kib <= 0:
        raise ValueError("RAM and split threshold must be positive KiB values")
    return "grouped" if total_kib <= threshold_kib else "split"


def build_host_plan(
    total_kib: int,
    services: list[str] | tuple[str, ...] | None = None,
    threshold_kib: int = DEFAULT_SPLIT_THRESHOLD_KIB,
) -> dict[str, Any]:
    """Build a RAM-aware systemd cgroup grouping plan for FLASH-owned services only."""
    mode = choose_host_mode(total_kib, threshold_kib)
    requested = list(MANAGED_SYSTEM_SERVICES) if services is None else list(services)
    selected = [name for name in requested if name in MANAGED_SYSTEM_SERVICES]
    if not selected:
        raise ValueError("No allowlisted FLASH services were selected for host grouping")
    service_plan: dict[str, dict[str, str]] = {}
    slices: set[str] = set()
    for service in selected:
        role = MANAGED_SYSTEM_SERVICES[service]
        host = "shared" if mode == "grouped" else role
        slice_name = f"flash-hosts-{host}.slice"
        service_plan[service] = {
            "role": role,
            "host_group": host,
            "slice": slice_name,
        }
        slices.add(slice_name)
    return {
        "schema": 1,
        "mode": mode,
        "total_memory_kib": total_kib,
        "split_threshold_kib": threshold_kib,
        "split_threshold_gib": round(threshold_kib / 1024 / 1024, 3),
        "services": service_plan,
        "slices": sorted(slices),
        "parent_slice": PARENT_SLICE,
        "processes_remain_separate": True,
        "grouping_semantics": (
            "systemd cgroup/slice grouping only; Linux service executables remain separate processes"
        ),
        "reason": (
            "RAM is above the 3.5 GiB split threshold; isolate FLASH service cgroups."
            if mode == "split" else
            "RAM is at or below the 3.5 GiB threshold; group FLASH service cgroups under one shared slice."
        ),
    }


def _parse_key_value_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return values
    for line in lines:
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"')
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            values[key] = value
    return values


def read_logind_sessions(sessions_root: Path = LOGIND_SESSIONS_ROOT) -> list[dict[str, Any]]:
    """Read logind session metadata; do not attach to, signal, or control session processes."""
    sessions: list[dict[str, Any]] = []
    try:
        paths = sorted(
            (path for path in sessions_root.iterdir() if path.is_file() and path.name.isdigit()),
            key=lambda path: int(path.name),
        )
    except OSError:
        return sessions
    for path in paths:
        values = _parse_key_value_file(path)
        uid_text = values.get("UID", "")
        leader_text = values.get("LEADER", "")
        sessions.append({
            "id": path.name,
            "uid": int(uid_text) if uid_text.isdigit() else None,
            "user": values.get("USER", ""),
            "seat": values.get("SEAT", ""),
            "type": values.get("TYPE", ""),
            "class": values.get("CLASS", ""),
            "tty": values.get("TTY", ""),
            "active": values.get("ACTIVE", "").lower() in {"yes", "true", "1"},
            "remote": values.get("REMOTE", "").lower() in {"yes", "true", "1"},
            "leader_pid": int(leader_text) if leader_text.isdigit() else None,
            "service": values.get("SERVICE", ""),
        })
    return sessions


def inspect_init_process(proc_root: Path = PROC_ROOT) -> dict[str, Any]:
    """Identify PID 1 without replacing or modifying it."""
    comm = ""
    cmdline = ""
    try:
        comm = (proc_root / "1" / "comm").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    try:
        raw = (proc_root / "1" / "cmdline").read_bytes()
        cmdline = raw.replace(b"\0", b" ").decode("utf-8", errors="replace").strip()
    except OSError:
        pass
    systemd = comm == "systemd" or bool(re.search(r"(?:^|/)systemd(?:\s|$)", cmdline))
    return {
        "pid": 1,
        "name": comm or "unavailable",
        "cmdline": cmdline,
        "systemd": systemd,
        "native_owner": "systemd PID 1" if systemd else "existing Linux init implementation",
        "replacement_attempted": False,
        "message": (
            "systemd owns boot and system service lifecycle; FLASH is a subordinate coordinator."
            if systemd else
            "A non-systemd init owns PID 1. FLASH will not replace it; systemd slice automation is unavailable."
        ),
    }


def compatibility_roles() -> dict[str, dict[str, Any]]:
    """Describe the scope of FLASH's safe Windows-inspired compatibility roles."""
    return {
        "wininit": {
            "pid": None,
            "native_owner": "systemd PID 1",
            "scope": "FLASH boot coordination, readiness checks and service-host cgroup layout",
            "replaces_init": False,
        },
        "csrss": {
            "pid": None,
            "native_owner": "systemd-logind, terminal emulators and the active desktop/session stack",
            "scope": "read-only logind session metadata and console/session inventory",
            "replaces_kernel_console": False,
        },
        "svchost": {
            "pid": None,
            "native_owner": "systemd services and cgroup slices",
            "scope": "RAM-based grouping/isolation of FLASH-owned service cgroups",
            "process_dll_hosting": False,
        },
    }


def _managed_file_write(path: Path, content: str, marker: str) -> None:
    if path.exists():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if marker not in existing.splitlines():
            raise RuntimeError(f"Refusing to overwrite file that is not FLASH-owned: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".flash-tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        os.chmod(temporary, 0o644)
        temporary.replace(path)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def write_host_layout(
    plan: dict[str, Any],
    systemd_root: Path = SYSTEMD_ROOT,
    state_file: Path = STATE_FILE,
) -> dict[str, Any]:
    """Write marked systemd slice/drop-in files without touching non-FLASH units."""
    services = plan.get("services")
    if not isinstance(services, dict) or not services:
        return {"ok": False, "error": "Host plan has no service assignments."}
    for service, assignment in services.items():
        if service not in MANAGED_SYSTEM_SERVICES:
            return {"ok": False, "error": f"Service is not allowlisted: {service}"}
        if assignment.get("slice") not in set(plan.get("slices", [])):
            return {"ok": False, "error": f"Invalid slice assignment for {service}"}

    slice_names = [PARENT_SLICE, *plan.get("slices", [])]
    managed_files: list[str] = []
    contents: dict[Path, tuple[str, str]] = {}
    contents[systemd_root / PARENT_SLICE] = (
        f"{SLICE_MARKER}\n[Unit]\nDescription=FLASH Service Host Parent Slice\n",
        SLICE_MARKER,
    )
    for slice_name in plan.get("slices", []):
        contents[systemd_root / slice_name] = (
            f"{SLICE_MARKER}\n[Unit]\nDescription=FLASH {plan['mode']} Service Host Slice\n",
            SLICE_MARKER,
        )
    for service, assignment in services.items():
        path = systemd_root / f"{service}.d" / "90-flash-svchost.conf"
        text = (
            f"{DROPIN_MARKER}\n[Unit]\n"
            "After=flash-linux-wininit.service\n"
            "Wants=flash-linux-wininit.service\n"
            "[Service]\n"
            f"Slice={assignment['slice']}\n"
        )
        contents[path] = (text, DROPIN_MARKER)

    try:
        # Preflight all destinations before writing any file.
        for path, (_, marker) in contents.items():
            if path.exists():
                existing = path.read_text(encoding="utf-8", errors="replace")
                if marker not in existing.splitlines():
                    return {
                        "ok": False,
                        "error": f"Refusing to overwrite file that is not FLASH-owned: {path}",
                    }
        for path, (text, marker) in contents.items():
            _managed_file_write(path, text, marker)
            managed_files.append(str(path))
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state = {
            "marker": STATE_MARKER,
            "mode": plan["mode"],
            "total_memory_kib": plan["total_memory_kib"],
            "split_threshold_kib": plan["split_threshold_kib"],
            "services": services,
            "slices": slice_names,
            "managed_files": managed_files,
        }
        temporary = state_file.with_suffix(state_file.suffix + ".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(state_file)
        return {
            "ok": True,
            "mode": plan["mode"],
            "managed_files": managed_files,
            "plan": plan,
        }
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def remove_host_layout(
    systemd_root: Path = SYSTEMD_ROOT,
    state_file: Path = STATE_FILE,
) -> dict[str, Any]:
    """Remove only systemd files recorded by this runtime and carrying its ownership marker."""
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"ok": True, "removed": [], "preserved": [], "message": "No FLASH host-layout state exists."}
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "removed": [], "preserved": [], "error": "FLASH host-layout state is unreadable."}
    if not isinstance(state, dict) or state.get("marker") != STATE_MARKER:
        return {"ok": False, "removed": [], "preserved": [], "error": "Host-layout state ownership marker is invalid."}

    removed: list[str] = []
    preserved: list[str] = []
    root = systemd_root.resolve()
    for raw_path in reversed(state.get("managed_files", [])):
        path = Path(str(raw_path))
        try:
            resolved = path.resolve()
            resolved.relative_to(root)
        except (OSError, ValueError):
            preserved.append(str(path))
            continue
        try:
            if not path.is_file():
                continue
            content = path.read_text(encoding="utf-8", errors="replace")
            marker = DROPIN_MARKER if path.name == "90-flash-svchost.conf" else SLICE_MARKER
            if marker not in content.splitlines():
                preserved.append(str(path))
                continue
            path.unlink()
            removed.append(str(path))
            try:
                path.parent.rmdir()
            except OSError:
                pass
        except OSError:
            preserved.append(str(path))

    if preserved:
        state["preserved_files"] = preserved
        temporary = state_file.with_suffix(state_file.suffix + ".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(state_file)
    else:
        try:
            state_file.unlink()
        except OSError:
            pass
    return {
        "ok": not preserved,
        "removed": removed,
        "preserved": preserved,
        "message": "Removed FLASH service-host layout." if not preserved else "Some unowned or inaccessible files were preserved.",
    }


def collect_status() -> dict[str, Any]:
    memory = read_memtotal_kib()
    plan = build_host_plan(memory)
    return {
        "version": VERSION,
        "init": inspect_init_process(),
        "compatibility_roles": compatibility_roles(),
        "memory": {
            "total_kib": memory,
            "total_gib": round(memory / 1024 / 1024, 2),
            "split_threshold_kib": DEFAULT_SPLIT_THRESHOLD_KIB,
            "split_threshold_gib": 3.5,
        },
        "service_host": plan,
        "sessions": read_logind_sessions(),
        "session_state_file": str(SESSION_STATE_FILE),
    }


def apply_host_layout(
    meminfo_path: Path = MEMINFO_FILE,
    systemd_root: Path = SYSTEMD_ROOT,
    state_file: Path = STATE_FILE,
    reload_systemd: bool = True,
) -> dict[str, Any]:
    memory = read_memtotal_kib(meminfo_path)
    plan = build_host_plan(memory)
    result = write_host_layout(plan, systemd_root, state_file)
    if not result.get("ok"):
        return result
    if reload_systemd:
        systemctl = shutil_which_systemctl()
        if not systemctl:
            return {**result, "ok": False, "error": "systemctl was not found; files were written but not loaded."}
        try:
            completed = subprocess.run(
                [systemctl, "daemon-reload"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {**result, "ok": False, "error": f"systemd reload failed: {exc}"}
        if completed.returncode != 0:
            return {**result, "ok": False, "error": completed.stderr.strip() or "systemd daemon-reload failed"}
    return result


def shutil_which_systemctl() -> str | None:
    from shutil import which
    return which("systemctl")


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def run_csrss_daemon(interval: int) -> int:
    """Maintain a read-only session inventory; systemd supervises this process."""
    if os.geteuid() != 0:
        print("Run the FLASH session runtime through its systemd service.", file=sys.stderr)
        return 1
    interval = max(5, min(interval, 300))
    previous: str | None = None
    print(f"[FLASH][CSRSS-COMPAT] session inventory active; interval={interval}s", flush=True)
    try:
        while True:
            snapshot = {
                "timestamp": int(time.time()),
                "sessions": read_logind_sessions(),
            }
            encoded = json.dumps(snapshot, sort_keys=True)
            _atomic_json(SESSION_STATE_FILE, snapshot)
            if encoded != previous:
                print(
                    f"[FLASH][CSRSS-COMPAT] active_sessions="
                    f"{sum(1 for item in snapshot['sessions'] if item['active'])} "
                    f"total_sessions={len(snapshot['sessions'])}",
                    flush=True,
                )
                previous = encoded
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0


def _print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    alias = Path(sys.argv[0]).name
    if alias == "flash-wininit":
        arguments.insert(0, "wininit")
    elif alias == "flash-csrss":
        arguments.insert(0, "csrss")
    elif alias == "flash-svchost":
        arguments.insert(0, "svchost")

    parser = argparse.ArgumentParser(
        description="FLASH Linux-native boot/session runtime and memory-aware service-host planner."
    )
    roles = parser.add_subparsers(dest="role", required=True)

    wininit = roles.add_parser("wininit", help="Boot coordination; Linux PID 1 remains systemd.")
    wininit.add_argument("action", choices=("status", "apply"), nargs="?", default="status")

    csrss = roles.add_parser("csrss", help="Read-only console and logind session inventory.")
    csrss.add_argument("action", choices=("status", "sessions", "daemon"), nargs="?", default="status")
    csrss.add_argument("--interval", type=int, default=15)

    svchost = roles.add_parser("svchost", help="RAM-based FLASH service cgroup grouping.")
    svchost.add_argument("action", choices=("status", "plan", "apply", "restore"), nargs="?", default="status")

    args = parser.parse_args(arguments)

    if args.role == "wininit":
        if args.action == "apply":
            if os.geteuid() != 0:
                print("Run FLASH wininit apply with sudo.", file=sys.stderr)
                return 1
            init = inspect_init_process()
            if not init["systemd"]:
                _print_json({"ok": False, "init": init})
                return 2
            try:
                result = apply_host_layout()
            except (OSError, ValueError) as exc:
                print(f"[FLASH][WININIT-COMPAT] host layout could not be applied: {exc}", file=sys.stderr)
                return 1
            _print_json({"init": init, "result": result})
            return 0 if result.get("ok") else 1
        _print_json({
            "init": inspect_init_process(),
            "compatibility_role": compatibility_roles()["wininit"],
        })
        return 0

    if args.role == "csrss":
        if args.action == "daemon":
            return run_csrss_daemon(args.interval)
        sessions = read_logind_sessions()
        _print_json({
            "compatibility_role": compatibility_roles()["csrss"],
            "sessions": sessions,
            "active_sessions": sum(1 for item in sessions if item["active"]),
        })
        return 0

    if args.role == "svchost":
        if args.action == "restore":
            if os.geteuid() != 0:
                print("Run FLASH svchost restore with sudo.", file=sys.stderr)
                return 1
            result = remove_host_layout()
            if result.get("ok"):
                systemctl = shutil_which_systemctl()
                if systemctl:
                    subprocess.run([systemctl, "daemon-reload"], check=False, timeout=15)
            _print_json(result)
            return 0 if result.get("ok") else 1
        if args.action == "apply":
            if os.geteuid() != 0:
                print("Run FLASH svchost apply with sudo.", file=sys.stderr)
                return 1
            try:
                result = apply_host_layout()
            except (OSError, ValueError) as exc:
                print(str(exc), file=sys.stderr)
                return 1
            _print_json(result)
            return 0 if result.get("ok") else 1
        try:
            _print_json(collect_status()["service_host"])
            return 0
        except (OSError, ValueError) as exc:
            print(f"Service-host plan unavailable: {exc}", file=sys.stderr)
            return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
