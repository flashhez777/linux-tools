#!/usr/bin/env python3
"""Read-only inventory of Linux hwmon fan and PWM capabilities.

The module discovers sensors exposed by motherboard, laptop, GPU and other
hwmon drivers. It never writes PWM, embedded-controller, MMIO or firmware data.
Fan-to-PWM associations are reported by channel index only; chip-specific
documentation is required before assuming a channel controls a particular fan.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any, Callable

HWMON_ROOT = Path("/sys/class/hwmon")


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def _read_int(path: Path) -> int | None:
    raw = _read(path)
    if not re.fullmatch(r"[+-]?\d+", raw):
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def collect_fans(hwmon_root: Path = HWMON_ROOT) -> list[dict[str, Any]]:
    """Read every valid fanN_input sensor and its same-index PWM metadata."""
    fans: list[dict[str, Any]] = []
    try:
        devices = sorted(
            (path for path in Path(hwmon_root).glob("hwmon*") if path.is_dir()),
            key=lambda path: path.name,
        )
    except OSError:
        return fans

    for device in devices:
        chip = _read(device / "name", device.name)
        for input_path in sorted(device.glob("fan*_input")):
            match = re.fullmatch(r"fan(\d+)_input", input_path.name)
            if not match:
                continue
            index = int(match.group(1))
            rpm = _read_int(input_path)
            if rpm is None:
                continue
            prefix = f"fan{index}"
            pwm_path = device / f"pwm{index}"
            pwm = _read_int(pwm_path) if pwm_path.is_file() else None
            pwm_enable_path = device / f"pwm{index}_enable"
            pwm_enable = _read_int(pwm_enable_path) if pwm_enable_path.is_file() else None
            fans.append({
                "hwmon": device.name,
                "hwmon_path": str(device),
                "chip": chip,
                "fan_index": index,
                "label": _read(device / f"{prefix}_label", f"Fan {index}"),
                "rpm": rpm,
                "minimum_rpm": _read_int(device / f"{prefix}_min"),
                "maximum_rpm": _read_int(device / f"{prefix}_max"),
                "target_rpm": _read_int(device / f"{prefix}_target"),
                "alarm": (_read_int(device / f"{prefix}_alarm") or 0) != 0,
                "fault": (_read_int(device / f"{prefix}_fault") or 0) != 0,
                "pwm": pwm,
                "pwm_enable": pwm_enable,
                "pwm_min": _read_int(device / f"pwm{index}_min"),
                "pwm_max": _read_int(device / f"pwm{index}_max"),
                "pwm_exposed": pwm_path.is_file(),
                "pwm_enable_exposed": pwm_enable_path.is_file(),
                "access_policy": "read-only; no PWM, EC or firmware writes are performed",
            })
    return fans


def collect_snapshot(
    hwmon_root: Path = HWMON_ROOT,
    *,
    which: Callable[[str], str | None] = shutil.which,
) -> dict[str, Any]:
    """Return all fan sensors and availability of standard Linux fancontrol tools."""
    readings = collect_fans(hwmon_root)
    return {
        "fans": readings,
        "fan_count": len(readings),
        "tools": {
            "pwmconfig": which("pwmconfig") or "",
            "fancontrol": which("fancontrol") or "",
        },
        "access_policy": "Read-only hwmon inventory. Fan PWM control is delegated to the standard fancontrol stack after chip-specific validation.",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(collect_snapshot(), indent=2))
