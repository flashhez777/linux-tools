#!/usr/bin/env python3
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "flash-root-terminal.py"
INSTALLER = ROOT / "install-flash-root-terminal-kali.sh"


class RootTerminalTests(unittest.TestCase):
    def test_cli_has_stable_identity_and_actions(self):
        source = CLI.read_text(encoding="utf-8")
        self.assertIn('INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"', source)
        self.assertIn('sub.add_parser("install"', source)
        self.assertIn('sub.add_parser("status"', source)
        self.assertIn('sub.add_parser("uninstall"', source)

    def test_installer_is_user_scoped_and_uses_verified_https_source(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertTrue(source.startswith("#!/usr/bin/env bash\\n"))
        self.assertIn("FLASH_ROOT_TERMINAL_INSTALLER_V1", source)
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-root-terminal-kali.sh", source)
        self.assertIn("--proto '=https'", source)
        self.assertIn("--tlsv1.2", source)
        self.assertIn("Run this installer as your normal desktop user", source)
        self.assertNotIn("visudo", source)
        self.assertNotIn("NOPASSWD", source)

    def test_xfce_config_uses_sudo_login_shell_without_disabling_sudo_auth(self):
        source = CLI.read_text(encoding="utf-8")
        self.assertIn('"RunCustomCommand": "TRUE"', source)
        self.assertIn('f"{shlex.quote(_sudo_path())} -i"', source)
        self.assertNotIn("NOPASSWD", source)

    def test_install_status_uninstall_round_trip_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            fake_bin = home / "fake-bin"
            fake_bin.mkdir()
            for name in ("sudo", "xfce4-terminal"):
                command = fake_bin / name
                command.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
                command.chmod(0o755)
            config = home / ".config/xfce4/terminal/terminalrc"
            config.parent.mkdir(parents=True)
            original = "MiscBell=FALSE\\nRunCustomCommand=FALSE\\nCustomCommand=/bin/bash\\n"
            config.write_text(original, encoding="utf-8")
            config.chmod(0o640)

            env = os.environ.copy()
            env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                        "XDG_STATE_HOME": str(home / ".local/state"),
                        "PATH": f"{fake_bin}:{env['PATH']}"})

            def run(action):
                return subprocess.run([sys.executable, str(CLI), action], env=env,
                                      text=True, capture_output=True, check=False)

            installed = run("install")
            self.assertEqual(installed.returncode, 0, installed.stderr)
            active = config.read_text(encoding="utf-8")
            self.assertIn("MiscBell=FALSE", active)
            self.assertIn("RunCustomCommand=TRUE", active)
            self.assertIn("CustomCommand=" + str(fake_bin / "sudo") + " -i", active)
            self.assertEqual(config.stat().st_mode & 0o777, 0o640)

            state_file = home / ".local/state/flash-root-terminal/state.json"
            original_state = state_file.read_text(encoding="utf-8")
            repeated = run("install")
            self.assertEqual(repeated.returncode, 0, repeated.stderr)
            self.assertEqual(state_file.read_text(encoding="utf-8"), original_state)

            status = run("status")
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertIn("Root terminal profile: active", status.stdout)

            config.write_text(active + "MiscKeepWindowOpen=TRUE\\n", encoding="utf-8")
            removed = run("uninstall")
            self.assertEqual(removed.returncode, 0, removed.stderr)
            restored = config.read_text(encoding="utf-8")
            self.assertIn("MiscBell=FALSE", restored)
            self.assertIn("RunCustomCommand=FALSE", restored)
            self.assertIn("CustomCommand=/bin/bash", restored)
            self.assertIn("MiscKeepWindowOpen=TRUE", restored)
            self.assertEqual(config.stat().st_mode & 0o777, 0o640)

    def test_uninstall_refuses_to_overwrite_a_user_edit_to_managed_setting(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            fake_bin = home / "fake-bin"
            fake_bin.mkdir()
            for name in ("sudo", "xfce4-terminal"):
                command = fake_bin / name
                command.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
                command.chmod(0o755)
            config = home / ".config/xfce4/terminal/terminalrc"
            config.parent.mkdir(parents=True)
            config.write_text("MiscBell=FALSE\\n", encoding="utf-8")
            env = os.environ.copy()
            env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"),
                        "XDG_STATE_HOME": str(home / ".local/state"),
                        "PATH": f"{fake_bin}:{env['PATH']}"})
            subprocess.run([sys.executable, str(CLI), "install"], env=env,
                           text=True, capture_output=True, check=True)
            config.write_text(config.read_text(encoding="utf-8").replace("RunCustomCommand=TRUE", "RunCustomCommand=FALSE"), encoding="utf-8")
            result = subprocess.run([sys.executable, str(CLI), "uninstall"], env=env,
                                    text=True, capture_output=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("was edited after installation", result.stderr)
            self.assertTrue((home / ".local/state/flash-root-terminal/state.json").exists())

    def test_shell_installer_parses(self):
        result = subprocess.run(["bash", "-n", str(INSTALLER)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
