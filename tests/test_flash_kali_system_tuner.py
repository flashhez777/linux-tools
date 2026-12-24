#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash-kali-system-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_kali_system_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class DwmDetectionTests(unittest.TestCase):
    def test_detects_suckless_dwm_only(self):
        self.assertTrue(MODULE.detect_dwm("dwm"))
        self.assertFalse(MODULE.detect_dwm("xfwm4"))
        self.assertFalse(MODULE.detect_dwm("i3"))

    def test_detects_dwm_process_fallback(self):
        with patch.object(MODULE, "detect_window_manager", return_value="dwm"):
            self.assertTrue(MODULE.detect_dwm())


class PicomProfileTests(unittest.TestCase):
    def test_generated_profile_disables_expensive_effects_and_keeps_vsync(self):
        config = MODULE.build_picom_config("glx")
        self.assertIn('backend = "glx";', config)
        self.assertIn("vsync = true;", config)
        self.assertIn("shadow = false;", config)
        self.assertIn("fading = false;", config)
        self.assertIn("use-damage = true;", config)

    def test_rejects_unknown_backend(self):
        with self.assertRaises(ValueError):
            MODULE.build_picom_config("invalid")

    def test_profile_is_created_without_touching_user_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            self.assertEqual(MODULE.write_dwm_profile(target, "xrender"), "created")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("xrender"))
            self.assertEqual(MODULE.write_dwm_profile(target, "xrender"), "already-current")

    def test_existing_custom_profile_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text("user settings\n")
            with self.assertRaises(FileExistsError):
                MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(target.read_text(), "user settings\n")

    def test_restore_removes_only_unmodified_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_picom_config("glx"))
            self.assertTrue(MODULE.remove_dwm_profile(target))
            self.assertFalse(target.exists())

    def test_restore_preserves_user_modified_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_picom_config("glx") + "# user edit\n")
            self.assertFalse(MODULE.remove_dwm_profile(target))
            self.assertTrue(target.exists())


class CompositorSafetyTests(unittest.TestCase):
    def test_does_not_replace_an_existing_compositor(self):
        with patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE.shutil, "which", return_value="/usr/bin/picom"), \
             patch.object(MODULE, "detect_compositors", return_value=["compton"]):
            self.assertIn("Existing compositor", MODULE.start_picom(Path("/unused")))

    def test_auto_backend_falls_back_to_xrender_without_glxinfo(self):
        with patch.object(MODULE.shutil, "which", return_value=None):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "xrender")

    def test_explicit_backend_is_respected(self):
        self.assertEqual(MODULE.choose_picom_backend("glx"), "glx")
        self.assertEqual(MODULE.choose_picom_backend("xrender"), "xrender")

    def test_auto_backend_requires_opengl_33_and_direct_rendering(self):
        from types import SimpleNamespace
        output = "direct rendering: Yes\nOpenGL version string: 3.2 Mesa 22.0\n"
        with patch.object(MODULE.shutil, "which", return_value="/usr/bin/glxinfo"), \
             patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout=output)):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "xrender")

    def test_auto_backend_selects_glx_with_direct_opengl_33_or_newer(self):
        from types import SimpleNamespace
        output = "direct rendering: Yes\nOpenGL version string: 4.6 Mesa 24.0\n"
        with patch.object(MODULE.shutil, "which", return_value="/usr/bin/glxinfo"), \
             patch.object(MODULE.os, "environ", {"DISPLAY": ":0"}), \
             patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout=output)):
            self.assertEqual(MODULE.choose_picom_backend("auto"), "glx")


if __name__ == "__main__":
    unittest.main()
