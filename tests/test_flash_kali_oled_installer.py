#!/usr/bin/env python3
"""Contract tests for the backwards-compatible Kali OLED installer entry point."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
ALIAS = ROOT / "install-flash-arch-kali-mint.sh"
INSTALLER = ROOT / "install-flash-oled-kali.sh"


class FlashKaliOledInstallerAliasTests(unittest.TestCase):
    def test_alias_parses_and_help_is_offline(self):
        syntax = subprocess.run(["bash", "-n", str(ALIAS)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        result = subprocess.run(["bash", str(ALIAS), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for token in ("Arch", "Kali", "Linux Mint", "OLED", "install-flash-oled-kali.sh"):
            self.assertIn(token.lower(), result.stdout.lower())

    def test_alias_downloads_and_validates_the_canonical_installer(self):
        source = ALIAS.read_text(encoding="utf-8")
        for token in (
            "FLASH_ARCH_KALI_MINT_OLED_COMPAT_V1",
            "install-flash-oled-kali.sh",
            "FLASH_LINUX_TOOLS_REF",
            "curl --fail",
            "FLASH_ARCH_KALI_MINT_OLED_INSTALLER_V1",
            "migrate_legacy_windows_profile() {",
            "bash -n",
            'bash "$tmp" "$@"',
        ):
            self.assertIn(token, source)
        self.assertNotIn("FLASH_OLED_DARK_MODE_KALI_V2", source)
        self.assertNotIn("write_windows10_light_oled_shell", source)

    def test_canonical_installer_and_profile_are_the_only_active_implementation(self):
        self.assertTrue(INSTALLER.is_file())
        installer = INSTALLER.read_text(encoding="utf-8")
        profile = (ROOT / "flash-oled-dark-mode-kali.sh").read_text(encoding="utf-8")
        self.assertIn("migrate_legacy_windows_profile", installer)
        self.assertIn("FLASH_ARCH_KALI_MINT_OLED_V1", profile)
        self.assertNotIn("FLASH_OLED_DARK_MODE_KALI_V2", profile)
        self.assertNotIn("apply_xfce_windows10_taskbar", profile)


if __name__ == "__main__":
    unittest.main(verbosity=2)
