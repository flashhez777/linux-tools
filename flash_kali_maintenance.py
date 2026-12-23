#!/usr/bin/env python3
"""Read-only disk discovery and reversible user autostart management for FLASH."""
# FLASH_KALI_MAINTENANCE_V1

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import tempfile


DISABLED_MARKER = "X-FLASH-Cache-Cleaner-Disabled=true"
STATE_NAME = "flash-kali-cache-cleaner"
DEFAULT_MAX_FILES = 100_000


def _scan_root(root: Path) -> tuple[Path, int]:
    path = Path(root).expanduser()
    try:
        mode = path.lstat().st_mode
    except OSError as exc:
        raise ValueError(f"Cannot access scan directory: {exc}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
        raise ValueError("Choose a real directory, not a file or symbolic link.")
    resolved = path.resolve(strict=True)
    return resolved, resolved.stat().st_dev


def _iter_regular_files(root: Path, max_files: int = DEFAULT_MAX_FILES):
    if max_files < 1:
        raise ValueError("max_files must be at least 1.")
    root, root_device = _scan_root(root)
    pending = [root]
    scanned = 0
    limit_reached = False

    while pending:
        current = pending.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        entry_stat = entry.stat(follow_symlinks=False)
                        if entry_stat.st_dev != root_device:
                            continue
                        if stat.S_ISDIR(entry_stat.st_mode):
                            pending.append(Path(entry.path))
                            continue
                        if not stat.S_ISREG(entry_stat.st_mode):
                            continue
                        if scanned >= max_files:
                            limit_reached = True
                            pending.clear()
                            break
                        scanned += 1
                        yield Path(entry.path), entry_stat
                    except OSError:
                        continue
        except OSError:
            continue

    return limit_reached


def _collect_files(root: Path, max_files: int):
    files = []
    iterator = _iter_regular_files(root, max_files=max_files)
    limit_reached = False
    while True:
        try:
            files.append(next(iterator))
        except StopIteration as stop:
            limit_reached = bool(stop.value)
            break
    return files, limit_reached


def scan_disk_usage(root: Path, max_files: int = DEFAULT_MAX_FILES, top_n: int = 25) -> dict:
    """Summarize directory and extension sizes without following links or deleting data."""
    files, limit_reached = _collect_files(root, max_files)
    root_path, _device = _scan_root(root)
    directory_bytes = {}
    extension_bytes = {}
    total_bytes = 0

    for path, file_stat in files:
        total_bytes += file_stat.st_size
        relative = path.relative_to(root_path)
        top_dir = relative.parts[0] if len(relative.parts) > 1 else "(root files)"
        directory_bytes[top_dir] = directory_bytes.get(top_dir, 0) + file_stat.st_size
        extension = path.suffix.lower() or "(no extension)"
        extension_bytes[extension] = extension_bytes.get(extension, 0) + file_stat.st_size

    return {
        "root": str(root_path),
        "total_bytes": total_bytes,
        "file_count": len(files),
        "limit_reached": limit_reached,
        "top_directories": [
            {"name": name, "bytes": size}
            for name, size in sorted(directory_bytes.items(), key=lambda item: (-item[1], item[0]))[:top_n]
        ],
        "file_types": [
            {"extension": extension, "bytes": size}
            for extension, size in sorted(extension_bytes.items(), key=lambda item: (-item[1], item[0]))[:top_n]
        ],
    }


def find_large_files(
    root: Path,
    min_size: int = 500 * 1024 * 1024,
    max_files: int = DEFAULT_MAX_FILES,
    limit: int = 200,
) -> dict:
    """List large regular files only; this function never removes or modifies them."""
    if min_size < 0:
        raise ValueError("The minimum file size cannot be negative.")
    if limit < 1:
        raise ValueError("The result limit must be at least 1.")
    files, scan_limited = _collect_files(root, max_files)
    matches = [
        {"path": str(path), "name": path.name, "size_bytes": info.st_size}
        for path, info in files
        if info.st_size >= min_size
    ]
    matches.sort(key=lambda item: (-item["size_bytes"], item["path"]))
    all_matches = matches
    matches = matches[:limit]
    return {
        "root": str(Path(root).expanduser().resolve()),
        "files": matches,
        "total_matches": len(all_matches),
        "total_bytes": sum(item["size_bytes"] for item in all_matches),
        "scan_limited": scan_limited,
        "results_limited": len(all_matches) > limit,
    }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OSError("File changed during duplicate scan.")
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicate_files(
    root: Path,
    min_size: int = 1024,
    max_files: int = DEFAULT_MAX_FILES,
    max_groups: int = 200,
) -> dict:
    """Find byte-identical duplicates using SHA-256; report only, never delete."""
    if min_size < 0:
        raise ValueError("The minimum duplicate size cannot be negative.")
    files, scan_limited = _collect_files(root, max_files)
    by_size = {}
    for path, info in files:
        if info.st_size >= min_size:
            by_size.setdefault(info.st_size, []).append((path, info))

    by_hash = {}
    for size, entries in by_size.items():
        if len(entries) < 2:
            continue
        # Identical hard links do not consume duplicate storage, so exclude repeated inodes.
        unique = {}
        for path, info in entries:
            unique.setdefault((info.st_dev, info.st_ino), (path, info))
        if len(unique) < 2:
            continue
        for path, info in unique.values():
            try:
                digest = _sha256_file(path)
            except OSError:
                continue
            by_hash.setdefault((size, digest), []).append(path)

    groups = []
    for (size, digest), paths in by_hash.items():
        if len(paths) < 2:
            continue
        ordered = sorted(str(path) for path in paths)
        groups.append({
            "sha256": digest,
            "size_bytes": size,
            "files": ordered,
            "wasted_bytes": size * (len(ordered) - 1),
        })
    groups.sort(key=lambda item: (-item["wasted_bytes"], item["files"][0]))
    total_wasted = sum(item["wasted_bytes"] for item in groups)
    return {
        "root": str(Path(root).expanduser().resolve()),
        "groups": groups[:max_groups],
        "total_groups": len(groups),
        "total_wasted_bytes": total_wasted,
        "scanned_files": len(files),
        "scan_limited": scan_limited,
        "results_limited": len(groups) > max_groups,
        "deletion_performed": False,
    }


def _disk_record(path: Path) -> dict:
    usage = shutil.disk_usage(path)
    percent = (usage.used / usage.total * 100) if usage.total else 0
    free_percent = (usage.free / usage.total * 100) if usage.total else 0
    return {
        "path": str(path),
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "free_percent": round(free_percent, 1),
        "used_percent": round(percent, 1),
    }


def _memory_record() -> dict:
    values = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            key, raw = line.split(":", 1)
            parts = raw.strip().split()
            if parts and parts[0].isdigit():
                values[key] = int(parts[0]) * 1024
    except (OSError, ValueError):
        return {"available": False}
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    return {
        "available": bool(total),
        "total_bytes": total,
        "available_bytes": available,
        "used_percent": round((total - available) / total * 100, 1) if total else None,
    }


def system_health(home: Path | None = None) -> dict:
    """Collect basic disk and memory facts and conservative, non-mutating guidance."""
    home_path = Path(home or Path.home()).expanduser().resolve()
    root_disk = _disk_record(Path("/"))
    home_disk = _disk_record(home_path)
    memory = _memory_record()
    recommendations = []
    if root_disk["free_percent"] < 10:
        recommendations.append("Root filesystem has less than 10% free space. Review Disk Analyzer before deleting anything.")
    if home_disk["free_percent"] < 10:
        recommendations.append("Home filesystem has less than 10% free space. Inspect large files and duplicates first.")
    if memory.get("available") and memory.get("used_percent", 0) >= 90:
        recommendations.append("Memory use is currently high. Close applications you recognize before changing startup settings.")
    if not recommendations:
        recommendations.append("No basic disk-space or memory warning was detected.")
    return {
        "platform": platform.platform(),
        "kernel": platform.release(),
        "root_disk": root_disk,
        "home_disk": home_disk,
        "memory": memory,
        "recommendations": recommendations,
        "read_only": True,
    }


def driver_report() -> dict:
    """Return read-only kernel and device-driver inventory; never install drivers."""
    def run_optional(command: list[str], timeout: int = 12) -> str:
        if not shutil.which(command[0]):
            return f"{command[0]} is not installed."
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"Could not run {command[0]}: {exc}"
        output = result.stdout.strip() or result.stderr.strip()
        return output[-16000:] if output else f"{command[0]} returned no output (exit {result.returncode})."

    return {
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "devices": run_optional(["lspci", "-k"]),
        "usb_devices": run_optional(["lsusb"]),
        "read_only": True,
        "notice": "Inventory only. FLASH does not download, replace, or install drivers from this screen.",
    }


def parse_apt_upgradable_output(output: str) -> list:
    """Parse apt list --upgradable output without executing package changes."""
    packages = []
    for line in output.splitlines():
        if not line or line.startswith(("Listing", "WARNING")) or " [upgradable from: " not in line:
            continue
        left, right = line.split(" [upgradable from: ", 1)
        installed = right.rstrip("]").strip()
        package_part = left.split("/", 1)[0]
        fields = left.split()
        candidate = fields[1] if len(fields) > 1 else ""
        if package_part and candidate:
            packages.append({
                "package": package_part,
                "candidate": candidate,
                "installed": installed,
            })
    return packages


def check_apt_updates(timeout: int = 90) -> dict:
    """Check the local APT index only; do not refresh indexes or install updates."""
    if not shutil.which("apt"):
        return {"available": False, "packages": [], "message": "APT is not installed."}
    try:
        result = subprocess.run(
            ["apt", "list", "--upgradable"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "packages": [], "message": f"Update check failed: {exc}"}
    if result.returncode != 0:
        return {
            "available": False,
            "packages": [],
            "message": (result.stderr or "APT update check failed.").strip()[-1000:],
        }
    packages = parse_apt_upgradable_output(result.stdout)
    return {
        "available": True,
        "packages": packages,
        "message": f"{len(packages)} package update(s) found in the existing local APT index.",
        "read_only": True,
    }


def _safe_desktop_name(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name.endswith(".desktop")
        or name in (".desktop", ".", "..")
        or Path(name).name != name
        or "/" in name
        or "\\" in name
    ):
        raise ValueError("Choose a single .desktop filename from the user startup list.")
    return name


def _reject_symlink_components(path: Path) -> None:
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            if current.is_symlink():
                raise ValueError(f"Refusing a symbolic-link path component: {current}")
        except OSError as exc:
            raise ValueError(f"Cannot validate startup path: {exc}") from exc


def _user_autostart_dir(home: Path | None = None) -> Path:
    base = Path(home or Path.home()).expanduser()
    configured = os.environ.get("XDG_CONFIG_HOME") if home is None else None
    config = Path(configured).expanduser() if configured and Path(configured).is_absolute() else base / ".config"
    return config / "autostart"


def _startup_backup_dir(home: Path | None = None) -> Path:
    base = Path(home or Path.home()).expanduser()
    configured = os.environ.get("XDG_STATE_HOME") if home is None else None
    state = Path(configured).expanduser() if configured and Path(configured).is_absolute() else base / ".local" / "state"
    return state / STATE_NAME / "startup-backups"


def _desktop_value(content: str, key: str) -> str:
    in_entry = False
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_entry = stripped == "[Desktop Entry]"
            continue
        if in_entry and stripped.startswith(key + "="):
            return stripped.split("=", 1)[1]
    return ""


def _atomic_write(path: Path, content: bytes, mode: int = 0o644) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=".flash-startup-", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    except Exception:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def list_user_startup_entries(home: Path | None = None) -> list:
    """List only the current user's autostart entries, never system-wide entries."""
    startup = _user_autostart_dir(home)
    _reject_symlink_components(startup)
    if not startup.is_dir():
        return []
    backup_dir = _startup_backup_dir(home)
    results = []
    try:
        entries = sorted(startup.iterdir(), key=lambda item: item.name.casefold())
    except OSError:
        return []
    for entry in entries:
        if entry.suffix != ".desktop" or entry.is_symlink() or not entry.is_file():
            continue
        try:
            content = entry.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        disabled = DISABLED_MARKER in content
        original_content = content
        if disabled:
            _reject_symlink_components(backup_dir)
            backup = backup_dir / entry.name
            try:
                if backup.is_symlink() or not backup.is_file():
                    continue
                original_content = backup.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        results.append({
            "filename": entry.name,
            "name": _desktop_value(original_content, "Name") or entry.stem,
            "exec": _desktop_value(original_content, "Exec"),
            "disabled": disabled,
            "scope": "user",
        })
    return results


def disable_user_startup(name: str, home: Path | None = None) -> dict:
    """Disable one user autostart entry with an exact byte-for-byte recovery copy."""
    name = _safe_desktop_name(name)
    startup = _user_autostart_dir(home)
    _reject_symlink_components(startup)
    if not startup.is_dir():
        raise ValueError("The user autostart directory does not exist or is unsafe.")
    entry = startup / name
    try:
        mode = entry.lstat().st_mode
    except OSError as exc:
        raise ValueError(f"Startup entry is unavailable: {exc}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
        raise ValueError("Only regular user-owned .desktop files can be disabled.")
    original = entry.read_bytes()
    if DISABLED_MARKER.encode() in original:
        raise FileExistsError("This startup entry is already disabled.")
    backup_dir = _startup_backup_dir(home)
    _reject_symlink_components(backup_dir)
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    _reject_symlink_components(backup_dir)
    if not backup_dir.is_dir():
        raise ValueError("Startup backup directory is unsafe.")
    backup = backup_dir / name
    # Exclusive creation prevents a second disable from overwriting the recovery copy.
    fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(original)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(backup, stat.S_IMODE(mode) & 0o777)
        stub = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Disabled by FLASH Cache Cleaner\n"
            "Hidden=true\n"
            f"{DISABLED_MARKER}\n"
        ).encode("utf-8")
        _atomic_write(entry, stub, mode=stat.S_IMODE(mode) & 0o777)
    except Exception:
        try:
            backup.unlink()
        except OSError:
            pass
        raise
    return {"filename": name, "disabled": True, "backup": str(backup)}


def restore_user_startup(name: str, home: Path | None = None) -> dict:
    """Restore only a FLASH-marked override and preserve the original bytes and mode."""
    name = _safe_desktop_name(name)
    startup = _user_autostart_dir(home)
    backup_dir = _startup_backup_dir(home)
    _reject_symlink_components(startup)
    _reject_symlink_components(backup_dir)
    entry = startup / name
    backup = backup_dir / name
    if startup.is_symlink() or not startup.is_dir():
        raise ValueError("The user autostart directory does not exist or is unsafe.")
    if entry.is_symlink() or not entry.is_file():
        raise ValueError("The disabled startup override is missing or unsafe.")
    if backup_dir.is_symlink() or backup.is_symlink() or not backup.is_file():
        raise ValueError("The original startup backup is missing or unsafe.")
    current = entry.read_text(encoding="utf-8", errors="replace")
    if DISABLED_MARKER not in current:
        raise ValueError("The startup override was changed outside FLASH; refusing to overwrite it.")
    mode = stat.S_IMODE(backup.stat().st_mode)
    original = backup.read_bytes()
    _atomic_write(entry, original, mode=mode)
    backup.unlink()
    return {"filename": name, "restored": True}
