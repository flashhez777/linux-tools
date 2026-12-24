#!/usr/bin/env python3
import importlib.util
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-startup-manager.py"
SPEC = importlib.util.spec_from_file_location("flash_startup_manager", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class StartupClassificationTests(unittest.TestCase):
    def test_known_interactive_apps_are_deferred_not_uninstalled(self):
        result = MODULE.classify_desktop_entry(
            "discord.desktop",
            "[Desktop Entry]\nName=Discord\nExec=/usr/bin/discord --start-minimized\nType=Application\n",
        )
        self.assertEqual(result["category"], "optional")
        self.assertTrue(result["eligible_for_disable"])
        self.assertIn("manual", result["reason"].lower())

    def test_core_desktop_components_are_protected(self):
        for filename, command in (
            ("nm-applet.desktop", "nm-applet"),
            ("polkit-gnome-authentication-agent-1.desktop", "polkit-gnome-authentication-agent-1"),
            ("xfce4-power-manager.desktop", "xfce4-power-manager"),
            ("ibus-daemon.desktop", "ibus-daemon"),
        ):
            with self.subTest(filename=filename):
                result = MODULE.classify_desktop_entry(
                    filename,
                    f"[Desktop Entry]\nName={filename}\nExec={command}\nType=Application\n",
                )
                self.assertEqual(result["category"], "protected")
                self.assertFalse(result["eligible_for_disable"])

    def test_cloud_sync_is_review_only_and_not_bulk_disabled(self):
        result = MODULE.classify_desktop_entry(
            "nextcloud.desktop",
            "[Desktop Entry]\nName=Nextcloud\nExec=nextcloud --background\nType=Application\n",
        )
        self.assertEqual(result["category"], "review")
        self.assertFalse(result["eligible_for_disable"])

    def test_unknown_startup_entry_is_review_only(self):
        result = MODULE.classify_desktop_entry(
            "custom-agent.desktop",
            "[Desktop Entry]\nName=Custom Agent\nExec=/opt/custom/agent\nType=Application\n",
        )
        self.assertEqual(result["category"], "review")
        self.assertFalse(result["eligible_for_disable"])

    def test_explicit_target_home_ignores_callers_xdg_config_home(self):
        with tempfile.TemporaryDirectory() as temporary:
            target_home = Path(temporary) / "target-home"
            foreign_xdg = Path(temporary) / "foreign-xdg"
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(foreign_xdg)}):
                result = MODULE._user_config_home(target_home)
            self.assertEqual(result, target_home / ".config")
            self.assertNotEqual(result, foreign_xdg)

    def test_optional_system_service_allowlist_excludes_critical_services(self):
        self.assertTrue(MODULE.is_optional_service("cups.service"))
        self.assertTrue(MODULE.is_optional_service("bluetooth.service"))
        for unit in ("NetworkManager.service", "dbus.service", "display-manager.service",
                     "systemd-logind.service", "ssh.service", "pipewire.service"):
            with self.subTest(unit=unit):
                self.assertFalse(MODULE.is_optional_service(unit))


class StartupReversibilityTests(unittest.TestCase):
    def test_system_autostart_is_masked_by_user_override_and_restored(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home"
            system = root / "etc" / "xdg" / "autostart"
            system.mkdir(parents=True)
            (system / "discord.desktop").write_text(
                "[Desktop Entry]\nName=Discord\nExec=discord\nType=Application\n",
                encoding="utf-8",
            )
            state = home / ".local/state/flash-startup-manager/state.json"
            entries = MODULE.discover_desktop_entries(home, [system])
            result = MODULE.apply_autostart_changes(home, entries, "gaming", state)
            override = home / ".config/autostart/discord.desktop"
            self.assertEqual(result["disabled"], 1)
            self.assertIn("Hidden=true", override.read_text(encoding="utf-8"))
            self.assertIn("X-FLASH-Startup-Manager=true", override.read_text(encoding="utf-8"))
            restored = MODULE.restore_autostart_changes(home, state)
            self.assertEqual(restored["restored"], 1)
            self.assertFalse(override.exists())

    def test_existing_user_autostart_entry_is_restored_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "home"
            user_dir = home / ".config/autostart"
            user_dir.mkdir(parents=True)
            original = "[Desktop Entry]\nName=Steam\nExec=steam -silent\nType=Application\n"
            target = user_dir / "steam.desktop"
            target.write_text(original, encoding="utf-8")
            state = home / ".local/state/flash-startup-manager/state.json"
            entries = MODULE.discover_desktop_entries(home, [])
            result = MODULE.apply_autostart_changes(home, entries, "gaming", state)
            self.assertEqual(result["disabled"], 1)
            self.assertNotEqual(target.read_text(encoding="utf-8"), original)
            restored = MODULE.restore_autostart_changes(home, state)
            self.assertEqual(restored["restored"], 1)
            self.assertEqual(target.read_text(encoding="utf-8"), original)

    def test_unknown_and_protected_entries_are_never_in_bulk_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "home"
            auto = home / ".config/autostart"
            auto.mkdir(parents=True)
            (auto / "nm-applet.desktop").write_text(
                "[Desktop Entry]\nName=Network Manager\nExec=nm-applet\nType=Application\n",
                encoding="utf-8",
            )
            (auto / "custom.desktop").write_text(
                "[Desktop Entry]\nName=Custom\nExec=/opt/custom\nType=Application\n",
                encoding="utf-8",
            )
            entries = MODULE.discover_desktop_entries(home, [])
            plan = MODULE.plan_autostart_changes(entries, "gaming")
            self.assertEqual(plan["disable"], [])

    def test_restore_does_not_overwrite_user_changes_made_after_flash(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "home"
            auto = home / ".config/autostart"
            auto.mkdir(parents=True)
            target = auto / "discord.desktop"
            target.write_text(
                "[Desktop Entry]\nName=Discord\nExec=discord\nType=Application\n",
                encoding="utf-8",
            )
            state = home / ".local/state/flash-startup-manager/state.json"
            entries = MODULE.discover_desktop_entries(home, [])
            MODULE.apply_autostart_changes(home, entries, "gaming", state)
            target.write_text("[Desktop Entry]\nName=My changed entry\nHidden=false\n", encoding="utf-8")
            restored = MODULE.restore_autostart_changes(home, state)
            self.assertEqual(restored["conflicts"], 1)
            self.assertIn("My changed entry", target.read_text(encoding="utf-8"))

    def test_already_hidden_entries_are_not_snapshotted_or_modified(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "home"
            auto = home / ".config/autostart"
            auto.mkdir(parents=True)
            target = auto / "discord.desktop"
            original = "[Desktop Entry]\nName=Discord\nExec=discord\nHidden=true\n"
            target.write_text(original, encoding="utf-8")
            state = home / ".local/state/flash-startup-manager/state.json"
            entries = MODULE.discover_desktop_entries(home, [])
            result = MODULE.apply_autostart_changes(home, entries, "gaming", state)
            self.assertEqual(result["disabled"], 0)
            self.assertEqual(target.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
