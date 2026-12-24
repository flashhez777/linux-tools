#!/usr/bin/env python3
"""Unified Python CLI for FLASH Kali Cache Cleaner.

The desktop GUI and this CLI share flash_kali_cache_cleaner_core. This file is
an interface only: it does not duplicate the cache allowlist or deletion code.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from datetime import datetime, timezone
from typing import Callable, TextIO

import flash_kali_cache_cleaner_core as core


APP_NAME = "FLASH Kali Cache Cleaner"
APP_MARKER = "FLASH_KALI_CACHE_CLEANER_CLI_V1"
VERSION = "2026.12.23.1"
APT_ARCHIVE_DIR = Path("/var/cache/apt/archives")
PACKAGE_MANAGER_PROCESSES = (
    "apt",
    "apt-get",
    "dpkg",
    "unattended-upgrade",
    "packagekitd",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flash-kali-cache-cleaner",
        description=(
            "Analyse and safely clear selected regenerable caches on Kali Linux "
            "and compatible Debian-family systems."
        ),
        epilog=(
            "The CLI and desktop application use the same Python cache engine. "
            "APT archive cleaning is separate and is never enabled in user-only mode."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    parser.add_argument(
        "--profile",
        choices=core.PROFILE_OPTIONS,
        default="Recommended",
        help="cache profile to analyse (default: Recommended)",
    )
    parser.add_argument(
        "--target",
        dest="targets",
        action="append",
        choices=tuple(item["id"] for item in core.CACHE_TARGETS),
        help="select one allowlisted category; may be repeated and overrides --profile",
    )
    parser.add_argument("--dry-run", action="store_true", help="analyse and print the plan without changing files")
    parser.add_argument("--yes", action="store_true", help="approve cleanup without an interactive prompt")
    parser.add_argument("--user-only", action="store_true", help="never inspect or clean the system APT archive")
    parser.add_argument("--no-apt", action="store_true", help="skip the optional system APT archive")
    parser.add_argument("--json", action="store_true", help="write the final report as JSON to stdout")
    parser.add_argument("--report", metavar="PATH", help="save a privacy-conscious JSON report to PATH")
    parser.add_argument("--quiet", action="store_true", help="suppress progress and informational messages")
    parser.add_argument("--list-targets", action="store_true", help="list available cache categories and exit")
    return parser


def resolve_target_ids(profile: str, targets=None) -> list[str]:
    """Resolve user choices exclusively against the core's fixed cache allowlist."""
    if targets:
        requested = {str(value) for value in targets}
        known = {item["id"] for item in core.CACHE_TARGETS}
        unknown = requested - known
        if unknown:
            raise ValueError("Unknown cache target(s): " + ", ".join(sorted(unknown)))
        return [item["id"] for item in core.CACHE_TARGETS if item["id"] in requested]
    return core.target_ids_for_profile(profile)


def apt_archive_size(path: Path = APT_ARCHIVE_DIR) -> int:
    """Count regular .deb/.udeb archives without following links or scanning elsewhere."""
    try:
        if path.is_symlink() or not path.is_dir():
            return 0
        total = 0
        with os.scandir(path) as entries:
            for entry in entries:
                if not entry.name.endswith((".deb", ".udeb")):
                    continue
                try:
                    if entry.is_file(follow_symlinks=False):
                        info = entry.stat(follow_symlinks=False)
                        if stat.S_ISREG(info.st_mode):
                            total += info.st_size
                except OSError:
                    continue
        return total
    except OSError:
        return 0


