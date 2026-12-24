#!/usr/bin/env python3
"""Regression tests for the FLASH GRUB Performance Tuner."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-grub-performance-tuner.py"
INSTALLER = ROOT / "install-flash-grub-performance-tuner.sh"
SPEC = importlib.util.spec_from_file_location("flash_grub_performance_tuner", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FlashGrubPerformanceTunerTests(unittest.TestCase):
    def test_sets_short_visible_menu_timeout_without_touching_kernel_arguments(self):
        source = (
            'GRUB_DEFAULT=0\n'
            'GRUB_TIMEOUT_STYLE=hidden\n'
            'GRUB_TIMEOUT=5\n'
            'GRUB_CMDLINE_LINUX_DEFAULT="quiet mitigations=auto"\n'
            'GRUB_DISABLE_RECOVERY=false\n'
        )
        result = MODULE.update_grub_defaults_text(source, 2)
        self.assertIn('GRUB_TIMEOUT_STYLE="menu"', result)
        self.assertIn('GRUB_TIMEOUT=2', result)
        self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT="quiet mitigations=auto"', result)
        self.assertIn('GRUB_DISABLE_RECOVERY=false', result)

    def test_replaces_all_active_duplicate_timeout_assignments(self):
        source = "GRUB_TIMEOUT=9\n# GRUB_TIMEOUT=0\nexport GRUB_TIMEOUT=6\n"
        result = MODULE.update_grub_defaults_text(source, 2)
        active = [line for line in result.splitlines() if line.startswith("GRUB_TIMEOUT=") or line.startswith("export GRUB_TIMEOUT=")]
        self.assertEqual(active, ["GRUB_TIMEOUT=2", "export GRUB_TIMEOUT=2"])
        self.assertIn("# GRUB_TIMEOUT=0", result)

    def test_appends_missing_settings_when_source_has_no_final_newline(self):
        result = MODULE.update_grub_defaults_text("GRUB_DEFAULT=0", 3)
        self.assertEqual(result, 'GRUB_DEFAULT=0\nGRUB_TIMEOUT_STYLE="menu"\nGRUB_TIMEOUT=3\n')

    def test_rejects_timeout_outside_safe_range(self):
        for value in (0, -1, 11, 999):
            with self.subTest(value=value), self.assertRaises(ValueError):
                MODULE.update_grub_defaults_text("GRUB_TIMEOUT=5\n", value)

    def test_apply_is_idempotent_and_rollback_restores_first_original(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            grub = root / "grub"
            backup = root / "backup"
            original = 'GRUB_TIMEOUT_STYLE=hidden\nGRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX_DEFAULT="quiet"\n'
            grub.write_text(original, encoding="utf-8")
            successful_update = lambda: (True, "update-grub OK")

            MODULE.apply_config(grub, backup, 2, successful_update)
            after_first = grub.read_text(encoding="utf-8")
            self.assertIn('GRUB_TIMEOUT_STYLE="menu"', after_first)
            self.assertIn("GRUB_TIMEOUT=2", after_first)

            MODULE.apply_config(grub, backup, 1, successful_update)
            self.assertIn("GRUB_TIMEOUT=1", grub.read_text(encoding="utf-8"))
            self.assertEqual((backup / "grub.original").read_text(encoding="utf-8"), original)

            MODULE.rollback_config(grub, backup, successful_update)
            self.assertEqual(grub.read_text(encoding="utf-8"), original)
            self.assertFalse(backup.exists())

    def test_failed_grub_regeneration_restores_original_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            grub = root / "grub"
            backup = root / "backup"
            original = "GRUB_TIMEOUT=5\n"
            grub.write_text(original, encoding="utf-8")
            results = iter([(False, "simulated update-grub failure"), (True, "rollback regeneration OK")])

            with self.assertRaises(RuntimeError):
                MODULE.apply_config(grub, backup, 2, lambda: next(results))

            self.assertEqual(grub.read_text(encoding="utf-8"), original)
            self.assertTrue((backup / "state.json").is_file())

    def test_refuses_unrecognized_existing_backup_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            grub = root / "grub"
            backup = root / "backup"
            grub.write_text("GRUB_TIMEOUT=5\n", encoding="utf-8")
            backup.mkdir()
            (backup / "user-data").write_text("keep", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                MODULE.apply_config(grub, backup, 2, lambda: (True, "OK"))
            self.assertEqual(grub.read_text(encoding="utf-8"), "GRUB_TIMEOUT=5\n")

    def test_status_parser_reads_the_last_active_assignment(self):
        source = "# GRUB_TIMEOUT=0\nGRUB_TIMEOUT=8\nexport GRUB_TIMEOUT=4\n"
        self.assertEqual(MODULE.parse_grub_value(source, "GRUB_TIMEOUT"), "4")

    def test_invalid_shell_syntax_restores_the_original_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            grub = root / "grub"
            backup = root / "backup"
            original = "if then\n"
            grub.write_text(original, encoding="utf-8")
            with self.assertRaises(RuntimeError):
                MODULE.apply_config(grub, backup, 2, lambda: (True, "must not run"))
            self.assertEqual(grub.read_text(encoding="utf-8"), original)

    def test_refuses_symlinked_grub_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            target = root / "target"
            link = root / "grub"
            target.write_text("GRUB_TIMEOUT=5\n", encoding="utf-8")
            link.symlink_to(target)
            with self.assertRaises(RuntimeError):
                MODULE.apply_config(link, root / "backup", 2, lambda: (True, "OK"))
            self.assertEqual(target.read_text(encoding="utf-8"), "GRUB_TIMEOUT=5\n")

    def test_cli_and_installer_have_valid_syntax_and_safe_install_contract(self):
        import subprocess
        syntax = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True, check=False)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("FLASH_GRUB_PERFORMANCE_INSTALLER_V2", installer)
        self.assertIn('readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"', installer)
        self.assertIn('readonly SCRIPT_URL="$RAW_BASE/flash-grub-performance-tuner.py"', installer)
        self.assertIn("python3 -m py_compile", installer)
        self.assertIn("sudo install -o root -g root -m 0755", installer)
        self.assertIn("sudo -v", installer)
        self.assertIn('sudo "$INSTALL_PATH" --apply --timeout "$TIMEOUT"', installer)
        self.assertNotIn("curl | sudo bash", installer)

    def test_installer_automatically_applies_grub_after_install_by_default(self):
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn('APPLY_GRUB=1', installer)
        self.assertIn('sudo "$INSTALL_PATH" --apply --timeout "$TIMEOUT"', installer)
        self.assertIn('Automatic GRUB configuration completed', installer)

    def test_installer_has_explicit_install_only_and_timeout_options(self):
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn('--install-only', installer)
        self.assertIn('--timeout', installer)
        self.assertIn('TIMEOUT=2', installer)
        self.assertIn('TIMEOUT', installer)

    def test_script_has_help_status_apply_rollback_and_safety_contract(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("FLASH_GRUB_PERFORMANCE_TUNER_V1", source)
        self.assertIn("--apply", source)
        self.assertIn("--status", source)
        self.assertIn("--rollback", source)
        self.assertIn("--dry-run", source)
        self.assertIn("update-grub", source)
        self.assertNotIn("mitigations=off", source)
        self.assertNotIn("nowatchdog", source)
        self.assertNotIn("intel_idle.max_cstate=1", source)


if __name__ == "__main__":
    unittest.main()
