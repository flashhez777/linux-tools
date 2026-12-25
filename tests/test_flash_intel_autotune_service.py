#!/usr/bin/env python3
"""Contract tests for the headless persistent FLASH Intel graphics service."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import sys
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import flash_intel_autotune_service as service


def xe_snapshot():
    return {
        "devices": [{
            "card": "card0",
            "pci_address": "0000:00:02.0",
            "vendor_id": "0x8086",
            "driver": "xe",
            "frequency_groups": [{
                "id": "tile0/gt0",
                "path": "/sys/class/drm/card0/device/tile0/gt0/freq0",
                "write_supported": True,
                "minimum_mhz": 300,
                "maximum_mhz": 1200,
                "minimum_cap_mhz": 300,
                "efficient_mhz": 800,
                "maximum_cap_mhz": 1500,
            }],
        }],
    }


class PolicyValidationTests(unittest.TestCase):
    def test_accepts_all_supported_persistent_profiles(self):
        for profile in service.PROFILE_CHOICES:
            policy = service._validate_policy({
                "version": 1, "profile": profile, "interval_seconds": 30,
            })
            self.assertEqual(policy["profile"], profile)

    def test_rejects_unknown_profile_and_unbounded_poll_interval(self):
        for profile in ("max-overclock", "manual", "", None):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                service._validate_policy({
                    "version": 1, "profile": profile, "interval_seconds": 30,
                })
        for interval in (True, 0, 1, 1000, "30"):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                service._validate_policy({
                    "version": 1, "profile": "auto", "interval_seconds": interval,
                })

    def test_rejects_unknown_policy_keys_and_wrong_version(self):
        with self.assertRaises(ValueError):
            service._validate_policy({
                "version": 2, "profile": "auto", "interval_seconds": 30,
            })
        with self.assertRaises(ValueError):
            service._validate_policy({
                "version": 1, "profile": "auto", "interval_seconds": 30,
                "command": "arbitrary",
            })

    def test_policy_reader_rejects_symlink_and_permissive_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "policy.json"
            target.write_text(json.dumps({
                "version": 1, "profile": "auto", "interval_seconds": 30,
            }), encoding="utf-8")
            os.chmod(target, 0o600)
            link = root / "link.json"
            link.symlink_to(target)
            with mock.patch.object(service, "_account", return_value=SimpleNamespace(
                pw_uid=os.getuid(), pw_name="tester", pw_dir=tmp
            )), mock.patch.object(service, "policy_path_for_user", return_value=link):
                with self.assertRaises(PermissionError):
                    service.read_user_policy("tester")
            os.chmod(target, 0o644)
            with mock.patch.object(service, "_account", return_value=SimpleNamespace(
                pw_uid=os.getuid(), pw_name="tester", pw_dir=tmp
            )), mock.patch.object(service, "policy_path_for_user", return_value=target):
                with self.assertRaises(PermissionError):
                    service.read_user_policy("tester")


    @unittest.skipIf(os.getuid() == 0, "policy write test expects a non-root desktop account")
    def test_profile_update_preserves_saved_per_gpu_power_caps(self):
        with tempfile.TemporaryDirectory() as tmp:
            policy_path = Path(tmp) / "autotune-policy.json"
            policy_path.write_text(json.dumps({
                "version": 1,
                "profile": "balanced",
                "interval_seconds": 30,
                "updated_at": "old",
                "gpu_power_limits_w": {"0000:01:00.0": 220.0},
            }), encoding="utf-8")
            os.chmod(policy_path, 0o600)
            account = SimpleNamespace(
                pw_uid=os.getuid(), pw_name="tester", pw_dir=tmp,
            )
            with mock.patch.object(service, "_account", return_value=account), \
                 mock.patch.object(service, "policy_path_for_user", return_value=policy_path), \
                 mock.patch.object(service.getpass, "getuser", return_value="tester"):
                service.write_user_policy("performance", interval_seconds=60)
            saved = json.loads(policy_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["profile"], "performance")
            self.assertEqual(saved["interval_seconds"], 60)
            self.assertEqual(saved["gpu_power_limits_w"], {"0000:01:00.0": 220.0})

    def test_policy_reader_rejects_an_owner_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            path.write_text(json.dumps({
                "version": 1, "profile": "auto", "interval_seconds": 30,
            }), encoding="utf-8")
            os.chmod(path, 0o600)
            wrong_uid = os.getuid() + 1
            with mock.patch.object(service, "_account", return_value=SimpleNamespace(
                pw_uid=wrong_uid, pw_name="tester", pw_dir=tmp
            )), mock.patch.object(service, "policy_path_for_user", return_value=path):
                with self.assertRaises(PermissionError):
                    service.read_user_policy("tester")


class PowerPolicyTests(unittest.TestCase):
    def runner(self, command, **kwargs):
        if command[:3] == ["systemctl", "is-active", "--quiet"]:
            return subprocess.CompletedProcess(command, 3, "", "inactive")
        if command == ["powerprofilesctl", "list"]:
            return subprocess.CompletedProcess(
                command, 0,
                "* balanced:\n  performance:\n  power-saver:\n", "",
            )
        if command == ["powerprofilesctl", "get"]:
            return subprocess.CompletedProcess(command, 0, "balanced\n", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    def test_power_manager_conflict_detects_enabled_but_inactive_tlp(self):
        def runner(command, **kwargs):
            if command == ["systemctl", "is-active", "--quiet", "tlp.service"]:
                return subprocess.CompletedProcess(command, 3, "", "inactive")
            if command == ["systemctl", "is-enabled", "tlp.service"]:
                return subprocess.CompletedProcess(command, 0, "enabled" + chr(10), "")
            if command == ["systemctl", "is-active", "--quiet", "auto-cpufreq.service"]:
                return subprocess.CompletedProcess(command, 3, "", "inactive")
            if command == ["systemctl", "is-enabled", "auto-cpufreq.service"]:
                return subprocess.CompletedProcess(command, 1, "disabled" + chr(10), "")
            return subprocess.CompletedProcess(command, 1, "", "not found")

        self.assertTrue(service.detect_power_manager_conflict(runner))

    def test_ac_auto_profile_builds_a_balanced_plan(self):
        def runner_with_performance_start(command, **kwargs):
            result = self.runner(command, **kwargs)
            if command == ["powerprofilesctl", "get"]:
                return subprocess.CompletedProcess(command, 0, "performance\n", "")
            return result

        with mock.patch.object(service, "apply_action") as apply, \
             mock.patch.object(service, "rollback_action") as rollback:
            result = service.apply_policy_once(
                "tester",
                {"version": 1, "profile": "auto", "interval_seconds": 30},
                snapshot_provider=xe_snapshot,
                power_source_provider=lambda: "ac",
                runner=runner_with_performance_start,
                conflict_provider=lambda: False,
                gpu_snapshot_provider=lambda: [],
            )
        self.assertEqual(result["effective_profile"], "balanced")
        self.assertEqual([item["type"] for item in result["applied"]], [
            "xe-frequency", "power-profile",
        ])
        self.assertEqual(apply.call_count, 2)
        rollback.assert_not_called()

    def test_battery_auto_profile_selects_power_saver(self):
        with mock.patch.object(service, "apply_action"):
            result = service.apply_policy_once(
                "tester",
                {"version": 1, "profile": "auto", "interval_seconds": 30},
                snapshot_provider=xe_snapshot,
                power_source_provider=lambda: "battery",
                runner=self.runner,
                conflict_provider=lambda: False,
                gpu_snapshot_provider=lambda: [],
            )
        self.assertEqual(result["effective_profile"], "battery")
        self.assertTrue(any(
            item["target"] == "power-saver"
            for item in result["applied"] if item["type"] == "power-profile"
        ))

    def test_power_manager_conflict_does_not_block_independent_gpu_frequency(self):
        with mock.patch.object(service, "apply_action"):
            result = service.apply_policy_once(
                "tester",
                {"version": 1, "profile": "performance", "interval_seconds": 30},
                snapshot_provider=xe_snapshot,
                power_source_provider=lambda: "ac",
                runner=self.runner,
                conflict_provider=lambda: True,
                gpu_snapshot_provider=lambda: [],
            )
        self.assertTrue(any(item["type"] == "xe-frequency" for item in result["applied"]))
        self.assertFalse(any(item["type"] == "power-profile" for item in result["applied"]))
        self.assertTrue(any("conflict" in item["reason"].lower() for item in result["skipped"]))

    def test_no_intel_gpu_produces_a_safe_noop_plan(self):
        result = service.apply_policy_once(
            "tester",
            {"version": 1, "profile": "performance", "interval_seconds": 30},
            snapshot_provider=lambda: {"devices": []},
            power_source_provider=lambda: "ac",
            runner=self.runner,
            conflict_provider=lambda: False,
            gpu_snapshot_provider=lambda: [],
        )
        self.assertEqual(result["applied"], [])
        self.assertTrue(any(
            item["category"] == "Intel GPU" for item in result["skipped"]
        ))

    def test_max_performance_profile_applies_runtime_pm_and_rp0_policy(self):
        snapshot = xe_snapshot()
        snapshot["devices"][0]["runtime_power"] = {"control": "auto"}
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "baseline.json"
            with mock.patch.object(service, "MAX_PERFORMANCE_STATE_PATH", state_path):
                with mock.patch.object(service, "apply_action"), mock.patch.object(service, "rollback_action"):
                    with mock.patch.object(service.kernel, "apply_runtime_power_control") as runtime_pm:
                        result = service.apply_policy_once(
                            "tester",
                            {"version": 1, "profile": "max-performance", "interval_seconds": 30},
                            snapshot_provider=lambda: snapshot,
                            power_source_provider=lambda: "ac",
                            runner=self.runner,
                            conflict_provider=lambda: False,
                            gpu_snapshot_provider=lambda: [],
                        )
            state = json.loads(state_path.read_text(encoding="utf-8"))

        self.assertIn({"type": "xe-frequency", "card": "card0", "pci_address": "0000:00:02.0",
                       "path": "/sys/class/drm/card0/device/tile0/gt0/freq0",
                       "limits": {"minimum_mhz": 300, "maximum_mhz": 1500},
                       "previous": {"minimum_mhz": 300, "maximum_mhz": 1200},
                       "target": {"minimum_mhz": 1500, "maximum_mhz": 1500},
                       "tile": "tile0", "gt": "gt0", "group_id": "tile0/gt0"},
                      result["applied"])
        self.assertTrue(any(item.get("target") == "performance" for item in result["applied"]))
        runtime_pm.assert_called_once_with("0000:00:02.0", "on")
        self.assertEqual(state["devices"]["0000:00:02.0"]["runtime_pm"], "auto")
        self.assertTrue(any("Xe RC6" in item["category"] for item in result["skipped"]))

    def test_max_performance_baseline_restores_first_observed_runtime_pm(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "baseline.json"
            with mock.patch.object(service, "MAX_PERFORMANCE_STATE_PATH", state_path):
                with mock.patch.object(service.kernel, "apply_runtime_power_control") as runtime_pm:
                    service._write_max_performance_state({
                        "version": 1,
                        "devices": {
                            "0000:00:02.0": {
                                "driver": "xe", "runtime_pm": "auto", "rc6_enabled": None,
                            },
                        },
                    })
                    snapshot = xe_snapshot()
                    snapshot["devices"][0]["runtime_power"] = {"control": "on"}
                    outcome = service.restore_max_performance_controls(snapshot)
            state_exists = state_path.exists()

        runtime_pm.assert_called_once_with("0000:00:02.0", "auto")
        self.assertFalse(state_exists)
        self.assertEqual(outcome["applied"][0]["target"], "auto")

    def test_i915_rc6_is_disabled_only_when_writable_and_baseline_is_kept(self):
        snapshot = {
            "devices": [{
                "card": "card1", "pci_address": "0000:00:02.0",
                "driver": "i915", "runtime_power": {"control": "auto"},
                "legacy_frequency": {"rc6_enabled": 7, "rc6_write_supported": True},
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "baseline.json"
            with mock.patch.object(service, "MAX_PERFORMANCE_STATE_PATH", state_path):
                with mock.patch.object(service.kernel, "apply_runtime_power_control"):
                    with mock.patch.object(service, "_device_pci_address", return_value="0000:00:02.0"):
                        with mock.patch.object(
                            service.kernel, "resolve_i915_card_path",
                            return_value=Path("/sys/class/drm/card1"),
                        ):
                            with mock.patch.object(service.kernel, "apply_i915_rc6_enabled") as rc6:
                                outcome = service.apply_max_performance_controls(snapshot)
            baseline = json.loads(state_path.read_text(encoding="utf-8"))

        rc6.assert_called_once_with(Path("/sys/class/drm/card1"), 0)
        self.assertTrue(any(item["type"] == "i915-rc6" and item["target"] == 0
                            for item in outcome["applied"]))
        self.assertEqual(baseline["devices"]["0000:00:02.0"]["rc6_enabled"], 7)

    def test_frequency_action_rejects_drm_card_pci_reassignment(self):
        action = {
            "type": "xe-frequency", "card": "card0",
            "pci_address": "0000:00:02.0", "tile": "tile0", "gt": "gt0",
            "target": {"minimum_mhz": 800, "maximum_mhz": 1500},
        }
        with mock.patch.object(service, "_device_pci_address", return_value="0000:00:03.0"):
            with self.assertRaises(ValueError):
                service.apply_frequency_action(action)



class MPVProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / ".config" / "mpv" / "mpv.conf"
        self.config.parent.mkdir(parents=True, mode=0o700)
        os.chmod(self.config.parent.parent, 0o700)
        os.chmod(self.config.parent, 0o700)
        self.patch_path = mock.patch.object(service, "_mpv_config_path", return_value=self.config)
        self.patch_path.start()
        self.addCleanup(self.patch_path.stop)

    def test_video_profiles_write_persistent_global_mpv_settings_and_preserve_user_config(self):
        self.config.write_text("volume=65\n", encoding="utf-8")
        os.chmod(self.config, 0o644)
        result = service.write_mpv_profile("Cinema")
        content = self.config.read_text(encoding="utf-8")
        self.assertEqual(result, self.config)
        self.assertTrue(content.startswith("volume=65\n"))
        self.assertIn("# FLASH profile: Cinema", content)
        self.assertIn("hwdec=auto-safe", content)
        self.assertIn("deband=yes", content)
        self.assertEqual(os.stat(self.config).st_mode & 0o777, 0o600)
        self.assertEqual(service.read_mpv_profile(), "Cinema")

    def test_repeated_video_profile_updates_replace_one_managed_block(self):
        service.write_mpv_profile("Cinema")
        service.write_mpv_profile("Vivid")
        content = self.config.read_text(encoding="utf-8")
        self.assertEqual(content.count(service.MPV_START_MARK), 1)
        self.assertEqual(content.count(service.MPV_END_MARK), 1)
        self.assertIn("# FLASH profile: Vivid", content)
        self.assertNotIn("# FLASH profile: Cinema", content)

    def test_video_reset_removes_only_managed_block(self):
        self.config.write_text(
            "volume=70\n" + service.MPV_START_MARK + "\n# FLASH profile: Natural\nsaturation=-8\n"
            + service.MPV_END_MARK + "\nsub-auto=fuzzy\n",
            encoding="utf-8",
        )
        os.chmod(self.config, 0o600)
        self.assertTrue(service.reset_mpv_profile())
        content = self.config.read_text(encoding="utf-8")
        self.assertIn("volume=70", content)
        self.assertIn("sub-auto=fuzzy", content)
        self.assertNotIn(service.MPV_START_MARK, content)
        self.assertNotIn(service.MPV_END_MARK, content)

    def test_video_writer_rejects_symlinked_mpv_conf(self):
        target = self.config.with_suffix(".target")
        target.write_text("volume=50\n", encoding="utf-8")
        self.config.symlink_to(target)
        with self.assertRaises(PermissionError):
            service.write_mpv_profile("Standard")

    def test_video_writer_rejects_mismatched_managed_markers(self):
        self.config.write_text(service.MPV_START_MARK + "\nvolume=50\n", encoding="utf-8")
        os.chmod(self.config, 0o600)
        with self.assertRaises(ValueError):
            service.write_mpv_profile("Standard")



class CrossVendorGpuPolicyTests(unittest.TestCase):
    def amd_device(self):
        return {
            "id": "0000:05:00.0", "pci_address": "0000:05:00.0",
            "vendor": "AMD", "driver": "amdgpu",
            "controls": {"amd_power_profile": True},
        }

    def nvidia_device(self):
        return {
            "id": "0000:01:00.0", "pci_address": "0000:01:00.0",
            "vendor": "NVIDIA", "driver": "nvidia",
            "controls": {"nvidia_smi": True},
        }

    def test_policy_persists_driver_scoped_gpu_power_limits(self):
        policy = service._validate_policy({
            "version": 1, "profile": "performance", "interval_seconds": 30,
            "gpu_power_limits_w": {
                "0000:01:00.0": 220.0,
                "0000:05:00.0": 95.5,
            },
        })
        self.assertEqual(policy["gpu_power_limits_w"], {
            "0000:01:00.0": 220.0,
            "0000:05:00.0": 95.5,
        })

    def test_normalizes_nvidia_eight_digit_bus_domain_to_linux_bdf(self):
        self.assertEqual(service._normalize_pci_address("00000000:01:00.0"), "0000:01:00.0")
        self.assertEqual(service._normalize_pci_address("0000:01:00.0"), "0000:01:00.0")
        self.assertIsNone(service._normalize_pci_address("0000:01:00.8"))
        self.assertIsNone(service._normalize_pci_address("not-a-bdf"))

    def test_policy_rejects_invalid_or_unbounded_gpu_power_limits(self):
        invalid = (
            {"bad-bdf": 100.0},
            {"0000:01:00.0": True},
            {"0000:01:00.0": float("nan")},
            {"0000:01:00.0": 0.0},
            {"0000:01:00.0": 2001.0},
            {"0000:01:00.0": "220"},
        )
        for limits in invalid:
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                service._validate_policy({
                    "version": 1, "profile": "auto", "interval_seconds": 30,
                    "gpu_power_limits_w": limits,
                })

    def test_amd_dpm_profile_maps_to_driver_native_policy(self):
        device = self.amd_device()
        attribute = Path("/sys/bus/pci/devices/0000:05:00.0/power_dpm_force_performance_level")
        for profile, expected in (
            ("balanced", "auto"), ("performance", "high"),
            ("max-performance", "high"), ("gaming", "high"), ("battery", "low"),
        ):
            with self.subTest(profile=profile), \
                 mock.patch.object(service.kernel, "resolve_amd_performance_path", return_value=attribute), \
                 mock.patch.object(service.kernel, "apply_amd_performance_level",
                                   return_value={"previous": "auto", "current": expected}) as apply:
                result = service.apply_vendor_gpu_profile(profile, [device])
            self.assertEqual(result["applied"][0]["target"], expected)
            apply.assert_called_once_with(attribute, expected)

    def test_amd_gpu_power_limit_uses_kernel_reported_power_cap_trio(self):
        device = self.amd_device()
        current = Path("/sys/devices/pci0000:00/0000:05:00.0/hwmon/hwmon3/power1_cap")
        minimum = current.with_name("power1_cap_min")
        maximum = current.with_name("power1_cap_max")
        policy = {
            "version": 1, "profile": "performance", "interval_seconds": 30,
            "gpu_power_limits_w": {"0000:05:00.0": 95.5},
        }
        with mock.patch.object(service.kernel, "resolve_amd_power_cap_paths",
                               return_value=(current, minimum, maximum)), \
             mock.patch.object(service.kernel, "apply_amd_power_cap",
                               return_value={"previous_w": 80.0, "current_w": 95.5}) as apply:
            result = service.apply_gpu_power_limits(
                policy, gpu_devices=[device], runner=self._unused_runner,
            )
        self.assertEqual(result["applied"][0]["pci_address"], "0000:05:00.0")
        apply.assert_called_once_with(current, minimum, maximum, 95.5)

    def test_nvidia_gpu_power_limit_resolves_pci_identity_before_index_write(self):
        device = self.nvidia_device()
        policy = {
            "version": 1, "profile": "performance", "interval_seconds": 30,
            "gpu_power_limits_w": {"0000:01:00.0": 220.0},
        }
        binary = Path("/usr/bin/nvidia-smi")
        def runner(command, **kwargs):
            if command == [str(binary), "--query-gpu=index,pci.bus_id", "--format=csv,noheader,nounits"]:
                return subprocess.CompletedProcess(command, 0, "0, 00000000:01:00.0\n", "")
            return subprocess.CompletedProcess(command, 0, "", "")
        with mock.patch.object(service.kernel, "resolve_nvidia_smi_binary", return_value=binary), \
             mock.patch.object(service.kernel, "apply_nvidia_power_limit",
                               return_value={"previous_w": 180.0, "current_w": 220.0}) as apply:
            result = service.apply_gpu_power_limits(
                policy, gpu_devices=[device], runner=runner,
            )
        self.assertEqual(result["applied"][0]["pci_address"], "0000:01:00.0")
        apply.assert_called_once_with(0, 220.0, binary=binary, runner=runner)

    @staticmethod
    def _unused_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, "", "")


if __name__ == "__main__":
    unittest.main()
