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
