#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 Light OLED Linux desktop profile."""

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
                      "windows 10", "light oled", "white", "blue", "square-corner"):
            self.assertIn(value, help_text)

    def test_all_supported_desktops_have_native_linux_appearance_handlers(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "detect_desktop",
            "apply_plasma_appearance",
            "write_windows10_light_oled_kde_colorscheme",
            "FLASH-Elliot-OLED.colors",
            "plasma-apply-colorscheme",
            "plasma-apply-wallpaperimage",
            "apply_cinnamon_appearance",
            "write_cinnamon_theme",
            ".themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css",
            "org.cinnamon.theme",
            "org.cinnamon.desktop.background",
            "apply_gnome_light_preference",
            "org.gnome.desktop.interface accent-color",
            "apply_xfce_appearance",
            "DESKTOP_OVERRIDE",
            "--desktop",
        ):
            self.assertIn(value, source)

    def test_windows10_dark_hierarchy_is_linux_native_light-neutral_and_blue_css(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            'WINDOWS10_RELEASE="22H2"',
            "FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN",
            ".xfce4-panel.background",
            ".tasklist button",
            "navigation-sidebar row:selected",
            "popup-menu",
            "suggested-action",
            "#FFFFFF",
            "#F6F6F6",
            "#EEEEEE",
            "#1F1F1F",
            "#0078D7",
            "#CDE8FF",
            "border-radius: 0;",
            "write_windows10_light_oled_shell",
            "write_windows10_light_oled_kde_colorscheme",
            "apply_thunar_explorer_preferences",
            "DWM-equivalent",
            "Explorer-equivalent",
        ):
            self.assertIn(value, source)
        gtk3_start = source.index("write_gtk3_css() {")
        gtk4_start = source.index("write_gtk4_css() {", gtk3_start)
        active_windows_css = source[gtk3_start:gtk4_start]
        self.assertNotIn("#000000", active_windows_css)
        self.assertNotIn("#60CDFF", active_windows_css)
        self.assertIn("apply_desktop_specific", source)

    def test_legacy_theme_assets_remain_in_first_run_backup_and_restore_manifest(self):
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

    def test_repository_documents_windows10_light_oled_linux_design(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for value in (
            "Windows 10 Light OLED Workstation",
            "KDE Plasma",
            "Cinnamon",
            "22H2",
            "#FFFFFF",
            "#0078D7",
            "Linux-native",
            "Explorer-equivalent",
        ):
            self.assertIn(value, readme)


if __name__ == "__main__":
    unittest.main()
