#!/usr/bin/env python3
"""Root-scoped, allowlisted OS maintenance for FLASH Cache Cleaner."""
# FLASH_KALI_CACHE_CLEANER_SYSTEM_V1

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import pwd
import shutil
import stat
import socket
import subprocess
import sys
import threading
import time
from typing import Callable

PACKAGE_MANAGER_PROCESSES = frozenset({
    "apt", "apt-get", "dpkg", "dpkg-deb", "unattended-upgrade",
    "unattended-upgr", "packagekitd", "aptd", "aptdaemon",
    "apt.systemd.daily", "apt.systemd.dai",
})

SYSTEM_BINARIES = {
    "systemd-tmpfiles": ("/usr/bin/systemd-tmpfiles", "/bin/systemd-tmpfiles"),
    "apt-get": ("/usr/bin/apt-get", "/bin/apt-get"),
    "journalctl": ("/usr/bin/journalctl", "/bin/journalctl"),
}
MIN_INTERACTIVE_UID = 1000
NON_INTERACTIVE_SHELLS = frozenset({"false", "nologin"})
USER_CACHE_TARGETS = (
    "app-caches", "app-logs", "thumbnails", "fontconfig", "mesa",
    "pip", "uv", "npm", "yarn", "pnpm", "poetry", "composer",
    "go-build", "ccache", "meson", "cargo", "gradle", "media-apps",
    "browser", "discord", "gpu-shaders", "ai-apps",
)


def _safe_home_directory(raw_home: str) -> Path | None:
    """Accept an existing absolute home only when no path component is a symlink."""
    try:
        candidate = Path(raw_home)
        if (
            not candidate.is_absolute()
            or candidate == Path("/")
            or ".." in candidate.parts
        ):
            return None
        current = Path("/")
        for part in candidate.parts[1:]:
            current = current / part
            info = current.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                return None
        resolved = candidate.resolve(strict=True)
        if resolved != candidate:
            return None
        return candidate
    except (OSError, RuntimeError, TypeError, ValueError):
        return None


def managed_user_homes(*, user_records=None) -> list[tuple[int, Path]]:
    """Return root and local interactive-user homes, excluding unsafe/service homes.

    UID 0 is included explicitly. Other accounts must have UID >= 1000 and a
    configured interactive shell. Missing homes, symlinked path components,
    and ambiguous shared home directories are excluded.
    """
    try:
        records = pwd.getpwall() if user_records is None else user_records
    except (OSError, KeyError) as exc:
        print(f"[FLASH][WARN] User account inventory is unavailable; home cleanup skipped: {exc}", flush=True)
        return []

    accepted = []
    owners_by_home = {}
    rejected_shared_homes = set()

    for record in records:
        try:
            uid = int(record.pw_uid)
            name = str(record.pw_name)
            shell = str(getattr(record, "pw_shell", "") or "")
            raw_home = str(record.pw_dir)
        except (AttributeError, TypeError, ValueError):
            continue

        if uid != 0:
            if uid < MIN_INTERACTIVE_UID or not shell.startswith("/"):
                continue
            if Path(shell).name.casefold() in NON_INTERACTIVE_SHELLS:
                continue

        home = _safe_home_directory(raw_home)
        if home is None:
            continue
        previous_uid = owners_by_home.get(home)
        if previous_uid is not None and previous_uid != uid:
            rejected_shared_homes.add(home)
            continue
        owners_by_home[home] = uid
        accepted.append((uid, home, name))

    return sorted(
        ((uid, home) for uid, home, _name in accepted if home not in rejected_shared_homes),
        key=lambda item: (item[0], str(item[1])),
    )


