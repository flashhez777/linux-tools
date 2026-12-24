#!/usr/bin/env python3
"""Contract tests for the persistent Kali/Intel gaming-profile integration."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-kali-system-tuner.sh"
INTEL_LAUNCHER = ROOT / "flash-intel-color.sh"


class PersistentGamingProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.intel = INTEL_LAUNCHER.read_text(encoding="utf-8")

    def test_kali_installer_creates_and_enables_boot_service(self):
        self.assertIn('GAMING_PROFILE_UNIT="flash-kali-gaming-profile.service"', self.installer)
        self.assertIn("# FLASH_KALI_GAMING_PROFILE_SERVICE_V1", self.installer)
        self.assertIn("_hardware-apply --profile gaming", self.installer)
        self.assertIn('sudo systemctl enable "$GAMING_PROFILE_UNIT"', self.installer)
        self.assertIn('sudo systemctl start "$GAMING_PROFILE_UNIT"', self.installer)
        self.assertIn("WantedBy=multi-user.target", self.installer)

    def test_installer_requires_normal_user_and_pinned_raw_base(self):
        self.assertIn('FLASH_RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"', self.installer)
        self.assertIn("Run this installer as your normal desktop user, not with sudo.", self.installer)

    def test_service_is_oneshot_and_waits_for_device_discovery(self):
        self.assertIn("Type=oneshot", self.installer)
        self.assertIn("After=systemd-udev-settle.service", self.installer)
        self.assertIn("Wants=systemd-udev-settle.service", self.installer)
        self.assertIn("RemainAfterExit=yes", self.installer)

    def test_installer_synchronizes_intel_color_profile(self):
        self.assertIn('"$intel_color" autotune set-profile gaming', self.installer)
        self.assertIn('"$intel_color" autotune enable', self.installer)

    def test_uninstaller_disables_only_flash_owned_gaming_service(self):
        self.assertIn("disable_gaming_profile_service", self.installer)
        self.assertIn('grep -Fqx "$GAMING_PROFILE_UNIT_MARKER"', self.installer)
        self.assertIn('"$COMMAND_PATH" restore --hardware', self.installer)

    def test_new_intel_autotune_install_defaults_to_gaming(self):
        self.assertIn('configure --profile gaming --interval 30', self.intel)
        self.assertNotIn('configure --profile auto --interval 30', self.intel)

    def test_existing_intel_user_policy_is_validated_not_overwritten_on_install(self):
        self.assertIn('show-policy --user "$desktop_user"', self.intel)
        self.assertIn("refusing to overwrite it", self.intel.lower())


if __name__ == "__main__":
    unittest.main()
