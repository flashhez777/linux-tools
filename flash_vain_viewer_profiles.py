#!/usr/bin/env python3
"""Read-only CPU, PCIe, audio and graphics-runtime profiles for FLASH VAIN Viewer.

The module uses documented procfs/sysfs attributes and narrowly allow-listed
diagnostic commands. It never writes hardware controls or opens raw device nodes.
"""
from __future__ import annotations

import csv
import html
import io
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Mapping


def read_value(path: str | Path, limit: int = 4096) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit].strip()
    except (OSError, PermissionError, UnicodeError):
        return ""


def _children(root: str | Path, limit: int = 512) -> list[Path]:
    try:
        return sorted(Path(root).iterdir(), key=lambda item: item.name)[:limit]
    except OSError:
        return []


def parse_cpu_features(text: str, limit: int = 512) -> dict[str, Any]:
    """Parse per-logical-CPU feature flags and reported instantaneous MHz."""
    records: list[dict[str, Any]] = []
    current: dict[str, str] = {}

    def finish() -> None:
        if not current or len(records) >= limit:
            return
        cpu_text = current.get("processor", str(len(records)))
        try:
            cpu_id = int(cpu_text, 10)
        except ValueError:
            cpu_id = len(records)
        feature_text = current.get("flags") or current.get("features") or current.get("Features") or ""
        features = sorted(set(feature_text.split()))
        records.append({
            "cpu": cpu_id,
            "model_name": current.get("model name") or current.get("Hardware") or "Not exposed",
            "vendor": current.get("vendor_id") or current.get("CPU implementer") or "Not exposed",
            "family": current.get("cpu family", "Not exposed"),
            "model": current.get("model", "Not exposed"),
            "stepping": current.get("stepping", "Not exposed"),
            "microcode": current.get("microcode", "Not exposed"),
            "current_mhz": current.get("cpu MHz") or current.get("BogoMIPS") or "Not exposed",
            "feature_count": len(features),
            "features": features,
        })

    for line in text.splitlines():
        if not line.strip():
            finish()
            current = {}
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            current[key.strip()] = value.strip()
    finish()

    feature_sets = [set(row["features"]) for row in records]
    union = set().union(*feature_sets) if feature_sets else set()
    common = set.intersection(*feature_sets) if feature_sets else set()
    heterogeneous = {
        feature: [row["cpu"] for row in records if feature in row["features"]]
        for feature in sorted(union - common)
    }
    # Keep the feature matrix bounded even on very large systems.
    if len(heterogeneous) > 256:
        heterogeneous = dict(list(heterogeneous.items())[:256])
    return {
        "logical_cpu_count": len(records),
        "per_cpu": records,
        "common_features": sorted(common),
        "union_features": sorted(union),
        "heterogeneous_features": heterogeneous,
        "read_only": True,
    }


PCI_ATTRIBUTES = (
    "vendor", "device", "subsystem_vendor", "subsystem_device", "class",
    "revision", "current_link_speed", "current_link_width",
    "max_link_speed", "max_link_width", "numa_node", "local_cpulist",
    "power_state", "runtime_status",
)


def collect_pci_devices(root: str | Path = "/sys/bus/pci/devices",
                        limit: int = 512) -> list[dict[str, str]]:
    """Read PCI identity and negotiated link data from sysfs, never config space."""
    rows: list[dict[str, str]] = []
    for path in _children(root, max(0, min(limit, 1024))):
        if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", path.name):
            continue
        row = {"bdf": path.name}
        for name in PCI_ATTRIBUTES:
            value = read_value(path / name, 512)
            if value and value not in {"-1", "unknown"}:
                row[name] = value
        try:
            driver_link = path / "driver"
            row["driver"] = driver_link.resolve(strict=True).name if driver_link.exists() else "unbound"
        except OSError:
            row["driver"] = "unavailable"
        if len(row) > 1:
            rows.append(row)
    return rows


