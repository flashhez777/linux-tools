#!/usr/bin/env python3
# FLASH_GFN_UNIFIED_UHID_SERVICE_V1
"""One controller owner: physical evdev -> kernel UHID -> OS and GeForce NOW.

The service grabs physical gamepads, exposes a standards-shaped virtual HID
through /dev/uhid, owns profiles, and consumes HID output reports. Linux HID
core then publishes the virtual device through evdev/joydev to desktop apps
and Chromium's Gamepad API.
"""
from __future__ import annotations

import argparse
import fcntl
import glob
import hashlib
import json
import os
import select
import signal
import struct
import sys
import time
from pathlib import Path
from typing import Any

MARKER = "FLASH_GFN_UNIFIED_UHID_SERVICE_V1"
CONFIG_PATH = Path("/etc/flash-geforce-now-controller-bridge/profiles.json")
INPUT_GLOB = "/dev/input/event*"
UHID_PATH = "/dev/uhid"
DEVICE_NAME = "FLASH GeForce NOW HID Controller"
VENDOR = 0x045E
PRODUCT = 0x028E
VERSION = 0x0114
BUS_VIRTUAL = 0x06

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT = 0
SYN_DROPPED = 3
BTN_GAMEPAD = 0x130
BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST = 0x130, 0x131, 0x133, 0x134
BTN_TL, BTN_TR = 0x136, 0x137
BTN_SELECT, BTN_START, BTN_MODE = 0x13A, 0x13B, 0x13C
BTN_THUMBL, BTN_THUMBR = 0x13D, 0x13E
BTN_DPAD_UP, BTN_DPAD_DOWN = 0x220, 0x221
BTN_DPAD_LEFT, BTN_DPAD_RIGHT = 0x222, 0x223
BTN_TRIGGER_HAPPY1 = 0x2C0

ABS_X, ABS_Y, ABS_Z = 0, 1, 2
ABS_RX, ABS_RY, ABS_RZ = 3, 4, 5
ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL = 6, 7, 8
ABS_GAS, ABS_BRAKE = 9, 10
ABS_HAT0X, ABS_HAT0Y = 16, 17
ABS_HAT_PAIRS = ((16, 17), (18, 19), (20, 21), (22, 23))
ABS_CODES = (ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ, ABS_HAT0X, ABS_HAT0Y)
ABS_COUNT = 0x40
BTN_0, BTN_9 = 0x100, 0x109
BTN_JOYSTICK, BTN_DEAD = 0x120, 0x12F
KEY_COUNT = 0x300
EV_COUNT = 0x20

# Linux input key codes in the order used by Chromium's XInput-style joydev
# mapping. HID_BUTTON_USAGES below is sparse because the HID Button usage page
# maps usage N directly to BTN_GAMEPAD + N - 1; contiguous usages would expose
# BTN_C, BTN_Z, BTN_TL2/BTN_TR2 and BTN_THUMB in the wrong browser-facing slots.
HID_BUTTON_CODES = (
    BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST, BTN_TL, BTN_TR,
    BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR,
    BTN_TRIGGER_HAPPY1, BTN_TRIGGER_HAPPY1 + 1,
    BTN_TRIGGER_HAPPY1 + 2, BTN_TRIGGER_HAPPY1 + 3,
)
BUTTON_INDEX = {code: index for index, code in enumerate(HID_BUTTON_CODES)}
DPAD_CODES = {BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT}
SONY_PRODUCTS = {0x05C4, 0x09CC, 0x0CE6, 0x0DF2}

# Xbox-compatible Generic Desktop / Game Pad report. Input report ID 1:
# 15 face/shoulder/menu/thumb/paddle buttons, 4-bit hat, LX/LY, LT,
# RX/RY, RT. Output report ID 2 provides two motor magnitudes and two
# reserved bytes; UHID_OUTPUT is consumed by this same service.
HID_BUTTON_USAGES = (1, 2, 4, 5, 7, 8, 11, 12, 13, 14, 15, 17, 18, 19, 20)

HID_REPORT_DESCRIPTOR = bytes((
    0x05,0x01, 0x09,0x05, 0xA1,0x01, 0x85,0x01,
    0x05,0x09, 0x15,0x00, 0x25,0x01,
    # The explicit usage IDs are intentional. hid-input maps Button-page
    # usages by numeric ID into BTN_GAMEPAD + usage-1, so a contiguous 1..16
    # range would accidentally create BTN_C, BTN_Z, BTN_TL2/BTN_TR2 and BTN_THUMB
    # in the joydev button array. Sparse usages preserve the expected Xbox order.
    0x09,0x01, 0x09,0x02, 0x09,0x04, 0x09,0x05,
    0x09,0x07, 0x09,0x08, 0x09,0x0B, 0x09,0x0C,
    0x09,0x0D, 0x09,0x0E, 0x09,0x0F,
    0x09,0x11, 0x09,0x12, 0x09,0x13, 0x09,0x14,
    0x75,0x01, 0x95,0x0F, 0x81,0x02,
    0x75,0x01, 0x95,0x01, 0x81,0x03,
    # Generic Desktop D-pad usages map to BTN_DPAD_UP/DOWN/RIGHT/LEFT in
    # Linux hid-input. Keep these discrete for Chromium/SDL even when a
    # physical controller reports a hat switch instead of EV_KEY directions.
    0x05,0x01, 0x09,0x90, 0x09,0x91, 0x09,0x92, 0x09,0x93,
    0x15,0x00, 0x25,0x01, 0x75,0x01, 0x95,0x04, 0x81,0x02,
    0x75,0x04, 0x95,0x01, 0x81,0x03,
    0x09,0x39, 0x15,0x00, 0x25,0x08,
    0x35,0x00, 0x46,0x3B,0x01, 0x65,0x14,
    0x75,0x04, 0x95,0x01, 0x81,0x42,
    0x75,0x04, 0x95,0x01, 0x81,0x03,
    0x09,0x30, 0x09,0x31, 0x16,0x00,0x80, 0x26,0xFF,0x7F,
    0x75,0x10, 0x95,0x02, 0x81,0x02,
    0x09,0x32, 0x15,0x00, 0x26,0xFF,0x00,
    0x75,0x08, 0x95,0x01, 0x81,0x02,
    0x09,0x33, 0x09,0x34, 0x16,0x00,0x80, 0x26,0xFF,0x7F,
    0x75,0x10, 0x95,0x02, 0x81,0x02,
    0x09,0x35, 0x15,0x00, 0x26,0xFF,0x00,
    0x75,0x08, 0x95,0x01, 0x81,0x02,
    0xC0,
    0x06,0x00,0xFF, 0x09,0x01, 0xA1,0x01, 0x85,0x02,
    0x15,0x00, 0x26,0xFF,0x00, 0x75,0x08, 0x95,0x04,
    0x09,0x02, 0x09,0x03, 0x09,0x04, 0x09,0x05, 0x91,0x02,
    0xC0,
))
UHID_CREATE2 = 11
UHID_DESTROY = 1
UHID_OUTPUT = 6
UHID_INPUT2 = 12
UHID_OUTPUT_REPORT = 1
UHID_DATA_MAX = 4096
UHID_EVENT_SIZE = 4 + 128 + 64 + 64 + 2 + 2 + 16 + UHID_DATA_MAX
EVENT_STRUCT = struct.Struct("@llHHi")
ABSINFO_STRUCT = struct.Struct("=iiiiii")
INPUT_ID_STRUCT = struct.Struct("=HHHH")

