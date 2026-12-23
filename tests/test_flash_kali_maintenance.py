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


if __name__ == "__main__":
    unittest.main()
