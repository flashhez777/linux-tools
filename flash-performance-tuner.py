#!/usr/bin/env python3
# FLASH_PERFORMANCE_TUNER_ENGINE_V1
"""FLASH maximum-performance CPU and adaptive system tuner for Kali Linux / Debian.

Requests the strongest exposed CPU governor/EPP policy without selecting
powersave or power-saving profiles. It never writes voltage, firmware power
limits, GPU clocks, or GPU memory allocation.
"""
from __future__ import annotations

import argparse
import json
import importlib.util
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

VERSION = "1.7.0"
INSTALL_ID = "FLASH_PERFORMANCE_TUNER_V1"
BASE = Path("/var/lib/flash-performance-tuner")
STATE_FILE = BASE / "original-state.json"
MANAGER_TAKEOVER_FILE = BASE / "manager-takeover.json"
RUN_DIR = Path("/run/flash-performance-tuner")
LIMITS_FILE = RUN_DIR / "limits.env"
CPU_ROOT = Path("/sys/devices/system/cpu")
CPU_TYPES_ROOT = CPU_ROOT / "types"
SYS_CPUFREQ_ROOT = CPU_ROOT / "cpufreq"
INTEL_PSTATE_ROOT = CPU_ROOT / "intel_pstate"
SYSCTL_SWAPPINESS = Path("/proc/sys/vm/swappiness")
HARDWARE_SCHEDULER_BIN = Path("/usr/local/bin/flash-hardware-scheduler")
CPU_ENGINE_BIN = Path("/usr/local/bin/flash-cpu-engine")
PROCESS_DIRECTOR_BIN = Path("/usr/local/bin/flash-process-director")
LINUX_RUNTIME_BIN = Path("/usr/local/bin/flash-linux-runtime.py")
STARTUP_MANAGER_BIN = Path("/usr/local/bin/flash-startup-manager")
CACHYOS_SCHEDULER_BIN = Path("/usr/local/bin/flash-cachyos-scheduler")
PROC_ROOT = Path("/proc")
PROC_IRQ_ROOT = Path("/proc/irq")
INTERRUPTS_FILE = Path("/proc/interrupts")
CGROUP_ROOT = Path("/sys/fs/cgroup")
PROC_CGROUP_FILE = Path("/proc/self/cgroup")
SYS_IRQ_ROOT = Path("/sys/kernel/irq")
DESKTOP_PROCESSES = {"dwm", "picom"}
POWER_MANAGER_SERVICES = (
    "tlp.service",
    "power-profiles-daemon.service",
    "auto-cpufreq.service",
    "tuned.service",
    "tuned-ppd.service",
    "intel-lpmd.service",
    "laptop-mode.service",
    "system76-power.service",
)
DESKTOP_THREAD_NICE = -5
STOP = False


def log(message: str) -> None:
    print(f"[FLASH][PERFORMANCE] {message}", flush=True)


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return default


def write_text(path: Path, value: str) -> bool:
    try:
        path.write_text(str(value) + "\n", encoding="utf-8")
        return True
    except OSError:
        return False


def parse_cpu_list(value: str) -> int:
    """Count Linux CPU-list entries such as '0-3,6,8-9'."""
    total = 0
    for part in value.strip().split(","):
        if not part:
            continue
        if "-" in part:
            left, right = part.split("-", 1)
            start, end = int(left), int(right)
            if end < start:
                raise ValueError("CPU range end is before start")
            total += end - start + 1
        else:
            int(part)
            total += 1
    return total




def parse_cpu_set(value: str) -> list[int]:
    """Parse Linux CPU-list syntax into a sorted, unique list of logical CPUs."""
    cpus: set[int] = set()
    for part in value.strip().split(","):
        if not part:
            continue
        if "-" in part:
            fields = part.split("-", 1)
            if len(fields) != 2 or not all(item.isdigit() for item in fields):
                raise ValueError(f"Invalid CPU range: {part}")
            start, end = map(int, fields)
            if end < start:
                raise ValueError("CPU range end is before start")
            cpus.update(range(start, end + 1))
        elif part.isdigit():
            cpus.add(int(part))
        else:
            raise ValueError(f"Invalid CPU id: {part}")
    return sorted(cpus)


def parse_cpu_capabilities(cpuinfo: str) -> dict[str, Any]:
    """Parse kernel-exported CPU ISA capabilities without executing CPU instructions."""
    def field(name: str) -> str:
        match = re.search(
            rf"(?mi)^\s*{re.escape(name)}\s*:\s*(.+?)\s*$", cpuinfo
        )
        return match.group(1).strip() if match else ""

    feature_match = re.search(
        r"(?mi)^\s*(?:flags|features)\s*:\s*(.+?)\s*$", cpuinfo
    )
    flags = set(feature_match.group(1).lower().split()) if feature_match else set()
    known_features = {
        "aes", "sha_ni", "vaes", "sse4_2", "avx", "avx2", "avx_vnni",
        "avx512f", "avx512_vnni", "avx512_bf16", "amx_tile", "amx_int8",
        "amx_bf16", "asimd", "neon", "sve", "sve2", "sme", "sme2",
    }
    features = sorted(flags & known_features)
    if "sme2" in flags:
        vector_tier = "sme2"
    elif "avx512f" in flags:
        vector_tier = "avx512"
    elif "sve2" in flags:
        vector_tier = "sve2"
    elif "avx2" in flags:
        vector_tier = "avx2"
    elif "sve" in flags:
        vector_tier = "sve"
    elif "avx" in flags:
        vector_tier = "avx"
    elif "asimd" in flags or "neon" in flags:
        vector_tier = "neon"
    elif "sse4_2" in flags:
        vector_tier = "sse4.2"
    else:
        vector_tier = "scalar"

    if "amx_tile" in flags:
        matrix_engine = "amx"
    elif "sme2" in flags:
        matrix_engine = "sme2"
    elif "sme" in flags:
        matrix_engine = "sme"
    else:
        matrix_engine = "none"

    return {
        "vendor": field("vendor_id") or field("CPU implementer") or "unknown",
        "model": field("model name") or field("Model") or field("Hardware") or "unknown",
        "microcode": field("microcode") or "unknown",
        "vector_tier": vector_tier,
        "matrix_engine": matrix_engine,
        "instruction_features": features,
        "kernel_reported_features": bool(feature_match),
    }


def detect_cpu_capabilities(cpuinfo_path: Path | None = None) -> dict[str, Any]:
    """Read CPU instruction capabilities from procfs; never infer unsupported ISAs."""
    path = cpuinfo_path or (PROC_ROOT / "cpuinfo")
    return parse_cpu_capabilities(read_text(path))


def parse_cache_size_bytes(value: str) -> int:
    """Parse sysfs cache sizes such as 32K, 2M, or 1G."""
    match = re.fullmatch(r"\s*(\d+)\s*([KMG]?)\s*", value.upper())
    if not match:
        return 0
    multiplier = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[match.group(2)]
    return int(match.group(1)) * multiplier


def discover_cpu_cache_topology(
    cpu_root: Path | None = None,
) -> dict[str, Any]:
    """Discover unique CPU cache domains and sizes from Linux sysfs."""
    root = cpu_root or CPU_ROOT
    records: dict[tuple[int, str, tuple[int, ...]], dict[str, Any]] = {}
    try:
        cpu_paths = sorted(
            (path for path in root.glob("cpu[0-9]*") if path.is_dir()),
            key=lambda path: int(path.name[3:]) if path.name[3:].isdigit() else -1,
        )
    except OSError:
        cpu_paths = []

    for cpu_path in cpu_paths:
        try:
            cache_paths = sorted((cpu_path / "cache").glob("index*"))
        except OSError:
            cache_paths = []
        for cache_path in cache_paths:
            level_text = read_text(cache_path / "level")
            size_text = read_text(cache_path / "size")
            cache_type = read_text(cache_path / "type").lower()
            shared_text = read_text(cache_path / "shared_cpu_list")
            if not level_text.isdigit() or not cache_type or not size_text:
                continue
            try:
                shared_cpus = tuple(parse_cpu_set(shared_text)) if shared_text else (
                    int(cpu_path.name[3:]),
                )
            except (ValueError, IndexError):
                shared_cpus = (int(cpu_path.name[3:]),)
            level = int(level_text)
            size_bytes = parse_cache_size_bytes(size_text)
            if size_bytes <= 0:
                continue
            key = (level, cache_type, shared_cpus)
            record = {
                "level": level,
                "type": cache_type,
                "size_bytes": size_bytes,
                "shared_cpus": format_cpu_set(list(shared_cpus)),
            }
            if key not in records or size_bytes > records[key]["size_bytes"]:
                records[key] = record

    levels = sorted(
        records.values(),
        key=lambda item: (item["level"], item["type"], item["shared_cpus"]),
    )
    last_level = max(
        (item["size_bytes"] for item in levels if item["level"] >= 3),
        default=0,
    )
    return {
        "cache_domains": levels,
        "last_level_cache_bytes": last_level,
        "last_level_cache_kib": last_level // 1024,
    }


def format_cpu_set(cpus: list[int] | set[int]) -> str:
    """Format CPU ids as the kernel's compact cpulist syntax."""
    values = sorted(set(int(cpu) for cpu in cpus))
    if not values:
        return ""
    ranges: list[str] = []
    start = previous = values[0]
    for cpu in values[1:]:
        if cpu == previous + 1:
            previous = cpu
            continue
        ranges.append(str(start) if start == previous else f"{start}-{previous}")
        start = previous = cpu
    ranges.append(str(start) if start == previous else f"{start}-{previous}")
    return ",".join(ranges)


def discover_cpu_topology(
    cpu_root: Path | None = None,
    cpu_types_root: Path | None = None,
) -> dict[str, Any]:
    """Discover CPU tiers from kernel capacity, core-type, or Intel CPU-type sysfs."""
    root = cpu_root or CPU_ROOT
    types_root = cpu_types_root or CPU_TYPES_ROOT
    online_text = read_text(root / "online")
    try:
        online = parse_cpu_set(online_text) if online_text else []
    except ValueError:
        online = []
    if not online:
        online = sorted(
            int(path.name[3:]) for path in root.glob("cpu[0-9]*")
            if path.name[3:].isdigit()
        )
    online_set = set(online)
    capacities: dict[int, int] = {}
    core_types: dict[int, str] = {}
    sibling_groups: dict[int, tuple[int, ...]] = {}
    for cpu in online:
        cpu_path = root / f"cpu{cpu}"
        raw_capacity = read_text(cpu_path / "cpu_capacity")
        if raw_capacity.isdigit():
            capacities[cpu] = int(raw_capacity)
        raw_type = read_text(cpu_path / "topology/core_type").lower()
        if raw_type in ("performance", "efficiency", "low-power-efficiency", "low_power_efficiency"):
            core_types[cpu] = raw_type.replace("_", "-")
        sibling_path = cpu_path / "topology/thread_siblings_list"
        if not sibling_path.exists():
            sibling_path = cpu_path / "topology/core_cpus_list"
        try:
            siblings = parse_cpu_set(read_text(sibling_path)) if sibling_path.exists() else [cpu]
        except ValueError:
            siblings = [cpu]
        filtered = tuple(sorted(set(siblings) & online_set))
        sibling_groups[cpu] = filtered or (cpu,)

    performance: list[int] = []
    efficiency: list[int] = []
    low_power_efficiency: list[int] = []
    source = "unknown"
    exported_type_groups: dict[str, list[int]] = {}
    try:
        type_dirs = sorted(path for path in types_root.iterdir() if path.is_dir())
    except OSError:
        type_dirs = []
    for type_dir in type_dirs:
        cpulist_path = type_dir / "cpulist"
        if not cpulist_path.is_file():
            continue
        try:
            cpus = sorted(set(parse_cpu_set(read_text(cpulist_path))) & online_set)
        except ValueError:
            continue
        if cpus:
            exported_type_groups[type_dir.name.lower()] = cpus
    if len(set(capacities.values())) >= 2:
        levels = sorted(set(capacities.values()), reverse=True)
        highest, lowest = levels[0], levels[-1]
        performance = sorted(cpu for cpu, value in capacities.items() if value == highest)
        if len(levels) == 2:
            efficiency = sorted(cpu for cpu, value in capacities.items() if value == lowest)
            architecture = "hybrid"
        else:
            middle_levels = set(levels[1:-1])
            efficiency = sorted(cpu for cpu, value in capacities.items() if value in middle_levels)
            low_power_efficiency = sorted(cpu for cpu, value in capacities.items() if value == lowest)
            architecture = "three-tier-hybrid"
        source = "kernel-cpu-capacity"
    elif len(set(core_types.values())) >= 2:
        performance = sorted(cpu for cpu, value in core_types.items() if value == "performance")
        efficiency = sorted(cpu for cpu, value in core_types.items() if value == "efficiency")
        low_power_efficiency = sorted(
            cpu for cpu, value in core_types.items() if value == "low-power-efficiency"
        )
        architecture = "three-tier-hybrid" if low_power_efficiency else "hybrid"
        source = "kernel-core-type"
    elif any(name.startswith("intel_core") for name in exported_type_groups) and any(
        name.startswith("intel_atom") for name in exported_type_groups
    ):
        performance = sorted({
            cpu for name, cpus in exported_type_groups.items()
            if name.startswith("intel_core") for cpu in cpus
        })
        low_power_efficiency = sorted({
            cpu for name, cpus in exported_type_groups.items()
            if name.startswith("intel_atom") and any(
                marker in name for marker in ("lpe", "low_power", "low-power", "lowpower")
            ) for cpu in cpus
        })
        efficiency = sorted({
            cpu for name, cpus in exported_type_groups.items()
            if name.startswith("intel_atom") and not any(
                marker in name for marker in ("lpe", "low_power", "low-power", "lowpower")
            ) for cpu in cpus
        })
        architecture = "three-tier-hybrid" if low_power_efficiency else "hybrid"
        source = "kernel-intel-cpu-types"
    else:
        performance = list(online)
        architecture = "homogeneous"

    if not performance:
        performance = list(online)
        efficiency = []
        low_power_efficiency = []
        architecture = "homogeneous"
    if not efficiency and not low_power_efficiency:
        architecture = "homogeneous"

    unique_siblings = sorted(set(sibling_groups.values()))
    primary_cpus = sorted(group[0] for group in unique_siblings if group)
    smt_enabled = any(len(group) > 1 for group in unique_siblings)
    return {
        "architecture": architecture,
        "source": source,
        "online_cpus": online,
        "logical_cpu_count": len(online),
        "physical_core_count": len(unique_siblings),
        "smt_enabled": smt_enabled,
        "primary_cpus": primary_cpus,
        "performance_cpus": performance,
        "efficiency_cpus": efficiency,
        "low_power_efficiency_cpus": low_power_efficiency,
        "type_groups": exported_type_groups,
        "capacity": {str(cpu): capacities[cpu] for cpu in sorted(capacities)},
    }


