#!/usr/bin/env python3
"""Reversible Xfce Windows-key shortcuts for FLASH Windows 10 Experience."""
# FLASH_WINDOWS10_SHORTCUT_MANAGER_V1
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


CHANNEL = "xfce4-keyboard-shortcuts"


def state_path() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state")))
    return base / "flash-windows10-experience" / "shortcuts.json"


def binding_specs(home: Path | None = None, which=shutil.which) -> list[tuple[str, str, str, str]]:
    root = home or Path.home()
    local_bin = root / ".local" / "bin"
    specs = [
        (CHANNEL, "/commands/custom/<Super>e", str(local_bin / "flash-explorer"), "File Explorer"),
        (CHANNEL, "/commands/custom/<Super>r", str(local_bin / "flash-run"), "Run"),
        (CHANNEL, "/commands/custom/<Super>i", str(local_bin / "flash-settings"), "Settings"),
        (CHANNEL, "/commands/custom/<Super><Shift>s", str(local_bin / "flash-snipping-tool"), "Snipping Tool"),
        (CHANNEL, "/commands/custom/<Super_L>", str(local_bin / "flash-start-menu"), "Start menu"),
        (CHANNEL, "/commands/custom/<Super>s", f"{local_bin / 'flash-start-menu'} --search", "Search"),
        (CHANNEL, "/commands/custom/<Super>Tab", str(local_bin / "flash-task-view"), "Task View"),
    ]
    optional = [
        ("/commands/custom/<Super>v", "xfce4-clipman-history", "Clipboard history"),
        ("/commands/custom/<Super>l", "xflock4", "Lock screen"),
    ]
    for prop, command, _label in optional:
        executable = which(command)
        if executable:
            specs.append((CHANNEL, prop, executable, _label))

    specs.extend([
        (CHANNEL, "/xfwm4/custom/<Super>Left", "tile_left_key", "Snap window left"),
        (CHANNEL, "/xfwm4/custom/<Super>Right", "tile_right_key", "Snap window right"),
        (CHANNEL, "/xfwm4/custom/<Super>Up", "maximize_window_key", "Maximize window"),
        (CHANNEL, "/xfwm4/custom/<Super>d", "show_desktop_key", "Show desktop"),
        (CHANNEL, "/xfwm4/custom/<Super><Control>Left", "prev_workspace_key", "Previous desktop"),
        (CHANNEL, "/xfwm4/custom/<Super><Control>Right", "next_workspace_key", "Next desktop"),
    ])
    return specs


