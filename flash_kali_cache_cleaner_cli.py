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
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from typing import Callable, TextIO

import flash_kali_cache_cleaner_core as core


APP_NAME = "FLASH Kali Cache Cleaner"
APP_MARKER = "FLASH_KALI_CACHE_CLEANER_CLI_V1"
VERSION = "2026.12.24.2"
APT_ARCHIVE_DIR = core.APT_ARCHIVE_DIR


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flash-kali-cache-cleaner",
        description=(
            "Analyse and safely clear selected regenerable caches on Kali Linux "
            "and compatible Debian-family systems."
        ),
        epilog=(
            "The service and CLI use the same Python cache engine. "
            "Use --storage-sense for low-space automation or --disk-cleanup for a broader manual cache cleanup."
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--quick", "--fast", dest="quick", action="store_true",
        help="quick detection without recursively measuring cache contents (default)",
    )
    mode.add_argument(
        "--analyze", "--measure", dest="quick", action="store_false",
        help="perform full recursive size analysis before cleanup",
    )
    parser.set_defaults(quick=True)
    parser.add_argument("--dry-run", action="store_true", help="detect/measure the plan without changing files")
    parser.add_argument("--yes", action="store_true", help="approve cleanup without an interactive prompt")
    parser.add_argument("--user-only", action="store_true", help="never inspect or clean the system APT archive")
    parser.add_argument("--no-apt", action="store_true", help="skip the optional system APT archive")
    parser.add_argument(
        "--storage-sense", action="store_true",
        help="check the home filesystem and clean only recommended user caches when storage is low",
    )
    parser.add_argument(
        "--min-free-percent", type=float, default=15.0,
        help="Storage Sense low-space trigger percentage (default: 15)",
    )
    parser.add_argument(
        "--min-free-gb", type=float, default=10.0,
        help="Storage Sense low-space trigger free-space floor in GiB (default: 10)",
    )
    parser.add_argument(
        "--disk-cleanup", action="store_true",
        help="manually clean all allowlisted non-browser user caches; APT remains separate",
    )
    parser.add_argument(
        "--disk-cleanup-on-critical", action="store_true",
        help="during Storage Sense, escalate to remaining non-browser caches only if space is still critically low",
    )
    parser.add_argument(
        "--critical-free-percent", type=float, default=5.0,
        help="critical Storage Sense escalation threshold (default: 5%% free)",
    )
    parser.add_argument(
        "--critical-free-gb", type=float, default=3.0,
        help="critical Storage Sense escalation threshold (default: 3 GiB free)",
    )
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
    """Compatibility alias for the shared APT archive scanner."""
    return core.apt_archive_size(path)


def clean_apt_archives(
    *,
    runner: Callable | None = None,
    which: Callable | None = None,
) -> tuple[bool, str]:
    """Use the shared APT policy with sudo for terminal sessions."""
    return core.clean_apt_archives(
        "sudo",
        runner=runner or subprocess.run,
        which=which or shutil.which,
    )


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
    print("=" * 76, file=stream)
    for target in report["targets"]:
        status = "present" if target["found_paths"] else "not found"
        print(
            f"{target['label']:<38} {target['size_display']:>24}  {status}",
            file=stream,
        )
    if report["apt"]["selected"]:
        print(f"{'APT package archives':<38} {core.format_bytes(apt_size):>10}", file=stream)
    size_incomplete = any(not item.get("size_measured", True) for item in report["targets"])
    measured_total = sum(
        item["size_bytes"] for item in report["targets"]
        if item.get("size_measured", True)
    ) + apt_size
    print("-" * 76, file=stream)
    if size_incomplete:
        print(
            f"Quick mode: recursive size measurement skipped. Measured APT only: {core.format_bytes(apt_size)}",
            file=stream,
        )
    else:
        print(f"Estimated reclaimable: {core.format_bytes(measured_total)}", file=stream)