def discover_numa_topology(
    numa_root: Path | None = None,
    cpu_root: Path | None = None,
) -> dict[str, Any]:
    """Read NUMA node CPU, memory and distance topology from kernel sysfs."""
    root = numa_root or Path("/sys/devices/system/node")
    cpus_root = cpu_root or CPU_ROOT
    online_text = read_text(cpus_root / "online")
    try:
        online = set(parse_cpu_set(online_text)) if online_text else set()
    except ValueError:
        online = set()
    nodes: list[dict[str, Any]] = []
    node_paths = sorted(
        (path for path in root.glob("node[0-9]*") if path.is_dir()),
        key=lambda path: int(path.name[4:]) if path.name[4:].isdigit() else -1,
    )
    for node_path in node_paths:
        suffix = node_path.name[4:]
        if not suffix.isdigit():
            continue
        node_id = int(suffix)
        raw_cpus = read_text(node_path / "cpulist")
        try:
            node_cpus = parse_cpu_set(raw_cpus) if raw_cpus else []
        except ValueError:
            node_cpus = []
        if online:
            node_cpus = sorted(set(node_cpus) & online)
        if not node_cpus:
            continue
        memory_total_kib = 0
        match = re.search(
            rf"(?mi)^\s*Node\s+{node_id}\s+MemTotal:\s*(\d+)\s+kB\s*$",
            read_text(node_path / "meminfo"),
        )
        if match:
            memory_total_kib = int(match.group(1))
        raw_distances = read_text(node_path / "distance")
        try:
            distances = [int(value) for value in raw_distances.split()] if raw_distances else []
        except ValueError:
            distances = []
        nodes.append({
            "id": node_id,
            "cpus": node_cpus,
            "cpu_list": format_cpu_set(node_cpus),
            "cpu_count": len(node_cpus),
            "memory_total_kib": memory_total_kib,
            "distances": distances,
        })
    return {
        "available": bool(nodes),
        "node_count": len(nodes),
        "nodes": nodes,
        "source": "sysfs" if nodes else "not-exposed",
    }


def select_cpu_profile_cpu_set(topology: dict[str, Any], profile: str) -> set[int]:
    """Select a process-local CPU mask without changing system-wide scheduler policy."""
    online = set(topology.get("online_cpus", []))
    if not online:
        return set()
    performance = set(topology.get("performance_cpus", [])) & online
    efficiency = set(topology.get("efficiency_cpus", [])) & online
    low_power = set(topology.get("low_power_efficiency_cpus", [])) & online
    primary = set(topology.get("primary_cpus", [])) & online
    if profile in ("throughput", "balanced"):
        selected = online
    elif profile == "performance":
        selected = performance or online
    elif profile == "background":
        selected = efficiency | low_power
        if not selected:
            selected = online
    elif profile == "responsive":
        selected = (performance or online) & (primary or online)
        if not selected:
            selected = performance or online
    elif profile == "efficiency":
        selected = efficiency | low_power
        if not selected:
            selected = online
    else:
        raise ValueError(f"Unknown CPU profile: {profile}")
    return selected


