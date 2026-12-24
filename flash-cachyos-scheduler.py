#!/usr/bin/env python3
# FLASH_CACHYOS_SCHEDULER_MANAGER_V1
"""FLASH integration for CachyOS kernel scheduler and sched_ext tooling.

This manager detects kernel capabilities, inventories installed sched_ext
schedulers, uses scx_loader/scxctl when available, and safely manages BORE
sysctls exposed by the running kernel. It never pretends to install kernel
patches and never starts a scheduler binary without the supported loader.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
INSTALL_ID = "FLASH_CACHYOS_SCHEDULER_MANAGER_V1"
STATE_DIR = Path("/var/lib/flash-cachyos-scheduler")
BORE_STATE_FILE = STATE_DIR / "bore-state.json"
LOADER_STATE_FILE = STATE_DIR / "loader-config-state.json"
SCHED_EXT_SYSFS = Path("/sys/kernel/sched_ext")
BORE_SYSCTL_ROOT = Path("/proc/sys/kernel")
LOADER_USER_CONFIG_CANDIDATES = (
    Path("/etc/scx_loader/config.toml"),
    Path("/etc/scx_loader.toml"),
)
LOADER_VENDOR_CONFIG_CANDIDATES = (
    Path("/usr/share/scx_loader/config.toml"),
    Path("/usr/share/scx_loader.toml"),
)
LOADER_CONFIG_CANDIDATES = LOADER_USER_CONFIG_CANDIDATES + LOADER_VENDOR_CONFIG_CANDIDATES
SCXCTL = "scxctl"
SYSTEMCTL = "systemctl"

# Mirrors the CachyOS sched-ext guide and its documented service examples.
# Availability is discovered at runtime; this catalog is not a claim that all
# schedulers ship in one package or are compatible with every kernel release.
SCHEDULER_CATALOG: dict[str, dict[str, Any]] = {
    "beerland": {"purpose": "Cache-locality and scalability-oriented scheduler.", "experimental": False},
    "bpfland": {"purpose": "Interactive workloads with cache-aware CPU selection.", "experimental": False},
    "cake": {"purpose": "Four-tier DRR++-inspired gaming scheduler.", "experimental": True},
    "cosmos": {"purpose": "General-purpose scheduler with interactive/gaming/power-save/server profiles.", "experimental": False},
    "eevdf": {"purpose": "Sched-ext EEVDF implementation for scheduler research and comparison.", "experimental": True},
    "flash": {"purpose": "EDF-like fairness and predictable latency.", "experimental": False},
    "flow": {"purpose": "Budget-based dispatch tiers for interactive and bulk work.", "experimental": False},
    "forge": {"purpose": "AI-assisted, workload-specific scheduler tuning.", "experimental": True},
    "lavd": {"purpose": "Latency-critical scheduling, gaming and desktop responsiveness.", "experimental": False},
    "mlfq": {"purpose": "Multi-level feedback queue scheduler; workload-specific.", "experimental": True},
    "p2dq": {"purpose": "LLC-aware pick-two load balancing for desktop, gaming and server.", "experimental": False},
    "pandemonium": {"purpose": "Topology-aware behavioral classification and adaptive dispatch.", "experimental": True},
    "rburst": {"purpose": "Burst-aware scheduler variant; experimental.", "experimental": True},
    "reevdf": {"purpose": "Alternative EEVDF implementation; experimental.", "experimental": True},
    "rlocal": {"purpose": "Locality-oriented Rust scheduler; experimental.", "experimental": True},
    "rvtime": {"purpose": "Virtual-time Rust scheduler; experimental.", "experimental": True},
    "rusty": {"purpose": "Multi-domain BPF/userspace load-balancing scheduler.", "experimental": False},
    "tickless": {"purpose": "Server/HPC scheduler; requires carefully planned nohz_full topology.", "experimental": True},
}

# Reference argument sets shown by CachyOS documentation. scx_loader itself
# expands named profiles when FLASH invokes scxctl --mode; these lists are
# displayed for review and are not passed as guessed runtime overrides.
DOCUMENTED_ARGS: dict[str, dict[str, list[str]]] = {
    "bpfland": {
        "auto": ["-m", "auto"],
        "gaming": ["-m", "all"],
        "lowlatency": ["-m", "performance", "-w"],
        "powersave": ["-s", "20000", "-m", "powersave", "-I", "100", "-t", "100"],
        "server": ["-s", "20000", "-S"],
    },
    "lavd": {
        "auto": ["--autopilot", "--pinned-slice-us", "500"],
        "gaming": ["--performance", "--pinned-slice-us", "500"],
        "lowlatency": ["--performance", "--pinned-slice-us", "500"],
        "powersave": ["--powersave", "--pinned-slice-us", "500"],
        "server": ["--performance", "--slice-min-us", "3000", "--slice-max-us", "10000", "--pinned-slice-us", "3000"],
    },
    "p2dq": {
        "auto": ["--sched-mode", "default"],
        "gaming": ["--task-slice", "true", "-f", "--sched-mode", "performance"],
        "lowlatency": ["-y", "-f", "--task-slice", "true"],
        "powersave": ["--sched-mode", "efficiency"],
        "server": ["--keep-running"],
    },
    "cosmos": {
        "auto": [],
        "gaming": ["-s", "700", "-S"],
        "lowlatency": ["-s", "700", "-S", "-m", "performance", "-w"],
        "powersave": ["-m", "powersave"],
        "server": ["-s", "20000", "-c", "75", "-p", "250"],
    },
    "flash": {
        "auto": [],
        "gaming": ["-m", "all"],
        "lowlatency": ["-m", "performance", "-w", "-C", "0"],
        "powersave": ["-m", "powersave", "-I", "10000", "-t", "10000", "-s", "10000", "-S", "1000"],
        "server": ["-m", "all", "-s", "20000", "-S", "1000", "-I", "-1", "-D", "-L"],
    },
    "tickless": {
        "auto": [],
        "gaming": ["-f", "5000", "-s", "5000"],
        "lowlatency": ["-f", "5000", "-s", "1000"],
        "powersave": ["-f", "50"],
        "server": ["-f", "100"],
    },
}

BORE_DEFAULTS = {
    "sched_bore": 1,
    "sched_burst_inherit_type": 2,
    "sched_burst_smoothness": 1,
    "sched_burst_penalty_offset": 24,
    "sched_burst_penalty_scale": 1536,
    "sched_burst_cache_lifetime": 75000000,
    "sched_burst_protect_slice_lv": 1,
    "sched_credit_cap_us": 16000,
}
BORE_RANGES = {
    "sched_bore": (0, 1),
    "sched_burst_inherit_type": (0, 2),
    "sched_burst_smoothness": (0, 3),
    "sched_burst_penalty_offset": (0, 63),
    "sched_burst_penalty_scale": (0, 4095),
    "sched_burst_cache_lifetime": (0, 4294967295),
    "sched_burst_protect_slice_lv": (0, 3),
    "sched_credit_cap_us": (0, 1000000),
}
SCX_MODES = {"auto", "gaming", "lowlatency", "powersave", "server"}
SCX_MODE_LABELS = {"auto": "Auto", "gaming": "Gaming", "lowlatency": "LowLatency", "powersave": "PowerSave", "server": "Server"}


def _read_kernel_config(config_path: Path | str | None = None) -> dict[str, bool]:
    candidates: list[Path] = []
    if config_path is not None:
        candidates.append(Path(config_path))
    else:
        release = os.uname().release
        candidates.extend((Path(f"/boot/config-{release}"), Path("/proc/config.gz")))
    for path in candidates:
        try:
            if path.name.endswith(".gz"):
                with gzip.open(path, "rt", encoding="utf-8", errors="replace") as stream:
                    content = stream.read()
            else:
                content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        config: dict[str, bool] = {}
        for line in content.splitlines():
            match = re.match(r"^(CONFIG_[A-Z0-9_]+)=(y|m|n)$", line.strip())
            if match:
                config[match.group(1)] = match.group(2) in {"y", "m"}
                continue
            match = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line.strip())
            if match:
                config[match.group(1)] = False
        return config
    return {}


def detect_kernel_capabilities(
    config_path: Path | str | None = None,
    sysfs_root: Path | str = SCHED_EXT_SYSFS,
    bore_root: Path | str = BORE_SYSCTL_ROOT,
) -> dict[str, Any]:
    config = _read_kernel_config(config_path)
    sysfs_root = Path(sysfs_root)
    bore_root = Path(bore_root)
    state_path = sysfs_root / "state"
    try:
        state = state_path.read_text(encoding="utf-8").strip().lower()
    except OSError:
        state = "unknown"
    ext_sysfs_present = sysfs_root.exists()
    ext_config = config.get("CONFIG_SCHED_CLASS_EXT")
    bore_config = config.get("CONFIG_SCHED_BORE")
    bore_present = (bore_root / "sched_bore").is_file()
    return {
        "kernel_release": os.uname().release,
        "sched_ext": {
            "compiled": bool(ext_config) if ext_config is not None else ext_sysfs_present,
            "config": ext_config,
            "sysfs_present": ext_sysfs_present,
            "state": state,
            "active": state in {"enabled", "active", "started"},
            "sysfs_state_path": str(state_path),
        },
        "bore": {
            "compiled": bool(bore_config) if bore_config is not None else bore_present,
            "config": bore_config,
            "available": bore_present,
            "sysctl_root": str(bore_root),
        },
    }


def read_bore_status(sysctl_root: Path | str = BORE_SYSCTL_ROOT) -> dict[str, Any]:
    root = Path(sysctl_root)
    values: dict[str, int] = {}
    unavailable: list[str] = []
    for key in BORE_RANGES:
        path = root / key
        try:
            raw = path.read_text(encoding="utf-8").strip()
            values[key] = int(raw, 10)
        except (OSError, ValueError):
            unavailable.append(key)
    return {
        "available": (root / "sched_bore").is_file(),
        "root": str(root),
        "values": values,
        "unavailable": unavailable,
        "upstream_defaults_reference": dict(BORE_DEFAULTS),
    }


def validate_bore_value(key: str, value: int) -> None:
    if key not in BORE_RANGES:
        raise ValueError(f"Unknown BORE sysctl: {key}")
    minimum, maximum = BORE_RANGES[key]
    if not minimum <= value <= maximum:
        raise ValueError(f"{key} must be between {minimum} and {maximum}; received {value}")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _load_state(path: Path) -> dict[str, Any]:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _save_state(path: Path, value: dict[str, Any]) -> None:
    payload = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    _atomic_write(path, payload, 0o600)


def apply_bore_values(
    values: dict[str, int],
    sysctl_root: Path | str = BORE_SYSCTL_ROOT,
    state_file: Path | str = BORE_STATE_FILE,
) -> dict[str, Any]:
    root = Path(sysctl_root)
    state_path = Path(state_file)
    if not (root / "sched_bore").is_file():
        raise RuntimeError("The running kernel does not expose /proc/sys/kernel/sched_bore. BORE is not available through this kernel's sysctl interface.")
    if not values:
        raise ValueError("No BORE settings were supplied.")

    state = _load_state(state_path)
    records = state.setdefault("values", {})
    for key, value in values.items():
        validate_bore_value(key, int(value))
        if not (root / key).is_file():
            raise ValueError(f"{key} is not exposed by the running kernel; no value was written.")
    applied: list[str] = []
    for key, value in values.items():
        path = root / key
        current = int(path.read_text(encoding="utf-8").strip(), 10)
        existing = records.get(key)
        if existing:
            original = int(existing["original"])
            previously_applied = int(existing.get("applied", -1))
            if current not in {previously_applied, original}:
                raise RuntimeError(f"{key} was changed outside FLASH; refusing to overwrite an administrator value.")
            # A reboot resets procfs sysctls to kernel defaults. If the value
            # returned to FLASH's saved original, reapply our requested value.
        else:
            original = current

        if current != int(value):
            path.write_text(f"{int(value)}\n", encoding="ascii")
            readback = int(path.read_text(encoding="utf-8").strip(), 10)
            if readback != int(value):
                raise RuntimeError(f"Kernel rejected {key}={value}; read-back returned {readback}.")
        records[key] = {"original": original, "applied": int(value)}
        state["version"] = 1
        _save_state(state_path, state)
        applied.append(key)
    return {"applied": applied, "values": values, "state_file": str(state_path)}


def apply_bore_defaults(
    sysctl_root: Path | str = BORE_SYSCTL_ROOT,
    state_file: Path | str = BORE_STATE_FILE,
) -> dict[str, Any]:
    root = Path(sysctl_root)
    if not (root / "sched_bore").is_file():
        raise RuntimeError("BORE is not available in the running kernel. Installing this manager cannot add BORE kernel code.")
    values = {key: value for key, value in BORE_DEFAULTS.items() if (root / key).is_file()}
    return apply_bore_values(values, root, state_file)


def restore_bore_values(
    sysctl_root: Path | str = BORE_SYSCTL_ROOT,
    state_file: Path | str = BORE_STATE_FILE,
) -> dict[str, int]:
    root = Path(sysctl_root)
    state_path = Path(state_file)
    state = _load_state(state_path)
    records = state.get("values", {})
    restored = conflicts = missing = already_original = 0
    for key, record in list(records.items()):
        path = root / key
        if not path.is_file():
            missing += 1
            conflicts += 1
            continue
        try:
            current = int(path.read_text(encoding="utf-8").strip(), 10)
            applied = int(record["applied"])
            original = int(record["original"])
            if current == original:
                records.pop(key, None)
                already_original += 1
                _save_state(state_path, state)
                continue
            if current != applied:
                conflicts += 1
                continue
            path.write_text(f"{original}\n", encoding="ascii")
            if int(path.read_text(encoding="utf-8").strip(), 10) != original:
                conflicts += 1
                continue
            records.pop(key, None)
            restored += 1
            _save_state(state_path, state)
        except (OSError, ValueError, KeyError):
            conflicts += 1
    if not records:
        try:
            state_path.unlink()
        except FileNotFoundError:
            pass
    return {"restored": restored, "already_original": already_original, "conflicts": conflicts, "missing": missing}


def normalize_scheduler_name(name: str) -> str:
    value = name.strip().lower()
    if value.startswith("scx_"):
        value = value[4:]
    if not re.fullmatch(r"[a-z][a-z0-9_]*", value):
        raise ValueError(f"Invalid scheduler name: {name}")
    return value


def parse_scx_scheduler_list(output: str) -> set[str]:
    found: set[str] = set()
    for match in re.finditer(r"\b(?:scx_)?([a-z][a-z0-9_]*)\b", output.lower()):
        name = match.group(1)
        if name in SCHEDULER_CATALOG:
            found.add(name)
    return found


def parse_scx_modes(output: str) -> set[str]:
    text = output.lower().replace("-", "").replace("_", "").replace(" ", "")
    labels = {"auto": "auto", "gaming": "gaming", "lowlatency": "lowlatency", "powersave": "powersave", "server": "server"}
    return {value for key, value in labels.items() if key in text}


def parse_loader_config_modes(contents: str, scheduler: str) -> dict[str, list[str]]:
    """Parse scx_loader mode arrays for one scheduler without executing the TOML."""
    alias = normalize_scheduler_name(scheduler)
    wanted = f"[scheds.scx_{alias}]"
    keys = {"auto_mode": "auto", "gaming_mode": "gaming", "lowlatency_mode": "lowlatency", "powersave_mode": "powersave", "server_mode": "server"}
    modes: dict[str, list[str]] = {}
    in_section = False
    for raw in contents.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            if in_section:
                break
            in_section = line == wanted
            continue
        if not in_section or "=" not in line or line.startswith("#"):
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if key in keys:
            modes[keys[key]] = re.findall(r'"([^"]*)"', value)
    return modes


def scxctl_args_value(arguments: list[str]) -> str:
    if not arguments or any("," in item or "\\n" in item or "\\r" in item for item in arguments):
        raise ValueError("Invalid scxctl argument list.")
    return ",".join(arguments)


def build_scxctl_switch_command(scxctl_bin: str, scheduler: str, profile: str, configured_modes: set[str] | None = None, action: str = "switch") -> list[str]:
    """Build the documented scxctl command; scx_loader expands named profiles."""
    alias = normalize_scheduler_name(scheduler)
    if alias not in SCHEDULER_CATALOG:
        raise ValueError(f"Scheduler {alias} is not in the FLASH CachyOS scheduler catalog.")
    if profile not in SCX_MODES:
        raise ValueError(f"Unknown scheduler profile: {profile}")
    if action not in {"start", "switch"}:
        raise ValueError("scxctl action must be start or switch")
    return [scxctl_bin, action, "--sched", alias, "--mode", profile]

def systemd_unit_active(unit: str, systemctl: str = SYSTEMCTL) -> bool:
    try:
        result = subprocess.run(
            [systemctl, "is-active", "--quiet", unit],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def systemd_unit_enabled(unit: str, systemctl: str = SYSTEMCTL) -> bool:
    try:
        result = subprocess.run(
            [systemctl, "is-enabled", unit],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        state = (result.stdout or "").strip().splitlines()
        return bool(state and state[0] in {"enabled", "enabled-runtime", "linked", "linked-runtime"})
    except (OSError, subprocess.SubprocessError):
        return False


def systemd_unit_exists(unit: str, systemctl: str = SYSTEMCTL) -> bool:
    try:
        result = subprocess.run(
            [systemctl, "cat", unit],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ensure_loader_exclusive() -> None:
    if systemd_unit_active("scx.service") or systemd_unit_enabled("scx.service"):
        raise RuntimeError(
            "The legacy scx.service is active or enabled. CachyOS documents that scx.service and scx_loader.service "
            "must not manage schedulers concurrently. Disable the legacy unit explicitly before using scx_loader."
        )


def require_sched_ext_support(capabilities: dict[str, Any] | None = None) -> None:
    data = capabilities or detect_kernel_capabilities()
    ext = data["sched_ext"]
    if not ext["compiled"] or not ext.get("sysfs_present", False):
        raise RuntimeError(
            "The running kernel does not expose a usable CONFIG_SCHED_CLASS_EXT /sys/kernel/sched_ext interface. "
            "A userspace package cannot add sched-ext support; boot a kernel built with sched-ext support first."
        )


def require_tickless_prerequisites(cmdline_path: Path | str = Path("/proc/cmdline")) -> None:
    try:
        command_line = Path(cmdline_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        command_line = ""
    if not re.search(r"(?:^|\s)nohz_full=[^\s]+", command_line):
        raise RuntimeError(
            "scx_tickless is experimental and requires an explicitly planned nohz_full= CPU set. "
            "FLASH will not edit the boot command line or isolate CPUs automatically."
        )


def _run(args: list[str], timeout: int = 20) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, check=False, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Command could not run ({' '.join(args)}): {exc}") from exc


def _scxctl_path() -> str:
    path = shutil.which(SCXCTL)
    if not path:
        raise RuntimeError("scxctl is not installed. Install a compatible sched-ext/scx-loader package before switching schedulers.")
    return path


def _loader_service_ready(start_if_needed: bool = True) -> None:
    if not systemd_unit_exists("scx_loader.service"):
        raise RuntimeError("scx_loader.service is not installed. Install the upstream scx-loader tooling first.")
    if systemd_unit_active("scx_loader.service"):
        return
    if not start_if_needed:
        raise RuntimeError("scx_loader.service is not active.")
    result = _run([SYSTEMCTL, "start", "scx_loader.service"], timeout=30)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "Could not start scx_loader.service").strip())
    if not systemd_unit_active("scx_loader.service"):
        raise RuntimeError("scx_loader.service did not become active.")


def discover_available_schedulers(scxctl_bin: str | None = None) -> set[str]:
    available: set[str] = set()
    binary = scxctl_bin or shutil.which(SCXCTL)
    if binary:
        result = _run([binary, "list"])
        if result.returncode == 0:
            available.update(parse_scx_scheduler_list(result.stdout + "\n" + result.stderr))
    for alias in SCHEDULER_CATALOG:
        if shutil.which("scx_" + alias):
            available.add(alias)
    return available


def query_scheduler_modes(scheduler: str, config_path: Path | str | None = None) -> set[str]:
    path = Path(config_path) if config_path else _loader_config_path()
    try:
        contents = path.read_text(encoding="utf-8")
    except OSError:
        contents = ""
    # The loader uses built-in mode defaults for missing/empty mode arrays.
    parse_loader_config_modes(contents, scheduler)
    return set(SCX_MODES)

def get_current_scheduler(scxctl_bin: str | None = None) -> dict[str, Any]:
    binary = scxctl_bin or shutil.which(SCXCTL)
    if not binary:
        return {"available": False, "output": "scxctl is not installed."}
    result = _run([binary, "get"])
    return {
        "available": result.returncode == 0,
        "returncode": result.returncode,
        "output": (result.stdout + result.stderr).strip(),
    }


def require_root_for_kernel_action(action: str) -> None:
    if os.geteuid() != 0:
        raise PermissionError(f"Run {action} with sudo; sched-ext loads BPF scheduler code into the kernel.")


def switch_scheduler(scheduler: str, profile: str = "auto") -> dict[str, Any]:
    require_root_for_kernel_action("switch sched-ext scheduler")
    require_sched_ext_support()
    alias = normalize_scheduler_name(scheduler)
    if alias not in SCHEDULER_CATALOG:
        raise ValueError(f"Unsupported CachyOS catalog scheduler: {alias}")
    if alias == "tickless":
        require_tickless_prerequisites()
    ensure_loader_exclusive()
    _loader_service_ready(start_if_needed=True)
    binary = _scxctl_path()
    available = discover_available_schedulers(binary)
    if alias not in available:
        raise RuntimeError(f"scx_{alias} is not installed or not listed by scxctl; FLASH will not download unverified BPF binaries.")
    modes = query_scheduler_modes(alias)
    active = detect_kernel_capabilities()["sched_ext"]["active"]
    action = "switch" if active else "start"
    command = build_scxctl_switch_command(binary, alias, profile, modes, action=action)
    result = _run(command, timeout=60)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or f"scxctl exited {result.returncode}").strip())
    return {"scheduler": "scx_" + alias, "profile": profile, "configured_modes": sorted(modes), "command": command, "output": (result.stdout + result.stderr).strip()}


def stop_scheduler() -> dict[str, Any]:
    require_root_for_kernel_action("stop sched-ext scheduler")
    require_sched_ext_support()
    ensure_loader_exclusive()
    _loader_service_ready(start_if_needed=False)
    result = _run([_scxctl_path(), "stop"], timeout=60)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or f"scxctl exited {result.returncode}").strip())
    return {"stopped": True, "fallback": "kernel default scheduler (EEVDF or kernel-patched scheduler)", "output": (result.stdout + result.stderr).strip()}


def restore_default_scheduler() -> dict[str, Any]:
    require_root_for_kernel_action("restore the default scheduler")
    require_sched_ext_support()
    ensure_loader_exclusive()
    _loader_service_ready(start_if_needed=False)
    result = _run([_scxctl_path(), "restore"], timeout=60)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or f"scxctl exited {result.returncode}").strip())
    return {"restored": True, "output": (result.stdout + result.stderr).strip()}

def parse_loader_defaults(contents: str) -> dict[str, str | None]:
    """Parse only top-level scheduler defaults from the scx_loader TOML."""
    values: dict[str, str | None] = {"default_sched": None, "default_mode": None}
    in_table = False
    for raw in contents.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            in_table = True
            continue
        if in_table or "=" not in line or line.startswith("#"):
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if key in values:
            match = re.match(r'^"([^"]*)"', value)
            if match:
                values[key] = match.group(1)
    return values


def normalize_scx_profile(value: str | None) -> str:
    normalized = (value or "Auto").casefold().replace("-", "").replace("_", "").replace(" ", "")
    aliases = {
        "auto": "auto",
        "gaming": "gaming",
        "lowlatency": "lowlatency",
        "powersave": "powersave",
        "server": "server",
    }
    if normalized not in aliases:
        raise ValueError(f"Unknown scx_loader default mode: {value}")
    return aliases[normalized]


def choose_auto_scheduler(
    defaults: dict[str, str | None],
    installed: set[str],
) -> tuple[str, str] | None:
    """Preserve an installed user choice, otherwise choose a stable installed scheduler."""
    requested = defaults.get("default_sched")
    if requested:
        alias = normalize_scheduler_name(requested)
        if alias not in SCHEDULER_CATALOG or alias not in installed:
            return None
        return alias, normalize_scx_profile(defaults.get("default_mode"))
    preference = ("lavd", "bpfland", "p2dq", "rusty", "flash", "cosmos", "beerland")
    for name in preference:
        metadata = SCHEDULER_CATALOG.get(name, {})
        if name in installed and not metadata.get("experimental", True):
            return name, "auto"
    return None


def update_loader_config(contents: str, scheduler: str, mode: str) -> str:
    alias = normalize_scheduler_name(scheduler)
    if alias not in SCHEDULER_CATALOG:
        raise ValueError(f"Unsupported CachyOS catalog scheduler: {alias}")
    if mode not in SCX_MODES:
        raise ValueError(f"Unknown scheduler profile: {mode}")
    mode_names = {"auto": "Auto", "gaming": "Gaming", "lowlatency": "LowLatency", "powersave": "PowerSave", "server": "Server"}
    defaults = {
        "default_sched": f'"scx_{alias}"',
        "default_mode": f'"{mode_names[mode]}"',
    }
    lines = contents.splitlines()
    found: set[str] = set()
    in_table = False
    output: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_table = True
        if not in_table:
            match = re.match(r"^(\s*)(default_sched|default_mode)\s*=.*$", line)
            if match:
                key = match.group(2)
                output.append(f"{match.group(1)}{key} = {defaults[key]}")
                found.add(key)
                continue
        output.append(line)
    missing = [key for key in ("default_sched", "default_mode") if key not in found]
    if missing:
        insert_at = next((i for i, line in enumerate(output) if line.strip().startswith("[")), len(output))
        additions = [f"{key} = {defaults[key]}" for key in missing]
        output[insert_at:insert_at] = additions
    return "\n".join(output).rstrip() + "\n"


def _loader_config_path() -> Path:
    """Return the first existing file in scx_loader's documented search order."""
    for candidate in LOADER_CONFIG_CANDIDATES:
        if candidate.is_file():
            return candidate
    return LOADER_CONFIG_CANDIDATES[0]


