#!/usr/bin/env python3
"""Configure XFCE Terminal to start every terminal session as a root login shell."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"
STATE_VERSION = 1
MANAGED_VALUES = {
    "RunCustomCommand": "TRUE",
}


def _home() -> Path:
    value = os.environ.get("HOME")
    if not value:
        raise RuntimeError("HOME is not set.")
    path = Path(value)
    if not path.is_absolute() or not path.is_dir():
        raise RuntimeError(f"HOME is not a valid absolute directory: {path}")
    return path


def _xdg_path(env_name: str, fallback: Path) -> Path:
    raw = os.environ.get(env_name)
    if not raw:
        return fallback
    path = Path(raw)
    if not path.is_absolute():
        raise RuntimeError(f"{env_name} must be an absolute path when set.")
    return path


def config_path() -> Path:
    base = _xdg_path("XDG_CONFIG_HOME", _home() / ".config")
    return base / "xfce4" / "terminal" / "terminalrc"


def state_path() -> Path:
    base = _xdg_path("XDG_STATE_HOME", _home() / ".local" / "state")
    return base / "flash-root-terminal" / "state.json"


def _check_user_path(path: Path, *, directory: bool) -> None:
    """Reject symlink targets and paths owned by another user."""
    if path.is_symlink():
        raise RuntimeError(f"Refusing to follow symbolic link: {path}")
    if not path.exists():
        return
    info = path.stat()
    if info.st_uid != os.geteuid():
        raise RuntimeError(f"Path is not owned by the current user: {path}")
    if directory and not stat.S_ISDIR(info.st_mode):
        raise RuntimeError(f"Expected a directory: {path}")
    if not directory and not stat.S_ISREG(info.st_mode):
        raise RuntimeError(f"Expected a regular file: {path}")


def _ensure_user_directory(path: Path) -> None:
    home = _home()
    try:
        relative = path.relative_to(home)
    except ValueError:
        # An explicitly configured XDG directory may live outside HOME.
        _check_user_path(path, directory=True)
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        _check_user_path(path, directory=True)
        return

    cursor = home
    for part in relative.parts:
        cursor = cursor / part
        _check_user_path(cursor, directory=True)
        cursor.mkdir(exist_ok=True, mode=0o700)
        _check_user_path(cursor, directory=True)


def _atomic_write(path: Path, content: str, mode: int = 0o600) -> None:
    _ensure_user_directory(path.parent)
    _check_user_path(path, directory=False)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _read_lines(path: Path) -> tuple[list[str], bool]:
    _check_user_path(path, directory=False)
    if not path.exists():
        return [], True
    content = path.read_text(encoding="utf-8")
    return content.splitlines(), content.endswith("\n")


def _matching_entries(lines: list[str], key: str) -> list[tuple[int, str]]:
    pattern = re.compile(rf"^\s*{re.escape(key)}\s*=")
    return [(index, line) for index, line in enumerate(lines) if pattern.match(line)]


def _assignment_value(line: str) -> str:
    return line.split("=", 1)[1].strip()


def _render(lines: list[str], trailing_newline: bool = True) -> str:
    if not lines:
        return ""
    return "\n".join(lines) + ("\n" if trailing_newline else "")


def _sudo_path() -> str:
    sudo = shutil.which("sudo")
    if not sudo:
        raise RuntimeError("sudo is not installed; install sudo before enabling root terminals.")
    return sudo


def install() -> int:
    if os.geteuid() == 0:
        raise RuntimeError("Run this command as your normal desktop user, not as root.")
    terminal = shutil.which("xfce4-terminal")
    if not terminal:
        raise RuntimeError("xfce4-terminal is not installed. This profile targets Kali's XFCE terminal.")

    sudo_command = f"{shlex.quote(_sudo_path())} -i"
    expected = {**MANAGED_VALUES, "CustomCommand": sudo_command}
    target = config_path()
    state_file = state_path()
    _check_user_path(target, directory=False)
    _check_user_path(state_file, directory=False)

    if state_file.exists():
        state = json.loads(state_file.read_text(encoding="utf-8"))
        if state.get("install_id") != INSTALL_ID or state.get("version") != STATE_VERSION:
            raise RuntimeError(f"Unrecognized state file; preserving it: {state_file}")
        lines, _ = _read_lines(target)
        for key, value in expected.items():
            values = [_assignment_value(line) for _, line in _matching_entries(lines, key)]
            if values != [value]:
                raise RuntimeError(
                    f"Managed setting {key} has changed since installation; preserving the user's edit."
                )
        print(f"Root terminal profile is already active: {target}")
        return 0

    original_lines, had_trailing_newline = _read_lines(target)
    original_entries = {
        key: [{"index": index, "line": line} for index, line in _matching_entries(original_lines, key)]
        for key in expected
    }
    state: dict[str, Any] = {
        "install_id": INSTALL_ID,
        "version": STATE_VERSION,
        "config_path": str(target),
        "config_existed": target.exists(),
        "config_mode": stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o600,
        "trailing_newline": had_trailing_newline,
        "original_entries": original_entries,
        "managed_values": expected,
    }

    _atomic_write(state_file, json.dumps(state, indent=2, sort_keys=True) + "\n")
    try:
        remaining = [
            line for line in original_lines
            if not any(_matching_entries([line], key) for key in expected)
        ]
        remaining.extend(f"{key}={value}" for key, value in expected.items())
        _atomic_write(target, _render(remaining), int(state["config_mode"]))
    except Exception:
        try:
            state_file.unlink()
        except OSError:
            pass
        raise

    print(f"Enabled root login shells for new XFCE Terminal windows and tabs: {target}")
    print("Each terminal runs sudo -i and prompts for your normal sudo authentication.")
    print("Existing terminal windows are unchanged; close and reopen them to use the new profile.")
    return 0


def status() -> int:
    target = config_path()
    state_file = state_path()
    _check_user_path(target, directory=False)
    if not state_file.exists():
        print("Root terminal profile: not installed.")
        print(f"XFCE Terminal config: {target}")
        return 0
    _check_user_path(state_file, directory=False)
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state.get("install_id") != INSTALL_ID or state.get("version") != STATE_VERSION:
        raise RuntimeError(f"Unrecognized state file; preserving it: {state_file}")
    lines, _ = _read_lines(target)
    values = {
        key: [_assignment_value(line) for _, line in _matching_entries(lines, key)]
        for key in state.get("managed_values", {})
    }
    active = all(values.get(key) == [value] for key, value in state["managed_values"].items())
    print(f"Root terminal profile: {'active' if active else 'modified (not active)'}")
    print(f"XFCE Terminal config: {target}")
    print(f"State backup: {state_file}")
    for key, value in values.items():
        print(f"{key}: {value[0] if value else '(unset)'}")
    return 0


def uninstall() -> int:
    target = config_path()
    state_file = state_path()
    _check_user_path(target, directory=False)
    if not state_file.exists():
        print("Root terminal profile is not installed; nothing to restore.")
        return 0
    _check_user_path(state_file, directory=False)
    state = json.loads(state_file.read_text(encoding="utf-8"))
    if state.get("install_id") != INSTALL_ID or state.get("version") != STATE_VERSION:
        raise RuntimeError(f"Unrecognized state file; preserving it: {state_file}")
    if str(target) != state.get("config_path"):
        raise RuntimeError("XDG configuration path differs from installation; refusing to restore another profile.")
    if not target.exists():
        state_file.unlink()
        print("XFCE Terminal config was already removed; cleared FLASH state without recreating it.")
        return 0

    lines, trailing_newline = _read_lines(target)
    for key, value in state["managed_values"].items():
        values = [_assignment_value(line) for _, line in _matching_entries(lines, key)]
        if values != [value]:
            raise RuntimeError(
                f"Managed setting {key} was edited after installation; preserving the config and backup."
            )

    restored = [
        line for line in lines
        if not any(_matching_entries([line], key) for key in state["managed_values"])
    ]
    insertions: list[tuple[int, str]] = []
    for entries in state["original_entries"].values():
        insertions.extend((int(entry["index"]), str(entry["line"])) for entry in entries)
    for index, line in sorted(insertions, key=lambda item: item[0]):
        restored.insert(min(index, len(restored)), line)

    if not state.get("config_existed") and not restored:
        target.unlink()
    else:
        _atomic_write(target, _render(restored, trailing_newline or bool(restored)), int(state.get("config_mode", 0o600)))
    state_file.unlink()
    print("Restored the original XFCE Terminal root-launch settings.")
    print("Other terminal preferences and later unrelated edits were preserved.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage root-login shells for XFCE Terminal on Kali/Debian.")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("install", help="make new XFCE Terminal sessions start with sudo -i")
    sub.add_parser("status", help="inspect the root-terminal profile")
    sub.add_parser("uninstall", help="restore the previous XFCE Terminal settings")
    args = parser.parse_args(argv)
    try:
        return {"install": install, "status": status, "uninstall": uninstall}[args.action]()
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
