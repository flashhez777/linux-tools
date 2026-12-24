#!/usr/bin/env python3
# FLASH_PROCESS_DIRECTOR_V1
"""FLASH per-user saved process/thread CPU rules with reversible rollback.

Rules are exact executable/comm names. The director only manages processes
owned by the logged-in user, uses normal scheduler priorities, and never
requests real-time FIFO/RR scheduling.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

VERSION = "1.1.0"
POLL_INTERVAL = 5
ALLOWED_PROFILES = {
    "responsive", "performance", "throughput",
    "balanced", "background", "efficiency",
}
# MMCSS-inspired defaults: exact Linux executable/comm names only. Profiles
# are normal scheduler/affinity hints; real-time audio remains owned by
# PipeWire/JACK and the kernel's RTKit/audio policy.
DEFAULT_RULES = [
    {"match": "pipewire", "profile": "responsive"},
    {"match": "pipewire-pulse", "profile": "responsive"},
    {"match": "wireplumber", "profile": "responsive"},
    {"match": "pulseaudio", "profile": "responsive"},
    {"match": "jackd", "profile": "responsive"},
    {"match": "jackdbus", "profile": "responsive"},
    {"match": "easyeffects", "profile": "responsive"},
    {"match": "carla", "profile": "responsive"},
    {"match": "ardour", "profile": "responsive"},
    {"match": "reaper", "profile": "responsive"},
    {"match": "bitwig-studio", "profile": "responsive"},
    {"match": "gamescope", "profile": "performance"},
    {"match": "steam", "profile": "performance"},
    {"match": "steamwebhelper", "profile": "responsive"},
    {"match": "wine", "profile": "performance"},
    {"match": "wine64-preloader", "profile": "performance"},
    {"match": "wineserver", "profile": "performance"},
    {"match": "proton", "profile": "performance"},
    {"match": "umu-run", "profile": "performance"},
    {"match": "umu", "profile": "performance"},
    {"match": "lutris", "profile": "performance"},
    {"match": "heroic", "profile": "performance"},
    {"match": "dwm", "profile": "responsive"},
    {"match": "picom", "profile": "responsive"},
    {"match": "xfwm4", "profile": "responsive"},
    {"match": "xfdesktop", "profile": "responsive"},
    {"match": "xfce4-panel", "profile": "responsive"},
    {"match": "xfce4-session", "profile": "responsive"},
    {"match": "xfsettingsd", "profile": "responsive"},
    {"match": "kwin_x11", "profile": "responsive"},
    {"match": "kwin_wayland", "profile": "responsive"},
    {"match": "plasmashell", "profile": "responsive"},
    {"match": "gnome-shell", "profile": "responsive"},
    {"match": "mutter", "profile": "responsive"},
    {"match": "sway", "profile": "responsive"},
    {"match": "hyprland", "profile": "responsive"},
    {"match": "wayfire", "profile": "responsive"},
    {"match": "labwc", "profile": "responsive"},
    {"match": "openbox", "profile": "responsive"},
    {"match": "i3", "profile": "responsive"},
    {"match": "bspwm", "profile": "responsive"},
    {"match": "awesome", "profile": "responsive"},
    {"match": "xcompmgr", "profile": "responsive"},
    {"match": "Xwayland", "profile": "responsive"},
    {"match": "firefox", "profile": "responsive"},
    {"match": "chromium", "profile": "responsive"},
    {"match": "chrome", "profile": "responsive"},
    {"match": "brave", "profile": "responsive"},
    {"match": "vivaldi", "profile": "responsive"},
    {"match": "librewolf", "profile": "responsive"},
    {"match": "obs", "profile": "throughput"},
    {"match": "obs-studio", "profile": "throughput"},
    {"match": "ffmpeg", "profile": "throughput"},
    {"match": "mpv", "profile": "responsive"},
    {"match": "vlc", "profile": "responsive"},
    {"match": "kdenlive", "profile": "throughput"},
    {"match": "shotcut", "profile": "throughput"},
    {"match": "cc1", "profile": "throughput"},
    {"match": "cc1plus", "profile": "throughput"},
    {"match": "rustc", "profile": "throughput"},
    {"match": "cargo", "profile": "throughput"},
    {"match": "ninja", "profile": "throughput"},
    {"match": "make", "profile": "throughput"},
    {"match": "cmake", "profile": "throughput"},
    {"match": "meson", "profile": "throughput"},
    {"match": "updatedb", "profile": "background"},
    {"match": "tracker-miner-fs", "profile": "background"},
    {"match": "tracker-extract-3", "profile": "background"},
    {"match": "baloo_file", "profile": "background"},
    {"match": "baloo_file_extractor", "profile": "background"},
    {"match": "locate", "profile": "background"},
    {"match": "mlocate", "profile": "background"},
    {"match": "apt", "profile": "background"},
    {"match": "apt-get", "profile": "background"},
    {"match": "dpkg", "profile": "background"},
    {"match": "flatpak", "profile": "background"},
]
CONFIG_DIR = Path(os.environ.get(
    "XDG_CONFIG_HOME", str(Path.home() / ".config")
)) / "flash-performance-tuner"
CONFIG_FILE = CONFIG_DIR / "process-rules.json"
STATE_DIR = Path(os.environ.get(
    "XDG_STATE_HOME", str(Path.home() / ".local" / "state")
)) / "flash-process-director"
STATE_FILE = STATE_DIR / "state.json"
PROC_ROOT = Path("/proc")
STOP = False
TUNER_PATH = Path(__file__).resolve().with_name("flash-performance-tuner.py")

_SPEC = importlib.util.spec_from_file_location("flash_performance_tuner_engine", TUNER_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError(f"Unable to load CPU topology engine: {TUNER_PATH}")
TUNER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(TUNER)


def log(message: str) -> None:
    print(f"[FLASH][PROCESS] {message}", flush=True)


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return default


def save_json(path: Path, value: dict[str, Any]) -> bool:
    temporary = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(path)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def load_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def init_config() -> bool:
    """Create an empty user-owned rules file; never overwrite existing rules."""
    if CONFIG_FILE.is_symlink():
        raise ValueError(f"Refusing to follow process-rules symlink: {CONFIG_FILE}")
    if CONFIG_FILE.exists():
        return False
    template = {
        "version": 1,
        "rules": [],
        "defaults_seeded": False,
        "example": DEFAULT_RULES,
    }
    return save_json(CONFIG_FILE, template)


def seed_default_rules(force: bool = False) -> dict[str, Any]:
    """Enable conservative per-user MMCSS-inspired rules exactly once.

    Existing custom rules are never replaced. Once defaults_seeded is true,
    an intentionally empty rules array remains empty on subsequent starts.
    """
    if CONFIG_FILE.is_symlink():
        raise ValueError(f"Refusing to follow process-rules symlink: {CONFIG_FILE}")
    if not CONFIG_FILE.exists():
        if not init_config():
            raise OSError(f"Could not initialize process rules: {CONFIG_FILE}")
    info = CONFIG_FILE.stat()
    if info.st_uid != os.getuid():
        raise PermissionError("process-rules.json is not owned by the current user")
    if info.st_mode & 0o022:
        raise PermissionError("process-rules.json must not be group/world writable")
    config = load_json(CONFIG_FILE)
    if config is None or config.get("version") != 1 or not isinstance(config.get("rules"), list):
        raise ValueError("process-rules.json is unreadable or has an invalid structure")
    if config.get("defaults_seeded") is True:
        current = validate_rules(config)
        if not (force and not current):
            return {"seeded": False, "rules": len(current), "message": "MMCSS defaults already initialized; custom or intentionally empty rules were preserved."}
        config["defaults_seeded"] = False
    current = validate_rules(config)
    if current:
        config["defaults_seeded"] = True
        if not save_json(CONFIG_FILE, config):
            raise OSError("Could not save process rules metadata")
        return {"seeded": False, "rules": len(current), "message": "Existing custom process rules preserved; automatic defaults were not added."}
    config["rules"] = [dict(rule) for rule in DEFAULT_RULES]
    config["defaults_seeded"] = True
    if not save_json(CONFIG_FILE, config):
        raise OSError("Could not save default MMCSS process rules")
    return {"seeded": True, "rules": len(DEFAULT_RULES), "message": f"Enabled {len(DEFAULT_RULES)} exact-name MMCSS-inspired process rules."}



def disable_rules() -> dict[str, Any]:
    """Disable all MMCSS/process rules and immediately restore unchanged state."""
    if CONFIG_FILE.is_symlink():
        raise ValueError(f"Refusing to follow process-rules symlink: {CONFIG_FILE}")
    if not CONFIG_FILE.exists():
        init_config()
    info = CONFIG_FILE.stat()
    if info.st_uid != os.getuid():
        raise PermissionError("process-rules.json is not owned by the current user")
    if info.st_mode & 0o022:
        raise PermissionError("process-rules.json must not be group/world writable")
    config = load_json(CONFIG_FILE)
    if config is None or config.get("version") != 1 or not isinstance(config.get("rules"), list):
        raise ValueError("process-rules.json is unreadable or has an invalid structure")
    validate_rules(config)
    config["rules"] = []
    config["defaults_seeded"] = True
    if not save_json(CONFIG_FILE, config):
        raise OSError("Could not save disabled process rules")
    result = apply_rules_cycle()
    return {
        "disabled": True,
        "rules": 0,
        "restore": result,
        "message": "MMCSS-inspired process rules disabled; unchanged FLASH thread settings were restored.",
    }


def validate_rules(config: dict[str, Any]) -> list[dict[str, str]]:
    """Validate exact, non-path executable matches and known CPU profiles."""
    if config.get("version") != 1:
        raise ValueError("process-rules.json must declare version: 1")
    raw_rules = config.get("rules")
    if not isinstance(raw_rules, list):
        raise ValueError("process-rules.json 'rules' must be an array")
    rules: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_rules):
        if not isinstance(raw, dict):
            raise ValueError(f"rule {index + 1} must be an object")
        match = raw.get("match")
        profile = raw.get("profile")
        if not isinstance(match, str) or not match or len(match) > 128:
            raise ValueError(f"rule {index + 1} has an invalid match value")
        if match in (".", "..") or "/" in match or "\\" in match:
            raise ValueError(f"rule {index + 1} match must be an executable name, not a path")
        if match.strip() != match:
            raise ValueError(f"rule {index + 1} match must not contain surrounding whitespace")
        if not isinstance(profile, str) or profile not in ALLOWED_PROFILES:
            raise ValueError(f"rule {index + 1} has an unsupported CPU profile")
        if match in seen:
            raise ValueError(f"duplicate process rule: {match}")
        seen.add(match)
        rules.append({"match": match, "profile": profile})
    return rules


def load_rules() -> list[dict[str, str]]:
    if CONFIG_FILE.is_symlink():
        raise ValueError(f"Refusing to follow process-rules symlink: {CONFIG_FILE}")
    if not CONFIG_FILE.is_file():
        return []
    info = CONFIG_FILE.stat()
    if info.st_uid != os.getuid():
        raise PermissionError("process-rules.json is not owned by the current user")
    if info.st_mode & 0o022:
        raise PermissionError("process-rules.json must not be group/world writable")
    config = load_json(CONFIG_FILE)
    if config is None:
        raise ValueError("process-rules.json is unreadable or invalid JSON")
    return validate_rules(config)


def proc_start_time(path: Path) -> str:
    return TUNER.proc_start_time(path)


def process_uid(proc_dir: Path) -> int | None:
    for line in read_text(proc_dir / "status").splitlines():
        if line.startswith("Uid:"):
            fields = line.split()
            if len(fields) >= 2 and fields[1].isdigit():
                return int(fields[1])
    return None


def process_names(proc_dir: Path) -> set[str]:
    names: set[str] = set()
    comm = read_text(proc_dir / "comm")
    if comm:
        names.add(comm)
    try:
        executable = os.readlink(proc_dir / "exe")
        basename = Path(executable.removesuffix(" (deleted)")).name
        if basename:
            names.add(basename)
    except OSError:
        pass
    return names


def process_matches(proc_dir: Path, names: set[str]) -> bool:
    return bool(process_names(proc_dir) & names)


def config_signature(rules: list[dict[str, str]]) -> str:
    return json.dumps(rules, sort_keys=True, separators=(",", ":"))


def record_key(record: dict[str, Any]) -> tuple[Any, ...]:
    return (
        record.get("pid"), record.get("tid"),
        record.get("process_start"), record.get("thread_start"),
    )


def restore_state(
    state: dict[str, Any],
    proc_root: Path | None = None,
) -> dict[str, int]:
    """Restore only per-thread values still matching FLASH's last applied value."""
    root = proc_root or PROC_ROOT
    restored_affinity = restored_nice = skipped = 0
    records = state.get("threads", []) if isinstance(state, dict) else []
    for record in records:
        if not isinstance(record, dict):
            continue
        pid, tid = str(record.get("pid", "")), str(record.get("tid", ""))
        if not pid.isdigit() or not tid.isdigit():
            skipped += 1
            continue
        proc_dir = root / pid
        task_dir = proc_dir / "task" / tid
        if (
            process_uid(proc_dir) != os.getuid()
            or proc_start_time(proc_dir / "stat") != str(record.get("process_start", ""))
            or proc_start_time(task_dir / "stat") != str(record.get("thread_start", ""))
            or read_text(proc_dir / "comm") != str(record.get("comm", ""))
        ):
            skipped += 1
            continue

        applied_affinity = record.get("applied_affinity")
        original_affinity = record.get("original_affinity")
        if isinstance(applied_affinity, list) and isinstance(original_affinity, list):
            try:
                current_affinity = sorted(os.sched_getaffinity(int(tid)))
                if current_affinity == sorted(int(cpu) for cpu in applied_affinity):
                    os.sched_setaffinity(int(tid), set(int(cpu) for cpu in original_affinity))
                    if sorted(os.sched_getaffinity(int(tid))) == sorted(int(cpu) for cpu in original_affinity):
                        restored_affinity += 1
            except (OSError, ValueError, TypeError, ProcessLookupError):
                skipped += 1

        applied_nice = record.get("applied_nice")
        original_nice = record.get("original_nice")
        if isinstance(applied_nice, int) and isinstance(original_nice, int):
            try:
                current_nice = os.getpriority(os.PRIO_PROCESS, int(tid))
                if current_nice == applied_nice:
                    os.setpriority(os.PRIO_PROCESS, int(tid), original_nice)
                    if os.getpriority(os.PRIO_PROCESS, int(tid)) == original_nice:
                        restored_nice += 1
            except (OSError, ValueError, TypeError, ProcessLookupError):
                skipped += 1
    return {
        "restored_affinity": restored_affinity,
        "restored_nice": restored_nice,
        "skipped": skipped,
    }


