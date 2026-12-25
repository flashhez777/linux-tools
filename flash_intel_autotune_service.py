#!/usr/bin/env python3
# FLASH_AUTOTUNE_SERVICE_V1
"""Headless, persistent FLASH graphics policy service.

The system service runs as root but accepts only a small, owner-verified policy
from one desktop account. It uses documented i915/Xe sysfs controls and the
power-profiles-daemon CLI; it never writes MMIO, MSRs, firmware, module
parameters, debugfs, or arbitrary kernel memory.
"""
from __future__ import annotations

import argparse
import getpass
import json
import logging
import math
import os
import pwd
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Mapping

# The privileged installer places these modules in a root-owned directory.
for _module_dir in (Path("/usr/lib/flash-intel-color"), Path(__file__).resolve().parent):
    if _module_dir.is_dir() and str(_module_dir) not in sys.path:
        sys.path.insert(0, str(_module_dir))

try:
    import flash_intel_autotune as autotune
    import flash_intel_kernel_backend as kernel
    import flash_gpu_control_backend as gpu_control
except ImportError as exc:  # Fail closed instead of starting with partial controls.
    raise SystemExit(f"FLASH autotune service: required backend unavailable: {exc}") from exc

LOG = logging.getLogger("flash-intel-autotune")
USERNAME_RE = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
POLICY_NAME = "autotune-policy.json"
POLICY_VERSION = 1
DEFAULT_INTERVAL = 30
MIN_INTERVAL = 15
MAX_INTERVAL = 300
PROFILE_CHOICES = ("auto", "balanced", "performance", "max-performance", "battery", "gaming")
MAX_POLICY_BYTES = 8192


def _account(username: str) -> pwd.struct_passwd:
    if not isinstance(username, str) or not USERNAME_RE.fullmatch(username):
        raise ValueError("Invalid desktop account name.")
    try:
        account = pwd.getpwnam(username)
    except KeyError as exc:
        raise ValueError(f"Desktop account {username!r} does not exist.") from exc
    home = Path(account.pw_dir)
    if not home.is_absolute() or home == Path("/"):
        raise ValueError("The desktop account has an unsafe home directory.")
    return account


def _owned_directory(path: Path, uid: int, *, create: bool = False) -> None:
    if create and not path.exists():
        path.mkdir(mode=0o700)
    try:
        metadata = path.lstat()
    except OSError as exc:
        raise PermissionError(f"Policy directory is unavailable: {path}") from exc
    if not stat.S_ISDIR(metadata.st_mode) or stat.S_ISLNK(metadata.st_mode):
        raise PermissionError(f"Policy directory is not a real directory: {path}")
    if metadata.st_uid != uid or metadata.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"Policy directory has unsafe ownership or permissions: {path}")


def policy_path_for_user(username: str, *, create: bool = False) -> Path:
    account = _account(username)
    home = Path(account.pw_dir)
    _owned_directory(home, account.pw_uid)
    config_home = home / ".config"
    _owned_directory(config_home, account.pw_uid, create=create)
    app_dir = config_home / "flash-intel-color"
    _owned_directory(app_dir, account.pw_uid, create=create)
    return app_dir / POLICY_NAME


def _validate_policy(value: object) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("version") != POLICY_VERSION:
        raise ValueError("Unsupported or malformed FLASH Auto-Tune policy.")
    if set(value) - {"version", "profile", "interval_seconds", "updated_at", "gpu_power_limits_w"}:
        raise ValueError("FLASH Auto-Tune policy contains unknown fields.")
    profile = value.get("profile")
    interval = value.get("interval_seconds", DEFAULT_INTERVAL)
    if profile not in PROFILE_CHOICES:
        raise ValueError(f"Unsupported Auto-Tune profile: {profile!r}")
    if isinstance(interval, bool) or not isinstance(interval, int) or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
        raise ValueError(f"Auto-Tune interval must be between {MIN_INTERVAL} and {MAX_INTERVAL} seconds.")
    raw_limits = value.get("gpu_power_limits_w", {})
    if not isinstance(raw_limits, dict) or len(raw_limits) > 8:
        raise ValueError("GPU power limits must be a mapping of at most eight PCI device addresses.")
    limits: dict[str, float] = {}
    bdf_re = re.compile(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]")
    for raw_bdf, raw_watts in raw_limits.items():
        if not isinstance(raw_bdf, str) or not bdf_re.fullmatch(raw_bdf):
            raise ValueError(f"Invalid PCI address in GPU power limits: {raw_bdf!r}.")
        if isinstance(raw_watts, bool) or not isinstance(raw_watts, (int, float)):
            raise ValueError(f"GPU power limit for {raw_bdf} must be a numeric watt value.")
        watts = float(raw_watts)
        if not math.isfinite(watts) or not 0 < watts <= 2000:
            raise ValueError(f"GPU power limit for {raw_bdf} must be finite and between 0 and 2000 W.")
        limits[raw_bdf.lower()] = round(watts, 3)
    return {
        "version": POLICY_VERSION,
        "profile": profile,
        "interval_seconds": interval,
        "updated_at": str(value.get("updated_at", ""))[:64],
        "gpu_power_limits_w": limits,
    }


