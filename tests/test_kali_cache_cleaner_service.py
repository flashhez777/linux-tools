#!/usr/bin/env python3
"""Contract tests for the FLASH Kali cache-cleaner systemd automation."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLEANER = ROOT / "flash-kali-cache-cleaner.sh"
INSTALLER = ROOT / "flash-kali-cache-cleaner-service.sh"
SERVICE = ROOT / "systemd/user/flash-kali-cache-cleaner.service"
TIMER = ROOT / "systemd/user/flash-kali-cache-cleaner.timer"
README = ROOT / "README.md"


class KaliCacheCleanerServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cleaner = CLEANER.read_text(encoding="utf-8") if CLEANER.exists() else ""
        cls.installer = INSTALLER.read_text(encoding="utf-8") if INSTALLER.exists() else ""
        cls.service = SERVICE.read_text(encoding="utf-8") if SERVICE.exists() else ""
        cls.timer = TIMER.read_text(encoding="utf-8") if TIMER.exists() else ""

    def test_cleaner_supports_noninteractive_user_only_mode(self):
        self.assertIn("--user-only", self.cleaner)
        self.assertIn("USER_ONLY=1", self.cleaner)
        self.assertIn("if (( !USER_ONLY ))", self.cleaner)
        self.assertIn("--yes", self.cleaner)

    def test_installer_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(INSTALLER.is_file(), "systemd service installer is missing")
        result = subprocess.run(
            ["bash", "-n", str(INSTALLER)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_downloads_units_and_cleaner_over_https(self):
        self.assertIn(
            "https://raw.githubusercontent.com/flashhez777/linux-tools/main/",
            self.installer,
        )
        self.assertIn("--proto '=https'", self.installer)
        self.assertIn("bash -n", self.installer)
        self.assertIn("systemctl --user daemon-reload", self.installer)
        self.assertIn("systemctl --user enable --now flash-kali-cache-cleaner.timer", self.installer)

    def test_user_service_runs_only_allowlisted_user_cache_cleanup(self):
        self.assertIn("FLASH_CACHE_CLEANER_INTERNAL=1", self.service)
        self.assertIn("--user-only --yes", self.service)
        self.assertIn("NoNewPrivileges=yes", self.service)
        self.assertNotIn("sudo", self.service)
        self.assertNotIn("apt-get", self.service)

    def test_timer_is_weekly_persistent_and_jittered(self):
        self.assertIn("OnCalendar=Sun 04:15", self.timer)
        self.assertIn("Persistent=true", self.timer)
        self.assertIn("RandomizedDelaySec=30m", self.timer)
        self.assertIn("Unit=flash-kali-cache-cleaner.service", self.timer)

    def test_uninstaller_only_removes_managed_service_files(self):
        self.assertIn("--uninstall", self.installer)
        self.assertIn("flash-kali-cache-cleaner.timer", self.installer)
        self.assertIn("flash-kali-cache-cleaner.service", self.installer)
        self.assertIn("flash-kali-cache-cleaner.sh", self.installer)

    def test_readme_documents_service_installation_and_management(self):
        readme = README.read_text(encoding="utf-8") if README.exists() else ""
        self.assertIn(
            "curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash",
            readme,
        )
        self.assertIn("systemctl --user status flash-kali-cache-cleaner.timer", readme)
        self.assertIn("weekly", readme.lower())


if __name__ == "__main__":
    unittest.main()