def _package_manager_activity(
    runner: Callable = subprocess.run,
    which: Callable = shutil.which,
) -> tuple[bool, list[str]]:
    pgrep = which("pgrep")
    if not pgrep:
        return True, ["process-check-unavailable"]

    active = []
    for process_name in PACKAGE_MANAGER_PROCESSES:
        try:
            result = runner(
                [pgrep, "-x", process_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return True, ["process-check-unavailable"]
        if result.returncode == 0:
            active.append(process_name)
        elif result.returncode not in (1,):
            return True, ["process-check-unavailable"]
    return bool(active), active


def clean_apt_archives(
    *,
    # The only permitted package operations are apt-get clean and apt-get autoclean.
    runner: Callable = subprocess.run,
    which: Callable = shutil.which,
) -> tuple[bool, str]:
    """Run only apt-get clean/autoclean, after a conservative process check."""
    apt_get = which("apt-get")
    sudo = which("sudo")
    if not apt_get:
        return False, "apt-get is unavailable; APT archive cleanup was skipped."
    if not sudo:
        return False, "sudo is unavailable; APT archive cleanup was skipped."

    busy, processes = _package_manager_activity(runner=runner, which=which)
    if busy:
        if processes == ["process-check-unavailable"]:
            return False, "APT cleanup skipped because package-manager activity could not be checked."
        return False, "APT cleanup skipped because package management is active: " + ", ".join(processes)

    try:
        authorization = runner(
            [sudo, "-v"],
            stdin=None,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
            check=False,
        )
        if authorization.returncode != 0:
            return False, "Administrator authorization failed; APT archive cleanup was skipped."

        for operation in ("clean", "autoclean"):
            result = runner(
                [sudo, apt_get, operation],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=300,
                check=False,
            )
            if result.returncode != 0:
                details = (result.stderr or result.stdout or "APT returned an error.").strip()
                return False, f"apt-get {operation} failed: {details[-500:]}"
    except subprocess.TimeoutExpired:
        return False, "APT archive cleanup timed out; installed packages were not changed."
    except OSError as exc:
        return False, f"Could not run APT archive cleanup: {exc}"

    return True, "APT downloaded package archives cleaned; installed packages were not changed."


def _confirm_cleanup(message: str, stdin_path: str = "/dev/tty") -> bool | None:
    """Read confirmation from the controlling terminal, never from a piped script."""
    try:
        with open(stdin_path, "r+", encoding="utf-8", errors="replace") as terminal:
            terminal.write(message + " [y/N] ")
            terminal.flush()
            answer = terminal.readline().strip().casefold()
    except OSError:
        return None
    return answer in {"y", "yes"}


def _disk_summary(paths: tuple[tuple[str, Path], ...]) -> list[dict]:
    """Record disk capacity without exporting the user's absolute home path."""
    results = []
    seen_devices = set()
    for label, path in paths:
        try:
            device = path.stat().st_dev
            if device in seen_devices:
                continue
            seen_devices.add(device)
            usage = shutil.disk_usage(path)
        except OSError:
            continue
        results.append({
            "filesystem": label,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "used_percent": round((usage.used / usage.total) * 100, 1) if usage.total else 0,
        })
    return results


def _human_scan_report(report: dict, apt_size: int, stream: TextIO) -> None:
    print(f"\n{APP_NAME}", file=stream)
    print("=" * 62, file=stream)
    for target in report["targets"]:
        status = "present" if target["found_paths"] else "not found"
        print(
            f"{target['label']:<38} {target['size_display']:>10}  {status}",
            file=stream,
        )
    if report["apt"]["selected"]:
        print(f"{'APT package archives':<38} {core.format_bytes(apt_size):>10}", file=stream)
    total = sum(item["size_bytes"] for item in report["targets"]) + apt_size
    print("-" * 62, file=stream)
    print(f"Estimated reclaimable: {core.format_bytes(total)}", file=stream)


def _write_report(path: str, payload: dict) -> None:
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".flash-tmp")
    try:
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, destination)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def _run(
    args: argparse.Namespace,
    *,
    home: Path | None,
    stdout: TextIO,
    stderr: TextIO,
    scanner: Callable,
    cleaner: Callable,
    confirmer: Callable,
    apt_cleaner: Callable,
    apt_sizer: Callable,
) -> int:
    selected_ids = resolve_target_ids(args.profile, args.targets)
    apt_selected = not args.user_only and not args.no_apt
    apt_size = apt_sizer() if apt_selected else 0

    if not args.quiet and not args.json:
        print(f"[FLASH][INFO] Analysing {len(selected_ids)} selected cache categories...", file=stderr)

    progress_callback = None
    if not args.quiet and not args.json:
        progress_callback = lambda current, total, label: print(
            f"[FLASH][SCAN] {label} ({current}/{total})",
            file=stderr,
        )
    scan_results = scanner(
        home=home,
        target_ids=selected_ids,
        progress_callback=progress_callback,
    )
    report = core.build_scan_report(
        scan_results,
        selected_ids=set(selected_ids),
        apt_selected=apt_selected,
        apt_size=apt_size,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    report["disk_before"] = _disk_summary((("root", Path("/")), ("home", Path(home or Path.home()))))
    report["cleanup_results"] = []

    if args.json:
        # Machine-readable mode writes exactly one JSON document to stdout.
        pass
    elif not args.quiet:
        _human_scan_report(report, apt_size, stdout)

    selected_existing = [
        item for item in scan_results
        if item.get("found_paths") and item["id"] in selected_ids
    ]
    apt_present = bool(apt_selected and apt_size > 0)

    if args.dry_run:
        if not args.quiet and not args.json:
            print("\nDry run complete. No files were changed.", file=stdout)
        if args.report:
            _write_report(args.report, report)
        if args.json:
            json.dump(report, stdout, indent=2, ensure_ascii=False)
            stdout.write("\n")
        return 0

    if not selected_existing and not apt_present:
        if not args.quiet and not args.json:
            print("\nNothing to clean: no selected cache contents or APT archives were found.", file=stdout)
        if args.report:
            _write_report(args.report, report)
        if args.json:
            json.dump(report, stdout, indent=2, ensure_ascii=False)
            stdout.write("\n")
        return 0

    total_bytes = sum(max(0, int(item.get("size", 0))) for item in scan_results) + apt_size
    if not args.yes:
        message = (
            f"Clean {len(selected_existing)} selected user-cache categories"
            + (" and the APT package archive" if apt_present else "")
            + f"? Estimated space: {core.format_bytes(total_bytes)}."
        )
        approved = confirmer(message)
        if approved is None:
            print(
                "[FLASH][ERROR] No controlling terminal is available. Review with --dry-run or use --yes to approve.",
                file=stderr,
            )
            return 2
        if not approved:
            if not args.quiet and not args.json:
                print("[FLASH][INFO] Cancelled. No files were changed.", file=stdout)
            if args.json:
                json.dump(report, stdout, indent=2, ensure_ascii=False)
                stdout.write("\n")
            return 0

    failed = 0
    for target_id in selected_ids:
        target = next(item for item in core.CACHE_TARGETS if item["id"] == target_id)
        try:
            result = cleaner(target_id, home=home)
        except Exception as exc:
            result = {"status": "error", "message": str(exc)}
        status = str(result.get("status", "error"))
        message = str(result.get("message", ""))
        report["cleanup_results"].append({
            "id": target_id,
            "label": target["label"],
            "status": status,
            "message": message,
            "removed_entries": int(result.get("removed", 0)),
        })
        if status == "error":
            failed += 1
        if not args.quiet and not args.json:
            print(f"[FLASH][{status.upper()}] {target['label']}: {message}", file=stdout)

    if apt_present:
        ok, message = apt_cleaner()
        report["cleanup_results"].append({
            "id": "apt",
            "label": "APT downloaded package archives",
            "status": "cleaned" if ok else "skipped",
            "message": message,
            "removed_entries": 0,
        })
        if not ok:
            failed += 1
        if not args.quiet and not args.json:
            print(f"[FLASH][{'INFO' if ok else 'WARN'}] {message}", file=stdout)

    report["disk_after"] = _disk_summary((("root", Path("/")), ("home", Path(home or Path.home()))))
    if args.report:
        try:
            _write_report(args.report, report)
        except OSError as exc:
            print(f"[FLASH][ERROR] Could not write report: {exc}", file=stderr)
            failed += 1

    if args.json:
        json.dump(report, stdout, indent=2, ensure_ascii=False)
        stdout.write("\n")
    elif not args.quiet:
        print("\nCleanup summary", file=stdout)
        print("=" * 62, file=stdout)
        print(
            f"Categories processed: {len(report['cleanup_results'])}",
            file=stdout,
        )
        print(f"Disk records captured: before={len(report['disk_before'])}, after={len(report['disk_after'])}", file=stdout)
        print(
            "Cleanup completed with warnings." if failed else "Cleanup completed.",
            file=stdout,
        )

    return 1 if failed else 0


def main(
    argv=None,
    *,
    home: Path | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    scanner: Callable | None = None,
    cleaner: Callable | None = None,
    confirmer: Callable | None = None,
    apt_cleaner: Callable | None = None,
    apt_sizer: Callable | None = None,
) -> int:
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    args = build_parser().parse_args(argv)

    if args.list_targets:
        for target in core.CACHE_TARGETS:
            default = "recommended" if target["default"] else "optional"
            print(f"{target['id']:<14} {target['label']} [{default}]", file=stdout)
            for relative in target["paths"]:
                print(f"  {relative}", file=stdout)
        return 0

    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print(
            "[FLASH][ERROR] Run the cleaner as your normal desktop user, not as root. "
            "APT elevation is requested separately when needed.",
            file=stderr,
        )
        return 2

    try:
        return _run(
            args,
            home=home,
            stdout=stdout,
            stderr=stderr,
            scanner=scanner or core.scan_targets,
            cleaner=cleaner or core.clean_target,
            confirmer=confirmer or _confirm_cleanup,
            apt_cleaner=apt_cleaner or clean_apt_archives,
            apt_sizer=apt_sizer or apt_archive_size,
        )
    except (OSError, ValueError, TypeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
