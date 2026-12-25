#!/usr/bin/env python3
"""Regression tests for the FLASH Arch × Kali × Mint true-OLED profile."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"
INSTALLER = ROOT / "install-flash-oled-kali.sh"
LEGACY_PROFILE = ROOT / "flash-windows10-light-oled-legacy.sh"


def function_body(source: str, name: str) -> str:
    start = source.index(name + "() {")
    end = source.find("\n}\n", start)
    if end < 0:
        raise AssertionError(f"Unterminated function: {name}")
    return source[start:end + 3]


class ArchKaliMintOledTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PROFILE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.legacy = LEGACY_PROFILE.read_text(encoding="utf-8")

    def test_profile_parses_and_describes_the_hybrid_identity(self):
        syntax = subprocess.run(["bash", "-n", str(PROFILE)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(["bash", str(PROFILE), "help"], capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for token in ("Arch", "Kali", "Linux Mint", "OLED", "pure black", "restore"):
            self.assertIn(token.lower(), help_result.stdout.lower())

    def test_profile_identity_and_palette_are_true_oled_black(self):
        for token in (
            "# FLASH_ARCH_KALI_MINT_OLED_V1",
            "FLASH_ARCH_KALI_MINT_OLED_V1",
            "#000000",
            "#1793D1",
            "#38BDF8",
            "#87CF3E",
            "#E6EDF3",
            "prefer-dark",
        ):
            self.assertIn(token, self.source)

    def test_apply_path_uses_native_kali_desktop_without_windows_shell_replacement(self):
        body = function_body(self.source, "apply_theme")
        for token in (
            "write_gtk_profile",
            "write_kali_terminal",
            "write_arch_kali_mint_mousepad",
            "apply_arch_kali_mint_desktop",
        ):
            self.assertIn(token, body)
        for forbidden in (
            "write_windows10_icon_theme",
            "write_windows10_sound_theme",
            "write_windows10_cursor_theme",
            "write_windows10_light_oled_shell",
            "apply_xfce_windows10_taskbar",
            "write_windows10_desktop_identity",
        ):
            self.assertNotIn(forbidden, body)

    def test_native_panel_and_kali_menu_are_not_replaced_or_reordered(self):
        body = function_body(self.source, "apply_arch_kali_mint_desktop")
        for forbidden in ("xfce4-panel --quit", "xfce4-panel --restart", "tint2", "plugin-ids", "xfce4-panel|"):
            self.assertNotIn(forbidden, body)
        self.assertIn("Xfce native panel and Kali menu layout are preserved", self.source)
        self.assertIn("stop_windows10_tint2_taskbar", self.legacy)
        self.assertIn("migrate_legacy_windows_profile", self.installer)

    def test_terminal_uses_a_kali_dark_palette_and_preserves_terminal_workflow(self):
        body = function_body(self.source, "write_kali_terminal")
        for token in (
            "ColorBackground '#000000'",
            "ColorForeground '#E6EDF3'",
            "ColorCursor '#38BDF8'",
            "ColorSelection '#12364A'",
            "#87CF3E",
            "Kali Linux",
            "MiscMenubarDefault 'TRUE'",
        ):
            self.assertIn(token, body)
        self.assertNotIn("Command Prompt", body)
        self.assertNotIn("TERMINAL_TITLE_REPLACE", body)

    def test_mousepad_uses_black_editor_canvas_with_blue_cyan_and_mint_syntax(self):
        body = function_body(self.source, "write_arch_kali_mint_mousepad")
        for token in (
            'id="flash-arch-kali-mint-oled"',
            'value="#000000"',
            'value="#E6EDF3"',
            'value="#1793D1"',
            'value="#38BDF8"',
            'value="#87CF3E"',
            "color-scheme",
            "show-line-numbers",
        ):
            self.assertIn(token, body)

    def test_xfwm_compositor_is_tuned_without_installing_a_second_compositor(self):
        body = function_body(self.source, "apply_arch_kali_mint_desktop")
        for token in (
            "xfwm4 /general/use_compositing",
            "xfwm4 /general/vblank_mode",
            "xfwm4 /general/show_frame_shadow",
            "xfwm4 /general/click_to_focus",
            "xfwm4 /general/snap_to_windows",
            "does not launch a second compositor",
        ):
            self.assertIn(token, body.lower() if token.startswith("does") else body)
        self.assertNotIn("picom --daemon", self.source.lower())
        self.assertNotIn("compton --daemon", self.source.lower())

    def test_native_icon_theme_is_selected_instead_of_a_replacement_icon_pack(self):
        body = function_body(self.source, "choose_arch_kali_mint_assets")
        for token in ("Kali", "Mint", "Papirus-Dark", "Flat-Remix-Blue-Dark", "Adwaita"):
            self.assertIn(token, body)
        self.assertNotIn("write_windows10_icon_theme", function_body(self.source, "apply_theme"))

    def test_first_run_backup_covers_new_wallpaper_and_color_scheme_files(self):
        targets = function_body(self.source, "target_files")
        for token in (
            ".local/share/backgrounds/flash-arch-kali-mint-oled.svg",
            ".local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml",
            ".local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors",
        ):
            self.assertIn(token, targets)
        self.assertIn("extend_file_backup_manifest", self.source)
        self.assertIn("restore_xfconf", self.source)
        self.assertIn("restore_gsettings()", self.source)

    def test_installer_restores_the_legacy_windows_shell_before_applying_the_native_theme(self):
        body = function_body(self.installer, "migrate_legacy_windows_profile")
        for token in ('bash "$LEGACY_DOWNLOAD" restore', "LEGACY_STATE", "OLED_MARKER_FILE",
                      "Legacy profile restore did not finish cleanly"):
            self.assertIn(token, body)
        legacy_restore = function_body(self.legacy, "restore_theme")
        self.assertIn("stop_windows10_tint2_taskbar", legacy_restore)
        self.assertIn("restart_xfce_panel", legacy_restore)
        self.assertIn("WINDOWS10_TINT2_MARKER", self.legacy)
        installer_main = function_body(self.installer, "main")
        self.assertIn("migrate_legacy_windows_profile", installer_main)
        self.assertLess(installer_main.index("migrate_legacy_windows_profile"),
                        installer_main.index('"$PROFILE_PATH" install'))

    def test_apply_and_restore_are_idempotent_and_user_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            home.mkdir()
            env = os.environ.copy()
            env.update({
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home / ".config"),
                "XDG_DATA_HOME": str(home / ".local/share"),
                "XDG_STATE_HOME": str(home / ".local/state"),
                "FLASH_DESKTOP": "xfce",
                "FLASH_OLED_AUTOSTART": "1",
            })
            for _ in range(2):
                applied = subprocess.run(
                    ["bash", str(PROFILE), "apply", "--desktop", "xfce", "--motion", "balanced"],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(applied.returncode, 0, applied.stderr + applied.stdout)
                css = (home / ".config/gtk-3.0/gtk.css").read_text(encoding="utf-8")
                self.assertIn("#000000", css)
                self.assertIn("#38BDF8", css)
                self.assertTrue((home / ".local/share/backgrounds/flash-arch-kali-mint-oled.svg").is_file())
                self.assertFalse((home / ".config/tint2/flash-windows10.tint2rc").exists())
            restored = subprocess.run(
                ["bash", str(PROFILE), "restore"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(restored.returncode, 0, restored.stderr + restored.stdout)
            self.assertFalse((home / ".config/gtk-3.0/gtk.css").exists())
            self.assertFalse((home / ".local/share/backgrounds/flash-arch-kali-mint-oled.svg").exists())

    def test_legacy_windows_theme_is_preserved_as_a_separate_rollback_source(self):
        self.assertTrue(LEGACY_PROFILE.is_file())
        legacy = LEGACY_PROFILE.read_text(encoding="utf-8")
        self.assertIn("FLASH Windows 10 Light OLED", legacy)
        self.assertIn("write_windows10_tint2_taskbar", legacy)

    def test_xfwm_control_panel_uses_the_same_true_oled_accent_palette(self):
        app = (ROOT / "apps/flash_dwm.py").read_text(encoding="utf-8")
        for token in ("background: #000000", "#080D12", "#1793D1", "#38BDF8", "#87CF3E", "#E6EDF3"):
            self.assertIn(token, app)
        for legacy in ("background: #ffffff", "Windows 10 window, compositor", "Apply Windows 10 preset"):
            self.assertNotIn(legacy, app)
    def test_xfwm_panel_is_installed_as_a_native_kali_app_and_launcher(self):
        install_body = function_body(self.source, "install_kali_xfwm_control_panel")
        for token in (
            "apps/flash_dwm.py",
            "FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1",
            "FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1",
            "write_managed_desktop_entry",
            "Xfwm4 Compositor Tuning",
        ):
            self.assertIn(token, install_body)
        self.assertIn("install_kali_xfwm_control_panel", function_body(self.source, "apply_arch_kali_mint_desktop"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
