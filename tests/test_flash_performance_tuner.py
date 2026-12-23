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


if __name__ == "__main__":
    unittest.main()
