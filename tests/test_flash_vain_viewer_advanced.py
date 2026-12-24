#!/usr/bin/env python3
"""Tests for expanded FLASH VAIN Viewer hardware telemetry."""
import tempfile
import unittest
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import flash_vain_viewer_advanced as advanced
import flash_vain_viewer as viewer


class AdvancedHardwareTests(unittest.TestCase):
    def write(self, root: Path, relative: str, value: str) -> Path:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def test_hwmon_tree_normalizes_units_and_keeps_channel_hierarchy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write(root, "hwmon0/name", "coretemp\n")
            self.write(root, "hwmon0/temp1_label", "Package id 0\n")
            self.write(root, "hwmon0/temp1_input", "42500\n")
            self.write(root, "hwmon0/temp1_max", "100000\n")
            self.write(root, "hwmon0/fan1_input", "1450\n")
            self.write(root, "hwmon0/power1_average", "65000000\n")
            self.write(root, "hwmon0/serial", "must not be read")
            result = advanced.collect_hwmon_tree(root)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["chip"], "coretemp")
        channels = {item["type"] + str(item["index"]): item for item in result[0]["channels"]}
        self.assertEqual(channels["temp1"]["formatted"]["input"], "42.500 °C")
        self.assertEqual(channels["temp1"]["formatted"]["max"], "100.000 °C")
        self.assertEqual(channels["fan1"]["formatted"]["input"], "1450.00 RPM")
        self.assertEqual(channels["power1"]["formatted"]["average"], "65.00 W")
        self.assertNotIn("must not be read", str(result))

    def test_gpu_identity_includes_vbios_and_pcie_without_reading_serial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = root / "card0" / "device"
            self.write(device, "vendor", "0x10de\n")
            self.write(device, "device", "0x2684\n")
            self.write(device, "subsystem_vendor", "0x10de\n")
            self.write(device, "current_link_speed", "16.0 GT/s PCIe\n")
            self.write(device, "current_link_width", "x8\n")
            self.write(device, "max_link_speed", "32.0 GT/s PCIe\n")
            self.write(device, "max_link_width", "x16\n")
            self.write(device, "vbios_version", "95.02.29.00.A1\n")
            self.write(device, "serial", "PRIVATE-SERIAL")
            result = advanced.collect_drm_gpu_devices(root)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["vendor"], "NVIDIA")
        self.assertEqual(result[0]["device_id"], "0x2684")
        self.assertEqual(result[0]["driver"], "unbound / not exposed")
        self.assertEqual(result[0]["attributes"]["vbios_version"], "95.02.29.00.A1")
        self.assertEqual(result[0]["attributes"]["current_link_width"], "x8")
        self.assertNotIn("PRIVATE-SERIAL", str(result))

    def test_redactor_removes_unique_identifiers_but_keeps_model_information(self):
        output = advanced.redact_identifiers(
            "Model: Example GPU\nSerial Number: S3CR3T\nUUID: 1234-5678\n"
            "WWN Device Id: 5000-abc\n"
        )
        self.assertIn("Model: Example GPU", output)
        self.assertNotIn("S3CR3T", output)
        self.assertNotIn("1234-5678", output)
        self.assertNotIn("5000-abc", output)

    def test_smart_health_requires_privilege_and_limits_devices_to_validated_paths(self):
        calls = []
        def which(name):
            return "/usr/sbin/smartctl" if name == "smartctl" else None
        def runner(argv, timeout=8):
            calls.append(argv)
            if "--scan-open" in argv:
                return "/dev/nvme0n1 -d nvme\n/dev/sda -d sat\n/dev/../shadow\n", ""
            return "Device Model: Example SSD\nSerial Number: PRIVATE\nSMART overall-health: PASSED\n", ""
        denied = advanced.collect_storage_health(privileged=False, which=which, runner=runner)
        self.assertFalse(denied["available"])
        self.assertEqual(calls, [])
        allowed = advanced.collect_storage_health(privileged=True, which=which, runner=runner)
        self.assertEqual([item["device"] for item in allowed["devices"]], ["/dev/nvme0n1", "/dev/sda"])
        self.assertNotIn("PRIVATE", str(allowed))
        self.assertTrue(all(call[0] == "/usr/sbin/smartctl" for call in calls))
        self.assertFalse(any(".." in part for call in calls for part in call))

    def test_pci_probe_uses_non_write_verbose_flags(self):
        calls = []
        def which(name):
            return "/usr/bin/lspci" if name == "lspci" else None
        def runner(argv, timeout=8):
            calls.append(argv)
            return "0000:01:00.0 VGA controller [0300]: Example GPU\n", ""
        result = advanced.collect_pci_usb_probes(privileged=True, which=which, runner=runner)
        self.assertIn("Example GPU", result["pci"]["output"])
        self.assertEqual(calls[0], ["/usr/bin/lspci", "-D", "-nnvv"])
        self.assertFalse(any("-xxx" in call for call in calls))

    def test_privileged_scan_discloses_memory_timing_limit_and_access_boundaries(self):
        result = advanced.collect_advanced_inventory(
            privileged=False, which=lambda _name: None,
            roots={"drm": "/nonexistent", "hwmon": "/nonexistent"},
        )
        self.assertTrue(result["read_only"])
        self.assertFalse(result["memory_timing"]["live_available"])
        self.assertIn("platform-specific", result["memory_timing"]["note"])
        self.assertIn("CAP_SYS_RAWIO", advanced.collect_kernel_access()["capabilities"])

    def test_nvidia_query_exposes_vbios_pcie_vram_and_live_metrics(self):
        calls = []
        def which(name):
            return "/usr/bin/nvidia-smi" if name == "nvidia-smi" else None
        def runner(argv, timeout=8):
            calls.append(argv)
            if "--query-gpu=" in argv[1]:
                return (
                    "NVIDIA Example, 555.12, 95.02.29.00.A1, 00000000:01:00.0, "
                    "4, 5, 16, 16, 16384, 2048, 14336, 45, 12, 61, 90, 200, 35, 2100, 9000\n",
                    "",
                )
            return "", "unsupported query"
        result = advanced.collect_nvidia_smi(which=which, runner=runner)
        self.assertTrue(result["available"])
        gpu = result["gpus"][0]
        self.assertEqual(gpu["vbios_version"], "95.02.29.00.A1")
        self.assertEqual(gpu["pcie.link.width.current"], "16")
        self.assertEqual(gpu["memory.total"], "16384")
        self.assertEqual(gpu["temperature.gpu"], "61")
        self.assertFalse(any("serial" in key.lower() or "uuid" in key.lower() for key in gpu))

    def test_hwinfopage_renders_expanded_hardware_sections_and_access_boundary(self):
        snapshot = {
            "advanced": {
                "cpu": {"cpuid": {"available": True, "output": "CPUID 0x00000001"}},
                "hwmon": [{
                    "chip": "coretemp",
                    "channels": [{
                        "type": "temp", "index": 1, "label": "Package id 0",
                        "formatted": {"input": "42.500 °C"},
                    }],
                }],
                "nvidia_smi": {"available": True, "gpus": [{"name": "Example GPU", "vbios_version": "1.2"}]},
                "gpus": [{"card": "card0", "vendor": "NVIDIA", "attributes": {"current_link_width": "x16"}}],
                "pci_usb": {"pci": {"output": "Example PCI device"}, "usb_topology": {"output": "Bus 1"}},
                "storage_health": {"available": True, "devices": [{"device": "/dev/nvme0n1", "report": "SMART overall-health: PASSED"}]},
                "kernel_access": {"is_root": True, "capabilities": {"CAP_SYS_RAWIO": True}},
                "memory_timing": {"status": "Not exposed", "note": "platform-specific"},
            },
        }
        report = viewer.render_report(snapshot, "HWiNFO")
        for expected in ("CPUID 0x00000001", "coretemp", "42.500 °C",
                         "Example GPU", "Example PCI device", "/dev/nvme0n1",
                         "CAP_SYS_RAWIO", "platform-specific"):
            self.assertIn(expected, report)


if __name__ == "__main__":
    unittest.main()
