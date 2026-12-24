#!/usr/bin/env python3
"""Contract tests for the XRandR CRTC CTM control helper."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "flash-intel-ctm.c"


class IntelCtmHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8") if SOURCE.exists() else ""

    def test_ctm_helper_exists_and_has_a_standalone_probe_and_set_cli(self):
        self.assertTrue(SOURCE.is_file())
        for token in ('"probe"', '"set"', "XOpenDisplay", "XRRGetScreenResourcesCurrent"):
            self.assertIn(token, self.source)

    def test_ctm_uses_real_randr_property_and_s31_32_representation(self):
        for token in ('"CTM"', "XRRQueryOutputProperty", "XRRGetOutputProperty",
                      "XRRChangeOutputProperty", "XA_INTEGER", "PropModeReplace",
                      "CTM_SIGN_BIT", "CTM_WORDS", "decode_s31_32"):
            self.assertIn(token, self.source)

    def test_cloned_outputs_are_detected_and_rejected_before_change(self):
        self.assertIn("shared_crtc", self.source)
        self.assertIn("shares a CRTC with another connected output", self.source)

    def test_helper_is_unprivileged_and_does_not_take_drm_master(self):
        self.assertNotIn("drmSetMaster", self.source)
        self.assertNotIn("drmDropMaster", self.source)
        self.assertNotIn("/dev/dri", self.source)
        self.assertNotIn("ioctl(", self.source)

    def test_matrix_write_has_bounds_readback_and_error_checks(self):
        for token in ("CTM_MAX_ABS", "isfinite", "get_ctm(display, output",
                      "CTM update read-back differs", "XSync"):
            self.assertIn(token, self.source)

    def test_headless_installer_keeps_color_pipeline_and_ctm_restore_hooks(self):
        installer = (ROOT / "flash-intel-color.sh").read_text(encoding="utf-8")
        self.assertFalse((ROOT / "flash-intel-control-center.py").exists())
        for token in (
            "install_headless_components", "COLOR_PIPELINE_FILE",
            "flash_intel_color_pipeline.py", "CTM_RESTORE_FILE",
            "flash_intel_ctm_restore.py", "CTM_HELPER",
            "flash-intel-ctm.c", "flash-intel-color-ctm-helper",
        ):
            self.assertIn(token, installer)
        self.assertIn('python3 "$CTM_RESTORE_FILE"', installer)


if __name__ == "__main__":
    unittest.main()
