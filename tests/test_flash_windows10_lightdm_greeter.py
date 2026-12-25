#!/usr/bin/env python3
"""Regression tests for the reversible FLASH Windows 10 LightDM GTK greeter."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install-flash-windows10-lightdm-greeter.sh"


class Windows10LightDMGreeterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="flash-lightdm-test-")
        self.base = Path(self.temp.name)
        self.system = self.base / "system"
        self.home = self.base / "desktop-home"
        self._make_system()
        self._make_sources()
        self.original_config = (
            "[LightDM]\nminimum-display-number=0\n\n"
            "[Seat:*]\nautologin-user=disabled\nxserver-command=X\n\n"
            "[greeter]\n# Keep this administrator comment.\n"
            "theme-name=Adwaita\nicon-theme-name=Adwaita\n"
            "cursor-theme-name=Adwaita\ncursor-theme-size=16\n"
            "background=#112233\nfont-name=Sans 10\n"
            "xft-antialias=false\ncustom-setting=preserve-me\n"
            "theme-name=HighContrast\n"
        )
        self.config = self.system / "etc/lightdm/lightdm-gtk-greeter.conf"
        self.config.parent.mkdir(parents=True, exist_ok=True)
        self.config.write_text(self.original_config, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def _make_system(self):
        (self.system / "usr/sbin").mkdir(parents=True, exist_ok=True)
        greeter = self.system / "usr/sbin/lightdm-gtk-greeter"
        greeter.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        greeter.chmod(0o755)
        link = self.system / "etc/systemd/system/display-manager.service"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("/lib/systemd/system/lightdm.service")

    def _make_sources(self):
        theme = self.home / ".themes/FLASH-Windows10-Light-OLED"
        (theme / "gtk-3.0").mkdir(parents=True)
        (theme / "gtk-4.0").mkdir(parents=True)
        (theme / "index.theme").write_text(
            "[Desktop Entry]\nType=X-GNOME-Metatheme\nName=FLASH Windows 10 Light OLED\n",
            encoding="utf-8",
        )
        (theme / "gtk-3.0/gtk.css").write_text("window { background: #fff; }\n", encoding="utf-8")
        (theme / "gtk-4.0/gtk.css").write_text("window { background: #fff; }\n", encoding="utf-8")

        for relative in (
            ".local/share/icons/FLASH-Windows10-Light",
            ".local/share/icons/FLASH-Windows10-Cursors",
        ):
            icon_dir = self.home / relative
            (icon_dir / "scalable").mkdir(parents=True)
            (icon_dir / "index.theme").write_text(
                "[Icon Theme]\nName=FLASH Windows 10\nDirectories=scalable\n",
                encoding="utf-8",
            )
            (icon_dir / "scalable/test.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"/>',
                encoding="utf-8",
            )

        wallpaper = self.home / ".local/share/backgrounds/flash-windows10-default-hero-4k.jpg"
        wallpaper.parent.mkdir(parents=True, exist_ok=True)
        wallpaper.write_bytes(b"test-jpeg-payload")

    def _env(self):
        env = os.environ.copy()
        env.update({
            "FLASH_TEST_MODE": "1",
            "FLASH_SYSTEM_ROOT": str(self.system),
            "FLASH_SOURCE_HOME": str(self.home),
        })
        return env

    def _run(self, *args, check=False):
        result = subprocess.run(
            ["bash", str(SCRIPT), *args],
            env=self._env(),
            text=True,
            capture_output=True,
            check=False,
        )
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def _target(self, relative):
        return self.system / relative

    def test_bash_syntax_and_help_are_valid(self):
        syntax = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        result = self._run("help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("LightDM GTK greeter", result.stdout)
        self.assertIn("restore", result.stdout)

    def test_install_themes_greeter_and_preserves_nonappearance_settings(self):
        result = self._run("install", check=True)
        self.assertIn("appearance installed", result.stdout.lower())

        config = self.config.read_text(encoding="utf-8")
        self.assertIn("[Seat:*]", config)
        self.assertIn("autologin-user=disabled", config)
        self.assertIn("xserver-command=X", config)
        self.assertIn("custom-setting=preserve-me", config)
        self.assertIn("# Keep this administrator comment.", config)
        self.assertIn("theme-name = FLASH-Windows10-Light-OLED", config)
        self.assertIn("icon-theme-name = FLASH-Windows10-Light", config)
        self.assertIn("cursor-theme-name = FLASH-Windows10-Cursors", config)
        self.assertIn("cursor-theme-size = 24", config)
        self.assertIn("background = /", config)
        self.assertIn("flash-windows10-greeter.jpg", config)
        self.assertIn("xft-antialias = true", config)
        self.assertIn("user-background = false", config)
        self.assertIn("xft-hintstyle = slight", config)
        self.assertIn("xft-rgba = rgb", config)
        self.assertEqual(config.count("theme-name = FLASH-Windows10-Light-OLED"), 1)
        self.assertNotIn("theme-name=Adwaita", config)
        self.assertNotIn("theme-name=HighContrast", config)

        self.assertTrue(self._target("usr/local/share/themes/FLASH-Windows10-Light-OLED/gtk-3.0/gtk.css").is_file())
        self.assertTrue(self._target("usr/local/share/icons/FLASH-Windows10-Light/scalable/test.svg").is_file())
        self.assertTrue(self._target("usr/local/share/icons/FLASH-Windows10-Cursors/scalable/test.svg").is_file())
        self.assertTrue(self._target("usr/local/share/backgrounds/flash-windows10-greeter.jpg").is_file())

    def test_existing_lightdm_config_permissions_are_preserved(self):
        self.config.chmod(0o600)
        self._run("install", check=True)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self._run("restore", check=True)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)

    def test_existing_system_assets_are_restored_byte_for_byte(self):
        original_assets = {
            "usr/local/share/themes/FLASH-Windows10-Light-OLED/original.txt": b"old-theme",
            "usr/local/share/icons/FLASH-Windows10-Light/original.txt": b"old-icons",
            "usr/local/share/icons/FLASH-Windows10-Cursors/original.txt": b"old-cursors",
            "usr/local/share/backgrounds/flash-windows10-greeter.jpg": b"old-wallpaper-jpg",
            "usr/local/share/backgrounds/flash-windows10-greeter.svg": b"old-wallpaper-svg",
        }
        for relative, content in original_assets.items():
            path = self._target(relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

        self._run("install", check=True)
        self._run("restore", check=True)

        self.assertEqual(self.config.read_text(encoding="utf-8"), self.original_config)
        for relative, content in original_assets.items():
            self.assertEqual(self._target(relative).read_bytes(), content)

    def test_restore_removes_assets_that_did_not_exist_before_install(self):
        self._run("install", check=True)
        self._run("restore", check=True)
        for relative in (
            "usr/local/share/themes/FLASH-Windows10-Light-OLED",
            "usr/local/share/icons/FLASH-Windows10-Light",
            "usr/local/share/icons/FLASH-Windows10-Cursors",
            "usr/local/share/backgrounds/flash-windows10-greeter.jpg",
            "usr/local/share/backgrounds/flash-windows10-greeter.svg",
        ):
            self.assertFalse(self._target(relative).exists(), relative)
        self.assertEqual(self.config.read_text(encoding="utf-8"), self.original_config)

    def test_reinstall_preserves_first_run_backup(self):
        self._run("install", check=True)
        self.config.write_text(
            self.config.read_text(encoding="utf-8") + "operator-note=keep-current-until-restore\n",
            encoding="utf-8",
        )
        self._run("install", check=True)
        backup = self.system / "var/lib/flash-windows10-lightdm-greeter/original/etc/lightdm/lightdm-gtk-greeter.conf"
        self.assertEqual(backup.read_text(encoding="utf-8"), self.original_config)
        self._run("restore", check=True)
        self.assertEqual(self.config.read_text(encoding="utf-8"), self.original_config)

    def test_rejects_non_lightdm_display_manager_without_mutation(self):
        link = self.system / "etc/systemd/system/display-manager.service"
        link.unlink()
        link.symlink_to("/lib/systemd/system/gdm3.service")
        result = self._run("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not select LightDM", result.stderr)
        self.assertEqual(self.config.read_text(encoding="utf-8"), self.original_config)
        self.assertFalse((self.system / "var/lib/flash-windows10-lightdm-greeter").exists())

    def test_rejects_source_symlink_that_escapes_the_theme_directory(self):
        theme = self.home / ".themes/FLASH-Windows10-Light-OLED"
        outside = self.base / "outside.css"
        outside.write_text("outside\n", encoding="utf-8")
        (theme / "external.css").symlink_to(outside)
        result = self._run("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside its own directory", result.stderr)
        self.assertEqual(self.config.read_text(encoding="utf-8"), self.original_config)
        self.assertFalse((self.system / "var/lib/flash-windows10-lightdm-greeter").exists())

    def test_failed_ambiguous_config_edit_rolls_back_first_run_changes(self):
        self.config.write_text(
            "[greeter]\ntheme-name=Adwaita\n\n[greeter]\nicon-theme-name=Adwaita\n",
            encoding="utf-8",
        )
        original = self.config.read_text(encoding="utf-8")
        result = self._run("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("multiple [greeter] sections", result.stderr)
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)
        self.assertFalse((self.system / "var/lib/flash-windows10-lightdm-greeter").exists())

    def test_status_is_read_only(self):
        before = self.config.read_bytes()
        result = self._run("status", check=True)
        expected = "absent" if os.geteuid() == 0 else "inaccessible (run status with sudo)"
        self.assertIn(f"First-run backup: {expected}", result.stdout)
        self.assertEqual(self.config.read_bytes(), before)

    def test_test_mode_cannot_target_the_real_system_root(self):
        env = self._env()
        env["FLASH_SYSTEM_ROOT"] = "/"
        result = subprocess.run(
            ["bash", str(SCRIPT), "install"],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refusing to target the host root", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
