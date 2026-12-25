#!/usr/bin/env python3
"""Contract tests for the unified FLASH UHID controller service installer."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
BASE_INSTALLER = ROOT / "install-flash-geforce-now-kali.sh"
HID_HELPER = ROOT / "flash_gfn_hid_service.py"
SERVICE = ROOT / "systemd/flash-geforce-now-controller.service"
UDEV_RULE = ROOT / "udev/72-flash-gfn-hid.rules"
KERNEL_MANAGER = ROOT / "flash_hid_kernel_manager.py"
KERNEL_SERVICE = ROOT / "systemd/flash-hid-kernel-manager.service"
KERNEL_UDEV_RULE = ROOT / "udev/71-flash-hid-kernel.rules"


class UnifiedControllerInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.base_installer = BASE_INSTALLER.read_text(encoding="utf-8")
        cls.helper = HID_HELPER.read_text(encoding="utf-8")
        cls.service = SERVICE.read_text(encoding="utf-8")
        cls.kernel_manager = KERNEL_MANAGER.read_text(encoding="utf-8")
        cls.kernel_service = KERNEL_SERVICE.read_text(encoding="utf-8")
        cls.kernel_udev_rule = KERNEL_UDEV_RULE.read_text(encoding="utf-8")
        cls.udev_rule = UDEV_RULE.read_text(encoding="utf-8")

    def test_base_installer_enables_unified_uhid_bridge_by_default(self):
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", self.base_installer)
        self.assertIn("install-flash-geforce-now-controller-bridge.sh", self.base_installer)
        self.assertIn('FLASH_GFN_INPUT_RAW_BASE="$RAW_BASE" FLASH_GFN_RAW_BASE="$RAW_BASE"', self.base_installer)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE"', self.base_installer)
        self.assertIn("Installing the unified FLASH UHID gamepad service", self.base_installer)
        self.assertIn("flash-geforce-now-controller.service", self.base_installer)
        self.assertIn("flash-hid-kernel-manager.service", self.base_installer)
        self.assertIn("joydev", self.base_installer)
        self.assertIn("systemctl is-active --quiet flash-geforce-now-controller.service", self.base_installer)
        self.assertIn("--no-controller-bridge", self.base_installer)
        self.assertIn('bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall', self.base_installer)

    def test_installer_loads_uhid_without_compiling_a_custom_dkms_module(self):
        for marker in (
            "sudo modprobe uhid",
            "sudo modprobe evdev",
            "[ -c /dev/uhid ]",
            "flash_gfn_hid_service.py",
            "flash-geforce-now-controller.service",
            "systemctl enable --now",
            "profiles.json",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker.lower(), self.installer.lower())
        self.assertNotIn("dkms build", self.installer.lower())
        self.assertNotIn("linux-headers-", self.installer.lower())
        self.assertIn('sudo systemctl stop "$SERVICE_NAME"', self.installer)
        self.assertIn('sudo rm -rf -- "/usr/src/$DRIVER_NAME-$DRIVER_VERSION"', self.installer)
        self.assertIn('LEGACY_HELPER="$INSTALL_DIR/flash_gfn_controller_bridge.py"', self.installer)
        self.assertIn('sudo rm -f -- "$LEGACY_HELPER"', self.installer)
        retire = self.installer.index("# Retire the older userspace bridge")
        self.assertLess(
            self.installer.index('sudo systemctl stop "$SERVICE_NAME"', retire),
            self.installer.index("disable --now flash-gfn-input-profiles.service", retire),
        )

    def test_existing_root_owned_profile_store_is_validated_with_sudo(self):
        start = self.installer.index("# Validate old profile content")
        end = self.installer.index("# Retire the older userspace bridge", start)
        validation = self.installer[start:end]
        self.assertIn('[ ! -L "$PROFILE_CONFIG_FILE" ]', validation)
        self.assertIn('sudo /usr/bin/python3 - "$TMP_DIR/flash_gfn_hid_service.py" "$PROFILE_CONFIG_FILE"', validation)
        self.assertNotIn('\n    /usr/bin/python3 - "$TMP_DIR/flash_gfn_hid_service.py"', validation)
        self.assertIn("module._load_profiles(pathlib.Path(sys.argv[2]))", validation)
        self.assertIn("sudo -v || fail", self.installer)

    def test_installer_loads_and_persists_joydev_for_chromium_gamepad_mapping(self):
        self.assertIn("sudo modprobe joydev", self.installer)
        self.assertIn("uhid\\nevdev\\njoydev\\n", self.installer)
        self.assertIn("grep -Fq 'evdev' /proc/bus/input/handlers", self.installer)
        self.assertIn("grep -Fq 'joydev' /proc/bus/input/handlers", self.installer)
        self.assertIn('ENV{ID_INPUT_JOYSTICK}="1"', self.installer)
        self.assertIn("CONFIG_INPUT_EVDEV", self.installer)
        self.assertIn("CONFIG_INPUT_JOYDEV", self.installer)

    def test_virtual_gamepad_udev_rules_mark_chromium_joystick_and_grant_seat_access(self):
        for node in ("event*", "js*"):
            matching = next(line for line in self.udev_rule.splitlines()
                            if f'KERNEL=="{node}"' in line)
            self.assertIn('ENV{ID_INPUT_JOYSTICK}="1"', matching)
            self.assertIn('TAG+="uaccess"', matching)

    def test_one_systemd_service_owns_capture_profiles_and_virtual_hid(self):
        self.assertIn("flash_gfn_hid_service.py --service", self.service)
        self.assertIn("Restart=on-failure", self.service)
        self.assertIn("DeviceAllow=/dev/uhid rw", self.service)
        self.assertIn("DeviceAllow=/dev/input/event* rw", self.service)
        self.assertNotIn("flash-gfn-input-profiles.service", self.service)
        self.assertIn("profiles.json", self.installer)
        self.assertIn("Preserving existing per-controller keybind and calibration profiles", self.installer)
        self.assertIn("module._load_profiles(pathlib.Path(sys.argv[2]))", self.installer)
        self.assertIn("After=systemd-modules-load.service", self.service)
        self.assertIn("DeviceAllow=/dev/input/event* rw", self.service)

    def test_service_uses_linux_uhid_and_exclusive_physical_evdev_ownership(self):
        self.assertIn("UHID_CREATE2", self.helper)
        self.assertIn("UHID_INPUT2", self.helper)
        self.assertIn("EVIOCGRAB", self.helper) if "EVIOCGRAB" in self.helper else self.assertIn("_iow(0x90, 4)", self.helper)
        self.assertIn("flash-geforce-now-controller.service", self.installer)
        self.assertIn("72-flash-gfn-hid.rules", self.installer)
        self.assertIn("SYN_DROPPED", self.helper)
        self.assertIn("_resync_physical_state", self.helper)

    def test_legacy_services_and_dkms_handler_are_stopped_before_unified_service(self):
        for marker in (
            "disable --now flash-gfn-input-profiles.service",
            "disable --now flash-geforce-now-controller-bridge.service",
            'modprobe -r "$MODULE_NAME"',
            'dkms remove -m "$DRIVER_NAME"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.installer)
        self.assertLess(self.installer.index("disable --now flash-geforce-now-controller-bridge.service"),
                        self.installer.index("systemctl enable --now"))

    def test_uninstaller_releases_input_grabs_and_preserves_profile_database(self):
        start = self.installer.index('if [ "$ACTION" = "uninstall" ]; then')
        end = self.installer.index('[ -r /etc/os-release ]', start)
        uninstall = self.installer[start:end]
        self.assertIn('systemctl disable --now "$SERVICE_NAME"', uninstall)
        self.assertNotIn('rm -f -- "$PROFILE_CONFIG_FILE"', uninstall)
        self.assertIn("Saved controller profiles were preserved", uninstall)
        self.assertIn("modprobe -r", uninstall)

    def test_secure_boot_and_kernel_signing_policy_are_not_modified(self):
        self.assertIn("Secure Boot", self.installer)
        self.assertNotIn("mokutil --disable-validation", self.installer.lower())
        self.assertNotIn("module.sig_enforce=0", self.installer.lower())
        self.assertNotIn("mokutil --import", self.installer.lower())


    def test_kernel_manager_is_installed_and_loaded_before_the_uhid_bridge(self):
        for marker in (
            "flash_hid_kernel_manager.py",
            "systemd/flash-hid-kernel-manager.service",
            "udev/71-flash-hid-kernel.rules",
            'systemctl enable --now "$KERNEL_SERVICE_NAME"',
            'sudo /usr/bin/python3 "$KERNEL_MANAGER" --status',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.installer)
        self.assertIn("FLASH_HID_KERNEL_MANAGER_V1", self.kernel_manager)
        self.assertIn("REQUIRED_MODULES = (\"evdev\", \"joydev\")", self.kernel_manager)
        self.assertIn("USB_DRIVER_ALLOWLIST", self.kernel_manager)
        self.assertIn("resolve_usb_driver_modules", self.kernel_manager)
        self.assertIn("VENDOR_MODULES", self.kernel_manager)
        self.assertIn("NETLINK_KOBJECT_UEVENT", self.kernel_manager)
        self.assertIn("kernel_driver", self.kernel_manager)
        self.assertIn("vendor_hex", self.kernel_manager)
        self.assertNotIn("\"serial\":", self.kernel_manager)
        self.assertNotIn("\"serial_number\":", self.kernel_manager)

    def test_kernel_manager_has_only_module_load_capabilities_and_udev_hotplug_scope(self):
        self.assertIn("CapabilityBoundingSet=CAP_SYS_MODULE CAP_NET_ADMIN", self.kernel_service)
        self.assertIn("Type=notify", self.kernel_service)
        self.assertIn("ExecStartPre=", self.kernel_service)
        self.assertIn("--scan", self.kernel_service)
        self.assertIn("Before=systemd-udev-trigger.service", self.kernel_service)
        self.assertIn("WantedBy=systemd-udev-trigger.service", self.kernel_service)
        self.assertIn("ProtectKernelModules=no", self.kernel_service)
        self.assertIn("RestrictAddressFamilies=AF_UNIX AF_NETLINK", self.kernel_service)
        self.assertIn('ENV{ID_INPUT_JOYSTICK}=="1"', self.kernel_udev_rule)
        self.assertIn('ENV{SYSTEMD_WANTS}+="flash-hid-kernel-manager.service"', self.kernel_udev_rule)
        self.assertNotIn("DRIVER=", self.kernel_udev_rule)

    def test_controller_bridge_is_gated_on_kernel_manager_readiness(self):
        self.assertIn("Requires=flash-hid-kernel-manager.service", self.service)
        self.assertIn("After=systemd-modules-load.service", self.service)
        self.assertIn("flash-hid-kernel-manager.service", self.service)
        self.assertIn("flash_hid_kernel_manager.py --status", self.service)

    def test_virtual_hid_acl_is_limited_to_flash_device_nodes(self):
        rules = UDEV_RULE.read_text(encoding="utf-8")
        self.assertIn('ATTRS{name}=="FLASH GeForce NOW HID Controller"', rules)
        self.assertIn('KERNEL=="event*"', rules)
        self.assertIn('KERNEL=="js*"', rules)
        self.assertEqual(rules.count('TAG+="uaccess"'), 2)
        self.assertNotIn('GROUP="input"', rules)
        self.assertNotIn('MODE="0666"', rules)


if __name__ == "__main__":
    unittest.main()
