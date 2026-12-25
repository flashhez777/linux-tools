#!/usr/bin/env python3
# FLASH_GFN_CONTROLLER_BRIDGE_V1
"""Low-latency Linux evdev -> canonical Xbox-compatible uinput gamepad bridge.

The mapping follows the Linux gamepad specification and normalizes every
absolute axis from the physical device's AbsInfo range. It deliberately does
not synthesize keyboard or mouse events.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import signal
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LOG = logging.getLogger("flash-gfn-gamepad-bridge")

EV_SYN = 0
EV_KEY = 1
EV_ABS = 3
SYN_REPORT = 0
SYN_DROPPED = 3

ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ = 0, 1, 2, 3, 4, 5
ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL, ABS_GAS, ABS_BRAKE = 6, 7, 8, 9, 10
ABS_HAT0X, ABS_HAT0Y = 16, 17
ABS_HAT1X, ABS_HAT1Y = 18, 19

BTN_JOYSTICK_START = 0x120
BTN_GAMEPAD_START = 0x130
BTN_THUMBR = 0x13E
BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT = 0x220, 0x221, 0x222, 0x223
BTN_TRIGGER_HAPPY1, BTN_TRIGGER_HAPPY40 = 0x2C0, 0x2E7

BTN_SOUTH, BTN_EAST, BTN_C, BTN_NORTH, BTN_WEST = 0x130, 0x131, 0x132, 0x133, 0x134
BTN_Z, BTN_TL, BTN_TR, BTN_TL2, BTN_TR2 = 0x135, 0x136, 0x137, 0x138, 0x139
BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR = 0x13A, 0x13B, 0x13C, 0x13D, 0x13E

BRIDGE_NAME_PREFIX = "FLASH GeForce NOW Gamepad Bridge"
BRIDGE_PHYS_PREFIX = "flash-gfn-gamepad-bridge"
XBOX_COMPAT_VENDOR = 0x045E
XBOX_COMPAT_PRODUCT = 0x028E
STEAM_INPUT_VENDOR = 0x28DE
STEAM_INPUT_PRODUCT = 0x11FF
PROFILE_CONFIG_PATH = Path("/etc/flash-geforce-now-controller-bridge/profiles.json")
PROFILE_CONFIG_VERSION = 1
XBOX_360_PRODUCTS = {0x028E, 0x0719, 0x02A1}
PLAYSTATION_PRODUCTS = {
    0x05C4: "dualshock4",
    0x09CC: "dualshock4",
    0x0CE6: "dualsense",
    0x0DF2: "dualsense-edge",
}

# Canonical Linux gamepad positions. ABS_Y/ABS_RY keep Linux/browser polarity:
# negative is up and positive is down, as specified by the Linux Gamepad spec.
STANDARD_BUTTONS = (
    BTN_SOUTH, BTN_EAST, BTN_WEST, BTN_NORTH,
    BTN_TL, BTN_TR, BTN_TL2, BTN_TR2,
    BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR,
    BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT,
)
STANDARD_AXES = (ABS_X, ABS_Y, ABS_RX, ABS_RY, ABS_Z, ABS_RZ, ABS_HAT0X, ABS_HAT0Y)
CENTERED_PAIR_CANDIDATES = ((ABS_Z, ABS_RZ),)


def _device_capabilities(device: Any) -> dict[int, list[int]]:
    try:
        raw = device.capabilities(absinfo=False)
    except TypeError:
        raw = device.capabilities()
    result: dict[int, list[int]] = {}
    for event_type, codes in raw.items():
        normalized: list[int] = []
        for item in codes:
            if isinstance(item, (tuple, list)) and item:
                normalized.append(int(item[0]))
            else:
                normalized.append(int(item))
        result[int(event_type)] = normalized
    return result


def _read_absinfo(device: Any, code: int) -> tuple[int, int, int, int, int, int]:
    """Return value, min, max, fuzz, flat, resolution; safe for old drivers."""
    info = None
    getter = getattr(device, "absinfo", None)
    if callable(getter):
        try:
            info = getter(code)
        except (OSError, KeyError, TypeError, ValueError):
            info = None
    if info is None:
        try:
            raw = device.capabilities(absinfo=True)
            entries = raw.get(EV_ABS, [])
            for item in entries:
                if isinstance(item, (tuple, list)) and len(item) >= 2 and int(item[0]) == code:
                    info = item[1]
                    break
        except (OSError, TypeError, ValueError):
            info = None

    def field(name: str, index: int, default: int) -> int:
        if info is None:
            return default
        value = getattr(info, name, None)
        if value is None:
            try:
                value = info[index]
            except (IndexError, KeyError, TypeError):
                value = default
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    minimum = field("min", 1, -32768)
    maximum = field("max", 2, 32767)
    if maximum <= minimum:
        minimum, maximum = -32768, 32767
    return (
        field("value", 0, (minimum + maximum) // 2),
        minimum,
        maximum,
        field("fuzz", 3, 0),
        field("flat", 4, 0),
        field("resolution", 5, 0),
    )


@dataclass(frozen=True)
class ControllerProfile:
    """Canonical output profile selected for one physical controller family."""

    family: str
    label: str
    button_map: dict[int, int] = field(default_factory=dict)
    deadzone: float = 0.04


def _device_identity(device: Any) -> tuple[int, int, int, str, str, str]:
    info = getattr(device, "info", None)
    bustype = int(getattr(info, "bustype", 0) or 0)
    vendor = int(getattr(info, "vendor", 0) or 0)
    product = int(getattr(info, "product", 0) or 0)
    version = int(getattr(info, "version", 0) or 0)
    name = re.sub(r"\\s+", " ", str(getattr(device, "name", "") or "").strip().lower())
    uniq = str(getattr(device, "uniq", "") or "").strip().lower()
    phys = str(getattr(device, "phys", "") or "").strip().lower()
    # Split evdev nodes for one HID device may advertise /input0, /input1,
    # etc. Remove that collection suffix so one physical pad keeps one profile.
    phys = re.sub(r"/input\\d+(?:/event\\d+)?$", "", phys)
    return bustype, vendor, product, version, name, uniq or phys


def controller_fingerprint(device: Any) -> str:
    """Return a stable, non-reversible per-controller ID for profile storage."""
    bustype, vendor, product, version, name, unique = _device_identity(device)
    if not unique:
        unique = str(getattr(device, "path", "") or "")
    material = f"{bustype:04x}:{vendor:04x}:{product:04x}:{version:04x}:{name}:{unique}"
    return hashlib.sha256(material.encode("utf-8", "replace")).hexdigest()[:16]


def _kernel_driver_name(device: Any) -> str:
    supplied = str(getattr(device, "driver_name", "") or "").strip()
    if supplied:
        return supplied.lower()
    event_name = Path(str(getattr(device, "path", "") or "")).name
    if not re.fullmatch(r"event\\d+", event_name):
        return ""
    sysfs_node = Path("/sys/class/input") / event_name / "device"
    try:
        resolved = sysfs_node.resolve(strict=True)
    except OSError:
        return ""
    for node in (resolved, *resolved.parents):
        driver = node / "driver"
        try:
            if driver.is_symlink():
                return driver.resolve(strict=True).name.lower()
        except OSError:
            continue
    return ""


def detect_controller_profile(device: Any, driver_name: str | None = None) -> ControllerProfile:
    """Detect Xbox xpad aliases versus Sony's Linux gamepad-spec button layout."""
    info = getattr(device, "info", None)
    vendor = int(getattr(info, "vendor", 0) or 0)
    product = int(getattr(info, "product", 0) or 0)
    name = str(getattr(device, "name", "") or "")
    lowered = name.lower()
    driver = (driver_name or _kernel_driver_name(device)).lower()

    if vendor == 0x054C and product in PLAYSTATION_PRODUCTS:
        family = PLAYSTATION_PRODUCTS[product]
        label = {
            "dualshock4": "Sony DualShock 4",
            "dualsense": "Sony DualSense",
            "dualsense-edge": "Sony DualSense Edge",
        }[family]
        return ControllerProfile(family, label, {}, 0.025)

    if "playstation" in lowered or "dualshock" in lowered or "dualsense" in lowered:
        family = "dualsense" if "dualsense" in lowered else "dualshock4"
        return ControllerProfile(family, "PlayStation-compatible controller", {}, 0.03)

    # Linux xpad uses legacy BTN_X/BTN_Y aliases. In input-event-codes.h these
    # are BTN_NORTH/BTN_WEST respectively; Xbox's physical X/Y positions are
    # left/top, while the browser's standard Gamepad layout is west/north.
    is_xpad = driver == "xpad" or (
        vendor == 0x045E and product in XBOX_360_PRODUCTS
    )
    if is_xpad or ("xbox" in lowered and ("360" in lowered or "wireless" in lowered)):
        return ControllerProfile(
            "xbox360",
            "Xbox 360 / xpad",
            {BTN_NORTH: BTN_WEST, BTN_WEST: BTN_NORTH},
            0.03,
        )

    if "xbox" in lowered:
        return ControllerProfile(
            "xbox-compatible",
            "Xbox-compatible controller",
            {},
            0.035,
        )
    return ControllerProfile("generic", "Generic Linux gamepad", {}, 0.04)


