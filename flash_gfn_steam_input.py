#!/usr/bin/env python3
# FLASH_GFN_STEAM_INPUT_V1
"""Safe per-user Steam Input integration for FLASH GeForce NOW browser sessions."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

SHORTCUT_NAME = "FLASH GeForce NOW (Steam Input)"
SHORTCUT_TAG = "FLASH_GFN_STEAM_INPUT_V1"
SHORTCUT_LAUNCH_OPTIONS = "--steam-browser"
STEAM_FLATPAK_ID = "com.valvesoftware.Steam"
MAX_VDF_BYTES = 32 * 1024 * 1024
MAX_VDF_DEPTH = 64

TYPE_OBJECT = 0
TYPE_STRING = 1
TYPE_INT32 = 2
TYPE_FLOAT32 = 3
TYPE_POINTER = 4
TYPE_WIDE_STRING = 5
TYPE_COLOR = 6
TYPE_UINT64 = 7
TYPE_END = 8


@dataclass(frozen=True)
class BinaryAtom:
    """A typed binary-VDF scalar whose original VDF type must be preserved."""

    type_code: int
    value: Any


def _read_cstring(data: bytes, offset: int) -> tuple[str, int]:
    end = data.find(b"\\x00", offset)
    if end < 0:
        raise ValueError("Binary VDF contains a truncated null-terminated string.")
    try:
        value = data[offset:end].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Binary VDF contains an invalid UTF-8 key/string.") from exc
    return value, end + 1


def _read_wide_string(data: bytes, offset: int) -> tuple[str, int]:
    end = offset
    while end + 1 < len(data):
        if data[end:end + 2] == b"\\x00\\x00":
            try:
                value = data[offset:end].decode("utf-16le")
            except UnicodeDecodeError as exc:
                raise ValueError("Binary VDF contains an invalid UTF-16 string.") from exc
            return value, end + 2
        end += 2
    raise ValueError("Binary VDF contains a truncated wide string.")


def _parse_map(data: bytes, offset: int, depth: int) -> tuple[dict[str, Any], int]:
    if depth > MAX_VDF_DEPTH:
        raise ValueError("Binary VDF nesting exceeds the safety limit.")
    result: dict[str, Any] = {}
    while True:
        if offset >= len(data):
            raise ValueError("Binary VDF map is truncated before its end marker.")
        type_code = data[offset]
        offset += 1
        if type_code == TYPE_END:
            return result, offset
        key, offset = _read_cstring(data, offset)
        if key in result:
            raise ValueError(f"Binary VDF contains duplicate key {key!r}; refusing an ambiguous edit.")
        if type_code == TYPE_OBJECT:
            value, offset = _parse_map(data, offset, depth + 1)
        elif type_code == TYPE_STRING:
            value, offset = _read_cstring(data, offset)
        elif type_code == TYPE_INT32:
            if offset + 4 > len(data):
                raise ValueError("Binary VDF contains a truncated 32-bit integer.")
            value = struct.unpack_from("<I", data, offset)[0]
            offset += 4
        elif type_code == TYPE_FLOAT32:
            if offset + 4 > len(data):
                raise ValueError("Binary VDF contains a truncated 32-bit float.")
            value = BinaryAtom(type_code, struct.unpack_from("<f", data, offset)[0])
            offset += 4
        elif type_code in (TYPE_POINTER, TYPE_COLOR):
            if offset + 4 > len(data):
                raise ValueError("Binary VDF contains a truncated 32-bit scalar.")
            value = BinaryAtom(type_code, data[offset:offset + 4])
            offset += 4
        elif type_code == TYPE_WIDE_STRING:
            wide, offset = _read_wide_string(data, offset)
            value = BinaryAtom(type_code, wide)
        elif type_code == TYPE_UINT64:
            if offset + 8 > len(data):
                raise ValueError("Binary VDF contains a truncated 64-bit integer.")
            value = BinaryAtom(type_code, struct.unpack_from("<Q", data, offset)[0])
            offset += 8
        else:
            raise ValueError(f"Binary VDF uses unsupported value type 0x{type_code:02x}.")
        result[key] = value


def decode_binary_vdf(data: bytes) -> dict[str, Any]:
    """Decode Valve's binary KeyValues format without discarding unknown fields."""
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("Binary VDF input must be bytes.")
    if not data or len(data) > MAX_VDF_BYTES:
        raise ValueError("Binary VDF is empty or exceeds the 32 MiB safety limit.")
    if data[0] != TYPE_OBJECT:
        raise ValueError("Binary VDF root is not an object.")
    root_name, offset = _read_cstring(bytes(data), 1)
    root, offset = _parse_map(bytes(data), offset, 0)
    if offset != len(data):
        raise ValueError("Binary VDF contains unexpected trailing data.")
    return {root_name: root}


