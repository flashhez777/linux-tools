#!/usr/bin/env python3
"""Regression tests for FLASH Steam Input integration and shortcuts.vdf handling."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import flash_gfn_steam_input as steam


class SteamBinaryVdfTests(unittest.TestCase):
    def test_round_trip_binary_vdf_nested_values_and_unsigned_app_id(self):
        value = {
            "shortcuts": {
                "0": {
                    "AppName": "Existing Game",
                    "Exe": '"/usr/bin/game"',
                    "appid": 0xF1234567,
                    "AllowDesktopConfig": 1,
                    "future_shortcut_field": "preserve me",
                    "tags": {"0": "Action", "1": "Local"},
                }
            }
        }
        encoded = steam.encode_binary_vdf(value)
        self.assertEqual(steam.decode_binary_vdf(encoded), value)

    def test_rejects_truncated_or_unsupported_binary_vdf_without_resetting_it(self):
        with self.assertRaisesRegex(ValueError, "truncated|unsupported|root"):
            steam.decode_binary_vdf(b"\\x00shortcuts\\x00\\x01")

    def test_non_steam_app_id_is_stable_and_uses_steam_high_bit(self):
        first = steam.compute_shortcut_app_id('"/usr/local/bin/flash-geforce-now-kali"', "FLASH GeForce NOW (Steam Input)")
        second = steam.compute_shortcut_app_id('"/usr/local/bin/flash-geforce-now-kali"', "FLASH GeForce NOW (Steam Input)")
        self.assertEqual(first, second)
        self.assertTrue(first & 0x80000000)


class SteamInputShortcutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.root = self.home / ".local/share/Steam"
        self.user_a = self.root / "userdata/12345/config"
        self.user_b = self.root / "userdata/67890/config"
        self.user_a.mkdir(parents=True)
        self.user_b.mkdir(parents=True)
        self.launcher = self.home / ".local/bin/flash-geforce-now-kali"
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text("#!/bin/sh\\nexec /usr/bin/python3 /tmp/flash-geforcenow-kali.py --steam-browser\\n", encoding="utf-8")
        self.launcher.chmod(0o755)
        self.roots = [self.root]

    def tearDown(self):
        self.temp.cleanup()

    def install(self):
        return steam.install_steam_input_shortcut(
            self.launcher,
            home=self.home,
            steam_roots=self.roots,
            steam_running=False,
        )

    def shortcuts(self, config_dir):
        path = config_dir / "shortcuts.vdf"
        return steam.decode_binary_vdf(path.read_bytes()).get("shortcuts", {})

    def test_install_adds_nonsteam_browser_shortcut_for_every_steam_user(self):
        result = self.install()
        for config_dir in (self.user_a, self.user_b):
            entries = self.shortcuts(config_dir)
            self.assertEqual(len(entries), 1)
            entry = next(iter(entries.values()))
            self.assertEqual(entry["AppName"], steam.SHORTCUT_NAME)
            self.assertEqual(entry["Exe"], f'"{self.launcher}"')
            self.assertEqual(entry["LaunchOptions"], "--steam-browser")
            self.assertEqual(entry["AllowDesktopConfig"], 1)
            self.assertEqual(entry["AllowOverlay"], 1)
            self.assertIn(steam.SHORTCUT_TAG, entry["tags"].values())
        self.assertIn("2 Steam user", result)

    def test_install_is_idempotent_and_does_not_duplicate_shortcuts(self):
        self.install()
        before = (self.user_a / "shortcuts.vdf").read_bytes()
        result = self.install()
        after = (self.user_a / "shortcuts.vdf").read_bytes()
        self.assertEqual(before, after)
        self.assertIn("already", result.lower())
        self.assertEqual(len(self.shortcuts(self.user_a)), 1)

    def test_install_preserves_existing_shortcuts_and_unknown_entry_fields(self):
        existing = {
            "shortcuts": {
                "0": {
                    "AppName": "Existing Game",
                    "Exe": '"/usr/bin/existing"',
                    "StartDir": '"/usr/bin"',
                    "appid": 1234,
                    "tags": {"0": "Existing"},
                    "RootExtension": "preserve",
                },
            }
        }
        (self.user_a / "shortcuts.vdf").write_bytes(steam.encode_binary_vdf(existing))
        self.install()
        decoded = steam.decode_binary_vdf((self.user_a / "shortcuts.vdf").read_bytes())
        self.assertEqual(decoded["shortcuts"]["0"]["RootExtension"], "preserve")
        entries = list(decoded["shortcuts"].values())
        self.assertEqual(len(entries), 2)
        self.assertTrue(any(x.get("AppName") == "Existing Game" for x in entries))
        self.assertTrue(any(x.get("AppName") == steam.SHORTCUT_NAME for x in entries))

    def test_remove_deletes_only_flash_shortcut_and_preserves_other_shortcuts(self):
        existing = {
            "shortcuts": {
                "0": {
                    "AppName": "Existing Game",
                    "Exe": '"/usr/bin/existing"',
                    "appid": 1234,
                    "tags": {"0": "Existing"},
                }
            }
        }
        (self.user_a / "shortcuts.vdf").write_bytes(steam.encode_binary_vdf(existing))
        self.install()
        result = steam.remove_steam_input_shortcut(
            home=self.home, steam_roots=self.roots, steam_running=False
        )
        self.assertIn("removed", result.lower())
        entries = list(self.shortcuts(self.user_a).values())
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["AppName"], "Existing Game")

    def test_install_refuses_to_edit_shortcuts_while_steam_is_running(self):
        with self.assertRaisesRegex(RuntimeError, "close Steam"):
            steam.install_steam_input_shortcut(
                self.launcher, home=self.home, steam_roots=self.roots, steam_running=True
            )
        self.assertFalse((self.user_a / "shortcuts.vdf").exists())

    def test_remove_refuses_to_edit_shortcuts_while_steam_is_running(self):
        self.install()
        with self.assertRaisesRegex(RuntimeError, "close Steam"):
            steam.remove_steam_input_shortcut(
                home=self.home, steam_roots=self.roots, steam_running=True
            )

    def test_status_reports_installed_shortcut_and_launch_uri(self):
        self.install()
        status = steam.steam_input_shortcut_status(home=self.home, steam_roots=self.roots)
        self.assertIn("installed", status.lower())
        appid = steam.find_managed_shortcut(self.shortcuts(self.user_a))["appid"] & 0xFFFFFFFF
        self.assertEqual(steam.build_steam_launch_uri(appid), f"steam://rungameid/{appid}")

    def test_missing_steam_install_is_a_clear_error(self):
        with self.assertRaisesRegex(RuntimeError, "Steam installation"):
            steam.install_steam_input_shortcut(self.launcher, home=self.home, steam_roots=[])


if __name__ == "__main__":
    unittest.main()
