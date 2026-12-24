#!/usr/bin/env python3
# FLASH_HARDWARE_SCHEDULER_V1
"""FLASH hardware-aware, process-scoped scheduler for Linux.

The Linux kernel remains responsible for task scheduling, CPU frequency,
thermal limits, and accelerator command queues. FLASH discovers exposed
hardware metadata and applies opt-in process-local affinity/priority hints.
It never changes global scheduler tunables, firmware, clocks, voltages, or
vendor accelerator driver state.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import json
import math
import os
import platform
import re
import shutil
import subprocess
import time
import sys
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

VERSION = "1.2.0"
CPU_ROOT = Path("/sys/devices/system/cpu")
CPU_TYPES_ROOT = CPU_ROOT / "types"
CPU_SMT_ROOT = CPU_ROOT / "smt"
CPUFREQ_ROOT = CPU_ROOT / "cpufreq"
PROC_CPUINFO = Path("/proc/cpuinfo")
SYS_CLASS_ACCEL = Path("/sys/class/accel")
PCI_DEVICES_ROOT = Path("/sys/bus/pci/devices")
DEV_ROOT = Path("/dev")
PROC_STAT = Path("/proc/stat")
PROC_INTERRUPTS = Path("/proc/interrupts")
PROC_SOFTIRQS = Path("/proc/softirqs")
PROC_IRQ_ROOT = Path("/proc/irq")
CPU_IDLE_ROOT = CPU_ROOT
NUMA_NODE_ROOT = Path("/sys/devices/system/node")
IRQ_STATE_DIR = Path("/var/lib/flash-hardware-scheduler")
IRQ_STATE_FILE = IRQ_STATE_DIR / "irq-affinity.json"
IRQ_STATE_MARKER = "FLASH_HARDWARE_SCHEDULER_IRQ_V1"
ITMT_PATHS = (
    Path("/sys/kernel/debug/x86/sched_itmt_enabled"),
    Path("/proc/sys/kernel/sched_itmt_enabled"),
)
PROFILES = {"balanced", "interactive", "compute", "background", "idle", "ai"}

# Windows 11-inspired QoS roles mapped to Linux scheduler hints. These are
# intent profiles, not Windows APIs or hard real-time scheduling classes.
WINDOWS11_QOS_POLICIES: dict[str, dict[str, Any]] = {
    "high": {
        "windows_qos": "High", "profile": "interactive",
        "uclamp_min": 768, "uclamp_max": None,
        "description": "Foreground/latency-sensitive work; prefer kernel-reported high-capacity or preferred CPUs.",
    },
    "game": {
        "windows_qos": "High", "profile": "interactive",
        "uclamp_min": 640, "uclamp_max": None,
        "description": "Game main/render threads; prefer high-capacity CPUs without real-time policy.",
    },
    "multimedia": {
        "windows_qos": "High", "profile": "interactive",
        "uclamp_min": 512, "uclamp_max": None,
        "description": "Interactive audio/video production and playback; normal scheduler class retained.",
    },
    "medium": {
        "windows_qos": "Medium", "profile": "balanced",
        "uclamp_min": None, "uclamp_max": None,
        "description": "Normal interactive/application work; kernel balances across all allowed CPUs.",
    },
    "low": {
        "windows_qos": "Low", "profile": "background",
        "uclamp_min": None, "uclamp_max": 512,
        "description": "Background work; prefer efficiency CPUs where available and apply a moderate utilization cap.",
    },
    "utility": {
        "windows_qos": "Utility", "profile": "background",
        "uclamp_min": None, "uclamp_max": 256,
        "description": "Low-importance maintenance/indexing work; efficiency preference and a stronger utilization cap.",
    },
}

# sched_attr UCLAMP flags are bits 5 and 6 in the Linux UAPI.
SCHED_FLAG_UTIL_CLAMP_MIN = 1 << 5
SCHED_FLAG_UTIL_CLAMP_MAX = 1 << 6
SCHED_ATTR_SIZE = 56

# Linux syscall numbers for sched_setattr on the common 64-bit targets used by
# Debian/Kali. Unknown ABIs are deliberately unsupported rather than guessed.
SCHED_SETATTR_SYSCALL = {
    "x86_64": 314,
    "amd64": 314,
    "aarch64": 274,
    "arm64": 274,
    "riscv64": 274,
}


class SchedAttr(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("sched_policy", ctypes.c_uint32),
        ("sched_flags", ctypes.c_uint64),
        ("sched_nice", ctypes.c_int32),
        ("sched_priority", ctypes.c_uint32),
        ("sched_runtime", ctypes.c_uint64),
        ("sched_deadline", ctypes.c_uint64),
        ("sched_period", ctypes.c_uint64),
        ("sched_util_min", ctypes.c_uint32),
        ("sched_util_max", ctypes.c_uint32),
    ]


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return default


def parse_cpu_set(value: str) -> list[int]:
    """Parse Linux cpulist notation such as 0-3,6,8-9."""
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


def format_cpu_set(cpus: Sequence[int] | set[int]) -> str:
    values = sorted(set(int(cpu) for cpu in cpus))
    if not values:
        return ""
    output: list[str] = []
    start = previous = values[0]
    for cpu in values[1:]:
        if cpu == previous + 1:
            previous = cpu
            continue
        output.append(str(start) if start == previous else f"{start}-{previous}")
        start = previous = cpu
    output.append(str(start) if start == previous else f"{start}-{previous}")
    return ",".join(output)


def parse_cpu_info(contents: str, machine: str | None = None) -> dict[str, Any]:
    def field(name: str) -> str:
        match = re.search(rf"(?mi)^\s*{re.escape(name)}\s*:\s*(.+?)\s*$", contents)
        return match.group(1).strip() if match else ""

    vendor = field("vendor_id") or field("CPU implementer") or "unknown"
    model_name = field("model name") or field("Model") or field("Hardware") or "unknown"
    machine_name = (machine or platform.machine() or "unknown").lower()
    if vendor == "GenuineIntel":
        family = "intel-x86"
    elif vendor == "AuthenticAMD":
        family = "amd-x86"
    elif machine_name in {"aarch64", "arm64", "armv7l"}:
        family = "arm"
    elif machine_name in {"riscv64"}:
        family = "riscv"
    else:
        family = machine_name

    feature_match = re.search(r"(?mi)^\s*(?:flags|features)\s*:\s*(.+?)\s*$", contents)
    flags = set(feature_match.group(1).lower().split()) if feature_match else set()
    known = {
        "aes", "sha_ni", "vaes", "gfni", "sse", "sse2", "sse3", "ssse3",
        "sse4_1", "sse4_2", "xop", "fma", "fma4", "f16c", "bmi1", "bmi2",
        "avx", "avx2", "avx_vnni", "avx_vnni_int8", "avx_vnni_int16",
        "avx10_1", "avx10_2", "avx512f", "avx512bw", "avx512cd", "avx512dq",
        "avx512vl", "avx512vbmi", "avx512_vbmi2", "avx512_vnni",
        "avx512_bf16", "avx512_fp16", "avx512_ifma", "avx512_bitalg",
        "avx512_vpopcntdq", "amx_tile", "amx_int8", "amx_bf16", "amx_fp16",
        "amx_complex", "asimd", "neon", "asimddp", "asimdfhm", "sve", "sve2",
        "sve2p1", "sveaes", "svebitperm", "sve2sha3", "sve2sm4", "sme",
        "sme2", "sme_i16i64", "sme_f64f64",
    }
    features = sorted(flags & known)
    if "amx_tile" in flags:
        matrix_engine = "intel-amx"
    elif "sme2" in flags:
        matrix_engine = "arm-sme2"
    elif "sme" in flags:
        matrix_engine = "arm-sme"
    else:
        matrix_engine = "none-reported"
    if "avx10_2" in flags:
        vector_tier = "avx10.2"
    elif "avx10_1" in flags:
        vector_tier = "avx10.1"
    elif "avx512f" in flags:
        vector_tier = "avx512"
    elif "avx2" in flags:
        vector_tier = "avx2"
    elif "avx" in flags:
        vector_tier = "avx"
    elif "sve2" in flags:
        vector_tier = "sve2"
    elif "sve" in flags:
        vector_tier = "sve"
    elif "asimd" in flags or "neon" in flags:
        vector_tier = "neon"
    elif "sse4_2" in flags:
        vector_tier = "sse4.2"
    else:
        vector_tier = "scalar-or-unknown"

    return {
        "vendor": vendor,
        "family": family,
        "model": model_name,
        "cpu_family": field("cpu family") or "unknown",
        "model_id": field("model") or "unknown",
        "stepping": field("stepping") or "unknown",
        "microcode": field("microcode") or "unknown",
        "machine": machine_name,
        "vector_tier": vector_tier,
        "matrix_engine": matrix_engine,
        "instruction_features": features,
        "kernel_reported_flags": sorted(flags),
        "kernel_reported_features": bool(feature_match),
    }


def discover_cpu_topology(
    cpu_root: Path = CPU_ROOT,
    cpu_types_root: Path = CPU_TYPES_ROOT,
    smt_root: Path = CPU_SMT_ROOT,
) -> dict[str, Any]:
    """Discover online logical CPUs, physical-core sibling groups, SMT and P/E classes."""
    online_text = read_text(cpu_root / "online")
    try:
        online = parse_cpu_set(online_text) if online_text else []
    except ValueError:
        online = []
    if not online:
        try:
            online = sorted(
                int(path.name[3:]) for path in cpu_root.glob("cpu[0-9]*")
                if path.name[3:].isdigit()
            )
        except OSError:
            online = []

    online_set = set(online)
    capacities: dict[int, int] = {}
    sibling_groups: dict[int, tuple[int, ...]] = {}
    for cpu in online:
        cpu_path = cpu_root / f"cpu{cpu}"
        raw_capacity = read_text(cpu_path / "cpu_capacity")
        if raw_capacity.isdigit() and int(raw_capacity) > 0:
            capacities[cpu] = int(raw_capacity)
        siblings_path = cpu_path / "topology/thread_siblings_list"
        if not siblings_path.exists():
            siblings_path = cpu_path / "topology/core_cpus_list"
        try:
            siblings = parse_cpu_set(read_text(siblings_path)) if siblings_path.exists() else [cpu]
        except ValueError:
            siblings = [cpu]
        siblings = sorted(set(siblings) & online_set)
        sibling_groups[cpu] = tuple(siblings or [cpu])

    type_groups: dict[str, list[int]] = {}
    try:
        type_dirs = sorted(path for path in cpu_types_root.iterdir() if path.is_dir())
    except OSError:
        type_dirs = []
    for type_dir in type_dirs:
        cpulist = read_text(type_dir / "cpulist")
        if not cpulist:
            continue
        try:
            selected = sorted(set(parse_cpu_set(cpulist)) & online_set)
        except ValueError:
            continue
        if selected:
            type_groups[type_dir.name.lower()] = selected

    performance: set[int] = set()
    efficiency: set[int] = set()
    low_power: set[int] = set()
    source = "kernel-online-cpus"
    architecture = "homogeneous-or-unclassified"
    if len(set(capacities.values())) >= 2:
        levels = sorted(set(capacities.values()), reverse=True)
        performance = {cpu for cpu, value in capacities.items() if value == levels[0]}
        if len(levels) == 2:
            efficiency = {cpu for cpu, value in capacities.items() if value == levels[-1]}
        else:
            efficiency = {cpu for cpu, value in capacities.items() if value in set(levels[1:-1])}
            low_power = {cpu for cpu, value in capacities.items() if value == levels[-1]}
        architecture = "three-tier-hybrid" if low_power else "hybrid"
        source = "kernel-cpu-capacity"
    elif any(key.startswith("intel_core") for key in type_groups) and any(
        key.startswith("intel_atom") for key in type_groups
    ):
        performance = {cpu for key, cpus in type_groups.items() if key.startswith("intel_core") for cpu in cpus}
        low_power = {
            cpu for key, cpus in type_groups.items()
            if key.startswith("intel_atom") and any(tag in key for tag in ("lpe", "low_power", "low-power", "lowpower"))
            for cpu in cpus
        }
        efficiency = {
            cpu for key, cpus in type_groups.items()
            if key.startswith("intel_atom") and cpu_not_low_power(key)
            for cpu in cpus
        }
        architecture = "three-tier-hybrid" if low_power else "hybrid"
        source = "kernel-intel-cpu-types"

    if not performance:
        performance = set(online)
    if not efficiency and not low_power and architecture != "homogeneous-or-unclassified":
        architecture = "homogeneous-or-unclassified"

    unique_siblings = sorted(set(sibling_groups.values()))
    primary = sorted(group[0] for group in unique_siblings if group)
    performance &= online_set
    efficiency &= online_set
    low_power &= online_set

    core_groups: list[dict[str, Any]] = []
    for core_index, group in enumerate(unique_siblings):
        group_set = set(group)
        if group_set & performance:
            core_class = "performance"
        elif group_set & efficiency:
            core_class = "efficiency"
        elif group_set & low_power:
            core_class = "low-power-efficiency"
        else:
            core_class = "general"
        group_capacities = [capacities[cpu] for cpu in group if cpu in capacities]
        core_groups.append({
            "core_index": core_index,
            "logical_cpus": list(group),
            "primary_cpu": group[0] if group else None,
            "smt_siblings": list(group[1:]),
            "logical_thread_count": len(group),
            "smt_active_for_core": len(group) > 1,
            "core_class": core_class,
            "capacity": max(group_capacities) if group_capacities else None,
        })

    active_text = read_text(smt_root / "active")
    control_text = read_text(smt_root / "control") or "unknown"
    observed_smt = any(len(group) > 1 for group in unique_siblings)
    if active_text in {"0", "1"}:
        smt_active: bool | None = active_text == "1"
        smt_source = "kernel-smt-sysfs"
        smt_supported = control_text != "notsupported"
    elif observed_smt:
        smt_active = True
        smt_source = "thread-sibling-topology"
        smt_supported = True
    else:
        smt_active = False if control_text == "notsupported" else None
        smt_source = "kernel-smt-sysfs" if control_text != "unknown" else "not-exposed"
        smt_supported = control_text not in {"unknown", "notsupported"}

    smt = {
        "supported": smt_supported,
        "active": smt_active,
        "control": control_text,
        "source": smt_source,
        "maximum_threads_per_core": max((len(group) for group in unique_siblings), default=1),
        "note": "FLASH never changes global SMT state. Process-local SMT modes select logical CPUs from each physical core's kernel-reported sibling group.",
    }
    return {
        "architecture": architecture,
        "source": source,
        "online_cpus": online,
        "logical_cpu_count": len(online),
        "physical_core_count": len(unique_siblings),
        "primary_cpus": primary,
        "performance_cpus": sorted(performance),
        "efficiency_cpus": sorted(efficiency),
        "low_power_efficiency_cpus": sorted(low_power),
        "capacity": {str(cpu): capacities[cpu] for cpu in sorted(capacities)},
        "type_groups": type_groups,
        "sibling_groups": {str(cpu): list(group) for cpu, group in sibling_groups.items()},
        "core_groups": core_groups,
        "smt": smt,
    }

def cpu_not_low_power(type_name: str) -> bool:
    return not any(tag in type_name for tag in ("lpe", "low_power", "low-power", "lowpower"))


def parse_amd_prefcore_ranking(contents: str) -> dict[int, int]:
    """Parse kernel read-only AMD preferred-core output ('CPU:rank' pairs)."""
    rankings: dict[int, int] = {}
    for cpu_text, rank_text in re.findall(r"(?:cpu\s*)?(\d+)\s*[:=]\s*(\d+)", contents, re.IGNORECASE):
        cpu, rank = int(cpu_text), int(rank_text)
        if rank >= 0:
            rankings[cpu] = rank
    return rankings


def discover_amd_prefcore_rankings(cpufreq_root: Path = CPUFREQ_ROOT) -> dict[int, int]:
    rankings: dict[int, int] = {}
    try:
        policies = sorted(path for path in cpufreq_root.glob("policy*") if path.is_dir())
    except OSError:
        policies = []
    for policy in policies:
        rankings.update(parse_amd_prefcore_ranking(read_text(policy / "amd_pstate_prefcore_ranking")))
    return rankings


def discover_kernel_scheduler_features(
    itmt_paths: Sequence[Path] = ITMT_PATHS,
    cpufreq_root: Path = CPUFREQ_ROOT,
) -> dict[str, Any]:
    itmt_values = [read_text(path) for path in itmt_paths if path.is_file()]
    amd_hw_prefcore = []
    try:
        policies = sorted(path for path in cpufreq_root.glob("policy*") if path.is_dir())
    except OSError:
        policies = []
    for policy in policies:
        value = read_text(policy / "amd_pstate_hw_prefcore")
        if value:
            amd_hw_prefcore.append(value)
    amd_enabled = any(value in {"1", "Y", "y", "true"} for value in amd_hw_prefcore)
    return {
        "intel_itmt": itmt_values[-1] if itmt_values else "not-exposed",
        "amd_pstate_preferred_core": "enabled" if amd_enabled else ("disabled-or-not-exposed"),
        "amd_preferred_core_is_kernel_managed": amd_enabled,
        "note": "Intel ITMT and AMD P-State preferred-core ranking are kernel scheduler inputs; FLASH reads them and does not replace or rewrite them.",
    }


def classify_accelerator(driver: str, vendor_id: str = "", device_id: str = "", name: str = "") -> str:
    driver_name = driver.lower()
    vendor = vendor_id.lower().removeprefix("0x")
    label = name.lower()
    if "intel_vpu" in driver_name or "intel-vpu" in driver_name:
        return "intel-npu"
    if driver_name in {"intel_gna", "gna"}:
        return "intel-gna"
    if "amdxdna" in driver_name or "xdna" in driver_name:
        return "amd-npu"
    if "apex" in driver_name or "gasket" in driver_name or "edgetpu" in label:
        return "google-coral-edgetpu"
    if driver_name in {"tpu", "google-tpu", "google_tpu", "libtpu"}:
        return "google-cloud-tpu"
    if vendor == "1ac1" and device_id.lower().removeprefix("0x") == "089a":
        return "google-coral-edgetpu"
    if driver_name in {"amdgpu", "radeon"}:
        return "amd-gpu-compute"
    if driver_name in {"i915", "xe"}:
        return "intel-gpu-compute"
    if driver_name in {"nvidia", "nouveau"}:
        return "nvidia-gpu-compute"
    return "unknown-accelerator"


def discover_accelerators(
    sys_class_accel: Path = SYS_CLASS_ACCEL,
    dev_root: Path = DEV_ROOT,
    find_library: Callable[[str], str | None] = ctypes.util.find_library,
    pci_devices_root: Path = PCI_DEVICES_ROOT,
) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    try:
        devices = sorted(path for path in sys_class_accel.glob("accel*") if path.is_dir())
    except OSError:
        devices = []
    for device in devices:
        device_path = device / "device"
        driver_link = device_path / "driver"
        try:
            driver = driver_link.resolve(strict=False).name if driver_link.exists() or driver_link.is_symlink() else ""
        except OSError:
            driver = ""
        vendor = read_text(device_path / "vendor")
        device_id = read_text(device_path / "device")
        name = read_text(device / "name") or read_text(device_path / "uevent")
        kind = classify_accelerator(driver, vendor, device_id, name)
        node = dev_root / "accel" / device.name
        found[f"sysfs:{device.name}"] = {
            "name": name or device.name,
            "kind": kind,
            "driver": driver or "unknown",
            "vendor_id": vendor or "unknown",
            "device_id": device_id or "unknown",
            "device_node": str(node) if node.exists() else "not-exposed",
            "scheduler_control": "vendor-runtime-or-driver-managed",
        }

    if (dev_root / "apex_0").exists() and not any(
        item["kind"] == "google-coral-edgetpu" for item in found.values()
    ):
        found["device:apex_0"] = {
            "name": "Coral Edge TPU device node", "kind": "google-coral-edgetpu",
            "driver": "not-confirmed", "vendor_id": "unknown", "device_id": "unknown",
            "device_node": str(dev_root / "apex_0"),
            "scheduler_control": "libedgetpu-runtime-managed",
        }

    if (dev_root / "kfd").exists() and not any(item["kind"] == "amd-gpu-compute" for item in found.values()):
        found["device:kfd"] = {
            "name": "AMD ROCm KFD interface", "kind": "amd-gpu-compute",
            "driver": "amdgpu-runtime-interface", "vendor_id": "0x1002", "device_id": "unknown",
            "device_node": str(dev_root / "kfd"),
            "scheduler_control": "ROCm-runtime-managed",
        }

    # Intel GNA predates the generic accel class on many systems. Some
    # supported/out-of-tree driver builds expose it via a PCI-bound intel_gna
    # driver and /dev/intel_gnaN (or legacy /dev/gnaN) device node.
    try:
        pci_devices = sorted(path for path in pci_devices_root.iterdir() if path.is_dir())
    except OSError:
        pci_devices = []
    for pci_device in pci_devices:
        driver_link = pci_device / "driver"
        try:
            driver = driver_link.resolve(strict=False).name if driver_link.exists() or driver_link.is_symlink() else ""
        except OSError:
            driver = ""
        if driver not in {"intel_gna", "gna"}:
            continue
        vendor = read_text(pci_device / "vendor")
        device_id = read_text(pci_device / "device")
        nodes = sorted(dev_root.glob("intel_gna*")) + sorted(dev_root.glob("gna*"))
        found[f"pci:{pci_device.name}"] = {
            "name": f"Intel Gaussian & Neural Accelerator ({pci_device.name})",
            "kind": "intel-gna",
            "driver": driver,
            "vendor_id": vendor or "unknown",
            "device_id": device_id or "unknown",
            "device_node": str(nodes[0]) if nodes else "not-exposed",
            "scheduler_control": "OpenVINO-or-GNA-runtime-managed",
        }

    for library, kind, display in (
        ("tpu", "google-cloud-tpu-runtime", "Google Cloud TPU runtime library"),
        ("edgetpu", "google-coral-edgetpu-runtime", "Coral Edge TPU runtime library"),
    ):
        try:
            path = find_library(library)
        except (OSError, TypeError):
            path = None
        if path and not any(item["kind"] == kind for item in found.values()):
            found[f"library:{library}"] = {
                "name": display, "kind": kind, "driver": "runtime-library",
                "vendor_id": "unknown", "device_id": "unknown", "device_node": "not-required-or-not-exposed",
                "runtime_library": path, "scheduler_control": "vendor-runtime-managed",
            }
    return list(found.values())


def discover_hardware(
    cpuinfo_path: Path = PROC_CPUINFO,
    cpu_root: Path = CPU_ROOT,
    cpu_types_root: Path = CPU_TYPES_ROOT,
    cpufreq_root: Path = CPUFREQ_ROOT,
    sys_class_accel: Path = SYS_CLASS_ACCEL,
    dev_root: Path = DEV_ROOT,
    itmt_paths: Sequence[Path] = ITMT_PATHS,
    find_library: Callable[[str], str | None] = ctypes.util.find_library,
    pci_devices_root: Path = PCI_DEVICES_ROOT,
) -> dict[str, Any]:
    cpu = parse_cpu_info(read_text(cpuinfo_path))
    topology = discover_cpu_topology(cpu_root, cpu_types_root)
    rankings = discover_amd_prefcore_rankings(cpufreq_root)
    accelerators = discover_accelerators(sys_class_accel, dev_root, find_library, pci_devices_root)
    return {
        "version": VERSION,
        "cpu": cpu,
        "topology": topology,
        "amd_preferred_core_rankings": {str(k): v for k, v in sorted(rankings.items())},
        "kernel_scheduler": discover_kernel_scheduler_features(itmt_paths, cpufreq_root),
        "accelerators": accelerators,
        "accelerator_count": len(accelerators),
        "scheduler_model": "Linux-kernel-scheduler-with-FLASH-process-hints",
    }


def _ranked_core_cpu_set(topology: Mapping[str, Any], rankings: Mapping[int, int]) -> set[int]:
    online = set(topology.get("online_cpus", []))
    if not online or not rankings:
        return set()
    groups = topology.get("sibling_groups", {})
    unique_groups: dict[tuple[int, ...], int] = {}
    for cpu_text, group in groups.items():
        try:
            cpu = int(cpu_text)
            cpus = tuple(sorted(set(int(value) for value in group) & online))
        except (TypeError, ValueError):
            continue
        if cpus:
            unique_groups[cpus] = max(unique_groups.get(cpus, -1), rankings.get(cpu, -1))
    ranked = [(rank, cpus) for cpus, rank in unique_groups.items() if rank >= 0]
    if not ranked:
        return set()
    ranked.sort(key=lambda item: (-item[0], min(item[1])))
    group_limit = max(1, math.ceil(len(ranked) / 4))
    selected: set[int] = set()
    for _rank, cpus in ranked[:group_limit]:
        selected.update(cpus)
    return selected & online


def _unique_core_groups(
    topology: Mapping[str, Any],
    candidate_cpus: set[int] | None = None,
) -> list[tuple[int, ...]]:
    online = set(int(cpu) for cpu in topology.get("online_cpus", []))
    allowed = online if candidate_cpus is None else online & set(candidate_cpus)
    raw_groups = topology.get("sibling_groups", {})
    groups: set[tuple[int, ...]] = set()
    if isinstance(raw_groups, Mapping):
        for raw in raw_groups.values():
            try:
                group = tuple(sorted(set(int(cpu) for cpu in raw) & allowed))
            except (TypeError, ValueError):
                continue
            if group:
                groups.add(group)
    if not groups:
        groups = {(cpu,) for cpu in allowed}
    return sorted(groups, key=lambda group: (group[0], len(group), group))


def _resolve_cluster_cpus(
    topology: Mapping[str, Any],
    profile: str,
    rankings: Mapping[int, int] | None,
    cluster: str,
) -> tuple[set[int], str]:
    online = set(int(cpu) for cpu in topology.get("online_cpus", []))
    if cluster not in {"auto", "all", "performance", "efficiency"}:
        raise ValueError("cluster must be auto, all, performance, or efficiency")
    performance = set(int(cpu) for cpu in topology.get("performance_cpus", [])) & online
    efficiency = (
        set(int(cpu) for cpu in topology.get("efficiency_cpus", []))
        | set(int(cpu) for cpu in topology.get("low_power_efficiency_cpus", []))
    ) & online
    architecture = str(topology.get("architecture", "homogeneous-or-unclassified"))

    effective = cluster
    if cluster == "auto":
        if profile == "interactive" and architecture in {"hybrid", "three-tier-hybrid"} and performance:
            effective = "performance"
        elif profile == "background" and efficiency:
            effective = "efficiency"
        elif profile == "interactive" and rankings:
            ranked = _ranked_core_cpu_set(topology, rankings)
            if ranked:
                return ranked & online, "preferred"
            effective = "all"
        else:
            effective = "all"

    if effective == "performance":
        if not performance:
            raise ValueError("The kernel did not expose a performance-core CPU set.")
        return performance, effective
    if effective == "efficiency":
        if not efficiency:
            raise ValueError("The kernel did not expose an efficiency-core CPU set.")
        return efficiency, effective
    return online, "all"


def _ordered_cpu_selection(
    topology: Mapping[str, Any],
    candidates: set[int],
    smt_mode: str,
) -> list[int]:
    """Return one logical CPU per physical core first, then optional SMT siblings."""
    groups = _unique_core_groups(topology, candidates)
    primary: list[int] = []
    siblings: list[int] = []
    for group in groups:
        selected = sorted(set(group) & candidates)
        if not selected:
            continue
        primary.append(selected[0])
        if smt_mode == "on":
            siblings.extend(selected[1:])
    return primary + siblings


def _effective_smt_mode(profile: str, requested: str) -> str:
    if requested not in {"auto", "on", "off"}:
        raise ValueError("smt_mode must be auto, on, or off")
    if requested != "auto":
        return requested
    return "off" if profile in {"interactive", "background"} else "on"


def select_cpus(
    topology: Mapping[str, Any],
    profile: str,
    rankings: Mapping[int, int] | None = None,
    cluster: str = "auto",
    smt_mode: str = "auto",
    threads: int | None = None,
    allowed_cpus: Sequence[int] | set[int] | None = None,
) -> set[int]:
    if profile not in PROFILES:
        raise ValueError(f"Unsupported scheduler profile: {profile}")
    if threads is not None and (isinstance(threads, bool) or not isinstance(threads, int) or threads < 1):
        raise ValueError("threads must be a positive integer when specified")
    candidates, _effective_cluster = _resolve_cluster_cpus(topology, profile, rankings, cluster)
    if allowed_cpus is not None:
        candidates &= set(int(cpu) for cpu in allowed_cpus)
    if not candidates:
        raise ValueError("The requested CPU cluster does not intersect the task's allowed CPU set.")
    effective_smt = _effective_smt_mode(profile, smt_mode)
    ordered = _ordered_cpu_selection(topology, candidates, effective_smt)
    if threads is not None:
        ordered = ordered[:threads]
    if not ordered:
        raise ValueError("No online logical CPUs remain after applying the topology selection.")
    return set(ordered)

def profile_policy(profile: str) -> dict[str, Any]:
    if profile not in PROFILES:
        raise ValueError(f"Unsupported scheduler profile: {profile}")
    descriptions = {
        "balanced": "Use all allowed CPUs and leave normal scheduler priority unchanged.",
        "interactive": "Prefer exposed performance cores or AMD preferred-core ranks; keep normal scheduling class.",
        "compute": "Use all allowed CPUs and spread worker pools for sustained parallel work.",
        "background": "Prefer exposed efficiency cores, lower nice priority, and request idle I/O priority where available.",
        "idle": "Run this launched workload in Linux SCHED_IDLE; it yields to every normal runnable task and is not the kernel's per-CPU idle task.",
        "ai": "Use all host CPUs for preprocessing/postprocessing; accelerator command queues remain runtime-managed.",
    }
    return {
        "profile": profile,
        "description": descriptions[profile],
        "nice": 10 if profile == "background" else 0,
        "io_priority": "idle" if profile in {"background", "idle"} else "unchanged",
        "scheduling_class": "SCHED_IDLE" if profile == "idle" else "SCHED_OTHER",
        "omp_proc_bind": "close" if profile == "interactive" else "spread",
        "uses_all_online_cpus": profile in {"balanced", "compute", "ai"},
        "realtime_scheduler": False,
    }


def build_workload_environment(
    hardware: Mapping[str, Any],
    profile: str,
    cpu_count: int,
    environ: Mapping[str, str] | None = None,
    cluster: str = "auto",
    smt_mode: str = "auto",
    force_thread_hints: bool = False,
) -> dict[str, str]:
    if profile not in PROFILES:
        raise ValueError(f"Unsupported scheduler profile: {profile}")
    current = dict(os.environ if environ is None else environ)
    cpu = hardware.get("cpu", {})
    features = cpu.get("instruction_features", []) if isinstance(cpu, Mapping) else []
    raw_flags = cpu.get("kernel_reported_flags", []) if isinstance(cpu, Mapping) else []
    accelerators = hardware.get("accelerators", [])
    kinds = [str(item.get("kind", "unknown")) for item in accelerators if isinstance(item, Mapping)]
    count = max(1, int(cpu_count))
    proc_bind = "close" if profile == "interactive" else "spread"
    hints = {
        "FLASH_SCHEDULER_PROFILE": profile,
        "FLASH_CPU_VENDOR": str(cpu.get("vendor", "unknown")),
        "FLASH_CPU_FAMILY": str(cpu.get("family", "unknown")),
        "FLASH_CPU_VECTOR_TIER": str(cpu.get("vector_tier", "unknown")),
        "FLASH_CPU_MATRIX_ENGINE": str(cpu.get("matrix_engine", "unknown")),
        "FLASH_CPU_ISA_FEATURES": ",".join(features),
        "FLASH_CPU_KERNEL_FLAGS": ",".join(raw_flags),
        "FLASH_ACCELERATOR_KINDS": ",".join(sorted(set(kinds))) or "none-detected",
        "FLASH_ACCELERATOR_COUNT": str(len(accelerators)),
        "FLASH_CPU_CLUSTER": cluster,
        "FLASH_SMT_MODE": _effective_smt_mode(profile, smt_mode),
        "FLASH_TOPOLOGY_IDENTITY": "kernel-reported; not spoofed",
        "FLASH_THREAD_COUNT": str(count),
    }
    for key, value in hints.items():
        current[key] = value
    thread_hints = {
        "OMP_NUM_THREADS": str(count), "OMP_DYNAMIC": "FALSE",
        "OMP_PLACES": "cores", "OMP_PROC_BIND": proc_bind,
        "MKL_NUM_THREADS": str(count), "MKL_DYNAMIC": "FALSE",
        "OPENBLAS_NUM_THREADS": str(count), "BLIS_NUM_THREADS": str(count),
        "NUMEXPR_MAX_THREADS": str(count), "VECLIB_MAXIMUM_THREADS": str(count),
    }
    for key, value in thread_hints.items():
        if force_thread_hints:
            current[key] = value
        else:
            current.setdefault(key, value)
    return current

def make_sched_attr(uclamp_min: int | None, uclamp_max: int | None) -> SchedAttr:
    if uclamp_min is None and uclamp_max is None:
        raise ValueError("At least one uclamp bound must be requested.")
    for name, value in (("uclamp_min", uclamp_min), ("uclamp_max", uclamp_max)):
        if value is not None and (isinstance(value, bool) or not 0 <= value <= 1024):
            raise ValueError(f"{name} must be an integer from 0 to 1024.")
    minimum = 0xFFFFFFFF if uclamp_min is None else int(uclamp_min)
    maximum = 0xFFFFFFFF if uclamp_max is None else int(uclamp_max)
    if uclamp_min is not None and uclamp_max is not None and uclamp_min > uclamp_max:
        raise ValueError("uclamp-min cannot be greater than uclamp-max.")
    flags = 0
    if uclamp_min is not None:
        flags |= SCHED_FLAG_UTIL_CLAMP_MIN
    if uclamp_max is not None:
        flags |= SCHED_FLAG_UTIL_CLAMP_MAX
    return SchedAttr(
        size=SCHED_ATTR_SIZE, sched_policy=0, sched_flags=flags, sched_nice=0,
        sched_priority=0, sched_runtime=0, sched_deadline=0, sched_period=0,
        sched_util_min=minimum, sched_util_max=maximum,
    )


def apply_uclamp(
    uclamp_min: int | None,
    uclamp_max: int | None,
    machine: str | None = None,
    pid: int = 0,
) -> dict[str, Any]:
    attr = make_sched_attr(uclamp_min, uclamp_max)
    machine_name = (machine or platform.machine()).lower()
    syscall_number = SCHED_SETATTR_SYSCALL.get(machine_name)
    if syscall_number is None:
        return {"applied": False, "supported": False, "reason": f"sched_setattr syscall number is not mapped for {machine_name}."}
    libc = ctypes.CDLL(None, use_errno=True)
    syscall = libc.syscall
    syscall.restype = ctypes.c_long
    result = syscall(ctypes.c_long(syscall_number), ctypes.c_int(pid), ctypes.byref(attr), ctypes.c_uint(0))
    if result != 0:
        error = ctypes.get_errno()
        message = os.strerror(error) if error else "unknown kernel error"
        return {"applied": False, "supported": error not in {22, 38}, "reason": message, "errno": error}
    return {
        "applied": True, "supported": True,
        "uclamp_min": None if uclamp_min is None else int(uclamp_min),
        "uclamp_max": None if uclamp_max is None else int(uclamp_max),
    }


def build_plan(
    hardware: Mapping[str, Any],
    profile: str,
    allowed_cpus: Sequence[int] | set[int] | None = None,
    cluster: str = "auto",
    smt_mode: str = "auto",
    threads: int | None = None,
) -> dict[str, Any]:
    topology = hardware.get("topology", {})
    rankings_raw = hardware.get("amd_preferred_core_rankings", {})
    rankings: dict[int, int] = {}
    if isinstance(rankings_raw, Mapping):
        for cpu, rank in rankings_raw.items():
            try:
                rankings[int(cpu)] = int(rank)
            except (TypeError, ValueError):
                pass
    selected = select_cpus(
        topology, profile, rankings, cluster=cluster, smt_mode=smt_mode,
        threads=threads, allowed_cpus=allowed_cpus,
    )
    _candidates, effective_cluster = _resolve_cluster_cpus(topology, profile, rankings, cluster)
    effective_smt = _effective_smt_mode(profile, smt_mode)
    groups = _unique_core_groups(topology, selected)
    ordered = _ordered_cpu_selection(topology, selected, effective_smt)
    return {
        "profile": profile,
        "cluster": effective_cluster,
        "smt_mode": effective_smt,
        "cpu_set": format_cpu_set(selected),
        "cpus": sorted(selected),
        "cpu_count": len(selected),
        "physical_cores_selected": len(groups),
        "threads_requested": threads,
        "threads_effective": len(selected),
        "policy": profile_policy(profile),
        "accelerators": hardware.get("accelerators", []),
        "kernel_scheduler": hardware.get("kernel_scheduler", {}),
        "thread_placement_order": ordered,
        "note": "Process-local CPU placement only. Linux and accelerator runtimes retain control of actual execution queues. SMT modes select from real kernel-reported sibling CPUs; they do not enable or disable hardware SMT.",
    }

def apply_process_plan(
    profile: str,
    hardware: Mapping[str, Any],
    uclamp_min: int | None = None,
    uclamp_max: int | None = None,
    cluster: str = "auto",
    smt_mode: str = "auto",
    threads: int | None = None,
) -> dict[str, Any]:
    try:
        allowed = set(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        allowed = set(hardware.get("topology", {}).get("online_cpus", []))
    plan = build_plan(hardware, profile, allowed, cluster=cluster, smt_mode=smt_mode, threads=threads)
    selected = set(plan["cpus"])
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, selected)
    elif selected != allowed:
        raise RuntimeError("This Python/platform does not expose process CPU affinity; refusing a partial scheduler request.")

    priority_result = {"applied": False, "reason": "unchanged"}
    if profile == "idle":
        idle_policy = getattr(os, "SCHED_IDLE", None)
        if idle_policy is None or not hasattr(os, "sched_setscheduler"):
            raise RuntimeError("This Python/kernel does not expose SCHED_IDLE; no substitute was applied.")
        try:
            os.sched_setscheduler(0, idle_policy, os.sched_param(0))
            priority_result = {"applied": True, "scheduling_class": "SCHED_IDLE"}
        except OSError as exc:
            raise RuntimeError(f"Kernel rejected SCHED_IDLE: {exc}") from exc
    elif profile == "background":
        try:
            os.setpriority(os.PRIO_PROCESS, 0, 10)
            priority_result = {"applied": True, "nice": 10}
        except (AttributeError, OSError) as exc:
            priority_result = {"applied": False, "reason": str(exc)}
    if profile in {"background", "idle"}:
        ionice = shutil.which("ionice")
        if ionice:
            try:
                command = subprocess.run(
                    [ionice, "-c", "3", "-p", str(os.getpid())],
                    capture_output=True, text=True, timeout=3, check=False,
                )
                plan["io_priority_applied"] = command.returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                plan["io_priority_applied"] = False
        else:
            plan["io_priority_applied"] = False

    clamp_result: dict[str, Any] = {"applied": False, "reason": "not-requested"}
    if uclamp_min is not None or uclamp_max is not None:
        clamp_result = apply_uclamp(uclamp_min, uclamp_max)
        if not clamp_result.get("applied"):
            plan["uclamp_warning"] = clamp_result.get("reason", "kernel rejected uclamp request")

    plan["priority"] = priority_result
    plan["uclamp"] = clamp_result
    plan["applied"] = True
    return plan



def windows11_scheduler_status(hardware: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Describe Windows 11-inspired scheduling inputs exposed to Linux.

    Intel HFI/Thread Director, Intel ITMT and AMD CPPC preferred-core data are
    kernel-owned. This function reports them; it never enables or rewrites them.
    """
    inventory = dict(hardware or discover_hardware())
    cpu = inventory.get("cpu", {}) if isinstance(inventory.get("cpu"), Mapping) else {}
    kernel = inventory.get("kernel_scheduler", {}) if isinstance(inventory.get("kernel_scheduler"), Mapping) else {}
    flags = {str(flag).lower() for flag in cpu.get("kernel_reported_flags", [])}
    topology = inventory.get("topology", {}) if isinstance(inventory.get("topology"), Mapping) else {}
    hybrid = str(topology.get("architecture", "")).lower() in {"hybrid", "three-tier-hybrid"}
    return {
        "policy": "windows11-inspired-linux-qos",
        "scheduler_owner": "Linux kernel",
        "hardware_vendor": cpu.get("vendor", "unknown"),
        "hardware_model": cpu.get("model", "unknown"),
        "hybrid_topology": hybrid,
        "intel_hfi_cpu_feature": "hfi" in flags,
        "intel_itmt": kernel.get("intel_itmt", "not-exposed"),
        "amd_pstate_preferred_core": kernel.get("amd_pstate_preferred_core", "disabled-or-not-exposed"),
        "amd_preferred_core_rankings": inventory.get("amd_preferred_core_rankings", {}),
        "cpu_capacity_available": bool(topology.get("capacity")),
        "uclamp_interface": "sched_setattr per-task hint; kernel may reject unsupported requests",
        "roles": {
            name: {
                "windows_qos": spec["windows_qos"],
                "linux_profile": spec["profile"],
                "uclamp_min": spec["uclamp_min"],
                "uclamp_max": spec["uclamp_max"],
                "description": spec["description"],
            }
            for name, spec in WINDOWS11_QOS_POLICIES.items()
        },
        "note": (
            "This is a Linux-native QoS translation, not the Windows 11 scheduler. "
            "HFI/Thread Director, ITMT and AMD CPPC preferred-core ranking remain "
            "kernel-managed. Missing hardware feedback is reported, not emulated."
        ),
    }