def clean_all_user_cache_data(
    *,
    cache_engine=None,
    user_records=None,
    proc_root: Path = Path("/proc"),
) -> int:
    """Run the shared cache/log/browser allowlist against every managed local home."""
    if cache_engine is None:
        try:
            import flash_kali_cache_cleaner_core as cache_engine
        except ImportError as exc:
            print(f"[FLASH][WARN] Shared cache engine unavailable; user cache sweep skipped: {exc}")
            return 1

    homes = managed_user_homes(user_records=user_records)
    if not homes:
        print("[FLASH][INFO] No eligible local user home directories were found.")
        return 0

    try:
        running_browsers = cache_engine.find_running_browsers()
        if running_browsers is None:
            running_browsers = ["process-check-unavailable"]
    except Exception as exc:
        print(f"[FLASH][WARN] Browser process check failed; browser caches will be preserved: {exc}")
        running_browsers = ["process-check-unavailable"]

    try:
        running_discord = cache_engine.find_running_discord()
        if running_discord is None:
            running_discord = ["process-check-unavailable"]
    except Exception as exc:
        print(f"[FLASH][WARN] Discord process check failed; Discord caches will be preserved: {exc}")
        running_discord = ["process-check-unavailable"]

    try:
        running_steam = cache_engine.find_running_steam()
        if running_steam is None:
            running_steam = ["process-check-unavailable"]
    except Exception as exc:
        print(f"[FLASH][WARN] Steam process check failed; Steam shader caches will be preserved: {exc}")
        running_steam = ["process-check-unavailable"]

    failures = 0
    for uid, home in homes:
        for target_id in USER_CACHE_TARGETS:
            try:
                result = cache_engine.clean_target(
                    target_id,
                    home=home,
                    running_browsers=running_browsers,
                    running_discord=running_discord,
                    running_steam=running_steam,
                    process_uid=uid,
                    proc_root=proc_root,
                )
            except Exception as exc:
                print(
                    f"[FLASH][WARN] User cache cleanup failed for UID {uid} ({target_id}): {exc}",
                    flush=True,
                )
                failures += 1
                continue

            status = str(result.get("status", "error")).casefold()
            removed = int(result.get("removed", 0) or 0)
            if status == "error":
                failures += 1
                print(
                    f"[FLASH][WARN] User cache cleanup reported an error for UID {uid} ({target_id}).",
                    flush=True,
                )
            elif removed:
                print(
                    f"[FLASH][INFO] UID {uid}: {target_id} cleanup removed {removed} cache/log entries.",
                    flush=True,
                )
            elif status == "skipped":
                print(
                    f"[FLASH][INFO] UID {uid}: {target_id} preserved by an active-use or safety check.",
                    flush=True,
                )

    return 1 if failures else 0


def find_system_binary(name: str) -> str | None:
    """Resolve only fixed system binary paths; never trust an inherited PATH as root."""
    for raw_path in SYSTEM_BINARIES.get(name, ()):
        candidate = Path(raw_path)
        try:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        except OSError:
            continue
    return None


def active_package_manager_processes(proc_root: Path = Path("/proc")) -> list[str] | None:
    """Return active package-manager process names; None means the check failed.

    A process disappearing while it is inspected is harmless. Any other
    inspection error fails closed so APT archives are never cleaned blindly.
    """
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return None

    active = set()
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            continue
        except OSError:
            return None

        process_name = comm
        try:
            first_arg = (entry / "cmdline").read_bytes().split(b"\0", 1)[0]
            if first_arg:
                process_name = os.path.basename(os.fsdecode(first_arg)) or comm
        except FileNotFoundError:
            continue
        except OSError:
            return None

        if (
            comm in PACKAGE_MANAGER_PROCESSES
            or process_name in PACKAGE_MANAGER_PROCESSES
            or process_name.startswith("apt.systemd.daily")
        ):
            active.add(comm or process_name)

    return sorted(active)


def _run_step(
    label: str,
    command: list[str],
    *,
    runner: Callable,
    timeout: int,
) -> bool:
    try:
        result = runner(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"[FLASH][WARN] {label} timed out; continuing with the remaining maintenance steps.")
        return False
    except OSError as exc:
        print(f"[FLASH][WARN] {label} could not run: {exc}")
        return False

    if result.returncode != 0:
        details = (result.stderr or result.stdout or "command returned a non-zero status").strip()
        print(f"[FLASH][WARN] {label} failed: {details[-500:]}")
        return False

    details = (result.stdout or "").strip()
    print(f"[FLASH][INFO] {label} completed." + (f" {details[-500:]}" if details else ""))
    return True


