#!/usr/bin/env python3
"""FLASH Fallen Angelcore Mono Desktop Tuner: reversible Linux-native appearance and recovery."""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.0.0"
INSTALL_ID = "FLASH_KALI_DESKTOP_TUNER_V1"
CONFIG_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
STATE_ROOT = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
FLASH_CONFIG_DIR = CONFIG_ROOT / "flash-kali-system-tuner"
STATE_DIR = STATE_ROOT / "flash-kali-desktop-tuner"
STATE_FILE = STATE_DIR / "first-run.json"
DWM_FRAGMENT = FLASH_CONFIG_DIR / "dwm-oled-colors.h"
MISSING = "__FLASH_DESKTOP_TUNER_MISSING__"
OLED_THEME_COMMAND = Path.home() / ".local/bin/flash-oled-dark-mode-kali.sh"
ANIMATED_WALLPAPER_COMMAND = Path.home() / ".local/bin/flash-kali-animated-wallpaper.sh"
SCRIPT_PATH = Path(__file__).resolve()
ANIMATION_CONFIG_PATH = FLASH_CONFIG_DIR / "picom-full-animations.conf"
ANIMATION_CONFIG_MARKER = "FLASH_KALI_PICOM_FULL_ANIMATIONS_V1"
ANIMATION_AUTOSTART_FILE = CONFIG_ROOT / "autostart/flash-kali-desktop-animations.desktop"
ANIMATION_AUTOSTART_WRAPPER = Path.home() / ".local/bin/flash-kali-desktop-animations-autostart"
ANIMATION_AUTOSTART_MARKER = "FLASH_KALI_DESKTOP_ANIMATIONS_AUTOSTART_V1"
ANIMATION_PID_FILE = STATE_DIR / "picom.pid"
ANIMATION_PID_MARKER = "FLASH_KALI_PICOM_PID_V1"
ANIMATION_LOG_FILE = STATE_DIR / "picom.log"
OLED_STATE_MANIFEST = Path(
    os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")
) / "flash-oled-dark-mode" / "manifest"


def run(command: Sequence[str], timeout: float = 6.0) -> subprocess.CompletedProcess[str] | None:
    """Execute a fixed argv without a shell; missing tools/timeouts are non-fatal."""
    try:
        return subprocess.run(list(command), capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return default


def normalize_file_manager(desktop_entry: str | None) -> str:
    value = Path((desktop_entry or "").strip()).name.lower()
    if "thunar" in value:
        return "thunar"
    if "nautilus" in value:
        return "nautilus"
    if "dolphin" in value:
        return "dolphin"
    if "nemo" in value:
        return "nemo"
    return "unknown"


def detect_file_manager() -> str:
    if shutil.which("xdg-mime"):
        result = run(["xdg-mime", "query", "default", "inode/directory"])
        if result and result.returncode == 0:
            manager = normalize_file_manager(result.stdout)
            if manager != "unknown":
                return manager
    pgrep = shutil.which("pgrep")
    if pgrep:
        for name in ("thunar", "nautilus", "dolphin", "nemo"):
            result = run([pgrep, "-u", str(os.geteuid()), "-x", name], timeout=2)
            if result and result.returncode == 0:
                return name
    return "unknown"


def file_manager_support(manager: str) -> str:
    return "managed" if manager in ("thunar", "nautilus", "nemo", "dolphin") else "unsupported"


def file_manager_note(manager: str) -> str:
    if manager == "unknown":
        return "No supported default file manager was detected; file-manager preferences were left unchanged."
    return f"{manager.capitalize()} file-manager settings use its documented native configuration interface."


def thunar_profile() -> dict[str, tuple[str, str]]:
    """Native Thunar/Xfconf defaults: compact details, useful path/status, local thumbnails."""
    return {
        "/default-view": ("ThunarDetailsView", "string"),
        "/last-view": ("ThunarDetailsView", "string"),
        "/last-show-hidden": ("false", "bool"),
        "/last-statusbar-visible": ("true", "bool"),
        "/misc-folders-first": ("true", "bool"),
        "/misc-hidden-last": ("true", "bool"),
        "/misc-full-path-in-tab-title": ("true", "bool"),
        "/misc-thumbnail-mode": ("only-local", "string"),
    }


def nautilus_profile() -> dict[str, str]:
    return {
        "default-folder-viewer": "'list-view'",
        "show-image-thumbnails": "'local-only'",
        "always-use-location-entry": "true",
    }


def nemo_profile() -> dict[str, str]:
    return {
        "default-folder-viewer": "'list-view'",
        "show-hidden-files": "false",
        "show-full-path-titles": "true",
    }


def dolphin_general_profile() -> dict[tuple[str, str], str]:
    """Dolphin General keys verified against KDE's dolphin_generalsettings.kcfg."""
    return {
        ("General", "GlobalViewProps"): "true",
        ("General", "ShowFullPath"): "true",
        ("General", "ShowFullPathInTitlebar"): "true",
        ("General", "AlwaysShowTabBar"): "true",
        ("General", "ShowToolTips"): "true",
    }


def dolphin_global_view_profile() -> dict[tuple[str, str], str]:
    """Global .directory keys verified against dolphin_directoryviewpropertysettings.kcfg."""
    return {
        ("Dolphin", "ViewMode"): "1",  # Details view
        ("Dolphin", "PreviewsShown"): "false",
        ("Dolphin", "GroupedSorting"): "false",
        ("Dolphin", "SortRole"): "text",
        ("Dolphin", "SortOrder"): "0",  # Ascending
        ("Dolphin", "SortFoldersFirst"): "true",
        ("Dolphin", "SortHiddenLast"): "true",
        ("Settings", "HiddenFilesShown"): "false",
    }


def gsettings_motion_profile(desktop: str, motion: str) -> dict[tuple[str, str], str]:
    enabled = "false" if motion == "reduced" else "true"
    mapping = {
        "gnome": ("org.gnome.desktop.interface", "enable-animations"),
        "cinnamon": ("org.cinnamon.desktop.interface", "enable-animations"),
        "mate": ("org.mate.interface", "gtk-enable-animations"),
    }
    if desktop not in mapping:
        return {}
    schema, key = mapping[desktop]
    return {(schema, key): enabled}


def xfconf_motion_profile(motion: str) -> dict[str, tuple[str, str]]:
    """Map all three motion profiles to native Xfce/GTK animation preferences."""
    enabled = "false" if motion == "reduced" else "true"
    cursor_blink = "false" if motion == "reduced" else "true"
    return {
        "/Gtk/EnableAnimations": (enabled, "bool"),
        "/Gtk/CursorBlink": (cursor_blink, "bool"),
    }


def kde_animation_factor(motion: str) -> str:
    """Return Plasma's animation factor for FLASH's full/balanced/reduced modes."""
    return {"reduced": "0", "balanced": "0.5", "normal": "1.0", "full": "1.0"}[motion]


def validate_vblank(value: str) -> str:
    if value not in ("auto", "glx", "xpresent", "off"):
        raise ValueError("VBlank must be auto, glx, xpresent, or off")
    return value


def xfwm_profile(vblank: str = "auto") -> dict[str, tuple[str, str]]:
    return {
        "/general/vblank_mode": (validate_vblank(vblank), "string"),
        "/general/use_compositing": ("true", "bool"),
    }


def detect_window_manager() -> str:
    wmctrl = shutil.which("wmctrl")
    if wmctrl:
        result = run([wmctrl, "-m"], timeout=3)
        if result and result.returncode == 0:
            for line in result.stdout.splitlines():
                if line.lower().startswith("name:"):
                    return line.split(":", 1)[1].strip().lower()
    pgrep = shutil.which("pgrep")
    if pgrep:
        for name in ("dwm", "xfwm4", "kwin_wayland", "kwin_x11", "openbox", "i3", "bspwm", "awesome", "marco"):
            result = run([pgrep, "-u", str(os.geteuid()), "-x", name], timeout=2)
            if result and result.returncode == 0:
                return name
    return "unknown"


def detect_compositor_processes() -> list[str]:
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return []
    found: list[str] = []
    for name in ("picom", "compton", "xcompmgr", "compiz", "kwin_wayland", "kwin_x11", "gnome-shell", "marco", "xfwm4"):
        result = run([pgrep, "-u", str(os.geteuid()), "-x", name], timeout=2)
        if result and result.returncode == 0:
            found.append(name)
    return found


def detect_desktop() -> str:
    session = f"{os.environ.get('XDG_CURRENT_DESKTOP', '')} {os.environ.get('DESKTOP_SESSION', '')}".lower()
    for marker, desktop in (
        ("cinnamon", "cinnamon"), ("gnome", "gnome"), ("mate", "mate"),
        ("kde", "plasma"), ("plasma", "plasma"), ("xfce", "xfce"),
    ):
        if marker in session:
            return desktop
    wm = detect_window_manager()
    if wm == "dwm":
        return "dwm"
    if wm == "xfwm4":
        return "xfce"
    if wm.startswith("kwin"):
        return "plasma"
    if wm == "marco":
        return "mate"
    return "unknown"


def load_state() -> dict[str, Any]:
    if STATE_DIR.is_symlink() or STATE_FILE.is_symlink():
        raise RuntimeError("Refusing to follow a symbolic-link FLASH state path")
    if not STATE_FILE.exists():
        return {"version": 1, "gsettings": {}, "xfconf": {}, "kconfig": {}, "picom": {}}
    try:
        value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Saved desktop-tuner state is unreadable: {exc}") from exc
    if not isinstance(value, dict) or value.get("version") != 1:
        raise RuntimeError("Saved desktop-tuner state has an unsupported format")
    for group in ("gsettings", "xfconf", "kconfig", "picom"):
        if not isinstance(value.get(group), dict):
            value[group] = {}
    return value


def save_state(state: dict[str, Any]) -> None:
    if STATE_DIR.is_symlink() or STATE_FILE.is_symlink():
        raise RuntimeError("Refusing to follow a symbolic-link FLASH state path")
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary_name = tempfile.mkstemp(prefix=".first-run-", dir=str(STATE_DIR))
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, STATE_FILE)
    finally:
        temporary.unlink(missing_ok=True)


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


