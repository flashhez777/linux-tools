#!/usr/bin/env python3
# FLASH_GFN_CONTROLLER_BRIDGE_V1
"""Low-latency Linux evdev -> canonical Xbox-compatible uinput gamepad bridge.

The mapping follows the Linux gamepad specification and normalizes every
absolute axis from the physical device's AbsInfo range. It deliberately does
not synthesize keyboard or mouse events.
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import signal
import threading
from pathlib import Path
from typing import Any

LOG = logging.getLogger("flash-gfn-gamepad-bridge")

EV_SYN = 0
EV_KEY = 1
EV_ABS = 3
SYN_REPORT = 0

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
    excluded_name = bool(re.search(r"keyboard|mouse|touchpad|trackpad|touch screen", str(getattr(device, "name", "") or ""), re.I))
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


def is_bridge_device(device: Any) -> bool:
    """Prevent re-opening the bridge's own virtual gamepads."""
    name = str(getattr(device, "name", "") or "")
    phys = str(getattr(device, "phys", "") or "")
    return name.startswith(BRIDGE_NAME_PREFIX) or phys.startswith(BRIDGE_PHYS_PREFIX)


def bridge_device_name(source_name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9 ._()+-]", "", source_name).strip()
    return f"{BRIDGE_NAME_PREFIX} - {clean[:40] or 'Controller'}"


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
    """Translate a physical evdev layout into one canonical virtual gamepad."""

    def __init__(self, device: Any):
        self.capabilities = _device_capabilities(device)
        self.source_axes = set(self.capabilities.get(EV_ABS, []))
        self.source_keys = set(self.capabilities.get(EV_KEY, []))
        self.axis_map: dict[int, tuple[int, str, int, int]] = {}
        self.button_map: dict[int, int] = {}
        self.extra_buttons: set[int] = set()
        self.absinfo: dict[int, tuple[int, int, int, int, int, int]] = {
            code: _read_absinfo(device, code) for code in self.source_axes
        }
        self._build_axes()
        self._build_buttons()

    def _map_axis(self, source: int, target: int, kind: str) -> None:
        info = self.absinfo[source]
        self.axis_map[source] = (target, kind, info[1], info[2])

    def _build_axes(self) -> None:
        # The Linux gamepad specification's primary and secondary stick pairs.
        if ABS_X in self.source_axes and ABS_Y in self.source_axes:
            self._map_axis(ABS_X, ABS_X, "stick")
            self._map_axis(ABS_Y, ABS_Y, "stick")
        if (
            ABS_Z in self.source_axes
            and ABS_RZ in self.source_axes
            and _looks_centered(self.absinfo[ABS_Z])
            and _looks_centered(self.absinfo[ABS_RZ])
        ):
            # Legacy DirectInput-style devices often use X/Y for the left stick
            # and Z/RZ for the right stick. This must run independently of the
            # primary X/Y mapping above, not as its mutually exclusive fallback.
            self._map_axis(ABS_Z, ABS_RX, "stick")
            self._map_axis(ABS_RZ, ABS_RY, "stick")

        if ABS_RX in self.source_axes and ABS_RY in self.source_axes:
            self._map_axis(ABS_RX, ABS_RX, "stick")
            self._map_axis(ABS_RY, ABS_RY, "stick")

        # Analog triggers: standard Z/RZ where available; otherwise use the
        # Linux gamepad HAT1 pressure axes or common GAS/BRAKE HID mappings.
        # A legacy centered Z/RZ right stick may coexist with separate triggers.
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

        # Canonical D-pad axes are retained separately from its digital buttons.
        for code in (ABS_HAT0X, ABS_HAT0Y):
            if code in self.source_axes:
                self._map_axis(code, code, "hat")

    def _build_buttons(self) -> None:
        for code in self.source_keys:
            if not _is_gamepad_button(code):
                continue
            if BTN_JOYSTICK_START <= code < BTN_GAMEPAD_START:
                target = BTN_TRIGGER_HAPPY1 + (code - BTN_JOYSTICK_START)
            elif 0x100 <= code <= 0x10F:
                target = BTN_TRIGGER_HAPPY1 + (code - 0x100)
            else:
                target = code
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
        target, kind, minimum, maximum = target_info
        if kind == "stick":
            mapped = normalize_stick_axis(value, minimum, maximum)
        elif kind == "trigger":
            mapped = normalize_trigger(value, minimum, maximum)
        else:
            mapped = normalize_hat(value, minimum, maximum)
        return EV_ABS, target, mapped

    def summary(self) -> str:
        mapped_axes = ", ".join(
            f"{source}->{target}:{kind}"
            for source, (target, kind, _minimum, _maximum) in sorted(self.axis_map.items())
        ) or "none"
        return f"axes [{mapped_axes}], buttons [{len(self.button_map)} mapped]"


class CompositeInputDevice:
    """Combine the capabilities of event nodes belonging to one physical HID pad."""

    def __init__(self, devices: list[Any]):
        if not devices:
            raise ValueError("A composite gamepad requires at least one source event node.")
        self.devices = devices
        self.name = str(getattr(devices[0], "name", "") or "FLASH composite gamepad")
        self.phys = str(getattr(devices[0], "phys", "") or "")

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


