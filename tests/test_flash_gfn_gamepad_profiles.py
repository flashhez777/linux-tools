from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import flash_gfn_gamepad_profiles as profiles


class KernelGamepadProfilePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = self.root / "profiles.json"
        self.sysfs = self.root / "sys/class/input"
        self.pad17 = self.sysfs / "input17" / "flash_gfn"
        self.pad18 = self.sysfs / "input18" / "flash_gfn"
        for pad, identity, family in (
            (self.pad17, "0123456789abcdef", "dualsense"),
            (self.pad18, "fedcba9876543210", "xbox360-xpad"),
        ):
            pad.mkdir(parents=True)
            (pad / "profile_id").write_text(identity, encoding="utf-8")
            (pad / "profile").write_text(family, encoding="utf-8")
            (pad / "deadzone").write_text("1966", encoding="utf-8")
            (pad / "invert_axes").write_text("0", encoding="utf-8")
            (pad / "button_map").write_text("default", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def write_config(self, value):
        self.config.write_text(json.dumps(value), encoding="utf-8")

    def test_apply_all_persists_per_controller_deadzone_axis_and_button_map(self):
        self.write_config({
            "version": 1,
            "controllers": {
                "0123456789abcdef": {
                    "deadzone": 1200,
                    "invert_axes": 10,
                    "button_map": {"304": 305, "305": 304},
                }
            },
        })

        result = profiles.apply_all_profiles(config_path=self.config, sysfs_root=self.sysfs)

        self.assertEqual(result.applied, 1)
        self.assertEqual(result.skipped, 1)
        self.assertEqual((self.pad17 / "deadzone").read_text(), "1200")
        self.assertEqual((self.pad17 / "invert_axes").read_text(), "10")
        self.assertEqual((self.pad17 / "button_map").read_text(), "304:305 305:304")
        self.assertEqual((self.pad18 / "deadzone").read_text(), "1966")
        self.assertEqual((self.pad18 / "button_map").read_text(), "default")

    def test_profile_is_applied_to_one_hotplugged_device_directory(self):
        self.write_config({
            "version": 1,
            "controllers": {
                "fedcba9876543210": {
                    "deadzone": 4096,
                    "invert_axes": 2,
                    "button_map": {},
                }
            },
        })

        result = profiles.apply_device_profile(
            self.pad18.parent,
            config_path=self.config,
        )

        self.assertTrue(result)
        self.assertEqual((self.pad18 / "deadzone").read_text(), "4096")
        self.assertEqual((self.pad18 / "invert_axes").read_text(), "2")
        self.assertEqual((self.pad18 / "button_map").read_text(), "default")
        self.assertEqual((self.pad17 / "deadzone").read_text(), "1966")

    def test_missing_profile_config_leaves_kernel_defaults_unchanged(self):
        result = profiles.apply_all_profiles(config_path=self.root / "missing.json", sysfs_root=self.sysfs)
        self.assertEqual(result.applied, 0)
        self.assertEqual(result.skipped, 2)
        self.assertEqual((self.pad17 / "deadzone").read_text(), "1966")

    def test_rejects_bad_profile_id_and_out_of_range_values(self):
        with self.assertRaisesRegex(ValueError, "profile ID"):
            profiles.validate_config({"version": 1, "controllers": {"not-an-id": {}}})
        with self.assertRaisesRegex(ValueError, "deadzone"):
            profiles.validate_config({
                "version": 1,
                "controllers": {"0123456789abcdef": {"deadzone": 9000}},
            })
        with self.assertRaisesRegex(ValueError, "invert_axes"):
            profiles.validate_config({
                "version": 1,
                "controllers": {"0123456789abcdef": {"invert_axes": 32}},
            })

    def test_rejects_arbitrary_or_non_gamepad_button_targets(self):
        with self.assertRaisesRegex(ValueError, "button"):
            profiles.validate_config({
                "version": 1,
                "controllers": {"0123456789abcdef": {"button_map": {"304": 1}}},
            })
        with self.assertRaisesRegex(ValueError, "button"):
            profiles.validate_config({
                "version": 1,
                "controllers": {"0123456789abcdef": {"button_map": {"999999": 304}}},
            })

    def test_refuses_symlinked_config_and_sysfs_profile_directories(self):
        target = self.root / "real.json"
        target.write_text('{"version":1,"controllers":{}}', encoding="utf-8")
        link = self.root / "linked.json"
        link.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            profiles.load_config(link)

        evil = self.root / "outside"
        evil.mkdir()
        (evil / "profile_id").write_text("0123456789abcdef", encoding="utf-8")
        bad = self.sysfs / "input99" / "flash_gfn"
        bad.parent.mkdir()
        bad.symlink_to(evil, target_is_directory=True)
        self.write_config({
            "version": 1,
            "controllers": {"aaaaaaaaaaaaaaaa": {"deadzone": 100}},
        })
        result = profiles.apply_all_profiles(config_path=self.config, sysfs_root=self.sysfs)
        self.assertEqual(result.applied, 0)
        self.assertFalse((evil / "deadzone").exists())

    def test_rejects_duplicate_or_unsupported_profile_fields(self):
        with self.assertRaisesRegex(ValueError, "unsupported"):
            profiles.validate_config({
                "version": 1,
                "controllers": {"0123456789abcdef": {"command": "touch /tmp/pwned"}},
            })

    def test_formats_kernel_button_mappings_in_decimal_evdev_codes(self):
        self.assertEqual(
            profiles.format_button_map({"305": 304, "304": 305}),
            "304:305 305:304",
        )
        self.assertEqual(profiles.format_button_map({}), "default")


if __name__ == "__main__":
    unittest.main()
