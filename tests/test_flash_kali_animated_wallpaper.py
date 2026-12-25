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
                      "WALLPAPER_IMAGE", "rsvg-convert", "generate_wallpaper",
                      "ffmpeg", "LOWPAPER_PATH", "mpv"):
            self.assertIn(value, self.source)
        self.assertNotIn("sudo ", self.source)
        self.assertNotIn("rm -rf /home", self.source)

    def test_controller_generates_an_eight_second_animated_loop_from_the_4k_svg(self):
        for value in ("drawgrid=", "drawbox=", "mod(t*120,iw)", "mod(t*67.5,ih)",
                      "-t 8 -r 12", "libx264", "No neon colors or remote video are used",
                      "color=0xE9EBF0@0.10", "color=0xAEB4BF@0.07"):
            self.assertIn(value, self.source)
        self.assertNotIn("0x00E5C0", self.source)
        self.assertNotIn("0x60A5FA", self.source)

    def test_controller_uses_fallen_angelcore_wallpaper_and_isolates_new_cache(self):
        self.assertIn("flash-fallen-angelcore-wallpaper.svg", self.source)
        self.assertIn("angelcore-v1", self.source)
        self.assertNotIn("flash-elliot-mr-robot-oled-wallpaper.svg", self.source)

    def test_fullscreen_auto_pause_is_enabled_in_the_pinned_backend(self):
        self.assertIn("AUTOPAUSE=1", self.backend)
        self.assertIn("FULLSCREEN", self.backend)
        self.assertIn("MAXIMIZED_VERT", self.backend)

    def test_xfce_animated_wallpaper_uses_picom_backed_transparent_desktop_layer(self):
        self.assertIn("is_xfce_session()", self.source)
        self.assertIn("restore_xfce_desktop", self.source)
        self.assertIn("picom", self.backend)
        self.assertIn("xfwm4", self.backend)
        self.assertNotIn("Xfce animation overlay has been disabled by FLASH", self.backend)
        self.assertNotIn("native Xfce static wallpaper; the Xfce animation overlay has been disabled", self.source)
        self.assertIn("startup on", self.source)

    def test_lowpaper_detects_xfce_without_xdg_current_desktop(self):
        self.assertIn("XDG_SESSION_DESKTOP", self.backend)
        self.assertIn("DESKTOP_SESSION", self.backend)
        self.assertIn("pgrep -x xfdesktop", self.backend)
        self.assertIn("pgrep -x xfce4-panel", self.backend)

    def test_vendored_lowpaper_is_pinned_and_mit_licensed(self):
        self.assertTrue(BACKEND.is_file())
        self.assertTrue(LICENSE.is_file())
        self.assertIn("Pinned commit: b1f780329fa9b9b658df646f6b69a3391d6764fa", self.backend)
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
        self.assertIn('case "$key" in', self.backend)
        self.assertNotIn("eval", self.backend)

if __name__ == "__main__":
    unittest.main()
