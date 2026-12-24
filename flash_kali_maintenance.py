#!/usr/bin/env python3
"""Read-only disk discovery and reversible user autostart management for FLASH."""
# FLASH_KALI_MAINTENANCE_V1

from __future__ import annotations

import configparser
import hashlib
import json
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


def check_apt_updates(timeout: int = 90, *, runner=None, which=None) -> dict:
    """Check the local APT index only; do not refresh indexes or install updates."""
    resolve = which or shutil.which
    run = runner or subprocess.run
    try:
        apt_binary = resolve("apt")
    except (OSError, TypeError):
        apt_binary = None
    if not apt_binary:
        return {"available": False, "packages": [], "message": "APT is not installed."}
    try:
        result = run(
            [str(apt_binary), "list", "--upgradable"],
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



# Additional Linux-native maintenance capabilities used by the unified tools CLI.
CLOUD_SYNC_FOLDER_NAMES = (
    "Google Drive", "GoogleDrive", "OneDrive", "Dropbox", "Nextcloud",
    "ownCloud", "MEGA", "pCloudDrive", "Syncthing",
)
CHROMIUM_BROWSER_ROOTS = (
    ("Google Chrome", ".config/google-chrome"),
    ("Chromium", ".config/chromium"),
    ("Brave", ".config/BraveSoftware/Brave-Browser"),
    ("Microsoft Edge", ".config/microsoft-edge"),
    ("Vivaldi", ".config/vivaldi"),
    ("Opera", ".config/opera"),
)
CRITICAL_APT_PACKAGES = frozenset({
    "apt", "apt-utils", "base-files", "bash", "bsdutils", "coreutils",
    "dash", "dbus", "dpkg", "e2fsprogs", "findutils", "grub-common",
    "grub2-common", "init", "init-system-helpers", "kali-linux-default",
    "libc6", "login", "mount", "network-manager", "openssh-server",
    "passwd", "procps", "python3", "python3-minimal", "systemd",
    "systemd-sysv", "sudo", "util-linux",
})


def _run_read_only(command: list[str], *, runner=None, timeout: int = 90):
    run = runner or subprocess.run
    try:
        return run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _manager_binary(name: str, which=None) -> str | None:
    resolve = which or shutil.which
    try:
        value = resolve(name)
    except (OSError, TypeError):
        return None
    return str(value) if value else None


def check_flatpak_updates(*, runner=None, which=None, timeout: int = 90) -> dict:
    """List Flatpak updates from configured remotes without installing anything."""
    binary = _manager_binary("flatpak", which)
    if not binary:
        return {"available": False, "updates": [], "message": "Flatpak is not installed."}
    result = _run_read_only(
        [binary, "remote-ls", "--updates", "--columns=application,version"],
        runner=runner, timeout=timeout,
    )
    if result is None:
        return {"available": False, "updates": [], "message": "Flatpak update check could not run."}
    if result.returncode != 0:
        return {
            "available": False, "updates": [],
            "message": (result.stderr or "Flatpak update check failed.").strip()[-1000:],
        }
    updates = []
    for line in (result.stdout or "").splitlines():
        fields = [part.strip() for part in line.split("\t") if part.strip()]
        if not fields or fields[0].casefold() in {"application", "name"}:
            continue
        updates.append({
            "application": fields[0],
            "version": fields[1] if len(fields) > 1 else "",
        })
    return {
        "available": True, "updates": updates,
        "message": f"{len(updates)} Flatpak update(s) available from configured remotes.",
        "read_only": True,
    }


def check_snap_updates(*, runner=None, which=None, timeout: int = 90) -> dict:
    """List Snap updates; snap refresh --list does not install or refresh snaps."""
    binary = _manager_binary("snap", which)
    if not binary:
        return {"available": False, "updates": [], "message": "Snap is not installed."}
    result = _run_read_only([binary, "refresh", "--list"], runner=runner, timeout=timeout)
    if result is None:
        return {"available": False, "updates": [], "message": "Snap update check could not run."}
    output = (result.stdout or "").strip()
    if result.returncode != 0:
        return {
            "available": False, "updates": [],
            "message": (result.stderr or "Snap update check failed.").strip()[-1000:],
        }
    updates = []
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[0].casefold() == "name":
            continue
        if fields[0].casefold().startswith(("all snaps", "no updates")):
            continue
        updates.append({"name": fields[0], "version": fields[1], "details": line.strip()})
    return {
        "available": True, "updates": updates,
        "message": output or "All installed snaps are up to date.",
        "read_only": True,
    }


def check_software_updates(*, runner=None, which=None, timeout: int = 90) -> dict:
    """Inventory APT, Flatpak and Snap updates using read-only native commands."""
    apt = check_apt_updates(timeout=timeout, runner=runner, which=which)
    flatpak = check_flatpak_updates(runner=runner, which=which, timeout=timeout)
    snap = check_snap_updates(runner=runner, which=which, timeout=timeout)
    managers = {
        "apt": {
            "available": apt.get("available", False),
            "updates": apt.get("packages", []),
            "message": apt.get("message", ""),
        },
        "flatpak": {
            "available": flatpak.get("available", False),
            "updates": flatpak.get("updates", []),
            "message": flatpak.get("message", ""),
        },
        "snap": {
            "available": snap.get("available", False),
            "updates": snap.get("updates", []),
            "message": snap.get("message", ""),
        },
    }
    return {
        "managers": managers,
        "total_updates": sum(len(item["updates"]) for item in managers.values()),
        "read_only": True,
    }


def list_installed_applications(*, runner=None, which=None, timeout: int = 90) -> dict:
    """Inventory installed APT, Flatpak and Snap applications without mutation."""
    run = runner or subprocess.run
    resolve = which or shutil.which
    applications = []
    errors = []

    dpkg_query = _manager_binary("dpkg-query", resolve)
    if dpkg_query:
        result = _run_read_only(
            [dpkg_query, "-W", "-f=" + "$" + "{binary:Package}" + "\t" + "$" + "{Version}" + "\t" + "$" + "{db:Status-Abbrev}" + "\n"],
            runner=run, timeout=timeout,
        )
        if result is None or result.returncode != 0:
            errors.append("APT package inventory could not be read.")
        else:
            for line in (result.stdout or "").splitlines():
                fields = line.split("\t")
                if len(fields) < 3 or not fields[2].startswith("ii"):
                    continue
                applications.append({
                    "manager": "apt", "id": fields[0], "name": fields[0], "version": fields[1],
                })

    flatpak = _manager_binary("flatpak", resolve)
    if flatpak:
        result = _run_read_only(
            [flatpak, "list", "--app", "--columns=application,name,version"],
            runner=run, timeout=timeout,
        )
        if result is None or result.returncode != 0:
            errors.append("Flatpak application inventory could not be read.")
        else:
            for line in (result.stdout or "").splitlines():
                fields = [part.strip() for part in line.split("\t")]
                if not fields or not fields[0] or fields[0].casefold() == "application":
                    continue
                applications.append({
                    "manager": "flatpak", "id": fields[0],
                    "name": fields[1] if len(fields) > 1 else fields[0],
                    "version": fields[2] if len(fields) > 2 else "",
                })

    snap = _manager_binary("snap", resolve)
    if snap:
        result = _run_read_only([snap, "list"], runner=run, timeout=timeout)
        if result is None or result.returncode != 0:
            errors.append("Snap application inventory could not be read.")
        else:
            for line in (result.stdout or "").splitlines():
                fields = line.split()
                if len(fields) < 2 or fields[0].casefold() == "name":
                    continue
                applications.append({
                    "manager": "snap", "id": fields[0], "name": fields[0], "version": fields[1],
                })

    applications.sort(key=lambda item: (item["manager"], item["name"].casefold(), item["id"]))
    return {"applications": applications, "count": len(applications), "errors": errors, "read_only": True}


def _valid_package_identifier(manager: str, identifier: str) -> bool:
    if not isinstance(identifier, str) or not identifier or identifier.startswith("-"):
        return False
    if manager == "apt":
        return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+:_-]{0,255}", identifier))
    if manager == "snap":
        return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", identifier))
    if manager == "flatpak":
        return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}", identifier))
    return False


