#!/usr/bin/env python3
import importlib.util
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-performance-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_performance_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class PowerManagerDetectionTests(unittest.TestCase):
    def run_manager_probe(self, active_services):
        from types import SimpleNamespace

        def fake_run(command, **_kwargs):
            service = command[-1]
            return SimpleNamespace(
                returncode=0 if service in active_services else 3
            )

        with (
            patch.object(MODULE.shutil, "which", side_effect=lambda name:
                "/usr/bin/systemctl" if name == "systemctl" else
                "/usr/bin/powerprofilesctl" if name == "powerprofilesctl" else None
            ),
            patch.object(MODULE.subprocess, "run", side_effect=fake_run),
        ):
            return MODULE.manager_state()

    def test_tlp_takes_precedence_over_other_detected_managers(self):
        self.assertEqual(
            self.run_manager_probe({
                "tlp.service", "power-profiles-daemon.service"
            }),
            "tlp",
        )

    def test_detects_auto_cpufreq_as_external_cpu_manager(self):
        self.assertEqual(
            self.run_manager_probe({"auto-cpufreq.service"}),
            "auto-cpufreq",
        )

    def test_detects_tuned_as_external_cpu_manager(self):
        self.assertEqual(
            self.run_manager_probe({"tuned.service"}),
            "tuned",
        )

    def test_power_profiles_daemon_uses_supported_profile_backend(self):
        self.assertEqual(
            self.run_manager_probe({"power-profiles-daemon.service"}),
            "power-profiles",
        )

    def test_no_active_manager_allows_cpu_freq_policy(self):
        self.assertEqual(self.run_manager_probe(set()), "none")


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

    def test_maximum_performance_is_selected_even_on_battery_when_thermally_safe(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                False, False, None, False
            ),
            "performance",
        )

    def test_thermal_limit_overrides_maximum_performance(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 90.0, False
            ),
            "schedutil",
        )

    def test_performance_epp_is_selected_when_supported(self):
        self.assertEqual(
            MODULE.choose_epp(
                ["power", "balance_performance", "performance"],
                False, False, None
            ),
            "performance",
        )

    def test_thermal_limit_uses_a_less_aggressive_epp(self):
        self.assertEqual(
            MODULE.choose_epp(
                ["power", "balance_power", "balance_performance", "performance"],
                True, True, 90.0
            ),
            "balance_power",
        )

    def test_thermal_limit_overrides_performance(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 91.0, False
            ),
            "schedutil",
        )

    def test_unknown_temperature_selects_performance_policy(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, None, False
            ),
            "performance",
        )

    def test_low_memory_only_limits_parallel_jobs_not_cpu_governor(self):
        self.assertEqual(
            MODULE.choose_cpu_policy(
                ["powersave", "schedutil", "performance"],
                True, True, 55.0, True
            ),
            "performance",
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


class SwapRestoreTests(unittest.TestCase):
    def test_restore_recovers_original_vm_swappiness(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary) / "state"
            state_file = base / "original-state.json"
            swappiness_file = Path(temporary) / "swappiness"
            base.mkdir(parents=True)
            swappiness_file.write_text("60\n", encoding="utf-8")

            with (
                patch.object(MODULE, "BASE", base),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE, "SYSCTL_SWAPPINESS", swappiness_file),
                patch.object(MODULE, "manager_state", return_value="none"),
                patch.object(MODULE, "policy_dirs", return_value=[]),
            ):
                MODULE.snapshot_settings()
                swappiness_file.write_text("140\n", encoding="utf-8")
                messages = MODULE.restore_settings()

                self.assertEqual(swappiness_file.read_text().strip(), "60")
                self.assertFalse(state_file.exists())
                self.assertIn("Restored vm.swappiness: 60", messages)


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
            MODULE.choose_swappiness("disk", 5.0, 60.0, zswap_enabled=True),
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





class DesktopThreadSchedulingTests(unittest.TestCase):
    @staticmethod
    def make_proc_process(root, pid, name, tids, start):
        process = root / str(pid)
        task_root = process / "task"
        task_root.mkdir(parents=True)
        (process / "comm").write_text(name + "\n", encoding="utf-8")
        stat_tail = ["S"] + ["0"] * 18 + [str(start)]
        (process / "stat").write_text(
            f"{pid} ({name}) " + " ".join(stat_tail) + "\n", encoding="utf-8"
        )
        for offset, tid in enumerate(tids):
            thread = task_root / str(tid)
            thread.mkdir()
            thread_tail = ["S"] + ["0"] * 18 + [str(start + offset + 1)]
            (thread / "stat").write_text(
                f"{tid} ({name}) " + " ".join(thread_tail) + "\n", encoding="utf-8"
            )

    def test_only_dwm_and_picom_threads_receive_a_bounded_nice_boost_and_restore(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100, 101], 1000)
            self.make_proc_process(root, 200, "picom", [200], 2000)
            self.make_proc_process(root, 300, "firefox", [300], 3000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0, 101: 4, 200: 0, 300: 0}

            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ),
            ):
                result = MODULE.tune_desktop_thread_scheduling()
                self.assertEqual(result["adjusted_threads"], 3)
                self.assertEqual([levels[tid] for tid in (100, 101, 200)], [-5, -5, -5])
                self.assertEqual(levels[300], 0)
                restored = MODULE.restore_desktop_thread_scheduling()
                self.assertEqual(restored["restored_threads"], 3)
                self.assertEqual([levels[tid] for tid in (100, 101, 200)], [0, 4, 0])
                self.assertEqual(levels[300], 0)

    def test_priority_state_is_saved_before_any_thread_is_reniced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100], 1000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0}
            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ) as setpriority,
                patch.object(MODULE, "save_tuner_state", return_value=False),
            ):
                result = MODULE.tune_desktop_thread_scheduling()
                self.assertEqual(result["adjusted_threads"], 0)
                setpriority.assert_not_called()
                self.assertEqual(levels[100], 0)

    def test_restore_does_not_overwrite_a_later_user_priority_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "proc"
            root.mkdir()
            self.make_proc_process(root, 100, "dwm", [100], 1000)
            state_file = Path(temporary) / "original-state.json"
            state_file.write_text(
                '{"policies": {}, "manager": "none", "swappiness": "", "thread_nice": []}',
                encoding="utf-8",
            )
            levels = {100: 0}

            with (
                patch.object(MODULE, "PROC_ROOT", root),
                patch.object(MODULE, "STATE_FILE", state_file),
                patch.object(MODULE.os, "geteuid", return_value=0),
                patch.object(
                    MODULE.os, "getpriority",
                    side_effect=lambda _which, who: levels[who],
                ),
                patch.object(
                    MODULE.os, "setpriority",
                    side_effect=lambda _which, who, value: levels.__setitem__(who, value),
                ),
            ):
                MODULE.tune_desktop_thread_scheduling()
                levels[100] = -8
                MODULE.restore_desktop_thread_scheduling()
                self.assertEqual(levels[100], -8)

if __name__ == "__main__":
    unittest.main()
