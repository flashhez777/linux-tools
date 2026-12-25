#!/usr/bin/env python3
"""Regression tests for the persistent FLASH Kali 96-DPI / no-HiDPI override."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash-kali-display-dpi.py"
SPEC = importlib.util.spec_from_file_location("flash_kali_display_dpi", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class DpiValidationTests(unittest.TestCase):
    def test_default_is_96_dpi_and_scaling_is_one(self):
        self.assertEqual(MODULE.DEFAULT_DPI, 96)
        self.assertEqual(MODULE.validate_dpi(96), 96)
        self.assertEqual(MODULE.environment_profile(96)["GDK_SCALE"], "1")
        self.assertEqual(MODULE.environment_profile(96)["GDK_DPI_SCALE"], "1")

    def test_rejects_out_of_range_dpi_values(self):
        for value in (0, 40, 71, 241, 1000):
            with self.subTest(value=value), self.assertRaises(ValueError):
                MODULE.validate_dpi(value)

    def test_xfce_profile_disables_window_scaling_and_sets_xft_dpi(self):
        self.assertEqual(
            MODULE.xfconf_profile(96),
            {
                "/Xft/DPI": ("96", "int"),
                "/Gdk/WindowScalingFactor": ("1", "int"),
            },
        )

    def test_xdpyinfo_resolution_is_parsed_without_changing_screen_mode(self):
        self.assertEqual(
            MODULE.parse_xdpyinfo_dpi("  resolution:    192x192 dots per inch\n"),
            192,
        )
        self.assertIsNone(MODULE.parse_xdpyinfo_dpi("dimensions: 3840x2160 pixels"))
        self.assertIsNone(MODULE.parse_xdpyinfo_dpi("resolution: unknown"))


class ManagedFileTests(unittest.TestCase):
    def test_managed_file_is_created_and_updated_idempotently(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "90-flash.conf"
            first_content = f"# {MODULE.ENV_MARKER}\nA=1\n"
            second_content = f"# {MODULE.ENV_MARKER}\nA=2\n"
            first = MODULE.write_managed_file(path, MODULE.ENV_MARKER, first_content, 0o600)
            second = MODULE.write_managed_file(path, MODULE.ENV_MARKER, second_content, 0o600)
            self.assertTrue(first[0])
            self.assertTrue(second[0])
            self.assertEqual(path.read_text(encoding="utf-8"), second_content)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_unmanaged_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "90-flash.conf"
            path.write_text("USER_SETTING=keep\n", encoding="utf-8")
            ok, message = MODULE.write_managed_file(
                path, MODULE.ENV_MARKER, "# FLASH\nA=1\n", 0o600
            )
            self.assertFalse(ok)
            self.assertIn("not FLASH-managed", message)
            self.assertEqual(path.read_text(encoding="utf-8"), "USER_SETTING=keep\n")

    def test_symlink_is_never_followed_or_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target"
            target.write_text("USER_SETTING=keep\n", encoding="utf-8")
            link = root / "managed.conf"
            link.symlink_to(target)
            ok, message = MODULE.write_managed_file(
                link, MODULE.ENV_MARKER, "# FLASH\nA=1\n", 0o600
            )
            self.assertFalse(ok)
            self.assertIn("symbolic link", message)
            self.assertTrue(link.is_symlink())
            self.assertEqual(target.read_text(encoding="utf-8"), "USER_SETTING=keep\n")


class SessionOverrideTests(unittest.TestCase):
    def test_install_writes_login_autostart_and_auditable_wrapper(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wrapper = root / "bin/flash-kali-display-dpi-autostart"
            desktop = root / "config/autostart/flash-kali-display-dpi.desktop"
            with (
                patch.object(MODULE, "AUTOSTART_WRAPPER", wrapper),
                patch.object(MODULE, "AUTOSTART_FILE", desktop),
                patch.object(MODULE, "COMMAND_PATH", root / "bin/flash-kali-display-dpi"),
                patch.object(MODULE, "SCRIPT_PATH", root / "share/flash-kali-display-dpi.py"),
            ):
                wrapper.parent.mkdir(parents=True)
                MODULE.install_autostart()
            self.assertIn(MODULE.AUTOSTART_MARKER, wrapper.read_text(encoding="utf-8"))
            self.assertIn("apply --dpi 96 --quiet", wrapper.read_text(encoding="utf-8"))
            self.assertIn(MODULE.AUTOSTART_MARKER, desktop.read_text(encoding="utf-8"))
            self.assertIn(str(wrapper), desktop.read_text(encoding="utf-8"))
            self.assertTrue(wrapper.stat().st_mode & 0o111)

    def test_existing_unowned_autostart_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wrapper = root / "bin/flash-kali-display-dpi-autostart"
            desktop = root / "config/autostart/flash-kali-display-dpi.desktop"
            desktop.parent.mkdir(parents=True)
            desktop.write_text("[Desktop Entry]\nName=My Startup\n", encoding="utf-8")
            with (
                patch.object(MODULE, "AUTOSTART_WRAPPER", wrapper),
                patch.object(MODULE, "AUTOSTART_FILE", desktop),
                patch.object(MODULE, "COMMAND_PATH", root / "bin/flash-kali-display-dpi"),
                patch.object(MODULE, "SCRIPT_PATH", root / "share/flash-kali-display-dpi.py"),
            ):
                messages = MODULE.install_autostart()
            self.assertTrue(any("not FLASH-managed" in item for item in messages))
            self.assertEqual(desktop.read_text(encoding="utf-8"), "[Desktop Entry]\nName=My Startup\n")


class KScreenTests(unittest.TestCase):
    def test_parser_keeps_only_connected_enabled_and_valid_named_outputs(self):
        payload = {
            "outputs": [
                {"name": "DP-1", "scale": 2.0, "connected": True, "enabled": True},
                {"name": "HDMI-A-1", "scale": 1.5, "connected": True, "enabled": False},
                {"name": "invalid output name", "scale": 2.0, "connected": True, "enabled": True},
            ]
        }
        completed = MODULE.subprocess.CompletedProcess(
            args=["kscreen-doctor", "--json"], returncode=0,
            stdout=__import__("json").dumps(payload), stderr=""
        )
        with (
            patch.dict(MODULE.os.environ, {"XDG_CURRENT_DESKTOP": "KDE Plasma"}),
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/kscreen-doctor"),
            patch.object(MODULE, "run", return_value=completed),
        ):
            outputs = MODULE.kscreen_outputs()
        self.assertEqual(outputs, [{"name": "DP-1", "scale": 2.0}])

    def test_apply_sets_each_plasma_output_to_one_x_and_saves_original_scale(self):
        state = MODULE.new_state()
        completed = MODULE.subprocess.CompletedProcess(
            args=["kscreen-doctor"], returncode=0, stdout="", stderr=""
        )
        with (
            patch.dict(MODULE.os.environ, {"XDG_CURRENT_DESKTOP": "KDE Plasma"}),
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/kscreen-doctor"),
            patch.object(MODULE, "kscreen_outputs", return_value=[{"name": "DP-1", "scale": 2.0}]),
            patch.object(MODULE, "run", return_value=completed) as run_mock,
            patch.object(MODULE, "save_state"),
        ):
            messages = MODULE.apply_kscreen(state)
        self.assertEqual(state["kscreen"]["DP-1"]["original"], 2.0)
        self.assertEqual(state["kscreen"]["DP-1"]["applied"], 1.0)
        self.assertEqual(run_mock.call_args.args[0], ["/usr/bin/kscreen-doctor", "output.DP-1.scale.1"])
        self.assertTrue(any("100% scaling" in item for item in messages))

    def test_restore_reverts_original_scale_only_if_current_scale_is_still_one_x(self):
        state = MODULE.new_state()
        state["kscreen"]["DP-1"] = {"original": 2.0, "applied": 1.0}
        completed = MODULE.subprocess.CompletedProcess(
            args=["kscreen-doctor"], returncode=0, stdout="", stderr=""
        )
        with (
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/kscreen-doctor"),
            patch.object(MODULE, "kscreen_outputs", return_value=[{"name": "DP-1", "scale": 1.0}]),
            patch.object(MODULE, "run", return_value=completed) as run_mock,
        ):
            messages = MODULE.restore_kscreen(state)
        self.assertEqual(run_mock.call_args.args[0], ["/usr/bin/kscreen-doctor", "output.DP-1.scale.2"])
        self.assertTrue(any("Restored KDE output DP-1" in item for item in messages))

    def test_restore_preserves_a_plasma_scale_changed_by_the_user(self):
        state = MODULE.new_state()
        state["kscreen"]["DP-1"] = {"original": 2.0, "applied": 1.0}
        with (
            patch.object(MODULE.shutil, "which", return_value="/usr/bin/kscreen-doctor"),
            patch.object(MODULE, "kscreen_outputs", return_value=[{"name": "DP-1", "scale": 1.5}]),
            patch.object(MODULE, "run") as run_mock,
        ):
            messages = MODULE.restore_kscreen(state)
        run_mock.assert_not_called()
        self.assertTrue(any("Preserved KDE output DP-1" in item for item in messages))


class DisplayStretchTests(unittest.TestCase):
    XRANDR_PROPERTIES = """\