def read_user_policy(username: str) -> dict[str, Any]:
    """Read only a private, regular policy file owned by the selected user."""
    account = _account(username)
    path = policy_path_for_user(username)
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return {
            "version": POLICY_VERSION,
            "profile": "auto",
            "interval_seconds": DEFAULT_INTERVAL,
            "updated_at": "",
            "gpu_power_limits_w": {},
        }
    if (
        not stat.S_ISREG(metadata.st_mode)
        or stat.S_ISLNK(metadata.st_mode)
        or metadata.st_uid != account.pw_uid
        or metadata.st_mode & 0o077
        or metadata.st_size > MAX_POLICY_BYTES
    ):
        raise PermissionError("The Auto-Tune policy must be a user-owned regular file with mode 0600 and size <= 8 KiB.")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_uid != account.pw_uid
            or opened.st_ino != metadata.st_ino
            or opened.st_size > MAX_POLICY_BYTES
        ):
            raise PermissionError("The Auto-Tune policy changed during secure open.")
        raw = stream.read(MAX_POLICY_BYTES + 1)
    if len(raw.encode("utf-8")) > MAX_POLICY_BYTES:
        raise ValueError("The Auto-Tune policy is too large.")
    return _validate_policy(json.loads(raw))


def write_user_policy(
    profile: str,
    *,
    username: str | None = None,
    interval_seconds: int = DEFAULT_INTERVAL,
    gpu_power_limits_w: Mapping[str, float] | None = None,
) -> Path:
    """Persist a policy as the desktop user, never as root.

    Existing explicit per-GPU power caps are retained when only the performance
    profile or polling interval changes.
    """
    if os.geteuid() == 0:
        raise PermissionError("Run 'autotune set-profile' as the normal desktop user, without sudo.")
    account = _account(username or getpass.getuser())
    if account.pw_uid != os.getuid():
        raise PermissionError("A desktop user may only change their own Auto-Tune policy.")
    if profile not in PROFILE_CHOICES:
        raise ValueError(f"Profile must be one of: {', '.join(PROFILE_CHOICES)}.")
    previous_policy: dict[str, Any] = {}
    try:
        previous_policy = read_user_policy(account.pw_name)
    except FileNotFoundError:
        pass
    limits_to_save = (
        dict(gpu_power_limits_w)
        if gpu_power_limits_w is not None
        else dict(previous_policy.get("gpu_power_limits_w", {}))
    )
    payload = _validate_policy({
        "version": POLICY_VERSION,
        "profile": profile,
        "interval_seconds": interval_seconds,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gpu_power_limits_w": limits_to_save,
    })
    path = policy_path_for_user(account.pw_name, create=True)
    if path.is_symlink():
        raise PermissionError("Refusing to replace an Auto-Tune policy symlink.")
    descriptor, temporary = tempfile.mkstemp(prefix=".autotune-policy.", dir=str(path.parent))
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return path


def _run(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    argv: list[str],
    *,
    timeout: int = 8,
) -> subprocess.CompletedProcess[str]:
    return runner(
        argv, text=True, capture_output=True, timeout=timeout, check=False,
        shell=False, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"},
    )


