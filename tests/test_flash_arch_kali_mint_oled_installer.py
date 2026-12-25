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

    def test_installer_downloads_and_validates_the_real_profile_functions(self):
        for token in (
            "https://raw.githubusercontent.com/flashhez777/linux-tools/",
            "flash-oled-dark-mode-kali.sh",
            "FLASH_ARCH_KALI_MINT_OLED_V1",
            "gtk3_css() {",
            "gtk4_css() {",
            "write_gtk_profile() {",
            "write_kali_terminal() {",
            "write_arch_kali_mint_mousepad() {",
            "apply_arch_kali_mint_desktop() {",
            "install_kali_xfwm_control_panel() {",
            "bash -n",
            "FLASH_LINUX_TOOLS_REF",
            "DWM_SOURCE_URL",
            "FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1",
        ):
            self.assertIn(token, self.source)

    def test_installer_restores_legacy_windows_profile_before_new_profile_apply(self):
        for token in (
            "LEGACY_PROFILE_URL",
            "LEGACY_PROFILE_MARKER",
            "LEGACY_STATE",
            "migrate_legacy_windows_profile() {",
            'bash "$LEGACY_DOWNLOAD" restore',
            "Legacy backup state remains",
        ):
            self.assertIn(token, self.source)
        main = self.source[self.source.index("main() {"):]
        self.assertLess(main.index("migrate_legacy_windows_profile"), main.index('"$PROFILE_PATH" install'))

    def test_installer_is_user_scoped_and_installs_only_missing_dependencies(self):
        self.assertIn('(( EUID != 0 ))', self.source)
        self.assertIn("sudo -v", self.source)
        self.assertIn("package_installed", self.source)
        for package in ("curl", "python3", "xfconf", "xfce4-terminal", "mousepad",
                        "gsettings-desktop-schemas", "python3-gi", "gir1.2-gtk-3.0"):
            self.assertIn(package, self.source)
        self.assertIn("sudo apt-get install -y --no-install-recommends", self.source)
        for forbidden in ("apt-get upgrade", "apt-get dist-upgrade", "apt-get autoremove"):
            self.assertNotIn(forbidden, self.source)

    def test_installer_supports_arch_package_names_without_system_upgrade(self):
        self.assertIn("pacman -S --needed --noconfirm", self.source)
        self.assertIn("python-gobject", self.source)
        self.assertIn("gtk3", self.source)
        self.assertNotIn("pacman -Syu", self.source)
        package_body = self.source[
            self.source.index("install_missing_packages() {"):
            self.source.index("\n}\n", self.source.index("install_missing_packages() {"))
        ]
        pre_distro_check = package_body.split('if [[ -r /etc/debian_version ]]', 1)[0]
        self.assertNotIn("apt-get", pre_distro_check)
        self.assertIn("elif command -v pacman", package_body)

    def test_installer_verifies_true_black_terminal_mousepad_and_wallpaper(self):
        for token in (
            "arch-kali-mint-oled-v1",
            'fill="#000000"',
            "ColorBackground=#000000",
            'id="flash-arch-kali-mint-oled"',
            "OLED profile, black wallpaper and desktop outputs verified",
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
        body = self.profile[self.profile.index("apply_theme() {"):self.profile.index("\n}\n", self.profile.index("apply_theme() {"))]
        self.assertNotIn("apply_xfce_windows10_taskbar", body)
        self.assertNotIn("write_windows10_light_oled_shell", body)

    def test_installer_installs_and_verifies_native_xfwm_control_panel(self):
        for token in (
            "flash-dwm",
            "flash-arch-kali-mint/apps/flash_dwm.py",
            "FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1",
            "FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1",
            "Xfwm4 OLED control-panel source is missing",
            "python3-gi",
            "gir1.2-gtk-3.0",
        ):
            self.assertIn(token, self.source)
        self.assertIn("install_kali_xfwm_control_panel", self.profile)


if __name__ == "__main__":
    unittest.main(verbosity=2)
