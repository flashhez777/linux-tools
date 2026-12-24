#!/usr/bin/env python3
"""Contract tests for cross-vendor Linux GPU discovery and telemetry."""
import tempfile
from pathlib import Path
import subprocess
import unittest

import flash_gpu_control_backend as gpu


class FakeRunner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        if not self.responses:
            return subprocess.CompletedProcess(args, 127, "", "not found")
        response = self.responses.pop(0)
        return subprocess.CompletedProcess(args, response[0], response[1], response[2])


class GpuControlBackendTests(unittest.TestCase):
    def make_device(self, root, bdf, vendor, device, driver, card, hwmon=None):
        pci = root / "pci" / bdf
        pci.mkdir(parents=True)
        (pci / "vendor").write_text(vendor, encoding="utf-8")
        (pci / "device").write_text(device, encoding="utf-8")
        (pci / "class").write_text("0x030000", encoding="utf-8")
        driver_path = root / "drivers" / driver
        driver_path.mkdir(parents=True)
        (pci / "driver").symlink_to(driver_path)
        drm_card = root / "drm" / card
        drm_card.mkdir(parents=True)
        (drm_card / "device").symlink_to(pci)
        if hwmon is not None:
            monitor = pci / "hwmon" / "hwmon0"
            monitor.mkdir(parents=True)
            (monitor / "name").write_text(driver, encoding="utf-8")
            for name, value in hwmon.items():
                (monitor / name).write_text(str(value), encoding="utf-8")
        return pci

    def test_detects_nvidia_amd_and_intel_from_pci_vendor_and_class(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:01:00.0", "0x10de", "0x2684", "nvidia", "card0")
            self.make_device(root, "0000:02:00.0", "0x1002", "0x744c", "amdgpu", "card1",
                             {"power1_cap": 250000000, "power1_cap_min": 150000000,
                              "power1_cap_max": 300000000})
            intel = self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card2",
                                     {"temp1_input": 51000, "freq1_input": 800000000})
            devices = gpu.detect_gpu_devices(pci_root=root / "pci", drm_root=root / "drm")
        self.assertEqual([item["vendor"] for item in devices], ["Intel", "NVIDIA", "AMD"])
        self.assertEqual([item["drm_card"] for item in devices], ["card2", "card0", "card1"])
        self.assertEqual(devices[0]["telemetry"]["temperatures_c"], [51.0])
        self.assertEqual(devices[0]["telemetry"]["frequencies_mhz"], [800.0])
        self.assertTrue(devices[2]["controls"]["amd_power_cap"])

    def test_detects_i915_frequency_control_only_when_both_sysfs_files_are_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card0")
            card = root / "drm" / "card0"
            minimum = card / "gt_min_freq_mhz"
            maximum = card / "gt_max_freq_mhz"
            minimum.write_text("300", encoding="ascii")
            maximum.write_text("1200", encoding="ascii")
            minimum.chmod(0o660)
            maximum.chmod(0o660)
            device = gpu.detect_gpu_devices(pci_root=root / "pci", drm_root=root / "drm")[0]
            self.assertTrue(device["controls"]["intel_i915_frequency"])
            maximum.chmod(0o440)
            device = gpu.detect_gpu_devices(pci_root=root / "pci", drm_root=root / "drm")[0]
            self.assertFalse(device["controls"]["intel_i915_frequency"])

    def test_ignores_non_display_pci_devices_and_unrecognized_vendor_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci" / "0000:01:00.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x10de", encoding="utf-8")
            (pci / "device").write_text("0x1234", encoding="utf-8")
            (pci / "class").write_text("0x040300", encoding="utf-8")
            other = root / "pci" / "0000:02:00.0"
            other.mkdir(parents=True)
            (other / "vendor").write_text("0x1234", encoding="utf-8")
            (other / "device").write_text("0x5678", encoding="utf-8")
            (other / "class").write_text("0x030000", encoding="utf-8")
            result = gpu.detect_gpu_devices(pci_root=root / "pci", drm_root=root / "drm")
        self.assertEqual(result, [])

    def test_parses_nvidia_smi_csv_and_retains_unsupported_values_as_none(self):
        fields = ["index", "name", "temperature.gpu", "utilization.gpu", "memory.used"]
        output = '0, "NVIDIA RTX, Mobile", 62, 91, N/A\n'
        row = gpu.parse_nvidia_smi_csv(output, fields)[0]
        self.assertEqual(row["name"], "NVIDIA RTX, Mobile")
        self.assertIsNone(gpu._number(row["memory.used"]))
        self.assertEqual(gpu._number(row["temperature.gpu"]), 62)

    def test_parses_nvidia_powermizer_current_value_and_advertised_enum(self):
        output = """Attribute 'GPUPowerMizerMode' (host:0[gpu:0]): 1.
Valid values for 'GPUPowerMizerMode' are: 0, 1, and 2.
"""
        value = gpu.parse_nvidia_settings_attribute(output, "GPUPowerMizerMode")
        self.assertEqual(value, {"current": 1, "supported": [0, 1, 2]})
        self.assertIsNone(gpu.parse_nvidia_settings_attribute(output, "GPUUnknown"))

    def test_nvidia_smi_query_parses_telemetry_and_power_bounds(self):
        base_fields = gpu.NVIDIA_QUERY_FIELDS.split(",")
        values = ["0", "NVIDIA RTX", "580.10", "00000000:01:00.0", "P2",
                  "62", "91", "58", "4096", "8192", "2100", "8000", "95", "150", "45"]
        full_row = ",".join(values) + "\n"
        power_fields = gpu.NVIDIA_POWER_FIELDS.split(",")
        power_row = "0, 00000000:01:00.0, 150, 100, 200\n"
        runner = FakeRunner([(0, full_row, ""), (0, power_row, "")])
        rows = gpu.collect_nvidia_telemetry(runner=runner)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["temperature_c"], 62)
        self.assertEqual(rows[0]["memory_used_mib"], 4096)
        self.assertEqual(rows[0]["power_min_w"], 100)
        self.assertEqual(rows[0]["power_max_w"], 200)
        self.assertEqual(len(runner.calls), 2)
        self.assertTrue(all(call[0] == "nvidia-smi" for call in runner.calls))

    def test_nvidia_query_falls_back_to_minimal_fields_when_driver_omits_optional_telemetry(self):
        fallback = ["index", "name", "driver_version", "pci.bus_id", "pstate",
                    "temperature.gpu", "utilization.gpu", "memory.used", "memory.total"]
        row = "0, RTX legacy, 470.10, 00000000:01:00.0, P8, 41, 2, 128, 4096\n"
        runner = FakeRunner([(1, "", "unsupported field"), (0, row, "")])
        result = gpu.collect_nvidia_telemetry(runner=runner)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["memory_total_mib"], 4096)
        self.assertIsNone(result[0]["graphics_clock_mhz"])

    def test_validates_only_documented_amd_power_levels(self):
        for value in ("auto", "low", "high"):
            self.assertEqual(gpu.validate_amd_performance_level(value), value)
        for value in ("manual", "profile_peak", "turbo", "", "AUTO!"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    gpu.validate_amd_performance_level(value)

    def test_validates_gpu_power_caps_against_driver_bounds(self):
        self.assertEqual(gpu.validate_power_cap_watts("175", 100, 200), 175)
        for value, minimum, maximum in ((99, 100, 200), (201, 100, 200),
                                        (float("nan"), 100, 200), (150, 0, 200),
                                        (150, 100, 2500)):
            with self.subTest(value=value, minimum=minimum, maximum=maximum):
                with self.assertRaises(ValueError):
                    gpu.validate_power_cap_watts(value, minimum, maximum)

    def test_collect_snapshot_reports_all_vendors_even_without_nvidia_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card0")
            self.make_device(root, "0000:02:00.0", "0x1002", "0x744c", "amdgpu", "card1")
            runner = FakeRunner([(127, "", "nvidia-smi not found")])
            result = gpu.collect_snapshot(
                pci_root=root / "pci", drm_root=root / "drm", runner=runner,
            )
        self.assertEqual(result["vendors"], ["AMD", "Intel"])
        self.assertEqual(len(result["devices"]), 2)
        self.assertFalse(result["detected"] is False)


    def test_nvidia_powermizer_is_scoped_to_gpu_index_and_read_back_verified(self):
        before = """Attribute 'GPUPowerMizerMode' (host:0[gpu:1]): 1.
Valid values for 'GPUPowerMizerMode' are: 0, 1, and 2.
"""
        after = """Attribute 'GPUPowerMizerMode' (host:0[gpu:1]): 2.
Valid values for 'GPUPowerMizerMode' are: 0, 1, and 2.
"""
        runner = FakeRunner([(0, before, ""), (0, "", ""), (0, after, "")])
        result = gpu.apply_nvidia_powermizer(1, 2, runner=runner)
        self.assertEqual(result, {"previous": 1, "current": 2})
        self.assertEqual(runner.calls[0][1:3], ["-q", "[gpu:1]/GPUPowerMizerMode"])
        self.assertEqual(runner.calls[1][1:3], ["-a", "[gpu:1]/GPUPowerMizerMode=2"])
        self.assertEqual(runner.calls[2][1:3], ["-q", "[gpu:1]/GPUPowerMizerMode"])

    def test_nvidia_powermizer_rejects_unsupported_driver_modes_and_failed_readback(self):
        before = """Attribute 'GPUPowerMizerMode' (host:0[gpu:0]): 0.
Valid values for 'GPUPowerMizerMode' are: 0 and 1.
"""
        runner = FakeRunner([(0, before, "")])
        with self.assertRaises(ValueError):
            gpu.apply_nvidia_powermizer(0, 2, runner=runner)
        runner = FakeRunner([(0, before, ""), (0, "", ""), (0, before, ""), (0, "", ""), (0, before, "")])
        with self.assertRaises(OSError):
            gpu.apply_nvidia_powermizer(0, 1, runner=runner)

    def test_nvidia_power_limit_is_bounded_and_read_back_verified(self):
        runner = FakeRunner([
            (0, "150, 100, 200\\n", ""),
            (0, "", ""),
            (0, "175, 100, 200\\n", ""),
        ])
        result = gpu.apply_nvidia_power_limit(0, 175, runner=runner)
        self.assertEqual(result, {"previous": 150.0, "current": 175.0})
        self.assertEqual(runner.calls[0][1:3], ["-i", "0"])
        self.assertEqual(runner.calls[1][1:], ["-i", "0", "-pl", "175"])
        self.assertIn("--query-gpu=power.limit,power.min_limit,power.max_limit", runner.calls[2])

    def test_nvidia_power_limit_rejects_out_of_range_values_and_unverified_result(self):
        runner = FakeRunner([(0, "150, 100, 200\\n", "")])
        with self.assertRaises(ValueError):
            gpu.apply_nvidia_power_limit(0, 250, runner=runner)
        runner = FakeRunner([
            (0, "150, 100, 200\\n", ""),
            (0, "", ""),
            (0, "160, 100, 200\\n", ""),
            (0, "", ""),
            (0, "150, 100, 200\\n", ""),
        ])
        with self.assertRaises(OSError):
            gpu.apply_nvidia_power_limit(0, 175, runner=runner)

    def test_nvidia_telemetry_maps_short_and_long_pci_domain_prefixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:01:00.0", "0x10de", "0x2684", "nvidia", "card0")
            fields = gpu.NVIDIA_QUERY_FIELDS.split(",")
            values = ["0", "NVIDIA RTX", "580.10", "00000000:01:00.0", "P2",
                      "62", "91", "58", "4096", "8192", "2100", "8000", "95", "150", "45"]
            full_row = ",".join(values) + "\n"
            power_row = "0, 00000000:01:00.0, 150, 100, 200\n"
            runner = FakeRunner([(0, full_row, ""), (0, power_row, "")])
            result = gpu.collect_snapshot(
                pci_root=root / "pci", drm_root=root / "drm", runner=runner,
            )
        self.assertEqual(result["devices"][0]["telemetry"]["name"], "NVIDIA RTX")
        self.assertEqual(result["devices"][0]["telemetry"]["power_max_w"], 200)


    def test_intel_driver_inspector_reports_parameters_dwords_symbols_and_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card0")
            parameters = root / "modules" / "i915" / "parameters"
            parameters.mkdir(parents=True)
            (root / "modules" / "i915" / "version").write_text("1.6.0", encoding="utf-8")
            guc = parameters / "enable_guc"
            guc.write_text("3", encoding="utf-8")
            guc.chmod(0o400)
            fastboot = parameters / "fastboot"
            fastboot.write_text("Y", encoding="utf-8")
            fastboot.chmod(0o644)
            cmdline = root / "cmdline"
            cmdline.write_text("BOOT_IMAGE=/vmlinuz i915.enable_guc=2 xe.force_probe=1234 quiet", encoding="utf-8")
            modprobe = root / "modprobe.d"
            modprobe.mkdir()
            (modprobe / "intel.conf").write_text("options i915 enable_guc=2\n", encoding="utf-8")
            debug_card = root / "debugfs" / "card0"
            debug_card.mkdir(parents=True)
            (debug_card / "i915_engine_info").write_text("not read by inventory", encoding="utf-8")
            numbered_debug_card = root / "debugfs" / "0"
            numbered_debug_card.mkdir(parents=True)
            (numbered_debug_card / "i915_frequency_info").write_text("not read by inventory", encoding="utf-8")
            kallsyms = root / "kallsyms"
            kallsyms.write_text(
                "0000000000000000 t i915_driver_probe [i915]\n"
                "0000000000000000 T i915_driver_remove [i915]\n"
                "0000000000000000 T unrelated_function [other]\n",
                encoding="utf-8",
            )
            runner = FakeRunner([(0, "enable_guc: GuC submission/HuC selection (int)\nfastboot: Fast boot (bool)\n", "")])
            result = gpu.collect_intel_driver_inventory(
                pci_root=root / "pci", drm_root=root / "drm",
                module_root=root / "modules", proc_cmdline=cmdline,
                modprobe_dirs=[modprobe], debugfs_root=root / "debugfs",
                configfs_root=root / "configfs" / "xe", kallsyms=kallsyms,
                runner=runner,
            )
        self.assertEqual(result["modules"][0]["name"], "i915")
        values = {item["name"]: item for item in result["modules"][0]["parameters"]}
        self.assertEqual(values["enable_guc"]["dword_hex"], "0x00000003")
        self.assertFalse(values["enable_guc"]["runtime_writable"])
        self.assertTrue(values["fastboot"]["runtime_writable"])
        self.assertIn("GuC submission", values["enable_guc"]["description"])
        self.assertEqual(result["kernel_cmdline_overrides"], ["i915.enable_guc=2", "xe.force_probe=1234"])
        self.assertEqual(result["modprobe_overrides"][0]["options"], "enable_guc=2")
        self.assertEqual(result["debugfs"]["cards"][0]["entries"], ["i915_frequency_info"])
        self.assertEqual(result["debugfs"]["cards"][1]["entries"], ["i915_engine_info"])
        symbols = result["kernel_function_symbols"]["i915"]
        self.assertEqual(symbols["count"], 2)
        self.assertEqual(symbols["names"], ["i915_driver_probe", "i915_driver_remove"])
        self.assertTrue(result["policy"]["read_only"])
        self.assertFalse(result["policy"]["raw_mmio_or_register_writes"])

    def test_intel_xe_configfs_inspector_summarises_raw_dwords_without_exposing_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "configfs" / "xe" / "0000:00:02.0"
            device.mkdir(parents=True)
            (device / "survivability_mode").write_text("0", encoding="utf-8")
            (device / "engines_allowed").write_text("rcs0,bcs0", encoding="utf-8")
            (device / "ctx_restore_post_bb").write_text(
                "rcs cmd 11000001 4F100 DEADBEEF\n", encoding="ascii",
            )
            result = gpu._collect_xe_configfs(root / "configfs" / "xe")
        attrs = {item["name"]: item for item in result[0]["attributes"]}
        self.assertEqual(attrs["survivability_mode"]["value"], "0")
        self.assertEqual(attrs["engines_allowed"]["value"], "rcs0,bcs0")
        self.assertTrue(attrs["ctx_restore_post_bb"]["configured"])
        self.assertEqual(attrs["ctx_restore_post_bb"]["dword_count"], 3)
        self.assertNotIn("DEADBEEF", str(attrs["ctx_restore_post_bb"]))
        self.assertFalse(attrs["ctx_restore_post_bb"]["write_enabled"])



    def test_snapshot_does_not_run_nvidia_tools_on_intel_only_or_amd_only_systems(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card0")
            self.make_device(root, "0000:02:00.0", "0x1002", "0x744c", "amdgpu", "card1")
            runner = FakeRunner([])
            result = gpu.collect_snapshot(
                pci_root=root / "pci", drm_root=root / "drm", runner=runner,
            )
        self.assertEqual(result["vendors"], ["AMD", "Intel"])
        self.assertEqual(runner.calls, [])

    def test_snapshot_keeps_nvidia_device_visible_when_nvidia_smi_is_missing(self):
        class MissingExecutable:
            def __init__(self):
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                raise FileNotFoundError("nvidia-smi not installed")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_device(root, "0000:01:00.0", "0x10de", "0x2684", "nvidia", "card0")
            runner = MissingExecutable()
            result = gpu.collect_snapshot(
                pci_root=root / "pci", drm_root=root / "drm", runner=runner,
            )
        self.assertEqual(len(result["devices"]), 1)
        self.assertEqual(result["devices"][0]["vendor"], "NVIDIA")
        self.assertEqual(result["nvidia_telemetry"], [])
        self.assertFalse(result["devices"][0]["controls"]["nvidia_smi"])

    def test_command_timeout_is_returned_as_a_diagnostic_result(self):
        def timeout(args, **kwargs):
            raise subprocess.TimeoutExpired(args, kwargs.get("timeout", 1))

        result = gpu._run(timeout, ["nvidia-smi"], timeout=1)
        self.assertEqual(result.returncode, 124)
        self.assertIn("timed out", result.stderr.casefold())

    def test_gpu_inventory_reports_pcie_runtime_power_and_platform_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = self.make_device(root, "0000:00:02.0", "0x8086", "0x9a49", "i915", "card0")
            values = {
                "revision": "0x03",
                "subsystem_vendor": "0x17aa",
                "subsystem_device": "0x1234",
                "current_link_speed": "8.0 GT/s PCIe",
                "current_link_width": "8",
                "max_link_speed": "16.0 GT/s PCIe",
                "max_link_width": "16",
                "numa_node": "0",
                "local_cpulist": "0-7",
            }
            for name, value in values.items():
                (pci / name).write_text(value, encoding="utf-8")
            iommu = root / "iommu_groups" / "9"
            iommu.mkdir(parents=True)
            (pci / "iommu_group").symlink_to(iommu)
            power = pci / "power"
            power.mkdir()
            for name, value in {
                "control": "auto",
                "runtime_status": "suspended",
                "runtime_active_time": "125",
                "runtime_suspended_time": "875",
            }.items():
                (power / name).write_text(value, encoding="utf-8")

            devices = gpu.detect_gpu_devices(pci_root=root / "pci", drm_root=root / "drm")

        hardware = devices[0]["pci_hardware"]
        self.assertEqual(hardware["revision"], "0x03")
        self.assertEqual(hardware["subsystem_vendor"], "0x17aa")
        self.assertEqual(hardware["subsystem_device"], "0x1234")
        self.assertEqual(hardware["link"]["current_width"], 8)
        self.assertEqual(hardware["link"]["maximum_width"], 16)
        self.assertEqual(hardware["numa_node"], 0)
        self.assertEqual(hardware["local_cpulist"], "0-7")
        self.assertEqual(hardware["iommu_group"], "9")
        self.assertEqual(hardware["runtime_power"]["status"], "suspended")
        self.assertEqual(hardware["runtime_power"]["active_time_ms"], 125.0)
        self.assertEqual(hardware["runtime_power"]["suspended_time_ms"], 875.0)


if __name__ == "__main__":
    unittest.main()
