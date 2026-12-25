#!/usr/bin/env python3
"""Tests for safe Intel DRM/sysfs telemetry and Xe frequency requests."""
import importlib.util
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = ROOT / "flash_intel_kernel_backend.py"
spec = importlib.util.spec_from_file_location("flash_intel_kernel_backend", BACKEND_PATH)
backend = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(backend)


class IntelKernelBackendTests(unittest.TestCase):
    def make_freq(self, root, *, minimum=300, maximum=1000, low=200, high=1200):
        freq = root / "tile0" / "gt0" / "freq0"
        freq.mkdir(parents=True)
        for key, value in {
            "min_freq": minimum, "max_freq": maximum,
            "rpn_freq": low, "rp0_freq": high,
            "act_freq": 650, "cur_freq": 700,
        }.items():
            (freq / key).write_text(f"{value}\n", encoding="utf-8")
        (freq / "throttle").mkdir()
        (freq / "throttle" / "reasons").write_text("none\n", encoding="utf-8")
        return freq

    def test_backend_exists_and_compiles(self):
        self.assertTrue(BACKEND_PATH.is_file())
        self.assertEqual(BACKEND_PATH.open(encoding="utf-8").readline().strip(), "#!/usr/bin/python3")
        self.assertIsNotNone(spec)
        self.assertIsNotNone(backend)

    def test_xe_frequency_group_uses_documented_sysfs_attributes(self):
        with tempfile.TemporaryDirectory() as tmp:
            freq = self.make_freq(Path(tmp))
            group = backend.read_frequency_group(freq, driver="xe")
        self.assertEqual(group["actual_mhz"], 650)
        self.assertEqual(group["requested_mhz"], 700)
        self.assertEqual(group["minimum_mhz"], 300)
        self.assertEqual(group["maximum_mhz"], 1000)
        self.assertEqual(group["throttle_reasons"], "none")
        self.assertTrue(group["write_supported"])

    def test_i915_legacy_frequency_files_are_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            device = Path(tmp)
            for key, value in {
                "gt_min_freq_mhz": 300, "gt_max_freq_mhz": 1000,
                "gt_cur_freq_mhz": 650, "gt_RP0_freq_mhz": 1200,
            }.items():
                (device / key).write_text(f"{value}\n", encoding="utf-8")
            group = backend.read_i915_legacy_frequency(device)
        self.assertEqual(group["actual_mhz"], 650)
        self.assertFalse(group["write_supported"])

    def test_i915_card_level_and_gt_telemetry_paths_are_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card0"
            legacy = card / "gt_cur_freq_mhz"
            card.mkdir()
            (card / "gt_min_freq_mhz").write_text("300\n", encoding="utf-8")
            (card / "gt_max_freq_mhz").write_text("1000\n", encoding="utf-8")
            legacy.write_text("640\n", encoding="utf-8")
            (card / "gt_act_freq_mhz").write_text("620\n", encoding="utf-8")
            gt = card / "gt" / "gt0"
            gt.mkdir(parents=True)
            (gt / "rps_cur_freq_mhz").write_text("700\n", encoding="utf-8")
            (gt / "rps_act_freq_mhz").write_text("680\n", encoding="utf-8")
            (gt / "rc6_residency_ms").write_text("12345\n", encoding="utf-8")
            result = backend.read_i915_legacy_frequency(card)
        self.assertEqual(result["requested_mhz"], 700)
        self.assertEqual(result["actual_mhz"], 680)
        self.assertEqual(result["rc6_residency_ms"], 12345)
        self.assertFalse(result["write_supported"])

    def test_i915_legacy_frequency_detects_writable_bounded_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card0"
            card.mkdir()
            for key, value in {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 1000,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
                "gt_boost_freq_mhz": 900,
                "gt_rc6_enable": 1,
            }.items():
                path = card / key
                path.write_text(f"{value}\n", encoding="utf-8")
                path.chmod(0o644)
            result = backend.read_i915_legacy_frequency(card)
        self.assertTrue(result["write_supported"])
        self.assertEqual(result["minimum_cap_mhz"], 200)
        self.assertEqual(result["maximum_cap_mhz"], 1200)
        self.assertEqual(result["boost_mhz"], 900)
        self.assertEqual(result["rc6_enabled"], 1)
        self.assertTrue(result["rc6_write_supported"])

    def test_i915_automatic_policy_uses_kernel_reported_default_frequency_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card0"
            defaults = card / "gt" / "gt0" / "defaults"
            defaults.mkdir(parents=True)
            for key, value in {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 1000,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
            }.items():
                (card / key).write_text(f"{value}\n", encoding="utf-8")
            (defaults / "rps_min_freq_mhz").write_text("350\n", encoding="ascii")
            (defaults / "rps_max_freq_mhz").write_text("1100\n", encoding="ascii")
            result = backend.read_i915_legacy_frequency(card)
        self.assertEqual(result["default_minimum_mhz"], 350)
        self.assertEqual(result["default_maximum_mhz"], 1100)

    def test_i915_frequency_controls_are_not_marked_writable_when_sysfs_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card0"
            card.mkdir()
            for key, value in {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 1000,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
            }.items():
                path = card / key
                path.write_text(f"{value}\n", encoding="utf-8")
                path.chmod(0o444)
            result = backend.read_i915_legacy_frequency(card)
        self.assertFalse(result["write_supported"])


    def test_i915_frequency_request_is_bounded_and_readback_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n", encoding="ascii")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            card = root / "drm" / "card0"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            for key, value in {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 900,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
                "gt_boost_freq_mhz": 800,
            }.items():
                path = card / key
                path.write_text(f"{value}\n", encoding="ascii")
                path.chmod(0o644)
            result = backend.apply_i915_frequency_limits(
                card, 600, 1100, boost=1100,
            )
            self.assertEqual(result["minimum_mhz"], 600)
            self.assertEqual(result["maximum_mhz"], 1100)
            self.assertEqual(result["boost_mhz"], 1100)
            self.assertEqual((card / "gt_min_freq_mhz").read_text().strip(), "600")
            with self.assertRaises(ValueError):
                backend.apply_i915_frequency_limits(card, 100, 1100)
            with self.assertRaises(ValueError):
                backend.apply_i915_frequency_limits(card, 800, 700)

    def test_i915_boost_write_failure_restores_previous_min_max_and_boost(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n", encoding="ascii")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            card = root / "drm" / "card0"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            original_values = {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 900,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
                "gt_boost_freq_mhz": 800,
            }
            for key, value in original_values.items():
                path = card / key
                path.write_text(f"{value}\n", encoding="ascii")
                path.chmod(0o644)

            original_write = backend._write_int

            def failing_boost_write(path, value):
                if path.name == "gt_boost_freq_mhz" and value == 1100:
                    raise OSError("synthetic boost write failure")
                return original_write(path, value)

            with mock.patch.object(backend, "_write_int", side_effect=failing_boost_write):
                with self.assertRaises(OSError):
                    backend.apply_i915_frequency_limits(card, 600, 1100, boost=1100)

            self.assertEqual((card / "gt_min_freq_mhz").read_text().strip(), "300")
            self.assertEqual((card / "gt_max_freq_mhz").read_text().strip(), "900")
            self.assertEqual((card / "gt_boost_freq_mhz").read_text().strip(), "800")


    def test_i915_frequency_write_is_restricted_to_bound_intel_i915_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "pci" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x10de\n", encoding="ascii")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/nvidia")
            card = root / "drm" / "card0"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            for key, value in {
                "gt_min_freq_mhz": 300,
                "gt_max_freq_mhz": 900,
                "gt_RPn_freq_mhz": 200,
                "gt_RP0_freq_mhz": 1200,
            }.items():
                path = card / key
                path.write_text(f"{value}\n", encoding="ascii")
                path.chmod(0o644)
            with self.assertRaises(ValueError):
                backend.resolve_i915_card_path("card0", root / "drm")


    def test_parse_fdinfo_extracts_engine_and_memory_metrics(self):
        parsed = backend.parse_fdinfo(
            "drm-driver: i915\n"
            "drm-pdev: 0000:00:02.0\n"
            "drm-client-id: 7\n"
            "drm-client-name: firefox\n"
            "drm-engine-render: 250000000 ns\n"
            "drm-engine-video: 125000000 ns\n"
            "drm-resident-system: 64 MiB\n"
            "drm-total-system: 96 MiB\n"
        )
        self.assertEqual(parsed["driver"], "i915")
        self.assertEqual(parsed["client_id"], "7")
        self.assertEqual(parsed["engines_ms"]["render"], 250.0)
        self.assertEqual(parsed["engines_ms"]["video"], 125.0)
        self.assertEqual(parsed["memory_mib"]["resident-system"], 64.0)
        self.assertEqual(parsed["memory_mib"]["total-system"], 96.0)

    def test_collect_snapshot_reports_intel_devices_and_runtime_power(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            drm = root / "drm"
            pci = root / "pci" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n", encoding="utf-8")
            (pci / "device").write_text("0x9a49\n", encoding="utf-8")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            power = pci / "power"
            power.mkdir()
            (power / "runtime_status").write_text("active\n", encoding="utf-8")
            card = drm / "card0"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            snapshot = backend.collect_snapshot(
                drm_root=drm, proc_root=root / "proc", hwmon_root=root / "hwmon"
            )
        self.assertEqual(snapshot["devices"][0]["driver"], "i915")
        self.assertEqual(snapshot["devices"][0]["runtime_power"]["status"], "active")

    def test_frequency_requests_validate_documented_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            freq = self.make_freq(Path(tmp))
            result = backend.apply_frequency_limits(freq, 400, 900)
            self.assertEqual(result["minimum_mhz"], 400)
            self.assertEqual(result["maximum_mhz"], 900)
            with self.assertRaises(ValueError):
                backend.apply_frequency_limits(freq, 100, 900)
            fixed = backend.apply_frequency_limits(freq, 500, 500)
            self.assertEqual(fixed["minimum_mhz"], 500)
            self.assertEqual(fixed["maximum_mhz"], 500)
            with self.assertRaises(ValueError):
                backend.apply_frequency_limits(freq, 600, 500)
            with self.assertRaises(ValueError):
                backend.apply_frequency_limits(freq, 400, 1300)

    def test_frequency_limit_update_uses_safe_order_when_raising_minimum(self):
        with tempfile.TemporaryDirectory() as tmp:
            freq = self.make_freq(Path(tmp), minimum=300, maximum=800)
            calls = []
            original = backend._write_int
            def record(path, value):
                calls.append((Path(path).name, value))
                original(path, value)
            backend._write_int = record
            try:
                backend.apply_frequency_limits(freq, 900, 1100)
            finally:
                backend._write_int = original
        self.assertEqual(calls[:2], [("max_freq", 1100), ("min_freq", 900)])

    def test_i915_or_unknown_paths_cannot_be_written_by_frequency_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            device = Path(tmp)
            for key, value in {
                "gt_min_freq_mhz": 300, "gt_max_freq_mhz": 1000,
                "gt_RPn_freq_mhz": 200, "gt_RP0_freq_mhz": 1200,
            }.items():
                (device / key).write_text(f"{value}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                backend.apply_frequency_limits(device, 400, 900)

    def test_collect_backlights_reports_physical_panel_brightness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            panel = root / "intel_backlight"
            panel.mkdir()
            (panel / "type").write_text("raw\n", encoding="utf-8")
            (panel / "brightness").write_text("400\n", encoding="utf-8")
            (panel / "actual_brightness").write_text("390\n", encoding="utf-8")
            (panel / "max_brightness").write_text("1000\n", encoding="utf-8")
            devices = backend.collect_backlights(root)
        self.assertEqual(devices[0]["name"], "intel_backlight")
        self.assertEqual(devices[0]["percent"], 40.0)
        self.assertEqual(devices[0]["actual_brightness"], 390)

    def test_apply_backlight_validates_range_and_writes_only_named_device(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            panel = root / "intel_backlight"
            panel.mkdir()
            (panel / "brightness").write_text("400\n", encoding="utf-8")
            (panel / "max_brightness").write_text("1000\n", encoding="utf-8")
            result = backend.apply_backlight("intel_backlight", 750, root)
            self.assertEqual(result, {"brightness": 750, "maximum": 1000})
            for invalid_name in ("../device", ".", ".."):
                with self.subTest(device=invalid_name):
                    with self.assertRaises(ValueError):
                        backend.apply_backlight(invalid_name, 10, root)
            with self.assertRaises(ValueError):
                backend.apply_backlight("intel_backlight", 1001, root)

    def test_frequency_limits_roll_back_when_kernel_does_not_accept_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            freq = self.make_freq(Path(tmp), minimum=300, maximum=1000)
            original = backend._write_int
            def reject_maximum(path, value):
                if Path(path).name == "max_freq":
                    return
                original(path, value)
            backend._write_int = reject_maximum
            try:
                with self.assertRaises(OSError):
                    backend.apply_frequency_limits(freq, 400, 900)
            finally:
                backend._write_int = original
            self.assertEqual(backend.read_int(freq / "min_freq"), 300)
            self.assertEqual(backend.read_int(freq / "max_freq"), 1000)
    def test_device_discovery_ignores_drm_connector_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            drm = root / "drm"
            pci = root / "pci" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n", encoding="utf-8")
            (pci / "device").write_text("0x9a49\n", encoding="utf-8")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            for name in ("card0", "card0-DP-1"):
                card = drm / name
                card.mkdir(parents=True)
                (card / "device").symlink_to(pci)
            devices = backend.discover_devices(drm)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["card"], "card0")
    def test_backlight_value_is_restored_if_kernel_rejects_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            panel = root / "intel_backlight"
            panel.mkdir()
            (panel / "brightness").write_text("400\n", encoding="utf-8")
            (panel / "max_brightness").write_text("1000\n", encoding="utf-8")
            original = backend._write_int
            def reject_brightness(path, value):
                if Path(path).name == "brightness":
                    return
                original(path, value)
            backend._write_int = reject_brightness
            try:
                with self.assertRaises(OSError):
                    backend.apply_backlight("intel_backlight", 750, root)
            finally:
                backend._write_int = original
            self.assertEqual(backend.read_int(panel / "brightness"), 400)
    def test_collect_power_reads_gpu_hwmon_power_and_energy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hwmon = root / "hwmon0"
            hwmon.mkdir()
            (hwmon / "name").write_text("i915\n", encoding="utf-8")
            (hwmon / "power1_input").write_text("12500000\n", encoding="utf-8")
            (hwmon / "power1_label").write_text("GPU package\n", encoding="utf-8")
            (hwmon / "energy1_input").write_text("75000000\n", encoding="utf-8")
            readings = backend.collect_power(root)
        self.assertEqual(readings[0]["label"], "GPU package")
        self.assertEqual(readings[0]["watts"], 12.5)
        self.assertEqual(readings[1]["joules"], 75.0)


    def test_system_inventory_redacts_identifiers_and_uses_only_fixed_read_only_commands(self):
        from types import SimpleNamespace
        calls = []
        def which(name):
            return f"/usr/bin/{name}"
        def fake_run(argv, **kwargs):
            calls.append((argv, kwargs))
            output = (
                "System Information\n"
                "Serial Number: PRIVATE-SERIAL\n"
                "UUID: PRIVATE-UUID\n"
                "link/ether aa:bb:cc:dd:ee:ff\n"
            )
            return SimpleNamespace(returncode=0, stdout=output, stderr="")
        report = backend.collect_system_inventory(
            command_runner=fake_run, which_fn=which,
        )
        rendered = " ".join(
            str(section.get("output", "")) for section in report["sections"].values()
        )
        self.assertNotIn("PRIVATE-SERIAL", rendered)
        self.assertNotIn("PRIVATE-UUID", rendered)
        self.assertNotIn("aa:bb:cc:dd:ee:ff", rendered)
        self.assertTrue(calls)
        self.assertTrue(all(call[1]["shell"] is False for call in calls))
        self.assertTrue(all(call[1]["timeout"] <= 30 for call in calls))
        self.assertTrue(all(call[0][0].startswith("/usr/bin/") for call in calls))

    def test_system_inventory_records_missing_tools_without_failing(self):
        report = backend.collect_system_inventory(
            command_runner=lambda *args, **kwargs: None,
            which_fn=lambda _name: None,
        )
        self.assertIn("os", report)
        self.assertTrue(report["sections"])
        self.assertTrue(all(
            section["status"] == "not-installed"
            for section in report["sections"].values()
        ))


    def test_amd_performance_level_is_limited_to_supported_driver_modes_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "pci" / "0000:03:00.0"
            device.mkdir(parents=True)
            attribute = device / "power_dpm_force_performance_level"
            attribute.write_text("auto\n", encoding="ascii")
            result = backend.apply_amd_performance_level(attribute, "high")
            self.assertEqual(result, {"previous": "auto", "current": "high"})
            self.assertEqual(attribute.read_text(encoding="ascii").strip(), "high")
            with self.assertRaises(ValueError):
                backend.apply_amd_performance_level(attribute, "manual")

    def test_amd_performance_level_restores_previous_value_when_readback_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            attribute = Path(tmp) / "power_dpm_force_performance_level"
            attribute.write_text("auto\n", encoding="ascii")
            original_writer = backend._write_text
            backend._write_text = lambda path, value: None
            try:
                with self.assertRaises(OSError):
                    backend.apply_amd_performance_level(attribute, "low")
            finally:
                backend._write_text = original_writer

    def test_amd_performance_level_resolver_requires_amdgpu_and_amd_vendor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "pci" / "0000:03:00.0"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x1002\n", encoding="ascii")
            (device / "power_dpm_force_performance_level").write_text("auto\n", encoding="ascii")
            driver = root / "drivers" / "amdgpu"
            driver.mkdir(parents=True)
            (device / "driver").symlink_to(driver)
            path = backend.resolve_amd_performance_path("0000:03:00.0", root / "pci")
            self.assertEqual(path, device / "power_dpm_force_performance_level")
            (device / "vendor").write_text("0x8086\n", encoding="ascii")
            with self.assertRaises(ValueError):
                backend.resolve_amd_performance_path("0000:03:00.0", root / "pci")



    def test_amd_power_cap_resolver_and_write_enforce_driver_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "pci" / "0000:03:00.0"
            hwmon = device / "hwmon" / "hwmon0"
            hwmon.mkdir(parents=True)
            (device / "vendor").write_text("0x1002\n", encoding="ascii")
            driver = root / "drivers" / "amdgpu"
            driver.mkdir(parents=True)
            (device / "driver").symlink_to(driver)
            (hwmon / "power1_cap").write_text("150000000\n", encoding="ascii")
            (hwmon / "power1_cap_min").write_text("100000000\n", encoding="ascii")
            (hwmon / "power1_cap_max").write_text("200000000\n", encoding="ascii")
            paths = backend.resolve_amd_power_cap_paths("0000:03:00.0", root / "pci")
            result = backend.apply_amd_power_cap(paths[0], paths[1], paths[2], 175)
            self.assertEqual(result, {"previous_w": 150.0, "current_w": 175.0})
            self.assertEqual((hwmon / "power1_cap").read_text().strip(), "175000000")
            with self.assertRaises(ValueError):
                backend.apply_amd_power_cap(paths[0], paths[1], paths[2], 201)

    def test_amd_power_cap_resolver_rejects_non_amdgpu_and_unbounded_hwmon(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "pci" / "0000:03:00.0"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x1002\n", encoding="ascii")
            driver = root / "drivers" / "radeon"
            driver.mkdir(parents=True)
            (device / "driver").symlink_to(driver)
            with self.assertRaises(ValueError):
                backend.resolve_amd_power_cap_paths("0000:03:00.0", root / "pci")
            with self.assertRaises(ValueError):
                backend.resolve_amd_power_cap_paths("../unsafe", root / "pci")


    def test_nvidia_power_limit_helper_reads_bounds_sets_and_verifies(self):
        class Runner:
            def __init__(self):
                self.responses = [
                    (0, "150, 100, 200\n", ""),
                    (0, "", ""),
                    (0, "175, 100, 200\n", ""),
                ]
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                code, stdout, stderr = self.responses.pop(0)
                return subprocess.CompletedProcess(args, code, stdout, stderr)

        runner = Runner()
        result = backend.apply_nvidia_power_limit(
            0, 175, binary="/fake/nvidia-smi", runner=runner,
        )
        self.assertEqual(result, {"previous_w": 150.0, "current_w": 175.0})
        self.assertIn("--query-gpu=power.limit,power.min_limit,power.max_limit", runner.calls[0])
        self.assertEqual(runner.calls[1][1:], ["-i", "0", "-pl", "175"])
        self.assertIn("--query-gpu=power.limit,power.min_limit,power.max_limit", runner.calls[2])

    def test_nvidia_power_limit_helper_rejects_out_of_range_before_writing(self):
        class Runner:
            def __init__(self):
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                return subprocess.CompletedProcess(args, 0, "150, 100, 200\n", "")

        runner = Runner()
        with self.assertRaises(ValueError):
            backend.apply_nvidia_power_limit(
                0, 250, binary="/fake/nvidia-smi", runner=runner,
            )
        self.assertEqual(len(runner.calls), 1)

    def test_nvidia_power_limit_helper_rolls_back_after_driver_readback_mismatch(self):
        class Runner:
            def __init__(self):
                self.responses = [
                    (0, "150, 100, 200\n", ""),
                    (0, "", ""),
                    (0, "160, 100, 200\n", ""),
                    (0, "", ""),
                    (0, "150, 100, 200\n", ""),
                ]
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                code, stdout, stderr = self.responses.pop(0)
                return subprocess.CompletedProcess(args, code, stdout, stderr)

        runner = Runner()
        with self.assertRaises(OSError):
            backend.apply_nvidia_power_limit(
                0, 175, binary="/fake/nvidia-smi", runner=runner,
            )
        self.assertEqual(runner.calls[1][1:], ["-i", "0", "-pl", "175"])
        self.assertEqual(runner.calls[3][1:], ["-i", "0", "-pl", "150"])


    def test_virtual_display_snapshot_detects_eVDI_outputs_and_vkms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "modules"
            (modules / "evdi").mkdir(parents=True)
            (modules / "vkms").mkdir()
            evdi_root = root / "devices" / "evdi"
            evdi_root.mkdir(parents=True)
            (evdi_root / "count").write_text("2\n", encoding="ascii")
            (evdi_root / "version").write_text("1.14.8\n", encoding="ascii")
            drm = root / "drm"
            connector = drm / "card1-DVI-I-1-1"
            (connector / "device").mkdir(parents=True)
            driver = root / "drivers" / "evdi"
            driver.mkdir(parents=True)
            (connector / "device" / "driver").symlink_to(driver)
            (connector / "status").write_text("connected\n", encoding="ascii")
            (connector / "modes").write_text("1920x1080\n1280x720\n", encoding="ascii")
            snapshot = backend.collect_virtual_display_snapshot(
                drm_root=drm,
                sys_devices_root=root / "devices",
                module_root=modules,
                modules_root=root / "lib" / "modules",
            )
        evdi = snapshot["providers"]["evdi"]
        self.assertTrue(evdi["module_loaded"])
        self.assertTrue(evdi["module_available"])
        self.assertEqual(evdi["device_count"], 2)
        self.assertEqual(evdi["outputs"][0]["connector"], "DVI-I-1-1")
        self.assertEqual(evdi["outputs"][0]["modes"], "1920x1080, 1280x720")
        self.assertTrue(snapshot["providers"]["vkms"]["module_loaded"])
        self.assertIn("headless", snapshot["providers"]["vkms"]["role"])

    def test_configure_evdi_persists_boot_count_and_adds_only_missing_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module_root = root / "module"
            (module_root / "evdi").mkdir(parents=True)
            evdi_root = root / "devices" / "evdi"
            evdi_root.mkdir(parents=True)
            count_file = evdi_root / "count"
            count_file.write_text("1\n", encoding="ascii")
            add_file = evdi_root / "add"
            add_file.write_text("", encoding="ascii")
            modprobe_dir = root / "etc" / "modprobe.d"
            modules_dir = root / "etc" / "modules-load.d"
            writes = []

            def simulate_sysfs_write(path, value):
                writes.append((Path(path).name, value))
                if Path(path).name == "add":
                    current = int(count_file.read_text().strip())
                    count_file.write_text(str(current + int(value)) + "\n", encoding="ascii")
                else:
                    Path(path).write_text(value + "\n", encoding="ascii")

            result = backend.configure_evdi_virtual_displays(
                3,
                persist=True,
                modprobe_config=modprobe_dir / "flash-intel-evdi.conf",
                modules_load_config=modules_dir / "flash-intel-evdi.conf",
                evdi_root=evdi_root,
                module_root=module_root,
                writer=simulate_sysfs_write,
                modprobe_binary="/usr/sbin/modprobe",
            )
            modprobe_text = (modprobe_dir / "flash-intel-evdi.conf").read_text(encoding="ascii")
            modules_text = (modules_dir / "flash-intel-evdi.conf").read_text(encoding="ascii")
        self.assertEqual(result["configured_count"], 3)
        self.assertEqual(result["current_count"], 3)
        self.assertEqual(result["added_now"], 2)
        self.assertTrue(result["persistent"])
        self.assertIn("initial_device_count=3", modprobe_text)
        self.assertIn("softdep evdi pre:", modprobe_text)
        self.assertIn("evdi\n", modules_text)
        self.assertEqual(writes, [("add", "2")])

    def test_configure_evdi_rejects_out_of_range_count_before_any_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                backend.configure_evdi_virtual_displays(
                    99,
                    modprobe_config=root / "modprobe" / "flash-intel-evdi.conf",
                    modules_load_config=root / "modules" / "flash-intel-evdi.conf",
                    evdi_root=root / "devices" / "evdi",
                    module_root=root / "module",
                    modprobe_binary="/usr/sbin/modprobe",
                )
            self.assertFalse((root / "modprobe").exists())

    def test_evdi_configuration_refuses_to_overwrite_unmanaged_admin_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modprobe = root / "modprobe.d" / "flash-intel-evdi.conf"
            modprobe.parent.mkdir()
            modprobe.write_text("options evdi initial_device_count=7\n", encoding="ascii")
            with self.assertRaises(OSError):
                backend.configure_evdi_virtual_displays(
                    2,
                    modprobe_config=modprobe,
                    modules_load_config=root / "modules-load.d" / "flash-intel-evdi.conf",
                    evdi_root=root / "devices" / "evdi",
                    module_root=root / "module",
                    modprobe_binary="/usr/sbin/modprobe",
                )
            self.assertEqual(modprobe.read_text(encoding="ascii"), "options evdi initial_device_count=7\n")

    def test_disable_evdi_persistence_removes_only_flash_owned_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modprobe = root / "modprobe.d" / "flash-intel-evdi.conf"
            modules = root / "modules-load.d" / "flash-intel-evdi.conf"
            modprobe.parent.mkdir()
            modules.parent.mkdir()
            modprobe.write_text(
                backend.EVDI_CONFIG_MARKER + "\noptions evdi initial_device_count=2\n",
                encoding="ascii",
            )
            modules.write_text(backend.EVDI_CONFIG_MARKER + "\nevdi\n", encoding="ascii")
            result = backend.disable_evdi_persistence(
                modprobe_config=modprobe,
                modules_load_config=modules,
            )
        self.assertFalse(modprobe.exists())
        self.assertFalse(modules.exists())
        self.assertEqual(len(result["removed"]), 2)
        self.assertIn("not unloaded", result["note"])


    def _make_user_restore_profile(self, home: Path, payload: dict) -> Path:
        import json
        config_parent = home / ".config"
        config_dir = config_parent / "flash-intel-color"
        config_dir.mkdir(parents=True)
        config_parent.chmod(0o755)
        config_dir.chmod(0o700)
        profile = config_dir / backend.RESTORE_PROFILE_NAME
        profile.write_text(json.dumps(payload), encoding="utf-8")
        profile.chmod(0o600)
        return profile

    def _make_i915_restore_device(self, drm_root: Path, pci_root: Path, pci_address: str):
        pci = pci_root / pci_address
        pci.mkdir(parents=True)
        (pci / "vendor").write_text("0x8086\n", encoding="ascii")
        (pci / "device").write_text("0x9a49\n", encoding="ascii")
        driver_path = pci_root.parent / "drivers" / "i915"
        driver_path.mkdir(parents=True, exist_ok=True)
        (pci / "driver").symlink_to(driver_path)
        card = drm_root / "card0"
        card.mkdir(parents=True)
        (card / "device").symlink_to(pci)
        for key, value in {
            "gt_min_freq_mhz": 300,
            "gt_max_freq_mhz": 1000,
            "gt_RPn_freq_mhz": 200,
            "gt_RPe_freq_mhz": 600,
            "gt_RP0_freq_mhz": 1200,
            "gt_boost_freq_mhz": 900,
        }.items():
            attribute = card / key
            attribute.write_text(f"{value}\n", encoding="ascii")
            attribute.chmod(0o644)
        return card

    def test_boot_restore_applies_saved_i915_frequency_by_pci_identity_and_backlight(self):
        import json
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home" / "desktop"
            home.mkdir(parents=True)
            home.chmod(0o755)
            profile = self._make_user_restore_profile(home, {
                "version": 1,
                "intel_frequencies": [{
                    "pci_address": "0000:00:02.0",
                    "driver": "i915",
                    "minimum_mhz": 500,
                    "maximum_mhz": 1100,
                    "boost_mhz": 1000,
                }],
                "backlights": {"intel_backlight": 750},
            })
            drm_root = root / "sys" / "class" / "drm"
            drm_root.mkdir(parents=True)
            card = self._make_i915_restore_device(
                drm_root, root / "sys" / "bus" / "pci" / "devices", "0000:00:02.0"
            )
            backlights = root / "sys" / "class" / "backlight" / "intel_backlight"
            backlights.mkdir(parents=True)
            (backlights / "brightness").write_text("350\n", encoding="ascii")
            (backlights / "max_brightness").write_text("1000\n", encoding="ascii")
            account = SimpleNamespace(pw_uid=__import__("os").getuid(), pw_dir=str(home))
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                result = backend.restore_user_hardware_profiles(
                    "desktop", drm_root=drm_root,
                    backlight_root=backlights.parent,
                    attempts=1, retry_interval=0,
                )
            self.assertEqual(result["status"], "restored", result)
            self.assertEqual(backend.read_int(card / "gt_min_freq_mhz"), 500)
            self.assertEqual(backend.read_int(card / "gt_max_freq_mhz"), 1100)
            self.assertEqual(backend.read_int(card / "gt_boost_freq_mhz"), 1000)
            self.assertEqual(backend.read_int(backlights / "brightness"), 750)
            self.assertEqual(profile.stat().st_mode & 0o777, 0o600)

    def test_boot_restore_matches_xe_tiles_and_does_not_depend_on_drm_card_number(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home" / "desktop"
            home.mkdir(parents=True)
            home.chmod(0o755)
            self._make_user_restore_profile(home, {
                "version": 1,
                "intel_frequencies": [{
                    "pci_address": "0000:00:02.0",
                    "driver": "xe",
                    "groups": {
                        "tile0/gt0": {"minimum_mhz": 450, "maximum_mhz": 1050}
                    },
                }],
                "backlights": {},
            })
            drm_root = root / "sys" / "class" / "drm"
            drm_root.mkdir(parents=True)
            pci = root / "sys" / "bus" / "pci" / "devices" / "0000:00:02.0"
            pci.mkdir(parents=True)
            (pci / "vendor").write_text("0x8086\n", encoding="ascii")
            (pci / "device").write_text("0x56a0\n", encoding="ascii")
            driver_path = pci.parent.parent / "drivers" / "xe"
            driver_path.mkdir(parents=True, exist_ok=True)
            (pci / "driver").symlink_to(driver_path)
            freq = self.make_freq(pci)
            card = drm_root / "card7"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            account = SimpleNamespace(pw_uid=__import__("os").getuid(), pw_dir=str(home))
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                result = backend.restore_user_hardware_profiles(
                    "desktop", drm_root=drm_root,
                    backlight_root=root / "sys" / "class" / "backlight",
                    attempts=1, retry_interval=0,
                )
            self.assertEqual(result["status"], "restored")
            self.assertEqual(backend.read_int(freq / "min_freq"), 450)
            self.assertEqual(backend.read_int(freq / "max_freq"), 1050)

    def test_boot_restore_rejects_symlink_and_group_writable_profile_files(self):
        import json
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home" / "desktop"
            home.mkdir(parents=True)
            home.chmod(0o755)
            profile = self._make_user_restore_profile(home, {
                "version": 1, "intel_frequencies": [], "backlights": {},
            })
            account = SimpleNamespace(pw_uid=__import__("os").getuid(), pw_dir=str(home))
            target = root / "target.json"
            target.write_text(json.dumps({"version": 1, "intel_frequencies": [], "backlights": {}}))
            profile.unlink()
            profile.symlink_to(target)
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                with self.assertRaises(PermissionError):
                    backend.restore_user_hardware_profiles(
                        "desktop", attempts=1, retry_interval=0,
                    )
            profile.unlink()
            profile.write_text(json.dumps({"version": 1, "intel_frequencies": [], "backlights": {}}))
            profile.chmod(0o664)
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                with self.assertRaises(PermissionError):
                    backend.restore_user_hardware_profiles(
                        "desktop", attempts=1, retry_interval=0,
                    )

    def test_boot_restore_reports_missing_profile_without_failing_first_boot(self):
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home" / "desktop"
            home.mkdir(parents=True)
            home.chmod(0o755)
            account = SimpleNamespace(pw_uid=__import__("os").getuid(), pw_dir=str(home))
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                result = backend.restore_user_hardware_profiles(
                    "desktop", attempts=1, retry_interval=0,
                )
        self.assertEqual(result["status"], "no-saved-hardware-settings")

    def test_restore_profile_rejects_invalid_frequency_ranges_and_unknown_fields(self):
        import json
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home" / "desktop"
            home.mkdir(parents=True)
            home.chmod(0o755)
            profile = self._make_user_restore_profile(home, {
                "version": 1,
                "unexpected": True,
                "intel_frequencies": [],
                "backlights": {},
            })
            account = SimpleNamespace(pw_uid=__import__("os").getuid(), pw_dir=str(home))
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                with self.assertRaises(ValueError):
                    backend.restore_user_hardware_profiles("desktop", attempts=1, retry_interval=0)
            profile.write_text(json.dumps({
                "version": 1,
                "intel_frequencies": [{
                    "pci_address": "0000:00:02.0", "driver": "i915",
                    "minimum_mhz": 1200, "maximum_mhz": 1200, "boost_mhz": None,
                }],
                "backlights": {},
            }), encoding="utf-8")
            profile.chmod(0o600)
            with mock.patch.object(backend.pwd, "getpwnam", return_value=account):
                with self.assertRaises(ValueError):
                    backend.restore_user_hardware_profiles("desktop", attempts=1, retry_interval=0)


    def test_partial_boot_restore_is_reported_but_does_not_fail_service_start(self):
        with mock.patch.object(backend.os, "geteuid", return_value=0), \
             mock.patch.object(backend, "restore_user_hardware_profiles", return_value={
                 "user": "desktop",
                 "status": "partial",
                 "results": [{"status": "interface-read-only", "detail": "kernel exposes read-only controls"}],
             }):
            result = backend.main(["restore-user-profiles", "--user", "desktop"])
        self.assertEqual(result, 0)



    def test_intel_runtime_power_control_can_forbid_and_restore_runtime_pm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "0000:00:02.0"
            (device / "power").mkdir(parents=True)
            (device / "vendor").write_text("0x8086\n", encoding="ascii")
            (device / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            control = device / "power" / "control"
            control.write_text("auto\n", encoding="ascii")

            applied = backend.apply_runtime_power_control(
                "0000:00:02.0", "on", pci_root=root,
            )
            restored = backend.apply_runtime_power_control(
                "0000:00:02.0", "auto", pci_root=root,
            )

            self.assertEqual(applied, {"previous": "auto", "current": "on"})
            self.assertEqual(restored, {"previous": "on", "current": "auto"})
            self.assertEqual(control.read_text(encoding="ascii").strip(), "auto")

    def test_i915_rc6_control_is_driver_and_device_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pci = root / "0000:00:02.0"
            pci.mkdir()
            (pci / "vendor").write_text("0x8086\n", encoding="ascii")
            (pci / "driver").symlink_to("/sys/bus/pci/drivers/i915")
            card = root / "drm" / "card0"
            card.mkdir(parents=True)
            (card / "device").symlink_to(pci)
            rc6 = card / "gt_rc6_enable"
            rc6.write_text("7\n", encoding="ascii")
            rc6.chmod(0o644)

            result = backend.apply_i915_rc6_enabled(card, 0)
            self.assertEqual(result, {"previous": 7, "current": 0})
            self.assertEqual(rc6.read_text(encoding="ascii").strip(), "0")
            with self.assertRaises(ValueError):
                backend.apply_i915_rc6_enabled(card, 8)

if __name__ == "__main__":
    unittest.main()
