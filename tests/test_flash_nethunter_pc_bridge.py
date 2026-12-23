#!/usr/bin/env python3
"""Contract tests for the FLASH NetHunter bridge entry points."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PC_SCRIPT = ROOT / "flash-nethunter-pc-bridge.sh"
DIRECT_SCRIPT = ROOT / "flash-nethunter-adb-direct.sh"
LEGACY_SCRIPT = ROOT / "flash-nethunter-rootless-ssh-legacy.sh"
PHONE_SCRIPT = ROOT / "flash-nethunter-phone-ssh.sh"


class NetHunterPCBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc = PC_SCRIPT.read_text(encoding="utf-8") if PC_SCRIPT.exists() else ""
        cls.direct = DIRECT_SCRIPT.read_text(encoding="utf-8") if DIRECT_SCRIPT.exists() else ""
        cls.legacy = LEGACY_SCRIPT.read_text(encoding="utf-8") if LEGACY_SCRIPT.exists() else ""
        cls.phone = PHONE_SCRIPT.read_text(encoding="utf-8") if PHONE_SCRIPT.exists() else ""

    def test_current_entrypoint_and_direct_script_exist_and_parse(self):
        for script in (PC_SCRIPT, DIRECT_SCRIPT):
            self.assertTrue(script.is_file(), f"Missing {script.name}")
            result = subprocess.run(
                ["bash", "-n", str(script)], capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_old_entrypoint_redirects_to_direct_adb_method(self):
        self.assertIn("flash-nethunter-adb-direct.sh", self.pc)
        self.assertNotIn("ssh-keygen", self.pc)
        self.assertNotIn("sshd", self.pc)

    def test_direct_method_uses_adb_su_and_bootkali_login(self):
        self.assertIn("adb shell -tt su -c", self.direct)
        self.assertIn("bootkali_login", self.direct)
        self.assertIn("Rootless NetHunter is not supported", self.direct)

    def test_legacy_rootless_ssh_bridge_is_separately_named(self):
        self.assertTrue(LEGACY_SCRIPT.is_file())
        self.assertIn("flash-nethunter-rootless-ssh-legacy.sh", self.legacy)
        self.assertIn("ssh-keygen", self.legacy)
        self.assertIn("PasswordAuthentication=no", self.legacy)

    def test_legacy_phone_helper_remains_available(self):
        self.assertTrue(PHONE_SCRIPT.is_file())
        self.assertIn("ListenAddress 127.0.0.1", self.phone)
        self.assertIn("PasswordAuthentication no", self.phone)


if __name__ == "__main__":
    unittest.main()
