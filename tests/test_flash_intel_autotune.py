#!/usr/bin/env python3
"""Contract tests for the FLASH Intel graphics automatic tuning engine."""
from pathlib import Path
import os
import tempfile
import unittest

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import flash_intel_autotune as autotune


def xe_snapshot(*, writable=True):
    return {
        "devices": [{
            "card": "card0",
            "pci_address": "0000:00:02.0",
            "driver": "xe",
            "frequency_groups": [{
                "id": "tile0/gt0",
                "path": "/sys/class/drm/card0/device/tile0/gt0/freq0",
                "write_supported": writable,
                "minimum_mhz": 300,
                "maximum_mhz": 1200,
                "minimum_cap_mhz": 300,
                "efficient_mhz": 800,
                "maximum_cap_mhz": 1500,
            }],
        }],
    }


def i915_snapshot(*, writable=True):
    return {
        "devices": [{
            "card": "card1",
            "pci_address": "0000:00:02.0",
            "driver": "i915",
            "frequency_groups": [],
            "legacy_frequency": {
                "write_supported": writable,
                "path": "/sys/class/drm/card1",
                "minimum_mhz": 300,
                "maximum_mhz": 1300,
                "minimum_cap_mhz": 300,
                "efficient_mhz": 850,
                "maximum_cap_mhz": 1500,
                "default_minimum_mhz": 300,
                "default_maximum_mhz": 1500,
                "boost_mhz": 1500,
            },
        }],
    }


