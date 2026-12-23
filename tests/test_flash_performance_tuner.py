#!/usr/bin/env python3
import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-performance-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_performance_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class CpuListTests(unittest.TestCase):
    def test_counts_ranges_and_individual_cpus(self):
        self.assertEqual(MODULE.parse_cpu_list("0-3,6,8-9"), 7)

    def test_rejects_reversed_range(self):
        with self.assertRaises(ValueError):
            MODULE.parse_cpu_list("4-2")


class AdaptivePolicyTests(unittest.TestCase):
    def test_ac_load_uses_performance_when_supported_and_cool(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 55.0, False
            ),
            "performance",
        )

    def test_battery_prefers_powersave(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                False, True, 55.0, False
            ),
            "powersave",
        )

    def test_thermal_limit_overrides_performance(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 91.0, False
            ),
            "powersave",
        )

    def test_unknown_temperature_avoids_forcing_performance(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, None, False
            ),
            "schedutil",
        )

    def test_low_memory_avoids_performance_governor(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 55.0, True
            ),
            "schedutil",
        )

    def test_epp_must_be_supported(self):
        self.assertEqual(
            MODULE.choose_epp(["power"], True, True, 50.0),
            "power",
        )
        self.assertIsNone(MODULE.choose_epp([], True, True, 50.0))

    def test_parallel_jobs_are_bounded_by_cpu_and_ram(self):
        self.assertEqual(MODULE.calculate_parallel_jobs(8, 8 * 1024 * 1024), 5)
        self.assertEqual(MODULE.calculate_parallel_jobs(16, 512 * 1024), 1)
        self.assertEqual(MODULE.calculate_parallel_jobs(2, 64 * 1024 * 1024), 2)
        self.assertEqual(
            MODULE.calculate_parallel_jobs(8, 8 * 1024 * 1024, True), 4
        )





class SwapDetectionTests(unittest.TestCase):
    def test_detects_zram_only(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/zram0                              partition       2097148         12345           100
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "zram")
        self.assertTrue(result["active"])
        self.assertEqual(result["zram_devices"], ["/dev/zram0"])

    def test_detects_disk_only(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/nvme0n1p3                          partition       4194304         1000            -2
/swapfile                               file            2097148         0               -3
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "disk")
        self.assertEqual(len(result["disk_devices"]), 2)

    def test_detects_mixed_swap_and_priority(self):
        swaps = """Filename                                Type            Size            Used            Priority
/dev/zram0                              partition       2097148         12345           100
/dev/nvme0n1p3                          partition       4194304         1000            -2
"""
        result = MODULE.parse_proc_swaps(swaps)
        self.assertEqual(result["kind"], "mixed")
        self.assertTrue(result["zram_preferred"])

    def test_no_active_swap_is_not_classified(self):
        result = MODULE.parse_proc_swaps("Filename Type Size Used Priority\n")
        self.assertEqual(result["kind"], "none")
        self.assertFalse(result["active"])


class AdaptiveSwapPolicyTests(unittest.TestCase):
    def test_no_swap_leaves_swappiness_untouched(self):
        self.assertIsNone(MODULE.choose_swappiness("none", 10.0))

    def test_zram_uses_higher_swappiness_under_memory_pressure(self):
        self.assertEqual(MODULE.choose_swappiness("zram", 10.0, 60.0), 140)
        self.assertEqual(MODULE.choose_swappiness("zram", 30.0, 60.0), 100)

    def test_zram_thermal_guard_reduces_compression_pressure(self):
        self.assertEqual(MODULE.choose_swappiness("zram", 5.0, 90.0), 80)

    def test_disk_swap_is_more_conservative_than_zram(self):
        self.assertEqual(MODULE.choose_swappiness("disk", 10.0, 60.0), 80)
        self.assertEqual(MODULE.choose_swappiness("disk", 60.0, 60.0), 40)

    def test_zswap_disk_profile_remains_bounded(self):
        self.assertEqual(
            MODULE.choose_swappiness("disk", 10.0, 60.0, zswap_enabled=True),
            90,
        )

    def test_mixed_uses_zram_profile_only_when_zram_priority_is_higher(self):
        self.assertEqual(
            MODULE.choose_swappiness("mixed", 10.0, 60.0, zram_preferred=True),
            140,
        )
        self.assertEqual(
            MODULE.choose_swappiness("mixed", 10.0, 60.0, zram_preferred=False),
            80,
        )


if __name__ == "__main__":
    unittest.main()