def _loader_write_config_path() -> Path:
    """Prefer an existing /etc override; otherwise create the preferred override."""
    for candidate in LOADER_USER_CONFIG_CANDIDATES:
        if candidate.is_file():
            return candidate
    return LOADER_USER_CONFIG_CANDIDATES[0]


def save_loader_default(
    scheduler: str,
    profile: str,
    config_path: Path | str | None = None,
    state_file: Path | str = LOADER_STATE_FILE,
) -> dict[str, Any]:
    if os.geteuid() != 0:
        raise PermissionError("Saving a system-wide scx_loader default requires root.")
    alias = normalize_scheduler_name(scheduler)
    if alias not in SCHEDULER_CATALOG:
        raise ValueError(f"Unsupported CachyOS catalog scheduler: {alias}")
    binary = shutil.which(SCXCTL)
    if not binary or alias not in discover_available_schedulers(binary):
        raise RuntimeError(f"scx_{alias} is not installed; refusing to set a default that cannot run.")
    if alias == "tickless":
        require_tickless_prerequisites()
    if config_path is not None:
        path = Path(config_path)
        source_path = path
    else:
        path = _loader_write_config_path()
        source_path = _loader_config_path()
    state_path = Path(state_file)
    exists = path.exists()
    original = path.read_bytes() if exists else b""
    # If only a vendor template exists, seed the new /etc override from it.
    # Rollback removes the override so the vendor defaults become visible again.
    source = original if exists else (
        source_path.read_bytes() if source_path.is_file() else b""
    )
    state = _load_state(state_path)
    record = state.get("config")
    if record:
        try:
            current = path.read_bytes()
        except OSError:
            current = b""
        if _sha256(current) != record.get("applied_sha256"):
            raise RuntimeError("scx_loader configuration was changed outside FLASH; restore or inspect it before changing the default.")
        baseline_exists = bool(record.get("original_exists"))
        baseline_b64 = record.get("original_b64")
        baseline_mode = int(record.get("original_mode", 0o644))
    else:
        baseline_exists = exists
        baseline_b64 = base64.b64encode(original).decode("ascii") if exists else None
        baseline_mode = stat.S_IMODE(path.stat().st_mode) if exists else 0o644

    old_text = source.decode("utf-8", errors="strict") if source else ""
    updated = update_loader_config(old_text, scheduler, profile).encode("utf-8")
    _atomic_write(path, updated, baseline_mode)
    state["config"] = {
        "path": str(path),
        "original_exists": baseline_exists,
        "original_b64": baseline_b64,
        "original_mode": baseline_mode,
        "applied_sha256": _sha256(updated),
    }
    state["version"] = 1
    _save_state(state_path, state)
    return {"path": str(path), "scheduler": "scx_" + normalize_scheduler_name(scheduler), "profile": profile}


