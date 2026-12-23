#!/usr/bin/env python3
"""Safe parsing and argument construction for optional DDC/CI monitor controls."""
from __future__ import annotations

import re
from typing import Any

SUPPORTED_VCP = {
    0x10: "Brightness",
    0x12: "Contrast",
    0x16: "Red gain",
    0x18: "Green gain",
    0x1A: "Blue gain",
    0x6C: "Red black level",
    0x6E: "Green black level",
    0x70: "Blue black level",
}


def parse_detect_output(output: str) -> list[dict[str, Any]]:
    """Parse ddcutil detect blocks and retain only monitors mapped to DRM outputs."""
    monitors: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def finish() -> None:
        if current and current.get("display") is not None and current.get("drm_output"):
            monitors.append(dict(current))

    for line in output.splitlines():
        match = re.match(r"^\s*Display\s+(\d+)\s*:?(?:\s|$)", line, re.IGNORECASE)
        if match:
            finish()
            current = {
                "display": int(match.group(1)),
                "bus": None,
                "drm_connector": "",
                "drm_output": "",
                "manufacturer": "",
                "model": "",
            }
            continue
        if current is None:
            continue
        bus = re.search(r"I2C bus\s*:\s*(?:/dev/i2c-)?(\d+)", line, re.IGNORECASE)
        if bus:
            current["bus"] = int(bus.group(1))
        connector = re.search(r"DRM connector\s*:\s*(card\d+)-(.+?)\s*$", line, re.IGNORECASE)
        if connector:
            current["drm_connector"] = connector.group(1)
            current["drm_output"] = connector.group(2).strip()
        manufacturer = re.search(r"Mfg id\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
        if manufacturer:
            current["manufacturer"] = manufacturer.group(1).strip()
        model = re.search(r"Model\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
        if model:
            current["model"] = model.group(1).strip()
    finish()
    return monitors


def parse_vcp_output(output: str) -> dict[int, dict[str, int]]:
    """Parse ddcutil getvcp --brief/--terse continuous-value records."""
    values: dict[int, dict[str, int]] = {}
    for line in output.splitlines():
        match = re.search(
            r"\bVCP\s+(?:0x)?([0-9a-f]{2})\s+C\s+(\d+)\s+(\d+)\b",
            line,
            re.IGNORECASE,
        )
        if not match:
            continue
        feature = int(match.group(1), 16)
        current, maximum = int(match.group(2)), int(match.group(3))
        if feature not in SUPPORTED_VCP or maximum <= 0 or current < 0 or current > maximum:
            continue
        values[feature] = {"current": current, "maximum": maximum}
    return values


def build_setvcp_command(display: int, feature: int, value: int,
                         detected_values: dict[int, dict[str, int]]) -> list[str]:
    """Build a bounded ddcutil argv for a supported continuous VCP feature."""
    if not isinstance(display, int) or display < 1:
        raise ValueError("DDC/CI display number must be a positive integer.")
    if feature not in SUPPORTED_VCP:
        raise ValueError("This FLASH build only changes brightness, contrast and RGB gain VCP features.")
    info = detected_values.get(feature)
    if not isinstance(info, dict):
        raise ValueError("The monitor did not advertise a readable continuous VCP value for this control.")
    maximum = info.get("maximum")
    if not isinstance(maximum, int) or maximum <= 0 or value < 0 or value > maximum:
        raise ValueError("Requested monitor value is outside the current VCP range.")
    return ["ddcutil", "--display", str(display), "setvcp", f"{feature:02x}", str(value)]


def control_rows(values: dict[int, dict[str, int]]) -> list[dict[str, Any]]:
    """Return only supported controls in a stable UI order."""
    rows: list[dict[str, Any]] = []
    for feature, name in SUPPORTED_VCP.items():
        value = values.get(feature)
        if not value:
            continue
        rows.append({
            "code": feature,
            "name": name,
            "current": value["current"],
            "maximum": value["maximum"],
        })
    return rows
