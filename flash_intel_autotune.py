#!/usr/bin/env python3
"""Safe, hardware-aware Auto-Tune planning and rollback for FLASH Intel graphics.

The module is intentionally independent of Tkinter and privileged helpers. It
only plans bounded writes exposed by the active i915/Xe driver; the UI supplies
the already-installed root-owned helper as the write boundary.
"""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

VERSION = 1
INTEL_VENDOR_ID = "0x8086"
PROFILES = ("auto", "balanced", "performance", "max-performance", "battery", "gaming")
POWER_PROFILES = ("performance", "balanced", "power-saver")
CARD_RE = re.compile(r"card[0-9]{1,3}")
PCI_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
XE_GROUP_RE = re.compile(r"tile[0-9]{1,2}/gt[0-9]{1,2}")
POWER_PROFILE_RE = re.compile(
    r"^\s*[*]?\s*(performance|balanced|power-saver)\s*:\s*$",
    re.IGNORECASE,
)


class AutoTuneExecutionError(RuntimeError):
    """An Auto-Tune write failed; includes errors encountered during rollback."""

    def __init__(self, message: str, *, rollback_errors: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.rollback_errors = tuple(rollback_errors)


def _integer(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value.strip()):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def parse_power_profile_list(output: str) -> list[str]:
    """Parse only the standard profile names advertised by powerprofilesctl."""
    found: list[str] = []
    for line in str(output).splitlines():
        match = POWER_PROFILE_RE.fullmatch(line)
        if not match:
            continue
        profile = match.group(1).lower()
        if profile in POWER_PROFILES and profile not in found:
            found.append(profile)
    return found


def parse_current_power_profile(output: str) -> str | None:
    value = str(output).strip().lower()
    return value if value in POWER_PROFILES else None


def detect_power_source(
    supply_root: str | Path = "/sys/class/power_supply",
) -> str:
    """Return ac, battery, or unknown from Linux power-supply sysfs."""
    root = Path(supply_root)
    try:
        supplies = tuple(root.iterdir())
    except OSError:
        return "unknown"

    battery_present = False
    for supply in supplies:
        try:
            kind = (supply / "type").read_text(encoding="ascii").strip().casefold()
        except OSError:
            continue
        if kind == "battery":
            battery_present = True
            continue
        try:
            online = (supply / "online").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if online == "1":
            return "ac"
    return "battery" if battery_present else "unknown"


def _effective_profile(profile: str, power_source: str) -> str:
    selected = str(profile).strip().lower()
    source = str(power_source).strip().lower()
    if selected not in PROFILES:
        raise ValueError(f"Unknown Auto-Tune profile: {profile!r}")
    if source not in {"ac", "battery", "unknown"}:
        raise ValueError(f"Unknown power source: {power_source!r}")
    if selected == "auto":
        return "battery" if source == "battery" else "balanced"
    return selected


def _safe_sysfs_path(value: object) -> str | None:
    text = str(value or "")
    if not text.startswith("/sys/") or "\x00" in text:
        return None
    path = Path(text)
    if ".." in path.parts:
        return None
    return text


def _frequency_targets(
    *,
    profile: str,
    low: int,
    efficient: int | None,
    high: int,
    default_minimum: int | None = None,
    default_maximum: int | None = None,
) -> tuple[int, int]:
    if low < 0 or high <= low:
        raise ValueError("The kernel reported an invalid Intel GPU frequency range.")
    efficient_valid = efficient is not None and low < efficient <= high

    if profile == "battery":
        if not efficient_valid:
            raise ValueError("The kernel did not expose a usable efficient (RPe) frequency for battery tuning.")
        return low, int(efficient)
    if profile in {"performance", "gaming"}:
        floor = int(efficient) if efficient_valid else low
        if floor >= high:
            floor = low
        return floor, high
    if profile == "max-performance":
        # Request the driver-advertised RP0 ceiling as both bounds. Xe documents
        # equal min/max as a fixed-frequency request; i915 is attempted only
        # where its writable min/max sysfs controls are exposed and verified.
        return high, high

    # Balanced/automatic restores the driver's default range where i915 reports
    # one. Xe exposes the active supported range directly as RPN..RP0.
    minimum = default_minimum if default_minimum is not None else low
    maximum = default_maximum if default_maximum is not None else high
    if not low <= minimum < maximum <= high:
        return low, high
    return minimum, maximum


def _make_frequency_action(
    *,
    kind: str,
    device: Mapping[str, Any],
    group_id: str | None,
    path: object,
    current_minimum: object,
    current_maximum: object,
    low: object,
    efficient: object,
    high: object,
    profile: str,
    default_minimum: object = None,
    default_maximum: object = None,
) -> dict[str, Any] | None:
    card = str(device.get("card") or "")
    pci_address = str(device.get("pci_address") or "").lower()
    sysfs_path = _safe_sysfs_path(path)
    if not CARD_RE.fullmatch(card) or not PCI_RE.fullmatch(pci_address) or not sysfs_path:
        return None

    current_min = _integer(current_minimum)
    current_max = _integer(current_maximum)
    low_value = _integer(low)
    high_value = _integer(high)
    efficient_value = _integer(efficient)
    default_min = _integer(default_minimum)
    default_max = _integer(default_maximum)
    if current_min is None or current_max is None or low_value is None or high_value is None:
        return None
    if low_value < 0 or high_value <= low_value:
        raise ValueError(f"Invalid frequency bounds reported for {pci_address}.")
    if not low_value <= current_min < current_max <= high_value:
        raise ValueError(f"Current frequency request is outside the advertised range for {pci_address}.")

    target_min, target_max = _frequency_targets(
        profile=profile,
        low=low_value,
        efficient=efficient_value,
        high=high_value,
        default_minimum=default_min,
        default_maximum=default_max,
    )
    if not low_value <= target_min <= target_max <= high_value:
        raise ValueError(f"Auto-Tune generated an out-of-range frequency request for {pci_address}.")
    if (target_min, target_max) == (current_min, current_max):
        return None

    action: dict[str, Any] = {
        "type": kind,
        "card": card,
        "pci_address": pci_address,
        "path": sysfs_path,
        "limits": {"minimum_mhz": low_value, "maximum_mhz": high_value},
        "previous": {"minimum_mhz": current_min, "maximum_mhz": current_max},
        "target": {"minimum_mhz": target_min, "maximum_mhz": target_max},
    }
    if kind == "xe-frequency":
        if not isinstance(group_id, str) or not XE_GROUP_RE.fullmatch(group_id):
            return None
        tile, gt = group_id.split("/", 1)
        action.update({"tile": tile, "gt": gt, "group_id": group_id})
    return action


def build_plan(
    snapshot: Mapping[str, Any],
    *,
    profile: str = "auto",
    power_source: str = "unknown",
    available_power_profiles: Sequence[str] = (),
    current_power_profile: str | None = None,
    power_manager_conflict: bool = False,
    session_type: str = "unknown",
) -> dict[str, Any]:
    """Build a bounded plan from a fresh Intel kernel snapshot.

    Profiles:
      auto: balanced on AC/unknown, battery on battery power
      balanced: restore kernel defaults / full dynamic range
      performance or gaming: use RPe as the requested floor and RP0 as ceiling
      battery: cap the requested ceiling at RPe, never below RPN
    """
    effective = _effective_profile(profile, power_source)
    actions: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    devices = snapshot.get("devices", []) if isinstance(snapshot, Mapping) else []
    if not isinstance(devices, (list, tuple)):
        devices = []

    intel_devices = [
        item for item in devices
        if isinstance(item, Mapping)
        and str(item.get("vendor_id", INTEL_VENDOR_ID)).lower() == INTEL_VENDOR_ID
        and str(item.get("driver", "")).lower() in {"i915", "xe"}
    ]

    if not intel_devices:
        skipped.append({
            "category": "Intel GPU",
            "reason": "No Intel GPU bound to the supported i915 or Xe DRM driver was detected.",
        })
    else:
        for device in intel_devices:
            driver = str(device.get("driver", "")).lower()
            card = str(device.get("card") or "unknown")
            if driver == "xe":
                groups = device.get("frequency_groups", [])
                usable = False
                if isinstance(groups, (list, tuple)):
                    for group in groups:
                        if not isinstance(group, Mapping):
                            continue
                        if not group.get("write_supported"):
                            continue
                        usable = True
                        category = f"Intel Xe frequency • {card}/{group.get('id', 'GT')}"
                        if effective == "battery" and _integer(group.get("efficient_mhz")) is None:
                            skipped.append({
                                "category": category,
                                "reason": "Battery Saver requires the driver's efficient RPe frequency, which this GT does not expose.",
                            })
                            continue
                        try:
                            action = _make_frequency_action(
                                kind="xe-frequency",
                                device=device,
                                group_id=group.get("id"),
                                path=group.get("path"),
                                current_minimum=group.get("minimum_mhz"),
                                current_maximum=group.get("maximum_mhz"),
                                low=group.get("minimum_cap_mhz"),
                                efficient=group.get("efficient_mhz"),
                                high=group.get("maximum_cap_mhz"),
                                profile=effective,
                            )
                        except ValueError as exc:
                            skipped.append({
                                "category": category,
                                "reason": f"The kernel reported invalid frequency data; this GT was skipped: {exc}",
                            })
                            continue
                        if action is None:
                            skipped.append({
                                "category": f"Intel Xe frequency • {card}/{group.get('id', 'GT')}",
                                "reason": "The GT identity, sysfs path or current values could not be validated, or its target already matches.",
                            })
                        else:
                            actions.append(action)
                if not usable:
                    skipped.append({
                        "category": f"Intel Xe frequency • {card}",
                        "reason": "No writable, documented Xe freq0 interface was exported by the active kernel.",
                    })
            elif driver == "i915":
                frequency = device.get("legacy_frequency")
                if not isinstance(frequency, Mapping) or not frequency.get("write_supported"):
                    skipped.append({
                        "category": f"Intel i915 frequency • {card}",
                        "reason": "This i915 kernel does not expose a writable min/max pair with valid RPn/RP0 bounds.",
                    })
                    continue
                if effective == "battery" and _integer(frequency.get("efficient_mhz")) is None:
                    skipped.append({
                        "category": f"Intel i915 frequency • {card}",
                        "reason": "Battery Saver requires the driver's efficient RPe frequency, which this i915 kernel does not expose.",
                    })
                    continue
                try:
                    action = _make_frequency_action(
                        kind="i915-frequency",
                        device=device,
                        group_id=None,
                        path=frequency.get("path"),
                        current_minimum=frequency.get("minimum_mhz"),
                        current_maximum=frequency.get("maximum_mhz"),
                        low=frequency.get("minimum_cap_mhz"),
                        efficient=frequency.get("efficient_mhz"),
                        high=frequency.get("maximum_cap_mhz"),
                        default_minimum=frequency.get("default_minimum_mhz"),
                        default_maximum=frequency.get("default_maximum_mhz"),
                        profile=effective,
                    )
                except ValueError as exc:
                    skipped.append({
                        "category": f"Intel i915 frequency • {card}",
                        "reason": f"The kernel reported invalid frequency data; this device was skipped: {exc}",
                    })
                    continue
                if action is None:
                    skipped.append({
                        "category": f"Intel i915 frequency • {card}",
                        "reason": "The sysfs identity, path or values could not be validated, or the target already matches.",
                    })
                else:
                    actions.append(action)

    # power-profiles-daemon is system-wide and may conflict with TLP or another
    # policy manager. Never change it without a known previous value to restore.
    desired_power = {
        "battery": "power-saver",
        "balanced": "balanced",
        "performance": "performance",
        "max-performance": "performance",
        "gaming": "performance",
    }[effective]
    available = {str(item).strip().lower() for item in available_power_profiles}
    current = str(current_power_profile).strip().lower() if current_power_profile else None
    if not intel_devices:
        skipped.append({
            "category": "System power profile",
            "reason": "No supported Intel i915/Xe device was detected; the Intel Auto-Tune planner will not change system power policy.",
        })
    elif power_manager_conflict:
        skipped.append({
            "category": "System power profile",
            "reason": "Power-manager conflict: TLP or another power manager is active; FLASH will not compete for system power policy.",
        })
    elif desired_power not in available:
        skipped.append({
            "category": "System power profile",
            "reason": f"The active power-profiles-daemon does not advertise {desired_power!r}.",
        })
    elif current not in POWER_PROFILES:
        skipped.append({
            "category": "System power profile",
            "reason": "The current system power profile could not be read, so a reversible change is not safe.",
        })
    elif current != desired_power:
        actions.append({
            "type": "power-profile",
            "previous": current,
            "target": desired_power,
        })

    preserved = [
        {
            "category": "Display mode / refresh",
            "reason": (
                "Display changes remain a separate EDID/XRandR or compositor operation. "
                "X11 mode changes keep the existing preflight and timed Keep/Revert flow; Wayland is compositor-owned."
            ),
        },
        {
            "category": "Color / ICC",
            "reason": (
                "Existing gamma, CTM, ICC and monitor calibration are preserved. "
                "FLASH will not replace a measured profile with an unmeasured generic correction."
            ),
        },
        {
            "category": "Cooling",
            "reason": (
                "Fan telemetry is inspected, but OEM/embedded-controller fan curves are not changed without "
                "a verified device-specific writable interface."
            ),
        },
        {
            "category": "GPU memory",
            "reason": (
                "Integrated GPU shared memory/stolen-memory allocation is firmware/kernel-managed; telemetry "
                "does not imply a safe runtime allocation control."
            ),
        },
        {
            "category": "HDR / VRR",
            "reason": (
                "HDR and variable refresh remain sink-, link-, driver- and compositor-dependent. "
                "Capability detection is not treated as an enable switch."
            ),
        },
        {
            "category": "Per-game profiles",
            "reason": (
                "Existing Mesa, GameMode, MangoHud and vkBasalt per-game preferences are preserved; "
                "a global change is not forced into applications with different requirements."
            ),
        },
    ]
    return {
        "version": VERSION,
        "profile": str(profile).strip().lower(),
        "effective_profile": effective,
        "power_source": str(power_source).strip().lower(),
        "session_type": str(session_type).strip().lower(),
        "actions": actions,
        "skipped": skipped,
        "preserved": preserved,
    }


def _validate_action(action: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(action, Mapping):
        raise ValueError("Auto-Tune action must be an object.")
    kind = action.get("type")
    clean = dict(action)
    if kind == "power-profile":
        previous = action.get("previous")
        target = action.get("target")
        if previous not in POWER_PROFILES or target not in POWER_PROFILES:
            raise ValueError("Auto-Tune power-profile action contains an invalid profile.")
        return clean
    if kind not in {"xe-frequency", "i915-frequency"}:
        raise ValueError(f"Unsupported Auto-Tune action type: {kind!r}.")
    card = str(action.get("card") or "")
    pci = str(action.get("pci_address") or "").lower()
    path = _safe_sysfs_path(action.get("path"))
    limits = action.get("limits")
    previous = action.get("previous")
    target = action.get("target")
    if not CARD_RE.fullmatch(card) or not PCI_RE.fullmatch(pci) or not path:
        raise ValueError("Auto-Tune action has an invalid device identity or sysfs path.")
    if not isinstance(limits, Mapping) or not isinstance(previous, Mapping) or not isinstance(target, Mapping):
        raise ValueError("Auto-Tune frequency action is missing bounds or values.")
    low = _integer(limits.get("minimum_mhz"))
    high = _integer(limits.get("maximum_mhz"))
    old_min, old_max = _integer(previous.get("minimum_mhz")), _integer(previous.get("maximum_mhz"))
    new_min, new_max = _integer(target.get("minimum_mhz")), _integer(target.get("maximum_mhz"))
    if low is None or high is None or high <= low:
        raise ValueError("Auto-Tune frequency bounds are invalid.")
    for minimum, maximum in ((old_min, old_max), (new_min, new_max)):
        if minimum is None or maximum is None or not low <= minimum <= maximum <= high:
            raise ValueError("Auto-Tune frequency request is outside the validated kernel range.")
    if kind == "xe-frequency":
        tile, gt = str(action.get("tile") or ""), str(action.get("gt") or "")
        if not re.fullmatch(r"tile[0-9]{1,2}", tile) or not re.fullmatch(r"gt[0-9]{1,2}", gt):
            raise ValueError("Auto-Tune Xe tile/GT identity is invalid.")
    return clean


def inverse_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Create a rollback plan, reversing action order and exchanging old/new values."""
    actions = plan.get("actions", [])
    if not isinstance(actions, (list, tuple)):
        raise ValueError("Auto-Tune plan actions must be a list.")
    inverses: list[dict[str, Any]] = []
    for raw in reversed(actions):
        action = _validate_action(raw)
        inverse = dict(action)
        inverse["previous"], inverse["target"] = action["target"], action["previous"]
        inverses.append(inverse)
    result = dict(plan)
    result["profile"] = "restore"
    result["effective_profile"] = "restore"
    result["actions"] = inverses
    return result


def execute_plan(
    plan: Mapping[str, Any],
    *,
    apply_action: Callable[[Mapping[str, Any]], None],
    rollback_action: Callable[[Mapping[str, Any]], None],
) -> dict[str, Any]:
    """Apply actions in order and roll back every attempted action on failure.

    The currently failing action is included in rollback because an external
    helper may have changed hardware before a later verification step failed.
    """
    actions = plan.get("actions", [])
    if not isinstance(actions, (list, tuple)):
        raise ValueError("Auto-Tune plan actions must be a list.")
    validated = [_validate_action(item) for item in actions]
    attempted: list[dict[str, Any]] = []
    try:
        for action in validated:
            attempted.append(action)
            apply_action(action)
    except Exception as exc:
        rollback_errors: list[str] = []
        for action in reversed(attempted):
            try:
                rollback_action(action)
            except Exception as rollback_exc:
                rollback_errors.append(str(rollback_exc))
        message = f"Auto-Tune failed: {exc}"
        if rollback_errors:
            message += " Rollback also reported: " + "; ".join(rollback_errors)
        raise AutoTuneExecutionError(message, rollback_errors=rollback_errors) from exc
    return {"applied": attempted, "count": len(attempted)}


def _validate_undo_payload(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("version") != VERSION:
        raise ValueError("Unsupported or malformed Auto-Tune undo state.")
    actions = payload.get("actions")
    if not isinstance(actions, list) or not 1 <= len(actions) <= 64:
        raise ValueError("Auto-Tune undo state contains an invalid action list.")
    validated = [_validate_action(item) for item in actions]
    return {
        "version": VERSION,
        "profile": str(payload.get("profile") or "unknown"),
        "effective_profile": str(payload.get("effective_profile") or "unknown"),
        "actions": validated,
    }


def write_undo_state(path: str | Path, plan: Mapping[str, Any]) -> None:
    """Atomically save validated old/new values in a user-private 0600 file."""
    destination = Path(path)
    actions = plan.get("actions", [])
    if not isinstance(actions, (list, tuple)) or not actions:
        raise ValueError("There are no Auto-Tune changes to save.")
    payload = _validate_undo_payload({
        "version": VERSION,
        "profile": plan.get("profile", "unknown"),
        "effective_profile": plan.get("effective_profile", "unknown"),
        "actions": list(actions),
    })
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise OSError("Refusing to overwrite an Auto-Tune undo-state symlink.")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".auto-tune-undo.", dir=str(destination.parent)
    )
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
        os.replace(temporary_name, destination)
        os.chmod(destination, 0o600)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def read_undo_state(path: str | Path) -> dict[str, Any]:
    """Read an owner-only regular undo file; reject links and permissive modes."""
    source = Path(path)
    try:
        metadata = source.lstat()
    except OSError:
        raise
    if not stat.S_ISREG(metadata.st_mode) or source.is_symlink():
        raise ValueError("Auto-Tune undo state must be a regular file, not a symlink.")
    if metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) & 0o077:
        raise ValueError("Auto-Tune undo state has unsafe ownership or permissions.")
    with source.open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    return _validate_undo_payload(payload)


def remove_undo_state(path: str | Path) -> None:
    """Remove only a user-owned regular undo-state file."""
    source = Path(path)
    try:
        metadata = source.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISREG(metadata.st_mode) or source.is_symlink():
        raise ValueError("Refusing to remove an unsafe Auto-Tune undo-state path.")
    if metadata.st_uid != os.geteuid():
        raise ValueError("Refusing to remove an Auto-Tune undo state owned by another user.")
    source.unlink()