def run_system_cleanup(
    *,
    runner: Callable | None = None,
    which: Callable | None = None,
    proc_root: Path = Path("/proc"),
    user_cache_cleaner: Callable | None = None,
) -> int:
    """Apply fixed, conservative OS and all-user cache maintenance operations."""
    runner = runner or subprocess.run
    which = which or find_system_binary
    failures = 0

    # All-user cache cleanup is performed only by the managed root service.
    # It reuses the core allowlist and per-UID open-file checks; no shell or
    # arbitrary path command is exposed to the user-space service.
    cleaner = user_cache_cleaner
    if cleaner is None and hasattr(os, "geteuid") and os.geteuid() == 0:
        cleaner = clean_all_user_cache_data
    if cleaner is not None:
        try:
            failures += bool(cleaner(proc_root=proc_root))
        except Exception as exc:
            print(f"[FLASH][WARN] All-user cache maintenance failed safely: {exc}", flush=True)
            failures += 1

    # Use the distribution's tmpfiles age policy. This removes only entries
    # whose configured lifetime has expired; it does not empty /tmp blindly.
    tmpfiles = which("systemd-tmpfiles")
    if tmpfiles:
        failures += not _run_step(
            "Age-expired system temporary/cache cleanup",
            [tmpfiles, "--clean"],
            runner=runner,
            timeout=180,
        )
    else:
        print("[FLASH][WARN] systemd-tmpfiles is unavailable; OS temporary files were left untouched.")
        failures += 1

    # Delete downloaded .deb archives only. Do not remove package indexes,
    # installed packages, dependencies, or package-manager state.
    apt_get = which("apt-get")
    if apt_get:
        active = active_package_manager_processes(proc_root)
        if active is None:
            print("[FLASH][WARN] APT archive cleanup skipped because process activity could not be checked.")
            failures += 1
        elif active:
            print("[FLASH][INFO] APT archive cleanup skipped; package management is active: " + ", ".join(active))
        else:
            failures += not _run_step(
                "APT downloaded package archive cleanup",
                [apt_get, "-o", "DPkg::Lock::Timeout=15", "clean"],
                runner=runner,
                timeout=90,
            )
    else:
        print("[FLASH][INFO] apt-get is unavailable; APT archive cleanup skipped.")

    # Rotate first so vacuum can remove old archived journal files. Current
    # journal files and non-journal /var/log files are not manually deleted.
    journalctl = which("journalctl")
    if journalctl:
        if not _run_step(
            "System journal rotation",
            [journalctl, "--rotate"],
            runner=runner,
            timeout=60,
        ):
            failures += 1
        if not _run_step(
            "System journal retention (14 days / 200 MiB)",
            [journalctl, "--vacuum-time=14d", "--vacuum-size=200M"],
            runner=runner,
            timeout=180,
        ):
            failures += 1
    else:
        print("[FLASH][WARN] journalctl is unavailable; system journal retention was not changed.")
        failures += 1

    return 1 if failures else 0


MIN_WATCH_INTERVAL_SECONDS = 1.0
MIN_CLEANUP_COOLDOWN_SECONDS = 300.0
MIN_MAINTENANCE_INTERVAL_SECONDS = 3600.0
DEFAULT_MAINTENANCE_INTERVAL_SECONDS = 86400.0
SYSTEM_MONITOR_PATHS = ("/", "/var")


def systemd_notify(message: str, *, notify_socket: str | None = None) -> bool:
    """Send a systemd sd_notify datagram, supporting filesystem and abstract sockets."""
    address = notify_socket if notify_socket is not None else os.environ.get("NOTIFY_SOCKET")
    if not address:
        return False
    if address.startswith("@"):
        address = "\0" + address[1:]
    payload = message.encode("utf-8")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.settimeout(2.0)
            client.connect(address)
            client.sendall(payload)
        return True
    except OSError as exc:
        print(f"[FLASH][WARN] systemd notification failed: {exc}", file=sys.stderr, flush=True)
        return False


