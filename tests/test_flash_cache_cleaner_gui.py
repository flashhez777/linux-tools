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
from flash_kali_cache_cleaner_core import build_scan_report, target_ids_for_profile  # noqa: E402


class CacheCleanerCoreTests(unittest.TestCase):
    def test_allowlist_contains_additional_cache_only_categories(self):
        target_ids = {item["id"] for item in core.CACHE_TARGETS}
        required = {
            "thumbnails", "fontconfig", "mesa", "pip", "uv", "npm", "yarn",
            "pnpm", "poetry", "composer", "go-build", "ccache", "meson",
            "cargo", "gradle", "browser", "media-apps",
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

    def test_scan_targets_scans_only_the_requested_categories(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            selected = home / ".cache" / "thumbnails"
            unselected = home / ".cache" / "pip"
            selected.mkdir(parents=True)
            unselected.mkdir(parents=True)
            (selected / "thumb.bin").write_bytes(b"selected")
            (unselected / "wheel.whl").write_bytes(b"unselected")

            from unittest.mock import patch
            with patch("flash_kali_cache_cleaner_core.shutil.which", return_value=None):
                with patch.object(core, "_directory_size", wraps=core._directory_size) as measure:
                    result = core.scan_targets(home=home, target_ids=["thumbnails"])

            self.assertEqual([item["id"] for item in result], ["thumbnails"])
            self.assertEqual(result[0]["size"], 8)
            self.assertEqual([call.args[0] for call in measure.call_args_list], [selected])

    def test_scan_targets_reports_progress_for_selected_categories_only(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / ".cache" / "thumbnails").mkdir(parents=True)
            (home / ".cache" / "fontconfig").mkdir(parents=True)
            progress = []

            from unittest.mock import patch
            with patch("flash_kali_cache_cleaner_core.shutil.which", return_value=None):
                core.scan_targets(
                    home=home,
                    target_ids=["fontconfig", "thumbnails"],
                    progress_callback=lambda current, total, label: progress.append((current, total, label)),
                )

            self.assertEqual(
                progress,
                [(1, 2, "Thumbnail previews"), (2, 2, "Font cache")],
            )

    def test_native_du_backend_measures_apparent_size_without_python_fallback(self):
        import shutil
        from unittest.mock import patch

        if shutil.which("du") is None:
            self.skipTest("GNU du is not installed")
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "thumb.bin").write_bytes(b"1234567")

            with patch.object(core, "_directory_size", side_effect=AssertionError("Python fallback used")):
                result = core.scan_targets(home=home, target_ids=["thumbnails"])

            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["size"], 7)

    def test_scan_targets_rejects_unknown_category_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                core.scan_targets(home=Path(temp), target_ids=["../../etc"])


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




    def test_gui_startup_and_post_cleanup_refresh_use_quick_detection(self):
        source = (ROOT / "flash-kali-cache-cleaner-ui.py").read_text(encoding="utf-8")
        constructor = source.split("    def __init__", 1)[1].split("    def _configure_theme", 1)[0]
        self.assertIn("self.quick_detect()", constructor)
        self.assertNotIn("self.analyze()", constructor)
        queue_handler = source.split("    def _poll_queue", 1)[1]
        self.assertIn('self.quick_detect()', queue_handler)


