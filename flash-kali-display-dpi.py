#!/usr/bin/env python3
"""Persistent, reversible 96-DPI / 100% display scaling override for Kali Linux."""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.0.0"
INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"
DEFAULT_DPI = 96
MIN_DPI = 72
MAX_DPI = 240
MISSING = "__FLASH_KALI_DISPLAY_DPI_MISSING__"

HOME = Path.home()
CONFIG_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
STATE_ROOT = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state"))
STATE_DIR = STATE_ROOT / "flash-kali-display-dpi"
STATE_FILE = STATE_DIR / "state.json"
AUTOSTART_DIR = CONFIG_ROOT / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "flash-kali-display-dpi.desktop"
AUTOSTART_WRAPPER = HOME / ".local/bin/flash-kali-display-dpi-autostart"
ENVIRONMENT_FILE = CONFIG_ROOT / "environment.d/90-flash-kali-display-dpi.conf"
XRESOURCES_FILE = CONFIG_ROOT / "flash-kali-display-dpi/Xresources"
COMMAND_PATH = HOME / ".local/bin/flash-kali-display-dpi"
SCRIPT_PATH = Path(__file__).resolve()

STATE_MARKER = "FLASH_KALI_DISPLAY_DPI_STATE_V1"
AUTOSTART_MARKER = "FLASH_KALI_DISPLAY_DPI_AUTOSTART_V1"
ENV_MARKER = "FLASH_KALI_DISPLAY_DPI_ENVIRONMENT_V1"
XRESOURCES_MARKER = "FLASH_KALI_DISPLAY_DPI_XRESOURCES_V1"


def run(command: Sequence[str], timeout: float = 6.0, input_text: str | None = None) -> subprocess.CompletedProcess[str] | None:
    """Run a fixed argv without a shell; unavailable session tools are non-fatal."""
    try:
        return subprocess.run(list(command), capture_output=True, text=True, input=input_text, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def validate_dpi(value: int) -> int:
    if isinstance(value, bool) or not MIN_DPI <= int(value) <= MAX_DPI:
        raise ValueError(f"DPI must be an integer from {MIN_DPI} through {MAX_DPI}.")
    return int(value)


def xfconf_profile(dpi: int) -> dict[str, tuple[str, str]]:
    dpi = validate_dpi(dpi)
    return {
        "/Xft/DPI": (str(dpi), "int"),
        "/Gdk/WindowScalingFactor": ("1", "int"),
    }


def environment_profile(dpi: int) -> dict[str, str]:
    dpi = validate_dpi(dpi)
    return {
        "GDK_SCALE": "1",
        "GDK_DPI_SCALE": "1",
        "QT_AUTO_SCREEN_SCALE_FACTOR": "0",
        "QT_ENABLE_HIGHDPI_SCALING": "0",
        "QT_SCALE_FACTOR": "1",
        "QT_FONT_DPI": str(dpi),
        "ELM_SCALE": "1",
    }


def parse_xdpyinfo_dpi(output: str) -> int | None:
    match = re.search(r"^\s*resolution:\s*(\d+)x(\d+)\s+dots per inch\s*$", output, flags=re.MULTILINE | re.IGNORECASE)
    if not match:
        return None
    horizontal, vertical = int(match.group(1)), int(match.group(2))
    if horizontal == vertical and MIN_DPI <= horizontal <= MAX_DPI:
        return horizontal
    return None


def new_state(dpi: int = DEFAULT_DPI) -> dict[str, Any]:
    return {
        "marker": STATE_MARKER,
        "version": 1,
        "dpi": validate_dpi(dpi),
        "xfconf": {},
        "gsettings": {},
        "kconfig": {},
        "x11": {},
    }


def load_state() -> dict[str, Any]:
    if STATE_DIR.is_symlink() or STATE_FILE.is_symlink():
        raise RuntimeError("Refusing to follow a symbolic-link FLASH DPI state path.")
    if not STATE_FILE.exists():
        return new_state()
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Saved display DPI state is unreadable: {exc}") from exc
    if not isinstance(state, dict) or state.get("version") != 1 or state.get("marker") != STATE_MARKER:
        raise RuntimeError("Saved display DPI state has an unsupported format.")
    for group in ("xfconf", "gsettings", "kconfig", "x11"):
        if not isinstance(state.get(group), dict):
            state[group] = {}
    return state


def save_state(state: dict[str, Any]) -> None:
    if STATE_DIR.is_symlink() or STATE_FILE.is_symlink():
        raise RuntimeError("Refusing to follow a symbolic-link FLASH DPI state path.")
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".state-", dir=str(STATE_DIR))
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, STATE_FILE)
    finally:
        temporary.unlink(missing_ok=True)