def uninstall_application(
    manager: str, identifier: str, *, confirmed: bool = False, runner=None, which=None,
) -> dict:
    """Preview or explicitly remove one installed app; never purge app data or autoremove."""
    if manager not in {"apt", "flatpak", "snap"}:
        raise ValueError("Choose apt, flatpak or snap as the application manager.")
    if not _valid_package_identifier(manager, identifier):
        raise ValueError("Application identifier contains unsupported characters.")

    inventory = list_installed_applications(runner=runner, which=which)
    matches = [
        item for item in inventory["applications"]
        if item["manager"] == manager and item["id"] == identifier
    ]
    if not matches:
        raise ValueError(f"{identifier!r} is not present in the {manager} installed-application inventory.")

    if manager == "apt":
        # dpkg-query may expose architecture-qualified names such as bash:amd64.
        # The protection policy applies to the base package regardless of architecture.
        base_identifier = identifier.split(":", 1)[0]
        if base_identifier in CRITICAL_APT_PACKAGES or base_identifier.startswith((
            "linux-image", "linux-headers", "grub-", "kali-linux-", "xserver-xorg", "network-manager-",
        )):
            raise ValueError(f"Refusing to uninstall critical system package {identifier!r}.")
        apt_get = _manager_binary("apt-get", which)
        if not apt_get:
            raise ValueError("apt-get is unavailable.")
        command = ["sudo", apt_get, "remove", "--no-install-recommends", "--", identifier]
    elif manager == "flatpak":
        flatpak = _manager_binary("flatpak", which)
        if not flatpak:
            raise ValueError("flatpak is unavailable.")
        command = [flatpak, "uninstall", "--noninteractive", identifier]
    else:
        snap = _manager_binary("snap", which)
        if not snap:
            raise ValueError("snap is unavailable.")
        command = ["sudo", snap, "remove", identifier]

    if not confirmed:
        return {
            "manager": manager, "identifier": identifier, "command": command,
            "executed": False, "message": "Preview only. Repeat with explicit confirmation to run the package manager.",
        }

    run = runner or subprocess.run
    if manager == "apt":
        command = ["sudo", _manager_binary("apt-get", which), "remove", "--yes", "--no-install-recommends", "--", identifier]
    elif manager == "flatpak":
        command = [_manager_binary("flatpak", which), "uninstall", "--noninteractive", "--assumeyes", identifier]
    try:
        result = run(command, capture_output=True, text=True, timeout=900, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "manager": manager, "identifier": identifier, "command": command,
            "executed": True, "success": False, "message": str(exc),
        }
    return {
        "manager": manager, "identifier": identifier, "command": command,
        "executed": True, "success": result.returncode == 0,
        "message": (result.stdout or result.stderr or "").strip()[-2000:],
        "application_data_preserved": True,
    }


