#!/usr/bin/env python3
"""Regression tests for the FLASH Windows 10 experience add-ons."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import py_compile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "apps"


def load_app(filename: str):
    path = APP_DIR / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeXfconf:
    def __init__(self, values=None):
        self.values = dict(values or {})

    def get(self, channel, prop):
        return self.values.get((channel, prop))

    def set(self, channel, prop, value):
        self.values[(channel, prop)] = value

    def reset(self, channel, prop):
        self.values.pop((channel, prop), None)


class Windows10ExperienceTests(unittest.TestCase):
    def test_all_new_apps_have_markers_and_compile(self):
        expected = {
            "flash_windows10_settings.py": "FLASH_WINDOWS10_SETTINGS_CENTER_V1",
            "flash_windows10_run.py": "FLASH_WINDOWS10_RUN_DIALOG_V1",
            "flash_windows10_snipping_tool.py": "FLASH_WINDOWS10_SNIPPING_TOOL_V1",
            "flash_windows10_shortcuts.py": "FLASH_WINDOWS10_SHORTCUT_MANAGER_V1",
            "flash_windows10_task_view.py": "FLASH_WINDOWS10_TASK_VIEW_V1",
            "flash_windows10_start.py": "FLASH_WINDOWS10_START_MENU_V1",
        }
        for filename, marker in expected.items():
            path = APP_DIR / filename
            self.assertTrue(path.is_file(), filename)
            source = path.read_text(encoding="utf-8")
            self.assertIn(marker, source)
            py_compile.compile(str(path), doraise=True)

    def test_run_dialog_tokenizes_without_shell_evaluation(self):
        run_dialog = load_app("flash_windows10_run.py")
        self.assertEqual(
            run_dialog.parse_command_line("xterm --title 'FLASH test window'"),
            ["xterm", "--title", "FLASH test window"],
        )
        tokens = run_dialog.parse_command_line("printf safe; touch /tmp/should-not-run")
        self.assertEqual(tokens, ["printf", "safe;", "touch", "/tmp/should-not-run"])
        with self.assertRaises(ValueError):
            run_dialog.parse_command_line("   ")

    def test_run_dialog_rejects_unclosed_quotes(self):
        run_dialog = load_app("flash_windows10_run.py")
        with self.assertRaises(ValueError):
            run_dialog.parse_command_line("xdg-open 'unterminated")

    def test_snipping_tool_builds_supported_xfce_capture_commands(self):
        snipping = load_app("flash_windows10_snipping_tool.py")
        self.assertEqual(
            snipping.build_capture_command(
                "xfce4-screenshooter", "region", delay=3, clipboard=True
            ),
            [
                "xfce4-screenshooter",
                "--region",
                "--delay",
                "3",
                "--clipboard",
            ],
        )
        self.assertEqual(
            snipping.build_capture_command(
                "xfce4-screenshooter", "window", delay=0, clipboard=False
            ),
            ["xfce4-screenshooter", "--window"],
        )
        self.assertEqual(
            snipping.build_capture_command(
                "xfce4-screenshooter", "screen", delay=0, clipboard=False
            ),
            ["xfce4-screenshooter", "--fullscreen"],
        )
        self.assertEqual(
            snipping.build_capture_command(
                "/usr/bin/gnome-screenshot", "screen", delay=2, clipboard=True
            ),
            ["/usr/bin/gnome-screenshot", "--delay", "2", "--clipboard"],
        )

    def test_snipping_tool_validates_mode_and_delay(self):
        snipping = load_app("flash_windows10_snipping_tool.py")
        with self.assertRaises(ValueError):
            snipping.build_capture_command("xfce4-screenshooter", "desktop", 0, False)
        with self.assertRaises(ValueError):
            snipping.build_capture_command("xfce4-screenshooter", "region", -1, False)
        with self.assertRaises(ValueError):
            snipping.build_capture_command("xfce4-screenshooter", "region", 100, False)

    def test_settings_center_exposes_windows_settings_categories_and_native_tools(self):
        settings = load_app("flash_windows10_settings.py")
        categories = {entry["id"] for entry in settings.CATEGORIES}
        self.assertTrue(
            {
                "system", "devices", "network", "personalization", "apps",
                "accounts", "time-language", "gaming", "accessibility",
                "privacy-security", "update-security", "about",
            }.issubset(categories)
        )
        commands = {
            action["command"]
            for category in settings.CATEGORIES
            for action in category["actions"]
        }
        self.assertIn("xfce4-display-settings", commands)
        self.assertIn("xfce4-appearance-settings", commands)
        self.assertIn("xfce4-session-settings", commands)

    def test_shortcut_manager_applies_windows_keymap_and_records_originals(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        client = FakeXfconf()
        with tempfile.TemporaryDirectory(prefix="flash-win10-shortcuts-") as temp:
            state_file = Path(temp) / "shortcuts.json"
            result = shortcuts.apply_shortcuts(client, state_file)
            self.assertGreaterEqual(result["applied"], 7)
            self.assertEqual(
                client.get("xfce4-keyboard-shortcuts", "/commands/custom/<Super>e"),
                str(Path.home() / ".local/bin/flash-explorer"),
            )
            self.assertEqual(
                client.get("xfce4-keyboard-shortcuts", "/xfwm4/custom/<Super>Left"),
                "tile_left_key",
            )
            self.assertTrue(state_file.is_file())

    def test_shortcut_manager_adds_search_and_clipboard_bindings_when_available(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        root = Path("/tmp/flash-shortcut-test-home")
        available = {
            "xfce4-appfinder": "/usr/bin/xfce4-appfinder",
            "xfce4-clipman-history": "/usr/bin/xfce4-clipman-history",
        }
        specs = shortcuts.binding_specs(home=root, which=lambda name: available.get(name))
        self.assertIn(
            (
                "xfce4-keyboard-shortcuts",
                "/commands/custom/<Super>s",
                available["xfce4-appfinder"],
                "Search",
            ),
            specs,
        )
        self.assertIn(
            (
                "xfce4-keyboard-shortcuts",
                "/commands/custom/<Super>v",
                available["xfce4-clipman-history"],
                "Clipboard history",
            ),
            specs,
        )

    def test_shortcut_manager_binds_windows_keys_to_start_and_task_view(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        root = Path("/tmp/flash-start-shortcut-home")
        specs = shortcuts.binding_specs(home=root, which=lambda _name: None)
        self.assertIn(
            (
                "xfce4-keyboard-shortcuts",
                "/commands/custom/<Super_L>",
                str(root / ".local/bin/flash-start-menu"),
                "Start menu",
            ),
            specs,
        )
        self.assertIn(
            (
                "xfce4-keyboard-shortcuts",
                "/commands/custom/<Super>Tab",
                str(root / ".local/bin/flash-task-view"),
                "Task View",
            ),
            specs,
        )

    def test_shortcut_manager_preserves_conflicting_user_binding(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        property_path = "/commands/custom/<Super>e"
        client = FakeXfconf({("xfce4-keyboard-shortcuts", property_path): "thunar"})
        with tempfile.TemporaryDirectory(prefix="flash-win10-shortcut-conflict-") as temp:
            state_file = Path(temp) / "shortcuts.json"
            result = shortcuts.apply_shortcuts(client, state_file)
            self.assertEqual(client.get("xfce4-keyboard-shortcuts", property_path), "thunar")
            self.assertGreaterEqual(result["conflicts"], 1)

    def test_shortcut_restore_only_reverts_values_still_owned_by_flash(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        property_path = "/commands/custom/<Super>e"
        client = FakeXfconf()
        with tempfile.TemporaryDirectory(prefix="flash-win10-shortcut-restore-") as temp:
            state_file = Path(temp) / "shortcuts.json"
            shortcuts.apply_shortcuts(client, state_file)
            applied = client.get("xfce4-keyboard-shortcuts", property_path)
            self.assertIsNotNone(applied)
            client.set("xfce4-keyboard-shortcuts", property_path, "user-changed-command")
            result = shortcuts.restore_shortcuts(client, state_file)
            self.assertEqual(
                client.get("xfce4-keyboard-shortcuts", property_path),
                "user-changed-command",
            )
            self.assertGreaterEqual(result["conflicts"], 1)
            self.assertTrue(state_file.exists())

    def test_shortcut_restore_removes_only_new_flash_properties(self):
        shortcuts = load_app("flash_windows10_shortcuts.py")
        client = FakeXfconf()
        with tempfile.TemporaryDirectory(prefix="flash-win10-shortcut-reset-") as temp:
            state_file = Path(temp) / "shortcuts.json"
            shortcuts.apply_shortcuts(client, state_file)
            prop = "/commands/custom/<Super>r"
            self.assertIsNotNone(client.get("xfce4-keyboard-shortcuts", prop))
            result = shortcuts.restore_shortcuts(client, state_file)
            self.assertEqual(client.get("xfce4-keyboard-shortcuts", prop), None)
            self.assertEqual(result["conflicts"], 0)
            self.assertFalse(state_file.exists())


if __name__ == "__main__":
    unittest.main()