def watchdog_interval_seconds(watchdog_usec: int | None = None) -> float | None:
    """Return a safe heartbeat period for the current systemd watchdog."""
    if watchdog_usec is None:
        raw = os.environ.get("WATCHDOG_USEC")
        if not raw:
            return None
        try:
            watchdog_usec = int(raw)
        except (TypeError, ValueError):
            return None
        watchdog_pid = os.environ.get("WATCHDOG_PID")
        if watchdog_pid:
            try:
                if int(watchdog_pid) != os.getpid():
                    return None
            except ValueError:
                return None

    if watchdog_usec <= 0:
        raise ValueError("WATCHDOG_USEC must be greater than zero.")
    return max(0.1, min(1.0, (watchdog_usec / 1_000_000.0) / 3.0))


def watchdog_heartbeat_loop(
    stop_event,
    interval: float,
    *,
    notify: Callable | None = None,
) -> None:
    """Keep systemd's watchdog alive while the monitor performs bounded work."""
    send_notification = notify or systemd_notify
    while not stop_event.wait(interval):
        if send_notification("WATCHDOG=1") is False:
            print("[FLASH][WARN] Could not send systemd watchdog heartbeat.", file=sys.stderr, flush=True)


def system_storage_is_low(
    *,
    disk_usage: Callable | None = None,
    min_free_percent: float = 15.0,
    min_free_gb: float = 10.0,
    monitor_paths: tuple[str, ...] | None = None,
) -> bool:
    """Return whether a system or managed home filesystem reached its low-space threshold."""
    disk_usage = disk_usage or shutil.disk_usage
    percent_limit = float(min_free_percent)
    gigabyte_limit = float(min_free_gb)
    if not math.isfinite(percent_limit) or not 0.0 <= percent_limit <= 100.0:
        raise ValueError("Minimum free-space percentage must be between 0 and 100.")
    if not math.isfinite(gigabyte_limit) or gigabyte_limit < 0.0:
        raise ValueError("Minimum free-space GiB must be a finite non-negative number.")
    if percent_limit == 0.0 and gigabyte_limit == 0.0:
        raise ValueError("At least one system free-space threshold must be greater than zero.")

    byte_limit = int(gigabyte_limit * (1024 ** 3))
    for mount_point in (monitor_paths or SYSTEM_MONITOR_PATHS):
        try:
            usage = disk_usage(mount_point)
            total = int(usage.total)
            free = max(0, int(usage.free))
        except (OSError, AttributeError, TypeError, ValueError, OverflowError):
            continue
        if total <= 0:
            continue
        free_percent = (free / total) * 100.0
        if (
            (percent_limit > 0.0 and free_percent <= percent_limit)
            or (byte_limit > 0 and free <= byte_limit)
        ):
            return True
    return False