def parse_alsa_cards(text: str) -> list[dict[str, str]]:
    """Parse /proc/asound/cards while omitting addresses and serial identifiers."""
    result: list[dict[str, str]] = []
    pattern = re.compile(r"^\s*(\d+)\s+\[([^\]]+)\]\s*:\s*(\S+)\s+-\s*(.*)$")
    for line in text.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        result.append({
            "index": match.group(1),
            "id": match.group(2).strip(),
            "driver": match.group(3).strip(),
            "name": match.group(4).strip()[:256],
        })
    return result[:128]


def parse_alsa_pcm(text: str) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for line in text.splitlines()[:256]:
        parts = [part.strip() for part in line.split(":")]
        if len(parts) < 2 or not re.match(r"^\d{2}-\d{2}$", parts[0]):
            continue
        result.append({
            "device": parts[0],
            "name": parts[1][:256],
            "capabilities": " | ".join(parts[2:])[:512],
        })
    return result


def collect_audio_inventory(proc_root: str | Path = "/proc/asound") -> dict[str, Any]:
    root = Path(proc_root)
    cards = parse_alsa_cards(read_value(root / "cards", 32_000))
    pcm = parse_alsa_pcm(read_value(root / "pcm", 32_000))
    return {
        "cards": cards,
        "pcm_devices": pcm,
        "card_count": len(cards),
        "pcm_count": len(pcm),
        "available": bool(cards or pcm),
        "read_only": True,
    }


def _clean_diagnostic_output(value: str, max_chars: int = 12_000) -> str:
    """Strip ANSI escapes and obvious unique identifiers from utility output."""
    value = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
    kept: list[str] = []
    sensitive = re.compile(
        r"\b(uuid|serial(?:\s+number)?|mac\s+address|ip\s+address|"
        r"deviceuuid|driveruuid|pipelinecacheuuid)\b",
        re.IGNORECASE,
    )
    for line in value.splitlines():
        if sensitive.search(line):
            continue
        kept.append(line[:1000])
        if len(kept) >= 160:
            break
    return "\n".join(kept)[:max_chars]


def _run_allowlisted(argv: list[str], timeout: float = 10.0) -> tuple[str, str]:
    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env={
                "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "LANG": "C",
                "LC_ALL": "C",
            },
        )
        output = completed.stdout[:250_000]
        if completed.returncode:
            return output, completed.stderr.strip()[:2000] or f"exit status {completed.returncode}"
        return output, ""
    except FileNotFoundError:
        return "", f"{argv[0]} is not installed"
    except subprocess.TimeoutExpired:
        return "", f"{argv[0]} timed out"
    except OSError as exc:
        return "", str(exc)


