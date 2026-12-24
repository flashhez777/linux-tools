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
                      "windows-11-inspired", "vain-inspired"):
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

    def test_fallen_angelcore_hierarchy_is_linux_monochrome_gtk_css(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "Fallen Angelcore Mono: gothic cathedral geometry",
            ".xfce4-panel.background",
            ".tasklist button",
            "navigation-sidebar row:selected",
            "popup-menu",
            "suggested-action",
            "#07080B",
            "#DDE1E8",
            "#343A45",
            "Angelcore hierarchy",
        ):
            self.assertIn(value, source)
        gtk3_start = source.index("write_gtk3_css() {")
        gtk4_start = source.index("write_gtk4_css() {", gtk3_start)
        active_gtk_css = source[gtk3_start:gtk4_start]
        self.assertNotIn("#00E5C0", active_gtk_css)
        self.assertNotIn("#60A5FA", active_gtk_css)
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

    def test_repository_playbook_documents_vain_inspired_original_linux_design(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for value in (
            "Elliot Workstation Playbook",
            "KDE Plasma",
            "Cinnamon",
            "Windows 11-inspired",
            "VAIN-inspired",
            "Toolbox",
            "Governor",
            "Kali/Linux-only",
        ):
            self.assertIn(value, readme)


if __name__ == "__main__":
    unittest.main()