def apply_software_updates(
    managers=("apt", "flatpak", "snap"), *, confirmed: bool = False, runner=None, which=None,
) -> dict:
    """Run selected distro-native update commands only after explicit confirmation."""
    selected = tuple(dict.fromkeys(str(item) for item in managers))
    if not selected or any(item not in {"apt", "flatpak", "snap"} for item in selected):
        raise ValueError("Select one or more of apt, flatpak or snap.")
    commands = []
    for manager in selected:
        binary = _manager_binary("apt-get" if manager == "apt" else manager, which)
        if not binary:
            continue
        if manager == "apt":
            commands.append((manager, ["sudo", binary, "upgrade", "--yes", "--no-install-recommends"]))
        elif manager == "flatpak":
            commands.append((manager, [binary, "update", "--noninteractive", "--assumeyes"]))
        else:
            commands.append((manager, ["sudo", binary, "refresh"]))
    if not confirmed:
        return {
            "executed": False,
            "commands": [{"manager": manager, "command": command} for manager, command in commands],
            "message": "Preview only. Use --apply --yes after reviewing the package-manager changes.",
        }

    run = runner or subprocess.run
    results = []
    for manager, command in commands:
        try:
            result = run(command, capture_output=True, text=True, timeout=1800, check=False)
            results.append({
                "manager": manager, "success": result.returncode == 0,
                "message": (result.stdout or result.stderr or "").strip()[-2000:],
            })
        except (OSError, subprocess.TimeoutExpired) as exc:
            results.append({"manager": manager, "success": False, "message": str(exc)})
    return {
        "executed": True, "results": results,
        "success": all(item["success"] for item in results) if results else False,
    }



def _read_json_metadata(path: Path, *, max_bytes: int = 8 * 1024 * 1024):
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > max_bytes:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None


def _safe_profile_directories(root: Path) -> list[Path]:
    try:
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode):
            return []
        entries = list(root.iterdir())
    except OSError:
        return []
    return sorted(
        (
            item for item in entries
            if not item.is_symlink() and item.is_dir()
            and (item.name == "Default" or item.name.startswith("Profile "))
        ),
        key=lambda item: item.name.casefold(),
    )


