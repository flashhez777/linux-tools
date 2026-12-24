#!/usr/bin/env python3
"""Regression tests for the complete Windows 10 Light OLED visual identity."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-oled-dark-mode-kali.sh"
README = ROOT / "README.md"


class Windows10VisualIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_installer_parses_and_describes_the_full_visual_identity(self):
        syntax = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(
            ["bash", str(SCRIPT), "help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for value in ("Windows 10 icons", "Windows 10 cursor", "4K Hero wallpaper",
                      "desktop icons", "Task Manager", "File Explorer"):
            self.assertIn(value.lower(), help_result.stdout.lower())

    def test_default_windows_10_hero_wallpaper_is_real_validated_4k_jpeg(self):
        for value in (
            "flash-windows10-default-hero-4k.jpg",
            "img0_3840x2160.jpg",
            "jpeg_is_3840x2160",
            "3840",
            "2160",
            "WINDOWS10_DEFAULT_WALLPAPER_URL",
            "create_windows10_light_oled_wallpaper",
            "WINDOWS10_ACTIVE_WALLPAPER",
            "wallpaper.jpg",
        ):
            self.assertIn(value, self.source)
        self.assertIn("The local SVG is used only as a network-failure fallback", self.source)

    def test_installer_builds_a_complete_native_windows_10_icon_theme(self):
        for value in (
            "write_windows10_icon_theme",
            "FLASH-Windows10-Light",
            ".local/share/icons/FLASH-Windows10-Light",
            "start-here.svg",
            "system-file-manager.svg",
            "utilities-system-monitor.svg",
            "utilities-terminal.svg",
            "folder.svg",
            "folder-open.svg",
            "user-home.svg",
            "user-desktop.svg",
            "user-trash.svg",
            "computer.svg",
            "network-workgroup.svg",
            "drive-harddisk.svg",
            "drive-removable-media.svg",
            "application-pdf.svg",
            "image-x-generic.svg",
            "video-x-generic.svg",
            "audio-x-generic.svg",
            "package-x-generic.svg",
            "gtk-update-icon-cache",
        ):
            self.assertIn(value, self.source)

    def test_windows_10_start_explorer_and_task_manager_use_the_custom_icons(self):
        for value in (
            "Icon=start-here",
            "Icon=system-file-manager",
            "Icon=utilities-system-monitor",
            "Icon=utilities-terminal",
            "WINDOWS10_ICON_THEME",
            "org.gnome.desktop.interface icon-theme",
            "org.cinnamon.desktop.interface icon-theme",
            "kwriteconfig6 --file kdeglobals --group Icons --key Theme",
        ):
            self.assertIn(value, self.source)

    def test_windows_pointer_theme_size_and_session_environment_are_applied(self):
        for value in (
            "write_windows10_cursor_theme",
            "FLASH-Windows10-Cursors",
            ".local/share/icons/FLASH-Windows10-Cursors/index.theme",
            "Xcursor.theme",
            "Xcursor.size",
            "XCURSOR_THEME=FLASH-Windows10-Cursors",
            "XCURSOR_SIZE=24",
            "/Gtk/CursorThemeName",
            "/Gtk/CursorThemeSize",
            "cursor-theme",
            "cursor-size",
            "cursorSize 24",
        ):
            self.assertIn(value, self.source)

    def test_xfce_desktop_shows_windows_style_system_icons_and_sizes(self):
        for value in (
            "apply_xfce_desktop_icons",
            "/desktop-icons/style",
            "/desktop-icons/icon-size",
            "/desktop-icons/file-icons/show-home",
            "/desktop-icons/file-icons/show-filesystem",
            "/desktop-icons/file-icons/show-trash",
            "/desktop-icons/file-icons/show-device-fixed",
            "/desktop-icons/file-icons/show-device-removable",
            "/desktop-icons/file-icons/show-network-removable",
            "48 uint",
        ):
            self.assertIn(value, self.source)

    def test_all_new_user_asset_paths_are_backed_up_and_directory_restore_is_safe(self):
        for value in (
            ".local/share/icons/FLASH-Windows10-Light",
            ".local/share/icons/FLASH-Windows10-Cursors",
            ".config/environment.d/90-flash-windows10-cursor.conf",
            ".Xresources",
            ".local/share/backgrounds/flash-windows10-default-hero-4k.jpg",
            'rm -rf -- "$target"',
        ):
            self.assertIn(value, self.source)

    def test_docs_describe_wallpaper_source_and_windows_10_icon_mouse_design(self):
        for value in (
            "Windows 10 Hero",
            "3840×2160",
            "Windows 10 icon theme",
            "Windows-style pointer",
            "cursor size 24",
            "Recycle Bin",
            "This PC",
            "Microsoft",
            "sunjw.us",
        ):
            self.assertIn(value.lower(), self.readme.lower())


if __name__ == "__main__":
    unittest.main()
