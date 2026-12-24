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
    def test_generated_profile_uses_vsync_and_subtle_oled_shadows(self):
        config = MODULE.build_picom_config("glx")
        self.assertIn('backend = "glx";', config)
        self.assertIn("vsync = true;", config)
        self.assertIn("shadow = true;", config)
        self.assertIn("shadow-radius = 8;", config)
        self.assertIn("shadow-opacity = 0.28;", config)
        self.assertIn("fading = false;", config)
        self.assertIn("use-damage = true;", config)
        self.assertIn("unredir-if-possible = false;", config)

    def test_upgrade_recognizes_exact_previous_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_previous_picom_config("xrender"))
            result = MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(result, "upgraded-legacy-flash-profile")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("glx"))

    def test_upgrades_only_an_exact_legacy_flash_profile_and_disables_vsync(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_legacy_picom_config("xrender"))
            result = MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(result, "upgraded-legacy-flash-profile")
            self.assertEqual(target.read_text(), MODULE.build_picom_config("glx"))
            self.assertIn("vsync = false;", target.read_text())

    def test_restore_removes_legacy_flash_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            target.write_text(MODULE.build_legacy_picom_config("xrender"))
            self.assertTrue(MODULE.remove_dwm_profile(target))
            self.assertFalse(target.exists())

    def test_picom_profile_symlinks_are_never_followed_or_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "picom-dwm.conf"
            original = Path(temp) / "user-picom.conf"
            original.write_text("custom user profile\n")
            target.symlink_to(original)
            with self.assertRaises(FileExistsError):
                MODULE.write_dwm_profile(target, "glx")
            self.assertEqual(original.read_text(), "custom user profile\n")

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



class DwmSessionServiceTests(unittest.TestCase):
    def test_imports_display_environment_from_current_users_dwm_process(self):
        import tempfile
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "4321"
            proc.mkdir()
            (proc / "status").write_text("Name:\tdwm\nUid:\t1000\t1000\t1000\t1000\n")
            (proc / "environ").write_bytes(
                b"DISPLAY=:77\0XAUTHORITY=/tmp/dwm-auth\0XDG_RUNTIME_DIR=/run/user/1000\0"
            )
            with patch.dict(MODULE.os.environ, {}, clear=True), \
                 patch.object(MODULE.os, "geteuid", return_value=1000), \
                 patch.object(MODULE.shutil, "which", return_value="/usr/bin/pgrep"), \
                 patch.object(MODULE, "run", return_value=SimpleNamespace(returncode=0, stdout="4321\n")):
                self.assertTrue(MODULE.import_dwm_session_environment(Path(temp)))
                self.assertEqual(MODULE.os.environ.get("DISPLAY"), ":77")
                self.assertEqual(MODULE.os.environ.get("XAUTHORITY"), "/tmp/dwm-auth")

    def test_dwm_service_creates_flash_profile_and_starts_only_through_safe_gate(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "picom-dwm.conf"
            env = {"DISPLAY": ":1"}
            with patch.dict(MODULE.os.environ, env, clear=True), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "choose_picom_backend", return_value="xrender"), \
                 patch.object(MODULE, "start_picom", return_value="started") as start:
                result = MODULE.manage_dwm_session(config)
            self.assertIn("started", result)
            self.assertEqual(config.read_text(), MODULE.build_picom_config("xrender"))
            start.assert_called_once_with(config)

    def test_dwm_service_never_starts_picom_with_a_user_modified_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "picom-dwm.conf"
            config.write_text("user-owned Picom settings\n")
            with patch.dict(MODULE.os.environ, {"DISPLAY": ":1"}), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "choose_picom_backend", return_value="xrender"), \
                 patch.object(MODULE, "start_picom") as start:
                result = MODULE.manage_dwm_session(config)
            self.assertIn("preserved", result.lower())
            start.assert_not_called()
            self.assertEqual(config.read_text(), "user-owned Picom settings\n")

    def test_dwm_service_stops_only_flash_picom_when_dwm_is_not_active(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / "picom.pid.json"
            state.write_text('{"pid":123,"config":"/tmp/picom-dwm.conf"}')
            with patch.object(MODULE, "PID_STATE", state), \
                 patch.object(MODULE, "detect_window_manager", return_value="xfwm4"), \
                 patch.object(MODULE, "stop_our_picom", return_value="stopped FLASH Picom") as stop:
                result = MODULE.manage_dwm_session()
            self.assertIn("stopped FLASH Picom", result)
            stop.assert_called_once()



    def test_service_stops_its_picom_when_a_different_compositor_appears(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / "picom.pid.json"
            state.write_text('{"pid":123,"config":"/tmp/picom-dwm.conf"}')
            with patch.dict(MODULE.os.environ, {"DISPLAY": ":1"}), \
                 patch.object(MODULE, "PID_STATE", state), \
                 patch.object(MODULE, "detect_window_manager", return_value="dwm"), \
                 patch.object(MODULE, "import_dwm_session_environment", return_value=True), \
                 patch.object(MODULE, "detect_compositors", return_value=["picom", "compton"]), \
                 patch.object(MODULE, "stop_our_picom", return_value="stopped FLASH Picom") as stop:
                result = MODULE.manage_dwm_session()
            self.assertIn("External compositor detected", result)
            stop.assert_called_once()

    def test_daemon_rejects_root_and_normalizes_poll_interval(self):
        self.assertEqual(MODULE.normalize_daemon_interval(1), 5)
        self.assertEqual(MODULE.normalize_daemon_interval(999), 60)
        self.assertEqual(MODULE.normalize_daemon_interval(15), 15)



if __name__ == "__main__":
    unittest.main()
