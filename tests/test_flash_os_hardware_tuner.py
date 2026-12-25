#!/usr/bin/env python3
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash_os_hardware_tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_os_hardware_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class HardwareTunerTests(unittest.TestCase):
    def write(self, root: Path, relative: str, value: str) -> Path:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding="ascii")
        return target

    def disk(self, root: Path, name: str, rotational: int | None, scheduler: str, read_ahead: int = 128) -> None:
        if rotational is not None:
            self.write(root, f"block/{name}/queue/rotational", str(rotational))
        self.write(root, f"block/{name}/queue/scheduler", scheduler)
        self.write(root, f"block/{name}/queue/read_ahead_kb", str(read_ahead))
        self.write(root, f"block/{name}/size", "1048576")

    @staticmethod
    def kernel_write(path: Path, value: str) -> bool:
        if path.name == "scheduler":
            _current, choices = MODULE.parse_choice_list(path.read_text(encoding="ascii"))
            if value not in choices:
                return False
            path.write_text(" ".join(f"[{choice}]" if choice == value else choice for choice in choices), encoding="ascii")
            return True
        try:
            path.write_text(value, encoding="ascii")
            return path.read_text(encoding="ascii").strip() == value
        except OSError:
            return False

    def test_discovers_whole_devices_and_excludes_partitions_and_pseudo_devices(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.disk(root, "nvme0n1", 0, "[none] mq-deadline")
            self.disk(root, "sda", 1, "none [mq-deadline] bfq")
            self.disk(root, "sda1", 1, "[bfq]")
            self.disk(root, "loop0", 0, "[none]")
            found = MODULE.discover_storage(root)
        self.assertEqual([item["device"] for item in found], ["nvme0n1", "sda"])
        self.assertEqual(found[1]["scheduler"], "mq-deadline")

    def test_planner_only_selects_kernel_advertised_schedulers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.disk(root, "nvme0n1", 0, "[kyber] mq-deadline")
            self.disk(root, "sda", 1, "[none] bfq")
            targets = {item["key"]: item["target"] for item in MODULE.build_storage_plan("gaming", root)["targets"]}
        self.assertEqual(targets["storage:nvme0n1:scheduler"], "mq-deadline")
        self.assertEqual(targets["storage:sda:scheduler"], "bfq")

    def test_unknown_rotational_state_does_not_assume_nvme(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write(root, "block/vda/queue/scheduler", "[none] mq-deadline")
            self.write(root, "block/vda/queue/read_ahead_kb", "128")
            plan = MODULE.build_storage_plan("gaming", root)
        target = next(item["target"] for item in plan["targets"] if item["kind"] == "scheduler")
        self.assertEqual(target, "mq-deadline")

    def test_profile_read_ahead_targets_are_bounded(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.disk(root, "nvme0n1", 0, "[none] mq-deadline", 64)
            gaming = MODULE.build_storage_plan("gaming", root)
            throughput = MODULE.build_storage_plan("throughput", root)
            oversized = MODULE.build_storage_plan("gaming", root)
            self.write(root, "block/nvme0n1/queue/read_ahead_kb", "8192")
            oversized = MODULE.build_storage_plan("gaming", root)
        self.assertEqual(next(x["target"] for x in gaming["targets"] if x["kind"] == "integer"), "128")
        self.assertEqual(next(x["target"] for x in throughput["targets"] if x["kind"] == "integer"), "512")
        self.assertFalse(any(x["kind"] == "integer" for x in oversized["targets"]))

    def test_balanced_and_efficiency_profiles_do_not_change_storage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.disk(root, "nvme0n1", 0, "[none] mq-deadline")
            for profile in ("balanced", "efficiency"):
                self.assertEqual(MODULE.build_storage_plan(profile, root)["targets"], [])

    def test_sysfs_path_must_not_escape_sys_root(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            outside = base / "outside"
            outside.mkdir()
            (outside / "scheduler").write_text("[none] mq-deadline", encoding="ascii")
            (sysroot / "block").mkdir()
            (sysroot / "block/sda").symlink_to(outside, target_is_directory=True)
            self.assertIsNone(MODULE._safe_sysfs_file(sysroot, "block/sda/scheduler"))

    def test_apply_requires_root(self):
        with patch.object(MODULE.os, "geteuid", return_value=1000):
            with self.assertRaises(PermissionError):
                MODULE.apply_profile("gaming", Path("/nonexistent"), Path("/tmp/flash-test-state.json"), Path("/tmp/flash-test-profile.json"))

    def test_journal_apply_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            self.disk(sysroot, "nvme0n1", 0, "[mq-deadline] none", 64)
            state, profile = base / "state.json", base / "profile.json"
            with patch.object(MODULE.os, "geteuid", return_value=0), patch.object(MODULE, "_write_sysfs", side_effect=self.kernel_write):
                applied = MODULE.apply_profile("gaming", sysroot, state, profile)
                self.assertIn("storage:nvme0n1:scheduler", applied["applied"])
                saved = json.loads(state.read_text())
                self.assertEqual(saved["controls"]["storage:nvme0n1:scheduler"]["original"], "mq-deadline")
                restored = MODULE.restore_profile(sysroot, state, profile)
            self.assertIn("storage:nvme0n1:scheduler", restored["restored"])
            self.assertEqual(MODULE.parse_choice_list(MODULE._read(sysroot / "block/nvme0n1/queue/scheduler"))[0], "mq-deadline")
            self.assertFalse(profile.exists())

    def test_restore_does_not_overwrite_an_external_change(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            self.disk(sysroot, "nvme0n1", 0, "[mq-deadline] none", 64)
            state, profile = base / "state.json", base / "profile.json"
            with patch.object(MODULE.os, "geteuid", return_value=0), patch.object(MODULE, "_write_sysfs", side_effect=self.kernel_write):
                MODULE.apply_profile("gaming", sysroot, state, profile)
                self.write(sysroot, "block/nvme0n1/queue/scheduler", "[kyber] mq-deadline none")
                result = MODULE.restore_profile(sysroot, state, profile)
            self.assertTrue(any("changed outside FLASH" in item for item in result["conflicts"]))
            self.assertEqual(MODULE.parse_choice_list(MODULE._read(sysroot / "block/nvme0n1/queue/scheduler"))[0], "kyber")

    def test_profile_switch_restores_unselected_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            self.disk(sysroot, "nvme0n1", 0, "[mq-deadline] none", 64)
            state, profile = base / "state.json", base / "profile.json"
            with patch.object(MODULE.os, "geteuid", return_value=0), patch.object(MODULE, "_write_sysfs", side_effect=self.kernel_write):
                MODULE.apply_profile("gaming", sysroot, state, profile)
                result = MODULE.apply_profile("balanced", sysroot, state, profile)
            self.assertIn("storage:nvme0n1:scheduler", result["restored"])

    def test_corrupt_state_prevents_hardware_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            self.disk(sysroot, "nvme0n1", 0, "[mq-deadline] none")
            state = base / "state.json"
            state.write_text("not-json")
            with patch.object(MODULE.os, "geteuid", return_value=0):
                result = MODULE.apply_profile("gaming", sysroot, state, base / "profile.json")
            self.assertIn("error", result)
            self.assertEqual(MODULE._read(sysroot / "block/nvme0n1/queue/scheduler"), "[mq-deadline] none")

    def test_boot_reconcile_uses_only_saved_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot = base / "sys"
            sysroot.mkdir()
            self.disk(sysroot, "nvme0n1", 0, "[mq-deadline] none", 64)
            state, profile = base / "state.json", base / "profile.json"
            profile.write_text(json.dumps({"version": 1, "profile": "gaming"}))
            with patch.object(MODULE.os, "geteuid", return_value=0), patch.object(MODULE, "_write_sysfs", side_effect=self.kernel_write):
                result = MODULE.reconcile_profile(profile, sysroot, state)
            self.assertIn("storage:nvme0n1:scheduler", result["applied"])

    def test_inventory_collects_cpu_memory_gpu_pci_network_storage_and_thermal(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sysroot, procroot = base / "sys", base / "proc"
            self.write(sysroot, "devices/system/cpu/online", "0-3")
            policy = "devices/system/cpu/cpufreq/policy0"
            self.write(sysroot, f"{policy}/affected_cpus", "0-3")
            self.write(sysroot, f"{policy}/scaling_driver", "intel_pstate")
            self.write(sysroot, f"{policy}/scaling_governor", "powersave")
            self.write(sysroot, f"{policy}/scaling_available_governors", "powersave performance")
            self.write(sysroot, f"{policy}/energy_performance_preference", "balance_performance")
            self.write(sysroot, f"{policy}/energy_performance_available_preferences", "default performance balance_performance power")
            self.write(sysroot, f"{policy}/scaling_min_freq", "800000")
            self.write(sysroot, f"{policy}/scaling_max_freq", "4200000")
            self.write(sysroot, f"{policy}/cpuinfo_min_freq", "800000")
            self.write(sysroot, f"{policy}/cpuinfo_max_freq", "5000000")
            self.disk(sysroot, "nvme0n1", 0, "[none] mq-deadline")
            self.write(sysroot, "class/net/eth0/type", "1")
            self.write(sysroot, "class/net/eth0/operstate", "up")
            self.write(sysroot, "class/net/eth0/carrier", "1")
            self.write(sysroot, "class/net/eth0/speed", "1000")
            self.write(sysroot, "bus/pci/devices/0000:01:00.0/class", "0x030000")
            self.write(sysroot, "bus/pci/devices/0000:01:00.0/vendor", "0x8086")
            self.write(sysroot, "bus/pci/devices/0000:01:00.0/device", "0x1234")
            self.write(sysroot, "bus/pci/devices/0000:01:00.0/power/control", "auto")
            driver = sysroot / "drivers/i915"
            driver.mkdir(parents=True)
            (sysroot / "bus/pci/devices/0000:01:00.0/driver").symlink_to(driver)
            (sysroot / "class/drm/card0").mkdir(parents=True)
            (sysroot / "class/drm/card0/device").symlink_to(sysroot / "bus/pci/devices/0000:01:00.0")
            self.write(sysroot, "class/thermal/thermal_zone0/type", "x86_pkg_temp")
            self.write(sysroot, "class/thermal/thermal_zone0/temp", "43000")
            self.write(sysroot, "class/thermal/thermal_zone0/trip_point_0_temp", "95000")
            self.write(sysroot, "class/thermal/thermal_zone0/trip_point_0_type", "critical")
            self.write(procroot, "cpuinfo", "vendor_id : GenuineIntel\nmodel name : Example CPU\n")
            self.write(procroot, "meminfo", "MemTotal: 16384000 kB\nMemAvailable: 8192000 kB\nSwapTotal: 2048000 kB\nSwapFree: 1024000 kB\n")
            self.write(procroot, "pressure/cpu", "some avg10=0.10 avg60=0.20 avg300=0.30 total=42\n")
            self.write(procroot, "pressure/memory", "some avg10=0 avg60=0 avg300=0 total=0\n")
            self.write(procroot, "pressure/io", "some avg10=0 avg60=0 avg300=0 total=0\n")
            inv = MODULE.system_inventory(sysroot, procroot)
        self.assertEqual(inv["cpu"]["model"], "Example CPU")
        self.assertEqual(inv["cpu"]["cpufreq_policies"][0]["governor"], "powersave")
        self.assertEqual(inv["memory"]["meminfo_kib"]["MemAvailable"], 8192000)
        self.assertEqual(inv["storage"][0]["device"], "nvme0n1")
        self.assertEqual(inv["gpu"][0]["driver"], "i915")
        self.assertEqual(inv["pci"][0]["bdf"], "0000:01:00.0")
        self.assertEqual(inv["network"][0]["interface"], "eth0")
        self.assertEqual(inv["thermal_power"]["thermal_zones"][0]["temperature_c"], 43.0)
        self.assertEqual(inv["thermal_power"]["thermal_zones"][0]["trip_points_read_only"][0]["type"], "critical")
        self.assertEqual(inv["thermal_power"]["thermal_zones"][0]["trip_points_read_only"][0]["temperature_millic"], 95000)

    def test_journal_parent_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            outside = base / "outside"
            outside.mkdir()
            (outside / "state.json").write_text("{}", encoding="utf-8")
            link = base / "state"
            link.symlink_to(outside, target_is_directory=True)
            result = MODULE._read_json(link / "state.json")
        self.assertTrue(result.get("_invalid"))

    def test_capability_report_disclaims_raw_kernel_access(self):
        result = MODULE._capability_summary()
        self.assertIn("CAP_SYS_RAWIO", result["effective_capabilities"])
        self.assertIn("not implemented", result["note"])

    def test_cli_fails_when_restore_retains_missing_device_journal(self):
        result = {"restored": [], "already_original": [], "missing": ["storage:sda:scheduler"], "conflicts": []}
        with patch.object(MODULE, "restore_profile", return_value=result):
            self.assertEqual(MODULE.main(["restore"]), 2)

    def test_cli_fails_when_boot_profile_could_not_be_persisted(self):
        result = {"profile": "gaming", "applied": [], "unchanged": [], "restored": [], "missing": [], "skipped": [], "conflicts": [], "boot_profile_saved": False}
        with patch.object(MODULE, "apply_profile", return_value=result):
            self.assertEqual(MODULE.main(["apply", "--profile", "gaming"]), 2)


if __name__ == "__main__":
    unittest.main()
