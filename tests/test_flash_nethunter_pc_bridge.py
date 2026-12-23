#!/usr/bin/env python3
"""Contract tests for the FLASH NetHunter PC USB bridge."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PC_SCRIPT = ROOT / "flash-nethunter-pc-bridge.sh"
PHONE_SCRIPT = ROOT / "flash-nethunter-phone-ssh.sh"
DOCS = ROOT / "NETHUNTER-PC-BRIDGE.md"


class NetHunterPCBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pc = PC_SCRIPT.read_text(encoding="utf-8") if PC_SCRIPT.exists() else ""
        cls.phone = PHONE_SCRIPT.read_text(encoding="utf-8") if PHONE_SCRIPT.exists() else ""
        cls.docs = DOCS.read_text(encoding="utf-8") if DOCS.exists() else ""

    def test_both_scripts_exist_and_parse(self):
        for script in (PC_SCRIPT, PHONE_SCRIPT):
            self.assertTrue(script.is_file(), f"Missing {script.name}")
            result = subprocess.run(
                ["bash", "-n", str(script)], capture_output=True, text=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_phone_uses_ed25519_authorized_keys_without_password_auth(self):
        self.assertIn('KEY_TYPE" == "ssh-ed25519"', self.phone)
        self.assertIn('"$SSH_DIR/authorized_keys"', self.phone)
        self.assertIn("PubkeyAuthentication yes", self.phone)
        self.assertIn("AuthenticationMethods publickey", self.phone)
        self.assertIn("PasswordAuthentication no", self.phone)
        self.assertIn("KbdInteractiveAuthentication no", self.phone)
        self.assertNotIn("PasswordAuthentication yes", self.phone)

    def test_phone_sshd_is_loopback_only(self):
        self.assertIn("ListenAddress 127.0.0.1", self.phone)
        self.assertIn("AllowTcpForwarding no", self.phone)
        self.assertIn("PermitRootLogin no", self.phone)

    def test_pc_generates_and_installs_its_key_over_adb(self):
        self.assertIn("ssh-keygen -q -t ed25519", self.pc)
        self.assertIn("adb push", self.pc)
        self.assertIn("flash-nethunter-bridge.pub", self.pc)
        self.assertIn("adb forward", self.pc)

    def test_pc_disables_password_fallback_and_starts_nethunter(self):
        self.assertIn('PreferredAuthentications=publickey', self.pc)
        self.assertIn('PasswordAuthentication=no', self.pc)
        self.assertIn('"nh -r"', self.pc)

    def test_documented_bootstrap_uses_https_curl(self):
        self.assertIn(
            "curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-pc-bridge.sh | bash",
            self.docs,
        )


if __name__ == "__main__":
    unittest.main()
