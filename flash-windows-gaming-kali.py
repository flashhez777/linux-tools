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
import time
from pathlib import Path
from typing import Any, Sequence

APP_VERSION = "1.2.0"
SAFE_PREFIX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
DEFAULT_PREFIX = "default"
STATE_ROOT = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "flash-windows-gaming-kali"
PREFIX_ROOT = STATE_ROOT / "prefixes"

OPTIONAL_COMMANDS = (
    "wine", "wineboot", "winecfg", "winetricks", "steam", "lutris", "heroic",
    "flatpak", "vulkaninfo", "glxinfo", "gamemoderun", "mangohud", "gamescope",
    "evtest", "sdl2-jstest", "jstest", "lsusb", "bluetoothctl", "nvidia-smi", "umu-run", "protontricks",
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


def _optional_probe_lines(command: Sequence[str], *, timeout: int = 3) -> list[str]:
    """Run a best-effort diagnostic probe; optional hardware tools must never abort the UI."""
    try:
        result = run_command(command, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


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
    lsusb = shutil.which("lsusb")
    if lsusb:
        usb_devices = _optional_probe_lines([lsusb])
    bluetooth_devices: list[str] = []
    bluetoothctl = shutil.which("bluetoothctl")
    if bluetoothctl:
        bluetooth_devices = _optional_probe_lines([bluetoothctl, "devices"])
    sdl_devices: list[str] = []
    sdl_jstest = shutil.which("sdl2-jstest")
    if sdl_jstest:
        sdl_devices = _optional_probe_lines([sdl_jstest, "--list"])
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



ENGINE_PROFILES = (
 {"key":"unreal","name":"Unreal Engine","graphics_apis":["Direct3D 11","Direct3D 12","Vulkan"],"translation_path":"D3D11 to DXVK; D3D12 to VKD3D-Proton; Vulkan native.","support_level":"varies","caveats":"Game build, launcher, anti-cheat, media, ray tracing and shader compilation are title-specific."},
 {"key":"unity","name":"Unity","graphics_apis":["Direct3D 11","Direct3D 12","Vulkan","OpenGL"],"translation_path":"D3D11 to DXVK; D3D12 to VKD3D-Proton; Vulkan/OpenGL native.","support_level":"varies","caveats":"Mono and IL2CPP builds differ; launchers, video playback, anti-cheat and dependencies vary."},
 {"key":"godot","name":"Godot","graphics_apis":["Vulkan","OpenGL","Direct3D 12 (Windows builds)"],"translation_path":"Windows D3D builds use DXVK/VKD3D; native Linux builds use host Vulkan/OpenGL.","support_level":"varies","caveats":"Renderer and engine version matter; use native Linux builds when available."},
 {"key":"cryengine","name":"CRYENGINE","graphics_apis":["Direct3D 11","Direct3D 12","Vulkan (version-dependent)"],"translation_path":"D3D11 to DXVK; D3D12 to VKD3D-Proton.","support_level":"limited","caveats":"Launcher, DRM, anti-cheat and graphics features can block individual titles."},
 {"key":"source","name":"Source","graphics_apis":["Direct3D 9","OpenGL","Vulkan (title-dependent)"],"translation_path":"D3D9 to DXVK; OpenGL/Vulkan to host APIs.","support_level":"varies","caveats":"Source generations and launchers differ; prefer native builds where supplied."},
 {"key":"source2","name":"Source 2","graphics_apis":["Vulkan","Direct3D (build-dependent)"],"translation_path":"Native Vulkan for Linux builds; Proton translates supported Windows D3D paths.","support_level":"varies","caveats":"Steam runtime, shader cache, anti-cheat and game-specific distribution matter."},
 {"key":"idtech","name":"id Tech","graphics_apis":["OpenGL","Vulkan","Direct3D (version-dependent)"],"translation_path":"Native OpenGL/Vulkan where available; D3D11 to DXVK; D3D12 to VKD3D-Proton.","support_level":"varies","caveats":"Different id Tech generations use different renderers and launchers."},
 {"key":"gamemaker","name":"GameMaker","graphics_apis":["OpenGL","Direct3D 11 (runtime/build-dependent)"],"translation_path":"Native Linux runtime where supplied; supported Windows D3D paths may use DXVK.","support_level":"varies","caveats":"Video, controller handling and older runtime dependencies can require workarounds."},
 {"key":"rpgmaker","name":"RPG Maker","graphics_apis":["DirectX 9","OpenGL / Chromium"],"translation_path":"Legacy D3D may use DXVK; Chromium/Electron builds rely on Wine and media support.","support_level":"varies","caveats":"XP, VX Ace, MV and MZ use different runtimes and dependencies."},
 {"key":"renpy","name":"Ren'Py","graphics_apis":["OpenGL","DirectX (Windows builds)"],"translation_path":"Prefer native Linux distribution; supported Windows rendering runs through Wine.","support_level":"varies","caveats":"Video codecs, embedded web content and bundled Python extensions may limit compatibility."},
 {"key":"frostbite","name":"Frostbite","graphics_apis":["Direct3D 11","Direct3D 12"],"translation_path":"D3D11 to DXVK; D3D12 to VKD3D-Proton.","support_level":"limited","caveats":"EA launcher, DRM, kernel-mode anti-cheat and title-specific integration can prevent launch."},
 {"key":"creation","name":"Creation Engine","graphics_apis":["Direct3D 11","Direct3D 12 (title-dependent)"],"translation_path":"D3D11 to DXVK; D3D12 to VKD3D-Proton.","support_level":"varies","caveats":"Mods, script extenders, proprietary tools, launchers and DRM require separate testing."},
 {"key":"monogame","name":"MonoGame / XNA","graphics_apis":["Direct3D 9/11","OpenGL","Vulkan (backend-dependent)"],"translation_path":"D3D to DXVK; native OpenGL/Vulkan uses Linux graphics libraries.","support_level":"varies","caveats":"Older XNA titles may require legacy .NET, XAudio/XACT or DirectX components."},
 {"key":"electron","name":"Electron / Chromium","graphics_apis":["Direct3D / ANGLE","OpenGL","Vulkan"],"translation_path":"Windows ANGLE/D3D paths may use DXVK; native Linux build is preferable.","support_level":"varies","caveats":"DRM, hardware video decode, browser sandboxing and embedded runtime behavior vary."},
 {"key":"custom","name":"Custom / proprietary engine","graphics_apis":["Unknown until inspected"],"translation_path":"Use the API selected by the title; supported D3D11/12 paths can use DXVK/VKD3D-Proton.","support_level":"limited","caveats":"There is no generic engine fix. Validate title, launcher, DRM, codecs and anti-cheat."},
)

def engine_compatibility_catalog():
    return [dict(item, graphics_apis=list(item["graphics_apis"])) for item in ENGINE_PROFILES]

def get_engine_profile(key):
    if not isinstance(key, str):
        raise ValueError("Engine key must be a string.")
    for item in ENGINE_PROFILES:
        if item["key"] == key.strip().casefold():
            return dict(item, graphics_apis=list(item["graphics_apis"]))
    raise ValueError("Unknown engine profile: " + key)


ANTICHEAT_PROFILES = (
    {
        "key": "easy-anti-cheat",
        "name": "Easy Anti-Cheat (EAC)",
        "patterns": ("easyanticheat", "easy_anti_cheat", "libeasyanticheat.so"),
        "support": "conditional-proton",
        "reason": "Proton support exists, but the game publisher must enable and ship the appropriate Linux/Proton client module for that title.",
        "official_reference": "https://partner.steamgames.com/doc/steamhardware/proton",
    },
    {
        "key": "battleye",
        "name": "BattlEye",
        "patterns": ("battleye", "beservice", "beclient", "bedaisy"),
        "support": "conditional-proton",
        "reason": "Proton support exists, but BattlEye requires a title-specific enablement step by the publisher.",
        "official_reference": "https://partner.steamgames.com/doc/steamhardware/proton",
    },
    {
        "key": "riot-vanguard",
        "name": "Riot Vanguard",
        "patterns": ("vgk.sys", "vgc.exe", "vgtray.exe"),
        "support": "windows-kernel",
        "reason": "Vanguard uses a Windows kernel driver. Wine/Proton cannot load that Windows driver.",
        "official_reference": "https://support-valorant.riotgames.com/",
    },
    {
        "key": "faceit-anti-cheat",
        "name": "FACEIT Anti-Cheat",
        "patterns": ("faceit.sys", "faceitservice", "faceitclient"),
        "support": "windows-kernel",
        "reason": "The detected FACEIT component is Windows-specific; Proton is not a supported replacement for its Windows anti-cheat driver.",
        "official_reference": "https://support.faceit.com/",
    },
    {
        "key": "ricochet",
        "name": "RICOCHET Anti-Cheat",
        "patterns": ("ricochet.sys", "ricochetanticheat", "ricochet anti-cheat"),
        "support": "publisher-check",
        "reason": "RICOCHET uses platform-specific components. Verify the exact title's official Linux/Proton status; do not assume compatibility.",
        "official_reference": "https://support.activision.com/",
    },
    {
        "key": "ea-javelin",
        "name": "EA Javelin AntiCheat",
        "patterns": ("eaanticheat", "ea anti cheat", "eaanticheat.gameservice"),
        "support": "publisher-check",
        "reason": "EA's anti-cheat stack is platform-specific. Verify the exact title with EA; Wine/Proton cannot load a Windows kernel driver.",
        "official_reference": "https://help.ea.com/",
    },
    {
        "key": "xigncode",
        "name": "XIGNCODE",
        "patterns": ("xhunter1.sys", "xigncode", "xhunter"),
        "support": "publisher-check",
        "reason": "No general Proton guarantee is available for this signature. Check the game publisher's supported platforms.",
        "official_reference": "",
    },
    {
        "key": "nprotect-gameguard",
        "name": "nProtect GameGuard",
        "patterns": ("npggnt", "gamemon.des", "gameguard", "npgg"),
        "support": "publisher-check",
        "reason": "GameGuard builds are title-specific and may depend on Windows drivers. Treat Linux support as unconfirmed until the publisher says otherwise.",
        "official_reference": "",
    },
    {
        "key": "ace-anti-cheat",
        "name": "ACE Anti-Cheat",
        "patterns": ("ace-base", "sguard", "anti-cheat-expert", "anticheatexpert"),
        "support": "publisher-check",
        "reason": "ACE support depends on the exact game and deployment. No generic Proton compatibility is assumed.",
        "official_reference": "",
    },
    {
        "key": "punkbuster",
        "name": "PunkBuster",
        "patterns": ("pnkbstr", "pbsvc", "punkbuster"),
        "support": "publisher-check",
        "reason": "Legacy PunkBuster support is title- and service-dependent. Verify whether the game publisher supports this installation on Linux.",
        "official_reference": "",
    },
)
ANTICHEAT_SCAN_MAX_ENTRIES = 12000
ANTICHEAT_SCAN_MAX_DEPTH = 6


def _iter_game_files(root: Path):
    """Bounded, symlink-free directory walk that only yields file names and paths."""
    stack = [(root, 0)]
    visited = 0
    while stack and visited < ANTICHEAT_SCAN_MAX_ENTRIES:
        directory, depth = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    visited += 1
                    if visited > ANTICHEAT_SCAN_MAX_ENTRIES:
                        break
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if depth < ANTICHEAT_SCAN_MAX_DEPTH:
                                stack.append((Path(entry.path), depth + 1))
                        elif entry.is_file(follow_symlinks=False):
                            yield Path(entry.path)
                    except OSError:
                        continue
        except OSError:
            continue


def anti_cheat_preflight(game_path: str) -> dict[str, Any]:
    """Identify known anti-cheat filename markers; never modify, disable or evade them."""
    if not isinstance(game_path, str) or not game_path.strip():
        raise ValueError("Provide a game executable or game directory.")
    selected = Path(game_path).expanduser()
    if not selected.exists():
        raise ValueError(f"Game path does not exist: {selected}")
    if selected.is_symlink():
        raise ValueError("Refusing to scan a symbolic-link game path.")
    root = selected.parent if selected.is_file() else selected
    if not root.is_dir():
        raise ValueError("Select a game directory or an executable inside one.")

    matches: dict[str, dict[str, Any]] = {}
    kernel_driver_files: list[str] = []
    scanned = 0
    for file_path in _iter_game_files(root):
        scanned += 1
        filename = file_path.name.casefold()
        for profile in ANTICHEAT_PROFILES:
            if any(marker in filename for marker in profile["patterns"]):
                item = matches.setdefault(profile["key"], {
                    "key": profile["key"],
                    "name": profile["name"],
                    "support": profile["support"],
                    "reason": profile["reason"],
                    "official_reference": profile["official_reference"],
                    "evidence": [],
                })
                relative = str(file_path.relative_to(root))
                if relative not in item["evidence"] and len(item["evidence"]) < 20:
                    item["evidence"].append(relative)
                # EAC/BattlEye Windows driver files do not prove that the Linux
                # publisher module is absent; these remain conditional Proton cases.
                if (filename.endswith(".sys")
                    and profile["support"] != "conditional-proton"
                    and relative not in kernel_driver_files):
                    kernel_driver_files.append(relative)

    detected = sorted(matches.values(), key=lambda item: item["name"].casefold())
    if not detected:
        classification = "no-known-signature"
        recommendation = (
            "No recognized anti-cheat filename was found. This is not proof that the game has no anti-cheat. "
            "Check the publisher's current support page and the exact game version before launching."
        )
    elif any(item["support"] == "windows-kernel" for item in detected) or kernel_driver_files:
        classification = "windows-kernel-or-driver"
        recommendation = (
            "A Windows kernel/driver anti-cheat signature was found. It cannot be made loadable by Wine/Proton. "
            "Use a native Windows installation for this title if its publisher requires that driver. "
            "A Windows VM may still be rejected; do not assume GPU passthrough guarantees acceptance."
        )
    elif any(item["support"] == "conditional-proton" for item in detected):
        classification = "conditional-proton"
        recommendation = (
            "This anti-cheat can work with Proton only when the game publisher enables the Linux/Proton support path "
            "for this exact title. Detection alone does not confirm that enablement."
        )
    else:
        classification = "publisher-verification-required"
        recommendation = (
            "The detected protection is title-specific or unverified for Proton. Check the publisher's official "
            "support statement; do not disable, replace, spoof or tamper with the anti-cheat."
        )
    return {
        "game_root": str(root.resolve()),
        "files_scanned": scanned,
        "scan_limits": {
            "max_entries": ANTICHEAT_SCAN_MAX_ENTRIES,
            "max_depth": ANTICHEAT_SCAN_MAX_DEPTH,
        },
        "classification": classification,
        "detected": detected,
        "windows_driver_files": kernel_driver_files[:20],
        "recommendation": recommendation,
        "limitations": [
            "This is a filename heuristic, not a full anti-cheat detector or a live attestation.",
            "A missing signature does not establish compatibility or absence of anti-cheat.",
            "A detected file does not establish that the game currently loads or requires it.",
            "Only the game publisher and anti-cheat vendor can confirm the current per-title support configuration.",
        ],
        "policy": "FLASH never disables, bypasses, injects into, hides from, spoofs or modifies anti-cheat components.",
    }


AGILITY_SDK_RETAIL = "1.621.0"
AGILITY_SDK_VERSION = 621
AGILITY_SDK_RELEASE_DATE = "2026-12-02"
AGILITY_SDK_PREVIEW = "1.722.1-preview"
AGILITY_SDK_DOWNLOADS = "https://devblogs.microsoft.com/directx/directx12agility/"
AGILITY_SDK_GETTING_STARTED = "https://devblogs.microsoft.com/directx/gettingstarted-dx12agility/"
AGILITY_NUGET_URL = "https://api.nuget.org/v3-flatcontainer/microsoft.direct3d.d3d12/1.621.0/microsoft.direct3d.d3d12.1.621.0.nupkg"
GITHUB_REPO_API = "https://api.github.com/repos/flashhez777/linux-tools"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/flashhez777/linux-tools"
FLASH_UPDATE_FILES = {
 "flash-windows-gaming-kali.py": "# FLASH_WINDOWS_GAMING_KALI_V1",
 "flash-windows-gaming-kali-ui.py": "# FLASH_WINDOWS_GAMING_KALI_UI_V1",
}

def _https_get(url, maximum=64 * 1024 * 1024):
    import urllib.request
    request = urllib.request.Request(url, headers={"User-Agent":"FLASH-Windows-Gaming/1.1","Accept":"application/octet-stream"})
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read(maximum + 1)
    if len(data) > maximum:
        raise RuntimeError("Refusing oversized HTTPS response.")
    return data

def directx_agility_status(game_exe=None):
    info = {
      "latest_retail":AGILITY_SDK_RETAIL, "d3d12sdk_version":AGILITY_SDK_VERSION,
      "release_date":AGILITY_SDK_RELEASE_DATE, "latest_preview":AGILITY_SDK_PREVIEW,
      "downloads":AGILITY_SDK_DOWNLOADS, "getting_started":AGILITY_SDK_GETTING_STARTED,
      "nuget_package":AGILITY_NUGET_URL,
      "runtime_model":"Agility SDK is an app-local Windows D3D12 redistributable selected by D3D12SDKVersion and D3D12SDKPath exports.",
      "linux_status":"Microsoft's Windows D3D12Core runtime is not installed globally into Wine. VKD3D-Proton supplies its own D3D12 implementation; it is not the Microsoft Agility SDK.",
      "wine_compatibility":"Partial and title/feature dependent. Do not assume Agility SDK 1.621 features or Shader Model 6.10 are implemented by VKD3D-Proton."
    }
    if game_exe:
        executable = Path(game_exe).expanduser().resolve()
        if not executable.is_file() or executable.suffix.lower() != ".exe":
            raise ValueError("Agility inspection requires an existing Windows .exe.")
        directory = executable.parent
        candidates = [directory / "D3D12" / "D3D12Core.dll", directory / "D3D12Core.dll"]
        core_dll = next((p for p in candidates if p.is_file()), None)
        layers = next((p for p in (directory / "D3D12" / "D3D12SDKLayers.dll", directory / "D3D12SDKLayers.dll") if p.is_file()), None)
        exports = []
        objdump = shutil.which("objdump")
        if objdump:
            output = run_command([objdump, "-p", str(executable)], timeout=15)
            if output.returncode == 0:
                for symbol in ("D3D12SDKVersion","D3D12SDKPath"):
                    if re.search(r"\\b" + symbol + r"\\b", output.stdout):
                        exports.append(symbol)
        info["game"] = {
          "executable":str(executable), "d3d12core":str(core_dll) if core_dll else None,
          "sdk_layers":str(layers) if layers else None, "detected_exports":exports,
          "app_local_redist_detected":core_dll is not None,
          "export_detection":"objdump PE export-table inspection" if objdump else "unavailable; install binutils",
          "note":"DLL presence alone does not prove that the game exports matching Agility SDK version/path symbols or that Wine implements the requested APIs."
        }
    return info

def download_agility_sdk_reference():
    import io, zipfile
    data = _https_get(AGILITY_NUGET_URL, maximum=128 * 1024 * 1024)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if not any(n.lower().endswith(".nuspec") for n in names):
                raise RuntimeError("Downloaded file is not a NuGet package.")
            dlls = [n for n in names if n.lower().endswith("d3d12core.dll")]
            if not dlls:
                raise RuntimeError("NuGet package does not contain D3D12Core.dll.")
    except zipfile.BadZipFile as exc:
        raise RuntimeError("Agility SDK download failed ZIP validation.") from exc
    target = (Path(os.environ.get("XDG_DATA_HOME", str(Path.home()/".local/share")))
              / "flash-windows-gaming-kali" / "sdk-reference"
              / ("Microsoft.Direct3D.D3D12-" + AGILITY_SDK_RETAIL + ".nupkg"))
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if target.is_symlink():
        raise RuntimeError("Refusing to overwrite a symbolic-link SDK reference file.")
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_bytes(data)
    os.chmod(temporary, 0o600)
    temporary.replace(target)
    return {"version":AGILITY_SDK_RETAIL,"path":str(target),"bytes":len(data),
            "d3d12core_entries":dlls,
            "note":"Developer reference package only; not installed into Wine or game folders."}

def update_flash_files(apply=False):
    import tempfile, hashlib
    api_data = _https_get(GITHUB_REPO_API + "/commits/main", maximum=1024*1024)
    try:
        commit = json.loads(api_data.decode("utf-8"))["sha"]
    except Exception as exc:
        raise RuntimeError("Could not identify latest FLASH commit.") from exc
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise RuntimeError("GitHub returned an invalid commit SHA.")
    directory = Path(__file__).resolve().parent
    staged = {}
    for filename, marker in FLASH_UPDATE_FILES.items():
        data = _https_get(f"{GITHUB_RAW_BASE}/{commit}/{filename}", maximum=4*1024*1024)
        if marker.encode() not in data:
            raise RuntimeError("Identity marker missing in " + filename)
        if filename.endswith(".py"):
            try:
                compile(data.decode("utf-8"), filename, "exec")
            except Exception as exc:
                raise RuntimeError("Downloaded Python syntax validation failed for " + filename) from exc
        staged[filename] = data
    result = {"latest_commit":commit,
              "files":{name:{"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)} for name,data in staged.items()},
              "applied":False}
    if not apply:
        result["note"] = "Update checked. Use update --apply to install the verified files."
        return result
    backup_root = (Path(os.environ.get("XDG_DATA_HOME", str(Path.home()/".local/share")))
                   / "flash-windows-gaming-kali" / "backups" / commit[:12])
    state_root = backup_root.parent.parent
    backup_parent = backup_root.parent
    if state_root.is_symlink() or backup_parent.is_symlink() or backup_root.is_symlink():
        raise RuntimeError("Refusing a symbolic-link update backup path.")
    backup_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    original, temp_paths, replaced = {}, {}, []
    try:
        for filename, data in staged.items():
            dest = directory / filename
            if dest.is_symlink():
                raise RuntimeError("Refusing to replace symbolic-link file: " + str(dest))
            if dest.exists() and not dest.is_file():
                raise RuntimeError("Refusing to replace non-file path: " + str(dest))
            old = dest.read_bytes() if dest.exists() else None
            original[filename] = old
            if old is not None:
                backup = backup_root / filename
                if backup.is_symlink():
                    raise RuntimeError("Refusing a symbolic-link backup file: " + str(backup))
                if not backup.exists():
                    backup.write_bytes(old)
                    os.chmod(backup, 0o600)
            fd, temp_name = tempfile.mkstemp(prefix=".flash-update-", dir=str(directory))
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            temp_paths[filename] = Path(temp_name)
        for filename, temp_path in temp_paths.items():
            os.chmod(temp_path, 0o755)
            os.replace(temp_path, directory / filename)
            replaced.append(filename)
    except Exception:
        for filename in reversed(replaced):
            old = original[filename]
            dest = directory / filename
            if old is None:
                dest.unlink(missing_ok=True)
            else:
                rollback = dest.with_name(dest.name + ".rollback")
                rollback.write_bytes(old)
                os.chmod(rollback, 0o755)
                os.replace(rollback, dest)
        for path in temp_paths.values():
            path.unlink(missing_ok=True)
        raise
    state_file = (Path(os.environ.get("XDG_STATE_HOME", str(Path.home()/".local/state")))
                  / "flash-windows-gaming-kali" / "update.json")
    state_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_file.write_text(json.dumps({"commit":commit,"files":result["files"]},indent=2)+"\\n",encoding="utf-8")
    os.chmod(state_file,0o600)
    result["applied"] = True
    result["backup_directory"] = str(backup_root)
    result["note"] = "FLASH core and UI updated; Wine/Proton and prefix components remain independently managed."
    return result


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


def _parse_proc_cpu_counters(contents: str) -> tuple[int, int] | None:
    """Return aggregate busy/total CPU counters from /proc/stat."""
    line = next((item for item in contents.splitlines() if item.startswith("cpu ")), "")
    fields = line.split()[1:]
    try:
        values = [int(value) for value in fields[:8]]
    except (TypeError, ValueError):
        return None
    if len(values) < 4:
        return None
    total = sum(values)
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return max(0, total - idle), total


def performance_report(*, proc_root: Path = Path("/proc"), sys_root: Path = Path("/sys"),
                       sample_interval: float = 0.25) -> dict[str, Any]:
    """Collect read-only CPU, memory, frequency and GPU telemetry."""
    try:
        interval = min(1.0, max(0.0, float(sample_interval)))
    except (TypeError, ValueError):
        raise ValueError("sample_interval must be a number between 0 and 1 second.")

    cpu_model = "Unknown"
    try:
        for line in (proc_root / "cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith(("model name", "hardware", "processor")) and ":" in line:
                cpu_model = line.split(":", 1)[1].strip()
                if cpu_model:
                    break
    except OSError:
        pass

    usage_percent = None
    try:
        before = _parse_proc_cpu_counters((proc_root / "stat").read_text(encoding="utf-8"))
        if interval:
            time.sleep(interval)
        after = _parse_proc_cpu_counters((proc_root / "stat").read_text(encoding="utf-8"))
        if before and after:
            busy_delta = after[0] - before[0]
            total_delta = after[1] - before[1]
            if total_delta > 0 and busy_delta >= 0:
                usage_percent = round(max(0.0, min(100.0, busy_delta * 100.0 / total_delta)), 1)
    except OSError:
        pass

    memory_values: dict[str, int] = {}
    try:
        for line in (proc_root / "meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
            match = re.match(r"^(MemTotal|MemAvailable|MemFree|Buffers|Cached|SwapTotal|SwapFree):\s+(\d+)", line)
            if match:
                memory_values[match.group(1)] = int(match.group(2))
    except OSError:
        pass
    total_kib = memory_values.get("MemTotal", 0)
    available_kib = memory_values.get("MemAvailable", memory_values.get("MemFree", 0)
                       + memory_values.get("Buffers", 0) + memory_values.get("Cached", 0))
    swap_total_kib = memory_values.get("SwapTotal", 0)
    swap_free_kib = memory_values.get("SwapFree", 0)
    memory = {
        "total_mib": total_kib // 1024 if total_kib else None,
        "used_mib": max(0, total_kib - available_kib) // 1024 if total_kib else None,
        "available_mib": available_kib // 1024 if total_kib else None,
        "swap_total_mib": swap_total_kib // 1024,
        "swap_used_mib": max(0, swap_total_kib - swap_free_kib) // 1024,
    }

    frequencies: list[int] = []
    governors: set[str] = set()
    cpu_root = sys_root / "devices/system/cpu"
    try:
        for cpu_dir in sorted(cpu_root.glob("cpu[0-9]*")):
            try:
                value = int((cpu_dir / "cpufreq/scaling_cur_freq").read_text(encoding="ascii").strip())
                if value > 0:
                    frequencies.append(value)
            except (OSError, ValueError):
                pass
            try:
                governor = (cpu_dir / "cpufreq/scaling_governor").read_text(encoding="ascii").strip()
                if governor:
                    governors.add(governor)
            except OSError:
                pass
    except OSError:
        pass
    cpu = {
        "model": cpu_model,
        "usage_percent": usage_percent,
        "frequency_mhz": round(sum(frequencies) / len(frequencies) / 1000, 0) if frequencies else None,
        "governors": sorted(governors),
    }

    gpus: list[dict[str, Any]] = []
    drm_root = sys_root / "class/drm"
    try:
        for card in sorted(drm_root.glob("card[0-9]*")):
            if not re.fullmatch(r"card\d+", card.name):
                continue
            device = card / "device"
            if not device.exists():
                continue
            try:
                vendor_id = (device / "vendor").read_text(encoding="ascii").strip().lower()
            except OSError:
                vendor_id = "unknown"
            vendor_names = {"0x10de":"NVIDIA", "0x1002":"AMD", "0x8086":"Intel"}
            gpu = {"name":card.name, "vendor":vendor_names.get(vendor_id, vendor_id),
                   "busy_percent":None, "temperature_c":None, "frequency_mhz":None}
            try:
                busy = int((device / "gpu_busy_percent").read_text(encoding="ascii").strip())
                gpu["busy_percent"] = max(0, min(100, busy))
            except (OSError, ValueError):
                pass
            try:
                freq = int((device / "gt_cur_freq_mhz").read_text(encoding="ascii").strip())
                if freq > 0:
                    gpu["frequency_mhz"] = freq
            except (OSError, ValueError):
                pass
            try:
                for hwmon in sorted((device / "hwmon").glob("hwmon*")):
                    temp_path = next(iter(sorted(hwmon.glob("temp*_input"))), None)
                    if temp_path:
                        temperature = int(temp_path.read_text(encoding="ascii").strip())
                        gpu["temperature_c"] = round(temperature / 1000, 1)
                        break
            except (OSError, ValueError):
                pass
            gpus.append(gpu)
    except OSError:
        pass

    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        output = _optional_probe_lines([
            nvidia_smi, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
            "--format=csv,noheader,nounits"
        ], timeout=4)
        for line in output:
            fields = [part.strip() for part in line.split(",")]
            if len(fields) < 6:
                continue
            try:
                nvidia_gpu = {
                    "name":fields[0], "vendor":"NVIDIA",
                    "busy_percent":int(fields[1]) if fields[1].isdigit() else None,
                    "memory_used_mib":int(fields[2]) if fields[2].isdigit() else None,
                    "memory_total_mib":int(fields[3]) if fields[3].isdigit() else None,
                    "temperature_c":float(fields[4]) if fields[4].replace(".", "", 1).isdigit() else None,
                    "power_w":float(fields[5]) if fields[5].replace(".", "", 1).isdigit() else None,
                }
            except (TypeError, ValueError):
                continue
            match = next((item for item in gpus if item["vendor"] == "NVIDIA"), None)
            if match:
                match.update(nvidia_gpu)
            else:
                gpus.append(nvidia_gpu)

    try:
        load_average = [round(float(value), 2) for value in os.getloadavg()]
    except (AttributeError, OSError):
        load_average = []
    return {"cpu":cpu, "memory":memory, "load_average":load_average, "gpus":gpus,
            "note":"Read-only telemetry. No clocks, voltages, fan curves, power limits or governors are changed."}


def compatibility_report() -> dict[str, Any]:
    """Summarize installed runtimes and graphics tools without changing the host."""
    commands = command_status()
    proton = discover_proton_runtimes()
    steam_flatpak_data = (Path.home() / ".var/app/com.valvesoftware.Steam").is_dir()
    steam_available = bool(commands.get("steam") or steam_flatpak_data)
    steam_detail = commands.get("steam") or ("Steam Flatpak data directory detected" if steam_flatpak_data else "Steam client not detected")
    checks = [
        {"name":"Wine", "available":bool(commands.get("wine")), "detail":commands.get("wine") or "Not installed"},
        {"name":"Winetricks", "available":bool(commands.get("winetricks")), "detail":commands.get("winetricks") or "Not installed"},
        {"name":"Steam client", "available":steam_available, "detail":steam_detail},
        {"name":"Proton runtime", "available":bool(proton), "detail":str(len(proton)) + " runtime(s) found"},
        {"name":"umu-run", "available":bool(commands.get("umu-run")), "detail":commands.get("umu-run") or "Direct Proton runtime fallback will be used"},
        {"name":"Protontricks", "available":bool(commands.get("protontricks")), "detail":commands.get("protontricks") or "Not installed"},
        {"name":"Vulkan tools", "available":bool(commands.get("vulkaninfo")), "detail":commands.get("vulkaninfo") or "vulkaninfo unavailable"},
        {"name":"GameMode", "available":bool(commands.get("gamemoderun")), "detail":commands.get("gamemoderun") or "Not installed"},
        {"name":"MangoHud", "available":bool(commands.get("mangohud")), "detail":commands.get("mangohud") or "Not installed"},
        {"name":"Gamescope", "available":bool(commands.get("gamescope")), "detail":commands.get("gamescope") or "Not installed"},
        {"name":"SDL gamepad tests", "available":bool(commands.get("sdl2-jstest")), "detail":commands.get("sdl2-jstest") or "Not installed"},
    ]
    graphics_diagnostics: dict[str, str] = {}
    for name, args in (("vulkaninfo", ["--summary"]), ("glxinfo", ["-B"])):
        binary = shutil.which(name)
        if not binary:
            graphics_diagnostics[name] = "Not installed"
            continue
        try:
            result = run_command([binary, *args], timeout=6)
        except (OSError, subprocess.TimeoutExpired):
            graphics_diagnostics[name] = "Probe timed out or could not start"
            continue
        output = (result.stdout or "") + (result.stderr or "")
        interesting = [line.strip() for line in output.splitlines()
                       if re.search(r"deviceName|driverName|apiVersion|OpenGL renderer|OpenGL core profile|Vulkan Instance Version", line, re.I)]
        graphics_diagnostics[name] = "\n".join(interesting[:12]) or (
            "Probe returned no recognized device details (exit " + str(result.returncode) + ")."
        )
    architectures: list[str] = []
    dpkg = shutil.which("dpkg")
    if dpkg:
        architectures = _optional_probe_lines([dpkg, "--print-foreign-architectures"], timeout=3)
    return {
        "system":detect_os(),
        "architecture":os.uname().machine if hasattr(os, "uname") else "unknown",
        "foreign_architectures":architectures,
        "checks":checks,
        "graphics_diagnostics":graphics_diagnostics,
        "proton_runtimes":[item.get("name", item.get("path", "Unknown")) for item in proton],
        "note":"This report identifies installed local components; it does not certify every game or anti-cheat as compatible.",
    }


def build_status() -> dict[str, Any]:
    return {
        "version": APP_VERSION,
        "os": detect_os(),
        "architecture": os.uname().machine if hasattr(os, "uname") else "unknown",
        "commands": command_status(),
        "input": input_device_report(),
        "engine_profiles": len(ENGINE_PROFILES),
        "proton_runtimes": discover_proton_runtimes(),
        "directx_agility": directx_agility_status(),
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



STEAM_ROOT_CANDIDATES = (
    Path.home() / ".steam" / "steam",
    Path.home() / ".local" / "share" / "Steam",
    Path.home() / ".var" / "app" / "com.valvesoftware.Steam" / "data" / "Steam",
)


def _steam_library_roots(steam_root: Path) -> list[Path]:
    """Read Steam's libraryfolders.vdf and return bounded, existing library paths."""
    paths = [steam_root]
    vdf = steam_root / "steamapps" / "libraryfolders.vdf"
    try:
        if vdf.is_symlink() or vdf.stat().st_size > 1024 * 1024:
            return paths
        contents = vdf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return paths
    for raw_path in re.findall(r'"path"\s+"((?:\\.|[^"])*)"', contents):
        decoded = raw_path.replace("\\\\", "\\").replace("\\\"", '"')
        candidate = Path(decoded).expanduser()
        try:
            resolved = candidate.resolve(strict=True)
        except OSError:
            continue
        if resolved.is_dir() and resolved not in paths:
            paths.append(resolved)
    return paths


def discover_proton_runtimes(roots=None):
    """Find Proton runners in primary and secondary native/Flatpak Steam libraries."""
    selected_roots = STEAM_ROOT_CANDIDATES if roots is None else tuple(Path(item).expanduser() for item in roots)
    found = {}
    seen_steam_roots = set()
    for root in selected_roots:
        try:
            resolved_root = root.resolve(strict=True)
        except OSError:
            continue
        if resolved_root in seen_steam_roots:
            continue
        seen_steam_roots.add(resolved_root)
        for library_root in _steam_library_roots(resolved_root):
            for parent in (library_root / "steamapps" / "common",
                           library_root / "compatibilitytools.d"):
                if not parent.is_dir():
                    continue
                try:
                    directories = list(parent.iterdir())
                except OSError:
                    continue
                for directory in directories:
                    runner = directory / "proton"
                    if runner.is_file():
                        try:
                            resolved_runner = runner.resolve(strict=True)
                        except OSError:
                            continue
                        found[str(resolved_runner)] = {
                            "name": directory.name,
                            "path": str(resolved_runner),
                            "steam_root": str(resolved_root),
                            "library_root": str(library_root),
                        }
    values = list(found.values())
    values.sort(key=lambda item: (
        "experimental" in item["name"].casefold(),
        item["name"].casefold(),
    ), reverse=True)
    return values


def default_game_runner() -> str:
    """Prefer Steam Proton when installed; retain Wine as a fallback."""
    return "proton" if discover_proton_runtimes() else "wine"


def _request_proton_experimental_install() -> None:
    """Ask the installed Steam client to install Valve's free Proton Experimental tool."""
    steam = shutil.which("steam")
    command = [steam, "steam://install/1493710"] if steam else None
    if command is None:
        flatpak = shutil.which("flatpak")
        flatpak_app = Path.home() / ".var/app/com.valvesoftware.Steam"
        if flatpak and flatpak_app.is_dir():
            command = [flatpak, "run", "com.valvesoftware.Steam", "steam://install/1493710"]
    if command is None:
        raise RuntimeError(
            "No Steam client was found. Install Steam and sign in once; FLASH will then request Proton Experimental."
        )
    try:
        subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        raise RuntimeError("Could not open Steam to request Proton Experimental: " + str(exc)) from exc


def open_windows_executable(program: str, *, name: str = "exe-default") -> int:
    """Launch a Windows .exe with Proton, requesting Proton Experimental if needed."""
    executable = Path(program).expanduser()
    try:
        executable = executable.resolve(strict=True)
    except OSError as exc:
        raise ValueError("The selected Windows executable does not exist: " + str(program)) from exc
    if not executable.is_file() or executable.suffix.casefold() != ".exe":
        raise ValueError("FLASH's Windows executable handler only accepts an existing .exe file.")
    if not discover_proton_runtimes():
        _request_proton_experimental_install()
        raise RuntimeError(
            "Steam was opened to install Proton Experimental. Sign in, allow the Proton download to finish, "
            "restart FLASH if needed, then open the .exe again."
        )
    return launch_game(
        str(executable), [], name=name,
        performance=bool(shutil.which("gamemoderun")),
        runner="proton",
    )


def resolve_proton_runtime(selection=None):
    runtimes = discover_proton_runtimes()
    if not runtimes:
        raise RuntimeError(
            "No Steam Proton runtime was found. Install Steam, open it once, "
            "and install a Proton compatibility tool from Steam Settings."
        )
    if selection in (None, "", "latest"):
        return runtimes[0]
    for runtime in runtimes:
        if selection in (runtime["name"], runtime["path"]):
            return runtime
    raise RuntimeError("The selected Proton runtime is not installed or was not found in Steam libraries.")


def prepare_proton_prefix(name=DEFAULT_PREFIX):
    """Create isolated Steam compatdata; Proton itself creates the Windows pfx on first run."""
    prefix = prefix_path(name)
    if prefix.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link Proton prefix: {prefix}")
    prefix.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(prefix, 0o700)
    compat_data = prefix / "proton-compatdata"
    if compat_data.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link Proton compatdata path: {compat_data}")
    compat_data.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(compat_data, 0o700)
    pfx = compat_data / "pfx"
    if pfx.is_symlink():
        raise RuntimeError(f"Refusing a symbolic-link Proton pfx: {pfx}")
    return compat_data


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
                runner: str = "wine", proton_tool: str | None = None,
                dry_run: bool = False) -> int:
    prefix = prefix_path(name)
    if runner not in {"wine", "proton"}:
        raise ValueError("Runner must be wine or proton.")
    proton_runtime = None
    if runner == "proton":
        compat_data = prepare_proton_prefix(name)
        proton_runtime = resolve_proton_runtime(proton_tool)
    elif not prefix.is_dir() or prefix.is_symlink():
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
    if runner == "proton":
        assert proton_runtime is not None
        umu = shutil.which("umu-run")
        if umu:
            env["WINEPREFIX"] = str(compat_data / "pfx")
            env["GAMEID"] = "flash-" + name
            env["PROTONPATH"] = str(Path(proton_runtime["path"]).parent)
            runner_command = [umu, str(executable), *arguments]
        else:
            env["STEAM_COMPAT_DATA_PATH"] = str(compat_data)
            env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = proton_runtime["steam_root"]
            env["WINEPREFIX"] = str(compat_data / "pfx")
            runner_command = [proton_runtime["path"], "run", str(executable), *arguments]
    else:
        wine = shutil.which("wine")
        if not wine:
            missing.append("wine")
        runner_command = [wine or "wine", str(executable), *arguments]
    gamescope_bin = shutil.which("gamescope") if gamescope else None
    if gamescope and not gamescope_bin:
        missing.append("gamescope")
    if missing and not dry_run:
        raise RuntimeError("Required launch tools are not installed: " + ", ".join(missing))
    command: list[str] = list(runner_command)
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
                                      "STEAM_COMPAT_DATA_PATH", "STEAM_COMPAT_CLIENT_INSTALL_PATH",
                                      "GAMEID", "PROTONPATH", "MANGOHUD_CONFIG") if key in env}}, indent=2))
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
    engine_cmd = sub.add_parser("engines", help="Show graphics compatibility profiles for common game engines")
    engine_cmd.add_argument("engine", nargs="?", help="Engine key such as unreal, unity, godot or frostbite")
    agility_cmd = sub.add_parser("agility", help="Inspect or download the DirectX Agility SDK developer package")
    agility_cmd.add_argument("--game", help="Inspect app-local D3D12 redist beside this Windows executable")
    agility_cmd.add_argument("--download-sdk", action="store_true", help="Download and validate official NuGet package as a developer reference")
    update_cmd = sub.add_parser("update", help="Check or apply FLASH core/UI updates")
    update_cmd.add_argument("--apply", action="store_true", help="Apply verified update with backups and rollback")
    sub.add_parser("controllers", help="List USB/Bluetooth/HID and input devices without reading input events")
    anticheat = sub.add_parser("anticheat", help="Preflight known anti-cheat markers for a game directory")
    anticheat.add_argument("game_path", help="Game directory or path to its Windows executable")
    init = sub.add_parser("init", help="Initialize a managed 64-bit Wine prefix and install DXVK/VKD3D")
    init.add_argument("--prefix", default=DEFAULT_PREFIX)
    init.add_argument("--no-graphics", action="store_true")
    run = sub.add_parser("run", help="Launch a Windows .exe using the default Proton runner or Wine")
    run.add_argument("--prefix", default=DEFAULT_PREFIX)
    run.add_argument("--performance", action="store_true", help="Use GameMode")
    run.add_argument("--mangohud", action="store_true", help="Show MangoHud overlay")
    run.add_argument("--gamescope", action="store_true", help="Wrap the game in Gamescope")
    run.add_argument("--fps-limit", type=int, default=0)
    runner_group = run.add_mutually_exclusive_group()
    runner_group.add_argument("--proton", action="store_true", help="Force the installed Steam Proton runtime")
    runner_group.add_argument("--wine", action="store_true", help="Force Wine instead of the default Proton runner")
    run.add_argument("--proton-tool", help="Select an installed Proton tool by folder name or full runner path")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("program")
    run.add_argument("arguments", nargs=argparse.REMAINDER)
    open_exe = sub.add_parser("open-exe", help="Open a Windows .exe with Proton (used by the desktop file association)")
    open_exe.add_argument("program", help="Existing Windows .exe path")
    open_exe.add_argument("--prefix", default="exe-default", help="Managed Proton prefix name")
    args = parser.parse_args(argv)
    try:
        if args.action == "status":
            print_json_or_text(build_status(), args.json)
            return 0
        if args.action == "engines":
            value = [get_engine_profile(args.engine)] if args.engine else engine_compatibility_catalog()
            print_json_or_text(value, args.json)
            return 0
        if args.action == "agility":
            value = download_agility_sdk_reference() if args.download_sdk else directx_agility_status(args.game)
            print_json_or_text(value, args.json)
            return 0
        if args.action == "update":
            print_json_or_text(update_flash_files(apply=args.apply), args.json)
            return 0
        if args.action == "anticheat":
            print_json_or_text(anti_cheat_preflight(args.game_path), args.json)
            return 0
        if args.action == "controllers":
            print_json_or_text(input_device_report(), args.json)
            return 0
        if args.action == "init":
            print(initialize_prefix(args.prefix, install_graphics=not args.no_graphics))
            return 0
        if args.action == "open-exe":
            return open_windows_executable(args.program, name=args.prefix)
        if args.action == "run":
            selected_runner = "wine" if args.wine else (
                "proton" if args.proton or default_game_runner() == "proton" else "wine"
            )
            return launch_game(args.program, args.arguments, name=args.prefix,
                               performance=args.performance, mangohud=args.mangohud,
                               gamescope=args.gamescope, fps_limit=args.fps_limit,
                               runner=selected_runner, proton_tool=args.proton_tool,
                               dry_run=args.dry_run)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
