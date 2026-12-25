#!/usr/bin/env python3
"""Regression tests for the complete Windows 10 Light OLED visual identity."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-windows10-light-oled-legacy.sh"
README = ROOT / "docs" / "FLASH-WINDOWS10-LEGACY.md"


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
        for value in ("Windows 10 icon theme", "cursor", "4K Hero wallpaper",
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
            "WINDOWS10_DEFAULT_WALLPAPER_FILE",
        ):
            self.assertIn(value, self.source)
        self.assertIn("The local SVG is used only as a network-failure fallback", self.source)

    def test_installer_builds_a_complete_native_windows_10_icon_theme(self):
        for value in (
            "write_windows10_icon_theme",
            "FLASH-Windows10-Light",
            ".local/share/icons/FLASH-Windows10-Light",
            "start-here|start|apps",
            "system-file-manager|file-manager|apps",
            "utilities-system-monitor|taskmgr|apps",
            "utilities-terminal|terminal|apps",
            "folder|folder|places",
            "folder-open|folder-open|places",
            "user-home|home|places",
            "user-desktop|desktop|places",
            "user-trash|trash|places",
            "computer|computer|places",
            "network-workgroup|network|places",
            "drive-harddisk|drive|devices",
            "drive-removable-media|usb|devices",
            "application-pdf|pdf|mimetypes",
            "image-x-generic|image|mimetypes",
            "video-x-generic|video|mimetypes",
            "audio-x-generic|audio|mimetypes",
            "package-x-generic|package|mimetypes",
            "gtk-update-icon-cache",
        ):
            self.assertIn(value, self.source)

    def test_windows_10_start_explorer_and_task_manager_use_the_custom_icons(self):
        for value in (
            "start-here|start|apps",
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
            'local root="$HOME/.local/share/icons/$WINDOWS10_CURSOR_THEME"',
            'cat > "$root/index.theme"',
            "Xcursor.theme",
            "Xcursor.size",
            "XCURSOR_THEME=$WINDOWS10_CURSOR_THEME",
            "XCURSOR_SIZE=$WINDOWS10_CURSOR_SIZE",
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


    def test_tint2_taskbar_keeps_original_xfce_panel_state_for_rollback(self):
        start = self.source.index("apply_xfce_windows10_taskbar() {")
        end = self.source.index("\n}\n", start)
        panel_function = self.source[start:end]
        self.assertIn("write_windows10_tint2_taskbar", panel_function)
        for forbidden in (
            "xfconf_set xfce4-panel",
            "xfconf_array_set",
            "plugin-ids",
            "xfce4-panel --quit",
        ):
            self.assertNotIn(forbidden, panel_function)
        tint2_start = self.source.index("write_windows10_tint2_taskbar() {")
        wrapper_start = self.source.index('cat > "$wrapper_tmp" <<\'FLASH_TASKBAR_WRAPPER\'', tint2_start)
        tint2_config_builder = self.source[tint2_start:wrapper_start]
        for value in ("panel_position = bottom center horizontal",
                      "panel_size = 100% 40", "Exec=flash-start-menu"):
            self.assertIn(value, tint2_config_builder)
        wrapper_end = self.source.index("\nFLASH_TASKBAR_WRAPPER", wrapper_start)
        wrapper = self.source[wrapper_start:wrapper_end]
        self.assertIn("nohup tint2 -c", wrapper)
        self.assertIn("xfce4-panel --quit", wrapper)
        self.assertIn("stop_windows10_tint2_taskbar", self.source)
        self.assertIn("restore_xfconf_arrays", self.source)

    def test_xfce_desktop_uses_windows_named_pc_and_recycle_bin_shortcuts(self):
        body_start = self.source.index("write_windows10_desktop_identity() {")
        body_end = self.source.index("\n}\n", body_start)
        body = self.source[body_start:body_end]
        for value in (
            "This PC.desktop",
            "Recycle Bin.desktop",
            "Name=This PC",
            "Name=Recycle Bin",
            "computer",
            "trash",
            "WINDOWS10_DESKTOP_IDENTITY_MARKER",
        ):
            self.assertIn(value, body)
        self.assertIn('WINDOWS10_DESKTOP_IDENTITY_MARKER="FLASH_WINDOWS10_DESKTOP_IDENTITY_V1"', self.source)
        icons_start = self.source.index("apply_xfce_desktop_icons() {")
        icons_end = self.source.index("\n}\n", icons_start)
        icons = self.source[icons_start:icons_end]
        for value in (
            "/desktop-icons/file-icons/show-home false",
            "/desktop-icons/file-icons/show-filesystem false",
            "/desktop-icons/file-icons/show-trash false",
            "write_windows10_desktop_identity",
        ):
            self.assertIn(value, icons)

    def test_kali_undercover_toggle_is_hidden_with_reversible_user_desktop_overrides(self):
        body_start = self.source.index("write_windows10_desktop_identity() {")
        body_end = self.source.index("\n}\n", body_start)
        body = self.source[body_start:body_end]
        self.assertIn("Hidden=true", body)
        self.assertIn("NoDisplay=true", body)
        self.assertIn("kali-undercover.desktop", body)
        target_start = self.source.index("target_files() {")
        target_end = self.source.index("\n}\n", target_start)
        targets = self.source[target_start:target_end]
        self.assertIn(".local/share/applications/kali-undercover.desktop", targets)
        self.assertIn(".local/share/applications/org.kali.kaliundercover.desktop", targets)

    def test_docs_describe_wallpaper_source_and_windows_10_icon_mouse_design(self):
        for value in (
            "Windows 10 Hero",
            "3840×2160",
            "Windows 10 icon theme",
            "Windows-style pointer",
            "24px",
            "Recycle Bin",
            "This PC",
            "Microsoft",
            "sunjw.us",
        ):
            self.assertIn(value.lower(), self.readme.lower())


    def test_windows_10_cursor_theme_contains_real_pointer_assets_not_only_inheritance(self):
        for value in (
            "WINDOWS10_CURSOR_SOURCE_COMMIT",
            "79d13bb90eb9346a40a2da5a1f5cb24cb919f256",
            "codeload.github.com/yeyushengfan258/Win10OS-cursors",
            "dist/cursors",
            "LICENSE",
            "FLASH-Windows10-Cursors",
            "left_ptr",
            "default",
            "text",
            "watch",
            "hand2",
            "bottom_right_corner",
            "Win10OS Cursors",
            "GPL-3.0",
            "Inherits=Adwaita",
        ):
            self.assertIn(value, self.source)

        self.assertIn("The actual Windows 10 cursor pack could not be downloaded", self.source)
        self.assertIn("Inherits=DMZ-White,Adwaita", self.source)


    def test_cursor_update_keeps_required_xfce_desktop_helpers(self):
        for helper in ("apply_xfce_desktop_icons", "choose_existing_icon_theme"):
            self.assertIn(helper + "() {", self.source)


    def test_existing_xfce_start_menu_uses_original_windows_logo_icon(self):
        for value in (
            "xfce_menu_plugins() {",
            "xfce4-whiskermenu|start|apps",
            "org.xfce.panel.whiskermenu|start|apps",
            "xfce4-panel-menu|start|apps",
            "applicationsmenu|start|apps",
            "button-icon",
            "start-here",
            "show-button-icon",
            "show-button-title",
        ):
            self.assertIn(value, self.source)

        self.assertIn('button-title" "Start"', self.source)
        self.assertIn('apply_windows10_start_menu() {', self.source)
        self.assertIn("apply_windows10_start_menu\n", self.source)

    def test_start_menu_preferences_are_version_aware_and_reversible(self):
        for value in (
            "apply_windows10_whiskermenu_xfconf()",
            "apply_windows10_applicationsmenu_xfconf()",
            "set_whiskermenu_rc_value()",
            "whiskermenu-$plugin_id.rc",
            "launcher-show-name",
            "launcher-show-description",
            "launcher-show-tooltip",
            "recent-items-max",
            "favorites-in-recent",
            "default-category",
            "display-recent-default",
            "menu-width",
            "menu-height",
            "menu-opacity",
            "xfce_menu_plugins)",
        ):
            self.assertIn(value, self.source)

        self.assertIn("No existing Whisker/Applications Menu plugin was found", self.source)
        self.assertIn("no panel item was created or changed", self.source)

    def test_start_menu_upgrade_does_not_reorder_or_restart_the_panel(self):
        start = self.source.index("apply_windows10_start_menu() {")
        end = self.source.index("\n}\n", start)
        menu_function = self.source[start:end]
        for forbidden in (
            "xfconf_array_set",
            "/panels/panel-",
            "/panels|",
            "restart_xfce_panel",
            "xfce4-panel --restart",
            "plugin-ids",
        ):
            self.assertNotIn(forbidden, menu_function)

        self.assertIn("target_files", self.source)
        self.assertIn("xfconf_targets", self.source)
        self.assertIn("save_xfconf_backup", self.source)


    def test_start_logo_is_original_windows_10_transparent_dark_mark(self):
        start = self.source.index('    start)')
        end = self.source.index('    ;;', start)
        artwork = self.source[start:end]
        self.assertIn('fill="#1F1F1F"', artwork)
        self.assertNotIn('fill="#FFFFFF"', artwork)
        self.assertNotIn('fill="#0078D7"', artwork)
        for pane in (
            "M4 13 28 9v20H4z",
            "M34 8 60 4v25H34z",
            "M4 35h24v20L4 51z",
            "M34 35h26v25l-26-5z",
        ):
            self.assertIn(pane, artwork)



    def test_legacy_whisker_backup_discovery_does_not_spawn_xfconf_queries(self):
        start = self.source.index("target_files() {")
        end = self.source.index("\n}\n", start)
        target_files = self.source[start:end]
        self.assertIn("whiskermenu-[0-9]*.rc", target_files)
        self.assertIn('[[ -f "$legacy_whisker_file" && ! -L "$legacy_whisker_file" ]]', target_files)
        self.assertNotIn("xfce_menu_plugins", target_files)


    def test_modern_whisker_uses_favorites_enum_and_legacy_rc_uses_boolean(self):
        menu_start = self.source.index("apply_windows10_whiskermenu_xfconf() {")
        menu_end = self.source.index("\n}\n", menu_start)
        modern = self.source[menu_start:menu_end]
        self.assertIn('"$root/default-category" 0 int', modern)
        self.assertNotIn('"$root/display-recent-default"', modern)

        legacy_marker = "done <<'WHISKERSETTINGS'\n"
        legacy_start = self.source.index(legacy_marker) + len(legacy_marker)
        legacy_end = self.source.index("\nWHISKERSETTINGS", legacy_start)
        legacy = self.source[legacy_start:legacy_end]
        self.assertIn("default-category|0", legacy)
        self.assertIn("display-recent-default|false", legacy)


    def test_xfce_builds_and_selects_its_own_windows10_gtk_theme_before_session_setup(self):
        picker_start = self.source.index("choose_existing_theme() {")
        picker_end = self.source.index("\n}\n", picker_start)
        picker = self.source[picker_start:picker_end]
        self.assertIn('candidates=("FLASH-Windows10-Light-OLED"', picker)

        writer_start = self.source.index("write_windows10_xfce_gtk_theme() {")
        writer_end = self.source.index("\n}\n", writer_start)
        writer = self.source[writer_start:writer_end]
        for value in (
            "FLASH-Windows10-Light-OLED",
            "gtk-3.0/gtk.css",
            "gtk-4.0/gtk.css",
            "index.theme",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN",
            "FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN",
        ):
            self.assertIn(value, writer)

        apply_start = self.source.index("apply_theme() {")
        apply_end = self.source.index("\n}\n", apply_start)
        apply = self.source[apply_start:apply_end]
        self.assertLess(
            apply.index("write_windows10_light_oled_shell"),
            apply.index("apply_desktop_specific"),
        )

    def test_windows10_xfwm_theme_has_discoverable_index_and_managed_backup(self):
        writer_start = self.source.index("write_windows10_xfwm_theme() {")
        writer_end = self.source.index("\n}\n", writer_start)
        writer = self.source[writer_start:writer_end]
        self.assertIn('.themes/FLASH-Windows10/index.theme', self.source)
        self.assertIn("Type=X-GNOME-Metatheme", writer)
        self.assertIn("Name=FLASH Windows 10", writer)
        self.assertIn('xfconf_set xfwm4 /general/theme "$xfwm_theme"', self.source)

    def test_xfce_client_side_titlebar_buttons_use_windows_order_and_are_reversible(self):
        self.assertIn('/Gtk/DecorationLayout', self.source)
        targets_start = self.source.index("xfconf_targets() {")
        targets_end = self.source.index("\n}\n", targets_start)
        targets = self.source[targets_start:targets_end]
        self.assertIn("xsettings|/Gtk/DecorationLayout", targets)

    def test_status_reports_effective_windows10_gtk_and_xfwm_themes(self):
        for value in (
            "Active GTK theme:",
            "Active Xfwm4 theme:",
            "/Net/ThemeName",
            "/general/theme",
        ):
            self.assertIn(value, self.source)



    def test_private_repository_assets_use_authenticated_contents_api(self):
        for value in (
            "download_flash_repo_file() {",
            "https://api.github.com/repos/flashhez777/linux-tools/contents",
            "application/vnd.github.raw+json",
            "Authorization: Bearer",
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "gh auth token",
            "assets/flash_thunar_sound.c",
            "flash_explorer.py|FLASH_WINDOWS10_EXPLORER_V1",
            "flash-performance-tuner-install.sh",
        ):
            self.assertIn(value, self.source)

        self.assertIn('download_flash_repo_file "assets/flash_thunar_sound.c"', self.source)
        self.assertIn('download_flash_repo_file "apps/$filename"', self.source)
        self.assertIn('download_flash_repo_file "flash-performance-tuner-install.sh"', self.source)



if __name__ == "__main__":
    unittest.main()
