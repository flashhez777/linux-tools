#!/usr/bin/env python3
# FLASH_WINDOWS_GAMING_KALI_V1
"""FLASH Windows game compatibility and Linux input-device diagnostics."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

APP_VERSION = "1.0.0"
SAFE_PREFIX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
DEFAULT_PREFIX = "default"
STATE_ROOT = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "flash-windows-gaming-kali"
PREFIX_ROOT = STATE_ROOT / "prefixes"

OPTIONAL_COMMANDS = (
    "wine", "wineboot", "winecfg", "winetricks", "steam", "lutris", "heroic",
    "flatpak", "vulkaninfo", "glxinfo", "gamemoderun", "mangohud", "gamescope",
    "evtest", "sdl2-jstest", "jstest", "lsusb", "bluetoothctl", "nvidia-smi",
)
KERNEL_INPUT_MODULES = (
    "hid", "usbhid", "hid_generic", "xpad", "hid_playstation", "hid_nintendo",
    "hid_logitech_hidpp", "hid_steam", "hid_sony", "joydev",
)


def run_command(command: Sequence[str], *, env: dict[str, str] | None = None,
                timeout: int = 120) -> subprocess.CompletedProcess[str]:
    """Run an argument vector without a shell."""
    return subprocess.run(list(command), env=env, text=True, capture_output=True,
                          check=False, timeout=timeout)


def parse_input_devices(contents: str) -> list[dict[str, Any]]:
    """Parse /proc/bus/input/devices without reading input event data."""
    found: list[dict[str, Any]] = []
    for block in re.split(r"\n\s*\n", contents.strip()):
        if not block.strip():
            continue
        name_match = re.search(r'^N:\s+Name="(.*)"\s*$', block, re.MULTILINE)
        handler_match = re.search(r"^H:\s+Handlers=(.*)$", block, re.MULTILINE)
        if not name_match:
            continue
        handlers = handler_match.group(1).split() if handler_match else []
        lower = block.lower()
        if any(token.startswith(("event", "js")) for token in handlers):
            if "mouse" in lower:
                kind = "mouse"
            elif "keyboard" in lower or "kbd" in lower:
                kind = "keyboard"
            elif "touch" in lower:
                kind = "touchscreen/touchpad"
            elif any(token.startswith("js") for token in handlers) or any(
                term in name_match.group(1).lower()
                for term in ("controller", "gamepad", "joystick", "wheel")
            ):
                kind = "controller/joystick"
            else:
                kind = "input device"
            found.append({"name": name_match.group(1), "handlers": handlers, "type": kind})
    return found


def input_device_report(proc_path: Path = Path("/proc/bus/input/devices"),
                        input_root: Path = Path("/dev/input"),
                        sys_hidraw_root: Path = Path("/sys/class/hidraw"),
                        modules_root: Path = Path("/sys/module")) -> dict[str, Any]:
    """Return metadata-only USB/Bluetooth/HID/input diagnostics."""
    try:
        contents = proc_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        contents = ""
    nodes: list[dict[str, str]] = []
    for category in ("by-id", "by-path"):
        directory = input_root / category
        if directory.is_dir():
            for item in sorted(directory.iterdir()):
                try:
                    nodes.append({"name": item.name, "path": str(item),
                                  "target": str(item.resolve(strict=True))})
                except OSError:
                    continue
    hidraw: list[dict[str, str]] = []
    if sys_hidraw_root.is_dir():
        for entry in sorted(sys_hidraw_root.glob("hidraw*")):
            node = Path("/dev") / entry.name
            device_name = "unknown"
            for candidate in (entry / "device" / "name", entry / "device" / "device" / "name"):
                try:
                    device_name = candidate.read_text(encoding="utf-8", errors="replace").strip()
                    if device_name:
                        break
                except OSError:
                    pass
            hidraw.append({"node": str(node), "name": device_name})
    modules = [name for name in KERNEL_INPUT_MODULES if (modules_root / name).exists()]
    usb_devices: list[str] = []
    if shutil.which("lsusb"):
        usb = run_command([shutil.which("lsusb") or "lsusb"], timeout=10)
        if usb.returncode == 0:
            usb_devices = [line.strip() for line in usb.stdout.splitlines() if line.strip()]
    bluetooth_devices: list[str] = []
    if shutil.which("bluetoothctl"):
        bluetooth = run_command([shutil.which("bluetoothctl") or "bluetoothctl", "devices"], timeout=10)
        if bluetooth.returncode == 0:
            bluetooth_devices = [line.strip() for line in bluetooth.stdout.splitlines() if line.strip()]
    sdl_devices: list[str] = []
    if shutil.which("sdl2-jstest"):
        sdl = run_command([shutil.which("sdl2-jstest") or "sdl2-jstest", "--list"], timeout=10)
        if sdl.returncode == 0:
            sdl_devices = [line.strip() for line in sdl.stdout.splitlines() if line.strip()]
    return {
        "input_devices": parse_input_devices(contents),
        "persistent_input_nodes": nodes,
        "hidraw_devices": hidraw,
        "usb_devices": usb_devices,
        "bluetooth_devices": bluetooth_devices,
        "sdl_gamepad_devices": sdl_devices,
        "loaded_input_modules": modules,
        "note": "Metadata only: FLASH does not record keystrokes, button presses, HID reports, device serials or raw input streams.",
    }


def command_status() -> dict[str, str | None]:
    return {name: shutil.which(name) for name in OPTIONAL_COMMANDS}


def detect_os() -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                result[key] = value.strip().strip('"')
    except OSError:
        pass
    return {"id": result.get("ID", "unknown"),
            "pretty_name": result.get("PRETTY_NAME", "unknown")}


def build_status() -> dict[str, Any]:
    return {
        "version": APP_VERSION,
        "os": detect_os(),
        "architecture": os.uname().machine if hasattr(os, "uname") else "unknown",
        "commands": command_status(),
        "input": input_device_report(),
        "prefix_root": str(PREFIX_ROOT),
        "limits": [
            "Wine/Proton translates Windows user-mode APIs; it is not a Windows NT kernel emulator.",
            "Windows kernel drivers and kernel-mode anti-cheat are not loaded by Wine/Proton.",
            "Hardware support is provided by Linux kernel drivers, udev, HIDAPI, evdev and SDL; device-specific support varies.",
        ],
    }


def validate_prefix_name(name: str) -> str:
    if not isinstance(name, str) or not SAFE_PREFIX.fullmatch(name):
        raise ValueError("Prefix name must be 1–32 safe letters, numbers, dots, underscores or hyphens.")
    return name


def prefix_path(name: str = DEFAULT_PREFIX) -> Path:
    return PREFIX_ROOT / validate_prefix_name(name)


def initialize_prefix(name: str = DEFAULT_PREFIX, *, install_graphics: bool = True) -> str:
    prefix = prefix_path(name)
    if prefix.is_symlink():
        raise RuntimeError(f"Refusing to use a symbolic-link prefix: {prefix}")
    wineboot = shutil.which("wineboot")
    if not wineboot:
        raise RuntimeError("wineboot is not installed. Run the FLASH installer first.")
    prefix.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(prefix, 0o700)
    env = os.environ.copy()
    env["WINEPREFIX"] = str(prefix)
    if not (prefix / "system.reg").exists():
        env["WINEARCH"] = "win64"
    result = run_command([wineboot, "-u"], env=env, timeout=180)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"wineboot failed: {detail or result.returncode}")
    messages = [f"Initialized 64-bit Wine prefix: {prefix}"]
    winetricks = shutil.which("winetricks")
    if install_graphics and winetricks:
        graphics = run_command([winetricks, "-q", "dxvk", "vkd3d"], env=env, timeout=900)
        if graphics.returncode == 0:
            messages.append("Configured DXVK and VKD3D in this FLASH-owned prefix.")
        else:
            detail = (graphics.stderr or graphics.stdout).strip()
            messages.append("WARNING: DXVK/VKD3D setup did not complete; the Wine prefix remains initialized. "
                            + (detail[-500:] if detail else "Check winetricks output."))
    elif install_graphics:
        messages.append("winetricks is unavailable; DXVK/VKD3D were not installed.")
    return "\n".join(messages)


def build_game_environment(name: str = DEFAULT_PREFIX, *, performance: bool = False,
                           mangohud: bool = False, fps_limit: int = 0,
                           extra_env: dict[str, str] | None = None) -> tuple[dict[str, str], list[str]]:
    if isinstance(fps_limit, bool) or not isinstance(fps_limit, int) or not (fps_limit == 0 or 15 <= fps_limit <= 360):
        raise ValueError("FPS limit must be 0 (unlimited) or an integer between 15 and 360.")
    env = os.environ.copy()
    env["WINEPREFIX"] = str(prefix_path(name))
    env["WINEDEBUG"] = "-all"
    env["DXVK_LOG_LEVEL"] = "none"
    env["VKD3D_DEBUG"] = "none"
    env.setdefault("MESA_SHADER_CACHE_MAX_SIZE", "4G")
    env.setdefault("__GL_SHADER_DISK_CACHE", "1")
    requested: list[str] = []
    if performance:
        requested.append("gamemoderun")
    if mangohud or fps_limit:
        requested.append("mangohud")
        env["MANGOHUD"] = "1"
        if fps_limit:
            env["MANGOHUD_CONFIG"] = f"fps_limit={fps_limit},no_display=0"
    if extra_env:
        for key, value in extra_env.items():
            if not re.fullmatch(r"[A-Z0-9_]{1,64}", key) or "\x00" in value:
                raise ValueError("Invalid environment override.")
            env[key] = value
    return env, requested


def launch_game(program: str, arguments: Sequence[str], *, name: str = DEFAULT_PREFIX,
                performance: bool = False, mangohud: bool = False,
                gamescope: bool = False, fps_limit: int = 0,
                dry_run: bool = False) -> int:
    prefix = prefix_path(name)
    if not prefix.is_dir() or prefix.is_symlink():
        raise RuntimeError(f"Wine prefix does not exist or is unsafe: {prefix}. Run 'init' first.")
    executable = Path(program).expanduser()
    if not executable.is_absolute():
        executable = Path.cwd() / executable
    executable = executable.resolve()
    if not executable.is_file() or executable.suffix.lower() != ".exe":
        raise ValueError("Program must be an existing Windows .exe file.")
    env, requested = build_game_environment(name, performance=performance,
                                             mangohud=mangohud, fps_limit=fps_limit)
    missing = [command for command in requested if not shutil.which(command)]
    wine = shutil.which("wine")
    if not wine:
        missing.append("wine")
    gamescope_bin = shutil.which("gamescope") if gamescope else None
    if gamescope and not gamescope_bin:
        missing.append("gamescope")
    if missing and not dry_run:
        raise RuntimeError("Required launch tools are not installed: " + ", ".join(missing))
    command: list[str] = [wine or "wine", str(executable), *arguments]
    if performance:
        command.insert(0, shutil.which("gamemoderun") or "gamemoderun")
    if mangohud or fps_limit:
        command.insert(0, shutil.which("mangohud") or "mangohud")
    if gamescope:
        command = [gamescope_bin or "gamescope", "--", *command]
    if dry_run:
        print(json.dumps({"command": command, "missing_tools": missing, "environment": {
            key: env[key] for key in ("WINEPREFIX", "WINEDEBUG", "DXVK_LOG_LEVEL",
                                      "VKD3D_DEBUG", "MESA_SHADER_CACHE_MAX_SIZE", "MANGOHUD",
                                      "MANGOHUD_CONFIG") if key in env}}, indent=2))
        return 0
    return subprocess.call(command, env=env)


def print_json_or_text(value: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, indent=2))
        return
    if isinstance(value, dict) and "input_devices" in value:
        print("FLASH // INPUT & HID DEVICES")
        for device in value["input_devices"]:
            print(f"- [{device['type']}] {device['name']} ({', '.join(device['handlers'])})")
        if not value["input_devices"]:
            print("- No input devices were reported by /proc/bus/input/devices.")
        print("\nHID raw nodes:")
        for device in value["hidraw_devices"]:
            print(f"- {device['node']}: {device['name']}")
        for title, key in (("USB devices", "usb_devices"), ("Bluetooth devices", "bluetooth_devices"),
                           ("SDL gamepad devices", "sdl_gamepad_devices")):
            print(f"\n{title}:")
            for item in value[key]:
                print(f"- {item}")
            if not value[key]:
                print("- none reported / diagnostic utility unavailable")
        print("\nLoaded input modules: " + (", ".join(value["loaded_input_modules"]) or "none reported"))
        print("\n" + value["note"])
        return
    print(json.dumps(value, indent=2))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Windows game compatibility and HID diagnostics for Kali Linux")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="Report Wine, Vulkan, GPU tools and input-device stack")
    sub.add_parser("controllers", help="List USB/Bluetooth/HID and input devices without reading input events")
    init = sub.add_parser("init", help="Initialize a managed 64-bit Wine prefix and install DXVK/VKD3D")
    init.add_argument("--prefix", default=DEFAULT_PREFIX)
    init.add_argument("--no-graphics", action="store_true")
    run = sub.add_parser("run", help="Launch a Windows .exe in a managed Wine prefix")
    run.add_argument("--prefix", default=DEFAULT_PREFIX)
    run.add_argument("--performance", action="store_true", help="Use GameMode")
    run.add_argument("--mangohud", action="store_true", help="Show MangoHud overlay")
    run.add_argument("--gamescope", action="store_true", help="Wrap the game in Gamescope")
    run.add_argument("--fps-limit", type=int, default=0)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("program")
    run.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    try:
        if args.action == "status":
            print_json_or_text(build_status(), args.json)
            return 0
        if args.action == "controllers":
            print_json_or_text(input_device_report(), args.json)
            return 0
        if args.action == "init":
            print(initialize_prefix(args.prefix, install_graphics=not args.no_graphics))
            return 0
        if args.action == "run":
            return launch_game(args.program, args.arguments, name=args.prefix,
                               performance=args.performance, mangohud=args.mangohud,
                               gamescope=args.gamescope, fps_limit=args.fps_limit,
                               dry_run=args.dry_run)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