def collect_graphics_api_info(
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Collect bounded GL/Vulkan/OpenCL implementation summaries if installed."""
    find_tool = which or shutil.which
    run = runner or _run_allowlisted
    probes = {
        "glxinfo": ["-B"],
        "vulkaninfo": ["--summary"],
        "clinfo": ["--list"],
    }
    result: dict[str, dict[str, Any]] = {}
    for name, arguments in probes.items():
        binary = find_tool(name)
        if not binary:
            result[name] = {"available": False, "error": f"{name} is not installed", "summary": ""}
            continue
        try:
            output, error = run([binary, *arguments], timeout=10)
        except TypeError:
            output, error = run([binary, *arguments])
        result[name] = {
            "available": True,
            "path": str(binary),
            "summary": _clean_diagnostic_output(output),
            "error": error[:2000] if error else "",
        }
    return result


OPTIONAL_TOOLS = (
    ("hwinfo", "Detailed hardware inventory utility"),
    ("inxi", "System summary and hardware report"),
    ("cpuid", "CPU identification and CPUID leaf decoder"),
    ("lshw", "Hardware tree inventory"),
    ("dmidecode", "SMBIOS and firmware inventory"),
    ("sensors", "lm-sensors hardware monitoring"),
    ("nvidia-smi", "NVIDIA driver telemetry"),
    ("glxinfo", "OpenGL implementation and renderer details"),
    ("vulkaninfo", "Vulkan devices and capabilities"),
    ("clinfo", "OpenCL platforms and devices"),
    ("smartctl", "Storage SMART health telemetry"),
    ("nvme", "NVMe controller and health utility"),
    ("xrandr", "X11 display modes and outputs"),
    ("edid-decode", "Display EDID decoder"),
    ("sysbench", "Optional repeatable CPU/memory benchmark"),
    ("stress-ng", "Optional controlled stress workload"),
)


def collect_optional_tools(
    which: Callable[[str], str | None] | None = None,
) -> list[dict[str, Any]]:
    find_tool = which or shutil.which
    rows = []
    for name, description in OPTIONAL_TOOLS:
        path = find_tool(name)
        rows.append({
            "name": name,
            "description": description,
            "available": bool(path),
            "path": str(path) if path else "",
        })
    return rows


def flatten_snapshot(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    """Flatten a nested snapshot for spreadsheet export without changing it."""
    rows: list[tuple[str, str]] = []
    sensitive = re.compile(
        r"^(?:serial(?:_number)?|uuid|mac(?:_address)?|ip(?:_address)?|asset_tag)$",
        re.IGNORECASE,
    )

    def walk(item: Any, path: str) -> None:
        if sensitive.fullmatch(path.rsplit(".", 1)[-1].split("[", 1)[0]):
            rows.append((path, "[redacted]"))
            return
        if isinstance(item, Mapping):
            if not item:
                rows.append((path or "root", "{}"))
                return
            for key in sorted(item, key=lambda member: str(member)):
                child = f"{path}.{key}" if path else str(key)
                walk(item[key], child)
            return
        if isinstance(item, (list, tuple)):
            if not item:
                rows.append((path or "root", "[]"))
                return
            for index, child_value in enumerate(item):
                walk(child_value, f"{path}[{index}]")
            return
        if item is None:
            output = "Not exposed"
        elif isinstance(item, (str, int, float, bool)):
            output = str(item)
        else:
            output = str(item)
        rows.append((path or "root", output[:20_000]))
        if len(rows) >= 100_000:
            return

    walk(value, prefix)
    return rows[:100_000]


def serialize_snapshot_csv(snapshot: Mapping[str, Any]) -> str:
    """Serialize a nested hardware snapshot as a stable two-column CSV."""
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(("field", "value"))
    for field, value in flatten_snapshot(snapshot):
        writer.writerow((field, value))
    return stream.getvalue()


def serialize_snapshot_html(
    snapshot: Mapping[str, Any],
    title: str = "FLASH VAIN Viewer hardware report",
) -> str:
    """Build a standalone HTML table; all snapshot content is HTML escaped."""
    rows = []
    for field, value in flatten_snapshot(snapshot):
        rows.append(
            "<tr><th>" + html.escape(field) + "</th><td>" + html.escape(value) + "</td></tr>"
        )
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>" + html.escape(title) + "</title>"
        "<style>body{font:14px system-ui,sans-serif;background:#0b0f13;color:#e7edf2;"
        "margin:2rem}h1{font-size:1.4rem}table{border-collapse:collapse;width:100%;}"
        "th,td{border:1px solid #26333d;padding:.45rem .65rem;text-align:left;vertical-align:top;}"
        "th{width:30%;color:#56d8cc}tr:nth-child(even){background:#10161c}"
        "td{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body>"
        "<h1>" + html.escape(title) + "</h1><p>Read-only hardware inventory snapshot.</p>"
        "<table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table></body></html>"
    )


def collect_hardware_profiles(
    roots: Mapping[str, str | Path] | None = None,
    which: Callable[[str], str | None] | None = None,
    runner: Callable[..., tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Aggregate CPU feature, PCIe, audio and graphics runtime profiles."""
    roots = roots or {}
    return {
        "cpu_features": parse_cpu_features(
            read_value(roots.get("cpuinfo", "/proc/cpuinfo"), 500_000)
        ),
        "pci_devices": collect_pci_devices(roots.get("pci", "/sys/bus/pci/devices")),
        "audio": collect_audio_inventory(roots.get("asound", "/proc/asound")),
        "graphics_apis": collect_graphics_api_info(which=which, runner=runner),
        "optional_tools": collect_optional_tools(which=which),
        "read_only": True,
    }
