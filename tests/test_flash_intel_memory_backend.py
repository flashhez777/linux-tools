#!/usr/bin/env python3
"""Tests for GPU memory-region telemetry and iGPU dedicated-memory semantics."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "flash_intel_memory_backend.py"
spec = importlib.util.spec_from_file_location("flash_intel_memory_backend", MODULE)
memory = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(memory)


class GpuMemoryBackendTests(unittest.TestCase):
    def test_module_exists_and_compiles(self):
        self.assertTrue(MODULE.is_file())
        self.assertIsNotNone(memory)

    def test_iomem_parser_reports_only_explicit_graphics_stolen_ranges(self):
        records = memory.parse_iomem_stolen_ranges("""
00000000-000fffff : Graphics Stolen Memory
00100000-001fffff : System RAM
00200000-003fffff : Graphics Stolen Memory (i915)
""")
        self.assertEqual([item["size_bytes"] for item in records], [1048576, 2097152])
        self.assertEqual(records[0]["label"], "Graphics Stolen Memory")

    def test_gpu_memory_inventory_reads_kernel_reported_vram_and_gtt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root / "card0" / "device"
            device.mkdir(parents=True)
            (device / "vendor").write_text("0x8086", encoding="ascii")
            (device / "device").write_text("0x9a49", encoding="ascii")
            (device / "mem_info_vram_total").write_text("0", encoding="ascii")
            (device / "mem_info_vram_used").write_text("0", encoding="ascii")
            (device / "mem_info_gtt_total").write_text(str(8 * 1024**3), encoding="ascii")
            (device / "mem_info_gtt_used").write_text(str(512 * 1024**2), encoding="ascii")
            report = memory.collect_gpu_memory(root, Path(tmp) / "iomem")
        self.assertEqual(len(report["devices"]), 1)
        item = report["devices"][0]
        self.assertEqual(item["vendor"], "0x8086")
        self.assertEqual(item["memory"]["gtt_total_bytes"], 8 * 1024**3)
        self.assertEqual(item["memory"]["gtt_used_bytes"], 512 * 1024**2)

    def test_i915_stolen_memory_is_separate_from_gtt_and_dedicated_segment_size(self):
        report = memory.describe_dedicated_segment_size("i915", 64 * 1024**2)
        self.assertFalse(report["writable"] )
        self.assertIsNone(report["configured_mib"])
        self.assertIn("Windows", report["explanation"])
        self.assertIn("does not allocate", report["explanation"])
        self.assertEqual(report["firmware_stolen_bytes"], 64 * 1024**2)

    def test_gtt_is_not_mislabeled_as_physical_dedicated_vram(self):
        report = memory.describe_dedicated_segment_size("i915", None)
        self.assertNotEqual(report["label"], "Dedicated VRAM")
        self.assertFalse(report["writable"])

    def test_memory_formatting_handles_missing_and_large_values(self):
        self.assertEqual(memory.format_bytes(None), "Not exposed")
        self.assertEqual(memory.format_bytes(1024**3), "1.00 GiB")
        with self.assertRaises(ValueError):
            memory.format_bytes(-1)

if __name__ == "__main__":
    unittest.main()