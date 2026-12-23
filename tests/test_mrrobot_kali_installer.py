#!/usr/bin/env python3
"""Contract tests for the FLASH Mr. Robot Kali desktop installer."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-mrrobot-kali.sh"


class MrRobotKaliInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")

    def test_bash_syntax(self):
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_requires_existing_kali_and_normal_user(self):
        self.assertIn('is_kali || fail "This installer is for an existing Kali Linux system."', self.source)
        self.assertIn('[[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, without sudo."', self.source)

    def test_does_not_run_full_upgrade_or_remove_desktop_packages(self):
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("apt-get remove", self.source)
        self.assertNotIn("apt-get purge", self.source)

    def test_preserves_existing_theme_and_icon_directories(self):
        self.assertIn("preserving the existing theme directory", self.source)
        self.assertIn("already exists; preserving it.", self.source)

    def test_restore_point_and_restore_action_exist(self):
        self.assertIn(".baseline-captured", self.source)
        self.assertIn("dconf load /org/mate/", self.source)
        self.assertIn("restore) restore_mode ;;", self.source)

    def test_wallpaper_argument_can_be_used_without_explicit_install_word(self):
        self.assertIn('ACTION="install"', self.source)
        self.assertIn('if [[ $# -gt 0 && "$1" != --* ]]; then', self.source)
        self.assertIn("--wallpaper", self.source)


if __name__ == "__main__":
    unittest.main()
