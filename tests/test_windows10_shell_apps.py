#!/usr/bin/env python3
"""Contract tests for the FLASH Windows 10 native desktop applications."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "apps"
PROFILE = ROOT / "flash-oled-dark-mode-kali.sh"
INSTALLER = ROOT / "install-flash-windows10-xfce.sh"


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

    def test_file_explorer_supports_navigation_history_and_keyboard_shortcuts(self):
        source = self.read_app("flash_explorer.py")
        for value in (
            "self.history_back",
            "self.history_forward",
            "Alt_L",
            "Control_L",
            "Shift_L",
            "F2",
            "Delete",
            "Return",
            "Home",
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

    def test_winver_reports_real_linux_identity_and_windows_style_profile(self):
        source = self.read_app("flash_winver.py")
        for value in (
            "FLASH_WINDOWS10_WINVER_V1",
            "class WinverWindow",
            "/etc/os-release",
            "platform.release()",
            "platform.machine()",
            "Kali Linux",
            "FLASH Windows 10",
            "Windows 10-style session",
        ):
            self.assertIn(value, source)
        self.assertNotIn("Microsoft Windows 10 is installed", source)

    def test_profile_installs_owned_shell_apps_and_uses_them_as_defaults(self):
        for value in (
            "install_windows10_shell_apps",
            "flash_explorer.py",
            "flash_task_manager.py",
            "flash_winver.py",
            "flash-explorer",
            "flash-task-manager",
            "winver",
            "Name=File Explorer",
            "Name=Task Manager",
            "Name=About Windows",
            "xdg-mime default flash-windows10-file-manager.desktop inode/directory",
            "commands/custom/<Primary><Shift>Escape",
        ):
            self.assertIn(value, self.profile)

    def test_shell_apps_are_backed_up_and_restored(self):
        for value in (
            ".local/lib/flash-windows10/apps",
            ".local/bin/flash-explorer",
            ".local/bin/flash-task-manager",
            ".local/bin/winver",
            ".local/share/applications/flash-windows10-file-manager.desktop",
            ".local/share/applications/flash-windows10-task-manager.desktop",
            ".local/share/applications/flash-windows10-winver.desktop",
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
            "inactive_text_color=#6B7280",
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

    def test_package_installer_adds_gtk_python_psutil_and_xdg_runtime(self):
        for package in ("python3-gi", "gir1.2-gtk-3.0", "python3-psutil", "xdg-utils"):
            self.assertIn(package, self.installer)

    def test_launchers_do_not_fall_back_to_stock_file_or_task_managers(self):
        start = self.profile.index("write_windows10_xfce_launchers() {")
        end = self.profile.index("\n}\n", start)
        launcher = self.profile[start:end]
        self.assertNotIn("command -v thunar", launcher)
        self.assertNotIn("command -v xfce4-taskmanager", launcher)
        self.assertNotIn("command -v gnome-system-monitor", launcher)
        self.assertIn("flash-explorer", launcher)
        self.assertIn("flash-task-manager", launcher)

    def test_custom_xfwm_theme_preserves_panel_inventory(self):
        start = self.profile.index("apply_xfce_windows10_taskbar() {")
        end = self.profile.index("\n}\n", start)
        panel = self.profile[start:end]
        self.assertIn("Preserving the existing Xfce panel", panel)
        self.assertNotIn("xfconf_array_set xfce4-panel", panel)
        self.assertNotIn("xfce4-panel --restart", panel)


if __name__ == "__main__":
    unittest.main()
