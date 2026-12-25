#!/usr/bin/env python3
"""Safe cache inventory and deletion primitives for FLASH Cache Cleaner."""
# FLASH_KALI_CACHE_CLEANER_CORE_V1

from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import time
from typing import Optional


CACHE_TARGETS = (
    {
        "id": "app-caches",
        "group": "Application caches",
        "label": "All discovered application caches (including hidden caches)",
        "description": "Rebuildable cache directories under the XDG cache home and common hidden Flatpak, Snap, desktop-application and per-app data locations. Browser, Discord and dedicated GPU shader-cache trees are deferred to their guarded targets; cache trees with open file handles are skipped.",
        "paths": (".cache", ".var/app", "snap", ".local/share", ".local/state", ".config",
                  ".gradle", ".cargo", ".npm", ".yarn", ".pnpm-store", ".m2"),
        "default": True,
    },
    {
        "id": "app-logs",
        "group": "Application logs",
        "label": "Expired application logs (30-day retention)",
        "description": "Only old .log and rotated .log files under hidden XDG state, config, data, Flatpak and Snap directories are eligible. Recent logs and files open by a process are preserved.",
        "paths": (".local/state", ".local/share", ".config", ".var/app", "snap"),
        "default": True,
    },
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
        "description": "npm's content-addressed download caches; project node_modules are never targeted.",
        "paths": (".npm/_cacache", ".cache/npm"),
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
        "default": True,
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
        "description": "Temporary cache directories for supported browsers only; browser profiles, cookies, passwords, bookmarks, history, extensions and downloads are not selected. Browser processes must be closed before cleanup.",
        "paths": (
            ".cache/mozilla/firefox",
            ".cache/chromium",
            ".cache/google-chrome",
            ".cache/BraveSoftware/Brave-Browser",
            ".cache/microsoft-edge",
            ".cache/vivaldi",
            ".cache/opera",
            ".cache/opera-gx",
            ".cache/librewolf",
        ),
        "default": False,
    },
    {
        "id": "discord",
        "group": "Discord caches",
        "label": "Discord Stable, PTB and Canary caches",
        "description": "Only disposable Cache, Code Cache and GPUCache directories for native and Flatpak Discord variants. The client must be closed and cache trees must have no open file handles; Local Storage, LevelDB, sessions, credentials, settings, plugins and downloads are never selected.",
        "paths": (
            ".cache/discord", ".cache/Discord",
            ".config/discord/Cache", ".config/discord/Code Cache", ".config/discord/GPUCache",
            ".config/discordcanary/Cache", ".config/discordcanary/Code Cache", ".config/discordcanary/GPUCache",
            ".config/discordptb/Cache", ".config/discordptb/Code Cache", ".config/discordptb/GPUCache",
            ".config/discord-ptb/Cache", ".config/discord-ptb/Code Cache", ".config/discord-ptb/GPUCache",
            ".var/app/com.discordapp.Discord/cache",
            ".var/app/com.discordapp.Discord/config/discord/Cache",
            ".var/app/com.discordapp.Discord/config/discord/Code Cache",
            ".var/app/com.discordapp.Discord/config/discord/GPUCache",
            ".var/app/com.discordapp.DiscordCanary/cache",
            ".var/app/com.discordapp.DiscordCanary/config/discordcanary/Cache",
            ".var/app/com.discordapp.DiscordPTB/cache",
            ".var/app/com.discordapp.DiscordPTB/config/discordptb/Cache",
        ),
        "default": True,
    },
    {
        "id": "gpu-shaders",
        "group": "GPU shader caches",
        "label": "Mesa, Vulkan, NVIDIA and Steam shader caches",
        "description": "Known rebuildable GPU shader caches only. Steam shader caches are preserved while Steam is running; every target is also protected by per-user open-file checks. Game installs and Steam library content are never selected.",
        "paths": (
            ".cache/mesa_shader_cache",
            ".cache/mesa_shader_cache_db",
            ".cache/vulkan",
            ".cache/radv_builtin_shaders",
            ".nv/GLCache",
            ".nv/ComputeCache",
            ".local/share/Steam/steamapps/shadercache",
            ".steam/steam/steamapps/shadercache",
            ".steam/root/steamapps/shadercache",
        ),
        "default": True,
    },
    {
        "id": "ai-apps",
        "group": "AI application caches",
        "label": "AI assistant and editor cache files",
        "description": "Only known disposable cache, code-cache and GPU-cache subdirectories for Claude, Cursor, Codex, ChatGPT and Gemini desktop clients. Conversations, sessions, prompts, local models, credentials and application settings are excluded.",
        "paths": (
            ".cache/claude/Cache", ".cache/Claude/Cache",
            ".cache/claude/Code Cache", ".cache/Claude/Code Cache",
            ".cache/cursor/Cache", ".cache/Cursor/Cache",
            ".cache/cursor/Code Cache", ".cache/Cursor/Code Cache",
            ".cache/codex/Cache", ".cache/Codex/Cache",
            ".cache/chatgpt/Cache", ".cache/ChatGPT/Cache",
            ".cache/gemini/Cache", ".cache/Gemini/Cache",
            ".config/Claude/Cache", ".config/Claude/Code Cache", ".config/Claude/GPUCache",
            ".config/Cursor/Cache", ".config/Cursor/Code Cache", ".config/Cursor/GPUCache",
            ".config/Codex/Cache", ".config/Codex/Code Cache",
            ".config/ChatGPT/Cache", ".config/ChatGPT/Code Cache",
            ".config/Gemini/Cache", ".config/Gemini/Code Cache",
            ".local/share/Cursor/Cache",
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
    "Discord caches",
    "GPU shader caches",
    "Media & application caches",
    "AI application caches",
    "Application caches",
    "Application logs",
    "All user caches",
    "Disk Cleanup",
)


def target_ids_for_profile(profile: str) -> list:
    """Return only IDs from the fixed user-cache allowlist for a named profile."""
    if profile == "Recommended":
        return [item["id"] for item in CACHE_TARGETS if item["default"]]
    if profile == "All user caches":
        return [item["id"] for item in CACHE_TARGETS]
    if profile == "Disk Cleanup":
        # A broader manual profile, but never include browser caches by default.
        return [item["id"] for item in CACHE_TARGETS if item["id"] != "browser"]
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
        size_measured = bool(item.get("size_measured", True))
        targets.append({
            "id": target_id,
            "group": definition["group"],
            "label": definition["label"],
            "description": definition["description"],
            "selected": target_id in selected,
            "size_bytes": size,
            "size_display": format_bytes(size) if size_measured else "Not measured (quick mode)",
            "size_measured": size_measured,
            "found_paths": found_paths,
            "skipped_paths": skipped_paths,
        })

    return {
        "schema_version": 1,
        "application": "FLASH Cache Cleaner",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": (
            "Fixed user-cache allowlist plus discovered cache-named directories and expired application log files. "
            "No application settings, browser profiles, personal documents, downloads, project directories, "
            "installed packages, or arbitrary system directories are included."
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
    "msedge",
    "vivaldi",
    "vivaldi-bin",
    "opera",
    "opera-gx",
    "librewolf",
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


APP_CACHE_SCAN_ROOTS = (
    ".var/app", "snap", ".local/share", ".local/state", ".config", ".mozilla/firefox",
)
APP_CACHE_FIXED_PATHS = (
    ".gradle/caches", ".cargo/registry/cache", ".npm/_cacache",
    ".yarn/cache", ".pnpm-store", ".m2/repository",
)
APP_LOG_SCAN_ROOTS = (
    ".cache", ".local/state", ".local/share", ".config", ".var/app", "snap",
    ".npm/_logs", ".gradle/daemon", ".mozilla/firefox",
)
CACHE_DIRECTORY_NAMES = frozenset({
    "cache", ".cache", "caches", "cache2", "cachestorage", "httpcache",
    "appcache", "htmlcache", "downloadcache", "shadercache", "shader_cache",
    "code cache", "gpu cache", "gpucache",
})
SCAN_SKIP_DIRECTORY_NAMES = frozenset({
    ".git", ".svn", "node_modules", "compatdata", "steamapps",
    "games", "game", "downloads", "documents", "pictures",
    "videos", "music", "trash",
})
LOG_RETENTION_SECONDS = 30 * 24 * 60 * 60
MAX_DISCOVERY_DIRECTORIES = 20_000
MAX_DISCOVERY_DEPTH = 8
BROWSER_CACHE_MARKERS = frozenset({
    "mozilla", "firefox", "chromium", "google-chrome", "bravesoftware",
    "microsoft-edge", "vivaldi", "opera", "librewolf",
})
DISCORD_PROCESSES = (
    "discord", "Discord", "discord-canary", "DiscordCanary",
    "discord-ptb", "DiscordPTB",
)
DISCORD_CACHE_MARKERS = frozenset({
    "discord", "discordcanary", "discordptb", "discord-canary", "discord-ptb",
})
STEAM_PROCESSES = ("steam", "steamwebhelper", "steamservice", "Steam")
STEAM_SHADER_CACHE_PATHS = frozenset({
    ".local/share/Steam/steamapps/shadercache",
    ".steam/steam/steamapps/shadercache",
    ".steam/root/steamapps/shadercache",
})
GPU_SHADER_CACHE_MARKERS = frozenset({
    "mesa_shader_cache", "mesa_shader_cache_db", "vulkan",
    "radv_builtin_shaders", "shadercache", "shader_cache",
})
DEFERRED_CACHE_MARKERS = (
    BROWSER_CACHE_MARKERS | DISCORD_CACHE_MARKERS | GPU_SHADER_CACHE_MARKERS
)


def _is_within(path: Path, parent: Path) -> bool:
    try:
        return os.path.commonpath((str(path), str(parent))) == str(parent)
    except (OSError, ValueError):
        return False


def _discover_named_cache_directories(root: Path) -> list[Path]:
    """Find cache-named roots below known user-owned XDG/app data directories."""
    found = set()
    cache_home = _safe_cache_directory(root, ".cache")
    if cache_home is not None:
        try:
            if cache_home.is_dir():
                with os.scandir(cache_home) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            candidate = _safe_cache_directory(
                                root, Path(entry.path).relative_to(root).as_posix()
                            )
                            if candidate is not None:
                                found.add(candidate)
        except OSError:
            pass

    for relative in APP_CACHE_FIXED_PATHS:
        candidate = _safe_cache_directory(root, relative)
        if candidate is not None and candidate.is_dir():
            found.add(candidate)

    per_root_limit = max(1, MAX_DISCOVERY_DIRECTORIES // max(1, len(APP_CACHE_SCAN_ROOTS)))
    for relative_root in APP_CACHE_SCAN_ROOTS:
        visited = 0
        base = _safe_cache_directory(root, relative_root)
        if base is None or not base.is_dir():
            continue
        pending = [(base, 0)]
        while pending and visited < per_root_limit:
            current, depth = pending.pop()
            visited += 1
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        try:
                            if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                                continue
                            child = Path(entry.path)
                            child_name = entry.name.casefold()
                            if child_name in CACHE_DIRECTORY_NAMES:
                                safe = _safe_cache_directory(
                                    root, child.relative_to(root).as_posix()
                                )
                                if safe is not None:
                                    found.add(safe)
                                continue
                            if child_name in SCAN_SKIP_DIRECTORY_NAMES or depth >= MAX_DISCOVERY_DEPTH:
                                continue
                            pending.append((child, depth + 1))
                        except OSError:
                            continue
            except OSError:
                continue

    # Steam's shader cache is disposable; game installs and compatibility data are not.
    steam_shader_cache = _safe_cache_directory(
        root, ".local/share/Steam/steamapps/shadercache"
    )
    if steam_shader_cache is not None and steam_shader_cache.is_dir():
        found.add(steam_shader_cache)
    return sorted(found, key=lambda item: item.as_posix().casefold())


def _is_log_filename(name: str) -> bool:
    lowered = name.casefold()
    if lowered.endswith((".lock", ".pid", ".socket", ".sock")):
        return False
    if lowered.endswith((".log", ".log.gz", ".log.xz", ".log.zst", ".log.old")):
        return True
    if ".log." in lowered:
        tail = lowered.rsplit(".log.", 1)[-1]
        suffix = tail.split(".", 1)[0]
        return suffix.isdigit() or suffix in {"old", "bak", "backup"}
    return False


def _discover_application_log_files(root: Path) -> list[Path]:
    """Find log-shaped regular files only under known hidden app-state roots."""
    found = set()
    per_root_limit = max(1, MAX_DISCOVERY_DIRECTORIES // max(1, len(APP_LOG_SCAN_ROOTS)))
    for relative_root in APP_LOG_SCAN_ROOTS:
        visited = 0
        base = _safe_cache_directory(root, relative_root)
        if base is None or not base.is_dir():
            continue
        pending = [(base, 0)]
        while pending and visited < MAX_DISCOVERY_DIRECTORIES:
            current, depth = pending.pop()
            visited += 1
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        try:
                            if entry.is_symlink():
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                if entry.name.casefold() in SCAN_SKIP_DIRECTORY_NAMES or depth >= MAX_DISCOVERY_DEPTH:
                                    continue
                                pending.append((Path(entry.path), depth + 1))
                            elif entry.is_file(follow_symlinks=False) and _is_log_filename(entry.name):
                                found.add(Path(entry.path))
                        except OSError:
                            continue
            except OSError:
                continue
    return sorted(found, key=lambda item: item.as_posix().casefold())


def _open_user_fd_paths(
    proc_root: Path = Path("/proc"),
    *,
    user_uid: int | None = None,
) -> Optional[set[str]]:
    """Inventory one user's open file descriptors; None means the check failed."""
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return None
    current_uid = os.getuid() if user_uid is None else int(user_uid)
    if current_uid < 0:
        raise ValueError("User UID cannot be negative.")
    opened = set()
    for process in entries:
        if not process.name.isdigit():
            continue
        try:
            if process.stat().st_uid != current_uid:
                continue
        except FileNotFoundError:
            continue
        except OSError:
            return None
        try:
            status = (process / "status").read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            continue
        except OSError:
            return None
        uid_line = next((line for line in status.splitlines() if line.startswith("Uid:")), None)
        if uid_line is None:
            return None
        try:
            process_uid = int(uid_line.split()[1])
        except (IndexError, ValueError):
            return None
        if process_uid != current_uid:
            continue
        fd_directory = process / "fd"
        try:
            descriptors = list(fd_directory.iterdir())
        except FileNotFoundError:
            continue
        except OSError:
            return None
        for descriptor in descriptors:
            try:
                target = os.readlink(descriptor)
            except FileNotFoundError:
                continue
            except OSError:
                return None
            if target.endswith(" (deleted)"):
                target = target[:-10]
            if os.path.isabs(target):
                opened.add(os.path.normpath(target))
    return opened


def _has_open_descriptor(path: Path, opened_paths: set[str], *, descendants: bool) -> bool:
    candidate = str(path)
    for opened in opened_paths:
        if opened == candidate:
            return True
        if descendants:
            try:
                if os.path.commonpath((opened, candidate)) == candidate:
                    return True
            except (OSError, ValueError):
                continue
    return False


def _reported_base_paths(root: Path, paths: list[Path], allowed_bases: tuple[str, ...]) -> tuple[str, ...]:
    found = []
    for relative in allowed_bases:
        base = root / relative
        if any(_is_within(path, base) for path in paths):
            found.append(relative)
    return tuple(found)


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


def _directory_sizes_fast(paths: list, root: Path) -> Optional[dict]:
    """Use GNU du for fast apparent-size totals; return None when unavailable."""
    executable = shutil.which("du")
    if not executable or not paths:
        return None

    relative_paths = [path.relative_to(root).as_posix() for path in paths]
    command = [
        executable,
        "--null",
        "--summarize",
        "--apparent-size",
        "--block-size=1",
        "--one-file-system",
        "--no-dereference",
        "--",
        *relative_paths,
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=120,
            check=False,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    if completed.returncode not in (0, 1):
        return None

    sizes = {}
    allowed = set(relative_paths)
    for record in completed.stdout.split(b"\0"):
        if not record:
            continue
        size_text, separator, path_text = record.partition(b"\t")
        if not separator:
            continue
        try:
            relative = os.fsdecode(path_text)
            size = max(0, int(size_text))
        except (ValueError, UnicodeError):
            continue
        if relative in allowed:
            sizes[relative] = size
    return sizes


def format_bytes(size: int) -> str:
    value = float(max(0, size))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"



def storage_sense_decision(
    usage,
    *,
    min_free_percent: float = 15.0,
    min_free_gb: float = 10.0,
) -> dict:
    """Evaluate free space on the home filesystem without modifying it.

    Cleanup is recommended when either the free-space percentage or the
    absolute free-space floor reaches its configured threshold.
    """
    try:
        percent_limit = float(min_free_percent)
        gigabyte_limit = float(min_free_gb)
        total_bytes = int(usage.total)
        free_bytes = max(0, int(usage.free))
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("A valid disk-usage result and numeric thresholds are required.") from exc

    if not math.isfinite(percent_limit) or not 0.0 <= percent_limit <= 100.0:
        raise ValueError("Minimum free-space percentage must be between 0 and 100.")
    if not math.isfinite(gigabyte_limit) or gigabyte_limit < 0.0:
        raise ValueError("Minimum free-space GB must be a finite non-negative number.")
    if percent_limit == 0.0 and gigabyte_limit == 0.0:
        raise ValueError("At least one Storage Sense threshold must be greater than zero.")
    if total_bytes <= 0:
        raise ValueError("The home filesystem reported an invalid capacity.")

    free_percent = (free_bytes / total_bytes) * 100.0
    byte_limit = int(gigabyte_limit * (1024 ** 3))
    percent_triggered = percent_limit > 0.0 and free_percent <= percent_limit
    absolute_triggered = byte_limit > 0 and free_bytes <= byte_limit
    reasons = []
    if percent_triggered:
        reasons.append("free percentage is at or below the configured limit")
    if absolute_triggered:
        reasons.append("free space is at or below the configured GB limit")

    return {
        "checked": True,
        "low_space": bool(reasons),
        "total_bytes": total_bytes,
        "free_bytes": free_bytes,
        "free_percent": round(free_percent, 1),
        "free_gb": round(free_bytes / (1024 ** 3), 2),
        "min_free_percent": percent_limit,
        "min_free_gb": gigabyte_limit,
        "trigger_reasons": reasons,
    }

def detect_targets(
    home: Optional[Path] = None,
    target_ids=None,
    progress_callback=None,
) -> list:
    """Quickly detect allowlisted cache directories without walking their contents.

    This performs only path-component lstat checks and a final directory check.
    It deliberately does not calculate directory sizes or enumerate cache files.
    """
    root = _home_root(home)
    if target_ids is None:
        definitions = list(CACHE_TARGETS)
    else:
        requested = {str(target_id) for target_id in target_ids}
        known = {item["id"] for item in CACHE_TARGETS}
        unknown = requested - known
        if unknown:
            raise ValueError("Unknown cache target(s): " + ", ".join(sorted(unknown)))
        definitions = [item for item in CACHE_TARGETS if item["id"] in requested]

    results = []
    total_targets = len(definitions)
    for index, definition in enumerate(definitions, 1):
        found = []
        skipped = []
        if definition["id"] == "app-caches":
            discovered = _discover_named_cache_directories(root)
            found.extend(_reported_base_paths(root, discovered, definition["paths"]))
        elif definition["id"] == "app-logs":
            discovered = _discover_application_log_files(root)
            found.extend(_reported_base_paths(root, discovered, definition["paths"]))
        else:
            for relative in definition["paths"]:
                path = _safe_cache_directory(root, relative)
                if path is None:
                    skipped.append(relative)
                    continue
                try:
                    if path.is_dir():
                        found.append(relative)
                except OSError:
                    skipped.append(relative)

        results.append({
            "id": definition["id"],
            "group": definition["group"],
            "label": definition["label"],
            "description": definition["description"],
            "size": 0,
            "size_measured": False,
            "found_paths": tuple(found),
            "skipped_paths": tuple(skipped),
            "default": definition["default"],
        })
        if progress_callback is not None:
            progress_callback(index, total_targets, definition["label"])
    return results


def scan_targets(
    home: Optional[Path] = None,
    target_ids=None,
    progress_callback=None,
) -> list:
    """Measure selected allowlisted cache targets without touching their contents.

    When GNU du is available, one native scan is used per selected category.
    The Python walker remains as a fallback for unavailable or unreadable paths.
    """
    root = _home_root(home)
    if target_ids is None:
        definitions = list(CACHE_TARGETS)
    else:
        requested = {str(target_id) for target_id in target_ids}
        known = {item["id"] for item in CACHE_TARGETS}
        unknown = requested - known
        if unknown:
            raise ValueError("Unknown cache target(s): " + ", ".join(sorted(unknown)))
        definitions = [item for item in CACHE_TARGETS if item["id"] in requested]

    results = []
    total_targets = len(definitions)
    for index, definition in enumerate(definitions, 1):
        size = 0
        found = []
        skipped = []
        existing_paths = []

        if definition["id"] == "app-caches":
            discovered = _discover_named_cache_directories(root)
            found.extend(_reported_base_paths(root, discovered, definition["paths"]))
            size = sum(_directory_size(path) for path in discovered)
        elif definition["id"] == "app-logs":
            discovered_logs = _discover_application_log_files(root)
            found.extend(_reported_base_paths(root, discovered_logs, definition["paths"]))
            cutoff = time.time() - LOG_RETENTION_SECONDS
            for log_path in discovered_logs:
                try:
                    info = log_path.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_mtime <= cutoff:
                        size += info.st_size
                except OSError:
                    continue
        else:
            for relative in definition["paths"]:
                path = _safe_cache_directory(root, relative)
                if path is None:
                    skipped.append(relative)
                    continue
                try:
                    is_directory = path.is_dir()
                except OSError:
                    is_directory = False
                if is_directory:
                    found.append(relative)
                    existing_paths.append((relative, path))

        fast_sizes = _directory_sizes_fast(
            [path for _relative, path in existing_paths],
            root,
        )
        for relative, path in existing_paths:
            if fast_sizes is not None and relative in fast_sizes:
                size += fast_sizes[relative]
            else:
                size += _directory_size(path)

        results.append(
            {
                "id": definition["id"],
                "group": definition["group"],
                "label": definition["label"],
                "description": definition["description"],
                "size": size,
                "size_measured": True,
                "found_paths": tuple(found),
                "skipped_paths": tuple(skipped),
                "default": definition["default"],
            }
        )
        if progress_callback is not None:
            progress_callback(index, total_targets, definition["label"])
    return results


APT_ARCHIVE_DIR = Path("/var/cache/apt/archives")
PACKAGE_MANAGER_PROCESSES = (
    "apt",
    "apt-get",
    "dpkg",
    "unattended-upgrade",
    "packagekitd",
)


def apt_archive_size(path: Path = APT_ARCHIVE_DIR) -> int:
    """Count regular downloaded APT archives only; never follow symbolic links."""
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


def _package_manager_activity(runner=None, which=None) -> tuple[bool, list]:
    """Fail closed when process-manager activity cannot be checked."""
    runner = runner or subprocess.run
    which = which or shutil.which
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
            return True, [process_name]
        if result.returncode != 1:
            return True, ["process-check-unavailable"]
    return False, []


def clean_apt_archives(
    authorizer: str = "sudo",
    *,
    runner=None,
    which=None,
) -> tuple[bool, str]:
    """Clean only APT download archives through sudo or Polkit.

    No install, remove, autoremove, purge, upgrade, or distribution-upgrade
    operations are exposed by this function.
    """
    runner = runner or subprocess.run
    which = which or shutil.which
    if authorizer not in ("sudo", "pkexec"):
        raise ValueError("APT authorizer must be 'sudo' or 'pkexec'.")

    apt_get = which("apt-get")
    elevation = which(authorizer)
    if not apt_get:
        return False, "apt-get is unavailable; APT archive cleanup was skipped."
    if not elevation:
        return False, f"{authorizer} is unavailable; APT archive cleanup was skipped."

    busy, processes = _package_manager_activity(runner=runner, which=which)
    if busy:
        if processes == ["process-check-unavailable"]:
            return False, "APT cleanup skipped because package-manager activity could not be checked."
        return False, "APT cleanup skipped because package management is active: " + ", ".join(processes)

    if authorizer == "sudo":
        try:
            authorization = runner(
                [elevation, "-v"],
                stdin=None,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"Could not authorize APT cleanup: {exc}"
        if authorization.returncode != 0:
            return False, "Administrator authorization failed; APT archive cleanup was skipped."

    # The only permitted package operations here are apt-get clean and apt-get autoclean.
    for operation in ("clean", "autoclean"):
        try:
            result = runner(
                [elevation, apt_get, operation],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=300,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return False, "APT archive cleanup timed out; installed packages were not changed."
        except OSError as exc:
            return False, f"Could not run apt-get {operation}: {exc}"
        if result.returncode != 0:
            details = (result.stderr or result.stdout or "APT returned an error.").strip()
            return False, f"apt-get {operation} failed: {details[-500:]}"

    return True, "APT downloaded package archives cleaned; installed packages were not changed."


def _find_running_processes(process_names: tuple[str, ...]) -> list:
    """Return matching process names; an unavailable check is a truthy fail-closed result."""
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return ["process-check-unavailable"]
    running = []
    for process_name in process_names:
        try:
            result = subprocess.run(
                [pgrep, "-x", process_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return ["process-check-unavailable"]
        if result.returncode == 0:
            running.append(process_name)
        elif result.returncode != 1:
            return ["process-check-unavailable"]
    return running


def find_running_browsers() -> list:
    return _find_running_processes(BROWSER_PROCESSES)


def find_running_discord() -> list:
    """Find Discord variants; an unavailable process check blocks cleanup."""
    return _find_running_processes(DISCORD_PROCESSES)


def find_running_steam() -> list:
    """Find Steam clients before cleaning their shader cache."""
    return _find_running_processes(STEAM_PROCESSES)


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


def clean_application_caches(
    home: Optional[Path] = None,
    *,
    running_browsers: Optional[list] = None,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
) -> dict:
    """Clear discovered app-cache directories, protecting active/open cache trees."""
    root = _home_root(home)
    cache_directories = _discover_named_cache_directories(root)
    if not cache_directories:
        return {"id": "app-caches", "status": "empty", "removed": 0, "errors": [],
                "message": "No discovered application cache directories were found."}

    opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
    if opened_paths is None:
        return {"id": "app-caches", "status": "skipped", "removed": 0, "errors": [],
                "message": "Application caches were preserved because open-file activity could not be verified."}

    removed = 0
    errors = []
    skipped = []
    for cache_path in cache_directories:
        relative_parts = {part.casefold() for part in cache_path.relative_to(root).parts}
        if relative_parts.intersection(DEFERRED_CACHE_MARKERS):
            skipped.append(cache_path.relative_to(root).as_posix())
            continue
        if _has_open_descriptor(cache_path, opened_paths, descendants=True):
            skipped.append(cache_path.relative_to(root).as_posix())
            continue
        count, path_errors = _empty_directory(cache_path)
        removed += count
        errors.extend(f"{cache_path.relative_to(root).as_posix()}/{item}" for item in path_errors)

    status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
    message = "Discovered application cache contents removed." if removed else "No eligible application cache contents were removed."
    if skipped:
        message += f" Preserved {len(skipped)} browser, Discord, GPU shader, open, or unverified cache tree(s) for their dedicated safety checks."
    return {"id": "app-caches", "status": status, "removed": removed,
            "errors": errors, "skipped": skipped, "message": message}


def clean_application_logs(
    home: Optional[Path] = None,
    *,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
) -> dict:
    """Delete only closed application log files older than the 30-day retention."""
    root = _home_root(home)
    log_files = _discover_application_log_files(root)
    if not log_files:
        return {"id": "app-logs", "status": "empty", "removed": 0, "errors": [],
                "message": "No application log files were discovered in the managed hidden directories."}
    opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
    if opened_paths is None:
        return {"id": "app-logs", "status": "skipped", "removed": 0, "errors": [],
                "message": "Application logs were preserved because open-file activity could not be verified."}

    cutoff = time.time() - LOG_RETENTION_SECONDS
    removed = 0
    skipped = []
    errors = []
    for log_path in log_files:
        try:
            info = log_path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_mtime > cutoff:
                continue
            if _has_open_descriptor(log_path, opened_paths, descendants=False):
                skipped.append(log_path.relative_to(root).as_posix())
                continue
            log_path.unlink()
            removed += 1
        except FileNotFoundError:
            continue
        except OSError as exc:
            errors.append(f"{log_path.relative_to(root).as_posix()}: {exc}")

    status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
    message = f"Removed {removed} expired application log file(s) older than 30 days."
    if skipped:
        message += f" Preserved {len(skipped)} log file(s) still open by a process."
    return {"id": "app-logs", "status": status, "removed": removed,
            "errors": errors, "skipped": skipped, "message": message}


def _clean_explicit_cache_paths(
    target_id: str,
    home: Optional[Path],
    paths: tuple[str, ...],
    *,
    process_uid: int | None,
    proc_root: Path,
    guarded_paths: frozenset[str] = frozenset(),
) -> dict:
    """Empty fixed allowlisted cache directories without following symlinks."""
    root = _home_root(home)
    opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
    if opened_paths is None:
        return {
            "id": target_id,
            "status": "skipped",
            "removed": 0,
            "errors": [],
            "skipped": list(paths),
            "message": "Cache directories were preserved because open-file activity could not be verified.",
        }

    removed = 0
    skipped = []
    errors = []
    for relative in paths:
        path = _safe_cache_directory(root, relative)
        if path is None:
            skipped.append(relative)
            continue
        try:
            if not path.is_dir():
                continue
        except OSError:
            skipped.append(relative)
            continue
        if relative in guarded_paths:
            skipped.append(relative)
            continue
        if _has_open_descriptor(path, opened_paths, descendants=True):
            skipped.append(relative)
            continue
        count, path_errors = _empty_directory(path)
        removed += count
        errors.extend(f"{relative}/{item}" for item in path_errors)

    status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
    message = (
        "Some cache entries could not be removed."
        if errors
        else ("Allowlisted cache contents removed." if removed else "No eligible cache files were found.")
    )
    if skipped:
        message += f" Preserved {len(skipped)} cache tree(s) because of an active process, open file handle, or unsafe path."
    return {
        "id": target_id,
        "status": status,
        "removed": removed,
        "errors": errors,
        "skipped": skipped,
        "message": message,
    }


def clean_discord_application_caches(
    home: Optional[Path] = None,
    *,
    running_discord: Optional[list] = None,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
) -> dict:
    """Clean Discord cache folders only when no Discord variant is running."""
    active = find_running_discord() if running_discord is None else running_discord
    if active:
        return {
            "id": "discord",
            "status": "skipped",
            "removed": 0,
            "errors": [],
            "skipped": [],
            "message": "Discord caches were preserved because a Discord client is running or its process state is unverifiable.",
        }
    definition = _target_definition("discord")
    return _clean_explicit_cache_paths(
        "discord",
        home,
        tuple(definition["paths"]),
        process_uid=process_uid,
        proc_root=proc_root,
    )


def clean_gpu_shader_caches(
    home: Optional[Path] = None,
    *,
    running_steam: Optional[list] = None,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
) -> dict:
    """Clean known GPU shader caches and preserve Steam caches while Steam is active."""
    active_steam = find_running_steam() if running_steam is None else running_steam
    guarded_paths = STEAM_SHADER_CACHE_PATHS if active_steam else frozenset()
    definition = _target_definition("gpu-shaders")
    return _clean_explicit_cache_paths(
        "gpu-shaders",
        home,
        tuple(definition["paths"]),
        process_uid=process_uid,
        proc_root=proc_root,
        guarded_paths=guarded_paths,
    )


def clean_target(
    target_id: str,
    home: Optional[Path] = None,
    running_browsers: Optional[list] = None,
    *,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
    running_discord: Optional[list] = None,
    running_steam: Optional[list] = None,
) -> dict:
    definition = _target_definition(target_id)
    root = _home_root(home)

    if target_id == "app-caches":
        return clean_application_caches(
            root,
            running_browsers=running_browsers,
            process_uid=process_uid,
            proc_root=proc_root,
        )
    if target_id == "app-logs":
        return clean_application_logs(
            root,
            process_uid=process_uid,
            proc_root=proc_root,
        )
    if target_id == "discord":
        return clean_discord_application_caches(
            root,
            running_discord=running_discord,
            process_uid=process_uid,
            proc_root=proc_root,
        )
    if target_id == "gpu-shaders":
        return clean_gpu_shader_caches(
            root,
            running_steam=running_steam,
            process_uid=process_uid,
            proc_root=proc_root,
        )
    if target_id == "ai-apps":
        return clean_ai_application_caches(root, process_uid=process_uid, proc_root=proc_root)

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
        opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
        if opened_paths is None:
            return {"id": target_id, "status": "skipped", "removed": 0, "errors": [],
                    "message": "Browser caches were preserved because open-file activity could not be verified."}
        browser_paths = set()
        for relative in definition["paths"]:
            candidate = _safe_cache_directory(root, relative)
            if candidate is not None and candidate.is_dir():
                browser_paths.add(candidate)
        fixed_browser_paths = set(browser_paths)
        for candidate in _discover_named_cache_directories(root):
            relative_parts = {part.casefold() for part in candidate.relative_to(root).parts}
            if not relative_parts.intersection(BROWSER_CACHE_MARKERS):
                continue
            # Explicit browser cache roots are authoritative. Do not add a
            # discovered parent or child as a second target: an ancestor
            # would delete the cache-root directory, while a child would
            # leave other entries in the intended cache root untouched.
            if any(
                _is_within(candidate, fixed) or _is_within(fixed, candidate)
                for fixed in fixed_browser_paths
            ):
                continue
            browser_paths.add(candidate)
        removed = 0
        skipped = []
        errors = []
        for browser_path in sorted(browser_paths, key=lambda item: len(item.parts)):
            if not browser_path.is_dir():
                continue
            if _has_open_descriptor(browser_path, opened_paths, descendants=True):
                skipped.append(browser_path.relative_to(root).as_posix())
                continue
            count, path_errors = _empty_directory(browser_path)
            removed += count
            errors.extend(f"{browser_path.relative_to(root).as_posix()}/{item}" for item in path_errors)
        status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
        message = "Browser temporary cache contents removed." if removed else "No eligible browser cache contents were removed."
        if skipped:
            message += f" Preserved {len(skipped)} browser cache tree(s) with open file handles."
        return {"id": target_id, "status": status, "removed": removed,
                "errors": errors, "skipped": skipped, "message": message}

    opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
    if opened_paths is None:
        return {
            "id": target_id,
            "status": "skipped",
            "removed": 0,
            "errors": [],
            "skipped": list(definition["paths"]),
            "message": "Cache directories were preserved because open-file activity could not be verified.",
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
        if _has_open_descriptor(path, opened_paths, descendants=True):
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



def clean_ai_application_caches(
    home: Optional[Path] = None,
    *,
    process_uid: int | None = None,
    proc_root: Path = Path("/proc"),
) -> dict:
    """Clear only explicit AI-client cache directories after open-file checks."""
    root = _home_root(home)
    definition = _target_definition("ai-apps")
    opened_paths = _open_user_fd_paths(proc_root, user_uid=process_uid)
    if opened_paths is None:
        return {
            "id": "ai-apps", "status": "skipped", "removed": 0, "errors": [], "skipped": list(definition["paths"]),
            "message": "AI application caches were preserved because open-file activity could not be verified.",
        }

    removed = 0
    errors = []
    skipped = []
    for relative in definition["paths"]:
        path = _safe_cache_directory(root, relative)
        if path is None or not path.is_dir():
            continue
        if _has_open_descriptor(path, opened_paths, descendants=True):
            skipped.append(relative)
            continue
        count, path_errors = _empty_directory(path)
        removed += count
        errors.extend(f"{relative}/{item}" for item in path_errors)

    status = "error" if errors else ("cleaned" if removed else ("skipped" if skipped else "empty"))
    return {
        "id": "ai-apps",
        "status": status,
        "removed": removed,
        "errors": errors,
        "skipped": skipped,
        "message": (
            "Explicit AI application cache contents removed."
            if removed else "No eligible AI application cache files were removed."
        ),
    }
