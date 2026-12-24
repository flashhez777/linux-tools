#!/usr/bin/env python3
"""Contract tests for the adaptive FLASH memory controller."""
import unittest

from flash_memory_adaptive import (
    classify_pressure,
    compute_targets,
    parse_meminfo,
    parse_psi,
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
        process_growth=0, zram=True, disk_swap=True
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
        self.assertEqual(targets["swappiness"], 160)
        self.assertEqual(targets["page_cluster"], 0)

    def test_disk_swap_only_uses_a_lower_swappiness_ceiling(self):
        metrics = self.metrics(available_ratio=0.09, some=5.0, full=0.8, zram=False)
        self.assertEqual(classify_pressure(metrics), "high")
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertEqual(targets["swappiness"], 100)
        self.assertEqual(targets["page_cluster"], 3)

    def test_fast_growth_of_a_single_process_escalates_pressure(self):
        metrics = self.metrics(
            available_ratio=0.22,
            process_growth=600 * MIB,
            zram=True,
        )
        self.assertEqual(classify_pressure(metrics), "moderate")

    def test_no_swap_devices_means_no_aggressive_swappiness_target(self):
        metrics = self.metrics(zram=False, disk_swap=False, available_ratio=0.08)
        targets = compute_targets(metrics, baseline_swappiness=60, baseline_page_cluster=3)
        self.assertIsNone(targets["swappiness"])
        self.assertEqual(targets["page_cluster"], 3)


if __name__ == "__main__":
    unittest.main()
