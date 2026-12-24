#!/usr/bin/env python3
"""Contract tests for the unified FLASH maintenance tools CLI."""

import io
import unittest
from unittest.mock import patch

import flash_kali_cache_cleaner_tools as tools


class CacheCleanerToolsCliTests(unittest.TestCase):
    def test_parser_exposes_all_linux_native_maintenance_areas(self):
        parser = tools.build_parser()
        for command in (
            "health", "clean", "disk-analyze", "large-files", "duplicates",
            "startup", "updates", "apps", "drivers", "browser-extensions",
            "cloud-scan", "performance", "clean-ai",
        ):
            with self.subTest(command=command):
                parsed = parser.parse_args([command] + (
                    ["list"] if command == "startup" else
                    ["list"] if command == "apps" else
                    []
                ))
                self.assertEqual(parsed.command, command)

    def test_health_command_is_read_only_and_returns_machine_summary(self):
        output = io.StringIO()
        with patch.object(tools.maintenance, "system_health", return_value={"read_only": True, "recommendations": []}):
            result = tools.main(["health", "--json"], stdout=output)
        self.assertEqual(result, 0)
        self.assertIn('"read_only": true', output.getvalue())

    def test_drivers_command_never_calls_an_installer(self):
        output = io.StringIO()
        with patch.object(tools.maintenance, "driver_report", return_value={"read_only": True, "kernel": "test"}):
            result = tools.main(["drivers", "--json"], stdout=output)
        self.assertEqual(result, 0)
        self.assertIn('"read_only": true', output.getvalue())

    def test_updates_command_is_check_only_without_apply_flag(self):
        output = io.StringIO()
        with patch.object(tools.maintenance, "check_software_updates", return_value={"read_only": True, "managers": {}}) as check:
            result = tools.main(["updates", "--json"], stdout=output)
        self.assertEqual(result, 0)
        check.assert_called_once()

    def test_apps_uninstall_is_preview_only_without_explicit_yes(self):
        output = io.StringIO()
        with patch.object(tools.maintenance, "uninstall_application", return_value={"executed": False, "command": ["apt-get", "remove"]}) as uninstall:
            result = tools.main(["apps", "uninstall", "apt", "editor"], stdout=output)
        self.assertEqual(result, 0)
        self.assertFalse(uninstall.call_args.kwargs["confirmed"])

    def test_clean_ai_is_dry_run_by_default(self):
        output = io.StringIO()
        with patch.object(tools.core, "scan_targets", return_value=[{"id": "ai-apps", "status": "found", "size": 20}]):
            result = tools.main(["clean-ai", "--json"], stdout=output)
        self.assertEqual(result, 0)
        self.assertIn('"dry_run": true', output.getvalue())


    def test_clean_command_previews_selected_cache_profile_without_deleting(self):
        output = io.StringIO()
        target_ids = patch.object(tools.core, "target_ids_for_profile", return_value=["thumbnails", "mesa"])
        scan_targets = patch.object(tools.core, "scan_targets", return_value=[
            {"id": "thumbnails", "status": "found", "size": 20},
            {"id": "mesa", "status": "found", "size": 30},
        ])
        clean_target = patch.object(tools.core, "clean_target")
        with target_ids, scan_targets as scan, clean_target as clean:
            result = tools.main(["clean", "--profile", "Recommended", "--json"], stdout=output)
        self.assertEqual(result, 0)
        scan.assert_called_once()
        clean.assert_not_called()
        self.assertIn('"dry_run": true', output.getvalue())

    def test_clean_command_requires_yes_before_applying_a_cache_profile(self):
        output = io.StringIO()
        target_ids = patch.object(tools.core, "target_ids_for_profile", return_value=["thumbnails", "mesa"])
        scan_targets = patch.object(tools.core, "scan_targets", return_value=[])
        clean_target = patch.object(
            tools.core,
            "clean_target",
            side_effect=lambda target_id, **_kwargs: {
                "id": target_id, "status": "cleaned", "removed": 2, "errors": [],
            },
        )
        with target_ids, scan_targets, clean_target as clean:
            result = tools.main(["clean", "--profile", "Recommended", "--yes", "--json"], stdout=output)
        self.assertEqual(result, 0)
        self.assertEqual(clean.call_count, 2)
        self.assertIn('"dry_run": false', output.getvalue())

if __name__ == "__main__":
    unittest.main()
