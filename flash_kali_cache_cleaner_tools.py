#!/usr/bin/env python3
"""Integrated Linux-native maintenance tools for FLASH Cache Cleaner."""
# FLASH_KALI_CACHE_CLEANER_TOOLS_V1

from __future__ import annotations

import argparse
import json
from pathlib import Path
import pprint
import sys
from typing import TextIO

import flash_kali_cache_cleaner_core as core
import flash_kali_maintenance as maintenance


VERSION = "2026.12.24.1"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flash-kali-cache-cleaner-tools",
        description="Health, storage, duplicate, startup, package, browser and cloud-sync maintenance for Kali Linux.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)
    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    clean = sub.add_parser("clean", parents=[output], help="preview or apply an allowlisted cache profile")
    clean.add_argument("--home", type=Path, default=Path.home())
    clean.add_argument("--profile", choices=core.PROFILE_OPTIONS, default="Recommended")
    clean.add_argument("--yes", action="store_true", help="confirm clearing the selected cache profile")

    health = sub.add_parser("health", parents=[output], help="read-only system health check")
    health.add_argument("--home", type=Path, default=Path.home())

    disk = sub.add_parser("disk-analyze", parents=[output], help="analyze used space by directory and file type")
    disk.add_argument("path", nargs="?", type=Path, default=Path.home())
    disk.add_argument("--max-files", type=int, default=maintenance.DEFAULT_MAX_FILES)
    disk.add_argument("--top", type=int, default=25)

    large = sub.add_parser("large-files", parents=[output], help="find large files without deleting them")
    large.add_argument("path", nargs="?", type=Path, default=Path.home())
    large.add_argument("--min-size", type=int, default=500 * 1024 * 1024)
    large.add_argument("--max-files", type=int, default=maintenance.DEFAULT_MAX_FILES)
    large.add_argument("--limit", type=int, default=200)

    duplicates = sub.add_parser("duplicates", parents=[output], help="find content-identical duplicates")
    duplicates.add_argument("path", nargs="?", type=Path, default=Path.home())
    duplicates.add_argument("--min-size", type=int, default=1024)
    duplicates.add_argument("--max-files", type=int, default=maintenance.DEFAULT_MAX_FILES)
    duplicates.add_argument("--keep", choices=("newest", "oldest"), default="newest")
    duplicates.add_argument("--trash", action="store_true", help="move verified duplicates to desktop Trash")
    duplicates.add_argument("--yes", action="store_true", help="confirm moving selected duplicates to Trash")

    startup = sub.add_parser("startup", help="list or reversibly manage user startup entries")
    startup_sub = startup.add_subparsers(dest="startup_action", required=True)
    startup_list = startup_sub.add_parser("list", parents=[output])
    startup_list.add_argument("--home", type=Path, default=Path.home())
    for action in ("disable", "restore"):
        child = startup_sub.add_parser(action, parents=[output])
        child.add_argument("filename")
        child.add_argument("--home", type=Path, default=Path.home())
        child.add_argument("--yes", action="store_true", help="confirm this startup change")

    updates = sub.add_parser("updates", parents=[output], help="check APT, Flatpak and Snap updates")
    updates.add_argument("--manager", choices=("apt", "flatpak", "snap"), action="append")
    updates.add_argument("--apply", action="store_true", help="apply native package-manager updates")
    updates.add_argument("--yes", action="store_true", help="confirm system-wide package changes")

    apps = sub.add_parser("apps", help="list or uninstall installed applications")
    apps_sub = apps.add_subparsers(dest="apps_action", required=True)
    apps_sub.add_parser("list", parents=[output], help="list installed APT, Flatpak and Snap applications")
    uninstall = apps_sub.add_parser("uninstall", parents=[output], help="remove one exact installed application")
    uninstall.add_argument("manager", choices=("apt", "flatpak", "snap"))
    uninstall.add_argument("identifier")
    uninstall.add_argument("--yes", action="store_true", help="confirm package-manager removal")

    sub.add_parser("drivers", parents=[output], help="read-only kernel and device-driver inventory")
    sub.add_parser("browser-extensions", parents=[output], help="read-only browser add-on inventory")

    cloud = sub.add_parser("cloud-scan", parents=[output], help="inspect local cloud-sync folders without reading file content")
    cloud.add_argument("--home", type=Path, default=Path.home())
    cloud.add_argument("--max-files", type=int, default=maintenance.DEFAULT_MAX_FILES)
    cloud.add_argument("--min-large-bytes", type=int, default=100 * 1024 * 1024)

    performance = sub.add_parser("performance", parents=[output], help="read-only process and startup report")
    performance.add_argument("--home", type=Path, default=Path.home())

    ai = sub.add_parser("clean-ai", parents=[output], help="preview or clear explicit AI-client cache directories")
    ai.add_argument("--home", type=Path, default=Path.home())
    ai.add_argument("--yes", action="store_true", help="confirm clearing the selected AI cache directories")

    return parser


