#!/usr/bin/env python3
"""Safety and UI contract tests for the FLASH cache-cleaner desktop app."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import flash_kali_cache_cleaner_core as core  # noqa: E402


class CacheCleanerCoreTests(unittest.TestCase):
    def test_allowlist_contains_additional_cache_only_categories(self):
        target_ids = {item["id"] for item in core.CACHE_TARGETS}
        required = {
            "thumbnails", "fontconfig", "mesa", "pip", "uv", "npm", "yarn",
            "pnpm", "poetry", "composer", "go-build", "ccache", "meson",
            "cargo", "gradle", "browser",
        }
        self.assertTrue(required.issubset(target_ids))

    def test_allowlist_excludes_os_configuration_logs_and_personal_data(self):
        forbidden = (
            "/etc/", "/usr/", "/bin/", "/boot/", "/var/log/", "/var/lib/",
            ".config/", ".mozilla/", "Downloads/", "Documents/", "Trash/",
            "/tmp/", "/var/tmp/",
        )
        for target in core.CACHE_TARGETS:
            for relative_path in target["paths"]:
                normalized = "/" + relative_path.strip("/") + "/"
                for denied in forbidden:
                    self.assertNotIn(denied, normalized, target["id"])

    def test_scan_reports_existing_cache_size_and_ignores_missing_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "thumb.bin").write_bytes(b"12345")
            result = core.scan_targets(home=home)
            by_id = {item["id"]: item for item in result}
            self.assertEqual(by_id["thumbnails"]["size"], 5)
            self.assertEqual(by_id["fontconfig"]["size"], 0)

    def test_clean_target_removes_contents_but_preserves_cache_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "thumb.bin").write_bytes(b"cache")
            nested = cache / "nested"
            nested.mkdir()
            (nested / "data.bin").write_bytes(b"more cache")
            result = core.clean_target("thumbnails", home=home)
            self.assertEqual(result["status"], "cleaned")
            self.assertTrue(cache.is_dir())
            self.assertEqual(list(cache.iterdir()), [])

    def test_clean_target_never_follows_a_symlinked_cache_root(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            outside = Path(temp) / "outside"
            home.mkdir()
            outside.mkdir()
            protected = outside / "keep.txt"
            protected.write_text("do not remove", encoding="utf-8")
            (home / ".cache").mkdir()
            (home / ".cache" / "thumbnails").symlink_to(outside, target_is_directory=True)
            result = core.clean_target("thumbnails", home=home)
            self.assertEqual(result["status"], "skipped")
            self.assertEqual(protected.read_text(encoding="utf-8"), "do not remove")

    def test_clean_target_rejects_unknown_target_ids(self):
        with self.assertRaises(ValueError):
            core.clean_target("../etc", home=Path.home())

    def test_browser_cache_is_skipped_when_browser_process_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "mozilla" / "firefox"
            cache.mkdir(parents=True)
            (cache / "cache2").mkdir()
            result = core.clean_target("browser", home=home, running_browsers=["firefox"])
            self.assertEqual(result["status"], "skipped")
            self.assertTrue((cache / "cache2").is_dir())

    def test_nested_symlinks_are_unlinked_without_touching_their_targets(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            outside = Path(temp) / "outside"
            (home / ".cache" / "thumbnails").mkdir(parents=True)
            outside.mkdir()
            protected = outside / "important.txt"
            protected.write_text("preserved", encoding="utf-8")
            (home / ".cache" / "thumbnails" / "linked").symlink_to(outside, target_is_directory=True)
            result = core.clean_target("thumbnails", home=home)
            self.assertEqual(result["status"], "cleaned")
            self.assertEqual(protected.read_text(encoding="utf-8"), "preserved")

    def test_cache_targets_are_relative_and_cannot_escape_home(self):
        for target in core.CACHE_TARGETS:
            for relative_path in target["paths"]:
                self.assertFalse(Path(relative_path).is_absolute())
                self.assertNotIn("..", Path(relative_path).parts)


class CacheCleanerInstallerTests(unittest.TestCase):
    def test_gui_and_installer_have_valid_python_and_bash_syntax(self):
        gui = ROOT / "flash-kali-cache-cleaner-ui.py"
        installer = ROOT / "flash-kali-cache-cleaner-ui.sh"
        self.assertTrue(gui.is_file(), "Desktop GUI is missing")
        self.assertTrue(installer.is_file(), "GUI installer is missing")
        py_compile = subprocess.run(
            [sys.executable, "-m", "py_compile", str(gui)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(py_compile.returncode, 0, py_compile.stderr)
        bash_check = subprocess.run(
            ["bash", "-n", str(installer)], capture_output=True, text=True, check=False
        )
        self.assertEqual(bash_check.returncode, 0, bash_check.stderr)

    def test_installer_creates_menu_and_desktop_shortcuts_and_downloads_over_https(self):
        installer = (ROOT / "flash-kali-cache-cleaner-ui.sh").read_text(encoding="utf-8")
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/", installer)
        self.assertIn("--proto '=https'", installer)
        self.assertIn('readonly LAUNCHER_DIR="$HOME/.local/share/applications"', installer)
        self.assertIn("flash-kali-cache-cleaner.desktop", installer)
        self.assertIn("xdg-user-dir DESKTOP", installer)
        self.assertIn('desktop_shortcut="$desktop_dir/flash-kali-cache-cleaner.desktop"', installer)
        self.assertIn('write_launcher "$desktop_shortcut" 0755', installer)
        self.assertIn('rm -f -- "$DESKTOP_FILE" "$desktop_shortcut"', installer)
        self.assertIn('gio set --type=string "$desktop_shortcut" metadata::trusted true', installer)
        self.assertIn("python3-tk", installer)

    def test_gui_keeps_apt_optional_and_uses_polkit_not_sudo(self):
        gui = (ROOT / "flash-kali-cache-cleaner-ui.py").read_text(encoding="utf-8")
        self.assertIn("APT downloaded package archive", gui)
        self.assertIn("pkexec", gui)
        self.assertNotIn('["sudo"', gui)
        self.assertIn("browser", gui.lower())

    def test_readme_documents_ui_install_and_cache_categories(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh | bash",
            readme,
        )
        self.assertIn("FLASH Cache Cleaner Desktop", readme)
        self.assertIn("Browser caches", readme)


if __name__ == "__main__":
    unittest.main()
