#!/usr/bin/env python3
"""Tests for true desktop-wide Intel CTM hue/saturation color transforms."""
from pathlib import Path
import importlib.util
import math
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash_intel_color_pipeline.py"
spec = importlib.util.spec_from_file_location("flash_intel_color_pipeline", MODULE_PATH)
pipeline = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(pipeline)


class IntelColorPipelineTests(unittest.TestCase):
    def test_pipeline_module_exists_and_imports(self):
        self.assertTrue(MODULE_PATH.is_file())
        self.assertIsNotNone(pipeline)

    def test_zero_hue_and_neutral_saturation_produce_identity(self):
        matrix = pipeline.build_hue_saturation_matrix(0.0, 100.0)
        expected = pipeline.identity_matrix()
        for actual, wanted in zip(matrix, expected):
            self.assertAlmostEqual(actual, wanted, places=8)

    def test_zero_saturation_maps_each_channel_to_the_same_luminance(self):
        matrix = pipeline.build_hue_saturation_matrix(0.0, 0.0)
        for row in range(3):
            values = matrix[row * 3:(row + 1) * 3]
            self.assertAlmostEqual(values[0], 0.299, places=5)
            self.assertAlmostEqual(values[1], 0.587, places=5)
            self.assertAlmostEqual(values[2], 0.114, places=5)

    def test_hue_rotation_preserves_neutral_axis_and_changes_chroma(self):
        matrix = pipeline.build_hue_saturation_matrix(90.0, 100.0)
        for row in range(3):
            self.assertAlmostEqual(sum(matrix[row * 3:(row + 1) * 3]), 1.0, places=6)
        identity = pipeline.identity_matrix()
        self.assertNotEqual(matrix, identity)

    def test_saturation_scales_chroma_without_changing_luma(self):
        neutral = pipeline.build_hue_saturation_matrix(0.0, 0.0)
        vivid = pipeline.build_hue_saturation_matrix(0.0, 150.0)
        for row in range(3):
            self.assertAlmostEqual(sum(neutral[row * 3:(row + 1) * 3]), 1.0, places=6)
            self.assertAlmostEqual(sum(vivid[row * 3:(row + 1) * 3]), 1.0, places=6)
        self.assertGreater(vivid[0], neutral[0])

    def test_adjustment_composes_after_original_display_matrix(self):
        base = (1.0, 0.1, 0.0, 0.0, 1.0, 0.2, 0.1, 0.0, 1.0)
        adjustment = pipeline.build_hue_saturation_matrix(35.0, 130.0)
        composed = pipeline.compose_color_matrix(base, adjustment)
        self.assertEqual(len(composed), 9)
        self.assertNotEqual(composed, base)
        identity = pipeline.identity_matrix()
        self.assertEqual(pipeline.compose_color_matrix(base, identity), base)

    def test_matrix_multiplication_is_row_major(self):
        left = (1, 2, 3, 4, 5, 6, 7, 8, 9)
        right = pipeline.identity_matrix()
        self.assertEqual(pipeline.multiply_matrices(left, right), left)
        self.assertEqual(pipeline.multiply_matrices(right, left), left)

    def test_s31_32_encoding_round_trips_positive_negative_and_zero(self):
        for value in (0.0, 1.0, -1.0, 0.5, -0.25, 3.75):
            encoded = pipeline.encode_s31_32(value)
            self.assertAlmostEqual(pipeline.decode_s31_32(encoded), value, places=9)

    def test_randr_32_bit_words_round_trip_a_ctm_blob(self):
        matrix = pipeline.build_hue_saturation_matrix(47.0, 140.0)
        words = pipeline.pack_randr_ctm(matrix)
        self.assertEqual(len(words), 18)
        unpacked = pipeline.unpack_randr_ctm(words)
        for actual, wanted in zip(unpacked, matrix):
            self.assertAlmostEqual(actual, wanted, places=8)

    def test_color_controls_reject_values_outside_supported_ui_range(self):
        for values in ((181.0, 100.0), (-181.0, 100.0), (0.0, -0.1), (0.0, 200.1)):
            with self.assertRaises(ValueError):
                pipeline.build_hue_saturation_matrix(*values)

    def test_neutral_white_point_is_identity(self):
        self.assertEqual(pipeline.build_white_balance_matrix(6500), pipeline.identity_matrix())

    def test_white_point_transform_warms_and_cools_output(self):
        warm = pipeline.build_white_balance_matrix(3500)
        cool = pipeline.build_white_balance_matrix(9000)
        self.assertEqual(len(warm), 9)
        self.assertEqual(len(cool), 9)
        self.assertNotEqual(warm, cool)
        self.assertGreater(sum(warm[0:3]), sum(warm[6:9]))
        self.assertGreater(sum(cool[6:9]), sum(cool[0:3]))

    def test_white_point_rejects_unsupported_temperature(self):
        for temperature in (0, 2499, 10001, float("nan")):
            with self.assertRaises(ValueError):
                pipeline.build_white_balance_matrix(temperature)

    def test_composed_matrix_is_finite_and_within_hardware_safety_bound(self):
        for hue in range(-180, 181, 15):
            for saturation in (0, 50, 100, 150, 200):
                matrix = pipeline.build_hue_saturation_matrix(hue, saturation)
                self.assertTrue(all(math.isfinite(value) for value in matrix))
                self.assertTrue(all(abs(value) <= 4.0 for value in matrix))
        for temperature in range(2500, 10001, 250):
            matrix = pipeline.build_white_balance_matrix(temperature)
            self.assertTrue(all(math.isfinite(value) for value in matrix))
            self.assertTrue(all(abs(value) <= 4.0 for value in matrix))


if __name__ == "__main__":
    unittest.main()
