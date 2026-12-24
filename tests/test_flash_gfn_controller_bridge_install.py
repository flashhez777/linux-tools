#!/usr/bin/env python3
"""Contract tests for the opt-in FLASH controller bridge installer and service."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
SERVICE = ROOT / "systemd/flash-geforce-now-controller-bridge.service"
BASE_INSTALLER = ROOT / "install-flash-geforce-now-kali.sh"


class ControllerBridgeInstallerTests(unittest.TestCase):
    def test_controller_bridge_install_is_explicit_opt_in(self):
        source = BASE_INSTALLER.read_text(encoding="utf-8")
        self.assertIn("install-flash-geforce-now-controller-bridge.sh", source)
        self.assertIn("--install-controller-bridge", source)
        self.assertNotIn("systemctl enable --now flash-geforce-now-controller-bridge.service", source)

    def test_installer_checks_identity_and_validates_the_downloaded_source(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1", source)
        self.assertIn("FLASH_GFN_CONTROLLER_BRIDGE_V1", source)
        self.assertIn("python3 -m py_compile", source)
        self.assertIn("python3-evdev", source)
        self.assertIn("systemctl enable --now flash-geforce-now-controller-bridge.service", source)

    def test_installer_has_a_reversible_uninstall_path(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("--uninstall", source)
        self.assertIn("systemctl disable --now flash-geforce-now-controller-bridge.service", source)
        self.assertIn("rm -f --", source)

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
