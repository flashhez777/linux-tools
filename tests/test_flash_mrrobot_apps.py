from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "flash_mrrobot_apps.py"
INSTALLER = ROOT / "install-flash-mrrobot-app-suite.sh"

spec = importlib.util.spec_from_file_location("flash_mrrobot_apps", PROGRAM)
assert spec and spec.loader
apps = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = apps
spec.loader.exec_module(apps)


class MrRobotAppsTests(unittest.TestCase):
    def test_installer_syntax_and_help_are_valid(self):
        syntax = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        result = subprocess.run(["bash", str(INSTALLER), "help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for item in ("install", "status", "uninstall", "never runs apt upgrade", "Mr. Robot"):
            self.assertIn(item.lower(), result.stdout.lower())

    def test_catalog_has_unique_ids_and_valid_groups(self):
        ids = [row["id"] for row in apps.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        for row in apps.CATALOG:
            self.assertIn(row["group"], apps.GROUPS)
            self.assertTrue(row["package"])
            self.assertTrue(row["command"])
            self.assertIn(row["mode"], {"gui", "help", "interactive"})

    def test_cli_apps_launch_help_only_not_target_operations(self):
        for row in apps.CATALOG:
            if row["mode"] == "help":
                if row["id"] != "dirb":
                    self.assertTrue(row["args"], row["id"])
                self.assertFalse(any(token in row["args"] for token in ("127.0.0.1", "--target", "-u")), row["id"])

    def test_menu_writer_creates_scoped_xdg_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            app_dir = home / ".local/share/applications"
            bin_dir = home / ".local/bin"
            script = bin_dir / "flash-mrrobot-apps"
            script.parent.mkdir(parents=True)
            script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            script.chmod(0o755)
            installed = apps.write_menu(home, script, available_ids={"nmap", "wireshark"})
            self.assertEqual(installed, 2)
            self.assertTrue((app_dir / "flash-mrrobot-nmap.desktop").is_file())
            self.assertTrue((app_dir / "flash-mrrobot-wireshark.desktop").is_file())
            self.assertTrue((home / ".config/menus/applications-merged/mr-robot.menu").is_file())
            self.assertTrue((home / ".local/share/desktop-directories/MrRobot.directory").is_file())
            content = (app_dir / "flash-mrrobot-nmap.desktop").read_text(encoding="utf-8")
            self.assertIn("MrRobot;", content)
            self.assertIn("launch nmap", content)

    def test_native_terminal_syntax_is_preferred_over_generic_alternative(self):
        def which(name):
            return {
                "x-terminal-emulator": "/usr/bin/xfce4-terminal",
                "xfce4-terminal": "/usr/bin/xfce4-terminal",
            }.get(name)

        with patch.object(apps.shutil, "which", side_effect=which):
            command = apps._terminal_command(["/usr/bin/nmap", "--help"], "Nmap")
        self.assertEqual(command[0], "/usr/bin/xfce4-terminal")
        self.assertIn("--command", command)

    def test_uninstall_removes_only_suite_owned_menu_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            app_dir = home / ".local/share/applications"
            app_dir.mkdir(parents=True)
            (app_dir / "flash-mrrobot-nmap.desktop").write_text("owned", encoding="utf-8")
            (app_dir / "my-custom-app.desktop").write_text("keep", encoding="utf-8")
            menu_dir = home / ".config/menus/applications-merged"
            menu_dir.mkdir(parents=True)
            (menu_dir / "mr-robot.menu").write_text("owned", encoding="utf-8")
            removed = apps.remove_menu(home)
            self.assertEqual(removed, 1)
            self.assertFalse((app_dir / "flash-mrrobot-nmap.desktop").exists())
            self.assertTrue((app_dir / "my-custom-app.desktop").exists())
            self.assertFalse((menu_dir / "mr-robot.menu").exists())

    def test_unknown_app_ids_are_rejected(self):
        with self.assertRaises(SystemExit):
            apps.get_app("does-not-exist")

    def test_catalog_package_list_is_deduplicated_and_group_filtered(self):
        packages = apps.packages_for_groups({"recon"})
        self.assertIn("nmap", packages)
        self.assertIn("dnsrecon", packages)
        self.assertNotIn("wireshark", packages)
        self.assertEqual(len(packages), len(set(packages)))


if __name__ == "__main__":
    unittest.main()