def restore_loader_config(
    state_file: Path | str = LOADER_STATE_FILE,
) -> dict[str, int]:
    state_path = Path(state_file)
    state = _load_state(state_path)
    record = state.get("config")
    if not record:
        return {"restored": 0, "conflicts": 0}
    path = Path(record["path"])
    try:
        current = path.read_bytes()
    except OSError:
        return {"restored": 0, "conflicts": 1}
    if _sha256(current) != record.get("applied_sha256"):
        return {"restored": 0, "conflicts": 1}
    try:
        if record.get("original_exists"):
            original = base64.b64decode(record.get("original_b64") or "", validate=True)
            _atomic_write(path, original, int(record.get("original_mode", 0o644)))
        else:
            path.unlink()
        state.pop("config", None)
        if state:
            _save_state(state_path, state)
        else:
            try:
                state_path.unlink()
            except FileNotFoundError:
                pass
        return {"restored": 1, "conflicts": 0}
    except (OSError, ValueError):
        return {"restored": 0, "conflicts": 1}


def _systemd_text_state(verb: str, unit: str) -> str:
    try:
        result = subprocess.run(
            [SYSTEMCTL, verb, unit],
            check=False, capture_output=True, text=True, timeout=10,
        )
        return (result.stdout or "").strip().splitlines()[0] if result.stdout.strip() else "unknown"
    except (OSError, subprocess.SubprocessError, IndexError):
        return "unknown"


