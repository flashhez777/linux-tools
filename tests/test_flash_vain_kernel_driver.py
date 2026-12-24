#!/usr/bin/env python3
"""Safety and packaging contract tests for the FLASH VAIN read-only kernel module."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
import flash_vain_hardware_access as access

import flash_vain_viewer as viewer
import flash_vain_viewer_root as root_helper

DRIVER_DIR = ROOT / "drivers" / "flash-vain-ro"
SOURCE = DRIVER_DIR / "flash_vain_ro.c"
MAKEFILE = DRIVER_DIR / "Makefile"
DKMS = DRIVER_DIR / "dkms.conf"
INSTALLER = ROOT / "install-flash-vain-viewer.sh"
HELPER = ROOT / "flash_vain_viewer_root.py"
VIEWER = ROOT / "flash_vain_viewer.py"


class FlashVainReadOnlyDriverContractTests(unittest.TestCase):
    def test_driver_source_is_a_fixed_read_only_msr_telemetry_device(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("CAP_SYS_RAWIO", source)
        self.assertIn("rdmsrq_safe", source)
        self.assertIn("smp_call_function_single", source)
        self.assertIn("for_each_online_cpu", source)
        self.assertIn("MSR_IA32_APERF", source)
        self.assertIn("MSR_IA32_MPERF", source)
        self.assertIn("FLASH_MSR_INTEL_THERM_STATUS", source)
        self.assertIn('name = "flash-vain-ro"', source)
        self.assertNotRegex(source, r"(?m)^\s*\.write\s*=")
        self.assertNotRegex(source, r"(?m)^\s*\.unlocked_ioctl\s*=")

    def test_driver_source_contains_no_arbitrary_port_memory_or_pci_controls(self):
        source = SOURCE.read_text(encoding="utf-8").lower()
        forbidden = (
            "wrmsr", "outb(", "outw(", "outl(", "inb(", "inw(", "inl(",
            "ioremap", "iounmap", "remap_pfn_range", "ioread", "iowrite",
            "pci_write_config", "copy_from_user", "request_mem_region",
        )
        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, source)
        self.assertIn("rdmsrq_safe", source)

    def test_fixed_driver_report_parser_maps_per_cpu_values(self):
        report = (
            "format=flash-vain-ro/1.0.0\n"
            "vendor=GenuineIntel family=6 model=183 stepping=1\n"
            "registers=allowlisted_read_only\n"
            "cpu=0 aperf=0x0000000000001000 mperf=0x0000000000000800 "
            "thermal_status=0x0000000088000000\n"
        )
        parsed = access.parse_driver_snapshot(report)
        self.assertTrue(parsed["available"])
        self.assertEqual(parsed["vendor"], "GenuineIntel")
        self.assertEqual(parsed["family"], "6")
        self.assertEqual(parsed["per_cpu"][0]["cpu"], "0")
        self.assertEqual(parsed["per_cpu"][0]["aperf"], "0x0000000000001000")

    def test_fixed_driver_snapshot_reader_is_bounded_and_reports_missing_device(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            device = Path(temporary) / "flash-vain-ro"
            missing = access.read_driver_snapshot(device)
            self.assertFalse(missing["available"])
            device.write_text(
                "format=flash-vain-ro/1.0.0\n"
                "vendor=AuthenticAMD family=25 model=97 stepping=2\n"
                "cpu=1 aperf=0x10 mperf=0x08 thermal_status=not_applicable\n",
                encoding="ascii",
            )
            result = access.read_driver_snapshot(device)
            self.assertTrue(result["available"])
            self.assertEqual(result["per_cpu"][0]["cpu"], "1")

    def test_compatibility_manifest_disables_generic_raw_access(self):
        manifest = access.capability_manifest()
        self.assertTrue(manifest["msr_read"]["fixed_allowlist_only"])
        self.assertFalse(manifest["msr_write"]["supported"])
        self.assertFalse(manifest["io_ports"]["supported"])
        self.assertFalse(manifest["physical_memory"]["supported"])
        self.assertFalse(manifest["pci_config_write"]["supported"])
        self.assertTrue(manifest["pci_identity"]["supported"])

    def test_privileged_helper_uses_the_same_fixed_driver_report_parser(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            device = Path(temporary) / "flash-vain-ro"
            device.write_text(
                "format=flash-vain-ro/1.0.0\n"
                "vendor=GenuineIntel family=6 model=183 stepping=1\n"
                "cpu=3 aperf=0x44 mperf=0x22 thermal_status=not_applicable\n",
                encoding="ascii",
            )
            result = root_helper.read_flash_vain_ro_driver(device)
        self.assertTrue(result["available"])
        self.assertEqual(result["per_cpu"][0]["cpu"], "3")

    def test_kernel_access_page_displays_per_cpu_driver_report(self):
        report = viewer.render_report({
            "flash_vain_ro_driver": {
                "available": True,
                "format": "flash-vain-ro/1.0.0",
                "vendor": "GenuineIntel",
                "family": "6",
                "model": "183",
                "stepping": "1",
                "per_cpu": [{
                    "cpu": "0", "aperf": "0x100", "mperf": "0x80",
                    "thermal_status": "0x80000000",
                }],
            },
            "hardware": {},
        }, "Kernel Access")
        self.assertIn("FLASH VAIN READ-ONLY KERNEL DRIVER", report)
        self.assertIn("APERF=0x100", report)
        self.assertIn("MPERF=0x80", report)
        driver_source = (ROOT / "drivers/flash-vain-ro/flash_vain_ro.c").read_text()
        self.assertIn("CAP_SYS_RAWIO", driver_source)

    def test_driver_has_dkms_build_metadata_and_autoinstall(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        dkms = DKMS.read_text(encoding="utf-8")
        self.assertIn("obj-m += flash_vain_ro.o", makefile)
        self.assertIn('PACKAGE_NAME="flash-vain-ro"', dkms)
        self.assertIn('AUTOINSTALL="yes"', dkms)
        self.assertIn('BUILT_MODULE_NAME[0]="flash_vain_ro"', dkms)

    def test_installer_builds_and_only_autoloads_after_successful_module_load(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn('REPO_REF="${FLASH_VAIN_VIEWER_REF:-main}"', source)
        self.assertIn('REPO_RAW="https://raw.githubusercontent.com/flashhez777/linux-tools/$REPO_REF"', source)
        self.assertIn("dkms add -m flash-vain-ro", source)
        self.assertIn("dkms build -m flash-vain-ro", source)
        self.assertIn("dkms install -m flash-vain-ro", source)
        self.assertIn('download "flash_vain_safe_controls.py"', source)
        self.assertIn('install -m 0644 "$TMP_DIR/flash_vain_safe_controls.py" "$APP_DIR/flash_vain_safe_controls.py"', source)
        self.assertIn("modprobe flash_vain_ro", source)
        self.assertIn('download "flash_vain_hardware_access.py"', source)
        self.assertIn('install -m 0644 "$TMP_DIR/flash_vain_hardware_access.py" "$APP_DIR/flash_vain_hardware_access.py"', source)
        self.assertIn("printf '%s\\n' flash_vain_ro", source)
        self.assertIn("/etc/modules-load.d/flash-vain-ro.conf", source)
        self.assertIn("[[ -c /dev/flash-vain-ro ]]", source)
        self.assertNotIn("TESTSIGNING", source)
        self.assertNotIn("module.sig_enforce=0", source)

    def test_root_helper_reads_fixed_driver_device_without_taking_register_arguments(self):
        source = HELPER.read_text(encoding="utf-8")
        self.assertIn("def read_flash_vain_ro_driver", source)
        self.assertIn('device_path: str | Path = "/dev/flash-vain-ro"', source)
        self.assertIn("flash_vain_ro_driver", source)
        self.assertNotRegex(source, r"read_flash_vain_ro_driver\([^)]*msr")

    def test_viewer_exposes_driver_telemetry_and_capability_boundaries(self):
        source = VIEWER.read_text(encoding="utf-8")
        self.assertIn("FLASH VAIN READ-ONLY KERNEL DRIVER", source)
        self.assertIn("flash_vain_ro_driver", source)
        self.assertIn("arbitrary MSR selection is not exposed", source)
        self.assertIn("I/O-port access and physical-memory mapping are not provided", source)


if __name__ == "__main__":
    unittest.main()
