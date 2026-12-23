#!/usr/bin/env python3
"""Contract tests for the SSH-free, Termux-free NetHunter ADB bridge."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-nethunter-adb-direct.sh"


class NetHunterDirectADBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "Direct ADB bridge is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_connects_with_adb_shell_and_nethunter_launcher(self):
        self.assertIn("adb shell -tt su -c", self.source)
        self.assertIn("bootkali_login", self.source)
        self.assertIn("adb devices -l", self.source)

    def test_does_not_start_ssh_or_termux_services(self):
        for forbidden in ("sshd", "ssh-keygen", "sshpass", "termux-setup-storage", "pkg install"):
            self.assertNotIn(forbidden, self.source)

    def test_checks_root_and_explains_rootless_limitation(self):
        self.assertIn("adb shell su -c 'id -u'", self.source)
        self.assertIn("Rootless NetHunter is not supported", self.source)
        self.assertIn("rooted NetHunter Lite/Full", self.source)

    def test_bootstrap_uses_https_and_installs_cli(self):
        self.assertIn("--proto '=https'", self.source)
        self.assertIn('install -m 0755 "$tmp" "$INSTALL_PATH"', self.source)
        self.assertIn("nethunter-adb", self.source)


if __name__ == "__main__":
    unittest.main()
