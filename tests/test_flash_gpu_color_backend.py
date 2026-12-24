#!/usr/bin/env python3
"""Regression tests for cross-vendor color controls and feature parity."""
import subprocess
import unittest

import flash_gpu_color_backend as color


class FakeRunner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        if not self.responses:
            return subprocess.CompletedProcess(args, 127, "", "not found")
        code, stdout, stderr = self.responses.pop(0)
        return subprocess.CompletedProcess(args, code, stdout, stderr)


class NvidiaColorAttributeTests(unittest.TestCase):
    def test_parses_driver_advertised_digital_vibrance_range(self):
        output = """\
Attribute 'DigitalVibrance' (host:0[dpy:0]): 12.
Valid values for 'DigitalVibrance' are between -1024 and 1023.
"""
        value = color.parse_nvidia_integer_attribute(output, "DigitalVibrance")
        self.assertEqual(value, {
            "current": 12, "minimum": -1024, "maximum": 1023, "supported": [],
        })

    def test_parses_driver_advertised_discrete_dithering_modes(self):
        output = """\
Attribute 'Dithering' (host:0[dpy:0]): 0.
Valid values for 'Dithering' are: 0, 1, and 2.
"""
        value = color.parse_nvidia_integer_attribute(output, "Dithering")
        self.assertEqual(value, {
            "current": 0, "minimum": 0, "maximum": 2, "supported": [0, 1, 2],
        })

    def test_missing_nvidia_attribute_is_not_assumed_supported(self):
        self.assertIsNone(
            color.parse_nvidia_integer_attribute(
                "Attribute 'SomethingElse' (host:0[dpy:0]): 4.\n",
                "DigitalVibrance",
            )
        )

    def test_query_is_scoped_to_the_selected_nvidia_display(self):
        runner = FakeRunner([(0, "Attribute 'DigitalVibrance' (host:0[dpy:2]): 24.\nValid values for 'DigitalVibrance' are between -1024 and 1023.\n", "")])
        result = color.query_nvidia_color_attribute(
            2, "DigitalVibrance", runner=runner,
        )
        self.assertEqual(result["current"], 24)
        self.assertEqual(runner.calls, [["nvidia-settings", "-q", "[dpy:2]/DigitalVibrance"]])

    def test_attribute_query_rejects_bad_display_ids_and_unapproved_names(self):
        runner = FakeRunner([])
        self.assertIsNone(color.query_nvidia_color_attribute(-1, "DigitalVibrance", runner=runner))
        with self.assertRaises(ValueError):
            color.query_nvidia_color_attribute(0, "GPUUnknown", runner=runner)
        self.assertEqual(runner.calls, [])

    def test_apply_digital_vibrance_uses_range_and_verifies_readback(self):
        before = "Attribute 'DigitalVibrance' (host:0[dpy:0]): 0.\nValid values for 'DigitalVibrance' are between -1024 and 1023.\n"
        after = "Attribute 'DigitalVibrance' (host:0[dpy:0]): 225.\nValid values for 'DigitalVibrance' are between -1024 and 1023.\n"
        runner = FakeRunner([(0, before, ""), (0, "", ""), (0, after, "")])
        result = color.apply_nvidia_color_attribute(
            0, "DigitalVibrance", 225, runner=runner,
        )
        self.assertEqual(result, {"previous": 0, "current": 225})
        self.assertEqual(runner.calls[1], ["nvidia-settings", "-a", "[dpy:0]/DigitalVibrance=225"])

    def test_failed_nvidia_readback_rolls_back_previous_driver_value(self):
        before = "Attribute 'DigitalVibrance' (host:0[dpy:0]): 0.\nValid values for 'DigitalVibrance' are between -1024 and 1023.\n"
        wrong = "Attribute 'DigitalVibrance' (host:0[dpy:0]): 100.\nValid values for 'DigitalVibrance' are between -1024 and 1023.\n"
        runner = FakeRunner([
            (0, before, ""), (0, "", ""), (0, wrong, ""),
            (0, "", ""), (0, before, ""),
        ])
        with self.assertRaises(OSError):
            color.apply_nvidia_color_attribute(0, "DigitalVibrance", 225, runner=runner)
        self.assertEqual(runner.calls[3], ["nvidia-settings", "-a", "[dpy:0]/DigitalVibrance=0"])

    def test_out_of_range_nvidia_value_is_rejected_before_driver_write(self):
        before = "Attribute 'DigitalVibrance' (host:0[dpy:0]): 0.\nValid values for 'DigitalVibrance' are between -100 and 100.\n"
        runner = FakeRunner([(0, before, "")])
        with self.assertRaises(ValueError):
            color.apply_nvidia_color_attribute(0, "DigitalVibrance", 101, runner=runner)
        self.assertEqual(len(runner.calls), 1)