def build_windows11_plan(
    hardware: Mapping[str, Any],
    role: str,
    allowed_cpus: Sequence[int] | set[int] | None = None,
) -> dict[str, Any]:
    """Translate a Windows QoS role into a kernel-friendly Linux workload plan."""
    if role not in WINDOWS11_QOS_POLICIES:
        raise ValueError(f"Unsupported Windows 11 QoS role: {role}")
    spec = WINDOWS11_QOS_POLICIES[role]
    base = build_plan(
        hardware,
        str(spec["profile"]),
        allowed_cpus=allowed_cpus,
        cluster="auto",
        smt_mode="auto",
    )
    status = windows11_scheduler_status(hardware)
    return {
        **base,
        "policy": "windows11-inspired-linux-qos",
        "role": role,
        "windows_qos": spec["windows_qos"],
        "uclamp": {
            "min": spec["uclamp_min"],
            "max": spec["uclamp_max"],
            "scale": "0..1024",
        },
        "nice": profile_policy(str(spec["profile"]))["nice"],
        "realtime": False,
        "hardware_feedback": {
            "intel_hfi_cpu_feature": status["intel_hfi_cpu_feature"],
            "intel_itmt": status["intel_itmt"],
            "amd_pstate_preferred_core": status["amd_pstate_preferred_core"],
            "cpu_capacity_available": status["cpu_capacity_available"],
        },
        "description": spec["description"],
        "note": (
            "Affinity is constrained to the process's existing allowed CPUs. "
            "UCLAMP values are performance hints, not clock guarantees; power, "
            "thermal, current, cpuset and firmware limits remain authoritative."
        ),
    }