def watch_system_cleanup(
    *,
    interval: float = MIN_WATCH_INTERVAL_SECONDS,
    cooldown: float = MIN_CLEANUP_COOLDOWN_SECONDS,
    maintenance_interval: float = DEFAULT_MAINTENANCE_INTERVAL_SECONDS,
    min_free_percent: float = 15.0,
    min_free_gb: float = 10.0,
    runner: Callable | None = None,
    which: Callable | None = None,
    proc_root: Path = Path("/proc"),
    stop_event=None,
    disk_usage: Callable | None = None,
    clock: Callable | None = None,
    notify: Callable | None = None,
    watchdog_usec: int | None = None,
) -> int:
    """Run boot and daily system maintenance plus throttled low-space recovery.

    The monitor performs only lightweight filesystem free-space queries during
    healthy operation. Scheduled maintenance runs at the configured interval;
    low-space maintenance can run sooner after the cooldown has expired.
    """
    interval = float(interval)
    cooldown = float(cooldown)
    maintenance_interval = float(maintenance_interval)
    if not math.isfinite(interval) or interval < MIN_WATCH_INTERVAL_SECONDS:
        raise ValueError("System monitor interval cannot be shorter than one second.")
    if not math.isfinite(cooldown) or cooldown < MIN_CLEANUP_COOLDOWN_SECONDS:
        raise ValueError("System cleanup cooldown cannot be shorter than 300 seconds.")
    if not math.isfinite(maintenance_interval) or maintenance_interval < MIN_MAINTENANCE_INTERVAL_SECONDS:
        raise ValueError("Scheduled system maintenance interval cannot be shorter than 3600 seconds.")

    stop_event = stop_event or threading.Event()
    disk_usage = disk_usage or shutil.disk_usage
    clock = clock or time.monotonic
    send_notification = notify or systemd_notify
    heartbeat_interval = watchdog_interval_seconds(watchdog_usec)
    managed_homes = managed_user_homes()
    monitor_paths = tuple(dict.fromkeys((*SYSTEM_MONITOR_PATHS, *(str(home) for _uid, home in managed_homes))))
    heartbeat_stop = threading.Event()
    heartbeat_thread = None

    send_notification("READY=1\nSTATUS=Root Storage Sense monitor is ready")
    if heartbeat_interval is not None:
        heartbeat_thread = threading.Thread(
            target=watchdog_heartbeat_loop,
            args=(heartbeat_stop, heartbeat_interval),
            kwargs={"notify": send_notification},
            name="flash-systemd-watchdog",
            daemon=True,
        )
        heartbeat_thread.start()

    print(
        "[FLASH][INFO] Root Storage Sense active: 1-second checks; "
        f"scheduled maintenance every {maintenance_interval:g} seconds; "
        f"low-space cleanup has a {cooldown:g}-second cooldown.",
        flush=True,
    )
    try:
        run_system_cleanup(runner=runner, which=which, proc_root=proc_root)
        last_cleanup = clock()

        while not stop_event.is_set():
            low_space = system_storage_is_low(
                disk_usage=disk_usage,
                min_free_percent=min_free_percent,
                min_free_gb=min_free_gb,
                monitor_paths=monitor_paths,
            )
            now = clock()
            scheduled_due = now - last_cleanup >= maintenance_interval
            low_space_due = low_space and now - last_cleanup >= cooldown
            if scheduled_due or low_space_due:
                reason = "daily schedule" if scheduled_due and not low_space else "low storage threshold"
                print(f"[FLASH][INFO] {reason} reached; starting a throttled system maintenance pass.", flush=True)
                run_system_cleanup(runner=runner, which=which, proc_root=proc_root)
                last_cleanup = clock()
            stop_event.wait(interval)
    finally:
        heartbeat_stop.set()
        if heartbeat_thread is not None:
            heartbeat_thread.join(timeout=max(1.0, heartbeat_interval or 1.0) + 1.0)
        send_notification("STOPPING=1\nSTATUS=Root Storage Sense monitor is stopping")

    print("[FLASH][INFO] Root Storage Sense monitor stopped.", flush=True)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="FLASH root-owned OS cache and temporary-file maintenance."
    )
    parser.add_argument("--watch", action="store_true", help="monitor system storage continuously")
    parser.add_argument(
        "--watch-interval",
        type=float,
        default=MIN_WATCH_INTERVAL_SECONDS,
        help="storage-check interval in seconds (minimum 1; default 1)",
    )
    parser.add_argument(
        "--watch-cooldown",
        type=float,
        default=MIN_CLEANUP_COOLDOWN_SECONDS,
        help="minimum seconds between cleanup passes while storage is low (minimum 300; default 300)",
    )
    parser.add_argument(
        "--maintenance-interval",
        type=float,
        default=DEFAULT_MAINTENANCE_INTERVAL_SECONDS,
        help="scheduled system maintenance interval in seconds (minimum 3600; default 86400)",
    )
    parser.add_argument(
        "--min-free-percent",
        type=float,
        default=15.0,
        help="system filesystem low-space threshold percentage (default 15)",
    )
    parser.add_argument(
        "--min-free-gb",
        type=float,
        default=10.0,
        help="system filesystem low-space threshold in GiB (default 10)",
    )
    args = parser.parse_args(argv)

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        print("[FLASH][ERROR] System maintenance must run as root through its managed systemd unit.", file=sys.stderr)
        return 2
    if args.watch:
        try:
            return watch_system_cleanup(
                interval=args.watch_interval,
                cooldown=args.watch_cooldown,
                maintenance_interval=args.maintenance_interval,
                min_free_percent=args.min_free_percent,
                min_free_gb=args.min_free_gb,
            )
        except (OSError, ValueError, TypeError) as exc:
            print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
            return 2
    return run_system_cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
