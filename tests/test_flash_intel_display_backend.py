#!/usr/bin/env python3
"""Tests for display connector inventory, EDID, colord and safe property handling."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "flash_intel_display_backend.py"
spec = importlib.util.spec_from_file_location("flash_intel_display_backend", MODULE)
display = importlib.util.module_from_spec(spec) if spec else None
if spec and spec.loader:
    spec.loader.exec_module(display)


def make_edid():
    raw = bytearray(128)
    raw[:8] = bytes.fromhex("00 ff ff ff ff ff ff 00")
    vendor = (5 << 10) | (6 << 5) | 12  # EFL
    raw[8:10] = vendor.to_bytes(2, "big")
    raw[10:12] = (0x1234).to_bytes(2, "little")
    raw[12:16] = (123456).to_bytes(4, "little")
    raw[18:20] = bytes((1, 4))
    raw[20] = 0x80
    raw[21:24] = bytes((34, 19, 120))
    descriptor = bytearray(18)
    descriptor[3] = 0xFC
    descriptor[5:16] = b"FLASH PANEL"
    raw[54:72] = descriptor
    raw[126] = 0
    raw[127] = (-sum(raw[:127])) & 0xFF
    return bytes(raw)


class DisplayBackendTests(unittest.TestCase):
    def test_module_exists_and_compiles(self):
        self.assertTrue(MODULE.is_file())
        self.assertIsNotNone(display)

    def test_edid_parser_decodes_identity_and_checksum(self):
        info = display.parse_edid(make_edid())
        self.assertTrue(info["valid"])
        self.assertEqual(info["manufacturer"], "EFL")
        self.assertEqual(info["product_code"], "1234")
        self.assertEqual(info["name"], "FLASH PANEL")
        self.assertEqual(info["size_cm"], [34, 19])
        self.assertTrue(info["digital"])
        self.assertTrue(info["checksum_valid"])

    def test_edid_parser_rejects_bad_header_and_reports_bad_checksum(self):
        raw = bytearray(make_edid())
        raw[0] = 1
        with self.assertRaises(ValueError):
            display.parse_edid(bytes(raw))
        raw = bytearray(make_edid())
        raw[20] ^= 1
        info = display.parse_edid(bytes(raw))
        self.assertFalse(info["checksum_valid"])

    def test_connector_inventory_reads_status_modes_and_edid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            connector = root / "card0-eDP-1"
            connector.mkdir()
            (connector / "status").write_text("connected\n", encoding="ascii")
            (connector / "enabled").write_text("enabled\n", encoding="ascii")
            (connector / "modes").write_text("1920x1080\n1600x900\n", encoding="ascii")
            (connector / "edid").write_bytes(make_edid())
            disconnected = root / "card0-HDMI-A-1"
            disconnected.mkdir()
            (disconnected / "status").write_text("disconnected\n", encoding="ascii")
            records = display.collect_connector_inventory(root)
        self.assertEqual(len(records), 2)
        panel = next(item for item in records if item["connector"] == "eDP-1")
        self.assertEqual(panel["status"], "connected")
        self.assertEqual(panel["modes"], ["1920x1080", "1600x900"])
        self.assertEqual(panel["edid"]["name"], "FLASH PANEL")

    def test_connector_property_parser_handles_enum_range_and_read_only(self):
        output = """DP-1 connected primary 1920x1080+0+0
        Broadcast RGB: Automatic
                supported: Automatic, Full, Limited 16:235
        max bpc: 8
                range: (6, 12)
        link-status: Good
                supported: Good, Bad
        """
        props = display.parse_randr_properties(output)
        self.assertEqual(props["Broadcast RGB"]["supported"], ["Automatic", "Full", "Limited 16:235"])
        self.assertEqual(props["max bpc"]["minimum"], 6)
        self.assertEqual(props["max bpc"]["maximum"], 12)
        self.assertFalse(props["link-status"]["writable"])

    def test_only_known_standard_connector_controls_are_mutable(self):
        self.assertTrue(display.is_safe_connector_property("Broadcast RGB"))
        self.assertTrue(display.is_safe_connector_property("scaling mode"))
        self.assertFalse(display.is_safe_connector_property("link-status"))
        self.assertFalse(display.is_safe_connector_property("Content Protection"))
        self.assertFalse(display.is_safe_connector_property("unknown_vendor_property"))

    def test_colormgr_records_parse_devices_and_profiles(self):
        devices = display.parse_colormgr_devices("""Object Path: /org/freedesktop/ColorManager/devices/xrandr_DP_1
Kind: display
Model: Monitor
Device ID: xrandr-DP-1
Metadata: XRANDR_name=DP-1
Profile 1: /org/freedesktop/ColorManager/profiles/icc_default
""")
        profiles = display.parse_colormgr_profiles("""Object Path: /org/freedesktop/ColorManager/profiles/icc_default
Title: sRGB IEC61966-2.1
Filename: /home/user/.local/share/icc/srgb.icc
""")
        self.assertEqual(devices[0]["device_id"], "xrandr-DP-1")
        self.assertEqual(devices[0]["metadata"]["XRANDR_name"], "DP-1")
        self.assertEqual(profiles[0]["title"], "sRGB IEC61966-2.1")
        self.assertEqual(display.match_display_device(devices, "DP-1")["device_id"], "xrandr-DP-1")

    def test_icc_validation_requires_icc_signature_and_bounded_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "valid.icc"
            good.write_bytes(bytes.fromhex("00000080") + bytes(32) + b"acsp" + bytes(88))
            bad = Path(tmp) / "invalid.icc"
            bad.write_bytes(bytes(128))
            self.assertTrue(display.validate_icc_file(good)["valid"])
            with self.assertRaises(ValueError):
                display.validate_icc_file(bad)

    def test_colormgr_assignment_uses_validated_device_and_profile_identifiers(self):
        commands = display.build_profile_assignment_commands(
            "/org/freedesktop/ColorManager/devices/xrandr_DP_1",
            "/org/freedesktop/ColorManager/profiles/icc_default",
        )
        self.assertEqual(commands[0][0:2], ["colormgr", "device-add-profile"])
        self.assertEqual(commands[1][0:2], ["colormgr", "device-make-profile-default"])
        with self.assertRaises(ValueError):
            display.build_profile_assignment_commands("not a device", "profile")

if __name__ == "__main__":
    unittest.main()