def _validate_profile_config(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or raw.get("version") != PROFILE_CONFIG_VERSION:
        raise ValueError(f"Controller profile config must be a JSON object with version {PROFILE_CONFIG_VERSION}.")
    controllers = raw.get("controllers", {})
    if not isinstance(controllers, dict):
        raise ValueError("Controller profile config 'controllers' must be an object.")
    valid_axis_codes = set(STANDARD_AXES) | {ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL, ABS_GAS, ABS_BRAKE, ABS_HAT1X, ABS_HAT1Y}
    valid_button_targets = set(STANDARD_BUTTONS) | set(range(BTN_TRIGGER_HAPPY1, BTN_TRIGGER_HAPPY40 + 1))
    normalized: dict[str, Any] = {"version": PROFILE_CONFIG_VERSION, "controllers": {}}
    for fingerprint, entry in controllers.items():
        if not re.fullmatch(r"[a-f0-9]{16}", str(fingerprint)):
            raise ValueError(f"Invalid controller profile identity: {fingerprint!r}.")
        if not isinstance(entry, dict):
            raise ValueError(f"Profile {fingerprint} must be a JSON object.")
        unknown = set(entry) - {"button_map", "axis_map", "deadzone", "invert_axes"}
        if unknown:
            raise ValueError(f"Profile {fingerprint} contains unsupported fields: {', '.join(sorted(unknown))}.")
        clean: dict[str, Any] = {}
        button_map = entry.get("button_map", {})
        if not isinstance(button_map, dict):
            raise ValueError(f"Profile {fingerprint} button_map must be an object.")
        clean_buttons: dict[str, int] = {}
        for source, target in button_map.items():
            source_code, target_code = int(source), int(target)
            if not _is_gamepad_button(source_code) or target_code not in valid_button_targets:
                raise ValueError(f"Profile {fingerprint} has an invalid button mapping {source!r}->{target!r}.")
            clean_buttons[str(source_code)] = target_code
        clean["button_map"] = clean_buttons

        axis_map = entry.get("axis_map", {})
        if not isinstance(axis_map, dict):
            raise ValueError(f"Profile {fingerprint} axis_map must be an object.")
        clean_axes: dict[str, int] = {}
        for source, target in axis_map.items():
            source_code, target_code = int(source), int(target)
            if source_code not in valid_axis_codes or target_code not in STANDARD_AXES:
                raise ValueError(f"Profile {fingerprint} has an invalid axis mapping {source!r}->{target!r}.")
            clean_axes[str(source_code)] = target_code
        clean["axis_map"] = clean_axes

        deadzone = float(entry.get("deadzone", 0.04))
        if not 0.0 <= deadzone <= 0.25:
            raise ValueError(f"Profile {fingerprint} deadzone must be between 0 and 0.25.")
        clean["deadzone"] = deadzone

        invert_axes = entry.get("invert_axes", [])
        if not isinstance(invert_axes, list):
            raise ValueError(f"Profile {fingerprint} invert_axes must be an array.")
        clean_invert = sorted({int(code) for code in invert_axes})
        if any(code not in valid_axis_codes for code in clean_invert):
            raise ValueError(f"Profile {fingerprint} invert_axes contains an invalid evdev axis.")
        clean["invert_axes"] = clean_invert
        normalized["controllers"][str(fingerprint)] = clean
    return normalized


def load_profile_config(path: str | Path = PROFILE_CONFIG_PATH) -> dict[str, Any]:
    """Load and validate root-managed per-controller overrides; missing means defaults."""
    config_path = Path(path)
    if config_path.is_symlink():
        raise ValueError(f"Refusing a symbolic-link controller profile config: {config_path}")
    if not config_path.exists():
        return {"version": PROFILE_CONFIG_VERSION, "controllers": {}}
    if not config_path.is_file():
        raise ValueError(f"Controller profile config is not a regular file: {config_path}")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read controller profile config {config_path}: {exc}") from exc
    return _validate_profile_config(raw)


def _is_gamepad_button(code: int) -> bool:
    return (
        BTN_JOYSTICK_START <= code <= BTN_THUMBR
        or BTN_DPAD_UP <= code <= BTN_DPAD_RIGHT
        or BTN_TRIGGER_HAPPY1 <= code <= BTN_TRIGGER_HAPPY40
        or 0x100 <= code <= 0x10F  # legacy BTN_0..BTN_9 joystick buttons
    )


def is_gamepad_device(device: Any) -> bool:
    """Recognize spec-compliant and common legacy controller event nodes."""
    try:
        capabilities = _device_capabilities(device)
    except (OSError, ValueError, TypeError):
        return False
    keys = set(capabilities.get(EV_KEY, []))
    axes = set(capabilities.get(EV_ABS, []))
    gamepad_keys = {code for code in keys if _is_gamepad_button(code)}
    known_name = bool(re.search(
        r"gamepad|joystick|controller|xbox|dual.?sense|dual.?shock|playstation|"
        r"nintendo|switch|8bitdo|steam deck|steam controller",
        str(getattr(device, "name", "") or ""),
        re.IGNORECASE,
    ))
    excluded_name = bool(re.search(
        r"keyboard|mouse|touchpad|trackpad|touch screen|motion sensor|accelerometer|gyroscope|gyro",
        str(getattr(device, "name", "") or ""),
        re.I,
    ))
    if excluded_name:
        return False

    has_stick_or_hat_pair = any(
        first in axes and second in axes
        for first, second in ((ABS_X, ABS_Y), (ABS_RX, ABS_RY), (ABS_Z, ABS_RZ), (ABS_HAT0X, ABS_HAT0Y))
    )
    has_buttons = len(gamepad_keys) >= 2
    # Some HID controllers expose split event nodes. A controller-named node
    # with either its button collection or its axis collection is still useful.
    return (has_buttons and (has_stick_or_hat_pair or bool(axes))) or (
        known_name and (bool(gamepad_keys) or bool(axes))
    )


def is_steam_input_device(device: Any) -> bool:
    """Identify Valve's Steam Input virtual Xbox pad (USB VID:PID 28de:11ff)."""
    info = getattr(device, "info", None)
    vendor = int(getattr(info, "vendor", 0) or 0)
    product = int(getattr(info, "product", 0) or 0)
    if vendor == STEAM_INPUT_VENDOR and product == STEAM_INPUT_PRODUCT:
        return True
    # Some injected/test devices do not expose input_id, so require both the
    # explicit virtual-device name and the Valve vendor/product text.
    name = str(getattr(device, "name", "") or "").lower()
    return (
        "steam input virtual" in name
        and "28de" in name
        and "11ff" in name
    )


def select_bridge_groups(
    groups: dict[str, list[str]],
    *,
    steam_input_present: bool,
) -> dict[str, list[str]]:
    """Do not grab/re-wrap physical pads while Steam supplies its virtual gamepad.

    Steam's 28de:11ff virtual pad is already the canonical remapped controller
    delivered to the active Steam-launched browser. Re-bridging the source device
    would compete with Steam Input and create duplicate/incorrect browser pads.
    """
    if steam_input_present:
        return {}
    return dict(groups)


def is_bridge_device(device: Any) -> bool:
    """Prevent re-opening the bridge's own virtual gamepads."""
    name = str(getattr(device, "name", "") or "")
    phys = str(getattr(device, "phys", "") or "")
    return name.startswith(BRIDGE_NAME_PREFIX) or phys.startswith(BRIDGE_PHYS_PREFIX)


def bridge_device_name(source_name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9 ._()+-]", "", source_name).strip()
    # Chrome's Linux gamepad mapper recognizes the Microsoft 045e:028e identity.
    # The source name is retained for diagnostics, while the virtual identity and
    # canonical controls remain the same for Xbox, DS4 and DualSense devices.
    return f"{BRIDGE_NAME_PREFIX} - Xbox 360 Compatible - {clean[:20] or 'Controller'}"


def normalize_stick_axis(value: int, minimum: int, maximum: int) -> int:
    """Scale asymmetric physical ranges to signed XInput-style 16-bit values."""
    if maximum <= minimum:
        return 0
    # evdev values are integers. For an even number of discrete positions
    # (for example 0..1023), use the upper integer midpoint (512) so the
    # controller's reported neutral sample is exactly zero rather than +32.
    center = (minimum + maximum + 1) // 2
    if value >= center:
        scaled = (value - center) / max(1.0, maximum - center) * 32767.0
    else:
        scaled = (value - center) / max(1.0, center - minimum) * 32768.0
    return max(-32768, min(32767, int(round(scaled))))


def apply_stick_deadzone(value: int, deadzone: float) -> int:
    """Apply a symmetric per-axis deadzone while preserving the full outer range."""
    deadzone = max(0.0, min(0.25, float(deadzone)))
    if deadzone <= 0.0 or value == 0:
        return max(-32768, min(32767, int(value)))
    negative = value < 0
    magnitude = abs(int(value)) / (32768.0 if negative else 32767.0)
    if magnitude <= deadzone:
        return 0
    adjusted = (magnitude - deadzone) / (1.0 - deadzone)
    limit = 32768 if negative else 32767
    result = int(round(adjusted * limit))
    return -result if negative else result


def normalize_trigger(value: int, minimum: int, maximum: int) -> int:
    """Scale an analog trigger's physical range to the XInput 0..255 domain."""
    if maximum <= minimum:
        return 0
    scaled = (value - minimum) * 255.0 / (maximum - minimum)
    return max(0, min(255, int(round(scaled))))


def normalize_hat(value: int, minimum: int, maximum: int) -> int:
    """Normalize a D-pad hat to the canonical -1/0/+1 range."""
    if maximum <= minimum:
        return 0
    scaled = normalize_stick_axis(value, minimum, maximum)
    if scaled < -8192:
        return -1
    if scaled > 8191:
        return 1
    return 0


def _looks_centered(info: tuple[int, int, int, int, int, int]) -> bool:
    """Classify a potential legacy stick from metadata, never its live position.

    Signed ranges are the strongest signal. Some unsigned legacy sticks expose
    a non-zero flat/deadzone; a resting trigger is normally unipolar with flat=0.
    """
    _value, minimum, maximum, _fuzz, flat, _resolution = info
    if maximum <= minimum:
        return False
    if minimum < 0 < maximum:
        return True
    span = maximum - minimum
    return minimum >= 0 and flat > 0 and flat < span // 4


class ControllerMapping:
    """Translate a physical evdev layout into one canonical Xbox 360 Gamepad API device."""

    def __init__(
        self,
        device: Any,
        profile: ControllerProfile | None = None,
        profile_config: dict[str, Any] | str | Path | None = None,
    ):
        self.capabilities = _device_capabilities(device)
        self.source_axes = set(self.capabilities.get(EV_ABS, []))
        self.source_keys = set(self.capabilities.get(EV_KEY, []))
        self.profile_id = controller_fingerprint(device)
        self.profile = profile or detect_controller_profile(device)
        if profile_config is None:
            loaded_config = load_profile_config()
        elif isinstance(profile_config, (str, Path)):
            loaded_config = load_profile_config(profile_config)
        else:
            loaded_config = _validate_profile_config(profile_config)
        self.profile_overrides = loaded_config["controllers"].get(
            self.profile_id,
            {"button_map": {}, "axis_map": {}, "deadzone": self.profile.deadzone, "invert_axes": []},
        )
        self.deadzone = float(self.profile_overrides.get("deadzone", self.profile.deadzone))
        self.invert_axes = set(self.profile_overrides.get("invert_axes", []))
        self.axis_map: dict[int, tuple[int, str, int, int, float, bool]] = {}
        self.button_map: dict[int, int] = {}
        self.extra_buttons: set[int] = set()
        self.absinfo: dict[int, tuple[int, int, int, int, int, int]] = {
            code: _read_absinfo(device, code) for code in self.source_axes
        }
        self._build_axes()
        self._apply_custom_axis_map()
        self._build_buttons()

    def _map_axis(self, source: int, target: int, kind: str) -> None:
        info = self.absinfo[source]
        self.axis_map[source] = (
            target,
            kind,
            info[1],
            info[2],
            self.deadzone if kind == "stick" else 0.0,
            source in self.invert_axes,
        )

    def _build_axes(self) -> None:
        if ABS_X in self.source_axes and ABS_Y in self.source_axes:
            self._map_axis(ABS_X, ABS_X, "stick")
            self._map_axis(ABS_Y, ABS_Y, "stick")

        if (
            ABS_Z in self.source_axes
            and ABS_RZ in self.source_axes
            and _looks_centered(self.absinfo[ABS_Z])
            and _looks_centered(self.absinfo[ABS_RZ])
        ):
            self._map_axis(ABS_Z, ABS_RX, "stick")
            self._map_axis(ABS_RZ, ABS_RY, "stick")

        if ABS_RX in self.source_axes and ABS_RY in self.source_axes:
            self._map_axis(ABS_RX, ABS_RX, "stick")
            self._map_axis(ABS_RY, ABS_RY, "stick")

        if ABS_Z in self.source_axes and ABS_Z not in self.axis_map:
            self._map_axis(ABS_Z, ABS_Z, "trigger")
        elif ABS_BRAKE in self.source_axes:
            self._map_axis(ABS_BRAKE, ABS_Z, "trigger")
        elif ABS_HAT1Y in self.source_axes:
            self._map_axis(ABS_HAT1Y, ABS_Z, "trigger")
        if ABS_RZ in self.source_axes and ABS_RZ not in self.axis_map:
            self._map_axis(ABS_RZ, ABS_RZ, "trigger")
        elif ABS_GAS in self.source_axes:
            self._map_axis(ABS_GAS, ABS_RZ, "trigger")
        elif ABS_HAT1X in self.source_axes:
            self._map_axis(ABS_HAT1X, ABS_RZ, "trigger")

        for code in (ABS_HAT0X, ABS_HAT0Y):
            if code in self.source_axes:
                self._map_axis(code, code, "hat")

    def _apply_custom_axis_map(self) -> None:
        for source_text, target in self.profile_overrides.get("axis_map", {}).items():
            source = int(source_text)
            if source not in self.source_axes:
                continue
            if target in (ABS_X, ABS_Y, ABS_RX, ABS_RY):
                kind = "stick"
            elif target in (ABS_Z, ABS_RZ):
                kind = "trigger"
            else:
                kind = "hat"
            self._map_axis(source, int(target), kind)

    def _build_buttons(self) -> None:
        custom = self.profile_overrides.get("button_map", {})
        for code in self.source_keys:
            if not _is_gamepad_button(code):
                continue
            if BTN_JOYSTICK_START <= code < BTN_GAMEPAD_START:
                target = BTN_TRIGGER_HAPPY1 + (code - BTN_JOYSTICK_START)
            elif 0x100 <= code <= 0x10F:
                target = BTN_TRIGGER_HAPPY1 + (code - 0x100)
            else:
                target = self.profile.button_map.get(code, code)
            target = int(custom.get(str(code), target))
            self.button_map[code] = target
            self.extra_buttons.add(target)

    def output_capabilities(self, absinfo_class: Any) -> dict[int, list[Any]]:
        keys = sorted(set(STANDARD_BUTTONS) | self.extra_buttons)
        axes: list[Any] = []
        for code in STANDARD_AXES:
            if code in (ABS_X, ABS_Y, ABS_RX, ABS_RY):
                minimum, maximum = -32768, 32767
            elif code in (ABS_Z, ABS_RZ):
                minimum, maximum = 0, 255
            else:
                minimum, maximum = -1, 1
            axes.append((code, absinfo_class(0, minimum, maximum, 0, 0, 0)))
        return {EV_KEY: keys, EV_ABS: axes}

    def map_event(self, event_type: int, code: int, value: int) -> tuple[int, int, int] | None:
        if event_type == EV_KEY:
            target = self.button_map.get(code)
            return (EV_KEY, target, value) if target is not None else None
        if event_type != EV_ABS:
            return None
        target_info = self.axis_map.get(code)
        if target_info is None:
            return None
        target, kind, minimum, maximum, deadzone, invert = target_info
        if kind == "stick":
            mapped = apply_stick_deadzone(normalize_stick_axis(value, minimum, maximum), deadzone)
        elif kind == "trigger":
            mapped = normalize_trigger(value, minimum, maximum)
        else:
            mapped = normalize_hat(value, minimum, maximum)
        if invert:
            mapped = -mapped
        return EV_ABS, target, mapped

    def summary(self) -> str:
        mapped_axes = ", ".join(
            f"{source}->{target}:{kind}"
            for source, (target, kind, _minimum, _maximum, _deadzone, _invert) in sorted(self.axis_map.items())
        ) or "none"
        mapped_buttons = ", ".join(
            f"{source}->{target}" for source, target in sorted(self.button_map.items())
            if source != target
        )
        suffix = f", remapped buttons [{mapped_buttons}]" if mapped_buttons else ""
        return (
            f"profile {self.profile.label} ({self.profile.family}), id {self.profile_id}, "
            f"axes [{mapped_axes}], buttons [{len(self.button_map)} mapped], "
            f"stick deadzone {self.deadzone:.3f}{suffix}"
        )


class CompositeInputDevice:
    """Combine the capabilities of event nodes belonging to one physical HID pad."""

    def __init__(self, devices: list[Any]):
        if not devices:
            raise ValueError("A composite gamepad requires at least one source event node.")
        self.devices = devices
        self.name = str(getattr(devices[0], "name", "") or "FLASH composite gamepad")
        self.phys = str(getattr(devices[0], "phys", "") or "")
        self.info = getattr(devices[0], "info", None)
        self.path = str(getattr(devices[0], "path", "") or "")
        self.uniq = next(
            (str(getattr(device, "uniq", "") or "") for device in devices
             if str(getattr(device, "uniq", "") or "").strip()),
            "",
        )
        self.driver_name = next(
            (_kernel_driver_name(device) for device in devices if _kernel_driver_name(device)),
            "",
        )

    def capabilities(self, absinfo: bool = False) -> dict[int, list[Any]]:
        keys: set[int] = set()
        axes: set[int] = set()
        for device in self.devices:
            capabilities = _device_capabilities(device)
            keys.update(capabilities.get(EV_KEY, []))
            axes.update(capabilities.get(EV_ABS, []))
        if not absinfo:
            return {EV_KEY: sorted(keys), EV_ABS: sorted(axes)}
        return {
            EV_KEY: sorted(keys),
            EV_ABS: [(code, self.absinfo(code)) for code in sorted(axes)],
        }

    def absinfo(self, code: int) -> Any:
        for device in self.devices:
            if code not in _device_capabilities(device).get(EV_ABS, []):
                continue
            getter = getattr(device, "absinfo", None)
            if callable(getter):
                return getter(code)
        raise OSError(f"No source event node exposes ABS code {code}.")


def controller_group_key(device: Any, path: str) -> str:
    """Use physical HID path identity to group split event nodes, never names alone."""
    phys = str(getattr(device, "phys", "") or "").strip()
    if not phys:
        return f"path:{path}"
    normalized_phys = re.sub(r"/input\d+(?:/event\d+)?$", "", phys)
    if not normalized_phys:
        return f"path:{path}"
    info = getattr(device, "info", None)
    bustype = int(getattr(info, "bustype", 0) or 0)
    vendor = int(getattr(info, "vendor", 0) or 0)
    product = int(getattr(info, "product", 0) or 0)
    return f"hid:{bustype:04x}:{vendor:04x}:{product:04x}:{normalized_phys}"


def forward_event(virtual: Any, event: Any, mapping: ControllerMapping | None = None) -> bool:
    """Forward one event; emit a virtual SYN_REPORT for each physical frame."""
    if isinstance(event, tuple):
        event_type, code, value = event
    else:
        event_type, code, value = event.type, event.code, event.value
    if event_type == EV_SYN and code == SYN_REPORT:
        virtual.syn()
        return True
    if mapping is None:
        if event_type in (EV_KEY, EV_ABS):
            virtual.write(event_type, code, value)
            return True
        return False
    mapped = mapping.map_event(int(event_type), int(code), int(value))
    if mapped is None:
        return False
    virtual.write(*mapped)
    return True


class DeviceEventForwarder:
    """Track one evdev node, prime its state, and recover after SYN_DROPPED."""

    def __init__(self, source: Any, virtual: Any, mapping: ControllerMapping):
        self.source = source
        self.virtual = virtual
        self.mapping = mapping
        self.source_capabilities = _device_capabilities(source)
        self.source_axes = set(self.source_capabilities.get(EV_ABS, []))
        self.pressed_keys: set[int] = set()
        self.axis_values: dict[int, int] = {}
        self.dropping = False

    def _active_keys(self) -> set[int]:
        getter = getattr(self.source, "active_keys", None)
        if not callable(getter):
            return set()
        try:
            return {int(code) for code in getter() if int(code) in self.mapping.button_map}
        except (OSError, TypeError, ValueError):
            return set()

    def _current_axis_value(self, code: int) -> int:
        return _read_absinfo(self.source, code)[0]

    def _send_axis_snapshot(self) -> None:
        for code in sorted(self.source_axes):
            mapped = self.mapping.map_event(EV_ABS, code, self._current_axis_value(code))
            if mapped is not None:
                self.virtual.write(*mapped)
                self.axis_values[code] = self._current_axis_value(code)

    def prime(self) -> None:
        """Publish already-held keys and current axis positions after virtual creation."""
        self.pressed_keys = self._active_keys()
        for code in sorted(self.pressed_keys):
            mapped = self.mapping.map_event(EV_KEY, code, 1)
            if mapped is not None:
                self.virtual.write(*mapped)
        self._send_axis_snapshot()
        self.virtual.syn()

    def _resynchronize(self) -> None:
        """Reconcile the virtual device with the kernel's current post-overflow state."""
        current_keys = self._active_keys()
        for code in sorted(self.pressed_keys | current_keys):
            mapped = self.mapping.map_event(EV_KEY, code, int(code in current_keys))
            if mapped is not None:
                self.virtual.write(*mapped)
        self.pressed_keys = current_keys
        self._send_axis_snapshot()
        self.virtual.syn()

    def process(self, event: Any) -> bool:
        if isinstance(event, tuple):
            event_type, code, value = event
        else:
            event_type, code, value = event.type, event.code, event.value
        event_type, code, value = int(event_type), int(code), int(value)

        if event_type == EV_SYN and code == SYN_DROPPED:
            self.dropping = True
            return True

        if self.dropping:
            if event_type == EV_SYN and code == SYN_REPORT:
                self._resynchronize()
                self.dropping = False
            # All events between SYN_DROPPED and its following SYN_REPORT are stale.
            return True

        if event_type == EV_SYN and code == SYN_REPORT:
            self.virtual.syn()
            return True
        if event_type == EV_KEY:
            mapped = self.mapping.map_event(event_type, code, value)
            if mapped is None:
                return False
            self.virtual.write(*mapped)
            if value:
                self.pressed_keys.add(code)
            else:
                self.pressed_keys.discard(code)
            return True
        if event_type == EV_ABS:
            mapped = self.mapping.map_event(event_type, code, value)
            if mapped is None:
                return False
            self.virtual.write(*mapped)
            self.axis_values[code] = value
            return True
        return False


def list_gamepads(config_path: str | Path = PROFILE_CONFIG_PATH) -> list[dict[str, Any]]:
    """Read-only inventory grouped by physical controller with resolved profile IDs."""
    try:
        from evdev import InputDevice, list_devices as evdev_list_devices
    except ImportError as exc:
        raise RuntimeError("python3-evdev is not installed. Install it with: sudo apt install python3-evdev") from exc

    profile_config = load_profile_config(config_path)
    grouped: dict[str, list[Any]] = {}
    open_devices: list[Any] = []
    try:
        for path in evdev_list_devices():
            try:
                device = InputDevice(path)
                if is_steam_input_device(device):
                    open_devices.append(device)
                    info = getattr(device, "info", None)
                    found.append({
                        "path": str(path),
                        "name": str(device.name),
                        "vendor": f"{int(getattr(info, 'vendor', 0) or 0):04x}",
                        "product": f"{int(getattr(info, 'product', 0) or 0):04x}",
                        "profile": "steam-input",
                        "profile_id": controller_fingerprint(device),
                        "mapping": "Valve Steam Input virtual Xbox gamepad; passed through without re-bridging",
                    })
                elif is_gamepad_device(device) and not is_bridge_device(device):
                    open_devices.append(device)
                    key = controller_group_key(device, str(path))
                    grouped.setdefault(key, []).append(device)
                else:
                    device.close()
            except (OSError, AttributeError, TypeError, ValueError):
                continue

        found: list[dict[str, Any]] = []
        for paths in grouped.values():
            composite = CompositeInputDevice(paths)
            mapping = ControllerMapping(composite, profile_config=profile_config)
            info = getattr(composite, "info", None)
            found.append({
                "path": ",".join(str(getattr(device, "path", "")) for device in paths),
                "name": composite.name,
                "vendor": f"{int(getattr(info, 'vendor', 0) or 0):04x}",
                "product": f"{int(getattr(info, 'product', 0) or 0):04x}",
                "profile": mapping.profile.family,
                "profile_id": mapping.profile_id,
                "mapping": mapping.summary(),
            })
        return found
    finally:
        for device in open_devices:
            try:
                device.close()
            except OSError:
                pass


def _make_virtual_device(source: Any, path: str, mapping: ControllerMapping) -> Any:
    from evdev import AbsInfo, UInput, ecodes
    return UInput(
        events=mapping.output_capabilities(AbsInfo),
        name=bridge_device_name(str(source.name)),
        vendor=XBOX_COMPAT_VENDOR,
        product=XBOX_COMPAT_PRODUCT,
        version=1,
        bustype=getattr(ecodes, "BUS_USB", 0x03),
        phys=f"{BRIDGE_PHYS_PREFIX}/{Path(path).name}",
    )


def _bridge_group(
    paths: list[str],
    stop_event: threading.Event,
    profile_config: dict[str, Any] | None = None,
    group_stop_event: threading.Event | None = None,
) -> None:
    """Bridge every recognized event node for one physical controller as one pad."""
    try:
        from evdev import InputDevice
        from select import POLLERR, POLLHUP, POLLIN, poll
    except ImportError as exc:
        raise RuntimeError("python3-evdev is not installed; run the FLASH controller bridge installer.") from exc

    sources: list[Any] = []
    grabbed: list[Any] = []
    virtual = None
    try:
        for path in paths:
            try:
                source = InputDevice(path)
            except OSError:
                continue
            if is_gamepad_device(source) and not is_bridge_device(source):
                sources.append(source)
            else:
                source.close()
        if not sources:
            return

        composite = CompositeInputDevice(sources)
        mapping = ControllerMapping(composite, profile_config=profile_config)
        virtual = _make_virtual_device(sources[0], paths[0], mapping)

        # Grab every event node only after the combined output device exists.
        # If any node cannot be grabbed, release the others and skip the group.
        for source in sources:
            source.grab()
            grabbed.append(source)

        poller = poll()
        by_fd = {}
        forwarders: dict[int, DeviceEventForwarder] = {}
        for source in sources:
            poller.register(source.fd, POLLIN | POLLERR | POLLHUP)
            by_fd[source.fd] = source
            forwarders[source.fd] = DeviceEventForwarder(source, virtual, mapping)
            forwarders[source.fd].prime()

        LOG.info(
            "Bridging %d event node(s) for %s as %s; %s",
            len(sources), composite.name, virtual.name, mapping.summary(),
        )
        while not stop_event.is_set() and not (group_stop_event and group_stop_event.is_set()):
            # A ready file descriptor wakes this worker immediately. This timeout
            # is only for service shutdown; there is no per-frame sleep/debounce.
            ready = poller.poll(1000)
            for fd, mask in ready:
                if mask & (POLLERR | POLLHUP):
                    raise OSError(f"Controller event node {fd} disconnected.")
                source = by_fd.get(fd)
                if source is None or not mask & POLLIN:
                    continue
                forwarder = forwarders.get(fd)
                if forwarder is None:
                    continue
                for event in source.read():
                    forwarder.process(event)
    except (OSError, PermissionError) as exc:
        LOG.info("Controller group %s disconnected or could not be bridged: %s", paths, exc)
    finally:
        for source in sources:
            if source in grabbed:
                try:
                    source.ungrab()
                except OSError:
                    pass
            try:
                source.close()
            except OSError:
                pass
        if virtual is not None:
            try:
                virtual.close()
            except OSError:
                pass


def run_service(
    poll_seconds: float = 0.5,
    config_path: str | Path = PROFILE_CONFIG_PATH,
) -> None:
    """Monitor hot-plugged gamepads and bridge all event nodes per physical HID pad."""
    if os.geteuid() != 0:
        raise RuntimeError("The controller bridge service must run as root; use the provided installer.")
    if not Path("/dev/uinput").exists():
        raise RuntimeError("The /dev/uinput node is missing. Load the kernel uinput module: sudo modprobe uinput")
    try:
        from evdev import InputDevice, list_devices as evdev_list_devices
    except ImportError as exc:
        raise RuntimeError("python3-evdev is missing. Run the FLASH controller bridge installer.") from exc

    profile_config = load_profile_config(config_path)
    stop_event = threading.Event()
    workers: dict[str, tuple[threading.Thread, threading.Event]] = {}
    last_steam_input_state: bool | None = None

    def stop_handler(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)
    LOG.info("FLASH controller bridge service started; hot-plug scan interval %.2fs.", poll_seconds)

    while not stop_event.is_set():
        groups: dict[str, list[str]] = {}
        steam_input_present = False
        for path in evdev_list_devices():
            path = str(path)
            try:
                probe = InputDevice(path)
                try:
                    if is_steam_input_device(probe):
                        steam_input_present = True
                    elif is_gamepad_device(probe) and not is_bridge_device(probe):
                        key = controller_group_key(probe, path)
                        groups.setdefault(key, []).append(path)
                finally:
                    probe.close()
            except (OSError, AttributeError, TypeError, ValueError):
                continue

        if steam_input_present != last_steam_input_state:
            if steam_input_present:
                LOG.info(
                    "Steam Input virtual gamepad 28de:11ff detected; bypassing the physical bridge to avoid duplicate input."
                )
            elif last_steam_input_state:
                LOG.info("Steam Input virtual gamepad disappeared; resuming direct Xbox/PlayStation bridge mode.")
            last_steam_input_state = steam_input_present

        desired_groups = select_bridge_groups(groups, steam_input_present=steam_input_present)

        # Stop any direct-input workers as soon as Steam Input's virtual pad
        # appears. Each worker releases its evdev grabs before Steam proceeds.
        for key in list(workers):
            if key not in desired_groups:
                thread, group_stop = workers[key]
                group_stop.set()
                thread.join(timeout=1.5)
                if not thread.is_alive():
                    del workers[key]

        for key, paths in desired_groups.items():
            existing = workers.get(key)
            if existing is not None and existing[0].is_alive():
                continue
            if existing is not None:
                del workers[key]
            group_stop = threading.Event()
            thread = threading.Thread(
                target=_bridge_group,
                args=(paths, stop_event, profile_config, group_stop),
                name=f"flash-gfn-pad-{len(workers) + 1}",
                daemon=True,
            )
            workers[key] = (thread, group_stop)
            thread.start()
        stop_event.wait(max(0.10, min(float(poll_seconds), 5.0)))

    LOG.info("Stopping controller bridges.")
    for worker, group_stop in workers.values():
        group_stop.set()
        worker.join(timeout=1.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Linux evdev-to-uinput canonical Xbox-compatible gamepad bridge")
    parser.add_argument("--list", action="store_true", help="list recognized controllers and the mapping that will be applied")
    parser.add_argument("--service", action="store_true", help="run the privileged hot-plug bridge service")
    parser.add_argument("--config", default=str(PROFILE_CONFIG_PATH), help="per-controller profile override JSON")
    parser.add_argument("--poll-seconds", type=float, default=0.5, help="hot-plug scan interval (default: 0.5; input is event-driven)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="[FLASH][GAMEPAD] %(levelname)s %(message)s")
    try:
        if args.list:
            devices = list_gamepads(args.config)
            if not devices:
                print("No gamepad-class evdev devices found.")
            for item in devices:
                print(
                    f"{item['path']}: {item['name']} (VID:PID {item['vendor']}:{item['product']}) "
                    f"[{item['profile']} / profile {item['profile_id']}] — {item['mapping']}"
                )
            return 0
        if args.service:
            run_service(args.poll_seconds, args.config)
            return 0
        parser.print_help()
        return 0
    except Exception as exc:
        LOG.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