class XfconfClient:
    def __init__(self, binary: str | None = None):
        self.binary = binary or shutil.which("xfconf-query") or "xfconf-query"

    def get(self, channel: str, prop: str) -> str | None:
        result = subprocess.run(
            [self.binary, "--channel", channel, "--property", prop],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        return result.stdout.rstrip("\n")

    def set(self, channel: str, prop: str, value: str) -> None:
        current = self.get(channel, prop)
        command = [
            self.binary,
            "--channel", channel,
            "--property", prop,
        ]
        if current is None:
            command.extend(["--create", "--type", "string"])
        command.extend(["--set", value])
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"Could not set Xfconf {prop}: {detail}")

    def reset(self, channel: str, prop: str) -> None:
        result = subprocess.run(
            [self.binary, "--channel", channel, "--property", prop, "--reset"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"Could not reset Xfconf {prop}: {detail}")


def _read_state(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("version") == 1 and isinstance(value.get("entries"), list):
            return value
    except (OSError, ValueError, AttributeError):
        pass
    return {"version": 1, "entries": []}


def _write_state(path: Path, payload: dict) -> None:
    parent = path.parent
    if parent.is_symlink() or path.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link state path: {path}")
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(parent, 0o700)
    fd, temporary_name = tempfile.mkstemp(prefix=".shortcuts-", dir=str(parent))
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def apply_shortcuts(
    client,
    path: Path,
    home: Path | None = None,
    which=shutil.which,
) -> dict[str, int]:
    if path.exists() and path.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link shortcut manifest: {path}")
    payload = _read_state(path)
    entries = {
        (item.get("channel"), item.get("property")): item
        for item in payload["entries"]
        if isinstance(item, dict)
    }
    applied = conflicts = unchanged = 0

    for channel, prop, target, label in binding_specs(home=home, which=which):
        key = (channel, prop)
        previous = entries.get(key)
        current = client.get(channel, prop)

        if previous is not None:
            original = previous.get("before")
            owned_value = previous.get("applied")
            if current == owned_value or current == original:
                client.set(channel, prop, target)
                previous.update({"applied": target, "label": label, "restored": False})
                applied += 1
            else:
                conflicts += 1
            continue

        if current is None:
            client.set(channel, prop, target)
            entries[key] = {
                "channel": channel,
                "property": prop,
                "before": None,
                "applied": target,
                "label": label,
                "restored": False,
            }
            applied += 1
        elif current == target:
            unchanged += 1
        else:
            conflicts += 1

    payload["entries"] = list(entries.values())
    if payload["entries"]:
        _write_state(path, payload)
    return {"applied": applied, "conflicts": conflicts, "unchanged": unchanged}


def restore_shortcuts(client, path: Path) -> dict[str, int]:
    if not path.exists():
        return {"restored": 0, "conflicts": 0}
    if path.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link shortcut manifest: {path}")

    payload = _read_state(path)
    restored = conflicts = 0
    remaining = []
    for entry in payload["entries"]:
        if not isinstance(entry, dict):
            conflicts += 1
            remaining.append(entry)
            continue
        if entry.get("restored"):
            continue

        channel = entry["channel"]
        prop = entry["property"]
        before = entry.get("before")
        applied = entry.get("applied")
        current = client.get(channel, prop)

        if current == before:
            entry["restored"] = True
            continue
        if current != applied:
            conflicts += 1
            remaining.append(entry)
            continue

        if before is None:
            client.reset(channel, prop)
        else:
            client.set(channel, prop, before)
        entry["restored"] = True
        restored += 1

    if remaining:
        payload["entries"] = remaining
        _write_state(path, payload)
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        try:
            path.parent.rmdir()
        except OSError:
            pass
    return {"restored": restored, "conflicts": conflicts}


def status_shortcuts(client, path: Path) -> dict[str, int]:
    payload = _read_state(path)
    owned = active = conflicts = 0
    for entry in payload["entries"]:
        if not isinstance(entry, dict) or entry.get("restored"):
            continue
        owned += 1
        current = client.get(entry["channel"], entry["property"])
        if current == entry.get("applied"):
            active += 1
        else:
            conflicts += 1
    return {"owned": owned, "active": active, "conflicts": conflicts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reversible FLASH Windows-key shortcuts for Xfce.")
    parser.add_argument("action", choices=("apply", "status", "restore"), nargs="?", default="status")
    args = parser.parse_args(argv)
    if shutil.which("xfconf-query") is None:
        print("xfconf-query is unavailable; this command only supports Xfce.", file=sys.stderr)
        return 2

    client = XfconfClient()
    path = state_path()
    try:
        if args.action == "apply":
            result = apply_shortcuts(client, path)
            print(
                "FLASH Windows shortcuts: "
                f"{result['applied']} applied, {result['unchanged']} already correct, "
                f"{result['conflicts']} user conflicts preserved."
            )
        elif args.action == "restore":
            result = restore_shortcuts(client, path)
            print(
                f"FLASH Windows shortcuts: {result['restored']} restored, "
                f"{result['conflicts']} user changes preserved."
            )
        else:
            result = status_shortcuts(client, path)
            print(
                f"FLASH Windows shortcuts: {result['active']}/{result['owned']} active; "
                f"{result['conflicts']} changed by user."
            )
    except (OSError, RuntimeError) as exc:
        print(f"FLASH Windows shortcuts failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
