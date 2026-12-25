#!/usr/bin/env python3
# FLASH_GFN_GAMEPAD_PROFILES_V1
"""Persist and apply per-controller FLASH kernel gamepad profiles."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Mapping

PROFILE_CONFIG = Path("/etc/flash-geforce-now-gamepad/profiles.json")
PROFILE_VERSION = 1

# Linux input-event-codes.h values accepted by this module's virtual device.
VALID_BUTTONS = {
    304, 305, 307, 308,             # south, east, north, west
    310, 311, 312, 313,             # shoulders and analog-trigger digital clicks
    314, 315, 316, 317, 318,        # select, start, mode, stick clicks
    544, 545, 546, 547,             # D-pad up, down, left, right
}


@dataclass(frozen=True)
class ApplyResult:
    applied: int
    skipped: int
    details: tuple[str, ...]


def format_button_map(button_map: Mapping[str, int]) -> str:
    if not button_map:
        return "default"
    pairs = sorted((int(source), int(target)) for source, target in button_map.items())
    return " ".join(f"{source}:{target}" for source, target in pairs)


def validate_config(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or raw.get("version") != PROFILE_VERSION:
        raise ValueError(f"Controller profile config must be an object with version {PROFILE_VERSION}.")
    controllers = raw.get("controllers")
    if not isinstance(controllers, dict):
        raise ValueError("Controller profiles must be stored in a 'controllers' object.")

    clean: dict[str, Any] = {"version": PROFILE_VERSION, "controllers": {}}
    for identity, profile in controllers.items():
        identity = str(identity)
        if not re.fullmatch(r"[a-fA-F0-9]{16}", identity):
            raise ValueError(f"Invalid controller profile ID: {identity!r}. A 16-character hexadecimal profile ID is required.")
        if not isinstance(profile, dict):
            raise ValueError(f"Controller profile {identity} must be an object.")
        unknown = set(profile) - {"deadzone", "invert_axes", "button_map"}
        if unknown:
            raise ValueError(
                f"Controller profile {identity} contains unsupported fields: {', '.join(sorted(unknown))}."
            )

        entry: dict[str, Any] = {}
        if "deadzone" in profile:
            value = profile["deadzone"]
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 8192:
                raise ValueError(f"Controller profile {identity} deadzone must be an integer from 0 to 8192.")
            entry["deadzone"] = value

        if "invert_axes" in profile:
            value = profile["invert_axes"]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value & ~0x0F:
                raise ValueError(f"Controller profile {identity} invert_axes must be a bitmask from 0 to 15.")
            entry["invert_axes"] = value

        button_map = profile.get("button_map", {})
        if not isinstance(button_map, dict):
            raise ValueError(f"Controller profile {identity} button_map must be an object.")
        normalized: dict[str, int] = {}
        used_targets: set[int] = set()
        for source_text, target_value in button_map.items():
            try:
                source = int(source_text, 10)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Controller profile {identity} has an invalid source button code {source_text!r}.") from exc
            if isinstance(target_value, bool) or not isinstance(target_value, int):
                raise ValueError(f"Controller profile {identity} has a non-integer target button for {source}.")
            target = target_value
            if source not in VALID_BUTTONS or target not in VALID_BUTTONS:
                raise ValueError(
                    f"Controller profile {identity} button mapping {source}:{target} is not a supported gamepad button."
                )
            if target in used_targets:
                raise ValueError(
                    f"Controller profile {identity} maps multiple buttons to {target}; duplicate output buttons are rejected."
                )
            normalized[str(source)] = target
            used_targets.add(target)
        entry["button_map"] = normalized
        clean["controllers"][identity.lower()] = entry

    return clean


def load_config(path: str | Path = PROFILE_CONFIG) -> dict[str, Any]:
    config_path = Path(path)
    if config_path.is_symlink():
        raise ValueError(f"Refusing a symbolic link controller profile config: {config_path}")
    if not config_path.exists():
        return {"version": PROFILE_VERSION, "controllers": {}}
    if not config_path.is_file():
        raise ValueError(f"Controller profile config is not a regular file: {config_path}")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read controller profile config {config_path}: {exc}") from exc
    return validate_config(raw)


def _read_profile_id(sysfs_device: Path) -> str:
    if sysfs_device.is_symlink() or not sysfs_device.is_dir():
        raise ValueError(f"Refusing non-directory or symbolic link sysfs device path: {sysfs_device}")
    profile_group = sysfs_device / "flash_gfn"
    if profile_group.is_symlink() or not profile_group.is_dir():
        raise ValueError(f"Kernel gamepad profile group is missing or unsafe: {profile_group}")
    id_path = profile_group / "profile_id"
    if id_path.is_symlink() or not id_path.is_file():
        raise ValueError(f"Kernel gamepad profile_id attribute is missing or unsafe: {id_path}")
    identity = id_path.read_text(encoding="ascii").strip().lower()
    if not re.fullmatch(r"[a-f0-9]{16}", identity):
        raise ValueError(f"Kernel returned an invalid controller profile ID at {id_path}.")
    return identity


def apply_device_profile(
    sysfs_device: str | Path,
    *,
    config_path: str | Path = PROFILE_CONFIG,
) -> bool:
    """Apply one saved profile to one kernel input device directory."""
    device_dir = Path(sysfs_device)
    if device_dir.is_symlink() or not device_dir.is_dir():
        raise ValueError(f"Refusing unsafe input device directory: {device_dir}")
    identity = _read_profile_id(device_dir)
    config = load_config(config_path)
    profile = config["controllers"].get(identity)
    if profile is None:
        return False

    profile_group = device_dir / "flash_gfn"
    # Validate/apply the button map first: the kernel checks source codes
    # against this physical pad's capabilities. If a map targets a button that
    # the device does not expose, no other setting from the profile is changed.
    writes = (
        ("button_map", format_button_map(profile.get("button_map", {}))),
        ("deadzone", str(profile.get("deadzone", 1966))),
        ("invert_axes", str(profile.get("invert_axes", 0))),
    )
    for name, value in writes:
        target = profile_group / name
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"Kernel gamepad sysfs control is missing or unsafe: {target}")
        target.write_text(value, encoding="ascii")
    return True


def apply_all_profiles(
    *,
    config_path: str | Path = PROFILE_CONFIG,
    sysfs_root: str | Path = "/sys/class/input",
) -> ApplyResult:
    config = load_config(config_path)
    root = Path(sysfs_root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Input sysfs root is missing or unsafe: {root}")

    applied = 0
    skipped = 0
    details: list[str] = []
    for entry in sorted(root.glob("input*")):
        try:
            # /sys/class/input/inputN is normally a class symlink. Resolve it
            # once, then validate the real device directory and flash_gfn group.
            resolved = entry.resolve(strict=True)
            if not resolved.is_dir():
                continue
            if not (resolved / "flash_gfn").is_dir():
                continue
            if apply_device_profile(resolved, config_path=config_path):
                applied += 1
                details.append(f"{entry.name}: applied saved profile")
            else:
                skipped += 1
        except (OSError, ValueError) as exc:
            skipped += 1
            details.append(f"{entry.name}: skipped ({exc})")
    return ApplyResult(applied, skipped, tuple(details))


def _ensure_root() -> None:
    if os.geteuid() != 0:
        raise PermissionError("Applying kernel gamepad profiles requires root; run through udev or sudo.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply saved profiles to FLASH kernel gamepad devices.")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--apply-all", action="store_true", help="apply saved profiles to every connected FLASH gamepad")
    actions.add_argument("--apply-device", metavar="SYSFS_DEVICE", help="apply the matching profile to one inputN sysfs directory")
    actions.add_argument("--validate", action="store_true", help="validate the profile file without writing sysfs")
    parser.add_argument("--config", default=str(PROFILE_CONFIG), help="root-owned controller profile JSON")
    parser.add_argument("--sysfs-root", default="/sys/class/input", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.validate:
            config = load_config(args.config)
            print(f"Validated {len(config['controllers'])} controller profile(s) from {args.config}.")
            return 0
        _ensure_root()
        if args.apply_device:
            applied = apply_device_profile(args.apply_device, config_path=args.config)
            print("Applied saved FLASH gamepad profile." if applied else "No saved profile for this controller.")
        else:
            result = apply_all_profiles(config_path=args.config, sysfs_root=args.sysfs_root)
            print(f"Applied {result.applied} controller profile(s); skipped {result.skipped} controller(s).")
            for line in result.details:
                print(line)
    except (OSError, PermissionError, ValueError) as exc:
        print(f"[FLASH][GAMEPAD-PROFILES][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
