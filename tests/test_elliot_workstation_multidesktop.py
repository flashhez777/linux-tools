#!/usr/bin/env python3
"""Regression tests for the FLASH Fallen Angelcore Mono Linux desktop profile."""

from pathlib import Path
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
                      "xfce", "mate", "performance", "restore",
                      "windows 11", "canary", "oled", "fluent"):
            self.assertIn(value, help_text)

    def test_all_supported_desktops_have_native_linux_appearance_handlers(self):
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
            "apply_gnome_dark_preference",
            "org.gnome.desktop.interface accent-color",
            "apply_xfce_appearance",
            "DESKTOP_OVERRIDE",
            "--desktop",
        ):
            self.assertIn(value, source)

    def test_windows11_canary_oled_hierarchy_is_linux_native_fluent_gtk_css(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            'WINDOWS11_CANARY_BUILD="29728.1002"',
            "FLASH_WINDOWS11_CANARY_GTK3_BEGIN",
            "FLASH_WINDOWS11_CANARY_GTK4_BEGIN",
            ".xfce4-panel.background",
            ".tasklist button",
            "navigation-sidebar row:selected",
            "popup-menu",
            "suggested-action",
            "#000000",
            "#60CDFF",
            "#003E68",
            "write_windows11_oled_shell",
            "write_windows11_kde_colorscheme",
            "apply_thunar_explorer_preferences",
            "DWM-equivalent",
            "Explorer-equivalent",
        ):
            self.assertIn(value, source)
        active_windows_css = source[
            source.index("write_windows11_oled_shell() {"):
            source.index("write_gtk2_theme() {")
        ]
        self.assertNotIn("#00E5C0", active_windows_css)
        self.assertNotIn("#60A5FA", active_windows_css)
        self.assertIn("apply_desktop_specific", source)

    def test_angelcore_theme_assets_are_in_first_run_backup_and_restore_manifest(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            ".local/share/color-schemes/FLASH-Fallen-Angelcore-Mono.colors",
            ".themes/FLASH-Fallen-Angelcore-Mono/index.theme",
            'install -d -m 0700 "$theme/cinnamon" "$theme/gnome-shell"',
            ".themes/FLASH-Fallen-Angelcore-Mono/cinnamon/cinnamon.css",
            ".themes/FLASH-Fallen-Angelcore-Mono/cinnamon/metadata.json",
            ".themes/FLASH-Fallen-Angelcore-Mono/gnome-shell/gnome-shell.css",
            ".config/gtk-3.0/gtk.css",
            ".config/gtk-4.0/gtk.css",
            ".themes/FLASH-Elliot-OLED/index.theme",
            "extend_file_backup_manifest",
            "restore_theme",
        ):
            self.assertIn(value, source)

    def test_package_is_kali_linux_only_and_contains_no_windows_or_powershell_script(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8").lower()
        self.assertFalse(WINDOWS_SCRIPT.exists(), "A Windows companion script must not be included")
        self.assertNotIn("powershell", source)
        self.assertNotIn(".ps1", source)
        self.assertIn("kali/linux-only", source)

    def test_repository_documents_windows11_canary_oled_linux_design(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for value in (
            "Windows 11 Canary OLED Workstation",
            "KDE Plasma",
            "Cinnamon",
            "29728.1002",
            "#000000",
            "Linux-native",
            "Explorer-equivalent",
        ):
            self.assertIn(value, readme)


if __name__ == "__main__":
    unittest.main()
