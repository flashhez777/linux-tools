#!/usr/bin/env python3
"""Persist per-controller FLASH kernel input profiles into the driver's sysfs ABI."""

# FLASH_GFN_CONTROLLER_PROFILE_MANAGER

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

CONFIG_PATH = Path("/etc/flash-geforce-now-controller-bridge/profiles.json")
SYSFS_INPUT_ROOT = Path("/sys/class/input")
DEVICE_NAME = "FLASH GeForce NOW Kernel Gamepad"
VERSION = 1
STOP = False


def deadzone_percent(value: Any) -> int:
    """Normalize JSON fractions (0.12) and integer percentages (12) to 0..25."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Deadzone must be a number from 0 to 25 percent.")
    number = float(value)
    # Float JSON values in 0.00..1.00 are fractions (0.12 = 12%).
    # Integers are already percentages (12 = 12%). This preserves the
    # established 25% maximum: 0.30 and 0.90 are rejected, not reinterpreted.
    if isinstance(value, float) and 0.0 <= number <= 1.0:
        number *= 100.0
    if not 0.0 <= number <= 25.0:
        raise ValueError("Deadzone must be between 0 and 25 percent.")
    return int(round(number))


def load_config(path: str | Path = CONFIG_PATH) -> dict[str, Any]:
    config_path = Path(path)
    if config_path.is_symlink():
        raise ValueError(f"Refusing a symbolic-link profile file: {config_path}")
    if not config_path.exists():
        return {"version": VERSION, "controllers": {}}
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("version") != VERSION:
        raise ValueError(f"Profile file must be a JSON object with version {VERSION}.")
    controllers = raw.get("controllers", {})
    if not isinstance(controllers, dict):
        raise ValueError("'controllers' must be a JSON object.")
    clean: dict[str, Any] = {}
    for profile_id, entry in controllers.items():
        if not isinstance(profile_id, str) or len(profile_id) != 16 or any(c not in "0123456789abcdef" for c in profile_id):
            raise ValueError(f"Invalid controller profile ID: {profile_id!r}.")
        if not isinstance(entry, dict):
            raise ValueError(f"Controller profile {profile_id} must be an object.")
        unknown = set(entry) - {"button_map", "axis_map", "deadzone", "invert_axes"}
        if unknown:
            raise ValueError(f"Controller profile {profile_id} contains unsupported fields: {sorted(unknown)}.")
        button_map = entry.get("button_map", {})
        axis_map = entry.get("axis_map", {})
        invert_axes = entry.get("invert_axes", [])
        if not isinstance(button_map, dict) or not isinstance(axis_map, dict) or not isinstance(invert_axes, list):
            raise ValueError(f"Controller profile {profile_id} has invalid map/list fields.")
        for source, target in list(button_map.items()) + list(axis_map.items()):
            if not str(source).isdigit() or not str(target).isdigit():
                raise ValueError(f"Controller profile {profile_id} mappings must use decimal Linux event codes.")
        if len({int(value) for value in button_map.values()}) != len(button_map):
            raise ValueError(f"Controller profile {profile_id} button_map targets must be unique.")
        if len({int(value) for value in axis_map.values()}) != len(axis_map):
            raise ValueError(f"Controller profile {profile_id} axis_map targets must be unique.")
        if any(not str(code).isdigit() for code in invert_axes):
            raise ValueError(f"Controller profile {profile_id} invert_axes must contain decimal event codes.")
        try:
            deadzone = deadzone_percent(entry.get("deadzone", 0.04))
        except ValueError as exc:
            raise ValueError(f"Controller profile {profile_id} deadzone must be between 0 and 25 percent.") from exc
        clean[profile_id] = {
            "button_map": {str(k): int(v) for k, v in button_map.items()},
            "axis_map": {str(k): int(v) for k, v in axis_map.items()},
            "deadzone": int(deadzone),
            "invert_axes": sorted({int(code) for code in invert_axes}),
        }
    return {"version": VERSION, "controllers": clean}


def profile_digest(profile: dict[str, Any] | None) -> str:
    payload = json.dumps(profile or {}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def read_attribute(device_dir: Path, name: str) -> str:
    attribute = device_dir / name
    if not attribute.is_file() or attribute.is_symlink():
        raise OSError(f"Kernel input attribute is unavailable or unsafe: {attribute}")
    return attribute.read_text(encoding="ascii").strip()


def write_attribute(device_dir: Path, name: str, value: str) -> None:
    attribute = device_dir / name
    if not attribute.is_file() or attribute.is_symlink():
        raise OSError(f"Kernel input attribute is unavailable or unsafe: {attribute}")
    attribute.write_text(value + "\n", encoding="ascii")


def list_kernel_gamepads(root: str | Path = SYSFS_INPUT_ROOT) -> list[dict[str, str]]:
    root_path = Path(root)
    found: list[dict[str, str]] = []
    if not root_path.is_dir():
        return found
    for entry in sorted(root_path.glob("input*")):
        try:
            resolved = entry.resolve(strict=True)
            name = (resolved / "name").read_text(encoding="utf-8").strip()
            if name != DEVICE_NAME:
                continue
            profile_id = (resolved / "flash_profile_id").read_text(encoding="ascii").strip()
            profile = (resolved / "flash_profile").read_text(encoding="ascii").strip()
            found.append({
                "sysfs": str(resolved),
                "name": name,
                "profile_id": profile_id,
                "profile": profile,
            })
        except (OSError, UnicodeError):
            continue
    return found


def apply_profiles(
    config: dict[str, Any],
    *,
    root: str | Path = SYSFS_INPUT_ROOT,
    applied: dict[str, str] | None = None,
) -> list[str]:
    cache = applied if applied is not None else {}
    messages: list[str] = []
    controllers = config["controllers"]
    devices = list_kernel_gamepads(root)
    live_paths = {str(Path(device["sysfs"])) for device in devices}
    for stale_path in set(cache) - live_paths:
        cache.pop(stale_path, None)

    names = ("flash_deadzone", "flash_button_map", "flash_axis_map", "flash_invert_axes")
    for device in devices:
        directory = Path(device["sysfs"])
        profile_id = device["profile_id"]
        profile = controllers.get(profile_id)
        digest = profile_digest(profile)
        if profile is None:
            # Reset a removed override to the automatic family default.
            default_deadzone = 3 if device["profile"] in {
                "xbox360", "dualshock4", "dualsense", "dualsense-edge"
            } else 4
            profile = {
                "button_map": {},
                "axis_map": {},
                "deadzone": default_deadzone,
                "invert_axes": [],
            }

        expected = {
            "flash_deadzone": str(deadzone_percent(profile["deadzone"])),
            "flash_button_map": ",".join(
                f"{source}:{target}" for source, target in sorted(profile["button_map"].items(), key=lambda item: int(item[0]))
            ),
            "flash_axis_map": ",".join(
                f"{source}:{target}" for source, target in sorted(profile["axis_map"].items(), key=lambda item: int(item[0]))
            ),
            "flash_invert_axes": ",".join(str(code) for code in profile["invert_axes"]),
        }
        cache_key = str(directory)
        try:
            actual = {name: read_attribute(directory, name) for name in names}
            if cache.get(cache_key) == digest and actual == expected:
                continue

            # Pre-read the complete current state so a rejected sysfs write can
            # roll back every attribute already written in this transaction.
            written: list[str] = []
            for name in names:
                if actual[name] == expected[name]:
                    continue
                try:
                    write_attribute(directory, name, expected[name])
                except OSError:
                    for old_name in reversed(written):
                        try:
                            write_attribute(directory, old_name, actual[old_name])
                        except OSError:
                            pass
                    raise
                written.append(name)
        except OSError as exc:
            messages.append(f"{profile_id}: profile not applied atomically: {exc}")
            cache.pop(cache_key, None)
            continue

        cache[cache_key] = digest
        messages.append(f"{profile_id}: applied saved {device['profile']} controller keybind/calibration profile.")
    return messages


def _stop(_signum: int, _frame: Any) -> None:
    global STOP
    STOP = True


def run_service(
    config_path: str | Path = CONFIG_PATH,
    *,
    root: str | Path = SYSFS_INPUT_ROOT,
    interval: float = 0.5,
) -> None:
    if os.geteuid() != 0:
        raise RuntimeError("The kernel controller profile service must run as root.")
    if not 0.1 <= interval <= 5.0:
        raise ValueError("Profile scan interval must be between 0.1 and 5 seconds.")
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    applied: dict[str, str] = {}
    last_config_mtime: int | None = None
    config: dict[str, Any] = {"version": VERSION, "controllers": {}}
    while not STOP:
        try:
            mtime = Path(config_path).stat().st_mtime_ns if Path(config_path).exists() else 0
            if mtime != last_config_mtime:
                config = load_config(config_path)
                last_config_mtime = mtime
                applied.clear()
            for message in apply_profiles(config, root=root, applied=applied):
                print(f"[FLASH][INPUT] {message}", flush=True)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"[FLASH][INPUT][WARN] {exc}", file=sys.stderr, flush=True)
        time.sleep(interval)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply saved per-controller profiles to FLASH's kernel input devices.")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--list", action="store_true", help="list FLASH kernel gamepads and their profile IDs")
    actions.add_argument("--validate", action="store_true", help="validate the configured JSON profiles without writing to sysfs")
    actions.add_argument("--once", action="store_true", help="apply saved profiles once")
    actions.add_argument("--service", action="store_true", help="watch for hot-plugged kernel gamepads and apply saved profiles")
    parser.add_argument("--config", default=str(CONFIG_PATH))
    parser.add_argument("--sysfs-root", default=str(SYSFS_INPUT_ROOT))
    args = parser.parse_args(argv)
    try:
        if args.validate:
            config = load_config(args.config)
            print(f"Validated {len(config['controllers'])} controller profile(s).")
        elif args.list:
            print(json.dumps(list_kernel_gamepads(args.sysfs_root), indent=2))
        elif args.once:
            config = load_config(args.config)
            for message in apply_profiles(config, root=args.sysfs_root):
                print(message)
        else:
            run_service(args.config, root=args.sysfs_root)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"[FLASH][INPUT][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
