#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 Light OLED native desktop shell."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-windows10-light-oled-legacy.sh"
README = ROOT / "docs" / "FLASH-WINDOWS10-LEGACY.md"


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
        for value in ("Xfce panel", "Task Manager",
                      "File Explorer", "window manager", "restore"):
            self.assertIn(value.lower(), help_result.stdout.lower())

    def test_tint2_replaces_the_visible_xfce_panel_without_mutating_its_config(self):
        start = self.source.index("apply_xfce_windows10_taskbar() {")
        end = self.source.index("\n}\n", start)
        panel_function = self.source[start:end]
        self.assertIn("write_windows10_tint2_taskbar", panel_function)
        for forbidden in (
            "xfconf_set xfce4-panel",
            "xfconf_array_set xfce4-panel",
            "plugin-ids",
            "/position",
            "/length",
            "/size",
            "/autohide-behavior",
            "xfce4-panel --add",
        ):
            self.assertNotIn(forbidden, panel_function)
        tint2_start = self.source.index("write_windows10_tint2_taskbar() {")
        wrapper_start = self.source.index('cat > "$wrapper_tmp" <<\'FLASH_TASKBAR_WRAPPER\'', tint2_start)
        tint2_config_builder = self.source[tint2_start:wrapper_start]
        for value in (
            'panel_position = bottom center horizontal',
            'panel_size = 100% 40',
            'panel_items = LTSC',
            'launcher_item_app = ~/.local/share/applications/flash-windows10-start.desktop',
            'Exec=flash-start-menu',
        ):
            self.assertIn(value, tint2_config_builder)
        wrapper_end = self.source.index("\nFLASH_TASKBAR_WRAPPER", wrapper_start)
        wrapper = self.source[wrapper_start:wrapper_end]
        self.assertIn('nohup tint2 -c "$config"', wrapper)
        self.assertIn("xfce4-panel --quit", wrapper)
        self.assertIn("stop_windows10_tint2_taskbar", self.source)
        self.assertIn("save_xfconf_backup", self.source)
        self.assertIn("stop_windows10_tint2_taskbar", self.source)

    def test_all_detected_panel_geometry_and_plugin_arrays_are_snapshotted(self):
        targets_start = self.source.index("xfconf_targets() {")
        targets_end = self.source.index("\n}\n", targets_start)
        targets = self.source[targets_start:targets_end]
        arrays_start = self.source.index("xfconf_array_targets() {")
        arrays_end = self.source.index("\n}\n", arrays_start)
        arrays = self.source[arrays_start:arrays_end]
        self.assertIn("/panels/panel-", targets)
        self.assertIn("xfce_panel_ids", targets)
        self.assertIn("/plugin-ids", arrays)
        self.assertIn("xfconf-query -c xfce4-panel -l", arrays)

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

    def test_documentation_describes_the_reversible_windows10_shell_takeover(self):
        for value in (
            "windows 10 taskbar",
            "bottom",
            "full-width",
            "dedicated tint2 taskbar",
            "original xfce panel settings",
            "panel process is stopped",
            "this pc",
            "recycle bin",
            "task manager",
            "file explorer",
            "actual linux window managers",
            "rollback",
        ):
            self.assertIn(value.lower(), self.readme.lower())


    def test_windows10_experience_apps_and_windows_key_shortcuts_are_integrated(self):
        for value in (
            "flash-windows10-experience",
            "flash-settings",
            "flash-run",
            "flash-snipping-tool",
            'flash-windows10-experience" apply',
            'flash-windows10-experience" restore',
            'flash-windows10-experience" status',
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
        self.assertIn("if current != applied:", source)


if __name__ == "__main__":
    unittest.main()
