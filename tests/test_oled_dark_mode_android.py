#!/usr/bin/env python3
"""Regression tests for the FLASH Android OLED appearance helper."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-oled-dark-mode-android.sh"


FAKE_ADB = r'''#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
state_path = Path(os.environ["FLASH_FAKE_ADB_STATE"])
state = json.loads(state_path.read_text(encoding="utf-8"))
serial = "CPH2493-TEST"

def save():
    state_path.write_text(json.dumps(state), encoding="utf-8")

if not args:
    sys.exit(2)

if args[0] == "devices":
    print("List of devices attached")
    print(f"{serial} device product:OnePlusNord3 model:CPH2493 device:larry")
    if os.environ.get("FLASH_FAKE_ADB_MULTIPLE") == "1":
        print("SECOND-DEVICE device product:test model:Test device:test")
    sys.exit(0)

if args[0] != "-s" or len(args) < 3 or args[1] != serial:
    sys.exit(2)

cmd = args[2:]
if cmd[:1] == ["shell"]:
    cmd = cmd[1:]
else:
    # push is deliberately unsupported by the no-wallpaper regression path.
    sys.exit(2)

if cmd[:1] == ["getprop"]:
    prop = cmd[1] if len(cmd) > 1 else ""
    values = {
        "ro.build.version.sdk": os.environ.get("FLASH_FAKE_ANDROID_SDK", "35"),
        "ro.build.version.release": "15",
        "ro.product.model": "CPH2493",
        "ro.product.device": "larry",
        "ro.product.manufacturer": "OnePlus",
    }
    print(values.get(prop, ""))
elif cmd[:3] == ["cmd", "uimode", "night"]:
    if len(cmd) == 3:
        print(f"Night mode: {state['night_mode']}")
    else:
        mode = cmd[3]
        if mode not in ("yes", "no", "auto", "custom", "custom_schedule", "custom_bedtime"):
            sys.exit(2)
        state["night_mode"] = mode
        save()
        print(f"Night mode: {mode}")
elif cmd[:3] == ["settings", "get", "global"]:
    print(state["settings"].get(cmd[3], "null"))
elif cmd[:3] == ["settings", "put", "global"]:
    state["settings"][cmd[3]] = cmd[4]
    save()
elif cmd[:3] == ["settings", "delete", "global"]:
    state["settings"].pop(cmd[3], None)
    save()
elif cmd[:2] == ["am", "start"]:
    print("Starting: Intent")
elif cmd[:2] == ["am", "broadcast"]:
    print("Broadcast completed")
else:
    sys.exit(2)
'''


class AndroidOledTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.state = self.root / "adb-state.json"
        self.state.write_text(json.dumps({
            "night_mode": "auto",
            "settings": {
                "window_animation_scale": "1.0",
                "transition_animation_scale": "1.0",
                "animator_duration_scale": "1.0",
            },
        }), encoding="utf-8")
        adb = self.bin / "adb"
        adb.write_text(FAKE_ADB, encoding="utf-8")
        adb.chmod(0o755)
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.root / "home"),
            "XDG_STATE_HOME": str(self.root / "state"),
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            "FLASH_FAKE_ADB_STATE": str(self.state),
        })
        Path(self.env["HOME"]).mkdir(parents=True)
        Path(self.env["XDG_STATE_HOME"]).mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, *args, extra_env=None):
        env = self.env.copy()
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            env=env, text=True, capture_output=True, check=False,
        )

    def adb_state(self):
        return json.loads(self.state.read_text(encoding="utf-8"))

    def test_android_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        parsed = subprocess.run(
            ["bash", "-n", str(SCRIPT)], text=True, capture_output=True, check=False
        )
        self.assertEqual(parsed.returncode, 0, parsed.stderr)

    def test_apply_sets_dark_mode_and_disables_only_three_animation_scales(self):
        result = self.run_script("--serial", "CPH2493-TEST", "apply", "--no-wallpaper")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "yes")
        self.assertEqual(state["settings"]["window_animation_scale"], "0.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "0.0")
        self.assertEqual(state["settings"]["animator_duration_scale"], "0.0")
        self.assertIn("CPH2493", result.stdout)

    def test_restore_recovers_original_dark_mode_and_animation_values(self):
        applied = self.run_script("--serial", "CPH2493-TEST", "apply", "--no-wallpaper")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        restored = self.run_script("--serial", "CPH2493-TEST", "restore")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["animator_duration_scale"], "1.0")

    def test_first_backup_is_preserved_when_apply_runs_again(self):
        first = self.run_script("--serial", "CPH2493-TEST", "apply", "--no-wallpaper")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        state = self.adb_state()
        state["settings"]["window_animation_scale"] = "0.5"
        state["night_mode"] = "no"
        self.state.write_text(json.dumps(state), encoding="utf-8")
        second = self.run_script("--serial", "CPH2493-TEST", "apply", "--no-wallpaper")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        restored = self.run_script("--serial", "CPH2493-TEST", "restore")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        final = self.adb_state()
        self.assertEqual(final["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(final["night_mode"], "auto")

    def test_multiple_devices_require_explicit_serial(self):
        result = self.run_script("apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_ADB_MULTIPLE": "1"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("multiple", (result.stdout + result.stderr).lower())

    def test_android_below_api_29_is_rejected_before_changes(self):
        result = self.run_script("--serial", "CPH2493-TEST", "apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_ANDROID_SDK": "28"})
        self.assertNotEqual(result.returncode, 0)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")

    def test_missing_device_is_reported_without_changes(self):
        result = self.run_script("--serial", "NOT-CONNECTED", "apply", "--no-wallpaper")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.adb_state()["night_mode"], "auto")


if __name__ == "__main__":
    unittest.main()
