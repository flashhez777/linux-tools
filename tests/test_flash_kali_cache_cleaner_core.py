#!/usr/bin/env python3
"""Regression tests for the cache-only FLASH Python engine."""

from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import flash_kali_cache_cleaner_core as core


class CacheCleanerCoreTests(unittest.TestCase):
    def test_allowlist_contains_cache_only_categories(self):
        target_ids = {item["id"] for item in core.CACHE_TARGETS}
        self.assertTrue({
            "thumbnails", "fontconfig", "mesa", "pip", "uv", "npm", "yarn",
            "pnpm", "poetry", "composer", "go-build", "ccache", "meson",
            "cargo", "gradle", "browser", "media-apps",
        }.issubset(target_ids))
        for target in core.CACHE_TARGETS:
            for relative in target["paths"]:
                self.assertFalse(Path(relative).is_absolute())
                self.assertNotIn("..", Path(relative).parts)

    def test_allowlist_excludes_os_configuration_logs_and_personal_data(self):
        forbidden = (
            "/etc/", "/usr/", "/bin/", "/boot/", "/var/log/", "/var/lib/",
            ".config/", ".mozilla/", "Downloads/", "Documents/", "Trash/",
            "/tmp/", "/var/tmp/",
        )
        for target in core.CACHE_TARGETS:
            for relative in target["paths"]:
                normalized = "/" + relative.strip("/") + "/"
                for denied in forbidden:
                    self.assertNotIn(denied, normalized, target["id"])

    def test_scan_measures_existing_cache_and_ignores_missing_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "thumb.bin").write_bytes(b"12345")
            with patch.object(core, "_directory_sizes_fast", return_value=None):
                report = core.scan_targets(home=home)
            by_id = {item["id"]: item for item in report}
            self.assertEqual(by_id["thumbnails"]["size"], 5)
            self.assertEqual(by_id["fontconfig"]["size"], 0)

    def test_scan_targets_only_measures_requested_categories(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            selected = home / ".cache" / "thumbnails"
            unselected = home / ".cache" / "pip"
            selected.mkdir(parents=True)
            unselected.mkdir(parents=True)
            (selected / "thumb.bin").write_bytes(b"selected")
            (unselected / "wheel.whl").write_bytes(b"unselected")
            with patch("flash_kali_cache_cleaner_core.shutil.which", return_value=None):
                with patch.object(core, "_directory_size", wraps=core._directory_size) as measure:
                    result = core.scan_targets(home=home, target_ids=["thumbnails"])
            self.assertEqual([item["id"] for item in result], ["thumbnails"])
            self.assertEqual(result[0]["size"], 8)
            self.assertEqual([call.args[0] for call in measure.call_args_list], [selected])

    def test_quick_detection_does_not_walk_cache_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "thumbnails"
            cache.mkdir(parents=True)
            (cache / "large.bin").write_bytes(b"data")
            with patch.object(core, "_directory_size", side_effect=AssertionError("walked cache")):
                with patch.object(core, "_directory_sizes_fast", side_effect=AssertionError("ran du")):
                    result = core.detect_targets(home=home, target_ids=["thumbnails"])
            self.assertEqual(result[0]["found_paths"], (".cache/thumbnails",))
            self.assertFalse(result[0]["size_measured"])

    def test_quick_detection_rejects_unknown_targets(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                core.detect_targets(home=Path(temp), target_ids=["../../etc"])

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

    def test_startup_all_user_cache_profile_includes_supported_browser_cache_roots(self):
        selected = set(core.target_ids_for_profile("All user caches"))
        self.assertIn("browser", selected)
        browser = next(item for item in core.CACHE_TARGETS if item["id"] == "browser")
        expected = {
            ".cache/mozilla/firefox",
            ".cache/chromium",
            ".cache/google-chrome",
            ".cache/BraveSoftware/Brave-Browser",
            ".cache/microsoft-edge",
            ".cache/vivaldi",
            ".cache/opera",
            ".cache/opera-gx",
            ".cache/librewolf",
        }
        self.assertTrue(expected.issubset(set(browser["paths"])))

    def test_browser_cache_target_empties_all_allowlisted_browser_caches_when_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            browser = next(item for item in core.CACHE_TARGETS if item["id"] == "browser")
            cache_dirs = []
            for index, relative in enumerate(browser["paths"]):
                cache = home / relative
                cache.mkdir(parents=True)
                payload = cache / f"cache-{index}.bin"
                payload.write_bytes(b"browser cache")
                cache_dirs.append((cache, payload))

            result = core.clean_target("browser", home=home, running_browsers=[])

            self.assertEqual(result["status"], "cleaned")
            for cache, payload in cache_dirs:
                self.assertTrue(cache.is_dir())
                self.assertEqual(list(cache.iterdir()), [])
                self.assertFalse(payload.exists())

    def test_browser_process_guard_recognizes_supported_browser_processes(self):
        self.assertTrue({
            "firefox", "firefox-esr", "chromium", "chrome", "google-chrome",
            "brave", "brave-browser", "microsoft-edge", "msedge",
            "vivaldi", "vivaldi-bin", "opera", "opera-gx", "librewolf",
        }.issubset(set(core.BROWSER_PROCESSES)))

    def test_browser_cache_is_skipped_when_browser_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".cache" / "mozilla" / "firefox"
            cache.mkdir(parents=True)
            (cache / "cache2").mkdir()
            result = core.clean_target("browser", home=home, running_browsers=["firefox"])
            self.assertEqual(result["status"], "skipped")
            self.assertTrue((cache / "cache2").is_dir())

    def test_profiles_only_select_known_user_cache_categories(self):
        defaults = {item["id"] for item in core.CACHE_TARGETS if item["default"]}
        self.assertEqual(set(core.target_ids_for_profile("Recommended")), defaults)
        self.assertEqual(
            set(core.target_ids_for_profile("Developer caches")),
            {item["id"] for item in core.CACHE_TARGETS if item["group"] == "Developer caches"},
        )
        self.assertEqual(set(core.target_ids_for_profile("All user caches")), {item["id"] for item in core.CACHE_TARGETS})
        self.assertNotIn("apt", core.target_ids_for_profile("All user caches"))

    def test_scan_report_filters_untrusted_paths_and_unknown_targets(self):
        report = core.build_scan_report(
            [{
                "id": "thumbnails",
                "group": "Untrusted group",
                "label": "Untrusted label",
                "description": "Untrusted description",
                "size": 1536,
                "found_paths": ("/etc", "../Documents", ".cache/thumbnails", ".cache/not-allowlisted"),
                "skipped_paths": ("../../../tmp",),
            }],
            selected_ids={"thumbnails"},
        )
        self.assertEqual(report["targets"][0]["found_paths"], [".cache/thumbnails"])
        self.assertEqual(report["targets"][0]["skipped_paths"], [])
        self.assertEqual(report["targets"][0]["group"], "Desktop & graphics")
        self.assertEqual(report["targets"][0]["label"], "Thumbnail previews")
        unknown = core.build_scan_report([{"id": "system-root", "size": 999999, "found_paths": ("/",)}], selected_ids={"system-root"})
        self.assertEqual(unknown["targets"], [])

    def test_storage_sense_triggers_when_free_percentage_reaches_threshold(self):
        usage = SimpleNamespace(total=100 * 1024**3, free=15 * 1024**3, used=85 * 1024**3)
        decision = core.storage_sense_decision(
            usage, min_free_percent=15, min_free_gb=5
        )
        self.assertTrue(decision["low_space"])
        self.assertEqual(decision["free_percent"], 15.0)

    def test_storage_sense_triggers_when_absolute_free_space_is_low(self):
        usage = SimpleNamespace(total=1024**4, free=4 * 1024**3, used=1020 * 1024**3)
        decision = core.storage_sense_decision(
            usage, min_free_percent=15, min_free_gb=5
        )
        self.assertTrue(decision["low_space"])
        self.assertLess(decision["free_percent"], 1.0)

    def test_storage_sense_does_not_trigger_when_both_limits_are_healthy(self):
        usage = SimpleNamespace(total=100 * 1024**3, free=20 * 1024**3, used=80 * 1024**3)
        decision = core.storage_sense_decision(
            usage, min_free_percent=15, min_free_gb=5
        )
        self.assertFalse(decision["low_space"])

    def test_storage_sense_rejects_invalid_thresholds(self):
        usage = SimpleNamespace(total=100, free=50, used=50)
        for percent, gigabytes in ((101, 5), (-1, 5), (15, -1), (float("nan"), 5)):
            with self.subTest(percent=percent, gigabytes=gigabytes):
                with self.assertRaises(ValueError):
                    core.storage_sense_decision(
                        usage, min_free_percent=percent, min_free_gb=gigabytes
                    )

    def test_disk_cleanup_profile_includes_safe_cache_targets_but_not_browser_data(self):
        selected = set(core.target_ids_for_profile("Disk Cleanup"))
        all_targets = {item["id"] for item in core.CACHE_TARGETS}
        self.assertEqual(selected, all_targets - {"browser"})
        self.assertIn("gradle", selected)
        self.assertNotIn("browser", selected)




if __name__ == "__main__":
    unittest.main()
