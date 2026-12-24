#!/usr/bin/env python3
"""Installer contract tests for FLASH GeForce NOW on Kali."""
from pathlib import Path
import unittest

INSTALLER = Path(__file__).resolve().parents[1] / "install-flash-geforce-now-kali.sh"


class InstallerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_is_marked_as_the_kali_release(self):
        self.assertIn("# FLASH_GEFORCE_NOW_KALI_INSTALLER_V1", self.source)
        self.assertIn("Kali or a Debian-family distribution is required", self.source)

    def test_installer_fetches_the_flash_app_from_linux_tools_main(self):
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main", self.source)
        self.assertIn("flash-geforcenow-kali.py", self.source)
        self.assertIn("python3 -m py_compile", self.source)

    def test_installer_creates_desktop_and_menu_shortcuts(self):
        self.assertIn("FLASH GeForce NOW.desktop", self.source)
        self.assertIn("flash-geforce-now-kali.desktop", self.source)
        self.assertIn("X-FLASH-GFN-Managed=true", self.source)

    def test_installer_installs_chromium_and_desktop_launches_flash_profile(self):
        self.assertIn("add_missing chromium", self.source)
        self.assertIn('Exec="$BIN_FILE" --browser', self.source)
        self.assertIn("dedicated FLASH Chromium app profile", self.source)

    def test_installer_prints_optional_controller_bridge_info_line(self):
        self.assertIn(
            'log "Optional controller compatibility bridge is bundled but not enabled; '
            'use --install-controller-bridge from a terminal if Chromium cannot see a Linux-detected gamepad."',
            self.source,
        )

    def test_installer_enables_controller_bridge_and_dependencies_by_default(self):
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", self.source)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE"', self.source)
        self.assertIn("Installing the controller bridge and all required dependencies", self.source)
        self.assertIn("--no-controller-bridge", self.source)
        self.assertIn("systemctl is-active --quiet flash-geforce-now-controller-bridge.service", self.source)

    def test_uninstaller_removes_controller_bridge_before_deleting_bundle(self):
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE" --uninstall', self.source)
        self.assertIn('BRIDGE_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"', self.source)

    def test_installer_provisions_runtime_and_nvidia_app_in_user_scope(self):
        self.assertIn('FLATHUB_URL="https://dl.flathub.org/repo/flathub.flatpakrepo"', self.source)
        self.assertIn('FREEDESKTOP_RUNTIME="org.freedesktop.Platform//24.08"', self.source)
        self.assertIn('flatpak remote-add --user --if-not-exists "$FLATHUB_REMOTE" "$FLATHUB_URL"', self.source)
        self.assertIn('flatpak install --user --noninteractive --assumeyes --or-update "$FLATHUB_REMOTE" "$FREEDESKTOP_RUNTIME"', self.source)
        self.assertIn("flatpak remote-add --user", self.source)
        self.assertIn("flatpak install --user", self.source)
        self.assertIn("com.nvidia.geforcenow", self.source)

    def test_installer_rejects_root_and_exposes_safe_uninstall_flags(self):
        self.assertTrue('[[ $EUID -ne 0 ]]' in self.source or '$(id -u)" -ne 0' in self.source)
        self.assertIn("--uninstall", self.source)
        self.assertIn("--remove-native", self.source)

    def test_installer_does_not_spoof_location_or_rewrite_network(self):
        lowered = self.source.lower()
        self.assertNotIn("ip rule add", lowered)
        self.assertNotIn("geolocation.override", lowered)
        self.assertNotIn("ip spoof", lowered)
        self.assertTrue("spoof a country" in lowered or "does not spoof location" in lowered)


if __name__ == "__main__":
    unittest.main()
