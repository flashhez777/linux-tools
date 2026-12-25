#!/usr/bin/env python3
"""Tests for FLASH's Linux HID kernel-module manager and USB/gamepad identification."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash_hid_kernel_manager.py"
SPEC = importlib.util.spec_from_file_location("flash_hid_kernel_manager", SCRIPT)
manager = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(manager)


def write(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


class KernelHidIdentificationTests(unittest.TestCase):
    def make_usb_gamepad(self, root: Path, *, vendor: str = "045e", product: str = "0b13",
                         name: str = "Xbox Wireless Controller") -> tuple[Path, Path]:
        usb_device = root / "devices" / "usb1" / "1-1"
        interface = usb_device / "1-1:1.0"
        hid_device = interface / f"0003:{vendor.upper()}:{product.upper()}.0001"
        input_device = hid_device / "input" / "input7"
        event_path = root / "class" / "input" / "event7"
        js_path = root / "class" / "input" / "js0"

        write(usb_device / "idVendor", vendor)
        write(usb_device / "idProduct", product)
        write(usb_device / "manufacturer", "Controller Manufacturer")
        write(usb_device / "product", name)
        write(input_device / "name", name)
        for key, value in (("bustype", "0003"), ("vendor", vendor), ("product", product), ("version", "0111")):
            write(input_device / "id" / key, value)

        key_bits = (1 << manager.BTN_GAMEPAD) | (1 << 0x131) | (1 << 0x133) | (1 << 0x134)
        abs_bits = (1 << 0) | (1 << 1) | (1 << 3) | (1 << 4)
        write(input_device / "capabilities" / "key", f"{key_bits:x}")
        write(input_device / "capabilities" / "abs", f"{abs_bits:x}")

        driver = root / "bus" / "usb" / "drivers" / "xpad"
        driver.mkdir(parents=True, exist_ok=True)
        interface.mkdir(parents=True, exist_ok=True)
        (interface / "driver").symlink_to(driver, target_is_directory=True)

        event_path.mkdir(parents=True)
        (event_path / "device").symlink_to(input_device, target_is_directory=True)
        js_path.mkdir(parents=True)
        (js_path / "device").symlink_to(input_device, target_is_directory=True)
        return event_path, input_device

    def test_identifies_xbox_usb_ids_and_actual_bound_kernel_driver(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys"
            self.make_usb_gamepad(root)
            found = manager.discover_gamepads(root / "class" / "input")

        self.assertEqual(len(found), 1)
        pad = found[0]
        self.assertEqual(pad["family"], "xbox")
        self.assertEqual(pad["bus"], "USB")
        self.assertEqual(pad["vendor_hex"], "045e")
        self.assertEqual(pad["product_hex"], "0b13")
        self.assertEqual(pad["kernel_driver"], "xpad")
        self.assertEqual(pad["event_node"], "/dev/input/event7")
        self.assertEqual(pad["js_nodes"], ["/dev/input/js0"])
        self.assertNotIn("serial", pad)
        self.assertEqual(pad["usb"]["manufacturer"], "Controller Manufacturer")

    def test_identifies_sony_and_nintendo_families_from_usb_vendor_ids(self):
        self.assertEqual(manager.controller_family("Wireless Controller", 0x054C), "sony")
        self.assertEqual(manager.controller_family("Pro Controller", 0x057E), "nintendo")

    def test_rejects_keyboard_and_unrelated_input_node_without_gamepad_capabilities(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys" / "class" / "input"
            device = Path(temporary) / "sys" / "devices" / "keyboard" / "input" / "input1"
            write(device / "name", "USB Keyboard")
            write(device / "id" / "bustype", "0003")
            write(device / "capabilities" / "key", "ffffffffffffffff")
            write(device / "capabilities" / "abs", "0")
            event = root / "event1"
            event.mkdir(parents=True)
            (event / "device").symlink_to(device, target_is_directory=True)
            self.assertEqual(manager.discover_gamepads(root), [])

    def test_ignores_the_flash_virtual_device_to_prevent_identification_feedback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "sys" / "class" / "input"
            device = Path(temporary) / "sys" / "devices" / "virtual" / "input" / "input99"
            write(device / "name", manager.DEVICE_NAME)
            write(device / "id" / "bustype", "0006")
            key_bits = (1 << manager.BTN_GAMEPAD) | (1 << 0x131) | (1 << 0x133) | (1 << 0x134)
            write(device / "capabilities" / "key", f"{key_bits:x}")
            write(device / "capabilities" / "abs", f"{3:x}")
            event = root / "event99"
            event.mkdir(parents=True)
            (event / "device").symlink_to(device, target_is_directory=True)
            self.assertEqual(manager.discover_gamepads(root), [])

    def test_vendor_module_selection_is_limited_to_expected_linux_driver_names(self):
        self.assertEqual(
            manager.VENDOR_MODULES["xbox"],
            ("xpad", "hid_microsoft"),
        )
        self.assertIn("hid_sony", manager.VENDOR_MODULES["sony"])
        self.assertIn("hid_playstation", manager.VENDOR_MODULES["sony"])
        self.assertEqual(manager.VENDOR_MODULES["nintendo"], ("hid_nintendo",))
        self.assertTrue(all(name in manager.ALLOWED_MODULES for values in manager.VENDOR_MODULES.values() for name in values))

    def test_module_loader_loads_required_interfaces_and_tolerates_missing_optional_drivers(self):
        calls = []

        def fake_runner(command, **_kwargs):
            calls.append(command)
            if command[-1] in (*manager.REQUIRED_MODULES, "uhid"):
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            return SimpleNamespace(returncode=1, stdout="", stderr="module not found")

        with tempfile.TemporaryDirectory() as temporary:
            result = manager.load_kernel_modules(
                [{"family": "sony", "bus_type": 0x03}],
                module_root=Path(temporary) / "module",
                modprobe_path="/sbin/modprobe",
                runner=fake_runner,
            )

        self.assertEqual(result["uhid"], "loaded")
        self.assertEqual(result["evdev"], "loaded")
        self.assertEqual(result["joydev"], "loaded")
        self.assertEqual(result["usbhid"], "unavailable")
        self.assertEqual(result["hid_sony"], "unavailable")
        self.assertTrue(all(call[0] == "/sbin/modprobe" for call in calls))
        self.assertTrue(all(call[1] in manager.ALLOWED_MODULES for call in calls))

    def test_required_module_failure_is_reported_with_kernel_config_hint(self):
        def fake_runner(_command, **_kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="module unavailable")

        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError, "CONFIG_INPUT_EVDEV"):
                manager.load_kernel_modules(
                    [],
                    module_root=Path(temporary) / "module",
                    modprobe_path="/sbin/modprobe",
                    runner=fake_runner,
                )

    def test_loaded_or_builtin_module_is_not_reloaded(self):
        with tempfile.TemporaryDirectory() as temporary:
            module_root = Path(temporary) / "module"
            (module_root / "uhid").mkdir(parents=True)
            runner = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=""))
            result = manager.load_kernel_modules(
                [],
                module_root=module_root,
                modprobe_path="/sbin/modprobe",
                runner=runner,
            )
        self.assertEqual(result["uhid"], "already-loaded-or-built-in")
        self.assertNotIn(["/sbin/modprobe", "uhid"], runner.call_args_list)


    def test_sysfs_capability_bitmaps_preserve_most_significant_word_order(self):
        value = "0000000000000001 0000000000000002"
        bitmap = manager._parse_hex_bitmap(value)

        self.assertEqual(bitmap, (1 << 64) | 2)
        self.assertTrue(manager._has_bit(bitmap, 64))
        self.assertTrue(manager._has_bit(bitmap, 1))
        self.assertFalse(manager._has_bit(bitmap, 65))

    def test_sysfs_capability_bitmap_parser_rejects_malformed_words(self):
        self.assertEqual(manager._parse_hex_bitmap("00000001 invalid"), 0)
        self.assertEqual(manager._parse_hex_bitmap(""), 0)


    def test_usb_scan_identifies_devices_before_they_create_input_nodes(self):
        with tempfile.TemporaryDirectory() as temporary:
            usb_root = Path(temporary) / "sys" / "bus" / "usb" / "devices"
            device = usb_root / "1-1"
            write(device / "idVendor", "045e")
            write(device / "idProduct", "028e")
            write(device / "manufacturer", "Microsoft")
            write(device / "product", "Xbox 360 Controller")
            write(device / "modalias", "usb:v045Ep028Ed0000dc00dsc00dp00icFFiscFFipFFin00")

            found = manager.discover_usb_devices(usb_root)

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["vendor_hex"], "045e")
        self.assertEqual(found[0]["product_hex"], "028e")
        self.assertEqual(found[0]["bus"], "USB")
        self.assertIn("modalias", found[0])
        self.assertNotIn("serial", found[0])

    def test_usb_modalias_resolution_loads_only_allowlisted_gamepad_drivers(self):
        calls = []

        def fake_runner(command, **_kwargs):
            calls.append(command)
            return SimpleNamespace(
                returncode=0,
                stdout="xpad\nhid_microsoft\nunapproved_module\n",
                stderr="",
            )

        modules = manager.resolve_usb_driver_modules(
            [{"modalias": "usb:v045Ep028Ed0000dc00dsc00dp00icFFiscFFipFFin00"}],
            modprobe_path="/sbin/modprobe",
            runner=fake_runner,
        )

        self.assertEqual(modules, ("xpad", "hid_microsoft"))
        self.assertEqual(calls[0][0:2], ["/sbin/modprobe", "--resolve-alias"])

    def test_manager_readiness_does_not_require_uhid_for_the_native_kernel_input_driver(self):
        with tempfile.TemporaryDirectory() as temporary:
            module_root = Path(temporary) / "module"
            (module_root / "flash_gfn_gamepad").mkdir(parents=True)
            with patch.object(manager, "discover_usb_devices", return_value=[]):
                with patch.object(manager, "discover_gamepads", return_value=[]):
                    with patch.object(manager, "load_kernel_modules",
                                      return_value={"evdev": "loaded", "joydev": "loaded", "uhid": "unavailable"}):
                        with patch.object(manager, "_input_handler_status",
                                          return_value={"evdev": True, "joydev": True}):
                            with patch.object(manager.shutil, "which", return_value=None):
                                report = manager.synchronize(
                                    input_root=Path(temporary) / "input",
                                    module_root=module_root,
                                    handlers_path=Path(temporary) / "handlers",
                                    usb_root=Path(temporary) / "usb",
                                    uhid_path=Path(temporary) / "dev" / "uhid",
                                    run_directory=Path(temporary) / "run",
                                )

        self.assertTrue(report["ready"])
        self.assertFalse(report["uhid_device"])
        self.assertTrue(report["flash_kernel_gamepad_loaded"])
        self.assertEqual(report["controller_route"], "kernel")


if __name__ == "__main__":
    unittest.main()
