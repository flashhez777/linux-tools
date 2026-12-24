#!/usr/bin/env python3
"""Regression tests for the FLASH Elliot Workstation multi-desktop design profile."""

import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LINUX_SCRIPT = ROOT / "flash-oled-dark-mode-kali.sh"
WINDOWS_SCRIPT = ROOT / "windows" / "flash-oled-dark-mode-windows11.ps1"


class ElliotWorkstationMultiDesktopTests(unittest.TestCase):
    def test_linux_installer_parses_and_documents_supported_desktops(self):
        syntax = subprocess.run(
            ["bash", "-n", str(LINUX_SCRIPT)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(
            ["bash", str(LINUX_SCRIPT), "help"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        help_text = help_result.stdout.lower()
        for value in ("--desktop", "plasma", "gnome", "cinnamon", "mint",
                      "xfce", "mate", "performance", "restore"):
            self.assertIn(value, help_text)

    def test_linux_installer_detects_and_styles_kde_plasma_and_cinnamon(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "detect_desktop",
            "apply_plasma_appearance",
            "write_kde_colorscheme",
            "FLASH-Elliot-OLED.colors",
            "plasma-apply-colorscheme",
            "plasma-apply-wallpaperimage",
            "apply_cinnamon_appearance",
            "write_cinnamon_theme",
            ".themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css",
            "org.cinnamon.theme",
            "org.cinnamon.desktop.background",
        ):
            self.assertIn(value, source)

    def test_linux_installer_has_gnome_accent_and_desktop_override(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "org.gnome.desktop.interface accent-color",
            "FLASH_DESKTOP",
            "--desktop",
            "apply_gnome_dark_preference",
            "org.gnome.shell.extensions.user-theme",
        ):
            self.assertIn(value, source)

    def test_theme_files_are_in_first_run_backup_and_restore_manifest(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            ".local/share/color-schemes/FLASH-Elliot-OLED.colors",
            ".themes/FLASH-Elliot-OLED/index.theme",
            ".themes/FLASH-Elliot-OLED/gtk-3.0/gtk.css",
            ".themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css",
            ".themes/FLASH-Elliot-OLED/gnome-shell/gnome-shell.css",
            "extend_file_backup_manifest",
            "restore_theme",
        ):
            self.assertIn(value, source)

    def test_windows_11_profile_is_reversible_and_uses_a_native_custom_wallpaper(self):
        self.assertTrue(WINDOWS_SCRIPT.is_file(), "Windows 11 companion script is missing")
        source = WINDOWS_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "[CmdletBinding(SupportsShouldProcess",
            "AppsUseLightTheme",
            "SystemUsesLightTheme",
            "EnableTransparency",
            "AccentColorMenu",
            "AccentPalette",
            "SystemParametersInfo",
            "SPI_SETDESKWALLPAPER",
            "FLASH-Elliot-OLED",
            "function Save-OriginalState",
            "function Restore-OriginalState",
            "param(",
        ):
            self.assertIn(value, source)
        lowered = source.lower()
        for unsafe in (
            "disable defender",
            "disable windows update",
            "disable automatic updates",
            "tamperprotection",
            "set-mppreference -disablerealtimemonitoring",
        ):
            self.assertNotIn(unsafe, lowered)

    def test_windows_script_can_be_parsed_when_powershell_is_available(self):
        executable = shutil.which("pwsh") or shutil.which("powershell")
        if not executable:
            self.skipTest("PowerShell is not installed on this Linux test runner")
        command = (
            "$tokens=$null; $errors=$null; "
            "[System.Management.Automation.Language.Parser]::ParseFile("
            f"'{WINDOWS_SCRIPT.as_posix()}',[ref]$tokens,[ref]$errors) | Out-Null; "
            "if ($errors.Count) { $errors | Out-String | Write-Error; exit 1 }"
        )
        result = subprocess.run(
            [executable, "-NoProfile", "-Command", command],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_repository_playbook_documents_vain_inspired_original_design_and_safe_scope(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for value in (
            "Elliot Workstation Playbook",
            "KDE Plasma",
            "Cinnamon",
            "Windows 11",
            "VAIN-inspired",
            "Defender",
            "Windows Update",
        ):
            self.assertIn(value, readme)


if __name__ == "__main__":
    unittest.main()
