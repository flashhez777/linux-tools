#!/usr/bin/env python3
# FLASH_NVIDIA_DISPLAY_ROUTING_HELPER
"""Safe Xorg RandR attachment for NVIDIA outputs exposed by nvidia_rs_drm.

Wayland display routing is owned by the active compositor; this utility only
reports the DRM connectors there and does not attempt to control a Wayland
session through xrandr.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Sequence

PROVIDER_RE = re.compile(
    r"^\s*Provider\s+\d+:\s+id:\s+\S+\s+cap:\s+(0x[0-9a-fA-F]+).*?\bname:(.*?)\s*$"
)


def parse_xrandr_providers(data: str) -> list[dict[str, Any]]:
    """Parse xrandr --listproviders output, including provider capability bits."""
    providers: list[dict[str, Any]] = []
    for line in data.splitlines():
        match = PROVIDER_RE.match(line)
        if not match:
            continue
        try:
            capabilities = int(match.group(1), 16)
        except ValueError:
            continue
        providers.append(
            {
                "name": match.group(2).strip(),
                "capabilities": capabilities,
                "source_output": bool(capabilities & 0x1),
                "sink_output": bool(capabilities & 0x2),
                "source_offload": bool(capabilities & 0x4),
                "sink_offload": bool(capabilities & 0x8),
            }
        )
    return providers


def drm_connector_inventory(drm_root: Path = Path("/sys/class/drm")) -> list[dict[str, str]]:
    """Return NVIDIA-owned DRM connector names and current connection states."""
    records: list[dict[str, str]] = []
    try:
        statuses = sorted(drm_root.glob("card*-*/status"))
    except OSError:
        return records
    for status in statuses:
        card = status.parent.name.split("-", 1)[0]
        try:
            bdf = (drm_root / card / "device").resolve(strict=True).name
        except OSError:
            continue
        pci_device = Path("/sys/bus/pci/devices") / bdf
        try:
            vendor = (pci_device / "vendor").read_text(encoding="ascii").strip().lower()
        except (OSError, UnicodeError):
            continue
        if vendor != "0x10de":
            continue
        try:
            driver = (pci_device / "driver").resolve(strict=True).name
        except OSError:
            continue
        if driver != "nvidia_rs":
            continue
        try:
            state = status.read_text(encoding="ascii").strip().lower()
        except (OSError, UnicodeError):
            state = "unknown"
        records.append({"connector": status.parent.name, "status": state, "pci_address": bdf})
    return records


def choose_reverse_prime_providers(providers: Sequence[dict[str, Any]]) -> tuple[str | None, str | None, str | None]:
    """Choose one NVIDIA output-sink and one modesetting output-source provider."""
    nvidia = [
        item for item in providers
        if item.get("sink_output") and (
            "nvidia" in str(item.get("name", "")).lower()
            or "nvdriver" in str(item.get("name", "")).lower()
        )
    ]
    modesetting = [
        item for item in providers
        if item.get("source_output")
        and str(item.get("name", "")).strip().lower() == "modesetting"
    ]
    if len(nvidia) != 1:
        return None, None, f"Expected exactly one NVIDIA output-sink provider; found {len(nvidia)}."
    if len(modesetting) != 1:
        return None, None, f"Expected exactly one modesetting output-source provider; found {len(modesetting)}."
    return str(nvidia[0]["name"]), str(modesetting[0]["name"]), None


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, check=False, timeout=30)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flash-nvidia-display",
        description="Inspect NVIDIA DRM connectors or attach NVIDIA output sinks to the active Xorg modesetting provider.",
    )
    parser.add_argument("action", choices=("status", "enable"), nargs="?", default="status")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    connectors = drm_connector_inventory()
    print("NVIDIA DRM connectors:")
    if connectors:
        for item in connectors:
            print(f"  {item['connector']}: {item['status']} ({item['pci_address']})")
    else:
        print("  none detected")

    session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if args.action == "status":
        if session_type == "wayland":
            print("Session: Wayland (connector routing is controlled by the compositor).")
        elif session_type == "x11":
            if not shutil.which("xrandr"):
                print("Session: X11, but xrandr is not installed.", file=sys.stderr)
                return 1
            result = _run(["xrandr", "--listproviders"])
            if result.returncode != 0:
                print(result.stderr.strip() or "xrandr provider query failed.", file=sys.stderr)
                return result.returncode or 1
            for item in parse_xrandr_providers(result.stdout):
                flags = ",".join(
                    name for name, enabled in (
                        ("Source Output", item["source_output"]),
                        ("Sink Output", item["sink_output"]),
                        ("Source Offload", item["source_offload"]),
                        ("Sink Offload", item["sink_offload"]),
                    ) if enabled
                )
                print(f"  provider {item['name']}: {flags or 'no capabilities'}")
        else:
            print(f"Session type: {session_type or 'unknown'}; Xorg provider routing not attempted.")
        return 0

    if session_type != "x11" or not os.environ.get("DISPLAY"):
        print("[FLASH][ERROR] Reverse-PRIME xrandr output routing requires an active Xorg session.", file=sys.stderr)
        print("[FLASH][INFO] On Wayland, choose the exposed NVIDIA connector in the desktop display settings.", file=sys.stderr)
        return 2
    if not shutil.which("xrandr"):
        print("[FLASH][ERROR] xrandr is not installed.", file=sys.stderr)
        return 127

    result = _run(["xrandr", "--listproviders"])
    if result.returncode != 0:
        print(result.stderr.strip() or "xrandr provider query failed.", file=sys.stderr)
        return result.returncode or 1
    providers = parse_xrandr_providers(result.stdout)
    nvidia_name, source_name, error = choose_reverse_prime_providers(providers)
    if error:
        print(f"[FLASH][ERROR] {error}", file=sys.stderr)
        print("[FLASH][INFO] Provider names/capabilities were not guessed; inspect with: xrandr --listproviders", file=sys.stderr)
        return 2

    attach = _run(["xrandr", "--setprovideroutputsource", nvidia_name, source_name])
    if attach.returncode != 0:
        print(attach.stderr.strip() or "Could not attach the NVIDIA output provider.", file=sys.stderr)
        return attach.returncode or 1
    auto = _run(["xrandr", "--auto"])
    if auto.returncode != 0:
        print(auto.stderr.strip() or "NVIDIA output provider attached, but xrandr --auto failed.", file=sys.stderr)
        return auto.returncode or 1
    print(f"[FLASH][OK] Attached NVIDIA provider {nvidia_name} to {source_name}.")
    print("[FLASH][INFO] Inspect with xrandr --query and arrange the connected output in Display Settings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