def restore_loader_service(state_file: Path | str = LOADER_STATE_FILE) -> dict[str, int]:
    if os.geteuid() != 0:
        raise PermissionError("Restoring scx_loader.service requires root.")
    state_path = Path(state_file)
    state = _load_state(state_path)
    record = state.get("service")
    if not isinstance(record, dict):
        return {"restored": 0, "conflicts": 0}

    enabled_now = systemd_unit_enabled("scx_loader.service")
    active_now = systemd_unit_active("scx_loader.service")
    expected_enabled = bool(record.get("expected_enabled", True))
    expected_active = bool(record.get("expected_active", True))
    if enabled_now != expected_enabled or active_now != expected_active:
        return {"restored": 0, "conflicts": 1}

    was_enabled = bool(record.get("was_enabled", False))
    was_active = bool(record.get("was_active", False))
    try:
        # Restore enablement and activity independently: a service can be
        # active while disabled, or enabled while stopped.
        if was_enabled and not enabled_now:
            result = _run([SYSTEMCTL, "enable", "scx_loader.service"], timeout=30)
            if result.returncode != 0:
                return {"restored": 0, "conflicts": 1}
        elif not was_enabled and enabled_now:
            result = _run([SYSTEMCTL, "disable", "scx_loader.service"], timeout=30)
            if result.returncode != 0:
                return {"restored": 0, "conflicts": 1}

        if was_active and not active_now:
            result = _run([SYSTEMCTL, "start", "scx_loader.service"], timeout=30)
            if result.returncode != 0:
                return {"restored": 0, "conflicts": 1}
        elif not was_active and active_now:
            result = _run([SYSTEMCTL, "stop", "scx_loader.service"], timeout=30)
            if result.returncode != 0:
                return {"restored": 0, "conflicts": 1}

        if (
            systemd_unit_enabled("scx_loader.service") != was_enabled
            or systemd_unit_active("scx_loader.service") != was_active
        ):
            return {"restored": 0, "conflicts": 1}

        state.pop("service", None)
        if state:
            _save_state(state_path, state)
        else:
            try:
                state_path.unlink()
            except FileNotFoundError:
                pass
        return {"restored": 1, "conflicts": 0}
    except (OSError, RuntimeError):
        return {"restored": 0, "conflicts": 1}