def detect_power_manager_conflict(
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> bool:
    """Do not compete with TLP or auto-cpufreq for global power policy."""
    for unit in ("tlp.service", "auto-cpufreq.service"):
        try:
            result = _run(runner, ["systemctl", "is-active", "--quiet", unit], timeout=4)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            return True
        try:
            enabled = _run(runner, ["systemctl", "is-enabled", unit], timeout=4)
        except (OSError, subprocess.SubprocessError):
            continue
        enabled_state = (enabled.stdout or "").strip().lower()
        if enabled.returncode == 0 and enabled_state in {
            "enabled", "enabled-runtime", "linked", "linked-runtime",
        }:
            return True
    return False


def power_profile_snapshot(
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> tuple[list[str], str | None]:
    try:
        listed = _run(runner, ["powerprofilesctl", "list"])
        current = _run(runner, ["powerprofilesctl", "get"])
    except (OSError, subprocess.SubprocessError):
        return [], None
    profiles = autotune.parse_power_profile_list(listed.stdout if listed.returncode == 0 else "")
    active = autotune.parse_current_power_profile(current.stdout) if current.returncode == 0 else None
    return profiles, active


def _device_pci_address(card: str) -> str:
    device = (Path("/sys/class/drm") / card / "device").resolve(strict=True)
    return device.name.lower()


MAX_PERFORMANCE_STATE_PATH = Path("/var/lib/flash-intel-autotune/max-performance-state.json")
PCI_BDF_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")


def _read_max_performance_state() -> dict[str, Any] | None:
    """Read the root-owned baseline needed to reverse the no-power-save profile."""
    path = MAX_PERFORMANCE_STATE_PATH
    directory = path.parent
    try:
        directory_metadata = directory.lstat()
    except FileNotFoundError:
        return None
    if (
        not stat.S_ISDIR(directory_metadata.st_mode)
        or stat.S_ISLNK(directory_metadata.st_mode)
        or directory_metadata.st_uid != os.geteuid()
        or directory_metadata.st_mode & 0o022
    ):
        raise PermissionError("The maximum-performance state directory has unsafe ownership or permissions.")
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return None
    if (
        not stat.S_ISREG(metadata.st_mode) or stat.S_ISLNK(metadata.st_mode)
        or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077
        or metadata.st_size > 32768
    ):
        raise PermissionError("The maximum-performance baseline must be a private, owner-owned regular file.")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.geteuid()
            or opened.st_ino != metadata.st_ino or opened.st_size > 32768
        ):
            raise PermissionError("The maximum-performance baseline changed during secure open.")
        raw = stream.read(32769)
    payload = json.loads(raw)
    if not isinstance(payload, dict) or set(payload) != {"version", "devices"}:
        raise ValueError("Malformed maximum-performance baseline.")
    if payload.get("version") != 1 or not isinstance(payload.get("devices"), dict):
        raise ValueError("Unsupported maximum-performance baseline.")
    clean: dict[str, Any] = {"version": 1, "devices": {}}
    for bdf, item in payload["devices"].items():
        if not isinstance(bdf, str) or not PCI_BDF_RE.fullmatch(bdf):
            raise ValueError("Invalid PCI address in maximum-performance baseline.")
        if not isinstance(item, dict) or set(item) != {"driver", "runtime_pm", "rc6_enabled"}:
            raise ValueError("Invalid Intel device baseline entry.")
        driver = item.get("driver")
        runtime_pm = item.get("runtime_pm")
        rc6_enabled = item.get("rc6_enabled")
        if driver not in {"i915", "xe"}:
            raise ValueError("Invalid kernel driver in maximum-performance baseline.")
        if runtime_pm not in {None, "on", "auto"}:
            raise ValueError("Invalid runtime power state in maximum-performance baseline.")
        if rc6_enabled is not None and (
            isinstance(rc6_enabled, bool) or not isinstance(rc6_enabled, int)
            or not 0 <= rc6_enabled <= 7 or driver != "i915"
        ):
            raise ValueError("Invalid i915 RC6 baseline.")
        clean["devices"][bdf] = {
            "driver": driver, "runtime_pm": runtime_pm, "rc6_enabled": rc6_enabled,
        }
    return clean


def _write_max_performance_state(payload: Mapping[str, Any]) -> None:
    """Atomically persist a private baseline owned by the privileged service."""
    path = MAX_PERFORMANCE_STATE_PATH
    directory = path.parent
    if not directory.exists():
        directory.mkdir(parents=True, mode=0o700)
    metadata = directory.lstat()
    if (
        not stat.S_ISDIR(metadata.st_mode) or stat.S_ISLNK(metadata.st_mode)
        or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022
    ):
        raise PermissionError("The maximum-performance state directory has unsafe ownership or permissions.")
    if path.exists() or path.is_symlink():
        old = path.lstat()
        if (
            not stat.S_ISREG(old.st_mode) or stat.S_ISLNK(old.st_mode)
            or old.st_uid != os.geteuid() or old.st_mode & 0o077
        ):
            raise PermissionError("Refusing to overwrite an unsafe maximum-performance baseline.")
    descriptor, temporary = tempfile.mkstemp(prefix=".max-performance-state.", dir=str(directory))
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _remove_max_performance_state() -> None:
    path = MAX_PERFORMANCE_STATE_PATH
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return
    if (
        not stat.S_ISREG(metadata.st_mode) or stat.S_ISLNK(metadata.st_mode)
        or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077
    ):
        raise PermissionError("Refusing to remove an unsafe maximum-performance baseline.")
    path.unlink()


def _baseline_from_snapshot(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    devices: dict[str, Any] = {}
    raw_devices = snapshot.get("devices", [])
    if not isinstance(raw_devices, list):
        raw_devices = []
    for device in raw_devices:
        if not isinstance(device, Mapping):
            continue
        driver = str(device.get("driver", "")).lower()
        bdf = str(device.get("pci_address", "")).lower()
        if driver not in {"i915", "xe"} or not PCI_BDF_RE.fullmatch(bdf):
            continue
        runtime = device.get("runtime_power")
        runtime_pm = runtime.get("control") if isinstance(runtime, Mapping) else None
        if runtime_pm not in {"on", "auto"}:
            runtime_pm = None
        legacy = device.get("legacy_frequency")
        rc6_enabled = None
        if driver == "i915" and isinstance(legacy, Mapping) and legacy.get("rc6_write_supported"):
            candidate = legacy.get("rc6_enabled")
            if isinstance(candidate, int) and not isinstance(candidate, bool) and 0 <= candidate <= 7:
                rc6_enabled = candidate
        if runtime_pm is not None or rc6_enabled is not None:
            devices[bdf] = {
                "driver": driver, "runtime_pm": runtime_pm, "rc6_enabled": rc6_enabled,
            }
    return {"version": 1, "devices": devices}


def apply_max_performance_controls(
    snapshot: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Disable supported runtime power saving for Intel iGPU without bypassing firmware."""
    state = _read_max_performance_state()
    current = _baseline_from_snapshot(snapshot)
    if state is None:
        state = {"version": 1, "devices": {}}
    # Keep the first-observed baseline, while adding newly appeared Intel GPUs.
    for bdf, item in current["devices"].items():
        state["devices"].setdefault(bdf, item)
    if state["devices"]:
        _write_max_performance_state(state)

    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for device in snapshot.get("devices", []):
        if not isinstance(device, Mapping):
            continue
        driver = str(device.get("driver", "")).lower()
        bdf = str(device.get("pci_address", "")).lower()
        card = str(device.get("card", ""))
        if driver not in {"i915", "xe"} or not PCI_BDF_RE.fullmatch(bdf):
            continue
        runtime = device.get("runtime_power")
        mode = runtime.get("control") if isinstance(runtime, Mapping) else None
        if mode in {"auto", "on"}:
            if mode != "on":
                kernel.apply_runtime_power_control(bdf, "on")
            applied.append({
                "type": "intel-runtime-pm", "pci_address": bdf,
                "target": "on", "driver": driver,
            })
        else:
            skipped.append({
                "category": f"Intel {driver} runtime power • {bdf}",
                "reason": "The kernel does not expose a recognized writable power/control state.",
            })
        if driver == "i915":
            legacy = device.get("legacy_frequency")
            if isinstance(legacy, Mapping) and legacy.get("rc6_write_supported"):
                current_rc6 = legacy.get("rc6_enabled")
                if current_rc6 != 0:
                    if _device_pci_address(card) != bdf:
                        raise ValueError("The i915 DRM card no longer maps to the PCI device in the tuning snapshot.")
                    kernel.apply_i915_rc6_enabled(
                        kernel.resolve_i915_card_path(card), 0
                    )
                applied.append({
                    "type": "i915-rc6", "pci_address": bdf,
                    "target": 0, "driver": driver,
                })
            else:
                skipped.append({
                    "category": f"Intel i915 RC6 • {bdf}",
                    "reason": "This kernel does not expose a writable gt_rc6_enable control.",
                })
        else:
            skipped.append({
                "category": f"Intel Xe RC6 • {bdf}",
                "reason": "The Xe driver does not expose a supported RC6-disable control; no debugfs forcewake workaround is used.",
            })
    if not applied:
        skipped.append({
            "category": "Intel maximum-performance controls",
            "reason": "No supported Intel runtime-PM or RC6 controls were available to change.",
        })
    return {"applied": applied, "skipped": skipped}


def restore_max_performance_controls(
    snapshot: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Restore the first-observed runtime-PM and i915 RC6 settings."""
    state = _read_max_performance_state()
    if state is None:
        return {"applied": [], "skipped": []}
    by_bdf = {
        str(item.get("pci_address", "")).lower(): item
        for item in snapshot.get("devices", [])
        if isinstance(item, Mapping)
    }
    remaining: dict[str, Any] = {}
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for bdf, baseline in state["devices"].items():
        device = by_bdf.get(bdf)
        if not isinstance(device, Mapping):
            remaining[bdf] = baseline
            skipped.append({
                "category": f"Intel baseline • {bdf}",
                "reason": "Device is not currently present; its saved baseline will be retained for a later service cycle.",
            })
            continue
        driver = str(device.get("driver", "")).lower()
        if driver != baseline["driver"]:
            remaining[bdf] = baseline
            skipped.append({
                "category": f"Intel baseline • {bdf}",
                "reason": "The PCI device is no longer bound to its original driver; refusing to restore through a different driver.",
            })
            continue
        runtime_pm = baseline["runtime_pm"]
        if runtime_pm is not None:
            kernel.apply_runtime_power_control(bdf, runtime_pm)
            applied.append({
                "type": "intel-runtime-pm", "pci_address": bdf,
                "target": runtime_pm, "driver": driver,
            })
        rc6 = baseline["rc6_enabled"]
        if rc6 is not None:
            card = str(device.get("card", ""))
            if _device_pci_address(card) != bdf:
                remaining[bdf] = baseline
                skipped.append({
                    "category": f"Intel baseline • {bdf}",
                    "reason": "The i915 DRM card no longer maps to the saved PCI device; refusing RC6 restoration.",
                })
                continue
            kernel.apply_i915_rc6_enabled(kernel.resolve_i915_card_path(card), rc6)
            applied.append({
                "type": "i915-rc6", "pci_address": bdf,
                "target": rc6, "driver": driver,
            })
    if remaining:
        _write_max_performance_state({"version": 1, "devices": remaining})
    else:
        _remove_max_performance_state()
    return {"applied": applied, "skipped": skipped}


def apply_frequency_action(action: Mapping[str, Any], *, rollback: bool = False) -> None:
    target_key = "previous" if rollback else "target"
    values = action.get(target_key)
    if not isinstance(values, Mapping):
        raise ValueError("Frequency action is missing its validated target.")
    minimum, maximum = values.get("minimum_mhz"), values.get("maximum_mhz")
    if (
        isinstance(minimum, bool) or not isinstance(minimum, int)
        or isinstance(maximum, bool) or not isinstance(maximum, int)
    ):
        raise ValueError("Frequency targets must be integer MHz values.")
    card = str(action.get("card") or "")
    expected_pci = str(action.get("pci_address") or "").lower()
    if _device_pci_address(card) != expected_pci:
        raise ValueError("The DRM card no longer maps to the PCI device in the tuning plan.")
    kind = action.get("type")
    if kind == "i915-frequency":
        card_path = kernel.resolve_i915_card_path(card)
        kernel.apply_i915_frequency_limits(card_path, minimum, maximum)
        return
    if kind == "xe-frequency":
        freq_dir = kernel.resolve_xe_frequency_dir(
            card, str(action.get("tile") or ""), str(action.get("gt") or "")
        )
        kernel.apply_frequency_limits(freq_dir, minimum, maximum)
        return
    raise ValueError(f"Unsupported frequency action: {kind!r}")


def apply_power_profile_action(
    action: Mapping[str, Any],
    *,
    rollback: bool = False,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> None:
    requested = action.get("previous" if rollback else "target")
    if requested not in autotune.POWER_PROFILES:
        raise ValueError("The requested system power profile is invalid.")
    profiles, current = power_profile_snapshot(runner)
    if requested not in profiles:
        raise ValueError(f"power-profiles-daemon does not advertise {requested!r}.")
    if current == requested:
        return
    result = _run(runner, ["powerprofilesctl", "set", str(requested)], timeout=12)
    if result.returncode != 0:
        raise OSError((result.stderr or result.stdout).strip() or "powerprofilesctl rejected the requested profile.")
    _profiles_after, verified = power_profile_snapshot(runner)
    if verified != requested:
        raise OSError(f"powerprofilesctl did not retain {requested!r}; current profile is {verified!r}.")


def apply_action(
    action: Mapping[str, Any],
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> None:
    if action.get("type") == "power-profile":
        apply_power_profile_action(action, runner=runner)
    else:
        apply_frequency_action(action)


def rollback_action(
    action: Mapping[str, Any],
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> None:
    if action.get("type") == "power-profile":
        apply_power_profile_action(action, rollback=True, runner=runner)
    else:
        apply_frequency_action(action, rollback=True)


def _normalize_pci_address(value: object) -> str | None:
    """Normalize four- or eight-digit NVIDIA domain PCI addresses to Linux BDF form."""
    text = str(value or "").strip().lower()
    parts = text.split(":")
    if len(parts) != 3 or not re.fullmatch(r"[0-9a-f]{2}", parts[1]) or not re.fullmatch(r"[0-9a-f]{2}\.[0-7]", parts[2]):
        return None
    domain = parts[0]
    if not re.fullmatch(r"[0-9a-f]{4}|[0-9a-f]{8}", domain):
        return None
    return f"{domain[-4:].zfill(4)}:{parts[1]}:{parts[2]}"


def apply_vendor_gpu_profile(
    profile: str,
    gpu_devices: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Apply supported AMD DPM policy; Intel frequency policy is planned separately.

    NVIDIA PowerMizer is X-session scoped and deliberately not forced from the
    pre-login root service. Its driver power cap is handled independently below.
    """
    requested = str(profile).strip().lower()
    dpm_level = {
        "auto": "auto",
        "balanced": "auto",
        "performance": "high",
        "max-performance": "high",
        "gaming": "high",
        "battery": "low",
    }.get(requested)
    if dpm_level is None:
        raise ValueError(f"Unsupported cross-vendor GPU profile: {profile!r}")
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for device in gpu_devices:
        if not isinstance(device, dict) or device.get("vendor") != "AMD":
            continue
        pci = _normalize_pci_address(device.get("pci_address"))
        if not pci or device.get("driver") != "amdgpu":
            skipped.append({
                "category": "AMD DPM",
                "pci_address": device.get("pci_address", ""),
                "reason": "The AMD GPU is not bound to amdgpu or its PCI identity is invalid.",
            })
            continue
        controls = device.get("controls", {})
        if not isinstance(controls, dict) or not controls.get("amd_power_profile"):
            skipped.append({
                "category": "AMD DPM",
                "pci_address": pci,
                "reason": "The active amdgpu driver does not expose a supported DPM performance-level control.",
            })
            continue
        try:
            attribute = kernel.resolve_amd_performance_path(pci)
            result = kernel.apply_amd_performance_level(attribute, dpm_level)
            applied.append({
                "type": "amd-dpm",
                "pci_address": pci,
                "target": dpm_level,
                "result": result,
            })
        except (OSError, ValueError, PermissionError, TypeError) as exc:
            skipped.append({
                "category": "AMD DPM",
                "pci_address": pci,
                "reason": str(exc)[:500],
            })
    return {"applied": applied, "skipped": skipped}


def apply_gpu_power_limits(
    policy: Mapping[str, Any],
    *,
    gpu_devices: list[dict[str, Any]] | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, list[dict[str, Any]]]:
    """Apply only explicitly configured BDF-scoped AMD/NVIDIA limits with read-back.

    There is no default power cap. The kernel backend validates each live driver
    range and rolls back a write if its read-back does not match.
    """
    validated = _validate_policy({
        **dict(policy),
        "gpu_power_limits_w": dict(policy.get("gpu_power_limits_w", {})),
    })
    configured = validated["gpu_power_limits_w"]
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    if not configured:
        return {"applied": applied, "skipped": skipped}
    devices = gpu_devices if gpu_devices is not None else gpu_control.detect_gpu_devices()
    by_pci: dict[str, dict[str, Any]] = {}
    for item in devices:
        if isinstance(item, dict):
            pci = _normalize_pci_address(item.get("pci_address"))
            if pci:
                by_pci[pci] = item

    nvidia_indices: dict[str, int] | None = None
    for pci, watts in configured.items():
        device = by_pci.get(pci)
        if device is None:
            skipped.append({
                "category": "GPU power limit",
                "pci_address": pci,
                "reason": "The configured PCI device is not currently present in GPU discovery.",
            })
            continue
        vendor = device.get("vendor")
        driver = device.get("driver")
        try:
            if vendor == "AMD":
                if driver != "amdgpu":
                    raise ValueError("AMD power-cap writes require the active amdgpu driver.")
                current, minimum, maximum = kernel.resolve_amd_power_cap_paths(pci)
                result = kernel.apply_amd_power_cap(current, minimum, maximum, watts)
            elif vendor == "NVIDIA":
                if driver != "nvidia":
                    raise ValueError("NVIDIA power-cap writes require the proprietary nvidia driver.")
                if nvidia_indices is None:
                    binary = kernel.resolve_nvidia_smi_binary()
                    query = _run(
                        runner,
                        [str(binary), "--query-gpu=index,pci.bus_id", "--format=csv,noheader,nounits"],
                        timeout=12,
                    )
                    if query.returncode != 0:
                        raise OSError((query.stderr or query.stdout).strip() or "nvidia-smi GPU identity query failed.")
                    nvidia_indices = {}
                    for line in query.stdout.splitlines():
                        fields = [part.strip() for part in line.split(",")]
                        if len(fields) != 2 or not fields[0].isdigit():
                            continue
                        normalized = _normalize_pci_address(fields[1])
                        if normalized:
                            nvidia_indices[normalized] = int(fields[0])
                gpu_index = nvidia_indices.get(pci)
                if gpu_index is None:
                    raise ValueError("nvidia-smi did not report this configured PCI device; refusing an index-only power-limit write.")
                result = kernel.apply_nvidia_power_limit(
                    gpu_index, watts, binary=binary, runner=runner,
                )
            else:
                raise ValueError("Persistent power-limit control is supported only for AMD amdgpu and NVIDIA nvidia devices.")
            applied.append({
                "type": f"{str(vendor).lower()}-power-limit",
                "pci_address": pci,
                "target": watts,
                "result": result,
            })
        except (OSError, ValueError, PermissionError, TypeError, subprocess.SubprocessError) as exc:
            skipped.append({
                "category": "GPU power limit",
                "pci_address": pci,
                "reason": str(exc)[:500],
            })
    return {"applied": applied, "skipped": skipped}


def apply_policy_once(
    username: str,
    policy: Mapping[str, Any],
    *,
    snapshot_provider: Callable[[], Mapping[str, Any]] = kernel.collect_snapshot,
    power_source_provider: Callable[[], str] = autotune.detect_power_source,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    conflict_provider: Callable[[], bool] | None = None,
    gpu_snapshot_provider: Callable[[], list[dict[str, Any]]] = gpu_control.detect_gpu_devices,
) -> dict[str, Any]:
    """Build and execute one fresh, capability-gated multi-vendor GPU policy."""
    validated = _validate_policy(dict(policy))
    snapshot = snapshot_provider()
    power_source = power_source_provider()
    profiles, current = power_profile_snapshot(runner)
    conflict = (
        conflict_provider() if conflict_provider is not None
        else detect_power_manager_conflict(runner)
    )
    plan = autotune.build_plan(
        snapshot,
        profile=validated["profile"],
        power_source=power_source,
        available_power_profiles=profiles,
        current_power_profile=current,
        power_manager_conflict=conflict,
        session_type=os.environ.get("XDG_SESSION_TYPE", "unknown"),
    )
    result = autotune.execute_plan(
        plan,
        apply_action=lambda action: apply_action(action, runner=runner),
        rollback_action=lambda action: rollback_action(action, runner=runner),
    )
    power_controls = (
        apply_max_performance_controls(snapshot)
        if validated["profile"] == "max-performance"
        else restore_max_performance_controls(snapshot)
    )
    gpu_devices = gpu_snapshot_provider()
    vendor_profile = apply_vendor_gpu_profile(plan["effective_profile"], gpu_devices)
    power_limits = apply_gpu_power_limits(
        validated, gpu_devices=gpu_devices, runner=runner,
    )
    return {
        "user": username,
        "profile": validated["profile"],
        "effective_profile": plan["effective_profile"],
        "power_source": power_source,
        "applied": result["applied"] + power_controls["applied"],
        "vendor_applied": vendor_profile["applied"],
        "gpu_power_applied": power_limits["applied"],
        "skipped": plan["skipped"] + power_controls["skipped"] + vendor_profile["skipped"] + power_limits["skipped"],
        "preserved": plan["preserved"],
    }


def run_service(
    username: str,
    *,
    once: bool = False,
    interval_override: int | None = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> int:
    if os.geteuid() != 0:
        raise PermissionError("The persistent FLASH graphics service must run as root from its systemd unit.")
    _account(username)
    restored = False
    last_signature: tuple[Any, ...] | None = None
    while True:
        try:
            policy = read_user_policy(username)
            if interval_override is not None:
                if isinstance(interval_override, bool) or not MIN_INTERVAL <= interval_override <= MAX_INTERVAL:
                    raise ValueError("The service interval override is outside the safe range.")
                policy["interval_seconds"] = interval_override
            if not restored:
                try:
                    restore = kernel.restore_user_hardware_profiles(username)
                    LOG.info("Saved hardware profile restore: %s", restore.get("status", "unknown"))
                except (OSError, ValueError, PermissionError) as exc:
                    LOG.warning("Saved hardware profile restore was skipped: %s", exc)
                restored = True

            outcome = apply_policy_once(username, policy)
            signature = (
                outcome["profile"], outcome["effective_profile"], outcome["power_source"],
                tuple((item.get("type"), str(item.get("target"))) for item in outcome["applied"]),
                tuple((item.get("type"), item.get("pci_address"), str(item.get("target"))) for item in outcome["vendor_applied"]),
                tuple((item.get("type"), item.get("pci_address"), str(item.get("target"))) for item in outcome["gpu_power_applied"]),
                tuple((item.get("category"), item.get("reason")) for item in outcome["skipped"]),
            )
            if signature != last_signature:
                LOG.info(
                    "Policy cycle: profile=%s effective=%s power=%s applied=%d skipped=%d",
                    outcome["profile"], outcome["effective_profile"], outcome["power_source"],
                    len(outcome["applied"]) + len(outcome["vendor_applied"]) + len(outcome["gpu_power_applied"]),
                    len(outcome["skipped"]),
                )
                for item in outcome["skipped"]:
                    LOG.info("Skipped %s: %s", item.get("category", "control"), item.get("reason", "not available"))
                last_signature = signature
        except (OSError, ValueError, PermissionError, TypeError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
            LOG.error("Policy cycle failed safely: %s", exc)
            if once:
                return 1
        if once:
            return 0
        try:
            sleeper(float(policy.get("interval_seconds", DEFAULT_INTERVAL)))
        except UnboundLocalError:
            sleeper(float(DEFAULT_INTERVAL))
    return 0



MPV_START_MARK = "# >>> FLASH IGCC VIDEO PROFILE >>>"
MPV_END_MARK = "# <<< FLASH IGCC VIDEO PROFILE <<<"
MPV_PROFILES: dict[str, dict[str, str]] = {
    "Standard": {
        "brightness": "0", "contrast": "0", "hue": "0", "saturation": "0", "gamma": "0",
        "deinterlace": "no", "deband": "no", "deband-iterations": "2",
        "deband-threshold": "48", "scale": "lanczos", "cscale": "lanczos",
        "tone-mapping": "auto", "hwdec": "auto-safe",
        "video-sync": "audio", "interpolation": "no",
    },
    "Cinema": {
        "brightness": "2", "contrast": "5", "hue": "0", "saturation": "5", "gamma": "0",
        "deinterlace": "no", "deband": "yes", "deband-iterations": "2",
        "deband-threshold": "48", "scale": "lanczos", "cscale": "lanczos",
        "tone-mapping": "auto", "hwdec": "auto-safe",
        "video-sync": "audio", "interpolation": "no",
    },
    "Vivid": {
        "brightness": "0", "contrast": "8", "hue": "0", "saturation": "12", "gamma": "0",
        "deinterlace": "no", "deband": "yes", "deband-iterations": "2",
        "deband-threshold": "48", "scale": "lanczos", "cscale": "lanczos",
        "tone-mapping": "auto", "hwdec": "auto-safe",
        "video-sync": "audio", "interpolation": "no",
    },
    "Low-light": {
        "brightness": "12", "contrast": "-5", "hue": "0", "saturation": "-5", "gamma": "-5",
        "deinterlace": "no", "deband": "no", "deband-iterations": "2",
        "deband-threshold": "48", "scale": "lanczos", "cscale": "lanczos",
        "tone-mapping": "auto", "hwdec": "auto-safe",
        "video-sync": "audio", "interpolation": "no",
    },
    "Natural": {
        "brightness": "0", "contrast": "0", "hue": "0", "saturation": "-8", "gamma": "0",
        "deinterlace": "no", "deband": "no", "deband-iterations": "2",
        "deband-threshold": "48", "scale": "lanczos", "cscale": "lanczos",
        "tone-mapping": "auto", "hwdec": "auto-safe",
        "video-sync": "audio", "interpolation": "no",
    },
}


def _mpv_config_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    base = Path(config_home).expanduser()
    if not base.is_absolute() or "\x00" in str(base):
        raise ValueError("XDG_CONFIG_HOME must be an absolute path for persistent MPV configuration.")
    return base / "mpv" / "mpv.conf"


def _ensure_owned_directory(path: Path, uid: int) -> None:
    if not path.exists():
        path.mkdir(mode=0o700)
    try:
        meta = path.lstat()
    except OSError as exc:
        raise PermissionError(f"MPV configuration directory is unavailable: {path}") from exc
    if not stat.S_ISDIR(meta.st_mode) or stat.S_ISLNK(meta.st_mode) or meta.st_uid != uid:
        raise PermissionError(f"MPV configuration directory must be a real directory owned by uid {uid}: {path}")
    if meta.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise PermissionError(f"MPV configuration directory is group/world writable: {path}")


def _replace_mpv_block(existing: str, replacement: str | None) -> str:
    starts = existing.count(MPV_START_MARK)
    ends = existing.count(MPV_END_MARK)
    if starts != ends or starts > 1:
        raise ValueError("Existing MPV configuration has duplicate or mismatched FLASH markers; refusing to rewrite it.")
    if starts == 1:
        start = existing.index(MPV_START_MARK)
        end = existing.index(MPV_END_MARK, start) + len(MPV_END_MARK)
        if end < len(existing) and existing[end:end + 1] == "\n":
            end += 1
        existing = (existing[:start] + existing[end:]).rstrip()
    if replacement is None:
        return (existing.rstrip() + "\n") if existing.strip() else ""
    return (existing.rstrip() + "\n\n" if existing.strip() else "") + replacement.rstrip() + "\n"


def _write_mpv_text(config: Path, content: str, uid: int) -> None:
    config_home = config.parent.parent
    _ensure_owned_directory(config_home, uid)
    _ensure_owned_directory(config.parent, uid)
    if config.exists() or config.is_symlink():
        meta = config.lstat()
        if (
            not stat.S_ISREG(meta.st_mode)
            or stat.S_ISLNK(meta.st_mode)
            or meta.st_uid != uid
            or meta.st_size > 1_048_576
        ):
            raise PermissionError("Existing mpv.conf must be a user-owned regular file no larger than 1 MiB.")
    descriptor, temporary = tempfile.mkstemp(prefix=".mpv.conf.flash-", dir=str(config.parent))
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, config)
        os.chmod(config, 0o600)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def write_mpv_profile(profile: str) -> Path:
    if os.geteuid() == 0:
        raise PermissionError("Run video profile commands as the normal desktop user, without sudo.")
    canonical = next((name for name in MPV_PROFILES if name.casefold() == str(profile).casefold()), None)
    if canonical is None:
        raise ValueError(f"Video profile must be one of: {', '.join(MPV_PROFILES)}.")
    uid = os.getuid()
    config = _mpv_config_path()
    if config.exists() or config.is_symlink():
        meta = config.lstat()
        if (
            not stat.S_ISREG(meta.st_mode)
            or stat.S_ISLNK(meta.st_mode)
            or meta.st_uid != uid
            or meta.st_size > 1_048_576
        ):
            raise PermissionError("Existing mpv.conf is not a safe user-owned regular file.")
        existing = config.read_text(encoding="utf-8")
    else:
        existing = ""
    settings = MPV_PROFILES[canonical]
    block = "\n".join([
        MPV_START_MARK,
        f"# FLASH profile: {canonical}",
        *(f"{key}={value}" for key, value in settings.items()),
        MPV_END_MARK,
    ])
    result = _replace_mpv_block(existing, block)
    _write_mpv_text(config, result, uid)
    verified = config.read_text(encoding="utf-8")
    if MPV_START_MARK not in verified or MPV_END_MARK not in verified or f"# FLASH profile: {canonical}" not in verified:
        raise OSError("MPV profile read-back verification failed.")
    return config


def read_mpv_profile() -> str:
    config = _mpv_config_path()
    if not config.exists() or config.is_symlink():
        return "not-configured"
    text = config.read_text(encoding="utf-8")
    if text.count(MPV_START_MARK) != 1 or text.count(MPV_END_MARK) != 1:
        return "invalid-or-not-configured"
    match = re.search(r"(?m)^# FLASH profile: ([A-Za-z-]+)$", text)
    return match.group(1) if match else "unknown"


def reset_mpv_profile() -> bool:
    if os.geteuid() == 0:
        raise PermissionError("Run video profile commands as the normal desktop user, without sudo.")
    config = _mpv_config_path()
    if not config.exists():
        return False
    if config.is_symlink():
        raise PermissionError("Refusing to edit mpv.conf through a symbolic link.")
    meta = config.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_size > 1_048_576:
        raise PermissionError("Existing mpv.conf is not a safe user-owned regular file.")
    existing = config.read_text(encoding="utf-8")
    updated = _replace_mpv_block(existing, None)
    _write_mpv_text(config, updated, os.getuid())
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH headless persistent graphics auto-tuning service")
    commands = parser.add_subparsers(dest="command", required=True)

    configure = commands.add_parser("configure", help="Persist an Auto-Tune profile for the current desktop user")
    configure.add_argument("--profile", required=True, choices=PROFILE_CHOICES)
    configure.add_argument("--interval", type=int, default=DEFAULT_INTERVAL)

    status = commands.add_parser("show-policy", help="Print the current user's saved Auto-Tune policy")
    status.add_argument("--user", default=None)

    service = commands.add_parser("run", help="Run the privileged persistent system service")
    service.add_argument("--user", required=True)
    service.add_argument("--once", action="store_true")
    service.add_argument("--interval", type=int, default=None)

    video = commands.add_parser("configure-video", help="Persist an MPV video profile in the current user's mpv.conf")
    video.add_argument("--profile", required=True, choices=list(MPV_PROFILES))

    video_status = commands.add_parser("show-video", help="Show the user's saved FLASH MPV profile")
    video_reset = commands.add_parser("reset-video", help="Remove only the FLASH-managed MPV settings block")

    set_gpu_limit = commands.add_parser(
        "set-gpu-power-limit",
        help="Persist an explicit, driver-bounded GPU power limit for one PCI device",
    )
    set_gpu_limit.add_argument("--pci", required=True)
    set_gpu_limit.add_argument("--watts", required=True, type=float)

    clear_gpu_limit = commands.add_parser(
        "clear-gpu-power-limit",
        help="Remove a saved GPU power limit for one PCI device",
    )
    clear_gpu_limit.add_argument("--pci", required=True)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if args.command == "configure":
            path = write_user_policy(args.profile, interval_seconds=args.interval)
            print(f"Saved persistent Auto-Tune policy: {path}")
            print(f"Profile: {args.profile}; interval: {args.interval}s")
            return 0
        if args.command in {"set-gpu-power-limit", "clear-gpu-power-limit"}:
            if os.geteuid() == 0:
                raise PermissionError("Run GPU power-limit policy commands as the normal desktop user, without sudo.")
            pci = _normalize_pci_address(args.pci)
            if pci is None:
                raise ValueError("PCI address must use the form 0000:01:00.0.")
            current = read_user_policy(getpass.getuser())
            limits = dict(current.get("gpu_power_limits_w", {}))
            if args.command == "set-gpu-power-limit":
                if not math.isfinite(args.watts) or not 0 < args.watts <= 2000:
                    raise ValueError("GPU power limit must be finite and between 0 and 2000 W.")
                limits[pci] = round(args.watts, 3)
            else:
                limits.pop(pci, None)
            path = write_user_policy(
                current["profile"],
                interval_seconds=current["interval_seconds"],
                gpu_power_limits_w=limits,
            )
            print(f"Saved GPU power policy: {path}")
            if pci in limits:
                print(f"{pci}: {limits[pci]:g} W")
            else:
                print(f"Removed the saved power limit for {pci}.")
            return 0
        if args.command == "show-policy":
            username = args.user or getpass.getuser()
            print(json.dumps(read_user_policy(username), indent=2))
            return 0
        if args.command == "run":
            return run_service(args.user, once=args.once, interval_override=args.interval)
        if args.command == "configure-video":
            path = write_mpv_profile(args.profile)
            print(f"Saved MPV video profile {args.profile}: {path}")
            print("The settings apply to MPV playback, not other video applications.")
            return 0
        if args.command == "show-video":
            print(read_mpv_profile())
            return 0
        if args.command == "reset-video":
            print("Removed FLASH MPV settings." if reset_mpv_profile() else "No FLASH MPV settings were present.")
            return 0
    except (OSError, ValueError, PermissionError, json.JSONDecodeError) as exc:
        LOG.error("%s", exc)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
