#!/usr/bin/env python3
"""Portable, read-only parsing helpers for FLASH VAIN Viewer."""

from __future__ import annotations

import re
from typing import Any


SENSITIVE_DMI_KEYS = {
    "serial number",
    "asset tag",
    "uuid",
    "chassis serial number",
}


def identify_cpu_platform(cpu_info: dict[str, Any]) -> dict[str, str]:
    """Identify only Intel platform IDs present in public Linux CPU-model tables.

    Core counts, SMT state, LP-E availability and CPU placement are deliberately
    obtained from live kernel topology, not inferred from a marketing name.
    """
    vendor_id = str(cpu_info.get("vendor_id", ""))
    family_text = str(cpu_info.get("family", ""))
    model_text = str(cpu_info.get("model", ""))
    if vendor_id != "GenuineIntel":
        return {
            "platform": "Not identified",
            "p_core_design": "Not exposed",
            "e_core_design": "Not exposed",
            "topology_source": "live Linux kernel sysfs",
        }
    try:
        family = int(family_text, 0)
        model = int(model_text, 0)
    except ValueError:
        return {
            "platform": "Not identified",
            "p_core_design": "Not exposed",
            "e_core_design": "Not exposed",
            "topology_source": "live Linux kernel sysfs",
        }

    known = {
        (18, 0x01): "Nova Lake-S",
        (18, 0x03): "Nova Lake-L",
    }
    platform = known.get((family, model), "Not identified")
    if platform.startswith("Nova Lake"):
        return {
            "platform": platform,
            "p_core_design": "Coyote Cove",
            "e_core_design": "Arctic Wolf",
            "topology_source": "live Linux kernel sysfs; core counts and LP-E groups are not hard-coded",
        }
    return {
        "platform": platform,
        "p_core_design": "Not exposed",
        "e_core_design": "Not exposed",
        "topology_source": "live Linux kernel sysfs",
    }


def parse_cpuinfo(text: str) -> dict[str, Any]:
    """Parse the first /proc/cpuinfo processor record without assuming Intel."""
    record: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            if record:
                break
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            record[key.strip().lower()] = value.strip()

    vendor = record.get("vendor_id") or record.get("vendor") or "Unknown"
    if vendor == "GenuineIntel":
        vendor_name = "Intel"
    elif vendor == "AuthenticAMD":
        vendor_name = "AMD"
    else:
        vendor_name = vendor

    return {
        "vendor": vendor_name,
        "vendor_id": vendor,
        "model_name": record.get("model name") or record.get("hardware") or "Not exposed",
        "family": record.get("cpu family", "Not exposed"),
        "model": record.get("model", "Not exposed"),
        "stepping": record.get("stepping", "Not exposed"),
        "microcode": record.get("microcode", "Not exposed"),
        "architecture": record.get("isa", "Not exposed"),
    }


def redact_sensitive_dmi(text: str) -> str:
    """Remove firmware-provided serial identifiers before the UI/export sees them."""
    lines: list[str] = []
    for line in text.splitlines():
        key = line.split(":", 1)[0].strip().lower() if ":" in line else ""
        if key in SENSITIVE_DMI_KEYS or key.endswith(" serial number"):
            lines.append(line.split(":", 1)[0] + ": [redacted]")
        else:
            lines.append(line)
    return "\n".join(lines)


def parse_dmi_sections(text: str) -> list[dict[str, Any]]:
    """Parse dmidecode's human-readable records into simple dictionaries."""
    safe_text = redact_sensitive_dmi(text)
    records: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in safe_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("Handle "):
            if current:
                records.append(current)
            match = re.search(r"DMI type\s+(\d+)", line)
            current = {
                "header": line,
                "type_id": int(match.group(1)) if match else -1,
                "title": "",
                "fields": {},
            }
            continue

        if current is None:
            continue

        if ":" not in line and not current["title"]:
            current["title"] = line
            continue

        if ":" in line:
            key, value = line.split(":", 1)
            current["fields"][key.strip()] = value.strip()

    if current:
        records.append(current)
    return records


def extract_dimm_records(dmi_text: str) -> list[dict[str, str]]:
    """Extract SMBIOS Type 17 DIMMs; keep unknown values explicit."""
    result: list[dict[str, str]] = []
    for record in parse_dmi_sections(dmi_text):
        if record.get("type_id") != 17:
            continue
        fields = record.get("fields", {})

        def get(*names: str) -> str:
            for name in names:
                value = str(fields.get(name, "")).strip()
                if value and value.lower() not in {
                    "unknown", "not specified", "not applicable", "none",
                }:
                    return value
            return "Not exposed"

        size = get("Size")
        if size.lower() == "no module installed":
            continue

        result.append({
            "locator": get("Locator"),
            "bank_locator": get("Bank Locator"),
            "size": size,
            "type": get("Type"),
            "speed": get("Speed"),
            "configured_speed": get("Configured Memory Speed", "Configured Clock Speed"),
            "manufacturer": get("Manufacturer"),
            "part_number": get("Part Number"),
            "rank": get("Rank"),
            "configured_voltage": get("Configured Voltage"),
            "minimum_voltage": get("Minimum Voltage"),
            "maximum_voltage": get("Maximum Voltage"),
            "form_factor": get("Form Factor"),
            "technology": get("Memory Technology"),
        })
    return result



def redact_cpuinfo(text: str) -> str:
    """Redact platform-specific CPU serial identifiers from exported reports."""
    lines: list[str] = []
    for line in text.splitlines():
        key = line.split(":", 1)[0].strip().lower() if ":" in line else ""
        if key in {"serial", "serial number", "cpu serial", "processor serial"}:
            lines.append(line.split(":", 1)[0] + ": [redacted]")
        else:
            lines.append(line)
    return "\n".join(lines)


def redact_kernel_cmdline(text: str) -> str:
    """Remove volume identifiers and disk-encryption identifiers from boot arguments."""
    import re
    return re.sub(
        r"(?i)\b(root|uuid|partuuid|cryptdevice|rd\.luks\.uuid)=\S+",
        lambda match: match.group(1) + "=[redacted]",
        text,
    )

def parse_meminfo(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip()
    return values


def parse_key_value_lines(text: str) -> dict[str, str]:
    """Parse the simple KEY: value format used by lscpu."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    return values


def format_bytes(value: int | None) -> str:
    if value is None:
        return "Not exposed"
    if value < 0:
        raise ValueError("byte count cannot be negative")
    units = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    amount = float(value)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            return f"{amount:.2f} {unit}"
        amount /= 1024
    return f"{amount:.2f} PiB"


def infer_memory_generation(dimm_records: list[dict[str, str]], spd_text: str = "") -> str:
    """Return a generation only when firmware/SPD explicitly identifies it."""
    candidates = [item.get("type", "") for item in dimm_records]
    candidates.append(spd_text)
    joined = " ".join(candidates).upper()
    for generation in ("DDR5", "DDR4", "DDR3", "DDR2", "DDR"):
        if generation in joined:
            return generation
    return "Not exposed"
