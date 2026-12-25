#!/usr/bin/env python3
# FLASH_GEFORCE_NOW_KALI_V1
"""FLASH GeForce NOW for Kali: official client launcher and diagnostics."""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import shlex
import socket
import subprocess
import sys
import threading
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from flash_gfn_native_integration import (
    install_native_desktop_integration,
    native_desktop_integration_status,
    remove_native_desktop_integration,
)

APP_ID = "com.nvidia.geforcenow"
FLATPAK_REMOTE = "GeForceNOW"
FLATPAK_REMOTE_URL = "https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo"
FLATHUB_REMOTE = "flathub"
FLATHUB_REMOTE_URL = "https://dl.flathub.org/repo/flathub.flatpakrepo"
FREEDESKTOP_RUNTIME_ID = "org.freedesktop.Platform"
WEB_CLIENT_URL = "https://play.geforcenow.com/mall/"
EU_MEMBERSHIPS_URL = "https://www.nvidia.com/en-eu/geforce-now/premium-memberships/"
US_MEMBERSHIPS_URL = "https://www.nvidia.com/en-us/geforce-now/premium-memberships/"
SYSTEM_REQUIREMENTS_URL = "https://www.nvidia.com/en-eu/geforce-now/system-reqs/"
NETWORK_TEST_URL = "https://nvidia.custhelp.com/app/answers/detail/a_id/5224"
SERVER_LOCATION_URL = "https://nvidia.custhelp.com/app/answers/detail/a_id/5283"
QOS_SCHEDULER_DOCS_URL = "https://github.com/flashhez777/linux-tools/blob/main/docs/FLASH-QOS-SCHEDULER.md"
QOS_INSTALLER_URL = "https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-qos-scheduler.sh"
QOS_UNINSTALLER_URL = "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-qos-scheduler-uninstall.sh"
QOS_INSTALLER_MARKER = "FLASH_QOS_SCHEDULER_INSTALLER_V1"
QOS_UNINSTALLER_MARKER = "FLASH_QOS_SCHEDULER_UNINSTALLER_V1"
CONTROLLER_BRIDGE_INSTALLER_NAME = "install-flash-geforce-now-controller-bridge.sh"
CONTROLLER_BRIDGE_INSTALLER_URL = "https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-controller-bridge.sh"
CONTROLLER_BRIDGE_INFO = (
    "[FLASH][WARN] Unified controller HID service is not active. "
    "Use --install-controller-bridge to install the kernel UHID-backed controller service."
)
CLOUDFLARE_DOWNLOAD_URL = "https://speed.cloudflare.com/__down?bytes=8000000"

# Current NVIDIA-published Ultimate bandwidth recommendations. These are preflight
# targets only: the account, selected service client, game, region and host hardware
# still decide which streaming modes are actually available.
ULTIMATE_STREAMING_PROFILES: dict[str, dict[str, Any]] = {
    "competitive-360": {
        "label": "FHD / 360 FPS High Refresh",
        "resolution": "1920x1080",
        "fps": 360,
        "minimum_mbps": 55,
        "notes": "NVIDIA's Linux-specific support matrix lists FHD/360 FPS for Ultimate with an RTX 5080 Ready game and an eligible GPU. Configure high-refresh streaming in the native Linux app's Custom mode; NVIDIA documents the dedicated Reflex Competitive mode as Windows-only, so FLASH does not claim Linux Reflex Competitive support.",
    },
    "qhd120": {
        "label": "QHD / 120 FPS",
        "resolution": "2560x1440",
        "fps": 120,
        "minimum_mbps": 35,
        "notes": "Ultimate supports QHD/UW-QHD at 120 FPS on supported NVIDIA GeForce 10 Series+, Intel UHD 730/750 (11th Gen+), or AMD RDNA 1+ hardware.",
    },
    "fhd240": {
        "label": "FHD / 240 FPS High Refresh",
        "resolution": "1920x1080",
        "fps": 240,
        "minimum_mbps": 35,
        "notes": "NVIDIA's detailed Linux internet-requirements bullet specifies 35 Mbps for FHD/240 FPS on Ultimate. A separate summary line groups FHD/QHD 240/360 FPS at 55 Mbps; FLASH uses the specific 35 Mbps FHD/240 floor, with 55 Mbps as a conservative extra-headroom target. This profile does not imply Linux Reflex Competitive mode support.",
    },
    "competitive-240": {
        "label": "QHD / 240 FPS High Refresh",
        "resolution": "2560x1440",
        "fps": 240,
        "minimum_mbps": 55,
        "notes": "NVIDIA's Linux-specific support matrix lists QHD/240 FPS for Ultimate with an RTX 5080 Ready game and an eligible GPU. The Linux app's Custom mode is the documented route for high frame rates on Wi-Fi; display and rig eligibility still apply.",
    },
    "4k120": {
        "label": "4K / 120 FPS",
        "resolution": "3840x2160",
        "fps": 120,
        "minimum_mbps": 45,
        "notes": "The Linux support matrix lists 4K/120 FPS for Ultimate on supported GPU generations; verify the exact GPU, monitor mode and selected stream settings in the native app.",
    },
    "5k120": {
        "label": "5K / 120 FPS",
        "resolution": "5120x2180",
        "fps": 120,
        "minimum_mbps": 65,
        "notes": "The Linux support matrix lists 5K/120 FPS for Ultimate with an RTX 5080 Ready game and newer GPUs (NVIDIA GeForce 30 Series+, Intel Iris Xe 12th Gen+, or AMD RDNA 3+).",
    },
    "cinematic": {
        "label": "Cinematic Quality Streaming",
        "resolution": "Client-selected",
        "fps": None,
        "minimum_mbps": 100,
        "notes": "NVIDIA recommends 100 Mbps for the best Cinematic Quality Streaming experience. Confirm that the current Linux app exposes the mode before selecting it.",
    },
}

ULTIMATE_LINUX_FEATURE_MATRIX: dict[str, Any] = {
    "supported_linux_os": "Ubuntu 24.04 LTS",
    "kali_status": "Kali Linux is not listed in NVIDIA's supported Linux OS requirements. The Flatpak may run, but Kali remains an unsupported distribution.",
    "recommended_client": "Use NVIDIA's official native Linux app (distributed as a Flatpak) for Ultimate high-resolution and high-frame-rate sessions.",
    "browser_status": "NVIDIA's desktop browser matrix lists Chrome for Windows/macOS/Chromebook, Edge and Firefox for Windows, Opera GX for Windows/macOS, and Safari for macOS. Linux desktop browsers are not listed; the FLASH Chromium browser is experimental.",
    "high_refresh_modes": (
        "NVIDIA's Linux table lists QHD/UW-QHD 120 FPS, FHD 240 FPS, 4K 120 FPS, QHD 240 FPS and FHD 360 FPS for Ultimate. "
        "QHD 240/FHD 360 and 5K/120 FPS require an RTX 5080 Ready game; 5K/120 additionally requires NVIDIA GeForce 30 Series+, "
        "Intel Iris Xe 12th Gen+, or AMD RDNA 3+ GPU hardware. Exact modes require an eligible game/rig, GPU decoder/display capability, refresh rate and current client."
    ),
    "latency_recommended_ms": 40,
    "latency_maximum_ms": 80,
    "network_guidance": (
        "NVIDIA requires less than 80 ms latency to its data center and recommends less than 40 ms. "
        "Use the GeForce NOW in-app network test for the actual service path; a ping to 1.1.1.1 or a Cloudflare download test is not a substitute."
    ),
    "balanced_ethernet_rule": (
        "Balanced mode requires wired Ethernet for 5K/4K/UW-QHD/QHD at 120 FPS and for any 240/360 FPS mode. "
        "NVIDIA documents Custom mode as the way to select 120/240/360 FPS over Wi-Fi when the hardware and network support it."
    ),
    "linux_os_display_requirements": (
        "NVIDIA lists Ubuntu 24.04 LTS. It recommends Xorg (X11) for NVIDIA GPUs and Wayland for AMD/Intel GPUs. "
        "The native client requires Vulkan H.264 or H.265 decode support; NVIDIA GPU driver 580.126.07+ is listed, "
        "and Mesa 24.2.8 is recommended for Intel/AMD Mesa systems."
    ),
    "linux_feature_limitations": (
        "HDR, AV1 decode, Cloud G-SYNC/VRR, AI Scaling, video recording/Instant Replay, and racing wheels/flight controls "
        "are listed as unavailable in NVIDIA's Linux native-app support guide. YUV444 is limited to NVIDIA Turing GPUs and newer."
    ),
    "surround_sound": (
        "NVIDIA release highlights for GeForce NOW 2.0.89 say Linux native-app surround sound was fixed: "
        "Ultimate supports stereo, 5.1 and 7.1. This is newer than the Linux setup article that still lists surround sound as unavailable."
    ),
    "network_adaptation": (
        "Where the client exposes 'Adjust for network conditions', choose Optimal Latency for responsiveness or "
        "Optimal Quality for visual fidelity. This is an NVIDIA client control, not a local FLASH setting."
    ),
    "display_tuning": (
        "NVIDIA's Linux guide recommends Adaptive VSync for a balance of latency and smoothness. Turning VSync off may lower latency further but can introduce tearing."
    ),
    "low_latency_preset": (
        "Native NVIDIA Linux app; wired Ethernet; in-app NVIDIA network test; latency below 40 ms where possible; "
        "eligible high-refresh display and game; use Custom mode when Balanced's wired-Ethernet restriction does not fit. "
        "Use the client’s Optimal Latency network-adaptation option when present."
    ),
    "high_quality_preset": (
        "Native NVIDIA Linux app; choose the monitor's native resolution and highest eligible frame rate; keep maximum bitrate on Auto initially; "
        "sustain the profile's published bandwidth target with headroom; use 5 GHz Wi-Fi only when Ethernet is unavailable. "
        "Use Optimal Quality network adaptation when present."
    ),
}
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "flash-geforce-now-kali"
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "flash-geforce-now-kali"
BROWSER_PROFILE_DIR = DATA_DIR / "chromium-profile"
WIFI_STATE_FILE = STATE_DIR / "wifi-power-save.json"


def run_command(args: list[str], timeout: int = 12) -> subprocess.CompletedProcess[str]:
    """Run a fixed local command without a shell; return text output."""
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)


def parse_default_route(output: str) -> dict[str, str | None]:
    """Parse the active route returned by the ip route lookup."""
    dev = re.search(r"\bdev\s+([^\s]+)", output)
    src = re.search(r"\bsrc\s+([^\s]+)", output)
    via = re.search(r"\bvia\s+([^\s]+)", output)
    return {
        "interface": dev.group(1) if dev else None,
        "source_ip": src.group(1) if src else None,
        "gateway": via.group(1) if via else None,
    }


def parse_ping_summary(output: str) -> dict[str, float | None]:
    """Parse Linux ping packet-loss and RTT summary, tolerating locale variants."""
    loss = re.search(r"([0-9]+(?:\.[0-9]+)?)%\s*packet loss", output, re.IGNORECASE)
    rtt = re.search(
        r"(?:rtt|round-trip)\s+min/avg/max/(?:mdev|stddev)\s*=\s*([0-9.]+)/([0-9.]+)/([0-9.]+)/([0-9.]+)",
        output,
        re.IGNORECASE,
    )
    return {
        "packet_loss_percent": float(loss.group(1)) if loss else None,
        "rtt_min_ms": float(rtt.group(1)) if rtt else None,
        "rtt_avg_ms": float(rtt.group(2)) if rtt else None,
        "rtt_max_ms": float(rtt.group(3)) if rtt else None,
        "rtt_deviation_ms": float(rtt.group(4)) if rtt else None,
    }

def parse_iw_station_stats(output: str) -> dict[str, int | float | None]:
    """Parse counters exposed by the active Wi-Fi station, without changing it."""
    fields: dict[str, int | float | None] = {
        "signal_avg_dbm": None,
        "tx_retries": None,
        "tx_failed": None,
        "rx_drop_misc": None,
    }
    patterns = {
        "signal_avg_dbm": (r"\bsignal avg:\s*(-?\d+(?:\.\d+)?)\s*dBm", float),
        "tx_retries": (r"\btx retries:\s*(\d+)", int),
        "tx_failed": (r"\btx failed:\s*(\d+)", int),
        "rx_drop_misc": (r"\brx drop misc:\s*(\d+)", int),
    }
    for key, (pattern, cast) in patterns.items():
        match = re.search(pattern, output, re.IGNORECASE)
        if match:
            fields[key] = cast(match.group(1))
    return fields