def apply_gsettings(updates: dict[tuple[str, str], str], state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for (schema, key), wanted in updates.items():
        current = gsettings_get(schema, key)
        if current is None:
            messages.append(f"Skipped unavailable GSettings key {schema}:{key}.")
            continue
        token = f"{schema}|{key}"
        entry = state["gsettings"].setdefault(token, {"exists": True, "value": current})
        result = run(["gsettings", "set", schema, key, wanted])
        if result and result.returncode == 0:
            entry["applied"] = wanted
            messages.append(f"Applied {schema}:{key}={wanted}.")
        else:
            messages.append(f"Could not set {schema}:{key}; left it unchanged.")
        save_state(state)
    return messages


def restore_gsettings(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("gsettings", {}).items():
        schema, key = token.split("|", 1)
        current = gsettings_get(schema, key)
        if current != entry.get("applied"):
            messages.append(f"Preserved changed GSettings value {schema}:{key}; it no longer matches FLASH's applied value.")
            continue
        if entry.get("exists", False):
            result = run(["gsettings", "set", schema, key, str(entry.get("value", ""))])
        else:
            result = run(["gsettings", "reset", schema, key])
        messages.append(
            f"Restored {schema}:{key}." if result and result.returncode == 0
            else f"Could not restore {schema}:{key}."
        )
    return messages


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


def apply_xfconf(channel: str, updates: dict[str, tuple[str, str]], state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for property_name, (wanted, value_type) in updates.items():
        current = xfconf_get(channel, property_name)
        token = f"{channel}|{property_name}"
        entry = state["xfconf"].setdefault(
            token, {"exists": current is not None, "value": current, "type": value_type}
        )
        if xfconf_set(channel, property_name, wanted, value_type):
            entry["applied"] = wanted
            messages.append(f"Applied Xfconf {channel}:{property_name}={wanted}.")
        else:
            messages.append(f"Could not set Xfconf {channel}:{property_name}.")
        save_state(state)
    return messages


def restore_xfconf(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("xfconf", {}).items():
        channel, property_name = token.split("|", 1)
        current = xfconf_get(channel, property_name)
        if current != entry.get("applied"):
            messages.append(f"Preserved changed Xfconf property {channel}:{property_name}.")
            continue
        if entry.get("exists", False):
            ok = xfconf_set(
                channel, property_name, str(entry.get("value", "")), str(entry.get("type", "string"))
            )
        else:
            result = run(["xfconf-query", "-c", channel, "-p", property_name, "--reset"])
            ok = result is not None and result.returncode == 0
        messages.append(f"Restored Xfconf {channel}:{property_name}." if ok else f"Could not restore Xfconf {channel}:{property_name}.")
    return messages



def opengl_version_supports_glx(version_text: str) -> bool:
    """Picom GLX is enabled only with desktop OpenGL 3.3+; ES and unknown are rejected."""
    if "opengl es" in version_text.casefold():
        return False
    match = re.search(r"\b(\d+)\.(\d+)\b", version_text)
    if not match:
        return False
    return (int(match.group(1)), int(match.group(2))) >= (3, 3)


def detect_picom_backend() -> str:
    """Use GLX when desktop OpenGL 3.3+ is reported; otherwise choose XRender."""
    glxinfo = shutil.which("glxinfo")
    if glxinfo:
        result = run([glxinfo, "-B"], timeout=5)
        if result and result.returncode == 0:
            for line in result.stdout.splitlines():
                if "OpenGL version string:" in line:
                    version = line.split(":", 1)[1].strip()
                    if opengl_version_supports_glx(version):
                        return "glx"
    return "xrender"


def picom_animation_config(
    motion: str = "full",
    animation_scripts: bool = True,
    backend: str = "xrender",
) -> str:
    """Build a conservative Picom profile with modern window lifecycle animations when supported."""
    if motion not in ("full", "balanced", "normal", "reduced"):
        raise ValueError("Motion must be full, balanced, normal, or reduced.")
    if backend not in ("xrender", "glx"):
        raise ValueError("Picom backend must be xrender or glx.")

    enabled = motion != "reduced"
    lines = [
        f"# {ANIMATION_CONFIG_MARKER}",
        "# FLASH full-motion profile. X11 only; one compositor owns the screen.",
        f'backend = "{backend}";',
        "vsync = true;",
        f"fading = {'true' if enabled else 'false'};",
        "fade-in-step = 0.075;",
        "fade-out-step = 0.075;",
        "fade-delta = 8;",
        "no-fading-openclose = false;",
        "shadow = true;",
        "shadow-radius = 14;",
        "shadow-opacity = 0.22;",
        "shadow-offset-x = -8;",
        "shadow-offset-y = -8;",
        "detect-client-opacity = true;",
        "unredir-if-possible = true;",
        "wintypes:",
        "{",
        '  tooltip = { fade = true; shadow = true; opacity = 0.96; };',
        '  menu = { fade = true; shadow = true; };',
        '  dropdown_menu = { fade = true; shadow = true; };',
        '  popup_menu = { fade = true; shadow = true; };',
        "}",
    ]
    if motion == "full" and animation_scripts:
        lines.extend([
            "animations = (",
            "  {",
            '    triggers = [ "open" ];',
            '    preset = "appear";',
            "    scale = 0.94;",
            "    duration = 0.20;",
            "  },",
            "  {",
            '    triggers = [ "close" ];',
            '    preset = "disappear";',
            "    scale = 0.96;",
            "    duration = 0.16;",
            "  },",
            "  {",
            '    triggers = [ "show" ];',
            '    preset = "slide-in";',
            '    direction = "up";',
            "    duration = 0.18;",
            "  },",
            "  {",
            '    triggers = [ "hide" ];',
            '    preset = "slide-out";',
            '    direction = "down";',
            "    duration = 0.15;",
            "  },",
            "  {",
            '    triggers = [ "geometry" ];',
            '    preset = "geometry-change";',
            "    duration = 0.16;",
            "  }",
            ");",
        ])
    return "\n".join(lines) + "\n"


def write_managed_file(
    path: Path,
    marker: str,
    content: str,
    mode: int = 0o644,
) -> tuple[bool, str]:
    """Atomically update a FLASH-owned file and preserve user-owned files and symlinks."""
    if path.is_symlink() or path.parent.is_symlink():
        return False, f"Refused a symbolic-link managed path: {path}"
    if path.exists():
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return False, f"Could not inspect existing file; preserved: {path}"
        if marker not in existing:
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
        existing = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return f"Could not inspect file; preserved: {path}"
    if marker not in existing:
        return f"Preserved file not owned by FLASH: {path}"
    try:
        path.unlink()
        return f"Removed FLASH-managed file: {path}"
    except OSError as exc:
        return f"Could not remove {path}: {exc}"


def desktop_exec_escape(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace(" ", "\\s")
    for character in ('"', "'", "$", chr(96)):
        escaped = escaped.replace(character, "\\" + character)
    return escaped


def install_animation_autostart() -> list[str]:
    """Persist only the Picom animation engine; native desktop animation keys persist themselves."""
    wrapper = (
        "#!/usr/bin/env bash\n"
        f"# {ANIMATION_AUTOSTART_MARKER}\n"
        "set -Eeuo pipefail\n"
        f"exec {shlex.quote(sys.executable)} {shlex.quote(str(SCRIPT_PATH))} animations apply --quiet\n"
    )
    wrapper_ok, wrapper_message = write_managed_file(
        ANIMATION_AUTOSTART_WRAPPER, ANIMATION_AUTOSTART_MARKER, wrapper, 0o755
    )
    messages = [wrapper_message]
    if not wrapper_ok:
        return messages

    desktop = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=FLASH Full Desktop Animations\n"
        "Comment=Restore X11 window animations and Picom compositing at login\n"
        f"Exec={desktop_exec_escape(str(ANIMATION_AUTOSTART_WRAPPER))}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n"
        f"# {ANIMATION_AUTOSTART_MARKER}\n"
    )
    _desktop_ok, desktop_message = write_managed_file(
        ANIMATION_AUTOSTART_FILE, ANIMATION_AUTOSTART_MARKER, desktop, 0o644
    )
    messages.append(desktop_message)
    return messages


def remove_animation_autostart() -> list[str]:
    return [
        remove_managed_file(ANIMATION_AUTOSTART_FILE, ANIMATION_AUTOSTART_MARKER),
        remove_managed_file(ANIMATION_AUTOSTART_WRAPPER, ANIMATION_AUTOSTART_MARKER),
    ]


def _pid_is_flash_picom(pid: int) -> bool:
    if pid <= 1:
        return False
    process_dir = Path(f"/proc/{pid}")
    try:
        if process_dir.stat().st_uid != os.geteuid():
            return False
        command_line = (process_dir / "cmdline").read_bytes().replace(b"\0", b" ").decode(
            "utf-8", errors="replace"
        )
    except OSError:
        return False
    return "picom" in Path(command_line.split(" ", 1)[0]).name and str(ANIMATION_CONFIG_PATH) in command_line


def _read_managed_picom_pid() -> int | None:
    if ANIMATION_PID_FILE.is_symlink():
        return None
    try:
        lines = ANIMATION_PID_FILE.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    if len(lines) < 2 or lines[0].strip() != ANIMATION_PID_MARKER:
        return None
    try:
        return int(lines[1].strip())
    except ValueError:
        return None


def _write_managed_picom_pid(pid: int) -> tuple[bool, str]:
    return write_managed_file(
        ANIMATION_PID_FILE,
        ANIMATION_PID_MARKER,
        f"{ANIMATION_PID_MARKER}\n{int(pid)}\n",
        0o600,
    )


def _spawn_picom(config_path: Path) -> tuple[int | None, str]:
    executable = shutil.which("picom")
    if not executable:
        return None, "Picom is not installed."
    try:
        ANIMATION_LOG_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with ANIMATION_LOG_FILE.open("ab") as log_file:
            process = subprocess.Popen(
                [executable, "--config", str(config_path)],
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                close_fds=True,
                env=os.environ.copy(),
            )
    except OSError as exc:
        return None, f"Could not start Picom: {exc}"

    # Picom is a foreground process here; the PID is stable and owned by this profile.
    for _ in range(8):
        time.sleep(0.15)
        if process.poll() is not None:
            try:
                tail = ANIMATION_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-4:]
            except OSError:
                tail = []
            return None, f"Picom rejected the requested configuration: {' | '.join(tail)}"
    return process.pid, f"Picom started with PID {process.pid}."


def _restore_xfwm_compositor(state: dict[str, Any]) -> str:
    token = "xfwm4|/general/use_compositing"
    entry = state.get("xfconf", {}).get(token)
    if not entry:
        return "No saved Xfwm compositor setting."
    current = xfconf_get("xfwm4", "/general/use_compositing")
    if current != entry.get("applied"):
        return "Preserved Xfwm compositor setting because it changed after FLASH."
    if entry.get("exists", False):
        ok = xfconf_set(
            "xfwm4", "/general/use_compositing",
            str(entry.get("value", "")), str(entry.get("type", "bool")),
        )
    else:
        result = run(["xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing", "--reset"])
        ok = result is not None and result.returncode == 0
    if ok:
        state["xfconf"].pop(token, None)
        save_state(state)
        return "Restored the original Xfwm compositor setting."
    return "Could not restore the original Xfwm compositor setting."


def apply_desktop_animation_engine(
    desktop: str,
    motion: str,
    state: dict[str, Any],
) -> list[str]:
    """Use Picom for X11/Xfce; leave Wayland and native DE compositors untouched."""
    if motion == "reduced":
        return stop_desktop_animation_engine(state)
    if desktop != "xfce":
        if desktop == "dwm":
            return ["DWM uses its dedicated FLASH Picom session service; no second compositor was started."]
        return [f"{desktop.capitalize()} uses its native compositor and persistent animation settings."]
    if not os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return ["Xfce Picom animations require X11; the current session was left unchanged."]
    if detect_window_manager() != "xfwm4":
        return ["Xfce does not currently use xfwm4; no compositor was forced."]
    executable = shutil.which("picom")
    if not executable:
        return ["Picom is not installed; Xfwm native compositing remains enabled."]

    existing_pid = _read_managed_picom_pid()
    if existing_pid and _pid_is_flash_picom(existing_pid):
        return [f"FLASH Picom animation engine is already running (PID {existing_pid})."]

    pgrep = shutil.which("pgrep")
    if pgrep:
        external = run([pgrep, "-u", str(os.geteuid()), "-x", "picom"], timeout=2)
        if external and external.returncode == 0 and external.stdout.strip():
            return ["An unmanaged Picom process is already running; it was left untouched."]

    token = "xfwm4|/general/use_compositing"
    previous = xfconf_get("xfwm4", "/general/use_compositing")
    entry = state["xfconf"].setdefault(
        token,
        {"exists": previous is not None, "value": previous, "type": "bool"},
    )
    if not xfconf_set("xfwm4", "/general/use_compositing", "false", "bool"):
        return ["Could not safely disable Xfwm's compositor; its current setting was retained."]
    entry["applied"] = "false"
    save_state(state)

    backend = detect_picom_backend()
    attempts = [True, False] if motion == "full" else [False]
    messages: list[str] = []
    for animation_scripts in attempts:
        config = picom_animation_config(motion, animation_scripts=animation_scripts, backend=backend)
        ok, message = write_managed_file(
            ANIMATION_CONFIG_PATH, ANIMATION_CONFIG_MARKER, config, 0o600
        )
        messages.append(message)
        if not ok:
            break
        pid, start_message = _spawn_picom(ANIMATION_CONFIG_PATH)
        messages.append(start_message)
        if pid is not None:
            pid_ok, pid_message = _write_managed_picom_pid(pid)
            messages.append(pid_message)
            if not pid_ok:
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass
                messages.append("Could not save Picom ownership state; the compositor was stopped.")
                break
            state["picom"] = {
                "pid": pid,
                "mode": motion,
                "backend": backend,
                "animation_scripts": animation_scripts,
                "config": str(ANIMATION_CONFIG_PATH),
            }
            save_state(state)
            messages.append(
                "Full X11 window animations enabled."
                if animation_scripts
                else "X11 window fade, popup, and shadow animations enabled."
            )
            return messages
        if animation_scripts:
            messages.append("Retrying with the portable Picom fade profile.")
        else:
            break

    messages.append(_restore_xfwm_compositor(state))
    messages.append(remove_managed_file(ANIMATION_CONFIG_PATH, ANIMATION_CONFIG_MARKER))
    messages.append(remove_managed_file(ANIMATION_PID_FILE, ANIMATION_PID_MARKER))
    state["picom"] = {}
    save_state(state)
    return messages


def stop_desktop_animation_engine(state: dict[str, Any]) -> list[str]:
    """Stop only a PID previously recorded by FLASH and restore Xfwm when unchanged."""
    messages: list[str] = []
    pid = _read_managed_picom_pid()
    if pid is not None and _pid_is_flash_picom(pid):
        try:
            os.kill(pid, signal.SIGTERM)
            for _ in range(15):
                if not _pid_is_flash_picom(pid):
                    break
                time.sleep(0.1)
            messages.append(f"Stopped FLASH Picom animation compositor (PID {pid}).")
        except OSError as exc:
            messages.append(f"Could not stop FLASH Picom PID {pid}: {exc}")
    elif pid is not None:
        messages.append("Preserved the recorded Picom PID because it is no longer the FLASH-owned process.")
    messages.append(_restore_xfwm_compositor(state))
    messages.append(remove_managed_file(ANIMATION_PID_FILE, ANIMATION_PID_MARKER))
    messages.append(remove_managed_file(ANIMATION_CONFIG_PATH, ANIMATION_CONFIG_MARKER))
    state["picom"] = {}
    save_state(state)
    return messages


def desktop_animation_status() -> list[str]:
    messages = [
        f"Picom animation config: {'present' if ANIMATION_CONFIG_PATH.is_file() and not ANIMATION_CONFIG_PATH.is_symlink() else 'absent'}",
        f"Animation autostart: {'present' if ANIMATION_AUTOSTART_FILE.is_file() and not ANIMATION_AUTOSTART_FILE.is_symlink() else 'absent'}",
    ]
    pid = _read_managed_picom_pid()
    messages.append(
        f"FLASH Picom process: running (PID {pid})"
        if pid is not None and _pid_is_flash_picom(pid)
        else "FLASH Picom process: not running"
    )
    messages.append(f"Detected compositor stack: {', '.join(detect_compositor_processes()) or 'none'}")
    return messages

def kde_tools() -> tuple[str | None, str | None]:
    for version in ("6", "5"):
        reader = shutil.which(f"kreadconfig{version}")
        writer = shutil.which(f"kwriteconfig{version}")
        if reader and writer:
            return reader, writer
    return None, None


def apply_kde_animation(motion: str, state: dict[str, Any]) -> str:
    reader, writer = kde_tools()
    if not reader or not writer:
        return "KDE KConfig tools were not found; animation factor was left unchanged."
    result = run([
        reader, "--file", "kdeglobals", "--group", "KDE",
        "--key", "AnimationDurationFactor", "--default", MISSING,
    ])
    if not result or result.returncode != 0:
        return "Could not read the original KDE animation factor; it was left unchanged."
    token = "KDE|AnimationDurationFactor"
    entry = state["kconfig"].setdefault(
        token, {"exists": result.stdout.strip() != MISSING, "value": result.stdout.strip()}
    )
    wanted = kde_animation_factor(motion)
    changed = run([
        writer, "--file", "kdeglobals", "--group", "KDE",
        "--key", "AnimationDurationFactor", wanted,
    ])
    if changed and changed.returncode == 0:
        entry["applied"] = wanted
        save_state(state)
        return f"Applied KDE animation factor {wanted}."
    return "Could not update KDE animation factor."


def restore_kde_animation(state: dict[str, Any]) -> str:
    entry = state.get("kconfig", {}).get("KDE|AnimationDurationFactor")
    if not entry:
        return "No saved KDE animation value."
    reader, writer = kde_tools()
    if not reader or not writer:
        return "KDE KConfig tools are unavailable; saved animation value was not restored."
    current = run([
        reader, "--file", "kdeglobals", "--group", "KDE",
        "--key", "AnimationDurationFactor", "--default", MISSING,
    ])
    if not current or current.returncode != 0 or current.stdout.strip() != entry.get("applied"):
        return "Preserved KDE animation factor because it no longer matches the FLASH value."
    if entry.get("exists", False):
        command = [
            writer, "--file", "kdeglobals", "--group", "KDE",
            "--key", "AnimationDurationFactor", str(entry.get("value", "1")),
        ]
    else:
        command = [
            writer, "--file", "kdeglobals", "--group", "KDE",
            "--key", "AnimationDurationFactor", "--delete",
        ]
    result = run(command)
    return "Restored KDE animation factor." if result and result.returncode == 0 else "Could not restore KDE animation factor."


def kconfig_get(config_file: Path, group: str, key: str) -> str | None:
    reader, _writer = kde_tools()
    if not reader:
        return None
    result = run([
        reader, "--file", str(config_file), "--group", group,
        "--key", key, "--default", MISSING,
    ])
    return result.stdout.strip() if result and result.returncode == 0 else None


def kconfig_set(config_file: Path, group: str, key: str, value: str | None) -> bool:
    _reader, writer = kde_tools()
    if not writer:
        return False
    if config_file.is_symlink() or (config_file.exists() and not config_file.is_file()):
        return False
    config_file.parent.mkdir(parents=True, exist_ok=True)
    command = [writer, "--file", str(config_file), "--group", group, "--key", key]
    if value is None:
        command.append("--delete")
    else:
        command.append(value)
    result = run(command)
    return result is not None and result.returncode == 0


def apply_dolphin_kconfig(
    config_file: Path,
    updates: dict[tuple[str, str], str],
    state: dict[str, Any],
    profile_name: str,
) -> list[str]:
    messages: list[str] = []
    if config_file.is_symlink() or (config_file.exists() and not config_file.is_file()):
        return [f"Skipped Dolphin {profile_name}: refusing a symlink or non-file config path."]
    for (group, key), wanted in updates.items():
        current = kconfig_get(config_file, group, key)
        if current is None:
            messages.append(f"Skipped Dolphin {group}:{key}; KDE KConfig tools are unavailable.")
            continue
        token = f"Dolphin|{config_file}|{group}|{key}"
        entry = state["kconfig"].setdefault(
            token,
            {
                "file": str(config_file),
                "group": group,
                "key": key,
                "exists": current != MISSING,
                "value": None if current == MISSING else current,
            },
        )
        if current != wanted:
            if not kconfig_set(config_file, group, key, wanted):
                messages.append(f"Could not set Dolphin {group}:{key}; left it unchanged.")
                continue
            verified = kconfig_get(config_file, group, key)
            if verified != wanted:
                messages.append(f"Dolphin {group}:{key} did not verify after write.")
                continue
        entry["applied"] = wanted
        save_state(state)
        messages.append(f"Applied Dolphin {group}:{key}={wanted}.")
    return messages


def apply_dolphin_profile(state: dict[str, Any]) -> list[str]:
    config_dir = CONFIG_ROOT
    data_root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    dolphin_data = data_root / "dolphin"
    global_view_file = dolphin_data / "view_properties" / "global" / ".directory"
    messages = apply_dolphin_kconfig(
        config_dir / "dolphinrc", dolphin_general_profile(), state, "general settings"
    )
    messages.extend(apply_dolphin_kconfig(
        global_view_file, dolphin_global_view_profile(), state, "global view properties"
    ))
    return messages


def restore_dolphin_profile(state: dict[str, Any]) -> list[str]:
    messages: list[str] = []
    for token, entry in state.get("kconfig", {}).items():
        if not token.startswith("Dolphin|"):
            continue
        config_file = Path(str(entry.get("file", "")))
        group, key = str(entry.get("group", "")), str(entry.get("key", ""))
        if not group or not key or config_file.is_symlink():
            messages.append(f"Preserved unsafe or incomplete Dolphin config entry: {token}.")
            continue
        current = kconfig_get(config_file, group, key)
        if current != entry.get("applied"):
            messages.append(f"Preserved changed Dolphin setting {group}:{key}; it no longer matches FLASH's applied value.")
            continue
        original = entry.get("value") if entry.get("exists", False) else None
        if kconfig_set(config_file, group, key, original):
            messages.append(f"Restored Dolphin {group}:{key}.")
        else:
            messages.append(f"Could not restore Dolphin {group}:{key}.")
    return messages


def build_dwm_oled_fragment() -> str:
    return """/*
 * FLASH Fallen Angelcore Mono palette for suckless DWM.
 * MANUAL INTEGRATION: DWM reads borderpx and colors from config.h at compile
 * time. REPLACE the existing borderpx and colors declarations with this block;
 * do not paste a second copy beside the existing declarations. Then rebuild
 * DWM using your distribution/fork's normal build process. FLASH never patches
 * or rebuilds an arbitrary DWM source tree.
 */
#define FLASH_ANGELCORE_SURFACE "#0D1016"
#define FLASH_ANGELCORE_SILVER "#DDE1E8"
static const unsigned int borderpx = 2;
static const char *colors[][3] = {
    [SchemeNorm] = { "#E9EBF0", "#07080B", "#2A303A" },
    [SchemeSel]  = { "#E9EBF0", "#343A45", "#DDE1E8" },
};
"""


def write_dwm_fragment(path: Path = DWM_FRAGMENT) -> str:
    content = build_dwm_oled_fragment()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise FileExistsError(f"Refusing to follow DWM fragment symlink: {path}")
    if path.exists():
        if read_text(path) == content.strip():
            return "already-current"
        raise FileExistsError(f"Refusing to overwrite an existing DWM fragment: {path}")
    fd, temporary_name = tempfile.mkstemp(prefix=".dwm-oled-", dir=str(path.parent))
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        try:
            os.link(temporary, path)
        except FileExistsError:
            if not path.is_symlink() and read_text(path) == content.strip():
                return "already-current"
            raise FileExistsError(f"Refusing to replace a DWM fragment created concurrently: {path}")
        return "created"
    finally:
        temporary.unlink(missing_ok=True)


def remove_dwm_fragment(path: Path = DWM_FRAGMENT) -> bool:
    if not path.exists() or path.is_symlink():
        return False
    if read_text(path) != build_dwm_oled_fragment().strip():
        return False
    path.unlink()
    return True


def apply_animated_wallpaper() -> list[str]:
    """Start the grayscale wallpaper layer only on supported non-Xfce sessions."""
    desktop = detect_desktop()
    if desktop == "xfce":
        return ["Xfce uses its native static wallpaper; the video overlay is disabled for desktop stability."]
    if desktop == "gnome" and os.environ.get("WAYLAND_DISPLAY"):
        return ["GNOME Wayland uses its native static wallpaper; the compositor does not expose the required layer-shell API."]
    if ANIMATED_WALLPAPER_COMMAND.is_symlink():
        return ["Refused to run the animated wallpaper controller through a symbolic link."]
    if (
        not ANIMATED_WALLPAPER_COMMAND.is_file()
        or "FLASH_KALI_ANIMATED_WALLPAPER_V1" not in read_text(ANIMATED_WALLPAPER_COMMAND)
    ):
        return ["FLASH animated wallpaper engine is not installed; desktop appearance remains static."]
    result = run(["bash", str(ANIMATED_WALLPAPER_COMMAND), "start"], timeout=90)
    if result is None:
        return ["Could not start the animated wallpaper controller."]
    messages = [line for line in result.stdout.splitlines() if line.strip()]
    messages.extend(line for line in result.stderr.splitlines() if line.strip())
    if result.returncode == 0:
        messages.append("Fallen Angelcore grayscale animated wallpaper is active.")
    else:
        messages.append(
            f"Animated wallpaper could not start (exit code {result.returncode}); the static wallpaper remains available."
        )
    return messages


def restore_animated_wallpaper() -> list[str]:
    """Stop the FLASH animated wallpaper and restore the previous native backdrop."""
    if ANIMATED_WALLPAPER_COMMAND.is_symlink():
        return ["Refused to run the animated wallpaper controller through a symbolic link."]
    if (
        not ANIMATED_WALLPAPER_COMMAND.is_file()
        or "FLASH_KALI_ANIMATED_WALLPAPER_V1" not in read_text(ANIMATED_WALLPAPER_COMMAND)
    ):
        return ["FLASH animated wallpaper controller is not installed; skipped."]
    result = run(["bash", str(ANIMATED_WALLPAPER_COMMAND), "stop"], timeout=45)
    if result is None:
        return ["Could not stop the animated wallpaper controller."]
    messages = [line for line in result.stdout.splitlines() if line.strip()]
    messages.extend(line for line in result.stderr.splitlines() if line.strip())
    if result.returncode == 0:
        messages.append("Animated wallpaper stopped and previous backdrop restored.")
    else:
        messages.append(f"Animated wallpaper stop returned exit code {result.returncode}.")
    return messages


def restart_xfce_desktop_clean() -> str:
    """Remove the legacy LD_PRELOAD shim only when xfdesktop actually needs recovery."""
    if detect_desktop() != "xfce":
        return "Xfce desktop-shell recovery skipped; the active desktop is not Xfce."
    if not shutil.which("xfdesktop"):
        return "xfdesktop is unavailable; the Xfce shell was not restarted."

    shell = run(["pgrep", "-xo", "xfdesktop"], timeout=3)
    pid = shell.stdout.strip() if shell and shell.returncode == 0 else ""
    needs_restart = not pid
    if pid:
        try:
            environment = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
            needs_restart = any(item.startswith(b"LD_PRELOAD=") for item in environment)
        except OSError:
            needs_restart = False

    if not needs_restart:
        return "Native xfdesktop is already clean; left the running desktop shell untouched."

    run(["xfdesktop", "--quit"], timeout=6)
    env = os.environ.copy()
    env.pop("LD_PRELOAD", None)
    try:
        subprocess.Popen(
            ["xfdesktop"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            start_new_session=True,
        )
    except OSError as exc:
        return f"Could not restart xfdesktop cleanly: {exc}"
    return "Restarted xfdesktop without the previous transparency preload."


def apply_oled_appearance(motion: str = "full") -> list[str]:
    """Apply the full GTK/application OLED theme when its validated engine is installed."""
    if OLED_THEME_COMMAND.is_symlink():
        return ["Refused to run the OLED appearance engine through a symbolic link."]
    if not OLED_THEME_COMMAND.is_file():
        return ["Full OLED application appearance engine is not installed; run the FLASH Kali tuner installer."]
    result = run(
        ["bash", str(OLED_THEME_COMMAND), "apply", "--desktop", "auto", "--motion", motion],
        timeout=240,
    )
    if result is None:
        return ["Could not start the full OLED application appearance engine."]
    messages = [line for line in result.stdout.splitlines() if line.strip()]
    messages.extend(line for line in result.stderr.splitlines() if line.strip())
    if result.returncode == 0:
        messages.append("Full OLED application appearance applied.")
    else:
        messages.append(
            f"Full OLED application appearance reported exit code {result.returncode}; inspect the messages above."
        )
    return messages


def restore_oled_appearance() -> list[str]:
    """Restore the OLED engine's own first-run snapshot, if one exists."""
    if OLED_STATE_MANIFEST.is_symlink():
        return ["Refused to read the OLED appearance backup through a symbolic link."]
    if not OLED_STATE_MANIFEST.is_file():
        return ["No saved FLASH OLED appearance state; skipped."]
    if OLED_THEME_COMMAND.is_symlink() or not OLED_THEME_COMMAND.is_file():
        return ["OLED appearance backup exists, but its restore command is unavailable."]
    result = run(["bash", str(OLED_THEME_COMMAND), "restore"], timeout=180)
    if result is None:
        return ["Could not start OLED appearance restore."]
    messages = [line for line in result.stdout.splitlines() if line.strip()]
    messages.extend(line for line in result.stderr.splitlines() if line.strip())
    if result.returncode == 0:
        messages.append("Full OLED application appearance restore completed.")
    else:
        messages.append(
            f"OLED appearance restore reported exit code {result.returncode}; inspect the messages above."
        )
    return messages


def apply_profile(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("Run as your logged-in Kali desktop user, not with sudo.", file=sys.stderr)
        return 2
    desktop = detect_desktop() if args.desktop == "auto" else args.desktop
    manager = detect_file_manager() if args.file_manager == "auto" else args.file_manager
    state = load_state()
    print(f"[FLASH][DESKTOP] Applying Linux desktop profile: desktop={desktop}, file-manager={manager}, motion={args.motion}.")
    if manager == "thunar":
        print("\n".join(apply_xfconf("thunar", thunar_profile(), state)) or file_manager_note(manager))
    elif manager == "nautilus":
        updates = {("org.gnome.nautilus.preferences", key): value for key, value in nautilus_profile().items()}
        print("\n".join(apply_gsettings(updates, state)) or file_manager_note(manager))
    elif manager == "nemo":
        updates = {("org.nemo.preferences", key): value for key, value in nemo_profile().items()}
        print("\n".join(apply_gsettings(updates, state)) or file_manager_note(manager))
    elif manager == "dolphin":
        print("\n".join(apply_dolphin_profile(state)) or file_manager_note(manager))
    else:
        print(file_manager_note(manager))

    if desktop == "xfce":
        print("\n".join(apply_xfconf("xsettings", xfconf_motion_profile(args.motion), state)))
        wm = detect_window_manager()
        if wm == "xfwm4":
            print("\n".join(apply_xfconf("xfwm4", xfwm_profile(args.vblank), state)))
            print("Xfwm4 VBlank/compositing settings are native Xfconf controls; restart xfwm4 or log out/in if the current session does not pick up VBlank changes.")
        else:
            print(f"Xfce session detected, but active window manager is {wm}; Xfwm settings were not forced.")
    elif desktop in ("gnome", "cinnamon", "mate"):
        updates = gsettings_motion_profile(desktop, args.motion)
        print("\n".join(apply_gsettings(updates, state)) if updates else f"No animation schema is defined for {desktop}.")
    elif desktop == "plasma":
        print(apply_kde_animation(args.motion, state))
        print("KWin owns Plasma compositing and presentation; FLASH leaves its backend and refresh scheduling to KWin.")
    elif desktop == "dwm":
        try:
            print(f"DWM OLED fragment: {write_dwm_fragment()} ({DWM_FRAGMENT})")
        except (OSError, FileExistsError) as exc:
            print(f"DWM fragment skipped: {exc}")
        print("DWM itself has no compositor. The existing FLASH DWM session service manages its dedicated Picom profile; DWM source/config.h is not modified.")
    else:
        print("Unknown desktop session; no window-manager/compositor settings were forced.")

    if args.motion == "reduced":
        print("\n".join(stop_desktop_animation_engine(state)))
        print("\n".join(remove_animation_autostart()))
    else:
        animation_messages = apply_desktop_animation_engine(desktop, args.motion, state)
        print("\n".join(animation_messages))
        managed_pid = _read_managed_picom_pid()
        if desktop == "xfce" and managed_pid is not None and _pid_is_flash_picom(managed_pid):
            print("\n".join(install_animation_autostart()))
        print("Native desktop animations remain controlled by the active desktop environment.")

    print("\n".join(apply_oled_appearance(args.motion)))
    if args.motion == "reduced":
        print("\n".join(restore_animated_wallpaper()))
    else:
        print("\n".join(apply_animated_wallpaper()))
    save_state(state)
    print("The integrated FLASH Fallen Angelcore Mono engine now applies scoped GTK styling, monochrome wallpaper, terminal/editor palettes and supported desktop surfaces.")
    print("No packages, kernel parameters, GPU clocks, boot settings, power-manager services, or unrelated compositor processes were changed.")
    return 0


def status() -> int:
    desktop = detect_desktop()
    manager = detect_file_manager()
    wm = detect_window_manager()
    print(f"FLASH Fallen Angelcore Mono Desktop Tuner {VERSION}")
    print(f"Desktop: {desktop}")
    print(f"Window manager: {wm}")
    print(f"Compositors: {', '.join(detect_compositor_processes()) or 'none detected'}")
    print(f"File manager: {manager} ({file_manager_support(manager)})")
    print(file_manager_note(manager))
    if wm == "xfwm4":
        print(f"Xfwm VBlank: {xfconf_get('xfwm4', '/general/vblank_mode') or 'not configured'}")
        print(f"Xfwm compositing: {xfconf_get('xfwm4', '/general/use_compositing') or 'not configured'}")
    if wm == "dwm":
        picom_file = CONFIG_ROOT / "flash-kali-system-tuner" / "picom-dwm.conf"
        print(f"Picom VSync: {'true' if 'vsync = true;' in read_text(picom_file) else 'false/unknown'}")
        print(f"DWM OLED fragment: {'present' if DWM_FRAGMENT.is_file() else 'not generated'} (manual config.h integration required)")
    print(f"Fallen Angelcore appearance engine: {'installed' if OLED_THEME_COMMAND.is_file() and not OLED_THEME_COMMAND.is_symlink() else 'not installed'}")
    print(f"Animated wallpaper controller: {'installed' if ANIMATED_WALLPAPER_COMMAND.is_file() and not ANIMATED_WALLPAPER_COMMAND.is_symlink() and 'FLASH_KALI_ANIMATED_WALLPAPER_V1' in read_text(ANIMATED_WALLPAPER_COMMAND) else 'not installed'}")
    for animation_status in desktop_animation_status():
        print(animation_status)
    print(f"Full OLED appearance backup: {'present' if OLED_STATE_MANIFEST.is_file() and not OLED_STATE_MANIFEST.is_symlink() else 'not created'}")
    state_exists = STATE_FILE.is_file() and not STATE_FILE.is_symlink()
    print(f"Restore snapshot: {'present' if state_exists else 'not created'}")
    return 0


def restore(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("Run as your logged-in Kali desktop user, not with sudo.", file=sys.stderr)
        return 2
    state = load_state()
    messages = restore_animated_wallpaper()
    messages.extend(stop_desktop_animation_engine(state))
    messages.extend(remove_animation_autostart())
    messages.extend(restore_oled_appearance())
    messages.extend(restore_gsettings(state))
    messages.extend(restore_xfconf(state))
    messages.append(restore_kde_animation(state))
    messages.extend(restore_dolphin_profile(state))
    for message in messages:
        print(message)
    removed = remove_dwm_fragment()
    print("Removed unchanged FLASH DWM OLED fragment." if removed else "DWM OLED fragment was absent or user-modified; preserved.")
    if STATE_FILE.exists() and not STATE_FILE.is_symlink():
        STATE_FILE.unlink()
    print(restart_xfce_desktop_clean())
    print("Desktop preferences restore completed. The separate FLASH CPU/Picom service is managed by flash-kali-system-tuner.")
    return 0


def repair_desktop(args: argparse.Namespace) -> int:
    """Restore the saved pre-FLASH UI, then safely re-apply Fallen Angelcore Mono."""
    if os.geteuid() == 0:
        print("Run as your logged-in Kali desktop user, not with sudo.", file=sys.stderr)
        return 2
    if (
        not OLED_THEME_COMMAND.is_symlink()
        and OLED_THEME_COMMAND.is_file()
        and "# FLASH_OLED_DARK_MODE_KALI_V1" in read_text(OLED_THEME_COMMAND)
    ):
        result = run(["bash", str(OLED_THEME_COMMAND), "repair"], timeout=240)
        if result is None:
            print("Could not start the OLED theme recovery command.", file=sys.stderr)
            return 1
        for line in (result.stdout + "\n" + result.stderr).splitlines():
            if line.strip():
                print(line)
        if result.returncode != 0:
            print(f"Desktop repair failed with exit code {result.returncode}.", file=sys.stderr)
            return result.returncode
        print("Fallen Angelcore Mono UI recovery and re-apply completed.")
        return 0

    messages = restore_animated_wallpaper()
    messages.append(restart_xfce_desktop_clean())
    for message in messages:
        print(message)
    print("The appearance engine is unavailable; only wallpaper and Xfce shell recovery was performed.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reversible Kali Linux full OLED application appearance, file-manager, animation and compositor tuning.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Read-only desktop, file-manager and compositor report")
    apply_parser = sub.add_parser("apply", help="Apply safe Linux-native file-manager, animation and VSync preferences")
    apply_parser.add_argument("--desktop", choices=("auto", "xfce", "plasma", "gnome", "cinnamon", "mate", "dwm"), default="auto")
    apply_parser.add_argument("--file-manager", choices=("auto", "thunar", "nautilus", "nemo", "dolphin", "none"), default="auto")
    apply_parser.add_argument("--motion", choices=("full", "balanced", "reduced", "normal"), default="full")
    apply_parser.add_argument("--vblank", choices=("auto", "glx", "xpresent", "off"), default="auto")
    animation_parser = sub.add_parser("animations", help="Apply, restore, or inspect persistent desktop motion/compositor effects")
    animation_parser.add_argument("action", choices=("apply", "restore", "status"), nargs="?", default="status")
    animation_parser.add_argument("--quiet", action="store_true")
    sub.add_parser("restore", help="Restore only unchanged FLASH-managed desktop preferences")
    sub.add_parser("repair", help="Restore saved settings and reapply Fallen Angelcore Mono")
    args = parser.parse_args(argv)
    command = args.command or "status"
    if command == "apply":
        return apply_profile(args)
    if command == "animations":
        if os.geteuid() == 0:
            print("Run as your logged-in Kali desktop user, not with sudo.", file=sys.stderr)
            return 2
        state = load_state()
        if args.action == "apply":
            desktop = detect_desktop()
            messages = apply_desktop_animation_engine(desktop, "full", state)
            pid = _read_managed_picom_pid()
            if desktop == "xfce" and pid is not None and _pid_is_flash_picom(pid):
                messages.extend(install_animation_autostart())
        elif args.action == "restore":
            messages = stop_desktop_animation_engine(state)
            messages.extend(remove_animation_autostart())
        else:
            messages = desktop_animation_status()
        save_state(state)
        if not args.quiet:
            print("\n".join(messages))
        return 0
    if command == "restore":
        return restore(args)
    if command == "repair":
        return repair_desktop(args)
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
