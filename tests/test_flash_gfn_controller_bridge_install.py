#!/usr/bin/env python3
"""Contract tests for the FLASH controller bridge installer and service."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
SERVICE = ROOT / "systemd/flash-geforce-now-controller-bridge.service"
BASE_INSTALLER = ROOT / "install-flash-geforce-now-kali.sh"


class ControllerBridgeInstallerTests(unittest.TestCase):
    def test_base_installer_installs_controller_bridge_by_default_with_opt_out(self):
        source = BASE_INSTALLER.read_text(encoding="utf-8")
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", source)
        self.assertIn("install-flash-geforce-now-controller-bridge.sh", source)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE"', source)
        self.assertIn("--no-controller-bridge", source)
        self.assertIn("Optional controller compatibility bridge is bundled but not enabled", source)

    def test_installer_checks_identity_and_validates_the_downloaded_source(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1", source)
        self.assertIn("FLASH_GFN_CONTROLLER_BRIDGE_V1", source)
        self.assertIn('"$SYSTEM_PYTHON3" -m py_compile', source)
        self.assertIn("python3-evdev", source)
        self.assertIn("kmod", source)
        self.assertIn("modprobe uinput", source)
        self.assertIn("uinput", source)
        self.assertIn("systemctl enable --now flash-geforce-now-controller-bridge.service", source)

    def test_installer_adds_python3_evdev_even_when_python_is_initially_missing(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn('SYSTEM_PYTHON3="/usr/bin/python3"', source)
        self.assertIn('if [ ! -x "$SYSTEM_PYTHON3" ]', source)
        self.assertIn("add_missing python3", source)
        self.assertIn("add_missing python3-evdev", source)
        self.assertIn('elif ! "$SYSTEM_PYTHON3" -c \'import evdev\'', source)
        self.assertIn('"$SYSTEM_PYTHON3" -c \'import evdev\' >/dev/null 2>&1 || fail', source)
        self.assertIn("add_missing kmod", source)

    def test_installer_has_a_reversible_uninstall_path(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("--uninstall", source)
        self.assertIn("systemctl disable --now flash-geforce-now-controller-bridge.service", source)
        self.assertIn("rm -f --", source)


    def test_installer_deploys_scoped_uaccess_rule_for_flash_virtual_gamepads(self):
        source = INSTALLER.read_text(encoding="utf-8")
        rule = (ROOT / "udev/72-flash-geforce-now-controller-bridge.rules").read_text(encoding="utf-8")
        self.assertIn("udevadm", source)
        self.assertIn("72-flash-geforce-now-controller-bridge.rules", source)
        self.assertIn('TAG+="uaccess"', rule)
        self.assertIn('ATTRS{name}=="FLASH GeForce NOW Gamepad Bridge*"', rule)
        self.assertNotIn('GROUP="input"', rule)

    def test_installer_preserves_per_controller_profiles_during_upgrade_and_uninstall(self):
        source = INSTALLER.read_text(encoding="utf-8")
        template = ROOT / "config/flash-gfn-controller-profiles.json"
        self.assertTrue(template.is_file())
        self.assertIn('PROFILE_CONFIG_FILE="/etc/flash-geforce-now-controller-bridge/profiles.json"', source)
        self.assertIn('if ! sudo test -e "$PROFILE_CONFIG_FILE"; then', source)
        self.assertIn('Preserving existing per-controller profile overrides', source)
        self.assertIn("Per-controller profiles were preserved", source)

    def test_service_loads_the_root_managed_per_controller_profile_file(self):
        source = SERVICE.read_text(encoding="utf-8")
        self.assertIn("--config /etc/flash-geforce-now-controller-bridge/profiles.json", source)

    def test_service_is_root_scoped_without_broad_input_group_changes(self):
        source = SERVICE.read_text(encoding="utf-8")
        self.assertIn("User=root", source)
        self.assertIn("flash_gfn_controller_bridge.py --service", source)
        self.assertIn("PrivateNetwork=yes", source)
        self.assertIn("ProtectSystem=strict", source)
        self.assertNotIn("input group", source.lower())
        self.assertNotIn("SupplementaryGroups=input", source)


if __name__ == "__main__":
    unittest.main()
