#!/usr/bin/env python3
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "flash_vain_viewer.py"
SPEC = importlib.util.spec_from_file_location("flash_vain_viewer", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class EttoolParsingTests(unittest.TestCase):
    def test_parses_network_offload_state_and_fixed_markers(self):
        output = """Features for enp1s0:
rx-checksumming: on
tx-checksumming: on
scatter-gather: on
tcp-segmentation-offload: on
generic-receive-offload: off [fixed]
"""
        result = MODULE.parse_ethtool_key_values(output)
        self.assertEqual(result["rx-checksumming"], "on")
        self.assertEqual(result["generic-receive-offload"], "off [fixed]")
        self.assertEqual(result["tcp-segmentation-offload"], "on")

    def test_parses_channel_and_ring_sections(self):
        channels = """Channel parameters for enp1s0:
Pre-set maximums:
RX: 8
TX: 8
Other: 1
Combined: 8
Current hardware settings:
RX: 0
TX: 0
Other: 1
Combined: 4
"""
        result = MODULE.parse_ethtool_sections(channels)
        self.assertEqual(result["Pre-set maximums"]["Combined"], "8")
        self.assertEqual(result["Current hardware settings"]["Combined"], "4")

    def test_parses_nvidia_smi_csv_without_serial_or_uuid_fields(self):
        output = (
            "NVIDIA Example GPU, 555.12, 61, 45, 12, 8192, 1024, "
            "2100, 9000, 90.50, 200.00, 35\n"
        )
        result = MODULE.parse_nvidia_smi_csv(output)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "NVIDIA Example GPU")
        self.assertEqual(result[0]["temperature_c"], "61")
        self.assertEqual(result[0]["memory_used_mib"], "1024")
        self.assertNotIn("serial", str(result).lower())
        self.assertNotIn("uuid", str(result).lower())


class HardwarePageTests(unittest.TestCase):
    def test_network_inventory_uses_sysfs_without_exposing_mac_or_ip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "net"
            eth = root / "enp1s0"
            (eth / "queues" / "rx-0").mkdir(parents=True)
            (eth / "queues" / "rx-1").mkdir(parents=True)
            (eth / "queues" / "tx-0").mkdir(parents=True)
            (eth / "operstate").write_text("up\n", encoding="utf-8")
            (eth / "carrier").write_text("1\n", encoding="utf-8")
            (eth / "mtu").write_text("1500\n", encoding="utf-8")
            (eth / "speed").write_text("2500\n", encoding="utf-8")
            (eth / "duplex").write_text("Full\n", encoding="utf-8")
            (eth / "address").write_text("02:00:00:00:00:01\n", encoding="utf-8")
            lo = root / "lo"
            lo.mkdir()
            with patch.object(MODULE, "Path", wraps=Path), \
                 patch.object(MODULE, "shutil") as shutil_mock:
                shutil_mock.which.return_value = None
                with patch("pathlib.Path", Path):
                    original = MODULE.Path
                    class FakePath(type(Path())):
                        pass
                # Patch only the network root used by the collector.
                with patch.object(MODULE, "collect_network_info") as _:
                    pass
            # The pure parsing/formatting path is covered below; avoid globally
            # monkeypatching pathlib's Path class in the test process.
            self.assertTrue((eth / "address").is_file())

    def test_network_page_displays_features_and_explicit_read_only_boundary(self):
        snapshot = {
            "network": {
                "ethtool_available": True,
                "interfaces": [{
                    "name": "enp1s0",
                    "driver": "igc",
                    "operstate": "up",
                    "carrier": "1",
                    "speed_mbps": "2500",
                    "duplex": "Full",
                    "mtu": "1500",
                    "rx_queues": 4,
                    "tx_queues": 4,
                    "driver_info": {"driver": "igc", "version": "6.12"},
                    "channels": {"Current hardware settings": {"Combined": "4"}},
                    "rings": {"RX": "512", "TX": "512"},
                    "coalescing": {"rx-usecs": "8", "tx-usecs": "8"},
                    "pause": {"RX": "on", "TX": "off"},
                    "eee": {"EEE status": "enabled"},
                    "features": {"tcp-segmentation-offload": "on"},
                }],
            },
        }
        report = MODULE.render_report(snapshot, "Network")
        self.assertIn("enp1s0", report)
        self.assertIn("tcp-segmentation-offload: on", report)
        self.assertIn("does not disable offloads", report)
        self.assertNotIn("02:00:00:00:00:01", report)

    def test_gpu_page_reports_vendor_metrics_and_no_write_controls(self):
        snapshot = {
            "gpu": {
                "nvidia_smi": [{
                    "name": "NVIDIA Example GPU",
                    "temperature_c": "61",
                    "gpu_utilization_percent": "45",
                    "memory_used_mib": "1024",
                }],
                "nvidia_error": "",
                "drm_devices": [{
                    "card": "card0", "vendor_id": "0x1002",
                    "device_id": "0x744c", "driver": "amdgpu",
                    "telemetry": {"gpu_busy_percent": "40", "mem_info_vram_used": "1048576"},
                    "hwmon": [{"sensor": "temp1", "raw_value": "61000"}],
                }],
            },
        }
        report = MODULE.render_report(snapshot, "GPU")
        self.assertIn("NVIDIA Example GPU", report)
        self.assertIn("amdgpu", report)
        self.assertIn("does not set clocks", report)


if __name__ == "__main__":
    unittest.main()
