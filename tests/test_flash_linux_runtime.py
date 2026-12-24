#!/usr/bin/env python3
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash-linux-runtime.py"
SPEC = importlib.util.spec_from_file_location("flash_linux_runtime", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class MemorySplitPolicyTests(unittest.TestCase):
    def test_windows_35_gib_boundary_groups_at_or_below_and_splits_above(self):
        threshold = MODULE.DEFAULT_SPLIT_THRESHOLD_KIB
        self.assertEqual(MODULE.choose_host_mode(threshold - 1), "grouped")
        self.assertEqual(MODULE.choose_host_mode(threshold), "grouped")
        self.assertEqual(MODULE.choose_host_mode(threshold + 1), "split")

    def test_parses_memtotal_from_proc_meminfo(self):
        self.assertEqual(
            MODULE.parse_memtotal_kib("MemTotal:       16384000 kB\nMemFree: 20 kB\n"),
            16384000,
        )

    def test_rejects_missing_invalid_or_duplicate_memtotal(self):
        self.assertIsNone(MODULE.parse_memtotal_kib("MemFree: 20 kB\n"))
        self.assertIsNone(MODULE.parse_memtotal_kib("MemTotal: unknown kB\n"))
        self.assertIsNone(MODULE.parse_memtotal_kib(
            "MemTotal: 10 kB\nMemTotal: 20 kB\n"
        ))

    def test_plan_only_contains_flash_managed_services(self):
        plan = MODULE.build_host_plan(
            16 * 1024 * 1024,
            services=[
                "flash-performance-tuner.service",
                "flash-linux-csrss.service",
                "ssh.service",
            ],
        )
        self.assertEqual(plan["mode"], "split")
        self.assertEqual(
            set(plan["services"]),
            {"flash-performance-tuner.service", "flash-linux-csrss.service"},
        )
        self.assertEqual(
            plan["services"]["flash-performance-tuner.service"]["slice"],
            "flash-hosts-performance.slice",
        )
        self.assertEqual(
            plan["services"]["flash-linux-csrss.service"]["slice"],
            "flash-hosts-session.slice",
        )

    def test_low_memory_plan_groups_flash_services_under_one_cgroup_slice(self):
        plan = MODULE.build_host_plan(2048 * 1024)
        self.assertEqual(plan["mode"], "grouped")
        self.assertEqual(
            {item["slice"] for item in plan["services"].values()},
            {"flash-hosts-shared.slice"},
        )
        self.assertTrue(plan["processes_remain_separate"])
        self.assertIn("cgroup", plan["grouping_semantics"])

    def test_invalid_or_zero_memory_refuses_to_guess_a_split_mode(self):
        with self.assertRaises(ValueError):
            MODULE.build_host_plan(0)
        with self.assertRaises(ValueError):
            MODULE.build_host_plan(-1)


class HostLayoutFilesystemTests(unittest.TestCase):
    def test_writes_marked_slice_units_and_service_dropins(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "systemd"
            state = Path(temporary) / "state" / "layout.json"
            plan = MODULE.build_host_plan(16 * 1024 * 1024)
            result = MODULE.write_host_layout(plan, root, state)
            self.assertTrue(result["ok"])
            performance = root / "flash-performance-tuner.service.d" / "90-flash-svchost.conf"
            session = root / "flash-linux-csrss.service.d" / "90-flash-svchost.conf"
            self.assertIn("Slice=flash-hosts-performance.slice", performance.read_text())
            self.assertIn("Slice=flash-hosts-session.slice", session.read_text())
            self.assertTrue((root / "flash-hosts.slice").is_file())
            self.assertTrue((root / "flash-hosts-performance.slice").is_file())
            self.assertEqual(json.loads(state.read_text())["mode"], "split")

    def test_grouped_plan_assigns_both_runtime_services_to_shared_slice(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "systemd"
            result = MODULE.write_host_layout(
                MODULE.build_host_plan(2048 * 1024),
                root,
                Path(temporary) / "layout.json",
            )
            self.assertTrue(result["ok"])
            for service in MODULE.MANAGED_SYSTEM_SERVICES:
                dropin = root / (service + ".d") / "90-flash-svchost.conf"
                self.assertIn("Slice=flash-hosts-shared.slice", dropin.read_text())

    def test_refuses_to_overwrite_unowned_service_dropin(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "systemd"
            dropin = root / "flash-performance-tuner.service.d" / "90-flash-svchost.conf"
            dropin.parent.mkdir(parents=True)
            dropin.write_text("[Service]\nNice=-10\n", encoding="utf-8")
            result = MODULE.write_host_layout(
                MODULE.build_host_plan(16 * 1024 * 1024),
                root,
                Path(temporary) / "layout.json",
            )
            self.assertFalse(result["ok"])
            self.assertIn("not FLASH-owned", result["error"])
            self.assertIn("Nice=-10", dropin.read_text())

    def test_restore_removes_only_marked_files_and_preserves_custom_unit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "systemd"
            state = Path(temporary) / "layout.json"
            MODULE.write_host_layout(MODULE.build_host_plan(16 * 1024 * 1024), root, state)
            custom = root / "flash-hosts-custom.slice"
            custom.write_text("[Unit]\nDescription=Administrator slice\n")
            result = MODULE.remove_host_layout(root, state)
            self.assertTrue(result["ok"])
            self.assertFalse(state.exists())
            self.assertTrue(custom.exists())
            self.assertFalse((root / "flash-performance-tuner.service.d" / "90-flash-svchost.conf").exists())


class InitAndSessionCompatibilityTests(unittest.TestCase):
    def test_wininit_role_reports_systemd_pid_one_without_replacing_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc = Path(temporary) / "proc"
            one = proc / "1"
            one.mkdir(parents=True)
            (one / "comm").write_text("systemd\n", encoding="utf-8")
            (one / "cmdline").write_bytes(b"/sbin/init\x00")
            result = MODULE.inspect_init_process(proc)
        self.assertEqual(result["pid"], 1)
        self.assertEqual(result["name"], "systemd")
        self.assertTrue(result["systemd"])
        self.assertFalse(result["replacement_attempted"])

    def test_wininit_reports_non_systemd_pid_one_without_mutating_system(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc = Path(temporary) / "proc"
            one = proc / "1"
            one.mkdir(parents=True)
            (one / "comm").write_text("init\n", encoding="utf-8")
            (one / "cmdline").write_bytes(b"/sbin/init\x00")
            result = MODULE.inspect_init_process(proc)
        self.assertFalse(result["systemd"])
        self.assertFalse(result["replacement_attempted"])

    def test_csrss_session_inventory_reads_logind_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            sessions = Path(temporary) / "sessions"
            sessions.mkdir()
            (sessions / "7").write_text(
                "UID=1000\nUSER=daniel\nSEAT=seat0\nTYPE=wayland\nCLASS=user\n"
                "TTY=tty2\nACTIVE=yes\nREMOTE=no\nLEADER=2345\n",
                encoding="utf-8",
            )
            result = MODULE.read_logind_sessions(sessions)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "7")
        self.assertEqual(result[0]["uid"], 1000)
        self.assertEqual(result[0]["type"], "wayland")
        self.assertTrue(result[0]["active"])
        self.assertFalse(result[0]["remote"])

    def test_csrss_session_inventory_returns_empty_when_logind_has_no_sessions(self):
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(MODULE.read_logind_sessions(Path(temporary)), [])

    def test_runtime_state_explicitly_marks_roles_as_compatibility_only(self):
        roles = MODULE.compatibility_roles()
        self.assertEqual(roles["wininit"]["pid"], None)
        self.assertEqual(roles["csrss"]["pid"], None)
        self.assertIn("systemd", roles["wininit"]["native_owner"])
        self.assertIn("session metadata", roles["csrss"]["scope"])


class RuntimeSystemdUnitTests(unittest.TestCase):
    def test_wininit_declares_its_state_and_runtime_directories(self):
        unit = (ROOT / "systemd" / "flash-linux-wininit.service").read_text(
            encoding="utf-8"
        )
        self.assertIn("StateDirectory=flash-linux-runtime", unit)
        self.assertIn("StateDirectoryMode=0700", unit)
        self.assertIn("RuntimeDirectory=flash-linux-runtime", unit)
        self.assertIn("RuntimeDirectoryMode=0700", unit)
        self.assertIn("RuntimeDirectoryPreserve=yes", unit)

    def test_wininit_only_carves_systemd_unit_tree_out_of_protect_system(self):
        unit = (ROOT / "systemd" / "flash-linux-wininit.service").read_text(
            encoding="utf-8"
        )
        read_write_paths = [
            line for line in unit.splitlines()
            if line.startswith("ReadWritePaths=")
        ]
        self.assertEqual(read_write_paths, ["ReadWritePaths=/etc/systemd/system"])

    def test_csrss_requires_wininit_before_using_shared_runtime_directory(self):
        unit = (ROOT / "systemd" / "flash-linux-csrss.service").read_text(
            encoding="utf-8"
        )
        self.assertIn("After=local-fs.target systemd-logind.service flash-linux-wininit.service", unit)
        self.assertIn("Requires=flash-linux-wininit.service", unit)
        self.assertIn("ReadWritePaths=/run/flash-linux-runtime", unit)




    def test_installer_runs_runtime_bootstrap_under_systemd_and_reports_unit_logs(self):
        installer = (ROOT / "flash-performance-tuner-install.sh").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('python3 "$RUNTIME_BIN" wininit apply', installer)
        self.assertIn("systemctl reset-failed flash-linux-wininit.service flash-linux-csrss.service", installer)
        self.assertIn("systemctl enable flash-linux-wininit.service", installer)
        self.assertIn("systemctl restart flash-linux-wininit.service", installer)
        self.assertIn("systemctl enable flash-linux-csrss.service", installer)
        self.assertIn("systemctl restart flash-linux-csrss.service", installer)
        self.assertIn("systemctl status flash-linux-wininit.service --no-pager -l", installer)
        self.assertIn("journalctl -u flash-linux-wininit.service -n 80 --no-pager", installer)
        self.assertIn("systemctl status flash-linux-csrss.service --no-pager -l", installer)
        self.assertIn("journalctl -u flash-linux-csrss.service -n 80 --no-pager", installer)


if __name__ == "__main__":
    unittest.main()
