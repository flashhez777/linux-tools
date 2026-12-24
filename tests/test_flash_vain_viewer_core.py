#!/usr/bin/env python3
import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "flash_vain_viewer_core.py"
SPEC = importlib.util.spec_from_file_location("flash_vain_viewer_core", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class CpuInfoParsingTests(unittest.TestCase):
    def test_parses_intel_cpuinfo_without_assuming_model_family(self):
        record = MODULE.parse_cpuinfo("""processor : 0
vendor_id : GenuineIntel
cpu family : 18
model : 1
model name : Intel(R) Nova Lake
stepping : 5
microcode : 0x123
""")
        self.assertEqual(record["vendor"], "Intel")
        self.assertEqual(record["family"], "18")
        self.assertEqual(record["model"], "1")
        self.assertEqual(record["model_name"], "Intel(R) Nova Lake")
        self.assertEqual(record["microcode"], "0x123")

    def test_parses_amd_and_arm_style_cpuinfo(self):
        amd = MODULE.parse_cpuinfo("vendor_id : AuthenticAMD\nmodel name : AMD Example\n")
        arm = MODULE.parse_cpuinfo("processor : 0\nHardware : ARM Board\n")
        self.assertEqual(amd["vendor"], "AMD")
        self.assertEqual(arm["model_name"], "ARM Board")


class DmiPrivacyAndDimmTests(unittest.TestCase):
    def test_redacts_serial_uuid_and_asset_identifiers(self):
        result = MODULE.redact_sensitive_dmi("""Serial Number: ABC123
UUID: 12345678
Asset Tag: Internal-Asset
Chassis Serial Number: CHASSIS-SECRET
Manufacturer: Example Corp
""")
        self.assertNotIn("ABC123", result)
        self.assertNotIn("12345678", result)
        self.assertNotIn("Internal-Asset", result)
        self.assertNotIn("CHASSIS-SECRET", result)
        self.assertIn("Manufacturer: Example Corp", result)

    def test_extracts_dimms_without_serial_fields(self):
        dmi = """Handle 0x0010, DMI type 17, 92 bytes
Memory Device
Array Handle: 0x0001
Error Information Handle: Not Provided
Total Width: 64 bits
Data Width: 64 bits
Size: 16384 MB
Form Factor: SODIMM
Locator: DIMM 0
Bank Locator: BANK 0
Type: DDR5
Speed: 6400 MT/s
Manufacturer: Example
Serial Number: PRIVATE123
Asset Tag: INTERNAL
Part Number: EXAMPLE-6400
Configured Memory Speed: 6000 MT/s
Configured Voltage: 1.1 V
"""
        dimms = MODULE.extract_dimm_records(dmi)
        self.assertEqual(len(dimms), 1)
        self.assertEqual(dimms[0]["configured_speed"], "6000 MT/s")
        self.assertEqual(dimms[0]["type"], "DDR5")
        self.assertNotIn("PRIVATE123", str(dimms))
        self.assertNotIn("INTERNAL", str(dimms))

    def test_memory_generation_is_inferred_only_from_explicit_type(self):
        self.assertEqual(MODULE.infer_memory_generation([{"type": "DDR5"}]), "DDR5")
        self.assertEqual(MODULE.infer_memory_generation([{"type": "Not exposed"}]), "Not exposed")

    def test_ignores_empty_memory_slots(self):
        dmi = """Handle 0x0010, DMI type 17, 92 bytes
Memory Device
Size: No Module Installed
"""
        self.assertEqual(MODULE.extract_dimm_records(dmi), [])


class FormattingTests(unittest.TestCase):
    def test_formats_bytes_as_binary_units(self):
        self.assertEqual(MODULE.format_bytes(1024), "1.00 KiB")
        self.assertEqual(MODULE.format_bytes(1024 ** 3), "1.00 GiB")
        self.assertEqual(MODULE.format_bytes(None), "Not exposed")

    def test_rejects_negative_byte_counts(self):
        with self.assertRaises(ValueError):
            MODULE.format_bytes(-1)

    def test_parses_key_value_memory_and_lscpu_data(self):
        self.assertEqual(MODULE.parse_meminfo("MemTotal: 16384 kB\n")["MemTotal"], "16384 kB")
        self.assertEqual(MODULE.parse_key_value_lines("CPU(s): 16\nThread(s) per core: 2\n")["CPU(s)"], "16")


if __name__ == "__main__":
    unittest.main()
