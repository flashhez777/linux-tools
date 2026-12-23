#!/usr/bin/env python3
"""Safe cache inventory and deletion primitives for FLASH Cache Cleaner."""
# FLASH_KALI_CACHE_CLEANER_CORE_V1

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
from typing import Optional


CACHE_TARGETS = (
    {
        "id": "thumbnails",
        "group": "Desktop & graphics",
        "label": "Thumbnail previews",
        "description": "Rebuildable image and file thumbnails.",
        "paths": (".cache/thumbnails",),
        "default": True,
    },
    {
        "id": "fontconfig",
        "group": "Desktop & graphics",
        "label": "Font cache",
        "description": "Regenerated font discovery and matching data.",
        "paths": (".cache/fontconfig",),
        "default": True,
    },
    {
        "id": "mesa",
        "group": "Desktop & graphics",
        "label": "Mesa GPU shader cache",
        "description": "Recompiled by applications when required; first launch may be slower.",
        "paths": (".cache/mesa_shader_cache", ".cache/mesa_shader_cache_db"),
        "default": True,
    },
    {
        "id": "pip",
        "group": "Package-manager caches",
        "label": "Python pip downloads",
        "description": "Downloaded wheels and HTTP cache; packages may be downloaded again.",
        "paths": (".cache/pip",),
        "default": True,
    },
    {
        "id": "uv",
        "group": "Package-manager caches",
        "label": "uv package cache",
        "description": "Cached Python distributions managed by uv.",
        "paths": (".cache/uv",),
        "default": True,
    },
    {
        "id": "npm",
        "group": "Package-manager caches",
        "label": "npm content cache",
        "description": "npm's content-addressed download cache, not project node_modules.",
        "paths": (".npm/_cacache",),
        "default": True,
    },
    {
        "id": "yarn",
        "group": "Package-manager caches",
        "label": "Yarn package cache",
        "description": "Downloaded package archives; Yarn can fetch them again.",
        "paths": (".cache/yarn",),
        "default": True,
    },
    {
        "id": "pnpm",
        "group": "Package-manager caches",
        "label": "pnpm package cache",
        "description": "Only the user cache location; project dependencies are untouched.",
        "paths": (".cache/pnpm",),
        "default": False,
    },
    {
        "id": "poetry",
        "group": "Package-manager caches",
        "label": "Poetry download cache",
        "description": "Poetry's package artifact cache; not virtual environments.",
        "paths": (".cache/pypoetry/cache",),
        "default": False,
    },
    {
        "id": "composer",
        "group": "Package-manager caches",
        "label": "Composer download cache",
        "description": "PHP package archive cache; project vendor directories are untouched.",
        "paths": (".cache/composer",),
        "default": False,
    },
    {
        "id": "go-build",
        "group": "Developer caches",
        "label": "Go build cache",
        "description": "Compiled Go build results; next builds may take longer.",
        "paths": (".cache/go-build",),
        "default": False,
    },
    {
        "id": "ccache",
        "group": "Developer caches",
        "label": "C/C++ compiler cache",
        "description": "ccache object cache; source code and build folders are untouched.",
        "paths": (".cache/ccache",),
        "default": False,
    },
    {
        "id": "meson",
        "group": "Developer caches",
        "label": "Meson build cache",
        "description": "Meson-generated user cache data, not project build directories.",
        "paths": (".cache/meson",),
        "default": False,
    },
    {
        "id": "cargo",
        "group": "Developer caches",
        "label": "Cargo downloaded crate archives",
        "description": "Only registry archive downloads; Cargo registry sources and projects stay intact.",
        "paths": (".cargo/registry/cache",),
        "default": False,
    },
    {
        "id": "gradle",
        "group": "Developer caches",
        "label": "Gradle dependency and transform cache",
        "description": "Gradle may re-download dependencies and rebuild transforms.",
        "paths": (".gradle/caches",),
        "default": False,
    },
    {
        "id": "media-apps",
        "group": "Media & application caches",
        "label": "Media and desktop application caches",
        "description": "Rebuildable Electron, GStreamer, OBS, and JetBrains cache directories; projects and application settings are untouched.",
        "paths": (
            ".cache/electron",
            ".cache/gstreamer-1.0",
            ".cache/obs-studio",
            ".cache/JetBrains",
            ".cache/yt-dlp",
        ),
        "default": False,
    },
    {
        "id": "browser",
        "group": "Browser caches",
        "label": "Browser temporary caches",
        "description": "Cache directories only; cookies, profiles, passwords and bookmarks are not selected. Close browsers first.",
        "paths": (
            ".cache/mozilla/firefox",
            ".cache/chromium",
            ".cache/google-chrome",
            ".cache/BraveSoftware/Brave-Browser",
        ),
        "default": False,
    },
)

