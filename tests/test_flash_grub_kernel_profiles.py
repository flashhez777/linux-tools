#!/usr/bin/env python3
"""Tests for capability-gated FLASH GRUB kernel performance profiles."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-grub-performance-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_grub_performance_tuner", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FlashGrubKernelProfilesTests(unittest.TestCase):
    def intel_hardware(self, driver="intel_cpufreq"):
        return {
            "cpu": {
                "vendor_id": "GenuineIntel",
                "policies": [{"driver": driver}],
                "amd_pstate_status": "not exposed",
            }
        }

    def amd_hardware(self, status="passive", driver="amd-pstate"):
        return {
            "cpu": {
                "vendor_id": "AuthenticAMD",
                "policies": [{"driver": driver}],
                "amd_pstate_status": status,
            }
        }

    def test_gaming_profile_selects_supported_intel_pstate_and_full_preemption(self):
        plan = MODULE.plan_kernel_profile(
            "gaming", self.intel_hardware(),
            "CONFIG_PREEMPT_DYNAMIC=y\nCONFIG_PREEMPT_VOLUNTARY=y\n",
            ["quiet", "splash"],
        )
        self.assertEqual(plan["arguments"], ["intel_pstate=active", "preempt=full"])
        self.assertTrue(any("Intel P-State" in note for note in plan["notes"]))

    def test_gaming_profile_selects_amd_active_only_when_driver_is_already_available(self):
        plan = MODULE.plan_kernel_profile(
            "gaming", self.amd_hardware(),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            [],
        )
        self.assertEqual(plan["arguments"], ["amd_pstate=active", "preempt=full"])

    def test_generic_acpi_cpufreq_is_not_force_replaced(self):
        plan = MODULE.plan_kernel_profile(
            "gaming", self.intel_hardware("acpi-cpufreq"),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            [],
        )
        self.assertEqual(plan["arguments"], ["preempt=full"])
        self.assertTrue(any("left unchanged" in note.lower() for note in plan["notes"]))

    def test_latency_profile_adds_threaded_irqs_only_for_latency_profile(self):
        plan = MODULE.plan_kernel_profile(
            "latency", self.intel_hardware("intel_pstate"),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            [],
        )
        self.assertIn("preempt=full", plan["arguments"])
        self.assertIn("threadirqs", plan["arguments"])

    def test_throughput_profile_uses_none_preemption_when_dynamic_is_available(self):
        plan = MODULE.plan_kernel_profile(
            "throughput", self.intel_hardware("intel_pstate"),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            [],
        )
        self.assertIn("preempt=none", plan["arguments"])
        self.assertNotIn("threadirqs", plan["arguments"])

    def test_balanced_profile_does_not_add_kernel_parameters(self):
        plan = MODULE.plan_kernel_profile(
            "balanced", self.amd_hardware(),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            [],
        )
        self.assertEqual(plan["arguments"], [])

    def test_preemption_argument_is_skipped_when_kernel_lacks_dynamic_preemption(self):
        plan = MODULE.plan_kernel_profile(
            "gaming", self.intel_hardware(),
            "# CONFIG_PREEMPT_DYNAMIC is not set\nCONFIG_PREEMPT_VOLUNTARY=y\n",
            [],
        )
        self.assertNotIn("preempt=full", plan["arguments"])
        self.assertTrue(any("PREEMPT_DYNAMIC" in note for note in plan["notes"]))

    def test_existing_user_pstate_and_preemption_choices_are_preserved(self):
        plan = MODULE.plan_kernel_profile(
            "gaming", self.amd_hardware(),
            "CONFIG_PREEMPT_DYNAMIC=y\n",
            ["amd_pstate=passive", "preempt=voluntary"],
        )
        self.assertEqual(plan["arguments"], [])
        self.assertTrue(any("amd_pstate=passive" in note for note in plan["notes"]))
        self.assertTrue(any("preempt=voluntary" in note for note in plan["notes"]))

    def test_grub_cmdline_update_is_idempotent_and_preserves_global_cmdline(self):
        source = (
            'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n'
            'GRUB_CMDLINE_LINUX="iommu=pt"\n'
            "GRUB_TIMEOUT=5\n"
        )
        once = MODULE.update_grub_defaults_text(
            source, 2, ["intel_pstate=active", "preempt=full"]
        )
        twice = MODULE.update_grub_defaults_text(
            once, 2, ["intel_pstate=active", "preempt=full"]
        )
        self.assertEqual(once, twice)
        self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT=', once)
        self.assertIn("intel_pstate=active", once)
        self.assertIn("preempt=full", once)
        self.assertIn('GRUB_CMDLINE_LINUX="iommu=pt"', once)

    def test_grub_cmdline_update_preserves_double_quoted_shell_expansion(self):
        source = (
            'GRUB_CMDLINE_LINUX_DEFAULT="$EXTRA_KERNEL_ARGS quiet" # managed by host\n'
            'GRUB_CMDLINE_LINUX="iommu=pt"\n'
        )
        once = MODULE.update_grub_defaults_text(source, 2, ["preempt=full"])
        twice = MODULE.update_grub_defaults_text(once, 2, ["preempt=full"])
        self.assertEqual(once, twice)
        self.assertIn('"$EXTRA_KERNEL_ARGS quiet preempt=full" # managed by host', once)
        self.assertIn('GRUB_CMDLINE_LINUX="iommu=pt"', once)

    def test_cmdline_reader_extracts_only_visible_arguments_around_expansion(self):
        source = 'GRUB_CMDLINE_LINUX_DEFAULT="$EXTRA_KERNEL_ARGS quiet preempt=none"\\n'
        self.assertEqual(
            MODULE._cmdline_args_from_grub(source),
            ["quiet", "preempt=none"],
        )

    def test_grub_cmdline_update_handles_command_substitution_without_executing_it(self):
        source = 'GRUB_CMDLINE_LINUX_DEFAULT="$(printf quiet) splash"\n'
        result = MODULE.update_grub_defaults_text(source, 2, ["preempt=full"])
        self.assertIn('$(printf quiet) splash preempt=full', result)

    def test_grub_cmdline_update_detects_conflicts_in_visible_text_around_expansion(self):
        source = 'GRUB_CMDLINE_LINUX_DEFAULT="$EXTRA_KERNEL_ARGS quiet preempt=none"\n'
        with self.assertRaisesRegex(ValueError, "preempt=none"):
            MODULE.update_grub_defaults_text(source, 2, ["preempt=full"])

    def test_grub_cmdline_single_quoted_dollar_is_literal_not_shell_expansion(self):
        source = "GRUB_CMDLINE_LINUX_DEFAULT='$EXTRA_KERNEL_ARGS quiet'\n"
        result = MODULE.update_grub_defaults_text(source, 2, ["preempt=full"])
        self.assertIn("'$EXTRA_KERNEL_ARGS quiet preempt=full'", result)

    def test_grub_cmdline_conflicting_preemption_value_is_not_silently_overridden(self):
        source = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet preempt=none"\n'
        with self.assertRaises(ValueError):
            MODULE.update_grub_defaults_text(source, 2, ["preempt=full"])

    def test_hardware_report_reads_kernel_preemption_config_and_running_cmdline(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config = root / "config"
            config.write_text(
                "CONFIG_PREEMPT_DYNAMIC=y\nCONFIG_PREEMPT_VOLUNTARY=y\n",
                encoding="utf-8",
            )
            cmdline = root / "cmdline"
            cmdline.write_text("BOOT_IMAGE=/vmlinuz quiet splash\n", encoding="utf-8")
            report = MODULE.collect_hardware_report(
                cpuinfo_path=root / "missing-cpuinfo",
                meminfo_path=root / "missing-meminfo",
                cpu_root=root / "cpu",
                drm_root=root / "drm",
                dmi_root=root / "dmi",
                thp_root=root / "thp",
                zswap_root=root / "zswap",
                kernel_config_path=config,
                cmdline_path=cmdline,
            )
        self.assertTrue(report["kernel"]["preempt_dynamic"])
        self.assertEqual(report["kernel"]["preempt_model"], "voluntary")
        self.assertIn("quiet", report["kernel"]["cmdline"])

    def test_installer_exposes_profile_selection_and_defaults_to_gaming(self):
        installer = (ROOT / "install-flash-grub-performance-tuner.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("PROFILE=gaming", installer)
        self.assertIn("--profile", installer)
        self.assertIn('--profile "$PROFILE"', installer)


if __name__ == "__main__":
    unittest.main()