def run_windows11_profile(role: str, command: Sequence[str]) -> int:
    """Launch a normal-user workload with a Windows QoS-inspired Linux profile."""
    if role not in WINDOWS11_QOS_POLICIES:
        print(f"Unsupported Windows 11 QoS role: {role}", file=sys.stderr)
        return 2
    if not command:
        print("A command is required after --.", file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        print("Run profiled applications as your normal user; do not run the workload as root.", file=sys.stderr)
        return 2
    spec = WINDOWS11_QOS_POLICIES[role]
    hardware = discover_hardware()
    try:
        plan = apply_process_plan(
            str(spec["profile"]),
            hardware,
            spec["uclamp_min"],
            spec["uclamp_max"],
            cluster="auto",
            smt_mode="auto",
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"[FLASH][WINDOWS11][ERROR] {exc}", file=sys.stderr)
        return 2
    environment = build_workload_environment(
        hardware,
        str(spec["profile"]),
        int(plan["threads_effective"]),
        cluster=str(plan["cluster"]),
        smt_mode=str(plan["smt_mode"]),
    )
    environment["FLASH_WINDOWS11_POLICY"] = "windows11-inspired-linux-qos"
    environment["FLASH_WINDOWS11_ROLE"] = role
    environment["FLASH_WINDOWS11_QOS"] = str(spec["windows_qos"])
    environment["FLASH_WINDOWS11_UCLAMP_MIN"] = (
        "default" if spec["uclamp_min"] is None else str(spec["uclamp_min"])
    )
    environment["FLASH_WINDOWS11_UCLAMP_MAX"] = (
        "default" if spec["uclamp_max"] is None else str(spec["uclamp_max"])
    )
    print(
        f"[FLASH][WINDOWS11] role={role} qos={spec['windows_qos']} "
        f"cluster={plan['cluster']} cpus={plan['cpu_set']} "
        f"uclamp_min={spec['uclamp_min']} uclamp_max={spec['uclamp_max']} "
        "scheduler=Linux-kernel",
        file=sys.stderr,
        flush=True,
    )
    try:
        os.execvpe(command[0], list(command), environment)
    except FileNotFoundError:
        print(f"[FLASH][WINDOWS11][ERROR] executable not found: {command[0]}", file=sys.stderr)
        return 127
    except OSError as exc:
        print(f"[FLASH][WINDOWS11][ERROR] could not execute {command[0]}: {exc}", file=sys.stderr)
        return 126
    return 0


def parse_proc_cpu_times(contents: str) -> dict[str, dict[str, int]]:
    """Parse cumulative /proc/stat CPU counters; guest counters are already included in user/nice."""
    result: dict[str, dict[str, int]] = {}
    fields = ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")
    for line in contents.splitlines():
        parts = line.split()
        if not parts or not re.fullmatch(r"cpu\d*", parts[0]):
            continue
        values: list[int] = []
        for raw in parts[1:9]:
            try:
                values.append(max(0, int(raw)))
            except ValueError:
                values.append(0)
        values.extend([0] * (len(fields) - len(values)))
        result[parts[0]] = dict(zip(fields, values))
    return result


def calculate_cpu_time_percentages(
    before: Mapping[str, Mapping[str, int]],
    after: Mapping[str, Mapping[str, int]],
) -> dict[str, Any]:
    """Calculate per-logical-CPU idle, iowait and IRQ percentages from counter deltas."""
    rows: list[dict[str, Any]] = []
    aggregate_total = aggregate_user = aggregate_nice = aggregate_system = 0
    aggregate_idle = aggregate_iowait = aggregate_irq = aggregate_softirq = aggregate_steal = 0
    global_row: dict[str, Any] | None = None
    for cpu in sorted((set(before) & set(after)), key=lambda name: (name != "cpu", name)):
        old, new_values = before[cpu], after[cpu]
        delta = {key: max(0, int(new_values.get(key, 0)) - int(old.get(key, 0)))
                 for key in ("user", "nice", "system", "idle", "iowait", "irq", "softirq", "steal")}
        total = sum(delta.values())
        if total <= 0:
            continue
        row = {
            "cpu": cpu,
            "total_ticks": total,
            "user_percent": round(delta["user"] * 100.0 / total, 2),
            "nice_percent": round(delta["nice"] * 100.0 / total, 2),
            "system_percent": round(delta["system"] * 100.0 / total, 2),
            "idle_percent": round(delta["idle"] * 100.0 / total, 2),
            "iowait_percent": round(delta["iowait"] * 100.0 / total, 2),
            "irq_percent": round(delta["irq"] * 100.0 / total, 2),
            "softirq_percent": round(delta["softirq"] * 100.0 / total, 2),
            "steal_percent": round(delta["steal"] * 100.0 / total, 2),
            "busy_percent": round((total - delta["idle"] - delta["iowait"]) * 100.0 / total, 2),
        }
        if cpu == "cpu":
            global_row = row
        else:
            rows.append(row)
            # Use per-CPU sums only when procfs does not provide the aggregate row.
            # Do not combine the aggregate row with individual CPU rows.
            aggregate_total += total
            aggregate_user += delta["user"]
            aggregate_nice += delta["nice"]
            aggregate_system += delta["system"]
            aggregate_idle += delta["idle"]
            aggregate_iowait += delta["iowait"]
            aggregate_irq += delta["irq"]
            aggregate_softirq += delta["softirq"]
            aggregate_steal += delta["steal"]
    if global_row is not None:
        aggregate = {
            key: global_row[key]
            for key in ("user_percent", "nice_percent", "system_percent", "idle_percent", "iowait_percent", "irq_percent", "softirq_percent", "steal_percent", "busy_percent")
        }
    else:
        aggregate = {
            "user_percent": round(aggregate_user * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "nice_percent": round(aggregate_nice * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "system_percent": round(aggregate_system * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "idle_percent": round(aggregate_idle * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "iowait_percent": round(aggregate_iowait * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "irq_percent": round(aggregate_irq * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "softirq_percent": round(aggregate_softirq * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "steal_percent": round(aggregate_steal * 100.0 / aggregate_total, 2) if aggregate_total else None,
            "busy_percent": round((aggregate_total - aggregate_idle - aggregate_iowait) * 100.0 / aggregate_total, 2) if aggregate_total else None,
        }
    aggregate["kernel_total_row"] = global_row
    return {"cpus": rows, "aggregate": aggregate, "source": "/proc/stat"}


def sample_cpu_time_percentages(
    proc_stat_path: Path = PROC_STAT, interval: float = 1.0,
) -> dict[str, Any]:
    """Sample /proc/stat twice; no scheduler state is changed."""
    if not 0.05 <= float(interval) <= 10.0:
        raise ValueError("CPU idle sample interval must be between 0.05 and 10 seconds.")
    first = parse_proc_cpu_times(read_text(proc_stat_path))
    time.sleep(float(interval))
    second = parse_proc_cpu_times(read_text(proc_stat_path))
    return calculate_cpu_time_percentages(first, second)


def discover_cpuidle_states(cpu_root: Path = CPU_IDLE_ROOT) -> list[dict[str, Any]]:
    """Read exposed per-CPU cpuidle states; never enable/disable or rewrite an idle state."""
    output: list[dict[str, Any]] = []
    try:
        cpu_paths = sorted((p for p in cpu_root.glob("cpu[0-9]*") if p.is_dir()),
                           key=lambda p: int(p.name[3:]) if p.name[3:].isdigit() else -1)
    except OSError:
        cpu_paths = []
    for cpu_path in cpu_paths:
        states: list[dict[str, Any]] = []
        try:
            state_paths = sorted((p for p in (cpu_path / "cpuidle").glob("state[0-9]*") if p.is_dir()),
                                 key=lambda p: int(p.name[5:]) if p.name[5:].isdigit() else -1)
        except OSError:
            state_paths = []
        for state_path in state_paths:
            def integer(name: str) -> int | None:
                raw = read_text(state_path / name)
                return int(raw) if raw.isdigit() else None
            states.append({
                "index": state_path.name,
                "name": read_text(state_path / "name") or "unknown",
                "description": read_text(state_path / "desc") or "",
                "exit_latency_us": integer("latency"),
                "target_residency_us": integer("residency"),
                "usage": integer("usage"),
                "time_us": integer("time"),
                "disabled": read_text(state_path / "disable") == "1",
            })
        if states:
            output.append({"cpu": int(cpu_path.name[3:]), "states": states})
    return output


def discover_idle_report(cpu_root: Path = CPU_IDLE_ROOT) -> dict[str, Any]:
    """Describe Linux's kernel-managed per-CPU idle task and available hardware C-states."""
    return {
        "model": "Linux per-CPU idle task / kernel idle loop",
        "is_user_tunable_process": False,
        "windows_analogue": "System Idle Process (telemetry concept only; not a Linux process)",
        "cpuidle_states": discover_cpuidle_states(cpu_root),
        "note": "Idle percentage is measured from /proc/stat. Kernel cpuidle policy selects hardware idle states; FLASH does not disable C-states or change latency/firmware limits.",
    }


def parse_interrupt_counter_table(contents: str) -> dict[str, Any]:
    """Parse /proc/interrupts or /proc/softirqs into per-CPU counters."""
    lines = contents.splitlines()
    if not lines:
        return {"cpu_columns": [], "entries": []}
    cpu_columns = re.findall(r"CPU\d+", lines[0])
    entries: list[dict[str, Any]] = []
    for line in lines[1:]:
        if ":" not in line:
            continue
        label, raw = line.split(":", 1)
        label = label.strip()
        tokens = raw.split()
        counts: list[int] = []
        for token in tokens[:len(cpu_columns)]:
            if not token.isdigit():
                break
            counts.append(int(token))
        if not counts:
            continue
        per_cpu = {cpu_columns[index]: count for index, count in enumerate(counts) if index < len(cpu_columns)}
        entries.append({"irq": label, "per_cpu": per_cpu, "total": sum(counts), "description": " ".join(tokens[len(counts):])})
    return {"cpu_columns": cpu_columns, "entries": entries}


def discover_irq_affinity(proc_irq_root: Path = PROC_IRQ_ROOT) -> list[dict[str, Any]]:
    """Read IRQ affinity and NUMA metadata from procfs."""
    output: list[dict[str, Any]] = []
    try:
        irq_paths = sorted((p for p in proc_irq_root.iterdir() if p.is_dir() and p.name.isdigit()),
                           key=lambda p: int(p.name))
    except OSError:
        irq_paths = []
    for irq_path in irq_paths:
        affinity_path = irq_path / "smp_affinity_list"
        if not affinity_path.is_file():
            continue
        node_text = read_text(irq_path / "node", "-1")
        output.append({
            "irq": int(irq_path.name),
            "affinity": read_text(affinity_path, "unavailable"),
            "effective_affinity": read_text(irq_path / "effective_affinity_list", "not-exposed"),
            "node": int(node_text) if re.fullmatch(r"-?\d+", node_text) else None,
            "writable": os.access(affinity_path, os.W_OK),
        })
    return output


def read_irqbalance_active() -> bool:
    """Detect irqbalance to avoid racing its affinity decisions."""
    systemctl = shutil.which("systemctl")
    if systemctl:
        try:
            result = subprocess.run([systemctl, "is-active", "--quiet", "irqbalance.service"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=2, check=False)
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    pgrep = shutil.which("pgrep")
    if pgrep:
        try:
            result = subprocess.run([pgrep, "-x", "irqbalance"], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=2, check=False)
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False


def build_irq_affinity_plan(
    interrupt_table: Mapping[str, Any],
    irq_root: Path,
    topology: Mapping[str, Any],
    node_root: Path = NUMA_NODE_ROOT,
    irqbalance_active: bool = False,
) -> dict[str, Any]:
    """Build a reversible, round-robin per-IRQ CPU plan without touching managed IRQs."""
    online = set(int(cpu) for cpu in topology.get("online_cpus", []))
    primary = set(int(cpu) for cpu in topology.get("primary_cpus", [])) & online
    candidates = sorted(primary or online)
    if not candidates:
        return {"status": "no-online-cpus", "apply_allowed": False, "items": []}
    if irqbalance_active:
        return {"status": "managed-by-irqbalance", "apply_allowed": False, "items": [],
                "note": "irqbalance is active; FLASH will not compete with it."}
    entries = interrupt_table.get("entries", [])
    items: list[dict[str, Any]] = []
    per_cpu_assigned = {cpu: 0 for cpu in candidates}
    for entry in entries:
        irq_text = str(entry.get("irq", ""))
        if not irq_text.isdigit():
            continue
        irq = int(irq_text)
        irq_dir = irq_root / str(irq)
        affinity_path = irq_dir / "smp_affinity_list"
        if not affinity_path.is_file():
            continue
        original = read_text(affinity_path)
        if not original:
            continue
        node_text = read_text(irq_dir / "node", "-1")
        node = int(node_text) if re.fullmatch(r"-?\d+", node_text) else -1
        node_cpus: set[int] = set()
        if node >= 0:
            raw_node = read_text(node_root / f"node{node}" / "cpulist")
            try:
                node_cpus = set(parse_cpu_set(raw_node)) & set(candidates)
            except ValueError:
                node_cpus = set()
        pool = sorted(node_cpus or set(candidates))
        cpu = min(pool, key=lambda value: (per_cpu_assigned.get(value, 0), value))
        per_cpu_assigned[cpu] = per_cpu_assigned.get(cpu, 0) + 1
        items.append({
            "irq": irq, "description": str(entry.get("description", "")),
            "node": node if node >= 0 else None, "original": original,
            "desired": str(cpu), "cpu": cpu,
            "writable": os.access(affinity_path, os.W_OK),
            "path": str(affinity_path),
        })
    return {
        "status": "planned", "apply_allowed": bool(items), "irqbalance_active": False,
        "cpu_pool": format_cpu_set(candidates), "items": items,
        "note": "One logical CPU per IRQ is a conservative starting map, not a universal optimum. Kernel-managed IRQs can reject affinity writes; unsupported entries are skipped.",
    }


def _save_irq_state(state: Mapping[str, Any], state_file: Path = IRQ_STATE_FILE) -> None:
    if state_file.parent.is_symlink() or state_file.is_symlink():
        raise RuntimeError("Refusing to write IRQ ownership through a symbolic link.")
    state_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = state_file.with_name(state_file.name + ".tmp")
    if temporary.is_symlink():
        raise RuntimeError("Refusing to write IRQ state through a symbolic link.")
    temporary.write_text(json.dumps(state, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, state_file)


def apply_irq_affinity_plan(
    plan: Mapping[str, Any], irq_root: Path = PROC_IRQ_ROOT,
    state_file: Path = IRQ_STATE_FILE, irqbalance_active: bool | None = None,
) -> dict[str, Any]:
    """Apply explicit IRQ affinity changes with pre-write state and ownership-checked restore."""
    if os.geteuid() != 0:
        return {"ok": False, "message": "IRQ affinity writes require root; run this command with sudo."}
    active = read_irqbalance_active() if irqbalance_active is None else irqbalance_active
    if active:
        return {"ok": False, "message": "irqbalance is active; stop/configure it explicitly before using FLASH IRQ affinity."}
    if not plan.get("apply_allowed") or plan.get("status") != "planned":
        return {"ok": False, "message": "No applicable IRQ affinity plan was provided."}
    state: dict[str, Any] = {"marker": IRQ_STATE_MARKER, "entries": []}
    if state_file.exists():
        if state_file.is_symlink():
            return {"ok": False, "message": "IRQ state file is a symlink; refusing to overwrite it."}
        try:
            prior = json.loads(state_file.read_text(encoding="utf-8"))
            if not isinstance(prior, dict) or prior.get("marker") != IRQ_STATE_MARKER:
                return {"ok": False, "message": "Existing IRQ state ownership marker is invalid."}
            state = prior
        except (OSError, json.JSONDecodeError):
            return {"ok": False, "message": "Existing IRQ state is unreadable; refusing further writes."}
    records = {int(item["irq"]): item for item in state.get("entries", []) if isinstance(item, dict) and str(item.get("irq", "")).isdigit()}
    applied: list[int] = []
    skipped: list[str] = []
    failed: list[str] = []
    for item in plan.get("items", []):
        try:
            irq = int(item["irq"])
            desired = str(int(item["desired"]))
        except (KeyError, TypeError, ValueError):
            skipped.append("invalid plan item")
            continue
        if not re.fullmatch(r"\d+", desired):
            skipped.append(f"IRQ {irq}: invalid desired CPU")
            continue
        path = irq_root / str(irq) / "smp_affinity_list"
        if path.is_symlink() or not path.is_file():
            skipped.append(f"IRQ {irq}: affinity endpoint is absent or symlinked")
            continue
        current = read_text(path)
        expected = str(item.get("original", ""))
        if not current or current != expected:
            skipped.append(f"IRQ {irq}: affinity changed since plan; left untouched")
            continue
        if current == desired:
            continue
        entry = records.get(irq)
        if entry and (entry.get("path") != str(path) or entry.get("applied") != current):
            skipped.append(f"IRQ {irq}: existing FLASH ownership no longer matches; left untouched")
            continue
        # Preserve the first pre-FLASH affinity when updating an already-owned IRQ.
        original = str(entry.get("original", current)) if entry else current
        record = {"irq": irq, "path": str(path), "original": original, "applied": desired}
        records[irq] = record
        state["entries"] = [records[key] for key in sorted(records)]
        try:
            _save_irq_state(state, state_file)
            path.write_text(desired + "\n", encoding="utf-8")
            if read_text(path) != desired:
                raise OSError("kernel read-back did not match requested affinity")
            applied.append(irq)
        except (OSError, RuntimeError) as exc:
            # Keep the intent record so restore can inspect the live state after a partial failure.
            failed.append(f"IRQ {irq}: {exc}")
    return {"ok": not failed, "applied": applied, "skipped": skipped, "failed": failed,
            "message": f"Applied {len(applied)} IRQ affinity change(s); no unsupported or managed IRQ was forced."}


def restore_irq_affinity(
    irq_root: Path = PROC_IRQ_ROOT, state_file: Path = IRQ_STATE_FILE,
) -> dict[str, Any]:
    """Restore only IRQ affinities that still equal FLASH's recorded applied values."""
    if os.geteuid() != 0:
        return {"ok": False, "message": "IRQ affinity restoration requires root."}
    if not state_file.exists():
        return {"ok": True, "restored": [], "skipped": [], "failed": [], "message": "No FLASH IRQ state exists."}
    if state_file.is_symlink() or state_file.parent.is_symlink():
        return {"ok": False, "message": "IRQ state path is symlinked; no restoration attempted."}
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "message": "IRQ state is unreadable; preserved for manual recovery."}
    if not isinstance(state, dict) or state.get("marker") != IRQ_STATE_MARKER or not isinstance(state.get("entries"), list):
        return {"ok": False, "message": "IRQ state identity check failed; preserved for manual recovery."}
    restored: list[int] = []
    skipped: list[str] = []
    failed: list[str] = []
    remaining: list[dict[str, Any]] = []
    for record in state["entries"]:
        try:
            irq = int(record["irq"])
            original = str(record["original"])
            applied = str(record["applied"])
            path = irq_root / str(irq) / "smp_affinity_list"
            if record.get("path") != str(path) or path.is_symlink() or not path.is_file():
                skipped.append(f"IRQ {irq}: endpoint changed or disappeared")
                remaining.append(record)
                continue
            if read_text(path) != applied:
                skipped.append(f"IRQ {irq}: changed by another actor; not overwritten")
                continue
            path.write_text(original + "\n", encoding="utf-8")
            if read_text(path) != original:
                raise OSError("restore read-back mismatch")
            restored.append(irq)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            failed.append(f"invalid IRQ state entry: {exc}")
            remaining.append(record)
    if remaining:
        state["entries"] = remaining
        try:
            _save_irq_state(state, state_file)
        except OSError as exc:
            failed.append(f"could not update retained IRQ state: {exc}")
    else:
        try:
            state_file.unlink()
        except OSError as exc:
            failed.append(f"could not remove completed IRQ state: {exc}")
    return {"ok": not failed, "restored": restored, "skipped": skipped, "failed": failed,
            "message": f"Restored {len(restored)} IRQ affinity setting(s); external changes were preserved."}


def discover_interrupt_report(
    interrupts_path: Path = PROC_INTERRUPTS,
    softirqs_path: Path = PROC_SOFTIRQS,
    irq_root: Path = PROC_IRQ_ROOT,
) -> dict[str, Any]:
    """Return hard IRQ, softirq, and affinity telemetry without making changes."""
    interrupts = parse_interrupt_counter_table(read_text(interrupts_path))
    softirqs = parse_interrupt_counter_table(read_text(softirqs_path))
    return {
        "hardware_interrupts": interrupts,
        "softirqs": softirqs,
        "cpu_time_counters": parse_proc_cpu_times(read_text(PROC_STAT)),
        "affinity": discover_irq_affinity(irq_root),
        "irqbalance_active": read_irqbalance_active(),
        "source": [str(interrupts_path), str(softirqs_path), str(irq_root)],
        "note": "Interrupt counts are cumulative counters. IRQ affinity changes may be rejected for kernel-managed/device-managed vectors; irqbalance should remain the owner unless deliberately disabled.",
    }


def classify_kernel_thread(comm: str) -> str | None:
    """Classify common Linux kernel worker threads for read-only system telemetry."""
    name = comm.strip().lower()
    if re.fullmatch(r"ksoftirqd/\d+", name):
        return "softirq"
    if name.startswith("irq/"):
        return "threaded-irq"
    if name.startswith("kworker/"):
        return "workqueue"
    if re.fullmatch(r"migration/\d+", name):
        return "cpu-migration"
    if name.startswith("rcu"):
        return "rcu"
    if name.startswith("watchdog"):
        return "watchdog"
    if name.startswith("kswapd"):
        return "memory-reclaim"
    if name in {"kthreadd", "ksoftirqd", "kworker", "migration"}:
        return "kernel-core"
    return None


def discover_kernel_threads(proc_root: Path = Path("/proc"), limit: int = 128) -> dict[str, Any]:
    """Inventory selected Linux kernel threads without changing their scheduler state."""
    groups: dict[str, int] = {}
    entries: list[dict[str, Any]] = []
    try:
        processes = sorted((p for p in proc_root.iterdir() if p.is_dir() and p.name.isdigit()),
                           key=lambda p: int(p.name))
    except OSError:
        processes = []
    for process in processes:
        comm = read_text(process / "comm")
        category = classify_kernel_thread(comm)
        if category is None:
            continue
        # Kernel threads have no userspace executable and an empty cmdline.
        # This avoids classifying a user process that merely chose a similar name.
        if (process / "exe").exists() or read_text(process / "cmdline"):
            continue
        try:
            thread_count = sum(1 for path in (process / "task").iterdir() if path.name.isdigit())
        except OSError:
            thread_count = 1
        groups[category] = groups.get(category, 0) + 1
        if len(entries) < max(0, int(limit)):
            entries.append({"pid": int(process.name), "comm": comm, "category": category,
                            "thread_count": max(1, thread_count)})
    return {
        "available": bool(entries),
        "process_count": sum(groups.values()),
        "groups": groups,
        "threads": entries,
        "source": str(proc_root),
        "note": "Kernel threads are enumerated for telemetry only. Their affinity and scheduling policy remain kernel-managed.",
    }


def discover_system_report(interval: float = 1.0) -> dict[str, Any]:
    """Combine Windows Task Manager System, System Interrupts and System Idle Process analogues."""
    return {
        "model": "Linux kernel/system activity view",
        "windows_analogue": ["System", "System Interrupts", "System Idle Process"],
        "utilization": sample_cpu_time_percentages(interval=interval),
        "idle": discover_idle_report(),
        "interrupts": discover_interrupt_report(),
        "kernel_threads": discover_kernel_threads(),
        "note": "Linux does not provide one tunable System or System Idle Process. This view combines kernel CPU time, per-CPU idle accounting, IRQ/softirq counters and kernel-thread inventory; kernel scheduling remains authoritative.",
    }


def read_process_uid(proc_status: Path) -> int | None:
    for line in read_text(proc_status).splitlines():
        if line.startswith("Uid:"):
            fields = line.split()
            try:
                return int(fields[1])
            except (IndexError, ValueError):
                return None
    return None



def inspect_process_threads(
    pid: int,
    proc_root: Path = Path("/proc"),
    get_affinity: Callable[[int], set[int]] = os.sched_getaffinity,
) -> dict[str, Any]:
    """Read one process's task list and per-thread CPU masks without changing them."""
    if isinstance(pid, bool) or int(pid) <= 1:
        raise ValueError("pid must identify a user process greater than 1")
    pid = int(pid)
    process = proc_root / str(pid)
    if not process.is_dir():
        raise FileNotFoundError(f"Process {pid} does not exist in {proc_root}")
    process_uid = read_process_uid(process / "status")
    task_root = process / "task"
    try:
        task_paths = sorted(
            (path for path in task_root.iterdir() if path.is_dir() and path.name.isdigit()),
            key=lambda path: int(path.name),
        )
    except OSError as exc:
        raise RuntimeError(f"Cannot inspect thread list for PID {pid}: {exc}") from exc
    threads: list[dict[str, Any]] = []
    for task in task_paths:
        tid = int(task.name)
        try:
            allowed = sorted(set(int(cpu) for cpu in get_affinity(tid)))
        except (OSError, ProcessLookupError, PermissionError) as exc:
            allowed = []
            affinity_error = str(exc)
        else:
            affinity_error = None
        threads.append({
            "tid": tid,
            "name": read_text(task / "comm", "unknown"),
            "allowed_cpus": allowed,
            "allowed_cpu_count": len(allowed),
            "affinity_error": affinity_error,
        })
    return {
        "pid": pid,
        "uid": process_uid,
        "thread_count": len(threads),
        "threads": threads,
        "source": str(task_root),
        "read_only": True,
    }


NOISE_STATE_FILE = Path.home() / ".local/state/flash-hardware-scheduler/noise-state.json"
NOISE_FOREGROUND_SLACK_NS = 5_000
NOISE_BACKGROUND_SLACK_NS = 1_000_000
NOISE_MAX_SLACK_NS = 1_000_000_000
NOISE_PROTECTED_NAMES = {
    "pipewire", "pipewire-pulse", "wireplumber", "pulseaudio", "pulseaudio.real",
    "jackd", "jackdbus", "alsa", "alsactl", "rtkit-daemon",
    "networkmanager", "wpa_supplicant", "iwd", "dhcpcd", "systemd-network",
    "bluetoothd", "dbus-daemon", "systemd", "systemd-logind", "polkitd",
    "xorg", "xwayland", "gnome-shell", "kwin_x11", "kwin_wayland",
    "plasmashell", "xfce4-panel", "xfwm4", "xfsettingsd", "dwm", "picom",
    "openbox", "mutter", "sway", "wayfire", "labwc", "weston",
    "ibus-daemon", "fcitx", "fcitx5", "onboard", "orca",
    "gnome-keyring-daemon", "ssh-agent", "gpg-agent",
    "firefox", "firefox-esr", "chromium", "chromium-browser",
    "chrome", "google-chrome", "brave", "msedge",
    "discord", "teams", "zoom", "obs", "obs-studio",
    "vlc", "mpv", "spotify", "clementine", "audacious",
    "flash-process-director", "flash-hardware-scheduler",
    "flash-performance-tuner", "flash-startup-manager",
}


def validate_timer_slack_ns(value: int) -> int:
    if isinstance(value, bool):
        raise ValueError("timer slack must be an integer number of nanoseconds")
    parsed = int(value)
    if parsed < 0 or parsed > NOISE_MAX_SLACK_NS:
        raise ValueError(f"timer slack must be between 1 and {NOISE_MAX_SLACK_NS} nanoseconds")
    return parsed


def timer_slack_target(comm: str, role: str) -> int | None:
    if role not in {"foreground", "background"}:
        raise ValueError("role must be foreground or background")
    name = comm.strip().casefold()
    if not name or name in NOISE_PROTECTED_NAMES:
        return None
    if name.startswith(("flash-", "pipewire", "wireplumber", "pulseaudio", "kworker", "ksoftirqd", "irq/")):
        return None
    return NOISE_FOREGROUND_SLACK_NS if role == "foreground" else NOISE_BACKGROUND_SLACK_NS


def parse_xprop_active_window_pid(root_output: str, window_output: str) -> int | None:
    window = re.search(r"window id\s*#\s*(0x[0-9a-f]+)", root_output, re.IGNORECASE)
    if not window or window.group(1).lower() == "0x0":
        return None
    match = re.search(r"_NET_WM_PID(?:\([^)]*\))?\s*=\s*(\d+)", window_output)
    if not match:
        return None
    pid = int(match.group(1))
    return pid if pid > 1 else None


def discover_active_window_pid() -> int | None:
    """Return the active X11/EWMH window PID; never guess on Wayland."""
    if os.environ.get("XDG_SESSION_TYPE", "").casefold() == "wayland":
        return None
    if not os.environ.get("DISPLAY") or not shutil.which("xprop"):
        return None
    try:
        root = subprocess.run(
            ["xprop", "-root", "_NET_ACTIVE_WINDOW"],
            check=False, capture_output=True, text=True, timeout=2,
        )
        if root.returncode != 0:
            return None
        match = re.search(r"window id\s*#\s*(0x[0-9a-f]+)", root.stdout, re.IGNORECASE)
        if not match or match.group(1).lower() == "0x0":
            return None
        window = subprocess.run(
            ["xprop", "-id", match.group(1), "_NET_WM_PID"],
            check=False, capture_output=True, text=True, timeout=2,
        )
        if window.returncode != 0:
            return None
        return parse_xprop_active_window_pid(root.stdout, window.stdout)
    except (OSError, subprocess.SubprocessError):
        return None


def _proc_start_time(path: Path) -> str:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
        close = raw.rfind(")")
        if close < 0:
            return ""
        fields = raw[close + 1:].split()
        return fields[19] if len(fields) > 19 else ""
    except OSError:
        return ""


def _read_timer_slack_path(path: Path) -> int:
    value = int(path.read_text(encoding="ascii").strip(), 10)
    if value < 0:
        raise ValueError("kernel returned a negative timer slack value")
    return value


def _write_timer_slack_path(path: Path, value: int, allow_original: bool = False) -> None:
    if allow_original:
        target = int(value)
        if target < 0 or target > (2**63 - 1):
            raise ValueError("saved timer slack value is outside the kernel integer range")
    else:
        target = validate_timer_slack_ns(value)
    path.write_text(f"{target}\n", encoding="ascii")
    readback = _read_timer_slack_path(path)
    if readback != target:
        raise RuntimeError(f"timer slack read-back mismatch: requested {target}, received {readback}")


def _load_noise_state(path: Path) -> dict[str, Any]:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _save_noise_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def inspect_process_timer_slack(
    pid: int,
    proc_root: Path = Path("/proc"),
) -> dict[str, Any]:
    if isinstance(pid, bool) or int(pid) <= 1:
        raise ValueError("pid must identify a user process greater than 1")
    process = proc_root / str(int(pid))
    if not process.is_dir():
        raise FileNotFoundError(f"Process {pid} does not exist")
    comm = read_text(process / "comm", "unknown")
    uid = read_process_uid(process / "status")
    task_root = process / "task"
    entries: list[dict[str, Any]] = []
    for task in sorted(
        (item for item in task_root.iterdir() if item.is_dir() and item.name.isdigit()),
        key=lambda item: int(item.name),
    ):
        timer_path = task / "timerslack_ns"
        try:
            value = _read_timer_slack_path(timer_path)
        except (OSError, ValueError):
            value = None
        entries.append({
            "tid": int(task.name),
            "name": read_text(task / "comm", "unknown"),
            "timerslack_ns": value,
            "available": value is not None,
        })
    return {
        "pid": int(pid),
        "uid": uid,
        "comm": comm,
        "thread_count": len(entries),
        "threads": entries,
        "protected": timer_slack_target(comm, "background") is None,
        "read_only": True,
    }


def apply_process_timer_slack(
    pid: int,
    role: str,
    proc_root: Path = Path("/proc"),
    state_file: Path = NOISE_STATE_FILE,
    caller_uid: int | None = None,
    effective_uid: int | None = None,
) -> dict[str, Any]:
    if isinstance(pid, bool) or int(pid) <= 1:
        raise ValueError("pid must identify a user process greater than 1")
    if role not in {"foreground", "background"}:
        raise ValueError("role must be foreground or background")
    pid = int(pid)
    process = proc_root / str(pid)
    if not process.is_dir():
        raise FileNotFoundError(f"Process {pid} does not exist")
    uid = read_process_uid(process / "status")
    owner_uid = os.getuid() if caller_uid is None else int(caller_uid)
    euid = os.geteuid() if effective_uid is None else int(effective_uid)
    if uid is None:
        raise PermissionError("Cannot verify process ownership; refusing timer-slack tuning")
    if euid != 0 and uid != owner_uid:
        raise PermissionError("Only root or the owning user may tune process timer slack")
    comm = read_text(process / "comm", "")
    target = timer_slack_target(comm, role)
    if target is None:
        raise ValueError(f"Process {comm or pid} is protected from automatic timer-slack changes")
    process_start = _proc_start_time(process / "stat")
    if not process_start:
        raise RuntimeError(f"Cannot verify process identity for PID {pid}")
    task_root = process / "task"
    state_path = Path(state_file)
    state = _load_noise_state(state_path)
    records = state.setdefault("threads", {})
    applied = skipped = conflicts = unchanged = 0

    for task in sorted(
        (item for item in task_root.iterdir() if item.is_dir() and item.name.isdigit()),
        key=lambda item: int(item.name),
    ):
        tid = int(task.name)
        timer_path = task / "timerslack_ns"
        thread_start = _proc_start_time(task / "stat")
        if not thread_start or not timer_path.is_file():
            skipped += 1
            continue
        key = f"{pid}:{tid}"
        try:
            current = _read_timer_slack_path(timer_path)
        except (OSError, ValueError):
            skipped += 1
            continue
        record = records.get(key)
        if record:
            identity_matches = (
                record.get("process_start") == process_start
                and record.get("thread_start") == thread_start
                and record.get("comm") == comm
                and int(record.get("uid", -1)) == uid
            )
            if not identity_matches or current != int(record.get("applied", -1)):
                conflicts += 1
                continue
            original = int(record["original"])
        else:
            if current == target:
                continue
            original = current
        if current != target:
            try:
                _write_timer_slack_path(timer_path, target)
            except (OSError, ValueError, RuntimeError):
                skipped += 1
                continue
            applied += 1
        else:
            unchanged += 1
        records[key] = {
            "pid": pid, "tid": tid, "uid": uid, "comm": comm,
            "process_start": process_start, "thread_start": thread_start,
            "original": original, "applied": target, "role": role,
        }

    if applied or conflicts:
        state["version"] = 1
        state["updated_at"] = int(time.time())
        _save_noise_state(state_path, state)
    return {
        "pid": pid, "uid": uid, "comm": comm, "role": role,
        "target_timerslack_ns": target, "applied": applied,
        "unchanged": unchanged, "skipped": skipped, "conflicts": conflicts,
        "state_file": str(state_path),
    }


def restore_process_timer_slack(
    state_file: Path = NOISE_STATE_FILE,
    proc_root: Path = Path("/proc"),
    caller_uid: int | None = None,
    pid_filter: set[int] | None = None,
) -> dict[str, int]:
    state_path = Path(state_file)
    state = _load_noise_state(state_path)
    records = state.get("threads", {})
    if not isinstance(records, dict):
        return {"restored": 0, "conflicts": 1, "missing": 0}
    owner_uid = os.getuid() if caller_uid is None else int(caller_uid)
    restored = conflicts = missing = 0
    for key, record in list(records.items()):
        try:
            pid, tid = int(record["pid"]), int(record["tid"])
            uid = int(record["uid"])
            if pid <= 1 or tid <= 1:
                raise ValueError("invalid process identity")
        except (KeyError, TypeError, ValueError):
            conflicts += 1
            continue
        if pid_filter is not None and pid not in pid_filter:
            continue
        if os.geteuid() != 0 and uid != owner_uid:
            conflicts += 1
            continue
        process = proc_root / str(pid)
        task = process / "task" / str(tid)
        timer_path = task / "timerslack_ns"
        if not process.is_dir() or not task.is_dir():
            missing += 1
            records.pop(key, None)
            continue
        if (
            _proc_start_time(process / "stat") != str(record.get("process_start", ""))
            or _proc_start_time(task / "stat") != str(record.get("thread_start", ""))
            or read_text(process / "comm", "") != str(record.get("comm", ""))
            or read_process_uid(process / "status") != uid
        ):
            conflicts += 1
            continue
        try:
            current = _read_timer_slack_path(timer_path)
            if current != int(record["applied"]):
                conflicts += 1
                continue
            _write_timer_slack_path(timer_path, int(record["original"]), allow_original=True)
            records.pop(key, None)
            restored += 1
        except (OSError, ValueError, RuntimeError, KeyError):
            conflicts += 1

    if records:
        state["threads"] = records
        _save_noise_state(state_path, state)
    else:
        try:
            state_path.unlink()
        except FileNotFoundError:
            pass
    return {"restored": restored, "conflicts": conflicts, "missing": missing}


def _discover_user_process_ids(proc_root: Path, uid: int) -> list[int]:
    result: list[int] = []
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return result
    for entry in entries:
        if not entry.name.isdigit() or int(entry.name) <= 1:
            continue
        if read_process_uid(entry / "status") != uid:
            continue
        if not (entry / "exe").exists() and not read_text(entry / "cmdline"):
            continue
        result.append(int(entry.name))
    return sorted(result)


def apply_scheduler_noise_cycle(
    active_pid: int | None,
    proc_root: Path = Path("/proc"),
    state_file: Path = NOISE_STATE_FILE,
    uid: int | None = None,
) -> dict[str, Any]:
    """Tune only user processes when a reliable X11 active-window PID is available."""
    owner_uid = os.getuid() if uid is None else int(uid)
    if active_pid is None or int(active_pid) <= 1:
        restored = restore_process_timer_slack(state_file, proc_root, caller_uid=owner_uid)
        return {
            "ok": False, "active_pid": None, "managed_processes": 0,
            "reason": "No active X11/EWMH window PID was found; automatic tuning was skipped.",
            "restore": restored,
        }
    process_ids = _discover_user_process_ids(proc_root, owner_uid)
    manageable_pids = set(process_ids) - {os.getpid()}
    if int(active_pid) not in manageable_pids:
        restored = restore_process_timer_slack(state_file, proc_root, caller_uid=owner_uid)
        return {
            "ok": False, "active_pid": int(active_pid), "managed_processes": 0,
            "reason": "The active window PID is not a live process owned by this desktop user; automatic tuning was skipped.",
            "restore": restored,
        }
    managed = writes = conflicts = 0
    errors: list[str] = []
    desired_pids: set[int] = set()
    for pid in process_ids:
        if pid == os.getpid():
            continue
        comm = read_text(proc_root / str(pid) / "comm", "")
        role = "foreground" if pid == int(active_pid) else "background"
        target = timer_slack_target(comm, role)
        if target is None:
            continue
        try:
            outcome = apply_process_timer_slack(
                pid, role, proc_root=proc_root, state_file=state_file,
                caller_uid=owner_uid, effective_uid=os.geteuid(),
            )
            desired_pids.add(pid)
            managed += 1
            writes += outcome["applied"]
            conflicts += outcome["conflicts"]
        except (OSError, RuntimeError, ValueError, PermissionError) as exc:
            errors.append(f"PID {pid} ({comm}): {exc}")

    # Restore FLASH-managed processes that became protected or exited.
    state = _load_noise_state(Path(state_file))
    records = state.get("threads", {})
    if not isinstance(records, dict):
        records = {}
    stale_pids: set[int] = set()
    for record in records.values():
        if not isinstance(record, dict):
            continue
        try:
            recorded_pid = int(record.get("pid", -1))
        except (TypeError, ValueError):
            continue
        if recorded_pid not in desired_pids:
            stale_pids.add(recorded_pid)
    restored = 0
    if stale_pids:
        result = restore_process_timer_slack(
            Path(state_file), proc_root, caller_uid=owner_uid, pid_filter=stale_pids
        )
        restored = result["restored"]
        conflicts += result["conflicts"]
    return {
        "ok": not errors and not conflicts, "active_pid": int(active_pid),
        "managed_processes": managed, "thread_values_changed": writes,
        "restored_threads": restored, "conflicts": conflicts, "errors": errors,
    }


def scheduler_noise_daemon(interval: float = 3.0) -> int:
    if os.geteuid() == 0:
        print("[FLASH][NOISE][ERROR] Run the scheduler-noise daemon as the desktop user, not root.", file=sys.stderr)
        return 2
    if not 1 <= interval <= 30:
        print("[FLASH][NOISE][ERROR] Poll interval must be between 1 and 30 seconds.", file=sys.stderr)
        return 2
    print("[FLASH][NOISE] Monitoring X11/EWMH foreground application; Wayland is observe-only.", flush=True)
    last_signature: str | None = None
    try:
        while True:
            active_pid = discover_active_window_pid()
            result = apply_scheduler_noise_cycle(active_pid)
            signature = json.dumps(result, sort_keys=True)
            if signature != last_signature:
                print("[FLASH][NOISE] " + signature, flush=True)
                last_signature = signature
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        restored = restore_process_timer_slack()
        print(f"[FLASH][NOISE] Restored {restored['restored']} FLASH-owned timer-slack value(s).", flush=True)
    return 0


def build_thread_affinity_assignments(
    thread_ids: Sequence[int],
    cpus: Sequence[int] | set[int],
    strategy: str = "shared",
) -> dict[int, list[int]]:
    """Build deterministic shared-mask or one-CPU-per-thread affinity assignments."""
    if strategy not in {"shared", "spread"}:
        raise ValueError("strategy must be shared or spread")
    ordered_cpus = sorted(set(int(cpu) for cpu in cpus))
    if thread_ids and not ordered_cpus:
        raise ValueError("At least one CPU is required for thread affinity assignments")
    assignments: dict[int, list[int]] = {}
    for index, raw_tid in enumerate(thread_ids):
        tid = int(raw_tid)
        if strategy == "shared":
            assignments[tid] = list(ordered_cpus)
        else:
            assignments[tid] = [ordered_cpus[index % len(ordered_cpus)]]
    return assignments


def tune_process_threads(
    pid: int,
    profile: str = "balanced",
    cluster: str = "auto",
    smt_mode: str = "auto",
    strategy: str = "shared",
    threads: int | None = None,
    hardware: Mapping[str, Any] | None = None,
    proc_root: Path = Path("/proc"),
    get_affinity: Callable[[int], set[int]] = os.sched_getaffinity,
    set_affinity: Callable[[int, set[int]], None] = os.sched_setaffinity,
    caller_uid: int | None = None,
    effective_uid: int | None = None,
) -> dict[str, Any]:
    """Tune only one process's threads and never expand any thread's current cpuset."""
    if strategy not in {"shared", "spread"}:
        raise ValueError("strategy must be shared or spread")
    pid = int(pid)
    process = proc_root / str(pid)
    if pid <= 1 or not process.is_dir():
        raise ValueError("pid must identify an existing user process greater than 1")
    process_uid = read_process_uid(process / "status")
    owner_uid = os.getuid() if caller_uid is None else int(caller_uid)
    euid = os.geteuid() if effective_uid is None else int(effective_uid)
    if euid != 0 and process_uid != owner_uid:
        raise PermissionError("Only root or the owning user may tune this process's threads")
    if process_uid is None:
        raise PermissionError("Cannot verify target process ownership; refusing thread tuning")
    if not read_text(process / "cmdline") and not (process / "exe").exists():
        raise PermissionError("Kernel threads and processes without a userspace executable cannot be tuned by FLASH")

    inventory = dict(hardware or discover_hardware())
    topology = inventory.get("topology", {})
    rankings_raw = inventory.get("amd_preferred_core_rankings", {})
    rankings = {
        int(cpu): int(rank) for cpu, rank in rankings_raw.items()
        if str(cpu).isdigit() and str(rank).lstrip("-").isdigit()
    } if isinstance(rankings_raw, Mapping) else {}
    selected = select_cpus(
        topology, profile, rankings, cluster=cluster, smt_mode=smt_mode,
        threads=threads,
    )
    effective_smt = _effective_smt_mode(profile, smt_mode)
    ordered_selected = _ordered_cpu_selection(topology, selected, effective_smt)
    snapshot = inspect_process_threads(pid, proc_root, get_affinity)
    if not snapshot["threads"]:
        return {"ok": False, "pid": pid, "changed_tids": [], "skipped": ["No live threads were found."]}

    changed: list[int] = []
    skipped: list[str] = []
    spread_index = 0
    for item in snapshot["threads"]:
        tid = int(item["tid"])
        current = set(item["allowed_cpus"])
        candidates = [cpu for cpu in ordered_selected if cpu in current]
        if not candidates:
            skipped.append(f"TID {tid}: selected CPUs do not intersect its current allowed mask")
            continue
        target = set(candidates) if strategy == "shared" else {candidates[spread_index % len(candidates)]}
        if strategy == "spread":
            spread_index += 1
        if target == current:
            continue
        try:
            set_affinity(tid, target)
            changed.append(tid)
        except (OSError, ProcessLookupError, PermissionError) as exc:
            skipped.append(f"TID {tid}: {exc}")
    return {
        "ok": not skipped,
        "pid": pid,
        "uid": process_uid,
        "profile": profile,
        "cluster": cluster,
        "smt_mode": effective_smt,
        "strategy": strategy,
        "cpu_set": format_cpu_set(selected),
        "changed_tids": changed,
        "thread_count": len(snapshot["threads"]),
        "skipped": skipped,
        "note": "Thread masks are intersected with each thread's existing cpuset. Spread mode pins each selected thread to one allowed logical CPU; it does not alter hardware SMT state.",
    }


def simulate_hybrid_topology(
    p_cores: int = 6,
    e_cores: int = 8,
    p_smt_threads: int = 2,
) -> dict[str, Any]:
    """Create a synthetic P/E/SMT topology for tests and demonstrations only."""
    for name, value, minimum, maximum in (
        ("p_cores", p_cores, 1, 256),
        ("e_cores", e_cores, 0, 512),
        ("p_smt_threads", p_smt_threads, 1, 4),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise ValueError(f"{name} must be an integer from {minimum} to {maximum}")
    online: list[int] = []
    performance: list[int] = []
    efficiency: list[int] = []
    capacity: dict[str, int] = {}
    sibling_groups: dict[str, list[int]] = {}
    core_groups: list[dict[str, Any]] = []
    cpu = 0
    core_index = 0
    for _ in range(p_cores):
        group = list(range(cpu, cpu + p_smt_threads))
        online.extend(group)
        performance.extend(group)
        for logical in group:
            capacity[str(logical)] = 1024
            sibling_groups[str(logical)] = list(group)
        core_groups.append({
            "core_index": core_index,
            "logical_cpus": list(group),
            "primary_cpu": group[0],
            "smt_siblings": list(group[1:]),
            "logical_thread_count": len(group),
            "smt_active_for_core": len(group) > 1,
            "core_class": "performance",
            "capacity": 1024,
        })
        cpu += p_smt_threads
        core_index += 1
    for _ in range(e_cores):
        group = [cpu]
        online.extend(group)
        efficiency.extend(group)
        capacity[str(cpu)] = 512
        sibling_groups[str(cpu)] = list(group)
        core_groups.append({
            "core_index": core_index,
            "logical_cpus": list(group),
            "primary_cpu": cpu,
            "smt_siblings": [],
            "logical_thread_count": 1,
            "smt_active_for_core": False,
            "core_class": "efficiency",
            "capacity": 512,
        })
        cpu += 1
        core_index += 1
    topology = {
        "architecture": "hybrid" if e_cores else "homogeneous-or-unclassified",
        "source": "FLASH-synthetic-topology-simulator",
        "online_cpus": online,
        "logical_cpu_count": len(online),
        "physical_core_count": len(core_groups),
        "primary_cpus": [item["primary_cpu"] for item in core_groups],
        "performance_cpus": performance if performance else list(online),
        "efficiency_cpus": efficiency,
        "low_power_efficiency_cpus": [],
        "capacity": capacity,
        "type_groups": {"intel_core": performance, "intel_atom": efficiency},
        "sibling_groups": sibling_groups,
        "core_groups": core_groups,
        "smt": {
            "supported": p_smt_threads > 1,
            "active": p_smt_threads > 1,
            "control": "simulated",
            "source": "synthetic",
            "maximum_threads_per_core": p_smt_threads,
        },
        "simulation_only": True,
    }
    return {
        "simulation_only": True,
        "hardware_identity_modified": False,
        "warning": "Synthetic topology only: this simulation does not alter kernel CPU topology, CPUID, /proc, sysfs, firmware identity or what other applications detect.",
        "topology": topology,
    }

def tune_dwm_processes(
    hardware: Mapping[str, Any] | None = None,
    proc_root: Path = Path("/proc"),
    uid: int | None = None,
    set_affinity: Callable[[int, set[int]], None] = os.sched_setaffinity,
    get_affinity: Callable[[int], set[int]] = os.sched_getaffinity,
) -> dict[str, Any]:
    """Apply the interactive CPU mask only to this user's Linux dwm process threads."""
    owner_uid = os.getuid() if uid is None else int(uid)
    inventory = dict(hardware or discover_hardware())
    topology = inventory.get("topology", {})
    rankings_raw = inventory.get("amd_preferred_core_rankings", {})
    rankings = {int(cpu): int(rank) for cpu, rank in rankings_raw.items()
                if str(cpu).isdigit() and str(rank).lstrip("-").isdigit()}
    desired = select_cpus(topology, "interactive", rankings)
    matched_pids: list[int] = []
    changed_tids: list[int] = []
    skipped: list[str] = []
    if not desired:
        return {"ok": False, "message": "No online CPU topology available; DWM affinity was not changed."}
    try:
        proc_entries = sorted((p for p in proc_root.iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
    except OSError as exc:
        return {"ok": False, "message": f"Cannot inspect process table: {exc}"}
    for process in proc_entries:
        pid = int(process.name)
        if read_text(process / "comm") != "dwm" or read_process_uid(process / "status") != owner_uid:
            continue
        matched_pids.append(pid)
        task_root = process / "task"
        try:
            tasks = sorted((p for p in task_root.iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
        except OSError:
            tasks = [process]
        for task in tasks:
            tid = int(task.name) if task.name.isdigit() else pid
            try:
                current = set(get_affinity(tid))
                target = desired & current
                if not target:
                    skipped.append(f"TID {tid}: desired CPU mask does not intersect current allowed mask")
                    continue
                if target != current:
                    set_affinity(tid, target)
                    changed_tids.append(tid)
            except (OSError, ProcessLookupError, PermissionError) as exc:
                skipped.append(f"TID {tid}: {exc}")
    return {
        "ok": not skipped,
        "uid": owner_uid,
        "pids": matched_pids,
        "threads_tuned": changed_tids,
        "cpu_set": format_cpu_set(desired),
        "skipped": skipped,
        "message": (f"Applied interactive CPU placement to {len(changed_tids)} DWM thread(s)." if changed_tids
                    else ("DWM is not running for this user; watcher will retry." if not matched_pids
                          else "DWM already matches the selected affinity or was left unchanged.")),
    }


def dwm_watch(interval: float) -> int:
    """Long-running user-session watcher for the native Linux dwm window manager."""
    if os.geteuid() == 0:
        print("Run the DWM watcher as the desktop user, not as root.", file=sys.stderr)
        return 2
    if not 1 <= interval <= 60:
        print("DWM watcher interval must be between 1 and 60 seconds.", file=sys.stderr)
        return 2
    print("[FLASH][DWM] Watching this user's dwm process; Linux compositor services are not modified.", flush=True)
    last_signature: tuple[Any, ...] | None = None
    while True:
        result = tune_dwm_processes()
        signature = (tuple(result.get("pids", [])), tuple(result.get("threads_tuned", [])), tuple(result.get("skipped", [])))
        if signature != last_signature:
            print("[FLASH][DWM] " + str(result.get("message", "No status")), flush=True)
            last_signature = signature
        time.sleep(interval)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "windows11":
        hardware = discover_hardware()
        if args.windows11_action == "status":
            print_json(windows11_scheduler_status(hardware))
            return 0
        if args.windows11_action == "plan":
            try:
                allowed = set(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
                print_json(build_windows11_plan(hardware, args.role, allowed))
                return 0
            except (RuntimeError, ValueError) as exc:
                print(f"[FLASH][WINDOWS11][ERROR] {exc}", file=sys.stderr)
                return 2
        if args.windows11_action == "run":
            command = list(args.command)
            if command and command[0] == "--":
                command = command[1:]
            return run_windows11_profile(args.role, command)
    if args.action == "hardware":
        print_json(discover_hardware())
        return 0
    if args.action == "plan":
        hardware = discover_hardware()
        try:
            allowed = set(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
            print_json(build_plan(hardware, args.profile, allowed))
            return 0
        except (RuntimeError, ValueError) as exc:
            print(f"[FLASH][SCHEDULER][ERROR] {exc}", file=sys.stderr)
            return 2
    if args.action == "run":
        command = list(args.command)
        if command and command[0] == "--":
            command = command[1:]
        return run_profile(args.profile, command, args.uclamp_min, args.uclamp_max)
    if args.action == "idle":
        print_json({"idle": discover_idle_report(), "utilization": sample_cpu_time_percentages(interval=args.interval)})
        return 0
    if args.action == "system":
        print_json(discover_system_report(interval=args.interval))
        return 0
    if args.action == "interrupts":
        if args.interrupt_action == "status":
            print_json(discover_interrupt_report())
            return 0
        if args.interrupt_action in {"plan", "apply"}:
            topology = discover_cpu_topology()
            table = parse_interrupt_counter_table(read_text(PROC_INTERRUPTS))
            plan = build_irq_affinity_plan(table, PROC_IRQ_ROOT, topology, irqbalance_active=read_irqbalance_active())
            if args.interrupt_action == "plan":
                print_json(plan)
                return 0
            result = apply_irq_affinity_plan(plan)
            print_json(result)
            return 0 if result.get("ok") else 2
        if args.interrupt_action == "restore":
            result = restore_irq_affinity()
            print_json(result)
            return 0 if result.get("ok") else 2
    if args.action == "noise":
        if args.noise_action == "status":
            active_pid = discover_active_window_pid()
            print_json({
                "session_type": os.environ.get("XDG_SESSION_TYPE", "unknown"),
                "display": bool(os.environ.get("DISPLAY")),
                "xprop_available": bool(shutil.which("xprop")),
                "active_window_pid": active_pid,
                "automatic_tuning_supported": active_pid is not None,
                "foreground_slack_ns": NOISE_FOREGROUND_SLACK_NS,
                "background_slack_ns": NOISE_BACKGROUND_SLACK_NS,
                "protected_processes": sorted(NOISE_PROTECTED_NAMES),
                "note": "The daemon makes no changes unless X11/EWMH identifies an active application. Audio, network, desktop, input, browser and communication processes are protected.",
            })
            return 0
        if args.noise_action == "scan":
            reports = []
            for pid in _discover_user_process_ids(Path("/proc"), os.getuid()):
                try:
                    reports.append(inspect_process_timer_slack(pid))
                except (OSError, ValueError):
                    continue
            print_json({"processes": reports, "read_only": True})
            return 0
        if args.noise_action == "apply":
            try:
                result = apply_process_timer_slack(args.pid, args.role)
                print_json(result)
                return 0 if not result["conflicts"] else 2
            except (OSError, RuntimeError, ValueError, PermissionError) as exc:
                print(f"[FLASH][NOISE][ERROR] {exc}", file=sys.stderr)
                return 2
        if args.noise_action == "restore":
            result = restore_process_timer_slack()
            print_json(result)
            return 0 if not result["conflicts"] else 2
        if args.noise_action == "daemon":
            return scheduler_noise_daemon(args.interval)
    if args.action == "dwm-watch":
        return dwm_watch(args.interval)
    return 2


def print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def run_profile(
    profile: str,
    command: Sequence[str],
    uclamp_min: int | None,
    uclamp_max: int | None,
    cluster: str = "auto",
    smt_mode: str = "auto",
    threads: int | None = None,
) -> int:
    if not command:
        print("A command is required after --.", file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        print("Run profiled applications as your normal user; do not run the workload as root.", file=sys.stderr)
        return 2
    hardware = discover_hardware()
    try:
        plan = apply_process_plan(
            profile, hardware, uclamp_min, uclamp_max,
            cluster=cluster, smt_mode=smt_mode, threads=threads,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"[FLASH][SCHEDULER][ERROR] {exc}", file=sys.stderr)
        return 2
    environment = build_workload_environment(
        hardware, profile, plan["threads_effective"], cluster=plan["cluster"],
        smt_mode=plan["smt_mode"],
        force_thread_hints=threads is not None,
    )
    print(
        f"[FLASH][SCHEDULER] profile={profile} cluster={plan['cluster']} "
        f"smt={plan['smt_mode']} cpus={plan['cpu_set']} "
        f"physical_cores={plan['physical_cores_selected']} "
        f"threads={plan['threads_effective']} accelerators={len(plan['accelerators'])}",
        file=sys.stderr, flush=True,
    )
    try:
        os.execvpe(command[0], list(command), environment)
    except FileNotFoundError:
        print(f"[FLASH][SCHEDULER][ERROR] executable not found: {command[0]}", file=sys.stderr)
        return 127
    except OSError as exc:
        print(f"[FLASH][SCHEDULER][ERROR] could not execute {command[0]}: {exc}", file=sys.stderr)
        return 126
    return 0


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _nonnegative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or a positive integer")
    return parsed


def _add_topology_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--cluster", choices=("auto", "all", "performance", "efficiency"),
        default="auto", help="select P cores, E cores, or the complete allowed CPU pool",
    )
    parser.add_argument(
        "--smt-mode", choices=("auto", "on", "off"), default="auto",
        help="auto selects one thread per core for interactive/background and all siblings for parallel work",
    )
    parser.add_argument(
        "--threads", type=_positive_int, default=None,
        help="cap the process-local logical CPU set and OpenMP/BLAS worker hint",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FLASH hardware-aware process and thread scheduler")
    parser.add_argument("--version", action="version", version=f"FLASH Hardware Scheduler {VERSION}")
    subparsers = parser.add_subparsers(dest="action", required=True)
    subparsers.add_parser("hardware", help="show detected CPU, kernel scheduler and NPU/TPU metadata")
    subparsers.add_parser("topology", help="show physical cores, SMT siblings and P/E topology")
    windows11 = subparsers.add_parser("windows11", help="Windows 11-inspired QoS roles on the native Linux scheduler")
    windows11_actions = windows11.add_subparsers(dest="windows11_action", required=True)
    windows11_actions.add_parser("status", help="report Intel HFI/ITMT, AMD preferred-core and Linux uclamp inputs")
    windows11_plan = windows11_actions.add_parser("plan", help="preview a Windows QoS role without changing the system")
    windows11_plan.add_argument("--role", choices=sorted(WINDOWS11_QOS_POLICIES), default="medium")
    windows11_run = windows11_actions.add_parser("run", help="launch one application with a Windows QoS-inspired Linux policy")
    windows11_run.add_argument("--role", choices=sorted(WINDOWS11_QOS_POLICIES), default="game")
    windows11_run.add_argument("command", nargs=argparse.REMAINDER, help="command to exec after --")
    simulate = subparsers.add_parser("simulate", help="simulate a synthetic P/E/SMT topology for testing only")
    simulate.add_argument("--p-cores", type=_positive_int, default=6)
    simulate.add_argument("--e-cores", type=_nonnegative_int, default=8)
    simulate.add_argument("--p-smt-threads", type=_positive_int, default=2)

    plan = subparsers.add_parser("plan", help="show a process-local scheduling plan without applying it")
    plan.add_argument("--profile", choices=sorted(PROFILES), default="balanced")
    _add_topology_options(plan)

    run = subparsers.add_parser("run", help="launch a command with process-local CPU, SMT and thread hints")
    run.add_argument("--profile", choices=sorted(PROFILES), default="balanced")
    run.add_argument("--uclamp-min", type=int, default=None, metavar="0..1024")
    run.add_argument("--uclamp-max", type=int, default=None, metavar="0..1024")
    _add_topology_options(run)
    run.add_argument("command", nargs=argparse.REMAINDER, help="command to exec after --")

    threads = subparsers.add_parser("threads", help="inspect and tune one process's threads")
    thread_actions = threads.add_subparsers(dest="thread_action", required=True)
    thread_list = thread_actions.add_parser("list", help="read per-thread names and current CPU masks")
    thread_list.add_argument("--pid", type=_positive_int, required=True)
    thread_tune = thread_actions.add_parser("tune", help="apply process-local CPU masks to the target process's threads")
    thread_tune.add_argument("--pid", type=_positive_int, required=True)
    thread_tune.add_argument("--profile", choices=sorted(PROFILES), default="balanced")
    thread_tune.add_argument("--strategy", choices=("shared", "spread"), default="shared")
    _add_topology_options(thread_tune)

    idle = subparsers.add_parser("idle", help="report Linux System Idle Process analogue and per-CPU idle/C-state data")
    idle.add_argument("--interval", type=float, default=1.0, help="/proc/stat sampling interval in seconds")
    system = subparsers.add_parser("system", help="report kernel/system CPU time, kernel threads, idle and IRQ activity")
    system_actions = system.add_subparsers(dest="system_action", required=True)
    status = system_actions.add_parser("status", help="read-only system activity snapshot")
    status.add_argument("--interval", type=float, default=1.0, help="/proc/stat sampling interval in seconds")
    interrupts = subparsers.add_parser("interrupts", help="inspect and manage Linux hardware IRQ affinity")
    irq_actions = interrupts.add_subparsers(dest="interrupt_action", required=True)
    irq_actions.add_parser("status", help="read hard IRQ, softirq, and affinity telemetry")
    irq_actions.add_parser("plan", help="preview a round-robin IRQ affinity plan")
    irq_actions.add_parser("apply", help="apply a reversible IRQ affinity plan (requires root; refuses active irqbalance)")
    irq_actions.add_parser("restore", help="restore IRQ affinity values still owned by FLASH")
    dwm = subparsers.add_parser("dwm-watch", help="watch and tune this user's Linux dwm threads")
    dwm.add_argument("--interval", type=float, default=5.0, help="poll interval in seconds")

    noise = subparsers.add_parser("noise", help="reduce eligible background timer wakeups without changing global kernel tick policy")
    noise_actions = noise.add_subparsers(dest="noise_action", required=True)
    noise_actions.add_parser("status", help="show active-window detection and timer-slack support")
    noise_actions.add_parser("scan", help="inspect current-user timer slack and protected process classes")
    noise_apply = noise_actions.add_parser("apply", help="set reversible timer slack for one process")
    noise_apply.add_argument("--pid", type=_positive_int, required=True)
    noise_apply.add_argument("--role", choices=("foreground", "background"), required=True)
    noise_actions.add_parser("restore", help="restore timer-slack values still owned by FLASH")
    noise_daemon = noise_actions.add_parser("daemon", help="automatically tune current-user X11 foreground/background processes")
    noise_daemon.add_argument("--interval", type=float, default=3.0, help="poll interval in seconds")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.action == "hardware":
        print_json(discover_hardware())
        return 0
    if args.action == "topology":
        print_json(discover_hardware()["topology"])
        return 0
    if args.action == "simulate":
        try:
            print_json(simulate_hybrid_topology(args.p_cores, args.e_cores, args.p_smt_threads))
            return 0
        except ValueError as exc:
            print(f"[FLASH][SCHEDULER][ERROR] {exc}", file=sys.stderr)
            return 2
    if args.action == "plan":
        hardware = discover_hardware()
        try:
            allowed = set(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
            print_json(build_plan(
                hardware, args.profile, allowed, cluster=args.cluster,
                smt_mode=args.smt_mode, threads=args.threads,
            ))
            return 0
        except (RuntimeError, ValueError) as exc:
            print(f"[FLASH][SCHEDULER][ERROR] {exc}", file=sys.stderr)
            return 2
    if args.action == "run":
        command = list(args.command)
        if command and command[0] == "--":
            command = command[1:]
        return run_profile(
            args.profile, command, args.uclamp_min, args.uclamp_max,
            cluster=args.cluster, smt_mode=args.smt_mode, threads=args.threads,
        )
    if args.action == "threads":
        try:
            if args.thread_action == "list":
                print_json(inspect_process_threads(args.pid))
                return 0
            result = tune_process_threads(
                args.pid, profile=args.profile, cluster=args.cluster,
                smt_mode=args.smt_mode, strategy=args.strategy, threads=args.threads,
            )
            print_json(result)
            return 0 if result.get("ok") else 2
        except (OSError, RuntimeError, ValueError, PermissionError) as exc:
            print(f"[FLASH][THREADS][ERROR] {exc}", file=sys.stderr)
            return 2
    if args.action == "idle":
        print_json({"idle": discover_idle_report(), "utilization": sample_cpu_time_percentages(interval=args.interval)})
        return 0
    if args.action == "system":
        print_json(discover_system_report(interval=args.interval))
        return 0
    if args.action == "interrupts":
        if args.interrupt_action == "status":
            print_json(discover_interrupt_report())
            return 0
        if args.interrupt_action in {"plan", "apply"}:
            topology = discover_cpu_topology()
            table = parse_interrupt_counter_table(read_text(PROC_INTERRUPTS))
            plan = build_irq_affinity_plan(table, PROC_IRQ_ROOT, topology, irqbalance_active=read_irqbalance_active())
            if args.interrupt_action == "plan":
                print_json(plan)
                return 0
            result = apply_irq_affinity_plan(plan)
            print_json(result)
            return 0 if result.get("ok") else 2
        if args.interrupt_action == "restore":
            result = restore_irq_affinity()
            print_json(result)
            return 0 if result.get("ok") else 2
    if args.action == "dwm-watch":
        return dwm_watch(args.interval)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