PROFILE_OPTIONS = (
    "Recommended",
    "Desktop & graphics",
    "Package-manager caches",
    "Developer caches",
    "Browser caches",
    "Media & application caches",
    "All user caches",
)


def target_ids_for_profile(profile: str) -> list:
    """Return only IDs from the fixed user-cache allowlist for a named profile."""
    if profile == "Recommended":
        return [item["id"] for item in CACHE_TARGETS if item["default"]]
    if profile == "All user caches":
        return [item["id"] for item in CACHE_TARGETS]
    if profile not in PROFILE_OPTIONS:
        raise ValueError(f"Unknown cleanup profile: {profile}")
    return [
        item["id"] for item in CACHE_TARGETS
        if item["group"] == profile
    ]


def _safe_report_paths(paths) -> list:
    """Keep only validated relative allowlist paths in exported reports."""
    safe = []
    for value in paths or ():
        candidate = PurePosixPath(str(value))
        if (
            candidate.is_absolute()
            or not candidate.parts
            or ".." in candidate.parts
            or "\\" in str(value)
        ):
            continue
        safe.append(candidate.as_posix())
    return safe


def build_scan_report(
    scan_results: list,
    selected_ids,
    apt_selected: bool = False,
    apt_size: int = 0,
    generated_at: str | None = None,
) -> dict:
    """Build a privacy-conscious report from known allowlisted scan results."""
    selected = set(selected_ids or ())
    definitions = {item["id"]: item for item in CACHE_TARGETS}
    targets = []
    for item in scan_results:
        target_id = str(item.get("id", ""))
        definition = definitions.get(target_id)
        if definition is None:
            continue
        size = max(0, int(item.get("size", 0)))
        allowed_paths = set(definition["paths"])
        found_paths = [
            path for path in _safe_report_paths(item.get("found_paths", ()))
            if path in allowed_paths
        ]
        skipped_paths = [
            path for path in _safe_report_paths(item.get("skipped_paths", ()))
            if path in allowed_paths
        ]
        targets.append({
            "id": target_id,
            "group": definition["group"],
            "label": definition["label"],
            "description": definition["description"],
            "selected": target_id in selected,
            "size_bytes": size,
            "size_display": format_bytes(size),
            "found_paths": found_paths,
            "skipped_paths": skipped_paths,
        })

    return {
        "schema_version": 1,
        "application": "FLASH Cache Cleaner",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": (
            "Fixed user-cache allowlist only. No system configuration, installed packages, "
            "browser profiles, personal files, logs, or temporary system directories are included."
        ),
        "selected_target_ids": [item["id"] for item in targets if item["selected"]],
        "targets": targets,
        "apt": {
            "selected": bool(apt_selected),
            "size_bytes": max(0, int(apt_size)) if apt_selected else 0,
            "scope": (
                "APT downloaded package archives only; separate Polkit action."
                if apt_selected else "Not selected."
            ),
        },
    }


