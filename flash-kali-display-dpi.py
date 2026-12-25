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


def write_managed_file(path: Path, marker: str, content: str, mode: int = 0o644) -> tuple[bool, str]:
    """Atomically write a FLASH-owned file; preserve symlinks and unowned files."""
    if path.is_symlink() or path.parent.is_symlink():
        return False, f"Refused to write through a symbolic link: {path}"
    if path.exists():
        try:
            current = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return False, f"Could not inspect existing file; preserved: {path}"
        if marker not in current:
            return False, f"Existing file is not FLASH-managed; preserved: {path}"
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(content)
                if not content.endswith("\n"):
                    handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, mode)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return True, f"Installed {path}."
    except OSError as exc:
        return False, f"Could not install {path}: {exc}"


def remove_managed_file(path: Path, marker: str) -> str:
    if path.is_symlink():
        return f"Preserved symbolic-link path: {path}"
    if not path.exists():
        return f"No managed file to remove: {path}"
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return f"Could not inspect file; preserved: {path}"
    if marker not in content:
        return f"Preserved file not owned by FLASH: {path}"
    try:
        path.unlink()
        return f"Removed FLASH-managed file: {path}"
    except OSError as exc:
        return f"Could not remove {path}: {exc}"


def desktop_exec_escape(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace(" ", "\\s")
    for character in ('"', "'", chr(96), "$"):
        escaped = escaped.replace(character, "\\" + character)
    return escaped


def install_autostart() -> list[str]:
    wrapper_content = (
        "#!/usr/bin/env bash\n"
        f"# {AUTOSTART_MARKER}\n"
        "set -Eeuo pipefail\n"
        f"exec {shlex.quote(sys.executable)} {shlex.quote(str(SCRIPT_PATH))} apply --quiet\n"
    )
    wrapper_ok, wrapper_message = write_managed_file(
        AUTOSTART_WRAPPER, AUTOSTART_MARKER, wrapper_content, 0o755
    )
    messages = [wrapper_message]
    if not wrapper_ok:
        return messages
    desktop_content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=FLASH Display DPI Override\n"
        "Comment=Disable HiDPI scaling and enforce 96 DPI after desktop login\n"
        f"Exec={desktop_exec_escape(str(AUTOSTART_WRAPPER))}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n"
        f"# {AUTOSTART_MARKER}\n"
    )
    _desktop_ok, desktop_message = write_managed_file(
        AUTOSTART_FILE, AUTOSTART_MARKER, desktop_content, 0o644
    )
    messages.append(desktop_message)
    return messages


def detect_session() -> str:
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "headless"


def xfconf_get(channel: str, property_name: str) -> str | None:
    if not shutil.which("xfconf-query"):
        return None
    result = run(["xfconf-query", "-c", channel, "-p", property_name])
    return result.stdout.strip() if result and result.returncode == 0 else None


def xfconf_set(channel: str, property_name: str, value: str, value_type: str) -> bool:
    if not shutil.which("xfconf-query"):
        return False
    if xfconf_get(channel, property_name) is not None:
        command = ["xfconf-query", "-c", channel, "-p", property_name, "--set", value]
    else:
        command = [
            "xfconf-query", "-c", channel, "-p", property_name,
            "--type", value_type, "--set", value, "--create",
        ]
    result = run(command)
    return result is not None and result.returncode == 0


def apply_xfconf(updates: dict[str, tuple[str, str]], state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for property_name, (wanted, value_type) in updates.items():
        current = xfconf_get("xsettings", property_name)
        token = f"xsettings|{property_name}"
        entry = state["xfconf"].setdefault(
            token, {"exists": current is not None, "value": current, "type": value_type}
        )
        if xfconf_set("xsettings", property_name, wanted, value_type):
            entry["applied"] = wanted
            messages.append(f"Applied Xfce xsettings:{property_name}={wanted}.")
            save_state(state)
        else:
            messages.append(f"Skipped unavailable Xfce property {property_name}.")
    return messages


def restore_xfconf(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("xfconf", {}).items():
        channel, property_name = token.split("|", 1)
        current = xfconf_get(channel, property_name)
        if current != entry.get("applied"):
            messages.append(f"Preserved Xfce property changed after FLASH: {property_name}.")
            continue
        if entry.get("exists", False):
            ok = xfconf_set(
                channel, property_name, str(entry.get("value", "")),
                str(entry.get("type", "string")),
            )
        else:
            result = run(["xfconf-query", "-c", channel, "-p", property_name, "--reset"])
            ok = result is not None and result.returncode == 0
        messages.append(
            f"Restored Xfce property {property_name}."
            if ok else f"Could not restore Xfce property {property_name}."
        )
    return messages


def gsettings_get(schema: str, key: str) -> str | None:
    if not shutil.which("gsettings"):
        return None
    schemas = run(["gsettings", "list-schemas"])
    if not schemas or schema not in schemas.stdout.splitlines():
        return None
    keys = run(["gsettings", "list-keys", schema])
    if not keys or key not in keys.stdout.splitlines():
        return None
    result = run(["gsettings", "get", schema, key])
    return result.stdout.strip() if result and result.returncode == 0 else None


def gsettings_set(schema: str, key: str, value: str, reset: bool = False) -> bool:
    if not shutil.which("gsettings"):
        return False
    command = ["gsettings", "reset", schema, key] if reset else [
        "gsettings", "set", schema, key, value
    ]
    result = run(command)
    return result is not None and result.returncode == 0


def gsettings_profile(dpi: int) -> dict[tuple[str, str], str]:
    dpi = validate_dpi(dpi)
    return {
        ("org.gnome.desktop.interface", "scaling-factor"): "1",
        ("org.gnome.desktop.interface", "text-scaling-factor"): "1.0",
        ("org.cinnamon.desktop.interface", "text-scaling-factor"): "1.0",
        ("org.mate.interface", "gtk-xft-dpi"): str(dpi * 1024),
    }


def apply_gsettings(updates: dict[tuple[str, str], str], state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for (schema, key), wanted in updates.items():
        current = gsettings_get(schema, key)
        if current is None:
            continue
        token = f"{schema}|{key}"
        entry = state["gsettings"].setdefault(token, {"exists": True, "value": current})
        if gsettings_set(schema, key, wanted):
            entry["applied"] = wanted
            messages.append(f"Applied GSettings {schema}:{key}={wanted}.")
            save_state(state)
        else:
            messages.append(f"Could not update GSettings {schema}:{key}.")
    return messages


def restore_gsettings(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("gsettings", {}).items():
        schema, key = token.split("|", 1)
        current = gsettings_get(schema, key)
        if current != entry.get("applied"):
            messages.append(f"Preserved GSettings value changed after FLASH: {schema}:{key}.")
            continue
        ok = gsettings_set(schema, key, str(entry.get("value", "")))
        messages.append(
            f"Restored GSettings {schema}:{key}."
            if ok else f"Could not restore GSettings {schema}:{key}."
        )
    return messages
