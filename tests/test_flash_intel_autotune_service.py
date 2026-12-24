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

    def test_ac_auto_profile_builds_a_balanced_plan(self):
        with mock.patch.object(service, "apply_action") as apply, \
             mock.patch.object(service, "rollback_action") as rollback:
            result = service.apply_policy_once(
                "tester",
                {"version": 1, "profile": "auto", "interval_seconds": 30},
                snapshot_provider=xe_snapshot,
                power_source_provider=lambda: "ac",
                runner=self.runner,
                conflict_provider=lambda: False,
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
        )
        self.assertEqual(result["applied"], [])
        self.assertTrue(any(
            item["category"] == "Intel GPU" for item in result["skipped"]
        ))

    def test_frequency_action_rejects_drm_card_pci_reassignment(self):
        action = {
            "type": "xe-frequency", "card": "card0",
            "pci_address": "0000:00:02.0", "tile": "tile0", "gt": "gt0",
            "target": {"minimum_mhz": 800, "maximum_mhz": 1500},
        }
        with mock.patch.object(service, "_device_pci_address", return_value="0000:00:03.0"):
            with self.assertRaises(ValueError):
                service.apply_frequency_action(action)


if __name__ == "__main__":
    unittest.main()
