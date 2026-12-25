#!/usr/bin/env python3
"""Contract tests for the FLASH Windows 10 native desktop applications."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "apps"
PROFILE = ROOT / "flash-windows10-light-oled-legacy.sh"
INSTALLER = ROOT / "install-flash-windows10-xfce-legacy.sh"


class Windows10ShellAppsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = PROFILE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")

    def read_app(self, name):
        path = APPS / name
        self.assertTrue(path.is_file(), f"missing shell application: {path}")
        source = path.read_text(encoding="utf-8")
        ast.parse(source, filename=str(path))
        return source

    def test_file_explorer_is_a_standalone_gtk_file_manager(self):
        source = self.read_app("flash_explorer.py")
        for value in (
            "FLASH_WINDOWS10_EXPLORER_V1",
            "class FileExplorerWindow",
            "Gtk.Window",
            "Quick access",
            "This PC",
            "Gtk.TreeView",
            "Gio.AppInfo.launch_default_for_uri",
            "def navigate(",
            "def refresh_directory(",
            "def open_selected(",
            "def copy_selected(",
            "def cut_selected(",
            "def paste_clipboard(",
            "def rename_selected(",
            "def trash_selected(",
            "def create_folder(",
            "def show_properties(",
            "def show_context_menu(",
        ):
            self.assertIn(value, source)

    def test_file_explorer_supports_history_multiselect_and_keyboard_shortcuts(self):
        source = self.read_app("flash_explorer.py")
        for value in (
            "self.history_back",
            "self.history_forward",
            "Gtk.SelectionMode.MULTIPLE",
            "Gdk.ModifierType.CONTROL_MASK",
            "Gdk.ModifierType.MOD1_MASK",
            "Gdk.ModifierType.SHIFT_MASK",
            "F2",
            "F5",
            "BackSpace",
            "Return",
            "Home",
            "Delete",
            "Downloads",
            "Pictures",
            "Music",
            "Videos",
        ):
            self.assertIn(value, source)

    def test_task_manager_uses_real_process_and_system_metrics(self):
        source = self.read_app("flash_task_manager.py")
        for value in (
            "FLASH_WINDOWS10_TASK_MANAGER_V1",
            "class TaskManagerWindow",
            "import psutil",
            "psutil.process_iter",
            "psutil.cpu_percent",
            "psutil.virtual_memory",
            "psutil.swap_memory",
            "GLib.timeout_add_seconds",
            "def refresh_processes(",
            "def end_selected_task(",
            "Gtk.Notebook",
            "Processes",
            "Performance",
            "Startup",
            "Users",
            "Details",
            "Services",
        ):
            self.assertIn(value, source)

    def test_task_manager_uses_confirmed_user_scoped_process_termination(self):
        source = self.read_app("flash_task_manager.py")
        self.assertIn("Gtk.MessageDialog", source)
        self.assertIn("process.terminate()", source)
        self.assertIn("psutil.AccessDenied", source)
        self.assertNotIn("os.system(", source)
        self.assertNotIn("sudo ", source)

    def test_winver_reports_real_linux_identity_and_profile_without_faking_windows(self):
        source = self.read_app("flash_winver.py")
        for value in (
            "FLASH_WINDOWS10_WINVER_V1",
            "class WinverWindow",
            "/etc/os-release",
            "platform.release()",
            "platform.machine()",
            "Operating system",
            "Distribution",
            "Version",
            "FLASH Windows 10 Light desktop profile",
            "Windows 10-inspired Linux desktop profile",
        ):
            self.assertIn(value, source)
        self.assertNotIn("Microsoft Windows 10 is installed", source)

    def test_dwm_control_panel_manages_native_xfwm4_without_competing_compositor(self):
        source = self.read_app("flash_dwm_windows10_legacy.py")
        for value in (
            "FLASH_WINDOWS10_DWM_CONTROL_V1",
            "class DesktopWindowManagerWindow",
            "xfconf-query",
            "use_compositing",
            "show_frame_shadow",
            "show_dock_shadow",
            "show_popup_shadow",
            "snap_to_windows",
            "tile_on_move",
            "Xfwm4",
            "Apply Windows 10 preset",
        ):
            self.assertIn(value, source)
        self.assertNotIn("picom --daemon", source)
        self.assertNotIn("compton --daemon", source)

    def test_media_player_uses_gstreamer_playbin_and_embedded_video_sink(self):
        source = self.read_app("flash_media_player.py")
        for value in (
            "FLASH_WINDOWS10_MEDIA_PLAYER_V1",
            'gi.require_version("Gst", "1.0")',
            'Gst.ElementFactory.make("playbin"',
            'Gst.ElementFactory.make("gtksink"',
            'Gst.ElementFactory.make("autovideosink"',
            'self.pipeline.set_property("video-sink", sink)',
            "Gst.State.PLAYING",
            "Gst.State.PAUSED",
            "Gst.State.NULL",
            "seek_simple",
            "def next_track(",
            "def previous_track(",
            "def open_dialog(",
            "self.playlist",
            "self.volume",
        ):
            self.assertIn(value, source)

    def test_media_player_has_playlist_transport_seek_and_playback_error_handling(self):
        source = self.read_app("flash_media_player.py")
        for value in (
            "Gtk.ListStore",
            "media-skip-backward",
            "media-playback-start",
            "media-skip-forward",
            "media-playback-stop",
            "Gst.MessageType.ERROR",
            "Gst.MessageType.EOS",
            "Gst.Format.TIME",
            "Gst.SeekFlags.FLUSH",
            "def _update_position(",
            "def _seek_finished(",
            "def _volume_changed(",
            "def _shutdown(",
        ):
            self.assertIn(value, source)

    def test_photo_viewer_supports_folder_browsing_zoom_rotation_slideshow_and_fullscreen(self):
        source = self.read_app("flash_photo_viewer.py")
        for value in (
            "FLASH_WINDOWS10_PHOTO_VIEWER_V1",
            "class PhotoViewerWindow",
            "GdkPixbuf.Pixbuf.new_from_file",
            "apply_embedded_orientation",
            "def open_path(",
            "def previous_image(",
            "def next_image(",
            "def adjust_zoom(",
            "def fit_image(",
            "def rotate(",
            "def toggle_slideshow(",
            "GLib.timeout_add_seconds(3",
            "def toggle_fullscreen(",
            "def show_properties(",
        ):
            self.assertIn(value, source)

    def test_explorer_context_menu_matches_windows_10_file_and_background_actions(self):
        source = self.read_app("flash_explorer.py")
        for value in (
            "windows10-context-menu",
            "def show_context_menu(",
            "def _build_open_with_submenu(",
            "def _build_sort_submenu(",
            "def _build_new_submenu(",
            "def _open_context_selection(",
            '"Open"',
            '"Open in new window"',
            '"Ascending"',
            '"Open with"',
            '"Windows Media Player"',
            '"Photos"',
            '"Default application"',
            '"Cut"',
            '"Copy"',
            '"Paste"',
            '"Rename"',
            '"Move to Recycle Bin"',
            '"Properties"',
            '"Refresh"',
            '"New"',
            '"Folder"',
            '"Sort by"',
            '"Date modified"',
            '"Open in Terminal"',
        ):
            self.assertIn(value, source)

    def test_explorer_context_menu_handles_row_and_empty_space_right_clicks(self):
        source = self.read_app("flash_explorer.py")
        for value in (
            "def _tree_button_press(",
            "get_path_at_pos",
            "tree.get_selection().unselect_all()",
            "tree.get_selection().select_path(clicked_path)",
            "background=True",
            "menu.popup_at_pointer(event)",
            "Gtk.get_current_event_time()",
            'key in ("Menu", "Context_Menu")',
        ):
            self.assertIn(value, source)

    def test_explorer_context_menu_opens_selected_media_in_the_matching_flash_app(self):
        source = self.read_app("flash_explorer.py")
        self.assertIn('self._open_with_application(\n            "flash-photo-viewer"', source)
        self.assertIn('self._open_with_application(\n            "flash-media-player"', source)
        self.assertIn("extensions: set[str] | None = None", source)
        self.assertIn("Path(path).suffix.lower() in extensions", source)
        self.assertIn("subprocess.Popen(", source)
        self.assertIn("start_new_session=True", source)

    def test_explorer_context_menu_applies_real_timestamp_sort_and_multi_select_properties_rules(self):
        source = self.read_app("flash_explorer.py")
        self.assertIn('"modified_timestamp": info.st_mtime', source)
        self.assertIn('"modified": lambda item: item["modified_timestamp"]', source)
        self.assertIn('self._menu_item(menu, "Open", self._open_context_selection)', source)
        self.assertIn('self._menu_item(menu, "Properties", self.show_properties, len(paths) == 1)', source)
        self.assertIn('def _open_terminal_here(self, path: str | None = None)', source)
        self.assertIn('lambda selected_path=selected: self._open_terminal_here(selected_path)', source)
        self.assertIn('"Default application", self._open_context_selection', source)

    def test_explorer_context_menu_sorts_folders_before_files(self):
        source = self.read_app("flash_explorer.py")
        self.assertIn('sort_functions = {', source)
        self.assertIn('"modified": lambda item: item["modified_timestamp"]', source)
        self.assertIn('"type": lambda item: item["type"].casefold()', source)
        self.assertIn('"modified_timestamp": info.st_mtime', source)
        self.assertIn('"size": lambda item: item["size_bytes"]', source)
        self.assertIn('"modified": lambda item: item["modified_timestamp"]', source)
        self.assertIn("for item in directories + files:", source)

    def test_shell_apps_install_atomically_as_user_apps_and_register_defaults(self):
        for value in (
            "install_windows10_shell_apps",
            "WINDOWS10_APPS_BASE_URL",
            "flash_explorer.py",
            "flash_task_manager.py",
            "flash_winver.py",
            "flash_dwm_windows10_legacy.py",
            "flash_media_player.py",
            "flash_photo_viewer.py",
            "flash_windows10_settings.py",
            "flash_windows10_run.py",
            "flash_windows10_snipping_tool.py",
            "flash_windows10_shortcuts.py",
            "flash-explorer",
            "flash-task-manager",
            "winver",
            "flash-dwm",
            "flash-media-player",
            "flash-photo-viewer",
            "flash-settings",
            "flash-run",
            "flash-snipping-tool",
            "flash-windows10-experience",
            "python3 -m py_compile",
            "xdg-mime default flash-windows10-file-manager.desktop inode/directory",
            "flash-windows10-media-player.desktop",
            "flash-windows10-photo-viewer.desktop",
            "commands/custom/<Primary><Shift>Escape",
        ):
            self.assertIn(value, self.profile)

    def test_new_shell_app_manifest_markers_are_exact_bash_array_values(self):
        app_block_start = self.profile.index("local -a app_files=(")
        app_block_end = self.profile.index("\n  )", app_block_start)
        app_block = self.profile[app_block_start:app_block_end]
        for entry in (
            '"flash_photo_viewer.py|FLASH_WINDOWS10_PHOTO_VIEWER_V1"',
            '"flash_windows10_settings.py|FLASH_WINDOWS10_SETTINGS_CENTER_V1"',
            '"flash_windows10_run.py|FLASH_WINDOWS10_RUN_DIALOG_V1"',
            '"flash_windows10_snipping_tool.py|FLASH_WINDOWS10_SNIPPING_TOOL_V1"',
        ):
            self.assertIn(entry, app_block)
            self.assertNotIn(entry + ",", app_block)

    def test_thunar_sound_source_url_uses_an_actual_commit_not_the_blob_sha(self):
        self.assertIn(
            'THUNAR_SOUND_MODULE_SOURCE_COMMIT="ed22f92485ea55af08741a69ec7336c1b38a4572"',
            self.profile,
        )
        self.assertIn(
            'https://raw.githubusercontent.com/flashhez777/linux-tools/${THUNAR_SOUND_MODULE_SOURCE_COMMIT}/assets/flash_thunar_sound.c',
            self.profile,
        )
        self.assertNotIn(
            'THUNAR_SOUND_MODULE_SOURCE_COMMIT="a9b66294e352e89a3ba04ee5146e3f4a48d26f81"',
            self.profile,
        )

    def test_shell_app_installer_expands_download_array_and_uses_a_temporary_directory(self):
        for value in (
            'mktemp -d "${TMPDIR:-/tmp}/flash-windows10-apps.XXXXXX"',
            'for entry in "${app_files[@]}"; do',
            'filename="${entry%%|*}"',
            'marker="${entry#*|}"',
            'FLASH_WINDOWS10_UPDATE_APPS:-0',
            'if [[ "${FLASH_WINDOWS10_UPDATE_APPS:-0}" != "1" ]] &&',
            '[[ -L "$target" ]] ||',
            '{ [[ -e "$target" ]] && ! grep -Fq "$marker" "$target" 2>/dev/null; }; then',
            '[[ -f "$target" ]] && grep -Fq "$marker" "$target" 2>/dev/null; then',
            'mv -f -- "$staged" "$target"',
        ):
            self.assertIn(value, self.profile)
        self.assertNotIn('\\${app_files[@]}', self.profile)

    def test_shell_apps_install_only_from_flash_owned_sources(self):
        for marker in (
            "FLASH_WINDOWS10_EXPLORER_V1",
            "FLASH_WINDOWS10_TASK_MANAGER_V1",
            "FLASH_WINDOWS10_WINVER_V1",
            "FLASH_WINDOWS10_DWM_CONTROL_V1",
            "FLASH_WINDOWS10_MEDIA_PLAYER_V1",
            "FLASH_WINDOWS10_PHOTO_VIEWER_V1",
            "FLASH_WINDOWS10_SETTINGS_CENTER_V1",
            "FLASH_WINDOWS10_RUN_DIALOG_V1",
            "FLASH_WINDOWS10_SNIPPING_TOOL_V1",
            "FLASH_WINDOWS10_SHORTCUT_MANAGER_V1",
        ):
            self.assertIn(marker, self.profile)
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/apps", self.profile)
        self.assertIn("python3 -m py_compile", self.profile)
        self.assertIn("Refusing to replace an unowned shell application", self.profile)

    def test_shell_apps_have_expected_desktop_names_and_mime_defaults(self):
        for value in (
            '"File Explorer"',
            '"Task Manager"',
            '"About Windows"',
            '"Desktop Window Manager"',
            '"Windows Media Player"',
            '"Photos"',
            '"Settings"',
            '"Run"',
            '"Snipping Tool"',
            "inode/directory;",
            "video/mp4;",
            "image/jpeg;",
        ):
            self.assertIn(value, self.profile)

    def test_shell_apps_are_backed_up_and_restored(self):
        for value in (
            ".local/lib/flash-windows10/apps",
            ".local/bin/flash-explorer",
            ".local/bin/flash-task-manager",
            ".local/bin/winver",
            ".local/bin/flash-dwm",
            ".local/bin/flash-media-player",
            ".local/bin/flash-photo-viewer",
            ".local/bin/flash-settings",
            ".local/bin/flash-run",
            ".local/bin/flash-snipping-tool",
            ".local/bin/flash-windows10-experience",
            ".local/share/applications/flash-windows10-file-manager.desktop",
            ".local/share/applications/flash-windows10-task-manager.desktop",
            ".local/share/applications/flash-windows10-winver.desktop",
            ".local/share/applications/flash-windows10-dwm.desktop",
            ".local/share/applications/flash-windows10-media-player.desktop",
            ".local/share/applications/flash-windows10-photo-viewer.desktop",
            ".local/share/applications/flash-windows10-settings.desktop",
            ".local/share/applications/flash-windows10-run.desktop",
            ".local/share/applications/flash-windows10-snipping-tool.desktop",
            ".config/mimeapps.list",
        ):
            self.assertIn(value, self.profile)

    def test_custom_xfwm_theme_and_compositor_are_configured(self):
        for value in (
            "write_windows10_xfwm_theme",
            "FLASH-Windows10",
            "/general/theme",
            "/general/use_compositing",
            "/general/show_frame_shadow",
            "active_text_color=#1F1F1F",
            "inactive_text_color=#626B75",
            "close-prelight.svg",
            "maximize-active.svg",
            "title-1-active.svg",
            "top-left-active.svg",
        ):
            self.assertIn(value, self.profile)

    def test_window_manager_remains_native_xfwm_and_does_not_start_a_competing_compositor(self):
        self.assertIn("xfwm4", self.profile)
        self.assertIn("Xfwm4", self.profile)
        self.assertNotIn("picom --daemon", self.profile)
        self.assertNotIn("compton --daemon", self.profile)

    def test_package_installer_adds_gtk_python_psutil_gstreamer_and_xdg_runtime(self):
        for package in (
            "python3", "python3-gi", "gir1.2-gtk-3.0", "python3-psutil", "xdg-utils",
            "python3-gst-1.0", "gir1.2-gstreamer-1.0",
            "gir1.2-gst-plugins-base-1.0", "gstreamer1.0-tools",
            "gstreamer1.0-plugins-base", "gstreamer1.0-plugins-good",
            "gstreamer1.0-plugins-bad", "gstreamer1.0-plugins-ugly",
            "gstreamer1.0-libav", "gstreamer1.0-gtk3",
            "xfce4-screenshooter", "xfce4-clipman", "tint2", "wmctrl",
        ):
            self.assertIn(package, self.installer)

    def test_launchers_do_not_fall_back_to_stock_file_or_task_managers(self):
        start = self.profile.index("write_windows10_xfce_launchers() {")
        end = self.profile.index("\n}\n", start)
        launcher = self.profile[start:end]
        self.assertNotIn("command -v thunar", launcher)
        self.assertNotIn("command -v xfce4-taskmanager", launcher)
        self.assertNotIn("command -v gnome-system-monitor", launcher)
        self.assertIn("flash-explorer", self.profile)
        self.assertIn("flash-task-manager", self.profile)
        self.assertIn("install_windows10_shell_apps", launcher)

    def test_start_menu_is_a_native_windows10_application_launcher(self):
        source = self.read_app("flash_windows10_start.py")
        for value in (
            "FLASH_WINDOWS10_START_MENU_V1",
            "class StartMenuWindow",
            "Gio.AppInfo.get_all()",
            "Gtk.SearchEntry",
            "All apps",
            "Pinned",
            "def refresh_apps(",
            "def launch_app(",
            "def filter_apps(",
            "xfce4-session-logout",
            "#0078D7",
            "Segoe UI",
        ):
            self.assertIn(value, source)
        self.assertNotIn("os.system(", source)
        self.assertNotIn("shell=True", source)

    def test_tint2_start_button_uses_the_flash_start_menu_not_whisker(self):
        self.assertIn("Exec=flash-start-menu", self.profile)
        self.assertIn("flash-windows10-start.desktop", self.profile)
        self.assertNotIn("Exec=xfce4-popup-whiskermenu", self.profile)

    def test_task_view_is_a_real_window_switcher_using_wmctrl(self):
        source = self.read_app("flash_windows10_task_view.py")
        for value in (
            "FLASH_WINDOWS10_TASK_VIEW_V1",
            "class TaskViewWindow",
            "wmctrl",
            "-lx",
            "-ia",
            "Gtk.FlowBox",
            "def refresh_windows(",
            "def activate_window(",
            "def _window_title(",
        ):
            self.assertIn(value, source)
        self.assertNotIn("os.system(", source)
        self.assertNotIn("shell=True", source)

    def test_tint2_replaces_xfce_panel_with_windows10_taskbar(self):
        for value in (
            "tint2",
            "wmctrl",
            "panel_items = LTSC",
            "panel_position = bottom center horizontal",
            "panel_size = 100% 40",
            "launcher_item_app = ",
            "taskbar_mode",
            "systray_icon_size",
            "time1_format = %H:%M",
            "FLASH_WINDOWS10_TINT2_V1",
            "write_windows10_tint2_taskbar()",
            "xfce4-panel --quit",
            "tint2 -c",
            "flash-windows10-taskbar.desktop",
            "flash-windows10-start.desktop",
            "flash-windows10-search.desktop",
            "flash-windows10-task-view.desktop",
            "Exec=flash-start-menu",
            "Exec=flash-start-menu --search",
            "flash-task-view",
            "flash-start-menu",
            "stop_windows10_tint2_taskbar",
        ):
            self.assertIn(value, self.profile)

    def test_tint2_taskbar_files_are_backed_up_and_installer_requires_runtime(self):
        for value in (
            ".config/tint2/flash-windows10.tint2rc",
            ".config/autostart/flash-windows10-taskbar.desktop",
            ".local/bin/flash-windows10-taskbar",
            ".local/bin/flash-task-view",
            ".local/bin/flash-start-menu",
            ".local/share/applications/flash-windows10-start.desktop",
            ".local/share/applications/flash-windows10-search.desktop",
            ".local/share/applications/flash-windows10-task-view.desktop",
            ".local/share/applications/flash-windows10-browser.desktop",
            ".local/share/applications/flash-windows10-terminal-pinned.desktop",
        ):
            self.assertIn(value, self.profile)
        for package in ("tint2", "wmctrl"):
            self.assertIn(package, self.installer)
        self.assertIn("tint2", self.profile)
        self.assertIn("kill -TERM", self.profile)
        self.assertIn("valid_owned_pid", self.profile)
        self.assertIn("xfce4-panel --quit", self.profile)

    def test_custom_xfwm_theme_preserves_panel_plugins_while_applying_taskbar(self):
        start = self.profile.index("apply_xfce_windows10_taskbar() {")
        end = self.profile.index("\n}\n", start)
        panel = self.profile[start:end]
        self.assertIn("write_windows10_tint2_taskbar", panel)
        self.assertNotIn("xfconf_set xfce4-panel", panel)
        self.assertNotIn("xfconf_array_set xfce4-panel", panel)
        self.assertNotIn("plugin-ids", panel)
        self.assertNotIn("xfce4-panel --restart", panel)


if __name__ == "__main__":
    unittest.main()
