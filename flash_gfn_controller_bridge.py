#!/usr/bin/env python3
# FLASH_GFN_CONTROLLER_BRIDGE_V1
"""Forward Linux joystick-class evdev input through a virtual Xbox-compatible uinput device.

The bridge is opt-in. It grabs only devices that expose joystick button and axis
capabilities, forwards EV_KEY/EV_ABS frames, and never handles keyboards or mice.
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import select
import signal
import threading
import time
from pathlib import Path
from typing import Any

LOG = logging.getLogger("flash-gfn-gamepad-bridge")

EV_SYN = 0
EV_KEY = 1
EV_ABS = 3
SYN_REPORT = 0
BTN_JOYSTICK_START = 0x120
BTN_THUMBR = 0x13E
ABS_STICK_PAIRS = ((0, 1), (3, 4), (16, 17))  # X/Y, RX/RY, HAT0X/HAT0Y
BRIDGE_NAME_PREFIX = "FLASH GeForce NOW Gamepad Bridge"
BRIDGE_PHYS_PREFIX = "flash-gfn-gamepad-bridge"
XBOX_COMPAT_VENDOR = 0x045E
XBOX_COMPAT_PRODUCT = 0x028E


def _device_capabilities(device: Any) -> dict[int, list[int]]:
    try:
        raw = device.capabilities(absinfo=False)
    except TypeError:
        raw = device.capabilities()
    return {int(event_type): [int(code) for code in codes] for event_type, codes in raw.items()}


def is_gamepad_device(device: Any) -> bool:
    """Return true only for devices with a joystick-like axis pair and gamepad buttons."""
    try:
        capabilities = _device_capabilities(device)
    except (OSError, ValueError, TypeError):
        return False
    keys = set(capabilities.get(EV_KEY, []))
    axes = set(capabilities.get(EV_ABS, []))
    has_axis_pair = any(x_axis in axes and y_axis in axes for x_axis, y_axis in ABS_STICK_PAIRS)
    has_gamepad_buttons = any(BTN_JOYSTICK_START <= code <= BTN_THUMBR for code in keys)
    return has_axis_pair and has_gamepad_buttons


def is_bridge_device(device: Any) -> bool:
    """Prevent re-opening the bridge's own virtual gamepads."""
    name = str(getattr(device, "name", "") or "")
    phys = str(getattr(device, "phys", "") or "")
    return name.startswith(BRIDGE_NAME_PREFIX) or phys.startswith(BRIDGE_PHYS_PREFIX)


def bridge_device_name(source_name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9 ._()+-]", "", source_name).strip()
    return f"{BRIDGE_NAME_PREFIX} - {clean[:40] or 'Controller'}"


def forward_event(virtual: Any, event: Any) -> bool:
    """Forward one evdev event; return true when an input frame was emitted."""
    if isinstance(event, tuple):
        event_type, code, value = event
    else:
        event_type, code, value = event.type, event.code, event.value
    if event_type in (EV_KEY, EV_ABS):
        virtual.write(event_type, code, value)
        return True
    if event_type == EV_SYN and code == SYN_REPORT:
        virtual.syn()
        return True
    return False


def list_gamepads() -> list[dict[str, Any]]:
    """Read-only inventory of joystick-class event devices."""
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
                    found.append({
                        "path": str(path),
                        "name": str(device.name),
                        "vendor": f"{int(device.info.vendor):04x}",
                        "product": f"{int(device.info.product):04x}",
                    })
            finally:
                device.close()
        except (OSError, AttributeError, TypeError, ValueError):
            continue
    return found


def _bridge_one(path: str, stop_event: threading.Event) -> None:
    try:
        from evdev import InputDevice, UInput, ecodes
    except ImportError as exc:
        raise RuntimeError("python3-evdev is not installed; run the FLASH controller bridge installer.") from exc

    source = None
    virtual = None
    grabbed = False
    try:
        source = InputDevice(path)
        if not is_gamepad_device(source) or is_bridge_device(source):
            return
        virtual = UInput.from_device(
            source,
            name=bridge_device_name(str(source.name)),
            vendor=XBOX_COMPAT_VENDOR,
            product=XBOX_COMPAT_PRODUCT,
            version=1,
            bustype=getattr(ecodes, "BUS_USB", 0x03),
            phys=f"{BRIDGE_PHYS_PREFIX}/{Path(path).name}",
        )
        # Exclusive grab prevents the physical and virtual device being delivered
        # twice to the same game. All events are re-emitted by the virtual pad.
        source.grab()
        grabbed = True
        LOG.info("Bridging %s (%s) as %s", source.name, path, virtual.name)
        while not stop_event.is_set():
            readable, _, _ = select.select([source.fd], [], [], 0.25)
            if not readable:
                continue
            for event in source.read():
                forward_event(virtual, event)
    except (OSError, PermissionError) as exc:
        LOG.info("Controller %s disconnected or could not be bridged: %s", path, exc)
    finally:
        if source is not None:
            if grabbed:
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


def run_service(poll_seconds: float = 1.5) -> None:
    """Monitor hot-plugged gamepads and create one virtual pass-through per device."""
    if os.geteuid() != 0:
        raise RuntimeError("The controller bridge service must run as root; use the provided installer.")
    if not Path("/dev/uinput").exists():
        raise RuntimeError("/dev/uinput is missing. Load the kernel uinput module: sudo modprobe uinput")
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
    LOG.info("FLASH controller bridge service started; waiting for joystick devices.")

    while not stop_event.is_set():
        for path in evdev_list_devices():
            path = str(path)
            worker = workers.get(path)
            if worker is not None and worker.is_alive():
                continue
            try:
                probe = InputDevice(path)
                try:
                    eligible = is_gamepad_device(probe) and not is_bridge_device(probe)
                finally:
                    probe.close()
            except (OSError, AttributeError, TypeError, ValueError):
                continue
            if not eligible:
                continue
            thread = threading.Thread(
                target=_bridge_one,
                args=(path, stop_event),
                name=f"flash-gfn-pad-{Path(path).name}",
                daemon=True,
            )
            workers[path] = thread
            thread.start()
        stop_event.wait(max(0.25, min(float(poll_seconds), 10.0)))

    LOG.info("Stopping controller bridges.")
    for worker in workers.values():
        worker.join(timeout=2.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Linux evdev-to-uinput gamepad compatibility bridge")
    parser.add_argument("--list", action="store_true", help="list joystick-class Linux input devices without changing them")
    parser.add_argument("--service", action="store_true", help="run the privileged hot-plug bridge service")
    parser.add_argument("--poll-seconds", type=float, default=1.5)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="[FLASH][GAMEPAD] %(levelname)s %(message)s")
    try:
        if args.list:
            devices = list_gamepads()
            if not devices:
                print("No joystick-class evdev devices found.")
            for item in devices:
                print(f"{item['path']}: {item['name']} (VID:PID {item['vendor']}:{item['product']})")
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
