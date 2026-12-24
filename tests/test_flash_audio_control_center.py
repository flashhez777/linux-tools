#!/usr/bin/env python3
"""Regression tests for the FLASH Audio Control Center."""
from pathlib import Path
import importlib.util
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash_audio_control_center.py"
SPEC = importlib.util.spec_from_file_location("flash_audio_control_center", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class FlashAudioControlCenterTests(unittest.TestCase):
    def test_script_exists_and_compiles(self):
        self.assertTrue(SCRIPT.is_file())
        compile(SCRIPT.read_text(encoding="utf-8"), str(SCRIPT), "exec")

    def test_dolby_detection_reports_only_explicitly_advertised_formats(self):
        found = MODULE.parse_dolby_capabilities("Formats: pcm, ac3, eac3, truehd")
        self.assertTrue(any("AC-3" in item for item in found))
        self.assertTrue(any("E-AC-3" in item for item in found))
        self.assertTrue(any("TrueHD" in item for item in found))
        self.assertFalse(any("Atmos: explicitly" in item for item in found))

    def test_eac3_does_not_get_misreported_as_atmos(self):
        found = MODULE.parse_dolby_capabilities("Formats: pcm, eac3")
        self.assertTrue(any("E-AC-3" in item for item in found))
        self.assertFalse(any("Atmos: explicitly" in item for item in found))
        self.assertTrue(any("not inferred" in item for item in found))

    def test_unknown_sink_formats_are_not_guessed(self):
        found = MODULE.parse_dolby_capabilities("Formats: pcm, float32, s32le")
        self.assertTrue(any("No Dolby bitstream format" in item for item in found))

    def test_dynamic_profile_uses_downward_loudness_compression_and_peak_limiter(self):
        preset = MODULE.build_preset("dynamic", 8, 65)["output"]
        self.assertEqual(preset["compressor#0"]["mode"], "Downward")
        self.assertGreater(preset["compressor#0"]["ratio"], 1.0)
        self.assertLessEqual(preset["equalizer#0"]["output-gain"], -1.5)
        self.assertIn("limiter#0", preset)
        self.assertEqual(preset["plugins_order"][-1], "limiter#0")

    def test_dynamic_limiter_uses_documented_true_peak_values_and_valid_release(self):
        limiter = MODULE.build_preset("dynamic", 8)["output"]["limiter#0"]
        self.assertEqual(limiter["oversampling"], "True Peak/16 bit")
        self.assertGreaterEqual(limiter["release"], 0.25)
        self.assertLessEqual(limiter["release"], 20.0)
        self.assertGreaterEqual(limiter["threshold"], -48.0)
        self.assertLessEqual(limiter["threshold"], 0.0)

    def test_cinema_profile_uses_schema_for_easy_effects_v7_and_v8(self):
        v7 = MODULE.build_preset("cinema", 7)["output"]
        v8 = MODULE.build_preset("cinema", 8)["output"]
        self.assertIn("equalizer", v7)
        self.assertIn("equalizer#0", v8)
        self.assertEqual(v8["compressor#0"]["mode"], "Downward")
        self.assertEqual(v8["plugins_order"][-1], "limiter#0")

    def test_presets_have_stereo_equalizer_bands_and_headroom(self):
        for version in (7, 8):
            output = MODULE.build_preset("dynamic", version)["output"]
            suffix = "#0" if version >= 8 else ""
            eq = output["equalizer" + suffix]
            self.assertEqual(eq["num-bands"], 10)
            self.assertEqual(len(eq["left"]), 10)
            self.assertEqual(len(eq["right"]), 10)
            self.assertLessEqual(eq["output-gain"], -1.0)

    def test_hrtf_config_has_six_channel_input_and_two_channel_binaural_output(self):
        config = MODULE.build_hrtf_config(Path('/usr/share/libmysofa/default.sofa'))
        self.assertIn(MODULE.HRTF_MARKER, config)
        self.assertIn('filename = "/usr/share/libmysofa/default.sofa"', config)
        self.assertIn("audio.channels = 6", config)
        self.assertIn("audio.position = [ FL FR FC LFE SL SR ]", config)
        self.assertIn("outputs = [ mix_l:Out mix_r:Out ]", config)
        self.assertEqual(config.count("label = spatializer"), 5)
        self.assertIn("name = lfe_low label = bq_lowpass", config)
        self.assertIn("Freq = 120 Q = 0.707", config)

    def test_hrtf_preserves_left_and_right_channel_orientation(self):
        config = MODULE.build_hrtf_config(Path('/usr/share/libmysofa/default.sofa'))
        self.assertIn('"Azimuth" = 30.0', config)
        self.assertIn('"Azimuth" = 330.0', config)

    def test_hrtf_config_escapes_paths(self):
        config = MODULE.build_hrtf_config(Path('/tmp/HRTF "profile".sofa'))
        self.assertIn(r'/tmp/HRTF \"profile\".sofa', config)

    def test_hrtf_path_uses_xdg_config_home(self):
        with patch.dict("os.environ", {"XDG_CONFIG_HOME": "/tmp/flash-test-config"}):
            self.assertEqual(
                MODULE.hrtf_config_path(),
                Path("/tmp/flash-test-config/pipewire/pipewire.conf.d/99-flash-hrtf-virtual-surround.conf"),
            )

    def test_commands_are_invoked_as_argument_arrays_without_a_shell(self):
        completed = subprocess.CompletedProcess(["pactl", "info"], 0, "OK", "")
        with patch.object(MODULE.subprocess, "run", return_value=completed) as mocked:
            self.assertEqual(MODULE.run_command(["pactl", "info"]), "OK")
        kwargs = mocked.call_args.kwargs
        self.assertFalse(kwargs.get("shell", False))
        self.assertEqual(mocked.call_args.args[0], ["pactl", "info"])

    def test_no_root_execution(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("Do not run FLASH Audio Control Center with sudo", source)
        self.assertIn("FLASH_AUDIO_CONTROL_CENTER_V1", source)

    def test_audio_control_center_exposes_profiles_dolby_and_hrtf_actions(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for marker in (
            "FLASH Soft", "FLASH Dynamic", "FLASH Cinema", "Dolby endpoint capabilities",
            "Enable HRTF sink", "Remove HRTF sink", "Open EasyEffects",
            "pactl", "easyeffects", "Dolby passthrough setup", "show_dolby_help",
        ):
            self.assertIn(marker, source)

    def test_soft_profile_is_available_for_easy_effects_v7_and_v8(self):
        for version in (7, 8):
            output = MODULE.build_preset("soft", version)["output"]
            suffix = "#0" if version >= 8 else ""
            self.assertIn("equalizer" + suffix, output)
            self.assertIn("compressor" + suffix, output)
            self.assertIn("limiter" + suffix, output)
            self.assertEqual(output["plugins_order"][-1], "limiter" + suffix)
            self.assertEqual(output["compressor" + suffix]["mode"], "Upward")
        self.assertIn("FLASH Soft", SCRIPT.read_text(encoding="utf-8"))

    def test_hrtf_backup_keeps_user_config_and_restores_first_backup(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("if HRTF_MARKER not in existing:", source)
        self.assertIn("shutil.copy2(backups[0], path)", source)
        self.assertIn("The earliest backup is the user-owned config captured on first enable.", source)

    def test_hrtf_removal_is_marker_gated(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("HRTF_MARKER not in text", source)
        self.assertIn("refusing to remove it", source)


    def test_profiles_include_night_voice_and_bass_presets_for_v7_and_v8(self):
        for version in (7, 8):
            for profile in ("night", "voice", "bass"):
                with self.subTest(version=version, profile=profile):
                    output = MODULE.build_preset(profile, version, 60)["output"]
                    suffix = "#0" if version >= 8 else ""
                    self.assertIn("equalizer" + suffix, output)
                    self.assertIn("compressor" + suffix, output)
                    self.assertIn("limiter" + suffix, output)

    def test_zero_profile_intensity_neutralizes_compression_on_all_profiles(self):
        for profile in ("soft", "dynamic", "cinema", "night", "voice", "bass"):
            with self.subTest(profile=profile):
                compressor = MODULE.build_preset(profile, 8, 0)["output"]["compressor#0"]
                self.assertEqual(compressor["ratio"], 1.0)
                self.assertEqual(compressor["makeup"], 0.0)

    def test_dynamic_intensity_changes_compressor_and_rejects_non_finite_values(self):
        zero = MODULE.build_preset("dynamic", 8, 0)["output"]["compressor#0"]
        low = MODULE.build_preset("dynamic", 8, 10)["output"]["compressor#0"]
        high = MODULE.build_preset("dynamic", 8, 95)["output"]["compressor#0"]
        self.assertEqual(zero["ratio"], 1.0)
        self.assertEqual(zero["makeup"], 0.0)
        self.assertGreater(high["ratio"], low["ratio"])
        self.assertLess(high["threshold"], low["threshold"])
        with self.assertRaises(ValueError):
            MODULE.build_preset("dynamic", 8, float("nan"))

    def test_user_preset_generation_does_not_overwrite_existing_user_presets(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            target_dir = Path(directory)
            user_file = target_dir / "FLASH Dynamic 65%.json"
            user_file.write_text('{"user":"owned"}', encoding="utf-8")
            with patch.object(MODULE, "easyeffects_version", return_value=8), \
                 patch.object(MODULE, "easyeffects_preset_directory", return_value=target_dir):
                name = MODULE.write_profile_preset("dynamic", 65)
            self.assertNotEqual(name, "FLASH Dynamic 65%")
            self.assertEqual(json.loads(user_file.read_text(encoding="utf-8")), {"user": "owned"})
            self.assertTrue((target_dir / (name + ".json")).is_file())

    def test_login_profile_entry_is_opt_in_user_autostart_not_root_service(self):
        entry = MODULE.build_autostart_entry("dynamic", 75)
        self.assertIn("FLASH-AUDIO-CONTROL-CENTER-AUTOSTART-V1", entry)
        self.assertIn("--apply-profile dynamic --intensity 75", entry)
        self.assertIn("[Desktop Entry]", entry)
        self.assertNotIn("sudo ", entry)
        self.assertNotIn("systemd --system", entry)

    def test_login_profile_can_be_enabled_and_removed_without_touching_user_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flash-audio-profile.desktop"
            MODULE.write_login_profile("dynamic", 60, path=path)
            self.assertIn("FLASH-AUDIO-CONTROL-CENTER-AUTOSTART-V1",
                          path.read_text(encoding="utf-8"))
            MODULE.write_login_profile(None, 60, path=path)
            self.assertFalse(path.exists())

    def test_login_profile_refuses_to_replace_unowned_autostart_entry(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flash-audio-profile.desktop"
            path.write_text("[Desktop Entry]\\nName=User application\\n", encoding="utf-8")
            with self.assertRaises(MODULE.AudioCenterError):
                MODULE.write_login_profile("dynamic", 65, path=path)
            self.assertIn("User application", path.read_text(encoding="utf-8"))


    def test_saved_login_profile_and_intensity_are_read_back(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flash-audio-profile.desktop"
            MODULE.write_login_profile("night", 82, path=path)
            self.assertEqual(
                MODULE.read_login_profile(path),
                {"profile": "night", "intensity": 82},
            )

    def test_login_profile_reader_rejects_malformed_or_out_of_range_entries(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flash-audio-profile.desktop"
            path.write_text(
                MODULE.AUTOSTART_MARKER + "\\n[Desktop Entry]\\n"
                "Exec=/usr/local/bin/flash-audio-control-center --apply-profile dynamic --intensity 999\\n",
                encoding="utf-8",
            )
            self.assertIsNone(MODULE.read_login_profile(path))
            path.write_text(
                "[Desktop Entry]\\nExec=/usr/local/bin/flash-audio-control-center --apply-profile dynamic --intensity 50\\n",
                encoding="utf-8",
            )
            self.assertIsNone(MODULE.read_login_profile(path))

if __name__ == "__main__":
    unittest.main()