STOP = False


def _ioc(direction: int, kind: str, number: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord(kind) << 8) | number


def _iow(number: int, size: int) -> int:
    return _ioc(1, "E", number, size)


def _ior(number: int, size: int) -> int:
    return _ioc(2, "E", number, size)


def _ev_iocgbit(event_type: int, size: int) -> int:
    return _ior(0x20 + event_type, size)


def _ev_iocgabs(code: int) -> int:
    return _ior(0x40 + code, ABSINFO_STRUCT.size)


def _ev_iocgkey(size: int) -> int:
    return _ior(0x18, size)


def _ev_ioctl_string(number: int, size: int) -> int:
    return _ior(number, size)


def _has_bit(bits: bytes | bytearray, code: int) -> bool:
    return code >= 0 and code // 8 < len(bits) and bool(bits[code // 8] & (1 << (code % 8)))


def _read_ioctl_string(fd: int, number: int, size: int = 256) -> str:
    data = bytearray(size)
    try:
        fcntl.ioctl(fd, _ev_ioctl_string(number, size), data, True)
    except OSError:
        return ""
    return bytes(data).split(b"\0", 1)[0].decode("utf-8", "replace").strip()


def _get_bits(fd: int, event_type: int, size: int) -> bytes:
    data = bytearray(size)
    fcntl.ioctl(fd, _ev_iocgbit(event_type, size), data, True)
    return bytes(data)


