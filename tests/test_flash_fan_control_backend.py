#!/usr/bin/env python3
"""Tests for read-only hwmon fan discovery across laptops and desktops."""
from pathlib import Path
import tempfile
import unittest

import flash_fan_control_backend as fans


class FanControlBackendTests(unittest.TestCase):
    def make_hwmon(self, root: Path, name: str, values: dict[str, str]) -> Path:
        device = root / name
        device.mkdir(parents=True)
        for key, value in values.items():
            (device / key).write_text(value + "\n", encoding="ascii")
        return device

    def test_discovers_multiple_fans_and_preserves_chip_labels_and_rpm_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_hwmon(root, "hwmon0", {
                "name": "coretemp", "fan1_input": "1250", "fan1_label": "CPU Fan",
                "fan1_min": "500", "fan1_max": "4200", "fan1_target": "1800",
                "fan1_alarm": "0", "pwm1": "180", "pwm1_enable": "2",
                "pwm1_min": "80", "pwm1_max": "255",
            })
            self.make_hwmon(root, "hwmon1", {
                "name": "thinkpad", "fan1_input": "3100", "fan1_label": "System Fan",
                "fan2_input": "0", "fan2_label": "Auxiliary Fan",
                "fan2_fault": "1",
            })
            found = fans.collect_fans(root)
        self.assertEqual(len(found), 3)
        cpu = next(item for item in found if item["chip"] == "coretemp")
        self.assertEqual(cpu["label"], "CPU Fan")
        self.assertEqual(cpu["rpm"], 1250)
        self.assertEqual(cpu["minimum_rpm"], 500)
        self.assertEqual(cpu["maximum_rpm"], 4200)
        self.assertEqual(cpu["target_rpm"], 1800)
        self.assertEqual(cpu["pwm"], 180)
        self.assertEqual(cpu["pwm_enable"], 2)
        self.assertTrue(cpu["pwm_exposed"])
        aux = next(item for item in found if item["fan_index"] == 2)
        self.assertEqual(aux["rpm"], 0)
        self.assertTrue(aux["fault"])

    def test_skips_malformed_sensor_values_and_returns_empty_for_missing_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_hwmon(root, "hwmon0", {
                "name": "broken", "fan1_input": "not-a-number",
                "fan2_input": "900",
            })
            found = fans.collect_fans(root)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["rpm"], 900)
        self.assertEqual(fans.collect_fans(Path("/nonexistent/flash-hwmon")), [])

    def test_snapshot_reports_fancontrol_tools_without_writing_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_hwmon(root, "hwmon0", {"name": "nct6798", "fan1_input": "1000"})
            result = fans.collect_snapshot(root, which=lambda command: f"/usr/sbin/{command}")
        self.assertEqual(result["fan_count"], 1)
        self.assertEqual(result["tools"]["pwmconfig"], "/usr/sbin/pwmconfig")
        self.assertEqual(result["tools"]["fancontrol"], "/usr/sbin/fancontrol")
        self.assertIn("read-only", result["access_policy"].lower())


if __name__ == "__main__":
    unittest.main()