def discover_user_threads(
    rules: list[dict[str, str]],
    proc_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Find matching current-user processes and their schedulable Linux threads."""
    root = proc_root or PROC_ROOT
    uid = os.getuid()
    names_to_rule = {rule["match"]: rule for rule in rules}
    discovered: list[dict[str, Any]] = []
    try:
        proc_dirs = list(root.iterdir())
    except OSError:
        return discovered
    for proc_dir in proc_dirs:
        if not proc_dir.name.isdigit() or process_uid(proc_dir) != uid:
            continue
        names = process_names(proc_dir)
        matching = next((name for name in sorted(names) if name in names_to_rule), None)
        if matching is None:
            continue
        process_start = proc_start_time(proc_dir / "stat")
        comm = read_text(proc_dir / "comm")
        if not process_start or not comm:
            continue
        rule = names_to_rule[matching]
        try:
            task_dirs = list((proc_dir / "task").iterdir())
        except OSError:
            continue
        for task_dir in task_dirs:
            if not task_dir.name.isdigit():
                continue
            thread_start = proc_start_time(task_dir / "stat")
            if not thread_start:
                continue
            tid = int(task_dir.name)
            try:
                affinity = sorted(os.sched_getaffinity(tid))
                nice = os.getpriority(os.PRIO_PROCESS, tid)
            except (OSError, ProcessLookupError):
                continue
            discovered.append({
                "pid": int(proc_dir.name),
                "tid": tid,
                "comm": comm,
                "process_start": process_start,
                "thread_start": thread_start,
                "rule_match": matching,
                "profile": rule["profile"],
                "current_affinity": affinity,
                "current_nice": nice,
            })
    return discovered


def apply_rules_cycle(
    proc_root: Path | None = None,
) -> dict[str, Any]:
    """Apply new matching rules once per thread; preserve previous user changes."""
    rules = load_rules()
    signature = config_signature(rules)
    if STATE_FILE.is_symlink():
        return {"applied": 0, "matched_threads": 0, "message": "Refusing to follow process-director state symlink."}
    state = load_json(STATE_FILE) if STATE_FILE.exists() else None
    if state is not None and state.get("rules_signature") != signature:
        restored = restore_state(state, proc_root)
        log(
            f"Rules changed; restored unchanged FLASH settings on "
            f"{restored['restored_affinity']} thread affinities and "
            f"{restored['restored_nice']} nice values."
        )
        # The saved snapshot belongs to the old rules generation. Once that
        # generation has been restored (or its conflicts safely skipped), do
        # not keep re-reading it on every daemon cycle.
        STATE_FILE.unlink(missing_ok=True)
        state = None
    if not rules:
        if state:
            restored = restore_state(state, proc_root)
            STATE_FILE.unlink(missing_ok=True)
            return {
                "applied": 0, "matched_threads": 0,
                "message": f"No active process rules; restored {restored['restored_affinity']} affinities and {restored['restored_nice']} nice values.",
            }
        return {"applied": 0, "matched_threads": 0, "message": "No process rules configured; no processes changed."}

    if state is None:
        state = {"version": VERSION, "rules_signature": signature, "threads": []}
        # Persist the new rules baseline even when no matching process exists yet.
        # This prevents repeated restore attempts and lets future threads join
        # the same exact rule generation.
        if not save_json(STATE_FILE, state):
            return {
                "applied": 0, "matched_threads": 0,
                "message": "Could not save process rules baseline; no process values changed.",
            }
    existing = state.get("threads", [])
    if not isinstance(existing, list):
        return {"applied": 0, "matched_threads": 0, "message": "Saved process-director state is invalid; no changes made."}
    tracked = {record_key(item) for item in existing if isinstance(item, dict)}
    discovered = discover_user_threads(rules, proc_root)
    topology = TUNER.discover_cpu_topology()
    additions: list[dict[str, Any]] = []
    for thread in discovered:
        key = (
            thread["pid"], thread["tid"],
            thread["process_start"], thread["thread_start"],
        )
        if key in tracked:
            continue
        try:
            target = TUNER.select_cpu_profile_cpu_set(topology, thread["profile"])
            target &= set(thread["current_affinity"])
        except (ValueError, TypeError):
            continue
        if not target:
            continue
        original_affinity = list(thread["current_affinity"])
        apply_affinity = sorted(target) if target != set(original_affinity) else None
        original_nice = int(thread["current_nice"])
        apply_nice = max(original_nice, 5) if thread["profile"] == "background" and original_nice < 5 else None
        if apply_affinity is None and apply_nice is None:
            tracked.add(key)
            continue
        additions.append({
            "pid": thread["pid"],
            "tid": thread["tid"],
            "comm": thread["comm"],
            "process_start": thread["process_start"],
            "thread_start": thread["thread_start"],
            "profile": thread["profile"],
            "original_affinity": original_affinity,
            "applied_affinity": apply_affinity,
            "original_nice": original_nice,
            "applied_nice": apply_nice,
        })
        tracked.add(key)

    if additions:
        state["threads"] = existing + additions
        if not save_json(STATE_FILE, state):
            return {"applied": 0, "matched_threads": len(discovered), "message": "Could not save process rollback state; no process values changed."}

    applied = 0
    for record in additions:
        tid = int(record["tid"])
        if record["applied_affinity"] is not None:
            try:
                if sorted(os.sched_getaffinity(tid)) == sorted(record["original_affinity"]):
                    os.sched_setaffinity(tid, set(record["applied_affinity"]))
                    if sorted(os.sched_getaffinity(tid)) == sorted(record["applied_affinity"]):
                        applied += 1
                    else:
                        record["applied_affinity"] = None
                else:
                    record["applied_affinity"] = None
            except (OSError, ProcessLookupError):
                record["applied_affinity"] = None
        if record["applied_nice"] is not None:
            try:
                if os.getpriority(os.PRIO_PROCESS, tid) == record["original_nice"]:
                    os.setpriority(os.PRIO_PROCESS, tid, int(record["applied_nice"]))
                    if os.getpriority(os.PRIO_PROCESS, tid) == record["applied_nice"]:
                        applied += 1
                    else:
                        record["applied_nice"] = None
                else:
                    record["applied_nice"] = None
            except (OSError, ProcessLookupError):
                record["applied_nice"] = None
    if additions:
        save_json(STATE_FILE, state)
    return {
        "applied": applied,
        "matched_threads": len(discovered),
        "message": f"Applied {applied} thread setting(s) across {len(discovered)} matching user thread(s).",
    }


def signal_handler(_signum: int, _frame: Any) -> None:
    global STOP
    STOP = True


def run_daemon() -> int:
    if os.geteuid() == 0:
        log("Run this service as the logged-in user, never as root.")
        return 1
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    log(f"Process Director {VERSION} started; checking every {POLL_INTERVAL}s.")
    consecutive_failures = 0
    while not STOP:
        try:
            result = apply_rules_cycle()
            consecutive_failures = 0
            log(result["message"])
        except Exception as exc:
            consecutive_failures += 1
            log(
                f"Process Director cycle failed safely ({consecutive_failures}/3): "
                f"{type(exc).__name__}: {exc}"
            )
            if consecutive_failures >= 3:
                state = load_json(STATE_FILE)
                if state:
                    restored = restore_state(state)
                    STATE_FILE.unlink(missing_ok=True)
                    log(
                        "Automatic recovery restored "
                        f"{restored['restored_affinity']} thread CPU masks and "
                        f"{restored['restored_nice']} nice values where unchanged."
                    )
                consecutive_failures = 0
        for _ in range(POLL_INTERVAL):
            if STOP:
                break
            time.sleep(1)
    state = load_json(STATE_FILE)
    if state:
        restored = restore_state(state)
        log(
            f"Stopped; restored {restored['restored_affinity']} CPU masks and "
            f"{restored['restored_nice']} nice values where unchanged."
        )
        STATE_FILE.unlink(missing_ok=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="FLASH per-user process/thread CPU profile rules."
    )
    parser.add_argument(
        "command", nargs="?", choices=("init", "enable", "enable-reset", "disable", "status", "apply", "restore", "daemon"),
        default="status",
    )
    args = parser.parse_args()
    if os.geteuid() == 0:
        print("Run Process Director commands as your normal desktop user, not sudo.", file=sys.stderr)
        return 1
    if args.command == "init":
        created = init_config()
        print(f"Process rules file {'created' if created else 'already exists'}: {CONFIG_FILE}")
        return 0
    if args.command in {"enable", "enable-reset"}:
        result = seed_default_rules(force=args.command == "enable-reset")
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.command in {"disable", "restore"}:
        result = disable_rules()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.command == "status":
        rules = load_rules()
        state = load_json(STATE_FILE) or {}
        print(json.dumps({
            "version": VERSION,
            "config_file": str(CONFIG_FILE),
            "rules": rules,
            "tracked_threads": len(state.get("threads", [])),
        }, indent=2, sort_keys=True))
        return 0
    if args.command == "apply":
        print(json.dumps(apply_rules_cycle(), indent=2, sort_keys=True))
        return 0
    if args.command == "restore":
        state = load_json(STATE_FILE)
        if not state:
            print("No saved process-director state exists.")
            return 0
        result = restore_state(state)
        STATE_FILE.unlink(missing_ok=True)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    return run_daemon()


if __name__ == "__main__":
    raise SystemExit(main())