def enable_loader(
    scheduler: str,
    profile: str,
    config_path: Path | str | None = None,
    state_file: Path | str = LOADER_STATE_FILE,
) -> dict[str, Any]:
    if os.geteuid() != 0:
        raise PermissionError("Enabling the system-wide sched-ext loader requires root.")
    require_sched_ext_support()
    ensure_loader_exclusive()
    alias = normalize_scheduler_name(scheduler)
    if alias == "tickless":
        require_tickless_prerequisites()
    if not systemd_unit_exists("scx_loader.service"):
        raise RuntimeError("scx_loader.service is not installed.")

    state_path = Path(state_file)
    # Validate the target scheduler and persist the config rollback record
    # before creating any service-state record or starting a privileged daemon.
    result = save_loader_default(alias, profile, config_path, state_path)
    state = _load_state(state_path)
    if "service" not in state:
        was_enabled = systemd_unit_enabled("scx_loader.service")
        was_active = systemd_unit_active("scx_loader.service")
        state["service"] = {
            "was_enabled": was_enabled,
            "was_active": was_active,
            "expected_enabled": was_enabled,
            "expected_active": was_active,
        }
        state["version"] = 1
        _save_state(state_path, state)

    command_error = ""
    try:
        command = _run([SYSTEMCTL, "enable", "--now", "scx_loader.service"], timeout=60)
        if command.returncode != 0:
            command_error = (command.stderr or command.stdout or f"systemctl exited {command.returncode}").strip()
    except RuntimeError as exc:
        command_error = str(exc)

    actual_enabled = systemd_unit_enabled("scx_loader.service")
    actual_active = systemd_unit_active("scx_loader.service")
    service_record = state.get("service")
    if isinstance(service_record, dict):
        service_record["expected_enabled"] = actual_enabled
        service_record["expected_active"] = actual_active
        _save_state(state_path, state)

    if command_error or not actual_enabled or not actual_active:
        reason = command_error or "scx_loader.service did not become enabled and active."
        service_rollback = restore_loader_service(state_path)
        config_rollback = restore_loader_config(state_path)
        if service_rollback["conflicts"] or config_rollback["conflicts"]:
            reason += " FLASH could not fully roll back loader/service changes; recovery records were preserved."
        else:
            reason += " The previous loader service state and scx_loader configuration were restored."
        raise RuntimeError(reason)

    result["enabled"] = True
    return result


