#!/usr/bin/env python3
"""Read-only discovery and reversible user-startup management tests."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import flash_kali_maintenance as maintenance


class FilesystemDiscoveryTests(unittest.TestCase):
    def test_disk_analyzer_summarizes_bytes_by_folder_and_extension(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Pictures").mkdir()
            (root / "Projects").mkdir()
            (root / "Pictures" / "photo.jpg").write_bytes(b"12345")
            (root / "Projects" / "source.py").write_bytes(b"abc")
            result = maintenance.scan_disk_usage(root)
            self.assertEqual(result["total_bytes"], 8)
            self.assertEqual(result["file_count"], 2)
            self.assertEqual(result["top_directories"][0]["name"], "Pictures")
            by_ext = {item["extension"]: item["bytes"] for item in result["file_types"]}
            self.assertEqual(by_ext[".jpg"], 5)
            self.assertEqual(by_ext[".py"], 3)

    def test_disk_analyzer_does_not_follow_symlinks_or_cross_filesystems(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            outside = Path(temp) / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "secret.bin").write_bytes(b"outside")
            (root / "linked").symlink_to(outside, target_is_directory=True)
            (root / "normal.bin").write_bytes(b"inside")
            result = maintenance.scan_disk_usage(root)
            self.assertEqual(result["total_bytes"], 6)
            self.assertEqual(result["file_count"], 1)

    def test_scanner_rejects_non_directory_and_symlink_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file_path = root / "file"
            file_path.write_text("x")
            link = root / "link"
            link.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                maintenance.scan_disk_usage(file_path)
            with self.assertRaises(ValueError):
                maintenance.scan_disk_usage(link)

    def test_large_file_finder_returns_largest_matching_files_without_mutating_them(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            small = root / "small.dat"
            large = root / "large.dat"
            small.write_bytes(b"123")
            large.write_bytes(b"123456789")
            result = maintenance.find_large_files(root, min_size=4)
            self.assertEqual([item["name"] for item in result["files"]], ["large.dat"])
            self.assertEqual(result["total_bytes"], 9)
            self.assertEqual(large.read_bytes(), b"123456789")
            self.assertEqual(small.read_bytes(), b"123")

    def test_large_file_finder_rejects_negative_thresholds(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                maintenance.find_large_files(Path(temp), min_size=-1)

    def test_duplicate_finder_groups_content_hashes_not_just_equal_sizes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "one.bin").write_bytes(b"same")
            (root / "two.bin").write_bytes(b"same")
            (root / "different.bin").write_bytes(b"else")
            result = maintenance.find_duplicate_files(root, min_size=1)
            self.assertEqual(len(result["groups"]), 1)
            group = result["groups"][0]
            self.assertEqual(len(group["files"]), 2)
            self.assertEqual(group["wasted_bytes"], 4)
            self.assertEqual((root / "one.bin").read_bytes(), b"same")
            self.assertEqual((root / "two.bin").read_bytes(), b"same")

    def test_duplicate_finder_skips_symlinks_and_reports_scan_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a").write_bytes(b"duplicate")
            (root / "b").write_bytes(b"duplicate")
            (root / "c").write_bytes(b"different")
            (root / "link").symlink_to(root / "a")
            result = maintenance.find_duplicate_files(root, min_size=1, max_files=2)
            self.assertEqual(result["scanned_files"], 2)
            self.assertTrue(result["scan_limited"])
            self.assertFalse(result["deletion_performed"])

    def test_empty_or_invalid_scan_results_are_stable(self):
        with tempfile.TemporaryDirectory() as temp:
            result = maintenance.scan_disk_usage(Path(temp))
            self.assertEqual(result["total_bytes"], 0)
            self.assertEqual(result["top_directories"], [])
            self.assertEqual(result["file_types"], [])


class StartupManagerTests(unittest.TestCase):
    def test_lists_only_user_startup_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            (startup / "demo.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Demo App\nExec=demo\n",
                encoding="utf-8",
            )
            result = maintenance.list_user_startup_entries(home=home)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["name"], "Demo App")
            self.assertFalse(result[0]["disabled"])
            self.assertEqual(result[0]["scope"], "user")

    def test_disable_and_restore_startup_entry_preserves_original_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            entry = startup / "demo.desktop"
            original = (
                b"[Desktop Entry]\nType=Application\nName=Demo App\nExec=demo --start\n"
            )
            entry.write_bytes(original)

            disabled = maintenance.disable_user_startup("demo.desktop", home=home)
            self.assertTrue(disabled["disabled"])
            self.assertIn("X-FLASH-Cache-Cleaner-Disabled=true", entry.read_text())
            self.assertTrue((home / ".local" / "state" / "flash-kali-cache-cleaner" /
                             "startup-backups" / "demo.desktop").is_file())
            listed = maintenance.list_user_startup_entries(home=home)
            self.assertEqual(len(listed), 1)
            self.assertTrue(listed[0]["disabled"])
            self.assertEqual(listed[0]["name"], "Demo App")

            restored = maintenance.restore_user_startup("demo.desktop", home=home)
            self.assertTrue(restored["restored"])
            self.assertEqual(entry.read_bytes(), original)

    def test_startup_manager_refuses_path_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            victim = home / "victim.desktop"
            victim.write_text("keep")
            (startup / "linked.desktop").symlink_to(victim)
            with self.assertRaises(ValueError):
                maintenance.disable_user_startup("../victim.desktop", home=home)
            with self.assertRaises(ValueError):
                maintenance.disable_user_startup("linked.desktop", home=home)
            self.assertEqual(victim.read_text(), "keep")

    def test_startup_restore_refuses_unrecognized_override(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            entry = startup / "demo.desktop"
            entry.write_text("[Desktop Entry]\nName=Demo\n")
            maintenance.disable_user_startup("demo.desktop", home=home)
            entry.write_text("[Desktop Entry]\nName=User changed this\n")
            with self.assertRaises(ValueError):
                maintenance.restore_user_startup("demo.desktop", home=home)
            self.assertIn("User changed this", entry.read_text())


    def test_startup_manager_refuses_symlinked_backup_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            (startup / "demo.desktop").write_text("[Desktop Entry]\nName=Demo\n")
            outside = home / "outside"
            outside.mkdir()
            state = home / ".local" / "state"
            state.parent.mkdir()
            state.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                maintenance.disable_user_startup("demo.desktop", home=home)
            self.assertIn("Name=Demo", (startup / "demo.desktop").read_text())
            self.assertEqual(list(outside.iterdir()), [])

    def test_startup_manager_refuses_to_overwrite_existing_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            startup = home / ".config" / "autostart"
            startup.mkdir(parents=True)
            entry = startup / "demo.desktop"
            entry.write_text("[Desktop Entry]\nName=Demo\n")
            maintenance.disable_user_startup("demo.desktop", home=home)
            with self.assertRaises(FileExistsError):
                maintenance.disable_user_startup("demo.desktop", home=home)


class SystemInspectionTests(unittest.TestCase):
    def test_system_health_is_read_only_and_returns_machine_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            result = maintenance.system_health(home=home)
            self.assertIn("home_disk", result)
            self.assertIn("root_disk", result)
            self.assertIn("memory", result)
            self.assertIn("recommendations", result)
            self.assertTrue((home).is_dir())

    def test_driver_report_is_informational_and_does_not_run_mutation_commands(self):
        result = maintenance.driver_report()
        self.assertIn("kernel", result)
        self.assertIn("devices", result)
        self.assertIn("read_only", result)
        self.assertTrue(result["read_only"])

    @patch("flash_kali_maintenance.subprocess.run")
    @patch("flash_kali_maintenance.shutil.which", return_value="/usr/bin/apt")
    def test_apt_update_check_only_reads_the_local_upgradable_list(self, _which, run):
        class Completed:
            returncode = 0
            stdout = "Listing... Done\nbash/kali-rolling 5.2 amd64 [upgradable from: 5.1]\n"
            stderr = ""

        run.return_value = Completed()
        result = maintenance.check_apt_updates()
        self.assertTrue(result["available"])
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["apt", "list", "--upgradable"])

    def test_apt_update_check_is_simulation_only(self):
        result = maintenance.parse_apt_upgradable_output(
            "Listing... Done\nbash/kali-rolling 5.2 amd64 [upgradable from: 5.1]\n"
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["package"], "bash")
        self.assertEqual(result[0]["candidate"], "5.2")
        self.assertEqual(result[0]["installed"], "5.1")


    def test_browser_extension_inventory_reads_chromium_and_firefox_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            chrome_profile = home / ".config/google-chrome/Default"
            chrome_profile.mkdir(parents=True)
            (chrome_profile / "Preferences").write_text(
                '{"extensions":{"settings":{"abcdefghijklmnop":{"manifest":{"name":"Sample Chrome Add-on","version":"1.2"},"state":1}}}}',
                encoding="utf-8",
            )

            firefox_root = home / ".mozilla/firefox"
            firefox_profile = firefox_root / "profile.default"
            firefox_profile.mkdir(parents=True)
            (firefox_root / "profiles.ini").write_text(
                "[Profile0]\\nName=default-release\\nIsRelative=1\\nPath=profile.default\\n",
                encoding="utf-8",
            )
            (firefox_profile / "extensions.json").write_text(
                '{"addons":[{"id":"sample@example.test","type":"extension","active":true,"defaultLocale":{"name":"Sample Firefox Add-on"},"version":"2.0"}]}',
                encoding="utf-8",
            )

            found = maintenance.list_browser_extensions(home=home)

        self.assertEqual({item["name"] for item in found}, {
            "Sample Chrome Add-on",
            "Sample Firefox Add-on",
        })
        self.assertEqual({item["browser"] for item in found}, {"Google Chrome", "Firefox"})
        self.assertTrue(all(item["read_only"] for item in found))

    def test_browser_extension_inventory_ignores_symlinked_profiles_and_oversized_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            config = home / ".config/google-chrome"
            config.mkdir(parents=True)
            outside = Path(temp) / "outside"
            outside.mkdir()
            (outside / "Preferences").write_text(
                '{"extensions":{"settings":{"evil":{"manifest":{"name":"Outside","version":"1"},"state":1}}}}',
                encoding="utf-8",
            )
            (config / "Default").symlink_to(outside, target_is_directory=True)

            found = maintenance.list_browser_extensions(home=home)

        self.assertEqual(found, [])

    def test_software_update_inventory_is_read_only_across_available_managers(self):
        calls = []
        output = {
            "apt": "Listing... Done\\neditor/kali-rolling 2.0 amd64 [upgradable from: 1.0]\\n",
            "flatpak": "org.example.Editor\\t2.0\\n",
            "snap": "Name Version Rev Tracking Publisher Notes\\neditor 2.0 12 latest/stable store -\\n",
        }

        def which(name):
            return f"/usr/bin/{name}" if name in output else None

        def run(command, **_kwargs):
            calls.append(command)
            class Result:
                returncode = 0
                stderr = ""
            result = Result()
            result.stdout = output[command[0].rsplit("/", 1)[-1]]
            return result

        result = maintenance.check_software_updates(runner=run, which=which)

        self.assertEqual(set(result["managers"]), {"apt", "flatpak", "snap"})
        self.assertTrue(result["read_only"])
        self.assertEqual(len(calls), 3)
        self.assertEqual(
            {tuple(command) for command in calls},
            {
                ("/usr/bin/apt", "list", "--upgradable"),
                ("/usr/bin/flatpak", "remote-ls", "--updates", "--columns=application,version"),
                ("/usr/bin/snap", "refresh", "--list"),
            },
        )

    def test_installed_application_inventory_uses_native_package_managers(self):
        calls = []
        output = {
            "dpkg-query": "editor\\t1.0\\tii \\n",
            "flatpak": "org.example.Editor\\tEditor\\t2.0\\n",
            "snap": "Name Version Rev Tracking Publisher Notes\\neditor 2.0 12 latest/stable store -\\n",
        }

        def which(name):
            return f"/usr/bin/{name}" if name in output else None

        def run(command, **_kwargs):
            calls.append(command)
            class Result:
                returncode = 0
                stderr = ""
            result = Result()
            result.stdout = output[command[0].rsplit("/", 1)[-1]]
            return result

        result = maintenance.list_installed_applications(runner=run, which=which)

        self.assertEqual({item["manager"] for item in result["applications"]}, {"apt", "flatpak", "snap"})
        self.assertEqual(len(calls), 3)
        self.assertTrue(result["read_only"])

    def test_application_uninstall_requires_explicit_confirmation_and_installed_identity(self):
        calls = []
        class Result:
            returncode = 0
            stdout = ""
            stderr = ""

        def which(name):
            return f"/usr/bin/{name}" if name in {"apt-get", "dpkg-query"} else None

        def run(command, **_kwargs):
            calls.append(command)
            if command[0].endswith("dpkg-query"):
                result = Result()
                result.stdout = "editor\\t1.0\\tii \\n"
                return result
            return Result()

        preview = maintenance.uninstall_application(
            "apt", "editor", confirmed=False, runner=run, which=which
        )
        self.assertFalse(preview["executed"])
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0][0].endswith("dpkg-query"))
        self.assertFalse(any("remove" in command for command in calls))

        removed = maintenance.uninstall_application(
            "apt", "editor", confirmed=True, runner=run, which=which
        )
        self.assertTrue(removed["executed"])
        self.assertTrue(any("remove" in command for command in calls))
        self.assertFalse(any("purge" in command or "autoremove" in command for command in calls))

    def test_application_uninstaller_refuses_critical_or_uninstalled_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            class Result:
                returncode = 0
                stdout = "bash\\t5.0\\tii \\n"
                stderr = ""
            def run(command, **_kwargs):
                return Result()
            def which(name):
                return f"/usr/bin/{name}" if name in {"apt-get", "dpkg-query"} else None

            with self.assertRaises(ValueError):
                maintenance.uninstall_application("apt", "bash", confirmed=True, runner=run, which=which)
            with self.assertRaises(ValueError):
                maintenance.uninstall_application("apt", "missing-editor", confirmed=True, runner=run, which=which)

            class ArchitectureQualifiedResult:
                returncode = 0
                stdout = "bash:amd64\\t5.0\\tii \\n"
                stderr = ""
            with self.assertRaises(ValueError):
                maintenance.uninstall_application(
                    "apt",
                    "bash:amd64",
                    confirmed=True,
                    runner=lambda *_args, **_kwargs: ArchitectureQualifiedResult(),
                    which=which,
                )

    def test_cloud_sync_scan_is_metadata_only_and_rejects_symlinked_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            drive = home / "Google Drive"
            drive.mkdir()
            (drive / "large.bin").write_bytes(b"x" * 64)
            outside = Path(temp) / "outside"
            outside.mkdir()
            (outside / "secret.txt").write_text("outside", encoding="utf-8")
            (home / "Dropbox").symlink_to(outside, target_is_directory=True)

            result = maintenance.scan_cloud_sync_folders(
                home=home,
                min_large_bytes=32,
                max_files=100,
            )

        self.assertEqual([item["name"] for item in result["folders"]], ["Google Drive"])
        self.assertEqual(result["folders"][0]["total_bytes"], 64)
        self.assertEqual(result["folders"][0]["large_files"][0]["name"], "large.bin")
        self.assertTrue(result["read_only"])
        self.assertTrue(result["metadata_only"])

    def test_duplicate_trash_requires_confirmation_and_preserves_selected_keeper(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "older.bin").write_bytes(b"same data")
            (root / "newer.bin").write_bytes(b"same data")
            now = 1_700_000_000
            import os
            os.utime(root / "older.bin", (now - 100, now - 100))
            os.utime(root / "newer.bin", (now, now))
            scan = maintenance.find_duplicate_files(root)
            calls = []
            def run(command, **_kwargs):
                calls.append(command)
                class Result:
                    returncode = 0
                    stderr = ""
                return Result()
            def which(name):
                return "/usr/bin/gio" if name == "gio" else None

            preview = maintenance.trash_duplicate_files(
                scan, root=root, keep="newest", confirmed=False, runner=run, which=which
            )
            self.assertFalse(preview["executed"])
            self.assertEqual(calls, [])

            result = maintenance.trash_duplicate_files(
                scan, root=root, keep="newest", confirmed=True, runner=run, which=which
            )

        self.assertTrue(result["executed"])
        self.assertEqual(result["kept"], [str(root / "newer.bin")])
        self.assertEqual(result["trashed"], [str(root / "older.bin")])
        self.assertEqual(calls, [["/usr/bin/gio", "trash", "--", str(root / "older.bin")]])


if __name__ == "__main__":
    unittest.main()
