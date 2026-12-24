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
WALLPAPER_GENERATOR = ROOT / "assets" / "generate_elliot_android_wallpaper.py"


FAKE_ADB = r'''#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
state_path = Path(os.environ["FLASH_FAKE_ADB_STATE"])
state = json.loads(state_path.read_text(encoding="utf-8"))
serial = "CUBOTNOTE9-TEST"

def save():
    state_path.write_text(json.dumps(state), encoding="utf-8")

if not args:
    sys.exit(2)

if args[0] == "start-server":
    print("* daemon started successfully")
    sys.exit(0)

if args[0] == "devices":
    print("List of devices attached")
    print(f"{serial} device product:cubot_note9 model:NOTE_9 device:note9")
    if os.environ.get("FLASH_FAKE_ADB_MULTIPLE") == "1":
        print("SECOND-DEVICE device product:test model:Test device:test")
    sys.exit(0)

if args[0] != "-s" or len(args) < 3 or args[1] != serial:
    sys.exit(2)

cmd = args[2:]
if cmd == ["get-state"]:
    print("device")
    sys.exit(0)
if cmd[:1] == ["push"] and len(cmd) >= 3:
    storage = Path(os.environ["FLASH_FAKE_ADB_STORAGE"])
    storage.mkdir(parents=True, exist_ok=True)
    target = storage / Path(cmd[2]).name
    target.write_bytes(Path(cmd[1]).read_bytes())
    print(f"{cmd[1]}: 1 file pushed")
    sys.exit(0)
if cmd[:1] == ["shell"]:
    cmd = cmd[1:]
else:
    sys.exit(2)

if cmd[:2] == ["mkdir", "-p"]:
    sys.exit(0)
elif cmd[:1] == ["getprop"]:
    prop = cmd[1] if len(cmd) > 1 else ""
    values = {
        "ro.build.version.sdk": os.environ.get("FLASH_FAKE_ANDROID_SDK", "30"),
        "ro.build.version.release": "11",
        "ro.product.model": os.environ.get("FLASH_FAKE_ANDROID_MODEL", "NOTE 9"),
        "ro.product.device": "note9",
        "ro.product.product": "cubot_note9",
        "ro.product.name": "Note_9",
        "ro.product.marketname": "CUBOT NOTE 9",
        "ro.product.manufacturer": os.environ.get("FLASH_FAKE_ANDROID_MANUFACTURER", "CUBOT"),
        "ro.product.brand": os.environ.get("FLASH_FAKE_ANDROID_MANUFACTURER", "CUBOT"),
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
        self.fake_adb_source = self.root / "fake-adb-template"
        self.fake_adb_source.write_text(FAKE_ADB, encoding="utf-8")
        adb = self.bin / "adb"
        adb.write_text(FAKE_ADB, encoding="utf-8")
        adb.chmod(0o755)
        sudo = self.bin / "sudo"
        sudo.write_text("""#!/usr/bin/env python3
import os
import subprocess
import sys
if os.environ.get("FLASH_FAKE_SUDO_DENY") == "1":
    sys.exit(1)
if sys.argv[1:] == ["-v"]:
    sys.exit(0)
raise SystemExit(subprocess.call(sys.argv[1:]))
""", encoding="utf-8")
        sudo.chmod(0o755)
        apt_get = self.bin / "apt-get"
        apt_get.write_text("""#!/usr/bin/env python3
import os
import shutil
import sys
from pathlib import Path
args = sys.argv[1:]
with Path(os.environ["FLASH_FAKE_PACKAGE_LOG"]).open("a", encoding="utf-8") as log:
    log.write(" ".join(args) + "\\n")
if "update" in args:
    raise SystemExit(0)
if "install" in args:
    source = Path(os.environ["FLASH_FAKE_ADB_SOURCE"])
    destination = Path(os.environ["FLASH_FAKE_ADB_DEST"])
    shutil.copyfile(source, destination)
    destination.chmod(0o755)
    raise SystemExit(0)
raise SystemExit(2)
""", encoding="utf-8")
        apt_get.chmod(0o755)
        curl = self.bin / "curl"
        curl.write_text("""#!/usr/bin/env python3
import os
import shutil
import sys
from pathlib import Path
args = sys.argv[1:]
if "-o" not in args:
    sys.exit(2)
target = Path(args[args.index("-o") + 1])
shutil.copyfile(os.environ["FLASH_FAKE_WALLPAPER_GENERATOR"], target)
""", encoding="utf-8")
        curl.chmod(0o755)
        self.storage = self.root / "android-storage"
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.root / "home"),
            "XDG_STATE_HOME": str(self.root / "state"),
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            "FLASH_FAKE_ADB_STATE": str(self.state),
            "FLASH_FAKE_ADB_STORAGE": str(self.storage),
            "FLASH_FAKE_WALLPAPER_GENERATOR": str(WALLPAPER_GENERATOR),
            "FLASH_FAKE_ADB_SOURCE": str(self.fake_adb_source),
            "FLASH_FAKE_ADB_DEST": str(adb),
            "FLASH_FAKE_PACKAGE_LOG": str(self.root / "package-installs.log"),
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

    def test_missing_adb_is_installed_automatically_with_android_udev_rules(self):
        adb = self.bin / "adb"
        adb.unlink()
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(adb.is_file())
        self.assertTrue(os.access(adb, os.X_OK))
        installs = (self.root / "package-installs.log").read_text(encoding="utf-8")
        self.assertIn("update", installs)
        self.assertIn("adb", installs)
        self.assertIn("android-sdk-platform-tools-common", installs)
        self.assertEqual(self.adb_state()["night_mode"], "yes")

    def test_adb_install_failure_stops_before_android_settings_change(self):
        adb = self.bin / "adb"
        adb.unlink()
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_SUDO_DENY": "1"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("administrator", (result.stdout + result.stderr).lower())
        self.assertEqual(self.adb_state()["night_mode"], "auto")

    def test_android_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        parsed = subprocess.run(
            ["bash", "-n", str(SCRIPT)], text=True, capture_output=True, check=False
        )
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("sudo -v", source)
        self.assertIn("sudo apt-get", source)
        self.assertIn("android-sdk-platform-tools-common", source)
        self.assertIn("cmd uimode night yes", source)
        self.assertIn("window_animation_scale", source)
        self.assertIn("transition_animation_scale", source)
        self.assertIn("animator_duration_scale", source)

    def test_wallpaper_generator_creates_valid_standard_library_png(self):
        self.assertTrue(WALLPAPER_GENERATOR.is_file())
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "wallpaper.png"
            result = subprocess.run(
                ["python3", str(WALLPAPER_GENERATOR), str(output)],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            data = output.read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(data), 2_000)
            self.assertLess(len(data), 2_000_000)
            self.assertEqual(int.from_bytes(data[16:20], "big"), 720)
            self.assertEqual(int.from_bytes(data[20:24], "big"), 1600)

    def test_apply_stages_wallpaper_and_opens_android_set_wallpaper_flow(self):
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        images = list(self.storage.glob("FLASH_Elliot_OLED_Android*.png"))
        self.assertEqual(len(images), 1)
        self.assertTrue(images[0].read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertIn("choose", (result.stdout + result.stderr).lower())

    def test_apply_sets_dark_mode_and_disables_only_three_animation_scales(self):
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "yes")
        self.assertEqual(state["settings"]["window_animation_scale"], "0.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "0.0")
        self.assertEqual(state["settings"]["animator_duration_scale"], "0.0")
        self.assertIn("CUBOT NOTE 9", result.stdout)

    def test_restore_recovers_original_dark_mode_and_animation_values(self):
        applied = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        restored = self.run_script("--serial", "CUBOTNOTE9-TEST", "restore")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["animator_duration_scale"], "1.0")

    def test_first_backup_is_preserved_when_apply_runs_again(self):
        first = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        state = self.adb_state()
        state["settings"]["window_animation_scale"] = "0.5"
        state["night_mode"] = "no"
        self.state.write_text(json.dumps(state), encoding="utf-8")
        second = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        restored = self.run_script("--serial", "CUBOTNOTE9-TEST", "restore")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        final = self.adb_state()
        self.assertEqual(final["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(final["night_mode"], "auto")

    def test_multiple_devices_require_explicit_serial(self):
        result = self.run_script("apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_ADB_MULTIPLE": "1"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("multiple", (result.stdout + result.stderr).lower())

    def test_android_version_other_than_11_is_rejected_before_changes(self):
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_ANDROID_SDK": "29"})
        self.assertNotEqual(result.returncode, 0)
        state = self.adb_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")

    def test_non_cubot_device_is_rejected_before_changes(self):
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "apply", "--no-wallpaper",
                                 extra_env={"FLASH_FAKE_ANDROID_MANUFACTURER": "OnePlus"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CUBOT NOTE 9", result.stderr)
        self.assertEqual(self.adb_state()["night_mode"], "auto")

    def test_status_reports_cubot_target_match(self):
        result = self.run_script("--serial", "CUBOTNOTE9-TEST", "status")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CUBOT NOTE 9", result.stdout)
        self.assertIn("target profile: matched", result.stdout.lower())

    def test_missing_device_is_reported_without_changes(self):
        result = self.run_script("--serial", "NOT-CONNECTED", "apply", "--no-wallpaper")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.adb_state()["night_mode"], "auto")


if __name__ == "__main__":
    unittest.main()
