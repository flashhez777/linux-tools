#!/usr/bin/env python3
"""Regression tests for FLASH Memory Guardian bundle component discovery."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-memory-guardian.sh"


class MemoryGuardianBundleResolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        match = re.search(
            r"^resolve_bundle_component\(\) \{.*?^\}",
            cls.source,
            flags=re.MULTILINE | re.DOTALL,
        )
        cls.resolver_function = match.group(0) if match else None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def put(self, relative_path, content="fixture\n"):
        target = self.root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def run_resolver(self, relative_path):
        self.assertIsNotNone(
            self.resolver_function,
            "installer must define resolve_bundle_component()",
        )
        script = "\n".join(
            [
                "set -Eeuo pipefail",
                'TMP_DIR="$FLASH_TEST_TMP_DIR"',
                'fail() { printf "[FLASH][ERROR] %s\\n" "$*" >&2; exit 1; }',
                self.resolver_function,
                'resolve_bundle_component "$1"',
            ]
        )
        env = os.environ.copy()
        env["FLASH_TEST_TMP_DIR"] = str(self.root)
        return subprocess.run(
            ["bash", "-c", script, "flash-memory-guardian-test", relative_path],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_resolves_expected_flat_archive_layout(self):
        engine = self.put("flash_memory_guardian.py")
        service = self.put("systemd/flash-memory-guardian.service")
        result = self.run_resolver("flash_memory_guardian.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), engine)
        result = self.run_resolver("systemd/flash-memory-guardian.service")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), service)

    def test_resolves_single_wrapper_directory_in_archive(self):
        engine = self.put("release/flash_memory_guardian.py")
        service = self.put("release/systemd/flash-memory-guardian.service")
        result = self.run_resolver("flash_memory_guardian.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), engine)
        result = self.run_resolver("systemd/flash-memory-guardian.service")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), service)

    def test_rejects_ambiguous_duplicate_component_files(self):
        self.put("release-a/flash_memory_guardian.py")
        self.put("release-b/flash_memory_guardian.py")
        result = self.run_resolver("flash_memory_guardian.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ambiguous", result.stderr.lower())

    def test_reports_the_specific_missing_component(self):
        result = self.run_resolver("systemd/flash-memory-guardian.service")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("flash-memory-guardian.service", result.stderr)
        self.assertIn("missing", result.stderr.lower())

    def test_installer_runs_when_read_from_piped_stdin_under_nounset(self):
        result = subprocess.run(
            ["bash", "-s", "--", "--help"],
            input=self.source,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage: sudo bash", result.stdout)

    def test_installer_downloads_and_pins_adaptive_controller_components(self):
        self.assertIn('ADAPTIVE_SHA256="03c524b5f0375e2a599c081d8e1777a95c42f3af7d359d3fd9d34dbe18086ab2"', self.source)
        self.assertIn('ADAPTIVE_SERVICE_SHA256="eb59db93fb050077b5ff0d8eaee6ead7192cffbc07b35ce92833d0c899fb763f"', self.source)
        self.assertIn('ADAPTIVE_TIMER_SHA256="ef0f7f79d4c8a5338d41ed4a6536f65855b1def4955b3075cfdb0f80e44e2ee4"', self.source)
        self.assertIn('fetch_verified_component "flash_memory_adaptive.py"', self.source)
        self.assertIn('fetch_verified_component "systemd/flash-memory-adaptive.service"', self.source)
        self.assertIn('fetch_verified_component "systemd/flash-memory-adaptive.timer"', self.source)

    def test_installer_provisions_fallback_swap_and_enables_adaptive_timer(self):
        self.assertIn('python3 "$ADAPTIVE_APP" --provision-swapfile', self.source)
        self.assertIn('systemctl enable --now "$ADAPTIVE_TIMER_NAME"', self.source)
        self.assertIn('systemctl start "$ADAPTIVE_UNIT_NAME"', self.source)
        self.assertIn('systemctl is-active --quiet "$ADAPTIVE_TIMER_NAME"', self.source)

    def test_uninstaller_stops_timer_and_restores_adaptive_policy(self):
        self.assertIn('systemctl disable --now "$ADAPTIVE_TIMER_NAME"', self.source)
        self.assertIn('python3 "$ADAPTIVE_APP" --restore', self.source)
        self.assertIn('rm -f -- "$UNIT" "$ADAPTIVE_UNIT" "$ADAPTIVE_TIMER"', self.source)

    def test_adaptive_service_runs_as_root_with_scoped_vm_and_zram_sysfs_write_access(self):
        unit = (ROOT / "systemd" / "flash-memory-adaptive.service").read_text(
            encoding="utf-8"
        )
        self.assertIn("User=root", unit)
        self.assertIn("Group=root", unit)
        self.assertIn("ProtectKernelTunables=false", unit)
        self.assertIn("ReadWritePaths=/proc/sys/vm /sys/block /var/lib/flash-memory-guardian", unit)
        self.assertNotIn("CapabilityBoundingSet=", unit)

    def test_installer_registers_only_new_zram_devices_for_root_autotuning(self):
        self.assertIn("list_active_zram()", self.source)
        self.assertIn("comm -13", self.source)
        self.assertIn('--register-zram "${newly_created_zram[0]}"', self.source)
        self.assertIn("No newly created FLASH zram device", self.source)

    def test_installer_can_adopt_one_existing_zram_only_on_upgrade_from_flash_guardian(self):
        self.assertIn("prior_guardian_installed=false", self.source)
        self.assertIn('systemctl is-enabled --quiet "$UNIT_NAME"', self.source)
        self.assertIn('mapfile -t preexisting_zram < "$before_zram"', self.source)
        self.assertIn('if [[ "$prior_guardian_installed" == true ]] && (("${#preexisting_zram[@]}" == 1)); then', self.source)
        self.assertIn('--register-zram "${preexisting_zram[0]}"', self.source)
        self.assertIn("Multiple existing zram devices detected during upgrade", self.source)

    def test_installer_can_be_sourced_without_running_main(self):
        result = subprocess.run(
            [
                "bash",
                "-c",
                'set -u; source "$1"; printf "SOURCED_OK\\n"',
                "memory-guardian-source-test",
                str(INSTALLER),
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SOURCED_OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
