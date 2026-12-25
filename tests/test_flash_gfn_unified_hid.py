#!/usr/bin/env python3
"""Behavioral tests for FLASH's unified evdev -> UHID controller service."""
from __future__ import annotations

import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "flash_gfn_hid_service.py"
SPEC = importlib.util.spec_from_file_location("flash_gfn_hid_service", SERVICE)
hid = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(hid)


def make_controller(family: str = "xbox"):
    controller = hid.Controller.__new__(hid.Controller)
    controller.family = family
    controller.profile = hid._valid_profile({"deadzone": 0.0})
    controller.keys = set()
    controller.key_bits = bytearray((hid.KEY_COUNT + 7) // 8)
    for code in (
        hid.BTN_SOUTH, hid.BTN_EAST, hid.BTN_NORTH, hid.BTN_WEST,
        hid.BTN_TL, hid.BTN_TR, hid.BTN_SELECT, hid.BTN_START,
        hid.BTN_MODE, hid.BTN_THUMBL, hid.BTN_THUMBR,
    ):
        controller.key_bits[code // 8] |= 1 << (code % 8)
    controller.abs_info = {
        hid.ABS_X: (-32768, 32767, 0),
        hid.ABS_Y: (-32768, 32767, 0),
        hid.ABS_Z: (0, 255, 0),
        hid.ABS_RX: (-32768, 32767, 0),
        hid.ABS_RY: (-32768, 32767, 0),
        hid.ABS_RZ: (0, 255, 0),
        hid.ABS_HAT0X: (-1, 1, 0),
        hid.ABS_HAT0Y: (-1, 1, 0),
    }
    controller.axes = {code: value[2] for code, value in controller.abs_info.items()}
    controller.uhid_fd = None
    controller._rumble_effect_id = None
    controller.send_report = lambda: None
    return controller


def unpack_report(report: bytes):
    assert report[0] == 1
    return struct.unpack("<QBhhBhhB", report[1:])


class UnifiedHidDescriptorTests(unittest.TestCase):
    def test_descriptor_has_numbered_input_and_output_reports(self):
        descriptor = hid.HID_REPORT_DESCRIPTOR
        self.assertIn(bytes((0x85, 0x01)), descriptor)
        self.assertIn(bytes((0x85, 0x02)), descriptor)
        self.assertLess(len(descriptor), 4096)
        self.assertEqual(len(hid.HID_BUTTON_CODES), 51)
        self.assertEqual(
            hid.HID_BUTTON_USAGES,
            (1, 2, 4, 5, 7, 8, 11, 12, 13, 14, 15, *range(17, 57)),
        )
        button_start = descriptor.index(bytes((0x05, 0x09)))
        button_end = descriptor.index(bytes((0x05, 0x01)), button_start)
        button_page = descriptor[button_start:button_end]
        for usage in hid.HID_BUTTON_USAGES:
            self.assertIn(bytes((0x09, usage)), button_page)
        for forbidden_usage in (3, 6, 9, 10, 16):
            self.assertNotIn(bytes((0x09, forbidden_usage)), button_page)
        self.assertNotIn(0x132, hid.HID_BUTTON_CODES)  # BTN_C must not shift joydev indices.
        self.assertIn(bytes((0x95, 0x33)), descriptor)  # 51 distinct button usages.
        self.assertIn(bytes((0x95, 0x0D)), descriptor)  # 13 padding bits align to 64 bits.
        for usage in range(21, 57):
            self.assertIn(bytes((0x09, usage)), button_page)
        self.assertIn(bytes((0x09, 0x39)), descriptor)  # Standard Generic Desktop Hat Switch.
        self.assertNotIn(bytes((0x09, 0x90)), descriptor)  # D-pad usages are hat axes, not key buttons.

    def test_create2_event_contains_virtual_bus_identity_and_descriptor(self):
        writes = []
        with patch.object(hid.os, "write", side_effect=lambda _fd, data: writes.append(data) or len(data)):
            hid._create2(7, "0123456789abcdef")
        self.assertEqual(len(writes), 1)
        event = writes[0]
        self.assertEqual(struct.unpack_from("<I", event)[0], hid.UHID_CREATE2)
        rd_size, bus, vendor, product, version, country = struct.unpack_from("<HHIIII", event, 260)
        self.assertEqual(rd_size, len(hid.HID_REPORT_DESCRIPTOR))
        self.assertEqual(bus, hid.BUS_VIRTUAL)
        self.assertEqual((vendor, product), (0x045E, 0x028E))
        self.assertEqual(version, hid.VERSION)
        self.assertEqual(country, 0)
        self.assertEqual(event[280:280 + rd_size], hid.HID_REPORT_DESCRIPTOR)

    def test_input2_event_is_framed_with_exact_report_length(self):
        report = b"\x01" + struct.pack("<QBhhBhhB", 0x1234, 8, 0, 0, 0, 0, 0, 0)
        writes = []
        with patch.object(hid.os, "write", side_effect=lambda _fd, data: writes.append(data) or len(data)):
            hid._uhid_input(7, report)
        self.assertEqual(struct.unpack_from("<IH", writes[0]), (hid.UHID_INPUT2, len(report)))
        self.assertEqual(writes[0][6:], report)


    def test_profile_validation_rejects_collision_with_an_unmapped_default_button(self):
        controller = make_controller("xbox")
        profile = hid._valid_profile({"button_map": {str(hid.BTN_SOUTH): hid.BTN_EAST}})
        with self.assertRaisesRegex(ValueError, "button_map collision"):
            controller._validate_profile_for_controller(profile)

    def test_profile_validation_accepts_a_complete_non_colliding_button_swap(self):
        controller = make_controller("xbox")
        profile = hid._valid_profile({
            "button_map": {
                str(hid.BTN_SOUTH): hid.BTN_EAST,
                str(hid.BTN_EAST): hid.BTN_SOUTH,
            }
        })
        controller._validate_profile_for_controller(profile)

    def test_profile_validation_rejects_axis_collisions_with_default_sticks(self):
        controller = make_controller("xbox")
        profile = hid._valid_profile({"axis_map": {str(hid.ABS_X): hid.ABS_RX}})
        with self.assertRaisesRegex(ValueError, "axis_map collision"):
            controller._validate_profile_for_controller(profile)

    def test_profile_validation_rejects_nonexistent_controller_sources(self):
        controller = make_controller("xbox")
        profile = hid._valid_profile({"button_map": {"500": hid.BTN_SOUTH}})
        with self.assertRaisesRegex(ValueError, "not exposed"):
            controller._validate_profile_for_controller(profile)

class HardwarePresetAndInputDetectionTests(unittest.TestCase):
    def test_device_ids_select_xbox_ps4_ps5_or_generic_presets(self):
        controller = hid.Controller.__new__(hid.Controller)
        controller.vendor, controller.product, controller.name = 0x045E, 0x0B13, "Xbox Wireless Controller"
        self.assertEqual(controller._family(), "xbox")
        controller.vendor, controller.product, controller.name = 0x054C, 0x05C4, "Wireless Controller"
        self.assertEqual(controller._family(), "dualshock4")
        controller.vendor, controller.product, controller.name = 0x054C, 0x0CE6, "Wireless Controller"
        self.assertEqual(controller._family(), "dualsense")
        controller.vendor, controller.product, controller.name = 0x1234, 0x5678, "USB Gamepad"
        self.assertEqual(controller._family(), "generic")

    def test_generic_joystick_button_namespace_is_detected_without_btn_gamepad(self):
        key_bits = bytearray((hid.KEY_COUNT + 7) // 8)
        abs_bits = bytearray((hid.ABS_COUNT + 7) // 8)
        for code in range(hid.BTN_JOYSTICK, hid.BTN_JOYSTICK + 4):
            key_bits[code // 8] |= 1 << (code % 8)
        for code in (hid.ABS_X, hid.ABS_Y):
            abs_bits[code // 8] |= 1 << (code % 8)
        self.assertTrue(hid._has_gamepad_capabilities(key_bits, abs_bits))

    def test_secondary_hat_axes_are_mapped_to_linux_trigger_axes(self):
        axes = {
            hid.ABS_HAT1X: (-32768, 32767, 0),
            hid.ABS_HAT1Y: (-32768, 32767, 0),
        }
        self.assertEqual(hid._default_axis_map(axes), {
            hid.ABS_HAT1Y: hid.ABS_Z,
            hid.ABS_HAT1X: hid.ABS_RZ,
        })

    def test_primary_hat_axes_remain_the_dpad(self):
        axes = {
            hid.ABS_HAT0X: (-1, 1, 0),
            hid.ABS_HAT0Y: (-1, 1, 0),
        }
        self.assertEqual(hid._default_axis_map(axes), {
            hid.ABS_HAT0X: hid.ABS_HAT0X,
            hid.ABS_HAT0Y: hid.ABS_HAT0Y,
        })

    def test_directinput_mode_preserves_sony_native_face_button_order(self):
        controller = make_controller("dualsense")
        controller.profile = hid._valid_profile({"preset": "ps5", "mode": "directinput"})
        controller.keys = {hid.BTN_WEST}
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 3)

    def test_profile_setting_command_atomically_persists_preset_and_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text('{"version": 1, "controllers": {}}', encoding="utf-8")
            profile_id = "0123456789abcdef"
            with patch.object(hid.os, "geteuid", return_value=0), patch.object(hid.os, "fchown"):
                hid.set_profile_setting(path, profile_id, "preset", "ps5")
                hid.set_profile_setting(path, profile_id, "mode", "directinput")
            saved = json.loads(path.read_text(encoding="utf-8"))["controllers"][profile_id]
            self.assertEqual(saved["preset"], "ps5")
            self.assertEqual(saved["mode"], "directinput")
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)


class PhysicalDeviceResyncTests(unittest.TestCase):
    def test_resync_rebuilds_pressed_keys_and_current_axis_values(self):
        controller = hid.Controller.__new__(hid.Controller)
        controller.fd = 17
        controller.keys = set()
        controller.axes = {hid.ABS_X: 0}
        controller.abs_info = {hid.ABS_X: (-32768, 32767, 0)}
        pressed = {hid.BTN_SOUTH, hid.BTN_DPAD_UP}
        def fake_ioctl(_fd, request, buffer, _mutate=True):
            if request == hid._ev_iocgkey(len(buffer)):
                for code in pressed:
                    buffer[code // 8] |= 1 << (code % 8)
            elif request == hid._ev_iocgabs(hid.ABS_X):
                buffer[:] = hid.ABSINFO_STRUCT.pack(1234, -32768, 32767, 0, 0, 0)
            else:
                raise AssertionError(f"unexpected ioctl request {request}")
            return 0
        with patch.object(hid.fcntl, "ioctl", side_effect=fake_ioctl):
            controller._resync_physical_state()
        self.assertEqual(controller.keys, pressed)
        self.assertEqual(controller.axes[hid.ABS_X], 1234)


class StandardGamepadMappingTests(unittest.TestCase):
    def test_xbox_face_buttons_follow_standard_gamepad_order(self):
        controller = make_controller("xbox")
        for code, expected_index in (
            (hid.BTN_SOUTH, 0), (hid.BTN_EAST, 1),
            (hid.BTN_NORTH, 2), (hid.BTN_WEST, 3),
            (hid.BTN_TL, 4), (hid.BTN_TR, 5),
            (hid.BTN_SELECT, 6), (hid.BTN_START, 7),
            (hid.BTN_MODE, 8), (hid.BTN_THUMBL, 9), (hid.BTN_THUMBR, 10),
        ):
            with self.subTest(code=code):
                controller.keys = {code}
                button_bits = unpack_report(controller.report_bytes())[0]
                self.assertEqual(button_bits, 1 << expected_index)

    def test_sony_square_triangle_positions_are_normalized_to_xbox_order(self):
        controller = make_controller("dualsense")
        controller.keys = {hid.BTN_WEST}  # Square / left face button -> X (index 2).
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 2)
        controller.keys = {hid.BTN_NORTH}  # Triangle / top face button -> Y (index 3).
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 3)

    def test_generic_hid_positional_face_buttons_are_normalized_to_xinput_order(self):
        controller = make_controller("generic")
        controller.keys = {hid.BTN_WEST}  # Physical left/X -> X (index 2).
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 2)
        controller.keys = {hid.BTN_NORTH}  # Physical top/Y -> Y (index 3).
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 3)

    def test_per_controller_button_map_overrides_family_default(self):
        controller = make_controller("dualsense")
        controller.profile = hid._valid_profile({
            "button_map": {str(hid.BTN_WEST): hid.BTN_EAST},
            "deadzone": 0,
        })
        controller.keys = {hid.BTN_WEST}
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 1)

    def test_left_and_right_sticks_and_two_triggers_are_independent(self):
        controller = make_controller()
        controller.axes.update({
            hid.ABS_X: 32767, hid.ABS_Y: -32768,
            hid.ABS_Z: 255, hid.ABS_RX: -32768,
            hid.ABS_RY: 32767, hid.ABS_RZ: 128,
        })
        _buttons, _hat, lx, ly, lt, rx, ry, rt = unpack_report(controller.report_bytes())
        self.assertEqual((lx, ly), (32767, -32768))
        self.assertEqual((rx, ry), (-32768, 32767))
        self.assertEqual((lt, rt), (255, 128))

    def test_digital_dpad_preserves_diagonal_directions(self):
        controller = make_controller()
        controller.abs_info.pop(hid.ABS_HAT0X)
        controller.abs_info.pop(hid.ABS_HAT0Y)
        controller.axes.pop(hid.ABS_HAT0X)
        controller.axes.pop(hid.ABS_HAT0Y)
        controller.keys = {hid.BTN_DPAD_UP, hid.BTN_DPAD_RIGHT}
        self.assertEqual(unpack_report(controller.report_bytes())[1], 1)

    def test_physical_hat_axes_take_precedence_over_digital_dpad(self):
        controller = make_controller()
        controller.axes[hid.ABS_HAT0X] = -1
        controller.axes[hid.ABS_HAT0Y] = 1
        controller.keys = {hid.BTN_DPAD_UP}
        self.assertEqual(unpack_report(controller.report_bytes())[1], 5)

    def test_digital_dpad_is_forwarded_when_hat_axes_are_advertised_but_neutral(self):
        controller = make_controller()
        # A number of pads advertise ABS_HAT0X/Y but deliver actual D-pad
        # presses through BTN_DPAD_* instead. Capability presence alone must
        # not suppress the digital state.
        controller.keys = {hid.BTN_DPAD_UP, hid.BTN_DPAD_RIGHT}
        self.assertEqual(unpack_report(controller.report_bytes())[1], 1)

    def test_digital_dpad_diagonal_is_encoded_as_a_standard_hat_switch(self):
        controller = make_controller()
        controller.keys = {hid.BTN_DPAD_UP, hid.BTN_DPAD_LEFT}
        self.assertEqual(unpack_report(controller.report_bytes())[1], 7)

    def test_hat_axes_are_encoded_as_a_standard_hat_switch(self):
        controller = make_controller()
        controller.axes[hid.ABS_HAT0X] = 1
        controller.axes[hid.ABS_HAT0Y] = -1
        self.assertEqual(unpack_report(controller.report_bytes())[1], 1)


    def test_unusual_button_codes_are_auto_assigned_to_unused_gamepad_slots(self):
        controller = make_controller()
        extra = 0x100  # BTN_0, used by some generic HID controllers.
        controller.key_bits[extra // 8] |= 1 << (extra % 8)
        controller.keys = {extra}
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 11)

    def test_extended_gear_button_codes_are_also_auto_mapped(self):
        controller = make_controller()
        gear_up = 0x151
        controller.key_bits[gear_up // 8] |= 1 << (gear_up % 8)
        controller.keys = {gear_up}
        self.assertEqual(unpack_report(controller.report_bytes())[0], 1 << 11)

    def test_all_advertised_controller_keys_fit_the_extended_virtual_button_bank(self):
        controller = make_controller()
        extra_sources = list(range(30, 70))
        for source in extra_sources:
            controller.key_bits[source // 8] |= 1 << (source % 8)
        controller.keys = set(extra_sources)
        mapping = controller._automatic_button_map(controller.profile)
        targets = [mapping[source] for source in extra_sources]
        self.assertEqual(len(targets), 40)
        self.assertEqual(len(set(targets)), 40)
        bits = unpack_report(controller.report_bytes())[0]
        self.assertEqual(bits.bit_count(), 40)
        self.assertEqual(max(hid.BUTTON_INDEX[target] for target in targets), 50)

    def test_custom_key_events_are_captured_and_auto_mapped(self):
        controller = make_controller()
        controller.fd = 17
        controller.pending = False
        controller.sync_lost = False
        custom = 0x2B0
        controller.key_bits[custom // 8] |= 1 << (custom % 8)
        events = (
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_KEY, custom, 1)
            + hid.EVENT_STRUCT.pack(0, 0, hid.EV_SYN, hid.SYN_REPORT, 0)
        )
        with patch.object(hid.os, "read", return_value=events):
            controller.handle_source()
        self.assertIn(custom, controller.keys)
        self.assertNotEqual(unpack_report(controller.report_bytes())[0], 0)

    def test_signed_trigger_is_zero_at_center_and_full_at_positive_endpoint(self):
        self.assertEqual(hid._normalise_trigger(-32768, -32768, 32767), 0)
        self.assertEqual(hid._normalise_trigger(0, -32768, 32767), 0)
        self.assertEqual(hid._normalise_trigger(32767, -32768, 32767), 255)

    def test_full_range_normalization_has_correct_endpoints_and_center(self):
        self.assertEqual(hid._normalise_stick(-32768, -32768, 32767, 0), -32768)
        self.assertEqual(hid._normalise_stick(0, -32768, 32767, 0), 0)
        self.assertEqual(hid._normalise_stick(32767, -32768, 32767, 0), 32767)
        self.assertEqual(hid._normalise_trigger(0, 0, 255), 0)
        self.assertEqual(hid._normalise_trigger(255, 0, 255), 255)

    def test_legacy_kernel_profile_id_is_preserved(self):
        bus, vendor, product, version = 0x0003, 0x054C, 0x0CE6, 0x0100
        name, uniq, phys = "Wireless Controller", "00:11:22:33", "usb-1"
        value = 14695981039346656037
        payload = f"{bus:04x}:{vendor:04x}:{product:04x}:{version:04x}" + name + uniq
        for byte in payload.encode():
            value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        self.assertEqual(hid._profile_id(bus, vendor, product, version, name, uniq, phys), f"{value:016x}")

    def test_profile_validation_rejects_unrepresentable_targets(self):
        with self.assertRaisesRegex(ValueError, "virtual HID gamepad"):
            hid._valid_profile({"button_map": {"304": 1}})
        with self.assertRaisesRegex(ValueError, "supported gamepad axes"):
            hid._valid_profile({"axis_map": {"0": 99}})

    def test_profile_accepts_hardware_presets_and_input_compatibility_modes(self):
        profile = hid._valid_profile({"preset": "ps5", "mode": "directinput"})
        self.assertEqual(profile["preset"], "ps5")
        self.assertEqual(profile["mode"], "directinput")
        with self.assertRaisesRegex(ValueError, "preset"):
            hid._valid_profile({"preset": "nonsense"})
        with self.assertRaisesRegex(ValueError, "mode"):
            hid._valid_profile({"mode": "raw"})

    def test_profile_supports_existing_integer_and_fraction_deadzone_formats(self):
        self.assertEqual(hid._valid_profile({"deadzone": 12})["deadzone"], 12)
        self.assertEqual(hid._valid_profile({"deadzone": 0.12})["deadzone"], 12)
        self.assertEqual(hid._valid_profile({"deadzone": 0.04})["deadzone"], 4)

    def test_syn_dropped_resynchronizes_current_physical_state(self):
        controller = hid.Controller.__new__(hid.Controller)
        controller.fd = 17
        controller.keys = set()
        controller.axes = {}
        controller.abs_info = {}
        controller.pending = False
        controller.sync_lost = False
        controller.send_report = Mock()
        controller._resync_physical_state = Mock()
        events = b"".join((
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_SYN, hid.SYN_DROPPED, 0),
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_KEY, hid.BTN_SOUTH, 1),
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_SYN, hid.SYN_REPORT, 0),
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_KEY, hid.BTN_EAST, 1),
            hid.EVENT_STRUCT.pack(0, 0, hid.EV_SYN, hid.SYN_REPORT, 0),
        ))
        with patch.object(hid.os, "read", return_value=events):
            controller.handle_source()
        controller._resync_physical_state.assert_called_once_with()
        controller.send_report.assert_called_once_with()
        self.assertEqual(controller.keys, {hid.BTN_EAST})
        self.assertFalse(controller.sync_lost)

    def test_reverse_uhid_output_report_is_received_and_retained_by_service(self):
        controller = hid.Controller.__new__(hid.Controller)
        controller.uhid_fd = 29
        controller.last_output_report = b""
        report = bytes((0x02, 0x11, 0x22, 0x33))
        event = bytearray(hid.UHID_EVENT_SIZE)
        struct.pack_into("<I", event, 0, hid.UHID_OUTPUT)
        event[4:4 + len(report)] = report
        struct.pack_into("<H", event, 4 + hid.UHID_DATA_MAX, len(report))
        event[4 + hid.UHID_DATA_MAX + 2] = hid.UHID_OUTPUT_REPORT
        with patch.object(hid.os, "read", return_value=bytes(event)):
            controller.handle_uhid()
        self.assertEqual(controller.last_output_report, report)

    def test_unplug_close_destroys_virtual_hid_and_releases_physical_grab(self):
        controller = hid.Controller.__new__(hid.Controller)
        controller.fd = 41
        controller.uhid_fd = 42
        controller.grabbed = True
        controller._rumble_effect_id = None
        with patch.object(hid.os, "write") as write, \
             patch.object(hid.os, "close") as close, \
             patch.object(hid.fcntl, "ioctl") as ioctl:
            controller.close()
        write.assert_called_once_with(42, struct.pack("<I", hid.UHID_DESTROY))
        self.assertEqual(close.call_count, 2)
        ioctl.assert_called_once()
        self.assertFalse(controller.grabbed)
        self.assertIsNone(controller.uhid_fd)



if __name__ == "__main__":
    unittest.main()
