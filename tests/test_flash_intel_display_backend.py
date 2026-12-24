#!/usr/bin/env python3
"""Tests for display connector inventory, EDID, colord and safe property handling."""
import importlib.util
import subprocess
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



def make_edid_with_cta(data_blocks):
    base = bytearray(make_edid())
    base[126] = 1
    base[127] = (-sum(base[:127])) & 0xFF
    extension = bytearray(128)
    extension[0:4] = bytes((0x02, 0x03, 4 + len(data_blocks), 0x00))
    extension[4:4 + len(data_blocks)] = data_blocks
    extension[127] = (-sum(extension[:127])) & 0xFF
    return bytes(base + extension)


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


    def test_custom_resolution_request_validation_bounds_dimensions_and_refresh(self):
        request = display.validate_custom_mode_request(1920, 1080, 59.94)
        self.assertEqual(request["width"], 1920)
        self.assertEqual(request["height"], 1080)
        self.assertAlmostEqual(request["refresh_hz"], 59.94)
        for args in (
            (319, 1080, 60), (1920, 239, 60), (16385, 1080, 60),
            (1920, 8641, 60), (1920, 1080, 23), (1920, 1080, 361),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    display.validate_custom_mode_request(*args)

    def test_cvt_modeline_parser_extracts_pixel_clock_timing_and_actual_refresh(self):
        parsed = display.parse_cvt_modeline(
            'Modeline "1920x1080R" 138.50 1920 1968 2000 2080 '
            '1080 1083 1088 1111 -HSync +Vsync'
        )
        self.assertEqual(parsed["mode_name"], "1920x1080R")
        self.assertEqual(parsed["pixel_clock_mhz"], 138.5)
        self.assertEqual(parsed["horizontal_total"], 2080)
        self.assertEqual(parsed["vertical_total"], 1111)
        self.assertGreater(parsed["refresh_hz"], 59.8)
        self.assertLess(parsed["refresh_hz"], 60.1)
        self.assertEqual(parsed["flags"], ["-HSync", "+Vsync"])
        self.assertEqual(parsed["arguments"][1:9], [
            "1920", "1968", "2000", "2080", "1080", "1083", "1088", "1111",
        ])

    def test_cvt_modeline_parser_rejects_bad_clock_order_and_unknown_flags(self):
        invalid = (
            'Modeline "bad" 0 1920 1968 2000 2080 1080 1083 1088 1111 -HSync +Vsync',
            'Modeline "bad" 138.50 1920 1900 2000 2080 1080 1083 1088 1111 -HSync +Vsync',
            'Modeline "bad" 138.50 1920 1968 2000 2080 1080 1083 1088 1111 -Unknown',
            'Modeline "../bad" 138.50 1920 1968 2000 2080 1080 1083 1088 1111 -HSync +Vsync',
        )
        for modeline in invalid:
            with self.subTest(modeline=modeline):
                with self.assertRaises(ValueError):
                    display.parse_cvt_modeline(modeline)

    def test_custom_modeline_is_checked_against_edid_frequency_and_pixel_clock_limits(self):
        parsed = display.parse_cvt_modeline(
            'Modeline "1920x1080R" 138.50 1920 1968 2000 2080 '
            '1080 1083 1088 1111 -HSync +Vsync'
        )
        limits = {
            "minimum_vertical_hz": 50,
            "maximum_vertical_hz": 75,
            "minimum_horizontal_khz": 30,
            "maximum_horizontal_khz": 80,
            "maximum_pixel_clock_mhz": 160,
        }
        check = display.validate_modeline_against_edid(parsed, limits)
        self.assertTrue(check["checked"])
        self.assertTrue(check["valid"])
        with self.assertRaises(ValueError):
            display.validate_modeline_against_edid(
                parsed, {**limits, "maximum_pixel_clock_mhz": 100}
            )
        self.assertFalse(display.validate_modeline_against_edid(parsed, None)["checked"])



    def test_automatic_cvt_prefers_reduced_blanking_when_edid_accepts_it(self):
        class Runner:
            def __init__(self):
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                return __import__("subprocess").CompletedProcess(
                    args, 0,
                    'Modeline "1920x1080R" 138.50 1920 1968 2000 2080 '
                    '1080 1083 1088 1111 -HSync +Vsync\n',
                    "",
                )

        runner = Runner()
        result = display.generate_automatic_cvt_modeline(
            "cvt", 1920, 1080, 60,
            {
                "minimum_vertical_hz": 50,
                "maximum_vertical_hz": 75,
                "minimum_horizontal_khz": 30,
                "maximum_horizontal_khz": 80,
                "maximum_pixel_clock_mhz": 160,
            },
            runner=runner,
        )
        self.assertIn("-r", runner.calls[0])
        self.assertEqual(result["timing_standard"], "reduced-blanking")
        self.assertTrue(result["edid_check"]["valid"])

    def test_automatic_cvt_falls_back_to_standard_when_reduced_blanking_exceeds_edid(self):
        class Runner:
            def __init__(self):
                self.calls = []

            def __call__(self, args, **kwargs):
                self.calls.append(args)
                if "-r" in args:
                    line = 'Modeline "1920x1080R" 170.00 1920 1968 2000 2100 1080 1083 1088 1111 -HSync +Vsync\n'
                else:
                    line = 'Modeline "1920x1080" 150.00 1920 2000 2050 2200 1080 1083 1088 1125 -HSync +Vsync\n'
                return __import__("subprocess").CompletedProcess(args, 0, line, "")

        runner = Runner()
        result = display.generate_automatic_cvt_modeline(
            "cvt", 1920, 1080, 60,
            {
                "minimum_vertical_hz": 50,
                "maximum_vertical_hz": 75,
                "minimum_horizontal_khz": 30,
                "maximum_horizontal_khz": 80,
                "maximum_pixel_clock_mhz": 160,
            },
            runner=runner,
        )
        self.assertEqual(len(runner.calls), 2)
        self.assertNotIn("-r", runner.calls[1])
        self.assertEqual(result["timing_standard"], "standard")
        self.assertTrue(result["edid_check"]["valid"])

    def test_automatic_cvt_rejects_all_candidates_outside_edid_limits(self):
        class Runner:
            def __call__(self, args, **kwargs):
                line = 'Modeline "1920x1080" 150.00 1920 2000 2050 2200 1080 1083 1088 1125 -HSync +Vsync\n'
                return __import__("subprocess").CompletedProcess(args, 0, line, "")

        with self.assertRaises(ValueError):
            display.generate_automatic_cvt_modeline(
                "cvt", 1920, 1080, 60,
                {
                    "minimum_vertical_hz": 50,
                    "maximum_vertical_hz": 75,
                    "minimum_horizontal_khz": 30,
                    "maximum_horizontal_khz": 80,
                    "maximum_pixel_clock_mhz": 100,
                },
                runner=Runner(),
            )


    def test_xrandr_transform_scale_validation_bounds_both_axes(self):
        self.assertEqual(display.validate_xrandr_scale("1.25x0.75"), "1.25x0.75")
        self.assertEqual(display.validate_xrandr_scale("1x1"), "1x1")
        for value in ("0x1", "5x1", "1x4.5", "nanx1", "1x", "../1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    display.validate_xrandr_scale(value)


    def test_xrandr_mode_command_is_preflighted_and_never_forces_a_crtc(self):
        command = display.build_xrandr_mode_command(
            "eDP-1", "FLASH_1920x1080_60000", "normal", "1x1",
            dry_run=True,
        )
        self.assertEqual(command[:3], ["xrandr", "--dryrun", "--output"])
        self.assertIn("--mode", command)
        self.assertNotIn("--crtc", command)
        self.assertNotIn("--scale", command)

    def test_xrandr_identity_scale_is_omitted_to_avoid_unnecessary_crtc_reconfiguration(self):
        command = display.build_xrandr_mode_command(
            "eDP-1", "1920x1080", None, "1x1",
        )
        self.assertEqual(command, ["xrandr", "--output", "eDP-1", "--mode", "1920x1080"])
        self.assertNotIn("--crtc", command)

    def test_xrandr_mode_command_can_leave_existing_rotation_unchanged(self):
        command = display.build_xrandr_mode_command(
            "eDP-1", "1920x1080", None, None,
        )
        self.assertEqual(command, ["xrandr", "--output", "eDP-1", "--mode", "1920x1080"])

    def test_xrandr_scale_is_a_separate_validated_operation(self):
        command = display.build_xrandr_scale_command("eDP-1", "1.25x0.9", dry_run=True)
        self.assertEqual(
            command,
            ["xrandr", "--dryrun", "--output", "eDP-1", "--scale", "1.25x0.9"],
        )
        self.assertEqual(display.build_xrandr_scale_command("eDP-1", "1x1"), [])
        with self.assertRaises(ValueError):
            display.build_xrandr_scale_command("eDP-1;bad", "1.2x1")

    def test_xrandr_mode_transaction_stages_scale_after_mode_and_skips_identity_transform(self):
        calls = []

        def runner(args, **kwargs):
            calls.append(list(args))
            return subprocess.CompletedProcess(args, 0, "", "")

        result = display.run_xrandr_mode_transaction(
            "eDP-1", "1920x1080", None, "1.25x1",
            old_mode="1280x720", old_rate="60", old_rotation="normal",
            runner=runner,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0], ["xrandr", "--dryrun", "--output", "eDP-1", "--mode", "1920x1080"])
        self.assertEqual(calls[1], ["xrandr", "--output", "eDP-1", "--mode", "1920x1080"])
        self.assertEqual(calls[2], ["xrandr", "--dryrun", "--output", "eDP-1", "--scale", "1.25x1"])
        self.assertEqual(calls[3], ["xrandr", "--output", "eDP-1", "--scale", "1.25x1"])

    def test_xrandr_crtc_failure_rolls_back_without_forcing_a_crtc(self):
        calls = []
        outcomes = [
            (0, "", ""),
            (1, "", "xrandr: Configure crtc 0 failed"),
            (0, "", ""),
        ]

        def runner(args, **kwargs):
            calls.append(list(args))
            code, stdout, stderr = outcomes.pop(0)
            return subprocess.CompletedProcess(args, code, stdout, stderr)

        result = display.run_xrandr_mode_transaction(
            "eDP-1", "1920x1080", "normal", "1x1", rate="144",
            old_mode="1280x720", old_rate="60", old_rotation="normal",
            runner=runner,
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["stage"], "apply-mode")
        self.assertIn("Configure crtc 0 failed", result["error"])
        self.assertTrue(result["rollback_succeeded"])
        self.assertEqual(len(calls), 3)
        self.assertNotIn("--crtc", [arg for call in calls for arg in call])
        self.assertEqual(calls[2], [
            "xrandr", "--output", "eDP-1", "--mode", "1280x720",
            "--rate", "60", "--rotate", "normal",
        ])

    def test_xrandr_scale_failure_rolls_back_mode_and_restores_old_transform(self):
        calls = []
        outcomes = [
            (0, "", ""), (0, "", ""),
            (0, "", ""), (1, "", "Configure crtc 0 failed"),
            (0, "", ""), (0, "", ""),
        ]

        def runner(args, **kwargs):
            calls.append(list(args))
            code, stdout, stderr = outcomes.pop(0)
            return subprocess.CompletedProcess(args, code, stdout, stderr)

        old_transform = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        result = display.run_xrandr_mode_transaction(
            "HDMI-1", "2560x1440", None, "1.5x1.5",
            old_mode="1920x1080", old_rate="60", old_rotation="normal",
            old_transform=old_transform,
            runner=runner,
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["stage"], "apply-scale")
        self.assertTrue(result["rollback_succeeded"])
        self.assertEqual(calls[-2], [
            "xrandr", "--output", "HDMI-1", "--mode", "1920x1080",
            "--rate", "60", "--rotate", "normal",
        ])
        self.assertEqual(calls[-1], [
            "xrandr", "--output", "HDMI-1", "--transform", "none",
        ])

    def test_xrandr_layout_parser_reads_connected_outputs_positions_and_primary(self):
        query = """Screen 0: minimum 320 x 200, current 3840 x 1080, maximum 16384 x 16384
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis)
DP-1 connected 1920x1080+1920+0 (normal left inverted right x axis y axis)
HDMI-1 disconnected (normal left inverted right x axis y axis)
"""
        result = display.parse_xrandr_layout(query)
        self.assertEqual(result["screen"]["current"], (3840, 1080))
        self.assertEqual(result["screen"]["maximum"], (16384, 16384))
        self.assertEqual(result["outputs"]["eDP-1"]["position"], (0, 0))
        self.assertTrue(result["outputs"]["eDP-1"]["primary"])
        self.assertEqual(result["outputs"]["DP-1"]["position"], (1920, 0))
        self.assertFalse(result["outputs"]["DP-1"]["primary"])
        self.assertNotIn("HDMI-1", result["outputs"])

    def test_xrandr_relative_position_command_is_validated_and_preflightable(self):
        command = display.build_xrandr_position_command(
            "DP-1", "right-of", reference="eDP-1", dry_run=True,
        )
        self.assertEqual(
            command,
            ["xrandr", "--dryrun", "--output", "DP-1", "--right-of", "eDP-1"],
        )
        for output, relation, reference in (
            ("DP-1;bad", "right-of", "eDP-1"),
            ("DP-1", "overlap", "eDP-1"),
            ("DP-1", "left-of", "DP-1"),
            ("DP-1", "above", "bad name"),
        ):
            with self.subTest(output=output, relation=relation, reference=reference):
                with self.assertRaises(ValueError):
                    display.build_xrandr_position_command(
                        output, relation, reference=reference,
                    )

    def test_xrandr_absolute_position_command_accepts_bounded_negative_coordinates(self):
        command = display.build_xrandr_position_command(
            "DP-1", "absolute", position=(-1920, 120), dry_run=True,
        )
        self.assertEqual(
            command,
            ["xrandr", "--dryrun", "--output", "DP-1", "--pos", "-1920x120"],
        )
        with self.assertRaises(ValueError):
            display.build_xrandr_position_command(
                "DP-1", "absolute", position=(999999, 0),
            )

    def test_xrandr_position_transaction_rolls_back_after_crtc_failure(self):
        calls = []
        outcomes = [
            (0, "", ""),
            (1, "", "Configure crtc 0 failed"),
            (0, "", ""),
        ]

        def runner(args, **kwargs):
            calls.append(list(args))
            code, stdout, stderr = outcomes.pop(0)
            return subprocess.CompletedProcess(args, code, stdout, stderr)

        result = display.run_xrandr_position_transaction(
            "DP-1", "right-of", reference="eDP-1",
            old_position=(1920, 0), runner=runner,
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["stage"], "apply-position")
        self.assertTrue(result["rollback_succeeded"])
        self.assertEqual(
            calls[2],
            ["xrandr", "--output", "DP-1", "--pos", "1920x0"],
        )

    def test_xrandr_primary_command_requires_safe_output_name(self):
        self.assertEqual(
            display.build_xrandr_primary_command("eDP-1", dry_run=True),
            ["xrandr", "--dryrun", "--output", "eDP-1", "--primary"],
        )
        with self.assertRaises(ValueError):
            display.build_xrandr_primary_command("eDP-1;bad")

    def test_xrandr_identity_scale_clears_a_captured_non_identity_transform(self):
        current = [1.25, 0.0, 0.0, 0.0, 1.25, 0.0, 0.0, 0.0, 1.0]
        self.assertEqual(
            display.build_xrandr_scale_command(
                "eDP-1", "1x1", current_transform=current,
            ),
            ["xrandr", "--output", "eDP-1", "--transform", "none"],
        )

    def test_xrandr_mode_transaction_resets_old_transform_only_when_required(self):
        calls = []

        def runner(args, **kwargs):
            calls.append(list(args))
            return subprocess.CompletedProcess(args, 0, "", "")

        current = [1.2, 0.0, 0.0, 0.0, 1.2, 0.0, 0.0, 0.0, 1.0]
        result = display.run_xrandr_mode_transaction(
            "eDP-1", "1920x1080", None, "1x1",
            old_mode="1280x720", old_rate="60", old_rotation="normal",
            old_transform=current, runner=runner,
        )
        self.assertEqual(result["status"], "applied")
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[-2], [
            "xrandr", "--dryrun", "--output", "eDP-1", "--transform", "none",
        ])
        self.assertEqual(calls[-1], [
            "xrandr", "--output", "eDP-1", "--transform", "none",
        ])

    def test_xrandr_mode_command_rejects_invalid_names_rates_and_scaling(self):
        for args in (
            ("eDP-1;touch /tmp/pwned", "1920x1080", "normal", "1x1", None),
            ("eDP-1", "../bad", "normal", "1x1", None),
            ("eDP-1", "1920x1080", "sideways", "1x1", None),
            ("eDP-1", "1920x1080", "normal", "9x1", None),
            ("eDP-1", "1920x1080", "normal", "1x1", "nan"),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    display.build_xrandr_mode_command(*args[:4], rate=args[4])

    def test_xrandr_identity_transform_uses_none_to_clear_the_current_transform(self):
        self.assertEqual(
            display.build_xrandr_transform_args(
                [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
            ),
            ["--transform", "none"],
        )

    def test_xrandr_active_rotation_parser_does_not_confuse_supported_rotations(self):
        self.assertEqual(
            display.parse_xrandr_output_rotation(
                "eDP-1 connected primary 1366x768+0+0 (0x4a) left "
                "(normal left inverted right x axis y axis)"
            ),
            "left",
        )
        self.assertEqual(
            display.parse_xrandr_output_rotation(
                "DP-1 connected 1920x1080+0+0 (0x4b) inverted "
                "(normal left inverted right x axis y axis)"
            ),
            "inverted",
        )
        self.assertIsNone(
            display.parse_xrandr_output_rotation(
                "eDP-1 connected primary 1920x1080+0+0 "
                "(normal left inverted right x axis y axis)"
            )
        )

    def test_xrandr_transform_parser_reads_full_matrix_and_builds_restore_arguments(self):
        verbose = """eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis)
    Transform: 1.250000 0.000000 0.000000
               0.000000 1.250000 0.000000
               0.000000 0.000000 1.000000
    Filter: bilinear
"""
        matrix = display.parse_xrandr_transform(verbose)
        self.assertEqual(matrix, [1.25, 0.0, 0.0, 0.0, 1.25, 0.0, 0.0, 0.0, 1.0])
        self.assertEqual(
            display.build_xrandr_transform_args(matrix),
            ["--transform", "1.25,0,0,0,1.25,0,0,0,1"],
        )
        self.assertIsNone(display.parse_xrandr_transform("eDP-1 connected\\n    Filter: bilinear\\n"))

    def test_edid_custom_detailed_timing_is_inserted_without_overwriting_other_descriptors(self):
        original = make_edid()
        modeline = display.parse_cvt_modeline(
            'Modeline "1920x1080R" 138.50 1920 1968 2000 2080 '
            '1080 1083 1088 1111 -HSync +Vsync'
        )
        patched = display.add_edid_detailed_timing(original, modeline)
        self.assertEqual(len(patched), len(original))
        self.assertEqual(patched[:72], original[:72])
        self.assertNotEqual(patched[72:90], bytes(18))
        self.assertEqual(sum(patched[:128]) % 256, 0)
        info = display.parse_edid(patched)
        self.assertTrue(info["checksum_valid"])
        self.assertEqual(info["detailed_timings"][-1]["width"], 1920)
        self.assertEqual(info["detailed_timings"][-1]["height"], 1080)
        self.assertEqual(info["name"], "FLASH PANEL")

    def test_edid_export_rejects_bad_checksum_full_base_descriptors_and_unencodable_clock(self):
        modeline = display.parse_cvt_modeline(
            'Modeline "1920x1080R" 138.50 1920 1968 2000 2080 '
            '1080 1083 1088 1111 -HSync +Vsync'
        )
        corrupted = bytearray(make_edid())
        corrupted[127] ^= 1
        with self.assertRaises(ValueError):
            display.add_edid_detailed_timing(bytes(corrupted), modeline)
        full = bytearray(make_edid())
        for offset in (72, 90, 108):
            full[offset:offset + 18] = bytes([1]) + bytes(17)
        full[127] = (-sum(full[:127])) & 0xFF
        with self.assertRaises(ValueError):
            display.add_edid_detailed_timing(bytes(full), modeline)
        too_fast = dict(modeline, pixel_clock_mhz=700.0)
        with self.assertRaises(ValueError):
            display.add_edid_detailed_timing(make_edid(), too_fast)


    def test_select_optimal_mode_prefers_edid_native_then_maximum_advertised_refresh(self):
        modes = [
            ("1920x1080", 60.0, False, True),
            ("1920x1080", 120.0, False, False),
            ("2560x1440", 60.0, False, False),
            ("1280x720", 144.0, False, False),
        ]
        preferred = {"width": 1920, "height": 1080, "refresh_hz": 60.0}
        selected = display.select_optimal_mode(modes, preferred)
        self.assertEqual(selected["mode"], "1920x1080")
        self.assertEqual(selected["refresh_hz"], 120.0)
        self.assertEqual(selected["source"], "edid-preferred")

    def test_select_optimal_mode_falls_back_to_xrandr_preferred_then_largest_supported(self):
        modes = [
            ("1920x1080", 60.0, False, False),
            ("2560x1440", 60.0, False, True),
            ("2560x1440", 75.0, False, False),
            ("1280x720", 120.0, False, False),
        ]
        result = display.select_optimal_mode(modes, None)
        self.assertEqual((result["mode"], result["refresh_hz"]), ("2560x1440", 75.0))
        self.assertEqual(result["source"], "xrandr-preferred")

        fallback = display.select_optimal_mode(
            [("1280x720", 60.0, False, False), ("1920x1080", 60.0, False, False)],
            None,
        )
        self.assertEqual(fallback["mode"], "1920x1080")
        self.assertEqual(fallback["source"], "largest-advertised")

    def test_select_optimal_mode_rejects_empty_or_unusable_advertisements(self):
        with self.assertRaises(ValueError):
            display.select_optimal_mode([], None)
        with self.assertRaises(ValueError):
            display.select_optimal_mode(
                [("bad-mode", 60.0, False, True), ("1920x1080", float("nan"), False, False)],
                None,
            )

    def test_driver_scaling_modes_map_to_clear_gpu_scaling_choices(self):
        choices = display.scaling_mode_choices(["Full", "Full aspect", "Center", "None"])
        self.assertEqual(
            choices,
            [
                {"label": "Stretched", "value": "Full"},
                {"label": "Aspect ratio", "value": "Full aspect"},
                {"label": "No scaling (centered)", "value": "Center"},
                {"label": "No scaling", "value": "None"},
            ],
        )
        self.assertEqual(display.scaling_mode_choices(["Unsupported"]), [
            {"label": "Unsupported", "value": "Unsupported"}
        ])

    def test_cta_edid_parses_hdr10_static_pq_hlg_and_st2086_support(self):
        static_hdr = bytes((0xE3, 0x06, 0x0D, 0x01))
        info = display.parse_edid(make_edid_with_cta(static_hdr))
        hdr = info["hdr_capabilities"]
        self.assertTrue(info["checksum_valid"])
        self.assertTrue(hdr["static_metadata_block"])
        self.assertTrue(hdr["eotf"]["traditional_sdr"])
        self.assertTrue(hdr["eotf"]["pq"])
        self.assertTrue(hdr["eotf"]["hlg"])
        self.assertFalse(hdr["eotf"]["traditional_hdr"])
        self.assertTrue(hdr["smpte_st2086"])
        self.assertFalse(hdr["hdr10_plus_advertised"])

    def test_cta_edid_identifies_dynamic_metadata_and_hdr10_plus_vendor_signalling(self):
        dynamic_hdr = bytes((0xE5, 0x07, 0x03, 0x04, 0x00, 0x01))
        hdr10_plus_vsdb = bytes((0xE4, 0x01, 0x8B, 0x84, 0x90))
        info = display.parse_edid(make_edid_with_cta(dynamic_hdr + hdr10_plus_vsdb))
        hdr = info["hdr_capabilities"]
        self.assertEqual(hdr["dynamic_metadata_types"], [4])
        self.assertTrue(hdr["hdr10_plus_vendor_block"])
        self.assertTrue(hdr["hdr10_plus_advertised"])

    def test_edid_without_cta_hdr_metadata_reports_no_hdr_claim(self):
        hdr = display.parse_edid(make_edid())["hdr_capabilities"]
        self.assertFalse(hdr["static_metadata_block"])
        self.assertFalse(hdr["eotf"]["pq"])
        self.assertFalse(hdr["hdr10_plus_advertised"])
        self.assertEqual(hdr["dynamic_metadata_types"], [])

    def test_malformed_cta_dynamic_metadata_block_is_ignored_without_out_of_bounds_reads(self):
        malformed = bytes((0xE3, 0x07, 0x05, 0x04, 0x00))
        info = display.parse_edid(make_edid_with_cta(malformed))
        self.assertEqual(info["hdr_capabilities"]["dynamic_metadata_types"], [])


if __name__ == "__main__":
    unittest.main()
