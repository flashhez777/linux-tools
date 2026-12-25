#!/usr/bin/env python3
"""Contract tests for the FLASH kernel-resident GeForce NOW input mapper."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "drivers" / "flash-gfn-input"
SOURCE = DRIVER / "flash_gfn_input.c"
MAKEFILE = DRIVER / "Makefile"
DKMS = DRIVER / "dkms.conf"
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
PROFILE_HELPER = ROOT / "flash_gfn_input_profiles.py"
PROFILE_SERVICE = ROOT / "systemd" / "flash-gfn-input-profiles.service"
UDEV_RULE = ROOT / "udev" / "72-flash-gfn-input.rules"


class FlashGfnKernelInputDriverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")

    def test_is_a_dedicated_linux_input_handler_with_a_virtual_gamepad(self):
        for marker in (
            "struct input_handler",
            "input_register_handler",
            "input_unregister_handler",
            "input_register_device",
            "input_unregister_device",
            "input_grab_device",
            "input_release_device",
            "input_open_device",
            "input_close_device",
            "input_report_key",
            "input_report_abs",
            "input_sync",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_emulates_browser_friendly_xbox_360_identity(self):
        self.assertIn("0x045e", self.source.lower())
        self.assertIn("0x028e", self.source.lower())
        self.assertIn("FLASH GeForce NOW Kernel Gamepad", self.source)
        for marker in ("ABS_X", "ABS_Y", "ABS_RX", "ABS_RY", "ABS_Z", "ABS_RZ",
                       "ABS_HAT0X", "ABS_HAT0Y", "BTN_SOUTH", "BTN_EAST",
                       "BTN_WEST", "BTN_NORTH", "BTN_TL", "BTN_TR",
                       "BTN_TL2", "BTN_TR2", "BTN_SELECT", "BTN_START"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_detects_xbox_360_dualshock4_and_dualsense_profiles(self):
        for marker in (
            "FLASH_PROFILE_XBOX360",
            "FLASH_PROFILE_DUALSHOCK4",
            "FLASH_PROFILE_DUALSENSE",
            "0x054c",
            "0x05c4",
            "0x09cc",
            "0x0ce6",
            "0x0df2",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source.lower())

    def test_profile_controls_are_kernel_sysfs_attributes(self):
        for marker in (
            "flash_profile",
            "flash_profile_id",
            "flash_deadzone",
            "flash_button_map",
            "flash_axis_map",
            "flash_invert_axes",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_kernel_event_path_is_non_sleeping_and_uses_per_device_locking(self):
        self.assertIn("spin_lock", self.source)
        self.assertIn("spin_unlock", self.source)
        self.assertIn("flash_gfn_event", self.source)
        self.assertNotIn("msleep(", self.source)
        self.assertNotIn("schedule_work(", self.source)
        self.assertNotIn("copy_from_user(", self.source)

    def test_profile_id_does_not_export_device_serial(self):
        self.assertIn("flash_profile_hash", self.source)
        self.assertIn("uniq", self.source)
        self.assertIn("profile_id", self.source)
        self.assertNotIn("seq_printf", self.source)

    def test_dkms_package_metadata_and_build_files_are_present(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        dkms = DKMS.read_text(encoding="utf-8")
        self.assertIn("obj-m += flash_gfn_input.o", makefile)
        self.assertIn('PACKAGE_NAME="flash-gfn-input"', dkms)
        self.assertIn('BUILT_MODULE_NAME[0]="flash_gfn_input"', dkms)
        self.assertIn('AUTOINSTALL="yes"', dkms)

    def test_profile_daemon_applies_persistent_per_controller_keybinds(self):
        helper = PROFILE_HELPER.read_text(encoding="utf-8")
        service = PROFILE_SERVICE.read_text(encoding="utf-8")
        self.assertIn("flash_profile_id", helper)
        self.assertIn("flash_button_map", helper)
        self.assertIn("flash_axis_map", helper)
        self.assertIn("flash_deadzone", helper)
        self.assertIn("flash_invert_axes", helper)
        self.assertIn("profiles.json", helper)
        self.assertIn("Restart=always", service)

    def test_only_virtual_gamepad_receives_active_seat_access(self):
        rule = UDEV_RULE.read_text(encoding="utf-8")
        self.assertIn('ATTRS{name}=="FLASH GeForce NOW Kernel Gamepad"', rule)
        self.assertIn('TAG+="uaccess"', rule)
        self.assertNotIn('GROUP="input"', rule)

    def test_installer_builds_and_loads_dkms_without_disabling_secure_boot(self):
        for marker in (
            "dkms add -m flash-gfn-input",
            "dkms build -m flash-gfn-input",
            "dkms install -m flash-gfn-input",
            "modprobe flash_gfn_input",
            "flash-gfn-input.conf",
            "mok",
            "Secure Boot",
            "flash-gfn-input-profiles.service",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker.lower(), self.installer.lower())
        self.assertNotIn("mokutil --disable-validation", self.installer.lower())
        self.assertNotIn("module.sig_enforce=0", self.installer.lower())
        self.assertNotIn("mokutil --import", self.installer.lower())

    def test_legacy_userspace_grabber_is_not_started_alongside_kernel_driver(self):
        self.assertIn("flash-geforce-now-controller-bridge.service", self.installer)
        self.assertIn("disable --now", self.installer)
        self.assertIn("refusing to run both", self.installer.lower())


if __name__ == "__main__":
    unittest.main()