BROWSER_PROCESSES = (
    "firefox",
    "firefox-esr",
    "chromium",
    "chromium-browse",
    "chrome",
    "google-chrome",
    "brave",
    "brave-browser",
    "microsoft-edge",
)


def _home_root(home: Optional[Path] = None) -> Path:
    root = Path(home if home is not None else Path.home()).expanduser()
    return root.resolve(strict=True)


def _target_definition(target_id: str) -> dict:
    for target in CACHE_TARGETS:
        if target["id"] == target_id:
            return target
    raise ValueError(f"Unknown cache target: {target_id}")


def _safe_cache_directory(root: Path, relative_path: str) -> Optional[Path]:
    relative = PurePosixPath(relative_path)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        return None

    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        try:
            mode = candidate.lstat().st_mode
        except FileNotFoundError:
            return candidate
        except OSError:
            return None
        if stat.S_ISLNK(mode):
            return None
        if not (stat.S_ISDIR(mode) or candidate == root / relative):
            return None

    try:
        if os.path.commonpath((str(root), str(candidate.resolve(strict=False)))) != str(root):
            return None
    except (OSError, ValueError):
        return None
    return candidate


def _directory_size(path: Path) -> int:
    total = 0
    pending = [path]
    while pending:
        current = pending.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def format_bytes(size: int) -> str:
    value = float(max(0, size))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def scan_targets(home: Optional[Path] = None) -> list:
    root = _home_root(home)
    results = []
    for definition in CACHE_TARGETS:
        size = 0
        found = []
        skipped = []
        for relative in definition["paths"]:
            path = _safe_cache_directory(root, relative)
            if path is None:
                skipped.append(relative)
                continue
            if path.is_dir():
                size += _directory_size(path)
                found.append(relative)
        results.append(
            {
                "id": definition["id"],
                "group": definition["group"],
                "label": definition["label"],
                "description": definition["description"],
                "size": size,
                "found_paths": tuple(found),
                "skipped_paths": tuple(skipped),
                "default": definition["default"],
            }
        )
    return results


def find_running_browsers() -> list:
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return ["process-check-unavailable"]
    running = []
    for process_name in BROWSER_PROCESSES:
        result = subprocess.run(
            [pgrep, "-x", process_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            running.append(process_name)
    return running


def _empty_directory(path: Path) -> tuple:
    removed = 0
    errors = []
    try:
        children = list(path.iterdir())
    except OSError as exc:
        return 0, [str(exc)]

    for child in children:
        try:
            if child.is_symlink():
                child.unlink()
            elif child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
            removed += 1
        except OSError as exc:
            errors.append(f"{child.name}: {exc}")
    return removed, errors


def clean_target(
    target_id: str,
    home: Optional[Path] = None,
    running_browsers: Optional[list] = None,
) -> dict:
    definition = _target_definition(target_id)
    root = _home_root(home)

    if target_id == "browser":
        active = find_running_browsers() if running_browsers is None else running_browsers
        if active:
            return {
                "id": target_id,
                "status": "skipped",
                "removed": 0,
                "errors": [],
                "message": "Close browser applications before clearing their temporary caches.",
            }

    removed = 0
    errors = []
    skipped = []
    for relative in definition["paths"]:
        path = _safe_cache_directory(root, relative)
        if path is None:
            skipped.append(relative)
            continue
        if not path.exists():
            continue
        if not path.is_dir():
            skipped.append(relative)
            continue
        count, path_errors = _empty_directory(path)
        removed += count
        errors.extend(f"{relative}/{item}" for item in path_errors)

    status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
    message = (
        "Some cache entries could not be removed."
        if errors
        else ("Cache contents removed." if removed else "No eligible cache files were found.")
    )
    if skipped:
        message += " Some paths were skipped because they were missing or unsafe."
    return {
        "id": target_id,
        "status": status,
        "removed": removed,
        "errors": errors,
        "skipped": skipped,
        "message": message,
    }
