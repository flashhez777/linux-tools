#!/usr/bin/env python3
"""Contract tests for the standalone FLASH Kali display DPI installer."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-kali-display-dpi.sh"


class DisplayDpiInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_identity_and_kali_debian_support(self):
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("FLASH_KALI_DISPLAY_DPI_INSTALLER_V1", self.source)
        self.assertIn("Kali Linux and Debian-family distributions", self.source)

    def test_installs_only_the_dpi_controller_and_user_command(self):
        self.assertIn('fetch_file "flash-kali-display-dpi.py"', self.source)
        self.assertIn('INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"', self.source)
        self.assertIn('COMMAND_PATH="$BIN_DIR/flash-kali-display-dpi"', self.source)
        self.assertIn('APP_DIR="$APP_BASE/flash-kali-display-dpi"', self.source)
        self.assertIn('"$COMMAND_PATH" install --dpi "$DPI"', self.source)

    def test_install_validates_download_before_writing_live_files(self):
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn("Downloaded DPI controller identity check failed", self.source)
        self.assertIn('bash -n "$TMP_DIR/install-flash-kali-display-dpi.sh"', self.source)

    def test_respects_the_requested_dpi_and_defaults_to_96(self):
        self.assertIn("DPI=96", self.source)
        self.assertIn("--dpi)", self.source)
        self.assertIn("DPI must be an integer from 72 through 240", self.source)

    def test_root_default_terminal_hands_off_to_original_desktop_user(self):
        self.assertIn("run_as_original_desktop_user", self.source)
        self.assertIn('target_uid="${SUDO_UID:-}"', self.source)
        self.assertIn('runuser -u "$target_user"', self.source)
        self.assertIn('"XDG_RUNTIME_DIR=$runtime_dir"', self.source)
        self.assertIn("Direct root logins without an identifiable desktop user are refused.", self.source)

    def test_uninstaller_restores_before_removing_only_owned_files(self):
        restore = self.source.index('"$COMMAND_PATH" restore')
        remove = self.source.index('rm -f -- "$COMMAND_PATH"')
        self.assertLess(restore, remove)
        self.assertIn("FLASH_KALI_DISPLAY_DPI_COMMAND_V1", self.source)
        self.assertIn("FLASH_KALI_DISPLAY_DPI_V1", self.source)

    def test_standalone_installer_does_not_install_unrelated_system_tuners(self):
        lower = self.source.lower()
        for forbidden in ("apt-get", "systemctl", "flash-performance-tuner", "flash-os-hardware-tuner"):
            self.assertNotIn(forbidden, lower)

    def test_installer_has_a_single_command_documentation(self):
        self.assertIn(
            "raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-display-dpi.sh | bash",
            self.source,
        )


if __name__ == "__main__":
    unittest.main()
