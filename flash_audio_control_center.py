#!/usr/bin/env python3
# FLASH Audio Control Center
# FLASH_AUDIO_CONTROL_CENTER_V1
"""User-session audio controls, EasyEffects profiles, Dolby passthrough reporting and PipeWire HRTF setup.

This is a Linux-native control surface. It does not contain Dolby proprietary
code, implement Dolby Atmos decoding, or imply Dolby certification.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

APP_MARKER = "FLASH_AUDIO_CONTROL_CENTER_V1"
HRTF_MARKER = "# FLASH-HRTF-VIRTUAL-SURROUND-V1"
AUTOSTART_MARKER = "# FLASH-AUDIO-CONTROL-CENTER-AUTOSTART-V1"
PROFILE_PRESET_NAMES = {
    "soft": "FLASH Soft",
    "dynamic": "FLASH Dynamic",
    "cinema": "FLASH Cinema",
    "night": "FLASH Night",
    "voice": "FLASH Voice",
    "bass": "FLASH Bass",
}
GLOBAL_PRESET_DIR = Path("/usr/share/flash-audio-control-center/presets")
HRTF_CONFIG_RELATIVE = Path("pipewire/pipewire.conf.d/99-flash-hrtf-virtual-surround.conf")
SOFA_CANDIDATES = (
    Path("/usr/share/libmysofa/default.sofa"),
    Path("/usr/share/libmysofa/MIT_KEMAR_normal_pinna.sofa"),
)
SOFT_NAME = "FLASH Soft"
DYNAMIC_NAME = "FLASH Dynamic"
CINEMA_NAME = "FLASH Cinema"


class AudioCenterError(RuntimeError):
    pass


def run_command(args: List[str], timeout: float = 8.0) -> str:
    """Run a fixed argv without a shell and return stdout."""
    try:
        result = subprocess.run(
            args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False,
        )
    except FileNotFoundError as exc:
        raise AudioCenterError("Required command is not installed: " + args[0]) from exc
    except subprocess.TimeoutExpired as exc:
        raise AudioCenterError("Command timed out: " + args[0]) from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise AudioCenterError(detail or (args[0] + " failed"))
    return result.stdout.strip()


def pipewire_active() -> bool:
    try:
        info = run_command(["pactl", "info"])
        if "pipewire" in info.lower():
            return True
    except AudioCenterError:
        pass
    try:
        return subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", "pipewire.service"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=4, check=False,
        ).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def list_sinks() -> List[Tuple[str, str]]:
    """Return (sink name, user-facing description) pairs."""
    raw = run_command(["pactl", "list", "short", "sinks"])
    names: List[str] = []
    for line in raw.splitlines():
        fields = line.split()
        if len(fields) >= 2:
            names.append(fields[1])

    full = run_command(["pactl", "list", "sinks"])
    descriptions: Dict[str, str] = {}
    for block in re.split(r"(?=Sink #\d+)", full):
        name_match = re.search(r"(?m)^\s*Name:\s*(\S+)", block)
        desc_match = re.search(r"(?m)^\s*Description:\s*(.+?)\s*$", block)
        if name_match:
            descriptions[name_match.group(1)] = (
                desc_match.group(1).strip() if desc_match else name_match.group(1)
            )
    return [(name, descriptions.get(name, name)) for name in names]


def parse_dolby_capabilities(text: str) -> List[str]:
    """Report only bitstream formats explicitly visible in endpoint metadata."""
    lower = text.lower()
    found: List[str] = []
    if re.search(r"\b(?:ac-?3|audio/x-ac3)\b", lower):
        found.append("Dolby Digital (AC-3): advertised")
    if re.search(r"\b(?:e-?ac-?3|ec-?3|audio/x-eac3)\b", lower):
        found.append("Dolby Digital Plus (E-AC-3): advertised")
    if re.search(r"\b(?:truehd|mlp|audio/x-truehd)\b", lower):
        found.append("Dolby TrueHD: advertised")
    if re.search(r"\bdolby atmos\b", lower):
        found.append("Dolby Atmos: explicitly named by endpoint metadata")
    if not found:
        found.append("No Dolby bitstream format was explicitly advertised by the current output.")
    found.append(
        "Atmos support is not inferred from AC-3/E-AC-3 alone; the app, encoded stream, "
        "connection and receiver must all support the required Atmos transport."
    )
    return found


def collect_dolby_metadata() -> str:
    sections: List[str] = []
    try:
        full = run_command(["pactl", "list", "sinks"])
        default = run_command(["pactl", "get-default-sink"])
        for block in re.split(r"(?=Sink #\d+)", full):
            name_match = re.search(r"(?m)^\s*Name:\s*(\S+)", block)
            if name_match and name_match.group(1) == default:
                sections.append(block)
                break
    except AudioCenterError:
        pass
    for eld_file in sorted(Path("/proc/asound").glob("card*/eld*")):
        try:
            sections.append(eld_file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(sections)


def equalizer_settings(gains: List[float], output_gain: float = -3.0) -> dict:
    frequencies = [31.5, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0]
    channels = {}
    for channel in ("left", "right"):
        bands = {}
        for index, (frequency, gain) in enumerate(zip(frequencies, gains)):
            bands["band" + str(index)] = {
                "frequency": frequency, "gain": gain, "mode": "RLC (BT)",
                "mute": False, "q": 1.0, "slope": "x1", "solo": False, "type": "Bell",
            }
        channels[channel] = bands
    return {
        "balance": 0.0, "bypass": False, "decramp": "Off", "input-gain": 0.0,
        "left": channels["left"], "mode": "IIR", "num-bands": 10,
        "output-gain": output_gain, "right": channels["right"], "split-channels": False,
    }


def compressor_settings(
    mode: str, threshold: float, ratio: float, attack: float, release: float,
    makeup: float = 0.0,
) -> dict:
    return {
        "bypass": False, "input-gain": 0.0, "output-gain": 0.0,
        "dry": -80.01, "wet": 0.0, "dry-wet-balance": 100.0,
        "mode": mode, "attack": attack, "release": release,
        "release-threshold": -80.01, "threshold": threshold, "hold": 0.0,
        "ratio": ratio, "knee": -9.0, "makeup": makeup,
        "boost-threshold": -42.0, "boost-amount": 3.0,
        "stereo-split": False,
        "sidechain": {
            "type": "Feed-forward", "mode": "RMS", "source": "Middle",
            "stereo-split-source": "Left/Right", "preamp": 0.0,
            "reactivity": 10.0, "lookahead": 0.0,
        },
    }


def limiter_settings(threshold: float = -1.5) -> dict:
    return {
        "mode": "Herm Thin", "oversampling": "True Peak/16 bit",
        "dithering": "None", "sidechain-type": "Internal", "bypass": False,
        "input-gain": 0.0, "output-gain": 0.0, "lookahead": 5.0,
        "attack": 5.0, "release": 8.0, "threshold": threshold,
        "sidechain-preamp": 0.0, "stereo-link": 100.0,
        "alr-attack": 5.0, "alr-release": 50.0, "alr-knee": 0.0,
        "alr-knee-smooth": -5.0, "alr": False, "gain-boost": False,
    }


def build_preset(profile: str, major_version: int, intensity: float = 65.0) -> dict:
    """Build a conservative EasyEffects output preset for v7 or v8+.

    Intensity scales tonal shaping and dynamics. The final limiter and negative
    EQ output gain preserve digital headroom; these are starting points, not
    speaker calibration or a Dolby-licensed processing chain.
    """
    try:
        intensity_value = float(intensity)
    except (TypeError, ValueError) as exc:
        raise ValueError("Intensity must be a finite number from 0 to 100.") from exc
    if not math.isfinite(intensity_value):
        raise ValueError("Intensity must be a finite number from 0 to 100.")
    intensity_value = max(0.0, min(100.0, intensity_value))
    level = intensity_value / 100.0

    suffix = "#0" if major_version >= 8 else ""
    equalizer_key = "equalizer" + suffix
    compressor_key = "compressor" + suffix
    limiter_key = "limiter" + suffix

    if profile == "soft":
        base_gains = [-0.4, -0.2, 0.1, 0.2, 0.1, 0.0, 0.2, 0.3, 0.2, -0.2]
        compressor = compressor_settings("Upward", -30.0, 1.0 + (0.2 * level), 22.0, 260.0, 0.2 * level)
        output_gain = -3.0
    elif profile == "dynamic":
        # Downward compression reduces loud peaks; restrained makeup restores
        # average level, while the final true-peak limiter constrains overs.
        base_gains = [-0.3, 0.1, 0.5, 0.3, 0.0, 0.0, 0.4, 0.7, 0.5, 0.2]
        threshold = -18.0 - (8.0 * level)
        ratio = 1.0 + (1.6 * level)
        attack = 18.0 - (9.0 * level)
        release = 260.0 - (110.0 * level)
        makeup = 1.5 * level
        compressor = compressor_settings("Downward", threshold, ratio, attack, release, makeup)
        output_gain = -3.5
    elif profile == "cinema":
        base_gains = [0.7, 0.9, 0.6, 0.2, -0.3, 0.0, 0.5, 0.7, 0.6, 0.3]
        compressor = compressor_settings("Downward", -22.0, 1.0 + (0.7 * level), 18.0, 240.0, 0.5 * level)
        output_gain = -3.5
    elif profile == "night":
        base_gains = [-0.4, -0.2, 0.0, 0.1, 0.1, 0.1, 0.0, -0.2, -0.5, -0.7]
        threshold = -27.0 - (5.0 * level)
        ratio = 1.0 + (2.75 * level)
        compressor = compressor_settings("Downward", threshold, ratio, 5.0, 300.0, 1.0 * level)
        output_gain = -4.0
    elif profile == "voice":
        base_gains = [-1.0, -0.8, -0.4, 0.0, 0.4, 0.8, 1.1, 0.8, 0.2, -0.4]
        compressor = compressor_settings("Downward", -25.0, 1.0 + (1.0 * level), 10.0, 190.0, 0.5 * level)
        output_gain = -3.5
    elif profile == "bass":
        base_gains = [1.0, 1.4, 1.0, 0.3, -0.3, -0.2, 0.1, 0.3, 0.2, 0.0]
        compressor = compressor_settings("Downward", -23.0, 1.0 + (0.8 * level), 16.0, 210.0, 0.5 * level)
        output_gain = -4.5
    else:
        raise ValueError("Unknown FLASH audio profile: " + profile)

    gains = [round(gain * level, 2) for gain in base_gains]
    output = {
        equalizer_key: equalizer_settings(gains, output_gain=output_gain),
        compressor_key: compressor,
        limiter_key: limiter_settings(threshold=-1.5),
        "plugins_order": [compressor_key, equalizer_key, limiter_key],
    }
    return {"output": output}


def easyeffects_version() -> int:
    text = run_command(["easyeffects", "--version"])
    match = re.search(r"(\d+)\.\d+", text)
    if not match:
        raise AudioCenterError("Could not determine the EasyEffects version.")
    return int(match.group(1))


def easyeffects_preset_directory(major_version: int) -> Path:
    """Return the native EasyEffects preset directory for its major version."""
    if major_version >= 8:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return base / "easyeffects" / "output"


def write_profile_preset(profile: str, intensity: float = 65.0) -> str:
    """Write a generated user preset without replacing any pre-existing file."""
    if profile not in PROFILE_PRESET_NAMES:
        raise ValueError("Unknown FLASH audio profile: " + profile)
    major = easyeffects_version()
    target_dir = easyeffects_preset_directory(major)
    target_dir.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(build_preset(profile, major, intensity), indent=2, sort_keys=True) + "\n"
    intensity_value = max(0.0, min(100.0, float(intensity)))
    base_name = PROFILE_PRESET_NAMES[profile] + " " + str(int(round(intensity_value))) + "%"

    # Reuse an identical FLASH preset; otherwise choose a free filename. This
    # deliberately preserves an existing user preset even if it shares a name.
    for suffix in range(1, 100):
        name = base_name if suffix == 1 else base_name + " (FLASH " + str(suffix) + ")"
        target = target_dir / (name + ".json")
        if target.exists():
            try:
                if target.read_text(encoding="utf-8") == rendered:
                    return name
            except OSError:
                continue
            continue
        temporary = target.with_name(target.name + ".tmp")
        try:
            temporary.write_text(rendered, encoding="utf-8")
            os.replace(temporary, target)
            return name
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
    raise AudioCenterError("Could not allocate a safe filename for the FLASH preset.")


def install_managed_presets() -> List[str]:
    """Create the six standard FLASH presets without replacing user files."""
    created = []
    for profile in PROFILE_PRESET_NAMES:
        before = set(easyeffects_preset_directory(easyeffects_version()).glob("*.json"))
        name = write_profile_preset(profile, 65)
        after = set(easyeffects_preset_directory(easyeffects_version()).glob("*.json"))
        if after - before:
            created.append(name)
    return created


def autostart_file_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return config_home / "autostart" / "flash-audio-profile.desktop"


def build_autostart_entry(profile: str, intensity: int = 65) -> str:
    """Build a per-user XDG autostart entry; it does not run as root."""
    if profile not in PROFILE_PRESET_NAMES:
        raise ValueError("Unknown FLASH audio profile: " + profile)
    intensity_value = max(0, min(100, int(intensity)))
    return (
        AUTOSTART_MARKER + "\n"
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=FLASH Audio Profile (" + PROFILE_PRESET_NAMES[profile] + ")\n"
        "Comment=Apply a FLASH EasyEffects profile in this user's desktop session\n"
        "Exec=/usr/local/bin/flash-audio-control-center --apply-profile "
        + profile + " --intensity " + str(intensity_value) + "\n"
        "TryExec=/usr/local/bin/flash-audio-control-center\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def write_login_profile(
    profile: Optional[str], intensity: int = 65, path: Optional[Path] = None,
) -> Optional[Path]:
    """Enable or disable the user-owned login profile without touching other entries."""
    target = path or autostart_file_path()
    if profile is None:
        if not target.exists():
            return None
        existing = target.read_text(encoding="utf-8", errors="replace")
        if AUTOSTART_MARKER not in existing:
            raise AudioCenterError("The autostart file is not FLASH-owned; refusing to remove it.")
        target.unlink()
        return None
    if target.exists():
        existing = target.read_text(encoding="utf-8", errors="replace")
        if AUTOSTART_MARKER not in existing:
            raise AudioCenterError("The autostart path is already owned by another application.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    try:
        temporary.write_text(build_autostart_entry(profile, intensity), encoding="utf-8")
        os.chmod(temporary, 0o644)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return target


def login_profile_enabled() -> bool:
    path = autostart_file_path()
    try:
        return path.is_file() and AUTOSTART_MARKER in path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def read_login_profile(path: Optional[Path] = None) -> Optional[dict]:
    """Read only a FLASH-marked, bounded profile entry from the current user."""
    target = path or autostart_file_path()
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if AUTOSTART_MARKER not in text:
        return None
    match = re.search(
        r"(?m)^Exec=/usr/local/bin/flash-audio-control-center --apply-profile "
        r"(soft|dynamic|cinema|night|voice|bass) --intensity (\\d+)\\s*$",
        text,
    )
    if not match:
        return None
    intensity = int(match.group(2))
    if not 0 <= intensity <= 100:
        return None
    return {"profile": match.group(1), "intensity": intensity}




def apply_profile_to_session(profile: str, intensity: float = 65.0) -> str:
    """Load a FLASH preset into the active PipeWire/EasyEffects user session."""
    if os.geteuid() == 0:
        raise AudioCenterError("Run audio processing in the logged-in user session, never as root.")
    if not pipewire_active():
        raise AudioCenterError("FLASH enhancement profiles require an active PipeWire session.")
    if shutil.which("easyeffects") is None:
        raise AudioCenterError("EasyEffects is not installed. Re-run the combined audio installer.")
    name = write_profile_preset(profile, intensity)
    run_command(["easyeffects", "--load-preset", name], timeout=20)
    run_command(["easyeffects", "--bypass", "2"], timeout=10)
    return name


def sofa_file() -> Optional[Path]:
    for path in SOFA_CANDIDATES:
        if path.is_file() and os.access(path, os.R_OK):
            return path
    return None


def build_hrtf_config(sofa_path: Path) -> str:
    """Create a 5.1-to-binaural PipeWire filter-chain using a system SOFA HRTF."""
    sofa = str(sofa_path).replace("\\", "\\\\").replace('"', '\\"')
    speakers = (
        ("fl", 30.0, 1), ("fr", 330.0, 2), ("fc", 0.0, 3),
        ("sl", 110.0, 5), ("sr", 250.0, 6),
    )
    nodes = []
    links = []
    inputs = []
    left_links = []
    right_links = []
    for name, azimuth, channel_index in speakers:
        nodes.append(
            '{ type = sofa name = ' + name + ' label = spatializer config = { '
            'blocksize = 128 filename = "' + sofa + '" gain = 0.8 normalize = true } '
            'control = { "Azimuth" = ' + str(azimuth) + ' "Elevation" = 0 "Radius" = 1.0 } }'
        )
        inputs.append(name + ':In')
        left_links.append('{ output = \"' + name + ':Out L\" input = \"mix_l:In ' + str(channel_index) + '\" }')
        right_links.append('{ output = \"' + name + ':Out R\" input = \"mix_r:In ' + str(channel_index) + '\" }')
    inputs.insert(3, 'lfe_low:In')
    left_links.append('{ output = \"lfe_low:Out\" input = \"mix_l:In 4\" }')
    right_links.append('{ output = \"lfe_low:Out\" input = \"mix_r:In 4\" }')
    nodes.extend([
        '{ type = builtin name = lfe_low label = bq_lowpass control = { Freq = 120 Q = 0.707 } }',
        '{ type = builtin name = mix_l label = mixer control = { '
        '"Gain 1" = 0.16 "Gain 2" = 0.16 "Gain 3" = 0.16 '
        '"Gain 4" = 0.12 "Gain 5" = 0.16 "Gain 6" = 0.16 } }',
        '{ type = builtin name = mix_r label = mixer control = { '
        '"Gain 1" = 0.16 "Gain 2" = 0.16 "Gain 3" = 0.16 '
        '"Gain 4" = 0.12 "Gain 5" = 0.16 "Gain 6" = 0.16 } }',
    ])
    links.extend(left_links)
    links.extend(right_links)
    return (
        HRTF_MARKER + "\n"
        "context.modules = [\n"
        "{ name = libpipewire-module-filter-chain args = {\n"
        '  node.description = "FLASH HRTF Virtual Surround"\n'
        '  media.name = "FLASH HRTF Virtual Surround"\n'
        "  filter.graph = {\n"
        "    nodes = [\n      " + "\n      ".join(nodes) + "\n    ]\n"
        "    links = [\n      " + "\n      ".join(links) + "\n    ]\n"
        "    inputs = [ " + " ".join(inputs) + " ]\n"
        "    outputs = [ mix_l:Out mix_r:Out ]\n"
        "  }\n"
        "  capture.props = {\n"
        '    node.name = "flash_virtual_surround_input"\n'
        '    node.description = "FLASH HRTF Virtual Surround"\n'
        '    media.class = "Audio/Sink"\n'
        "    audio.channels = 6\n"
        "    audio.position = [ FL FR FC LFE SL SR ]\n"
        "  }\n"
        "  playback.props = {\n"
        '    node.name = "flash_virtual_surround_output"\n'
        "    node.passive = true\n"
        "    audio.channels = 2\n"
        "    audio.position = [ FL FR ]\n"
        "  }\n"
        "} }\n"
        "]\n"
    )


def hrtf_config_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return config_home / HRTF_CONFIG_RELATIVE


def write_hrtf_config() -> Path:
    if not pipewire_active():
        raise AudioCenterError("HRTF virtual surround requires an active PipeWire session.")
    hrtf = sofa_file()
    if hrtf is None:
        raise AudioCenterError("No system SOFA HRTF file was found. Install libmysofa1 and retry.")
    path = hrtf_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    desired = build_hrtf_config(hrtf)
    if path.exists():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if HRTF_MARKER not in existing:
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "." + str(time.time_ns())
            backup = path.with_name(path.name + ".pre-flash-" + stamp)
            shutil.copy2(path, backup)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(desired, encoding="utf-8")
    os.replace(temporary, path)
    return path


def restart_pipewire() -> None:
    run_command(["systemctl", "--user", "restart", "pipewire.service"], timeout=20)
    time.sleep(2.0)


def enable_hrtf_sink() -> Tuple[Path, bool]:
    path = hrtf_config_path()
    previous = path.read_text(encoding="utf-8", errors="replace") if path.exists() else None
    write_hrtf_config()
    try:
        restart_pipewire()
        sinks = list_sinks()
        present = any("flash_virtual_surround" in name.lower() for name, _ in sinks)
        if not present:
            raise AudioCenterError(
                "PipeWire restarted, but the HRTF sink did not appear. "
                "The installed PipeWire build may lack SOFA support; inspect the user journal."
            )
        return path, True
    except Exception:
        try:
            if previous is None:
                if path.exists() and HRTF_MARKER in path.read_text(encoding="utf-8", errors="replace"):
                    path.unlink()
            else:
                temporary = path.with_name(path.name + ".restore.tmp")
                temporary.write_text(previous, encoding="utf-8")
                os.replace(temporary, path)
            restart_pipewire()
        except Exception:
            pass
        raise


def disable_hrtf_sink() -> None:
    path = hrtf_config_path()
    if not path.exists():
        raise AudioCenterError("The FLASH HRTF configuration is not installed.")
    text = path.read_text(encoding="utf-8", errors="replace")
    if HRTF_MARKER not in text:
        raise AudioCenterError("The config file is not marked as FLASH-owned; refusing to remove it.")
    backups = sorted(path.parent.glob(path.name + ".pre-flash-*"))
    if backups:
        # The earliest backup is the user-owned config captured on first enable.
        shutil.copy2(backups[0], path)
    else:
        path.unlink()
    restart_pipewire()


def set_default_sink(name: str) -> None:
    if not name or "\n" in name:
        raise AudioCenterError("Invalid output device name.")
    run_command(["pactl", "set-default-sink", name])


class AudioCenter:
    def __init__(self, root) -> None:
        import tkinter as tk
        from tkinter import messagebox, ttk

        self.tk = tk
        self.messagebox = messagebox
        self.ttk = ttk
        self.root = root
        self.root.title("FLASH Audio Control Center")
        self.root.geometry("760x690")
        self.root.minsize(650, 580)
        self.root.configure(bg="#11151d")
        self.sink_labels: Dict[str, str] = {}
        self.sink_by_label: Dict[str, str] = {}
        self.sink_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Checking audio services…")
        self.volume_var = tk.IntVar(value=70)
        self.mute_var = tk.StringVar(value="Toggle mute")
        self.dolby_var = tk.StringVar()
        self.surround_var = tk.StringVar()
        saved_login = read_login_profile()
        self.profile_var = tk.StringVar(
            value=(saved_login or {}).get("profile", "dynamic")
        )
        self.login_var = tk.BooleanVar(value=saved_login is not None)
        self.initial_intensity = (saved_login or {}).get("intensity", 65)
        self._build()
        self.refresh()

    def _build(self) -> None:
        tk, ttk = self.tk, self.ttk
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#11151d")
        style.configure("TLabel", background="#11151d", foreground="#e8edf5", font=("Sans", 10))
        style.configure("Header.TLabel", font=("Sans", 19, "bold"), foreground="#f2f6ff")
        style.configure("Sub.TLabel", foreground="#aeb8c8")
        style.configure("TLabelframe", background="#11151d", foreground="#ccd7e8")
        style.configure("TLabelframe.Label", background="#11151d", foreground="#8ab4f8")
        style.configure("TButton", padding=7)
        style.configure("TCombobox", padding=5)
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="FLASH AUDIO CONTROL CENTER", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Linux audio routing • dynamic profiles • spatial processing • Dolby format status",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        output = ttk.LabelFrame(outer, text="Output device", padding=12)
        output.pack(fill="x", pady=5)
        row = ttk.Frame(output)
        row.pack(fill="x")
        self.sink_combo = ttk.Combobox(row, textvariable=self.sink_var, state="readonly")
        self.sink_combo.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Refresh", command=self.refresh).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="Set default", command=self.choose_sink).pack(side="left", padx=(8, 0))
        volume_row = ttk.Frame(output)
        volume_row.pack(fill="x", pady=(10, 0))
        ttk.Label(volume_row, text="Output volume").pack(side="left")
        self.volume_value = ttk.Label(volume_row, text="70%")
        self.volume_value.pack(side="right")
        self.volume_scale = ttk.Scale(volume_row, from_=0, to=100, orient="horizontal",
                                      command=self._volume_preview)
        self.volume_scale.pack(side="left", fill="x", expand=True, padx=10)
        self.volume_scale.set(70)
        ttk.Button(volume_row, text="Apply volume", command=self.apply_volume).pack(side="left", padx=(8, 0))
        ttk.Button(volume_row, text="Mute / unmute", command=self.toggle_mute).pack(side="left", padx=(8, 0))

        effects = ttk.LabelFrame(outer, text="Audio enhancements", padding=12)
        effects.pack(fill="x", pady=5)
        ttk.Label(
            effects,
            text="Choose a one-click profile. Dynamic reduces loud peaks, raises average loudness "
                 "conservatively and ends with a true-peak limiter. Night narrows level differences; "
                 "Voice prioritizes intelligibility; Bass adds a restrained low-frequency lift.",
            wraplength=680, style="Sub.TLabel",
        ).pack(anchor="w", pady=(0, 8))
        profile_row = ttk.Frame(effects)
        profile_row.pack(fill="x")
        for label, profile in (
            ("Soft", "soft"), ("Dynamic", "dynamic"), ("Night", "night"),
            ("Voice", "voice"), ("Bass", "bass"), ("Cinema", "cinema"),
        ):
            ttk.Button(
                profile_row, text="FLASH " + label,
                command=lambda selected=profile: self.load_profile(selected),
            ).pack(side="left", padx=(0, 5))
        intensity_row = ttk.Frame(effects)
        intensity_row.pack(fill="x", pady=(10, 0))
        ttk.Label(intensity_row, text="Profile intensity").pack(side="left")
        self.intensity_scale = ttk.Scale(
            intensity_row, from_=0, to=100, orient="horizontal",
            command=self._intensity_preview,
        )
        self.intensity_scale.pack(side="left", fill="x", expand=True, padx=10)
        self.intensity_scale.set(self.initial_intensity)
        self._intensity_preview(str(self.initial_intensity))
        self.intensity_value = ttk.Label(intensity_row, text="65%")
        self.intensity_value.pack(side="right")
        login_row = ttk.Frame(effects)
        login_row.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(
            login_row, text="Apply selected profile automatically at desktop login",
            variable=self.login_var, command=self.update_login_profile,
        ).pack(side="left")
        utility_row = ttk.Frame(effects)
        utility_row.pack(fill="x", pady=(7, 0))
        ttk.Button(utility_row, text="Bypass effects", command=self.bypass_effects).pack(side="left")
        ttk.Button(utility_row, text="Open EasyEffects", command=self.open_easyeffects).pack(side="left", padx=8)
        ttk.Button(utility_row, text="Mixer", command=self.open_mixer).pack(side="left")

        spatial = ttk.LabelFrame(outer, text="Virtual surround (HRTF)", padding=12)
        spatial.pack(fill="x", pady=5)
        ttk.Label(
            spatial,
            text="Creates a PipeWire 5.1-input to binaural-stereo virtual sink using the installed SOFA "
                 "head-related transfer function. Best results require the game or player to output 5.1 PCM; "
                 "ordinary stereo is not magically converted to discrete surround.",
            wraplength=680, style="Sub.TLabel",
        ).pack(anchor="w")
        spatial_row = ttk.Frame(spatial)
        spatial_row.pack(fill="x", pady=(8, 0))
        ttk.Button(spatial_row, text="Enable HRTF sink", command=self.enable_surround).pack(side="left")
        ttk.Button(spatial_row, text="Remove HRTF sink", command=self.disable_surround).pack(side="left", padx=8)
        ttk.Label(spatial, textvariable=self.surround_var, style="Sub.TLabel", wraplength=680).pack(anchor="w", pady=(8, 0))

        dolby = ttk.LabelFrame(outer, text="Dolby endpoint capabilities", padding=12)
        dolby.pack(fill="x", pady=5)
        ttk.Label(
            dolby,
            textvariable=self.dolby_var, justify="left", wraplength=680,
        ).pack(anchor="w")
        ttk.Label(
            dolby,
            text="This panel reports formats exposed by the active HDMI / S/PDIF endpoint. "
                 "It does not install Dolby Access or provide Dolby-licensed Atmos decoding. "
                 "Bitstream passthrough bypasses software EQ, compression and HRTF effects.",
            style="Sub.TLabel", wraplength=680,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Button(dolby, text="Dolby passthrough setup", command=self.show_dolby_help).pack(anchor="w", pady=(8, 0))

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Label(footer, textvariable=self.status_var, style="Sub.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Button(footer, text="Open system audio settings", command=self.open_mixer).pack(side="right")

    def _selected_sink(self) -> Optional[str]:
        return self.sink_by_label.get(self.sink_var.get())

    def _volume_preview(self, value: str) -> None:
        self.volume_value.configure(text=str(int(float(value))) + "%")

    def _intensity_preview(self, value: str) -> None:
        self.intensity_value.configure(text=str(max(0, min(100, int(float(value))))) + "%")

    def update_login_profile(self) -> None:
        try:
            if self.login_var.get():
                write_login_profile(self.profile_var.get(), int(float(self.intensity_scale.get())))
                self.status_var.set("Selected FLASH profile will be applied at desktop login.")
            else:
                write_login_profile(None)
                self.status_var.set("FLASH automatic profile at login disabled.")
        except (AudioCenterError, OSError, ValueError) as exc:
            self.login_var.set(False)
            self.messagebox.showerror("Login profile", str(exc))

    def refresh(self) -> None:
        try:
            sinks = list_sinks()
            current = run_command(["pactl", "get-default-sink"])
            labels = []
            self.sink_by_label.clear()
            for name, description in sinks:
                label = description + "  [" + name + "]"
                labels.append(label)
                self.sink_by_label[label] = name
                if name == current:
                    self.sink_var.set(label)
            self.sink_combo.configure(values=labels)
            if not labels:
                self.sink_var.set("")
            try:
                volume_text = run_command(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
                match = re.search(r"(\d+)%", volume_text)
                if match:
                    value = max(0, min(100, int(match.group(1))))
                    self.volume_scale.set(value)
                    self.volume_value.configure(text=str(value) + "%")
            except AudioCenterError:
                pass
            metadata = collect_dolby_metadata()
            self.dolby_var.set("\n".join("• " + item for item in parse_dolby_capabilities(metadata)))
            config = hrtf_config_path()
            self.surround_var.set(
                "HRTF config: enabled" if config.exists() and HRTF_MARKER in config.read_text(encoding="utf-8", errors="replace")
                else "HRTF config: not enabled"
            )
            state = "PipeWire active" if pipewire_active() else "PulseAudio / other audio session"
            self.status_var.set(state + " • " + str(len(sinks)) + " output device(s)")
        except AudioCenterError as exc:
            self.status_var.set("Audio status unavailable: " + str(exc))

    def choose_sink(self) -> None:
        try:
            name = self._selected_sink()
            if not name:
                raise AudioCenterError("Select an output device first.")
            set_default_sink(name)
            self.refresh()
        except AudioCenterError as exc:
            self.messagebox.showerror("Output device", str(exc))

    def apply_volume(self) -> None:
        try:
            value = max(0, min(100, int(float(self.volume_scale.get()))))
            run_command(["pactl", "set-sink-volume", "@DEFAULT_SINK@", str(value) + "%"])
            self.refresh()
        except (AudioCenterError, ValueError) as exc:
            self.messagebox.showerror("Volume", str(exc))

    def toggle_mute(self) -> None:
        try:
            run_command(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
            self.refresh()
        except AudioCenterError as exc:
            self.messagebox.showerror("Mute", str(exc))

    def load_profile(self, profile: str) -> None:
        try:
            intensity = int(float(self.intensity_scale.get()))
            name = apply_profile_to_session(profile, intensity)
            self.profile_var.set(profile)
            if self.login_var.get():
                write_login_profile(profile, intensity)
            self.status_var.set("Loaded " + name + " • " + str(intensity) + "% intensity")
        except (AudioCenterError, OSError, ValueError) as exc:
            self.messagebox.showerror("Audio profile", str(exc))

    def bypass_effects(self) -> None:
        try:
            if shutil.which("easyeffects") is None:
                raise AudioCenterError("EasyEffects is not installed.")
            run_command(["easyeffects", "--bypass", "1"])
            self.status_var.set("EasyEffects processing bypassed")
        except AudioCenterError as exc:
            self.messagebox.showerror("Effects bypass", str(exc))


    def show_dolby_help(self) -> None:
        self.messagebox.showinfo(
            "Dolby digital passthrough",
            "1. Connect the receiver, soundbar or TV by HDMI / S/PDIF.\n"
            "2. Open Mixer and use the Configuration tab to select an IEC958/HDMI profile "
            "that the receiver supports.\n"
            "3. In a player that supports bitstream output, enable AC-3 / E-AC-3 passthrough "
            "only when the endpoint advertises that format.\n\n"
            "Encoded passthrough bypasses EasyEffects, EQ, loudness compression and HRTF. "
            "Disable passthrough and use decoded PCM when you want those software effects.\n\n"
            "Atmos cannot be inferred from AC-3/E-AC-3 alone. Dolby Access is not available "
            "as a native Linux app; this panel does not provide licensed Dolby decoding.",
        )
    def open_easyeffects(self) -> None:
        self._open_application("easyeffects")

    def open_mixer(self) -> None:
        self._open_application("pavucontrol")

    def _open_application(self, name: str) -> None:
        executable = shutil.which(name)
        if not executable:
            self.messagebox.showerror("Application unavailable", name + " is not installed.")
            return
        try:
            subprocess.Popen([executable], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.messagebox.showerror("Launch failed", str(exc))

    def enable_surround(self) -> None:
        if not pipewire_active():
            self.messagebox.showinfo("PipeWire required", "HRTF virtual surround requires an active PipeWire session.")
            return
        if not self.messagebox.askyesno(
            "Enable HRTF virtual surround",
            "This writes a FLASH-owned PipeWire filter-chain file and restarts the user PipeWire service. "
            "Audio playback will pause briefly. Continue?",
        ):
            return
        try:
            path, _ = enable_hrtf_sink()
            self.status_var.set("HRTF sink created. Select FLASH HRTF Virtual Surround as the output device.")
            self.surround_var.set("HRTF config enabled: " + str(path))
            self.refresh()
        except (AudioCenterError, OSError) as exc:
            self.messagebox.showerror("HRTF setup failed", str(exc))
            self.refresh()

    def disable_surround(self) -> None:
        if not self.messagebox.askyesno(
            "Remove HRTF virtual surround",
            "Remove only the FLASH-owned HRTF configuration and restart PipeWire?",
        ):
            return
        try:
            disable_hrtf_sink()
            self.status_var.set("FLASH HRTF virtual surround removed.")
            self.refresh()
        except (AudioCenterError, OSError) as exc:
            self.messagebox.showerror("HRTF removal", str(exc))


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="FLASH Linux audio profile control center")
    parser.add_argument(
        "--apply-profile", choices=tuple(PROFILE_PRESET_NAMES),
        help="apply a preset in the current user's PipeWire/EasyEffects session",
    )
    parser.add_argument(
        "--intensity", type=int, default=65,
        help="profile intensity from 0 to 100 (default: 65)",
    )
    args = parser.parse_args(argv)

    if os.geteuid() == 0:
        print("Do not run FLASH Audio Control Center with sudo; launch it from your desktop session.", file=sys.stderr)
        return 2

    if args.apply_profile:
        if not 0 <= args.intensity <= 100:
            print("Intensity must be between 0 and 100.", file=sys.stderr)
            return 2
        try:
            name = apply_profile_to_session(args.apply_profile, args.intensity)
        except (AudioCenterError, OSError, ValueError) as exc:
            print("FLASH audio profile failed: " + str(exc), file=sys.stderr)
            return 1
        print("Applied " + name)
        return 0

    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter is unavailable. Install python3-tk.", file=sys.stderr)
        return 2
    root = tk.Tk()
    AudioCenter(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
