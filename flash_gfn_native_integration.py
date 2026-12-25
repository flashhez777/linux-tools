#!/usr/bin/env python3
# FLASH_GFN_NATIVE_INTEGRATION_V1
"""Reversible NVIDIA desktop-entry routing through FLASH's direct native launcher."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Mapping

APP_ID = "com.nvidia.geforcenow"
DESKTOP_FILE_NAME = f"{APP_ID}.desktop"
MANAGED_MARKER = "X-FLASH-GFN-Managed=true"
AUTO_MARKER = "X-FLASH-GFN-AutoNetworkFSR=true"
STATE_SUBDIR = Path("flash-geforce-now-kali") / "native-desktop"


def _xdg_paths(
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> tuple[Path, Path, list[Path]]:
    environment = dict(os.environ if environ is None else environ)
    home_path = Path(home) if home is not None else Path.home()
    data_home = Path(environment.get("XDG_DATA_HOME", str(home_path / ".local/share")))
    state_home = Path(environment.get("XDG_STATE_HOME", str(home_path / ".local/state")))
    if not data_home.is_absolute():
        data_home = home_path / ".local/share"
    if not state_home.is_absolute():
        state_home = home_path / ".local/state"

    raw_dirs = environment.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    data_dirs = [Path(item) for item in raw_dirs.split(":") if item]
    data_dirs = [item for item in data_dirs if item.is_absolute()]
    if not data_dirs:
        data_dirs = [Path("/usr/local/share"), Path("/usr/share")]
    return data_home, state_home, data_dirs


def _desktop_paths(
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> tuple[Path, Path, Path, list[Path]]:
    home_path = Path(home) if home is not None else Path.home()
    data_home, state_home, data_dirs = _xdg_paths(home_path, environ)
    target = data_home / "applications" / DESKTOP_FILE_NAME
    backup_dir = state_home / STATE_SUBDIR
    backup = backup_dir / (DESKTOP_FILE_NAME + ".backup")

    candidates = [
        data_home / "flatpak/exports/share/applications" / DESKTOP_FILE_NAME,
        home_path / ".local/share/flatpak/exports/share/applications" / DESKTOP_FILE_NAME,
        home_path / ".local/share/flatpak/app" / APP_ID / "current/active/export/share/applications" / DESKTOP_FILE_NAME,
        Path("/var/lib/flatpak/exports/share/applications") / DESKTOP_FILE_NAME,
        Path("/var/lib/flatpak/app") / APP_ID / "current/active/export/share/applications" / DESKTOP_FILE_NAME,
    ]
    candidates.extend(root / "applications" / DESKTOP_FILE_NAME for root in data_dirs)

    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate)
        if candidate != target and key not in seen:
            unique.append(candidate)
            seen.add(key)
    return target, backup_dir, backup, unique


def _find_vendor_entry(candidates: list[Path]) -> Path | None:
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def _quote_exec_path(path: Path) -> str:
    value = str(path)
    if "\n" in value or "\r" in value:
        raise RuntimeError("The FLASH launcher path contains a newline and cannot be used in a desktop entry.")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def patch_native_desktop_entry(content: str, launcher: Path) -> str:
    """Replace native launch commands in a desktop entry with FLASH's auto pipeline."""
    lines = content.splitlines()
    main_start = next((i for i, line in enumerate(lines) if line.strip() == "[Desktop Entry]"), None)
    if main_start is None:
        raise RuntimeError("The NVIDIA desktop file has no [Desktop Entry] section.")

    main_end = next(
        (i for i in range(main_start + 1, len(lines)) if lines[i].lstrip().startswith("[")),
        len(lines),
    )
    main_execs = [
        i for i in range(main_start + 1, main_end)
        if lines[i].split("=", 1)[0].strip().lower() == "exec" and "=" in lines[i]
    ]
    if not main_execs:
        raise RuntimeError("The NVIDIA [Desktop Entry] has no Exec command; refusing to create a broken override.")

    command = f"Exec={_quote_exec_path(launcher)} --launch"
    for index in range(main_start + 1, main_end):
        line = lines[index]
        if "=" not in line:
            continue
        key = line.split("=", 1)[0].strip().lower()
        if key == "exec":
            lines[index] = command
        elif key == "dbusactivatable":
            lines[index] = "DBusActivatable=false"

    main_end = next(
        (i for i in range(main_start + 1, len(lines)) if lines[i].lstrip().startswith("[")),
        len(lines),
    )
    main_section = lines[main_start + 1:main_end]
    if not any(line.split("=", 1)[0].strip().lower() == "dbusactivatable" for line in main_section if "=" in line):
        lines.insert(main_end, "DBusActivatable=false")
        main_end += 1
    main_section = lines[main_start + 1:main_end]
    if not any(line.startswith(MANAGED_MARKER) for line in main_section):
        lines.insert(main_end, MANAGED_MARKER)
        main_end += 1
    main_section = lines[main_start + 1:main_end]
    if not any(line.startswith(AUTO_MARKER) for line in main_section):
        lines.insert(main_end, AUTO_MARKER)

    trailing_newline = content.endswith("\n")
    patched = "\n".join(lines)
    return patched + ("\n" if trailing_newline else "")


