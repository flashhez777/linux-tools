#!/usr/bin/env python3
"""Read-only display inventory, EDID decoding and guarded connector/color helpers.

Mutable display properties are deliberately limited to documented, reversible
connector controls. This module never writes sysfs, DRM registers, or firmware.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

DRM_ROOT = Path("/sys/class/drm")
MAX_ICC_BYTES = 64 * 1024 * 1024
EDID_HEADER = bytes.fromhex("00 ff ff ff ff ff ff 00")

# Only documented, user-facing connector properties are eligible for editing.
# Unknown/vendor properties and link/protection/status properties remain read-only.
SAFE_CONNECTOR_PROPERTIES = {
    "broadcast rgb": "enum",
    "colorspace": "enum",
    "scaling mode": "enum",
    "content type": "enum",
    "underscan": "enum",
    "underscan hborder": "range",
    "underscan vborder": "range",
    "max bpc": "range",
    "privacy-screen sw-state": "enum",
}

READ_ONLY_CONNECTOR_PROPERTIES = {
    "link-status", "vrr_capable", "vrr_enabled", "hdr_output_metadata",
    "content protection", "hdcp_content_type",
}


def _read_text(path: Path, default: str = "not exposed") -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return default


def _manufacturer_id(raw: bytes) -> str:
    code = int.from_bytes(raw[8:10], "big")
    letters = ((code >> 10) & 31, (code >> 5) & 31, code & 31)
    if any(value < 1 or value > 26 for value in letters):
        return "unknown"
    return "".join(chr(64 + value) for value in letters)


def _decode_chromaticity(raw: bytes) -> dict[str, list[float]]:
    low = raw[25:27]
    high = raw[27:35]
    values = {
        "red": (((high[0] << 2) | ((low[0] >> 6) & 3)) / 1024.0,
                ((high[1] << 2) | ((low[0] >> 4) & 3)) / 1024.0),
        "green": (((high[2] << 2) | ((low[0] >> 2) & 3)) / 1024.0,
                  ((high[3] << 2) | (low[0] & 3)) / 1024.0),
        "blue": (((high[4] << 2) | ((low[1] >> 6) & 3)) / 1024.0,
                 ((high[5] << 2) | ((low[1] >> 4) & 3)) / 1024.0),
        "white": (((high[6] << 2) | ((low[1] >> 2) & 3)) / 1024.0,
                  ((high[7] << 2) | (low[1] & 3)) / 1024.0),
    }
    return {name: [round(x, 5), round(y, 5)] for name, (x, y) in values.items()}


def _detailed_timing(raw: bytes) -> dict[str, int] | None:
    if len(raw) != 18:
        return None
    clock = int.from_bytes(raw[0:2], "little") * 10_000
    if not clock:
        return None
    width = raw[2] | ((raw[4] & 0xF0) << 4)
    hblank = raw[3] | ((raw[4] & 0x0F) << 8)
    height = raw[5] | ((raw[7] & 0xF0) << 4)
    vblank = raw[6] | ((raw[7] & 0x0F) << 8)
    if width <= 0 or height <= 0 or hblank <= 0 or vblank <= 0:
        return None
    return {"width": width, "height": height, "pixel_clock_hz": clock,
            "refresh_hz": round(clock / ((width + hblank) * (height + vblank)), 2)}


def parse_edid(raw: bytes) -> dict[str, Any]:
    """Decode monitor identity, physical size, chromaticity and preferred timing."""
    if len(raw) < 128 or len(raw) % 128:
        raise ValueError("EDID must contain one or more complete 128-byte blocks.")
    if raw[:8] != EDID_HEADER:
        raise ValueError("EDID header is invalid.")
    blocks = [raw[offset:offset + 128] for offset in range(0, len(raw), 128)]
    checksum_valid = all(sum(block) % 256 == 0 for block in blocks)
    name = ""
    serial_text = ""
    range_limits = None
    for offset in range(54, 126, 18):
        descriptor = raw[offset:offset + 18]
        if descriptor[:3] != b"\x00\x00\x00":
            continue
        tag = descriptor[3]
        value = descriptor[5:18].decode("ascii", errors="replace").replace("\n", "").replace("\r", "").strip(" \x00")
        if tag == 0xFC:
            name = value
        elif tag == 0xFF:
            serial_text = value
        elif tag == 0xFD:
            range_limits = {
                "minimum_vertical_hz": descriptor[5],
                "maximum_vertical_hz": descriptor[6],
                "minimum_horizontal_khz": descriptor[7],
                "maximum_horizontal_khz": descriptor[8],
                "maximum_pixel_clock_mhz": descriptor[9] * 10,
            }
    first_timing = _detailed_timing(raw[54:72])
    gamma_raw = raw[23]
    return {
        "valid": True,
        "manufacturer": _manufacturer_id(raw),
        "product_code": f"{int.from_bytes(raw[10:12], 'little'):04X}",
        "serial_number": int.from_bytes(raw[12:16], "little"),
        "serial_text": serial_text,
        "name": name or "not specified",
        "manufacture_week": raw[16],
        "manufacture_year": 1990 + raw[17],
        "version": f"{raw[18]}.{raw[19]}",
        "digital": bool(raw[20] & 0x80),
        "size_cm": [raw[21], raw[22]],
        "gamma": None if gamma_raw == 0xFF else round(1.0 + gamma_raw / 100.0, 2),
        "chromaticity": _decode_chromaticity(raw),
        "preferred_timing": first_timing,
        "range_limits": range_limits,
        "extension_count": raw[126],
        "block_count": len(blocks),
        "checksum_valid": checksum_valid,
    }


def collect_connector_inventory(drm_root: Path = DRM_ROOT) -> list[dict[str, Any]]:
    """Read kernel connector status, modes, and EDID from /sys/class/drm."""
    records: list[dict[str, Any]] = []
    try:
        entries = sorted(drm_root.iterdir())
    except OSError:
        return records
    for entry in entries:
        match = re.fullmatch(r"(card\d+)-(.+)", entry.name)
        if not match or not entry.is_dir():
            continue
        status = _read_text(entry / "status", "unknown")
        modes = [line.strip() for line in _read_text(entry / "modes", "").splitlines()
                 if re.fullmatch(r"\d{2,5}x\d{2,5}", line.strip())]
        edid_info = None
        try:
            edid_bytes = (entry / "edid").read_bytes()
            if edid_bytes:
                edid_info = parse_edid(edid_bytes)
        except (OSError, ValueError):
            pass
        records.append({
            "card": match.group(1),
            "connector": match.group(2),
            "status": status,
            "enabled": _read_text(entry / "enabled"),
            "modes": modes,
            "edid": edid_info,
        })
    return records


def parse_randr_properties(output_block: str) -> dict[str, dict[str, Any]]:
    """Parse XRandR connector properties using their relative indentation.

    Real xrandr output commonly indents property names by four spaces and
    nested supported/range metadata by another four. The actual depth can
    vary, so the first property line establishes the property indentation.
    """
    properties: dict[str, dict[str, Any]] = {}
    property_indent: int | None = None
    current_name: str | None = None

    for line in output_block.splitlines():
        stripped = line.lstrip(" ")
        if not stripped:
            continue
        indent = len(line) - len(stripped)

        if indent == 0:
            continue
        heading = re.match(r"^([A-Za-z][A-Za-z0-9 _-]*):\s*(.*?)\s*$", stripped)

        if property_indent is None:
            if not heading or heading.group(1).casefold() in {"supported", "range", "immutable"}:
                continue
            property_indent = indent
        if indent == property_indent and heading:
            current_name = heading.group(1).strip()
            read_only = current_name.casefold() in READ_ONLY_CONNECTOR_PROPERTIES
            properties[current_name] = {
                "current": heading.group(2).strip(),
                "supported": [],
                "immutable": read_only,
                "writable": not read_only,
            }
            continue

        if current_name is None or indent <= property_indent:
            continue
        value = stripped.strip()
        if value.casefold() == "immutable":
            properties[current_name]["immutable"] = True
            properties[current_name]["writable"] = False
        supported = re.match(r"^supported:\s*(.+)$", value, re.IGNORECASE)
        if supported:
            properties[current_name]["supported"] = [
                item.strip() for item in supported.group(1).split(",") if item.strip()
            ]
        range_match = re.match(
            r"^range:\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)$",
            value,
            re.IGNORECASE,
        )
        if range_match:
            properties[current_name]["minimum"] = int(range_match.group(1))
            properties[current_name]["maximum"] = int(range_match.group(2))

    for info in properties.values():
        info["writable"] = bool(info["writable"] and not info["immutable"])
    return properties


def is_safe_connector_property(name: str) -> bool:
    """Return true only for the explicit standard-property editing allowlist."""
    return name.strip().casefold() in SAFE_CONNECTOR_PROPERTIES


def safe_connector_controls(properties: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Return allowlisted mutable controls with their kernel-advertised choices/ranges."""
    result = []
    for name, info in properties.items():
        kind = SAFE_CONNECTOR_PROPERTIES.get(name.casefold())
        if not kind or not info.get("writable"):
            continue
        item = {"name": name, "kind": kind, "current": str(info.get("current", ""))}
        if kind == "enum":
            choices = info.get("supported")
            if not isinstance(choices, list) or not choices:
                continue
            item["supported"] = [str(value) for value in choices]
        else:
            minimum, maximum = info.get("minimum"), info.get("maximum")
            if not isinstance(minimum, int) or not isinstance(maximum, int) or maximum < minimum:
                continue
            item["minimum"], item["maximum"] = minimum, maximum
        result.append(item)
    return result