def list_gamepads() -> list[dict[str, Any]]:
    """Read-only inventory of gamepad-class event devices."""
    try:
        from evdev import InputDevice, list_devices as evdev_list_devices
    except ImportError as exc:
        raise RuntimeError("python3-evdev is not installed. Install it with: sudo apt install python3-evdev") from exc
    found: list[dict[str, Any]] = []
    for path in evdev_list_devices():
        try:
            device = InputDevice(path)
            try:
                if is_gamepad_device(device) and not is_bridge_device(device):
                    mapping = ControllerMapping(device)
                    found.append({
                        "path": str(path),
                        "name": str(device.name),
                        "vendor": f"{int(device.info.vendor):04x}",
                        "product": f"{int(device.info.product):04x}",
                        "mapping": mapping.summary(),
                    })
            finally:
                device.close()
        except (OSError, AttributeError, TypeError, ValueError):
            continue
    return found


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


def _bridge_group(paths: list[str], stop_event: threading.Event) -> None:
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
        mapping = ControllerMapping(composite)
        virtual = _make_virtual_device(sources[0], paths[0], mapping)

        # Grab every event node only after the combined output device exists.
        # If any node cannot be grabbed, release the others and skip the group.
        for source in sources:
            source.grab()
            grabbed.append(source)

        poller = poll()
        by_fd = {}
        for source in sources:
            poller.register(source.fd, POLLIN | POLLERR | POLLHUP)
            by_fd[source.fd] = source

        LOG.info(
            "Bridging %d event node(s) for %s as %s; %s",
            len(sources), composite.name, virtual.name, mapping.summary(),
        )
        while not stop_event.is_set():
            # A ready file descriptor wakes this worker immediately. This timeout
            # is only for service shutdown; there is no per-frame sleep/debounce.
            ready = poller.poll(1000)
            for fd, mask in ready:
                if mask & (POLLERR | POLLHUP):
                    raise OSError(f"Controller event node {fd} disconnected.")
                source = by_fd.get(fd)
                if source is None or not mask & POLLIN:
                    continue
                for event in source.read():
                    forward_event(virtual, event, mapping)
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


def run_service(poll_seconds: float = 0.5) -> None:
    """Monitor hot-plugged gamepads and bridge all event nodes per physical HID pad."""
    if os.geteuid() != 0:
        raise RuntimeError("The controller bridge service must run as root; use the provided installer.")
    if not Path("/dev/uinput").exists():
        raise RuntimeError("The /dev/uinput node is missing. Load the kernel uinput module: sudo modprobe uinput")
    try:
        from evdev import InputDevice, list_devices as evdev_list_devices
    except ImportError as exc:
        raise RuntimeError("python3-evdev is missing. Run the FLASH controller bridge installer.") from exc

    stop_event = threading.Event()
    workers: dict[str, threading.Thread] = {}

    def stop_handler(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)
    LOG.info("FLASH controller bridge service started; hot-plug scan interval %.2fs.", poll_seconds)

    while not stop_event.is_set():
        groups: dict[str, list[str]] = {}
        for path in evdev_list_devices():
            path = str(path)
            try:
                probe = InputDevice(path)
                try:
                    eligible = is_gamepad_device(probe) and not is_bridge_device(probe)
                    if eligible:
                        key = controller_group_key(probe, path)
                        groups.setdefault(key, []).append(path)
                finally:
                    probe.close()
            except (OSError, AttributeError, TypeError, ValueError):
                continue

        for key, paths in groups.items():
            worker = workers.get(key)
            if worker is not None and worker.is_alive():
                continue
            thread = threading.Thread(
                target=_bridge_group,
                args=(paths, stop_event),
                name=f"flash-gfn-pad-{len(workers) + 1}",
                daemon=True,
            )
            workers[key] = thread
            thread.start()
        stop_event.wait(max(0.10, min(float(poll_seconds), 5.0)))

    LOG.info("Stopping controller bridges.")
    for worker in workers.values():
        worker.join(timeout=1.5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Linux evdev-to-uinput canonical Xbox-compatible gamepad bridge")
    parser.add_argument("--list", action="store_true", help="list recognized controllers and the mapping that will be applied")
    parser.add_argument("--service", action="store_true", help="run the privileged hot-plug bridge service")
    parser.add_argument("--poll-seconds", type=float, default=0.5, help="hot-plug scan interval (default: 0.5; input is event-driven)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="[FLASH][GAMEPAD] %(levelname)s %(message)s")
    try:
        if args.list:
            devices = list_gamepads()
            if not devices:
                print("No gamepad-class evdev devices found.")
            for item in devices:
                print(
                    f"{item['path']}: {item['name']} (VID:PID {item['vendor']}:{item['product']}) "
                    f"— {item['mapping']}"
                )
            return 0
        if args.service:
            run_service(args.poll_seconds)
            return 0
        parser.print_help()
        return 0
    except Exception as exc:
        LOG.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
