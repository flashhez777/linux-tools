#!/usr/bin/env python3
"""Regression tests for the cache-only FLASH Python engine."""

from pathlib import Path
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import flash_kali_cache_cleaner_core as core


class CacheCleanerCoreTests(unittest.TestCase):
    def test_allowlist_contains_cache_only_categories(self):
        target_ids = {item["id"] for item in core.CACHE_TARGETS}
        self.assertTrue({
            "thumbnails", "fontconfig", "mesa", "pip", "uv", "npm", "yarn",
            "app-caches", "app-logs", "pnpm", "poetry", "composer", "go-build",
            "ccache", "meson", "cargo", "gradle", "browser", "media-apps",
            "discord", "gpu-shaders",
        }.issubset(target_ids))
        for target in core.CACHE_TARGETS:
            for relative in target["paths"]:
                self.assertFalse(Path(relative).is_absolute())
                self.assertNotIn("..", Path(relative).parts)

    def test_discord_cache_allowlist_excludes_sensitive_profile_data(self):
        target = next(item for item in core.CACHE_TARGETS if item["id"] == "discord")
        expected = {
            ".config/discord/Cache",
            ".config/discord/Code Cache",
            ".config/discord/GPUCache",
            ".config/discordcanary/Cache",
            ".config/discordptb/Cache",
            ".var/app/com.discordapp.Discord/config/discord/Cache",
        }
        self.assertTrue(expected.issubset(set(target["paths"])))
        for relative in target["paths"]:
            normalized = relative.casefold()
            self.assertTrue(any(token in normalized for token in ("cache", "gpu")))
            self.assertNotIn("local storage", normalized)
            self.assertNotIn("session storage", normalized)
            self.assertNotIn("leveldb", normalized)
            self.assertNotIn("downloads", normalized)

    def test_gpu_shader_cache_allowlist_contains_rebuildable_cache_paths_only(self):
        target = next(item for item in core.CACHE_TARGETS if item["id"] == "gpu-shaders")
        expected = {
            ".cache/mesa_shader_cache",
            ".cache/vulkan",
            ".nv/GLCache",
            ".nv/ComputeCache",
            ".local/share/Steam/steamapps/shadercache",
        }
        self.assertTrue(expected.issubset(set(target["paths"])))
        for relative in target["paths"]:
            self.assertFalse(Path(relative).is_absolute())
            self.assertNotIn("..", Path(relative).parts)
        self.assertFalse(any("steamapps/common" in path for path in target["paths"]))

    def test_discord_cache_cleanup_removes_only_allowlisted_cache_directories_when_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache_relatives = (
                ".config/discord/Cache",
                ".config/discord/Code Cache",
                ".config/discord/GPUCache",
            )
            for relative in cache_relatives:
                cache = home / relative
                cache.mkdir(parents=True)
                (cache / "payload.bin").write_bytes(b"rebuildable")
            local_storage = home / ".config/discord/Local Storage/leveldb"
            local_storage.mkdir(parents=True)
            (local_storage / "000003.log").write_bytes(b"persistent app data")

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("discord", home=home, running_discord=[])

            self.assertEqual(result["status"], "cleaned")
            for relative in cache_relatives:
                self.assertEqual(list((home / relative).iterdir()), [])
            self.assertTrue((local_storage / "000003.log").exists())

    def test_discord_cache_cleanup_is_skipped_when_discord_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".config/discord/Cache"
            cache.mkdir(parents=True)
            payload = cache / "payload.bin"
            payload.write_bytes(b"keep while Discord is active")

            result = core.clean_target("discord", home=home, running_discord=["Discord"])

            self.assertEqual(result["status"], "skipped")
            self.assertEqual(result["removed"], 0)
            self.assertTrue(payload.exists())

    def test_gpu_shader_cleanup_preserves_steam_cache_while_steam_is_running(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            shader_relatives = (
                ".nv/GLCache",
                ".nv/ComputeCache",
                ".cache/vulkan",
                ".local/share/Steam/steamapps/shadercache",
            )
            for relative in shader_relatives:
                cache = home / relative
                cache.mkdir(parents=True)
                (cache / "shader.bin").write_bytes(b"compiled shader")
            unrelated = home / ".nv/Profiles"
            unrelated.mkdir(parents=True)
            (unrelated / "settings.json").write_text("preserve", encoding="utf-8")

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("gpu-shaders", home=home, running_steam=["steam"])

            self.assertEqual(result["status"], "cleaned")
            self.assertTrue((home / ".local/share/Steam/steamapps/shadercache/shader.bin").exists())
            self.assertFalse((home / ".nv/GLCache/shader.bin").exists())
            self.assertFalse((home / ".nv/ComputeCache/shader.bin").exists())
            self.assertFalse((home / ".cache/vulkan/shader.bin").exists())
            self.assertTrue((unrelated / "settings.json").exists())

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                second = core.clean_target("gpu-shaders", home=home, running_steam=[])

            self.assertEqual(second["status"], "cleaned")
            self.assertEqual(list((home / ".local/share/Steam/steamapps/shadercache").iterdir()), [])

    def test_generic_cache_cleanup_defers_discord_and_shader_trees_to_guarded_targets(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            discord_cache = home / ".config/discord/Cache"
            shader_cache = home / ".cache/mesa_shader_cache"
            ordinary_cache = home / ".cache/editor"
            for cache in (discord_cache, shader_cache, ordinary_cache):
                cache.mkdir(parents=True)
                (cache / "payload.bin").write_bytes(b"cache")

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("app-caches", home=home, running_browsers=[])

            self.assertTrue((discord_cache / "payload.bin").exists())
            self.assertTrue((shader_cache / "payload.bin").exists())
            self.assertFalse((ordinary_cache / "payload.bin").exists())
            skipped = " ".join(result["skipped"])
            self.assertIn("discord", skipped.casefold())
            self.assertIn("mesa_shader_cache", skipped)

    def test_allowlist_excludes_os_configuration_logs_and_personal_data(self):
        forbidden = (
            "/etc/", "/usr/", "/bin/", "/boot/", "/var/log/", "/var/lib/",
            ".mozilla/", "Downloads/", "Documents/", "Trash/",
            "/tmp/", "/var/tmp/",
        )
        for target in core.CACHE_TARGETS:
            for relative in target["paths"]:
                normalized = "/" + relative.strip("/") + "/"
                for denied in forbidden:
                    self.assertNotIn(denied, normalized, target["id"])
                if target["id"] not in {"app-caches", "app-logs", "ai-apps", "discord"}:
                    self.assertNotIn(".config/", normalized, target["id"])

    def test_all_app_cache_discovery_finds_hidden_xdg_flatpak_snap_and_desktop_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            relative_paths = (
                ".cache/editor",
                ".var/app/org.example.Editor/cache",
                "snap/editor/current/.cache",
                ".config/editor/Cache",
                ".local/share/editor/cache",
            )
            for index, relative in enumerate(relative_paths):
                cache = home / relative
                cache.mkdir(parents=True)
                (cache / f"payload-{index}.bin").write_bytes(b"cache-data")

            outside = Path(temp) / "outside"
            outside.mkdir()
            protected = outside / "keep.bin"
            protected.write_bytes(b"preserve")
            (home / ".cache" / "linked-cache").symlink_to(outside, target_is_directory=True)

            discovered = core._discover_named_cache_directories(home.resolve())
            discovered_relative = {path.relative_to(home).as_posix() for path in discovered}
            self.assertTrue(set(relative_paths).issubset(discovered_relative))
            self.assertNotIn(".cache/linked-cache", discovered_relative)

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("app-caches", home=home, running_browsers=[])

            self.assertEqual(result["status"], "cleaned")
            for relative in relative_paths:
                self.assertEqual(list((home / relative).iterdir()), [])
            self.assertEqual(protected.read_bytes(), b"preserve")

    def test_app_cache_cleanup_preserves_browser_and_open_cache_trees(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            browser_cache = home / ".cache" / "google-chrome"
            editor_cache = home / ".cache" / "editor"
            browser_cache.mkdir(parents=True)
            editor_cache.mkdir(parents=True)
            browser_file = browser_cache / "browser.cache"
            editor_file = editor_cache / "editor.cache"
            browser_file.write_bytes(b"browser")
            editor_file.write_bytes(b"editor")

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("app-caches", home=home, running_browsers=["chrome"])
            self.assertTrue(browser_file.exists())
            self.assertFalse(editor_file.exists())
            self.assertIn("google-chrome", " ".join(result["skipped"]))

            editor_file.write_bytes(b"open")
            with patch.object(core, "_open_user_fd_paths", return_value={str(editor_file)}):
                result = core.clean_target("app-caches", home=home, running_browsers=[])
            self.assertTrue(editor_file.exists())
            self.assertIn("editor", " ".join(result["skipped"]))

    def test_application_log_cleanup_removes_only_expired_closed_hidden_logs(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            state_logs = home / ".local" / "state" / "editor" / "logs"
            config_logs = home / ".config" / "chat" / "logs"
            state_logs.mkdir(parents=True)
            config_logs.mkdir(parents=True)
            old_hidden = state_logs / ".debug.log"
            old_rotated = config_logs / "application.log.1.gz"
            recent = config_logs / "current.log"
            non_log = config_logs / "settings.json"
            for path in (old_hidden, old_rotated, recent, non_log):
                path.write_bytes(b"log-data")
            old_time = time.time() - (31 * 24 * 60 * 60)
            os.utime(old_hidden, (old_time, old_time))
            os.utime(old_rotated, (old_time, old_time))

            with patch.object(core, "_open_user_fd_paths", return_value={str(old_rotated)}):
                result = core.clean_target("app-logs", home=home)

            self.assertEqual(result["status"], "cleaned")
            self.assertFalse(old_hidden.exists())
            self.assertTrue(old_rotated.exists(), "open log files must be preserved")
            self.assertTrue(recent.exists(), "recent logs must be preserved")
            self.assertTrue(non_log.exists(), "application settings must be preserved")
            self.assertEqual(result["removed"], 1)

    def test_application_log_scan_includes_hidden_cache_npm_and_gradle_logs(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            relative_paths = (
                ".cache/editor/logs/editor.log",
                ".npm/_logs/old-debug.log",
                ".gradle/daemon/8.0/daemon.log",
            )
            for relative in relative_paths:
                path = home / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("old log", encoding="utf-8")
                old_time = time.time() - (31 * 24 * 60 * 60)
                os.utime(path, (old_time, old_time))

            found = {path.relative_to(home).as_posix() for path in core._discover_application_log_files(home.resolve())}
            self.assertTrue(set(relative_paths).issubset(found))

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("app-logs", home=home)

            self.assertEqual(result["status"], "cleaned")
            self.assertEqual(result["removed"], len(relative_paths))
            self.assertTrue(all(not (home / path).exists() for path in relative_paths))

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
            # Simulate a successful process inventory with no open cache handles.
            with patch.object(core, "_open_user_fd_paths", return_value=set()):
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
            # Simulate a successful process inventory with no open cache handles.
            with patch.object(core, "_open_user_fd_paths", return_value=set()):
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

            with patch.object(core, "_open_user_fd_paths", return_value=set()):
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

    def test_browser_cleanup_includes_discovered_hidden_profile_cache_directories(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            cache = home / ".config" / "google-chrome" / "Default" / "Cache"
            firefox_cache = home / ".mozilla" / "firefox" / "test.default-release" / "cache2"
            cache.mkdir(parents=True)
            firefox_cache.mkdir(parents=True)
            profile_database = firefox_cache.parent / "places.sqlite"
            profile_database.write_bytes(b"preserve profile database")
            payload = cache / "entry.bin"
            firefox_payload = firefox_cache / "entries"
            payload.write_bytes(b"browser cache")
            firefox_payload.write_bytes(b"firefox cache")
            with patch.object(core, "_open_user_fd_paths", return_value=set()):
                result = core.clean_target("browser", home=home, running_browsers=[])
            self.assertEqual(result["status"], "cleaned")
            self.assertFalse(payload.exists())
            self.assertFalse(firefox_payload.exists())
            self.assertTrue(cache.is_dir())
            self.assertTrue(firefox_cache.is_dir())
            self.assertEqual(profile_database.read_bytes(), b"preserve profile database")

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




    def test_open_file_inventory_can_target_a_specific_user_uid(self):
        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp) / "proc"
            process = proc / "1234"
            fd_directory = process / "fd"
            fd_directory.mkdir(parents=True)
            uid = os.getuid()
            (process / "comm").write_text("editor\n", encoding="utf-8")
            (process / "status").write_text(
                f"Name:\teditor\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n",
                encoding="utf-8",
            )
            opened_file = Path(temp) / "active-cache.bin"
            opened_file.write_bytes(b"active")
            (fd_directory / "7").symlink_to(opened_file)

            opened = core._open_user_fd_paths(proc, user_uid=uid)

        self.assertIsNotNone(opened)
        self.assertIn(str(opened_file), opened)


    def test_ai_app_cache_target_is_explicit_and_never_targets_chat_history_or_models(self):
        target = next(item for item in core.CACHE_TARGETS if item["id"] == "ai-apps")
        self.assertIn("AI application caches", target["group"])
        for relative in target["paths"]:
            normalized = relative.casefold()
            self.assertTrue(any(name in normalized for name in ("cache", "gpu", "dawn", "service worker")))
            self.assertNotIn("history", normalized)
            self.assertNotIn("conversation", normalized)
            self.assertNotIn("model", normalized)
            self.assertFalse(Path(relative).is_absolute())
            self.assertNotIn("..", Path(relative).parts)

    def test_ai_cache_cleanup_preserves_open_cache_files(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            target = home / ".config" / "Cursor" / "Cache"
            target.mkdir(parents=True)
            active = target / "active.cache"
            active.write_bytes(b"active")
            with patch.object(core, "_open_user_fd_paths", return_value={str(active)}):
                result = core.clean_target("ai-apps", home=home, process_uid=os.getuid())
            self.assertTrue(active.exists())
            self.assertEqual(result["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