def auto_configure() -> dict[str, Any]:
    """Apply supported BORE defaults and select an installed stable sched-ext scheduler."""
    if os.geteuid() != 0:
        raise PermissionError("Run CachyOS scheduler automation with sudo.")
    report: dict[str, Any] = {"bore": {"status": "not-available"}, "sched_ext": {"status": "not-configured"}}
    capabilities = detect_kernel_capabilities()
    if capabilities["bore"]["available"]:
        report["bore"] = {"status": "applied", **apply_bore_defaults()}
    else:
        report["bore"] = {"status": "not-available", "reason": "The running kernel does not expose BORE sysctls."}

    if (
        not capabilities["sched_ext"]["compiled"]
        or not capabilities["sched_ext"].get("sysfs_present", False)
    ):
        report["sched_ext"] = {
            "status": "skipped",
            "reason": "The running kernel does not expose a usable CONFIG_SCHED_CLASS_EXT and /sys/kernel/sched_ext interface; the native kernel scheduler remains active.",
        }
        return report
    if not systemd_unit_exists("scx_loader.service"):
        report["sched_ext"] = {"status": "skipped", "reason": "scx_loader.service is not installed; FLASH does not download BPF schedulers."}
        return report
    try:
        ensure_loader_exclusive()
    except RuntimeError as exc:
        report["sched_ext"] = {"status": "skipped", "reason": str(exc)}
        return report
    binary = shutil.which(SCXCTL)
    if not binary:
        report["sched_ext"] = {"status": "skipped", "reason": "scxctl is not installed; install a compatible upstream sched-ext package first."}
        return report

    installed = discover_available_schedulers(binary)
    config_path = _loader_config_path()
    try:
        contents = config_path.read_text(encoding="utf-8") if config_path.is_file() else ""
    except OSError:
        contents = ""
    defaults = parse_loader_defaults(contents)
    try:
        selected = choose_auto_scheduler(defaults, installed)
    except ValueError as exc:
        report["sched_ext"] = {
            "status": "skipped",
            "reason": f"Existing scx_loader choice was not changed: {exc}",
            "installed": sorted(installed),
        }
        return report
    if selected is None:
        if defaults.get("default_sched"):
            report["sched_ext"] = {
                "status": "skipped",
                "reason": f"Configured scheduler {defaults['default_sched']} is not installed; preserving the existing user configuration.",
                "installed": sorted(installed),
            }
        else:
            report["sched_ext"] = {
                "status": "skipped",
                "reason": "No supported stable sched-ext scheduler binary is installed; the native scheduler remains active.",
                "installed": sorted(installed),
            }
        return report

    scheduler, profile = selected
    if scheduler == "tickless":
        try:
            require_tickless_prerequisites()
        except RuntimeError as exc:
            report["sched_ext"] = {"status": "skipped", "reason": str(exc)}
            return report
    try:
        report["sched_ext"]["configured"] = enable_loader(scheduler, profile)
        report["sched_ext"]["switch"] = switch_scheduler(scheduler, profile)
        report["sched_ext"]["status"] = "active"
        return report
    except (OSError, RuntimeError, ValueError, PermissionError) as exc:
        # Keep a failed automatic selection from leaving a new default or a
        # newly started loader behind. Respect whatever service state existed
        # before FLASH touched it, and keep recovery records on conflicts.
        saved_state = _load_state(LOADER_STATE_FILE)
        service_record = saved_state.get("service", {})
        was_active = bool(service_record.get("was_active")) if isinstance(service_record, dict) else False
        service_rollback = restore_loader_service()
        config_rollback = restore_loader_config()
        scheduler_restore: dict[str, Any] = {"attempted": False, "restored": False}
        if was_active and service_rollback["restored"]:
            binary = shutil.which(SCXCTL)
            if binary:
                restore_result = _run([binary, "restore"], timeout=60)
                scheduler_restore = {
                    "attempted": True,
                    "restored": restore_result.returncode == 0,
                    "output": (restore_result.stdout + restore_result.stderr).strip(),
                }
        report["sched_ext"] = {
            "status": "error",
            "reason": str(exc),
            "rollback": {
                "service": service_rollback,
                "configuration": config_rollback,
                "scheduler": scheduler_restore,
            },
        }
        return report