def _write_report(path: str, payload: dict) -> None:
    """Atomically save a private JSON report without following temp-file symlinks."""
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.flash-",
        dir=str(destination.parent),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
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
    if args.storage_sense and (args.disk_cleanup or args.targets or args.profile != "Recommended"):
        raise ValueError("--storage-sense always uses the Recommended profile; remove custom profile/target options.")
    if args.disk_cleanup_on_critical and not args.storage_sense:
        raise ValueError("--disk-cleanup-on-critical requires --storage-sense.")
    if args.disk_cleanup and (args.targets or args.profile != "Recommended"):
        raise ValueError("--disk-cleanup cannot be combined with --profile or --target.")

    selected_ids = (
        core.target_ids_for_profile("Disk Cleanup")
        if args.disk_cleanup
        else resolve_target_ids(args.profile, args.targets)
    )

    storage_sense = None
    if args.storage_sense:
        home_path = Path(home or Path.home()).expanduser()
        usage = shutil.disk_usage(home_path)
        storage_sense = core.storage_sense_decision(
            usage,
            min_free_percent=args.min_free_percent,
            min_free_gb=args.min_free_gb,
        )
        if not storage_sense["low_space"]:
            report = core.build_scan_report(
                [],
                selected_ids=set(selected_ids),
                apt_selected=False,
                apt_size=0,
                generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            )
            report["disk_before"] = _disk_summary((("root", Path("/")), ("home", home_path)))
            report["storage_sense"] = storage_sense
            report["cleanup_results"] = []
            if not args.quiet and not args.json:
                print(
                    "\nStorage Sense: home volume is above threshold; no cleanup required.",
                    file=stdout,
                )
            if args.report:
                _write_report(args.report, report)
            if args.json:
                json.dump(report, stdout, indent=2, ensure_ascii=False)
                stdout.write("\n")
            return 0
        if not args.quiet and not args.json:
            print(
                "[FLASH][INFO] Storage Sense low-space trigger reached; cleaning recommended user caches only.",
                file=stdout,
            )

    apt_selected = not args.storage_sense and not args.user_only and not args.no_apt
    apt_size = apt_sizer() if apt_selected else 0

    if not args.quiet and not args.json:
        mode = "Quick-checking" if args.quick else "Analysing"
        print(f"[FLASH][INFO] {mode} {len(selected_ids)} selected cache categories...", file=stderr)

    progress_callback = None
    if not args.quick and not args.quiet and not args.json:
        progress_callback = lambda current, total, label: print(
            f"[FLASH][SCAN] {label} ({current}/{total})",
            file=stderr,
        )
    detector = core.detect_targets if args.quick else scanner
    scan_results = detector(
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
    if storage_sense is not None:
        report["storage_sense"] = storage_sense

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

    if not selected_existing and not apt_present and not (args.storage_sense and args.disk_cleanup_on_critical):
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
        estimate_text = (
            "Cache size not measured (quick mode)"
            if args.quick else f"Estimated space: {core.format_bytes(total_bytes)}"
        )
        message = (
            f"Clean {len(selected_existing)} selected user-cache categories"
            + (" and the APT package archive" if apt_present else "")
            + f"? {estimate_text}."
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

    # Storage Sense can perform a second, broader cache-only pass, but only
    # after the recommended pass and only when free space remains critical.
    if args.storage_sense and args.disk_cleanup_on_critical:
        critical_usage = shutil.disk_usage(home_path)
        critical_check = core.storage_sense_decision(
            critical_usage,
            min_free_percent=args.critical_free_percent,
            min_free_gb=args.critical_free_gb,
        )
        report["storage_sense"]["critical_check"] = critical_check
        critical_results = {
            "triggered": bool(critical_check["low_space"]),
            "profile": "Disk Cleanup",
            "categories_processed": 0,
            "reason": critical_check["trigger_reasons"],
        }

        if critical_check["low_space"]:
            recommended_ids = set(selected_ids)
            extra_ids = [
                target_id
                for target_id in core.target_ids_for_profile("Disk Cleanup")
                if target_id not in recommended_ids
            ]
            extra_scan = detector(
                home=home,
                target_ids=extra_ids,
                progress_callback=progress_callback,
            )
            extra_present = [
                item["id"] for item in extra_scan
                if item.get("found_paths") and item["id"] in extra_ids
            ]
            if not args.quiet and not args.json:
                print(
                    "[FLASH][WARN] Storage remains critical; escalating to non-browser Disk Cleanup caches.",
                    file=stdout,
                )
            for target_id in extra_present:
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
                    "phase": "critical-disk-cleanup",
                })
                if status == "error":
                    failed += 1
                critical_results["categories_processed"] += 1
                if not args.quiet and not args.json:
                    print(f"[FLASH][{status.upper()}] {target['label']}: {message}", file=stdout)
        report["storage_sense"]["critical_cleanup"] = critical_results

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