DP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis)
        scaling mode: Full aspect
                supported: None, Full, Center, Full aspect
eDP-1 connected 1366x768+1920+0 (normal left inverted right x axis y axis)
        PANEL_FITTING: center
                supported: center, full, full_aspect
HDMI-2 disconnected (normal left inverted right x axis y axis)
"""

    def test_parser_reads_current_and_supported_stretch_properties_per_connected_output(self):
        parsed = MODULE.parse_xrandr_output_properties(self.XRANDR_PROPERTIES)
        self.assertEqual(
            parsed,
            {
                "DP-1": {
                    "scaling mode": {
                        "current": "Full aspect",
                        "supported": ["None", "Full", "Center", "Full aspect"],
                    }
                },
                "eDP-1": {
                    "PANEL_FITTING": {
                        "current": "center",
                        "supported": ["center", "full", "full_aspect"],
                    }
                },
            },
        )

    def test_apply_selects_full_stretch_for_each_supported_connected_output(self):
        state = MODULE.new_state()
        state["x11"] = {}
        prop_result = MODULE.subprocess.CompletedProcess(
            args=["xrandr", "--prop"], returncode=0,
            stdout=self.XRANDR_PROPERTIES, stderr=""
        )
        applied_result = MODULE.subprocess.CompletedProcess(
            args=["xrandr"], returncode=0, stdout="", stderr=""
        )
        with (
            patch.dict(MODULE.os.environ, {"DISPLAY": ":0"}, clear=True),
            patch.object(MODULE.shutil, "which", side_effect=lambda name: "/usr/bin/xrandr" if name == "xrandr" else None),
            patch.object(MODULE, "run", side_effect=[prop_result, applied_result, applied_result, applied_result]) as run_mock,
        ):
            messages = MODULE.apply_x11(96, state)
        self.assertEqual(state["x11"]["output_scaling"]["DP-1"], {
            "property": "scaling mode", "original": "Full aspect", "applied": "Full"
        })
        self.assertEqual(state["x11"]["output_scaling"]["eDP-1"], {
            "property": "PANEL_FITTING", "original": "center", "applied": "full"
        })
        applied_commands = [call.args[0] for call in run_mock.call_args_list[1:]]
        self.assertIn(["xrandr", "--output", "DP-1", "--set", "scaling mode", "Full"], applied_commands)
        self.assertIn(["xrandr", "--output", "eDP-1", "--set", "PANEL_FITTING", "full"], applied_commands)
        self.assertTrue(any("full-stretch" in item.lower() for item in messages))

    def test_restore_reverts_driver_scaling_only_if_it_is_still_full(self):
        state = MODULE.new_state()
        state["x11"]["output_scaling"] = {
            "DP-1": {"property": "scaling mode", "original": "Full aspect", "applied": "Full"}
        }
        active_properties = """\
