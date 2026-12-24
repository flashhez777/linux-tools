#!/usr/bin/env python3
# FLASH_STARTUP_MANAGER_V1
"""Conservative, reversible XDG autostart and optional system-service manager.

This tool does not kill arbitrary processes, remove packages, or mass-disable
systemd units. Unknown desktop entries are review-only. Core desktop, network,
audio, input, keyring and sync components are protected from bulk changes.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pwd
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
INSTALL_ID = "FLASH_STARTUP_MANAGER_V1"
USER_STATE_RELATIVE = Path(".local/state/flash-startup-manager/state.json")
SYSTEM_SERVICE_STATE = Path("/var/lib/flash-startup-manager/services.json")

# These applications can normally be started manually. Disabling their
# autostart never uninstalls them or prevents manual launch.
OPTIONAL_APP_TOKENS = (
    "discord", "slack", "zoom", "teams", "telegram", "signal",
    "skype", "viber", "whatsapp", "spotify", "steam", "lutris",
    "heroic", "epicgameslauncher", "epic-games", "obs", "thunderbird",
    "firefox", "chromium", "google-chrome", "brave", "code",
    "visual-studio-code", "jetbrains", "parsec", "anydesk",
)

# Keep these active unless the user independently changes them. Matching is
# deliberately conservative and evaluated before optional-app matching.
PROTECTED_TOKENS = (
    "networkmanager", "nm-applet", "network", "polkit", "authentication-agent",
    "xfce4-panel", "xfce4-power-manager", "power-manager", "display-manager",
    "lightdm", "gdm", "sddm", "pipewire", "wireplumber", "pulseaudio",
    "alsa", "volume-control", "bluetooth", "bluez", "ibus", "fcitx",
    "keyboard", "input-method", "touchpad", "onboard", "orca", "screen-reader",
    "gnome-keyring", "kwallet", "keyring", "ssh-agent", "seahorse",
    "xsettings", "clipboard-manager", "flash-performance-tuner",
    "flash-process-director", "flash-hardware-scheduler", "flash-startup-manager",
)

SYNC_TOKENS = (
    "nextcloud", "dropbox", "syncthing", "megasync", "onedrive",
    "pcloud", "insync", "seafile", "owncloud",
)

GAMING_APP_TOKENS = ("steam", "lutris", "heroic", "epicgameslauncher", "epic-games")
BROWSER_IDE_TOKENS = ("firefox", "chromium", "google-chrome", "brave", "code", "visual-studio-code", "jetbrains")

OPTIONAL_SYSTEM_SERVICES = {
    "bluetooth.service": "Bluetooth device support; keep enabled when using Bluetooth peripherals.",
    "cups.service": "Printing service; keep enabled when printing locally or over the network.",
    "avahi-daemon.service": "mDNS/local-network discovery; some printers and network devices use it.",
    "ModemManager.service": "Mobile broadband modem management; needed for cellular modems.",
    "geoclue.service": "Desktop geolocation provider; some applications use it.",
    "packagekit.service": "Desktop package management backend; package frontends may need it.",
    "whoopsie.service": "Ubuntu crash-report uploader; usually not required on Kali/Debian.",
}

SYSTEM_UNIT_DENY = {
    "NetworkManager.service", "networking.service", "systemd-networkd.service",
    "systemd-resolved.service", "systemd-logind.service", "dbus.service",
    "polkit.service", "display-manager.service", "ssh.service",
    "sshd.service", "cron.service", "systemd-udevd.service",
    "systemd-journald.service", "systemd-oomd.service", "getty@.service",
    "pipewire.service", "pipewire-pulse.service", "wireplumber.service",
    "bluetooth.target", "basic.target", "multi-user.target",
}


def _entry_fields(contents: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    in_desktop_entry = False
    for raw in contents.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            in_desktop_entry = line == "[Desktop Entry]"
            continue
        if not in_desktop_entry or "=" not in line:
            continue
        key, value = line.split("=", 1)
        fields[key.strip()] = value.strip()
    return fields


def _truth(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().casefold() in {"1", "true", "yes", "on"}


def _matches_token(haystack: str, tokens: tuple[str, ...]) -> str | None:
    normalized = haystack.casefold()
    for token in tokens:
        if re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", normalized):
            return token
        # Desktop filenames often carry application IDs without separators.
        if token in {"epicgameslauncher", "visual-studio-code", "google-chrome"} and token in normalized:
            return token
    return None


def classify_desktop_entry(filename: str, contents: str) -> dict[str, Any]:
    fields = _entry_fields(contents)
    name = fields.get("Name", Path(filename).stem)
    command = fields.get("Exec", "")
    comment = fields.get("Comment", "")
    haystack = " ".join((filename, name, command, comment))
    hidden = _truth(fields.get("Hidden"), False)
    gnome_enabled = fields.get("X-GNOME-autostart-enabled")
    explicitly_disabled = hidden or (gnome_enabled is not None and not _truth(gnome_enabled, True))

    protected = _matches_token(haystack, PROTECTED_TOKENS)
    sync = _matches_token(haystack, SYNC_TOKENS)
    optional = _matches_token(haystack, OPTIONAL_APP_TOKENS)

    if explicitly_disabled:
        category = "disabled"
        reason = "Already disabled by the desktop-entry configuration."
    elif protected:
        category = "protected"
        reason = f"Core desktop/session component ({protected}); do not disable automatically."
    elif sync:
        category = "review"
        reason = f"Cloud/data synchronization component ({sync}); disabling may delay file synchronization."
    elif optional:
        category = "optional"
        if _matches_token(haystack, GAMING_APP_TOKENS):
            profile_group = "gaming"
        elif _matches_token(haystack, BROWSER_IDE_TOKENS):
            profile_group = "browsers"
        else:
            profile_group = "background"
        reason = f"Optional application ({optional}); it can be launched manually when needed."
    else:
        category = "review"
        profile_group = "review"
        reason = "Unknown startup entry; inspect its purpose before changing it."

    return {
        "filename": filename,
        "name": name,
        "exec": command,
        "hidden": hidden,
        "enabled": not explicitly_disabled,
        "category": category,
        "reason": reason,
        "eligible_for_disable": category == "optional",
        "profile_group": profile_group if category == "optional" else category,
    }


def _user_config_home(home: Path) -> Path:
    # Respect XDG_CONFIG_HOME only for the current user's own home. A custom
    # --home target (or sudo target user) must not inherit the administrator's
    # session XDG_CONFIG_HOME and accidentally write into another account.
    try:
        is_current_home = home.expanduser().resolve() == Path.home().resolve()
    except OSError:
        is_current_home = False
    using_sudo_target = os.geteuid() == 0 and bool(os.environ.get("SUDO_USER"))
    xdg_value = (
        os.environ.get("XDG_CONFIG_HOME", "")
        if is_current_home and not using_sudo_target
        else ""
    )
    if xdg_value:
        candidate = Path(xdg_value).expanduser()
        return candidate if candidate.is_absolute() else home / candidate
    return home / ".config"


def _set_owner_for_home(path: Path, home: Path) -> None:
    if os.geteuid() != 0:
        return
    try:
        owner = home.stat()
    except OSError:
        return
    current = path
    while current != home and home in current.parents:
        try:
            if current.exists():
                os.chown(current, owner.st_uid, owner.st_gid)
        except OSError:
            pass
        current = current.parent


def _default_system_autostart_dirs() -> list[Path]:
    dirs: list[Path] = []
    config_dirs = os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":")
    for item in config_dirs:
        if item:
            dirs.append(Path(item) / "autostart")
    dirs.extend((
        Path("/usr/share/gnome/autostart"),
        Path("/usr/share/xfce4/autostart"),
        Path("/usr/share/autostart"),
        Path("/etc/gnome/autostart"),
    ))
    result: list[Path] = []
    seen: set[str] = set()
    for directory in dirs:
        key = str(directory)
        if key not in seen:
            seen.add(key)
            result.append(directory)
    return result


def discover_desktop_entries(
    home: Path | str,
    system_dirs: list[Path] | None = None,
) -> list[dict[str, Any]]:
    home = Path(home).expanduser()
    config_home = _user_config_home(home)
    user_dir = config_home / "autostart"
    dirs = [user_dir, *(system_dirs if system_dirs is not None else _default_system_autostart_dirs())]
    discovered: dict[str, dict[str, Any]] = {}

    # Search in precedence order: per-user entry overrides system entries with
    # the same filename, as required by the XDG autostart lookup model.
    for directory in dirs:
        if not directory.is_dir():
            continue
        try:
            files = sorted(directory.glob("*.desktop"))
        except OSError:
            continue
        for path in files:
            if path.name in discovered or not path.is_file():
                continue
            try:
                contents = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            record = classify_desktop_entry(path.name, contents)
            record.update({
                "path": str(path),
                "source": "user" if path.parent == user_dir else "system",
                "contents": contents,
            })
            discovered[path.name] = record
    return sorted(discovered.values(), key=lambda item: (item["category"], item["name"].casefold()))


def plan_autostart_changes(
    entries: list[dict[str, Any]],
    profile: str = "gaming",
) -> dict[str, Any]:
    if profile not in {"performance", "gaming", "lean"}:
        raise ValueError(f"Unknown profile: {profile}")
    allowed_groups = {
        "performance": {"background"},
        "gaming": {"background", "gaming"},
        "lean": {"background", "gaming", "browsers"},
    }[profile]
    targets = [
        item for item in entries
        if item.get("eligible_for_disable")
        and item.get("enabled")
        and item.get("profile_group", "background") in allowed_groups
    ]
    return {
        "profile": profile,
        "disable": [
            {
                "filename": item["filename"],
                "name": item["name"],
                "source": item.get("source", "unknown"),
                "reason": item["reason"],
                "path": item.get("path", ""),
            }
            for item in targets
        ],
        "protected": sum(item.get("category") == "protected" for item in entries),
        "review": sum(item.get("category") == "review" for item in entries),
        "already_disabled": sum(item.get("category") == "disabled" for item in entries),
        "total": len(entries),
        "note": "Only known optional XDG autostart applications are selected. System services and running processes are not changed by this plan.",
    }


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _set_disabled_desktop_entry(contents: str, name: str) -> bytes:
    lines = contents.splitlines()
    result: list[str] = []
    in_desktop_entry = False
    found_section = False
    inserted_hidden = False
    inserted_gnome = False
    inserted_marker = False

    for raw in lines:
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_desktop_entry:
                if not inserted_hidden:
                    result.append("Hidden=true")
                    inserted_hidden = True
                if not inserted_gnome:
                    result.append("X-GNOME-autostart-enabled=false")
                    inserted_gnome = True
                if not inserted_marker:
                    result.append("X-FLASH-Startup-Manager=true")
                    inserted_marker = True
            in_desktop_entry = stripped == "[Desktop Entry]"
            found_section = found_section or in_desktop_entry
            result.append(raw)
            continue
        if in_desktop_entry and "=" in raw:
            key = raw.split("=", 1)[0].strip()
            if key == "Hidden":
                result.append("Hidden=true")
                inserted_hidden = True
                continue
            if key == "X-GNOME-autostart-enabled":
                result.append("X-GNOME-autostart-enabled=false")
                inserted_gnome = True
                continue
            if key == "X-FLASH-Startup-Manager":
                result.append("X-FLASH-Startup-Manager=true")
                inserted_marker = True
                continue
        result.append(raw)

    if in_desktop_entry:
        if not inserted_hidden:
            result.append("Hidden=true")
        if not inserted_gnome:
            result.append("X-GNOME-autostart-enabled=false")
        if not inserted_marker:
            result.append("X-FLASH-Startup-Manager=true")
    elif not found_section:
        result.extend((
            "[Desktop Entry]",
            f"Name=FLASH disabled: {name}",
            "Type=Application",
            "Hidden=true",
            "X-GNOME-autostart-enabled=false",
            "X-FLASH-Startup-Manager=true",
        ))
    return ("\n".join(result).rstrip() + "\n").encode("utf-8")


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _save_json(path: Path, value: dict[str, Any], mode: int = 0o600) -> None:
    payload = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    _atomic_write(path, payload, mode)


def _default_user_state(home: Path) -> Path:
    return home / USER_STATE_RELATIVE


def apply_autostart_changes(
    home: Path | str,
    entries: list[dict[str, Any]],
    profile: str = "gaming",
    state_file: Path | str | None = None,
) -> dict[str, int]:
    home = Path(home).expanduser()
    state_path = Path(state_file) if state_file else _default_user_state(home)
    state = _load_json(state_path)
    actions = state.setdefault("autostart", {})
    plan = plan_autostart_changes(entries, profile)
    disabled = 0
    skipped = 0

    user_autostart = _user_config_home(home) / "autostart"
    for item in plan["disable"]:
        target = user_autostart / item["filename"]
        try:
            current = target.read_bytes() if target.exists() else None
        except OSError:
            skipped += 1
            continue
        if current is not None:
            current_text = current.decode("utf-8", errors="replace")
            fields = _entry_fields(current_text)
            if _truth(fields.get("Hidden"), False) or (
                fields.get("X-GNOME-autostart-enabled") is not None
                and not _truth(fields.get("X-GNOME-autostart-enabled"), True)
            ):
                skipped += 1
                continue
            # Refuse to adopt an entry that another tool already owns.
            if _truth(fields.get("X-FLASH-Startup-Manager"), False) and item["filename"] not in actions:
                skipped += 1
                continue

        key = str(target)
        if key not in actions:
            actions[key] = {
                "path": key,
                "original_exists": current is not None,
                "original_b64": base64.b64encode(current).decode("ascii") if current is not None else None,
                "original_mode": stat.S_IMODE(target.stat().st_mode) if current is not None else 0o644,
                "source": item["source"],
                "name": item["name"],
                "reason": item["reason"],
                "created_at": int(time.time()),
            }
        output = _set_disabled_desktop_entry(
            current.decode("utf-8", errors="replace") if current is not None else "",
            item["name"],
        )
        try:
            _atomic_write(target, output, actions[key]["original_mode"] or 0o644)
        except OSError:
            skipped += 1
            continue
        _set_owner_for_home(target, home)
        actions[key]["applied_sha256"] = _sha256(output)
        disabled += 1

    if disabled:
        state["version"] = 1
        state["updated_at"] = int(time.time())
        _save_json(state_path, state)
        _set_owner_for_home(state_path, home)
    return {"disabled": disabled, "skipped": skipped, "planned": len(plan["disable"])}


def restore_autostart_changes(
    home: Path | str,
    state_file: Path | str | None = None,
) -> dict[str, int]:
    home = Path(home).expanduser()
    state_path = Path(state_file) if state_file else _default_user_state(home)
    state = _load_json(state_path)
    actions = state.get("autostart", {})
    restored = 0
    conflicts = 0
    missing = 0

    for key, record in list(actions.items()):
        target = Path(record.get("path", key))
        try:
            current = target.read_bytes()
        except FileNotFoundError:
            missing += 1
            actions.pop(key, None)
            continue
        except OSError:
            conflicts += 1
            continue
        if _sha256(current) != record.get("applied_sha256"):
            conflicts += 1
            continue
        try:
            if record.get("original_exists"):
                original = base64.b64decode(record.get("original_b64") or "", validate=True)
                _atomic_write(target, original, int(record.get("original_mode", 0o644)))
                _set_owner_for_home(target, home)
            else:
                target.unlink()
                _set_owner_for_home(target.parent, home)
            restored += 1
            actions.pop(key, None)
        except (OSError, ValueError):
            conflicts += 1

    if actions:
        state["autostart"] = actions
        _save_json(state_path, state)
    else:
        try:
            state_path.unlink()
        except FileNotFoundError:
            pass
    return {"restored": restored, "conflicts": conflicts, "missing": missing}


def is_optional_service(unit: str) -> bool:
    return unit in OPTIONAL_SYSTEM_SERVICES and unit not in SYSTEM_UNIT_DENY


def _systemctl_value(prop: str, unit: str, systemctl: str = "systemctl") -> str:
    try:
        completed = subprocess.run(
            [systemctl, prop, unit],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return completed.stdout.strip().splitlines()[0] if completed.stdout.strip() else "unknown"
    except (OSError, subprocess.SubprocessError, IndexError):
        return "unknown"


def optional_service_inventory(systemctl: str = "systemctl") -> list[dict[str, str]]:
    inventory = []
    for unit, reason in sorted(OPTIONAL_SYSTEM_SERVICES.items()):
        inventory.append({
            "unit": unit,
            "enabled": _systemctl_value("is-enabled", unit, systemctl),
            "active": _systemctl_value("is-active", unit, systemctl),
            "reason": reason,
            "action": "manual-review-only",
        })
    return inventory


def disable_optional_service(
    unit: str,
    state_file: Path | str = SYSTEM_SERVICE_STATE,
    systemctl: str = "systemctl",
) -> dict[str, Any]:
    if os.geteuid() != 0:
        raise PermissionError("System services require root; run this command with sudo.")
    if not is_optional_service(unit):
        raise ValueError(f"Service is not on the optional allowlist: {unit}")
    enabled = _systemctl_value("is-enabled", unit, systemctl)
    active = _systemctl_value("is-active", unit, systemctl)
    if enabled in {"unknown", "masked", "static", "indirect", "generated", "transient"}:
        raise ValueError(f"Refusing to change {unit}: systemd reports enabled state '{enabled}'.")
    if enabled == "disabled" and active != "active":
        return {"changed": False, "unit": unit, "reason": "Already disabled and inactive."}

    path = Path(state_file)
    state = _load_json(path)
    services = state.setdefault("services", {})
    if unit in services:
        raise ValueError(f"FLASH already has a recovery record for {unit}; restore it first.")
    services[unit] = {
        "was_enabled": enabled in {"enabled", "enabled-runtime", "linked", "linked-runtime"},
        "was_active": active == "active",
        "after_enabled": "disabled",
        "after_active": "inactive",
        "reason": OPTIONAL_SYSTEM_SERVICES[unit],
        "created_at": int(time.time()),
    }
    _save_json(path, state)
    try:
        completed = subprocess.run(
            [systemctl, "disable", "--now", unit],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        services.pop(unit, None)
        _save_json(path, state)
        raise RuntimeError(f"systemctl could not disable {unit}: {exc}") from exc
    if completed.returncode != 0:
        services.pop(unit, None)
        _save_json(path, state)
        raise RuntimeError((completed.stderr or completed.stdout or f"systemctl exit {completed.returncode}").strip())
    return {"changed": True, "unit": unit, "was_enabled": enabled, "was_active": active}


def restore_optional_services(
    state_file: Path | str = SYSTEM_SERVICE_STATE,
    systemctl: str = "systemctl",
) -> dict[str, int]:
    if os.geteuid() != 0:
        raise PermissionError("System services require root; run this command with sudo.")
    path = Path(state_file)
    state = _load_json(path)
    services = state.get("services", {})
    restored = 0
    conflicts = 0
    for unit, record in list(services.items()):
        if not is_optional_service(unit):
            conflicts += 1
            continue
        now_enabled = _systemctl_value("is-enabled", unit, systemctl)
        now_active = _systemctl_value("is-active", unit, systemctl)
        if now_enabled != "disabled" or now_active == "active":
            # Someone changed/restarted the service after FLASH disabled it.
            # Preserve that external decision and retain the recovery record.
            conflicts += 1
            continue
        try:
            if record.get("was_enabled") and now_enabled == "disabled":
                subprocess.run([systemctl, "enable", unit], check=True, capture_output=True, text=True, timeout=30)
            if record.get("was_active") and now_active != "active":
                subprocess.run([systemctl, "start", unit], check=True, capture_output=True, text=True, timeout=30)
            services.pop(unit, None)
            restored += 1
        except (OSError, subprocess.SubprocessError):
            conflicts += 1
    if services:
        state["services"] = services
        _save_json(path, state)
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
    return {"restored": restored, "conflicts": conflicts}


def list_user_processes(
    proc_root: Path | str = Path("/proc"),
    uid: int | None = None,
    limit: int = 25,
) -> list[dict[str, Any]]:
    proc_root = Path(proc_root)
    wanted_uid = os.getuid() if uid is None else uid
    processes: list[dict[str, Any]] = []
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return []
    for entry in entries:
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid <= 1:
            continue
        try:
            status = (entry / "status").read_text(encoding="utf-8", errors="replace")
            uid_line = next((line for line in status.splitlines() if line.startswith("Uid:")), "")
            uid_values = uid_line.split()
            process_uid = int(uid_values[1]) if len(uid_values) > 1 else -1
            if process_uid != wanted_uid:
                continue
            name_line = next((line for line in status.splitlines() if line.startswith("Name:")), "")
            name = name_line.partition(":")[2].strip() or entry.name
            rss_line = next((line for line in status.splitlines() if line.startswith("VmRSS:")), "")
            rss_kib = int(rss_line.split()[1]) if len(rss_line.split()) >= 2 else 0
            raw_cmdline = (entry / "cmdline").read_bytes()
            command = raw_cmdline.replace(b"\0", b" ").decode("utf-8", errors="replace").strip()
            processes.append({
                "pid": pid,
                "uid": process_uid,
                "name": name,
                "rss_kib": rss_kib,
                "command": command or name,
                "management": "observe-only",
            })
        except (OSError, ValueError, IndexError):
            continue
    processes.sort(key=lambda item: (item["rss_kib"], item["pid"]), reverse=True)
    return processes[:max(1, min(limit, 200))]


def _home_for_user(home_override: str | None) -> Path:
    if home_override:
        return Path(home_override).expanduser().resolve()
    sudo_user = os.environ.get("SUDO_USER")
    if os.geteuid() == 0 and sudo_user and sudo_user != "root":
        try:
            return Path(pwd.getpwnam(sudo_user).pw_dir)
        except KeyError:
            pass
    return Path.home()


def _print_payload(payload: Any, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    if isinstance(payload, dict) and "entries" in payload:
        print(f"Startup entries: {len(payload['entries'])}")
        for item in payload["entries"]:
            print(f"- [{item['category']}] {item['name']} ({item['filename']})")
            print(f"  {item['reason']}")
        return
    if isinstance(payload, dict) and "disable" in payload:
        print(f"Profile: {payload['profile']}; planned autostart disables: {len(payload['disable'])}")
        for item in payload["disable"]:
            print(f"- {item['name']} ({item['filename']}) — {item['reason']}")
        print(payload["note"])
        return
    if isinstance(payload, dict) and "processes" in payload:
        print("Top user processes by resident memory (read-only):")
        for item in payload["processes"]:
            print(f"- PID {item['pid']:>6}  {item['rss_kib']:>9} KiB  {item['name']}  {item['command'][:100]}")
        return
    print(json.dumps(payload, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Review and reversibly tune desktop autostart and optional background services."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def home_option(command_parser: argparse.ArgumentParser) -> None:
        command_parser.add_argument("--home", help="Target user home (defaults to the invoking user).")
        command_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    scan_parser = subparsers.add_parser("scan", help="Inventory desktop startup applications.")
    home_option(scan_parser)

    plan_parser = subparsers.add_parser("plan", help="Preview optional startup apps that can be deferred.")
    plan_parser.add_argument("--profile", choices=("performance", "gaming", "lean"), default="gaming")
    home_option(plan_parser)

    apply_parser = subparsers.add_parser("apply", help="Disable known optional autostart apps; does not uninstall them.")
    apply_parser.add_argument("--profile", choices=("performance", "gaming", "lean"), default="gaming")
    apply_parser.add_argument("--yes", action="store_true", help="Confirm changes without an interactive prompt.")
    home_option(apply_parser)

    restore_parser = subparsers.add_parser("restore", help="Restore startup entries changed by FLASH.")
    home_option(restore_parser)

    services_parser = subparsers.add_parser("services", help="List optional system services for manual review.")
    services_parser.add_argument("--json", action="store_true")

    disable_parser = subparsers.add_parser("service-disable", help="Disable one allowlisted optional system service.")
    disable_parser.add_argument("unit")
    disable_parser.add_argument("--yes", action="store_true", help="Confirm changes without an interactive prompt.")

    service_restore_parser = subparsers.add_parser("service-restore", help="Restore optional services changed by FLASH.")
    service_restore_parser.add_argument("--json", action="store_true")

    processes_parser = subparsers.add_parser("processes", help="Show user-owned processes by memory use; read-only.")
    processes_parser.add_argument("--top", type=int, default=25)
    processes_parser.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "scan":
            home = _home_for_user(args.home)
            entries = discover_desktop_entries(home)
            _print_payload({"home": str(home), "entries": entries}, args.json)
            return 0
        if args.command == "plan":
            home = _home_for_user(args.home)
            entries = discover_desktop_entries(home)
            _print_payload(plan_autostart_changes(entries, args.profile), args.json)
            return 0
        if args.command == "apply":
            home = _home_for_user(args.home)
            entries = discover_desktop_entries(home)
            plan = plan_autostart_changes(entries, args.profile)
            if not plan["disable"]:
                print("No known optional startup applications need changing.")
                return 0
            print(f"FLASH will defer {len(plan['disable'])} optional startup application(s); no packages will be removed.")
            if not args.yes:
                if not sys.stdin.isatty():
                    print("Refusing non-interactive changes without --yes.", file=sys.stderr)
                    return 2
                answer = input("Type APPLY to continue: ").strip()
                if answer != "APPLY":
                    print("No changes made.")
                    return 1
            result = apply_autostart_changes(home, entries, args.profile)
            _print_payload({"home": str(home), "profile": args.profile, **result}, args.json)
            return 0
        if args.command == "restore":
            home = _home_for_user(args.home)
            result = restore_autostart_changes(home)
            _print_payload({"home": str(home), **result}, args.json)
            return 3 if result["conflicts"] else 0
        if args.command == "services":
            _print_payload({"services": optional_service_inventory()}, args.json)
            return 0
        if args.command == "service-disable":
            if not is_optional_service(args.unit):
                raise ValueError(f"Service is not on the allowlist: {args.unit}")
            print(f"{args.unit}: {OPTIONAL_SYSTEM_SERVICES[args.unit]}")
            if not args.yes:
                if not sys.stdin.isatty():
                    print("Refusing non-interactive changes without --yes.", file=sys.stderr)
                    return 2
                answer = input(f"Type the exact unit name ({args.unit}) to disable it: ").strip()
                if answer != args.unit:
                    print("No changes made.")
                    return 1
            _print_payload(disable_optional_service(args.unit))
            return 0
        if args.command == "service-restore":
            result = restore_optional_services()
            _print_payload(result, args.json)
            return 3 if result["conflicts"] else 0
        if args.command == "processes":
            process_uid = os.getuid()
            sudo_user = os.environ.get("SUDO_USER")
            if os.geteuid() == 0 and sudo_user and sudo_user != "root":
                try:
                    process_uid = pwd.getpwnam(sudo_user).pw_uid
                except KeyError:
                    pass
            _print_payload({"processes": list_user_processes(uid=process_uid, limit=args.top)}, args.json)
            return 0
    except (OSError, ValueError, RuntimeError, PermissionError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