def _emit(payload: dict, *, as_json: bool, stdout: TextIO) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), file=stdout)
    else:
        print(pprint.pformat(payload, width=100, sort_dicts=False), file=stdout)


def main(argv=None, *, stdout: TextIO | None = None, home: Path | None = None) -> int:
    stdout = stdout or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        if args.command == "clean":
            selected_home = args.home if home is None else home
            target_ids = core.target_ids_for_profile(args.profile)
            scan = core.scan_targets(selected_home, target_ids=target_ids)
            if args.yes:
                results = [
                    core.clean_target(target_id, home=selected_home)
                    for target_id in target_ids
                ]
                report = {
                    "profile": args.profile,
                    "scan": scan,
                    "results": results,
                    "dry_run": False,
                }
            else:
                report = {
                    "profile": args.profile,
                    "scan": scan,
                    "dry_run": True,
                    "message": "Preview only. Use --yes to clear selected cache contents.",
                }
            _emit(report, as_json=args.json, stdout=stdout)
            failed = any(item.get("status") == "error" for item in report.get("results", []))
            return 1 if failed else 0

        if args.command == "health":
            report = maintenance.system_health(args.home if home is None else home)
            report["startup_entries"] = maintenance.list_user_startup_entries(args.home if home is None else home)
            report["software_updates"] = maintenance.check_software_updates()
            report["browser_extensions"] = maintenance.list_browser_extensions(args.home if home is None else home)
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "disk-analyze":
            report = maintenance.scan_disk_usage(args.path if home is None else home, args.max_files, args.top)
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "large-files":
            report = maintenance.find_large_files(
                args.path if home is None else home,
                min_size=args.min_size,
                max_files=args.max_files,
                limit=args.limit,
            )
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "duplicates":
            root = args.path if home is None else home
            report = maintenance.find_duplicate_files(
                root, min_size=args.min_size, max_files=args.max_files
            )
            if args.trash:
                report["trash_result"] = maintenance.trash_duplicate_files(
                    report,
                    root=root,
                    keep=args.keep,
                    confirmed=args.yes,
                )
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "startup":
            selected_home = args.home if home is None else home
            if args.startup_action == "list":
                report = {"entries": maintenance.list_user_startup_entries(selected_home), "read_only": True}
            elif not args.yes:
                report = {
                    "executed": False,
                    "filename": args.filename,
                    "action": args.startup_action,
                    "message": "Preview only. Repeat with --yes to change this user startup entry.",
                }
            elif args.startup_action == "disable":
                report = maintenance.disable_user_startup(args.filename, selected_home)
            else:
                report = maintenance.restore_user_startup(args.filename, selected_home)
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "updates":
            if args.apply:
                if not args.yes:
                    report = maintenance.apply_software_updates(
                        args.manager or ("apt", "flatpak", "snap"), confirmed=False
                    )
                else:
                    report = maintenance.apply_software_updates(
                        args.manager or ("apt", "flatpak", "snap"), confirmed=True
                    )
            else:
                report = maintenance.check_software_updates()
            _emit(report, as_json=args.json, stdout=stdout)
            return 0 if not report.get("executed") or report.get("success", True) else 1

        if args.command == "apps":
            if args.apps_action == "list":
                report = maintenance.list_installed_applications()
            else:
                report = maintenance.uninstall_application(
                    args.manager, args.identifier, confirmed=args.yes
                )
            _emit(report, as_json=args.json, stdout=stdout)
            return 0 if report.get("success", True) else 1

        if args.command == "drivers":
            _emit(maintenance.driver_report(), as_json=args.json, stdout=stdout)
            return 0

        if args.command == "browser-extensions":
            report = {"extensions": maintenance.list_browser_extensions(home), "read_only": True}
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "cloud-scan":
            report = maintenance.scan_cloud_sync_folders(
                args.home if home is None else home,
                max_files=args.max_files,
                min_large_bytes=args.min_large_bytes,
            )
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        if args.command == "performance":
            _emit(
                maintenance.performance_report(args.home if home is None else home),
                as_json=args.json,
                stdout=stdout,
            )
            return 0

        if args.command == "clean-ai":
            selected_home = args.home if home is None else home
            scan = core.scan_targets(selected_home, target_ids=["ai-apps"])
            if args.yes:
                result = core.clean_target("ai-apps", home=selected_home)
                report = {"scan": scan, "result": result, "dry_run": False}
            else:
                report = {"scan": scan, "dry_run": True, "message": "Preview only. Use --yes to clear selected cache contents."}
            _emit(report, as_json=args.json, stdout=stdout)
            return 0

        raise ValueError(f"Unknown maintenance command: {args.command}")
    except (OSError, ValueError, TypeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
