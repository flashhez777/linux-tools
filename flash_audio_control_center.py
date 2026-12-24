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
import tempfile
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
        r"(soft|dynamic|cinema|night|voice|bass) --intensity (\d+)\s*$",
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




PIPEWIRE_TUNING_MARKER = "# FLASH-AUDIO-PIPEWIRE-TUNING-V1"
RECOVERY_SERVICE_MARKER = "# FLASH-AUDIO-RECOVERY-SERVICE-V1"
RECOVERY_SERVICE_NAME = "flash-audio-recovery.service"
LATENCY_TUNER_SERVICE_MARKER = "# FLASH-AUDIO-LATENCY-TUNER-SERVICE-V1"
LATENCY_TUNER_SERVICE_NAME = "flash-audio-latency-tuner.service"
LATENCY_TUNER_SCRIPT = Path("/usr/local/lib/flash-audio-latency-tuner/flash-audio-latency-tuner.py")
LATENCY_PROFILES = {
    "balanced": {"quantum": 512, "minimum": 256, "maximum": 1024},
    "low-latency": {"quantum": 128, "minimum": 64, "maximum": 512},
    "powersave": {"quantum": 1024, "minimum": 1024, "maximum": 2048},
}


def xdg_config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))


def pipewire_tuning_path(config_home: Optional[Path] = None) -> Path:
    return (config_home or xdg_config_home()) / "pipewire" / "pipewire.conf.d" / "99-flash-audio-tuning.conf"


def build_pipewire_tuning_config(
    profile: str = "balanced", cpu_count: Optional[int] = None,
) -> str:
    """Build a supported PipeWire configuration drop-in for a selected latency tier."""
    if profile not in LATENCY_PROFILES:
        raise ValueError("Unknown latency profile: " + profile)
    values = dict(LATENCY_PROFILES[profile])
    if profile == "balanced" and (cpu_count or os.cpu_count() or 1) <= 2:
        values = {"quantum": 1024, "minimum": 512, "maximum": 2048}
    return (
        PIPEWIRE_TUNING_MARKER + "\n"
        "# FLASH latency-profile: " + profile + "\n"
        "# FLASH latency / stability tuning. Values are audio frames.\n"
        "# The sample rate remains under PipeWire and device control.\n"
        "context.properties = {\n"
        "    clock.power-of-two-quantum = true\n"
        "    default.clock.quantum = " + str(values["quantum"]) + "\n"
        "    default.clock.min-quantum = " + str(values["minimum"]) + "\n"
        "    default.clock.max-quantum = " + str(values["maximum"]) + "\n"
        "}\n"
    )


def detect_latency_profile(config_home: Optional[Path] = None) -> str:
    """Identify a FLASH-owned latency tier from its current drop-in."""
    try:
        text = pipewire_tuning_path(config_home).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "balanced"
    if PIPEWIRE_TUNING_MARKER not in text:
        return "balanced"
    profile_match = re.search(r"(?m)^# FLASH latency-profile: (balanced|low-latency|powersave)\s*$", text)
    if profile_match:
        return profile_match.group(1)
    match = re.search(r"(?m)^\s*default\.clock\.quantum\s*=\s*(\d+)\s*$", text)
    if not match:
        return "balanced"
    quantum = int(match.group(1))
    return min(
        LATENCY_PROFILES,
        key=lambda profile: abs(LATENCY_PROFILES[profile]["quantum"] - quantum),
    )


def write_pipewire_tuning(
    profile: str = "balanced", config_home: Optional[Path] = None,
    cpu_count: Optional[int] = None,
) -> Tuple[Path, bool]:
    """Atomically install the FLASH user drop-in, preserving any pre-existing file."""
    path = pipewire_tuning_path(config_home)
    desired = build_pipewire_tuning_config(profile, cpu_count)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        previous = path.read_text(encoding="utf-8", errors="replace")
        if previous == desired:
            return path, False
        if PIPEWIRE_TUNING_MARKER not in previous:
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "." + str(time.time_ns())
            backup = path.with_name(path.name + ".pre-flash-" + stamp)
            shutil.copy2(path, backup)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(desired, encoding="utf-8")
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return path, True