def parse_qdisc_stats(output: str) -> dict[str, int | str | None]:
    """Extract qdisc drop/overlimit/backlog counters for diagnosis only."""
    result: dict[str, int | str | None] = {
        "dropped": None,
        "overlimits": None,
        "requeues": None,
        "backlog": None,
    }
    for key in ("dropped", "overlimits", "requeues"):
        match = re.search(rf"\b{key}\s+(\d+)", output, re.IGNORECASE)
        if match:
            result[key] = int(match.group(1))
    backlog = re.search(r"\bbacklog\s+(\d+)([KMG]?b)", output, re.IGNORECASE)
    if backlog:
        multiplier = {"b": 1, "kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3}
        result["backlog"] = int(backlog.group(1)) * multiplier[backlog.group(2).lower()]
    return result


def read_interface_counters(interface: str) -> dict[str, int]:
    """Read Linux per-interface RX/TX error and drop counters from sysfs."""
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", interface):
        return {}
    base = Path("/sys/class/net") / interface / "statistics"
    names = (
        "rx_errors", "tx_errors", "rx_dropped", "tx_dropped",
        "rx_missed_errors", "rx_fifo_errors", "tx_fifo_errors",
        "collisions", "rx_packets", "tx_packets",
    )
    values: dict[str, int] = {}
    for name in names:
        try:
            values[name] = int((base / name).read_text(encoding="ascii").strip())
        except (OSError, ValueError):
            continue
    return values




def parse_wifi_link(output: str) -> dict[str, int | float | None]:
    """Extract useful Wi-Fi link properties from iw output."""
    frequency = re.search(r"\bfreq:\s*(\d+)", output, re.IGNORECASE)
    signal = re.search(r"\bsignal:\s*(-?\d+(?:\.\d+)?)\s*dBm", output, re.IGNORECASE)
    bitrate = re.search(r"\btx bitrate:\s*([0-9.]+)\s*MBit/s", output, re.IGNORECASE)
    return {
        "frequency_mhz": int(frequency.group(1)) if frequency else None,
        "signal_dbm": float(signal.group(1)) if signal else None,
        "tx_bitrate_mbps": float(bitrate.group(1)) if bitrate else None,
    }


def parse_qdisc(output: str) -> str:
    """Identify the root queue discipline without making a network change."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    candidates = [line for line in lines if re.search(r"\broot\b", line)]
    selected = candidates[0] if candidates else (lines[0] if lines else "")
    match = re.match(r"qdisc\s+([^\s]+)", selected)
    return match.group(1) if match else "unknown"


def assess_ultimate_profile(profile_name: str, measured_mbps: float | None = None) -> dict[str, Any]:
    """Compare measured throughput with an NVIDIA-published Ultimate target."""
    if profile_name not in ULTIMATE_STREAMING_PROFILES:
        raise ValueError(f"Unknown Ultimate profile: {profile_name}")
    profile = ULTIMATE_STREAMING_PROFILES[profile_name]
    minimum = float(profile["minimum_mbps"])
    headroom = round(minimum * 1.25, 2)
    if measured_mbps is None:
        status = "not_measured"
    elif measured_mbps < minimum:
        status = "below_minimum"
    elif measured_mbps < headroom:
        status = "meets_minimum"
    else:
        status = "headroom"
    return {
        "profile": profile_name,
        "label": profile["label"],
        "resolution": profile["resolution"],
        "fps": profile["fps"],
        "minimum_mbps": minimum,
        "recommended_headroom_mbps": headroom,
        "measured_mbps": measured_mbps,
        "bandwidth_status": status,
        "notes": profile["notes"],
        "entitlement_note": "FLASH can assess and optimise the local PC/network path; it does not change NVIDIA account entitlements or apply server-side stream settings.",
    }


def format_ultimate_profile(profile_name: str, measured_mbps: float | None = None) -> str:
    result = assess_ultimate_profile(profile_name, measured_mbps)
    lines = [
        f"FLASH // ULTIMATE PROFILE: {result['label']}",
        f"Resolution/FPS target: {result['resolution']} / {result['fps'] or 'client-selected'} FPS",
        f"NVIDIA recommended minimum: {result['minimum_mbps']:.0f} Mbps",
        f"FLASH headroom target (+25%): {result['recommended_headroom_mbps']:.2f} Mbps",
        f"Measured throughput: {result['measured_mbps'] if result['measured_mbps'] is not None else 'not measured'}",
        f"Bandwidth assessment: {result['bandwidth_status'].replace('_', ' ')}",
        f"Eligibility: {result['notes']}",
        result['entitlement_note'],
        "Throughput checks use Cloudflare as a reference endpoint, not the selected NVIDIA streaming data center.",
    ]
    return "\n".join(lines)


def format_ultimate_features() -> str:
    """Summarize the currently documented NVIDIA native Linux Ultimate feature matrix."""
    matrix = ULTIMATE_LINUX_FEATURE_MATRIX
    return "\n".join([
        "FLASH // GEFORCE NOW ULTIMATE — LINUX FEATURE MATRIX",
        "",
        f"Official Linux OS: {matrix['supported_linux_os']}",
        f"Kali status: {matrix['kali_status']}",
        f"Recommended client: {matrix['recommended_client']}",
        f"Browser status: {matrix['browser_status']}",
        "",
        "ELIGIBLE ULTIMATE STREAM MODES",
        matrix["high_refresh_modes"],
        "",
        "NETWORK / LOW-LATENCY REQUIREMENTS",
        matrix["network_guidance"],
        matrix["balanced_ethernet_rule"],
        f"Latency target: below {matrix['latency_recommended_ms']} ms recommended; below {matrix['latency_maximum_ms']} ms required.",
        "",
        "LINUX CLIENT AND DISPLAY REQUIREMENTS",
        matrix["linux_os_display_requirements"],
        "Feature limitations: " + matrix["linux_feature_limitations"],
        matrix["surround_sound"],
        "",
        "CLIENT-SIDE QUALITY CONTROLS",
        matrix["network_adaptation"],
        matrix["display_tuning"],
        "",
        "FLASH PRESET — LOW LATENCY",
        matrix["low_latency_preset"],
        "",
        "FLASH PRESET — HIGH VISUAL QUALITY",
        matrix["high_quality_preset"],
        "",
        "FLASH cannot unlock paid entitlements, provision RTX 5080 rigs, force server-side codecs, or guarantee a streaming mode. "
        "The NVIDIA client and service decide what is actually available for the account, game, region, display and host."
    ])


def controller_bridge_install_command(uninstall: bool = False) -> str:
    suffix = " --uninstall" if uninstall else ""
    local_installer = Path(__file__).with_name(CONTROLLER_BRIDGE_INSTALLER_NAME)
    if local_installer.is_file() and not local_installer.is_symlink():
        return "bash " + shlex.quote(str(local_installer)) + suffix
    return (
        "curl -fsSL --retry 3 "
        + CONTROLLER_BRIDGE_INSTALLER_URL
        + " | bash -s --"
        + suffix
    )


def parse_flash_virtual_gamepads(contents: str) -> list[dict[str, list[str] | str]]:
    """Find FLASH-owned virtual HID devices and their kernel input handlers."""
    found: list[dict[str, list[str] | str]] = []
    for block in re.split(r"\n\s*\n", contents):
        name_match = re.search(r'^N:\s*Name="([^"]*)"\s*

def run_qos_installer(uninstall: bool = False) -> str:
    """Download a marker-checked FLASH QoS script, then request privileged execution."""
    pkexec = shutil.which("pkexec")
    if pkexec:
        privilege_command = [pkexec]
    elif sys.stdin.isatty() and shutil.which("sudo"):
        privilege_command = [shutil.which("sudo") or "sudo"]
    else:
        raise RuntimeError(
            "No graphical PolicyKit authorization agent or interactive sudo terminal is available. "
            "Run the matching FLASH QoS installer/uninstaller command from a terminal."
        )

    url = QOS_UNINSTALLER_URL if uninstall else QOS_INSTALLER_URL
    marker = QOS_UNINSTALLER_MARKER if uninstall else QOS_INSTALLER_MARKER
    label = "uninstaller" if uninstall else "installer"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = response.read(512 * 1024 + 1)
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not download the FLASH QoS {label}: {exc}") from exc
    if len(payload) > 512 * 1024:
        raise RuntimeError(f"Downloaded FLASH QoS {label} exceeds the 512 KiB safety limit.")
    try:
        source = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"Downloaded FLASH QoS {label} is not valid UTF-8.") from exc
    if marker not in source:
        raise RuntimeError(f"Downloaded FLASH QoS {label} identity marker is missing.")

    with tempfile.TemporaryDirectory(prefix="flash-gfn-qos-") as directory:
        script = Path(directory) / f"flash-qos-{label}.sh"
        script.write_text(source, encoding="utf-8")
        os.chmod(script, 0o700)
        try:
            result = subprocess.run(
                [*privilege_command, "/bin/bash", str(script)],
                capture_output=True,
                text=True,
                timeout=900,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"FLASH QoS {label} exceeded its 15-minute safety timeout.") from exc
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        raise RuntimeError(output or f"FLASH QoS {label} exited with status {result.returncode}.")
    return output or ("FLASH QoS scheduler removed and owned queues restored." if uninstall else "FLASH QoS scheduler installed and enabled.")


def qos_scheduler_status() -> str:
    """Read-only scheduler/service and active-interface qdisc status."""
    lines = ["FLASH // ADAPTIVE QOS STATUS"]
    if not shutil.which("systemctl"):
        lines.append("systemd: unavailable")
    else:
        state = run_command(["systemctl", "is-active", "flash-qos-scheduler.service"], timeout=8)
        lines.append("Service: " + (state.stdout.strip() or "inactive"))
    interface = detect_default_interface().get("interface")
    if not interface:
        lines.append("Default interface: unavailable")
    else:
        lines.append(f"Default interface: {interface}")
        if shutil.which("tc"):
            qdisc = run_command(["tc", "qdisc", "show", "dev", str(interface)])
            if qdisc.returncode == 0:
                root_lines = [line.strip() for line in qdisc.stdout.splitlines() if re.search(r"\broot\b", line)]
                lines.append("Root qdisc: " + (root_lines[0] if root_lines else "not reported"))
            else:
                lines.append("Root qdisc: unavailable")
    lines.append("This status check does not alter network configuration.")
    return "\n".join(lines)


def parse_linux_gamepads(contents: str) -> list[dict[str, str]]:
    """Extract controller-like entries from /proc/bus/input/devices."""
    known = re.compile(r"gamepad|joystick|controller|xbox|dual.?sense|dual.?shock|playstation|nintendo|switch|8bitdo|steam deck|steam controller", re.I)
    found: list[dict[str, str]] = []
    for block in re.split(r"\n\s*\n", contents):
        name_match = re.search(r'^N:\s*Name="(.*)"\s*$', block, re.MULTILINE)
        handlers_match = re.search(r"^H:\s*Handlers=(.*)$", block, re.MULTILINE)
        if not name_match:
            continue
        name = name_match.group(1)
        handlers = handlers_match.group(1).strip() if handlers_match else ""
        if known.search(name) or re.search(r"\bjs\d+\b", handlers):
            nodes = re.findall(r"\b(?:event|js)\d+\b", handlers)
            found.append({"name": name, "handlers": handlers, "nodes": ", ".join(nodes)})
    return found


def bandwidth_recommendation(mbps: float | None) -> str:
    if mbps is None:
        return "Bandwidth not measured. Run the optional 8 MB throughput test."
    if mbps < 15:
        return f"{mbps:.1f} Mbps: below NVIDIA's 15 Mbps HD baseline."
    if mbps < 25:
        return f"{mbps:.1f} Mbps: meets the listed HD baseline; below the 25 Mbps FHD baseline."
    if mbps < 35:
        return f"{mbps:.1f} Mbps: meets the FHD/60 FPS baseline; below the 35 Mbps QHD/120 FPS baseline (also the FHD/240 FPS baseline)."
    if mbps < 45:
        return f"{mbps:.1f} Mbps: meets the QHD/120 and FHD/240 FPS baselines; below the 45 Mbps 4K/120 FPS baseline."
    if mbps < 55:
        return f"{mbps:.1f} Mbps: meets the 4K/120 and FHD/240 FPS baselines; below the 55 Mbps QHD/240 or FHD/360 FPS target."
    if mbps < 65:
        return f"{mbps:.1f} Mbps: meets the 55 Mbps QHD/240 or FHD/360 FPS target and 35 Mbps FHD/240 FPS floor; below the 65 Mbps 5K/120 FPS baseline."
    if mbps < 100:
        return f"{mbps:.1f} Mbps: meets the published 5K/120 FPS bandwidth baseline; below NVIDIA's 100 Mbps Cinematic Quality target."
    return f"{mbps:.1f} Mbps: meets NVIDIA's 100 Mbps Cinematic Quality bandwidth recommendation."


def detect_os() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key] = value.strip().strip('"')
    except OSError:
        pass
    return {"id": values.get("ID", "unknown"), "pretty_name": values.get("PRETTY_NAME", "Unknown Linux")}


def detect_default_interface() -> dict[str, str | None]:
    if not shutil.which("ip"):
        return {"interface": None, "source_ip": None, "gateway": None}
    result = run_command(["ip", "-4", "route", "get", "1.1.1.1"])
    return parse_default_route(result.stdout) if result.returncode == 0 else {
        "interface": None, "source_ip": None, "gateway": None
    }


def is_wireless(interface: str | None) -> bool:
    return bool(interface and (Path("/sys/class/net") / interface / "wireless").exists())


def current_wifi_power_save(interface: str) -> str | None:
    if not shutil.which("iw"):
        return None
    result = run_command(["iw", "dev", interface, "get", "power_save"])
    match = re.search(r"Power save:\s*(on|off)", result.stdout, re.IGNORECASE)
    return match.group(1).lower() if result.returncode == 0 and match else None


def _privileged_iw(args: list[str]) -> subprocess.CompletedProcess[str]:
    if shutil.which("pkexec"):
        return subprocess.run(["pkexec", "iw", *args], capture_output=True, text=True, check=False)
    if sys.stdin.isatty() and shutil.which("sudo"):
        return subprocess.run(["sudo", "iw", *args], capture_output=True, text=True, check=False)
    raise RuntimeError("No graphical PolicyKit prompt or interactive terminal is available. Run the matching sudo iw command from a terminal.")


def _write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def apply_wifi_low_latency() -> str:
    """Disable Wi-Fi power save with an idempotent, persistent restore record."""
    route = detect_default_interface()
    interface = route.get("interface")
    if not is_wireless(interface):
        raise RuntimeError("The active default-route interface is not Wi-Fi. No setting was changed.")

    if WIFI_STATE_FILE.exists():
        try:
            saved = json.loads(WIFI_STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot read the existing Wi-Fi restore record: {exc}") from exc
        if not isinstance(saved, dict) or saved.get("interface") != interface:
            raise RuntimeError(
                f"An existing Wi-Fi restore record belongs to another interface or is invalid at {WIFI_STATE_FILE}. "
                "Restore or inspect it before changing another interface."
            )
        if saved.get("original_power_save") not in {"on", "off"}:
            raise RuntimeError("The existing Wi-Fi restore record has an invalid original state.")
        current = current_wifi_power_save(str(interface))
        if current == "off":
            return f"Wi-Fi power save is already disabled by FLASH on {interface}; the original restore record was retained."
        if current != "on":
            raise RuntimeError("Could not read the current Wi-Fi power-save state. No setting was changed.")
    else:
        original = current_wifi_power_save(str(interface))
        if original not in {"on", "off"}:
            raise RuntimeError("Could not read the current Wi-Fi power-save state. No setting was changed.")
        if original == "off":
            return f"Wi-Fi power save is already off on {interface}; no change was needed."
        _write_private_json(WIFI_STATE_FILE, {
            "interface": interface,
            "original_power_save": original,
            "changed_at": datetime.now(timezone.utc).isoformat(),
            "note": "Temporary low-latency adjustment; restore with --restore-wifi.",
        })

    result = _privileged_iw(["dev", str(interface), "set", "power_save", "off"])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Could not disable Wi-Fi power save: {detail or 'privileged command failed'}. Backup was retained for review.")
    return f"Disabled Wi-Fi power save on {interface}. This may reduce some Wi-Fi latency spikes but increases power use and is not guaranteed to improve every connection. Restore with --restore-wifi."


def qos_scheduler_is_active() -> bool:
    """Return whether the FLASH QoS system service is already active."""
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return False
    result = run_command([systemctl, "is-active", "flash-qos-scheduler.service"], timeout=8)
    return result.returncode == 0 and result.stdout.strip() == "active"


def apply_network_optimizations() -> str:
    """Apply reversible client-side latency measures and ownership-safe adaptive QoS.

    No fixed WAN bitrate is guessed. Wi-Fi power-save is backed up before it is
    changed; the QoS installer only takes over qdiscs it can verify as safe.
    """
    route = detect_default_interface()
    interface = route.get("interface")
    if not interface:
        raise RuntimeError("No active default-route interface was found. No network settings were changed.")

    messages = [f"FLASH network optimization on {interface}"]
    if is_wireless(interface):
        try:
            messages.append(apply_wifi_low_latency())
        except RuntimeError as exc:
            messages.append(f"Wi-Fi adjustment not applied: {exc}")
    else:
        messages.append("Wired/other interface detected; no wireless power settings were changed.")

    if qos_scheduler_is_active():
        messages.append("Adaptive CAKE/fq_codel QoS is already active; skipped a redundant reinstall.")
    else:
        messages.append("Adaptive CAKE/fq_codel QoS: installing with the existing ownership and rollback checks.")
        try:
            messages.append(run_qos_installer())
        except RuntimeError as exc:
            messages.append(f"Adaptive QoS was not installed: {exc}")
            messages.append("Existing qdisc and WAN rate settings were left as they were.")

    messages.extend([
        "GeForce NOW client: keep Max bit rate on Auto (NVIDIA's recommendation).",
        "Choose Optimal Latency for responsiveness or Optimal Quality for visual fidelity in Adjust for network conditions.",
        "Enable L4S only when the ISP and router explicitly support L4S/ECN; otherwise it has no effect.",
        "This host cannot eliminate packet loss or congestion beyond the local link. Run GeForce NOW's in-client network test for the actual NVIDIA path.",
        "Undo: use --restore-wifi and --remove-qos-scheduler.",
    ])
    return "\n".join(messages)


def restore_wifi_power_save() -> str:
    if not WIFI_STATE_FILE.is_file():
        return "No FLASH Wi-Fi power-save backup exists; nothing was changed."
    try:
        payload = json.loads(WIFI_STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read the Wi-Fi backup: {exc}") from exc
    interface = payload.get("interface")
    original = payload.get("original_power_save")
    if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", interface):
        raise RuntimeError("The saved interface name is invalid; refusing to run a privileged command.")
    if original not in {"on", "off"}:
        raise RuntimeError("The saved Wi-Fi power state is invalid; refusing to run a privileged command.")
    if not is_wireless(interface):
        raise RuntimeError(f"Saved Wi-Fi interface {interface} is not present. Backup retained at {WIFI_STATE_FILE}.")
    result = _privileged_iw(["dev", interface, "set", "power_save", original])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Could not restore Wi-Fi power save: {detail or 'privileged command failed'}. Backup retained.")
    WIFI_STATE_FILE.unlink()
    return f"Restored Wi-Fi power save to {original} on {interface}."


def network_diagnostics(include_speed: bool = False) -> dict[str, Any]:
    route = detect_default_interface()
    interface = route.get("interface")
    report: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "os": detect_os()["pretty_name"],
        "interface": interface,
        "source_ip": route.get("source_ip"),
        "gateway": route.get("gateway"),
        "connection_type": "Wi-Fi" if is_wireless(interface) else ("Ethernet/other" if interface else "unknown"),
        "local_reference_ping": {},
        "nvidia_web_dns": "not tested",
        "nvidia_web_https_ms": None,
        "cloudflare_download_mbps": None,
        "important_limit": "Cloudflare/gateway measurements are local reference diagnostics, not latency measurements to an NVIDIA GeForce NOW data center.",
    }
    if interface:
        report["link_counters"] = read_interface_counters(str(interface))
    if is_wireless(interface) and interface:
        report["wifi_power_save"] = current_wifi_power_save(interface) or "unknown"
        iw_link = run_command(["iw", "dev", interface, "link"]) if shutil.which("iw") else None
        if iw_link and iw_link.returncode == 0:
            report.update(parse_wifi_link(iw_link.stdout))
        station = run_command(["iw", "dev", interface, "station", "dump"], timeout=8) if shutil.which("iw") else None
        if station and station.returncode == 0:
            report.update(parse_iw_station_stats(station.stdout))
    if interface and re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", str(interface)):
        speed_file = Path("/sys/class/net") / str(interface) / "speed"
        try:
            speed = int(speed_file.read_text(encoding="ascii").strip())
            report["link_speed_mbps"] = speed if speed > 0 else None
        except (OSError, ValueError):
            report["link_speed_mbps"] = None
        if shutil.which("tc"):
            qdisc = run_command(["tc", "-s", "qdisc", "show", "dev", str(interface)])
            report["active_qdisc"] = parse_qdisc(qdisc.stdout) if qdisc.returncode == 0 else "unavailable"
            report["qdisc_stats"] = parse_qdisc_stats(qdisc.stdout) if qdisc.returncode == 0 else {}
        else:
            report["active_qdisc"] = "tc not installed"
    try:
        report["tcp_congestion_control"] = Path("/proc/sys/net/ipv4/tcp_congestion_control").read_text(encoding="ascii").strip()
    except OSError:
        report["tcp_congestion_control"] = "unavailable"
    if shutil.which("ping"):
        gateway = route.get("gateway")
        if isinstance(gateway, str) and re.fullmatch(r"[0-9a-fA-F:.]+", gateway):
            ping_gateway = run_command(["ping", "-n", "-c", "8", "-W", "1", gateway], timeout=12)
            report["gateway_reference_ping"] = parse_ping_summary(ping_gateway.stdout + "\n" + ping_gateway.stderr)
        ping = run_command(["ping", "-n", "-c", "10", "-i", "0.2", "-W", "2", "1.1.1.1"], timeout=22)
        report["local_reference_ping"] = parse_ping_summary(ping.stdout + "\n" + ping.stderr)
    try:
        socket.getaddrinfo("play.geforcenow.com", 443, type=socket.SOCK_STREAM)
        report["nvidia_web_dns"] = "resolved"
    except OSError as exc:
        report["nvidia_web_dns"] = f"failed: {exc}"
    start = time.perf_counter()
    try:
        request = urllib.request.Request(WEB_CLIENT_URL, method="HEAD", headers={"User-Agent": "FLASH-GeForceNOW-Kali/1.0"})
        with urllib.request.urlopen(request, timeout=8) as response:
            report["nvidia_web_https_ms"] = round((time.perf_counter() - start) * 1000, 1)
            report["nvidia_web_http_status"] = response.status
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        report["nvidia_web_https_error"] = str(exc)
    if include_speed:
        report["cloudflare_download_mbps"] = run_bandwidth_test()
    return report


def run_bandwidth_test() -> float:
    """Download a bounded 8 MB test object from Cloudflare; does not save it to disk."""
    request = urllib.request.Request(CLOUDFLARE_DOWNLOAD_URL, headers={"User-Agent": "FLASH-GeForceNOW-Kali/1.0"})
    start = time.perf_counter()
    total = 0
    with urllib.request.urlopen(request, timeout=35) as response:
        while total < 8_000_000:
            chunk = response.read(min(64 * 1024, 8_000_000 - total))
            if not chunk:
                break
            total += len(chunk)
    elapsed = max(time.perf_counter() - start, 0.001)
    if total < 1_000_000:
        raise RuntimeError(f"Bandwidth test downloaded only {total} bytes; result is not reliable.")
    return round((total * 8 / 1_000_000) / elapsed, 1)


def hardware_summary() -> list[str]:
    lines = [f"OS: {detect_os()['pretty_name']}", f"Session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}"]
    try:
        controllers = parse_linux_gamepads(Path("/proc/bus/input/devices").read_text(encoding="utf-8", errors="replace"))
        if controllers:
            lines.extend([f"Gamepad: {item['name']} ({item['nodes'] or 'input device'})" for item in controllers])
        else:
            lines.append("Gamepads: no controller currently detected")
    except OSError:
        lines.append("Gamepads: Linux input inventory unavailable")
    if shutil.which("lspci"):
        pci = run_command(["lspci", "-nn"])
        gpus = [line.strip() for line in pci.stdout.splitlines() if re.search(r"VGA compatible controller|3D controller|Display controller", line, re.I)]
        lines.extend(["Graphics: " + item for item in gpus] or ["Graphics: no PCI display adapter detected"])
    if shutil.which("nvidia-smi"):
        nv = run_command(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"], timeout=8)
        if nv.returncode == 0 and nv.stdout.strip():
            lines.append("NVIDIA driver: " + nv.stdout.strip().replace("\n", "; "))
    if Path("/proc/meminfo").exists():
        match = re.search(r"MemTotal:\s+(\d+)\s+kB", Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace"))
        if match:
            lines.append(f"Memory: {int(match.group(1)) / 1024:.0f} MiB")
    return lines


def flatpak_installed() -> bool:
    return bool(shutil.which("flatpak") and run_command(["flatpak", "info", APP_ID], timeout=15).returncode == 0)


def parse_freedesktop_runtime_ref(metadata: str) -> str:
    """Return the Freedesktop runtime ref declared by an app metadata file."""
    match = re.search(
        r"(?m)^\s*runtime\s*=\s*org\.freedesktop\.Platform/[^/\s]+/(\d{2}\.\d{2})\s*$",
        metadata,
    )
    if not match:
        raise ValueError(
            "NVIDIA's Flatpak metadata does not declare a recognized "
            "org.freedesktop.Platform runtime; refusing to guess or substitute one."
        )
    return f"{FREEDESKTOP_RUNTIME_ID}//{match.group(1)}"


def freedesktop_runtime_eol_date(branch: str) -> date:
    """Return the first day after the Freedesktop branch's documented support window."""
    match = re.fullmatch(r"(\d{2})\.(\d{2})", branch)
    if not match:
        raise ValueError(f"Unrecognized Freedesktop runtime branch: {branch!r}")
    year = 2000 + int(match.group(1))
    month = int(match.group(2))
    if not 1 <= month <= 12:
        raise ValueError(f"Unrecognized Freedesktop runtime branch: {branch!r}")
    # Freedesktop branches receive two years of support. For the annual .08
    # branches, the timeline lists support through September, so EOL begins
    # on October 1 two years after the August release.
    absolute_month = year * 12 + (month - 1) + 26
    return date(absolute_month // 12, absolute_month % 12 + 1, 1)


def freedesktop_runtime_is_supported(branch: str, as_of: date | None = None) -> bool:
    """Check branch support against the published two-year Freedesktop lifecycle."""
    check_date = as_of or date.today()
    return check_date < freedesktop_runtime_eol_date(branch)


def configure_native_menu_integration() -> str:
    """Route NVIDIA's own app-menu entry through the managed FLASH host pipeline."""
    candidate = Path(sys.argv[0])
    if candidate.name not in {"flash-geforce-now-kali", "flash-geforcenow-kali.py"}:
        located = shutil.which("flash-geforce-now-kali")
        candidate = (
            Path(located)
            if located and Path(located).name == "flash-geforce-now-kali"
            else Path(__file__).resolve()
        )
    if not candidate.is_absolute():
        candidate = candidate.resolve()
    if candidate.is_symlink() or not candidate.is_file() or not os.access(candidate, os.X_OK):
        return "Native app-menu integration skipped: the installed FLASH launcher executable is not available."
    try:
        return install_native_desktop_integration(launcher=candidate)
    except (OSError, RuntimeError, UnicodeError) as exc:
        return f"Native app-menu integration was not changed: {exc}"


def install_official_client(as_of: date | None = None) -> str:
    if not shutil.which("flatpak"):
        raise RuntimeError("Flatpak is missing. Run the FLASH installer to install Flatpak dependencies first.")
    commands = [
        # Keep the application and its runtime in the same per-user Flatpak installation.
        ["flatpak", "remote-add", "--user", "--if-not-exists", FLATHUB_REMOTE, FLATHUB_REMOTE_URL],
        ["flatpak", "remote-add", "--user", "--if-not-exists", FLATPAK_REMOTE, FLATPAK_REMOTE_URL],
    ]
    for command in commands:
        result = run_command(command, timeout=120)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Command failed ({' '.join(command)}): {detail or 'unknown Flatpak error'}")

    metadata_command = [
        "flatpak", "remote-info", "--user", "--show-metadata", FLATPAK_REMOTE, APP_ID
    ]
    metadata_result = run_command(metadata_command, timeout=120)
    if metadata_result.returncode != 0:
        detail = (metadata_result.stderr or metadata_result.stdout).strip()
        raise RuntimeError(
            f"Could not inspect NVIDIA's published Flatpak metadata: "
            f"{detail or 'unknown Flatpak error'}"
        )

    runtime_ref = parse_freedesktop_runtime_ref(metadata_result.stdout)
    runtime_branch = runtime_ref.rsplit("//", 1)[1]
    check_date = as_of or date.today()
    eol_date = freedesktop_runtime_eol_date(runtime_branch)
    if check_date >= eol_date:
        skip_message = (
            f"Native NVIDIA Flatpak skipped: NVIDIA's published app currently requires "
            f"{runtime_ref}, which reached end of life on {eol_date.isoformat()}. "
            "FLASH will not install or force an unsupported runtime. The dedicated "
            "FLASH Chromium launcher remains available. Re-run the installer after "
            "NVIDIA republishes GeForce NOW against a supported Freedesktop branch."
        )
        return skip_message + "\n" + configure_native_menu_integration()

    runtime_command = [
        "flatpak", "install", "--user", "--noninteractive", "--assumeyes", "--or-update",
        FLATHUB_REMOTE, runtime_ref,
    ]
    app_command = [
        "flatpak", "install", "--user", "--noninteractive", "--assumeyes", "--or-update",
        FLATPAK_REMOTE, APP_ID,
    ]
    for command in (runtime_command, app_command):
        result = run_command(command, timeout=900)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Command failed ({' '.join(command)}): {detail or 'unknown Flatpak error'}")
    install_message = (
        f"Installed/updated NVIDIA's official GeForce NOW Flatpak and its "
        f"manifest-declared Freedesktop {runtime_branch} runtime for this user."
    )
    return install_message + "\n" + configure_native_menu_integration()


def find_chromium_executable() -> str | None:
    """Find an installed Chromium-family executable; never consult the default-browser handler."""
    for candidate in ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome"):
        executable = shutil.which(candidate)
        if executable:
            return executable
    return None


def parse_display_resolution(output: str) -> tuple[int, int] | None:
    """Parse the active mode from wlr-randr, KScreen or xrandr output."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    # xrandr reports minimum and current sizes on the same Screen 0 line.
    for line in lines:
        if line.startswith("Screen 0:"):
            current = re.search(r"\bcurrent\s+(\d{3,5})\s*x\s*(\d{3,5})", line, re.IGNORECASE)
            if current:
                return int(current.group(1)), int(current.group(2))

    candidates: list[tuple[int, int, bool]] = []
    for line in lines:
        matches = list(re.finditer(
            r"(?<!\d)(\d{3,5})\s*[xX×]\s*(\d{3,5})(?:@[0-9.]+)?(?P<star>\*)?(?!\d)",
            line,
        ))
        for match in matches:
            width, height = int(match.group(1)), int(match.group(2))
            if not (320 <= width <= 16384 and 200 <= height <= 16384):
                continue
            # A KScreen Modes line can contain several modes. Its star applies
            # only to the immediately preceding token. The textual "(current)"
            # marker is used only when there is one resolution on that line.
            is_current = bool(match.group("star")) or (
                len(matches) == 1 and bool(re.search(r"\bcurrent\b", line, re.IGNORECASE))
            )
            candidates.append((width, height, is_current))

    if not candidates:
        return None
    for width, height, is_current in candidates:
        if is_current:
            return width, height
    return candidates[0][0], candidates[0][1]


def detect_display_resolution() -> tuple[int, int]:
    """Read the current desktop output size without changing display modes."""
    probes = (
        ["wlr-randr"],
        ["kscreen-doctor", "-o"],
        ["xrandr", "--current"],
    )
    for command in probes:
        if not shutil.which(command[0]):
            continue
        try:
            result = run_command(command, timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            dimensions = parse_display_resolution(result.stdout)
            if dimensions:
                return dimensions
    raise RuntimeError(
        "Could not detect the active monitor resolution. Install/use wlr-randr, "
        "kscreen-doctor or xrandr, then retry the Gamescope upscaling launch."
    )


def choose_upscale_render_resolution(output_width: int, output_height: int) -> tuple[int, int]:
    """Choose a 2/3-size nested render mode while preserving the monitor aspect ratio."""
    if not (640 <= output_width <= 16384 and 360 <= output_height <= 16384):
        raise ValueError("The detected monitor resolution is outside the supported Gamescope range.")
    render_width = max(640, ((output_width * 2 // 3) // 8) * 8)
    render_height = max(360, ((output_height * 2 // 3) // 8) * 8)
    if render_width >= output_width or render_height >= output_height:
        raise ValueError("The current display is too small to benefit from the optional upscaler.")
    return render_width, render_height


def gamescope_upscale_prefix(
    upscaler_filter: str = "fsr",
    display_resolution: tuple[int, int] | None = None,
) -> list[str]:
    """Build a bounded Gamescope FSR/NIS command prefix for the detected display."""
    if upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")
    gamescope = shutil.which("gamescope")
    if not gamescope:
        raise RuntimeError("Gamescope is required for FSR/NIS upscaling. Install it with: sudo apt install gamescope")
    output_width, output_height = display_resolution or detect_display_resolution()
    render_width, render_height = choose_upscale_render_resolution(output_width, output_height)
    return [
        gamescope,
        "-w", str(render_width),
        "-h", str(render_height),
        "-W", str(output_width),
        "-H", str(output_height),
        "-F", upscaler_filter,
        "-f",
    ]


def with_game_mode(command: list[str]) -> tuple[list[str], bool]:
    """Wrap a game launch in Feral GameMode when the host provides it."""
    executable = shutil.which("gamemoderun")
    if not executable:
        return list(command), False
    return [executable, *command], True


def launch_flash_browser(url: str = WEB_CLIENT_URL, upscaler_filter: str | None = None) -> str:
    """Launch a dedicated Chromium app window with its own FLASH-only profile."""
    parsed = urlsplit(url)
    local_gamepad = (
        parsed.scheme == "http"
        and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        and parsed.port is not None
    )
    if parsed.scheme != "https" and not local_gamepad:
        raise ValueError("FLASH browser only opens HTTPS pages, plus its own loopback gamepad test.")
    if not parsed.hostname:
        raise ValueError("FLASH browser URL has no valid host.")
    executable = find_chromium_executable()
    if not executable:
        raise RuntimeError(
            "FLASH Engine Browser requires Chromium. Run the FLASH installer to install "
            "the dedicated Chromium runtime, or install the Kali package: sudo apt install chromium."
        )
    if upscaler_filter is not None and upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")
    profile = BROWSER_PROFILE_DIR
    if upscaler_filter:
        profile = BROWSER_PROFILE_DIR.with_name(BROWSER_PROFILE_DIR.name + f"-upscaled-{upscaler_filter}")
    if profile.is_symlink():
        raise RuntimeError(f"Refusing a symbolic link FLASH browser profile: {profile}")
    profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    profile.mkdir(mode=0o700, exist_ok=True)
    os.chmod(profile, 0o700)
    command = [
        executable,
        f"--app={url}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-sync",
    ]
    if upscaler_filter:
        output_width, output_height = detect_display_resolution()
        render_width, render_height = choose_upscale_render_resolution(output_width, output_height)
        command = [
            *gamescope_upscale_prefix(upscaler_filter, (output_width, output_height)),
            "--",
            *command,
        ]
    command, game_mode_enabled = with_game_mode(command)
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    performance_note = (
        "Feral GameMode wrapper requested." if game_mode_enabled
        else "Feral GameMode is unavailable; using the host's default scheduling policy."
    )
    if upscaler_filter:
        return (
            f"Started FLASH Chromium inside Gamescope {upscaler_filter.upper()} upscaling. "
            f"The client renders at {render_width}x{render_height} and is scaled to {output_width}x{output_height}. "
            f"{performance_note} This is spatial GPU upscaling, not AI reconstruction; direct browser launch remains available."
        )
    return (
        "Started FLASH Chromium in a dedicated app window with an isolated profile. "
        "Browser sync and extensions are disabled for this streaming profile; "
        f"{performance_note} Chromium's normal GPU, WebRTC, QUIC and video-decoder selection remains automatic."
    )


def open_flash_page(url: str) -> str:
    """Open an external service or support page in FLASH's dedicated Chromium profile."""
    return launch_flash_browser(url)


FLATPAK_INPUT_PERMISSION_MIN_VERSION = (1, 15, 6)


def parse_flatpak_version(output: str) -> tuple[int, int, int] | None:
    """Extract Flatpak's semantic version from its --version output."""
    match = re.search(r"\bFlatpak\s+(\d+)\.(\d+)\.(\d+)", output, re.IGNORECASE)
    if not match:
        match = re.search(r"\b(\d+)\.(\d+)\.(\d+)", output)
    return tuple(int(part) for part in match.groups()) if match else None


def build_native_flatpak_command(
    flatpak_executable: str,
    version_output: str,
    app_id: str = APP_ID,
) -> list[str]:
    """Build the native launch with only Flatpak's /dev/input device permission."""
    version = parse_flatpak_version(version_output)
    if version is None:
        raise RuntimeError(
            "Could not determine the installed Flatpak version; controller-safe native launch was not attempted."
        )
    if version < FLATPAK_INPUT_PERMISSION_MIN_VERSION:
        minimum = ".".join(str(part) for part in FLATPAK_INPUT_PERMISSION_MIN_VERSION)
        raise RuntimeError(
            f"Flatpak {version[0]}.{version[1]}.{version[2]} is too old for --device=input. "
            f"Update Flatpak to {minimum} or newer; FLASH will not use the broader --device=all permission."
        )
    return [flatpak_executable, "run", "--device=input", app_id]


def native_flatpak_command() -> list[str]:
    """Resolve Flatpak and require support for the narrow game-controller permission."""
    executable = shutil.which("flatpak")
    if not executable:
        raise RuntimeError("The Flatpak executable is not available in PATH.")
    version_result = run_command([executable, "--version"], timeout=5)
    if version_result.returncode != 0:
        detail = (version_result.stderr or version_result.stdout).strip()
        raise RuntimeError(f"Could not query Flatpak version: {detail or 'flatpak --version failed'}.")
    return build_native_flatpak_command(
        executable,
        version_result.stdout or version_result.stderr,
    )


def launch_native(upscaler_filter: str | None = None) -> str:
    if not flatpak_installed():
        if upscaler_filter is None:
            fallback = launch_flash_browser(WEB_CLIENT_URL)
        else:
            fallback = launch_flash_browser(WEB_CLIENT_URL, upscaler_filter)
        return "The NVIDIA native app is not installed; " + fallback
    command = native_flatpak_command()
    if upscaler_filter:
        command = [*gamescope_upscale_prefix(upscaler_filter), "--", *command]
    command, game_mode_enabled = with_game_mode(command)
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    performance_note = (
        "Feral GameMode wrapper requested." if game_mode_enabled
        else "Feral GameMode is unavailable; using the host's default scheduling policy."
    )
    if upscaler_filter:
        return f"Started NVIDIA's official GeForce NOW Flatpak inside Gamescope {upscaler_filter.upper()} upscaling. {performance_note}"
    return f"Started NVIDIA's official GeForce NOW Flatpak. {performance_note}"


def launch_flash_browser_optimized(upscaler_filter: str | None = None) -> str:
    """Apply reversible network tuning and host GameMode before browser streaming."""
    messages = ["FLASH automatic GeForce NOW browser launch"]
    try:
        messages.append(apply_network_optimizations())
    except Exception as exc:
        messages.append(f"Network optimization could not be fully applied; continuing with browser launch: {exc}")

    try:
        launch_message = launch_flash_browser(upscaler_filter=upscaler_filter)
    except Exception as exc:
        if upscaler_filter is None:
            raise
        messages.append(
            f"Gamescope {upscaler_filter.upper()} was unavailable; retrying the browser without output upscaling: {exc}"
        )
        launch_message = launch_flash_browser()
    messages.append(launch_message)
    return "\n".join(messages)


def launch_native_optimized(upscaler_filter: str = "fsr") -> str:
    """Apply best-effort host network tuning, then launch native GeForce NOW with FSR/NIS."""
    if upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")

    messages = ["FLASH automatic GeForce NOW launch"]
    try:
        messages.append(apply_network_optimizations())
    except Exception as exc:
        messages.append(f"Network optimization could not be fully applied; continuing with launch: {exc}")

    try:
        launch_message = launch_native(upscaler_filter=upscaler_filter)
    except Exception as exc:
        messages.append(
            f"Gamescope {upscaler_filter.upper()} was unavailable; retrying without output upscaling: {exc}"
        )
        launch_message = launch_native()

    messages.append(launch_message)
    return "\n".join(messages)


def gamepad_tester_html() -> str:
    return r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FLASH Controller Profiles</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{background:#090d12;color:#e8eef5;font:15px system-ui;margin:1.5rem auto;max-width:1100px;padding:0 1rem}
h1{color:#76b900;margin-bottom:.3rem}.muted{color:#9baaba}.pad{border:1px solid #293744;border-radius:12px;padding:1rem;margin:1rem 0;background:#111923}
.meta{display:flex;gap:.5rem;flex-wrap:wrap}.pill{border:1px solid #425365;border-radius:999px;padding:.2rem .65rem;font-size:.85rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:.5rem}.control{background:#0b131d;border:1px solid #263747;border-radius:8px;padding:.5rem}.control strong{display:block;font-size:.9rem}.track{height:8px;background:#263444;border-radius:10px;overflow:hidden;margin-top:.35rem}.fill{height:100%;width:0;background:#76b900}
.axis{font-family:monospace;font-size:.9rem}.warning{color:#ffd27a}.good{color:#9ad47c}
</style></head>
<body><h1>FLASH // CONTROLLER PROFILE TEST</h1>
<p class="muted">Test each controller through Chromium's real Gamepad API. FLASH normalizes Xbox 360, DualShock 4 and DualSense controls to one browser-standard Xbox-compatible layout. Nothing is sent to a remote server by this page.</p>
<div id="status">Waiting for a browser-visible controller. Connect it, wake it, then press any button.</div>
<div id="pads"></div>
<script>
const statusNode=document.getElementById('status'), padsNode=document.getElementById('pads');
const buttonNames=['A / Cross (bottom)','B / Circle (right)','X / Square (left)','Y / Triangle (top)','LB / L1','RB / R1','LT / L2','RT / R2','Back / Share','Start / Options','Left stick click','Right stick click','D-pad up','D-pad down','D-pad left','D-pad right','Guide / PS'];
const axisNames=['Left stick X','Left stick Y','Right stick X','Right stick Y'];
function render(){
 const pads=Array.from(navigator.getGamepads?navigator.getGamepads():[]).filter(Boolean);
 padsNode.replaceChildren();
 if(!pads.length){statusNode.textContent='No browser-visible gamepad yet. If Linux sees the controller but it is missing here, check the FLASH bridge service and udev permissions.';requestAnimationFrame(render);return;}
 statusNode.textContent=pads.length+' controller(s) visible to Chromium.';
 for(const p of pads){
  const box=document.createElement('section');box.className='pad';
  const title=document.createElement('h2');title.textContent=p.id||('Gamepad '+p.index);box.append(title);
  const meta=document.createElement('div');meta.className='meta';
  for(const item of ['Index '+p.index,p.buttons.length+' buttons',p.axes.length+' axes','Mapping: '+(p.mapping||'non-standard')]){
   const pill=document.createElement('span');pill.className='pill';pill.textContent=item;meta.append(pill);
  }
  box.append(meta);
  const mappingNote=document.createElement('p');
  mappingNote.className=p.mapping==='standard'?'good':'warning';
  mappingNote.textContent=p.mapping==='standard'
   ?'Standard mapping confirmed: GeForce NOW can read the usual Xbox-style button positions.'
   :'Chromium did not mark this device as standard. Check the bridge identity, browser permissions and mapping before launching a game.';
  box.append(mappingNote);
  const buttons=document.createElement('h3');buttons.textContent='Buttons';box.append(buttons);
  const buttonGrid=document.createElement('div');buttonGrid.className='grid';
  p.buttons.forEach((b,i)=>{
   const cell=document.createElement('div');cell.className='control';
   const label=document.createElement('strong');label.textContent=(buttonNames[i]||('Button '+i))+' · '+(b.pressed?'PRESSED':Number(b.value).toFixed(2));cell.append(label);
   const track=document.createElement('div');track.className='track';const fill=document.createElement('div');fill.className='fill';fill.style.width=(Math.max(0,Math.min(1,b.value))*100).toFixed(1)+'%';track.append(fill);cell.append(track);buttonGrid.append(cell);
  });
  box.append(buttonGrid);
  const axesTitle=document.createElement('h3');axesTitle.textContent='Sticks / axes';box.append(axesTitle);
  const axes=document.createElement('div');axes.className='grid';
  p.axes.forEach((v,i)=>{
   const cell=document.createElement('div');cell.className='control axis';cell.textContent=(axisNames[i]||('Axis '+i))+': '+Number(v).toFixed(3);axes.append(cell);
  });
  box.append(axes);padsNode.append(box);
 }
 requestAnimationFrame(render);
}
window.addEventListener('gamepadconnected',e=>{statusNode.textContent='Connected: '+e.gamepad.id;});
window.addEventListener('gamepaddisconnected',()=>{statusNode.textContent='Controller disconnected.';});
requestAnimationFrame(render);
</script></body></html>'''


class GamepadHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def open_gamepad_tester() -> tuple[ThreadingHTTPServer, str]:
    html = gamepad_tester_html().encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
            if self.path not in {"/", "/gamepad-test"}:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(html)

        def log_message(self, _format: str, *_args: Any) -> None:
            return

    server = GamepadHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True, name="flash-gamepad-test").start()
    url = f"http://127.0.0.1:{server.server_address[1]}/gamepad-test"
    try:
        launch_flash_browser(url)
    except Exception:
        server.shutdown()
        server.server_close()
        raise
    return server, url


def format_network_report(report: dict[str, Any]) -> str:
    lines = ["FLASH // NETWORK DIAGNOSTICS", "=" * 32]
    for key in (
        "timestamp", "os", "connection_type", "interface", "source_ip", "gateway",
        "wifi_power_save", "frequency_mhz", "signal_dbm", "signal_avg_dbm",
        "tx_bitrate_mbps", "link_speed_mbps", "tx_retries", "tx_failed", "rx_drop_misc",
        "active_qdisc", "tcp_congestion_control",
    ):
        if report.get(key) is not None:
            lines.append(f"{key.replace('_', ' ').title()}: {report[key]}")
    if report.get("link_counters"):
        counters = report["link_counters"]
        lines.append("\nInterface counters: " + ", ".join(f"{key}={value}" for key, value in counters.items()))
    if report.get("qdisc_stats"):
        qstats = report["qdisc_stats"]
        lines.append("Qdisc counters: " + ", ".join(f"{key}={value}" for key, value in qstats.items() if value is not None))
    gateway_ping = report.get("gateway_reference_ping", {})
    if gateway_ping:
        lines.append("\nGateway ping (LAN path):")
        for key in ("rtt_avg_ms", "rtt_deviation_ms", "packet_loss_percent"):
            if gateway_ping.get(key) is not None:
                lines.append(f"  {key.replace('_', ' ')}: {gateway_ping[key]}")
    ping = report.get("local_reference_ping", {})
    if ping:
        lines.append("\nLocal reference ping to 1.1.1.1:")
        for key in ("rtt_avg_ms", "rtt_min_ms", "rtt_max_ms", "rtt_deviation_ms", "packet_loss_percent"):
            value = ping.get(key)
            if value is not None:
                lines.append(f"  {key.replace('_', ' ')}: {value}")
    lines.append(f"\nGeForce NOW host DNS: {report.get('nvidia_web_dns')}")
    lines.append(f"GeForce NOW HTTPS handshake/request: {report.get('nvidia_web_https_ms', 'unavailable')} ms")
    if report.get("cloudflare_download_mbps") is not None:
        lines.append(bandwidth_recommendation(float(report["cloudflare_download_mbps"])))
        lines.append("Throughput endpoint: Cloudflare; this is not an NVIDIA data-center speed test.")
    lines.extend(["", "IMPORTANT: " + report["important_limit"], "NVIDIA's published target is <80 ms to an NVIDIA data center. Use NVIDIA's in-client network test for the actual service path."])
    return "\n".join(lines)


class FlashApp:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.root = tk.Tk()
        self.root.title("FLASH GeForce NOW · Kali Linux")
        self.root.geometry("900x690")
        self.root.minsize(760, 600)
        self.root.configure(bg="#0b1016")
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.gamepad_server: ThreadingHTTPServer | None = None
        self._build_ui()
        self.root.after(120, self._drain_events)
        self._write("FLASH GeForce NOW for Kali Linux loaded.")
        self._write(controller_bridge_startup_message())
        self._write(
            "Native launch automatically attempts reversible host network tuning, then Gamescope FSR. "
            "PolicyKit authorization may be requested; unsupported FSR falls back to a normal native launch."
        )
        self._write("Native client: " + ("installed" if flatpak_installed() else "not installed"))
        self._write(native_desktop_integration_status())
        for line in hardware_summary():
            self._write(line)
        if detect_os()["id"] not in {"ubuntu", "kali", "debian"}:
            self._write("Warning: this installer targets Kali/Debian-family hosts.")
        self._write("NVIDIA's published Linux OS requirement is Ubuntu 24.04 LTS. Kali is not listed as an officially supported OS.")

    def _build_ui(self) -> None:
        tk, ttk = self.tk, self.ttk
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#0b1016")
        style.configure("TLabel", background="#0b1016", foreground="#e5edf5")
        style.configure("Title.TLabel", font=("DejaVu Sans", 20, "bold"), foreground="#76b900")
        style.configure("Sub.TLabel", foreground="#9eacba")
        style.configure("TButton", padding=9)
        header = ttk.Frame(self.root, padding=18)
        header.pack(fill="x")
        ttk.Label(header, text="FLASH // GEFORCE NOW", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="Kali Linux launcher · official NVIDIA client · controller and network diagnostics", style="Sub.TLabel").pack(anchor="w", pady=(4, 0))
        buttons = ttk.Frame(self.root, padding=(18, 0, 18, 12))
        buttons.pack(fill="x")
        actions = [
            ("Launch FLASH Engine Browser", lambda: self._open_flash_browser()),
            ("Launch NVIDIA native app · Auto network + FSR", self._launch_native),
            ("Launch browser + FSR upscaling", lambda: self._open_flash_browser(upscaler_filter="fsr")),
            ("Install / repair official app", lambda: self._background(install_official_client, "Install")),
            ("Restore original NVIDIA app-menu entry", lambda: self._background(remove_native_desktop_integration, "Restore native app menu")),
            ("Network diagnostics", lambda: self._background(lambda: format_network_report(network_diagnostics()), "Network test")),
            ("8 MB bandwidth test", lambda: self._background(lambda: format_network_report(network_diagnostics(include_speed=True)), "Bandwidth test")),
            ("Controller profiles / browser input test", self._launch_gamepad_test),
            ("Ultimate streaming profiles", self._show_ultimate_profiles),
            ("Linux Ultimate feature matrix", lambda: self._write(format_ultimate_features())),
            ("Controller bridge setup", self._show_controller_bridge_instructions),
            ("Install adaptive CAKE QoS", lambda: self._background(run_qos_installer, "QoS install")),
            ("QoS scheduler status", lambda: self._background(qos_scheduler_status, "QoS status")),
            ("Remove / restore QoS", self._remove_qos_with_confirmation),
            ("Apply network optimizations", lambda: self._background(apply_network_optimizations, "Network optimization")),
            ("Wi-Fi low-latency mode", lambda: self._background(apply_wifi_low_latency, "Wi-Fi tuning")),
            ("Restore Wi-Fi setting", lambda: self._background(restore_wifi_power_save, "Wi-Fi restore")),
            ("Ultimate / memberships", lambda: open_flash_page(EU_MEMBERSHIPS_URL)),
            ("US membership page", lambda: open_flash_page(US_MEMBERSHIPS_URL)),
            ("NVIDIA network test guide", lambda: open_flash_page(NETWORK_TEST_URL)),
            ("Server location guide", lambda: open_flash_page(SERVER_LOCATION_URL)),
            ("QoS / bufferbloat guide", lambda: open_flash_page(QOS_SCHEDULER_DOCS_URL)),
            ("System requirements", lambda: open_flash_page(SYSTEM_REQUIREMENTS_URL)),
        ]
        for index, (label, callback) in enumerate(actions):
            ttk.Button(buttons, text=label, command=callback).grid(row=index // 3, column=index % 3, sticky="ew", padx=4, pady=4)
        for column in range(3):
            buttons.columnconfigure(column, weight=1)
        panel = ttk.Frame(self.root, padding=(18, 2, 18, 18))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="STATUS / DIAGNOSTICS", style="Sub.TLabel").pack(anchor="w", pady=(0, 6))
        self.output = tk.Text(panel, bg="#101923", fg="#dce6ef", insertbackground="#dce6ef", relief="flat", wrap="word", padx=12, pady=10, font=("DejaVu Sans Mono", 9))
        self.output.pack(fill="both", expand=True)
        self.output.configure(state="disabled")
        footer = ttk.Label(self.root, text="FLASH is an independent launcher; NVIDIA's streaming service, games, accounts and memberships remain NVIDIA services.", style="Sub.TLabel", padding=(18, 0, 18, 12))
        footer.pack(anchor="w")

    def _write(self, message: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", message.rstrip() + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def _background(self, callback, label: str) -> None:
        self._write(f"[RUNNING] {label}…")
        def worker() -> None:
            try:
                result = callback()
                self.events.put(("ok", result))
            except Exception as exc:
                self.events.put(("error", f"{label}: {exc}"))
        threading.Thread(target=worker, daemon=True, name="flash-action").start()

    def _drain_events(self) -> None:
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            self._write(f"[{kind.upper()}] {value}")
        self.root.after(120, self._drain_events)

    def _open_flash_browser(self, upscaler_filter: str | None = None) -> None:
        if upscaler_filter:
            callback = lambda: launch_flash_browser_optimized(upscaler_filter)
            label = f"GeForce NOW browser · {upscaler_filter.upper()} + Auto network + GameMode"
        else:
            callback = launch_flash_browser_optimized
            label = "GeForce NOW browser · Auto network + GameMode"
        self._background(callback, label)

    def _launch_native(self) -> None:
        self._background(
            launch_native_optimized,
            "GeForce NOW automatic network + FSR",
        )

    def _show_ultimate_profiles(self) -> None:
        self._write("[INFO] Ultimate targets are preflight recommendations; FLASH does not alter account entitlements or NVIDIA-side stream settings.")
        for profile_name in ULTIMATE_STREAMING_PROFILES:
            self._write(format_ultimate_profile(profile_name))

    def _remove_qos_with_confirmation(self) -> None:
        from tkinter import messagebox

        if messagebox.askyesno(
            "Remove FLASH QoS scheduler",
            "Stop the adaptive QoS service and restore only queue disciplines still owned by FLASH?",
            parent=self.root,
        ):
            self._background(lambda: run_qos_installer(uninstall=True), "QoS restore/removal")

    def _show_controller_bridge_instructions(self) -> None:
        self._write("FLASH uses one root-owned UHID service: physical evdev -> /dev/uhid -> Linux HID -> evdev/joydev. The virtual gamepad is exposed to the active desktop seat by udev ACLs; Chromium uses the host joydev path. The native GeForce NOW Flatpak is launched with the narrow --device=input permission so its sandbox can access /dev/input. Xbox, DualShock 4, DualSense and DualSense Edge layouts are normalized to an Xbox-compatible report. No custom DKMS module or matching kernel headers are required.")
        self._write("Install or repair the unified controller HID service and virtual-device udev ACL with:")
        self._write(controller_bridge_install_command())
        self._write("Detected devices and their unique profile IDs:")
        self._write("sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_gfn_hid_service.py --list")
        self._write("Per-controller keybinds, axis mappings and deadzones:")
        self._write("sudoedit /etc/flash-geforce-now-controller-bridge/profiles.json")
        self._write("The single HID service reloads profiles live, replays current controller state after every remap and releases physical devices cleanly on stop. Native launches fail clearly when Flatpak is too old to support --device=input; FLASH never falls back to unrestricted --device=all. The UHID output-report channel is present, but standard Linux EV_FF/browser vibration is not enabled yet. The Gamepad API tester verifies Chromium's actual mapping.")
        self._write("Remove the unified controller service and restore native physical-device ownership with:")
        self._write(controller_bridge_install_command(uninstall=True))

    def _launch_gamepad_test(self) -> None:
        try:
            self.gamepad_server, url = open_gamepad_tester()
            self._write(f"[OK] Gamepad tester opened at {url}")
            self._write("Connect/wake the controller, then press a button. Close this app to stop its local test server.")
        except Exception as exc:
            self._write(f"[ERROR] Gamepad tester: {exc}")

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            if self.gamepad_server:
                self.gamepad_server.shutdown()
                self.gamepad_server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH GeForce NOW helper for Kali Linux")
    parser.add_argument("--launch", action="store_true", help="automatically optimize the host network, apply Gamescope FSR, and launch the official client")
    parser.add_argument("--web", action="store_true", help="open GeForce NOW in the dedicated FLASH Chromium browser")
    parser.add_argument("--browser", action="store_true", help="launch the dedicated FLASH Chromium browser")
    parser.add_argument("--upscaled-browser", action="store_true", help="launch FLASH Chromium inside Gamescope FSR/NIS upscaling")
    parser.add_argument("--upscaled-native", action="store_true", help="optimize the host network, then launch native GeForce NOW inside Gamescope FSR/NIS")
    parser.add_argument("--upscaler", choices=("fsr", "nis"), default=None, help="Gamescope spatial upscaler for --upscaled-browser/--upscaled-native (default: fsr)")
    parser.add_argument("--install-native", action="store_true", help="install/update the official NVIDIA Flatpak for this user")
    parser.add_argument("--remove-native-integration", action="store_true", help="restore the original NVIDIA app-menu entry and remove FLASH auto network/FSR routing")
    parser.add_argument("--native-integration-status", action="store_true", help="show whether the official NVIDIA app-menu entry uses FLASH auto network/FSR routing")
    parser.add_argument("--network-test", action="store_true", help="run network diagnostics")
    parser.add_argument("--network-optimize", action="store_true", help="apply reversible Wi-Fi low-latency tuning and install FLASH adaptive CAKE/fq_codel QoS")
    parser.add_argument("--speed-test", action="store_true", help="run diagnostics plus an 8 MB Cloudflare throughput test")
    parser.add_argument("--gamepad-test", action="store_true", help="open the browser Gamepad API tester")
    parser.add_argument("--install-controller-bridge", action="store_true", help="install the FLASH unified UHID controller service")
    parser.add_argument("--remove-controller-bridge", action="store_true", help="uninstall the FLASH unified UHID controller service")
    parser.add_argument("--ultimate-profile", choices=tuple(ULTIMATE_STREAMING_PROFILES), help="print a bandwidth/eligibility preflight for an Ultimate streaming target")
    parser.add_argument("--ultimate-features", action="store_true", help="print the NVIDIA native Linux Ultimate feature and compatibility matrix")
    parser.add_argument("--install-qos-scheduler", action="store_true", help="install the optional FLASH adaptive CAKE/fq_codel system service")
    parser.add_argument("--remove-qos-scheduler", action="store_true", help="stop and remove FLASH adaptive QoS, restoring owned queues")
    parser.add_argument("--qos-status", action="store_true", help="show adaptive QoS service and active qdisc status")
    parser.add_argument("--wifi-low-latency", action="store_true", help="temporarily disable active Wi-Fi power save (reversible)")
    parser.add_argument("--restore-wifi", action="store_true", help="restore the saved Wi-Fi power-save state")
    parser.add_argument("--gui", action="store_true", help="open the graphical launcher (default when no action is selected)")
    args = parser.parse_args(argv)
    if args.upscaler and not (args.upscaled_browser or args.upscaled_native):
        parser.error("--upscaler requires --upscaled-browser or --upscaled-native.")
    selected = any(vars(args).values())
    if not selected or args.gui:
        try:
            FlashApp().run()
            return 0
        except Exception as exc:
            print(f"[FLASH][ERROR] GUI could not start: {exc}", file=sys.stderr)
            return 1
    try:
        if args.install_native:
            print(install_official_client())
        if args.remove_native_integration:
            print(remove_native_desktop_integration())
        if args.native_integration_status:
            print(native_desktop_integration_status())
        if args.launch:
            print(launch_native_optimized())
        if args.web or args.browser:
            print(launch_flash_browser_optimized())
        if args.upscaled_browser:
            print(launch_flash_browser_optimized(args.upscaler or "fsr"))
        if args.upscaled_native:
            print(launch_native_optimized(args.upscaler or "fsr"))
        if args.install_qos_scheduler or args.remove_qos_scheduler:
            print(run_qos_installer(uninstall=args.remove_qos_scheduler))
        if args.qos_status:
            print(qos_scheduler_status())
        if args.install_controller_bridge or args.remove_controller_bridge:
            installer = Path(__file__).resolve().with_name(CONTROLLER_BRIDGE_INSTALLER_NAME)
            if not installer.is_file():
                raise RuntimeError(
                    f"Controller bridge installer is missing: {installer}. "
                    f"Run: {controller_bridge_install_command()}"
                )
            command = ["bash", str(installer)]
            if args.remove_controller_bridge:
                command.append("--uninstall")
            completed = subprocess.run(command, check=False)
            if completed.returncode != 0:
                raise RuntimeError(f"Controller bridge installer exited with status {completed.returncode}.")
            print("Unified controller HID service operation completed.")
        if args.ultimate_features:
            print(format_ultimate_features())
        if args.ultimate_profile:
            measured = None
            if args.speed_test:
                report = network_diagnostics(include_speed=True)
                print(format_network_report(report))
                measured = report.get("cloudflare_download_mbps")
            print(format_ultimate_profile(args.ultimate_profile, measured))
        if args.network_test or (args.speed_test and not args.ultimate_profile):
            print(format_network_report(network_diagnostics(include_speed=args.speed_test)))
        if args.gamepad_test:
            server, url = open_gamepad_tester()
            print(f"Gamepad tester: {url} (Ctrl+C to stop)")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                server.shutdown()
                server.server_close()
        if args.network_optimize:
            print(apply_network_optimizations())
        if args.wifi_low_latency:
            print(apply_wifi_low_latency())
        if args.restore_wifi:
            print(restore_wifi_power_save())
    except Exception as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
, block, re.MULTILINE)
        if not name_match or name_match.group(1) != "FLASH GeForce NOW HID Controller":
            continue
        handlers_match = re.search(r"^H:\s*Handlers=(.*)$", block, re.MULTILINE)
        handlers = handlers_match.group(1).split() if handlers_match else []
        found.append({
            "name": name_match.group(1),
            "event_nodes": [node for node in handlers if re.fullmatch(r"event\d+", node)],
            "js_nodes": [node for node in handlers if re.fullmatch(r"js\d+", node)],
        })
    return found


def controller_bridge_startup_message() -> str:
    """Verify service state, virtual kernel publication and active-seat device access."""
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return CONTROLLER_BRIDGE_INFO
    try:
        status = run_command(
            [systemctl, "is-active", "flash-geforce-now-controller.service"],
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return CONTROLLER_BRIDGE_INFO
    if status.returncode != 0 or status.stdout.strip() != "active":
        return CONTROLLER_BRIDGE_INFO

    try:
        devices = Path("/proc/bus/input/devices").read_text(encoding="utf-8")
    except OSError as exc:
        return (
            "[FLASH][WARN] UHID service is active, but Linux input enumeration could not be read: "
            f"{exc}. Check journalctl -u flash-geforce-now-controller.service."
        )

    gamepads = parse_flash_virtual_gamepads(devices)
    if not gamepads:
        return (
            "[FLASH][WARN] UHID service is active, but no FLASH virtual gamepad is published yet. "
            "Connect or wake the controller; then inspect journalctl -u flash-geforce-now-controller.service."
        )

    missing_joydev = []
    unreadable = []
    for gamepad in gamepads:
        event_nodes = gamepad["event_nodes"]
        js_nodes = gamepad["js_nodes"]
        if not js_nodes:
            missing_joydev.append(str(gamepad["name"]))
        for node in [*event_nodes, *js_nodes]:
            device_path = Path("/dev/input") / node
            if not os.access(device_path, os.R_OK):
                unreadable.append(str(device_path))

    if missing_joydev:
        return (
            "[FLASH][WARN] Virtual HID exists, but joydev did not publish a joystick node for "
            + ", ".join(missing_joydev)
            + ". Check CONFIG_INPUT_JOYDEV and /proc/bus/input/handlers."
        )
    if unreadable:
        return (
            "[FLASH][WARN] Virtual gamepad node(s) are not readable by this desktop session: "
            + ", ".join(unreadable)
            + ". Reload the FLASH udev rules, reconnect the controller, and sign in through the local desktop seat."
        )

    return (
        f"[FLASH][OK] UHID service active; {len(gamepads)} virtual controller(s) are published "
        "through readable evdev and joydev nodes. Host Chromium can use the seat ACL; "
        "FLASH's native GeForce NOW Flatpak launch is granted only --device=input."
    )


def run_qos_installer(uninstall: bool = False) -> str:
    """Download a marker-checked FLASH QoS script, then request privileged execution."""
    pkexec = shutil.which("pkexec")
    if pkexec:
        privilege_command = [pkexec]
    elif sys.stdin.isatty() and shutil.which("sudo"):
        privilege_command = [shutil.which("sudo") or "sudo"]
    else:
        raise RuntimeError(
            "No graphical PolicyKit authorization agent or interactive sudo terminal is available. "
            "Run the matching FLASH QoS installer/uninstaller command from a terminal."
        )

    url = QOS_UNINSTALLER_URL if uninstall else QOS_INSTALLER_URL
    marker = QOS_UNINSTALLER_MARKER if uninstall else QOS_INSTALLER_MARKER
    label = "uninstaller" if uninstall else "installer"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = response.read(512 * 1024 + 1)
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not download the FLASH QoS {label}: {exc}") from exc
    if len(payload) > 512 * 1024:
        raise RuntimeError(f"Downloaded FLASH QoS {label} exceeds the 512 KiB safety limit.")
    try:
        source = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"Downloaded FLASH QoS {label} is not valid UTF-8.") from exc
    if marker not in source:
        raise RuntimeError(f"Downloaded FLASH QoS {label} identity marker is missing.")

    with tempfile.TemporaryDirectory(prefix="flash-gfn-qos-") as directory:
        script = Path(directory) / f"flash-qos-{label}.sh"
        script.write_text(source, encoding="utf-8")
        os.chmod(script, 0o700)
        try:
            result = subprocess.run(
                [*privilege_command, "/bin/bash", str(script)],
                capture_output=True,
                text=True,
                timeout=900,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"FLASH QoS {label} exceeded its 15-minute safety timeout.") from exc
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        raise RuntimeError(output or f"FLASH QoS {label} exited with status {result.returncode}.")
    return output or ("FLASH QoS scheduler removed and owned queues restored." if uninstall else "FLASH QoS scheduler installed and enabled.")


def qos_scheduler_status() -> str:
    """Read-only scheduler/service and active-interface qdisc status."""
    lines = ["FLASH // ADAPTIVE QOS STATUS"]
    if not shutil.which("systemctl"):
        lines.append("systemd: unavailable")
    else:
        state = run_command(["systemctl", "is-active", "flash-qos-scheduler.service"], timeout=8)
        lines.append("Service: " + (state.stdout.strip() or "inactive"))
    interface = detect_default_interface().get("interface")
    if not interface:
        lines.append("Default interface: unavailable")
    else:
        lines.append(f"Default interface: {interface}")
        if shutil.which("tc"):
            qdisc = run_command(["tc", "qdisc", "show", "dev", str(interface)])
            if qdisc.returncode == 0:
                root_lines = [line.strip() for line in qdisc.stdout.splitlines() if re.search(r"\broot\b", line)]
                lines.append("Root qdisc: " + (root_lines[0] if root_lines else "not reported"))
            else:
                lines.append("Root qdisc: unavailable")
    lines.append("This status check does not alter network configuration.")
    return "\n".join(lines)


def parse_linux_gamepads(contents: str) -> list[dict[str, str]]:
    """Extract controller-like entries from /proc/bus/input/devices."""
    known = re.compile(r"gamepad|joystick|controller|xbox|dual.?sense|dual.?shock|playstation|nintendo|switch|8bitdo|steam deck|steam controller", re.I)
    found: list[dict[str, str]] = []
    for block in re.split(r"\n\s*\n", contents):
        name_match = re.search(r'^N:\s*Name="(.*)"\s*$', block, re.MULTILINE)
        handlers_match = re.search(r"^H:\s*Handlers=(.*)$", block, re.MULTILINE)
        if not name_match:
            continue
        name = name_match.group(1)
        handlers = handlers_match.group(1).strip() if handlers_match else ""
        if known.search(name) or re.search(r"\bjs\d+\b", handlers):
            nodes = re.findall(r"\b(?:event|js)\d+\b", handlers)
            found.append({"name": name, "handlers": handlers, "nodes": ", ".join(nodes)})
    return found


def bandwidth_recommendation(mbps: float | None) -> str:
    if mbps is None:
        return "Bandwidth not measured. Run the optional 8 MB throughput test."
    if mbps < 15:
        return f"{mbps:.1f} Mbps: below NVIDIA's 15 Mbps HD baseline."
    if mbps < 25:
        return f"{mbps:.1f} Mbps: meets the listed HD baseline; below the 25 Mbps FHD baseline."
    if mbps < 35:
        return f"{mbps:.1f} Mbps: meets the FHD/60 FPS baseline; below the 35 Mbps QHD/120 FPS baseline (also the FHD/240 FPS baseline)."
    if mbps < 45:
        return f"{mbps:.1f} Mbps: meets the QHD/120 and FHD/240 FPS baselines; below the 45 Mbps 4K/120 FPS baseline."
    if mbps < 55:
        return f"{mbps:.1f} Mbps: meets the 4K/120 and FHD/240 FPS baselines; below the 55 Mbps QHD/240 or FHD/360 FPS target."
    if mbps < 65:
        return f"{mbps:.1f} Mbps: meets the 55 Mbps QHD/240 or FHD/360 FPS target and 35 Mbps FHD/240 FPS floor; below the 65 Mbps 5K/120 FPS baseline."
    if mbps < 100:
        return f"{mbps:.1f} Mbps: meets the published 5K/120 FPS bandwidth baseline; below NVIDIA's 100 Mbps Cinematic Quality target."
    return f"{mbps:.1f} Mbps: meets NVIDIA's 100 Mbps Cinematic Quality bandwidth recommendation."


def detect_os() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                values[key] = value.strip().strip('"')
    except OSError:
        pass
    return {"id": values.get("ID", "unknown"), "pretty_name": values.get("PRETTY_NAME", "Unknown Linux")}


def detect_default_interface() -> dict[str, str | None]:
    if not shutil.which("ip"):
        return {"interface": None, "source_ip": None, "gateway": None}
    result = run_command(["ip", "-4", "route", "get", "1.1.1.1"])
    return parse_default_route(result.stdout) if result.returncode == 0 else {
        "interface": None, "source_ip": None, "gateway": None
    }


def is_wireless(interface: str | None) -> bool:
    return bool(interface and (Path("/sys/class/net") / interface / "wireless").exists())


def current_wifi_power_save(interface: str) -> str | None:
    if not shutil.which("iw"):
        return None
    result = run_command(["iw", "dev", interface, "get", "power_save"])
    match = re.search(r"Power save:\s*(on|off)", result.stdout, re.IGNORECASE)
    return match.group(1).lower() if result.returncode == 0 and match else None


def _privileged_iw(args: list[str]) -> subprocess.CompletedProcess[str]:
    if shutil.which("pkexec"):
        return subprocess.run(["pkexec", "iw", *args], capture_output=True, text=True, check=False)
    if sys.stdin.isatty() and shutil.which("sudo"):
        return subprocess.run(["sudo", "iw", *args], capture_output=True, text=True, check=False)
    raise RuntimeError("No graphical PolicyKit prompt or interactive terminal is available. Run the matching sudo iw command from a terminal.")


def _write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def apply_wifi_low_latency() -> str:
    """Disable Wi-Fi power save with an idempotent, persistent restore record."""
    route = detect_default_interface()
    interface = route.get("interface")
    if not is_wireless(interface):
        raise RuntimeError("The active default-route interface is not Wi-Fi. No setting was changed.")

    if WIFI_STATE_FILE.exists():
        try:
            saved = json.loads(WIFI_STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot read the existing Wi-Fi restore record: {exc}") from exc
        if not isinstance(saved, dict) or saved.get("interface") != interface:
            raise RuntimeError(
                f"An existing Wi-Fi restore record belongs to another interface or is invalid at {WIFI_STATE_FILE}. "
                "Restore or inspect it before changing another interface."
            )
        if saved.get("original_power_save") not in {"on", "off"}:
            raise RuntimeError("The existing Wi-Fi restore record has an invalid original state.")
        current = current_wifi_power_save(str(interface))
        if current == "off":
            return f"Wi-Fi power save is already disabled by FLASH on {interface}; the original restore record was retained."
        if current != "on":
            raise RuntimeError("Could not read the current Wi-Fi power-save state. No setting was changed.")
    else:
        original = current_wifi_power_save(str(interface))
        if original not in {"on", "off"}:
            raise RuntimeError("Could not read the current Wi-Fi power-save state. No setting was changed.")
        if original == "off":
            return f"Wi-Fi power save is already off on {interface}; no change was needed."
        _write_private_json(WIFI_STATE_FILE, {
            "interface": interface,
            "original_power_save": original,
            "changed_at": datetime.now(timezone.utc).isoformat(),
            "note": "Temporary low-latency adjustment; restore with --restore-wifi.",
        })

    result = _privileged_iw(["dev", str(interface), "set", "power_save", "off"])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Could not disable Wi-Fi power save: {detail or 'privileged command failed'}. Backup was retained for review.")
    return f"Disabled Wi-Fi power save on {interface}. This may reduce some Wi-Fi latency spikes but increases power use and is not guaranteed to improve every connection. Restore with --restore-wifi."


def qos_scheduler_is_active() -> bool:
    """Return whether the FLASH QoS system service is already active."""
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return False
    result = run_command([systemctl, "is-active", "flash-qos-scheduler.service"], timeout=8)
    return result.returncode == 0 and result.stdout.strip() == "active"


def apply_network_optimizations() -> str:
    """Apply reversible client-side latency measures and ownership-safe adaptive QoS.

    No fixed WAN bitrate is guessed. Wi-Fi power-save is backed up before it is
    changed; the QoS installer only takes over qdiscs it can verify as safe.
    """
    route = detect_default_interface()
    interface = route.get("interface")
    if not interface:
        raise RuntimeError("No active default-route interface was found. No network settings were changed.")

    messages = [f"FLASH network optimization on {interface}"]
    if is_wireless(interface):
        try:
            messages.append(apply_wifi_low_latency())
        except RuntimeError as exc:
            messages.append(f"Wi-Fi adjustment not applied: {exc}")
    else:
        messages.append("Wired/other interface detected; no wireless power settings were changed.")

    if qos_scheduler_is_active():
        messages.append("Adaptive CAKE/fq_codel QoS is already active; skipped a redundant reinstall.")
    else:
        messages.append("Adaptive CAKE/fq_codel QoS: installing with the existing ownership and rollback checks.")
        try:
            messages.append(run_qos_installer())
        except RuntimeError as exc:
            messages.append(f"Adaptive QoS was not installed: {exc}")
            messages.append("Existing qdisc and WAN rate settings were left as they were.")

    messages.extend([
        "GeForce NOW client: keep Max bit rate on Auto (NVIDIA's recommendation).",
        "Choose Optimal Latency for responsiveness or Optimal Quality for visual fidelity in Adjust for network conditions.",
        "Enable L4S only when the ISP and router explicitly support L4S/ECN; otherwise it has no effect.",
        "This host cannot eliminate packet loss or congestion beyond the local link. Run GeForce NOW's in-client network test for the actual NVIDIA path.",
        "Undo: use --restore-wifi and --remove-qos-scheduler.",
    ])
    return "\n".join(messages)


def restore_wifi_power_save() -> str:
    if not WIFI_STATE_FILE.is_file():
        return "No FLASH Wi-Fi power-save backup exists; nothing was changed."
    try:
        payload = json.loads(WIFI_STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read the Wi-Fi backup: {exc}") from exc
    interface = payload.get("interface")
    original = payload.get("original_power_save")
    if not isinstance(interface, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", interface):
        raise RuntimeError("The saved interface name is invalid; refusing to run a privileged command.")
    if original not in {"on", "off"}:
        raise RuntimeError("The saved Wi-Fi power state is invalid; refusing to run a privileged command.")
    if not is_wireless(interface):
        raise RuntimeError(f"Saved Wi-Fi interface {interface} is not present. Backup retained at {WIFI_STATE_FILE}.")
    result = _privileged_iw(["dev", interface, "set", "power_save", original])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Could not restore Wi-Fi power save: {detail or 'privileged command failed'}. Backup retained.")
    WIFI_STATE_FILE.unlink()
    return f"Restored Wi-Fi power save to {original} on {interface}."


def network_diagnostics(include_speed: bool = False) -> dict[str, Any]:
    route = detect_default_interface()
    interface = route.get("interface")
    report: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "os": detect_os()["pretty_name"],
        "interface": interface,
        "source_ip": route.get("source_ip"),
        "gateway": route.get("gateway"),
        "connection_type": "Wi-Fi" if is_wireless(interface) else ("Ethernet/other" if interface else "unknown"),
        "local_reference_ping": {},
        "nvidia_web_dns": "not tested",
        "nvidia_web_https_ms": None,
        "cloudflare_download_mbps": None,
        "important_limit": "Cloudflare/gateway measurements are local reference diagnostics, not latency measurements to an NVIDIA GeForce NOW data center.",
    }
    if interface:
        report["link_counters"] = read_interface_counters(str(interface))
    if is_wireless(interface) and interface:
        report["wifi_power_save"] = current_wifi_power_save(interface) or "unknown"
        iw_link = run_command(["iw", "dev", interface, "link"]) if shutil.which("iw") else None
        if iw_link and iw_link.returncode == 0:
            report.update(parse_wifi_link(iw_link.stdout))
        station = run_command(["iw", "dev", interface, "station", "dump"], timeout=8) if shutil.which("iw") else None
        if station and station.returncode == 0:
            report.update(parse_iw_station_stats(station.stdout))
    if interface and re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", str(interface)):
        speed_file = Path("/sys/class/net") / str(interface) / "speed"
        try:
            speed = int(speed_file.read_text(encoding="ascii").strip())
            report["link_speed_mbps"] = speed if speed > 0 else None
        except (OSError, ValueError):
            report["link_speed_mbps"] = None
        if shutil.which("tc"):
            qdisc = run_command(["tc", "-s", "qdisc", "show", "dev", str(interface)])
            report["active_qdisc"] = parse_qdisc(qdisc.stdout) if qdisc.returncode == 0 else "unavailable"
            report["qdisc_stats"] = parse_qdisc_stats(qdisc.stdout) if qdisc.returncode == 0 else {}
        else:
            report["active_qdisc"] = "tc not installed"
    try:
        report["tcp_congestion_control"] = Path("/proc/sys/net/ipv4/tcp_congestion_control").read_text(encoding="ascii").strip()
    except OSError:
        report["tcp_congestion_control"] = "unavailable"
    if shutil.which("ping"):
        gateway = route.get("gateway")
        if isinstance(gateway, str) and re.fullmatch(r"[0-9a-fA-F:.]+", gateway):
            ping_gateway = run_command(["ping", "-n", "-c", "8", "-W", "1", gateway], timeout=12)
            report["gateway_reference_ping"] = parse_ping_summary(ping_gateway.stdout + "\n" + ping_gateway.stderr)
        ping = run_command(["ping", "-n", "-c", "10", "-i", "0.2", "-W", "2", "1.1.1.1"], timeout=22)
        report["local_reference_ping"] = parse_ping_summary(ping.stdout + "\n" + ping.stderr)
    try:
        socket.getaddrinfo("play.geforcenow.com", 443, type=socket.SOCK_STREAM)
        report["nvidia_web_dns"] = "resolved"
    except OSError as exc:
        report["nvidia_web_dns"] = f"failed: {exc}"
    start = time.perf_counter()
    try:
        request = urllib.request.Request(WEB_CLIENT_URL, method="HEAD", headers={"User-Agent": "FLASH-GeForceNOW-Kali/1.0"})
        with urllib.request.urlopen(request, timeout=8) as response:
            report["nvidia_web_https_ms"] = round((time.perf_counter() - start) * 1000, 1)
            report["nvidia_web_http_status"] = response.status
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        report["nvidia_web_https_error"] = str(exc)
    if include_speed:
        report["cloudflare_download_mbps"] = run_bandwidth_test()
    return report


def run_bandwidth_test() -> float:
    """Download a bounded 8 MB test object from Cloudflare; does not save it to disk."""
    request = urllib.request.Request(CLOUDFLARE_DOWNLOAD_URL, headers={"User-Agent": "FLASH-GeForceNOW-Kali/1.0"})
    start = time.perf_counter()
    total = 0
    with urllib.request.urlopen(request, timeout=35) as response:
        while total < 8_000_000:
            chunk = response.read(min(64 * 1024, 8_000_000 - total))
            if not chunk:
                break
            total += len(chunk)
    elapsed = max(time.perf_counter() - start, 0.001)
    if total < 1_000_000:
        raise RuntimeError(f"Bandwidth test downloaded only {total} bytes; result is not reliable.")
    return round((total * 8 / 1_000_000) / elapsed, 1)


def hardware_summary() -> list[str]:
    lines = [f"OS: {detect_os()['pretty_name']}", f"Session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}"]
    try:
        controllers = parse_linux_gamepads(Path("/proc/bus/input/devices").read_text(encoding="utf-8", errors="replace"))
        if controllers:
            lines.extend([f"Gamepad: {item['name']} ({item['nodes'] or 'input device'})" for item in controllers])
        else:
            lines.append("Gamepads: no controller currently detected")
    except OSError:
        lines.append("Gamepads: Linux input inventory unavailable")
    if shutil.which("lspci"):
        pci = run_command(["lspci", "-nn"])
        gpus = [line.strip() for line in pci.stdout.splitlines() if re.search(r"VGA compatible controller|3D controller|Display controller", line, re.I)]
        lines.extend(["Graphics: " + item for item in gpus] or ["Graphics: no PCI display adapter detected"])
    if shutil.which("nvidia-smi"):
        nv = run_command(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"], timeout=8)
        if nv.returncode == 0 and nv.stdout.strip():
            lines.append("NVIDIA driver: " + nv.stdout.strip().replace("\n", "; "))
    if Path("/proc/meminfo").exists():
        match = re.search(r"MemTotal:\s+(\d+)\s+kB", Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace"))
        if match:
            lines.append(f"Memory: {int(match.group(1)) / 1024:.0f} MiB")
    return lines


def flatpak_installed() -> bool:
    return bool(shutil.which("flatpak") and run_command(["flatpak", "info", APP_ID], timeout=15).returncode == 0)


def parse_freedesktop_runtime_ref(metadata: str) -> str:
    """Return the Freedesktop runtime ref declared by an app metadata file."""
    match = re.search(
        r"(?m)^\s*runtime\s*=\s*org\.freedesktop\.Platform/[^/\s]+/(\d{2}\.\d{2})\s*$",
        metadata,
    )
    if not match:
        raise ValueError(
            "NVIDIA's Flatpak metadata does not declare a recognized "
            "org.freedesktop.Platform runtime; refusing to guess or substitute one."
        )
    return f"{FREEDESKTOP_RUNTIME_ID}//{match.group(1)}"


def freedesktop_runtime_eol_date(branch: str) -> date:
    """Return the first day after the Freedesktop branch's documented support window."""
    match = re.fullmatch(r"(\d{2})\.(\d{2})", branch)
    if not match:
        raise ValueError(f"Unrecognized Freedesktop runtime branch: {branch!r}")
    year = 2000 + int(match.group(1))
    month = int(match.group(2))
    if not 1 <= month <= 12:
        raise ValueError(f"Unrecognized Freedesktop runtime branch: {branch!r}")
    # Freedesktop branches receive two years of support. For the annual .08
    # branches, the timeline lists support through September, so EOL begins
    # on October 1 two years after the August release.
    absolute_month = year * 12 + (month - 1) + 26
    return date(absolute_month // 12, absolute_month % 12 + 1, 1)


def freedesktop_runtime_is_supported(branch: str, as_of: date | None = None) -> bool:
    """Check branch support against the published two-year Freedesktop lifecycle."""
    check_date = as_of or date.today()
    return check_date < freedesktop_runtime_eol_date(branch)


def configure_native_menu_integration() -> str:
    """Route NVIDIA's own app-menu entry through the managed FLASH host pipeline."""
    candidate = Path(sys.argv[0])
    if candidate.name not in {"flash-geforce-now-kali", "flash-geforcenow-kali.py"}:
        located = shutil.which("flash-geforce-now-kali")
        candidate = (
            Path(located)
            if located and Path(located).name == "flash-geforce-now-kali"
            else Path(__file__).resolve()
        )
    if not candidate.is_absolute():
        candidate = candidate.resolve()
    if candidate.is_symlink() or not candidate.is_file() or not os.access(candidate, os.X_OK):
        return "Native app-menu integration skipped: the installed FLASH launcher executable is not available."
    try:
        return install_native_desktop_integration(launcher=candidate)
    except (OSError, RuntimeError, UnicodeError) as exc:
        return f"Native app-menu integration was not changed: {exc}"


def install_official_client(as_of: date | None = None) -> str:
    if not shutil.which("flatpak"):
        raise RuntimeError("Flatpak is missing. Run the FLASH installer to install Flatpak dependencies first.")
    commands = [
        # Keep the application and its runtime in the same per-user Flatpak installation.
        ["flatpak", "remote-add", "--user", "--if-not-exists", FLATHUB_REMOTE, FLATHUB_REMOTE_URL],
        ["flatpak", "remote-add", "--user", "--if-not-exists", FLATPAK_REMOTE, FLATPAK_REMOTE_URL],
    ]
    for command in commands:
        result = run_command(command, timeout=120)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Command failed ({' '.join(command)}): {detail or 'unknown Flatpak error'}")

    metadata_command = [
        "flatpak", "remote-info", "--user", "--show-metadata", FLATPAK_REMOTE, APP_ID
    ]
    metadata_result = run_command(metadata_command, timeout=120)
    if metadata_result.returncode != 0:
        detail = (metadata_result.stderr or metadata_result.stdout).strip()
        raise RuntimeError(
            f"Could not inspect NVIDIA's published Flatpak metadata: "
            f"{detail or 'unknown Flatpak error'}"
        )

    runtime_ref = parse_freedesktop_runtime_ref(metadata_result.stdout)
    runtime_branch = runtime_ref.rsplit("//", 1)[1]
    check_date = as_of or date.today()
    eol_date = freedesktop_runtime_eol_date(runtime_branch)
    if check_date >= eol_date:
        skip_message = (
            f"Native NVIDIA Flatpak skipped: NVIDIA's published app currently requires "
            f"{runtime_ref}, which reached end of life on {eol_date.isoformat()}. "
            "FLASH will not install or force an unsupported runtime. The dedicated "
            "FLASH Chromium launcher remains available. Re-run the installer after "
            "NVIDIA republishes GeForce NOW against a supported Freedesktop branch."
        )
        return skip_message + "\n" + configure_native_menu_integration()

    runtime_command = [
        "flatpak", "install", "--user", "--noninteractive", "--assumeyes", "--or-update",
        FLATHUB_REMOTE, runtime_ref,
    ]
    app_command = [
        "flatpak", "install", "--user", "--noninteractive", "--assumeyes", "--or-update",
        FLATPAK_REMOTE, APP_ID,
    ]
    for command in (runtime_command, app_command):
        result = run_command(command, timeout=900)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise RuntimeError(f"Command failed ({' '.join(command)}): {detail or 'unknown Flatpak error'}")
    install_message = (
        f"Installed/updated NVIDIA's official GeForce NOW Flatpak and its "
        f"manifest-declared Freedesktop {runtime_branch} runtime for this user."
    )
    return install_message + "\n" + configure_native_menu_integration()


def find_chromium_executable() -> str | None:
    """Find an installed Chromium-family executable; never consult the default-browser handler."""
    for candidate in ("chromium", "chromium-browser", "google-chrome-stable", "google-chrome"):
        executable = shutil.which(candidate)
        if executable:
            return executable
    return None


def parse_display_resolution(output: str) -> tuple[int, int] | None:
    """Parse the active mode from wlr-randr, KScreen or xrandr output."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    # xrandr reports minimum and current sizes on the same Screen 0 line.
    for line in lines:
        if line.startswith("Screen 0:"):
            current = re.search(r"\bcurrent\s+(\d{3,5})\s*x\s*(\d{3,5})", line, re.IGNORECASE)
            if current:
                return int(current.group(1)), int(current.group(2))

    candidates: list[tuple[int, int, bool]] = []
    for line in lines:
        matches = list(re.finditer(
            r"(?<!\d)(\d{3,5})\s*[xX×]\s*(\d{3,5})(?:@[0-9.]+)?(?P<star>\*)?(?!\d)",
            line,
        ))
        for match in matches:
            width, height = int(match.group(1)), int(match.group(2))
            if not (320 <= width <= 16384 and 200 <= height <= 16384):
                continue
            # A KScreen Modes line can contain several modes. Its star applies
            # only to the immediately preceding token. The textual "(current)"
            # marker is used only when there is one resolution on that line.
            is_current = bool(match.group("star")) or (
                len(matches) == 1 and bool(re.search(r"\bcurrent\b", line, re.IGNORECASE))
            )
            candidates.append((width, height, is_current))

    if not candidates:
        return None
    for width, height, is_current in candidates:
        if is_current:
            return width, height
    return candidates[0][0], candidates[0][1]


def detect_display_resolution() -> tuple[int, int]:
    """Read the current desktop output size without changing display modes."""
    probes = (
        ["wlr-randr"],
        ["kscreen-doctor", "-o"],
        ["xrandr", "--current"],
    )
    for command in probes:
        if not shutil.which(command[0]):
            continue
        try:
            result = run_command(command, timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            dimensions = parse_display_resolution(result.stdout)
            if dimensions:
                return dimensions
    raise RuntimeError(
        "Could not detect the active monitor resolution. Install/use wlr-randr, "
        "kscreen-doctor or xrandr, then retry the Gamescope upscaling launch."
    )


def choose_upscale_render_resolution(output_width: int, output_height: int) -> tuple[int, int]:
    """Choose a 2/3-size nested render mode while preserving the monitor aspect ratio."""
    if not (640 <= output_width <= 16384 and 360 <= output_height <= 16384):
        raise ValueError("The detected monitor resolution is outside the supported Gamescope range.")
    render_width = max(640, ((output_width * 2 // 3) // 8) * 8)
    render_height = max(360, ((output_height * 2 // 3) // 8) * 8)
    if render_width >= output_width or render_height >= output_height:
        raise ValueError("The current display is too small to benefit from the optional upscaler.")
    return render_width, render_height


def gamescope_upscale_prefix(
    upscaler_filter: str = "fsr",
    display_resolution: tuple[int, int] | None = None,
) -> list[str]:
    """Build a bounded Gamescope FSR/NIS command prefix for the detected display."""
    if upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")
    gamescope = shutil.which("gamescope")
    if not gamescope:
        raise RuntimeError("Gamescope is required for FSR/NIS upscaling. Install it with: sudo apt install gamescope")
    output_width, output_height = display_resolution or detect_display_resolution()
    render_width, render_height = choose_upscale_render_resolution(output_width, output_height)
    return [
        gamescope,
        "-w", str(render_width),
        "-h", str(render_height),
        "-W", str(output_width),
        "-H", str(output_height),
        "-F", upscaler_filter,
        "-f",
    ]


def with_game_mode(command: list[str]) -> tuple[list[str], bool]:
    """Wrap a game launch in Feral GameMode when the host provides it."""
    executable = shutil.which("gamemoderun")
    if not executable:
        return list(command), False
    return [executable, *command], True


def launch_flash_browser(url: str = WEB_CLIENT_URL, upscaler_filter: str | None = None) -> str:
    """Launch a dedicated Chromium app window with its own FLASH-only profile."""
    parsed = urlsplit(url)
    local_gamepad = (
        parsed.scheme == "http"
        and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        and parsed.port is not None
    )
    if parsed.scheme != "https" and not local_gamepad:
        raise ValueError("FLASH browser only opens HTTPS pages, plus its own loopback gamepad test.")
    if not parsed.hostname:
        raise ValueError("FLASH browser URL has no valid host.")
    executable = find_chromium_executable()
    if not executable:
        raise RuntimeError(
            "FLASH Engine Browser requires Chromium. Run the FLASH installer to install "
            "the dedicated Chromium runtime, or install the Kali package: sudo apt install chromium."
        )
    if upscaler_filter is not None and upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")
    profile = BROWSER_PROFILE_DIR
    if upscaler_filter:
        profile = BROWSER_PROFILE_DIR.with_name(BROWSER_PROFILE_DIR.name + f"-upscaled-{upscaler_filter}")
    if profile.is_symlink():
        raise RuntimeError(f"Refusing a symbolic link FLASH browser profile: {profile}")
    profile.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    profile.mkdir(mode=0o700, exist_ok=True)
    os.chmod(profile, 0o700)
    command = [
        executable,
        f"--app={url}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-sync",
    ]
    if upscaler_filter:
        output_width, output_height = detect_display_resolution()
        render_width, render_height = choose_upscale_render_resolution(output_width, output_height)
        command = [
            *gamescope_upscale_prefix(upscaler_filter, (output_width, output_height)),
            "--",
            *command,
        ]
    command, game_mode_enabled = with_game_mode(command)
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    performance_note = (
        "Feral GameMode wrapper requested." if game_mode_enabled
        else "Feral GameMode is unavailable; using the host's default scheduling policy."
    )
    if upscaler_filter:
        return (
            f"Started FLASH Chromium inside Gamescope {upscaler_filter.upper()} upscaling. "
            f"The client renders at {render_width}x{render_height} and is scaled to {output_width}x{output_height}. "
            f"{performance_note} This is spatial GPU upscaling, not AI reconstruction; direct browser launch remains available."
        )
    return (
        "Started FLASH Chromium in a dedicated app window with an isolated profile. "
        "Browser sync and extensions are disabled for this streaming profile; "
        f"{performance_note} Chromium's normal GPU, WebRTC, QUIC and video-decoder selection remains automatic."
    )


def open_flash_page(url: str) -> str:
    """Open an external service or support page in FLASH's dedicated Chromium profile."""
    return launch_flash_browser(url)


def launch_native(upscaler_filter: str | None = None) -> str:
    if not flatpak_installed():
        if upscaler_filter is None:
            fallback = launch_flash_browser(WEB_CLIENT_URL)
        else:
            fallback = launch_flash_browser(WEB_CLIENT_URL, upscaler_filter)
        return "The NVIDIA native app is not installed; " + fallback
    command = ["flatpak", "run", APP_ID]
    if upscaler_filter:
        command = [*gamescope_upscale_prefix(upscaler_filter), "--", *command]
    command, game_mode_enabled = with_game_mode(command)
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    performance_note = (
        "Feral GameMode wrapper requested." if game_mode_enabled
        else "Feral GameMode is unavailable; using the host's default scheduling policy."
    )
    if upscaler_filter:
        return f"Started NVIDIA's official GeForce NOW Flatpak inside Gamescope {upscaler_filter.upper()} upscaling. {performance_note}"
    return f"Started NVIDIA's official GeForce NOW Flatpak. {performance_note}"


def launch_flash_browser_optimized(upscaler_filter: str | None = None) -> str:
    """Apply reversible network tuning and host GameMode before browser streaming."""
    messages = ["FLASH automatic GeForce NOW browser launch"]
    try:
        messages.append(apply_network_optimizations())
    except Exception as exc:
        messages.append(f"Network optimization could not be fully applied; continuing with browser launch: {exc}")

    try:
        launch_message = launch_flash_browser(upscaler_filter=upscaler_filter)
    except Exception as exc:
        if upscaler_filter is None:
            raise
        messages.append(
            f"Gamescope {upscaler_filter.upper()} was unavailable; retrying the browser without output upscaling: {exc}"
        )
        launch_message = launch_flash_browser()
    messages.append(launch_message)
    return "\n".join(messages)


def launch_native_optimized(upscaler_filter: str = "fsr") -> str:
    """Apply best-effort host network tuning, then launch native GeForce NOW with FSR/NIS."""
    if upscaler_filter not in {"fsr", "nis"}:
        raise ValueError("Upscaler must be 'fsr' or 'nis'.")

    messages = ["FLASH automatic GeForce NOW launch"]
    try:
        messages.append(apply_network_optimizations())
    except Exception as exc:
        messages.append(f"Network optimization could not be fully applied; continuing with launch: {exc}")

    try:
        launch_message = launch_native(upscaler_filter=upscaler_filter)
    except Exception as exc:
        messages.append(
            f"Gamescope {upscaler_filter.upper()} was unavailable; retrying without output upscaling: {exc}"
        )
        launch_message = launch_native()

    messages.append(launch_message)
    return "\n".join(messages)


def gamepad_tester_html() -> str:
    return r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FLASH Controller Profiles</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{background:#090d12;color:#e8eef5;font:15px system-ui;margin:1.5rem auto;max-width:1100px;padding:0 1rem}
h1{color:#76b900;margin-bottom:.3rem}.muted{color:#9baaba}.pad{border:1px solid #293744;border-radius:12px;padding:1rem;margin:1rem 0;background:#111923}
.meta{display:flex;gap:.5rem;flex-wrap:wrap}.pill{border:1px solid #425365;border-radius:999px;padding:.2rem .65rem;font-size:.85rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:.5rem}.control{background:#0b131d;border:1px solid #263747;border-radius:8px;padding:.5rem}.control strong{display:block;font-size:.9rem}.track{height:8px;background:#263444;border-radius:10px;overflow:hidden;margin-top:.35rem}.fill{height:100%;width:0;background:#76b900}
.axis{font-family:monospace;font-size:.9rem}.warning{color:#ffd27a}.good{color:#9ad47c}
</style></head>
<body><h1>FLASH // CONTROLLER PROFILE TEST</h1>
<p class="muted">Test each controller through Chromium's real Gamepad API. FLASH normalizes Xbox 360, DualShock 4 and DualSense controls to one browser-standard Xbox-compatible layout. Nothing is sent to a remote server by this page.</p>
<div id="status">Waiting for a browser-visible controller. Connect it, wake it, then press any button.</div>
<div id="pads"></div>
<script>
const statusNode=document.getElementById('status'), padsNode=document.getElementById('pads');
const buttonNames=['A / Cross (bottom)','B / Circle (right)','X / Square (left)','Y / Triangle (top)','LB / L1','RB / R1','LT / L2','RT / R2','Back / Share','Start / Options','Left stick click','Right stick click','D-pad up','D-pad down','D-pad left','D-pad right','Guide / PS'];
const axisNames=['Left stick X','Left stick Y','Right stick X','Right stick Y'];
function render(){
 const pads=Array.from(navigator.getGamepads?navigator.getGamepads():[]).filter(Boolean);
 padsNode.replaceChildren();
 if(!pads.length){statusNode.textContent='No browser-visible gamepad yet. If Linux sees the controller but it is missing here, check the FLASH bridge service and udev permissions.';requestAnimationFrame(render);return;}
 statusNode.textContent=pads.length+' controller(s) visible to Chromium.';
 for(const p of pads){
  const box=document.createElement('section');box.className='pad';
  const title=document.createElement('h2');title.textContent=p.id||('Gamepad '+p.index);box.append(title);
  const meta=document.createElement('div');meta.className='meta';
  for(const item of ['Index '+p.index,p.buttons.length+' buttons',p.axes.length+' axes','Mapping: '+(p.mapping||'non-standard')]){
   const pill=document.createElement('span');pill.className='pill';pill.textContent=item;meta.append(pill);
  }
  box.append(meta);
  const mappingNote=document.createElement('p');
  mappingNote.className=p.mapping==='standard'?'good':'warning';
  mappingNote.textContent=p.mapping==='standard'
   ?'Standard mapping confirmed: GeForce NOW can read the usual Xbox-style button positions.'
   :'Chromium did not mark this device as standard. Check the bridge identity, browser permissions and mapping before launching a game.';
  box.append(mappingNote);
  const buttons=document.createElement('h3');buttons.textContent='Buttons';box.append(buttons);
  const buttonGrid=document.createElement('div');buttonGrid.className='grid';
  p.buttons.forEach((b,i)=>{
   const cell=document.createElement('div');cell.className='control';
   const label=document.createElement('strong');label.textContent=(buttonNames[i]||('Button '+i))+' · '+(b.pressed?'PRESSED':Number(b.value).toFixed(2));cell.append(label);
   const track=document.createElement('div');track.className='track';const fill=document.createElement('div');fill.className='fill';fill.style.width=(Math.max(0,Math.min(1,b.value))*100).toFixed(1)+'%';track.append(fill);cell.append(track);buttonGrid.append(cell);
  });
  box.append(buttonGrid);
  const axesTitle=document.createElement('h3');axesTitle.textContent='Sticks / axes';box.append(axesTitle);
  const axes=document.createElement('div');axes.className='grid';
  p.axes.forEach((v,i)=>{
   const cell=document.createElement('div');cell.className='control axis';cell.textContent=(axisNames[i]||('Axis '+i))+': '+Number(v).toFixed(3);axes.append(cell);
  });
  box.append(axes);padsNode.append(box);
 }
 requestAnimationFrame(render);
}
window.addEventListener('gamepadconnected',e=>{statusNode.textContent='Connected: '+e.gamepad.id;});
window.addEventListener('gamepaddisconnected',()=>{statusNode.textContent='Controller disconnected.';});
requestAnimationFrame(render);
</script></body></html>'''


class GamepadHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def open_gamepad_tester() -> tuple[ThreadingHTTPServer, str]:
    html = gamepad_tester_html().encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
            if self.path not in {"/", "/gamepad-test"}:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(html)

        def log_message(self, _format: str, *_args: Any) -> None:
            return

    server = GamepadHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True, name="flash-gamepad-test").start()
    url = f"http://127.0.0.1:{server.server_address[1]}/gamepad-test"
    try:
        launch_flash_browser(url)
    except Exception:
        server.shutdown()
        server.server_close()
        raise
    return server, url


def format_network_report(report: dict[str, Any]) -> str:
    lines = ["FLASH // NETWORK DIAGNOSTICS", "=" * 32]
    for key in (
        "timestamp", "os", "connection_type", "interface", "source_ip", "gateway",
        "wifi_power_save", "frequency_mhz", "signal_dbm", "signal_avg_dbm",
        "tx_bitrate_mbps", "link_speed_mbps", "tx_retries", "tx_failed", "rx_drop_misc",
        "active_qdisc", "tcp_congestion_control",
    ):
        if report.get(key) is not None:
            lines.append(f"{key.replace('_', ' ').title()}: {report[key]}")
    if report.get("link_counters"):
        counters = report["link_counters"]
        lines.append("\nInterface counters: " + ", ".join(f"{key}={value}" for key, value in counters.items()))
    if report.get("qdisc_stats"):
        qstats = report["qdisc_stats"]
        lines.append("Qdisc counters: " + ", ".join(f"{key}={value}" for key, value in qstats.items() if value is not None))
    gateway_ping = report.get("gateway_reference_ping", {})
    if gateway_ping:
        lines.append("\nGateway ping (LAN path):")
        for key in ("rtt_avg_ms", "rtt_deviation_ms", "packet_loss_percent"):
            if gateway_ping.get(key) is not None:
                lines.append(f"  {key.replace('_', ' ')}: {gateway_ping[key]}")
    ping = report.get("local_reference_ping", {})
    if ping:
        lines.append("\nLocal reference ping to 1.1.1.1:")
        for key in ("rtt_avg_ms", "rtt_min_ms", "rtt_max_ms", "rtt_deviation_ms", "packet_loss_percent"):
            value = ping.get(key)
            if value is not None:
                lines.append(f"  {key.replace('_', ' ')}: {value}")
    lines.append(f"\nGeForce NOW host DNS: {report.get('nvidia_web_dns')}")
    lines.append(f"GeForce NOW HTTPS handshake/request: {report.get('nvidia_web_https_ms', 'unavailable')} ms")
    if report.get("cloudflare_download_mbps") is not None:
        lines.append(bandwidth_recommendation(float(report["cloudflare_download_mbps"])))
        lines.append("Throughput endpoint: Cloudflare; this is not an NVIDIA data-center speed test.")
    lines.extend(["", "IMPORTANT: " + report["important_limit"], "NVIDIA's published target is <80 ms to an NVIDIA data center. Use NVIDIA's in-client network test for the actual service path."])
    return "\n".join(lines)


class FlashApp:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.root = tk.Tk()
        self.root.title("FLASH GeForce NOW · Kali Linux")
        self.root.geometry("900x690")
        self.root.minsize(760, 600)
        self.root.configure(bg="#0b1016")
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.gamepad_server: ThreadingHTTPServer | None = None
        self._build_ui()
        self.root.after(120, self._drain_events)
        self._write("FLASH GeForce NOW for Kali Linux loaded.")
        self._write(controller_bridge_startup_message())
        self._write(
            "Native launch automatically attempts reversible host network tuning, then Gamescope FSR. "
            "PolicyKit authorization may be requested; unsupported FSR falls back to a normal native launch."
        )
        self._write("Native client: " + ("installed" if flatpak_installed() else "not installed"))
        self._write(native_desktop_integration_status())
        for line in hardware_summary():
            self._write(line)
        if detect_os()["id"] not in {"ubuntu", "kali", "debian"}:
            self._write("Warning: this installer targets Kali/Debian-family hosts.")
        self._write("NVIDIA's published Linux OS requirement is Ubuntu 24.04 LTS. Kali is not listed as an officially supported OS.")

    def _build_ui(self) -> None:
        tk, ttk = self.tk, self.ttk
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#0b1016")
        style.configure("TLabel", background="#0b1016", foreground="#e5edf5")
        style.configure("Title.TLabel", font=("DejaVu Sans", 20, "bold"), foreground="#76b900")
        style.configure("Sub.TLabel", foreground="#9eacba")
        style.configure("TButton", padding=9)
        header = ttk.Frame(self.root, padding=18)
        header.pack(fill="x")
        ttk.Label(header, text="FLASH // GEFORCE NOW", style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text="Kali Linux launcher · official NVIDIA client · controller and network diagnostics", style="Sub.TLabel").pack(anchor="w", pady=(4, 0))
        buttons = ttk.Frame(self.root, padding=(18, 0, 18, 12))
        buttons.pack(fill="x")
        actions = [
            ("Launch FLASH Engine Browser", lambda: self._open_flash_browser()),
            ("Launch NVIDIA native app · Auto network + FSR", self._launch_native),
            ("Launch browser + FSR upscaling", lambda: self._open_flash_browser(upscaler_filter="fsr")),
            ("Install / repair official app", lambda: self._background(install_official_client, "Install")),
            ("Restore original NVIDIA app-menu entry", lambda: self._background(remove_native_desktop_integration, "Restore native app menu")),
            ("Network diagnostics", lambda: self._background(lambda: format_network_report(network_diagnostics()), "Network test")),
            ("8 MB bandwidth test", lambda: self._background(lambda: format_network_report(network_diagnostics(include_speed=True)), "Bandwidth test")),
            ("Controller profiles / browser input test", self._launch_gamepad_test),
            ("Ultimate streaming profiles", self._show_ultimate_profiles),
            ("Linux Ultimate feature matrix", lambda: self._write(format_ultimate_features())),
            ("Controller bridge setup", self._show_controller_bridge_instructions),
            ("Install adaptive CAKE QoS", lambda: self._background(run_qos_installer, "QoS install")),
            ("QoS scheduler status", lambda: self._background(qos_scheduler_status, "QoS status")),
            ("Remove / restore QoS", self._remove_qos_with_confirmation),
            ("Apply network optimizations", lambda: self._background(apply_network_optimizations, "Network optimization")),
            ("Wi-Fi low-latency mode", lambda: self._background(apply_wifi_low_latency, "Wi-Fi tuning")),
            ("Restore Wi-Fi setting", lambda: self._background(restore_wifi_power_save, "Wi-Fi restore")),
            ("Ultimate / memberships", lambda: open_flash_page(EU_MEMBERSHIPS_URL)),
            ("US membership page", lambda: open_flash_page(US_MEMBERSHIPS_URL)),
            ("NVIDIA network test guide", lambda: open_flash_page(NETWORK_TEST_URL)),
            ("Server location guide", lambda: open_flash_page(SERVER_LOCATION_URL)),
            ("QoS / bufferbloat guide", lambda: open_flash_page(QOS_SCHEDULER_DOCS_URL)),
            ("System requirements", lambda: open_flash_page(SYSTEM_REQUIREMENTS_URL)),
        ]
        for index, (label, callback) in enumerate(actions):
            ttk.Button(buttons, text=label, command=callback).grid(row=index // 3, column=index % 3, sticky="ew", padx=4, pady=4)
        for column in range(3):
            buttons.columnconfigure(column, weight=1)
        panel = ttk.Frame(self.root, padding=(18, 2, 18, 18))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="STATUS / DIAGNOSTICS", style="Sub.TLabel").pack(anchor="w", pady=(0, 6))
        self.output = tk.Text(panel, bg="#101923", fg="#dce6ef", insertbackground="#dce6ef", relief="flat", wrap="word", padx=12, pady=10, font=("DejaVu Sans Mono", 9))
        self.output.pack(fill="both", expand=True)
        self.output.configure(state="disabled")
        footer = ttk.Label(self.root, text="FLASH is an independent launcher; NVIDIA's streaming service, games, accounts and memberships remain NVIDIA services.", style="Sub.TLabel", padding=(18, 0, 18, 12))
        footer.pack(anchor="w")

    def _write(self, message: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", message.rstrip() + "\n")
        self.output.see("end")
        self.output.configure(state="disabled")

    def _background(self, callback, label: str) -> None:
        self._write(f"[RUNNING] {label}…")
        def worker() -> None:
            try:
                result = callback()
                self.events.put(("ok", result))
            except Exception as exc:
                self.events.put(("error", f"{label}: {exc}"))
        threading.Thread(target=worker, daemon=True, name="flash-action").start()

    def _drain_events(self) -> None:
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            self._write(f"[{kind.upper()}] {value}")
        self.root.after(120, self._drain_events)

    def _open_flash_browser(self, upscaler_filter: str | None = None) -> None:
        if upscaler_filter:
            callback = lambda: launch_flash_browser_optimized(upscaler_filter)
            label = f"GeForce NOW browser · {upscaler_filter.upper()} + Auto network + GameMode"
        else:
            callback = launch_flash_browser_optimized
            label = "GeForce NOW browser · Auto network + GameMode"
        self._background(callback, label)

    def _launch_native(self) -> None:
        self._background(
            launch_native_optimized,
            "GeForce NOW automatic network + FSR",
        )

    def _show_ultimate_profiles(self) -> None:
        self._write("[INFO] Ultimate targets are preflight recommendations; FLASH does not alter account entitlements or NVIDIA-side stream settings.")
        for profile_name in ULTIMATE_STREAMING_PROFILES:
            self._write(format_ultimate_profile(profile_name))

    def _remove_qos_with_confirmation(self) -> None:
        from tkinter import messagebox

        if messagebox.askyesno(
            "Remove FLASH QoS scheduler",
            "Stop the adaptive QoS service and restore only queue disciplines still owned by FLASH?",
            parent=self.root,
        ):
            self._background(lambda: run_qos_installer(uninstall=True), "QoS restore/removal")

    def _show_controller_bridge_instructions(self) -> None:
        self._write("FLASH uses one controller service backed by the Linux UHID kernel transport. It exclusively owns each physical gamepad and publishes a real kernel HID device to the OS, Chromium and GeForce NOW. Xbox, DualShock 4, DualSense and DualSense Edge layouts are normalized to one Xbox-compatible report. Steam and DKMS headers are not required.")
        self._write("Install or repair the unified controller HID service and virtual-device udev ACL with:")
        self._write(controller_bridge_install_command())
        self._write("Detected devices and their unique profile IDs:")
        self._write("sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_gfn_hid_service.py --list")
        self._write("Per-controller keybinds, axis mappings and deadzones:")
        self._write("sudoedit /etc/flash-geforce-now-controller-bridge/profiles.json")
        self._write("The single HID service reloads profiles live, replays current controller state after every remap and releases physical devices cleanly on stop. The UHID output-report channel is present, but standard Linux EV_FF/browser vibration is not enabled yet. The Gamepad API tester verifies Chromium's actual mapping.")
        self._write("Remove the unified controller service and restore native physical-device ownership with:")
        self._write(controller_bridge_install_command(uninstall=True))

    def _launch_gamepad_test(self) -> None:
        try:
            self.gamepad_server, url = open_gamepad_tester()
            self._write(f"[OK] Gamepad tester opened at {url}")
            self._write("Connect/wake the controller, then press a button. Close this app to stop its local test server.")
        except Exception as exc:
            self._write(f"[ERROR] Gamepad tester: {exc}")

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            if self.gamepad_server:
                self.gamepad_server.shutdown()
                self.gamepad_server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH GeForce NOW helper for Kali Linux")
    parser.add_argument("--launch", action="store_true", help="automatically optimize the host network, apply Gamescope FSR, and launch the official client")
    parser.add_argument("--web", action="store_true", help="open GeForce NOW in the dedicated FLASH Chromium browser")
    parser.add_argument("--browser", action="store_true", help="launch the dedicated FLASH Chromium browser")
    parser.add_argument("--upscaled-browser", action="store_true", help="launch FLASH Chromium inside Gamescope FSR/NIS upscaling")
    parser.add_argument("--upscaled-native", action="store_true", help="optimize the host network, then launch native GeForce NOW inside Gamescope FSR/NIS")
    parser.add_argument("--upscaler", choices=("fsr", "nis"), default=None, help="Gamescope spatial upscaler for --upscaled-browser/--upscaled-native (default: fsr)")
    parser.add_argument("--install-native", action="store_true", help="install/update the official NVIDIA Flatpak for this user")
    parser.add_argument("--remove-native-integration", action="store_true", help="restore the original NVIDIA app-menu entry and remove FLASH auto network/FSR routing")
    parser.add_argument("--native-integration-status", action="store_true", help="show whether the official NVIDIA app-menu entry uses FLASH auto network/FSR routing")
    parser.add_argument("--network-test", action="store_true", help="run network diagnostics")
    parser.add_argument("--network-optimize", action="store_true", help="apply reversible Wi-Fi low-latency tuning and install FLASH adaptive CAKE/fq_codel QoS")
    parser.add_argument("--speed-test", action="store_true", help="run diagnostics plus an 8 MB Cloudflare throughput test")
    parser.add_argument("--gamepad-test", action="store_true", help="open the browser Gamepad API tester")
    parser.add_argument("--install-controller-bridge", action="store_true", help="install the FLASH unified UHID controller service")
    parser.add_argument("--remove-controller-bridge", action="store_true", help="uninstall the FLASH unified UHID controller service")
    parser.add_argument("--ultimate-profile", choices=tuple(ULTIMATE_STREAMING_PROFILES), help="print a bandwidth/eligibility preflight for an Ultimate streaming target")
    parser.add_argument("--ultimate-features", action="store_true", help="print the NVIDIA native Linux Ultimate feature and compatibility matrix")
    parser.add_argument("--install-qos-scheduler", action="store_true", help="install the optional FLASH adaptive CAKE/fq_codel system service")
    parser.add_argument("--remove-qos-scheduler", action="store_true", help="stop and remove FLASH adaptive QoS, restoring owned queues")
    parser.add_argument("--qos-status", action="store_true", help="show adaptive QoS service and active qdisc status")
    parser.add_argument("--wifi-low-latency", action="store_true", help="temporarily disable active Wi-Fi power save (reversible)")
    parser.add_argument("--restore-wifi", action="store_true", help="restore the saved Wi-Fi power-save state")
    parser.add_argument("--gui", action="store_true", help="open the graphical launcher (default when no action is selected)")
    args = parser.parse_args(argv)
    if args.upscaler and not (args.upscaled_browser or args.upscaled_native):
        parser.error("--upscaler requires --upscaled-browser or --upscaled-native.")
    selected = any(vars(args).values())
    if not selected or args.gui:
        try:
            FlashApp().run()
            return 0
        except Exception as exc:
            print(f"[FLASH][ERROR] GUI could not start: {exc}", file=sys.stderr)
            return 1
    try:
        if args.install_native:
            print(install_official_client())
        if args.remove_native_integration:
            print(remove_native_desktop_integration())
        if args.native_integration_status:
            print(native_desktop_integration_status())
        if args.launch:
            print(launch_native_optimized())
        if args.web or args.browser:
            print(launch_flash_browser_optimized())
        if args.upscaled_browser:
            print(launch_flash_browser_optimized(args.upscaler or "fsr"))
        if args.upscaled_native:
            print(launch_native_optimized(args.upscaler or "fsr"))
        if args.install_qos_scheduler or args.remove_qos_scheduler:
            print(run_qos_installer(uninstall=args.remove_qos_scheduler))
        if args.qos_status:
            print(qos_scheduler_status())
        if args.install_controller_bridge or args.remove_controller_bridge:
            installer = Path(__file__).resolve().with_name(CONTROLLER_BRIDGE_INSTALLER_NAME)
            if not installer.is_file():
                raise RuntimeError(
                    f"Controller bridge installer is missing: {installer}. "
                    f"Run: {controller_bridge_install_command()}"
                )
            command = ["bash", str(installer)]
            if args.remove_controller_bridge:
                command.append("--uninstall")
            completed = subprocess.run(command, check=False)
            if completed.returncode != 0:
                raise RuntimeError(f"Controller bridge installer exited with status {completed.returncode}.")
            print("Unified controller HID service operation completed.")
        if args.ultimate_features:
            print(format_ultimate_features())
        if args.ultimate_profile:
            measured = None
            if args.speed_test:
                report = network_diagnostics(include_speed=True)
                print(format_network_report(report))
                measured = report.get("cloudflare_download_mbps")
            print(format_ultimate_profile(args.ultimate_profile, measured))
        if args.network_test or (args.speed_test and not args.ultimate_profile):
            print(format_network_report(network_diagnostics(include_speed=args.speed_test)))
        if args.gamepad_test:
            server, url = open_gamepad_tester()
            print(f"Gamepad tester: {url} (Ctrl+C to stop)")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                server.shutdown()
                server.server_close()
        if args.network_optimize:
            print(apply_network_optimizations())
        if args.wifi_low_latency:
            print(apply_wifi_low_latency())
        if args.restore_wifi:
            print(restore_wifi_power_save())
    except Exception as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
