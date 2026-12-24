#!/usr/bin/env python3
"""Tests for the privileged, allowlisted FLASH OS maintenance helper."""

from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import flash_kali_cache_cleaner_system as system


class SystemCacheCleanerTests(unittest.TestCase):
    def _runner(self, calls):
        def run(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return run

    def _empty_proc(self, root):
        root.mkdir()
        return root

    def test_runs_only_tmpfiles_apt_clean_and_journal_retention_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = self._empty_proc(Path(temp) / "proc")
            calls = []
            available = {
                "systemd-tmpfiles": "/usr/bin/systemd-tmpfiles",
                "apt-get": "/usr/bin/apt-get",
                "journalctl": "/usr/bin/journalctl",
            }
            result = system.run_system_cleanup(
                runner=self._runner(calls),
                which=available.get,
                proc_root=proc,
            )

        self.assertEqual(result, 0)
        self.assertIn(["/usr/bin/systemd-tmpfiles", "--clean"], calls)
        self.assertIn(
            ["/usr/bin/apt-get", "-o", "DPkg::Lock::Timeout=15", "clean"],
            calls,
        )
        self.assertIn(["/usr/bin/journalctl", "--rotate"], calls)
        self.assertIn(
            ["/usr/bin/journalctl", "--vacuum-time=14d", "--vacuum-size=200M"],
            calls,
        )
        flattened = [part for command in calls for part in command]
        self.assertFalse(any(value in {"autoremove", "remove", "purge", "upgrade", "dist-upgrade"} for value in flattened))
        self.assertFalse(any(value == "rm" for value in flattened))

    def test_skips_apt_archive_cleanup_when_dpkg_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "proc"
            process = proc / "123"
            process.mkdir(parents=True)
            (process / "comm").write_text("dpkg\n", encoding="utf-8")
            (process / "cmdline").write_bytes(b"/usr/bin/dpkg\0")
            calls = []
            available = {
                "systemd-tmpfiles": "/usr/bin/systemd-tmpfiles",
                "apt-get": "/usr/bin/apt-get",
                "journalctl": "/usr/bin/journalctl",
            }
            result = system.run_system_cleanup(
                runner=self._runner(calls),
                which=available.get,
                proc_root=proc,
            )

        self.assertEqual(result, 0)
        self.assertFalse(any(command[0].endswith("apt-get") for command in calls))
        self.assertTrue(any("--vacuum-size=200M" in command for command in calls))

    def test_fails_closed_when_process_activity_cannot_be_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "missing-proc"
            calls = []
            available = {
                "systemd-tmpfiles": "/usr/bin/systemd-tmpfiles",
                "apt-get": "/usr/bin/apt-get",
                "journalctl": "/usr/bin/journalctl",
            }
            result = system.run_system_cleanup(
                runner=self._runner(calls),
                which=available.get,
                proc_root=proc,
            )

        self.assertEqual(result, 1)
        self.assertFalse(any(command[0].endswith("apt-get") for command in calls))

    def test_main_refuses_non_root_execution(self):
        with patch.object(system.os, "geteuid", return_value=1000):
            with patch.object(system, "run_system_cleanup", side_effect=AssertionError("must not run")):
                self.assertEqual(system.main(), 2)

    def test_package_manager_process_check_recognizes_known_managers(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "proc"
            process = proc / "567"
            process.mkdir(parents=True)
            (process / "comm").write_text("apt-get\n", encoding="utf-8")
            (process / "cmdline").write_bytes(b"/usr/bin/apt-get\0update\0")
            self.assertEqual(system.active_package_manager_processes(proc), ["apt-get"])

    def test_system_cleanup_unit_is_root_only_and_hardened(self):
        unit = Path(__file__).resolve().parents[1] / "systemd/flash-kali-cache-cleaner-system.service"
        content = unit.read_text(encoding="utf-8")
        self.assertIn("User=root", content)
        self.assertIn("NoNewPrivileges=yes", content)
        self.assertIn("ProtectSystem=full", content)
        self.assertIn("ProtectHome=yes", content)
        self.assertIn("multi-user.target", content)


if __name__ == "__main__":
    unittest.main()
