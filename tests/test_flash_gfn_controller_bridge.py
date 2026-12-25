#!/usr/bin/env python3
"""Regression tests for FLASH GeForce NOW controller bridging and Ultimate profiles."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("flash_geforcenow_kali", ROOT / "flash-geforcenow-kali.py")
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)

import flash_gfn_controller_bridge as bridge


class FakeDevice:
    def __init__(self, name, capabilities, path="/dev/input/event7", phys="usb-1/input0"):
        self.name = name
        self._capabilities = capabilities
        self.path = path
        self.phys = phys

    def capabilities(self, absinfo=False):
        return self._capabilities


class FakeVirtualDevice:
    def __init__(self):
        self.events = []
        self.sync_count = 0

    def write(self, event_type, code, value):
        self.events.append((event_type, code, value))

    def syn(self):
        self.sync_count += 1


class ControllerClassificationTests(unittest.TestCase):
    def test_detects_standard_xbox_style_evdev_controller(self):
        device = FakeDevice(
            "Xbox Wireless Controller",
            {1: [0x130, 0x131, 0x133, 0x134], 3: [0, 1, 3, 4, 16, 17]},
        )
        self.assertTrue(bridge.is_gamepad_device(device))

    def test_rejects_keyboard_and_touchpad_devices(self):
        keyboard = FakeDevice("AT Translated Set 2 keyboard", {1: [30, 31, 32], 3: []})
        touchpad = FakeDevice("Touchpad", {1: [0x14a], 3: [0, 1]})
        self.assertFalse(bridge.is_gamepad_device(keyboard))
        self.assertFalse(bridge.is_gamepad_device(touchpad))

    def test_rejects_bridge_own_virtual_device_to_prevent_recursion(self):
        device = FakeDevice(
            "FLASH GeForce NOW Gamepad Bridge - Xbox",
            {1: [0x130], 3: [0, 1]},
            phys="flash-gfn-gamepad-bridge/7",
        )
        self.assertTrue(bridge.is_bridge_device(device))

    def test_forwards_only_button_and_axis_events_and_preserves_sync_frames(self):
        virtual = FakeVirtualDevice()
        self.assertTrue(bridge.forward_event(virtual, (1, 0x130, 1)))
        self.assertTrue(bridge.forward_event(virtual, (3, 0, 125)))
        self.assertTrue(bridge.forward_event(virtual, (0, 0, 0)))
        self.assertFalse(bridge.forward_event(virtual, (4, 4, 7)))
        self.assertEqual(virtual.events, [(1, 0x130, 1), (3, 0, 125)])
        self.assertEqual(virtual.sync_count, 1)


class UltimateProfileTests(unittest.TestCase):
    def test_ultimate_streaming_targets_reflect_current_nvidia_recommendations(self):
        profiles = app.ULTIMATE_STREAMING_PROFILES
        self.assertEqual(profiles["competitive-360"]["minimum_mbps"], 55)
        self.assertEqual(profiles["fhd240"]["minimum_mbps"], 35)
        self.assertEqual(profiles["competitive-240"]["minimum_mbps"], 55)
        self.assertEqual(profiles["qhd120"]["minimum_mbps"], 35)
        self.assertEqual(profiles["4k120"]["minimum_mbps"], 45)
        self.assertEqual(profiles["5k120"]["minimum_mbps"], 65)
        self.assertEqual(profiles["cinematic"]["minimum_mbps"], 100)

    def test_profile_assessment_marks_low_bandwidth_without_claiming_to_apply_settings(self):
        result = app.assess_ultimate_profile("5k120", 50.0)
        self.assertEqual(result["bandwidth_status"], "below_minimum")
        self.assertIn("does not change", result["entitlement_note"].lower())

    def test_profile_assessment_reports_headroom_when_bandwidth_is_sufficient(self):
        result = app.assess_ultimate_profile("4k120", 70.0)
        self.assertEqual(result["bandwidth_status"], "headroom")
        self.assertEqual(result["recommended_headroom_mbps"], 56.25)


class UltimateLinuxFeatureMatrixTests(unittest.TestCase):
    def test_feature_matrix_distinguishes_linux_native_from_experimental_browser(self):
        matrix = app.ULTIMATE_LINUX_FEATURE_MATRIX
        self.assertEqual(matrix["supported_linux_os"], "Ubuntu 24.04 LTS")
        self.assertIn("Kali", matrix["kali_status"])
        self.assertIn("native linux app", matrix["recommended_client"].lower())
        self.assertIn("not listed", matrix["browser_status"].lower())

    def test_linux_matrix_covers_high_refresh_hardware_gates_and_latency(self):
        matrix = app.ULTIMATE_LINUX_FEATURE_MATRIX
        self.assertIn("5K/120 FPS", matrix["high_refresh_modes"])
        self.assertIn("RTX 5080 Ready", matrix["high_refresh_modes"])
        self.assertEqual(matrix["latency_recommended_ms"], 40)
        self.assertEqual(matrix["latency_maximum_ms"], 80)

    def test_profile_notes_do_not_claim_linux_reflex_competitive_mode(self):
        notes = app.ULTIMATE_STREAMING_PROFILES["competitive-360"]["notes"].lower()
        self.assertIn("linux", notes)
        self.assertIn("custom", notes)
        self.assertIn("windows-only", notes)

    def test_feature_report_explains_network_quality_tradeoffs(self):
        report = app.format_ultimate_features().lower()
        for phrase in ("ubuntu 24.04 lts", "kali", "40 ms", "80 ms", "wired ethernet", "custom mode"):
            self.assertIn(phrase, report)

    def test_feature_report_lists_current_linux_codec_and_display_limitations(self):
        report = app.format_ultimate_features().lower()
        for phrase in ("hdr", "av1", "cloud g-sync", "ai scaling", "video recording"):
            self.assertIn(phrase, report)
        self.assertIn("surround sound", report)


    def test_linux_high_refresh_bandwidth_recommendation_uses_55_mbps(self):
        message = app.bandwidth_recommendation(50.0).lower()
        self.assertIn("below the 55 mbps", message)
        self.assertIn("qhd/240 or fhd/360", message)


class NetworkDetailsTests(unittest.TestCase):
    def test_parse_wifi_link_includes_signal_tx_rate_and_frequency(self):
        report = app.parse_wifi_link(
            "Connected to 00:11:22:33:44:55\n\tfreq: 5180\n\tsignal: -53 dBm\n\ttx bitrate: 866.7 MBit/s"
        )
        self.assertEqual(report["frequency_mhz"], 5180)
        self.assertEqual(report["signal_dbm"], -53)
        self.assertEqual(report["tx_bitrate_mbps"], 866.7)

    def test_qdisc_inspection_is_read_only_and_identifies_cake_and_fq_codel(self):
        self.assertEqual(app.parse_qdisc("qdisc cake 8001: root bandwidth 900Mbit"), "cake")
        self.assertEqual(app.parse_qdisc("qdisc fq_codel 0: root refcnt 2"), "fq_codel")
        self.assertEqual(app.parse_qdisc("qdisc pfifo_fast 0: root"), "pfifo_fast")




class ControllerMappingRegressionTests(unittest.TestCase):
    class AbsInfo:
        def __init__(self, value=0, minimum=-32768, maximum=32767, fuzz=0, flat=0, resolution=0):
            self.value = value
            self.min = minimum
            self.max = maximum
            self.fuzz = fuzz
            self.flat = flat
            self.resolution = resolution

    class MappedFakeDevice:
        def __init__(self, name, capabilities, ranges=None, phys="usb-2/input0"):
            self.name = name
            self.phys = phys
            self._capabilities = capabilities
            self._ranges = ranges or {}

        def capabilities(self, absinfo=False):
            if not absinfo:
                return self._capabilities
            return {
                event_type: [
                    (code, self._ranges.get(code, ControllerMappingRegressionTests.AbsInfo()))
                    for code in codes
                ] if event_type == bridge.EV_ABS else codes
                for event_type, codes in self._capabilities.items()
            }

        def absinfo(self, code):
            return self._ranges.get(code, ControllerMappingRegressionTests.AbsInfo())

    def test_detects_legacy_joystick_button_codes_and_standard_axis_pairs(self):
        device = self.MappedFakeDevice(
            "Generic USB Joystick",
            {bridge.EV_KEY: [0x120, 0x121, 0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4]},
        )
        self.assertTrue(bridge.is_gamepad_device(device))

    def test_recognizes_split_controller_event_nodes_without_requiring_axes_and_buttons_together(self):
        buttons = self.MappedFakeDevice("Xbox Wireless Controller", {bridge.EV_KEY: [0x130, 0x131]})
        axes = self.MappedFakeDevice("Xbox Wireless Controller", {bridge.EV_ABS: [0, 1, 3, 4]})
        self.assertTrue(bridge.is_gamepad_device(buttons))
        self.assertTrue(bridge.is_gamepad_device(axes))

    def test_rejects_mouse_touchpad_and_keyboard_even_if_the_name_contains_controller_like_text(self):
        keyboard = self.MappedFakeDevice("AT Translated Set 2 keyboard", {bridge.EV_KEY: [30, 31, 32], bridge.EV_ABS: [0, 1]})
        touchpad = self.MappedFakeDevice("Precision Touchpad", {bridge.EV_KEY: [0x14A], bridge.EV_ABS: [0, 1]})
        mouse = self.MappedFakeDevice("USB Mouse", {bridge.EV_KEY: [0x110, 0x111], bridge.EV_ABS: [0, 1]})
        self.assertFalse(bridge.is_gamepad_device(keyboard))
        self.assertFalse(bridge.is_gamepad_device(touchpad))
        self.assertFalse(bridge.is_gamepad_device(mouse))

    def test_right_stick_x_and_y_are_mapped_to_their_own_canonical_axes_at_full_range(self):
        device = self.MappedFakeDevice(
            "Generic Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4]},
            {
                0: self.AbsInfo(512, 0, 1023),
                1: self.AbsInfo(512, 0, 1023),
                3: self.AbsInfo(512, 0, 1023),
                4: self.AbsInfo(512, 0, 1023),
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RX, 1023), (bridge.EV_ABS, bridge.ABS_RX, 32767))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RY, 0), (bridge.EV_ABS, bridge.ABS_RY, -32768))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RX, 512), (bridge.EV_ABS, bridge.ABS_RX, 0))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RY, 512), (bridge.EV_ABS, bridge.ABS_RY, 0))

    def test_asymmetric_stick_ranges_normalize_without_center_bias(self):
        self.assertEqual(bridge.normalize_stick_axis(-1000, -1000, 3000), -32768)
        self.assertEqual(bridge.normalize_stick_axis(1000, -1000, 3000), 0)
        self.assertEqual(bridge.normalize_stick_axis(3000, -1000, 3000), 32767)

    def test_analog_trigger_ranges_normalize_to_zero_through_255(self):
        device = self.MappedFakeDevice(
            "Generic Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4, 2, 5]},
            {
                code: self.AbsInfo(0, 0, 1023)
                for code in (0, 1, 3, 4, 2, 5)
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_Z, 0), (bridge.EV_ABS, bridge.ABS_Z, 0))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_Z, 1023), (bridge.EV_ABS, bridge.ABS_Z, 255))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RZ, 1023), (bridge.EV_ABS, bridge.ABS_RZ, 255))

    def test_legacy_centered_z_rz_pair_becomes_the_right_stick_not_two_triggers(self):
        device = self.MappedFakeDevice(
            "Legacy Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 2, 5]},
            {
                0: self.AbsInfo(32767, -32768, 32767),
                1: self.AbsInfo(-32768, -32768, 32767),
                2: self.AbsInfo(32767, -32768, 32767),
                5: self.AbsInfo(-32768, -32768, 32767),
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_Z, 32767), (bridge.EV_ABS, bridge.ABS_RX, 32767))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RZ, -32768), (bridge.EV_ABS, bridge.ABS_RY, -32768))

    def test_dpad_hat_and_digital_dpad_buttons_are_preserved(self):
        device = self.MappedFakeDevice(
            "Gamepad",
            {bridge.EV_KEY: [0x130, 0x131, bridge.BTN_DPAD_UP], bridge.EV_ABS: [0, 1, 16, 17]},
            {
                16: self.AbsInfo(0, -1, 1),
                17: self.AbsInfo(0, -1, 1),
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_HAT0X, 1), (bridge.EV_ABS, bridge.ABS_HAT0X, 1))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_HAT0Y, -1), (bridge.EV_ABS, bridge.ABS_HAT0Y, -1))
        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_DPAD_UP, 1), (bridge.EV_KEY, bridge.BTN_DPAD_UP, 1))

    def test_legacy_joystick_buttons_are_exposed_as_additional_gamepad_buttons(self):
        device = self.MappedFakeDevice(
            "Generic Joystick",
            {bridge.EV_KEY: [0x120, 0x121, 0x130, 0x131], bridge.EV_ABS: [0, 1]},
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_KEY, 0x120, 1), (bridge.EV_KEY, bridge.BTN_TRIGGER_HAPPY1, 1))
        self.assertEqual(mapping.map_event(bridge.EV_KEY, 0x121, 0), (bridge.EV_KEY, bridge.BTN_TRIGGER_HAPPY1 + 1, 0))

    def test_uinput_capabilities_expose_canonical_xinput_axes_and_buttons(self):
        device = self.MappedFakeDevice(
            "Generic Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4]},
        )
        mapping = bridge.ControllerMapping(device)
        capabilities = mapping.output_capabilities(self.AbsInfo)
        self.assertEqual(set(capabilities[bridge.EV_ABS][i][0] for i in range(len(capabilities[bridge.EV_ABS]))), set(bridge.STANDARD_AXES))
        for button in (bridge.BTN_SOUTH, bridge.BTN_EAST, bridge.BTN_TL, bridge.BTN_TR, bridge.BTN_START, bridge.BTN_SELECT, bridge.BTN_THUMBL, bridge.BTN_THUMBR):
            self.assertIn(button, capabilities[bridge.EV_KEY])


    def test_linux_gamepad_hat1_pressure_axes_are_normalized_as_analog_triggers(self):
        device = self.MappedFakeDevice(
            "Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4, 18, 19]},
            {
                18: self.AbsInfo(0, 0, 255),
                19: self.AbsInfo(0, 0, 255),
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_HAT1Y, 255), (bridge.EV_ABS, bridge.ABS_Z, 255))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_HAT1X, 128), (bridge.EV_ABS, bridge.ABS_RZ, 128))

    def test_separate_brake_and_gas_triggers_survive_a_legacy_z_rz_right_stick(self):
        device = self.MappedFakeDevice(
            "Legacy Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 2, 5, 9, 10]},
            {
                0: self.AbsInfo(32767, -32768, 32767),
                1: self.AbsInfo(-32768, -32768, 32767),
                2: self.AbsInfo(32767, -32768, 32767),
                5: self.AbsInfo(-32768, -32768, 32767),
                9: self.AbsInfo(0, 0, 255),
                10: self.AbsInfo(0, 0, 255),
            },
        )
        mapping = bridge.ControllerMapping(device)
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_BRAKE, 255), (bridge.EV_ABS, bridge.ABS_Z, 255))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_GAS, 255), (bridge.EV_ABS, bridge.ABS_RZ, 255))



    def test_split_buttons_and_axes_event_nodes_group_into_one_physical_gamepad(self):
        buttons = self.MappedFakeDevice(
            "Xbox Wireless Controller",
            {bridge.EV_KEY: [0x130, 0x131, 0x136, 0x137]},
            phys="usb-2/input0",
        )
        axes = self.MappedFakeDevice(
            "Xbox Wireless Controller",
            {bridge.EV_ABS: [0, 1, 3, 4]},
            {
                0: self.AbsInfo(512, 0, 1023),
                1: self.AbsInfo(512, 0, 1023),
                3: self.AbsInfo(512, 0, 1023),
                4: self.AbsInfo(512, 0, 1023),
            },
            phys="usb-2/input1",
        )
        self.assertTrue(bridge.is_gamepad_device(buttons))
        self.assertTrue(bridge.is_gamepad_device(axes))
        self.assertEqual(
            bridge.controller_group_key(buttons, "/dev/input/event7"),
            bridge.controller_group_key(axes, "/dev/input/event8"),
        )
        composite = bridge.CompositeInputDevice([buttons, axes])
        mapping = bridge.ControllerMapping(composite)
        self.assertEqual(mapping.map_event(bridge.EV_KEY, 0x130, 1), (bridge.EV_KEY, bridge.BTN_SOUTH, 1))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RX, 1023), (bridge.EV_ABS, bridge.ABS_RX, 32767))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RY, 0), (bridge.EV_ABS, bridge.ABS_RY, -32768))

    def test_devices_without_a_physical_hid_path_are_not_grouped_by_name(self):
        first = self.MappedFakeDevice("Xbox Wireless Controller", {bridge.EV_KEY: [0x130, 0x131]}, phys="")
        second = self.MappedFakeDevice("Xbox Wireless Controller", {bridge.EV_KEY: [0x130, 0x131]}, phys="")
        self.assertNotEqual(
            bridge.controller_group_key(first, "/dev/input/event7"),
            bridge.controller_group_key(second, "/dev/input/event8"),
        )

    def test_bridge_never_forwards_unmapped_motion_or_non_gamepad_event_types(self):
        virtual = FakeVirtualDevice()
        device = self.MappedFakeDevice(
            "Generic Gamepad",
            {bridge.EV_KEY: [0x130, 0x131], bridge.EV_ABS: [0, 1, 3, 4]},
        )
        mapping = bridge.ControllerMapping(device)
        self.assertFalse(bridge.forward_event(virtual, (bridge.EV_ABS, 40, 100), mapping))
        self.assertFalse(bridge.forward_event(virtual, (4, 4, 7), mapping))
        self.assertTrue(bridge.forward_event(virtual, (bridge.EV_ABS, bridge.ABS_RY, -32768), mapping))
        self.assertTrue(bridge.forward_event(virtual, (bridge.EV_SYN, bridge.SYN_REPORT, 0), mapping))
        self.assertEqual(virtual.events, [(bridge.EV_ABS, bridge.ABS_RY, -32768)])
        self.assertEqual(virtual.sync_count, 1)



class ControllerProfileAndRecoveryTests(unittest.TestCase):
    def test_detects_steam_input_virtual_xbox_pad_by_valve_virtual_hardware_id(self):
        steam_pad = self.StatefulDevice(
            "Microsoft X-Box 360 pad 0",
            {bridge.EV_KEY: [bridge.BTN_SOUTH, bridge.BTN_EAST],
             bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y, bridge.ABS_RX, bridge.ABS_RY]},
            vendor=0x28DE, product=0x11FF, driver_name="uinput",
            phys="",
        )
        physical_xbox = self.StatefulDevice(
            "Microsoft X-Box 360 Controller",
            {bridge.EV_KEY: [bridge.BTN_SOUTH, bridge.BTN_EAST],
             bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y]},
            vendor=0x045E, product=0x028E, driver_name="xpad",
        )
        self.assertTrue(bridge.is_steam_input_device(steam_pad))
        self.assertFalse(bridge.is_steam_input_device(physical_xbox))

    def test_steam_input_virtual_pad_suppresses_raw_rebridge_to_prevent_double_input(self):
        groups = {
            "xbox-usb": ["/dev/input/event1"],
            "dualshock-bluetooth": ["/dev/input/event4"],
        }
        self.assertEqual(bridge.select_bridge_groups(groups, steam_input_present=False), groups)
        self.assertEqual(bridge.select_bridge_groups(groups, steam_input_present=True), {})

    class Info:
        def __init__(self, vendor=0, product=0, bustype=3, version=1):
            self.vendor = vendor
            self.product = product
            self.bustype = bustype
            self.version = version

    class StatefulDevice(ControllerMappingRegressionTests.MappedFakeDevice):
        def __init__(self, name, capabilities, ranges=None, *, vendor=0, product=0,
                     bustype=3, uniq="", phys="usb-4/input0", path="/dev/input/event9",
                     driver_name=""):
            super().__init__(name, capabilities, ranges, phys)
            self.info = ControllerProfileAndRecoveryTests.Info(vendor, product, bustype)
            self.uniq = uniq
            self.path = path
            self.driver_name = driver_name
            self.pressed = set()

        def active_keys(self):
            return sorted(self.pressed)

    def test_xbox_360_kernel_aliases_are_converted_to_canonical_spatial_face_buttons(self):
        device = self.StatefulDevice(
            "Microsoft X-Box 360 pad",
            {bridge.EV_KEY: [bridge.BTN_SOUTH, bridge.BTN_EAST, bridge.BTN_NORTH, bridge.BTN_WEST],
             bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y, bridge.ABS_RX, bridge.ABS_RY,
                             bridge.ABS_Z, bridge.ABS_RZ]},
            {code: ControllerMappingRegressionTests.AbsInfo(0, 0, 255)
             for code in (bridge.ABS_Z, bridge.ABS_RZ)},
            vendor=0x045E, product=0x028E, driver_name="xpad",
        )

        profile = bridge.detect_controller_profile(device)
        mapping = bridge.ControllerMapping(device, profile=profile)

        self.assertEqual(profile.family, "xbox360")
        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_SOUTH, 1),
                         (bridge.EV_KEY, bridge.BTN_SOUTH, 1))
        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_EAST, 1),
                         (bridge.EV_KEY, bridge.BTN_EAST, 1))
        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_NORTH, 1),
                         (bridge.EV_KEY, bridge.BTN_WEST, 1))
        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_WEST, 1),
                         (bridge.EV_KEY, bridge.BTN_NORTH, 1))

    def test_dualshock_4_and_dualsense_keep_linux_playstation_face_positions(self):
        capabilities = {
            bridge.EV_KEY: [bridge.BTN_SOUTH, bridge.BTN_EAST, bridge.BTN_WEST,
                            bridge.BTN_NORTH, bridge.BTN_TL2, bridge.BTN_TR2],
            bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y, bridge.ABS_RX, bridge.ABS_RY,
                            bridge.ABS_Z, bridge.ABS_RZ, bridge.ABS_HAT0X, bridge.ABS_HAT0Y],
        }
        for product, expected in ((0x05C4, "dualshock4"), (0x0CE6, "dualsense")):
            with self.subTest(product=hex(product)):
                device = self.StatefulDevice(
                    "Sony Interactive Entertainment Wireless Controller",
                    capabilities,
                    {bridge.ABS_Z: ControllerMappingRegressionTests.AbsInfo(0, 0, 255),
                     bridge.ABS_RZ: ControllerMappingRegressionTests.AbsInfo(0, 0, 255)},
                    vendor=0x054C, product=product, driver_name="hid-playstation",
                )
                profile = bridge.detect_controller_profile(device)
                mapping = bridge.ControllerMapping(device, profile=profile)
                self.assertEqual(profile.family, expected)
                for code in (bridge.BTN_SOUTH, bridge.BTN_EAST, bridge.BTN_WEST, bridge.BTN_NORTH):
                    self.assertEqual(mapping.map_event(bridge.EV_KEY, code, 1),
                                     (bridge.EV_KEY, code, 1))
                self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_Z, 255),
                                 (bridge.EV_ABS, bridge.ABS_Z, 255))
                self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_RZ, 255),
                                 (bridge.EV_ABS, bridge.ABS_RZ, 255))

    def test_controller_fingerprint_is_stable_across_event_nodes_and_hides_serial(self):
        first = self.StatefulDevice("DualSense", {bridge.EV_KEY: [bridge.BTN_SOUTH]},
                                    vendor=0x054C, product=0x0CE6,
                                    uniq="AA:BB:CC:DD:EE:FF", path="/dev/input/event4")
        second = self.StatefulDevice("DualSense", {bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y]},
                                     vendor=0x054C, product=0x0CE6,
                                     uniq="AA:BB:CC:DD:EE:FF", path="/dev/input/event8")
        fingerprint = bridge.controller_fingerprint(first)
        self.assertEqual(fingerprint, bridge.controller_fingerprint(second))
        self.assertRegex(fingerprint, r"^[a-f0-9]{16}$")
        self.assertNotIn("AA:BB:CC:DD:EE:FF", fingerprint)

    def test_controller_fingerprint_normalizes_split_input_collection_paths_without_serial(self):
        first = self.StatefulDevice(
            "DualSense", {bridge.EV_KEY: [bridge.BTN_SOUTH]},
            vendor=0x054C, product=0x0CE6, phys="usb-4/1-2:1.0/input0",
        )
        second = self.StatefulDevice(
            "DualSense", {bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y]},
            vendor=0x054C, product=0x0CE6, phys="usb-4/1-2:1.0/input1",
        )
        self.assertEqual(
            bridge.controller_fingerprint(first),
            bridge.controller_fingerprint(second),
        )

    def test_per_controller_profile_override_can_remap_buttons_and_set_deadzone(self):
        device = self.StatefulDevice(
            "DualSense", {bridge.EV_KEY: [bridge.BTN_SOUTH, bridge.BTN_EAST],
                          bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y]},
            vendor=0x054C, product=0x0CE6, uniq="SERIAL-DS5",
        )
        fingerprint = bridge.controller_fingerprint(device)
        config = {
            "version": 1,
            "controllers": {
                fingerprint: {
                    "button_map": {str(bridge.BTN_SOUTH): bridge.BTN_EAST},
                    "deadzone": 0.12,
                    "invert_axes": [bridge.ABS_Y],
                }
            },
        }

        mapping = bridge.ControllerMapping(device, profile_config=config)

        self.assertEqual(mapping.map_event(bridge.EV_KEY, bridge.BTN_SOUTH, 1),
                         (bridge.EV_KEY, bridge.BTN_EAST, 1))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_Y, 32767),
                         (bridge.EV_ABS, bridge.ABS_Y, -32767))
        self.assertEqual(mapping.map_event(bridge.EV_ABS, bridge.ABS_X, 1000),
                         (bridge.EV_ABS, bridge.ABS_X, 0))
        self.assertEqual(mapping.profile_overrides["deadzone"], 0.12)

    def test_invalid_profile_config_is_rejected_instead_of_partially_applying_controls(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "profiles.json"
            path.write_text('{"version": 2, "controllers": {}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "version"):
                bridge.load_profile_config(path)

    def test_virtual_gamepad_is_primed_with_current_pressed_buttons_and_axis_positions(self):
        device = self.StatefulDevice(
            "DualSense", {bridge.EV_KEY: [bridge.BTN_SOUTH],
                          bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y, bridge.ABS_Z, bridge.ABS_RZ]},
            {bridge.ABS_X: ControllerMappingRegressionTests.AbsInfo(32767, -32768, 32767),
             bridge.ABS_Y: ControllerMappingRegressionTests.AbsInfo(-32768, -32768, 32767),
             bridge.ABS_Z: ControllerMappingRegressionTests.AbsInfo(128, 0, 255),
             bridge.ABS_RZ: ControllerMappingRegressionTests.AbsInfo(0, 0, 255)},
            vendor=0x054C, product=0x0CE6,
        )
        device.pressed.add(bridge.BTN_SOUTH)
        virtual = FakeVirtualDevice()
        mapping = bridge.ControllerMapping(device)
        forwarder = bridge.DeviceEventForwarder(device, virtual, mapping)

        forwarder.prime()

        self.assertIn((bridge.EV_KEY, bridge.BTN_SOUTH, 1), virtual.events)
        self.assertIn((bridge.EV_ABS, bridge.ABS_X, 32767), virtual.events)
        self.assertIn((bridge.EV_ABS, bridge.ABS_Y, -32768), virtual.events)
        self.assertIn((bridge.EV_ABS, bridge.ABS_Z, 128), virtual.events)
        self.assertEqual(virtual.sync_count, 1)

    def test_syn_dropped_resynchronizes_released_buttons_and_current_axis_values(self):
        device = self.StatefulDevice(
            "Xbox 360 Controller", {bridge.EV_KEY: [bridge.BTN_SOUTH],
                                    bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y]},
            {bridge.ABS_X: ControllerMappingRegressionTests.AbsInfo(32767, -32768, 32767),
             bridge.ABS_Y: ControllerMappingRegressionTests.AbsInfo(0, -32768, 32767)},
            vendor=0x045E, product=0x028E, driver_name="xpad",
        )
        device.pressed.add(bridge.BTN_SOUTH)
        virtual = FakeVirtualDevice()
        mapping = bridge.ControllerMapping(device)
        forwarder = bridge.DeviceEventForwarder(device, virtual, mapping)
        forwarder.prime()
        device.pressed.clear()
        device._ranges[bridge.ABS_X] = ControllerMappingRegressionTests.AbsInfo(-32768, -32768, 32767)

        forwarder.process((bridge.EV_SYN, bridge.SYN_DROPPED, 0))
        forwarder.process((bridge.EV_KEY, bridge.BTN_SOUTH, 1))
        forwarder.process((bridge.EV_SYN, bridge.SYN_REPORT, 0))

        self.assertIn((bridge.EV_KEY, bridge.BTN_SOUTH, 0), virtual.events)
        self.assertIn((bridge.EV_ABS, bridge.ABS_X, -32768), virtual.events)
        self.assertEqual(virtual.sync_count, 2)

    def test_auxiliary_sensor_event_node_is_not_accepted_as_a_gamepad(self):
        sensor = self.StatefulDevice(
            "Sony DualSense Motion Sensors",
            {bridge.EV_ABS: [bridge.ABS_X, bridge.ABS_Y, bridge.ABS_RX, bridge.ABS_RY]},
            vendor=0x054C, product=0x0CE6,
        )
        self.assertFalse(bridge.is_gamepad_device(sensor))




if __name__ == "__main__":
    unittest.main()
