#!/usr/bin/env python3
"""Regression tests for the FLASH Kali-first Arch/Kali/Mint true-OLED profile."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LINUX_SCRIPT = ROOT / "flash-oled-dark-mode-kali.sh"
LINUX_INSTALLER = ROOT / "install-flash-oled-kali.sh"
LEGACY_PROFILE = ROOT / "flash-windows10-light-oled-legacy.sh"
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
        for value in (
            "--desktop", "plasma", "gnome", "cinnamon", "xfce", "mate",
            "performance", "restore", "arch", "kali", "linux mint",
            "true oled", "pure black", "arch blue", "kali cyan", "mint green",
        ):
            self.assertIn(value, help_text)

    def test_supported_desktops_have_native_linux_appearance_handlers(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            "detect_desktop",
            "apply_arch_kali_mint_desktop",
            "write_kde_color_scheme",
            "FLASH-Arch-Kali-Mint-OLED.colors",
            "plasma-apply-colorscheme",
            "plasma-apply-wallpaperimage",
            "org.cinnamon.desktop.interface",
            "org.cinnamon.desktop.background",
            "org.gnome.desktop.interface",
            "org.mate.interface",
            "apply_arch_kali_mint_desktop",
            "DESKTOP_OVERRIDE",
            "--desktop",
        ):
            self.assertIn(value, source)

    def test_true_oled_palette_is_used_by_active_gtk_terminal_and_editor_profiles(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        expected = (
            "gtk3_css() {",
            "gtk4_css() {",
            "write_gtk_profile",
            "write_kali_terminal",
            "write_arch_kali_mint_mousepad",
            "#000000",
            "#1793D1",
            "#38BDF8",
            "#87CF3E",
            "#E6EDF3",
            "FLASH_KALI_OLED_BEGIN",
            "FLASH_KALI_OLED_END",
            "TitleInitial 'Kali Linux Terminal'",
            "flash-arch-kali-mint-oled",
        )
        for value in expected:
            self.assertIn(value, source)
        apply_start = source.index("apply_theme() {")
        apply_end = source.index("\n}\n", apply_start)
        active_apply = source[apply_start:apply_end]
        for value in (
            "write_gtk_profile",
            "write_kali_terminal",
            "write_arch_kali_mint_mousepad",
            "apply_arch_kali_mint_desktop",
        ):
            self.assertIn(value, active_apply)
        for legacy_value in (
            "write_windows10_light_oled_shell",
            "write_windows10_icon_theme",
            "write_windows10_sound_theme",
            "apply_xfce_windows10_taskbar",
        ):
            self.assertNotIn(legacy_value, active_apply)

    def test_native_kali_panel_menu_icons_and_sound_identity_are_preserved(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        function_start = source.index("apply_arch_kali_mint_desktop() {")
        function_end = source.index("\n}\n", function_start)
        body = source[function_start:function_end]
        for phrase in (
            "Xfce native panel and Kali menu layout are preserved",
            "does not replace Kali's panel",
            "does not replace Kali's panel or application menu",
            "does not replace the installed Kali icon pack",
            "does not replace the active sound theme",
        ):
            self.assertIn(phrase, body + source)
        for forbidden in (
            "xfce4-panel --quit",
            "xfce4-panel --restart",
            "tint2 -c",
            "xfce4-panel --add",
        ):
            self.assertNotIn(forbidden, body)
        self.assertIn("choose_arch_kali_mint_assets() {", source)
        self.assertIn("current_icon", source)
        self.assertIn("current_cursor", source)

    def test_native_xfwm4_compositor_is_tuned_without_starting_a_second_compositor(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        function_start = source.index("apply_arch_kali_mint_desktop() {")
        function_end = source.index("\n}\n", function_start)
        body = source[function_start:function_end]
        for value in (
            "xfwm4 /general/use_compositing",
            "xfwm4 /general/vblank_mode",
            "xfwm4 /general/show_frame_shadow",
            "xfwm4 /general/click_to_focus",
            "xfwm4 /general/snap_to_windows",
            "does not launch a second compositor",
        ):
            self.assertIn(value, body)
        self.assertNotIn("picom --daemon", source.lower())
        self.assertNotIn("compton --daemon", source.lower())
        self.assertIn("install_kali_xfwm_control_panel", body)

    def test_first_run_backup_restores_all_new_oled_files_and_settings(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        for value in (
            ".local/share/backgrounds/flash-arch-kali-mint-oled.svg",
            ".local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml",
            ".local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors",
            ".local/lib/flash-arch-kali-mint/apps/flash_dwm.py",
            ".local/bin/flash-dwm",
            ".local/share/applications/flash-dwm.desktop",
            "extend_file_backup_manifest",
            "restore_xfconf",
            "restore_gsettings",
        ):
            self.assertIn(value, source)

    def test_legacy_windows_profile_is_preserved_separately_and_migrated_safely(self):
        self.assertTrue(LEGACY_PROFILE.is_file())
        legacy = LEGACY_PROFILE.read_text(encoding="utf-8")
        self.assertIn("FLASH Windows 10 Light OLED", legacy)
        self.assertIn("write_windows10_tint2_taskbar", legacy)
        source = LINUX_SCRIPT.read_text(encoding="utf-8")
        installer = LINUX_INSTALLER.read_text(encoding="utf-8")
        self.assertIn("migrate_legacy_windows_profile() {", installer)
        migration = installer[installer.index("migrate_legacy_windows_profile() {"):]
        self.assertIn('bash "$LEGACY_DOWNLOAD" restore', migration)
        self.assertIn("LEGACY_PROFILE_URL", installer)
        self.assertIn("FLASH_OLED_DARK_MODE_KALI_V1", installer)
        self.assertNotIn("migrate_windows10_profile", source)

    def test_package_has_no_windows_or_powershell_companion(self):
        source = LINUX_SCRIPT.read_text(encoding="utf-8").lower()
        self.assertFalse(WINDOWS_SCRIPT.exists(), "A Windows companion script must not be included")
        self.assertNotIn("powershell", source)
        self.assertNotIn(".ps1", source)
        self.assertIn("kali-first", source)

    def test_repository_documents_the_kali_first_true_oled_design(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for value in (
            "FLASH Arch × Kali × Linux Mint — True OLED Dark Mode",
            "Kali-first",
            "Arch blue",
            "Kali cyan",
            "Mint green",
            "#000000",
            "#1793D1",
            "#38BDF8",
            "#87CF3E",
            "Linux-native",
            "native panel",
            "flash-dwm",
            "install-flash-oled-kali.sh",
        ):
            self.assertIn(value, readme)


if __name__ == "__main__":
    unittest.main()
