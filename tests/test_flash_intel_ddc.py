#!/usr/bin/env python3
"""Tests for safe DDC/CI external monitor controls."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash_intel_ddc.py"
spec = importlib.util.spec_from_file_location("flash_intel_ddc", MODULE_PATH)
ddc = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(ddc)


class IntelDdcTests(unittest.TestCase):
    def test_module_exists_and_imports(self):
        self.assertTrue(MODULE_PATH.is_file())
        self.assertIsNotNone(ddc)

    def test_detect_parser_maps_ddc_monitor_to_drm_connector(self):
        output = """Display 1
   I2C bus:  /dev/i2c-6
   DRM connector: card1-DP-1
   EDID synopsis:
      Mfg id:               DEL
      Model:                U2723QE

Display 2
   I2C bus:  /dev/i2c-7
   DRM connector: card1-HDMI-A-1
"""
        displays = ddc.parse_detect_output(output)
        self.assertEqual(len(displays), 2)
        self.assertEqual(displays[0]["display"], 1)
        self.assertEqual(displays[0]["bus"], 6)
        self.assertEqual(displays[0]["drm_output"], "DP-1")
        self.assertEqual(displays[0]["manufacturer"], "DEL")
        self.assertEqual(displays[0]["model"], "U2723QE")

    def test_detect_parser_ignores_monitors_without_drm_connector_mapping(self):
        output = """Display 1
   I2C bus: /dev/i2c-6
   EDID synopsis:
      Model: USB display

Display 2
   I2C bus: /dev/i2c-7
   DRM connector: card0-DP-1
"""
        displays = ddc.parse_detect_output(output)
        self.assertEqual([item["display"] for item in displays], [2])

    def test_vcp_parser_extracts_only_supported_continuous_controls(self):
        output = """VCP 10 C 50 100
VCP 12 C 60 100
VCP 16 C 90 100
VCP 18 C 100 100
VCP 1A C 95 100
VCP 14 SNC x01
VCP 11 ERR
"""
        values = ddc.parse_vcp_output(output)
        self.assertEqual(values[0x10], {"current": 50, "maximum": 100})
        self.assertEqual(values[0x1A], {"current": 95, "maximum": 100})
        extended = ddc.parse_vcp_output("VCP 6C C 40 100\\nVCP 6E C 45 100\\nVCP 70 C 50 100\\n")
        self.assertEqual([item["name"] for item in ddc.control_rows(extended)],
                         ["Red black level", "Green black level", "Blue black level"])
        self.assertNotIn(0x14, values)
        self.assertNotIn(0x11, values)

    def test_build_setvcp_command_uses_fixed_allowlist_and_detected_range(self):
        values = {0x10: {"current": 50, "maximum": 100}}
        command = ddc.build_setvcp_command(2, 0x10, 75, values)
        self.assertEqual(command, ["ddcutil", "--display", "2", "setvcp", "10", "75"])
        with self.assertRaises(ValueError):
            ddc.build_setvcp_command(2, 0x10, 101, values)
        with self.assertRaises(ValueError):
            ddc.build_setvcp_command(2, 0x11, 1, values)
        with self.assertRaises(ValueError):
            ddc.build_setvcp_command(0, 0x10, 50, values)

    def test_control_rows_exposes_only_features_detected_from_monitor(self):
        rows = ddc.control_rows({
            0x10: {"current": 40, "maximum": 100},
            0x12: {"current": 75, "maximum": 100},
        })
        self.assertEqual([item["name"] for item in rows], ["Brightness", "Contrast"])


if __name__ == "__main__":
    unittest.main()