def _parse_colormgr_records(output: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for block in re.split(r"\n\s*\n", output.strip()):
        fields: dict[str, Any] = {}
        metadata: dict[str, str] = {}
        profiles: list[str] = []
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            key, value = key.strip(), value.strip()
            if key.lower() == "metadata":
                if "=" in value:
                    meta_key, meta_value = value.split("=", 1)
                    metadata[meta_key.strip()] = meta_value.strip()
            elif re.fullmatch(r"Profile\s+\d+", key, re.IGNORECASE):
                profiles.append(value)
            else:
                fields[key.lower().replace(" ", "_")] = value
        if fields:
            fields["metadata"] = metadata
            fields["profiles"] = profiles
            records.append(fields)
    return records


def parse_colormgr_devices(output: str) -> list[dict[str, Any]]:
    return _parse_colormgr_records(output)


def parse_colormgr_profiles(output: str) -> list[dict[str, Any]]:
    return _parse_colormgr_records(output)


def match_display_device(devices: list[dict[str, Any]], output: str) -> dict[str, Any] | None:
    """Match only a colord display with exact XRandR connector metadata."""
    for device in devices:
        if str(device.get("kind", "")).casefold() != "display":
            continue
        metadata = device.get("metadata")
        if isinstance(metadata, dict) and metadata.get("XRANDR_name") == output:
            return device
    return None


def validate_icc_file(path: Path) -> dict[str, Any]:
    """Validate a bounded ICC file by its required header signature."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("Select an existing regular ICC profile file.")
    size = path.stat().st_size
    if size < 128 or size > MAX_ICC_BYTES:
        raise ValueError("ICC profile must be between 128 bytes and 64 MiB.")
    with path.open("rb") as stream:
        header = stream.read(128)
    if len(header) < 128 or header[36:40] != b"acsp":
        raise ValueError("The selected file does not contain a valid ICC profile signature.")
    declared_size = int.from_bytes(header[0:4], "big")
    if declared_size < 128 or declared_size > size:
        raise ValueError("ICC profile header declares an invalid file size.")
    return {"valid": True, "size": size, "declared_size": declared_size,
            "version": f"{header[8] >> 4}.{header[8] & 15}"}


def build_profile_assignment_commands(device: str, profile: str) -> list[list[str]]:
    """Build exact colormgr argv after validating object paths/IDs."""
    valid = re.compile(r"^[A-Za-z0-9._:/-]{1,512}$")
    if not isinstance(device, str) or not valid.fullmatch(device):
        raise ValueError("Invalid colord display device ID.")
    if not isinstance(profile, str) or not valid.fullmatch(profile):
        raise ValueError("Invalid colord ICC profile ID.")
    return [
        ["colormgr", "device-add-profile", device, profile],
        ["colormgr", "device-make-profile-default", device, profile],
    ]
