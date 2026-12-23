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
        self.assertEqual(env["MANGOHUD_CONFIG"], "fps_limit=60")

    def test_requested_mangohud_without_installed_binary_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "game"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(0o755)
            profile = gaming.validate_profile("Game", str(executable), "default", True, 0, True)
            with self.assertRaises(FileNotFoundError):
                gaming.build_launch_spec(profile, {"PATH": "/usr/bin"}, mangohud_path=None)

    def test_profile_document_store_rejects_corrupt_or_unexpected_shapes(self):
        self.assertEqual(gaming.parse_profile_document("{}"), [])
        with self.assertRaises(ValueError):
            gaming.parse_profile_document('{"applications":"not-a-list"}')

if __name__ == "__main__":
    unittest.main()