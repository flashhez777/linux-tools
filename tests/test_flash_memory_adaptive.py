#!/usr/bin/env python3
"""Contract tests for the adaptive FLASH memory controller."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flash_memory_adaptive import (
    classify_pressure,
    compute_targets,
    parse_meminfo,
    parse_psi,
    advance_hysteresis,
    run_once,
    restore_settings,
    provision_swapfile,
    register_owned_zram,
)

MIB = 1024 ** 2
GIB = 1024 ** 3


class MemoryParsingTests(unittest.TestCase):
    def test_meminfo_reports_real_available_memory_in_bytes(self):
        parsed = parse_meminfo(
            "MemTotal:       16384000 kB\n"
            "MemAvailable:    7372800 kB\n"
            "SwapTotal:       8388608 kB\n"
            "SwapFree:        7340032 kB\n"
        )
        self.assertEqual(parsed["MemTotal"], 16384000 * 1024)
        self.assertEqual(parsed["MemAvailable"], 7372800 * 1024)
        self.assertEqual(parsed["SwapTotal"] - parsed["SwapFree"], 1048576 * 1024)

    def test_psi_parser_reads_some_and_full_avg10(self):
        parsed = parse_psi(
            "some avg10=2.50 avg60=1.00 avg300=0.50 total=1234\n"
            "full avg10=0.35 avg60=0.10 avg300=0.02 total=99\n"
        )
        self.assertEqual(parsed["some"], 2.5)
        self.assertEqual(parsed["full"], 0.35)


class AdaptivePolicyTests(unittest.TestCase):
    def metrics(
        self, available_ratio=0.45, some=0.0, full=0.0, swap_out=0,
        process_growth=0, zram=True, disk_swap=True, zram_util=0.0
    ):
        total = 16 * GIB
        return {
            "mem_total_bytes": total,
            "mem_available_bytes": int(total * available_ratio),
            "psi_some_avg10": some,
            "psi_full_avg10": full,
            "swap_out_bytes": swap_out,
            "process_growth_bytes": process_growth,
            "zram_active": zram,
            "disk_swap_active": disk_swap,
            "zram_util_ratio": zram_util,
        }

    def test_55_percent_used_is_normal_not_a_memory_failure(self):
        metrics = self.metrics(available_ratio=0.45)
        self.assertEqual(classify_pressure(metrics), "normal")
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertEqual(targets["swappiness"], 100)
        self.assertEqual(targets["page_cluster"], 0)

    def test_high_pressure_increases_swappiness_gradually_with_zram(self):
        metrics = self.metrics(available_ratio=0.07, some=6.0, full=0.8)
        self.assertEqual(classify_pressure(metrics), "high")
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertEqual(targets["swappiness"], 140)
        self.assertEqual(targets["page_cluster"], 0)

    def test_disk_swap_only_uses_a_lower_swappiness_ceiling(self):
        metrics = self.metrics(available_ratio=0.09, some=5.0, full=0.8, zram=False)
        self.assertEqual(classify_pressure(metrics), "high")
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertEqual(targets["swappiness"], 80)
        self.assertEqual(targets["page_cluster"], 3)

    def test_nearly_full_zram_pool_escalates_when_available_ram_is_low(self):
        metrics = self.metrics(available_ratio=0.14, zram_util=0.96)
        self.assertEqual(classify_pressure(metrics), "high")
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertEqual(targets["swappiness"], 140)

    def test_fast_growth_of_a_single_process_escalates_pressure(self):
        metrics = self.metrics(
            available_ratio=0.22,
            process_growth=600 * MIB,
            zram=True,
        )
        self.assertEqual(classify_pressure(metrics), "moderate")

    def test_hysteresis_requires_two_samples_to_raise_and_three_to_lower(self):
        level, pending, count = advance_hysteresis("normal", "high", None, 0)
        self.assertEqual((level, pending, count), ("normal", "high", 1))
        level, pending, count = advance_hysteresis(level, "high", pending, count)
        self.assertEqual((level, pending, count), ("high", None, 0))
        level, pending, count = advance_hysteresis(level, "normal", None, 0)
        self.assertEqual((level, pending, count), ("high", "normal", 1))
        level, pending, count = advance_hysteresis(level, "normal", pending, count)
        self.assertEqual((level, pending, count), ("high", "normal", 2))
        level, pending, count = advance_hysteresis(level, "normal", pending, count)
        self.assertEqual((level, pending, count), ("normal", None, 0))

    def test_no_swap_devices_means_no_aggressive_swappiness_target(self):
        metrics = self.metrics(zram=False, disk_swap=False, available_ratio=0.08)
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertIsNone(targets["swappiness"])
        self.assertEqual(targets["page_cluster"], 3)

class AdaptiveControllerIOTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.proc = self.root / "proc"
        self.sys = self.root / "sys"
        self.state = self.root / "state" / "adaptive-state.json"
        self.fstab = self.root / "etc" / "fstab"
        self.fstab.parent.mkdir(parents=True, exist_ok=True)
        self.proc.mkdir()
        (self.proc / "sys" / "vm").mkdir(parents=True)
        (self.proc / "sys" / "kernel" / "random").mkdir(parents=True)
        (self.proc / "pressure").mkdir()
        (self.sys / "block" / "zram0").mkdir(parents=True)
        (self.proc / "meminfo").write_text(
            "MemTotal: 16384000 kB\nMemAvailable: 7372800 kB\n"
            "SwapTotal: 8388608 kB\nSwapFree: 8388608 kB\n",
            encoding="utf-8",
        )
        (self.proc / "pressure" / "memory").write_text(
            "some avg10=0.00 avg60=0.00 avg300=0.00 total=0\n"
            "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n",
            encoding="utf-8",
        )
        (self.proc / "vmstat").write_text("pswpin 0\npswpout 500000\npgmajfault 0\n", encoding="utf-8")
        (self.proc / "swaps").write_text(
            "Filename\tType\tSize\tUsed\tPriority\n/dev/zram0\tpartition\t8388608\t0\t100\n",
            encoding="utf-8",
        )
        (self.proc / "sys" / "kernel" / "random" / "boot_id").write_text("test-boot-id\n", encoding="ascii")
        (self.proc / "sys" / "vm" / "swappiness").write_text("60\n", encoding="ascii")
        (self.proc / "sys" / "vm" / "page-cluster").write_text("3\n", encoding="ascii")
        (self.sys / "block" / "zram0" / "mm_stat").write_text(
            f"{2 * GIB} {GIB} {GIB} 0\n", encoding="ascii"
        )
        (self.sys / "block" / "zram0" / "mem_limit").write_text(
            f"{4 * GIB}\n", encoding="ascii"
        )
        (self.sys / "block" / "zram0" / "initstate").write_text("1\n", encoding="ascii")

    def tearDown(self):
        self.temp.cleanup()

    def test_first_sample_uses_cumulative_swap_out_counter_as_baseline(self):
        result = run_once(self.proc, self.sys, self.state)
        self.assertEqual(result["swap_out_bytes"], 0)

    def test_later_sample_counts_only_new_swap_out_pages(self):
        run_once(self.proc, self.sys, self.state)
        (self.proc / "vmstat").write_text(
            "pswpin 0\npswpout 500100\npgmajfault 0\n",
            encoding="utf-8",
        )
        result = run_once(self.proc, self.sys, self.state)
        self.assertEqual(result["swap_out_bytes"], 100 * os.sysconf("SC_PAGE_SIZE"))

    def test_register_owned_zram_requires_active_device_and_captures_original_limit(self):
        registered = register_owned_zram(["zram0"], self.proc, self.sys, self.state)
        self.assertEqual(registered, ["zram0"])
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(saved["zram_devices"]["zram0"]["original_mem_limit"], 4 * GIB)

    def test_register_owned_zram_rejects_foreign_or_invalid_device(self):
        with self.assertRaises(ValueError):
            register_owned_zram(["zram9"], self.proc, self.sys, self.state)
        with self.assertRaises(ValueError):
            register_owned_zram(["sda"], self.proc, self.sys, self.state)
        self.assertFalse(self.state.exists())

    def test_root_controller_reduces_only_owned_zram_limit_under_pressure_with_disk_fallback(self):
        register_owned_zram(["zram0"], self.proc, self.sys, self.state)
        (self.proc / "meminfo").write_text(
            "MemTotal: 16384000 kB\nMemAvailable: 1146880 kB\n"
            "SwapTotal: 10485760 kB\nSwapFree: 10485760 kB\n",
            encoding="utf-8",
        )
        (self.proc / "pressure" / "memory").write_text(
            "some avg10=6.00 avg60=4.00 avg300=2.00 total=0\n"
            "full avg10=0.80 avg60=0.50 avg300=0.20 total=0\n",
            encoding="utf-8",
        )
        (self.proc / "swaps").write_text(
            "Filename\tType\tSize\tUsed\tPriority\n"
            "/dev/zram0\tpartition\t8388608\t0\t100\n"
            "/dev/sda2\tpartition\t2097152\t0\t-2\n",
            encoding="utf-8",
        )
        run_once(self.proc, self.sys, self.state)
        result = run_once(self.proc, self.sys, self.state)
        self.assertEqual(result["pressure_level"], "high")
        self.assertEqual(
            int((self.sys / "block" / "zram0" / "mem_limit").read_text().strip()),
            int(4 * GIB * 0.82),
        )

    def test_controller_never_reduces_zram_limit_without_disk_swap_fallback(self):
        register_owned_zram(["zram0"], self.proc, self.sys, self.state)
        (self.proc / "meminfo").write_text(
            "MemTotal: 16384000 kB\nMemAvailable: 1146880 kB\n"
            "SwapTotal: 8388608 kB\nSwapFree: 8388608 kB\n",
            encoding="utf-8",
        )
        (self.proc / "pressure" / "memory").write_text(
            "some avg10=6.00 avg60=4.00 avg300=2.00 total=0\n"
            "full avg10=0.80 avg60=0.50 avg300=0.20 total=0\n",
            encoding="utf-8",
        )
        run_once(self.proc, self.sys, self.state)
        run_once(self.proc, self.sys, self.state)
        self.assertEqual(
            int((self.sys / "block" / "zram0" / "mem_limit").read_text().strip()),
            4 * GIB,
        )

    def test_controller_relinquishes_zram_limit_after_external_admin_change(self):
        register_owned_zram(["zram0"], self.proc, self.sys, self.state)
        (self.proc / "meminfo").write_text(
            "MemTotal: 16384000 kB\nMemAvailable: 1146880 kB\n"
            "SwapTotal: 10485760 kB\nSwapFree: 10485760 kB\n",
            encoding="utf-8",
        )
        (self.proc / "pressure" / "memory").write_text(
            "some avg10=6.00 avg60=4.00 avg300=2.00 total=0\n"
            "full avg10=0.80 avg60=0.50 avg300=0.20 total=0\n",
            encoding="utf-8",
        )
        (self.proc / "swaps").write_text(
            "Filename\tType\tSize\tUsed\tPriority\n"
            "/dev/zram0\tpartition\t8388608\t0\t100\n"
            "/dev/sda2\tpartition\t2097152\t0\t-2\n",
            encoding="utf-8",
        )
        run_once(self.proc, self.sys, self.state)
        run_once(self.proc, self.sys, self.state)
        limit = self.sys / "block" / "zram0" / "mem_limit"
        limit.write_text(f"{3 * GIB}\n", encoding="ascii")
        run_once(self.proc, self.sys, self.state)
        self.assertEqual(int(limit.read_text().strip()), 3 * GIB)
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertTrue(saved["zram_devices"]["zram0"]["user_override"])

    def test_restore_returns_managed_zram_limit_to_its_original_value(self):
        register_owned_zram(["zram0"], self.proc, self.sys, self.state)
        (self.proc / "meminfo").write_text(
            "MemTotal: 16384000 kB\nMemAvailable: 1146880 kB\n"
            "SwapTotal: 10485760 kB\nSwapFree: 10485760 kB\n",
            encoding="utf-8",
        )
        (self.proc / "pressure" / "memory").write_text(
            "some avg10=6.00 avg60=4.00 avg300=2.00 total=0\n"
            "full avg10=0.80 avg60=0.50 avg300=0.20 total=0\n",
            encoding="utf-8",
        )
        (self.proc / "swaps").write_text(
            "Filename\tType\tSize\tUsed\tPriority\n"
            "/dev/zram0\tpartition\t8388608\t0\t100\n"
            "/dev/sda2\tpartition\t2097152\t0\t-2\n",
            encoding="utf-8",
        )
        run_once(self.proc, self.sys, self.state)
        run_once(self.proc, self.sys, self.state)
        limit = self.sys / "block" / "zram0" / "mem_limit"
        self.assertEqual(int(limit.read_text().strip()), int(4 * GIB * 0.82))
        messages = restore_settings(
            self.proc, self.state, self.fstab, self.root / "swap", self.sys
        )
        self.assertTrue(any("Restored zram0/mem_limit" in item for item in messages))
        self.assertEqual(int(limit.read_text().strip()), 4 * GIB)

    def test_controller_applies_zram_policy_and_restore_returns_original_sysctls(self):
        result = run_once(self.proc, self.sys, self.state)
        self.assertEqual(result["pressure_level"], "normal")
        self.assertEqual((self.proc / "sys" / "vm" / "swappiness").read_text().strip(), "100")
        self.assertEqual((self.proc / "sys" / "vm" / "page-cluster").read_text().strip(), "0")
        messages = restore_settings(self.proc, self.state, self.fstab, self.root / "swap")
        self.assertTrue(any("Restored vm.swappiness" in item for item in messages))
        self.assertEqual((self.proc / "sys" / "vm" / "swappiness").read_text().strip(), "60")
        self.assertEqual((self.proc / "sys" / "vm" / "page-cluster").read_text().strip(), "3")

    def test_controller_relinquishes_sysctl_after_external_admin_change(self):
        run_once(self.proc, self.sys, self.state)
        (self.proc / "sys" / "vm" / "swappiness").write_text("77\n", encoding="ascii")
        run_once(self.proc, self.sys, self.state)
        self.assertEqual((self.proc / "sys" / "vm" / "swappiness").read_text().strip(), "77")
        saved = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertTrue(saved["user_override"]["swappiness"])

    def test_swapfile_provisioning_skips_btrfs(self):
        state_dir = self.root / "state-dir"
        state_dir.mkdir()
        self.fstab.write_text("# existing fstab\n", encoding="utf-8")
        with patch("flash_memory_adaptive._filesystem_type", return_value="btrfs"):
            result = provision_swapfile(self.proc, state_dir, self.fstab)
        self.assertIn("not in the supported safe set", result)
        self.assertFalse((state_dir / "flash-memory-guardian.swap").exists())
        self.assertNotIn("FLASH_MEMORY_GUARDIAN_SWAPFILE", self.fstab.read_text())

    def test_existing_disk_swap_is_preserved_without_creating_another_file(self):
        (self.proc / "swaps").write_text(
            "Filename\tType\tSize\tUsed\tPriority\n/dev/sda2\tpartition\t2097152\t0\t-2\n",
            encoding="utf-8",
        )
        state_dir = self.root / "state-dir"
        state_dir.mkdir()
        result = provision_swapfile(self.proc, state_dir, self.fstab)
        self.assertIn("Existing disk swap detected", result)
        self.assertFalse((state_dir / "flash-memory-guardian.swap").exists())

    def test_swapfile_is_created_only_with_space_reserve_and_validated_fstab_entry(self):
        state_dir = self.root / "state-dir"
        state_dir.mkdir()
        self.fstab.write_text("# existing fstab\n", encoding="utf-8")
        with (
            patch("flash_memory_adaptive._filesystem_type", return_value="ext4"),
            patch("flash_memory_adaptive.shutil.disk_usage", return_value=SimpleNamespace(total=100 * GIB, free=60 * GIB, used=40 * GIB)),
            patch("flash_memory_adaptive._run", return_value=subprocess.CompletedProcess([], 0, "", "")),
        ):
            result = provision_swapfile(self.proc, state_dir, self.fstab)
        self.assertIn("Created and activated FLASH disk-swap fallback", result)
        self.assertTrue((state_dir / "flash-memory-guardian.swap").is_file())
        self.assertIn("FLASH_MEMORY_GUARDIAN_SWAPFILE", self.fstab.read_text())


if __name__ == "__main__":
    unittest.main()
