#!/usr/bin/env python3
"""Regression tests for the one-command FLASH Windows 10 Xfce installer."""
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-windows10-xfce-legacy.sh"


class Windows10XfceInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_help_works_when_piped_to_bash(self):
        result = subprocess.run(
            ["bash", "-s", "--", "--help"],
            input=self.source,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage:", result.stdout)
        self.assertIn("install", result.stdout)

    def test_installer_is_user_scoped_and_rejects_root(self):
        self.assertIn('(( EUID != 0 ))', self.source)
        self.assertIn('PROFILE_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"', self.source)
        self.assertNotIn("sudo bash \"$PROFILE_PATH\"", self.source)

    def test_installer_only_accepts_supported_debian_family_hosts(self):
        self.assertIn("/etc/os-release", self.source)
        self.assertIn("kali", self.source)
        self.assertIn("debian", self.source)
        self.assertIn("ubuntu", self.source)
        self.assertIn("linuxmint", self.source)
        self.assertIn("apt-get", self.source)

    def test_installer_installs_only_missing_desktop_dependencies(self):
        for package in (
            "xfconf", "xfce4-panel", "libgtk-3-bin", "curl",
            "build-essential", "pkg-config", "libgtk-3-dev", "libcanberra-dev",
            "libcanberra0", "libcanberra-gtk3-module",
            "libcanberra-pulse", "gnome-session-canberra", "sound-theme-freedesktop",
            "xfce4-screenshooter", "xfce4-clipman", "tint2", "wmctrl", "exo-utils",
        ):
            self.assertIn(package, self.source)
        self.assertIn('package_installed "$package" || missing+=("$package")', self.source)
        self.assertIn("sudo apt-get update", self.source)
        self.assertIn("sudo apt-get install -y --no-install-recommends", self.source)
        self.assertNotIn("apt-get upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("apt-get autoremove", self.source)

    def test_profile_download_is_https_validated_and_atomically_installed(self):
        self.assertIn("https://api.github.com/repos/flashhez777/linux-tools/contents/flash-windows10-light-oled-legacy.sh?ref=main", self.source)
        self.assertIn("# FLASH_OLED_DARK_MODE_KALI_V1", self.source)
        self.assertIn("write_windows10_tint2_taskbar() {", self.source)
        self.assertIn("panel_position = bottom center horizontal", self.source)
        self.assertIn("Exec=flash-start-menu", self.source)
        self.assertIn("Exec=flash-start-menu --search", self.source)
        self.assertIn("bash -n", self.source)
        self.assertIn("mv -f --", self.source)
        self.assertIn("mktemp", self.source)

    def test_installer_validates_full_windows10_panel_and_desktop_identity(self):
        self.assertIn("xfce_menu_plugins() {", self.source)
        self.assertIn("whiskermenu|applicationsmenu", self.source)
        self.assertIn("tint2", self.source)
        self.assertIn("wmctrl", self.source)
        self.assertIn("flash-start-menu", self.source)
        self.assertIn("apply_xfce_windows10_taskbar() {", self.source)
        self.assertIn("panel_position = bottom center horizontal", self.source)
        self.assertIn("panel_size = 100% 40", self.source)
        self.assertIn("write_windows10_desktop_identity() {", self.source)
        for forbidden in (
            "xfce4-panel --restart",
            "xfconf_array_set",
            "xfconf-query -c xfce4-panel --reset",
        ):
            self.assertNotIn(forbidden, self.source)

    def test_custom_flash_start_menu_does_not_require_or_create_a_whisker_plugin(self):
        profile = (ROOT / "flash-windows10-light-oled-legacy.sh").read_text(encoding="utf-8")
        self.assertIn("Exec=flash-start-menu", profile)
        self.assertIn("FLASH_WINDOWS10_START_MENU_V1", profile)
        self.assertNotIn("xfce4-panel --add=whiskermenu", profile)
        self.assertNotIn("xfce4-whiskermenu-plugin", self.source)

    def test_installer_runs_persistent_windows10_xfce_profile_and_checks_start_icon(self):
        self.assertIn('"$PROFILE_PATH" install --desktop xfce', self.source)
        self.assertIn("Exec=flash-start-menu", self.source)
        self.assertIn("FLASH_WINDOWS10_TINT2_V1", self.source)
        self.assertIn("flash-windows10-tint2.pid", self.source)
        self.assertIn("/proc/$taskbar_pid/cmdline", self.source)
        self.assertIn("Windows 10 Tint2 taskbar process and custom FLASH Start menu verified", self.source)

    def test_installer_does_not_overwrite_foreign_profile_or_follow_symlink(self):
        self.assertIn('[[ ! -L "$PROFILE_PATH" ]]', self.source)
        self.assertIn("Refusing to replace a non-FLASH file", self.source)

    def test_installer_handles_download_failure_and_cleans_temporary_files(self):
        self.assertIn("Download failed", self.source)
        self.assertIn("trap cleanup EXIT", self.source)
        self.assertIn("curl --fail --location", self.source)
        self.assertIn("--proto '=https'", self.source)


    def test_private_repository_download_uses_authenticated_contents_api(self):
        for value in (
            "https://api.github.com/repos/flashhez777/linux-tools/contents/flash-windows10-light-oled-legacy.sh?ref=main",
            "${GH_TOKEN:-${GITHUB_TOKEN:-}}",
            "gh auth token",
            "Authorization: Bearer",
            "application/vnd.github.raw+json",
            "private repository",
            "Contents: read",
        ):
            self.assertIn(value, self.source)

        self.assertIn("download_profile()", self.source)
        self.assertIn("Download failed: Windows 10 desktop profile", self.source)
        self.assertIn("gh auth login", self.source)


    def test_installer_requires_the_latest_terminal_mousepad_and_dwm_profile(self):
        for marker in (
            "WINDOWS10_THEME_VERSION=4",
            "write_xfce_terminal() {",
            "write_mousepad_colorscheme() {",
            "flash_dwm.py|FLASH_WINDOWS10_DWM_CONTROL_V1",
        ):
            self.assertIn(marker, self.source)
        self.assertIn('"$PROFILE_PATH" install --desktop xfce --motion balanced', self.source)

    def test_installer_verifies_terminal_mousepad_and_dwm_outputs(self):
        for marker in (
            "verify_desktop_extras()",
            "ColorBackground=#FFFFFF",
            "MiscCursorShape=TERMINAL_CURSOR_SHAPE_IBEAM",
            "flash-windows10-light-oled.xml",
            "FLASH_WINDOWS10_DWM_CONTROL_V1",
            'dwm_launcher="$HOME/.local/bin/flash-dwm"',
            "Windows 10 Terminal, Mousepad and Xfwm4 controls verified",
        ):
            self.assertIn(marker, self.source)

    def test_installer_ensures_terminal_and_mousepad_applications_exist(self):
        self.assertIn("xfce4-terminal mousepad", self.source)
        self.assertIn("command_name in xfconf-query xfce4-panel xfce4-terminal mousepad", self.source)


if __name__ == "__main__":
    unittest.main()