def list_browser_extensions(home: Path | None = None) -> list[dict]:
    """Inventory Chromium and Firefox extension metadata; never enable or remove add-ons."""
    home_path = Path(home or Path.home()).expanduser()
    try:
        _reject_symlink_components(home_path)
        home_path = home_path.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return []

    found = []
    for browser, relative_root in CHROMIUM_BROWSER_ROOTS:
        root = home_path / relative_root
        try:
            _reject_symlink_components(root)
        except ValueError:
            continue
        for profile in _safe_profile_directories(root):
            data = _read_json_metadata(profile / "Preferences")
            if not isinstance(data, dict):
                continue
            settings = data.get("extensions", {}).get("settings", {})
            if not isinstance(settings, dict):
                continue
            for extension_id, value in settings.items():
                if not isinstance(value, dict):
                    continue
                manifest = value.get("manifest", {})
                if not isinstance(manifest, dict):
                    continue
                name = str(manifest.get("name") or "").strip()
                if not name or name.startswith("__MSG_"):
                    continue
                found.append({
                    "browser": browser, "profile": profile.name, "id": str(extension_id),
                    "name": name, "version": str(manifest.get("version") or ""),
                    "enabled": value.get("state", 1) == 1, "read_only": True,
                })

    firefox_root = home_path / ".mozilla" / "firefox"
    profiles_ini = firefox_root / "profiles.ini"
    try:
        _reject_symlink_components(firefox_root)
        _reject_symlink_components(profiles_ini)
    except ValueError:
        firefox_root = Path("/")
        profiles_ini = firefox_root / "nonexistent-profiles.ini"
    try:
        parser = configparser.RawConfigParser(interpolation=None)
        parser.read(profiles_ini, encoding="utf-8")
    except (OSError, configparser.Error):
        parser = configparser.RawConfigParser(interpolation=None)
    for section in parser.sections():
        if not section.startswith("Profile"):
            continue
        raw_path = parser.get(section, "Path", fallback="")
        if not raw_path:
            continue
        relative = parser.getboolean(section, "IsRelative", fallback=True)
        candidate = firefox_root / raw_path if relative else Path(raw_path)
        try:
            _reject_symlink_components(candidate)
            resolved = candidate.resolve(strict=True)
            firefox_base = firefox_root.resolve(strict=True)
            if os.path.commonpath((str(firefox_base), str(resolved))) != str(firefox_base):
                continue
        except (OSError, RuntimeError, ValueError):
            continue
        data = _read_json_metadata(resolved / "extensions.json")
        if not isinstance(data, dict):
            continue
        for addon in data.get("addons", []):
            if not isinstance(addon, dict) or addon.get("type") != "extension":
                continue
            locale = addon.get("defaultLocale") or {}
            name = str(locale.get("name") or addon.get("id") or "").strip()
            if not name:
                continue
            found.append({
                "browser": "Firefox", "profile": resolved.name, "id": str(addon.get("id") or ""),
                "name": name, "version": str(addon.get("version") or ""),
                "enabled": bool(addon.get("active")) and not bool(addon.get("userDisabled")),
                "read_only": True,
            })
    found.sort(key=lambda item: (item["browser"].casefold(), item["profile"].casefold(), item["name"].casefold()))
    return found


def scan_cloud_sync_folders(
    home: Path | None = None, *, max_files: int = DEFAULT_MAX_FILES,
    min_large_bytes: int = 100 * 1024 * 1024,
) -> dict:
    """Inspect common local sync folders using filesystem metadata only; never hash or download content."""
    home_path, _ = _scan_root(home or Path.home())
    folders = []
    for name in CLOUD_SYNC_FOLDER_NAMES:
        candidate = home_path / name
        try:
            info = candidate.lstat()
        except (FileNotFoundError, OSError):
            continue
        if not stat.S_ISDIR(info.st_mode):
            continue
        files, scan_limited = _collect_files(candidate, max_files)
        total_bytes = sum(item.st_size for _path, item in files)
        by_signature = {}
        large_files = []
        for path, file_info in files:
            signature = (path.name.casefold(), file_info.st_size)
            by_signature.setdefault(signature, []).append(str(path))
            if file_info.st_size >= min_large_bytes:
                large_files.append({
                    "name": path.name, "path": str(path), "size_bytes": file_info.st_size,
                    "modified": file_info.st_mtime,
                })
        duplicate_candidates = [
            {"name": signature[0], "size_bytes": signature[1], "paths": paths}
            for signature, paths in by_signature.items() if len(paths) > 1
        ]
        folders.append({
            "name": name, "path": str(candidate), "file_count": len(files),
            "total_bytes": total_bytes,
            "large_files": sorted(large_files, key=lambda item: (-item["size_bytes"], item["path"]))[:50],
            "duplicate_candidates": duplicate_candidates[:100],
            "scan_limited": scan_limited, "metadata_only": True,
        })
    return {
        "folders": folders, "total_bytes": sum(item["total_bytes"] for item in folders),
        "read_only": True, "metadata_only": True,
    }