DP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis)
        scaling mode: Full
                supported: None, Full, Center, Full aspect
"""
        prop_result = MODULE.subprocess.CompletedProcess(
            args=["xrandr", "--prop"], returncode=0,
            stdout=active_properties, stderr=""
        )
        restored_result = MODULE.subprocess.CompletedProcess(
            args=["xrandr"], returncode=0, stdout="", stderr=""
        )
        with (
            patch.dict(MODULE.os.environ, {"DISPLAY": ":0"}, clear=True),
            patch.object(MODULE.shutil, "which", side_effect=lambda name: "/usr/bin/xrandr" if name == "xrandr" else None),
            patch.object(MODULE, "run", side_effect=[prop_result, restored_result]) as run_mock,
        ):
            messages = MODULE.restore_x11(state)
        self.assertIn(
            ["xrandr", "--output", "DP-1", "--set", "scaling mode", "Full aspect"],
            [call.args[0] for call in run_mock.call_args_list],
        )
        self.assertTrue(any("restored" in item.lower() and "DP-1" in item for item in messages))

    def test_restore_preserves_driver_scaling_changed_by_user_after_flash(self):
        state = MODULE.new_state()
        state["x11"]["output_scaling"] = {
            "DP-1": {"property": "scaling mode", "original": "Full aspect", "applied": "Full"}
        }
        active_properties = """\
