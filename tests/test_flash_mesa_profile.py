#!/usr/bin/env python3
"""Tests for safe, persistent Mesa userspace profile handling."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import flash_intel_autotune_service as service  # noqa: E402


class MesaProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config_home = Path(self.temp.name) / ".config"
        self.config_home.mkdir(mode=0o700)
        self.env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.config_home)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.uid = os.getuid()
        self.euid = mock.patch.object(service.os, "geteuid", return_value=self.uid)
        self.euid.start()
        self.addCleanup(self.euid.stop)
        self.commands = mock.patch.object(service, "_run")
        self.run = self.commands.start()
        self.addCleanup(self.commands.stop)

    def test_apply_writes_owned_persistent_environment_and_preserves_other_values(self):
        env_dir = self.config_home / "environment.d"
        env_dir.mkdir(parents=True)
        target = env_dir / "90-flash-mesa.conf"
        target.write_text("# existing user preference\nCUSTOM_GRAPHICS=keep\n", encoding="utf-8")
        path = service.write_mesa_profile()
        content = path.read_text(encoding="utf-8")
        self.assertIn("CUSTOM_GRAPHICS=keep", content)
        self.assertIn("MESA_SHADER_CACHE_MAX_SIZE=2G", content)
        self.assertEqual(path.stat().st_uid, self.uid)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(service.read_mesa_profile(), "performance-cache-2G")
        self.assertEqual(self.run.call_count, 2)

    def test_reapply_replaces_only_flash_owned_block(self):
        service.write_mesa_profile()
        service.write_mesa_profile()
        content = (self.config_home / "environment.d" / "90-flash-mesa.conf").read_text()
        self.assertEqual(content.count(service.MESA_START_MARK), 1)
        self.assertEqual(content.count("MESA_SHADER_CACHE_MAX_SIZE=2G"), 1)

    def test_reset_removes_only_flash_owned_block(self):
        env_dir = self.config_home / "environment.d"
        env_dir.mkdir(parents=True)
        target = env_dir / "90-flash-mesa.conf"
        target.write_text("CUSTOM_GRAPHICS=keep\n", encoding="utf-8")
        service.write_mesa_profile()
        self.assertTrue(service.reset_mesa_profile())
        self.assertEqual(target.read_text(encoding="utf-8"), "CUSTOM_GRAPHICS=keep\n")

    def test_refuses_root_execution(self):
        with mock.patch.object(service.os, "geteuid", return_value=0):
            with self.assertRaises(PermissionError):
                service.write_mesa_profile()

    def test_refuses_symlinked_configuration_file(self):
        env_dir = self.config_home / "environment.d"
        env_dir.mkdir(parents=True)
        target = env_dir / "90-flash-mesa.conf"
        elsewhere = Path(self.temp.name) / "outside.conf"
        elsewhere.write_text("DO_NOT_TOUCH=1\n", encoding="utf-8")
        target.symlink_to(elsewhere)
        with self.assertRaises(PermissionError):
            service.write_mesa_profile()
        self.assertEqual(elsewhere.read_text(), "DO_NOT_TOUCH=1\n")


if __name__ == "__main__":
    unittest.main()
