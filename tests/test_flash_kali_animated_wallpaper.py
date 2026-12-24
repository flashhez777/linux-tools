#!/usr/bin/env python3
"""Regression tests for the FLASH animated wallpaper integration."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-kali-animated-wallpaper.sh"
BACKEND = ROOT / "third_party/lowpaper/lowpaper"
LICENSE = ROOT / "third_party/lowpaper/LICENSE"


class AnimatedWallpaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""
        cls.backend = BACKEND.read_text(encoding="utf-8") if BACKEND.exists() else ""

    def test_wallpaper_controller_has_stable_identity_and_shell_syntax(self):
        self.assertTrue(SCRIPT.is_file())
        self.assertIn("# FLASH_KALI_ANIMATED_WALLPAPER_V1", self.source)
        import subprocess
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_controller_is_user_scoped_and_exposes_start_stop_status(self):
        for value in ("Run as your normal desktop user", "start)", "stop)", "status)",
                      "ANIMATED_WALLPAPER_FILE", "sha256sum", "mpv"):
            self.assertIn(value, self.source)
        self.assertNotIn("sudo ", self.source)
        self.assertNotIn("rm -rf /home", self.source)

    def test_controller_verifies_the_pinned_wallpaper_asset(self):
        self.assertIn("606e45d3ce636edf0e77e7f6cda95f3d9e20560e4abfa7e07476b3cf57a1a071", self.source)

    def test_vendored_lowpaper_is_pinned_and_mit_licensed(self):
        self.assertTrue(BACKEND.is_file())
        self.assertTrue(LICENSE.is_file())
        self.assertIn("LOWPAPER_UPSTREAM_COMMIT=b1f780329fa9b9b658df646f6b69a3391d6764fa", self.backend)
        self.assertIn("MIT License", LICENSE.read_text(encoding="utf-8"))

    def test_vendored_backend_does_not_evaluate_config_or_state_as_shell(self):
        self.assertNotIn('eval "', self.backend)
        self.assertNotIn('. "$CONF"', self.backend)
        self.assertNotIn("source \"$CONF\"", self.backend)
        self.assertIn("mapfile -d '' -t saved", self.backend)
        self.assertIn("Automatic upstream self-update is disabled", self.backend)

    def test_backend_config_is_scoped_and_read_through_an_allowlist(self):
        self.assertIn("FLASH_LOWPP_CONFIG_DIR", self.backend)
        self.assertIn("read_config()", self.backend)
        self.assertIn("case $key in", self.backend)
        self.assertNotIn("eval", self.backend)

if __name__ == "__main__":
    unittest.main()
