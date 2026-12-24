#!/usr/bin/env python3
"""Behavior tests for the unified Python cache-cleaner CLI."""

from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import flash_kali_cache_cleaner_core as core
import flash_kali_cache_cleaner_cli as cli


class UnifiedCleanerCLITests(unittest.TestCase):
    def test_parser_exposes_shared_profile_and_safe_cli_modes(self):
        args = cli.build_parser().parse_args([
            "--profile", "Developer caches",
            "--target", "go-build",
            "--dry-run",
            "--user-only",
            "--json",
            "--quick",
        ])
        self.assertEqual(args.profile, "Developer caches")
        self.assertEqual(args.targets, ["go-build"])
        self.assertTrue(args.dry_run)
        self.assertTrue(args.user_only)
        self.assertTrue(args.json)
        self.assertTrue(args.quick)


    def test_quick_mode_uses_shallow_detection_and_skips_recursive_scan(self):
        output = StringIO()
        detected = [{
            "id": "thumbnails",
            "size": 0,
            "size_measured": False,
            "found_paths": (".cache/thumbnails",),
            "skipped_paths": (),
        }]
        cleaned = []

        with patch.object(cli.core, "detect_targets", return_value=detected) as detector:
            with patch.object(cli.core, "scan_targets", side_effect=AssertionError("recursive scan must not run")):
                with patch.object(cli.core, "clean_target", side_effect=lambda target_id, **kwargs: (
                    cleaned.append(target_id) or {
                        "status": "cleaned", "message": "Cache contents removed.", "errors": []
                    }
                )):
                    result = cli.main(
                        ["--quick", "--yes", "--user-only", "--target", "thumbnails"],
                        stdout=output,
                        stderr=StringIO(),
                    )

        self.assertEqual(result, 0)
        detector.assert_called_once()
        self.assertEqual(cleaned, ["thumbnails"])
        self.assertIn("not measured", output.getvalue().casefold())

    def test_quick_detection_is_default_and_recursive_analysis_is_opt_in(self):
        default_args = cli.build_parser().parse_args(["--user-only"])
        analyze_args = cli.build_parser().parse_args(["--analyze", "--user-only"])
        self.assertTrue(default_args.quick)
        self.assertFalse(analyze_args.quick)

    def test_recommended_profile_includes_legacy_cli_targets(self):
        targets = {item["id"]: item for item in core.CACHE_TARGETS}
        expected = {
            "thumbnails", "fontconfig", "mesa", "pip", "uv", "npm", "yarn", "go-build",
        }
        recommended = {item["id"] for item in core.CACHE_TARGETS if item["default"]}
        self.assertTrue(expected.issubset(recommended))
        self.assertIn(".cache/npm", targets["npm"]["paths"])

    def test_target_selection_uses_only_fixed_allowlist(self):
        selected = cli.resolve_target_ids("All user caches", ["go-build", "thumbnails"])
        self.assertEqual(selected, ["thumbnails", "go-build"])
        with self.assertRaises(ValueError):
            cli.resolve_target_ids("Recommended", ["../../etc"])

    def test_dry_run_scans_selected_categories_and_never_cleans(self):
        output = StringIO()
        observed = {}

        def scanner(**kwargs):
            observed.update(kwargs)
            return [{
                "id": "thumbnails",
                "size": 7,
                "found_paths": (".cache/thumbnails",),
                "skipped_paths": (),
            }]

        with patch.object(cli.core, "scan_targets", side_effect=scanner):
            with patch.object(cli.core, "clean_target") as cleaner:
                result = cli.main(
                    ["--dry-run", "--analyze", "--user-only", "--target", "thumbnails"],
                    stdout=output,
                    stderr=StringIO(),
                )

        self.assertEqual(result, 0)
        self.assertEqual(observed["target_ids"], ["thumbnails"])
        cleaner.assert_not_called()
        self.assertIn("Dry run", output.getvalue())

    def test_user_only_cleanup_uses_shared_core_without_apt(self):
        output = StringIO()
        cleaned = []

        def scanner(**kwargs):
            return [{
                "id": "thumbnails", "size": 7,
                "found_paths": (".cache/thumbnails",), "skipped_paths": (),
            }]

        def cleaner(target_id, **kwargs):
            cleaned.append(target_id)
            return {"status": "cleaned", "message": "Cache contents removed.", "errors": []}

        with patch.object(cli.core, "scan_targets", side_effect=scanner):
            with patch.object(cli.core, "clean_target", side_effect=cleaner):
                with patch.object(cli, "clean_apt_archives") as apt_cleaner:
                    result = cli.main(
                        ["--yes", "--analyze", "--user-only", "--target", "thumbnails"],
                        stdout=output,
                        stderr=StringIO(),
                    )

        self.assertEqual(result, 0)
        self.assertEqual(cleaned, ["thumbnails"])
        apt_cleaner.assert_not_called()

    def test_json_report_is_privacy_limited_and_contains_shared_scan_results(self):
        output = StringIO()
        with tempfile.TemporaryDirectory() as temp:
            report_path = Path(temp) / "report.json"

            def scanner(**kwargs):
                return [{
                    "id": "thumbnails", "size": 7,
                    "found_paths": (".cache/thumbnails",), "skipped_paths": (),
                }]

            with patch.object(cli.core, "scan_targets", side_effect=scanner):
                result = cli.main(
                    ["--dry-run", "--analyze", "--user-only", "--target", "thumbnails", "--report", str(report_path)],
                    stdout=output,
                    stderr=StringIO(),
                )

            self.assertEqual(result, 0)
            report = report_path.read_text(encoding="utf-8")
            self.assertIn('"size_bytes": 7', report)
            self.assertNotIn(str(Path.home()), report)

    def test_apt_archive_size_counts_only_regular_deb_archives(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "pkg.deb").write_bytes(b"12345")
            (root / "pkg.udeb").write_bytes(b"12")
            (root / "notes.txt").write_bytes(b"ignored")
            outside_dir = root / "outside"
            outside_dir.mkdir()
            external = outside_dir / "linked-target.deb"
            external.write_bytes(b"external")
            (root / "linked.deb").symlink_to(external)
            size = cli.apt_archive_size(root)
            self.assertEqual(size, 7)

    @patch("flash_kali_cache_cleaner_core.shutil.which")
    @patch("flash_kali_cache_cleaner_core.subprocess.run")
    def test_apt_cleanup_skips_when_package_manager_is_active(self, run, which):
        which.side_effect = lambda name: "/usr/bin/" + name if name in {"pgrep", "apt-get", "sudo"} else None
        class Active:
            returncode = 0
        run.return_value = Active()
        ok, message = cli.clean_apt_archives()
        self.assertFalse(ok)
        self.assertIn("package management is active", message)
        run.assert_called_once()

    def test_report_writer_does_not_follow_predictable_temp_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "report.json"
            outside = root / "outside.txt"
            outside.write_text("must remain unchanged", encoding="utf-8")
            legacy_temp = root / "report.json.flash-tmp"
            legacy_temp.symlink_to(outside)

            cli._write_report(str(destination), {"safe": True})

            self.assertEqual(outside.read_text(encoding="utf-8"), "must remain unchanged")
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8")), {"safe": True})
            self.assertTrue(legacy_temp.is_symlink())
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)

    @patch("flash_kali_cache_cleaner_core.shutil.which")
    @patch("flash_kali_cache_cleaner_core.subprocess.run")
    def test_pkexec_and_sudo_modes_share_the_same_two_allowed_apt_operations(self, run, which):
        which.side_effect = lambda name: "/usr/bin/" + name if name in {"pgrep", "apt-get", "sudo", "pkexec"} else None

        def successful_call(command, **_kwargs):
            class Completed:
                returncode = 1 if command[0] == "/usr/bin/pgrep" else 0
                stdout = ""
                stderr = ""
            return Completed()

        run.side_effect = successful_call
        ok, message = core.clean_apt_archives("pkexec")
        self.assertTrue(ok, message)
        commands = [call.args[0] for call in run.call_args_list]
        operations = [command for command in commands if command[0] == "/usr/bin/pkexec"]
        self.assertEqual(
            operations,
            [
                ["/usr/bin/pkexec", "/usr/bin/apt-get", "clean"],
                ["/usr/bin/pkexec", "/usr/bin/apt-get", "autoclean"],
            ],
        )
        self.assertFalse(any(command[0] == "/usr/bin/sudo" for command in commands))

    @patch("flash_kali_cache_cleaner_cli.os.geteuid", return_value=0)
    def test_cli_refuses_to_run_cleanup_as_root(self, _geteuid):
        error = StringIO()
        result = cli.main(
            ["--dry-run", "--user-only"],
            stdout=StringIO(),
            stderr=error,
        )
        self.assertEqual(result, 2)
        self.assertIn("not as root", error.getvalue())

    def test_empty_selection_refuses_to_trigger_any_cleanup(self):
        output = StringIO()
        result = cli.main(
            ["--yes", "--analyze", "--user-only", "--target", "thumbnails"],
            stdout=output,
            stderr=StringIO(),
            scanner=lambda **kwargs: [],
            cleaner=lambda *args, **kwargs: self.fail("cleaner must not run"),
        )
        self.assertEqual(result, 0)
        self.assertIn("Nothing to clean", output.getvalue())


if __name__ == "__main__":
    unittest.main()