def build_thread_director_environment(
    topology: dict[str, Any], jobs: int,
    cpu_capabilities: dict[str, Any] | None = None,
    cache_topology: dict[str, Any] | None = None,
    numa_topology: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Build hybrid-core, cache, ISA, NUMA and concurrency workload hints."""
    capabilities = cpu_capabilities or detect_cpu_capabilities()
    caches = cache_topology or discover_cpu_cache_topology()
    numa = numa_topology or discover_numa_topology()
    numa_nodes = numa.get("nodes", [])
    return {
        "FLASH_CPU_ARCHITECTURE": str(topology.get("architecture", "unknown")),
        "FLASH_CPU_TOPOLOGY_SOURCE": str(topology.get("source", "unknown")),
        "FLASH_CPU_PERFORMANCE_CPUS": format_cpu_set(topology.get("performance_cpus", [])),
        "FLASH_CPU_EFFICIENCY_CPUS": format_cpu_set(topology.get("efficiency_cpus", [])),
        "FLASH_CPU_LPE_CPUS": format_cpu_set(topology.get("low_power_efficiency_cpus", [])),
        "FLASH_CPU_TYPE_GROUPS": ";".join(
            f"{name}:{format_cpu_set(cpus)}"
            for name, cpus in sorted(topology.get("type_groups", {}).items())
        ),
        "FLASH_CPU_PHYSICAL_CORES": str(int(topology.get("physical_core_count", 0))),
        "FLASH_CPU_LOGICAL_THREADS": str(int(topology.get("logical_cpu_count", 0))),
        "FLASH_CPU_SMT_ENABLED": "1" if topology.get("smt_enabled") else "0",
        "FLASH_CPU_VENDOR": str(capabilities.get("vendor", "unknown")),
        "FLASH_CPU_MODEL": str(capabilities.get("model", "unknown")),
        "FLASH_CPU_VECTOR_TIER": str(capabilities.get("vector_tier", "unknown")),
        "FLASH_CPU_MATRIX_ENGINE": str(capabilities.get("matrix_engine", "none")),
        "FLASH_CPU_ISA_FEATURES": ",".join(capabilities.get("instruction_features", [])),
        "FLASH_CPU_L3_CACHE_KIB": str(int(caches.get("last_level_cache_kib", 0))),
        "FLASH_CPU_EXECUTION_POLICY": "hybrid-aware-spread",
        "FLASH_NUMA_AWARE": "1" if numa.get("available") else "0",
        "FLASH_NUMA_NODE_COUNT": str(int(numa.get("node_count", 0))),
        "FLASH_NUMA_NODE_CPUS": ";".join(
            f"node{int(node.get('id', 0))}:{node.get('cpu_list', '')}"
            for node in numa_nodes
        ),
        "FLASH_NUMA_NODE_MEMORY_KIB": ";".join(
            f"node{int(node.get('id', 0))}:{int(node.get('memory_total_kib', 0))}"
            for node in numa_nodes
        ),
        "OMP_NUM_THREADS": str(max(1, int(jobs))),
        "OMP_PLACES": "cores",
        "OMP_PROC_BIND": "spread",
        "OMP_DYNAMIC": "FALSE",
        "MKL_NUM_THREADS": str(max(1, int(jobs))),
        "MKL_DYNAMIC": "FALSE",
        "BLIS_NUM_THREADS": str(max(1, int(jobs))),
        "VECLIB_MAXIMUM_THREADS": str(max(1, int(jobs))),
        "NUMEXPR_MAX_THREADS": str(max(1, int(jobs))),
    }


def parse_memory_speed(dmi_output: str) -> int | None:
    """Return configured DRAM transfer rate in MT/s; never infer or overclock it."""
    values = re.findall(
        r"(?mi)^\s*Configured (?:Memory )?Speed:\s*(\d+)\s*MT/s\s*$",
        dmi_output,
    )
    parsed = [int(value) for value in values if int(value) > 0]
    return min(parsed) if parsed else None


def detect_memory_speed() -> dict[str, Any]:
    """Read configured DRAM speed through optional dmidecode; do not change timings."""
    command = shutil.which("dmidecode")
    if not command:
        return {"configured_mts": None, "source": "unavailable", "adjustable": False}
    try:
        result = subprocess.run(
            [command, "-t", "memory"], capture_output=True, text=True,
            timeout=5, check=False,
        )
        if result.returncode != 0:
            return {"configured_mts": None, "source": "dmidecode-unavailable", "adjustable": False}
        speed = parse_memory_speed(result.stdout)
        return {
            "configured_mts": speed,
            "source": "SMBIOS/dmidecode" if speed else "SMBIOS-not-reported",
            "adjustable": False,
        }
    except (OSError, subprocess.TimeoutExpired):
        return {"configured_mts": None, "source": "dmidecode-error", "adjustable": False}


def run_with_cpu_profile(profile: str, command: list[str]) -> int:
    """Exec a child command with a process-local affinity mask; leave other tasks alone."""
    if os.geteuid() == 0:
        print("Run CPU-profiled applications as your normal user, not root.", file=sys.stderr)
        return 2
    if not command:
        print("A program is required after --.", file=sys.stderr)
        return 2
    topology = discover_cpu_topology()
    selected = select_cpu_profile_cpu_set(topology, profile)
    if not selected:
        print("No online CPUs were discovered; refusing to launch with an empty affinity mask.", file=sys.stderr)
        return 2
    try:
        allowed = set(os.sched_getaffinity(0))
        selected &= allowed
    except (AttributeError, OSError):
        pass
    if not selected:
        print("The selected CPU profile does not intersect the current allowed CPU set.", file=sys.stderr)
        return 2
    reserved = reserved_io_cpus()
    if profile in ("responsive", "performance") and len(selected - reserved) >= 1:
        selected -= reserved
    try:
        if profile == "background":
            os.setpriority(os.PRIO_PROCESS, 0, 5)
        os.sched_setaffinity(0, selected)
        log(
            f"Launching {command[0]} with profile={profile} "
            f"cpus={format_cpu_set(selected)} ({topology['architecture']})."
        )
        os.execvp(command[0], command)
    except OSError as exc:
        print(f"Could not launch {command[0]}: {exc}", file=sys.stderr)
        return 127 if isinstance(exc, FileNotFoundError) else 126
    return 0


def online_cpu_count() -> int:
    online = read_text(Path("/sys/devices/system/cpu/online"))
    if online:
        try:
            return max(1, parse_cpu_list(online))
        except ValueError:
            pass
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        return max(1, os.cpu_count() or 1)


def apply_cgroup_memory_limit(
    memory: dict[str, int], cgroup_max_kib: int | None,
    cgroup_current_kib: int | None,
) -> dict[str, int]:
    """Clamp host MemAvailable to this process's cgroup-v2 memory budget."""
    result = dict(memory)
    if cgroup_max_kib is None or cgroup_current_kib is None:
        result["cgroup_limit_kib"] = 0
        result["cgroup_available_kib"] = 0
        return result
    limit = max(0, int(cgroup_max_kib))
    current = max(0, int(cgroup_current_kib))
    remaining = max(0, limit - current)
    result["total_kib"] = min(result.get("total_kib", 0), limit)
    result["available_kib"] = min(result.get("available_kib", 0), remaining)
    total = result["total_kib"]
    result["used_percent"] = (
        round((1 - result["available_kib"] / total) * 100, 1) if total else 0
    )
    result["cgroup_limit_kib"] = limit
    result["cgroup_available_kib"] = remaining
    return result


def current_cgroup_memory_budget(
    cgroup_root: Path | None = None,
    proc_cgroup_file: Path | None = None,
) -> tuple[int | None, int | None]:
    """Find the tightest finite cgroup-v2 memory budget from leaf to mount root."""
    root = cgroup_root or CGROUP_ROOT
    proc_file = proc_cgroup_file or PROC_CGROUP_FILE
    cgroup_path: Path | None = None
    for line in read_text(proc_file).splitlines():
        fields = line.split(":", 2)
        if len(fields) == 3 and fields[0] == "0" and fields[1] == "":
            relative = Path(fields[2].lstrip("/"))
            if ".." in relative.parts:
                return None, None
            candidate = root / relative
            try:
                if candidate.is_dir() and (candidate == root or root in candidate.parents):
                    cgroup_path = candidate
            except OSError:
                pass
            break
    cursor = cgroup_path or root
    finite_limits: list[int] = []
    remaining_budgets: list[int] = []
    while cursor == root or root in cursor.parents:
        maximum = read_text(cursor / "memory.max")
        current = read_text(cursor / "memory.current")
        if maximum.isdigit() and current.isdigit():
            limit_kib = int(maximum) // 1024
            current_kib = int(current) // 1024
            finite_limits.append(limit_kib)
            remaining_budgets.append(max(0, limit_kib - current_kib))
        if cursor == root:
            break
        parent = cursor.parent
        if parent == cursor or (parent != root and root not in parent.parents):
            break
        cursor = parent
    if not finite_limits:
        return None, None
    effective_limit = min(finite_limits)
    effective_remaining = min(remaining_budgets)
    # Represent the tightest remaining budget using a compatible limit/current
    # pair so the downstream memory clamp cannot exceed any ancestor's limit.
    return effective_limit, max(0, effective_limit - effective_remaining)


def memory_info() -> dict[str, int]:
    values: dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            match = re.match(
                r"^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)\s+kB",
                line,
            )
            if match:
                values[match.group(1)] = int(match.group(2))
    except OSError:
        pass
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    result = {
        "total_kib": total,
        "available_kib": available,
        "used_percent": round((1 - available / total) * 100, 1) if total else 0,
        "swap_total_kib": values.get("SwapTotal", 0),
        "swap_free_kib": values.get("SwapFree", 0),
    }
    limit, current = current_cgroup_memory_budget()
    return apply_cgroup_memory_limit(result, limit, current)


def parse_proc_swaps(content: str) -> dict[str, Any]:
    """Classify active swap devices from /proc/swaps without changing them."""
    zram_priorities: list[int] = []
    disk_priorities: list[int] = []
    zram_names: list[str] = []
    disk_names: list[str] = []
    for line in content.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 5:
            continue
        name, _kind, size, used, priority = fields[:5]
        try:
            int(size)
            int(used)
            priority_value = int(priority)
        except ValueError:
            continue
        if re.search(r"(?:^|/)zram\d+$", name):
            zram_names.append(name)
            zram_priorities.append(priority_value)
        else:
            disk_names.append(name)
            disk_priorities.append(priority_value)

    if zram_names and disk_names:
        kind = "mixed"
    elif zram_names:
        kind = "zram"
    elif disk_names:
        kind = "disk"
    else:
        kind = "none"

    zram_priority = max(zram_priorities) if zram_priorities else None
    disk_priority = max(disk_priorities) if disk_priorities else None
    return {
        "active": kind != "none",
        "kind": kind,
        "zram_devices": zram_names,
        "disk_devices": disk_names,
        "zram_priority": zram_priority,
        "disk_priority": disk_priority,
        "zram_preferred": bool(
            zram_priority is not None
            and disk_priority is not None
            and zram_priority > disk_priority
        ),
    }


def detect_swap() -> dict[str, Any]:
    """Read active swap and zswap state; never runs swapon or swapoff."""
    swap = parse_proc_swaps(read_text(Path("/proc/swaps")))
    memory = memory_info()
    swap["total_kib"] = memory["swap_total_kib"]
    swap["free_kib"] = memory["swap_free_kib"]
    swap["used_kib"] = max(0, swap["total_kib"] - swap["free_kib"])
    zswap_enabled = read_text(
        Path("/sys/module/zswap/parameters/enabled")
    ).lower() in ("y", "1")
    swap["zswap_enabled"] = zswap_enabled
    swap["zram_compression"] = {}
    for device in swap["zram_devices"]:
        name = Path(device).name
        root = Path("/sys/block") / name
        disksize = read_text(root / "disksize")
        comp_algorithm = read_text(root / "comp_algorithm")
        if disksize.isdigit() or comp_algorithm:
            swap["zram_compression"][name] = {
                "disksize_bytes": int(disksize) if disksize.isdigit() else None,
                "algorithm": comp_algorithm,
            }
    return swap


def choose_swappiness(
    swap_kind: str,
    available_percent: float,
    temperature: float | None = None,
    zram_preferred: bool = False,
    zswap_enabled: bool = False,
) -> int | None:
    """Choose a conservative 0..200 VM swappiness target for active swap."""
    if swap_kind not in ("zram", "disk", "mixed"):
        return None
    available = max(0.0, min(100.0, float(available_percent)))
    hot = temperature is not None and temperature >= 85.0

    # zram is compressed memory and often has lower I/O cost than disk swap.
    # A mixed setup only gets the zram profile when its kernel priority is higher.
    zram_first = swap_kind == "zram" or (
        swap_kind == "mixed" and zram_preferred
    )
    if zram_first:
        if hot:
            return 80
        if available >= 45:
            return 80
        if available >= 25:
            return 100
        if available >= 12:
            return 120
        return 140

    # Disk-backed swap is deliberately kept more conservative. zswap can
    # soften writes, but it does not turn the backing device into pure RAM.
    if zswap_enabled:
        if hot:
            return 40 if available >= 25 else 60
        if available >= 45:
            return 50
        if available >= 20:
            return 70
        if available >= 10:
            return 80
        return 90
    if hot:
        return 30 if available >= 25 else 50
    if available >= 45:
        return 40
    if available >= 25:
        return 50
    if available >= 12:
        return 60
    return 80


def calculate_parallel_jobs(
    cpu_threads: int, available_kib: int, gpu_pressure: bool = False,
) -> int:
    """Conservative concurrency hint based on CPU threads, RAM and VRAM pressure."""
    cpus = max(1, int(cpu_threads))
    # Reserve memory for the desktop and kernel; assume about 1.5 GiB per job.
    ram_jobs = max(1, math.floor((max(0, available_kib) / 1024 / 1024) / 1.5))
    jobs = max(1, min(cpus, ram_jobs))
    return max(1, jobs - 1) if gpu_pressure else jobs


def temperature_celsius() -> float | None:
    candidates: list[float] = []
    thermal_root = Path("/sys/class/thermal")
    try:
        for path in thermal_root.glob("thermal_zone*/temp"):
            raw = read_text(path)
            if raw.isdigit():
                value = int(raw)
                if 1000 <= value <= 150000:
                    candidates.append(value / 1000.0)
    except OSError:
        pass
    # Prefer CPU-labelled hwmon sensors when available.
    hwmon_candidates: list[float] = []
    for label_path in Path("/sys/class/hwmon").glob("hwmon*/temp*_label"):
        label = read_text(label_path).lower()
        if not any(key in label for key in ("cpu", "package", "tctl", "tdie", "core")):
            continue
        temp_path = label_path.with_name(label_path.name.replace("_label", "_input"))
        raw = read_text(temp_path)
        if raw.isdigit():
            value = int(raw)
            if 1000 <= value <= 150000:
                hwmon_candidates.append(value / 1000.0)
    pool = hwmon_candidates or candidates
    return max(pool) if pool else None


def load_per_core() -> float:
    try:
        load1 = float(Path("/proc/loadavg").read_text(encoding="utf-8").split()[0])
        return load1 / online_cpu_count()
    except (OSError, ValueError, IndexError):
        return 0.0


def is_on_ac_power() -> bool:
    root = Path("/sys/class/power_supply")
    battery_present = False
    battery_charging = False
    for type_path in root.glob("*/type"):
        kind = read_text(type_path).lower()
        device = type_path.parent
        if kind == "battery":
            battery_present = True
            state = read_text(device / "status").lower()
            if state == "discharging":
                return False
            if state in ("charging", "full"):
                battery_charging = True
        elif kind in ("mains", "usb", "usb_c"):
            if read_text(device / "online") == "1":
                return True
    return battery_charging or not battery_present


def policy_dirs() -> list[Path]:
    try:
        return sorted(p for p in SYS_CPUFREQ_ROOT.glob("policy*") if p.is_dir())
    except OSError:
        return []


def available_values(path: Path) -> list[str]:
    return read_text(path).split()


def choose_cpu_policy(
    governors: list[str], on_ac: bool, busy: bool,
    temperature: float | None, memory_low: bool,
) -> str | None:
    """Choose the strongest supported governor and never request powersave."""
    supported = set(governors)
    order = ("performance", "schedutil", "ondemand", "conservative")
    return next((item for item in order if item in supported), None)


def choose_epp(
    available: list[str], on_ac: bool, busy: bool, temperature: float | None,
) -> str | None:
    """Request the explicit maximum-performance EPP only; never choose power/balanced EPP."""
    supported = set(available)
    return "performance" if "performance" in supported else None


def detect_gpu_memory() -> dict[str, Any]:
    """Read VRAM telemetry where a driver exports it; never changes VRAM."""
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            result = subprocess.run(
                [nvidia_smi, "--query-gpu=name,memory.total,memory.used",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                first = result.stdout.strip().splitlines()[0]
                parts = [part.strip() for part in first.split(",")]
                if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
                    total, used = int(parts[1]), int(parts[2])
                    return {
                        "name": parts[0], "type": "dedicated",
                        "total_mib": total, "used_mib": used,
                        "free_mib": max(0, total - used),
                        "pressure": bool(total and used / total >= 0.85),
                        "source": "nvidia-smi",
                    }
        except (OSError, subprocess.TimeoutExpired):
            pass

    for device in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
        total_raw = read_text(device / "mem_info_vram_total")
        used_raw = read_text(device / "mem_info_vram_used")
        if total_raw.isdigit() and used_raw.isdigit():
            total = int(total_raw) // (1024 * 1024)
            used = int(used_raw) // (1024 * 1024)
            if total > 0:
                return {
                    "name": "GPU (driver-reported)", "type": "dedicated",
                    "total_mib": total, "used_mib": used,
                    "free_mib": max(0, total - used),
                    "pressure": used / total >= 0.85,
                    "source": "DRM sysfs",
                }

    vendors: list[str] = []
    for vendor_path in Path("/sys/class/drm").glob("card[0-9]*/device/vendor"):
        vendor = read_text(vendor_path).lower()
        if vendor:
            vendors.append(vendor)
    if "0x8086" in vendors:
        return {
            "name": "Intel integrated graphics (shared RAM)",
            "type": "shared", "total_mib": None, "used_mib": None,
            "free_mib": None, "pressure": False, "source": "PCI vendor",
        }
    if vendors:
        return {
            "name": "GPU present; VRAM telemetry unavailable",
            "type": "unknown", "total_mib": None, "used_mib": None,
            "free_mib": None, "pressure": False, "source": "DRM sysfs",
        }
    return {
        "name": "Not detected", "type": "none", "total_mib": None,
        "used_mib": None, "free_mib": None, "pressure": False,
        "source": "none",
    }


def manager_state() -> str:
    """Identify an active power manager so FLASH never competes for CPU policy."""
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return "none"
    services = (
        ("tlp.service", "tlp"),
        ("power-profiles-daemon.service", "power-profiles"),
        ("auto-cpufreq.service", "auto-cpufreq"),
        ("tuned.service", "tuned"),
        ("intel-lpmd.service", "intel-lpmd"),
        ("laptop-mode.service", "laptop-mode"),
        ("system76-power.service", "system76-power"),
    )
    for service, manager in services:
        try:
            result = subprocess.run(
                [systemctl, "is-active", "--quiet", service],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            if manager == "power-profiles" and not shutil.which("powerprofilesctl"):
                return "power-profiles-unavailable"
            return manager
    return "none"


def parse_systemd_properties(output: str) -> dict[str, str]:
    """Parse systemctl show key=value records without executing a shell."""
    properties: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            properties[key.strip()] = value.strip()
    return properties


def read_systemd_unit_state(systemctl: str, service: str) -> dict[str, str] | None:
    try:
        result = subprocess.run(
            [
                systemctl, "show", service,
                "--property=LoadState,UnitFileState,ActiveState",
            ],
            capture_output=True, text=True, timeout=4, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    properties = parse_systemd_properties(result.stdout)
    if properties.get("LoadState") in ("", "not-found", None):
        return None
    return {
        "load_state": properties.get("LoadState", "unknown"),
        "unit_file_state": properties.get("UnitFileState", "unknown"),
        "active_state": properties.get("ActiveState", "unknown"),
    }


def save_manager_takeover_state(state: dict[str, Any]) -> bool:
    """Atomically save original systemd states before masking external managers."""
    temporary = MANAGER_TAKEOVER_FILE.with_name(MANAGER_TAKEOVER_FILE.name + ".tmp")
    try:
        BASE.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(MANAGER_TAKEOVER_FILE)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def takeover_power_managers() -> dict[str, Any]:
    """Mask known CPU power-policy daemons, preserving their exact prior states for release."""
    if os.geteuid() != 0:
        return {"ok": False, "message": "Run takeover with sudo; no power-manager services were changed."}
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return {"ok": False, "message": "systemctl is unavailable; FLASH cannot take system power-policy ownership."}

    if MANAGER_TAKEOVER_FILE.exists():
        try:
            state = json.loads(MANAGER_TAKEOVER_FILE.read_text(encoding="utf-8"))
            if not isinstance(state, dict) or not isinstance(state.get("units"), list):
                raise ValueError("unexpected takeover state format")
        except (OSError, json.JSONDecodeError, ValueError):
            return {"ok": False, "message": "Existing manager takeover state is unreadable; refusing to overwrite the recovery record."}
    else:
        units: list[dict[str, str]] = []
        for service in POWER_MANAGER_SERVICES:
            previous = read_systemd_unit_state(systemctl, service)
            if previous is None:
                continue
            units.append({"service": service, **previous})
        state = {"version": 1, "units": units}
        if not save_manager_takeover_state(state):
            return {"ok": False, "message": "Could not save service rollback state; no external power managers were changed."}

    changed: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    for record in state["units"]:
        service = str(record.get("service", ""))
        if service not in POWER_MANAGER_SERVICES:
            failed.append(f"invalid saved service entry: {service or 'empty'}")
            continue
        original_state = str(record.get("unit_file_state", "unknown"))
        if original_state in ("masked", "masked-runtime"):
            skipped.append(f"{service} was already masked before FLASH.")
            continue
        current = read_systemd_unit_state(systemctl, service)
        if current is None:
            skipped.append(f"{service} is no longer installed.")
            continue
        if current["unit_file_state"] in ("masked", "masked-runtime") and current["active_state"] in ("inactive", "failed"):
            skipped.append(f"{service} is already masked and stopped.")
            continue
        try:
            result = subprocess.run(
                [systemctl, "mask", "--now", service],
                capture_output=True, text=True, timeout=15, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            failed.append(f"{service}: systemctl mask command failed")
            continue
        verified = read_systemd_unit_state(systemctl, service)
        if result.returncode == 0 and verified and verified["unit_file_state"] in ("masked", "masked-runtime") and verified["active_state"] in ("inactive", "failed"):
            changed.append(service)
        else:
            detail = (result.stderr or result.stdout).strip() if result else ""
            failed.append(f"{service}: could not verify masked/stopped state{': ' + detail if detail else ''}")

    try:
        subprocess.run(
            [systemctl, "daemon-reload"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {
        "ok": not failed,
        "changed": changed,
        "skipped": skipped,
        "failed": failed,
        "message": (
            f"FLASH took power-policy ownership; masked/stopped {len(changed)} competing service(s). "
            "Kernel thermal, current, and firmware protections remain enabled."
            if not failed else
            f"FLASH takeover was partial: {len(changed)} service(s) masked, {len(failed)} failure(s). "
            "The saved recovery record was retained."
        ),
    }


def release_power_managers() -> dict[str, Any]:
    """Restore only the manager services FLASH previously masked and that remain FLASH-masked."""
    if os.geteuid() != 0:
        return {"ok": False, "message": "Run release-takeover with sudo; no service state was changed."}
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return {"ok": False, "message": "systemctl is unavailable; saved power-manager state was retained."}
    if not MANAGER_TAKEOVER_FILE.exists():
        return {"ok": True, "restored": [], "skipped": [], "failed": [], "message": "No FLASH power-manager takeover record exists."}
    try:
        state = json.loads(MANAGER_TAKEOVER_FILE.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or not isinstance(state.get("units"), list):
            raise ValueError("unexpected takeover state format")
    except (OSError, json.JSONDecodeError, ValueError):
        return {"ok": False, "message": "Saved power-manager state is unreadable; it was not deleted."}

    restored: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    remaining: list[dict[str, Any]] = []
    for record in state["units"]:
        service = str(record.get("service", ""))
        if service not in POWER_MANAGER_SERVICES:
            failed.append(f"invalid saved service entry: {service or 'empty'}")
            remaining.append(record)
            continue
        original_unit_state = str(record.get("unit_file_state", "unknown"))
        if original_unit_state in ("masked", "masked-runtime"):
            skipped.append(f"{service} was already masked before FLASH; it remains masked.")
            continue
        current = read_systemd_unit_state(systemctl, service)
        if current is None:
            skipped.append(f"{service} is no longer installed.")
            continue
        if current["unit_file_state"] not in ("masked", "masked-runtime"):
            skipped.append(f"{service} is no longer FLASH-masked; its current state was left untouched.")
            continue
        try:
            unmask = subprocess.run(
                [systemctl, "unmask", service],
                capture_output=True, text=True, timeout=10, check=False,
            )
            if unmask.returncode != 0:
                raise RuntimeError((unmask.stderr or unmask.stdout).strip() or "unmask failed")
            if original_unit_state == "enabled":
                action = subprocess.run(
                    [systemctl, "enable", service],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                if action.returncode != 0:
                    raise RuntimeError((action.stderr or action.stdout).strip() or "enable failed")
            elif original_unit_state == "enabled-runtime":
                action = subprocess.run(
                    [systemctl, "enable", "--runtime", service],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                if action.returncode != 0:
                    raise RuntimeError((action.stderr or action.stdout).strip() or "runtime enable failed")
            if record.get("active_state") in ("active", "activating", "reloading"):
                action = subprocess.run(
                    [systemctl, "start", service],
                    capture_output=True, text=True, timeout=15, check=False,
                )
                if action.returncode != 0:
                    raise RuntimeError((action.stderr or action.stdout).strip() or "start failed")
            restored.append(service)
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            failed.append(f"{service}: {exc}")
            remaining.append(record)

    try:
        subprocess.run(
            [systemctl, "daemon-reload"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass

    if remaining:
        state["units"] = remaining
        save_manager_takeover_state(state)
    else:
        try:
            MANAGER_TAKEOVER_FILE.unlink()
        except OSError as exc:
            failed.append(f"could not remove completed takeover record: {exc}")
    return {
        "ok": not failed,
        "restored": restored,
        "skipped": skipped,
        "failed": failed,
        "message": (
            f"Restored {len(restored)} competing power-manager service state(s); "
            "services originally masked or changed by another administrator were left untouched."
            if not failed else
            f"Power-manager restoration incomplete: {len(restored)} restored, {len(failed)} failure(s). "
            "Remaining recovery records were retained."
        ),
    }


def available_power_profiles() -> set[str]:
    command = shutil.which("powerprofilesctl")
    if not command:
        return set()
    try:
        result = subprocess.run(
            [command, "list"], capture_output=True, text=True,
            timeout=3, check=False,
        )
        return {
            name for name in ("performance", "balanced", "power-saver")
            if re.search(
                rf"(?mi)^\s*[*+]?\s*{re.escape(name)}\s*:?\s*$",
                result.stdout,
            )
        }
    except (OSError, subprocess.TimeoutExpired):
        return set()


def choose_power_profile(available: set[str] | list[str]) -> str | None:
    """Select performance only; do not silently fall back to balanced or power-saver."""
    return "performance" if "performance" in set(available) else None


def run_power_profile(profile: str) -> bool:
    command = shutil.which("powerprofilesctl")
    if not command or profile not in available_power_profiles():
        return False
    try:
        result = subprocess.run(
            [command, "set", profile], capture_output=True, text=True,
            timeout=5, check=False,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False




def turbo_control_info(
    intel_pstate_root: Path | None = None,
    cpufreq_root: Path | None = None,
) -> dict[str, str] | None:
    """Locate a supported kernel turbo-permission control without guessing."""
    intel_root = intel_pstate_root or INTEL_PSTATE_ROOT
    cpufreq = cpufreq_root or SYS_CPUFREQ_ROOT
    no_turbo = intel_root / "no_turbo"
    if no_turbo.is_file():
        return {
            "path": str(no_turbo), "kind": "intel_pstate",
            "enabled_value": "0", "disabled_value": "1",
        }
    boost = cpufreq / "boost"
    if boost.is_file():
        return {
            "path": str(boost), "kind": "cpufreq-boost",
            "enabled_value": "1", "disabled_value": "0",
        }
    return None


def turbo_status() -> dict[str, Any]:
    info = turbo_control_info()
    if not info:
        return {"supported": False, "enabled": None, "source": "not-exposed"}
    current = read_text(Path(info["path"]))
    return {
        "supported": True,
        "enabled": current == info["enabled_value"],
        "source": info["kind"],
        "current": current or "unavailable",
        "path": info["path"],
        "note": "Hardware-managed boost permission only; actual clocks remain constrained by firmware, power, current and temperature limits.",
    }


def collect_cpu_driver_status(
    intel_pstate_root: Path | None = None,
    cpufreq_root: Path | None = None,
) -> dict[str, Any]:
    """Expose optional Intel and AMD CPU driver attributes without changing them."""
    intel_root = intel_pstate_root or INTEL_PSTATE_ROOT
    cpufreq = cpufreq_root or SYS_CPUFREQ_ROOT
    intel_fields = ("status", "hwp_dynamic_boost", "min_perf_pct", "max_perf_pct", "no_turbo")
    intel_values = {
        name: read_text(intel_root / name) or "unavailable"
        for name in intel_fields
    }
    amd_fields = (
        "amd_pstate_highest_perf", "amd_pstate_hw_prefcore",
        "amd_pstate_prefcore_ranking", "amd_pstate_max_freq",
        "amd_pstate_lowest_nonlinear_freq", "amd_pstate_floor_freq",
        "amd_pstate_floor_count",
    )
    policies: list[dict[str, Any]] = []
    for policy in sorted(cpufreq.glob("policy*")):
        if not policy.is_dir():
            continue
        values = {
            name: read_text(policy / name)
            for name in amd_fields if (policy / name).is_file()
        }
        if values:
            policies.append({
                "policy": policy.name,
                "driver": read_text(policy / "scaling_driver") or "unavailable",
                "amd_pstate": values,
            })
    return {"intel_pstate": intel_values, "policy_controls": policies}


def hwp_dynamic_boost_info(
    intel_pstate_root: Path | None = None,
) -> dict[str, str] | None:
    """Locate Intel HWP's documented I/O-wakeup responsiveness boost control."""
    root = intel_pstate_root or INTEL_PSTATE_ROOT
    path = root / "hwp_dynamic_boost"
    if not path.is_file():
        return None
    return {"path": str(path), "enabled_value": "1", "disabled_value": "0"}


def hwp_dynamic_boost_status() -> dict[str, Any]:
    info = hwp_dynamic_boost_info()
    if not info:
        return {"supported": False, "enabled": None, "current": "unavailable", "source": "not-exposed"}
    current = read_text(Path(info["path"]))
    return {
        "supported": True,
        "enabled": current == info["enabled_value"],
        "current": current or "unavailable",
        "source": "intel_pstate_hwp",
        "path": info["path"],
        "note": "Kernel-managed short P-state floor boost for tasks waking from I/O wait; HWP and driver support required.",
    }


def apply_hwp_dynamic_boost(state: dict[str, Any], manager: str) -> dict[str, Any]:
    """Enable Intel HWP dynamic boost only when exposed and FLASH owns CPU policy."""
    if manager != "none":
        return {"enabled": False, "message": f"{manager} owns power policy; Intel HWP dynamic boost left untouched."}
    info = hwp_dynamic_boost_info()
    if not info:
        return {"enabled": False, "message": "Intel HWP dynamic boost is not exposed by this CPU/driver; no substitute was guessed."}
    path = Path(info["path"])
    current = read_text(path)
    if current not in (info["enabled_value"], info["disabled_value"]):
        return {"enabled": False, "message": "Intel HWP dynamic boost state is unreadable or unexpected; no change made."}
    record = state.get("hwp_dynamic_boost")
    if not isinstance(record, dict) or record.get("path") != info["path"]:
        record = {"path": info["path"], "original": current, "applied": None}
        state["hwp_dynamic_boost"] = record
    desired = info["enabled_value"]
    if current == desired:
        if not save_tuner_state(state):
            return {"enabled": False, "message": "Could not save Intel HWP dynamic-boost state; no change made."}
        return {"enabled": True, "message": "Intel HWP dynamic boost was already enabled."}
    record["applied"] = desired
    if not save_tuner_state(state):
        record["applied"] = None
        return {"enabled": False, "message": "Could not persist Intel HWP dynamic-boost rollback state; no change made."}
    if write_text(path, desired) and read_text(path) == desired:
        return {"enabled": True, "message": "Enabled the kernel-exposed Intel HWP dynamic boost for I/O-wakeup responsiveness."}
    record["applied"] = None
    save_tuner_state(state)
    return {"enabled": False, "message": "Kernel rejected the Intel HWP dynamic-boost request; no unsupported control was attempted."}


def restore_hwp_dynamic_boost(state: dict[str, Any]) -> bool:
    """Restore HWP dynamic boost only if the live value still equals FLASH's write."""
    saved = state.get("hwp_dynamic_boost") if isinstance(state, dict) else None
    if not isinstance(saved, dict) or saved.get("applied") is None:
        return False
    info = hwp_dynamic_boost_info()
    if not info or info["path"] != saved.get("path"):
        return False
    original = str(saved.get("original", ""))
    applied = str(saved.get("applied", ""))
    if original not in (info["enabled_value"], info["disabled_value"]):
        return False
    if applied not in (info["enabled_value"], info["disabled_value"]):
        return False
    path = Path(info["path"])
    if read_text(path) != applied:
        return False
    return write_text(path, original) and read_text(path) == original


def apply_turbo_boost(
    state: dict[str, Any], temperature: float | None, manager: str,
) -> dict[str, Any]:
    """Permit hardware-managed turbo only through an exposed kernel control."""
    if manager != "none":
        return {"enabled": False, "message": f"{manager} owns power policy; turbo interface left untouched."}
    # This only enables the kernel's existing hardware-managed boost permission.
    # It does not change thermal, current, voltage, or firmware limits.
    info = turbo_control_info()
    if not info:
        return {"enabled": False, "message": "No supported CPU turbo-enable interface is exposed."}
    path = Path(info["path"])
    current = read_text(path)
    if current not in (info["enabled_value"], info["disabled_value"]):
        return {"enabled": False, "message": "Turbo state is unreadable or has an unexpected value; no change made."}
    saved = state.get("turbo")
    if not isinstance(saved, dict) or saved.get("path") != info["path"]:
        saved = {
            "path": info["path"], "kind": info["kind"],
            "original": current, "applied": None,
        }
        state["turbo"] = saved
    desired = info["enabled_value"]
    if current == desired:
        if not save_tuner_state(state):
            return {"enabled": False, "message": "Could not save turbo rollback state; no change made."}
        return {"enabled": True, "message": "Hardware turbo permission was already enabled."}
    saved["applied"] = desired
    if not save_tuner_state(state):
        saved["applied"] = None
        return {"enabled": False, "message": "Could not persist turbo rollback state; no change made."}
    if not write_text(path, desired) or read_text(path) != desired:
        saved["applied"] = None
        save_tuner_state(state)
        return {"enabled": False, "message": "Kernel did not accept the turbo-enable request; hardware limits were not bypassed."}
    return {"enabled": True, "message": f"Enabled hardware-managed turbo permission via {info['kind']}."}


def restore_turbo_boost(state: dict[str, Any]) -> bool:
    """Restore turbo permission only if the current value still matches FLASH's write."""
    saved = state.get("turbo") if isinstance(state, dict) else None
    if not isinstance(saved, dict) or saved.get("applied") is None:
        return False
    info = turbo_control_info()
    if not info or info["path"] != saved.get("path"):
        return False
    path = Path(info["path"])
    if read_text(path) != str(saved.get("applied")):
        return False
    original = str(saved.get("original", ""))
    if original not in (info["enabled_value"], info["disabled_value"]):
        return False
    return write_text(path, original) and read_text(path) == original


def parse_memory_speed(dmi_output: str) -> int | None:
    """Return configured DRAM transfer rate in MT/s; never infer or overclock it."""
    values = re.findall(
        r"(?mi)^\s*Configured (?:Memory )?Speed:\s*(\d+)\s*MT/s\s*$",
        dmi_output,
    )
    parsed = [int(value) for value in values if int(value) > 0]
    return min(parsed) if parsed else None


def detect_memory_speed() -> dict[str, Any]:
    """Read configured DRAM speed through optional dmidecode; do not change timings."""
    command = shutil.which("dmidecode")
    if not command:
        return {"configured_mts": None, "source": "unavailable", "adjustable": False}
    try:
        result = subprocess.run(
            [command, "-t", "memory"], capture_output=True, text=True,
            timeout=5, check=False,
        )
        if result.returncode != 0:
            return {"configured_mts": None, "source": "dmidecode-unavailable", "adjustable": False}
        speed = parse_memory_speed(result.stdout)
        return {
            "configured_mts": speed,
            "source": "SMBIOS/dmidecode" if speed else "SMBIOS-not-reported",
            "adjustable": False,
        }
    except (OSError, subprocess.TimeoutExpired):
        return {"configured_mts": None, "source": "dmidecode-error", "adjustable": False}


def snapshot_settings(force: bool = False) -> dict[str, Any]:
    if STATE_FILE.exists() and not force:
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    manager = manager_state()
    state: dict[str, Any] = {
        "policies": {},
        "manager": manager,
        "swappiness": read_text(SYSCTL_SWAPPINESS),
        "thread_nice": [],
        "turbo": None,
        "irq_affinity": [],
        "performance_limits": {},
        "hwp_dynamic_boost": None,
    }
    # Snapshot CPUFreq only when FLASH owns that interface. TLP and
    # power-profiles-daemon remain authoritative when either is active.
    if manager == "none":
        for policy in policy_dirs():
            state["policies"][str(policy)] = {
                "governor": read_text(policy / "scaling_governor"),
                "epp": read_text(policy / "energy_performance_preference"),
            }
    if manager == "none":
        hwp_info = hwp_dynamic_boost_info()
        if hwp_info:
            original_hwp = read_text(Path(hwp_info["path"]))
            if original_hwp in (hwp_info["enabled_value"], hwp_info["disabled_value"]):
                state["hwp_dynamic_boost"] = {
                    "path": hwp_info["path"], "original": original_hwp, "applied": None,
                }
        turbo_info = turbo_control_info()
        if turbo_info:
            original_turbo = read_text(Path(turbo_info["path"]))
            if original_turbo in (turbo_info["enabled_value"], turbo_info["disabled_value"]):
                state["turbo"] = {
                    "path": turbo_info["path"],
                    "kind": turbo_info["kind"],
                    "original": original_turbo,
                    "applied": None,
                }
    if state["manager"] == "power-profiles":
        command = shutil.which("powerprofilesctl")
        try:
            result = subprocess.run(
                [command or "powerprofilesctl", "get"],
                capture_output=True, text=True, timeout=3, check=False,
            )
            state["power_profile"] = result.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            state["power_profile"] = ""
    BASE.mkdir(parents=True, exist_ok=True)
    temporary = STATE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(STATE_FILE)
    return state





def proc_start_time(stat_path: Path) -> str:
    """Read field 22 from procfs stat, safely handling spaces in comm."""
    raw = read_text(stat_path)
    match = re.match(r"^\d+\s+\(.*\)\s+(.*)$", raw)
    if not match:
        return ""
    fields = match.group(1).split()
    return fields[19] if len(fields) > 19 else ""


def discover_desktop_threads(proc_root: Path | None = None) -> list[dict[str, Any]]:
    """Find all live threads belonging to this machine's DWM and Picom processes."""
    root = proc_root or PROC_ROOT
    found: list[dict[str, Any]] = []
    try:
        process_dirs = list(root.iterdir())
    except OSError:
        return found
    for process_dir in process_dirs:
        if not process_dir.name.isdigit():
            continue
        process_name = read_text(process_dir / "comm")
        if process_name not in DESKTOP_PROCESSES:
            continue
        process_start = proc_start_time(process_dir / "stat")
        if not process_start:
            continue
        tasks_dir = process_dir / "task"
        try:
            task_dirs = list(tasks_dir.iterdir())
        except OSError:
            continue
        for task_dir in task_dirs:
            if not task_dir.name.isdigit():
                continue
            thread_start = proc_start_time(task_dir / "stat")
            if not thread_start:
                continue
            tid = int(task_dir.name)
            try:
                current_nice = os.getpriority(os.PRIO_PROCESS, tid)
            except (OSError, ProcessLookupError):
                continue
            found.append({
                "pid": int(process_dir.name),
                "tid": tid,
                "process": process_name,
                "process_start": process_start,
                "thread_start": thread_start,
                "current_nice": current_nice,
            })
    return found


def thread_identity_is_live(record: dict[str, Any], proc_root: Path | None = None) -> bool:
    root = proc_root or PROC_ROOT
    pid, tid = str(record.get("pid", "")), str(record.get("tid", ""))
    if not pid.isdigit() or not tid.isdigit():
        return False
    process_dir = root / pid
    thread_dir = process_dir / "task" / tid
    return (
        proc_start_time(process_dir / "stat") == str(record.get("process_start", ""))
        and proc_start_time(thread_dir / "stat") == str(record.get("thread_start", ""))
        and read_text(process_dir / "comm") == str(record.get("process", ""))
    )




def classify_irq(description: str) -> str | None:
    value = description.lower()
    if any(token in value for token in ("snd", "hda", "soundwire", "audio", "sof")):
        return "audio"
    if any(token in value for token in ("i915", "xe", "amdgpu", "nvidia", "drm")):
        return "gpu"
    if any(token in value for token in ("xhci", "ehci", "usb")):
        return "usb"
    if any(token in value for token in (
        "ethernet", "enp", "eno", "eth", "wlan", "iwl", "r8169",
        "igc", "e1000", "ixgbe", "i40e", "atlantic",
    )):
        return "network"
    return None


def read_irq_inventory(
    interrupts_text: str | None = None,
    proc_irq_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Read device IRQ ownership and current affinity; never writes interrupt masks."""
    root = proc_irq_root or PROC_IRQ_ROOT
    if interrupts_text is None:
        interrupts_text = read_text(INTERRUPTS_FILE)
    inventory: list[dict[str, Any]] = []
    for line in interrupts_text.splitlines():
        match = re.match(r"^\s*(\d+):\s+(.*)$", line)
        if not match:
            continue
        irq, remainder = match.group(1), match.group(2).split()
        index = 0
        while index < len(remainder) and remainder[index].isdigit():
            index += 1
        if index >= len(remainder):
            continue
        description = " ".join(remainder[index:])
        category = classify_irq(description)
        if not category:
            continue
        irq_dir = root / irq
        affinity_path = irq_dir / "smp_affinity_list"
        effective_path = irq_dir / "effective_affinity_list"
        managed = read_text(SYS_IRQ_ROOT / irq / "managed") in ("1", "Y", "y")
        affinity = read_text(affinity_path)
        effective = read_text(effective_path)
        inventory.append({
            "irq": irq,
            "category": category,
            "description": description,
            "affinity": affinity or "unavailable",
            "effective_affinity": effective or "unavailable",
            "path": str(affinity_path),
            "writable": affinity_path.is_file() and bool(affinity) and not managed,
            "managed": managed,
        })
    return inventory


def irqbalance_active() -> bool:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return False
    for service in ("irqbalance.service", "irqbalance"):
        try:
            result = subprocess.run(
                [systemctl, "is-active", "--quiet", service],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=2, check=False,
            )
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def build_irq_affinity_plan(
    topology: dict[str, Any], inventory: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reserve at most two primary performance cores for high-rate device IRQs."""
    cpus = sorted(set(topology.get("primary_cpus", [])) & set(topology.get("online_cpus", [])))
    performance = set(topology.get("performance_cpus", []))
    cpus = [cpu for cpu in cpus if cpu in performance] or sorted(performance)
    if len(cpus) < 2:
        # Never consume the only performance core for IRQs.
        return []
    cpus = cpus[:min(2, len(cpus))]
    if not cpus:
        cpus = sorted(set(topology.get("online_cpus", [])))
    plan: list[dict[str, Any]] = []
    category_order = {"audio": 0, "usb": 1, "gpu": 2, "network": 3}
    eligible = sorted(
        (item for item in inventory if item.get("writable") and not item.get("managed")),
        key=lambda item: (category_order.get(str(item.get("category")), 9), int(item["irq"])),
    )
    for index, item in enumerate(eligible):
        if not cpus:
            break
        cpu = cpus[index % len(cpus)]
        plan.append({
            "irq": item["irq"],
            "category": item["category"],
            "description": item["description"],
            "original": item["affinity"],
            "target": str(cpu),
            "path": item["path"],
        })
    return plan


def apply_irq_affinity(
    topology: dict[str, Any] | None = None,
    profile: str = "latency",
    inventory: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Apply explicitly requested, reversible IRQ affinity; do not fight irqbalance."""
    if os.geteuid() != 0:
        return {"applied": False, "message": "IRQ affinity changes require root."}
    if profile != "latency":
        return {"applied": False, "message": "Only the reviewed latency IRQ profile is supported."}
    if irqbalance_active():
        return {"applied": False, "message": "irqbalance is active; FLASH will not compete with it."}
    topology = topology or discover_cpu_topology()
    inventory = inventory if inventory is not None else read_irq_inventory()
    plan = build_irq_affinity_plan(topology, inventory)
    if not plan:
        return {"applied": False, "message": "No writable, un-managed device IRQs were found."}
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else snapshot_settings()
        if not isinstance(state, dict):
            raise ValueError("state is not an object")
    except (OSError, json.JSONDecodeError, ValueError):
        return {"applied": False, "message": "Saved tuner state is unreadable; IRQs were not changed."}
    existing = state.get("irq_affinity", [])
    tracked = {str(item.get("irq")) for item in existing if isinstance(item, dict)}
    new_records: list[dict[str, Any]] = []
    for item in plan:
        if item["irq"] in tracked:
            continue
        new_records.append({
            "irq": item["irq"], "path": item["path"],
            "original": item["original"], "applied": item["target"],
        })
    state["irq_affinity"] = list(existing) + new_records
    if new_records and not save_tuner_state(state):
        return {"applied": False, "message": "Could not save IRQ rollback state; no affinity was changed."}
    changed = skipped = 0
    for item in plan:
        if item["irq"] in tracked:
            continue
        path = Path(item["path"])
        if not path.is_file() or read_text(path) != item["original"]:
            skipped += 1
            continue
        if write_text(path, item["target"]) and read_text(path) == item["target"]:
            changed += 1
        else:
            skipped += 1
    return {
        "applied": changed > 0,
        "changed": changed,
        "skipped": skipped,
        "plan": plan,
        "message": f"Applied latency affinity to {changed} device IRQ(s); {skipped} unchanged or unsupported.",
    }


def restore_irq_affinity(state: dict[str, Any]) -> dict[str, int]:
    """Restore only IRQ affinities still equal to FLASH's recorded assignment."""
    records = state.get("irq_affinity", []) if isinstance(state, dict) else []
    restored = skipped = 0
    for item in records:
        if not isinstance(item, dict):
            continue
        path = Path(str(item.get("path", "")))
        if not str(path).startswith(str(PROC_IRQ_ROOT) + "/") or not path.is_file():
            skipped += 1
            continue
        if read_text(path) != str(item.get("applied", "")):
            skipped += 1
            continue
        original = str(item.get("original", ""))
        try:
            cpus = parse_cpu_set(original)
            if not cpus:
                skipped += 1
                continue
        except ValueError:
            skipped += 1
            continue
        if write_text(path, original) and parse_cpu_set(read_text(path)) == cpus:
            restored += 1
        else:
            skipped += 1
    return {"restored": restored, "skipped": skipped}


def reserved_io_cpus(inventory: list[dict[str, Any]] | None = None) -> set[int]:
    """Return CPUs reserved by explicitly narrowed audio/GPU/USB/NIC IRQ masks."""
    inventory = inventory if inventory is not None else read_irq_inventory()
    online = set(parse_cpu_set(read_text(CPU_ROOT / "online")))
    reserved: set[int] = set()
    for item in inventory:
        if item.get("category") not in {"audio", "gpu", "usb", "network"}:
            continue
        try:
            affinity = set(parse_cpu_set(str(item.get("affinity", ""))))
        except ValueError:
            continue
        if len(affinity) == 1 and affinity < online:
            reserved |= affinity
    return reserved


def parse_proc_stat_line(raw: str) -> dict[str, Any] | None:
    """Extract stable process fields from /proc/[pid]/stat."""
    match = re.match(r"^\d+\s+\((.*)\)\s+(.*)$", raw)
    if not match:
        return None
    fields = match.group(2).split()
    if len(fields) <= 36:
        return None
    try:
        return {
            "state": fields[0],
            "priority": int(fields[15]),
            "nice": int(fields[16]),
            "threads": int(fields[17]),
            "start_time": fields[19],
            "processor": int(fields[36]),
        }
    except (ValueError, IndexError):
        return None


def process_thread_snapshot(proc_root: Path | None = None, limit: int = 200) -> list[dict[str, Any]]:
    """Expose process/thread placement and niceness for a VAIN-Governor-like CLI view."""
    root = proc_root or PROC_ROOT
    processes: list[dict[str, Any]] = []
    try:
        dirs = list(root.iterdir())
    except OSError:
        return processes
    for proc_dir in dirs:
        if not proc_dir.name.isdigit():
            continue
        stat = parse_proc_stat_line(read_text(proc_dir / "stat"))
        if not stat:
            continue
        comm = read_text(proc_dir / "comm")
        cpus = ""
        for line in read_text(proc_dir / "status").splitlines():
            if line.startswith("Cpus_allowed_list:"):
                cpus = line.split(":", 1)[1].strip()
                break
        threads: list[dict[str, Any]] = []
        task_root = proc_dir / "task"
        try:
            task_dirs = list(task_root.iterdir())
        except OSError:
            task_dirs = []
        for task_dir in task_dirs:
            if not task_dir.name.isdigit():
                continue
            thread_stat = parse_proc_stat_line(read_text(task_dir / "stat"))
            if not thread_stat:
                continue
            threads.append({
                "tid": int(task_dir.name),
                "state": thread_stat["state"],
                "priority": thread_stat["priority"],
                "nice": thread_stat["nice"],
                "processor": thread_stat["processor"],
            })
        processes.append({
            "pid": int(proc_dir.name),
            "name": comm,
            "state": stat["state"],
            "priority": stat["priority"],
            "nice": stat["nice"],
            "threads": len(threads),
            "processor": stat["processor"],
            "cpu_affinity": cpus,
            "thread_details": threads,
        })
    return sorted(processes, key=lambda item: (item["name"].lower(), item["pid"]))[:max(1, limit)]



def save_tuner_state(state: dict[str, Any]) -> bool:
    """Atomically persist the original settings and per-thread restoration data."""
    temporary = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(STATE_FILE)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def maximum_frequency_lock_requested() -> bool:
    """Return whether the administrator requested a persistent maximum-frequency floor."""
    return os.environ.get("FLASH_CPU_MAX_FREQUENCY_LOCK", "0").strip().lower() in {
        "1", "true", "yes", "on",
    }


def apply_maximum_performance_limits(
    state: dict[str, Any], lock_minimum: bool | None = None,
) -> dict[str, Any]:
    """Raise software ceilings and optionally pin policy minimums to the reported maximum."""
    if lock_minimum is None:
        lock_minimum = maximum_frequency_lock_requested()
    lock_minimum = bool(lock_minimum)
    empty_lock = {
        "requested": lock_minimum, "enabled": False, "applied": [],
        "skipped": [], "message": "Maximum-frequency lock is not enabled.",
    }
    if state.get("manager") != "none":
        skipped = ["FLASH does not own the active CPU power policy."]
        return {
            "applied": [], "skipped": skipped,
            "frequency_lock": {
                **empty_lock, "skipped": skipped,
                "message": "Maximum-frequency lock was not applied because another power manager owns CPU policy.",
            },
            "message": "Maximum CPU ceilings were not changed because FLASH does not own the active policy.",
        }

    limits = state.setdefault("performance_limits", {})
    if not isinstance(limits, dict):
        limits = {}
        state["performance_limits"] = limits
    policy_max_records = limits.setdefault("policy_max_freq", {})
    if not isinstance(policy_max_records, dict):
        policy_max_records = {}
        limits["policy_max_freq"] = policy_max_records
    policy_min_records = limits.setdefault("policy_min_freq", {})
    if not isinstance(policy_min_records, dict):
        policy_min_records = {}
        limits["policy_min_freq"] = policy_min_records

    applied: list[str] = []
    skipped: list[str] = []
    lock_applied: list[str] = []
    lock_skipped: list[str] = []

    def apply_limit(key: str, path: Path, target: str) -> bool:
        current = read_text(path)
        if not current.isdigit() or not target.isdigit():
            skipped.append(f"{path}: unavailable or non-numeric")
            return False
        record = limits.get(key)
        if not isinstance(record, dict) or record.get("path") != str(path):
            record = {"path": str(path), "original": current, "applied": None}
            limits[key] = record
        record["applied"] = target
        if not save_tuner_state(state):
            skipped.append(f"{path}: rollback state could not be saved")
            return False
        if current == target:
            applied.append(str(path))
            return True
        if write_text(path, target) and read_text(path) == target:
            applied.append(str(path))
            return True
        record["applied"] = None
        save_tuner_state(state)
        skipped.append(f"{path}: kernel rejected or did not retain the requested value")
        return False

    def apply_policy_limit(
        records: dict[str, Any], record_bucket: str, policy: Path, path: Path, target: str,
    ) -> bool:
        current = read_text(path)
        if not current.isdigit() or not target.isdigit():
            skipped.append(f"{path}: unavailable or non-numeric")
            if record_bucket == "policy_min_freq":
                lock_skipped.append(f"{path}: minimum-frequency control is unavailable")
            return False
        record = records.get(str(policy))
        if not isinstance(record, dict) or record.get("path") != str(path):
            record = {"path": str(path), "original": current, "applied": None}
            records[str(policy)] = record
        record["applied"] = target
        if not save_tuner_state(state):
            skipped.append(f"{path}: rollback state could not be saved")
            if record_bucket == "policy_min_freq":
                lock_skipped.append(f"{path}: rollback state could not be saved")
            return False
        if current == target or (write_text(path, target) and read_text(path) == target):
            applied.append(str(path))
            if record_bucket == "policy_min_freq":
                lock_applied.append(str(path))
            return True
        record["applied"] = None
        save_tuner_state(state)
        message = f"{path}: kernel rejected or did not retain the requested value"
        skipped.append(message)
        if record_bucket == "policy_min_freq":
            lock_skipped.append(message)
        return False

    intel_max = INTEL_PSTATE_ROOT / "max_perf_pct"
    intel_max_ready = True
    if intel_max.is_file():
        intel_max_ready = apply_limit("intel_pstate_max_perf_pct", intel_max, "100")
        intel_max_ready = intel_max_ready and read_text(intel_max) == "100"

    intel_min = INTEL_PSTATE_ROOT / "min_perf_pct"
    if lock_minimum and intel_min.is_file():
        if intel_max_ready:
            if apply_limit("intel_pstate_min_perf_pct", intel_min, "100"):
                lock_applied.append(str(intel_min))
            else:
                lock_skipped.append(f"{intel_min}: kernel rejected or did not retain the 100% minimum")
        else:
            lock_skipped.append(f"{intel_min}: maximum performance ceiling could not be set to 100%")

    for policy in policy_dirs():
        cpu_max = read_text(policy / "cpuinfo_max_freq")
        scaling_max = policy / "scaling_max_freq"
        max_ready = False
        if cpu_max.isdigit() and scaling_max.is_file():
            max_ready = apply_policy_limit(
                policy_max_records, "policy_max_freq", policy, scaling_max, cpu_max
            )
            max_ready = max_ready and read_text(scaling_max) == cpu_max

        if lock_minimum:
            scaling_min = policy / "scaling_min_freq"
            if cpu_max.isdigit() and scaling_min.is_file():
                if max_ready:
                    if not apply_policy_limit(
                        policy_min_records, "policy_min_freq", policy, scaling_min, cpu_max
                    ):
                        lock_skipped.append(f"{scaling_min}: maximum operating point was not accepted")
                else:
                    lock_skipped.append(f"{scaling_min}: maximum ceiling unavailable; minimum was left unchanged")
            elif not scaling_min.is_file():
                lock_skipped.append(f"{scaling_min}: minimum-frequency control is not exposed")

    lock_enabled = bool(lock_minimum and lock_applied)
    lock_message = (
        f"Maximum-frequency floor lock applied to {len(lock_applied)} control(s). "
        "Normal governor scaling is constrained; hardware, thermal, current, firmware and platform limits can still reduce clock speed."
        if lock_enabled else
        (
            "Maximum-frequency floor lock was requested, but no supported minimum-frequency control accepted the request."
            if lock_minimum else
            "Maximum-frequency floor lock is disabled; CPUs may downclock at idle."
        )
    )
    frequency_lock = {
        "requested": lock_minimum,
        "enabled": lock_enabled,
        "applied": lock_applied,
        "skipped": lock_skipped,
        "message": lock_message,
    }
    return {
        "applied": applied,
        "skipped": skipped,
        "frequency_lock": frequency_lock,
        "message": (
            f"Maximum CPU software ceilings applied to {len(applied)} exposed control(s). "
            + lock_message + " Firmware and hardware safety limits remain authoritative."
            if applied else
            "No writable maximum CPU performance ceiling was exposed; no firmware or hardware limits were changed. "
            + lock_message
        ),
    }


def restore_maximum_performance_limits(state: dict[str, Any]) -> list[str]:
    """Restore FLASH-owned frequency limits; lower minimums before restoring maximum ceilings."""
    limits = state.get("performance_limits", {})
    if not isinstance(limits, dict):
        return []
    restored: list[str] = []

    def restore_record(record: Any, allowed: set[Path]) -> None:
        if not isinstance(record, dict):
            return
        try:
            path = Path(str(record.get("path", "")))
        except (TypeError, ValueError):
            return
        if path not in allowed:
            return
        original = str(record.get("original", ""))
        applied_value = str(record.get("applied", ""))
        if not original.isdigit() or not applied_value.isdigit():
            return
        if read_text(path) == applied_value and write_text(path, original) and read_text(path) == original:
            restored.append(str(path))

    # Restore minimum requests first so the original maximum can be lowered safely.
    intel_min = INTEL_PSTATE_ROOT / "min_perf_pct"
    restore_record(limits.get("intel_pstate_min_perf_pct"), {intel_min})
    for policy in policy_dirs():
        record = limits.get("policy_min_freq", {}).get(str(policy), {})
        restore_record(record, {policy / "scaling_min_freq"})

    intel_max = INTEL_PSTATE_ROOT / "max_perf_pct"
    restore_record(limits.get("intel_pstate_max_perf_pct"), {intel_max})
    for policy in policy_dirs():
        record = limits.get("policy_max_freq", {}).get(str(policy), {})
        restore_record(record, {policy / "scaling_max_freq"})
    return restored

def tune_desktop_thread_scheduling(
    proc_root: Path | None = None, target_nice: int = DESKTOP_THREAD_NICE,
) -> dict[str, Any]:
    """Apply a reversible, non-real-time priority boost only to DWM/Picom threads."""
    if os.geteuid() != 0:
        return {
            "adjusted_threads": 0, "tracked_threads": 0,
            "message": "Desktop thread priority tuning requires the root CPU service.",
        }
    if target_nice < -10 or target_nice > 0:
        raise ValueError("target_nice must be between -10 and 0")
    try:
        if STATE_FILE.exists():
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if not isinstance(state, dict):
                raise ValueError("saved tuner state is not an object")
        else:
            state = snapshot_settings()
    except (OSError, json.JSONDecodeError, ValueError):
        return {
            "adjusted_threads": 0, "tracked_threads": 0,
            "message": "Saved tuner state is unreadable; desktop priorities were not changed.",
        }
    state.setdefault("thread_nice", [])
    existing = state.get("thread_nice", [])
    if not isinstance(existing, list):
        existing = []
    live = discover_desktop_threads(proc_root)
    live_keys = {
        (item["pid"], item["tid"], item["process_start"], item["thread_start"])
        for item in live
    }
    retained = [
        item for item in existing
        if isinstance(item, dict) and
        (item.get("pid"), item.get("tid"), item.get("process_start"), item.get("thread_start")) in live_keys
    ]
    tracked_keys = {
        (item.get("pid"), item.get("tid"), item.get("process_start"), item.get("thread_start"))
        for item in retained
    }
    adjusted = 0
    added = 0
    for thread in live:
        key = (
            thread["pid"], thread["tid"],
            thread["process_start"], thread["thread_start"],
        )
        if key in tracked_keys:
            continue
        current = int(thread["current_nice"])
        record = {
            "pid": thread["pid"],
            "tid": thread["tid"],
            "process": thread["process"],
            "process_start": thread["process_start"],
            "thread_start": thread["thread_start"],
            "original_nice": current,
            "applied_nice": target_nice if current > target_nice else None,
        }
        added += 1
        retained.append(record)
    state["thread_nice"] = retained
    if added and not save_tuner_state(state):
        return {
            "adjusted_threads": 0, "tracked_threads": len(retained),
            "message": "Could not save priority rollback state; no thread priorities were changed.",
        }
    for record in retained:
        if record.get("applied_nice") != target_nice:
            continue
        key = (
            record.get("pid"), record.get("tid"),
            record.get("process_start"), record.get("thread_start"),
        )
        if key not in live_keys:
            continue
        # Apply only entries first discovered in this cycle. Existing threads
        # are not repeatedly reniced, so later user priority choices are respected.
        if key not in {
            (item.get("pid"), item.get("tid"), item.get("process_start"), item.get("thread_start"))
            for item in existing if isinstance(item, dict)
        }:
            try:
                os.setpriority(os.PRIO_PROCESS, int(record["tid"]), target_nice)
                adjusted += 1
            except (OSError, ProcessLookupError):
                record["applied_nice"] = None
    if added:
        save_tuner_state(state)
    if adjusted:
        message = f"Raised {adjusted} DWM/Picom thread(s) to nice {target_nice}; normal scheduler policy retained."
    elif live:
        message = "DWM/Picom threads inspected; no priority changes were needed or permitted."
    else:
        message = "No DWM/Picom threads detected; scheduler will inspect new sessions automatically."
    return {
        "adjusted_threads": adjusted,
        "tracked_threads": len(retained),
        "message": message,
    }


def restore_desktop_thread_scheduling(
    state: dict[str, Any] | None = None, proc_root: Path | None = None,
) -> dict[str, int]:
    """Restore only priorities still equal to FLASH's value on the same live threads."""
    if state is None:
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"restored_threads": 0, "skipped_threads": 0}
    records = state.get("thread_nice", []) if isinstance(state, dict) else []
    restored = skipped = 0
    for record in records:
        if not isinstance(record, dict) or record.get("applied_nice") is None:
            continue
        if not thread_identity_is_live(record, proc_root):
            skipped += 1
            continue
        try:
            current = os.getpriority(os.PRIO_PROCESS, int(record["tid"]))
            if current != int(record["applied_nice"]):
                skipped += 1
                continue
            os.setpriority(
                os.PRIO_PROCESS, int(record["tid"]), int(record["original_nice"])
            )
            restored += 1
        except (OSError, KeyError, TypeError, ValueError, ProcessLookupError):
            skipped += 1
    return {"restored_threads": restored, "skipped_threads": skipped}


def restore_settings() -> list[str]:
    if not STATE_FILE.exists():
        return ["No saved original settings were found."]
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ["Saved state is unreadable; no settings were changed."]
    messages: list[str] = []
    restored_hwp = restore_hwp_dynamic_boost(state)
    if restored_hwp:
        messages.append("Restored the original Intel HWP dynamic-boost state.")
    restored_limits = restore_maximum_performance_limits(state)
    if restored_limits:
        messages.append(f"Restored {len(restored_limits)} original CPU maximum-performance limit(s).")
    if restore_turbo_boost(state):
        messages.append("Restored the original CPU turbo-permission state.")
    irq_restore = restore_irq_affinity(state)
    if irq_restore["restored"]:
        messages.append(f"Restored {irq_restore['restored']} device IRQ affinity assignment(s).")
    thread_restore = restore_desktop_thread_scheduling(state)
    if thread_restore["restored_threads"]:
        messages.append(
            f"Restored original nice values for {thread_restore['restored_threads']} DWM/Picom thread(s)."
        )
    if state.get("manager") == "power-profiles":
        original = state.get("power_profile", "")
        if original and run_power_profile(original):
            messages.append(f"Restored power profile: {original}")
    elif state.get("manager") != "none":
        messages.append(
            f"{state.get('manager')} owned CPU policy; FLASH left its governor settings untouched."
        )
    elif manager_state() != "none":
        messages.append(
            f"{manager_state()} became active; FLASH skipped restoring CPU policy to avoid overwriting it."
        )
    else:
        for raw_path, values in state.get("policies", {}).items():
            policy = Path(raw_path)
            if not str(policy).startswith(str(SYS_CPUFREQ_ROOT / "policy")):
                continue
            for key, filename in (
                ("governor", "scaling_governor"),
                ("epp", "energy_performance_preference"),
            ):
                value = values.get(key, "")
                target = policy / filename
                if value and target.exists() and write_text(target, value):
                    messages.append(f"Restored {policy.name} {key}: {value}")
    original_swappiness = state.get("swappiness", "")
    if str(original_swappiness).isdigit() and SYSCTL_SWAPPINESS.exists():
        if write_text(SYSCTL_SWAPPINESS, str(original_swappiness)):
            messages.append(f"Restored vm.swappiness: {original_swappiness}")
    try:
        STATE_FILE.unlink()
    except OSError:
        pass
    return messages or ["No restorable CPU, power-profile, or swap settings were exposed."]


def write_limits(
    cpu_threads: int,
    available_kib: int,
    gpu: dict[str, Any],
    swap: dict[str, Any] | None = None,
    target_swappiness: int | None = None,
    topology: dict[str, Any] | None = None,
    cpu_capabilities: dict[str, Any] | None = None,
    cache_topology: dict[str, Any] | None = None,
    numa_topology: dict[str, Any] | None = None,
) -> int:
    # Under high dedicated-VRAM pressure, leave one additional slot free for
    # GPU-heavy applications. This is a conservative scheduling hint only.
    jobs = calculate_parallel_jobs(
        cpu_threads, available_kib, bool(gpu.get("pressure"))
    )
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    total_gib = available_kib / 1024 / 1024
    swap = swap or {}
    topology = topology or discover_cpu_topology()
    director_env = build_thread_director_environment(
        topology, jobs, cpu_capabilities, cache_topology, numa_topology
    )
    lines = [
        f"FLASH_CPU_THREADS={max(1, cpu_threads)}",
        f"FLASH_PARALLEL_JOBS={jobs}",
        f"FLASH_RAM_AVAILABLE_GIB={total_gib:.2f}",
        f"FLASH_GPU_MEMORY_PRESSURE={1 if gpu.get('pressure') else 0}",
        f"FLASH_SWAP_ACTIVE={1 if swap.get('active') else 0}",
        f"FLASH_SWAP_KIND={swap.get('kind', 'none')}",
        f"FLASH_SWAPPINESS_TARGET={target_swappiness if target_swappiness is not None else -1}",
        f"MAKEFLAGS=-j{jobs}",
        f"OMP_NUM_THREADS={jobs}",
        f"OPENBLAS_NUM_THREADS={jobs}",
        f"NUMEXPR_NUM_THREADS={jobs}",
        *[f"{key}={value}" for key, value in director_env.items()],
    ]
    temporary = LIMITS_FILE.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o644)
    temporary.replace(LIMITS_FILE)
    return jobs


def collect_status() -> dict[str, Any]:
    memory = memory_info()
    gpu = detect_gpu_memory()
    swap = detect_swap()
    current_swappiness = read_text(SYSCTL_SWAPPINESS)
    available_percent = (
        memory["available_kib"] / memory["total_kib"] * 100
        if memory["total_kib"] else 0.0
    )
    target_swappiness = choose_swappiness(
        swap["kind"], available_percent, temperature_celsius(),
        bool(swap.get("zram_preferred")), bool(swap.get("zswap_enabled")),
    )
    numa_topology = discover_numa_topology()
    cpu_topology = discover_cpu_topology()
    policies = []
    for policy in policy_dirs():
        policies.append({
            "name": policy.name,
            "driver": read_text(policy / "scaling_driver") or "unavailable",
            "governor": read_text(policy / "scaling_governor") or "unavailable",
            "available_governors": available_values(policy / "scaling_available_governors"),
            "epp": read_text(policy / "energy_performance_preference") or "unavailable",
            "available_epp": available_values(policy / "energy_performance_available_preferences"),
            "max_frequency_khz": read_text(policy / "cpuinfo_max_freq") or "unavailable",
            "scaling_max_frequency_khz": read_text(policy / "scaling_max_freq") or "unavailable",
            "minimum_frequency_khz": read_text(policy / "scaling_min_freq") or "unavailable",
            "scaling_min_frequency_khz": read_text(policy / "scaling_min_freq") or "unavailable",
            "current_frequency_khz": read_text(policy / "scaling_cur_freq") or "unavailable",
            "frequency_floor_locked": (
                read_text(policy / "scaling_min_freq") != ""
                and read_text(policy / "scaling_min_freq") == read_text(policy / "scaling_max_freq")
            ),
        })
    return {
        "version": VERSION,
        "power_source": "AC" if is_on_ac_power() else "battery",
        "cpu_threads_online": online_cpu_count(),
        "load_per_thread": round(load_per_core(), 2),
        "temperature_c": temperature_celsius(),
        "memory": memory,
        "gpu_memory": gpu,
        "swap": swap,
        "swappiness": {
            "current": int(current_swappiness) if current_swappiness.isdigit() else None,
            "target": target_swappiness,
            "kernel_interface": str(SYSCTL_SWAPPINESS),
        },
        "policies": policies,
        "turbo": turbo_status(),
        "hwp_dynamic_boost": hwp_dynamic_boost_status(),
        "cpu_topology": cpu_topology,
        "numa_topology": numa_topology,
        "cpu_capabilities": detect_cpu_capabilities(),
        "cpu_cache": discover_cpu_cache_topology(),
        "cpu_driver_controls": collect_cpu_driver_status(),
        "intel_pstate_max_perf_pct": read_text(INTEL_PSTATE_ROOT / "max_perf_pct") or "unavailable",
        "intel_pstate_min_perf_pct": read_text(INTEL_PSTATE_ROOT / "min_perf_pct") or "unavailable",
        "maximum_frequency_lock": {
            "requested": maximum_frequency_lock_requested(),
            "intel_pstate_locked": (
                read_text(INTEL_PSTATE_ROOT / "min_perf_pct") == "100"
                and read_text(INTEL_PSTATE_ROOT / "max_perf_pct") == "100"
            ),
            "policy_count": len(policies),
            "locked_policy_count": sum(1 for item in policies if item["frequency_floor_locked"]),
            "policies": [
                {"name": item["name"], "locked": item["frequency_floor_locked"],
                 "minimum_khz": item["minimum_frequency_khz"],
                 "maximum_khz": item["scaling_max_frequency_khz"]}
                for item in policies
            ],
            "note": "The minimum-performance request prevents ordinary governor downclocking where supported. Firmware, electrical, thermal and hardware protection can still reduce frequency.",
        },
        "memory_speed": detect_memory_speed(),
        "interrupts": read_irq_inventory(),
        "manager": manager_state(),
        "recommended_parallel_jobs": calculate_parallel_jobs(
            online_cpu_count(), memory["available_kib"], bool(gpu.get("pressure"))
        ),
    }


def rebase_policy_snapshot_after_takeover(state: dict[str, Any]) -> bool:
    """Capture CPU policy values after an external manager has been stopped, before FLASH writes."""
    if state.get("manager") == "none":
        return False
    state["policies"] = {}
    for policy in policy_dirs():
        state["policies"][str(policy)] = {
            "governor": read_text(policy / "scaling_governor"),
            "epp": read_text(policy / "energy_performance_preference"),
        }
    state["performance_limits"] = {}
    hwp_info = hwp_dynamic_boost_info()
    if hwp_info:
        current_hwp = read_text(Path(hwp_info["path"]))
        state["hwp_dynamic_boost"] = {
            "path": hwp_info["path"], "original": current_hwp, "applied": None,
        } if current_hwp in (hwp_info["enabled_value"], hwp_info["disabled_value"]) else None
    else:
        state["hwp_dynamic_boost"] = None
    turbo_info = turbo_control_info()
    if turbo_info:
        current = read_text(Path(turbo_info["path"]))
        if current in (turbo_info["enabled_value"], turbo_info["disabled_value"]):
            state["turbo"] = {
                "path": turbo_info["path"],
                "kind": turbo_info["kind"],
                "original": current,
                "applied": None,
            }
    state["manager"] = "none"
    state["power_profile"] = ""
    return save_tuner_state(state)


def apply_tuning() -> dict[str, Any]:
    status = collect_status()
    on_ac = status["power_source"] == "AC"
    temp = status["temperature_c"]
    memory = status["memory"]
    low_memory = bool(
        memory["total_kib"] and
        (memory["available_kib"] < 1024 * 1024 or
         memory["available_kib"] / memory["total_kib"] < 0.15)
    )
    busy = status["load_per_thread"] >= 0.60
    manager = status["manager"]
    messages: list[str] = []

    target_swappiness = status["swappiness"]["target"]
    jobs = write_limits(
        status["cpu_threads_online"], memory["available_kib"],
        status["gpu_memory"], status["swap"], target_swappiness,
        status["cpu_topology"], status["cpu_capabilities"], status["cpu_cache"],
        status["numa_topology"],
    )
    scheduling = tune_desktop_thread_scheduling()
    messages.append(scheduling["message"])
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.is_file() else snapshot_settings()
        if manager == "none" and state.get("manager") != "none":
            if rebase_policy_snapshot_after_takeover(state):
                messages.append("Rebased original CPU settings after FLASH took exclusive power-policy ownership.")
            else:
                messages.append("Could not save the post-takeover CPU baseline; all CPU policy writes and boost changes are being skipped.")
                manager = "baseline-save-failed"
        if manager == "none":
            maximum_limits = apply_maximum_performance_limits(
                state, lock_minimum=maximum_frequency_lock_requested()
            )
            messages.append(maximum_limits["message"])
        turbo = apply_turbo_boost(state, temp, manager)
        messages.append(turbo["message"])
        hwp_dynamic = apply_hwp_dynamic_boost(state, manager)
        messages.append(hwp_dynamic["message"])
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        turbo = {"enabled": False, "message": f"Turbo policy skipped safely: {type(exc).__name__}: {exc}"}
        messages.append(turbo["message"])

    if manager == "tlp":
        messages.append(
            "TLP is active; FLASH will not fight or disable it. Configure TLP's CPU policy for performance "
            "to make TLP-managed governor settings match the FLASH performance target."
        )
    elif manager == "power-profiles":
        target = choose_power_profile(available_power_profiles())
        if target and run_power_profile(target):
            messages.append("Power profile set to performance; balanced and power-saver profiles are never requested.")
        else:
            messages.append(
                "Power Profiles daemon is active but does not expose an applicable performance profile; "
                "FLASH refuses to fall back to balanced or power-saver."
            )
    elif manager != "none":
        messages.append(
            f"{manager} is active; direct CPUFreq writes skipped to avoid competing with its policy."
        )
    else:
        changed = 0
        for policy in policy_dirs():
            governors = available_values(policy / "scaling_available_governors")
            target_governor = choose_cpu_policy(
                governors, on_ac, busy, temp, low_memory
            )
            if target_governor:
                governor_path = policy / "scaling_governor"
                if read_text(governor_path) == target_governor:
                    changed += 1
                elif write_text(governor_path, target_governor) and read_text(governor_path) == target_governor:
                    changed += 1
            epp_path = policy / "energy_performance_preference"
            epp_target = choose_epp(
                available_values(policy / "energy_performance_available_preferences"),
                on_ac, busy, temp,
            )
            if epp_target and epp_path.exists() and read_text(epp_path) != epp_target:
                write_text(epp_path, epp_target)
        messages.append(
            f"Updated {changed} CPUFreq policy/policies."
            if changed else "No writable CPUFreq governor interface found; telemetry and thread limits updated."
        )

    if target_swappiness is not None:
        current_swappiness = read_text(SYSCTL_SWAPPINESS)
        if current_swappiness != str(target_swappiness):
            if write_text(SYSCTL_SWAPPINESS, str(target_swappiness)):
                messages.append(
                    f"vm.swappiness adjusted from {current_swappiness or 'unknown'} "
                    f"to {target_swappiness} for {status['swap']['kind']} swap."
                )
            else:
                messages.append("Swap detected, but vm.swappiness is not writable; existing swap configuration was left unchanged.")
        else:
            messages.append(
                f"vm.swappiness already optimal at {target_swappiness} for {status['swap']['kind']} swap."
            )
    else:
        messages.append(
            "No active swap device detected; swap configuration and vm.swappiness were left unchanged."
        )

    if temp is not None and temp >= 85:
        messages.append(
            f"Thermal safeguard active ({temp:.1f} C): FLASH keeps its performance request; "
            "kernel, firmware and hardware thermal throttling remain authoritative."
        )
    if low_memory:
        messages.append("Low-memory safeguard active: parallel job count reduced.")
    if status["gpu_memory"]["pressure"]:
        messages.append("GPU VRAM usage is high; one parallel-job slot was reserved. GPU clocks and allocations remain driver-managed.")
    status["recommended_parallel_jobs"] = jobs
    status["thread_scheduling"] = scheduling
    status["turbo"] = turbo
    status["actions"] = messages
    return status


def load_vain_viewer_core() -> Any | None:
    """Load the portable, privacy-redacting hardware parser shipped beside FLASH."""
    core_path = Path(__file__).resolve().with_name("flash_vain_viewer_core.py")
    if not core_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("flash_vain_viewer_core", core_path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def collect_hardware_report() -> dict[str, Any]:
    """Read CPU, hybrid topology, DIMM and BIOS telemetry without changing hardware."""
    core = load_vain_viewer_core()
    if core is None:
        return {
            "available": False,
            "message": "flash_vain_viewer_core.py is missing; reinstall FLASH to restore the hardware viewer.",
        }

    cpuinfo_text = core.redact_cpuinfo(read_text(Path("/proc/cpuinfo")))
    cpu_info = core.parse_cpuinfo(cpuinfo_text)
    platform = core.identify_cpu_platform(cpu_info)
    memory = memory_info()
    topology = discover_cpu_topology()
    dimms: list[dict[str, str]] = []
    bios: list[dict[str, Any]] = []
    processors: list[dict[str, Any]] = []
    dmi_source = "unavailable"
    dmidecode = shutil.which("dmidecode")
    if dmidecode:
        try:
            result = subprocess.run(
                [dmidecode, "--type", "bios", "--type", "processor", "--type", "memory"],
                capture_output=True, text=True, timeout=10, check=False,
            )
            if result.returncode == 0:
                dmi_source = "SMBIOS/dmidecode"
                sections = core.parse_dmi_sections(result.stdout)
                dimms = core.extract_dimm_records(result.stdout)
                for section in sections:
                    fields = section.get("fields", {})
                    if section.get("type_id") == 0:
                        bios.append({
                            "vendor": fields.get("Vendor", "Not exposed"),
                            "version": fields.get("Version", "Not exposed"),
                            "release_date": fields.get("Release Date", "Not exposed"),
                            "rom_size": fields.get("ROM Size", "Not exposed"),
                        })
                    elif section.get("type_id") == 4:
                        processors.append({
                            "socket": fields.get("Socket Designation", "Not exposed"),
                            "manufacturer": fields.get("Manufacturer", "Not exposed"),
                            "version": fields.get("Version", "Not exposed"),
                            "current_speed": fields.get("Current Speed", "Not exposed"),
                            "max_speed": fields.get("Max Speed", "Not exposed"),
                            "core_count": fields.get("Core Count", "Not exposed"),
                            "enabled_core_count": fields.get("Core Enabled", "Not exposed"),
                            "thread_count": fields.get("Thread Count", "Not exposed"),
                        })
        except (OSError, subprocess.TimeoutExpired):
            dmi_source = "dmidecode-error"

    meminfo_text = read_text(Path("/proc/meminfo"))
    return {
        "available": True,
        "cpu": cpu_info,
        "platform": platform,
        "topology": topology,
        "cpu_capabilities": detect_cpu_capabilities(),
        "cpu_cache": discover_cpu_cache_topology(),
        "cpu_policies": [
            {
                "name": policy.name,
                "driver": read_text(policy / "scaling_driver") or "unavailable",
                "governor": read_text(policy / "scaling_governor") or "unavailable",
                "epp": read_text(policy / "energy_performance_preference") or "unavailable",
                "current_frequency_khz": read_text(policy / "scaling_cur_freq") or "unavailable",
                "max_frequency_khz": read_text(policy / "cpuinfo_max_freq") or "unavailable",
            }
            for policy in policy_dirs()
        ],
        "turbo": turbo_status(),
        "hwp_dynamic_boost": hwp_dynamic_boost_status(),
        "cpu_driver_controls": collect_cpu_driver_status(),
        "numa_topology": discover_numa_topology(),
        "memory": {
            **memory,
            "generation": core.infer_memory_generation(dimms),
            "configured_speed_mts": detect_memory_speed().get("configured_mts"),
            "formatted_total": core.format_bytes(memory.get("total_kib", 0) * 1024),
            "formatted_available": core.format_bytes(memory.get("available_kib", 0) * 1024),
            "meminfo_fields": core.parse_meminfo(meminfo_text),
        },
        "dimm_modules": dimms,
        "smbios_processors": processors,
        "bios": bios,
        "dmi_source": dmi_source,
        "kernel_command_line": core.redact_kernel_cmdline(read_text(Path("/proc/cmdline"))),
        "privacy": {
            "serial_numbers": "redacted before parsing",
            "system_uuid": "not collected",
            "asset_tags": "redacted before parsing",
            "raw_dmi_dump": "not returned",
        },
    }


def print_status(status: dict[str, Any]) -> None:
    print(json.dumps(status, indent=2, sort_keys=True))


def signal_handler(_signum: int, _frame: Any) -> None:
    global STOP
    STOP = True




def systemd_notify(message: str) -> bool:
    """Send an sd_notify datagram without adding a Python package dependency."""
    address = os.environ.get("NOTIFY_SOCKET", "")
    if not address:
        return False
    if address.startswith("@"):
        address = "\0" + address[1:]
    try:
        import socket
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as connection:
            connection.connect(address)
            connection.sendall(message.encode("utf-8"))
        return True
    except OSError:
        return False


def recover_runtime_state() -> list[str]:
    """Roll back FLASH-owned runtime knobs and take a fresh recovery baseline."""
    messages = restore_settings()
    snapshot_settings(force=True)
    return messages


def run_daemon(interval: int) -> int:
    if os.geteuid() != 0:
        log("The daemon must run as root. Start it through systemd.")
        return 1
    snapshot_settings()
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    systemd_notify("READY=1\nSTATUS=FLASH maximum-performance CPU and hybrid scheduler tuner ready")
    log(f"Maximum-performance tuner {VERSION} started; polling every {interval}s.")
    consecutive_failures = 0
    try:
        while not STOP:
            try:
                status = apply_tuning()
                consecutive_failures = 0
                cpu = status["cpu_threads_online"]
                ram = status["memory"]["available_kib"] / 1024 / 1024
                governor = ",".join(
                    sorted({p["governor"] for p in status["policies"]})
                ) or status["manager"]
                topology = status.get("cpu_topology", {})
                memory_speed = status.get("memory_speed", {}).get("configured_mts")
                log(
                    f"power={status['power_source']} cpu_threads={cpu} "
                    f"governor={governor} architecture={topology.get('architecture', 'unknown')} "
                    f"physical_cores={topology.get('physical_core_count', 'unknown')} "
                    f"SMT={int(bool(topology.get('smt_enabled')))} "
                    f"RAM_available={ram:.2f}GiB "
                    f"RAM_configured_MTs={memory_speed or 'unknown'} "
                    f"swap={status['swap']['kind']} "
                    f"turbo={status.get('turbo', {}).get('enabled', 'unknown')} "
                    f"build_jobs={status['recommended_parallel_jobs']}"
                )
                systemd_notify("STATUS=FLASH tuning healthy")
            except Exception as exc:
                consecutive_failures += 1
                log(
                    f"Cycle failed safely ({consecutive_failures}/3): "
                    f"{type(exc).__name__}: {exc}"
                )
                if consecutive_failures >= 3:
                    log("Starting automatic recovery: restoring FLASH-owned runtime changes and re-baselining.")
                    try:
                        for message in recover_runtime_state():
                            log(message)
                        consecutive_failures = 0
                        log("Automatic recovery completed; tuning will retry on the next cycle.")
                    except Exception as recovery_error:
                        log(
                            f"Automatic recovery attempt failed: "
                            f"{type(recovery_error).__name__}: {recovery_error}"
                        )
                        systemd_notify("STATUS=FLASH recovery attempt failed; systemd watchdog remains active")
            for second in range(max(1, interval)):
                if STOP:
                    break
                if second % 10 == 0:
                    systemd_notify("WATCHDOG=1")
                time.sleep(1)
    finally:
        systemd_notify("STOPPING=1")
        for message in restore_settings():
            log(message)
        log("Adaptive tuner stopped; FLASH-owned runtime changes restored where still unchanged.")
    return 0


def run_integrated_tool(executable: Path, arguments: list[str], label: str) -> int:
    """Delegate a FLASH sub-tool without creating a competing policy daemon."""
    args = list(arguments)
    if args and args[0] == "--":
        args = args[1:]
    if not executable.is_file() or not os.access(executable, os.X_OK):
        print(
            f"{label} is not installed. Run the combined FLASH performance-tuner installer.",
            file=sys.stderr,
        )
        return 127
    try:
        result = subprocess.run([str(executable), *args], check=False)
        return int(result.returncode)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"{label} could not start: {exc}", file=sys.stderr)
        return 126


def run_hardware_scheduler(arguments: list[str]) -> int:
    return run_integrated_tool(
        HARDWARE_SCHEDULER_BIN, arguments, "FLASH Hardware Scheduler"
    )


def run_linux_runtime(arguments: list[str]) -> int:
    return run_integrated_tool(
        LINUX_RUNTIME_BIN, arguments, "FLASH Linux Runtime"
    )


def run_cpu_engine(arguments: list[str]) -> int:
    return run_integrated_tool(
        CPU_ENGINE_BIN, arguments, "FLASH CPU Engine"
    )


def run_mmcss(arguments: list[str]) -> int:
    return run_integrated_tool(
        PROCESS_DIRECTOR_BIN, arguments, "FLASH MMCSS process director"
    )


def run_startup_manager(arguments: list[str]) -> int:
    return run_integrated_tool(
        STARTUP_MANAGER_BIN, arguments, "FLASH Startup Manager"
    )


def run_cachyos_scheduler(arguments: list[str]) -> int:
    return run_integrated_tool(
        CACHYOS_SCHEDULER_BIN, arguments, "FLASH CachyOS Scheduler Manager"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="FLASH adaptive CPU, memory, turbo and hybrid Thread Director for Kali Linux."
    )
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("status", help="Read CPU, turbo, memory and topology telemetry")
    subparsers.add_parser("hardware", help="Show the read-only FLASH VAIN hardware inventory")
    scheduler_parser = subparsers.add_parser("scheduler", help="Run the integrated FLASH hardware-aware scheduler")
    scheduler_parser.add_argument("scheduler_args", nargs=argparse.REMAINDER)
    windows11_parser = subparsers.add_parser("windows11", help="Run the Windows 11-inspired QoS scheduler on Linux")
    windows11_parser.add_argument("windows11_args", nargs=argparse.REMAINDER)
    runtime_parser = subparsers.add_parser("runtime", help="Run FLASH boot/session and service-host compatibility tools")
    runtime_parser.add_argument("runtime_args", nargs=argparse.REMAINDER)
    cpu_engine_parser = subparsers.add_parser("cpu-engine", help="Run the unified Intel/AMD CPU capability and boost engine")
    cpu_engine_parser.add_argument("cpu_engine_args", nargs=argparse.REMAINDER)
    mmcss_parser = subparsers.add_parser("mmcss", help="Manage the MMCSS-inspired per-user multimedia/game process director")
    mmcss_parser.add_argument("mmcss_args", nargs=argparse.REMAINDER)
    startup_parser = subparsers.add_parser("startup", help="Review and reversibly tune startup applications and optional services")
    startup_parser.add_argument("startup_args", nargs=argparse.REMAINDER)
    cachyos_parser = subparsers.add_parser("cachyos", help="Manage CachyOS BORE and sched-ext scheduler backends")
    cachyos_parser.add_argument("cachyos_args", nargs=argparse.REMAINDER)
    subparsers.add_parser("apply", help="Apply supported performance policy")
    subparsers.add_parser("restore", help="Restore FLASH-owned runtime changes")
    subparsers.add_parser("takeover", help="Stop and mask competing CPU power managers; saves reversible prior states")
    subparsers.add_parser("release-takeover", help="Restore CPU power-manager states saved by FLASH takeover")
    subparsers.add_parser("processes", help="List process/thread priority, affinity and CPU placement")
    subparsers.add_parser("irq-plan", help="Inspect device IRQ affinity and print a safe latency plan")
    subparsers.add_parser("irq-restore", help="Restore FLASH-owned IRQ affinity changes")
    irq_apply_parser = subparsers.add_parser("irq-apply", help="Explicitly apply the reversible device IRQ latency profile")
    irq_apply_parser.add_argument("--profile", choices=("latency",), default="latency")
    daemon_parser = subparsers.add_parser("daemon", help="Run the auto-recovering system service")
    daemon_parser.add_argument("--interval", type=int, default=int(
        os.environ.get("FLASH_PERFORMANCE_INTERVAL", "15")
    ))
    run_parser = subparsers.add_parser("run", help="Launch an application with a process-local hybrid CPU profile")
    run_parser.add_argument(
        "--profile", choices=("responsive", "performance", "throughput", "background", "efficiency", "balanced"),
        default="throughput",
    )
    run_parser.add_argument("program", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command or "status"

    if command == "status":
        print_status(collect_status())
        return 0
    if command == "hardware":
        print_status(collect_hardware_report())
        return 0
    if command == "scheduler":
        return run_hardware_scheduler(args.scheduler_args)
    if command == "windows11":
        return run_hardware_scheduler(["windows11", *args.windows11_args])
    if command == "runtime":
        return run_linux_runtime(args.runtime_args)
    if command == "cpu-engine":
        return run_cpu_engine(args.cpu_engine_args)
    if command == "mmcss":
        return run_mmcss(args.mmcss_args)
    if command == "startup":
        return run_startup_manager(args.startup_args)
    if command == "cachyos":
        return run_cachyos_scheduler(args.cachyos_args)
    if command == "restore":
        if os.geteuid() != 0:
            print("Run restore with sudo.", file=sys.stderr)
            return 1
        for message in restore_settings():
            log(message)
        return 0
    if command == "takeover":
        result = takeover_power_managers()
        log(result["message"])
        for item in result.get("failed", []):
            log(f"ERROR: {item}")
        return 0 if result.get("ok") else 1
    if command == "release-takeover":
        result = release_power_managers()
        log(result["message"])
        for item in result.get("failed", []):
            log(f"ERROR: {item}")
        return 0 if result.get("ok") else 1
    if command == "apply":
        if os.geteuid() != 0:
            print("Run apply with sudo.", file=sys.stderr)
            return 1
        snapshot_settings()
        print_status(apply_tuning())
        return 0
    if command == "processes":
        print_status({"processes": process_thread_snapshot()})
        return 0
    if command == "irq-plan":
        inventory = read_irq_inventory()
        print_status({
            "irqbalance_active": irqbalance_active(),
            "inventory": inventory,
            "latency_plan": build_irq_affinity_plan(discover_cpu_topology(), inventory),
        })
        return 0
    if command == "irq-apply":
        if os.geteuid() != 0:
            print("Run irq-apply with sudo.", file=sys.stderr)
            return 1
        snapshot_settings()
        print_status(apply_irq_affinity(profile=args.profile))
        return 0
    if command == "irq-restore":
        if os.geteuid() != 0:
            print("Run irq-restore with sudo.", file=sys.stderr)
            return 1
        if not STATE_FILE.is_file():
            print("No saved FLASH IRQ state exists.")
            return 0
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        print_status(restore_irq_affinity(state))
        return 0
    if command == "run":
        program = list(args.program)
        if program and program[0] == "--":
            program = program[1:]
        return run_with_cpu_profile(args.profile, program)
    return run_daemon(max(5, min(args.interval, 300)))


if __name__ == "__main__":
    raise SystemExit(main())
