#!/usr/bin/env python3
"""Root-scoped, allowlisted OS maintenance for FLASH Cache Cleaner."""
# FLASH_KALI_CACHE_CLEANER_SYSTEM_V1

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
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
) -> int:
    """Apply fixed, conservative OS cleanup operations. Never uninstall packages."""
    runner = runner or subprocess.run
    which = which or find_system_binary
    failures = 0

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


def main() -> int:
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        print("[FLASH][ERROR] System maintenance must run as root through its managed systemd unit.", file=sys.stderr)
        return 2
    return run_system_cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
