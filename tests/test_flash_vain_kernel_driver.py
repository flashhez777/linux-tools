#!/usr/bin/env python3
"""Safety and packaging contract tests for the FLASH VAIN read-only kernel module."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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

    def test_driver_has_dkms_build_metadata_and_autoinstall(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        dkms = DKMS.read_text(encoding="utf-8")
        self.assertIn("obj-m += flash_vain_ro.o", makefile)
        self.assertIn('PACKAGE_NAME="flash-vain-ro"', dkms)
        self.assertIn('AUTOINSTALL="yes"', dkms)
        self.assertIn('BUILT_MODULE_NAME[0]="flash_vain_ro"', dkms)

    def test_installer_builds_and_only_autoloads_after_successful_module_load(self):
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("dkms add -m flash-vain-ro", source)
        self.assertIn("dkms build -m flash-vain-ro", source)
        self.assertIn("dkms install -m flash-vain-ro", source)
        self.assertIn("modprobe flash_vain_ro", source)
        self.assertIn("/etc/modules-load.d/flash-vain-ro.conf", source)
        self.assertIn("if [[ -c /dev/flash-vain-ro ]]", source)
        self.assertNotIn("TESTSIGNING", source)
        self.assertNotIn("module.sig_enforce=0", source)

    def test_root_helper_reads_fixed_driver_device_without_taking_register_arguments(self):
        source = HELPER.read_text(encoding="utf-8")
        self.assertIn("def read_flash_vain_ro_driver", source)
        self.assertIn('Path("/dev/flash-vain-ro")', source)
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