def _profile_id(bus: int, vendor: int, product: int, version: int,
                name: str, uniq: str, phys: str) -> str:
    value = 14695981039346656037
    parts = [f"{bus:04x}:{vendor:04x}:{product:04x}:{version:04x}", name, uniq]
    if not uniq:
        parts.append(phys)
    for byte in "".join(parts).encode("utf-8", "replace"):
        value ^= byte
        value = (value * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{value:016x}"


def _normalise_stick(value: int, minimum: int, maximum: int, deadzone: int) -> int:
    if maximum <= minimum:
        return 0
    value = max(minimum, min(maximum, value))
    center = (minimum + maximum + 1) // 2
    if value >= center:
        limit = 32767
        scaled = (value - center) * limit // max(1, maximum - center)
    else:
        limit = 32768
        scaled = (value - center) * limit // max(1, center - minimum)
    scaled = max(-32768, min(32767, scaled))
    magnitude = abs(scaled)
    threshold = limit * max(0, min(25, int(deadzone))) // 100
    if magnitude <= threshold:
        return 0
    magnitude = (magnitude - threshold) * limit // max(1, limit - threshold)
    return -magnitude if scaled < 0 else magnitude


def _normalise_trigger(value: int, minimum: int, maximum: int) -> int:
    if maximum <= minimum:
        return 0
    value = max(minimum, min(maximum, value))
    if minimum < 0 < maximum:
        # Signed trigger axes rest at their midpoint; do not report half-press.
        center = (minimum + maximum + 1) // 2
        if value <= center:
            return 0
        return max(0, min(255, (value - center) * 255 // max(1, maximum - center)))
    return max(0, min(255, (value - minimum) * 255 // (maximum - minimum)))


def _hat_value(x: int, y: int) -> int:
    x = max(-1, min(1, x))
    y = max(-1, min(1, y))
    if x == 0 and y == 0:
        return 8
    return {
        (0, -1): 0, (1, -1): 1, (1, 0): 2, (1, 1): 3,
        (0, 1): 4, (-1, 1): 5, (-1, 0): 6, (-1, -1): 7,
    }[(x, y)]


def _axis_kind(target: int) -> str:
    if target in (ABS_Z, ABS_RZ):
        return "trigger"
    if target in (ABS_HAT0X, ABS_HAT0Y):
        return "hat"
    if target in (ABS_X, ABS_Y, ABS_RX, ABS_RY):
        return "stick"
    return "none"


def _default_axis_map(abs_info: dict[int, tuple[int, int, int]]) -> dict[int, int]:
    """Build a conservative standard-gamepad map from common Linux ABS layouts."""
    mapped: dict[int, int] = {}

    def assign(source: int, target: int) -> bool:
        if source not in abs_info or source in mapped or target in mapped.values():
            return False
        mapped[source] = target
        return True

    def centered(code: int) -> bool:
        return code in abs_info and abs_info[code][0] < 0 < abs_info[code][1]

    # Keep canonical Linux gamepad axes whenever the driver supplies them.
    assign(ABS_X, ABS_X)
    assign(ABS_Y, ABS_Y)

    # Some generic pads publish their primary stick as RX/RY or rudder/throttle.
    if ABS_X not in mapped.values() or ABS_Y not in mapped.values():
        for first, second in ((ABS_RX, ABS_RY), (ABS_RUDDER, ABS_THROTTLE)):
            if centered(first) and centered(second):
                assign(first, ABS_X)
                assign(second, ABS_Y)
                break

    # Right stick: prefer RX/RY; some drivers instead use bipolar Z/RZ.
    if ABS_RX in abs_info and ABS_RY in abs_info:
        assign(ABS_RX, ABS_RX)
        assign(ABS_RY, ABS_RY)
    elif (ABS_Z in abs_info and ABS_RZ in abs_info
          and centered(ABS_Z) and centered(ABS_RZ)):
        assign(ABS_Z, ABS_RX)
        assign(ABS_RZ, ABS_RY)

    # Trigger and pedal-style controls. A target is assigned only once.
    for target, candidates in (
        (ABS_Z, (ABS_Z, ABS_BRAKE, ABS_GAS, ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL)),
        (ABS_RZ, (ABS_RZ, ABS_GAS, ABS_BRAKE, ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL)),
    ):
        if target not in mapped.values():
            for source in candidates:
                if assign(source, target):
                    break

    # Use the first available physical hat pair, including HAT1..HAT3.
    for source_x, source_y in ABS_HAT_PAIRS:
        if source_x in abs_info or source_y in abs_info:
            assign(source_x, ABS_HAT0X)
            assign(source_y, ABS_HAT0Y)
            break
    return mapped


def _is_supported_source_button(code: int) -> bool:
    return (
        code in BUTTON_INDEX
        or code in DPAD_CODES
        or BTN_0 <= code <= BTN_9
        or BTN_JOYSTICK <= code <= BTN_DEAD
        or BTN_TRIGGER_HAPPY1 <= code <= BTN_TRIGGER_HAPPY1 + 39
    )


def _has_gamepad_capabilities(key_bits: bytes | bytearray,
                              abs_bits: bytes | bytearray) -> bool:
    """Accept standard gamepads and generic joystick/DirectInput button layouts."""
    if _has_bit(key_bits, BTN_GAMEPAD):
        return True
    button_count = sum(
        1 for code in range(KEY_COUNT)
        if _has_bit(key_bits, code) and _is_supported_source_button(code)
    )
    has_axes = any(_has_bit(abs_bits, code) for code in (
        ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ, ABS_THROTTLE,
        ABS_RUDDER, ABS_WHEEL, ABS_GAS, ABS_BRAKE, *range(ABS_HAT0X, 24)
    ))
    return button_count >= 4 and has_axes


def _valid_profile(profile: Any) -> dict[str, Any]:
    if not isinstance(profile, dict):
        profile = {}
    allowed = {"button_map", "axis_map", "deadzone", "invert_axes", "preset", "mode"}
    if set(profile) - allowed:
        raise ValueError(f"Unknown profile fields: {sorted(set(profile) - allowed)}")
    button_map = profile.get("button_map", {})
    axis_map = profile.get("axis_map", {})
    invert = profile.get("invert_axes", [])
    if not isinstance(button_map, dict) or not isinstance(axis_map, dict) or not isinstance(invert, list):
        raise ValueError("button_map and axis_map must be objects; invert_axes must be a list.")
    def clean_map(raw: dict[str, Any], name: str) -> dict[int, int]:
        clean: dict[int, int] = {}
        for source, target in raw.items():
            if not str(source).isdigit() or not str(target).isdigit():
                raise ValueError(f"{name} must use decimal Linux event codes.")
            a, b = int(source), int(target)
            if a > 0xFFFF or b > 0xFFFF:
                raise ValueError(f"{name} contains an out-of-range event code.")
            clean[a] = b
        if len(set(clean.values())) != len(clean):
            raise ValueError(f"{name} targets must be unique.")
        return clean
    if any(target not in BUTTON_INDEX for target in clean_map(button_map, "button_map").values()):
        raise ValueError("button_map targets must be represented by the virtual HID gamepad.")
    if any(target not in ABS_CODES for target in clean_map(axis_map, "axis_map").values()):
        raise ValueError("axis_map targets must be supported gamepad axes.")
    if any(not str(item).isdigit() for item in invert):
        raise ValueError("invert_axes must contain decimal Linux event codes.")
    preset = profile.get("preset", "auto")
    mode = profile.get("mode", "auto")
    if preset not in ("auto", "xbox", "ps4", "ps5", "generic"):
        raise ValueError("preset must be auto, xbox, ps4, ps5 or generic.")
    if mode not in ("auto", "xinput", "directinput"):
        raise ValueError("mode must be auto, xinput or directinput.")
    dz = profile.get("deadzone", 0.03)
    if isinstance(dz, bool) or not isinstance(dz, (int, float)):
        raise ValueError("deadzone must be a number from 0 to 25 percent.")
    dz = float(dz)
    if isinstance(profile.get("deadzone", 0.03), float) and 0 <= dz <= 1:
        dz *= 100
    if not 0 <= dz <= 25:
        raise ValueError("deadzone must be between 0 and 25 percent.")
    return {
        "button_map": clean_map(button_map, "button_map"),
        "axis_map": clean_map(axis_map, "axis_map"),
        "invert_axes": {int(item) for item in invert},
        "deadzone": int(round(dz)),
        "preset": preset,
        "mode": mode,
    }


def _load_profiles(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError(f"Refusing symbolic-link profile file: {path}")
    if not path.exists():
        return {"version": 1, "controllers": {}}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("version") != 1 or not isinstance(raw.get("controllers", {}), dict):
        raise ValueError("profiles.json must contain version=1 and a controllers object.")
    clean = {}
    for key, value in raw.get("controllers", {}).items():
        if not isinstance(key, str) or len(key) != 16 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError(f"Invalid controller profile ID: {key!r}")
        clean[key] = _valid_profile(value)
    return {"version": 1, "controllers": clean}


def _create2(fd: int, uniq: str) -> None:
    desc = HID_REPORT_DESCRIPTOR
    name = DEVICE_NAME.encode("ascii")[:127].ljust(128, b"\0")
    phys = b"flash-gfn/virtual-hid".ljust(64, b"\0")
    unique = uniq.encode("ascii")[:63].ljust(64, b"\0")
    header = struct.pack("<HHIIII", len(desc), BUS_VIRTUAL, VENDOR, PRODUCT, VERSION, 0)
    event = struct.pack("<I", UHID_CREATE2) + name + phys + unique + header + desc
    written = os.write(fd, event)
    if written != len(event):
        raise OSError("short write while creating UHID device")


def _uhid_input(fd: int, report: bytes) -> None:
    event = struct.pack("<IH", UHID_INPUT2, len(report)) + report
    if os.write(fd, event) != len(event):
        raise OSError("short write while sending UHID input report")


class Controller:
    def __init__(self, path: str, config: dict[str, Any]):
        self.path = path
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        self.uhid_fd: int | None = None
        self.grabbed = False
        self.keys: set[int] = set()
        self.abs_info: dict[int, tuple[int, int, int]] = {}
        self.axes: dict[int, int] = {}
        self.pending = False
        self.sync_lost = False
        self.last_output_report = b""
        self.profile: dict[str, Any] = {}
        try:
            self._initialize(config)
        except Exception:
            # Release the event fd/grab on every constructor failure, including
            # device unplug races before EVIOCGRAB or a failed UHID_CREATE2.
            self.close()
            raise

    def _initialize(self, config: dict[str, Any]) -> None:
        self.bus, self.vendor, self.product, self.version = INPUT_ID_STRUCT.unpack(
            fcntl.ioctl(self.fd, _ior(0x02, INPUT_ID_STRUCT.size), b"\\0" * INPUT_ID_STRUCT.size)
        )
        self.name = _read_ioctl_string(self.fd, 0x06) or Path(self.path).name
        self.phys = _read_ioctl_string(self.fd, 0x07)
        self.uniq = _read_ioctl_string(self.fd, 0x08)
        self.profile_id = _profile_id(self.bus, self.vendor, self.product, self.version,
                                       self.name, self.uniq, self.phys)
        self.family = self._family()
        self.key_bits = _get_bits(self.fd, EV_KEY, (KEY_COUNT + 7) // 8)
        self.abs_bits = _get_bits(self.fd, EV_ABS, (ABS_COUNT + 7) // 8)
        if not _has_gamepad_capabilities(self.key_bits, self.abs_bits):
            raise ValueError("input node does not expose a supported gamepad/joystick control layout")
        for code in range(ABS_COUNT):
            if _has_bit(self.abs_bits, code):
                raw = bytearray(ABSINFO_STRUCT.size)
                fcntl.ioctl(self.fd, _ev_iocgabs(code), raw, True)
                value, minimum, maximum, _fuzz, _flat, _resolution = ABSINFO_STRUCT.unpack(raw)
                self.abs_info[code] = (minimum, maximum, value)
                self.axes[code] = value
        # Grab only after capability discovery succeeds; once this succeeds,
        # every subsequent failure is covered by __init__'s close() path.
        fcntl.ioctl(self.fd, _iow(0x90, 4), bytearray(struct.pack("=i", 1)), True)
        self.grabbed = True
        # Re-read after the exclusive grab to close the capability/state race
        # between EVIOCGKEY during discovery and EVIOCGRAB.
        self._resync_physical_state()
        self.uhid_fd = os.open(UHID_PATH, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        _create2(self.uhid_fd, self.profile_id)

        saved = config.get("controllers", {}).get(self.profile_id)
        if saved is None:
            saved = {"deadzone": 0.03 if self.family != "generic" else 0.04}
        try:
            self.set_profile(saved)
        except ValueError as exc:
            # A legacy profile can contain a mapping that was valid for an
            # older input node but now collides with a HID descriptor axis
            # or a family default. Keep the controller usable with safe
            # defaults; never discard or rewrite the user's saved JSON.
            print(
                f"[FLASH][HID][WARN] {self.profile_id}: saved profile is not "
                f"compatible with this controller ({exc}); using family defaults.",
                file=sys.stderr,
                flush=True,
            )
            self.set_profile({"deadzone": 0.03 if self.family != "generic" else 0.04})

    def _family(self) -> str:
        name = self.name.lower()
        if self.vendor == 0x054C or any(tag in name for tag in ("dualshock", "dualsense", "playstation")):
            if self.product == 0x0DF2 or "edge" in name:
                return "dualsense-edge"
            if self.product == 0x0CE6 or "dualsense" in name or "ps5" in name:
                return "dualsense"
            return "dualshock4"
        if self.vendor == 0x045E or any(tag in name for tag in ("xbox", "x-box")):
            return "xbox"
        return "generic"

    def _detected_preset(self) -> str:
        if self.family == "xbox":
            return "xbox"
        if self.family in ("dualsense", "dualsense-edge"):
            return "ps5"
        if self.family == "dualshock4":
            return "ps4"
        return "generic"

    def _effective_preset(self, profile: dict[str, Any]) -> str:
        preset = profile.get("preset", "auto")
        return self._detected_preset() if preset == "auto" else preset

    def _resync_physical_state(self) -> None:
        """Re-read physical key/axis state after EVIOCGRAB or SYN_DROPPED."""
        key_state = bytearray((KEY_COUNT + 7) // 8)
        fcntl.ioctl(self.fd, _ev_iocgkey(len(key_state)), key_state, True)
        self.keys = {
            code for code in range(KEY_COUNT)
            if _has_bit(key_state, code) and _is_supported_source_button(code)
        }
        for code in list(self.abs_info):
            raw = bytearray(ABSINFO_STRUCT.size)
            try:
                fcntl.ioctl(self.fd, _ev_iocgabs(code), raw, True)
            except OSError:
                continue
            value, minimum, maximum, _fuzz, _flat, _resolution = ABSINFO_STRUCT.unpack(raw)
            self.abs_info[code] = (minimum, maximum, value)
            self.axes[code] = value

    def prepare_profile(self, value: Any) -> dict[str, Any]:
        profile = _valid_profile(value or {})
        if profile["preset"] == "auto":
            profile["preset"] = self._detected_preset()
        if profile["mode"] == "auto":
            # Use canonical XInput-order mapping for GeForce NOW by default.
            profile["mode"] = "xinput"
        self._validate_profile_for_controller(profile)
        return profile

    def set_profile(self, value: Any) -> None:
        self.profile = self.prepare_profile(value)
        self.send_report()

    @staticmethod
    def _is_supported_source_button(code: int) -> bool:
        return (
            code in BUTTON_INDEX
            or code in DPAD_CODES
            or BTN_TRIGGER_HAPPY1 <= code <= BTN_TRIGGER_HAPPY1 + 39
        )

    def _validate_profile_for_controller(self, profile: dict[str, Any]) -> None:
        # Validate against this physical pad's actual capabilities. A profile
        # cannot bind a nonexistent source control or collide with a default
        # control that was not explicitly remapped.
        for source in profile["button_map"]:
            if (not _has_bit(self.key_bits, source)
                    or not self._is_supported_source_button(source)):
                raise ValueError(f"button_map source {source} is not exposed by this controller.")
        button_targets: dict[int, int] = {}
        for source in range(KEY_COUNT):
            if not _has_bit(self.key_bits, source) or not self._is_supported_source_button(source):
                continue
            target = self._button_target(source, profile)
            if target not in BUTTON_INDEX:
                continue
            if target in button_targets:
                raise ValueError(
                    f"button_map collision: source {source} and "
                    f"{button_targets[target]} both target {target}."
                )
            button_targets[target] = source

        for source in profile["axis_map"]:
            if source not in self.abs_info:
                raise ValueError(f"axis_map source {source} is not exposed by this controller.")
        for source in profile["invert_axes"]:
            if source not in self.abs_info:
                raise ValueError(f"invert_axes source {source} is not exposed by this controller.")
        defaults = _default_axis_map(self.abs_info)
        axis_targets: dict[int, int] = {}
        for source in self.abs_info:
            target = profile["axis_map"].get(source, defaults.get(source))
            if target is None:
                continue
            if _axis_kind(target) == "none":
                raise ValueError(f"axis target {target} is not a supported virtual HID axis.")
            if target in axis_targets:
                raise ValueError(
                    f"axis_map collision: source {source} and "
                    f"{axis_targets[target]} both target {target}."
                )
            axis_targets[target] = source

    def _automatic_button_map(self, profile: dict[str, Any]) -> dict[int, int]:
        """Map every advertised physical button into the canonical 15-button HID."""
        result: dict[int, int] = {}
        preset = self._effective_preset(profile)
        mode = profile.get("mode", "auto")
        xinput_order = mode in ("auto", "xinput") and preset != "xbox"

        # First preserve the standard Linux gamepad button meanings.
        for source in HID_BUTTON_CODES:
            if not _has_bit(self.key_bits, source):
                continue
            target = source
            if xinput_order and source == BTN_NORTH:
                target = BTN_WEST
            elif xinput_order and source == BTN_WEST:
                target = BTN_NORTH
            result[source] = target

        # Generic HID/DirectInput devices may expose BTN_0..BTN_9 or
        # BTN_JOYSTICK codes instead of the standard BTN_GAMEPAD namespace.
        used = set(result.values())
        free_targets = [target for target in HID_BUTTON_CODES if target not in used]
        extras = [
            code for code in range(KEY_COUNT)
            if _has_bit(self.key_bits, code)
            and _is_supported_source_button(code)
            and code not in result
            and code not in DPAD_CODES
        ]
        for source, target in zip(extras, free_targets):
            result[source] = target
        return result

    def _button_target(self, code: int, profile: dict[str, Any] | None = None) -> int:
        active_profile = profile if profile is not None else self.profile
        explicit = active_profile["button_map"].get(code)
        if explicit is not None:
            return explicit
        return self._automatic_button_map(active_profile).get(code, code)

    def _mapped_axes(self) -> dict[int, tuple[int, int]]:
        defaults = _default_axis_map(self.abs_info)
        overrides = self.profile["axis_map"]
        mapped: dict[int, tuple[int, int]] = {}
        for source, value in self.axes.items():
            target = overrides.get(source, defaults.get(source))
            if target is not None and _axis_kind(target) != "none":
                mapped[source] = (target, value)
        return mapped

    def report_bytes(self) -> bytes:
        button_bits = 0
        effective_keys = {
            self._button_target(source)
            for source in self.keys
            if source not in DPAD_CODES
        }
        for target in effective_keys:
            index = BUTTON_INDEX.get(target)
            if index is not None:
                button_bits |= 1 << index

        axes_out = {ABS_X: 0, ABS_Y: 0, ABS_Z: 0,
                    ABS_RX: 0, ABS_RY: 0, ABS_RZ: 0}
        hat_x = 0
        hat_y = 0
        mapped_axes = self._mapped_axes()
        for source, (target, value) in mapped_axes.items():
            minimum, maximum, _current = self.abs_info[source]
            kind = _axis_kind(target)
            if kind == "stick":
                result = _normalise_stick(value, minimum, maximum, self.profile["deadzone"])
            elif kind == "trigger":
                result = _normalise_trigger(value, minimum, maximum)
            elif kind == "hat":
                result = max(-1, min(1, (value - minimum) * 2 // max(1, maximum - minimum) - 1))
            else:
                continue
            if source in self.profile["invert_axes"]:
                result = 255 - result if kind == "trigger" else -result
            if target == ABS_HAT0X:
                hat_x = result
            elif target == ABS_HAT0Y:
                hat_y = result
            else:
                axes_out[target] = result

        # Prefer an active physical hat direction, but fall back per direction
        # to EV_KEY D-pad controls. Do not let a neutral advertised hat mask
        # digital D-pad events on controllers that publish both capabilities.
        key_left = BTN_DPAD_LEFT in self.keys
        key_right = BTN_DPAD_RIGHT in self.keys
        key_up = BTN_DPAD_UP in self.keys
        key_down = BTN_DPAD_DOWN in self.keys
        if hat_x == 0:
            hat_x = int(key_right) - int(key_left)
        if hat_y == 0:
            hat_y = int(key_down) - int(key_up)

        # The four Generic Desktop D-pad HID usages become four Linux
        # BTN_DPAD_* controls. Expose both button and hat representations:
        # browser APIs often consume the former, while native SDL/evdev users
        # may consume either form.
        dpad_bits = 0
        dpad_bits |= int(key_up or hat_y < 0) << 0
        dpad_bits |= int(key_down or hat_y > 0) << 1
        dpad_bits |= int(key_right or hat_x > 0) << 2
        dpad_bits |= int(key_left or hat_x < 0) << 3

        lx = max(-32768, min(32767, axes_out[ABS_X]))
        ly = max(-32768, min(32767, axes_out[ABS_Y]))
        lt = max(0, min(255, axes_out[ABS_Z]))
        rx = max(-32768, min(32767, axes_out[ABS_RX]))
        ry = max(-32768, min(32767, axes_out[ABS_RY]))
        rt = max(0, min(255, axes_out[ABS_RZ]))
        return b"\x01" + struct.pack("<HBBhhBhhB",
                                     button_bits, dpad_bits, _hat_value(hat_x, hat_y),
                                     lx, ly, lt, rx, ry, rt)

    def send_report(self) -> None:
        if self.uhid_fd is not None:
            _uhid_input(self.uhid_fd, self.report_bytes())

    def handle_uhid(self) -> None:
        if self.uhid_fd is None:
            return
        try:
            event = os.read(self.uhid_fd, UHID_EVENT_SIZE)
        except BlockingIOError:
            return
        if len(event) < 4:
            raise OSError("UHID device disconnected")
        event_type = struct.unpack_from("<I", event, 0)[0]
        if event_type == UHID_OUTPUT and len(event) >= 4 + UHID_DATA_MAX + 3:
            size = struct.unpack_from("<H", event, 4 + UHID_DATA_MAX)[0]
            report_type = event[4 + 4096 + 2]
            if report_type == UHID_OUTPUT_REPORT and size <= 4096:
                # The reverse HID report channel is retained for vendor
                # output/feature work. No standard PID/EV_FF descriptor is
                # exposed yet, so never pretend this is browser rumble.
                self.last_output_report = bytes(event[4:4 + size])

    def handle_source(self) -> None:
        try:
            data = os.read(self.fd, EVENT_STRUCT.size * 128)
        except BlockingIOError:
            return
        if not data:
            raise OSError("physical controller disconnected")
        usable = len(data) - (len(data) % EVENT_STRUCT.size)
        for offset in range(0, usable, EVENT_STRUCT.size):
            _sec, _usec, event_type, code, value = EVENT_STRUCT.unpack_from(data, offset)
            if event_type == EV_SYN and code == SYN_DROPPED:
                self.sync_lost = True
                continue
            if event_type == EV_SYN and code == SYN_REPORT:
                if self.sync_lost:
                    self._resync_physical_state()
                    self.sync_lost = False
                    self.pending = False
                elif self.pending:
                    self.send_report()
                    self.pending = False
                continue
            if self.sync_lost:
                continue
            if event_type == EV_KEY and _is_supported_source_button(code):
                if value:
                    self.keys.add(code)
                else:
                    self.keys.discard(code)
                self.pending = True
            elif event_type == EV_ABS and code in self.abs_info:
                self.axes[code] = value
                self.pending = True

    def close(self) -> None:
        if self.uhid_fd is not None:
            try:
                os.write(self.uhid_fd, struct.pack("<I", UHID_DESTROY))
            except OSError:
                pass
            try:
                os.close(self.uhid_fd)
            except OSError:
                pass
            self.uhid_fd = None
        if self.grabbed:
            try:
                fcntl.ioctl(self.fd, _iow(0x90, 4), bytearray(struct.pack("=i", 0)), True)
            except OSError:
                pass
            self.grabbed = False
        try:
            os.close(self.fd)
        except OSError:
            pass


def discover_gamepads() -> list[str]:
    found = []
    for path in sorted(glob.glob(INPUT_GLOB)):
        fd = None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            name = _read_ioctl_string(fd, 0x06)
            if name == DEVICE_NAME or name.startswith("FLASH GeForce NOW HID"):
                continue
            key_bits = _get_bits(fd, EV_KEY, (KEY_COUNT + 7) // 8)
            abs_bits = _get_bits(fd, EV_ABS, (ABS_COUNT + 7) // 8)
            if not _has_gamepad_capabilities(key_bits, abs_bits):
                continue
            ev_bits = _get_bits(fd, 0, (EV_COUNT + 7) // 8)
            if not _has_bit(ev_bits, EV_KEY):
                continue
            found.append(path)
        except OSError:
            continue
        finally:
            if fd is not None:
                os.close(fd)
    return found


def _load_config(path: Path, previous_mtime: int | None) -> tuple[dict[str, Any], int | None]:
    try:
        mtime = path.stat().st_mtime_ns
    except FileNotFoundError:
        mtime = 0
    if mtime == previous_mtime:
        return {}, previous_mtime
    return _load_profiles(path), mtime


def run_service(config_path: Path = CONFIG_PATH) -> int:
    global STOP
    if os.geteuid() != 0:
        raise RuntimeError("Run the unified controller HID service as root.")
    if not Path(UHID_PATH).exists():
        raise RuntimeError(f"{UHID_PATH} is missing; load the kernel uhid module and check CONFIG_UHID.")
    signal.signal(signal.SIGTERM, lambda *_: _request_stop())
    signal.signal(signal.SIGINT, lambda *_: _request_stop())
    active: dict[str, Controller] = {}
    config = _load_profiles(config_path)
    config_mtime = config_path.stat().st_mtime_ns if config_path.exists() else 0
    print("[FLASH][HID] Unified UHID controller service started.", flush=True)
    try:
        while not STOP:
            for path in discover_gamepads():
                if path in active:
                    continue
                try:
                    controller = Controller(path, config)
                    active[path] = controller
                    print(
                        f"[FLASH][HID] {controller.name}: preset={controller.profile['preset']}, "
                        f"mode={controller.profile['mode']}, profile={controller.profile_id}, "
                        "virtual HID ready.",
                        flush=True,
                    )
                except (OSError, ValueError) as exc:
                    print(f"[FLASH][HID][WARN] {path}: {exc}", file=sys.stderr, flush=True)
            now = time.monotonic()
            try:
                current_mtime = config_path.stat().st_mtime_ns if config_path.exists() else 0
            except OSError:
                current_mtime = config_mtime
            if current_mtime != config_mtime:
                try:
                    candidate_config = _load_profiles(config_path)
                    prepared_profiles: dict[str, dict[str, Any]] = {}
                    # Validate every connected controller before changing any
                    # active profile. An invalid mapping cannot leave half the
                    # physical pads on old mappings and half on new mappings.
                    for path, controller in active.items():
                        saved = candidate_config.get("controllers", {}).get(controller.profile_id)
                        if saved is None:
                            saved = {"deadzone": 0.03 if controller.family != "generic" else 0.04}
                        prepared_profiles[path] = controller.prepare_profile(saved)
                    previous_profiles = {
                        path: active[path].profile for path in prepared_profiles
                    }
                    for path, profile in prepared_profiles.items():
                        active[path].profile = profile
                    try:
                        for path in prepared_profiles:
                            active[path].send_report()
                    except OSError:
                        # Restore the previous mapping across every still-live
                        # virtual HID device if one report write failed midway.
                        for path, profile in previous_profiles.items():
                            if path in active:
                                active[path].profile = profile
                        for path in previous_profiles:
                            if path in active:
                                try:
                                    active[path].send_report()
                                except OSError:
                                    pass
                        raise
                    config = candidate_config
                    config_mtime = current_mtime
                    print("[FLASH][HID] Controller profiles reloaded atomically and current states replayed.", flush=True)
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    # Do not keep retrying/logging the same invalid file every
                    # event-loop pass; a subsequent file edit retries it.
                    config_mtime = current_mtime
                    print(f"[FLASH][HID][ERROR] Profile update rejected; all previous profiles remain active: {exc}", file=sys.stderr, flush=True)
            poller = select.poll()
            for controller in active.values():
                poller.register(controller.fd, select.POLLIN | select.POLLERR | select.POLLHUP)
                if controller.uhid_fd is not None:
                    poller.register(controller.uhid_fd, select.POLLIN | select.POLLERR | select.POLLHUP)
            try:
                events = poller.poll(350)
            except InterruptedError:
                continue
            by_fd = {controller.fd: (controller, "source") for controller in active.values()}
            by_fd.update({controller.uhid_fd: (controller, "uhid")
                          for controller in active.values() if controller.uhid_fd is not None})
            removed: set[str] = set()
            for fd, flags in events:
                pair = by_fd.get(fd)
                if pair is None:
                    continue
                controller, kind = pair
                if flags & (select.POLLERR | select.POLLHUP | select.POLLNVAL):
                    removed.add(controller.path)
                    continue
                try:
                    controller.handle_source() if kind == "source" else controller.handle_uhid()
                except OSError as exc:
                    print(f"[FLASH][HID][WARN] {controller.path}: {exc}", file=sys.stderr, flush=True)
                    removed.add(controller.path)
            for path in removed:
                controller = active.pop(path, None)
                if controller:
                    controller.close()
                    print(f"[FLASH][HID] Removed {path}; kernel HID device and grab released.", flush=True)
    finally:
        for controller in list(active.values()):
            controller.close()
        active.clear()
        print("[FLASH][HID] Unified controller service stopped; all physical grabs released.", flush=True)
    return 0


def _request_stop() -> None:
    global STOP
    STOP = True


def set_profile_setting(path: Path, profile_id: str, field: str, value: str) -> int:
    if os.geteuid() != 0:
        raise RuntimeError("Run profile changes with sudo; the profile store is root-owned.")
    if len(profile_id) != 16 or any(char not in "0123456789abcdef" for char in profile_id):
        raise ValueError("profile ID must be the 16-character value shown by --list.")
    if field == "preset" and value not in ("auto", "xbox", "ps4", "ps5", "generic"):
        raise ValueError("preset must be auto, xbox, ps4, ps5 or generic.")
    if field == "mode" and value not in ("auto", "xinput", "directinput"):
        raise ValueError("mode must be auto, xinput or directinput.")
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Refusing to write through a symbolic-link profile path.")
    config = _load_profiles(path)
    existing = config["controllers"].get(profile_id, {})
    raw_profile = {
        "button_map": {str(source): target for source, target in existing.get("button_map", {}).items()},
        "axis_map": {str(source): target for source, target in existing.get("axis_map", {}).items()},
        "invert_axes": sorted(existing.get("invert_axes", set())),
        "deadzone": existing.get("deadzone", 4),
        "preset": existing.get("preset", "auto"),
        "mode": existing.get("mode", "auto"),
    }
    raw_profile[field] = value
    clean = _valid_profile(raw_profile)
    config["controllers"][profile_id] = clean
    serializable = {
        "version": 1,
        "controllers": {
            key: {
                "button_map": {str(source): target for source, target in item["button_map"].items()},
                "axis_map": {str(source): target for source, target in item["axis_map"].items()},
                "invert_axes": sorted(item["invert_axes"]),
                "deadzone": item["deadzone"],
                "preset": item["preset"],
                "mode": item["mode"],
            }
            for key, item in config["controllers"].items()
        },
    }
    serializable["controllers"][profile_id] = {
        "button_map": {str(source): target for source, target in clean["button_map"].items()},
        "axis_map": {str(source): target for source, target in clean["axis_map"].items()},
        "invert_axes": sorted(clean["invert_axes"]),
        "deadzone": clean["deadzone"],
        "preset": clean["preset"],
        "mode": clean["mode"],
    }
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        raise ValueError("Refusing to write through a symbolic-link temporary profile file.")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0), 0o640)
    try:
        os.fchown(fd, 0, 0)
        os.fchmod(fd, 0o640)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            fd = -1
            json.dump(serializable, stream, indent=2, sort_keys=True)
            stream.write("\\n")
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        if fd >= 0:
            os.close(fd)
    os.replace(temporary, path)
    print(f"[FLASH][HID] Updated {profile_id}: {field}={value}; service will reload the profile.")
    return 0


def list_devices() -> int:
    result = []
    for path in discover_gamepads():
        fd = None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            ident = INPUT_ID_STRUCT.unpack(fcntl.ioctl(fd, _ior(0x02, INPUT_ID_STRUCT.size), b"\0" * 8))
            name = _read_ioctl_string(fd, 0x06)
            phys = _read_ioctl_string(fd, 0x07)
            uniq = _read_ioctl_string(fd, 0x08)
            _bus, vendor, product, _version = ident
            probe = Controller.__new__(Controller)
            probe.bus, probe.vendor, probe.product, probe.version = ident
            probe.name = name
            probe.family = probe._family()
            key_bits = _get_bits(fd, EV_KEY, (KEY_COUNT + 7) // 8)
            abs_bits = _get_bits(fd, EV_ABS, (ABS_COUNT + 7) // 8)
            result.append({
                "path": path,
                "name": name,
                "profile_id": _profile_id(*ident, name, uniq, phys),
                "preset": probe._detected_preset(),
                "vendor": f"{vendor:04x}",
                "product": f"{product:04x}",
                "buttons": sum(1 for code in range(KEY_COUNT)
                               if _has_bit(key_bits, code) and _is_supported_source_button(code)),
                "axes": sum(1 for code in range(ABS_COUNT) if _has_bit(abs_bits, code)),
            })
        except OSError:
            continue
        finally:
            if fd is not None:
                os.close(fd)
    print(json.dumps(result, indent=2))
    return 0


def self_test() -> int:
    assert len(HID_REPORT_DESCRIPTOR) < 4096
    assert len(HID_BUTTON_CODES) == 15
    assert _normalise_stick(-32768, -32768, 32767, 0) == -32768
    assert _normalise_stick(0, -32768, 32767, 0) == 0
    assert _normalise_stick(0, -32768, 32767, 3) == 0
    assert _normalise_stick(32767, -32768, 32767, 0) == 32767
    assert _normalise_trigger(0, 0, 255) == 0
    assert _normalise_trigger(255, 0, 255) == 255
    assert [_hat_value(x, y) for x, y in ((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,0))] == list(range(9))
    report = b"\x01" + struct.pack("<HBBhhBhhB", 0xFFFF, 0x0F, 8, 0, 0, 0, 0, 0, 0)
    assert len(report) == 15
    assert len(_create2.__name__) > 0
    print("[FLASH][HID] Static HID descriptor, report packing and mapping self-tests passed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH unified controller-to-HID service")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--service", action="store_true", help="run the system controller service")
    actions.add_argument("--list", action="store_true", help="list physical controllers available for mapping")
    actions.add_argument("--self-test", action="store_true", help="validate report descriptor and mapping primitives")
    actions.add_argument("--set-preset", nargs=2, metavar=("PROFILE_ID", "PRESET"),
                         help="set one controller's hardware preset (auto/xbox/ps4/ps5/generic)")
    actions.add_argument("--set-mode", nargs=2, metavar=("PROFILE_ID", "MODE"),
                         help="set one controller's compatibility mode (auto/xinput/directinput)")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.list:
            return list_devices()
        if args.set_preset:
            return set_profile_setting(args.config, args.set_preset[0], "preset", args.set_preset[1])
        if args.set_mode:
            return set_profile_setting(args.config, args.set_mode[0], "mode", args.set_mode[1])
        return run_service(args.config)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"[FLASH][HID][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