def detect_installed_tools() -> dict[str, Any]:
    tools = {}
    for name in ("scxctl", "scx_loader", "scxtop", "scxtui", "bpftool", "perf", "schbench", "cachyos-benchmarker"):
        tools[name] = shutil.which(name)
    tools["scx_service_active"] = systemd_unit_active("scx.service")
    tools["scx_loader_service_active"] = systemd_unit_active("scx_loader.service")
    tools["scx_loader_service_enabled"] = systemd_unit_enabled("scx_loader.service")
    tools["scx_service_enabled"] = systemd_unit_enabled("scx.service")
    return tools


def build_status() -> dict[str, Any]:
    capabilities = detect_kernel_capabilities()
    installed = discover_available_schedulers()
    return {
        "version": VERSION,
        "kernel": capabilities,
        "tools": detect_installed_tools(),
        "current_scheduler": get_current_scheduler(),
        "installed_schedulers": sorted(installed),
        "catalog_count": len(SCHEDULER_CATALOG),
        "bore": read_bore_status(),
        "safety": {
            "kernel_patches_installed_by_flash": False,
            "sched_ext_is_mutually_exclusive_with_default_scheduler": True,
            "uses_scx_loader_and_scxctl": True,
            "unknown_scheduler_flags_guessed": False,
        },
    }


