#!/usr/bin/env python3
"""Read-only graphics memory inventory across DRM drivers.

The module reports only memory totals that the running kernel explicitly
exposes. It never writes driver memory controls or changes firmware settings.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

DRM_ROOT = Path("/sys/class/drm")
IOMEM_PATH = Path("/proc/iomem")

MEMORY_ATTRIBUTES = {
    "vram_total": "mem_info_vram_total",
    "vram_used": "mem_info_vram_used",
    "visible_vram_total": "mem_info_vis_vram_total",
    "visible_vram_used": "mem_info_vis_vram_used",
    "gtt_total": "mem_info_gtt_total",
    "gtt_used": "mem_info_gtt_used",
}


def _read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return default


def _read_bytes(path: Path) -> int | None:
    raw = _read_text(path)
    if not raw:
        return None
    try:
        value = int(raw, 0)
    except ValueError:
        try:
            value = int(raw, 10)
        except ValueError:
            return None
    return value if value >= 0 else None


def format_bytes(value: int | None) -> str:
    if value is None:
        return "Not exposed"
    if value < 0:
        raise ValueError("A memory size cannot be negative.")
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    amount = float(value)
    unit = units[0]
    for unit in units:
        if amount < 1024.0 or unit == units[-1]:
            break
        amount /= 1024.0
    return f"{amount:.2f} {unit}"


def parse_iomem_stolen_ranges(content: str) -> list[dict[str, Any]]:
    """Return only explicit Graphics Stolen Memory reservations from iomem."""
    records: list[dict[str, Any]] = []
    pattern = re.compile(r"^\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.+?)\s*$")
    for line in content.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        start, end = int(match.group(1), 16), int(match.group(2), 16)
        label = match.group(3).strip()
        if "graphics stolen memory" not in label.casefold() or end < start:
            continue
        records.append({
            "start": start,
            "end": end,
            "size_bytes": end - start + 1,
            "label": label,
        })
    return records


def describe_dedicated_segment_size(driver: str, firmware_stolen_bytes: int | None = None) -> dict[str, Any]:
    """Explain Intel DedicatedSegmentSize without implying it allocates VRAM."""
    return {
        "label": "Dedicated Segment Size (DedicatedSegmentSize)",
        "driver": driver or "unknown",
        "configured_mib": None,
        "firmware_stolen_bytes": firmware_stolen_bytes,
        "writable": False,
        "available": False,
        "explanation": (
            "DedicatedSegmentSize is a Windows Intel graphics-driver compatibility/reporting value; it does not allocate physical VRAM. "
            "Linux does not expose that Windows setting as a supported runtime control. Actual DVMT/stolen-memory reservation is chosen by system firmware during boot; "
            "FLASH reports it only when the kernel exposes an explicit Graphics Stolen Memory range. No fake memory-size slider is provided."
        ),
    }


def collect_gpu_memory(
    drm_root: Path = DRM_ROOT,
    iomem_path: Path = IOMEM_PATH,
) -> dict[str, Any]:
    """Collect kernel-exported GPU VRAM/GTT values and explicit stolen ranges."""
    try:
        iomem_text = Path(iomem_path).read_text(encoding="ascii", errors="replace")
    except OSError:
        iomem_text = ""
    stolen_ranges = parse_iomem_stolen_ranges(iomem_text)
    devices: list[dict[str, Any]] = []
    try:
        entries = sorted(Path(drm_root).iterdir())
    except OSError:
        entries = []
    for card in entries:
        if not re.fullmatch(r"card\d+", card.name):
            continue
        device = card / "device"
        if not device.exists():
            continue
        vendor = _read_text(device / "vendor", "unknown")
        device_id = _read_text(device / "device", "unknown")
        driver_path = device / "driver"
        try:
            driver = driver_path.resolve(strict=True).name if driver_path.exists() else "unbound"
        except OSError:
            driver = "unbound"
        memory: dict[str, int | None] = {
            key + "_bytes": _read_bytes(device / attribute)
            for key, attribute in MEMORY_ATTRIBUTES.items()
        }
        available = any(value is not None and value > 0 for value in memory.values())
        devices.append({
            "card": card.name,
            "vendor": vendor,
            "device_id": device_id,
            "driver": driver,
            "memory": memory,
            "memory_accounting_available": available,
            "stolen_memory_ranges": stolen_ranges if vendor.casefold() == "0x8086" else [],
            "dedicated_segment_size": describe_dedicated_segment_size(
                driver, sum(item["size_bytes"] for item in stolen_ranges) if vendor.casefold() == "0x8086" and stolen_ranges else None
            ) if vendor.casefold() == "0x8086" else None,
        })
    return {
        "devices": devices,
        "stolen_memory_ranges": stolen_ranges,
        "iomem_readable": bool(iomem_text),
    }