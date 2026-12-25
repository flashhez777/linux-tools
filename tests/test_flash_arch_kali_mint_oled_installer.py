#!/usr/bin/env python3
"""Regression tests for the FLASH Arch/Kali/Mint true-OLED installer."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-oled-kali.sh"
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"


class ArchKaliMintInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.profile = PROFILE.read_text(encoding="utf-8")

    def test_installer_parses_and_help_describes_the_native_oled_setup(self):
        syntax = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(["bash", str(INSTALLER), "--help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for token in ("Arch", "Kali", "Linux Mint", "OLED", "Tint2", "restore"):
            self.assertIn(token.lower(), help_result.stdout.lower())

    def test_installer_downloads_the_active_profile_and_validates_its_identity(self):
        for token in (
            "https://raw.githubusercontent.com/flashhez777/linux-tools/",
            "install-flash-oled-kali.sh",
            "flash-oled-dark-mode-kali.sh",
            "FLASH_ARCH_KALI_MINT_OLED_V1",
            "write_arch_kali_mint_gtk3() {",
            "write_arch_kali_mint_gtk4() {",
            "write_kali_terminal() {",
            "write_arch_kali_mint_mousepad() {",
            "apply_arch_kali_mint_desktop() {",
            "bash -n",
            "FLASH_LINUX_TOOLS_REF",
        ):
            self.assertIn(token, self.source)

    def test_installer_is_user_scoped_and_installs_only_missing_xfce_packages(self):
        self.assertIn("(( EUID != 0 ))", self.source)
        self.assertIn("sudo -v", self.source)
        self.assertIn("package_installed", self.source)
        for package in ("xfconf", "xfce4-terminal", "mousepad", "gsettings-desktop-schemas", "python3-gi", "gir1.2-gtk-3.0"):
            self.assertIn(package, self.source)
        self.assertIn("sudo apt-get install -y --no-install-recommends", self.source)
        for forbidden in ("apt-get upgrade", "apt-get dist-upgrade", "apt-get autoremove"):
            self.assertNotIn(forbidden, self.source)

    def test_installer_verifies_true_black_terminal_and_mousepad_after_apply(self):
        for token in (
            "arch-kali-mint-oled-v1",
            'stop-color="#000000"',
            "ColorBackground=#000000",
            'id="flash-arch-kali-mint-oled"',
            "OLED profile, black wallpaper and selected desktop outputs verified",
        ):
            self.assertIn(token, self.source)

    def test_installer_does_not_replace_kali_desktop_identity(self):
        for token in (
            "does not upgrade the OS",
            "Kali's native panel",
            "icon theme",
            "sound theme",
            "does not install another desktop environment",
        ):
            self.assertIn(token.lower(), self.source.lower())
        for forbidden in ("tint2 -c", "xfce4-panel --quit", "xfce4-panel --restart"):
            self.assertNotIn(forbidden, self.source)

    def test_profile_keeps_windows_shell_only_in_separate_legacy_artifact(self):
        self.assertIn("# FLASH_ARCH_KALI_MINT_OLED_V1", self.profile)
        self.assertIn("apply_arch_kali_mint_desktop", self.profile)
        self.assertNotIn("apply_xfce_windows10_taskbar", self.profile[self.profile.index("apply_theme() {"):self.profile.index("\n}\n", self.profile.index("apply_theme() {"))])

    def test_installer_verifies_native_xfwm_control_panel(self):
        for token in (
            "flash-dwm",
            "flash-arch-kali-mint/apps/flash_dwm.py",
            "FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1",
            "Xfwm4 OLED control-panel source is missing",
            "python3-gi",
            "gir1.2-gtk-3.0",
        ):
            self.assertIn(token, self.source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
