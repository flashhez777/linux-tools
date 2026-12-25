#!/usr/bin/env python3
"""Contract tests for the FLASH Arch × Kali × Mint OLED installer."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-arch-kali-mint.sh"
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"


class FlashKaliOledInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.profile = PROFILE.read_text(encoding="utf-8")

    def test_installer_parses_and_help_runs_without_side_effects(self):
        syntax = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        result = subprocess.run(["bash", str(INSTALLER), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for word in ("Kali", "OLED", "install", "restore", "--wallpaper"):
            self.assertIn(word.lower(), result.stdout.lower())

    def test_installer_downloads_and_validates_the_new_profile_over_https(self):
        for value in (
            "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-kali.sh",
            "# FLASH_OLED_DARK_MODE_KALI_V2",
            "bash -n",
            "curl --fail",
            "--proto '=https'",
            "install --desktop",
            "--motion balanced",
            "--wallpaper oled",
        ):
            self.assertIn(value, self.installer)

    def test_installer_migrates_the_previous_windows_profile_before_new_apply(self):
        self.assertIn("flash-windows10-light-oled-legacy.sh", self.installer)
        self.assertIn("flash-oled-dark-mode/manifest", self.installer)
        self.assertIn('bash "$LEGACY_DOWNLOAD" restore', self.installer)
        self.assertIn("Legacy profile restore did not finish cleanly", self.installer)

    def test_installer_is_user_scoped_and_only_installs_missing_packages(self):
        self.assertIn('(( EUID != 0 ))', self.installer)
        self.assertIn("dpkg-query", self.installer)
        self.assertIn("sudo apt-get install -y --no-install-recommends", self.installer)
        self.assertNotIn("apt-get upgrade", self.installer)
        self.assertNotIn("apt-get dist-upgrade", self.installer)
        self.assertNotIn("apt-get autoremove", self.installer)

    def test_installer_verifies_gtk_terminal_mousepad_and_kali_wallpaper_outputs(self):
        for value in (
            "verify_installed_profile()",
            "FLASH_KALI_OLED_BEGIN",
            "ColorBackground=#000000",
            'id="flash-kali-oled"',
            "KALI LINUX",
            "Kali panels, app menus, tools, icons and existing layout were preserved",
        ):
            self.assertIn(value, self.installer + self.profile)

    def test_profile_is_true_black_and_keeps_native_kali_shell_layout(self):
        for value in (
            "FLASH_OLED_DARK_MODE_KALI_V2",
            "@define-color flash_bg #000000",
            "ColorBackground '#000000'",
            "flash-kali-oled",
            "apply_xfce_desktop",
            "preserve",
            "Kali panels",
        ):
            self.assertIn(value, self.profile)
        for forbidden in (
            "write_windows10_tint2_taskbar",
            "xfce4-panel --restart",
            "xfconf_array_set",
            "apt-get",
            "rm -rf /home",
        ):
            self.assertNotIn(forbidden, self.profile)

    def test_profile_has_explicit_restore_and_first_run_backup(self):
        for value in ("backup_files()", "restore_files()", "restore_gsettings()", "restore_xfconf()", "restore|repair|uninstall"):
            self.assertIn(value, self.profile)

    def test_profile_syntax_and_help_are_valid(self):
        syntax = subprocess.run(["bash", "-n", str(PROFILE)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        result = subprocess.run(["bash", str(PROFILE), "help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Arch", result.stdout)
        self.assertIn("Kali", result.stdout)
        self.assertIn("Mint", result.stdout)


if __name__ == "__main__":
    unittest.main()
