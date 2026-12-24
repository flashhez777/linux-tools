#!/usr/bin/env python3
"""Regression tests for CPU-Z / GPU-Z / HWiNFO-style Linux hardware profiles."""

import tempfile
import unittest
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import flash_vain_viewer_profiles as profiles
import flash_vain_viewer as viewer


class FlashVainViewerProfilesTests(unittest.TestCase):
    def write_fixture(self, root, relative, value):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(value), encoding="utf-8")
        return path

    def test_cpu_feature_parser_reports_union_intersection_and_per_cpu_clock(self):
        raw = (
            "processor : 0\nvendor_id : GenuineIntel\nmodel name : Example CPU\n"
            "cpu MHz : 3200.000\nflags : fpu sse4_2 avx\n\n"
            "processor : 1\nvendor_id : GenuineIntel\nmodel name : Example CPU\n"
            "cpu MHz : 4100.000\nflags : fpu sse4_2 avx avx2\n"
        )
        result = profiles.parse_cpu_features(raw)
        self.assertEqual(result["logical_cpu_count"], 2)
        self.assertEqual(result["common_features"], ["avx", "fpu", "sse4_2"])
        self.assertEqual(result["union_features"], ["avx", "avx2", "fpu", "sse4_2"])
        self.assertEqual(result["per_cpu"][1]["cpu"], 1)
        self.assertEqual(result["per_cpu"][1]["current_mhz"], "4100.000")

    def test_pci_inventory_reads_only_allowlisted_sysfs_attributes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = root / "0000:01:00.0"
            self.write_fixture(device, "vendor", "0x10de")
            self.write_fixture(device, "device", "0x2684")
            self.write_fixture(device, "subsystem_vendor", "0x10de")
            self.write_fixture(device, "subsystem_device", "0x1234")
            self.write_fixture(device, "class", "0x030000")
            self.write_fixture(device, "revision", "0xa1")
            self.write_fixture(device, "current_link_speed", "16.0 GT/s PCIe")
            self.write_fixture(device, "current_link_width", "x16")
            self.write_fixture(device, "max_link_speed", "32.0 GT/s PCIe")
            self.write_fixture(device, "max_link_width", "x16")
            self.write_fixture(device, "serial", "never read")
            result = profiles.collect_pci_devices(root)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["bdf"], "0000:01:00.0")
            self.assertEqual(result[0]["current_link_width"], "x16")
            self.assertEqual(result[0]["max_link_speed"], "32.0 GT/s PCIe")
            self.assertNotIn("serial", result[0])

    def test_audio_inventory_parses_alsa_cards_and_pcm_without_device_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_fixture(
                root, "cards",
                " 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n"
                "                      HDA Intel PCH at 0xf7f10000 irq 133\n"
                " 1 [USB            ]: USB-Audio - USB Headset\n"
            )
            self.write_fixture(
                root, "pcm",
                "00-00: ALC255 Analog : playback 1 : capture 1\n"
                "01-00: USB Audio : playback 1\n"
            )
            result = profiles.collect_audio_inventory(root)
            self.assertEqual(len(result["cards"]), 2)
            self.assertEqual(result["cards"][0]["id"], "PCH")
            self.assertEqual(len(result["pcm_devices"]), 2)
            self.assertNotIn("serial", str(result))

    def test_graphics_api_probe_runs_only_allowlisted_read_only_queries(self):
        calls = []
        def available(name):
            return "/usr/bin/" + name
        def runner(argv, timeout=6):
            calls.append(argv)
            if argv[0].endswith("glxinfo"):
                return "OpenGL vendor string: Mesa\nOpenGL renderer string: Example GPU\n", ""
            if argv[0].endswith("vulkaninfo"):
                return "Devices:\nGPU0:\n  deviceName = Example GPU\n", ""
            return "Number of platforms: 1\n", ""
        result = profiles.collect_graphics_api_info(which=available, runner=runner)
        self.assertIn("glxinfo", result)
        self.assertIn("vulkaninfo", result)
        self.assertIn("clinfo", result)
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call[0].startswith("/usr/bin/") for call in calls))
        self.assertTrue(all(call[0].endswith(("glxinfo", "vulkaninfo", "clinfo")) for call in calls))

    def test_optional_tool_inventory_reports_presence_without_executing_tools(self):
        result = profiles.collect_optional_tools(which=lambda name: "/usr/bin/" + name if name in {"hwinfo", "cpuid"} else None)
        tools = {item["name"]: item["available"] for item in result}
        self.assertTrue(tools["hwinfo"])
        self.assertTrue(tools["cpuid"])
        self.assertFalse(tools["smartctl"])

    def test_hardware_profile_aggregator_has_stable_read_only_sections(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = profiles.collect_hardware_profiles(
                roots={"cpuinfo": root / "cpuinfo", "pci": root / "pci",
                       "asound": root / "asound"},
                which=lambda _name: None,
            )
            for key in ("cpu_features", "pci_devices", "audio", "graphics_apis", "optional_tools"):
                self.assertIn(key, result)
            self.assertTrue(result["read_only"])

    def test_hardware_profiles_report_renders_cpu_pci_audio_and_api_sections(self):
        snapshot = {
            "profiles": {
                "cpu_features": {
                    "logical_cpu_count": 2,
                    "common_features": ["fpu", "sse4_2"],
                    "union_features": ["avx", "fpu", "sse4_2"],
                    "heterogeneous_features": {"avx": [1]},
                    "per_cpu": [],
                },
                "pci_devices": [{
                    "bdf": "0000:01:00.0", "class": "0x030000",
                    "vendor": "0x10de", "device": "0x2684",
                    "current_link_speed": "16.0 GT/s PCIe", "current_link_width": "x16",
                    "max_link_speed": "32.0 GT/s PCIe", "max_link_width": "x16",
                    "driver": "nvidia",
                }],
                "audio": {
                    "available": True, "card_count": 1, "pcm_count": 1,
                    "cards": [{"index": "0", "id": "PCH", "driver": "HDA-Intel", "name": "Example Audio"}],
                    "pcm_devices": [{"device": "00-00", "name": "Analog", "capabilities": "playback 1"}],
                },
                "graphics_apis": {
                    "glxinfo": {"available": True, "summary": "OpenGL renderer: Example GPU", "error": ""},
                    "vulkaninfo": {"available": False, "summary": "", "error": "not installed"},
                    "clinfo": {"available": False, "summary": "", "error": "not installed"},
                },
                "optional_tools": [{"name": "hwinfo", "available": True, "path": "/usr/sbin/hwinfo"}],
            }
        }
        report = viewer.render_report(snapshot, "Hardware Profiles")
        self.assertIn("CPU CAPABILITIES / CPUID FEATURE MATRIX", report)
        self.assertIn("PCI DEVICE / SUBVENDOR / NEGOTIATED LINK INVENTORY", report)
        self.assertIn("32.0 GT/s PCIe x16", report)
        self.assertIn("AUDIO / ALSA CONTROLLER INVENTORY", report)
        self.assertIn("OPENGL / VULKAN / OPENCL RUNTIME INVENTORY", report)

    def test_gpu_report_includes_pcie_link_and_graphics_runtime_details(self):
        snapshot = {
            "profiles": {
                "pci_devices": [{
                    "bdf": "0000:01:00.0", "class": "0x030000",
                    "vendor": "0x10de", "device": "0x2684", "driver": "nvidia",
                    "current_link_speed": "8.0 GT/s PCIe", "current_link_width": "x8",
                    "max_link_speed": "16.0 GT/s PCIe", "max_link_width": "x16",
                }],
                "graphics_apis": {
                    "vulkaninfo": {"available": True, "summary": "GPU0: Example Device", "error": ""},
                },
            }
        }
        report = viewer.render_report(snapshot, "GPU")
        self.assertIn("GPU PCI ID / PCI EXPRESS LINK", report)
        self.assertIn("8.0 GT/s PCIe", report)
        self.assertIn("GRAPHICS API / COMPUTE RUNTIMES", report)
        self.assertIn("Example Device", report)

    def test_snapshot_csv_export_flattens_nested_data_and_quotes_values(self):
        import csv
        import io
        output = profiles.serialize_snapshot_csv({
            "gpu": {"name": "Example, GPU", "memory": {"total_mib": 8192}},
            "items": ["one", "two"],
        })
        rows = list(csv.reader(io.StringIO(output)))
        self.assertEqual(rows[0], ["field", "value"])
        self.assertIn(["gpu.name", "Example, GPU"], rows)
        self.assertIn(["gpu.memory.total_mib", "8192"], rows)
        self.assertIn(["items[1]", "two"], rows)

    def test_snapshot_html_export_escapes_values(self):
        output = profiles.serialize_snapshot_html({"gpu": {"name": "<Example GPU>"}})
        self.assertIn("&lt;Example GPU&gt;", output)
        self.assertIn("<table>", output)
        self.assertNotIn("<Example GPU>", output)

    def test_pci_inventory_caps_device_count(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index in range(12):
                self.write_fixture(root, f"0000:00:{index:02x}.0/vendor", "0x8086")
                self.write_fixture(root, f"0000:00:{index:02x}.0/device", "0x1234")
            result = profiles.collect_pci_devices(root, limit=5)
            self.assertEqual(len(result), 5)


if __name__ == "__main__":
    unittest.main()