def restore_pipewire_tuning(config_home: Optional[Path] = None) -> bool:
    """Restore the first user configuration snapshot or remove the FLASH drop-in."""
    path = pipewire_tuning_path(config_home)
    if not path.exists():
        return False
    current = path.read_text(encoding="utf-8", errors="replace")
    if PIPEWIRE_TUNING_MARKER not in current:
        raise AudioCenterError("The PipeWire tuning file is not FLASH-owned; refusing to remove it.")
    backups = sorted(path.parent.glob(path.name + ".pre-flash-*"))
    if backups:
        temporary = path.with_name(path.name + ".restore.tmp")
        try:
            shutil.copy2(backups[0], temporary)
            os.replace(temporary, path)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
    else:
        path.unlink()
    return True


def build_recovery_service(stack: str) -> str:
    if stack not in ("pipewire", "pulseaudio"):
        raise ValueError("Audio stack must be pipewire or pulseaudio.")
    helper = "/usr/local/lib/flash-audio-control-center/flash_audio_control_center.py"
    return (
        RECOVERY_SERVICE_MARKER + "\n"
        "[Unit]\n"
        "Description=FLASH automatic user-session audio recovery\n"
        "StartLimitIntervalSec=0\n\n"
        "[Service]\n"
        "Type=simple\n"
        "ExecStart=/usr/bin/python3 " + helper + " --watch-recovery --stack " + stack + "\n"
        "Restart=on-failure\n"
        "RestartSec=5\n"
        "NoNewPrivileges=yes\n"
        "PrivateTmp=yes\n"
        "ProtectSystem=strict\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def recovery_service_path(config_home: Optional[Path] = None) -> Path:
    return (config_home or xdg_config_home()) / "systemd" / "user" / RECOVERY_SERVICE_NAME


def latency_tuner_service_path(config_home: Optional[Path] = None) -> Path:
    return (config_home or xdg_config_home()) / "systemd" / "user" / LATENCY_TUNER_SERVICE_NAME


def build_latency_tuner_service() -> str:
    return (
        LATENCY_TUNER_SERVICE_MARKER + "\n"
        "[Unit]\n"
        "Description=FLASH adaptive PipeWire audio latency tuner\n"
        "Documentation=https://github.com/flashhez777/linux-tools\n"
        "After=pipewire.service wireplumber.service\n"
        "ConditionPathExists=" + str(LATENCY_TUNER_SCRIPT) + "\n\n"
        "[Service]\n"
        "Type=simple\n"
        "ExecStart=/usr/bin/python3 " + str(LATENCY_TUNER_SCRIPT) + " daemon\n"
        "Restart=on-failure\n"
        "RestartSec=5\n"
        "KillSignal=SIGTERM\n"
        "TimeoutStopSec=15\n"
        "UMask=0077\n"
        "NoNewPrivileges=true\n"
        "PrivateTmp=true\n"
        "ProtectSystem=full\n"
        "ProtectKernelTunables=true\n"
        "ProtectKernelModules=true\n"
        "ProtectControlGroups=true\n"
        "RestrictSUIDSGID=true\n"
        "LockPersonality=true\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def latency_tuner_service_installed() -> bool:
    try:
        return latency_tuner_service_path().is_file() and (
            LATENCY_TUNER_SERVICE_MARKER in
            latency_tuner_service_path().read_text(encoding="utf-8", errors="replace")
        )
    except OSError:
        return False


def stop_latency_tuner_service() -> bool:
    if not latency_tuner_service_installed():
        return False
    result = subprocess.run(
        ["systemctl", "--user", "stop", LATENCY_TUNER_SERVICE_NAME],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=20, check=False,
    )
    return result.returncode == 0


def start_latency_tuner_service() -> bool:
    if not latency_tuner_service_installed():
        return False
    result = subprocess.run(
        ["systemctl", "--user", "daemon-reload"],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=10, check=False,
    )
    if result.returncode != 0:
        return False
    result = subprocess.run(
        ["systemctl", "--user", "enable", "--now", LATENCY_TUNER_SERVICE_NAME],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=20, check=False,
    )
    return result.returncode == 0


def disable_latency_tuner_service() -> bool:
    if not latency_tuner_service_installed():
        return False
    result = subprocess.run(
        ["systemctl", "--user", "disable", "--now", LATENCY_TUNER_SERVICE_NAME],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=20, check=False,
    )
    return result.returncode == 0


def install_latency_tuner_service(
    config_home: Optional[Path] = None, enable: bool = True,
) -> Path:
    if not LATENCY_TUNER_SCRIPT.is_file():
        raise AudioCenterError("The FLASH adaptive latency tuner script is missing.")
    missing_tools = [
        name for name in ("pw-metadata", "pw-top") if shutil.which(name) is None
    ]
    if missing_tools:
        raise AudioCenterError(
            "Adaptive PipeWire tuning requires " + ", ".join(missing_tools)
            + "; install the pipewire-bin package and rerun audio repair."
        )
    path = latency_tuner_service_path(config_home)
    desired = build_latency_tuner_service()
    if path.exists() and LATENCY_TUNER_SERVICE_MARKER not in path.read_text(
        encoding="utf-8", errors="replace"
    ):
        raise AudioCenterError("A non-FLASH latency tuner service already exists at " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(desired, encoding="utf-8")
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    if enable and not start_latency_tuner_service():
        raise AudioCenterError("Could not enable the FLASH adaptive latency service.")
    return path


def install_recovery_service(
    stack: str, config_home: Optional[Path] = None, enable: bool = True,
) -> Path:
    path = recovery_service_path(config_home)
    desired = build_recovery_service(stack)
    if path.exists() and RECOVERY_SERVICE_MARKER not in path.read_text(encoding="utf-8", errors="replace"):
        raise AudioCenterError("A non-FLASH recovery service already exists at " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(desired, encoding="utf-8")
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    if enable:
        run_command(["systemctl", "--user", "daemon-reload"])
        run_command(["systemctl", "--user", "enable", "--now", RECOVERY_SERVICE_NAME], timeout=20)
    return path


def probe_audio_stack(stack: str) -> dict:
    """Probe the sound server and only the user units belonging to its active stack."""
    server = subprocess.run(
        ["pactl", "info"], text=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=6, check=False,
    )
    server_text = server.stdout if server.returncode == 0 else ""
    server_name_match = re.search(r"(?m)^Server Name:\s*(.+)$", server_text)
    server_name = server_name_match.group(1).strip() if server_name_match else ""
    expected_server = bool(server_name) and (
        ("pipewire" in server_name.lower()) if stack == "pipewire"
        else ("pipewire" not in server_name.lower())
    )

    units = (
        ("pipewire.service", "wireplumber.service", "pipewire-pulse.service")
        if stack == "pipewire" else ("pulseaudio.service", "pulseaudio.socket")
    )
    unit_states = {}
    for unit in units:
        loaded = subprocess.run(
            ["systemctl", "--user", "show", "-p", "LoadState", "--value", unit],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=5, check=False,
        )
        if loaded.returncode != 0 or loaded.stdout.strip() == "not-found":
            continue
        active = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", unit],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=5, check=False,
        ).returncode == 0
        unit_states[unit] = active

    sinks_result = subprocess.run(
        ["pactl", "list", "short", "sinks"], text=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=6, check=False,
    ) if server.returncode == 0 else None
    sink_lines = [
        line for line in (sinks_result.stdout.splitlines() if sinks_result and sinks_result.returncode == 0 else [])
        if line.strip()
    ]
    real_sinks = [
        line for line in sink_lines
        if not re.search(r"auto_null|dummy|null_output", line, re.IGNORECASE)
    ]
    failed_units = [unit for unit, active in unit_states.items() if not active]
    return {
        "server_ok": expected_server,
        "server_name": server_name or "unavailable",
        "unit_states": unit_states,
        "failed_units": failed_units,
        "real_sinks": real_sinks,
        # A responsive expected server is healthy even if it currently has no
        # hardware sink or a socket-activated unit reports inactive. Those
        # conditions need hardware/ALSA diagnosis, not a restart loop.
        "healthy": expected_server,
    }


def recover_audio_stack(stack: str) -> List[str]:
    """Restart only installed units for the already-selected user audio stack."""
    units = (
        ("pipewire.service", "wireplumber.service", "pipewire-pulse.service")
        if stack == "pipewire" else ("pulseaudio.service", "pulseaudio.socket")
    )
    restarted = []
    for unit in units:
        loaded = subprocess.run(
            ["systemctl", "--user", "show", "-p", "LoadState", "--value", unit],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=5, check=False,
        )
        if loaded.returncode != 0 or loaded.stdout.strip() == "not-found":
            continue
        subprocess.run(
            ["systemctl", "--user", "reset-failed", unit],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
        )
        result = subprocess.run(
            ["systemctl", "--user", "restart", unit],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=20, check=False,
        )
        if result.returncode == 0:
            restarted.append(unit)
    if stack == "pulseaudio" and "pulseaudio.service" not in restarted:
        # Some desktop sessions autospawn PulseAudio without a systemd user
        # service. If its server is unreachable, use its supported start path.
        executable = shutil.which("pulseaudio")
        if executable:
            result = subprocess.run(
                [executable, "--start"], text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=20, check=False,
            )
            if result.returncode == 0:
                restarted.append("pulseaudio --start")
    return restarted


def watch_audio_recovery(stack: str, interval: int = 20) -> None:
    """Run a throttled watchdog; an empty device list alone never triggers restarts."""
    if stack not in ("pipewire", "pulseaudio"):
        raise ValueError("Audio stack must be pipewire or pulseaudio.")
    failures = 0
    last_recovery = float("-inf")
    last_no_device_notice = 0.0
    print("[FLASH][AUDIO] Recovery watchdog active for " + stack, flush=True)
    while True:
        try:
            status = probe_audio_stack(stack)
            if status["healthy"]:
                failures = 0
                if not status["real_sinks"] and time.monotonic() - last_no_device_notice >= 300:
                    print(
                        "[FLASH][AUDIO][WARN] Audio server is responsive but no hardware output sink is exposed. "
                        "A restart will not repair missing ALSA hardware; inspect drivers/firmware.",
                        flush=True,
                    )
                    last_no_device_notice = time.monotonic()
            else:
                failures += 1
                print(
                    "[FLASH][AUDIO][WARN] Audio health check failed (" + str(failures) +
                    "/3); server=" + status["server_name"] +
                    "; inactive units=" + ",".join(status["failed_units"]),
                    flush=True,
                )
                now = time.monotonic()
                if failures >= 3 and now - last_recovery >= 60:
                    restarted = recover_audio_stack(stack)
                    if restarted:
                        print("[FLASH][AUDIO] Restarted: " + ", ".join(restarted), flush=True)
                    else:
                        print("[FLASH][AUDIO][ERROR] No managed audio units could be restarted.", flush=True)
                    last_recovery = now
                    failures = 0
        except Exception as exc:
            print("[FLASH][AUDIO][ERROR] Watchdog cycle failed: " + str(exc), flush=True)
        time.sleep(max(10, int(interval)))


def setup_automatic_audio(
    stack: str, profile: str = "dynamic", intensity: int = 65,
    latency: str = "balanced",
) -> List[str]:
    """Install tuned EasyEffects preset, apply it now, and persist user recovery."""
    if stack not in ("pipewire", "pulseaudio"):
        raise ValueError("Audio stack must be pipewire or pulseaudio.")
    if not 0 <= int(intensity) <= 100:
        raise ValueError("Profile intensity must be between 0 and 100.")
    messages: List[str] = []
    if stack == "pipewire":
        # Stop adaptive writes while the fixed PipeWire configuration is
        # replaced. Stopping the tuner performs its own guarded rollback.
        stop_latency_tuner_service()
        try:
            path, changed = write_pipewire_tuning(latency)
            messages.append(("Wrote " if changed else "Verified ") + str(path))
            if changed and pipewire_active():
                restart_pipewire()
                messages.append("Restarted the user PipeWire service to load latency settings.")
        except (AudioCenterError, OSError, ValueError, subprocess.SubprocessError) as exc:
            messages.append("PipeWire latency setup failed: " + str(exc))

        if shutil.which("easyeffects") is None:
            messages.append("EasyEffects is not installed; preset installation was skipped.")
        else:
            try:
                preset_name = write_profile_preset(profile, intensity)
                messages.append("Installed tuned EasyEffects preset: " + preset_name)
                write_login_profile(profile, intensity)
                if pipewire_active():
                    applied_name = apply_profile_to_session(profile, intensity)
                    messages.append("Applied now and saved for desktop login: " + applied_name)
                else:
                    messages.append("Saved the profile for login; PipeWire is not currently responding.")
            except (AudioCenterError, OSError, ValueError, subprocess.SubprocessError) as exc:
                messages.append("EasyEffects profile setup failed: " + str(exc))

        try:
            tuner_service = install_latency_tuner_service()
            messages.append("Enabled adaptive XRUN-aware latency tuner: " + str(tuner_service))
        except (AudioCenterError, OSError, subprocess.SubprocessError) as exc:
            messages.append("Adaptive latency tuner was not enabled: " + str(exc))

    service = install_recovery_service(stack)
    messages.append("Enabled user recovery service: " + str(service))
    return messages

class AudioCenter:
    def __init__(self, root) -> None:
        import tkinter as tk
        from tkinter import messagebox, ttk

        self.tk = tk
        self.messagebox = messagebox
        self.ttk = ttk
        self.root = root
        self.root.title("FLASH Audio Control Center")
        self.root.geometry("820x880")
        self.root.minsize(680, 720)
        self.root.configure(bg="#11151d")
        self.sink_labels: Dict[str, str] = {}
        self.sink_by_label: Dict[str, str] = {}
        self.sink_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Checking audio services…")
        self.volume_var = tk.IntVar(value=70)
        self.mute_var = tk.StringVar(value="Toggle mute")
        self.dolby_var = tk.StringVar()
        self.surround_var = tk.StringVar()
        self.latency_var = tk.StringVar(value=detect_latency_profile())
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
        self.intensity_value = ttk.Label(intensity_row, text=str(self.initial_intensity) + "%")
        self.intensity_value.pack(side="right")
        self._intensity_preview(str(self.initial_intensity))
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

        latency = ttk.LabelFrame(outer, text="PipeWire latency and automatic recovery", padding=12)
        latency.pack(fill="x", pady=5)
        ttk.Label(
            latency,
            text="Balanced is the stable default. Low-latency reduces graph buffering and may cause "
                 "xruns on busy or older hardware. Powersave increases buffering and reduces wakeups. "
                 "Applying a profile restarts PipeWire in this user session.",
            wraplength=680, style="Sub.TLabel",
        ).pack(anchor="w", pady=(0, 8))
        latency_row = ttk.Frame(latency)
        latency_row.pack(fill="x")
        ttk.Label(latency_row, text="Latency profile").pack(side="left")
        latency_combo = ttk.Combobox(
            latency_row, textvariable=self.latency_var, state="readonly",
            values=tuple(LATENCY_PROFILES), width=18,
        )
        latency_combo.pack(side="left", padx=8)
        ttk.Button(
            latency_row, text="Apply latency profile", command=self.apply_latency_profile,
        ).pack(side="left", padx=4)
        ttk.Button(
            latency_row, text="Restore previous settings", command=self.restore_latency_profile,
        ).pack(side="left", padx=4)
        ttk.Button(
            latency_row, text="Adaptive tuner status", command=self.show_latency_tuner_status,
        ).pack(side="left", padx=4)
        ttk.Label(
            latency,
            text="Adaptive latency service monitors PipeWire XRUN counters every 20 seconds: it raises "
                 "quantum when errors increase and lowers it only after six stable checks. A separate "
                 "recovery watchdog restarts the user audio stack only after repeated server failures.",
            wraplength=680, style="Sub.TLabel",
        ).pack(anchor="w", pady=(8, 0))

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

    def apply_latency_profile(self) -> None:
        if not pipewire_active():
            self.messagebox.showinfo(
                "PipeWire required",
                "Latency tuning requires the active PipeWire audio stack. Native PulseAudio was left unchanged.",
            )
            return
        profile = self.latency_var.get()
        if profile not in LATENCY_PROFILES:
            self.messagebox.showerror("Latency profile", "Select a valid latency profile.")
            return
        if not self.messagebox.askyesno(
            "Apply PipeWire latency profile",
            "Write the FLASH-owned user configuration and restart PipeWire? Audio playback will pause briefly.",
        ):
            return
        try:
            stop_latency_tuner_service()
            path, changed = write_pipewire_tuning(profile)
            if changed:
                restart_pipewire()
            tuner_started = start_latency_tuner_service()
            if tuner_started:
                detail = "; adaptive XRUN tuner active"
            elif latency_tuner_service_installed():
                detail = "; adaptive tuner could not be started"
            else:
                detail = "; adaptive tuner is not installed"
            self.status_var.set(
                ("Applied " if changed else "Latency profile already configured: ")
                + profile + detail
            )
            self.refresh()
        except (AudioCenterError, OSError, ValueError, subprocess.SubprocessError) as exc:
            self.messagebox.showerror("Latency tuning failed", str(exc))

    def restore_latency_profile(self) -> None:
        if not self.messagebox.askyesno(
            "Restore PipeWire configuration",
            "Restore the first PipeWire configuration backup, or remove only the FLASH-owned tuning file, then restart PipeWire?",
        ):
            return
        try:
            stop_latency_tuner_service()
            changed = restore_pipewire_tuning()
            if changed and pipewire_active():
                restart_pipewire()
            disable_latency_tuner_service()
            self.latency_var.set("balanced")
            self.status_var.set(
                "Previous PipeWire configuration restored; adaptive tuner disabled."
                if changed else "No FLASH latency tuning was installed; adaptive tuner disabled."
            )
            self.refresh()
        except (AudioCenterError, OSError, subprocess.SubprocessError) as exc:
            self.messagebox.showerror("Latency restore failed", str(exc))

    def show_latency_tuner_status(self) -> None:
        if not LATENCY_TUNER_SCRIPT.is_file():
            self.messagebox.showinfo("Adaptive latency tuner", "The FLASH adaptive latency tuner is not installed.")
            return
        try:
            result = subprocess.run(
                ["/usr/bin/python3", str(LATENCY_TUNER_SCRIPT), "status"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=12, check=False,
            )
            output = (result.stdout or result.stderr).strip()
            if not output:
                output = "No status output was returned."
            self.messagebox.showinfo("Adaptive latency tuner status", output)
        except (OSError, subprocess.SubprocessError) as exc:
            self.messagebox.showerror("Adaptive latency tuner", str(exc))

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
    parser.add_argument("--intensity", type=int, default=65, help="profile intensity from 0 to 100")
    parser.add_argument("--setup-automatic", action="store_true", help="install tuned profile, latency and recovery service")
    parser.add_argument("--stack", choices=("pipewire", "pulseaudio"), help="active audio server for recovery service")
    parser.add_argument("--latency", choices=tuple(LATENCY_PROFILES), default="balanced", help="PipeWire latency tier")
    parser.add_argument("--latency-profile", choices=tuple(LATENCY_PROFILES), help="write and apply a PipeWire latency tier")
    parser.add_argument("--restore-latency", action="store_true", help="restore prior PipeWire latency configuration")
    parser.add_argument("--watch-recovery", action="store_true", help="run the user-session recovery watchdog")
    args = parser.parse_args(argv)

    if os.geteuid() == 0:
        print("Do not run FLASH Audio Control Center with sudo; launch it from your desktop session.", file=sys.stderr)
        return 2

    try:
        if args.watch_recovery:
            if not args.stack:
                parser.error("--watch-recovery requires --stack")
            watch_audio_recovery(args.stack)
            return 0
        if args.setup_automatic:
            if not args.stack:
                parser.error("--setup-automatic requires --stack")
            messages = setup_automatic_audio(
                args.stack, args.apply_profile or "dynamic", args.intensity, args.latency,
            )
            for message in messages:
                print("[FLASH][AUDIO] " + message)
            if args.stack == "pipewire":
                profile_applied = any(
                    message.startswith("Applied now and saved for desktop login:")
                    for message in messages
                )
                adaptive_enabled = any(
                    message.startswith("Enabled adaptive XRUN-aware latency tuner:")
                    for message in messages
                )
                if not profile_applied or not adaptive_enabled:
                    return 1
            return 0
        if args.apply_profile:
            if not 0 <= args.intensity <= 100:
                parser.error("--intensity must be between 0 and 100")
            name = apply_profile_to_session(args.apply_profile, args.intensity)
            print("Applied " + name)
            return 0
        if args.latency_profile:
            if not pipewire_active():
                raise AudioCenterError("Latency profiles require an active PipeWire session.")
            stop_latency_tuner_service()
            path, changed = write_pipewire_tuning(args.latency_profile)
            if changed:
                restart_pipewire()
            adaptive_started = start_latency_tuner_service()
            print(
                ("Applied " if changed else "Already active: ") + args.latency_profile
                + " (" + str(path) + ")"
                + ("; adaptive XRUN tuner enabled." if adaptive_started else "; adaptive tuner unavailable.")
            )
            return 0 if adaptive_started or not latency_tuner_service_installed() else 1
        if args.restore_latency:
            stop_latency_tuner_service()
            changed = restore_pipewire_tuning()
            if changed and pipewire_active():
                restart_pipewire()
            disabled = disable_latency_tuner_service()
            print(
                ("Previous PipeWire tuning restored." if changed else "No FLASH latency profile was installed.")
                + (" Adaptive latency service disabled." if disabled else "")
            )
            return 0
    except (AudioCenterError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print("FLASH audio operation failed: " + str(exc), file=sys.stderr)
        return 1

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
