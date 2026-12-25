#!/usr/bin/env python3
"""Tests for the privileged, allowlisted FLASH OS maintenance helper."""

from pathlib import Path
import socket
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
                user_cache_cleaner=lambda **_kwargs: 0,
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
                user_cache_cleaner=lambda **_kwargs: 0,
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
                user_cache_cleaner=lambda **_kwargs: 0,
            )

        self.assertEqual(result, 1)
        self.assertFalse(any(command[0].endswith("apt-get") for command in calls))

    def test_main_refuses_non_root_execution(self):
        with patch.object(system.os, "geteuid", return_value=1000):
            with patch.object(system, "run_system_cleanup", side_effect=AssertionError("must not run")):
                self.assertEqual(system.main([]), 2)

    def test_package_manager_process_check_recognizes_known_managers(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "proc"
            process = proc / "567"
            process.mkdir(parents=True)
            (process / "comm").write_text("apt-get\n", encoding="utf-8")
            (process / "cmdline").write_bytes(b"/usr/bin/apt-get\0update\0")
            self.assertEqual(system.active_package_manager_processes(proc), ["apt-get"])

    def test_watcher_starts_with_boot_cleanup_and_checks_storage_once_per_second(self):
        class StopAfterOneWait:
            def __init__(self):
                self.stopped = False
                self.waits = []

            def is_set(self):
                return self.stopped

            def wait(self, interval):
                self.waits.append(interval)
                self.stopped = True

        event = StopAfterOneWait()
        calls = []
        usage = SimpleNamespace(total=100 * 1024**3, free=25 * 1024**3, used=75 * 1024**3)

        with patch.object(system, "run_system_cleanup", side_effect=lambda **kwargs: calls.append("cleanup") or 0):
            result = system.watch_system_cleanup(
                stop_event=event,
                disk_usage=lambda _path: usage,
                clock=lambda: 100.0,
            )

        self.assertEqual(result, 0)
        self.assertEqual(calls, ["cleanup"])
        self.assertEqual(event.waits, [1.0])

    def test_watcher_runs_daily_system_maintenance_even_when_storage_is_healthy(self):
        class StopAfterOneWait:
            def __init__(self):
                self.stopped = False

            def is_set(self):
                return self.stopped

            def wait(self, _interval):
                self.stopped = True

        event = StopAfterOneWait()
        calls = []
        healthy = SimpleNamespace(total=100 * 1024**3, free=25 * 1024**3, used=75 * 1024**3)
        clock_values = iter((100.0, 86_500.0, 86_500.0))

        with patch.object(system, "run_system_cleanup", side_effect=lambda **kwargs: calls.append("cleanup") or 0):
            result = system.watch_system_cleanup(
                stop_event=event,
                disk_usage=lambda _path: healthy,
                clock=lambda: next(clock_values),
                maintenance_interval=86_400.0,
            )

        self.assertEqual(result, 0)
        self.assertEqual(calls, ["cleanup", "cleanup"])

    def test_watcher_rejects_scheduled_system_maintenance_shorter_than_one_hour(self):
        with self.assertRaises(ValueError):
            system.watch_system_cleanup(maintenance_interval=3_599.0)

    def test_watcher_rejects_millisecond_or_nanosecond_polling(self):
        for interval in (0.001, 0.000000001, 0.0, -1.0):
            with self.subTest(interval=interval):
                with self.assertRaises(ValueError):
                    system.watch_system_cleanup(interval=interval)

    def test_watcher_rejects_cleanup_cooldowns_shorter_than_five_minutes(self):
        with self.assertRaises(ValueError):
            system.watch_system_cleanup(cooldown=299.0)

    def test_watcher_runs_an_extra_cleanup_only_after_low_space_cooldown(self):
        class StopAfterOneWait:
            def __init__(self):
                self.stopped = False

            def is_set(self):
                return self.stopped

            def wait(self, _interval):
                self.stopped = True

        event = StopAfterOneWait()
        calls = []
        usage = SimpleNamespace(total=100 * 1024**3, free=5 * 1024**3, used=95 * 1024**3)
        clock_values = iter((100.0, 401.0, 401.0))

        with patch.object(system, "run_system_cleanup", side_effect=lambda **kwargs: calls.append("cleanup") or 0):
            result = system.watch_system_cleanup(
                stop_event=event,
                disk_usage=lambda _path: usage,
                clock=lambda: next(clock_values),
            )

        self.assertEqual(result, 0)
        self.assertEqual(calls, ["cleanup", "cleanup"])

    def test_systemd_notify_sends_ready_datagram(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "notify.sock")
            receiver = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            receiver.bind(path)
            receiver.settimeout(1.0)
            try:
                self.assertTrue(system.systemd_notify("READY=1\nSTATUS=healthy", notify_socket=path))
                message = receiver.recv(1024).decode("utf-8")
            finally:
                receiver.close()
        self.assertEqual(message, "READY=1\nSTATUS=healthy")

    def test_systemd_notify_supports_abstract_socket_address(self):
        name = f"flash-cache-watchdog-test-{id(self)}"
        receiver = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        receiver.bind("\0" + name)
        receiver.settimeout(1.0)
        try:
            self.assertTrue(system.systemd_notify("WATCHDOG=1", notify_socket="@" + name))
            message = receiver.recv(1024).decode("utf-8")
        finally:
            receiver.close()
        self.assertEqual(message, "WATCHDOG=1")

    def test_watchdog_heartbeat_interval_is_bounded_by_watchdog_timeout(self):
        self.assertEqual(system.watchdog_interval_seconds(45_000_000), 1.0)
        self.assertEqual(system.watchdog_interval_seconds(15_000_000), 1.0)
        self.assertEqual(system.watchdog_interval_seconds(3_000_000), 1.0)
        with self.assertRaises(ValueError):
            system.watchdog_interval_seconds(0)

    def test_watchdog_pid_mismatch_disables_foreign_process_heartbeat(self):
        with patch.dict(system.os.environ, {
            "WATCHDOG_USEC": "45000000",
            "WATCHDOG_PID": "12345",
        }):
            with patch.object(system.os, "getpid", return_value=67890):
                self.assertIsNone(system.watchdog_interval_seconds())

    def test_watchdog_heartbeat_loop_sends_periodic_keepalive(self):
        class OneHeartbeat:
            def __init__(self):
                self.calls = 0

            def wait(self, _interval):
                self.calls += 1
                return self.calls > 1

        event = OneHeartbeat()
        messages = []
        system.watchdog_heartbeat_loop(event, 5.0, notify=messages.append)
        self.assertEqual(messages, ["WATCHDOG=1"])

    def test_watcher_notifies_systemd_when_ready(self):
        event = type("StopAfterOneWait", (), {
            "is_set": lambda self: getattr(self, "stopped", False),
            "wait": lambda self, _interval: setattr(self, "stopped", True) or True,
        })()
        notifications = []
        with patch.object(system, "run_system_cleanup", return_value=0):
            result = system.watch_system_cleanup(
                stop_event=event,
                disk_usage=lambda _path: SimpleNamespace(
                    total=100 * 1024**3, free=25 * 1024**3, used=75 * 1024**3
                ),
                clock=lambda: 100.0,
                notify=notifications.append,
                watchdog_usec=45_000_000,
            )
        self.assertEqual(result, 0)
        self.assertTrue(any(message.startswith("READY=1") for message in notifications))

    def test_system_cleanup_unit_is_a_persistent_root_service_with_watchdog(self):
        unit = Path(__file__).resolve().parents[1] / "systemd/flash-kali-cache-cleaner-system.service"
        content = unit.read_text(encoding="utf-8")
        self.assertIn("Type=notify", content)
        self.assertIn("User=root", content)
        self.assertIn("NoNewPrivileges=yes", content)
        self.assertIn("ProtectSystem=full", content)
        self.assertIn("ProtectHome=no", content)
        self.assertIn("--watch --watch-interval 1 --watch-cooldown 300 --maintenance-interval 86400", content)
        self.assertIn("WatchdogSec=5s", content)
        self.assertIn("NotifyAccess=main", content)
        self.assertIn("Restart=always", content)
        self.assertIn("CPUWeight=10", content)
        self.assertIn("IOWeight=10", content)
        self.assertIn("MemoryHigh=64M", content)
        self.assertIn("multi-user.target", content)


    def test_managed_home_discovery_includes_root_and_interactive_users_only(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root_home = base / "root-home"
            alice_home = base / "alice-home"
            service_home = base / "service-home"
            disabled_home = base / "disabled-home"
            external_home = base / "external-home"
            for home in (root_home, alice_home, service_home, disabled_home, external_home):
                home.mkdir()
            linked_home = base / "linked-home"
            linked_home.symlink_to(external_home, target_is_directory=True)

            records = [
                SimpleNamespace(pw_uid=0, pw_name="root", pw_dir=str(root_home), pw_shell="/bin/bash"),
                SimpleNamespace(pw_uid=1000, pw_name="alice", pw_dir=str(alice_home), pw_shell="/bin/bash"),
                SimpleNamespace(pw_uid=999, pw_name="service", pw_dir=str(service_home), pw_shell="/bin/bash"),
                SimpleNamespace(pw_uid=1001, pw_name="disabled", pw_dir=str(disabled_home), pw_shell="/usr/sbin/nologin"),
                SimpleNamespace(pw_uid=1002, pw_name="linked", pw_dir=str(linked_home), pw_shell="/bin/bash"),
            ]

            result = system.managed_user_homes(user_records=records)

        self.assertEqual([(uid, str(home)) for uid, home in result], [
            (0, str(root_home)),
            (1000, str(alice_home)),
        ])

    def test_root_sweep_uses_shared_allowlisted_engine_for_every_managed_home(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root_home = base / "root"
            alice_home = base / "alice"
            root_home.mkdir()
            alice_home.mkdir()
            records = [
                SimpleNamespace(pw_uid=0, pw_name="root", pw_dir=str(root_home), pw_shell="/bin/bash"),
                SimpleNamespace(pw_uid=1000, pw_name="alice", pw_dir=str(alice_home), pw_shell="/bin/bash"),
                SimpleNamespace(pw_uid=999, pw_name="daemon", pw_dir=str(base / "daemon"), pw_shell="/usr/sbin/nologin"),
            ]

            class FakeEngine:
                def __init__(self):
                    self.calls = []

                def find_running_browsers(self):
                    return []

                def clean_target(self, target_id, **kwargs):
                    self.calls.append((target_id, kwargs["process_uid"], str(kwargs["home"])))
                    return {"id": target_id, "status": "cleaned", "removed": 1}

            engine = FakeEngine()
            result = system.clean_all_user_cache_data(
                cache_engine=engine,
                user_records=records,
                proc_root=base / "proc",
            )

        self.assertEqual(result, 0)
        expected = {
            (target, uid, str(home))
            for uid, home in ((0, root_home), (1000, alice_home))
            for target in system.USER_CACHE_TARGETS
        }
        self.assertEqual(set(engine.calls), expected)

    def test_root_sweep_preserves_browser_caches_when_browser_check_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "alice"
            home.mkdir()
            records = [
                SimpleNamespace(pw_uid=1000, pw_name="alice", pw_dir=str(home), pw_shell="/bin/bash"),
            ]

            class FakeEngine:
                def __init__(self):
                    self.browser_state = []

                def find_running_browsers(self):
                    return ["process-check-unavailable"]

                def clean_target(self, target_id, **kwargs):
                    if target_id == "browser":
                        self.browser_state.append(kwargs["running_browsers"])
                    return {"id": target_id, "status": "cleaned", "removed": 0}

            engine = FakeEngine()
            result = system.clean_all_user_cache_data(
                cache_engine=engine,
                user_records=records,
                proc_root=Path(temp) / "proc",
            )

        self.assertEqual(result, 0)
        self.assertEqual(engine.browser_state, [["process-check-unavailable"]])

    def test_root_sweep_reports_failure_when_shared_engine_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "alice"
            home.mkdir()
            records = [
                SimpleNamespace(pw_uid=1000, pw_name="alice", pw_dir=str(home), pw_shell="/bin/bash"),
            ]

            class FakeEngine:
                def find_running_browsers(self):
                    return []

                def clean_target(self, target_id, **kwargs):
                    return {"id": target_id, "status": "error", "removed": 0}

            result = system.clean_all_user_cache_data(
                cache_engine=FakeEngine(),
                user_records=records,
                proc_root=Path(temp) / "proc",
            )

        self.assertEqual(result, 1)

    def test_system_cleanup_unit_exposes_home_trees_but_keeps_kernel_boundaries(self):
        unit = Path(__file__).resolve().parents[1] / "systemd/flash-kali-cache-cleaner-system.service"
        content = unit.read_text(encoding="utf-8")
        self.assertIn("ProtectHome=no", content)
        self.assertIn("ProtectKernelModules=yes", content)
        self.assertIn("ProtectKernelTunables=yes", content)
        self.assertIn("NoNewPrivileges=yes", content)


    def test_root_maintenance_invokes_the_all_user_cache_sweep(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "proc"
            proc.mkdir()
            calls = []
            available = {
                "systemd-tmpfiles": "/usr/bin/systemd-tmpfiles",
                "apt-get": "/usr/bin/apt-get",
                "journalctl": "/usr/bin/journalctl",
            }

            def sweep(**kwargs):
                calls.append(kwargs["proc_root"])
                return 0

            with patch.object(system.os, "geteuid", return_value=0):
                result = system.run_system_cleanup(
                    runner=self._runner([]),
                    which=available.get,
                    proc_root=proc,
                    user_cache_cleaner=sweep,
                )

        self.assertEqual(result, 0)
        self.assertEqual(calls, [proc])

    def test_low_space_monitor_includes_managed_home_mounts(self):
        checked = []
        low = SimpleNamespace(total=100 * 1024**3, free=5 * 1024**3, used=95 * 1024**3)
        healthy = SimpleNamespace(total=100 * 1024**3, free=25 * 1024**3, used=75 * 1024**3)

        def disk_usage(path):
            checked.append(path)
            return low if path == "/home/alice" else healthy

        self.assertTrue(system.system_storage_is_low(
            disk_usage=disk_usage,
            monitor_paths=("/", "/var", "/home/alice"),
        ))
        self.assertEqual(checked, ["/", "/var", "/home/alice"])


    def test_root_sweep_includes_discord_and_gpu_shader_categories(self):
        self.assertIn("discord", system.USER_CACHE_TARGETS)
        self.assertIn("gpu-shaders", system.USER_CACHE_TARGETS)

    def test_account_inventory_failure_returns_no_homes_without_crashing(self):
        with patch.object(system.pwd, "getpwall", side_effect=OSError("NSS unavailable")):
            self.assertEqual(system.managed_user_homes(), [])


    def test_root_sweep_includes_explicit_ai_cache_allowlist(self):
        self.assertIn("ai-apps", system.USER_CACHE_TARGETS)


if __name__ == "__main__":
    unittest.main()