class VendorFeatureMatrixTests(unittest.TestCase):
    def test_matrix_reports_common_color_controls_without_claiming_unexposed_vendor_apis(self):
        devices = [
            {"vendor": "Intel", "pci_address": "0000:00:02.0", "driver": "i915", "controls": {"intel_xe_frequency": False}},
            {"vendor": "AMD", "pci_address": "0000:03:00.0", "driver": "amdgpu", "controls": {"amd_power_profile": True}},
            {"vendor": "NVIDIA", "pci_address": "0000:01:00.0", "driver": "nvidia", "controls": {"nvidia_settings": True, "nvidia_smi": True}},
        ]
        matrix = color.build_vendor_feature_matrix(
            devices,
            display={"ctm": True, "gamma_lut": True, "icc": True, "colorspace": False, "vrr": False},
            tools={"vulkan": True, "vaapi": True, "mesa_profiles": True, "gamescope": True},
            nvidia_color={"DigitalVibrance": True},
        )
        self.assertEqual({row["vendor"] for row in matrix}, {"Intel", "AMD", "NVIDIA"})
        nvidia_vibrance = next(row for row in matrix if row["vendor"] == "NVIDIA" and row["feature"] == "Digital Vibrance")
        self.assertEqual(nvidia_vibrance["status"], "supported")
        amd_hue = next(row for row in matrix if row["vendor"] == "AMD" and row["feature"] == "Hue / saturation / white point")
        self.assertEqual(amd_hue["status"], "supported")
        intel_hue = next(row for row in matrix if row["vendor"] == "Intel" and row["feature"] == "Hue / saturation / white point")
        self.assertEqual(intel_hue["status"], "supported")
        self.assertTrue(any(row["status"] == "unavailable" and "Dynamic contrast" in row["feature"] for row in matrix))
        self.assertEqual(next(row for row in matrix if row["feature"] == "DLSS / DLAA")["status"], "unavailable")
        self.assertEqual(next(row for row in matrix if row["feature"] == "Radeon Anti-Lag / Anti-Lag 2")["status"], "unavailable")
        self.assertEqual(next(row for row in matrix if row["feature"] == "XeSS / XeSS Frame Generation")["status"], "unavailable")
        self.assertEqual(next(row for row in matrix if row["feature"] == "Radeon Super Resolution (RSR)")["status"], "partial")
        no_tools = color.build_vendor_feature_matrix(
            [{"vendor": "AMD", "controls": {}}],
            display={"ctm": False},
            tools={},
        )
        self.assertEqual(next(row for row in no_tools if row["feature"] == "Radeon Super Resolution (RSR)")["status"], "unavailable")

    def test_matrix_does_not_claim_hardware_ctm_when_display_driver_does_not_expose_it(self):
        devices = [{"vendor": "AMD", "pci_address": "0000:03:00.0", "driver": "amdgpu", "controls": {}}]
        matrix = color.build_vendor_feature_matrix(devices, display={"ctm": False})
        row = next(item for item in matrix if item["feature"] == "Hue / saturation / white point")
        self.assertEqual(row["status"], "unavailable")
        self.assertIn("DRM CTM", row["reason"])


if __name__ == "__main__":
    unittest.main()
