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
        "kscreen": {},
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
    for group in ("xfconf", "gsettings", "kconfig", "kscreen", "x11"):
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


def install_autostart(dpi: int = DEFAULT_DPI) -> list[str]:
    wrapper_content = (
        "#!/usr/bin/env bash\n"
        f"# {AUTOSTART_MARKER}\n"
        "set -Eeuo pipefail\n"
        f"exec {shlex.quote(sys.executable)} {shlex.quote(str(SCRIPT_PATH))} apply --dpi {validate_dpi(dpi)} --quiet\n"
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
        f"Comment=Disable HiDPI scaling and enforce {validate_dpi(dpi)} DPI after desktop login\n"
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
        ("org.cinnamon.desktop.interface", "scaling-factor"): "1",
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


def kde_tools() -> tuple[str | None, str | None]:
    for version in ("6", "5"):
        reader = shutil.which(f"kreadconfig{version}")
        writer = shutil.which(f"kwriteconfig{version}")
        if reader and writer:
            return reader, writer
    return None, None


def kconfig_get(group: str, key: str) -> str | None:
    reader, _writer = kde_tools()
    if not reader:
        return None
    result = run([
        reader, "--file", "kdeglobals", "--group", group,
        "--key", key, "--default", MISSING,
    ])
    if not result or result.returncode != 0:
        return None
    value = result.stdout.strip()
    return None if value == MISSING else value


def kconfig_set(group: str, key: str, value: str | None) -> bool:
    _reader, writer = kde_tools()
    if not writer:
        return False
    command = [writer, "--file", "kdeglobals", "--group", group, "--key", key]
    command.append("--delete" if value is None else value)
    result = run(command)
    return result is not None and result.returncode == 0


def apply_kconfig(dpi: int, state: dict[str, Any]) -> list[str]:
    if not kde_tools()[1]:
        return []
    updates = {("Xft", "DPI"): str(validate_dpi(dpi))}
    messages: list[str] = []
    for (group, key), wanted in updates.items():
        current = kconfig_get(group, key)
        token = f"{group}|{key}"
        entry = state["kconfig"].setdefault(
            token, {"exists": current is not None, "value": current}
        )
        if kconfig_set(group, key, wanted):
            entry["applied"] = wanted
            messages.append(f"Applied KDE {group}:{key}={wanted}.")
            save_state(state)
        else:
            messages.append(f"Could not update KDE {group}:{key}.")
    return messages


def restore_kconfig(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("kconfig", {}).items():
        group, key = token.split("|", 1)
        current = kconfig_get(group, key)
        if current != entry.get("applied"):
            messages.append(f"Preserved KDE setting changed after FLASH: {group}:{key}.")
            continue
        original = str(entry.get("value", "")) if entry.get("exists", False) else None
        ok = kconfig_set(group, key, original)
        messages.append(
            f"Restored KDE {group}:{key}."
            if ok else f"Could not restore KDE {group}:{key}."
        )
    return messages



def kscreen_outputs() -> list[dict[str, Any]]:
    """Read connected KDE outputs from kscreen-doctor's documented JSON output."""
    session_name = f"{os.environ.get('XDG_CURRENT_DESKTOP', '')} {os.environ.get('DESKTOP_SESSION', '')}".lower()
    if "kde" not in session_name and "plasma" not in session_name:
        return []
    executable = shutil.which("kscreen-doctor")
    if not executable:
        return []
    result = run([executable, "--json"], timeout=8)
    if not result or result.returncode != 0:
        return []
    try:
        payload = json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError):
        return []
    outputs = payload.get("outputs", []) if isinstance(payload, dict) else []
    if not isinstance(outputs, list):
        return []
    valid: list[dict[str, Any]] = []
    for output in outputs:
        if not isinstance(output, dict):
            continue
        name = str(output.get("name", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", name):
            continue
        if output.get("connected", True) is False or output.get("enabled", True) is False:
            continue
        try:
            scale = float(output.get("scale", 1.0))
        except (TypeError, ValueError):
            continue
        if 0.25 <= scale <= 4.0:
            valid.append({"name": name, "scale": scale})
    return valid


def apply_kscreen(state: dict[str, Any]) -> list[str]:
    session_name = f"{os.environ.get('XDG_CURRENT_DESKTOP', '')} {os.environ.get('DESKTOP_SESSION', '')}".lower()
    if "kde" not in session_name and "plasma" not in session_name:
        return []
    executable = shutil.which("kscreen-doctor")
    if not executable:
        return []
    outputs = kscreen_outputs()
    if not outputs:
        return ["KDE display scaling was not changed; kscreen-doctor returned no connected outputs."]
    messages: list[str] = []
    for output in outputs:
        name, current = output["name"], float(output["scale"])
        entry = state["kscreen"].setdefault(
            name, {"original": current, "applied": 1.0}
        )
        entry["applied"] = 1.0
        if abs(current - 1.0) <= 0.001:
            messages.append(f"KDE output {name} is already at 100% scaling.")
            save_state(state)
            continue
        changed = run([executable, f"output.{name}.scale.1"], timeout=8)
        if changed and changed.returncode == 0:
            messages.append(f"Set KDE output {name} to 100% scaling.")
            save_state(state)
        else:
            messages.append(f"Could not set KDE output {name} to 100% scaling.")
    return messages


def restore_kscreen(state: dict[str, Any]) -> list[str]:
    entries = state.get("kscreen", {})
    if not entries:
        return []
    executable = shutil.which("kscreen-doctor")
    if not executable:
        return ["KScreen restore skipped; kscreen-doctor is unavailable."]
    current_outputs = {item["name"]: float(item["scale"]) for item in kscreen_outputs()}
    messages: list[str] = []
    for name, entry in entries.items():
        current = current_outputs.get(name)
        applied = float(entry.get("applied", 1.0))
        if current is None:
            messages.append(f"Preserved KDE output {name}; it is not currently connected.")
            continue
        if abs(current - applied) > 0.001:
            messages.append(f"Preserved KDE output {name}; its scale changed after FLASH.")
            continue
        original = float(entry.get("original", 1.0))
        result = run([executable, f"output.{name}.scale.{original:g}"], timeout=8)
        messages.append(
            f"Restored KDE output {name} to {original:g}x scaling."
            if result and result.returncode == 0
            else f"Could not restore KDE output {name} scaling."
        )
    return messages


def resource_value(output: str, resource: str) -> str | None:
    pattern = re.compile(rf"^\s*{re.escape(resource)}\s*:\s*(.*?)\s*$", re.MULTILINE)
    match = pattern.search(output)
    return match.group(1) if match else None


def apply_x11(dpi: int, state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    if not os.environ.get("DISPLAY"):
        return ["No X11 display detected; skipped xrandr/xrdb for this session."]
    if shutil.which("xdpyinfo"):
        current = run(["xdpyinfo"], timeout=4)
        if current and current.returncode == 0:
            original = parse_xdpyinfo_dpi(current.stdout)
            state["x11"].setdefault("original_dpi", original)
    if shutil.which("xrdb"):
        current_resources = run(["xrdb", "-query"], timeout=4)
        if current_resources and current_resources.returncode == 0:
            state["x11"].setdefault(
                "original_xft_dpi", resource_value(current_resources.stdout, "Xft.dpi")
            )
        if XRESOURCES_FILE.is_symlink():
            messages.append(f"Refused Xresources symlink: {XRESOURCES_FILE}")
        else:
            result = run(["xrdb", "-merge", str(XRESOURCES_FILE)], timeout=4)
            if result and result.returncode == 0:
                messages.append(f"Loaded Xft.dpi={dpi} into the current X11 resource database.")
            else:
                messages.append("Could not load Xft.dpi into the current X11 resource database.")
    if not os.environ.get("WAYLAND_DISPLAY") and shutil.which("xrandr"):
        result = run(["xrandr", "--dpi", str(dpi)], timeout=4)
        if result and result.returncode == 0:
            messages.append(f"Applied X11 server DPI {dpi}; display mode was not changed.")
        else:
            messages.append("xrandr could not set the session DPI; native desktop settings remain configured.")
    elif os.environ.get("WAYLAND_DISPLAY"):
        messages.append("Wayland session detected; skipped xrandr and applied supported toolkit/desktop settings.")
    return messages


def apply_dpi(dpi: int = DEFAULT_DPI, quiet: bool = False) -> int:
    if os.geteuid() == 0:
        print("Run as the logged-in desktop user, not with sudo.", file=sys.stderr)
        return 2
    try:
        dpi = validate_dpi(dpi)
        state = load_state()
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    state["dpi"] = dpi
    messages: list[str] = []

    env_lines = [f"# {ENV_MARKER}"]
    env_lines.extend(f"{key}={value}" for key, value in environment_profile(dpi).items())
    _ok, message = write_managed_file(
        ENVIRONMENT_FILE, ENV_MARKER, "\n".join(env_lines), 0o644
    )
    messages.append(message)

    xresources = f"! {XRESOURCES_MARKER}\nXft.dpi: {dpi}\n"
    _ok, message = write_managed_file(
        XRESOURCES_FILE, XRESOURCES_MARKER, xresources, 0o600
    )
    messages.append(message)

    messages.extend(apply_xfconf(xfconf_profile(dpi), state))
    messages.extend(apply_gsettings(gsettings_profile(dpi), state))
    messages.extend(apply_kconfig(dpi, state))
    messages.extend(apply_kscreen(state))
    session = detect_session()
    if session in ("x11", "wayland") and os.environ.get("DISPLAY"):
        messages.extend(apply_x11(dpi, state))
    else:
        messages.append(f"Session is {session}; X11-specific DPI application was skipped.")

    try:
        save_state(state)
    except (OSError, RuntimeError) as exc:
        print(f"Could not save display DPI state: {exc}", file=sys.stderr)
        return 1
    if not quiet:
        for message in messages:
            print(message)
        print(f"FLASH display override active: {dpi} DPI, 100% scaling, HiDPI auto-scaling disabled.")
        print("The 4K display mode and refresh rate were left unchanged.")
    return 0


def install(dpi: int = DEFAULT_DPI) -> int:
    if os.geteuid() == 0:
        print("Run the installer as the logged-in desktop user, not with sudo.", file=sys.stderr)
        return 2
    try:
        dpi = validate_dpi(dpi)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    messages = install_autostart(dpi)
    result = apply_dpi(dpi, quiet=True)
    for message in messages:
        print(message)
    if result != 0:
        return result
    print(f"Persistent FLASH display override installed: {dpi} DPI / 100% / HiDPI off.")
    print("The override reapplies at each graphical login. Log out and back in for toolkit environment changes.")
    return 0


def restore_x11(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    if not os.environ.get("DISPLAY"):
        return ["No X11 display detected; session DPI will be restored on the next graphical session."]
    original_dpi = state.get("x11", {}).get("original_dpi")
    if (
        original_dpi is not None
        and not os.environ.get("WAYLAND_DISPLAY")
        and shutil.which("xrandr")
    ):
        result = run(["xrandr", "--dpi", str(original_dpi)], timeout=4)
        messages.append(
            f"Restored original X11 DPI {original_dpi}."
            if result and result.returncode == 0 else "Could not restore original X11 DPI."
        )
    if shutil.which("xrdb"):
        current = run(["xrdb", "-query"], timeout=4)
        if current and current.returncode == 0:
            original = state.get("x11", {}).get("original_xft_dpi")
            if original is not None:
                result = run(["xrdb", "-merge"], input_text=f"Xft.dpi: {original}\n", timeout=4)
            else:
                preserved = [
                    line for line in current.stdout.splitlines()
                    if not re.match(r"^\s*Xft\.dpi\s*:", line)
                ]
                payload = "\n".join(preserved) + ("\n" if preserved else "")
                result = run(["xrdb", "-load"], input_text=payload, timeout=4)
            messages.append(
                "Restored the original Xft.dpi X resource."
                if result and result.returncode == 0 else "Could not restore the original Xft.dpi X resource."
            )
    return messages


def restore() -> int:
    if os.geteuid() == 0:
        print("Run restore as the logged-in desktop user, not with sudo.", file=sys.stderr)
        return 2
    try:
        state = load_state()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    messages: list[str] = []
    messages.extend(restore_xfconf(state))
    messages.extend(restore_gsettings(state))
    messages.extend(restore_kconfig(state))
    messages.extend(restore_kscreen(state))
    messages.extend(restore_x11(state))
    messages.append(remove_managed_file(AUTOSTART_FILE, AUTOSTART_MARKER))
    messages.append(remove_managed_file(AUTOSTART_WRAPPER, AUTOSTART_MARKER))
    messages.append(remove_managed_file(ENVIRONMENT_FILE, ENV_MARKER))
    messages.append(remove_managed_file(XRESOURCES_FILE, XRESOURCES_MARKER))
    if STATE_FILE.exists() and not STATE_FILE.is_symlink():
        try:
            STATE_FILE.unlink()
            messages.append("Removed FLASH display DPI restore state.")
            try:
                STATE_DIR.rmdir()
            except OSError:
                pass
        except OSError as exc:
            messages.append(f"Could not remove display DPI state: {exc}")
    for message in messages:
        print(message)
    print("FLASH display DPI override removed; subsequent sessions use the restored desktop settings.")
    return 0


def status() -> int:
    state = load_state()
    print(f"FLASH Kali Display DPI Override {VERSION}")
    print(f"Override state: {'installed' if STATE_FILE.is_file() else 'not installed'}")
    print(f"Configured DPI: {state.get('dpi', DEFAULT_DPI)}")
    print("Scaling target: 100% (1x); automatic HiDPI scaling: disabled")
    print(f"Session: {detect_session()}")
    print(f"Xfce Xft DPI: {xfconf_get('xsettings', '/Xft/DPI') or 'not configured'}")
    print(f"Xfce GDK window scale: {xfconf_get('xsettings', '/Gdk/WindowScalingFactor') or 'not configured'}")
    print(f"Login autostart: {'present' if AUTOSTART_FILE.is_file() and not AUTOSTART_FILE.is_symlink() else 'not installed'}")
    print("Display resolution and refresh rate are not modified.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Persistent reversible Kali Linux display DPI override; default disables HiDPI at 96 DPI."
    )
    sub = parser.add_subparsers(dest="command")
    install_parser = sub.add_parser("install", help="Install persistent login override and apply it now")
    install_parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    apply_parser = sub.add_parser("apply", help="Apply the override to the current graphical session")
    apply_parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    apply_parser.add_argument("--quiet", action="store_true")
    sub.add_parser("status", help="Read the active display DPI configuration")
    sub.add_parser("restore", help="Remove the override and restore unchanged saved settings")
    args = parser.parse_args(argv)
    command = args.command or "status"
    if command == "install":
        return install(args.dpi)
    if command == "apply":
        return apply_dpi(args.dpi, quiet=args.quiet)
    if command == "restore":
        return restore()
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
