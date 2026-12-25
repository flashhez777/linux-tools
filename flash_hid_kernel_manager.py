#!/usr/bin/env python3
# FLASH_HID_KERNEL_MANAGER_V1
"""Load Linux input/HID support and identify connected USB/Bluetooth gamepads.

The Linux kernel remains responsible for binding hardware drivers. This manager
loads the generic transport/input interfaces and available vendor modules,
records the driver actually bound in sysfs, and refreshes the inventory on
kernel USB/HID/input hot-plug events. It never unbinds or force-rebinds devices.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

MARKER = "FLASH_HID_KERNEL_MANAGER_V1"
DEVICE_NAME = "FLASH GeForce NOW HID Controller"
KERNEL_GAMEPAD_NAME = "FLASH Steam Input Compatible Xbox 360 Gamepad"
SYS_INPUT_ROOT = Path("/sys/class/input")
SYS_USB_ROOT = Path("/sys/bus/usb/devices")
SYS_MODULE_ROOT = Path("/sys/module")
PROC_HANDLERS = Path("/proc/bus/input/handlers")
UHID_DEVICE = Path("/dev/uhid")
RUN_DIRECTORY = Path("/run/flash-hid-kernel-manager")
STATUS_FILE = RUN_DIRECTORY / "status.json"
NETLINK_KOBJECT_UEVENT = 15
UEVENT_GROUP = 1

# These interfaces are required by the FLASH UHID-to-evdev pipeline.
REQUIRED_MODULES = ("evdev", "joydev")
# UHID is optional: the native FLASH input-core driver does not require it.
# Generic HID/USB modules are also optional on systems where they are built in
# or where the matching transport is not installed.
BASE_OPTIONAL_MODULES = ("uhid", "usbhid", "hid_generic")
VENDOR_MODULES = {
    "xbox": ("xpad", "hid_microsoft"),
    "sony": ("hid_sony", "hid_playstation"),
    "nintendo": ("hid_nintendo",),
}
ALLOWED_MODULES = frozenset(
    (*REQUIRED_MODULES, *BASE_OPTIONAL_MODULES,
     *(module for values in VENDOR_MODULES.values() for module in values))
)
MODULE_HINTS = {
    "uhid": "CONFIG_UHID",
    "evdev": "CONFIG_INPUT_EVDEV",
    "joydev": "CONFIG_INPUT_JOYDEV",
}
BUS_NAMES = {
    0x01: "PCI",
    0x03: "USB",
    0x05: "Bluetooth",
    0x06: "Virtual",
    0x11: "i8042",
}
BTN_GAMEPAD = 0x130
GAMEPAD_BUTTON_RANGE = range(0x100, 0x160)
GAMEPAD_AXES = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, *range(16, 24))
STOP = False


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except (OSError, UnicodeError):
        return ""


def _hex_id(path: Path) -> int:
    value = _read(path)
    try:
        return int(value, 16) if value else 0
    except ValueError:
        return 0


def _parse_hex_bitmap(value: str) -> int:
    """Parse sysfs bitmap words, which are printed most-significant word first."""
    words = value.split()
    if not words or any(re.fullmatch(r"[0-9a-fA-F]+", word) is None for word in words):
        return 0
    try:
        return int("".join(words), 16)
    except ValueError:
        return 0


def _has_bit(bitmap: int, code: int) -> bool:
    return code >= 0 and bool(bitmap & (1 << code))


def _is_gamepad_capability(key_bits: int, abs_bits: int) -> bool:
    has_axes = any(_has_bit(abs_bits, code) for code in GAMEPAD_AXES)
    if not has_axes:
        return False
    if _has_bit(key_bits, BTN_GAMEPAD):
        return True
    button_count = sum(_has_bit(key_bits, code) for code in GAMEPAD_BUTTON_RANGE)
    return button_count >= 4


def controller_family(name: str, vendor: int) -> str:
    lowered = name.casefold()
    if vendor == 0x054C or any(word in lowered for word in ("dualshock", "dualsense", "playstation")):
        return "sony"
    if vendor == 0x057E or any(word in lowered for word in ("nintendo", "switch pro", "joy-con")):
        return "nintendo"
    if vendor == 0x045E or any(word in lowered for word in ("xbox", "xinput", "microsoft")):
        return "xbox"
    return "generic"


def _usb_identity(device_path: Path) -> dict[str, Any]:
    for ancestor in (device_path, *device_path.parents):
        vendor_text = _read(ancestor / "idVendor")
        product_text = _read(ancestor / "idProduct")
        if not vendor_text or not product_text:
            continue
        try:
            vendor = int(vendor_text, 16)
            product = int(product_text, 16)
        except ValueError:
            continue
        return {
            "vendor_id": vendor,
            "product_id": product,
            "vendor_hex": f"{vendor:04x}",
            "product_hex": f"{product:04x}",
            "manufacturer": _read(ancestor / "manufacturer"),
            "product_name": _read(ancestor / "product"),
            "usb_device_path": str(ancestor),
        }
    return {}



def discover_usb_devices(usb_root: Path = SYS_USB_ROOT) -> list[dict[str, Any]]:
    """Inventory USB devices and their kernel-provided modaliases.

    USB IDs are read before input-device creation, so a supported vendor
    module can be loaded before udev's coldplug pass binds the interface.
    Serial numbers and other per-unit identifiers are intentionally omitted.
    """
    found: list[dict[str, Any]] = []
    try:
        entries = sorted(usb_root.iterdir())
    except OSError:
        return found

    for device_path in entries:
        identity = _usb_identity(device_path)
        modalias = _read(device_path / "modalias")
        if not identity or not modalias:
            continue
        found.append({
            "bus": "USB",
            "bus_type": 0x03,
            "vendor_id": identity["vendor_id"],
            "product_id": identity["product_id"],
            "vendor_hex": identity["vendor_hex"],
            "product_hex": identity["product_hex"],
            "manufacturer": identity["manufacturer"],
            "product_name": identity["product_name"],
            "modalias": modalias,
            "sysfs_path": identity["usb_device_path"],
        })
    return found


USB_DRIVER_ALLOWLIST = frozenset({
    "xpad",
    "hid_microsoft",
    "hid_sony",
    "hid_playstation",
    "hid_nintendo",
})


def resolve_usb_driver_modules(
    usb_devices: list[dict[str, Any]],
    *,
    modprobe_path: str,
    runner: Callable[..., Any] = subprocess.run,
) -> tuple[str, ...]:
    """Resolve USB modaliases using kmod, then retain only approved gamepad drivers."""
    resolved: list[str] = []
    for device in usb_devices:
        modalias = str(device.get("modalias", ""))
        if not modalias or len(modalias) > 512 or any(char.isspace() for char in modalias):
            continue
        try:
            completed = runner(
                [modprobe_path, "--resolve-alias", modalias],
                check=False,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if completed.returncode != 0:
            continue
        for module in (completed.stdout or "").split():
            if module in USB_DRIVER_ALLOWLIST:
                resolved.append(module)
    return tuple(dict.fromkeys(resolved))


def _bound_driver(device_path: Path) -> tuple[str, str]:
    for ancestor in (device_path, *device_path.parents):
        driver_link = ancestor / "driver"
        if not driver_link.is_symlink():
            continue
        try:
            driver_path = driver_link.resolve(strict=True)
        except OSError:
            continue
        module_link = driver_path / "module"
        module_name = ""
        if module_link.is_symlink():
            try:
                module_name = module_link.resolve(strict=True).name
            except OSError:
                pass
        return driver_path.name, module_name
    return "", ""


def _matching_js_nodes(device_path: Path, input_root: Path) -> list[str]:
    result: list[str] = []
    for js_path in sorted(input_root.glob("js*")):
        try:
            js_device = (js_path / "device").resolve(strict=True)
        except OSError:
            continue
        if js_device == device_path:
            result.append(f"/dev/input/{js_path.name}")
    return result


def _controller_modules(controller: dict[str, Any]) -> tuple[str, ...]:
    modules = list(BASE_OPTIONAL_MODULES)
    if controller.get("bus_type") == 0x03:
        modules.append("usbhid")
    modules.extend(VENDOR_MODULES.get(str(controller.get("family", "generic")), ()))
    return tuple(dict.fromkeys(module for module in modules if module in ALLOWED_MODULES))


def discover_gamepads(input_root: Path = SYS_INPUT_ROOT) -> list[dict[str, Any]]:
    """Identify physical gamepads from Linux input capabilities and sysfs ancestry."""
    found: list[dict[str, Any]] = []
    for event_path in sorted(input_root.glob("event*")):
        if not re.fullmatch(r"event[0-9]+", event_path.name):
            continue
        try:
            device_path = (event_path / "device").resolve(strict=True)
        except OSError:
            continue

        name = _read(device_path / "name") or _read(event_path / "device" / "name")
        if not name or name in {DEVICE_NAME, KERNEL_GAMEPAD_NAME} or name.startswith("FLASH GeForce NOW HID"):
            continue

        key_bits = _parse_hex_bitmap(_read(device_path / "capabilities" / "key"))
        abs_bits = _parse_hex_bitmap(_read(device_path / "capabilities" / "abs"))
        if not _is_gamepad_capability(key_bits, abs_bits):
            continue

        id_root = device_path / "id"
        bus_type = _hex_id(id_root / "bustype")
        input_vendor = _hex_id(id_root / "vendor")
        input_product = _hex_id(id_root / "product")
        input_version = _hex_id(id_root / "version")
        usb = _usb_identity(device_path)
        vendor = usb.get("vendor_id", input_vendor)
        product = usb.get("product_id", input_product)
        family = controller_family(name, vendor)
        driver, driver_module = _bound_driver(device_path)

        record: dict[str, Any] = {
            "name": name,
            "family": family,
            "bus": BUS_NAMES.get(bus_type, f"unknown-0x{bus_type:02x}"),
            "bus_type": bus_type,
            "vendor_id": vendor,
            "product_id": product,
            "vendor_hex": f"{vendor:04x}",
            "product_hex": f"{product:04x}",
            "input_vendor_id": input_vendor,
            "input_product_id": input_product,
            "input_version": input_version,
            "event_node": f"/dev/input/{event_path.name}",
            "js_nodes": _matching_js_nodes(device_path, input_root),
            "kernel_driver": driver or "unbound/unknown",
            "kernel_module": driver_module or "built-in/unknown",
        }
        if usb:
            record["usb"] = {
                "vendor_id": usb["vendor_id"],
                "product_id": usb["product_id"],
                "vendor_hex": usb["vendor_hex"],
                "product_hex": usb["product_hex"],
                "manufacturer": usb["manufacturer"],
                "product_name": usb["product_name"],
            }
        found.append(record)
    return found


def _module_is_loaded(name: str, module_root: Path) -> bool:
    return (module_root / name.replace("-", "_")).exists()


def load_kernel_modules(
    controllers: list[dict[str, Any]],
    *,
    usb_devices: list[dict[str, Any]] | None = None,
    module_root: Path = SYS_MODULE_ROOT,
    modprobe_path: str | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, str]:
    """Load required input interfaces and available driver modules by safe name."""
    requested = list(REQUIRED_MODULES)
    requested.extend(BASE_OPTIONAL_MODULES)
    for module in resolve_usb_driver_modules(
        usb_devices or [],
        modprobe_path=modprobe_path or shutil.which("modprobe") or "/usr/sbin/modprobe",
        runner=runner,
    ):
        requested.append(module)
    for controller in controllers:
        requested.extend(_controller_modules(controller))
    ordered = tuple(dict.fromkeys(requested))
    if any(module not in ALLOWED_MODULES for module in ordered):
        raise ValueError("Refusing to load a module outside the FLASH HID allowlist.")

    modprobe = modprobe_path or shutil.which("modprobe") or "/usr/sbin/modprobe"
    result: dict[str, str] = {}
    for module in ordered:
        if _module_is_loaded(module, module_root):
            result[module] = "already-loaded-or-built-in"
            continue
        try:
            completed = runner(
                [modprobe, module],
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            if _module_is_loaded(module, module_root):
                result[module] = "already-loaded-or-built-in"
                continue
            if module in REQUIRED_MODULES:
                hint = MODULE_HINTS.get(module, "the matching kernel configuration option")
                raise RuntimeError(f"Required kernel module {module} could not be loaded ({hint}): {exc}") from exc
            result[module] = "unavailable"
            continue

        if completed.returncode == 0 or _module_is_loaded(module, module_root):
            result[module] = "loaded"
        elif module in REQUIRED_MODULES:
            hint = MODULE_HINTS.get(module, "the matching kernel configuration option")
            detail = (completed.stderr or completed.stdout or "modprobe returned a failure status").strip()
            raise RuntimeError(f"Required kernel module {module} could not be loaded ({hint}): {detail}")
        else:
            result[module] = "unavailable"
    return result


def _input_handler_status(path: Path = PROC_HANDLERS) -> dict[str, bool]:
    lines = _read(path).splitlines()
    return {
        "evdev": any(re.search(r"\bName=evdev\b", line) for line in lines),
        "joydev": any(re.search(r"\bName=joydev\b", line) for line in lines),
    }


def _write_status(report: dict[str, Any], run_directory: Path = RUN_DIRECTORY) -> None:
    run_directory.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".status-", suffix=".json", dir=run_directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary_name, 0o644)
        os.replace(temporary_name, run_directory / "status.json")
    finally:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass


def synchronize(
    *,
    input_root: Path = SYS_INPUT_ROOT,
    module_root: Path = SYS_MODULE_ROOT,
    handlers_path: Path = PROC_HANDLERS,
    usb_root: Path = SYS_USB_ROOT,
    uhid_path: Path = UHID_DEVICE,
    run_directory: Path = RUN_DIRECTORY,
    modprobe_path: str | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    usb_devices = discover_usb_devices(usb_root)
    controllers = discover_gamepads(input_root)
    modules = load_kernel_modules(
        controllers,
        usb_devices=usb_devices,
        module_root=module_root,
        modprobe_path=modprobe_path,
        runner=runner,
    )
    settle = shutil.which("udevadm")
    if settle:
        try:
            runner([settle, "settle", "--timeout=5"], check=False, capture_output=True, text=True, timeout=7)
        except (OSError, subprocess.SubprocessError):
            pass
    # Vendor modules may have bound devices during the udev settle above.
    # Re-read input capabilities only after the driver load/bind opportunity.
    controllers = discover_gamepads(input_root)
    handlers = _input_handler_status(handlers_path)
    uhid_present = uhid_path.exists()
    kernel_gamepad_loaded = (module_root / "flash_gfn_gamepad").exists()
    required_ok = all(modules.get(name) != "unavailable" for name in REQUIRED_MODULES)
    controller_route_ready = kernel_gamepad_loaded or uhid_present
    report: dict[str, Any] = {
        "schema": 1,
        "manager": MARKER,
        "generated_at": int(time.time()),
        "kernel_release": platform.release(),
        "ready": bool(required_ok and handlers["evdev"] and handlers["joydev"] and controller_route_ready),
        "uhid_device": uhid_present,
        "flash_kernel_gamepad_loaded": kernel_gamepad_loaded,
        "controller_route": "kernel" if kernel_gamepad_loaded else ("uhid" if uhid_present else "none"),
        "input_handlers": handlers,
        "modules": modules,
        "usb_device_count": len(usb_devices),
        "usb_devices": usb_devices,
        "controller_count": len(controllers),
        "controllers": controllers,
        "notes": [
            "The Linux kernel and udev modalias matching remain responsible for native device-driver binding.",
            "No device is unbound, force-rebound, or assigned a driver by this manager.",
            "Controller serial numbers are not collected or written to the status report.",
        ],
    }
    _write_status(report, run_directory)
    return report


def _print_report(report: dict[str, Any]) -> None:
    print(json.dumps(report, indent=2, sort_keys=True))
    for controller in report.get("controllers", []):
        print(
            "[FLASH][KERNEL][GAMEPAD] "
            f"{controller.get('bus')} {controller.get('vendor_hex')}:{controller.get('product_hex')} "
            f"{controller.get('family')} {controller.get('name')} "
            f"driver={controller.get('kernel_driver')} "
            f"event={controller.get('event_node')}",
            flush=True,
        )


def _event_details(payload: bytes) -> tuple[str, str]:
    fields = payload.split(b"\0")
    values: dict[str, str] = {}
    first = fields[0].decode("utf-8", "replace") if fields else ""
    for field in fields:
        if b"=" not in field:
            continue
        key, value = field.split(b"=", 1)
        values[key.decode("ascii", "ignore")] = value.decode("utf-8", "replace")
    action = values.get("ACTION") or first.partition("@")[0]
    return action, values.get("SUBSYSTEM", "")


def _settle_udev() -> None:
    executable = shutil.which("udevadm")
    if not executable:
        time.sleep(0.25)
        return
    try:
        subprocess.run(
            [executable, "settle", "--timeout=5"],
            check=False,
            capture_output=True,
            text=True,
            timeout=7,
        )
    except (OSError, subprocess.SubprocessError):
        time.sleep(0.25)


def _notify_systemd(message: str) -> None:
    """Send a systemd readiness/status datagram when launched as a notify unit."""
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return
    if address.startswith("@"):
        address = "\0" + address[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notifier:
        notifier.sendto(message.encode("utf-8"), address)


def run_service() -> int:
    global STOP
    if os.geteuid() != 0:
        raise RuntimeError("The kernel HID manager service must run as root.")
    sock = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, NETLINK_KOBJECT_UEVENT)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
        sock.bind((os.getpid(), UEVENT_GROUP))
        sock.settimeout(1.0)

        def stop_handler(_signum: int, _frame: Any) -> None:
            global STOP
            STOP = True

        signal.signal(signal.SIGTERM, stop_handler)
        signal.signal(signal.SIGINT, stop_handler)
        report = synchronize()
        _print_report(report)
        _notify_systemd(f"READY=1\nSTATUS=HID manager ready={report['ready']} controllers={report['controller_count']}")
        print("[FLASH][KERNEL][INFO] Monitoring Linux USB/HID/input hot-plug events.", flush=True)
        last_sync = time.monotonic()

        while not STOP:
            try:
                payload = sock.recv(65536)
            except socket.timeout:
                if time.monotonic() - last_sync >= 30:
                    report = synchronize()
                    last_sync = time.monotonic()
                    print(
                        f"[FLASH][KERNEL][INFO] Heartbeat: ready={report['ready']} "
                        f"controllers={report['controller_count']}",
                        flush=True,
                    )
                continue
            except OSError:
                if STOP:
                    break
                raise

            action, subsystem = _event_details(payload)
            if action not in {"add", "remove", "change", "bind", "unbind"}:
                continue
            if subsystem not in {"usb", "hid", "input"}:
                continue

            # Coalesce a burst of related USB/HID/input events into one rescan.
            deadline = time.monotonic() + 0.25
            while not STOP and time.monotonic() < deadline:
                sock.settimeout(max(0.01, deadline - time.monotonic()))
                try:
                    pending = sock.recv(65536)
                except socket.timeout:
                    break
                pending_action, pending_subsystem = _event_details(pending)
                if pending_action in {"add", "remove", "change", "bind", "unbind"} and pending_subsystem in {"usb", "hid", "input"}:
                    deadline = time.monotonic() + 0.25

            sock.settimeout(1.0)
            if STOP:
                break
            _settle_udev()
            report = synchronize()
            last_sync = time.monotonic()
            print(
                f"[FLASH][KERNEL][INFO] Hot-plug rescan: action={action} subsystem={subsystem} "
                f"ready={report['ready']} controllers={report['controller_count']}",
                flush=True,
            )
            for controller in report.get("controllers", []):
                print(
                    "[FLASH][KERNEL][GAMEPAD] "
                    f"{controller['bus']} {controller['vendor_hex']}:{controller['product_hex']} "
                    f"{controller['family']} {controller['name']} "
                    f"driver={controller['kernel_driver']} event={controller['event_node']}",
                    flush=True,
                )
        return 0
    finally:
        sock.close()
        try:
            (RUN_DIRECTORY / "status.json").unlink()
        except FileNotFoundError:
            pass


def self_test() -> None:
    key_bits = (1 << BTN_GAMEPAD) | (1 << 0x131) | (1 << 0x133) | (1 << 0x134)
    abs_bits = (1 << 0) | (1 << 1)
    if not _is_gamepad_capability(key_bits, abs_bits):
        raise RuntimeError("standard gamepad capability detection failed")
    if _is_gamepad_capability(key_bits, 0):
        raise RuntimeError("keyboard-only capability set was misidentified as a gamepad")
    if controller_family("Wireless Controller", 0x054C) != "sony":
        raise RuntimeError("Sony controller identification failed")
    if "xpad" not in VENDOR_MODULES["xbox"] or "hid_playstation" not in VENDOR_MODULES["sony"]:
        raise RuntimeError("vendor kernel-driver module map is incomplete")
    if _parse_hex_bitmap(f"{1:016x} {2:016x}") != (1 << 64) | 2:
        raise RuntimeError("sysfs capability bitmap parsing failed")
    print("[FLASH][KERNEL][OK] HID manager identification and module-map self-test passed.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Linux USB/HID/gamepad kernel manager")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--service", action="store_true", help="run the privileged kernel/udev hot-plug manager")
    action.add_argument("--scan", action="store_true", help="load required support modules and refresh hardware identification")
    action.add_argument("--status", action="store_true", help="print the last manager status report")
    action.add_argument("--self-test", action="store_true", help="test capability parsing and controller identification")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            self_test()
            return 0
        if args.status:
            if not STATUS_FILE.is_file():
                print("[FLASH][KERNEL][WARN] No live kernel-manager report; service is stopped or has not initialized.", file=sys.stderr)
                return 1
            report = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
            _print_report(report)
            return 0 if report.get("ready") else 1
        if args.scan:
            if os.geteuid() != 0:
                raise RuntimeError("Run --scan with sudo so the required kernel modules can be loaded.")
            report = synchronize()
            _print_report(report)
            return 0 if report.get("ready") else 1
        return run_service()
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"[FLASH][KERNEL][ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
