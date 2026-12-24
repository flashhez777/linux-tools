#!/usr/bin/env python3
"""Contract tests for the FLASH NVIDIA driver integration wrapper."""

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import flash_nvdriver_manager as manager


class NvidiaPciDiscoveryTests(unittest.TestCase):
    def make_device(self, root, bdf, vendor, device, pci_class, driver=None):
        path = Path(root) / bdf
        path.mkdir(parents=True)
        (path / "vendor").write_text(vendor, encoding="ascii")
        (path / "device").write_text(device, encoding="ascii")
        (path / "class").write_text(pci_class, encoding="ascii")
        if driver:
            driver_dir = Path(root).parent / "drivers" / driver
            driver_dir.mkdir(parents=True, exist_ok=True)
            (path / "driver").symlink_to(driver_dir)
        return path

    def test_detects_nvidia_display_and_compute_controllers_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            self.make_device(pci_root, "0000:01:00.0", "0x8086", "0x46a6", "0x030000", "i915")
            self.make_device(pci_root, "0000:02:00.0", "0x1002", "0x164e", "0x030000", "amdgpu")
            self.make_device(pci_root, "0000:03:00.0", "0x10de", "0x2684", "0x030000", "nvidia")
            self.make_device(pci_root, "0000:04:00.0", "0x10de", "0x2235", "0x030200", "nvidia")

            devices = manager.detect_nvidia_devices(pci_root)
            self.assertEqual([item["pci_address"] for item in devices],
                             ["0000:03:00.0", "0000:04:00.0"])
            self.assertEqual({item["device_id"] for item in devices}, {"0x2684", "0x2235"})

    def test_no_nvidia_hardware_returns_an_empty_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            self.make_device(pci_root, "0000:00:02.0", "0x8086", "0x46a6", "0x030000", "i915")
            self.assertEqual(manager.detect_nvidia_devices(pci_root), [])

    def test_incomplete_or_unreadable_pci_entries_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            pci_root = Path(tmp) / "pci"
            pci_root.mkdir()
            broken = pci_root / "0000:05:00.0"
            broken.mkdir()
            (broken / "vendor").write_text("0x10de", encoding="ascii")
            self.assertEqual(manager.detect_nvidia_devices(pci_root), [])


class NvdriverSourceContractTests(unittest.TestCase):
    def test_source_is_only_accepted_when_key_project_files_and_mit_license_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)
            for name in ("Makefile", "Cargo.toml", "LICENSE"):
                (source / name).write_text(
                    "MIT License\nCopyright (c) 2026 QuixiAI / Eric Hartford\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                    encoding="utf-8",
                )
            status = manager.source_status(source)
            self.assertTrue(status["ready"])
            self.assertTrue(status["mit_license"])
            (source / "LICENSE").write_text("missing license", encoding="utf-8")
            self.assertFalse(manager.source_status(source)["ready"])

    def test_source_pin_is_the_reviewed_upstream_commit(self):
        self.assertEqual(
            manager.PINNED_UPSTREAM_COMMIT,
            "8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0",
        )

    def test_source_status_reports_an_uninitialized_submodule(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = manager.source_status(Path(tmp) / "nvdriver")
            self.assertFalse(status["ready"])
            self.assertIn("Makefile", status["missing"])


class SafeStagingTests(unittest.TestCase):
    def test_stage_path_must_not_be_a_live_system_module_destination(self):
        for unsafe in (Path("/"), Path("/lib/modules"), Path("/usr/lib/modules"), Path("/usr/local/lib/modules")):
            with self.subTest(path=str(unsafe)):
                with self.assertRaises(ValueError):
                    manager.validate_stage_directory(unsafe)

    def test_stage_path_is_normalized_and_kept_outside_system_module_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "staged-modules"
            self.assertEqual(manager.validate_stage_directory(target), target.resolve())

    def test_live_install_is_not_an_exposed_manager_operation(self):
        parser = manager.build_argument_parser()
        choices = parser._subparsers._group_actions[0].choices
        self.assertEqual(set(choices), {"status", "init", "check", "build", "stage"})
        self.assertNotIn("install", choices)


if __name__ == "__main__":
    unittest.main()
