#!/usr/bin/env python3
"""Tests for bounded Linux-native hardware controls."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import flash_vain_safe_controls as controls
import flash_vain_viewer as viewer
import flash_vain_viewer_root as root_helper


class FlashVainSafeControlsTests(unittest.TestCase):
    def write(self, root, relative, value):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value), encoding="ascii")
        return path

    def make_cpufreq_policy(self, root):
        policy = root / "policy0"
        self.write(root, "policy0/scaling_available_governors", "powersave performance schedutil")
        self.write(root, "policy0/scaling_governor", "schedutil")
        self.write(root, "policy0/cpuinfo_min_freq", "400000")
        self.write(root, "policy0/cpuinfo_max_freq", "5200000")
        self.write(root, "policy0/scaling_min_freq", "400000")
        self.write(root, "policy0/scaling_max_freq", "5200000")
        return policy

    def test_discovery_lists_only_kernel_exposed_cpufreq_and_pci_controls(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_cpufreq_policy(root / "cpufreq")
            pci = root / "pci"
            self.write(pci, "0000:01:00.0/power/control", "auto")
            result = controls.collect_safe_controls(
                cpufreq_root=root / "cpufreq",
                pci_root=pci,
            )
        self.assertEqual(result["cpufreq"][0]["available_governors"],
                         ["powersave", "performance", "schedutil"])
        self.assertEqual(result["pci_runtime_power"][0]["control"], "auto")
        self.assertFalse(result["raw_hardware_access"]["msr_write"])
        self.assertFalse(result["raw_hardware_access"]["io_ports"])
        self.assertFalse(result["raw_hardware_access"]["physical_memory"])
        self.assertFalse(result["raw_hardware_access"]["pci_config_write"])

    def test_cpu_policy_change_checks_governor_and_frequency_bounds(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_cpufreq_policy(root)
            with patch.object(controls.os, "geteuid", return_value=0):
                result = controls.set_cpufreq_policy(
                    "0", governor="performance", min_khz=800000,
                    max_khz=4800000, root=root,
                )
            self.assertTrue(result["success"], result)
            self.assertEqual((root / "policy0/scaling_governor").read_text().strip(), "performance")
            self.assertEqual((root / "policy0/scaling_min_freq").read_text().strip(), "800000")
            self.assertEqual((root / "policy0/scaling_max_freq").read_text().strip(), "4800000")

    def test_cpu_policy_rejects_unknown_governor_and_out_of_range_frequency(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_cpufreq_policy(root)
            with patch.object(controls.os, "geteuid", return_value=0):
                bad_governor = controls.set_cpufreq_policy("0", governor="turbo", root=root)
                bad_frequency = controls.set_cpufreq_policy("0", min_khz=99999999, root=root)
            self.assertFalse(bad_governor["success"])
            self.assertIn("governor", bad_governor["error"].lower())
            self.assertFalse(bad_frequency["success"])
            self.assertIn("range", bad_frequency["error"].lower())
            self.assertEqual((root / "policy0/scaling_governor").read_text().strip(), "schedutil")

    def test_cpu_policy_rejects_invalid_policy_id_and_min_above_max(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_cpufreq_policy(root)
            with patch.object(controls.os, "geteuid", return_value=0):
                invalid_id = controls.set_cpufreq_policy("../0", governor="performance", root=root)
                invalid_range = controls.set_cpufreq_policy("0", min_khz=4500000, max_khz=1000000, root=root)
            self.assertFalse(invalid_id["success"])
            self.assertFalse(invalid_range["success"])
            self.assertEqual((root / "policy0/scaling_min_freq").read_text().strip(), "400000")

    def test_cpu_policy_requires_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_cpufreq_policy(root)
            with patch.object(controls.os, "geteuid", return_value=1000):
                result = controls.set_cpufreq_policy("0", governor="performance", root=root)
            self.assertFalse(result["success"])
            self.assertIn("administrator", result["error"].lower())

    def test_pci_runtime_power_accepts_only_auto_or_on_for_valid_bdf(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.write(root, "0000:01:00.0/power/control", "auto")
            with patch.object(controls.os, "geteuid", return_value=0):
                valid = controls.set_pci_runtime_power("0000:01:00.0", "on", root=root)
                invalid_mode = controls.set_pci_runtime_power("0000:01:00.0", "suspend", root=root)
                invalid_bdf = controls.set_pci_runtime_power("../../etc/passwd", "on", root=root)
            self.assertTrue(valid["success"], valid)
            self.assertEqual(path.read_text().strip(), "on")
            self.assertFalse(invalid_mode["success"])
            self.assertFalse(invalid_bdf["success"])

    def test_pci_runtime_power_requires_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write(root, "0000:01:00.0/power/control", "auto")
            with patch.object(controls.os, "geteuid", return_value=1000):
                result = controls.set_pci_runtime_power("0000:01:00.0", "on", root=root)
            self.assertFalse(result["success"])
            self.assertIn("administrator", result["error"].lower())

    def test_safe_controls_page_renders_only_bounded_kernel_interfaces(self):
        report = viewer.render_report({
            "safe_controls": {
                "cpufreq": [{
                    "policy": "0", "affected_cpus": "0-7",
                    "governor": "schedutil",
                    "available_governors": ["powersave", "performance", "schedutil"],
                    "min_khz": 800000, "max_khz": 4800000,
                    "hardware_min_khz": 400000, "hardware_max_khz": 5200000,
                    "available": True,
                }],
                "pci_runtime_power": [{
                    "bdf": "0000:01:00.0", "driver": "nvidia",
                    "runtime_status": "active", "control": "auto",
                }],
                "policy": ["Only bounded values are accepted."],
            },
        }, "Safe Controls")
        self.assertIn("CPU FREQUENCY POLICY", report)
        self.assertIn("PCI RUNTIME POWER MANAGEMENT", report)
        self.assertIn("MSR writes: not provided", report)
        self.assertIn("Generic I/O-port access: not provided", report)
        self.assertIn("Physical-memory mapping: not provided", report)
        self.assertIn("Raw PCI configuration writes: not provided", report)
        self.assertIn("powersave performance schedutil", report)

    def test_privileged_helper_dispatches_only_validated_cpu_policy_action(self):
        import contextlib
        import io
        with patch.object(root_helper.os, "geteuid", return_value=0):
            with patch.object(root_helper.sys, "argv", [
                "root-helper.py", "set-cpufreq-policy", "0", "performance", "800000", "4800000"
            ]):
                with patch.object(root_helper, "set_cpufreq_policy", return_value={"success": True}) as setter:
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = root_helper.main()
        self.assertEqual(code, 0)
        setter.assert_called_once_with(
            "0", governor="performance", min_khz=800000, max_khz=4800000,
        )
        self.assertIn('"success": true', output.getvalue())

    def test_privileged_helper_rejects_extra_or_unrecognized_raw_operations(self):
        import contextlib
        import io
        with patch.object(root_helper.os, "geteuid", return_value=0):
            with patch.object(root_helper.sys, "argv", ["root-helper.py", "raw-msr-write", "0x1a2", "0"]):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = root_helper.main()
        self.assertEqual(code, 2)
        self.assertIn("Allowed actions", output.getvalue())

    def test_pci_runtime_power_rejects_devices_without_runtime_pm_attribute(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "0000:01:00.0").mkdir(parents=True)
            with patch.object(controls.os, "geteuid", return_value=0):
                result = controls.set_pci_runtime_power("0000:01:00.0", "auto", root=root)
            self.assertFalse(result["success"])
            self.assertIn("not exposed", result["error"].lower())


if __name__ == "__main__":
    unittest.main()
