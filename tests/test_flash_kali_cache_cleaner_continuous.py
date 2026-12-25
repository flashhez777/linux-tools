#!/usr/bin/env python3
"""Regression tests for continuous FLASH Cache Cleaner supervision and safety."""

from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import flash_kali_cache_cleaner_core as core
import flash_kali_cache_cleaner_system as system


class ContinuousCacheCleanerTests(unittest.TestCase):
    def test_root_sweep_covers_every_cache_engine_target_for_each_home(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "alice"
            home.mkdir()
            records = [
                SimpleNamespace(
                    pw_uid=1000,
                    pw_name="alice",
                    pw_dir=str(home),
                    pw_shell="/bin/bash",
                )
            ]

            class FakeEngine:
                def __init__(self):
                    self.calls = []

                def find_running_browsers(self):
                    return []

                def clean_target(self, target_id, **kwargs):
                    self.calls.append(target_id)
                    return {"id": target_id, "status": "empty", "removed": 0, "errors": []}

            engine = FakeEngine()
            result = system.clean_all_user_cache_data(
                cache_engine=engine,
                user_records=records,
                proc_root=Path(temp) / "proc",
            )

        expected = [item["id"] for item in core.CACHE_TARGETS]
        self.assertEqual(result, 0)
        self.assertEqual(engine.calls, expected)
        self.assertEqual(set(system.USER_CACHE_TARGETS), set(expected))

    def test_generic_cache_cleanup_preserves_a_tree_with_open_file_handles(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "pip"
            cache.mkdir(parents=True)
            payload = cache / "wheel.whl"
            payload.write_bytes(b"keep while active")

            with patch.object(core, "_open_user_fd_paths", return_value={str(payload)}):
                with patch.object(core, "_has_open_descriptor", return_value=True):
                    result = core.clean_target("pip", home=home)

            self.assertEqual(result["status"], "skipped")
            self.assertEqual(result["removed"], 0)
            self.assertTrue(payload.exists())
            self.assertIn(".cache/pip", result["skipped"])

    def test_generic_cache_cleanup_fails_closed_when_open_file_scan_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "pip"
            cache.mkdir(parents=True)
            payload = cache / "wheel.whl"
            payload.write_bytes(b"keep when inspection fails")

            with patch.object(core, "_open_user_fd_paths", return_value=None):
                result = core.clean_target("pip", home=home)

            self.assertEqual(result["status"], "skipped")
            self.assertEqual(result["removed"], 0)
            self.assertTrue(payload.exists())

    def test_watchdog_heartbeat_period_is_at_most_one_second(self):
        self.assertEqual(system.watchdog_interval_seconds(45_000_000), 1.0)
        self.assertEqual(system.watchdog_interval_seconds(15_000_000), 1.0)
        self.assertEqual(system.watchdog_interval_seconds(3_000_000), 1.0)

    def test_systemd_service_uses_one_second_heartbeat_and_restart_delay(self):
        unit = (
            Path(__file__).resolve().parents[1]
            / "systemd"
            / "flash-kali-cache-cleaner-system.service"
        )
        content = unit.read_text(encoding="utf-8")
        self.assertIn("--watch --watch-interval 1 --watch-cooldown 300", content)
        self.assertIn("WatchdogSec=5s", content)
        self.assertIn("Restart=always", content)
        self.assertIn("RestartSec=1s", content)


if __name__ == "__main__":
    unittest.main()