def _encode_cstring(value: str) -> bytes:
    if not isinstance(value, str) or "\\x00" in value:
        raise ValueError("Binary VDF keys and strings must be text without NUL characters.")
    return value.encode("utf-8") + b"\\x00"


def _encode_map(value: Mapping[str, Any], depth: int = 0) -> bytes:
    if depth > MAX_VDF_DEPTH:
        raise ValueError("Binary VDF nesting exceeds the safety limit.")
    chunks: list[bytes] = []
    for key, item in value.items():
        key_bytes = _encode_cstring(str(key))
        if isinstance(item, Mapping):
            chunks.extend((bytes([TYPE_OBJECT]), key_bytes, _encode_map(item, depth + 1)))
        elif isinstance(item, str):
            chunks.extend((bytes([TYPE_STRING]), key_bytes, _encode_cstring(item)))
        elif isinstance(item, bool):
            chunks.extend((bytes([TYPE_INT32]), key_bytes, struct.pack("<I", int(item))))
        elif isinstance(item, int):
            chunks.extend((bytes([TYPE_INT32]), key_bytes, struct.pack("<I", item & 0xFFFFFFFF)))
        elif isinstance(item, BinaryAtom):
            type_code = item.type_code
            if type_code == TYPE_FLOAT32:
                payload = struct.pack("<f", float(item.value))
            elif type_code in (TYPE_POINTER, TYPE_COLOR):
                payload = bytes(item.value)
                if len(payload) != 4:
                    raise ValueError(f"Binary VDF type 0x{type_code:02x} must contain four bytes.")
            elif type_code == TYPE_WIDE_STRING:
                if not isinstance(item.value, str) or "\\x00" in item.value:
                    raise ValueError("Invalid binary VDF wide string.")
                payload = item.value.encode("utf-16le") + b"\\x00\\x00"
            elif type_code == TYPE_UINT64:
                payload = struct.pack("<Q", int(item.value))
            else:
                raise ValueError(f"Unsupported preserved binary VDF type 0x{type_code:02x}.")
            chunks.extend((bytes([type_code]), key_bytes, payload))
        else:
            raise ValueError(f"Unsupported binary VDF value for key {key!r}: {type(item).__name__}.")
    chunks.append(bytes([TYPE_END]))
    return b"".join(chunks)


def encode_binary_vdf(root: Mapping[str, Any]) -> bytes:
    if not isinstance(root, Mapping) or len(root) != 1:
        raise ValueError("Binary VDF root must contain exactly one named object.")
    name, value = next(iter(root.items()))
    if not isinstance(value, Mapping):
        raise ValueError("Binary VDF root value must be an object.")
    result = bytes([TYPE_OBJECT]) + _encode_cstring(str(name)) + _encode_map(value)
    if len(result) > MAX_VDF_BYTES:
        raise ValueError("Encoded binary VDF exceeds the 32 MiB safety limit.")
    return result


def _quote(path: str | Path) -> str:
    value = str(path)
    if "\\x00" in value or "\\n" in value or "\\r" in value:
        raise ValueError("Steam shortcut paths cannot contain NUL or newline characters.")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def compute_shortcut_app_id(exe: str, app_name: str = SHORTCUT_NAME) -> int:
    """Match Steam/ProtonUp's CRC32 shortcut ID algorithm, including signed storage."""
    unsigned = (zlib.crc32((exe + app_name).encode("utf-8")) | 0x80000000) & 0xFFFFFFFF
    return unsigned - 0x100000000 if unsigned >= 0x80000000 else unsigned


