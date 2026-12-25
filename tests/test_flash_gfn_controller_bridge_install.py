#!/usr/bin/env python3
"""Contract tests for the FLASH kernel-native GeForce NOW controller mapper."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
DRIVER_DIR = ROOT / "drivers/flash-gfn-input"
DRIVER = DRIVER_DIR / "flash_gfn_input.c"
MAKEFILE = DRIVER_DIR / "Makefile"
DKMS = DRIVER_DIR / "dkms.conf"
PROFILE_HELPER = ROOT / "flash_gfn_input_profiles.py"
PROFILE_SERVICE = ROOT / "systemd/flash-gfn-input-profiles.service"
UDEV_RULE = ROOT / "udev/72-flash-gfn-input.rules"
BASE_INSTALLER = ROOT / "install-flash-geforce-now-kali.sh"


class ControllerKernelInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.driver = DRIVER.read_text(encoding="utf-8")
        cls.base_installer = BASE_INSTALLER.read_text(encoding="utf-8")

    def test_base_installer_enables_kernel_mapper_by_default_with_opt_out(self):
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", self.base_installer)
        self.assertIn("install-flash-geforce-now-controller-bridge.sh", self.base_installer)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE"', self.base_installer)
        self.assertIn("--no-controller-bridge", self.base_installer)
        self.assertIn("kernel-native controller mapper", self.base_installer.lower())
        self.assertIn("/sys/module/flash_gfn_input", self.base_installer)

    def test_driver_is_a_dedicated_input_subsystem_module_not_a_userspace_grabber(self):
        self.assertIn("struct input_handler", self.driver)
        self.assertIn("input_register_handler", self.driver)
        self.assertIn("input_grab_device", self.driver)
        self.assertIn("input_register_device", self.driver)
        self.assertIn("input_report_key", self.driver)
        self.assertIn("input_report_abs", self.driver)
        self.assertIn("FLASH GeForce NOW Kernel Gamepad", self.driver)
        self.assertNotIn("python3-evdev", self.installer)
        self.assertNotIn("modprobe uinput", self.installer)

    def test_installer_downloads_and_builds_the_dkms_module_for_the_running_kernel(self):
        for marker in (
            "drivers/flash-gfn-input/flash_gfn_input.c",
            "drivers/flash-gfn-input/Makefile",
            "drivers/flash-gfn-input/dkms.conf",
            'DRIVER_NAME="flash-gfn-input"',
            'MODULE_NAME="flash_gfn_input"',
            'KERNEL_RELEASE="$(uname -r)"',
            '"/lib/modules/$KERNEL_RELEASE/build"',
            'dkms add -m "$DRIVER_NAME"',
            'dkms build -m "$DRIVER_NAME"',
            'dkms install -m "$DRIVER_NAME"',
            'modprobe "$MODULE_NAME"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.installer)

    def test_dkms_metadata_and_makefile_match_module_name(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        dkms = DKMS.read_text(encoding="utf-8")
        self.assertIn("obj-m += flash_gfn_input.o", makefile)
        self.assertIn('PACKAGE_NAME="flash-gfn-input"', dkms)
        self.assertIn('BUILT_MODULE_NAME[0]="flash_gfn_input"', dkms)
        self.assertIn('AUTOINSTALL="yes"', dkms)

    def test_installer_preserves_profile_config_and_installs_profile_daemon(self):
        self.assertIn('PROFILE_CONFIG_DIR="/etc/flash-geforce-now-controller-bridge"', self.installer)
        self.assertIn('PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"', self.installer)
        self.assertIn('Preserving existing per-controller keybind/calibration profiles', self.installer)
        self.assertIn('flash_gfn_input_profiles.py', self.installer)
        self.assertIn("flash-gfn-input-profiles.service", self.installer)
        self.assertIn("flash_profile_id", PROFILE_HELPER.read_text(encoding="utf-8"))
        self.assertIn("flash_button_map", PROFILE_HELPER.read_text(encoding="utf-8"))
        self.assertIn("flash_axis_map", PROFILE_HELPER.read_text(encoding="utf-8"))
        self.assertIn("flash_deadzone", PROFILE_HELPER.read_text(encoding="utf-8"))

    def test_profile_daemon_is_root_owned_and_limited_to_kernel_input_sysfs(self):
        service = PROFILE_SERVICE.read_text(encoding="utf-8")
        self.assertIn("User=root", service)
        self.assertIn("ExecStart=/usr/bin/python3", service)
        self.assertIn("flash_gfn_input_profiles.py --service", service)
        self.assertIn("ReadWritePaths=/sys/class/input /sys/devices", service)
        self.assertIn("Restart=always", service)

    def test_udev_grants_only_flash_virtual_gamepad_active_seat_access(self):
        rule = UDEV_RULE.read_text(encoding="utf-8")
        self.assertIn('ATTRS{name}=="FLASH GeForce NOW Kernel Gamepad"', rule)
        self.assertIn('TAG+="uaccess"', rule)
        self.assertNotIn('GROUP="input"', rule)
        self.assertNotIn('MODE="0666"', rule)

    def test_installer_retires_legacy_userspace_grabber_before_loading_kernel_handler(self):
        stop = self.installer.index('systemctl disable --now flash-geforce-now-controller-bridge.service')
        load = self.installer.index('modprobe "$MODULE_NAME"')
        self.assertLess(stop, load)
        self.assertIn("OLD_SERVICE_WAS_ACTIVE", self.installer)
        self.assertIn("restored when it had been active", self.installer)

    def test_uninstaller_disables_manager_unloads_module_and_keeps_profiles(self):
        self.assertIn("systemctl disable --now flash-gfn-input-profiles.service", self.installer)
        self.assertIn('modprobe -r "$MODULE_NAME"', self.installer)
        self.assertIn("Saved per-controller profiles were preserved", self.installer)
        self.assertIn('rm -f -- "$MODULES_LOAD_FILE" "$UDEV_RULE" "$PROFILE_SERVICE"', self.installer)

    def test_secure_boot_is_reported_but_never_disabled_or_bypassed(self):
        self.assertIn("Secure Boot is enabled", self.installer)
        self.assertIn("Secure Boot was not disabled", self.installer)
        self.assertNotIn("mokutil --disable-validation", self.installer.lower())
        self.assertNotIn("module.sig_enforce=0", self.installer.lower())
        self.assertNotIn("mokutil --import", self.installer.lower())

    def test_installer_loads_and_persists_joydev_for_chromium(self):
        self.assertIn("sudo modprobe joydev", self.installer)
        self.assertIn('printf \'%s\\n%s\\n\' "$MODULE_NAME" "joydev"', self.installer)
        self.assertIn("joydev handler is not registered", self.installer)
        self.assertIn("Chromium requires for Linux Gamepad API enumeration", self.installer)

    def test_virtual_gamepad_acl_and_profiles_are_not_steam_shortcuts(self):
        self.assertNotIn("steam://", self.installer.lower())
        self.assertNotIn("shortcuts.vdf", self.installer.lower())
        self.assertNotIn("flash_gfn_steam_input", self.installer.lower())
        self.assertNotIn("28de:11ff", self.driver.lower())


if __name__ == "__main__":
    unittest.main()