class CacheCleanerFeatureTests(unittest.TestCase):
    def test_profiles_only_select_known_user_cache_categories(self):
        defaults = {item["id"] for item in core.CACHE_TARGETS if item["default"]}
        self.assertEqual(set(target_ids_for_profile("Recommended")), defaults)
        self.assertEqual(
            set(target_ids_for_profile("Developer caches")),
            {item["id"] for item in core.CACHE_TARGETS if item["group"] == "Developer caches"},
        )
        self.assertEqual(
            set(target_ids_for_profile("All user caches")),
            {item["id"] for item in core.CACHE_TARGETS},
        )
        self.assertNotIn("apt", target_ids_for_profile("All user caches"))

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            target_ids_for_profile("Delete system files")

    def test_scan_report_contains_relative_paths_and_selection_without_home_path(self):
        report = build_scan_report(
            [
                {
                    "id": "thumbnails",
                    "group": "Desktop & graphics",
                    "label": "Thumbnail previews",
                    "description": "Rebuildable previews.",
                    "size": 1536,
                    "found_paths": (".cache/thumbnails",),
                    "skipped_paths": ("../../etc",),
                }
            ],
            selected_ids={"thumbnails"},
            apt_selected=True,
            apt_size=4096,
            generated_at="2026-12-23T12:00:00+00:00",
        )
        self.assertEqual(report["generated_at"], "2026-12-23T12:00:00+00:00")
        self.assertEqual(report["targets"][0]["size_bytes"], 1536)
        self.assertEqual(report["targets"][0]["found_paths"], [".cache/thumbnails"])
        self.assertEqual(report["targets"][0]["skipped_paths"], [])
        self.assertTrue(report["apt"]["selected"])
        self.assertEqual(report["apt"]["size_bytes"], 4096)
        self.assertNotIn("home_directory", report)
        self.assertNotIn("../../etc", str(report))

    def test_scan_report_omits_absolute_or_traversal_paths(self):
        report = build_scan_report(
            [{
                "id": "thumbnails",
                "group": "Untrusted group",
                "label": "Untrusted label",
                "description": "Untrusted description",
                "size": 0,
                "found_paths": ("/etc", "../Documents", ".cache/thumbnails", ".cache/not-allowlisted"),
                "skipped_paths": ("../../../tmp",),
            }],
            selected_ids=set(),
        )
        self.assertEqual(report["targets"][0]["found_paths"], [".cache/thumbnails"])
        self.assertEqual(report["targets"][0]["skipped_paths"], [])
        self.assertEqual(report["targets"][0]["group"], "Desktop & graphics")
        self.assertEqual(report["targets"][0]["label"], "Thumbnail previews")

    def test_scan_report_ignores_unknown_target_ids(self):
        report = build_scan_report(
            [{"id": "system-root", "size": 999999, "found_paths": ("/",)}],
            selected_ids={"system-root"},
        )
        self.assertEqual(report["targets"], [])
        self.assertEqual(report["selected_target_ids"], [])