def _emit(value: Any, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(value, indent=2, sort_keys=True))
    else:
        print(json.dumps(value, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="FLASH CachyOS scheduler integration: BORE, sched-ext, scx_loader and scheduler profiles."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("status", "Show kernel scheduler capabilities and active sched-ext status."),
        ("list", "List CachyOS schedulers and detect installed binaries."),
        ("profiles", "List known scheduler profiles and documented flags."),
    ):
        item = subparsers.add_parser(name, help=help_text)
        item.add_argument("--json", action="store_true")

    switch = subparsers.add_parser("switch", help="Switch to an installed sched-ext scheduler.")
    switch.add_argument("--sched", required=True, help="Scheduler alias, e.g. lavd or scx_lavd.")
    switch.add_argument("--profile", choices=sorted(SCX_MODES), default="auto")

    subparsers.add_parser("stop", help="Stop sched-ext and return to the kernel scheduler.")
    subparsers.add_parser("restore", help="Restore the scx_loader configured default scheduler.")

    default = subparsers.add_parser("set-default", help="Save the default scx_loader scheduler/profile for next loader start.")
    default.add_argument("--sched", required=True)
    default.add_argument("--profile", choices=sorted(SCX_MODES), default="auto")

    enable = subparsers.add_parser("enable-loader", help="Save a default scheduler and enable scx_loader.service.")
    enable.add_argument("--sched", required=True)
    enable.add_argument("--profile", choices=sorted(SCX_MODES), default="auto")

    subparsers.add_parser("restore-loader-config", help="Restore the previous scx_loader TOML configuration.")
    subparsers.add_parser("restore-loader-service", help="Restore the previous scx_loader.service enabled/running state.")
    subparsers.add_parser("auto", help="Automatically configure only available BORE/sched-ext capabilities; preserve existing user defaults.")

    bore = subparsers.add_parser("bore", help="Inspect or tune BORE sysctls exposed by the running kernel.")
    bore_sub = bore.add_subparsers(dest="bore_command", required=True)
    bore_sub.add_parser("status", help="Show the BORE controls exposed by the current kernel.")
    bore_sub.add_parser("defaults", help="Show BORE defaults from the referenced CachyOS 6.18 patch.")
    bore_sub.add_parser("apply-defaults", help="Explicitly apply upstream CachyOS BORE default values.")
    bore_set = bore_sub.add_parser("set", help="Set exposed BORE sysctls using KEY=VALUE pairs.")
    bore_set.add_argument("settings", nargs="+")
    bore_sub.add_parser("restore", help="Restore BORE values previously changed by FLASH.")

    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            _emit(build_status(), args.json)
            return 0
        if args.command == "list":
            installed = discover_available_schedulers()
            _emit({
                "installed": sorted(installed),
                "catalog": {
                    name: {**metadata, "binary": "scx_" + name, "installed": name in installed}
                    for name, metadata in SCHEDULER_CATALOG.items()
                },
            }, args.json)
            return 0
        if args.command == "profiles":
            _emit({
                "standard_modes": sorted(SCX_MODES),
                "documented_fallback_flags": DOCUMENTED_ARGS,
                "mode_precedence": "scx_loader configured mode arrays or its built-in mode defaults; reference flags are displayed but not guessed or injected.",
            }, args.json)
            return 0
        if args.command == "switch":
            _emit(switch_scheduler(args.sched, args.profile))
            return 0
        if args.command == "stop":
            _emit(stop_scheduler())
            return 0
        if args.command == "restore":
            _emit(restore_default_scheduler())
            return 0
        if args.command == "set-default":
            _emit(save_loader_default(args.sched, args.profile))
            return 0
        if args.command == "enable-loader":
            _emit(enable_loader(args.sched, args.profile))
            return 0
        if args.command == "restore-loader-config":
            result = restore_loader_config()
            _emit(result)
            return 3 if result["conflicts"] else 0
        if args.command == "restore-loader-service":
            result = restore_loader_service()
            _emit(result)
            return 3 if result["conflicts"] else 0
        if args.command == "auto":
            result = auto_configure()
            _emit(result)
            return 1 if result.get("sched_ext", {}).get("status") == "error" else 0
        if args.command == "bore":
            if args.bore_command == "status":
                _emit(read_bore_status())
                return 0
            if args.bore_command == "defaults":
                _emit(BORE_DEFAULTS)
                return 0
            if args.bore_command == "apply-defaults":
                if os.geteuid() != 0:
                    raise PermissionError("Run BORE sysctl changes with sudo.")
                _emit(apply_bore_defaults())
                return 0
            if args.bore_command == "set":
                if os.geteuid() != 0:
                    raise PermissionError("Run BORE sysctl changes with sudo.")
                settings: dict[str, int] = {}
                for item in args.settings:
                    if "=" not in item:
                        raise ValueError(f"Expected KEY=VALUE, received {item}")
                    key, raw = item.split("=", 1)
                    if key in settings:
                        raise ValueError(f"Duplicate BORE key: {key}")
                    settings[key] = int(raw, 10)
                _emit(apply_bore_values(settings))
                return 0
            if args.bore_command == "restore":
                if os.geteuid() != 0:
                    raise PermissionError("Run BORE restore with sudo.")
                result = restore_bore_values()
                _emit(result)
                return 3 if result["conflicts"] else 0
    except (OSError, ValueError, RuntimeError, PermissionError, KeyError) as exc:
        print(f"[FLASH][CACHYOS-SCHEDULER][ERROR] {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
