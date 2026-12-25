#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 Light OLED native desktop shell."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-oled-dark-mode-kali.sh"
README = ROOT / "README.md"


class Windows10DesktopShellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_installer_parses_and_describes_the_full_shell_profile(self):
        syntax = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(
            ["bash", str(SCRIPT), "help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for value in ("existing panel", "Task Manager",
                      "File Explorer", "window manager", "restore"):
            self.assertIn(value.lower(), help_result.stdout.lower())

    def test_existing_xfce_panel_is_preserved_without_reconfiguration(self):
        start = self.source.index("apply_xfce_windows10_taskbar() {")
        end = self.source.index("\n}\n", start)
        panel_function = self.source[start:end]
        for operation in (
            "xfconf_set xfce4-panel",
            "xfconf_array_set xfce4-panel",
            "restart_xfce_panel",
            "write_windows10_xfce_launchers",
        ):
            self.assertNotIn(operation, panel_function)
        self.assertIn("Preserving the existing Xfce panel", panel_function)
        self.assertIn("return 0", panel_function)

    def test_explorer_and_task_manager_have_native_launchers_and_keyboard_shortcut(self):
        for value in (
            ".local/share/applications/flash-windows10-file-manager.desktop",
            ".local/share/applications/flash-windows10-task-manager.desktop",
            "Name=File Explorer",
            "Name=Task Manager",
            "xfce4-taskmanager",
            "commands/custom/<Primary><Shift>Escape",
            "flash-windows10-file-manager.desktop",
            "flash-windows10-task-manager.desktop",
        ):
            self.assertIn(value, self.source)

    def test_panel_arrays_and_shortcuts_are_snapshotted_and_restored(self):
        for value in (
            "xfconf_array_targets",
            "save_xfconf_array_backup",
            "restore_xfconf_arrays",
            "xfconf-array-manifest",
            "ARRAY_PRESENT",
            "ARRAY_ABSENT",
            "xfce4-panel|/panels",
            "xfce4-panel|/panels/panel-1/plugin-ids",
            "restart_xfce_panel",
        ):
            self.assertIn(value, self.source)

    def test_xfwm_is_light_and_uses_windows_titlebar_interactions(self):
        for value in (
            'candidates=("FLASH-Windows10-Light-OLED" "Adwaita" "Greybird"',
            "/general/title_alignment",
            "/general/button_layout",
            "/general/use_compositing",
            "/general/double_click_action",
            "/general/raise_on_click",
            "/general/snap_to_windows",
            "/general/tile_on_move",
            "#EEEEEE",
            "#1F1F1F",
        ):
            self.assertIn(value, self.source)

    def test_thunar_uses_explorer_navigation_and_name_sorted_details(self):
        for value in (
            "ThunarDetailsView",
            "ThunarLocationButtons",
            "ThunarShortcutsPane",
            "/last-sort-column",
            "THUNAR_COLUMN_NAME",
            "/last-sort-order",
            "GTK_SORT_ASCENDING",
            "THUNAR_ZOOM_LEVEL_100_PERCENT",
        ):
            self.assertIn(value, self.source)

    def test_documentation_describes_preserved_panel_and_native_app_limits(self):
        for value in (
            "existing panel",
            "panel layout",
            "plugin IDs",
            "item order",
            "unrelated plugin settings",
            "existing Start-menu plugin",
            "menu-specific appearance settings",
            "Task Manager",
            "File Explorer",
            "dimensions",
            "actual Linux window managers",
            "rollback",
        ):
            self.assertIn(value.lower(), self.readme.lower())


    def test_windows10_experience_apps_and_windows_key_shortcuts_are_integrated(self):
        for value in (
            "flash-windows10-experience",
            "flash-settings",
            "flash-run",
            "flash-snipping-tool",
            "flash-windows10-clipman.desktop",
            "FLASH_WINDOWS10_CLIPMAN_AUTOSTART_V1",
            "/commands/custom/<Super>e",
            "/commands/custom/<Super>r",
            "/commands/custom/<Super>i",
            "/commands/custom/<Super><Shift>s",
            "/commands/custom/<Super>v",
            "/commands/custom/<Super>l",
            "/xfwm4/custom/<Super>Left",
            "/xfwm4/custom/<Super>Right",
            "/xfwm4/custom/<Super>Up",
            "/xfwm4/custom/<Super>Tab",
            "/xfwm4/custom/<Super>d",
            "flash-windows10-experience restore",
            "shortcut_recovery_pending",
        ):
            self.assertIn(value, self.source)

    def test_shortcut_manager_restore_is_conflict_aware(self):
        source = (ROOT / "apps" / "flash_windows10_shortcuts.py").read_text(encoding="utf-8")
        for value in (
            "before",
            "applied",
            "client.reset(channel, prop)",
            "current != applied",
            "user conflicts preserved",
            "FLASH_WINDOWS10_SHORTCUT_MANAGER_V1",
        ):
            self.assertIn(value, source)
        self.assertIn("only when the current value still matches", source.lower() if "only when the current value still matches" in source.lower() else source.lower())


if __name__ == "__main__":
    unittest.main()
