#!/usr/bin/env python3
"""Contract tests for the FLASH Kali cache cleaner."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-kali-cache-cleaner.sh"
README = ROOT / "README.md"


class KaliCacheCleanerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "Kali cache cleaner is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_bootstrap_uses_latest_https_repository_copy(self):
        self.assertIn(
            "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh",
            self.source,
        )
        self.assertIn("--proto '=https'", self.source)
        self.assertIn("bash -n", self.source)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_V1", self.source)

    def test_only_explicitly_allowlisted_user_cache_paths_are_removed(self):
        for cache_name in (
            "thumbnails",
            "fontconfig",
            "mesa_shader_cache",
            "mesa_shader_cache_db",
            "pip",
            "uv",
            "npm",
            "yarn",
            "go-build",
        ):
            self.assertIn(f'"$HOME/.cache/{cache_name}"', self.source)
        self.assertIn('find "$target" -mindepth 1 -maxdepth 1', self.source)

    def test_apt_cleanup_does_not_remove_packages_or_change_system_upgrades(self):
        self.assertIn("apt-get clean", self.source)
        self.assertIn("apt-get autoclean", self.source)
        for forbidden in (
            "apt-get autoremove",
            "apt-get purge",
            "apt-get remove",
            "apt-get full-upgrade",
            "apt-get dist-upgrade",
            "journalctl --vacuum",
        ):
            self.assertNotIn(forbidden, self.source)

    def test_personal_data_and_system_temp_are_not_cleanup_targets(self):
        for forbidden in (
            '"$HOME/.config"',
            '"$HOME/.local/share"',
            '"$HOME/Downloads"',
            '"$HOME/.mozilla"',
            '"$HOME/.config/google-chrome"',
            '"$HOME/.config/chromium"',
            'rm -rf /tmp',
            'rm -rf /var/tmp',
        ):
            self.assertNotIn(forbidden, self.source)

    def test_confirmation_and_dry_run_modes_exist(self):
        self.assertIn("--dry-run", self.source)
        self.assertIn("--yes", self.source)
        self.assertIn("read -r -p", self.source)
        self.assertIn("answer </dev/tty", self.source)
        self.assertNotIn("[[ -t 0 ]]", self.source)
        self.assertIn("DRY_RUN", self.source)

    def test_does_not_require_installing_extra_packages(self):
        self.assertNotIn("apt-get install", self.source)
        self.assertNotIn("apt install", self.source)

    def test_readme_documents_curl_install_and_safe_scope(self):
        readme = README.read_text(encoding="utf-8") if README.exists() else ""
        self.assertIn(
            "curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh | bash",
            readme,
        )
        self.assertIn("FLASH Kali Cache Cleaner", readme)


if __name__ == "__main__":
    unittest.main()
