#!/usr/bin/env python3
"""Compatibility-bootstrap contract tests for the unified Python cache cleaner."""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-kali-cache-cleaner.sh"
CLI = ROOT / "flash_kali_cache_cleaner_cli.py"
CORE = ROOT / "flash_kali_cache_cleaner_core.py"
GUI = ROOT / "flash-kali-cache-cleaner-ui.py"
GUI_INSTALLER = ROOT / "flash-kali-cache-cleaner-ui.sh"
README = ROOT / "README.md"


class KaliCacheCleanerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wrapper = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""
        cls.cli = CLI.read_text(encoding="utf-8") if CLI.exists() else ""
        cls.core = CORE.read_text(encoding="utf-8") if CORE.exists() else ""
        cls.gui_exists = GUI.exists()
        cls.gui_installer_exists = GUI_INSTALLER.exists()

    def test_legacy_entrypoint_is_only_a_python_bootstrap(self):
        self.assertTrue(SCRIPT.is_file(), "Kali cache-cleaner compatibility entry point is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("flash_kali_cache_cleaner_cli.py", self.wrapper)
        self.assertIn("flash_kali_cache_cleaner_core.py", self.wrapper)
        self.assertIn("python3 -m py_compile", self.wrapper)
        self.assertIn("--proto '=https'", self.wrapper)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_CLI_V1", self.wrapper)
        self.assertIn("exec python3", self.wrapper)
        self.assertNotIn("apt-get clean", self.wrapper)
        self.assertNotIn("find \"$target\" -mindepth", self.wrapper)

    def test_cleaner_is_service_only_and_gui_sources_are_removed(self):
        self.assertTrue(CLI.is_file(), "Unified Python CLI is missing")
        self.assertTrue(CORE.is_file(), "Shared cache core is missing")
        self.assertFalse(self.gui_exists, "Desktop GUI source must be removed")
        self.assertFalse(self.gui_installer_exists, "Desktop GUI installer must be removed")
        self.assertIn("import flash_kali_cache_cleaner_core as core", self.cli)
        compile_result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(CLI), str(CORE)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(compile_result.returncode, 0, compile_result.stderr)

    def test_python_cli_owns_confirmation_dry_run_and_apt_policy(self):
        for required in ("--dry-run", "--yes", "--user-only", "--no-apt", "--report"):
            self.assertIn(required, self.cli)
        self.assertIn("apt-get clean and apt-get autoclean", self.core)
        for forbidden in (
            "apt-get autoremove",
            "apt-get purge",
            "apt-get remove",
            "apt-get full-upgrade",
            "apt-get dist-upgrade",
            "journalctl --vacuum",
        ):
            self.assertNotIn(forbidden, self.core)

    def test_shared_core_excludes_personal_data_and_system_temp(self):
        for forbidden in (
            '".config/"',
            '".mozilla/"',
            '"/tmp/"',
            '"/var/tmp/"',
            "Downloads/",
            "Documents/",
            "Trash/",
        ):
            self.assertNotIn(forbidden, self.core)

    def test_readme_documents_service_only_install_and_python_engine(self):
        readme = README.read_text(encoding="utf-8") if README.exists() else ""
        self.assertIn(
            "curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash",
            readme,
        )
        self.assertIn("FLASH Cache Cleaner", readme)
        self.assertIn("Python", readme)
        self.assertIn("single persistent root-owned systemd service", readme)
        self.assertIn("once every second", readme)
        self.assertNotIn("FLASH Cache Cleaner Desktop", readme)


if __name__ == "__main__":
    unittest.main()