def _atomic_write(path: Path, content: bytes, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    if path.parent.is_symlink() or path.is_symlink():
        raise RuntimeError(f"Refusing to write through a symbolic link: {path}")
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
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


def _refresh_desktop_database(directory: Path) -> None:
    updater = shutil.which("update-desktop-database")
    if updater:
        subprocess.run(
            [updater, str(directory)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def install_native_desktop_integration(
    launcher: str | Path | None = None,
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Install a user-level override so the official GeForce NOW icon uses FLASH."""
    if launcher is None:
        launcher = shutil.which("flash-geforce-now-kali") or Path(__file__).with_name("flash-geforcenow-kali.py")
    launcher_path = Path(launcher)
    if not launcher_path.is_absolute():
        launcher_path = launcher_path.resolve()
    if launcher_path.is_symlink() or not launcher_path.is_file() or not os.access(launcher_path, os.X_OK):
        raise RuntimeError(f"The FLASH launcher must be an executable regular file: {launcher_path}")

    target, backup_dir, backup, candidates = _desktop_paths(
        Path(home) if home is not None else None, environ
    )
    if target.is_symlink():
        raise RuntimeError(f"Refusing to replace a symbolic link at {target}.")
    if target.exists() and not target.is_file():
        raise RuntimeError(f"Refusing to replace a non-file desktop entry at {target}.")

    if target.is_file():
        current = target.read_text(encoding="utf-8")
        if MANAGED_MARKER in current and AUTO_MARKER in current:
            return f"Automatic network/direct native-launch integration is already active in {target}."
        original_content = current
        original_mode = target.stat().st_mode & 0o777
        had_user_override = True
    else:
        source = _find_vendor_entry(candidates)
        if source is None:
            return (
                "Native GeForce NOW desktop entry was not found; integration was skipped. "
                "Install NVIDIA's native Flatpak first."
            )
        original_content = source.read_text(encoding="utf-8")
        original_mode = 0o644
        had_user_override = False

    patched = patch_native_desktop_entry(original_content, launcher_path)
    backup_created = False
    if had_user_override:
        if backup_dir.is_symlink() or backup.is_symlink():
            raise RuntimeError(f"Refusing a symbolic link in the native desktop backup path: {backup}.")
        if backup.exists():
            raise RuntimeError(
                f"An earlier native desktop backup already exists at {backup}; "
                "refusing to overwrite it. Restore or inspect it first."
            )
        backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(backup_dir, 0o700)
        shutil.copy2(target, backup)
        backup_created = True

    try:
        _atomic_write(target, patched.encode("utf-8"), original_mode)
    except Exception:
        if backup_created:
            try:
                backup.unlink()
            except OSError:
                pass
        raise

    _refresh_desktop_database(target.parent)
    return (
        f"Automatic network/direct native-launch integration installed for NVIDIA's native GeForce NOW menu entry: {target}. "
        "The original vendor desktop file remains untouched."
    )


def remove_native_desktop_integration(
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Remove only the FLASH-owned override and restore a pre-existing user entry."""
    target, _backup_dir, backup, _candidates = _desktop_paths(
        Path(home) if home is not None else None, environ
    )
    if not target.exists() and not target.is_symlink():
        if backup.exists() or backup.is_symlink():
            if backup.is_symlink() or not backup.is_file():
                raise RuntimeError(f"Refusing to restore an invalid native desktop backup: {backup}.")
            original = backup.read_bytes()
            original_mode = backup.stat().st_mode & 0o777
            _atomic_write(target, original, original_mode)
            backup.unlink()
            try:
                backup.parent.rmdir()
            except OSError:
                pass
            _refresh_desktop_database(target.parent)
            return f"Restored the original user GeForce NOW desktop entry from its saved backup at {target}."
        return "Native GeForce NOW automatic integration is not installed."
    if target.is_symlink():
        raise RuntimeError(f"Refusing to remove a symbolic link at {target}.")

    content = target.read_text(encoding="utf-8")
    if MANAGED_MARKER not in content or AUTO_MARKER not in content:
        raise RuntimeError(f"The native GeForce NOW desktop entry is not managed by FLASH: {target}")

    if backup.exists() or backup.is_symlink():
        if backup.is_symlink() or not backup.is_file():
            raise RuntimeError(f"Refusing to restore an invalid native desktop backup: {backup}.")
        original = backup.read_bytes()
        original_mode = backup.stat().st_mode & 0o777
        _atomic_write(target, original, original_mode)
        backup.unlink()
        try:
            backup.parent.rmdir()
        except OSError:
            pass
        _refresh_desktop_database(target.parent)
        return f"Restored the original user GeForce NOW desktop entry at {target}."

    target.unlink()
    _refresh_desktop_database(target.parent)
    return f"Removed the FLASH native GeForce NOW override at {target}; the original Flatpak entry is active again."


def native_desktop_integration_status(
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    target, _backup_dir, backup, _candidates = _desktop_paths(
        Path(home) if home is not None else None, environ
    )
    if target.is_symlink():
        return f"Native GeForce NOW integration is not active: {target} is a symbolic link."
    if target.is_file():
        try:
            content = target.read_text(encoding="utf-8")
        except OSError as exc:
            return f"Could not inspect native GeForce NOW desktop integration: {exc}"
        if MANAGED_MARKER in content and AUTO_MARKER in content:
            suffix = " A user desktop-entry backup is available for restore." if backup.is_file() else ""
            return f"Native GeForce NOW automatic network/direct native-launch integration is active.{suffix}"
    return "Native GeForce NOW automatic network/direct native-launch integration is not installed."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage FLASH's reversible native GeForce NOW desktop integration.")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--install", action="store_true", help="route the NVIDIA app-menu entry through FLASH's automatic network/direct native-launch pipeline")
    actions.add_argument("--remove", action="store_true", help="restore the original NVIDIA app-menu entry")
    actions.add_argument("--status", action="store_true", help="show native desktop integration status")
    parser.add_argument("--launcher", help="absolute executable path to flash-geforce-now-kali")
    args = parser.parse_args(argv)
    try:
        if args.install:
            print(install_native_desktop_integration(args.launcher))
        elif args.remove:
            print(remove_native_desktop_integration())
        else:
            print(native_desktop_integration_status())
    except (OSError, RuntimeError, UnicodeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
