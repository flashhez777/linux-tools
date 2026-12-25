from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER_DIR = ROOT / "drivers" / "flash-gfn-gamepad"
HARNESS = DRIVER_DIR / "tests" / "mapping_test.c"


class KernelGamepadMappingTests(unittest.TestCase):
    def test_kernel_mapping_primitives_compile_and_pass_host_side_regressions(self):
        compiler = shutil.which("cc") or shutil.which("gcc")
        self.assertIsNotNone(compiler, "C compiler required for pure mapping tests")
        with tempfile.TemporaryDirectory(prefix="flash-gfn-map-") as temp:
            binary = Path(temp) / "mapping_test"
            compile_result = subprocess.run(
                [
                    compiler,
                    "-std=c11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-pedantic",
                    str(HARNESS),
                    "-o",
                    str(binary),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                compile_result.returncode,
                0,
                msg=compile_result.stdout + compile_result.stderr,
            )
            result = subprocess.run(
                [str(binary)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            self.assertIn("mapping tests: PASS", result.stdout)

    def test_kernel_driver_uses_the_xpad_bus_driver_identity_for_third_party_xbox_pads(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        self.assertIn('strcmp(device->driver->name, "xpad")', source)
        self.assertIn("pad->xpad_compat = flash_gfn_source_uses_xpad(source)", source)
        self.assertIn("BTN_NORTH", source)
        self.assertIn("BTN_WEST", source)

    def test_kernel_driver_primes_virtual_controls_when_attaching_to_a_held_controller(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        self.assertIn("flash_gfn_sync_initial_state(pad)", source)
        self.assertIn("test_bit(code, source->key)", source)
        self.assertIn("source->absinfo[code].value", source)

    def test_profile_controls_are_initialized_before_sysfs_device_registration(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        connect = source.split("static int flash_gfn_connect(", 1)[1]
        self.assertLess(connect.index("pad->handle.dev = source"), connect.index("input_register_device(virtual_dev)"))
        self.assertLess(connect.index("pad->profile_id = flash_gfn_hash_identity(source)"), connect.index("input_register_device(virtual_dev)"))
        self.assertIn("virtual_dev->dev.groups = flash_gfn_pad_groups", source)

    def test_driver_is_an_input_handler_with_a_virtual_browser_gamepad(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        self.assertIn("input_register_handler", source)
        self.assertIn("input_grab_device", source)
        self.assertIn("input_allocate_device", source)
        self.assertIn("input_register_device", source)
        self.assertIn("XBOX360_VENDOR", source)
        self.assertIn("XBOX360_PRODUCT", source)
        self.assertIn("BUS_USB", source)
        self.assertIn("EV_ABS", source)
        self.assertIn("EV_KEY", source)

    def test_driver_exports_per_device_profile_controls_and_skips_its_own_outputs(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        for token in ("deadzone", "button_map", "invert_axes", "profile", "profile_id", "flash_gfn_hash_identity"):
            self.assertIn(token, source)
        self.assertIn("FLASH_GFN_GAMEPAD_PHYS", source)
        self.assertIn("input_unregister_device", source)
        self.assertIn("input_release_device", source)

    def test_driver_is_not_the_nvidia_gpu_or_vain_cpu_telemetry_driver(self):
        source = (DRIVER_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("Xbox 360", source)
        self.assertIn("DualShock 4", source)
        self.assertIn("DualSense", source)
        self.assertIn("Steam Input-compatible", source)
        self.assertIn("userspace", source.lower())


    def test_driver_advertises_and_automatically_maps_40_extended_physical_buttons(self):
        source = (DRIVER_DIR / "flash_gfn_gamepad.c").read_text(encoding="utf-8")
        self.assertIn("BTN_TRIGGER_HAPPY1", source)
        self.assertIn("BTN_TRIGGER_HAPPY40", source)
        self.assertIn("auto_button_map[KEY_CNT]", source)
        self.assertIn("flash_gfn_is_source_button", source)
        self.assertIn("flash_gfn_button_target_is_used", source)
        self.assertIn("input_set_capability(virtual_dev, EV_KEY, code)", source)
        self.assertIn("flash_gfn_map_button(pad, index)", source)
        self.assertIn("pad->auto_button_map[index] = FLASH_GFN_MAP_NONE", source)
        self.assertLess(source.index("pad->auto_button_map[index] = FLASH_GFN_MAP_NONE"), source.index("flash_gfn_map_button(pad, index)"))


if __name__ == "__main__":
    unittest.main()