DP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis)
        scaling mode: Center
                supported: None, Full, Center, Full aspect
"""
        prop_result = MODULE.subprocess.CompletedProcess(
            args=["xrandr", "--prop"], returncode=0,
            stdout=active_properties, stderr=""
        )
        with (
            patch.dict(MODULE.os.environ, {"DISPLAY": ":0"}, clear=True),
            patch.object(MODULE.shutil, "which", side_effect=lambda name: "/usr/bin/xrandr" if name == "xrandr" else None),
            patch.object(MODULE, "run", return_value=prop_result) as run_mock,
        ):
            messages = MODULE.restore_x11(state)
        self.assertEqual(len(run_mock.call_args_list), 1)
        self.assertTrue(any("preserved" in item.lower() and "DP-1" in item for item in messages))


class RestoreOwnershipTests(unittest.TestCase):
    def test_xfconf_restore_occurs_only_when_flash_value_is_still_active(self):
        state = {
            "version": 1,
            "xfconf": {
                "xsettings|/Xft/DPI": {
                    "exists": True,
                    "value": "192",
                    "applied": "96",
                    "type": "int",
                }
            },
            "gsettings": {},
            "kconfig": {},
            "x11": {},
        }
        with (
            patch.object(MODULE, "xfconf_get", return_value="96"),
            patch.object(MODULE, "xfconf_set", return_value=True) as setter,
            patch.object(MODULE, "run") as run_mock,
        ):
            messages = MODULE.restore_xfconf(state)
        setter.assert_called_once_with("xsettings", "/Xft/DPI", "192", "int")
        self.assertTrue(any("restored" in item.lower() for item in messages))
        run_mock.assert_not_called()

    def test_xfconf_restore_preserves_value_changed_after_flash(self):
        state = {
            "version": 1,
            "xfconf": {
                "xsettings|/Xft/DPI": {
                    "exists": True,
                    "value": "192",
                    "applied": "96",
                    "type": "int",
                }
            },
            "gsettings": {},
            "kconfig": {},
            "x11": {},
        }
        with (
            patch.object(MODULE, "xfconf_get", return_value="120"),
            patch.object(MODULE, "xfconf_set") as setter,
        ):
            messages = MODULE.restore_xfconf(state)
        setter.assert_not_called()
        self.assertTrue(any("preserved" in item.lower() for item in messages))


class CliSafetyTests(unittest.TestCase):
    def test_apply_refuses_to_run_as_root(self):
        with patch.object(MODULE.os, "geteuid", return_value=0):
            self.assertEqual(MODULE.main(["apply"]), 2)

    def test_status_is_read_only_and_reports_default_override(self):
        with patch.object(MODULE, "load_state", return_value=MODULE.new_state(96)):
            with patch.object(MODULE, "detect_session", return_value="x11"):
                self.assertEqual(MODULE.status(), 0)


if __name__ == "__main__":
    unittest.main()
