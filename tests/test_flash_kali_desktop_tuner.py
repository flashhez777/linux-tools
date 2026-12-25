#!/usr/bin/env python3
"""Regression tests for the FLASH Kali Linux desktop/OLED profile tuner."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash-kali-desktop-tuner.py"
SPEC = importlib.util.spec_from_file_location("flash_kali_desktop_tuner", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class DesktopDetectionTests(unittest.TestCase):
    def test_maps_linux_file_manager_desktop_entries(self):
        self.assertEqual(MODULE.normalize_file_manager("thunar.desktop"), "thunar")
        self.assertEqual(MODULE.normalize_file_manager("org.gnome.Nautilus.desktop"), "nautilus")
        self.assertEqual(MODULE.normalize_file_manager("org.kde.dolphin.desktop"), "dolphin")
        self.assertEqual(MODULE.normalize_file_manager("nemo.desktop"), "nemo")
        self.assertEqual(MODULE.normalize_file_manager("unknown.desktop"), "unknown")


class FileManagerProfileTests(unittest.TestCase):
    def test_thunar_profile_uses_native_xfconf_preferences(self):
        profile = MODULE.thunar_profile()
        self.assertEqual(profile["/default-view"], ("ThunarDetailsView", "string"))
        self.assertEqual(profile["/last-view"], ("ThunarDetailsView", "string"))
        self.assertEqual(profile["/last-show-hidden"], ("false", "bool"))
        self.assertEqual(profile["/last-statusbar-visible"], ("true", "bool"))
        self.assertEqual(profile["/misc-folders-first"], ("true", "bool"))
        self.assertEqual(profile["/misc-hidden-last"], ("true", "bool"))
        self.assertEqual(profile["/misc-full-path-in-tab-title"], ("true", "bool"))
        self.assertEqual(profile["/misc-thumbnail-mode"], ("only-local", "string"))

    def test_nautilus_profile_uses_supported_schema_values(self):
        profile = MODULE.nautilus_profile()
        self.assertEqual(profile["default-folder-viewer"], "'list-view'")
        self.assertEqual(profile["show-image-thumbnails"], "'local-only'")
        self.assertNotIn("show-hidden-files", profile)

    def test_dolphin_uses_upstream_documented_kconfig_keys(self):
        self.assertEqual(MODULE.file_manager_support("dolphin"), "managed")
        self.assertEqual(MODULE.dolphin_general_profile()[("General", "GlobalViewProps")], "true")
        self.assertEqual(MODULE.dolphin_general_profile()[("General", "ShowFullPathInTitlebar")], "true")
        view = MODULE.dolphin_global_view_profile()
        self.assertEqual(view[("Dolphin", "ViewMode")], "1")
        self.assertEqual(view[("Dolphin", "SortFoldersFirst")], "true")
        self.assertEqual(view[("Settings", "HiddenFilesShown")], "false")
        self.assertEqual(view[("Dolphin", "PreviewsShown")], "false")


class MotionAndCompositorProfileTests(unittest.TestCase):
    def test_gnome_reduced_motion_maps_to_native_gsettings(self):
        profile = MODULE.gsettings_motion_profile("gnome", "reduced")
        self.assertEqual(profile[("org.gnome.desktop.interface", "enable-animations")], "false")

    def test_cinnamon_mate_and_xfce_have_separate_native_motion_controls(self):
        cinnamon = MODULE.gsettings_motion_profile("cinnamon", "reduced")
        mate = MODULE.gsettings_motion_profile("mate", "reduced")
        xfce = MODULE.xfconf_motion_profile("reduced")
        self.assertEqual(cinnamon[("org.cinnamon.desktop.interface", "enable-animations")], "false")
        self.assertEqual(mate[("org.mate.interface", "gtk-enable-animations")], "false")
        self.assertEqual(xfce["/Gtk/EnableAnimations"], ("false", "bool"))
        self.assertEqual(xfce["/Gtk/CursorBlink"], ("false", "bool"))

    def test_balanced_motion_retains_native_animation_support(self):
        self.assertEqual(
            MODULE.gsettings_motion_profile("gnome", "balanced")[
                ("org.gnome.desktop.interface", "enable-animations")
            ],
            "true",
        )
        self.assertEqual(
            MODULE.kde_animation_factor("balanced"),
            "0.5",
        )
        self.assertEqual(MODULE.kde_animation_factor("reduced"), "0")

    def test_full_motion_enables_animations_on_each_supported_desktop(self):
        for desktop, key in (
            ("gnome", "enable-animations"),
            ("cinnamon", "enable-animations"),
            ("mate", "gtk-enable-animations"),
        ):
            schema = {
                "gnome": "org.gnome.desktop.interface",
                "cinnamon": "org.cinnamon.desktop.interface",
                "mate": "org.mate.interface",
            }[desktop]
            self.assertEqual(MODULE.gsettings_motion_profile(desktop, "full")[(schema, key)], "true")
        xfce = MODULE.xfconf_motion_profile("full")
        self.assertEqual(xfce["/Gtk/EnableAnimations"], ("true", "bool"))
        self.assertEqual(xfce["/Gtk/CursorBlink"], ("true", "bool"))
        self.assertEqual(MODULE.kde_animation_factor("full"), "1.0")

    def test_reduced_motion_still_disables_native_animation_controls(self):
        self.assertEqual(MODULE.xfconf_motion_profile("reduced")["/Gtk/EnableAnimations"], ("false", "bool"))
        self.assertEqual(MODULE.xfconf_motion_profile("reduced")["/Gtk/CursorBlink"], ("false", "bool"))
        self.assertEqual(MODULE.kde_animation_factor("reduced"), "0")

    def test_full_picom_profile_animates_window_open_close_minimize_restore_and_geometry(self):
        config = MODULE.picom_animation_config("full", animation_scripts=True, backend="xrender")
        for value in (
            "backend = \"xrender\";",
            "vsync = true;",
            "fading = true;",
            "triggers = [ \"open\" ];",
            "triggers = [ \"close\" ];",
            "triggers = [ \"show\" ];",
            "triggers = [ \"hide\" ];",
            "triggers = [ \"geometry\" ];",
            "preset = \"appear\";",
            "preset = \"disappear\";",
            "preset = \"slide-in\";",
            "preset = \"slide-out\";",
            "preset = \"geometry-change\";",
        ):
            self.assertIn(value, config)

    def test_legacy_picom_profile_keeps_fade_animations_without_unsupported_scripts(self):
        config = MODULE.picom_animation_config("full", animation_scripts=False, backend="xrender")
        self.assertIn("fading = true;", config)
        self.assertIn("fade-in-step", config)
        self.assertIn("fade-out-step", config)
        self.assertNotIn("animations =", config)

    def test_balanced_profile_uses_fades_without_experimental_geometry_scripts(self):
        config = MODULE.picom_animation_config("balanced", animation_scripts=True, backend="xrender")
        self.assertIn("fading = true;", config)
        self.assertNotIn("animations =", config)

    def test_reduced_motion_profile_does_not_enable_compositor_animations(self):
        config = MODULE.picom_animation_config("reduced", animation_scripts=True, backend="xrender")
        self.assertIn("fading = false;", config)
        self.assertNotIn("animations =", config)

    def test_glx_backend_is_selected_only_when_opengl_33_is_available(self):
        self.assertTrue(MODULE.opengl_version_supports_glx("4.6 (Compatibility Profile)"))
        self.assertTrue(MODULE.opengl_version_supports_glx("3.3 Mesa 24.0"))
        self.assertFalse(MODULE.opengl_version_supports_glx("3.2 Mesa 20.0"))
        self.assertFalse(MODULE.opengl_version_supports_glx("OpenGL ES 3.2"))
        self.assertFalse(MODULE.opengl_version_supports_glx("unknown"))

    def test_autostart_wrapper_uses_animation_only_entrypoint_and_is_marked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wrapper = root / "bin/flash-kali-desktop-animations-autostart"
            desktop = root / "config/autostart/flash-kali-desktop-animations.desktop"
            with (
                patch.object(MODULE, "ANIMATION_AUTOSTART_WRAPPER", wrapper),
                patch.object(MODULE, "ANIMATION_AUTOSTART_FILE", desktop),
                patch.object(MODULE, "SCRIPT_PATH", root / "share/flash-kali-desktop-tuner.py"),
            ):
                messages = MODULE.install_animation_autostart()
            self.assertTrue(wrapper.is_file())
            self.assertTrue(desktop.is_file())
            self.assertIn(MODULE.ANIMATION_AUTOSTART_MARKER, wrapper.read_text(encoding="utf-8"))
            self.assertIn("animations apply", wrapper.read_text(encoding="utf-8"))
            self.assertIn(MODULE.ANIMATION_AUTOSTART_MARKER, desktop.read_text(encoding="utf-8"))
            self.assertTrue(wrapper.stat().st_mode & 0o111)
            self.assertTrue(any("installed" in item.lower() for item in messages))

    def test_autostart_preserves_unmanaged_desktop_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wrapper = root / "bin/flash-kali-desktop-animations-autostart"
            desktop = root / "config/autostart/flash-kali-desktop-animations.desktop"
            desktop.parent.mkdir(parents=True)
            desktop.write_text("[Desktop Entry]\\nName=User Startup\\n", encoding="utf-8")
            with (
                patch.object(MODULE, "ANIMATION_AUTOSTART_WRAPPER", wrapper),
                patch.object(MODULE, "ANIMATION_AUTOSTART_FILE", desktop),
                patch.object(MODULE, "SCRIPT_PATH", root / "desktop-tuner.py"),
            ):
                messages = MODULE.install_animation_autostart()
            self.assertEqual(desktop.read_text(encoding="utf-8"), "[Desktop Entry]\\nName=User Startup\\n")
            self.assertTrue(any("not FLASH-managed" in item for item in messages))

    def test_xfce_animation_engine_skips_wayland_and_non_xfce_desktops(self):
        with (
            patch.dict(MODULE.os.environ, {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}, clear=True),
            patch.object(MODULE, "detect_desktop", return_value="xfce"),
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/picom"),
            patch.object(MODULE, "run") as run_mock,
        ):
            messages = MODULE.apply_desktop_animation_engine("xfce", "full", MODULE.load_state())
        run_mock.assert_not_called()
        self.assertTrue(any("X11" in item or "Wayland" in item for item in messages))

        with (
            patch.dict(MODULE.os.environ, {"DISPLAY": ":0"}, clear=True),
            patch.object(MODULE, "detect_desktop", return_value="plasma"),
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/picom"),
            patch.object(MODULE, "run") as run_mock,
        ):
            messages = MODULE.apply_desktop_animation_engine("plasma", "full", MODULE.load_state())
        run_mock.assert_not_called()
        self.assertTrue(any("native" in item.lower() for item in messages))

    def test_xfwm_profile_uses_native_vblank_auto_and_compositing(self):
        profile = MODULE.xfwm_profile("auto")
        self.assertEqual(profile["/general/vblank_mode"], ("auto", "string"))
        self.assertEqual(profile["/general/use_compositing"], ("true", "bool"))

    def test_vblank_mode_is_validated(self):
        for value in ("auto", "glx", "xpresent", "off"):
            self.assertEqual(MODULE.validate_vblank(value), value)
        with self.assertRaises(ValueError):
            MODULE.validate_vblank("force")


class OledAppearanceIntegrationTests(unittest.TestCase):
    def test_apply_invokes_installed_oled_theme_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-oled-dark-mode-kali.sh"
            script.write_text('#!/usr/bin/env bash\nprintf "OLED:%s\\n" "$*"\n', encoding="utf-8")
            with patch.object(MODULE, "OLED_THEME_COMMAND", script):
                messages = MODULE.apply_oled_appearance()
        self.assertIn("OLED:apply --desktop auto", "\n".join(messages))

    def test_restore_invokes_oled_engine_only_when_a_backup_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-oled-dark-mode-kali.sh"
            script.write_text('#!/usr/bin/env bash\nprintf "OLED:%s\\n" "$*"\n', encoding="utf-8")
            manifest = Path(temp) / "manifest"
            manifest.write_text("ABSENT|.config/gtk-3.0/gtk.css\n", encoding="utf-8")
            with patch.object(MODULE, "OLED_THEME_COMMAND", script), patch.object(MODULE, "OLED_STATE_MANIFEST", manifest):
                messages = MODULE.restore_oled_appearance()
        self.assertIn("OLED:restore", "\n".join(messages))

    def test_restore_skips_when_no_oled_backup_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-oled-dark-mode-kali.sh"
            script.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            manifest = Path(temp) / "missing-manifest"
            with patch.object(MODULE, "OLED_THEME_COMMAND", script), patch.object(MODULE, "OLED_STATE_MANIFEST", manifest):
                messages = MODULE.restore_oled_appearance()
        self.assertTrue(any("no saved flash oled appearance" in item.lower() for item in messages))


class DwmAppearanceTests(unittest.TestCase):
    def test_dwm_fragment_uses_fallen_angelcore_monochrome_palette(self):
        fragment = MODULE.build_dwm_oled_fragment()
        for value in (
            "#07080B", "#0D1016", "#2A303A", "#DDE1E8",
            "#343A45", "#E9EBF0",
            "SchemeNorm", "SchemeSel", "borderpx",
        ):
            self.assertIn(value, fragment)
        self.assertIn("manual", fragment.lower())
        self.assertIn("replace the existing borderpx and colors declarations", fragment.lower())
        self.assertNotIn("static const char flash_norm_fg", fragment)

    def test_fragment_restore_only_removes_unchanged_generated_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "dwm-oled-colors.h"
            path.write_text(MODULE.build_dwm_oled_fragment())
            self.assertTrue(MODULE.remove_dwm_fragment(path))
            self.assertFalse(path.exists())
            path.write_text(MODULE.build_dwm_oled_fragment() + "\n/* user edit */\n")
            self.assertFalse(MODULE.remove_dwm_fragment(path))
            self.assertTrue(path.exists())


class AnimatedWallpaperIntegrationTests(unittest.TestCase):
    def test_apply_starts_the_animated_wallpaper_when_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-kali-animated-wallpaper.sh"
            script.write_text("# FLASH_KALI_ANIMATED_WALLPAPER_V1\\n", encoding="utf-8")
            completed = MODULE.subprocess.CompletedProcess(
                args=["bash", str(script), "start"], returncode=0,
                stdout="WALLPAPER:start\\n", stderr=""
            )
            with (
                patch.object(MODULE, "detect_desktop", return_value="plasma"),
                patch.object(MODULE, "ANIMATED_WALLPAPER_COMMAND", script),
                patch.object(MODULE, "run", return_value=completed) as run_mock,
            ):
                messages = MODULE.apply_animated_wallpaper()
            self.assertEqual(run_mock.call_args.args[0], ["bash", str(script), "start"])
        self.assertIn("WALLPAPER:start", "\\n".join(messages))

    def test_restore_stops_the_animated_wallpaper_when_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-kali-animated-wallpaper.sh"
            script.write_text("# FLASH_KALI_ANIMATED_WALLPAPER_V1\\n", encoding="utf-8")
            completed = MODULE.subprocess.CompletedProcess(
                args=["bash", str(script), "stop"], returncode=0,
                stdout="WALLPAPER:stop\\n", stderr=""
            )
            with (
                patch.object(MODULE, "ANIMATED_WALLPAPER_COMMAND", script),
                patch.object(MODULE, "run", return_value=completed) as run_mock,
            ):
                messages = MODULE.restore_animated_wallpaper()
            self.assertEqual(run_mock.call_args.args[0], ["bash", str(script), "stop"])
        self.assertIn("WALLPAPER:stop", "\\n".join(messages))

    def test_apply_skips_cleanly_when_wallpaper_engine_is_not_installed(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "missing-wallpaper.sh"
            with patch.object(MODULE, "ANIMATED_WALLPAPER_COMMAND", script):
                messages = MODULE.apply_animated_wallpaper()
        self.assertTrue(any("not installed" in item.lower() for item in messages))

class XfceRecoveryTests(unittest.TestCase):
    def test_clean_xfdesktop_restart_drops_inherited_preload(self):
        self.assertTrue(callable(getattr(MODULE, "restart_xfce_desktop_clean", None)))
        with patch.object(MODULE, "detect_desktop", return_value="xfce"), \
             patch.object(MODULE.shutil, "which", return_value="/usr/bin/xfdesktop"), \
             patch.object(MODULE, "run") as run_mock, \
             patch.object(MODULE.subprocess, "Popen") as popen_mock, \
             patch.dict(MODULE.os.environ, {"LD_PRELOAD": "/tmp/flash-test.so"}):
            message = MODULE.restart_xfce_desktop_clean()
        self.assertIn("xfdesktop", message.lower())
        self.assertEqual(run_mock.call_args.args[0], ["xfdesktop", "--quit"])
        launch_env = popen_mock.call_args.kwargs["env"]
        self.assertNotIn("LD_PRELOAD", launch_env)

class DesktopRepairTests(unittest.TestCase):
    def test_repair_restores_saved_theme_then_reapplies_the_new_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "flash-oled-dark-mode-kali.sh"
            script.write_text("#!/usr/bin/env bash\\n# FLASH_OLED_DARK_MODE_KALI_V1\\n", encoding="utf-8")
            completed = MODULE.subprocess.CompletedProcess(
                args=["bash", str(script), "repair"], returncode=0,
                stdout="ANGELCORE_REPAIRED\\n", stderr=""
            )
            with (
                patch.object(MODULE, "OLED_THEME_COMMAND", script),
                patch.object(MODULE.os, "geteuid", return_value=1000),
                patch.object(MODULE, "run", return_value=completed) as run_mock,
            ):
                self.assertEqual(MODULE.repair_desktop(MODULE.argparse.Namespace()), 0)
            self.assertEqual(
                run_mock.call_args.args[0],
                ["bash", str(script), "repair"],
            )


if __name__ == "__main__":
    unittest.main()