def trash_duplicate_files(
    scan: dict, *, root: Path, keep: str = "newest", confirmed: bool = False,
    runner=None, which=None,
) -> dict:
    """Move revalidated duplicate files to desktop Trash; never unlink them permanently."""
    if keep not in {"newest", "oldest"}:
        raise ValueError("Duplicate keeper policy must be newest or oldest.")
    root_path, _ = _scan_root(root)
    trash_binary = _manager_binary("gio", which) or _manager_binary("trash-put", which)
    if not trash_binary:
        raise ValueError("Install gio or trash-cli to move duplicates into desktop Trash.")
    command_name = Path(trash_binary).name
    planned = []
    kept = []
    for group in scan.get("groups", []):
        candidates = []
        expected_hash = str(group.get("sha256") or "")
        for raw_path in group.get("files", []):
            path = Path(str(raw_path))
            try:
                _reject_symlink_components(path)
                info = path.lstat()
                resolved_path = path.resolve(strict=True)
                if not stat.S_ISREG(info.st_mode) or os.path.commonpath((str(root_path), str(resolved_path))) != str(root_path):
                    continue
                if _sha256_file(path) != expected_hash:
                    continue
            except (OSError, RuntimeError, ValueError):
                continue
            candidates.append((path, info))
        if len(candidates) < 2:
            continue
        keeper = (max if keep == "newest" else min)(
            candidates, key=lambda item: (item[1].st_mtime_ns, str(item[0])),
        )
        kept.append(str(keeper[0]))
        planned.extend(str(path) for path, _info in candidates if path != keeper[0])

    if not confirmed:
        return {
            "executed": False, "kept": kept, "planned_for_trash": planned, "trashed": [], "failed": [],
            "message": "Preview only. Re-run with explicit confirmation to move duplicates to Trash.",
        }

    run = runner or subprocess.run
    trashed = []
    failed = []
    for path in planned:
        command = [trash_binary, "trash", "--", path] if command_name == "gio" else [trash_binary, path]
        try:
            result = run(command, capture_output=True, text=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            failed.append({"path": path, "error": str(exc)})
            continue
        if result.returncode == 0:
            trashed.append(path)
        else:
            failed.append({
                "path": path,
                "error": (result.stderr or result.stdout or "Trash operation failed.").strip()[-1000:],
            })
    return {
        "executed": True, "kept": kept, "planned_for_trash": planned,
        "trashed": trashed, "failed": failed,
        "message": f"Moved {len(trashed)} duplicate file(s) to Trash; kept originals remain recoverable.",
    }


def performance_report(home: Path | None = None, *, runner=None, which=None) -> dict:
    """Summarize startup entries and top resource consumers without changing processes."""
    ps = _manager_binary("ps", which)
    processes = []
    message = "Process inventory is unavailable."
    if ps:
        result = _run_read_only(
            [ps, "-eo", "pid,comm,pcpu,pmem,rss", "--sort=-%mem"],
            runner=runner, timeout=20,
        )
        if result is not None and result.returncode == 0:
            for line in (result.stdout or "").splitlines()[1:21]:
                fields = line.split(None, 4)
                if len(fields) != 5:
                    continue
                try:
                    processes.append({
                        "pid": int(fields[0]), "name": fields[1],
                        "cpu_percent": float(fields[2]), "memory_percent": float(fields[3]),
                        "rss_kib": int(fields[4]),
                    })
                except ValueError:
                    continue
            message = f"Read-only process inventory contains {len(processes)} top process(es)."
    startup = list_user_startup_entries(home)
    return {
        "processes": processes, "startup_entries": startup, "message": message,
        "read_only": True,
        "note": "Processes are reported only. FLASH does not suspend, kill, or reprioritize applications automatically.",
    }
