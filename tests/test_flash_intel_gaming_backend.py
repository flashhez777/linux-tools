#!/usr/bin/env python3
"""Tests for safe per-application Mesa and MangoHud launch profiles."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "flash_intel_gaming_backend.py"
spec = importlib.util.spec_from_file_location("flash_intel_gaming_backend", MODULE)
gaming = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(gaming)


class GamingBackendTests(unittest.TestCase):
    def test_module_exists_and_compiles(self):
        self.assertTrue(MODULE.is_file())
        self.assertIsNotNone(gaming)

    def test_profile_validation_rejects_bad_names_and_executables(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile("My Game", str(executable), "default", False, 0, True)
            self.assertEqual(profile["name"], "My Game")
            self.assertEqual(profile["gpu"], "default")
            with self.assertRaises(ValueError):
                gaming.validate_profile("../bad", str(executable), "default", False, 0, True)
            with self.assertRaises(ValueError):
                gaming.validate_profile("Bad", "/missing/game", "default", False, 0, True)

    def test_profile_validation_bounds_fps_and_rejects_arbitrary_gpu_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            with self.assertRaises(ValueError):
                gaming.validate_profile("Game", str(executable), "shell:whoami", False, 0, True)
            with self.assertRaises(ValueError):
                gaming.validate_profile("Game", str(executable), "default", False, 1000, True)

    def test_launch_spec_uses_mesa_dri_prime_and_shader_cache_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile("Game", str(executable), "secondary", False, 0, False)
            argv, env = gaming.build_launch_spec(profile, {"PATH": "/usr/bin"})
        self.assertEqual(argv, [str(executable)])
        self.assertEqual(env["DRI_PRIME"], "1")
        self.assertEqual(env["MESA_SHADER_CACHE_DISABLE"], "true")

    def test_mangohud_and_fps_cap_are_applied_only_when_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            mangohud = Path(tmp) / "mangohud"
            mangohud.write_text("#!/bin/sh\n", encoding="utf-8")
            mangohud.chmod(0o755)
            profile = gaming.validate_profile("Game", str(executable), "default", True, 60, True)
            argv, env = gaming.build_launch_spec(profile, {"PATH": "/usr/bin"}, mangohud_path=str(mangohud))
        self.assertEqual(argv, [str(mangohud), str(executable)])
        self.assertEqual(env["MANGOHUD"], "1")
        self.assertEqual(env["MANGOHUD_CONFIG"], "fps_limit=60,cpu_stats,fps,frame_timing,gpu_stats")

    def test_requested_mangohud_without_installed_binary_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile("Game", str(executable), "default", True, 0, True)
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(profile, {"PATH": "/usr/bin"}, mangohud_path=None)

    def test_profile_validation_supports_mesa_vsync_threading_cache_size_and_overlay_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), "default", True, 60, True,
                mangohud_vsync="off", mangohud_gl_vsync=0,
                mesa_glthread=True, shader_cache_max_size="4G",
                overlay_metrics=["fps", "gpu_stats", "gpu_temp"],
            )
        self.assertEqual(profile["mangohud_vsync"], "off")
        self.assertEqual(profile["mangohud_gl_vsync"], 0)
        self.assertTrue(profile["mesa_glthread"])
        self.assertEqual(profile["shader_cache_max_size"], "4G")
        self.assertEqual(profile["overlay_metrics"], ["fps", "gpu_stats", "gpu_temp"])

    def test_profile_validation_rejects_unknown_vsync_cache_and_overlay_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            for kwargs in (
                {"mangohud_vsync": "turbo"},
                {"mangohud_gl_vsync": 99},
                {"shader_cache_max_size": "99G"},
                {"overlay_metrics": ["execute_shell"]},
            ):
                with self.subTest(kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        gaming.validate_profile("Game", str(executable), **kwargs)

    def test_launch_spec_applies_only_selected_mesa_environment_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), mesa_glthread=True,
                shader_cache_max_size="2G",
            )
            argv, env = gaming.build_launch_spec(profile, {
                "PATH": "/usr/bin", "vblank_mode": "1",
                "mesa_glthread": "false", "MESA_SHADER_CACHE_MAX_SIZE": "512M",
            })
        self.assertEqual(argv, [str(executable)])
        self.assertEqual(env["vblank_mode"], "1")
        self.assertEqual(env["mesa_glthread"], "true")
        self.assertEqual(env["MESA_SHADER_CACHE_MAX_SIZE"], "2G")

    def test_mangohud_overlay_metrics_are_allowlisted_and_composed_with_fps_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            mangohud = Path(tmp) / "mangohud"
            mangohud.write_text("#!/bin/sh\n", encoding="utf-8")
            mangohud.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), mangohud=True, fps_limit=90,
                mangohud_vsync="off", mangohud_gl_vsync=0,
                overlay_metrics=["fps", "frame_timing", "gpu_stats", "vram"],
            )
            argv, env = gaming.build_launch_spec(profile, {"PATH": "/usr/bin"}, mangohud_path=str(mangohud))
        self.assertEqual(argv, [str(mangohud), str(executable)])
        self.assertEqual(
            env["MANGOHUD_CONFIG"],
            "fps_limit=90,vsync=1,gl_vsync=0,cpu_stats=0,fps,frame_timing,gpu_stats,vram",
        )

    def test_profile_document_store_rejects_corrupt_or_unexpected_shapes(self):
        self.assertEqual(gaming.parse_profile_document("{}"), [])
        with self.assertRaises(ValueError):
            gaming.parse_profile_document('{"applications":"not-a-list"}')


    def test_gamescope_fsr_launch_uses_validated_render_scale_and_output_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            gamescope = Path(tmp) / "gamescope"
            gamescope.write_text("#!/bin/sh\\n", encoding="utf-8")
            gamescope.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), upscaler="gamescope-fsr",
                render_scale=67, upscaler_sharpness=5,
            )
            argv, env = gaming.build_launch_spec(
                profile, {"PATH": "/usr/bin"}, gamescope_path=str(gamescope),
                output_resolution=(1920, 1080),
            )
        self.assertEqual(
            argv,
            [str(gamescope), "-f", "-b", "-W", "1920", "-H", "1080",
             "-w", "1286", "-h", "724", "-S", "auto", "-F", "fsr",
             "--sharpness", "5", "--", str(executable)],
        )
        self.assertEqual(env["PATH"], "/usr/bin")

    def test_gamescope_nis_profile_builds_nis_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            gamescope = Path(tmp) / "gamescope"
            gamescope.write_text("#!/bin/sh\\n", encoding="utf-8")
            gamescope.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), upscaler="gamescope-nis",
                render_scale=75, upscaler_sharpness=3,
            )
            argv, _ = gaming.build_launch_spec(
                profile, {}, gamescope_path=str(gamescope),
                output_resolution=(1600, 900),
            )
        self.assertEqual(argv[argv.index("-F") + 1], "nis")
        self.assertEqual(argv[argv.index("-w") + 1], "1200")
        self.assertEqual(argv[argv.index("-h") + 1], "676")
        self.assertIn("--", argv)

    def test_native_dlss_fsr_and_xess_are_game_integrated_not_fake_environment_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            for upscaler in ("native-dlss", "native-fsr", "native-xess"):
                with self.subTest(upscaler=upscaler):
                    profile = gaming.validate_profile(
                        "Game", str(executable), upscaler=upscaler,
                    )
                    argv, env = gaming.build_launch_spec(profile, {"PATH": "/usr/bin"})
                    self.assertEqual(argv, [str(executable)])
                    self.assertNotIn("DLSS", env)
                    self.assertNotIn("XeSS", env)
                    self.assertNotIn("FSR", env)

    def test_gamescope_upscaling_fails_closed_without_gamescope_or_display_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), upscaler="gamescope-fsr",
            )
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(profile, {}, gamescope_path=None,
                                         output_resolution=(1920, 1080))
            gamescope = Path(tmp) / "gamescope"
            gamescope.write_text("#!/bin/sh\\n", encoding="utf-8")
            gamescope.chmod(0o755)
            with self.assertRaises(ValueError):
                gaming.build_launch_spec(profile, {}, gamescope_path=str(gamescope),
                                         output_resolution=None)

    def test_upscaler_profile_validation_rejects_unsupported_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            for kwargs in (
                {"upscaler": "root-shell"},
                {"upscaler": "gamescope-fsr", "render_scale": 49},
                {"upscaler": "gamescope-nis", "upscaler_sharpness": 21},
            ):
                with self.subTest(kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        gaming.validate_profile("Game", str(executable), **kwargs)

    def test_legacy_profiles_default_to_upscaler_off_and_round_trip_new_fields(self):
        legacy = gaming.parse_profile_document(
            '{"version":1,"applications":[{"name":"Old","executable":"/tmp/old"}]}'
        )
        self.assertEqual(legacy[0]["upscaler"], "off")
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile(
                "Game", str(executable), upscaler="gamescope-fsr",
                render_scale=80, upscaler_sharpness=8,
            )
            restored = gaming.parse_profile_document(
                gaming.serialize_profile_document([profile])
            )
        self.assertEqual(restored[0]["upscaler"], "gamescope-fsr")
        self.assertEqual(restored[0]["render_scale"], 80)
        self.assertEqual(restored[0]["upscaler_sharpness"], 8)


    def test_gamescope_scaling_modes_include_integer_fit_fill_and_stretch(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            gamescope = Path(tmp) / "gamescope"
            gamescope.write_text("#!/bin/sh\n", encoding="utf-8")
            gamescope.chmod(0o755)
            for mode in ("auto", "integer", "fit", "fill", "stretch"):
                with self.subTest(mode=mode):
                    profile = gaming.validate_profile(
                        "Game", str(executable), upscaler="gamescope-fsr",
                        gamescope_scaler=mode,
                    )
                    argv, _ = gaming.build_launch_spec(
                        profile, {}, gamescope_path=str(gamescope),
                        output_resolution=(1920, 1080),
                    )
                    self.assertEqual(argv[argv.index("-S") + 1], mode)

    def test_gamescope_scaler_rejects_unrecognized_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            with self.assertRaises(ValueError):
                gaming.validate_profile(
                    "Game", str(executable), gamescope_scaler="shell",
                )

    def test_legacy_profiles_default_gamescope_scaler_to_auto(self):
        profiles = gaming.parse_profile_document(
            '{"version":1,"applications":[{"name":"Old","executable":"/tmp/old"}]}'
        )
        self.assertEqual(profiles[0]["gamescope_scaler"], "auto")



    def test_intel_profile_supports_gamemode_vulkan_present_mode_and_vkbasalt(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            gamemoderun = Path(tmp) / "gamemoderun"
            gamemoderun.write_text("#!/bin/sh\n", encoding="utf-8")
            gamemoderun.chmod(0o755)
            config = Path(tmp) / "vkBasalt.conf"
            manifest = Path(tmp) / "vkBasalt.json"
            manifest.write_text(
                '{"layer":{"name":"VK_LAYER_VKBASALT_post_processing"}}',
                encoding="utf-8",
            )
            profile = gaming.validate_profile(
                "Intel Game", str(executable), gamemode=True,
                vulkan_present_mode="mailbox", vkbasalt=True,
                vkbasalt_effects=["cas", "fxaa"],
                vkbasalt_cas_sharpness=0.65,
            )
            gaming.write_vkbasalt_config(profile, config)
            restored = gaming.parse_profile_document(
                gaming.serialize_profile_document([profile])
            )[0]
            argv, env = gaming.build_launch_spec(
                restored, {"PATH": "/usr/bin", "MESA_VK_WSI_PRESENT_MODE": "fifo"},
                gamemoderun_path=str(gamemoderun),
                vkbasalt_config_path=str(config),
                vkbasalt_manifest_path=str(manifest),
            )
            config_text = config.read_text(encoding="utf-8")
            config_mode = config.stat().st_mode & 0o777
        self.assertEqual(argv, [str(gamemoderun), str(executable)])
        self.assertEqual(env["MESA_VK_WSI_PRESENT_MODE"], "mailbox")
        self.assertEqual(env["ENABLE_VKBASALT"], "1")
        self.assertEqual(env["VKBASALT_CONFIG_FILE"], str(config))
        self.assertIn("effects = cas:fxaa", config_text)
        self.assertIn("casSharpness = 0.65", config_text)
        self.assertEqual(config_mode, 0o600)

    def test_intel_graphics_options_reject_unsupported_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            invalid = (
                {"vulkan_present_mode": "ultra"},
                {"vkbasalt": True, "vkbasalt_effects": []},
                {"vkbasalt_cas_sharpness": 1.5},
            )
            for kwargs in invalid:
                with self.subTest(kwargs=kwargs):
                    with self.assertRaises(ValueError):
                        gaming.validate_profile("Game", str(executable), **kwargs)

    def test_gamemode_and_vkbasalt_fail_closed_when_selected_dependencies_are_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            gamemode_profile = gaming.validate_profile(
                "Game", str(executable), gamemode=True,
            )
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(gamemode_profile, {})
            vk_profile = gaming.validate_profile(
                "Game", str(executable), vkbasalt=True, vkbasalt_effects=["cas"],
            )
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(vk_profile, {})

    def test_legacy_intel_profiles_default_new_controls_to_driver_defaults(self):
        profile = gaming.parse_profile_document(
            '{"version":1,"applications":[{"name":"Old","executable":"/tmp/old"}]}'
        )[0]
        self.assertFalse(profile["gamemode"])
        self.assertEqual(profile["vulkan_present_mode"], "driver")
        self.assertFalse(profile["vkbasalt"])
        self.assertEqual(profile["vkbasalt_effects"], [])



    def test_vkbasalt_launch_requires_a_real_layer_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            config = Path(tmp) / "vkBasalt.conf"
            config.write_text("effects = cas\n", encoding="utf-8")
            profile = gaming.validate_profile(
                "Game", str(executable), vkbasalt=True, vkbasalt_effects=["cas"],
            )
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(
                    profile, {}, vkbasalt_config_path=str(config),
                    vkbasalt_manifest_path=str(Path(tmp) / "missing.json"),
                )

    def test_vkbasalt_manifest_finder_checks_layer_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "vkBasalt.json"
            wrong.write_text('{"layer":{"name":"OTHER_LAYER"}}', encoding="utf-8")
            self.assertIsNone(gaming.find_vkbasalt_layer_manifest([Path(tmp)]))
            wrong.write_text(
                '{"layer":{"name":"VK_LAYER_VKBASALT_post_processing"}}',
                encoding="utf-8",
            )
            self.assertEqual(gaming.find_vkbasalt_layer_manifest([Path(tmp)]), wrong)

if __name__ == "__main__":
    unittest.main()