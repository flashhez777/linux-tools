#!/usr/bin/env python3
"""Regression tests for FLASH GeForce NOW controller bridging and Ultimate profiles."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("flash_geforcenow_kali", ROOT / "flash-geforcenow-kali.py")
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)


class UltimateProfileTests(unittest.TestCase):
    def test_ultimate_streaming_targets_reflect_current_nvidia_recommendations(self):
        profiles = app.ULTIMATE_STREAMING_PROFILES
        self.assertEqual(profiles["competitive-360"]["minimum_mbps"], 55)
        self.assertEqual(profiles["fhd240"]["minimum_mbps"], 35)
        self.assertEqual(profiles["competitive-240"]["minimum_mbps"], 55)
        self.assertEqual(profiles["qhd120"]["minimum_mbps"], 35)
        self.assertEqual(profiles["4k120"]["minimum_mbps"], 45)
        self.assertEqual(profiles["5k120"]["minimum_mbps"], 65)
        self.assertEqual(profiles["cinematic"]["minimum_mbps"], 100)

    def test_profile_assessment_marks_low_bandwidth_without_claiming_to_apply_settings(self):
        result = app.assess_ultimate_profile("5k120", 50.0)
        self.assertEqual(result["bandwidth_status"], "below_minimum")
        self.assertIn("does not change", result["entitlement_note"].lower())

    def test_profile_assessment_reports_headroom_when_bandwidth_is_sufficient(self):
        result = app.assess_ultimate_profile("4k120", 70.0)
        self.assertEqual(result["bandwidth_status"], "headroom")
        self.assertEqual(result["recommended_headroom_mbps"], 56.25)


class UltimateLinuxFeatureMatrixTests(unittest.TestCase):
    def test_feature_matrix_distinguishes_linux_native_from_experimental_browser(self):
        matrix = app.ULTIMATE_LINUX_FEATURE_MATRIX
        self.assertEqual(matrix["supported_linux_os"], "Ubuntu 24.04 LTS")
        self.assertIn("Kali", matrix["kali_status"])
        self.assertIn("native linux app", matrix["recommended_client"].lower())
        self.assertIn("not listed", matrix["browser_status"].lower())

    def test_linux_matrix_covers_high_refresh_hardware_gates_and_latency(self):
        matrix = app.ULTIMATE_LINUX_FEATURE_MATRIX
        self.assertIn("5K/120 FPS", matrix["high_refresh_modes"])
        self.assertIn("RTX 5080 Ready", matrix["high_refresh_modes"])
        self.assertEqual(matrix["latency_recommended_ms"], 40)
        self.assertEqual(matrix["latency_maximum_ms"], 80)

    def test_profile_notes_do_not_claim_linux_reflex_competitive_mode(self):
        notes = app.ULTIMATE_STREAMING_PROFILES["competitive-360"]["notes"].lower()
        self.assertIn("linux", notes)
        self.assertIn("custom", notes)
        self.assertIn("windows-only", notes)

    def test_feature_report_explains_network_quality_tradeoffs(self):
        report = app.format_ultimate_features().lower()
        for phrase in ("ubuntu 24.04 lts", "kali", "40 ms", "80 ms", "wired ethernet", "custom mode"):
            self.assertIn(phrase, report)

    def test_feature_report_lists_current_linux_codec_and_display_limitations(self):
        report = app.format_ultimate_features().lower()
        for phrase in ("hdr", "av1", "cloud g-sync", "ai scaling", "video recording"):
            self.assertIn(phrase, report)
        self.assertIn("surround sound", report)


    def test_linux_high_refresh_bandwidth_recommendation_uses_55_mbps(self):
        message = app.bandwidth_recommendation(50.0).lower()
        self.assertIn("below the 55 mbps", message)
        self.assertIn("qhd/240 or fhd/360", message)


class NetworkDetailsTests(unittest.TestCase):
    def test_parse_wifi_link_includes_signal_tx_rate_and_frequency(self):
        report = app.parse_wifi_link(
            "Connected to 00:11:22:33:44:55\n\tfreq: 5180\n\tsignal: -53 dBm\n\ttx bitrate: 866.7 MBit/s"
        )
        self.assertEqual(report["frequency_mhz"], 5180)
        self.assertEqual(report["signal_dbm"], -53)
        self.assertEqual(report["tx_bitrate_mbps"], 866.7)

    def test_qdisc_inspection_is_read_only_and_identifies_cake_and_fq_codel(self):
        self.assertEqual(app.parse_qdisc("qdisc cake 8001: root bandwidth 900Mbit"), "cake")
        self.assertEqual(app.parse_qdisc("qdisc fq_codel 0: root refcnt 2"), "fq_codel")
        self.assertEqual(app.parse_qdisc("qdisc pfifo_fast 0: root"), "pfifo_fast")




if __name__ == "__main__":
    unittest.main()
