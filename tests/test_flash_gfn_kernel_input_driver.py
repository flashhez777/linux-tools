#!/usr/bin/env python3
"""Contract tests for the FLASH kernel-resident GeForce NOW input mapper."""

from pathlib import Path
import json
import re
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "drivers" / "flash-gfn-input"
SOURCE = DRIVER / "flash_gfn_input.c"
MAKEFILE = DRIVER / "Makefile"
DKMS = DRIVER / "dkms.conf"
INSTALLER = ROOT / "install-flash-geforce-now-controller-bridge.sh"
PROFILE_HELPER = ROOT / "flash_gfn_input_profiles.py"
import sys
sys.path.insert(0, str(ROOT))
import flash_gfn_input_profiles as profiles
PROFILE_SERVICE = ROOT / "systemd" / "flash-gfn-input-profiles.service"
UDEV_RULE = ROOT / "udev" / "72-flash-gfn-input.rules"


class FlashGfnKernelProfileManagerTests(unittest.TestCase):
    def test_deadzone_normalizer_accepts_fractional_and_percentage_forms(self):
        self.assertEqual(profiles.deadzone_percent(0.12), 12)
        self.assertEqual(profiles.deadzone_percent(0.08), 8)
        self.assertEqual(profiles.deadzone_percent(12), 12)
        self.assertEqual(profiles.deadzone_percent(0.0), 0)
        with self.assertRaisesRegex(ValueError, "between 0 and 25"):
            profiles.deadzone_percent(0.30)
    def make_device(self, root: Path, input_name: str, profile_id: str, family: str):
        device = root / input_name
        device.mkdir(parents=True)
        (device / "name").write_text("FLASH GeForce NOW Kernel Gamepad\n", encoding="utf-8")
        (device / "flash_profile_id").write_text(profile_id + "\n", encoding="ascii")
        (device / "flash_profile").write_text(family + "\n", encoding="ascii")
        for attribute in ("flash_deadzone", "flash_button_map", "flash_axis_map", "flash_invert_axes"):
            (device / attribute).write_text("\n", encoding="ascii")
        return device

    def test_discovers_only_flash_kernel_virtual_gamepads(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_device(root, "input4", "0123456789abcdef", "dualsense")
            other = root / "input5"
            other.mkdir()
            (other / "name").write_text("Physical DualSense\n", encoding="utf-8")
            found = profiles.list_kernel_gamepads(root)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["profile_id"], "0123456789abcdef")
        self.assertEqual(found[0]["profile"], "dualsense")

    def test_applies_per_device_button_axis_deadzone_and_inversion_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = self.make_device(root, "input6", "0123456789abcdef", "dualsense")
            config = {
                "version": 1,
                "controllers": {
                    "0123456789abcdef": {
                        "deadzone": 0.12,
                        "button_map": {"304": 305},
                        "axis_map": {"0": 3},
                        "invert_axes": [1],
                    }
                },
            }
            result = profiles.apply_profiles(config, root=root)
            self.assertEqual((device / "flash_deadzone").read_text().strip(), "12")
            self.assertEqual((device / "flash_button_map").read_text().strip(), "304:305")
            self.assertEqual((device / "flash_axis_map").read_text().strip(), "0:3")
            self.assertEqual((device / "flash_invert_axes").read_text().strip(), "1")
        self.assertEqual(len(result), 1)
        self.assertIn("applied", result[0])

    def test_removing_saved_profile_resets_kernel_controls_to_family_defaults(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = self.make_device(root, "input7", "fedcba9876543210", "xbox360")
            config = {"version": 1, "controllers": {}}
            profiles.apply_profiles(config, root=root)
            self.assertEqual((device / "flash_deadzone").read_text().strip(), "3")
            self.assertEqual((device / "flash_button_map").read_text().strip(), "")
            self.assertEqual((device / "flash_axis_map").read_text().strip(), "")
            self.assertEqual((device / "flash_invert_axes").read_text().strip(), "")

    def test_profile_file_rejects_colliding_button_and_axis_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.json"
            path.write_text(json.dumps({
                "version": 1,
                "controllers": {
                    "0123456789abcdef": {
                        "button_map": {"304": 305, "306": 305}
                    }
                }
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "button_map targets must be unique"):
                profiles.load_config(path)
            path.write_text(json.dumps({
                "version": 1,
                "controllers": {
                    "0123456789abcdef": {
                        "axis_map": {"0": 3, "1": 3}
                    }
                }
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "axis_map targets must be unique"):
                profiles.load_config(path)

    def test_failed_sysfs_profile_write_rolls_back_prior_attribute_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = self.make_device(root, "input8", "0123456789abcdef", "dualsense")
            config = {
                "version": 1,
                "controllers": {
                    "0123456789abcdef": {
                        "deadzone": 0.12,
                        "button_map": {"304": 305},
                        "axis_map": {"0": 3},
                        "invert_axes": [1],
                    }
                },
            }
            real_write = profiles.write_attribute

            def fail_on_axis(device_dir, name, value):
                if name == "flash_axis_map":
                    raise OSError("synthetic sysfs failure")
                real_write(device_dir, name, value)

            with patch.object(profiles, "write_attribute", side_effect=fail_on_axis):
                messages = profiles.apply_profiles(config, root=root)

            self.assertEqual((device / "flash_deadzone").read_text().strip(), "")
            self.assertEqual((device / "flash_button_map").read_text().strip(), "")
            self.assertEqual((device / "flash_axis_map").read_text().strip(), "")
            self.assertTrue(any("not applied atomically" in item for item in messages))

    def test_profile_is_reapplied_if_same_sysfs_path_is_recreated(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            device = self.make_device(root, "input9", "0123456789abcdef", "xbox360")
            config = {
                "version": 1,
                "controllers": {
                    "0123456789abcdef": {
                        "deadzone": 0.08,
                        "button_map": {"304": 305},
                        "axis_map": {},
                        "invert_axes": [],
                    }
                },
            }
            cache = {}
            profiles.apply_profiles(config, root=root, applied=cache)
            self.assertEqual((device / "flash_deadzone").read_text().strip(), "8")
            # A hot-unplug/replug can reuse inputN; kernel defaults then differ
            # even though the same profile ID and sysfs path have returned.
            (device / "flash_deadzone").write_text("3\n", encoding="ascii")
            profiles.apply_profiles(config, root=root, applied=cache)
            self.assertEqual((device / "flash_deadzone").read_text().strip(), "8")

    def test_profile_file_rejects_bad_identity_and_out_of_range_deadzone(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "profiles.json"
            path.write_text(json.dumps({
                "version": 1,
                "controllers": {"not-a-profile-id": {"deadzone": 0.1}},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "profile ID"):
                profiles.load_config(path)
            path.write_text(json.dumps({
                "version": 1,
                "controllers": {"0123456789abcdef": {"deadzone": 0.9}},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "deadzone"):
                profiles.load_config(path)


class FlashGfnKernelInputDriverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")

    def test_joydev_button_order_matches_chromium_xinput_style_mapper(self):
        start = self.source.index("static void flash_setup_virtual_capabilities")
        end = self.source.index("static void flash_free_state", start)
        capabilities = self.source[start:end]
        ordered = (
            "BTN_SOUTH", "BTN_EAST", "BTN_NORTH", "BTN_WEST",
            "BTN_TL", "BTN_TR", "BTN_SELECT", "BTN_START",
            "BTN_MODE", "BTN_THUMBL", "BTN_THUMBR",
        )
        offsets = [capabilities.index(f"input_set_capability(virtual, EV_KEY, {name})")
                   for name in ordered]
        self.assertEqual(offsets, sorted(offsets))
        self.assertNotIn("BTN_TL2", capabilities)
        self.assertNotIn("BTN_TR2", capabilities)
        self.assertNotIn("BTN_DPAD_UP", capabilities)
        self.assertNotIn("BTN_DPAD_DOWN", capabilities)
        self.assertNotIn("BTN_DPAD_LEFT", capabilities)
        self.assertNotIn("BTN_DPAD_RIGHT", capabilities)
        axis_order = ("ABS_X", "ABS_Y", "ABS_Z", "ABS_RX", "ABS_RY", "ABS_RZ", "ABS_HAT0X", "ABS_HAT0Y")
        axis_offsets = [capabilities.index(f"input_set_abs_params(virtual, {name}") for name in axis_order]
        self.assertEqual(axis_offsets, sorted(axis_offsets))

    def test_digital_dpad_is_synthesized_as_hat_axes_without_shifting_joydev_buttons(self):
        self.assertIn("static bool flash_is_dpad_button", self.source)
        self.assertIn("static void flash_report_dpad_button", self.source)
        self.assertIn("input_report_abs(state->virtual, ABS_HAT0X", self.source)
        self.assertIn("input_report_abs(state->virtual, ABS_HAT0Y", self.source)
        self.assertIn("state->dpad_state", self.source)
        self.assertIn("flash_has_axis(state->source, ABS_HAT0X)", self.source)

    def test_chromium_linux_joydev_is_loaded_and_persisted_by_installer(self):
        self.assertIn('sudo modprobe joydev', self.installer)
        self.assertIn('printf \'%s\\n%s\\n\' "$MODULE_NAME" "joydev"', self.installer)
        self.assertIn("CONFIG_INPUT_JOYDEV", self.installer)
        self.assertIn("grep -Fq 'joydev' /proc/bus/input/handlers", self.installer)

    def test_active_desktop_seat_gets_access_to_event_and_joydev_nodes(self):
        rules = UDEV_RULE.read_text(encoding="utf-8")
        self.assertIn('KERNEL=="event*"', rules)
        self.assertIn('KERNEL=="js*"', rules)
        self.assertGreaterEqual(rules.count('TAG+="uaccess"'), 2)
        self.assertNotIn('GROUP="input"', rules)
        self.assertNotIn('MODE="0666"', rules)


    def _function_body(self, signature):
        start = self.source.index(signature)
        opening = self.source.index("{", start)
        depth = 0
        for index in range(opening, len(self.source)):
            if self.source[index] == "{":
                depth += 1
            elif self.source[index] == "}":
                depth -= 1
                if depth == 0:
                    return self.source[start:index + 1]
        self.fail(f"Unclosed function body: {signature}")

    def test_is_a_dedicated_linux_input_handler_with_a_virtual_gamepad(self):
        for marker in (
            "struct input_handler",
            "input_register_handler",
            "input_unregister_handler",
            "input_register_device",
            "input_unregister_device",
            "input_grab_device",
            "input_release_device",
            "input_open_device",
            "input_close_device",
            "input_report_key",
            "input_report_abs",
            "input_sync",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_emulates_browser_friendly_xbox_360_identity(self):
        self.assertIn("0x045e", self.source.lower())
        self.assertIn("0x028e", self.source.lower())
        self.assertIn("FLASH GeForce NOW Kernel Gamepad", self.source)
        for marker in ("ABS_X", "ABS_Y", "ABS_RX", "ABS_RY", "ABS_Z", "ABS_RZ",
                       "ABS_HAT0X", "ABS_HAT0Y", "BTN_SOUTH", "BTN_EAST",
                       "BTN_WEST", "BTN_NORTH", "BTN_TL", "BTN_TR",
                       "BTN_SELECT", "BTN_START", "BTN_MODE", "BTN_THUMBL", "BTN_THUMBR"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_detects_xbox_360_dualshock4_and_dualsense_profiles(self):
        for marker in (
            "flash_profile_xbox360",
            "flash_profile_dualshock4",
            "flash_profile_dualsense",
            "0x054c",
            "0x05c4",
            "0x09cc",
            "0x0ce6",
            "0x0df2",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source.lower())

    def test_trigger_inversion_preserves_full_analog_range_instead_of_clamping_to_zero(self):
        start = self.source.index("static void flash_report_axis")
        end = self.source.index("static void __flash_resync_virtual_state_locked", start)
        mapping = self.source[start:end]
        self.assertIn("if (kind == FLASH_AXIS_TRIGGER)", mapping)
        self.assertIn("result = 255 - result", mapping)
        self.assertIn("result = -result", mapping)

    def test_right_stick_and_both_analog_triggers_are_mapped_together(self):
        start = self.source.index("static void flash_build_default_axes")
        end = self.source.index("static bool flash_supported_button", start)
        mapping = self.source[start:end]
        self.assertIn("flash_has_axis(source, ABS_RX)", mapping)
        self.assertIn("flash_set_axis(state, ABS_RX, ABS_RX, FLASH_AXIS_STICK)", mapping)
        self.assertIn("flash_set_axis(state, ABS_RY, ABS_RY, FLASH_AXIS_STICK)", mapping)
        self.assertIn("flash_set_axis(state, ABS_Z, ABS_Z, FLASH_AXIS_TRIGGER)", mapping)
        self.assertIn("flash_set_axis(state, ABS_RZ, ABS_RZ, FLASH_AXIS_TRIGGER)", mapping)
        self.assertIn("independently of the right-stick pair", mapping)

    def test_face_button_mapping_preserves_xpad_and_normalizes_sony_to_joydev_order(self):
        start = self.source.index("static unsigned int flash_default_button_target")
        end = self.source.index("static void flash_report_button", start)
        mapping = self.source[start:end]
        self.assertIn("FLASH_PROFILE_DUALSHOCK4", mapping)
        self.assertIn("FLASH_PROFILE_DUALSENSE", mapping)
        self.assertIn("MapperXInputStyleGamepad consumes joydev button", mapping)
        self.assertIn("xpad already emits physical Xbox X on BTN_NORTH", mapping)
        self.assertIn("hid-playstation reports Square", mapping)
        self.assertIn("source_code == BTN_NORTH", mapping)
        self.assertIn("return BTN_WEST", mapping)
        self.assertIn("source_code == BTN_WEST", mapping)
        self.assertIn("return BTN_NORTH", mapping)
        self.assertNotIn("FLASH_PROFILE_XBOX360", mapping)

    def test_live_profile_writes_clear_and_replay_held_virtual_input_state(self):
        self.assertIn("static void __flash_resync_virtual_state_locked", self.source)
        self.assertIn("lockdep_assert_held(&state->source->event_lock)", self.source)
        self.assertIn("input_report_key(state->virtual, code, 0)", self.source)
        self.assertIn("input_report_abs(state->virtual, code, 0)", self.source)
        self.assertIn("flash_report_button(state, code, 1)", self.source)
        self.assertIn("flash_report_axis(state, code, axis_values[code])", self.source)
        self.assertGreaterEqual(self.source.count("flash_resync_virtual_state(state);"), 4)

    def test_virtual_device_state_is_published_before_deferred_registration(self):
        connect = self._function_body("static int flash_gfn_connect")
        register = self._function_body("static void flash_gfn_register_work")
        self.assertIn("state->virtual = virtual", connect)
        self.assertIn("INIT_WORK(&state->register_work", connect)
        self.assertIn("queue_work(flash_gfn_wq", connect)
        self.assertNotRegex(connect, r"(?m)^\s*input_register_device\s*\(")
        self.assertLess(register.index("state->virtual"),
                        register.index("input_register_device"))
        self.assertIn("WRITE_ONCE(state->ready, true)", register)
        self.assertIn("state->virtual = NULL", register)

    def test_cleanup_drains_event_callbacks_before_unregistering_virtual_device(self):
        cleanup = self._function_body("static void flash_gfn_cleanup_work")
        self.assertIn("WRITE_ONCE(state->ready, false)", cleanup)
        self.assertLess(cleanup.index("spin_lock_irqsave(&state->source->event_lock"),
                        cleanup.index("input_unregister_device(virtual)"))
        self.assertLess(cleanup.index("input_unregister_device(virtual)"),
                        cleanup.index("state->virtual = NULL"))
        self.assertLess(cleanup.index("state->virtual = NULL"),
                        cleanup.index("put_device(&state->source->dev)"))

    def test_input_device_registration_and_teardown_are_deferred_outside_input_mutex(self):
        connect = self._function_body("static int flash_gfn_connect")
        disconnect = self._function_body("static void flash_gfn_disconnect")
        register = self._function_body("static void flash_gfn_register_work")
        cleanup = self._function_body("static void flash_gfn_cleanup_work")
        self.assertNotRegex(connect, r"(?m)^\s*input_register_device\s*\(")
        self.assertNotRegex(disconnect, r"(?m)^\s*input_unregister_device\s*\(")
        self.assertIn("queue_work(flash_gfn_wq", disconnect)
        self.assertRegex(register, r"(?m)^\s*(?:error\s*=\s*)?input_register_device\s*\(")
        self.assertRegex(cleanup, r"(?m)^\s*input_unregister_device\s*\(")
        self.assertRegex(cleanup, r"(?m)^\s*input_free_device\s*\(")
        self.assertIn("alloc_ordered_workqueue", self.source)
        self.assertIn("flush_workqueue(flash_gfn_wq)", self.source)
        self.assertIn("get_device(&source->dev)", connect)
        self.assertIn("put_device(&state->source->dev)", cleanup)

    def test_startup_snapshot_is_reported_before_source_event_lock_is_released(self):
        start = self.source.index("static void __flash_resync_virtual_state_locked")
        end = self.source.index("static void flash_resync_virtual_state", start)
        locked = self.source[start:end]
        self.assertIn("lockdep_assert_held(&state->source->event_lock)", locked)
        self.assertLess(locked.index("bitmap_copy"), locked.index("flash_report_button"))
        self.assertLess(locked.index("flash_report_axis"), locked.index("input_sync(state->virtual)"))

        wrapper_start = end
        wrapper_end = self.source.index("static void flash_prime_virtual_state", wrapper_start)
        wrapper = self.source[wrapper_start:wrapper_end]
        self.assertLess(wrapper.index("spin_lock_irqsave"), wrapper.index("__flash_resync_virtual_state_locked"))
        self.assertLess(wrapper.index("__flash_resync_virtual_state_locked"), wrapper.index("spin_unlock_irqrestore"))

    def test_custom_map_targets_must_be_unique_and_supported_by_virtual_device(self):
        self.assertIn("bitmap_zero(output_targets, KEY_CNT)", self.source)
        self.assertIn("test_bit(mapped_target, output_targets)", self.source)
        self.assertIn("bitmap_zero(output_axes, ABS_CNT)", self.source)
        self.assertIn("test_bit(target, output_axes)", self.source)
        self.assertIn("test_bit(target, state->virtual->keybit)", self.source)
        self.assertIn("test_bit(target, state->virtual->absbit)", self.source)

    def test_profile_controls_are_kernel_sysfs_attributes(self):
        for marker in (
            "flash_profile",
            "flash_profile_id",
            "flash_deadzone",
            "flash_button_map",
            "flash_axis_map",
            "flash_invert_axes",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.source)

    def test_kernel_event_path_is_non_sleeping_and_uses_per_device_locking(self):
        self.assertIn("spin_lock", self.source)
        self.assertIn("spin_unlock", self.source)
        self.assertIn("flash_gfn_event", self.source)
        self.assertNotIn("msleep(", self.source)
        self.assertNotIn("schedule_work(", self.source)
        self.assertNotIn("copy_from_user(", self.source)

    def test_profile_id_does_not_export_device_serial(self):
        self.assertIn("flash_profile_hash", self.source)
        self.assertIn("uniq", self.source)
        self.assertIn("profile_id", self.source)
        self.assertNotIn("seq_printf", self.source)

    def test_dkms_package_metadata_and_build_files_are_present(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        dkms = DKMS.read_text(encoding="utf-8")
        self.assertIn("obj-m += flash_gfn_input.o", makefile)
        self.assertIn('PACKAGE_NAME="flash-gfn-input"', dkms)
        self.assertIn('BUILT_MODULE_NAME[0]="flash_gfn_input"', dkms)
        self.assertIn('AUTOINSTALL="yes"', dkms)

    def test_profile_daemon_applies_persistent_per_controller_keybinds(self):
        helper = PROFILE_HELPER.read_text(encoding="utf-8")
        service = PROFILE_SERVICE.read_text(encoding="utf-8")
        self.assertIn("flash_profile_id", helper)
        self.assertIn("flash_button_map", helper)
        self.assertIn("flash_axis_map", helper)
        self.assertIn("flash_deadzone", helper)
        self.assertIn("flash_invert_axes", helper)
        self.assertIn("profiles.json", helper)
        self.assertIn("Restart=always", service)

    def test_only_virtual_gamepad_receives_active_seat_access(self):
        rule = UDEV_RULE.read_text(encoding="utf-8")
        self.assertIn('ATTRS{name}=="FLASH GeForce NOW Kernel Gamepad"', rule)
        self.assertIn('TAG+="uaccess"', rule)
        self.assertNotIn('GROUP="input"', rule)

    def test_installer_builds_and_loads_dkms_without_disabling_secure_boot(self):
        for marker in (
            'DRIVER_NAME="flash-gfn-input"',
            'sudo dkms add -m "$driver_name"',
            'sudo dkms build -m "$driver_name" -v "$driver_version" -k "$kernel_release"',
            'sudo dkms install -m "$driver_name" -v "$driver_version" -k "$kernel_release"',
            'sudo modprobe "$module_name"',
            'MODULE_NAME="flash_gfn_input"',
            "flash-gfn-input.conf",
            "mok",
            "Secure Boot",
            "flash-gfn-input-profiles.service",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker.lower(), self.installer.lower())
        self.assertNotIn("mokutil --disable-validation", self.installer.lower())
        self.assertNotIn("module.sig_enforce=0", self.installer.lower())
        self.assertNotIn("mokutil --import", self.installer.lower())

    def test_legacy_userspace_grabber_is_not_started_alongside_kernel_driver(self):
        self.assertIn("flash-geforce-now-controller-bridge.service", self.installer)
        self.assertIn("disable --now", self.installer)
        self.assertIn("refusing to run both", self.installer.lower())


if __name__ == "__main__":
    unittest.main()