class CacheCleanerInstallerTests(unittest.TestCase):
    def test_gui_and_installer_have_valid_python_and_bash_syntax(self):
        gui = ROOT / "flash-kali-cache-cleaner-ui.py"
        core = ROOT / "flash_kali_cache_cleaner_core.py"
        maintenance = ROOT / "flash_kali_maintenance.py"
        installer = ROOT / "flash-kali-cache-cleaner-ui.sh"
        self.assertTrue(gui.is_file(), "Desktop GUI is missing")
        self.assertTrue(core.is_file(), "Cleanup core is missing")
        self.assertTrue(maintenance.is_file(), "Maintenance module is missing")
        self.assertTrue(installer.is_file(), "GUI installer is missing")
        py_compile = subprocess.run(
            [sys.executable, "-m", "py_compile", str(gui), str(core), str(maintenance)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(py_compile.returncode, 0, py_compile.stderr)
        bash_check = subprocess.run(
            ["bash", "-n", str(installer)], capture_output=True, text=True, check=False
        )
        self.assertEqual(bash_check.returncode, 0, bash_check.stderr)

    def test_installer_identity_checks_use_the_exact_downloaded_filenames(self):
        installer = (ROOT / "flash-kali-cache-cleaner-ui.sh").read_text(encoding="utf-8")
        expected = {
            "GUI_MODULE": "FLASH_KALI_CACHE_CLEANER_GUI_V1",
            "CORE_MODULE": "FLASH_KALI_CACHE_CLEANER_CORE_V1",
            "MAINTENANCE_MODULE": "FLASH_KALI_MAINTENANCE_V1",
            "CLI_MODULE": "FLASH_KALI_CACHE_CLEANER_CLI_V1",
        }
        for variable, marker in expected.items():
            with self.subTest(module=variable):
                expected_check = 'verify_identity "$temp_dir/$' + variable + '" "' + marker + '"'
                self.assertIn(expected_check, installer)

    def test_installer_uses_canonical_module_names_for_every_stage(self):
        installer = (ROOT / "flash-kali-cache-cleaner-ui.sh").read_text(encoding="utf-8")
        modules = {
            "GUI_MODULE": "flash-kali-cache-cleaner-ui.py",
            "CORE_MODULE": "flash_kali_cache_cleaner_core.py",
            "MAINTENANCE_MODULE": "flash_kali_maintenance.py",
            "CLI_MODULE": "flash_kali_cache_cleaner_cli.py",
        }
        for variable, filename in modules.items():
            with self.subTest(module=variable):
                self.assertIn(f'readonly {variable}="{filename}"', installer)
                self.assertIn(
                    f'fetch "${variable}" "$temp_dir/${variable}"', installer
                )
                self.assertIn(
                    f'install -m 0644 "$temp_dir/${variable}" "$APP_DIR/${variable}"',
                    installer,
                )

        self.assertIn('verify_identity "$temp_dir/$CORE_MODULE"', installer)
        self.assertNotIn("flash_kali-cache-cleaner_core.py", installer)
        self.assertNotIn("flash-kali-cache-cleaner_core.py", installer)

    def test_installer_reports_its_build_and_requests_fresh_module_downloads(self):
        installer = (ROOT / "flash-kali-cache-cleaner-ui.sh").read_text(encoding="utf-8")
        self.assertIn("INSTALLER_VERSION=", installer)
        self.assertIn('log "Installer version: $INSTALLER_VERSION"', installer)
        self.assertIn("-H 'Cache-Control: no-cache'", installer)
        self.assertIn("-H 'Pragma: no-cache'", installer)

    def test_installer_creates_menu_and_desktop_shortcuts_and_downloads_over_https(self):
        installer = (ROOT / "flash-kali-cache-cleaner-ui.sh").read_text(encoding="utf-8")
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/", installer)
        self.assertIn("--proto '=https'", installer)
        self.assertIn('readonly LAUNCHER_DIR="$HOME/.local/share/applications"', installer)
        self.assertIn("flash-kali-cache-cleaner.desktop", installer)
        self.assertIn("xdg-user-dir DESKTOP", installer)
        self.assertIn('desktop_shortcut="$desktop_dir/flash-kali-cache-cleaner.desktop"', installer)
        self.assertIn('write_launcher "$desktop_shortcut" 0755', installer)
        self.assertIn('rm -f -- "$DESKTOP_FILE" "$desktop_shortcut" "$BIN_DIR/flash-kali-cache-cleaner"', installer)
        self.assertIn('gio set --type=string "$desktop_shortcut" metadata::trusted true', installer)
        self.assertIn("python3-tk", installer)
        self.assertIn('fetch "$MAINTENANCE_MODULE" "$temp_dir/$MAINTENANCE_MODULE"', installer)
        self.assertIn('verify_identity "$temp_dir/$MAINTENANCE_MODULE"', installer)
        self.assertIn('install -m 0644 "$temp_dir/$MAINTENANCE_MODULE" "$APP_DIR/$MAINTENANCE_MODULE"', installer)
        self.assertIn('fetch "$CLI_MODULE" "$temp_dir/$CLI_MODULE"', installer)
        self.assertIn('verify_identity "$temp_dir/$CLI_MODULE"', installer)
        self.assertIn('install -m 0644 "$temp_dir/$CLI_MODULE" "$APP_DIR/$CLI_MODULE"', installer)
        self.assertIn("write_cli_launcher", installer)

    def test_gui_keeps_apt_optional_and_uses_polkit_not_sudo(self):
        gui = (ROOT / "flash-kali-cache-cleaner-ui.py").read_text(encoding="utf-8")
        self.assertIn("APT downloaded package archive", gui)
        self.assertIn("pkexec", gui)
        self.assertNotIn('["sudo"', gui)
        self.assertIn("browser", gui.lower())
        self.assertIn("export_report", gui)
        self.assertIn("preview_selected", gui)
        self.assertIn("_filter_categories", gui)
        self.assertIn("open_disk_analyzer", gui)
        self.assertIn("open_large_file_finder", gui)
        self.assertIn("open_duplicate_finder", gui)
        self.assertIn("open_startup_manager", gui)
        self.assertIn("open_health_check", gui)
        self.assertIn("open_software_updates", gui)
        self.assertIn("open_driver_report", gui)
        self.assertIn("open_schedule_manager", gui)
        self.assertIn("export_tool_report", gui)

    def test_gui_analyze_scans_only_selected_categories_and_reports_progress(self):
        gui = (ROOT / "flash-kali-cache-cleaner-ui.py").read_text(encoding="utf-8")
        self.assertIn("selected_ids = self._selected_ids()", gui)
        self.assertIn("target_ids=selected_ids", gui)
        self.assertIn("progress_callback=report_progress", gui)
        self.assertIn('kind == "scan_progress"', gui)
        self.assertIn("self.progress.configure(", gui)

    def test_readme_documents_ui_install_and_cache_categories(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' 'https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh?v=20261224-quick1' | bash",
            readme,
        )
        self.assertIn("FLASH Cache Cleaner Desktop", readme)
        self.assertIn("Browser caches", readme)
        self.assertIn("Maintenance suite", readme)
        self.assertIn("Analyze now scans only the categories you selected", readme)


if __name__ == "__main__":
    unittest.main()