def build_steam_launch_uri(app_id: int) -> str:
    return f"steam://rungameid/{int(app_id) & 0xFFFFFFFF}"


def _steam_roots(home: Path, environ: Mapping[str, str]) -> list[Path]:
    candidates: list[Path] = []
    override = environ.get("STEAM_DIR")
    if override:
        candidates.append(Path(override))
    data_home = Path(environ.get("XDG_DATA_HOME", str(home / ".local/share")))
    candidates.extend([
        data_home / "Steam",
        home / ".steam/steam",
        home / ".steam/root",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
        home / ".var/app/com.valvesoftware.Steam/data/Steam",
    ])
    result: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        if (resolved / "userdata").is_dir() and str(resolved) not in seen:
            result.append(resolved)
            seen.add(str(resolved))
    return result


def _account_configs(roots: Iterable[Path]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        userdata = root / "userdata"
        try:
            accounts = sorted(
                (entry for entry in userdata.iterdir() if entry.is_dir() and entry.name.isdigit()),
                key=lambda entry: entry.name,
            )
        except OSError:
            continue
        for account in accounts:
            config = account / "config"
            if config.is_dir():
                found.append(config)
    return found


def _steam_is_running() -> bool:
    proc = Path("/proc")
    try:
        entries = list(proc.iterdir())
    except OSError:
        return False
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            command = (entry / "comm").read_text(encoding="utf-8").strip().lower()
        except OSError:
            continue
        if command in {"steam", "steamwebhelper", "steam-runtime"}:
            return True
    return False


def _load_shortcuts(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link Steam shortcuts file: {path}")
    if not path.exists():
        return {"shortcuts": {}}
    if not path.is_file():
        raise RuntimeError(f"Steam shortcuts path is not a regular file: {path}")
    try:
        root = decode_binary_vdf(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Could not safely parse {path}; no Steam data was changed: {exc}") from exc
    shortcuts = root.get("shortcuts")
    if shortcuts is None:
        root["shortcuts"] = {}
    elif not isinstance(shortcuts, dict):
        raise RuntimeError(f"{path} has an invalid 'shortcuts' object; refusing to overwrite it.")
    return root


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.parent.is_symlink():
        raise RuntimeError(f"Refusing to write through a symbolic link: {path}")
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.flash-", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    except Exception:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _entry_is_managed(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    tags = entry.get("tags", {})
    return isinstance(tags, dict) and SHORTCUT_TAG in {str(value) for value in tags.values()}


def find_managed_shortcut(shortcuts: Mapping[str, Any]) -> dict[str, Any] | None:
    for entry in shortcuts.values():
        if _entry_is_managed(entry):
            return entry
    return None


def _build_shortcut(launcher: Path) -> dict[str, Any]:
    exe = _quote(launcher)
    start_dir = _quote(launcher.parent)
    app_id = compute_shortcut_app_id(exe, SHORTCUT_NAME)
    return {
        "appid": app_id,
        "AppName": SHORTCUT_NAME,
        "Exe": exe,
        "StartDir": start_dir,
        "icon": "",
        "ShortcutPath": "",
        "LaunchOptions": SHORTCUT_LAUNCH_OPTIONS,
        "IsHidden": 0,
        "AllowDesktopConfig": 1,
        "AllowOverlay": 1,
        "OpenVR": 0,
        "Devkit": 0,
        "DevkitGameID": "",
        "DevkitOverrideAppID": 0,
        "LastPlayTime": 0,
        "FlatpakAppID": "",
        "tags": {"0": SHORTCUT_TAG},
    }


def _next_shortcut_key(shortcuts: Mapping[str, Any]) -> str:
    numeric = [int(key) for key in shortcuts if str(key).isdigit()]
    return str(max(numeric, default=-1) + 1)


def install_steam_input_shortcut(
    launcher: str | Path,
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    steam_roots: Iterable[str | Path] | None = None,
    steam_running: bool | None = None,
) -> str:
    """Add FLASH as a non-Steam title so Steam Input can map the browser session."""
    home_path = Path(home) if home is not None else Path.home()
    environment = dict(os.environ if environ is None else environ)
    launcher_path = Path(launcher)
    if not launcher_path.is_absolute():
        launcher_path = launcher_path.resolve()
    if launcher_path.is_symlink() or not launcher_path.is_file() or not os.access(launcher_path, os.X_OK):
        raise RuntimeError(f"FLASH Steam Input launcher must be an executable regular file: {launcher_path}")

    running = _steam_is_running() if steam_running is None else bool(steam_running)
    if running:
        raise RuntimeError("Close Steam completely before changing shortcuts.vdf, then rerun the FLASH Steam Input setup. Steam can overwrite shortcut files while it is running.")

    roots = (
        [Path(item).resolve() for item in steam_roots]
        if steam_roots is not None
        else _steam_roots(home_path, environment)
    )
    configs = _account_configs(roots)
    if not roots or not configs:
        raise RuntimeError("Steam installation/user profile was not found. Install Steam and sign in once, then rerun this setup.")

    shortcut = _build_shortcut(launcher_path)
    changed = 0
    present = 0
    for config_dir in configs:
        path = config_dir / "shortcuts.vdf"
        root = _load_shortcuts(path)
        shortcuts = root["shortcuts"]
        managed = find_managed_shortcut(shortcuts)
        if managed is not None:
            if (
                managed.get("AppName") == shortcut["AppName"]
                and managed.get("Exe") == shortcut["Exe"]
                and managed.get("LaunchOptions") == shortcut["LaunchOptions"]
            ):
                present += 1
                continue
            # A FLASH-owned shortcut is updated in place; every other library entry
            # and per-game shortcut remains untouched.
            managed.clear()
            managed.update(shortcut)
            changed += 1
        else:
            key = _next_shortcut_key(shortcuts)
            # Refuse an AppID collision with an entry not managed by FLASH.
            existing_ids = {
                int(entry.get("appid", 0)) & 0xFFFFFFFF
                for entry in shortcuts.values() if isinstance(entry, dict)
            }
            if (int(shortcut["appid"]) & 0xFFFFFFFF) in existing_ids:
                raise RuntimeError(f"Steam shortcut AppID collision in {path}; no entry was overwritten.")
            shortcuts[key] = shortcut
            changed += 1
        _atomic_write(path, encode_binary_vdf(root))

    if changed:
        return (
            f"Added/updated FLASH GeForce NOW (Steam Input) in {changed} Steam user profile(s). "
            "Restart Steam, then launch it from the Steam Library to activate the per-game Steam Input layout."
        )
    return f"FLASH GeForce NOW (Steam Input) is already present in {present} Steam user profile(s)."


def remove_steam_input_shortcut(
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    steam_roots: Iterable[str | Path] | None = None,
    steam_running: bool | None = None,
) -> str:
    """Remove only FLASH-tagged shortcut entries; never rewrite other library items."""
    running = _steam_is_running() if steam_running is None else bool(steam_running)
    if running:
        raise RuntimeError("Close Steam completely before changing shortcuts.vdf, then rerun the FLASH Steam Input removal.")

    home_path = Path(home) if home is not None else Path.home()
    environment = dict(os.environ if environ is None else environ)
    roots = (
        [Path(item).resolve() for item in steam_roots]
        if steam_roots is not None
        else _steam_roots(home_path, environment)
    )
    configs = _account_configs(roots)
    removed = 0
    for config_dir in configs:
        path = config_dir / "shortcuts.vdf"
        if not path.exists():
            continue
        root = _load_shortcuts(path)
        shortcuts = root["shortcuts"]
        retained = {
            key: value for key, value in shortcuts.items()
            if not _entry_is_managed(value)
        }
        count = len(shortcuts) - len(retained)
        if count:
            root["shortcuts"] = retained
            _atomic_write(path, encode_binary_vdf(root))
            removed += count
    return f"Removed {removed} FLASH Steam Input shortcut entry/entries; all unrelated Steam shortcuts were preserved."


def steam_input_shortcut_app_id(
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    steam_roots: Iterable[str | Path] | None = None,
) -> int:
    """Return the Steam shortcut AppID used by the managed GeForce NOW entry."""
    home_path = Path(home) if home is not None else Path.home()
    environment = dict(os.environ if environ is None else environ)
    roots = (
        [Path(item).resolve() for item in steam_roots]
        if steam_roots is not None
        else _steam_roots(home_path, environment)
    )
    for config_dir in _account_configs(roots):
        path = config_dir / "shortcuts.vdf"
        if not path.exists():
            continue
        root = _load_shortcuts(path)
        entry = find_managed_shortcut(root.get("shortcuts", {}))
        if entry:
            return int(entry.get("appid", 0)) & 0xFFFFFFFF
    raise RuntimeError("FLASH GeForce NOW Steam Input shortcut is not installed. Run --steam-input-install first.")


def steam_input_shortcut_status(
    *,
    home: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    steam_roots: Iterable[str | Path] | None = None,
) -> str:
    home_path = Path(home) if home is not None else Path.home()
    environment = dict(os.environ if environ is None else environ)
    roots = (
        [Path(item).resolve() for item in steam_roots]
        if steam_roots is not None
        else _steam_roots(home_path, environment)
    )
    configs = _account_configs(roots)
    found = 0
    app_ids: set[int] = set()
    for config_dir in configs:
        path = config_dir / "shortcuts.vdf"
        if not path.exists():
            continue
        root = _load_shortcuts(path)
        entry = find_managed_shortcut(root.get("shortcuts", {}))
        if entry:
            found += 1
            app_ids.add(int(entry.get("appid", 0)) & 0xFFFFFFFF)
    if not roots:
        return "Steam installation was not found."
    if found:
        app_id = min(app_ids) if app_ids else 0
        return (
            f"FLASH GeForce NOW Steam Input shortcut is installed in {found} Steam user profile(s). "
            f"Launch URI: {build_steam_launch_uri(app_id)}. Steam must launch the browser for its per-game controller layout to apply."
        )
    return "FLASH GeForce NOW Steam Input shortcut is not installed."


def launch_steam_input_shortcut(
    app_id: int,
    *,
    popen: Any = subprocess.Popen,
    which: Any = shutil.which,
) -> str:
    """Ask the installed Steam client to launch the managed non-Steam browser shortcut."""
    uri = build_steam_launch_uri(app_id)
    steam = which("steam")
    flatpak = which("flatpak")
    xdg_open = which("xdg-open")
    if steam:
        command = [steam, uri]
    elif flatpak:
        check = subprocess.run(
            [flatpak, "info", STEAM_FLATPAK_ID],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if check.returncode != 0:
            raise RuntimeError("Steam is not available as a host command or installed Flatpak.")
        command = [flatpak, "run", STEAM_FLATPAK_ID, uri]
    elif xdg_open:
        command = [xdg_open, uri]
    else:
        raise RuntimeError("Steam launcher was not found. Install Steam and sign in before launching this shortcut.")
    popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return f"Requested Steam to launch FLASH GeForce NOW with Steam Input: {uri}"


def is_steam_input_running() -> bool:
    return _steam_is_running()


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Manage FLASH GeForce NOW's Steam Input shortcut.")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--install", action="store_true")
    actions.add_argument("--remove", action="store_true")
    actions.add_argument("--status", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.install:
            launcher = shutil.which("flash-geforce-now-kali")
            if not launcher:
                raise RuntimeError("flash-geforce-now-kali was not found in PATH.")
            print(install_steam_input_shortcut(launcher))
        elif args.remove:
            print(remove_steam_input_shortcut())
        else:
            print(steam_input_shortcut_status())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"[FLASH][STEAM INPUT][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