class PowerProfileParsingTests(unittest.TestCase):
    def test_parse_powerprofilesctl_output_with_active_marker(self):
        output = """\
* balanced:
    Driver: intel_pstate
  performance:
    Driver: intel_pstate
  power-saver:
    Driver: intel_pstate
"""
        self.assertEqual(
            autotune.parse_power_profile_list(output),
            ["balanced", "performance", "power-saver"],
        )

    def test_parse_powerprofilesctl_rejects_unrecognized_entries(self):
        self.assertEqual(
            autotune.parse_power_profile_list("custom: \\nunknown: \\n"),
            [],
        )

    def test_detect_power_source_prefers_online_mains_over_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mains = root / "AC"
            battery = root / "BAT0"
            mains.mkdir()
            battery.mkdir()
            (mains / "type").write_text("Mains\n", encoding="ascii")
            (mains / "online").write_text("1\n", encoding="ascii")
            (battery / "type").write_text("Battery\n", encoding="ascii")
            (battery / "capacity").write_text("74\n", encoding="ascii")
            self.assertEqual(autotune.detect_power_source(root), "ac")

    def test_detect_power_source_reports_battery_when_no_adapter_is_online(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            battery = root / "BAT0"
            battery.mkdir()
            (battery / "type").write_text("Battery\n", encoding="ascii")
            (battery / "capacity").write_text("74\n", encoding="ascii")
            self.assertEqual(autotune.detect_power_source(root), "battery")

    def test_detect_power_source_is_unknown_without_supply_information(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(autotune.detect_power_source(Path(tmp)), "unknown")


class AutoTunePlanTests(unittest.TestCase):
    def test_auto_profile_selects_balanced_on_ac(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="auto", power_source="ac",
            available_power_profiles=["balanced", "performance", "power-saver"],
            current_power_profile="power-saver",
        )
        self.assertEqual(plan["effective_profile"], "balanced")
        power = next(a for a in plan["actions"] if a["type"] == "power-profile")
        self.assertEqual(power["target"], "balanced")

    def test_auto_profile_selects_power_saver_on_battery(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="auto", power_source="battery",
            available_power_profiles=["balanced", "performance", "power-saver"],
            current_power_profile="balanced",
        )
        self.assertEqual(plan["effective_profile"], "battery")
        power = next(a for a in plan["actions"] if a["type"] == "power-profile")
        self.assertEqual(power["target"], "power-saver")

    def test_xe_performance_uses_rpe_floor_and_rp0_ceiling(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
        )
        action = next(a for a in plan["actions"] if a["type"] == "xe-frequency")
        self.assertEqual(action["previous"], {"minimum_mhz": 300, "maximum_mhz": 1200})
        self.assertEqual(action["target"], {"minimum_mhz": 800, "maximum_mhz": 1500})

    def test_xe_max_performance_requests_fixed_rp0_and_system_performance(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="max-performance", power_source="ac",
            available_power_profiles=["balanced", "performance", "power-saver"],
            current_power_profile="balanced",
        )
        action = next(a for a in plan["actions"] if a["type"] == "xe-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 1500, "maximum_mhz": 1500})
        power = next(a for a in plan["actions"] if a["type"] == "power-profile")
        self.assertEqual(power["target"], "performance")
        self.assertEqual(autotune._validate_action(action)["target"], {
            "minimum_mhz": 1500, "maximum_mhz": 1500,
        })

    def test_i915_max_performance_requests_the_driver_reported_rp0(self):
        plan = autotune.build_plan(
            i915_snapshot(), profile="max-performance", power_source="ac",
        )
        action = next(a for a in plan["actions"] if a["type"] == "i915-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 1500, "maximum_mhz": 1500})

    def test_xe_battery_profile_caps_at_rpe_without_overclocking(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="battery", power_source="battery",
        )
        action = next(a for a in plan["actions"] if a["type"] == "xe-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 300, "maximum_mhz": 800})
        self.assertLessEqual(action["target"]["maximum_mhz"], 1500)

    def test_xe_balanced_profile_restores_full_kernel_advertised_dynamic_range(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="balanced", power_source="ac",
        )
        action = next(a for a in plan["actions"] if a["type"] == "xe-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 300, "maximum_mhz": 1500})

    def test_i915_automatic_profile_uses_kernel_reported_defaults(self):
        plan = autotune.build_plan(
            i915_snapshot(), profile="balanced", power_source="ac",
        )
        action = next(a for a in plan["actions"] if a["type"] == "i915-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 300, "maximum_mhz": 1500})
        self.assertEqual(action["previous"]["maximum_mhz"], 1300)

    def test_i915_performance_profile_uses_rpe_and_rp0(self):
        plan = autotune.build_plan(
            i915_snapshot(), profile="gaming", power_source="ac",
        )
        action = next(a for a in plan["actions"] if a["type"] == "i915-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 850, "maximum_mhz": 1500})

    def test_i915_battery_profile_uses_rpn_and_rpe(self):
        plan = autotune.build_plan(
            i915_snapshot(), profile="battery", power_source="battery",
        )
        action = next(a for a in plan["actions"] if a["type"] == "i915-frequency")
        self.assertEqual(action["target"], {"minimum_mhz": 300, "maximum_mhz": 850})

    def test_non_writable_intel_frequency_controls_are_reported_not_written(self):
        plan = autotune.build_plan(
            xe_snapshot(writable=False), profile="performance", power_source="ac",
        )
        self.assertFalse(any(a["type"] == "xe-frequency" for a in plan["actions"]))
        self.assertTrue(any("frequency" in item["category"].lower() for item in plan["skipped"]))

    def test_power_manager_conflict_blocks_only_global_power_profile_write(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
            available_power_profiles=["balanced", "performance"],
            current_power_profile="balanced",
            power_manager_conflict=True,
        )
        self.assertTrue(any(a["type"] == "xe-frequency" for a in plan["actions"]))
        self.assertFalse(any(a["type"] == "power-profile" for a in plan["actions"]))
        self.assertTrue(any("conflict" in item["reason"].lower() for item in plan["skipped"]))

    def test_missing_power_profile_is_skipped(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
            available_power_profiles=["balanced"],
            current_power_profile="balanced",
        )
        self.assertFalse(any(a["type"] == "power-profile" for a in plan["actions"]))
        self.assertTrue(any(item["category"] == "System power profile" for item in plan["skipped"]))

    def test_unknown_current_power_profile_is_not_changed_without_rollback_value(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="battery", power_source="battery",
            available_power_profiles=["balanced", "power-saver"],
            current_power_profile=None,
        )
        self.assertFalse(any(a["type"] == "power-profile" for a in plan["actions"]))

    def test_non_intel_adapter_never_gets_intel_frequency_or_power_actions(self):
        snapshot = {"devices": [{
            "card": "card0", "pci_address": "0000:01:00.0", "driver": "amdgpu",
            "frequency_groups": [{"id": "tile0/gt0", "write_supported": True}],
        }]}
        plan = autotune.build_plan(
            snapshot, profile="performance", power_source="ac",
            available_power_profiles=["balanced", "performance"],
            current_power_profile="balanced",
        )
        self.assertEqual(plan["actions"], [])
        self.assertTrue(any(item["category"] == "Intel GPU" for item in plan["skipped"]))
        self.assertTrue(any(item["category"] == "System power profile" for item in plan["skipped"]))

    def test_plan_preserves_user_color_icc_fan_hdr_and_memory_settings(self):
        plan = autotune.build_plan(xe_snapshot(), profile="auto", power_source="ac")
        categories = {item["category"] for item in plan["preserved"]}
        self.assertTrue({"Color / ICC", "Cooling", "GPU memory", "HDR / VRR", "Per-game profiles"}.issubset(categories))

    def test_invalid_profile_is_rejected_but_invalid_hardware_range_is_skipped(self):
        with self.assertRaises(ValueError):
            autotune.build_plan(xe_snapshot(), profile="maximum-overclock", power_source="ac")
        invalid = xe_snapshot()
        invalid["devices"][0]["frequency_groups"][0]["maximum_cap_mhz"] = 200
        plan = autotune.build_plan(invalid, profile="performance", power_source="ac")
        self.assertFalse(any(action["type"] == "xe-frequency" for action in plan["actions"]))
        self.assertTrue(any("invalid frequency data" in item["reason"].lower() for item in plan["skipped"]))

    def test_battery_profile_skips_xe_frequency_without_exposed_rpe(self):
        snapshot = xe_snapshot()
        snapshot["devices"][0]["frequency_groups"][0]["efficient_mhz"] = None
        plan = autotune.build_plan(snapshot, profile="battery", power_source="battery")
        self.assertFalse(any(action["type"] == "xe-frequency" for action in plan["actions"]))
        self.assertTrue(any("RPe" in item["reason"] for item in plan["skipped"]))

    def test_battery_profile_skips_i915_frequency_without_exposed_rpe(self):
        snapshot = i915_snapshot()
        snapshot["devices"][0]["legacy_frequency"]["efficient_mhz"] = None
        plan = autotune.build_plan(snapshot, profile="battery", power_source="battery")
        self.assertFalse(any(action["type"] == "i915-frequency" for action in plan["actions"]))
        self.assertTrue(any("RPe" in item["reason"] for item in plan["skipped"]))


class AutoTuneExecutionTests(unittest.TestCase):
    def test_inverse_plan_reverses_action_order_and_swaps_old_and_new_values(self):
        original = {
            "version": 1,
            "profile": "performance",
            "effective_profile": "performance",
            "actions": [
                {"type": "xe-frequency", "card": "card0", "tile": "tile0", "gt": "gt0",
                 "group_id": "tile0/gt0", "path": "/sys/bus/pci/devices/0000:00:02.0/tile0/gt0/freq0",
                 "pci_address": "0000:00:02.0",
                 "limits": {"minimum_mhz": 300, "maximum_mhz": 1500},
                 "previous": {"minimum_mhz": 300, "maximum_mhz": 1200},
                 "target": {"minimum_mhz": 800, "maximum_mhz": 1500}},
                {"type": "power-profile", "previous": "balanced", "target": "performance"},
            ],
        }
        inverse = autotune.inverse_plan(original)
        self.assertEqual(inverse["actions"][0]["type"], "power-profile")
        self.assertEqual(inverse["actions"][0]["previous"], "performance")
        self.assertEqual(inverse["actions"][0]["target"], "balanced")
        self.assertEqual(inverse["actions"][1]["previous"]["minimum_mhz"], 800)
        self.assertEqual(inverse["actions"][1]["target"]["minimum_mhz"], 300)

    def test_execute_plan_rolls_back_completed_actions_in_reverse_order(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
            available_power_profiles=["balanced", "performance"],
            current_power_profile="balanced",
        )
        applied = []
        rolled_back = []

        def apply(action):
            applied.append(action["type"])
            if action["type"] == "power-profile":
                raise RuntimeError("simulated failure")

        def rollback(action):
            rolled_back.append(action["type"])

        with self.assertRaises(autotune.AutoTuneExecutionError):
            autotune.execute_plan(plan, apply_action=apply, rollback_action=rollback)
        self.assertEqual(applied, ["xe-frequency", "power-profile"])
        self.assertEqual(rolled_back, ["power-profile", "xe-frequency"])

    def test_undo_state_is_written_atomically_with_private_permissions(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "auto-tune-last.json"
            autotune.write_undo_state(path, plan)
            state = autotune.read_undo_state(path)
            self.assertEqual(state["actions"], plan["actions"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_undo_state_rejects_symlink(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "real.json"
            link = Path(tmp) / "link.json"
            autotune.write_undo_state(target, plan)
            link.symlink_to(target)
            with self.assertRaises((OSError, ValueError)):
                autotune.read_undo_state(link)

    def test_undo_state_rejects_world_or_group_readable_file(self):
        plan = autotune.build_plan(
            xe_snapshot(), profile="performance", power_source="ac",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "auto-tune-last.json"
            autotune.write_undo_state(path, plan)
            os.chmod(path, 0o644)
            with self.assertRaises((OSError, ValueError)):
                autotune.read_undo_state(path)


if __name__ == "__main__":
    unittest.main()
