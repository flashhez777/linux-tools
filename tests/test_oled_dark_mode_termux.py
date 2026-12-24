#!/usr/bin/env python3
"""Regression tests for the FLASH Termux-native Android appearance helper."""

import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-oled-dark-mode-termux.sh"


class TermuxOledTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.prefix = self.root / "prefix" / "com.termux" / "files" / "usr"
        (self.prefix / "tmp").mkdir(parents=True)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.state = self.root / "android-state.json"
        self.state.write_text(json.dumps({
            "night_mode": "auto",
            "settings": {
                "window_animation_scale": "1.0",
                "transition_animation_scale": "0.5",
                "animator_duration_scale": "1.0",
            },
        }), encoding="utf-8")
        self.log = self.root / "actions.log"
        self.fake_generator = self.root / "fake-generator.py"
        self.fake_generator.write_text(r'''#!/usr/bin/env python3
import struct, sys, zlib
def chunk(kind, data):
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xffffffff)
w, h = 720, 1600
raw = (b"\0" + bytes(w * 3)) * h
header = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
open(sys.argv[1], "wb").write(png)
''', encoding="utf-8")
        self.storage = self.home / "storage" / "shared" / "Pictures"
        self.storage.mkdir(parents=True)

        self.write_executable("pkg", "#!/bin/sh\nexit 0\n")
        self.write_executable("getprop", r'''#!/usr/bin/env python3
import os, sys
props = {
 "ro.product.manufacturer": os.environ.get("FAKE_MANUFACTURER", "CUBOT"),
 "ro.product.brand": os.environ.get("FAKE_MANUFACTURER", "CUBOT"),
 "ro.product.model": os.environ.get("FAKE_MODEL", "NOTE 9"),
 "ro.product.product": "cubot_note9",
 "ro.product.name": "Note_9",
 "ro.product.marketname": "CUBOT NOTE 9",
 "ro.build.version.sdk": os.environ.get("FAKE_API", "30"),
 "ro.build.version.release": "11",
}
print(props.get(sys.argv[1], ""))
''')
        self.write_executable("am", r'''#!/usr/bin/env python3
import os, sys
with open(os.environ["FAKE_ACTION_LOG"], "a") as f: f.write("AM " + " ".join(sys.argv[1:]) + "\n")
print("Starting: Intent")
''')
        self.write_executable("termux-setup-storage", r'''#!/usr/bin/env python3
import os
from pathlib import Path
Path(os.environ["HOME"], "storage", "shared", "Pictures").mkdir(parents=True, exist_ok=True)
''')
        self.write_executable("termux-open", r'''#!/usr/bin/env python3
import os, sys
with open(os.environ["FAKE_ACTION_LOG"], "a") as f: f.write("OPEN " + sys.argv[1] + "\n")
''')
        self.write_executable("su", r'''#!/usr/bin/env python3
import json, os, shlex, sys
p = os.environ["FAKE_ANDROID_STATE"]
s = json.loads(open(p).read())
cmd = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "-c" else ""
a = shlex.split(cmd)
if a == ["id", "-u"]:
 print("0")
elif a == ["cmd", "uimode", "night"]:
 print("Night mode: " + s["night_mode"])
elif a[:3] == ["cmd", "uimode", "night"] and len(a) == 4:
 s["night_mode"] = a[3]
elif a[:3] == ["settings", "get", "global"]:
 print(s["settings"].get(a[3], "null"))
elif a[:3] == ["settings", "put", "global"]:
 s["settings"][a[3]] = a[4]
elif a[:3] == ["settings", "delete", "global"]:
 s["settings"].pop(a[3], None)
else:
 print("unsupported fake command", cmd, file=sys.stderr)
 sys.exit(2)
open(p, "w").write(json.dumps(s))
''')
        self.write_executable("curl", r'''#!/usr/bin/env python3
import os, shutil, sys
args = sys.argv[1:]
if "-o" not in args: sys.exit(2)
target = args[args.index("-o") + 1]
shutil.copyfile(os.environ["FAKE_GENERATOR"], target)
''')

        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.home),
            "PREFIX": str(self.prefix),
            "XDG_STATE_HOME": str(self.root / "state"),
            "TMPDIR": str(self.root),
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            "FAKE_ANDROID_STATE": str(self.state),
            "FAKE_ACTION_LOG": str(self.log),
            "FAKE_GENERATOR": str(self.fake_generator),
        })
        (self.root / "state").mkdir()

    def write_executable(self, name, content):
        path = self.bin / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, *args):
        process = subprocess.Popen(
            ["bash", str(SCRIPT), *args], env=self.env,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = process.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
            raise AssertionError("Termux installer exceeded 25 seconds\n" + stdout + stderr)
        return subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)

    def android_state(self):
        return json.loads(self.state.read_text(encoding="utf-8"))

    def test_non_root_apply_never_writes_protected_settings_and_stages_wallpaper(self):
        result = self.run_script("apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        state = self.android_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "0.5")
        self.assertEqual(state["settings"]["animator_duration_scale"], "1.0")
        self.assertIn("android.settings.DISPLAY_SETTINGS", self.log.read_text(encoding="utf-8"))
        images = list(self.storage.glob("FLASH_Elliot_OLED_CUBOT_NOTE9_*.png"))
        self.assertEqual(len(images), 1)
        data = images[0].read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(int.from_bytes(data[16:20], "big"), 720)
        self.assertEqual(int.from_bytes(data[20:24], "big"), 1600)

    def test_root_apply_verifies_all_changes_and_restore_recovers_original_values(self):
        parsed = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        applied = self.run_script("--root", "apply", "--no-wallpaper")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        state = self.android_state()
        self.assertEqual(state["night_mode"], "yes")
        for key in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.assertEqual(state["settings"][key], "0.0")
        restored = self.run_script("--root", "restore")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        state = self.android_state()
        self.assertEqual(state["night_mode"], "auto")
        self.assertEqual(state["settings"]["window_animation_scale"], "1.0")
        self.assertEqual(state["settings"]["transition_animation_scale"], "0.5")
        self.assertEqual(state["settings"]["animator_duration_scale"], "1.0")

    def test_non_cubot_and_non_android_11_targets_are_rejected(self):
        for env_updates in (
            {"FAKE_MANUFACTURER": "OtherBrand"},
            {"FAKE_API": "29"},
        ):
            env = self.env.copy()
            env.update(env_updates)
            result = subprocess.run(
                ["bash", str(SCRIPT), "apply", "--no-wallpaper"],
                env=env, text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.android_state()["night_mode"], "auto")


if __name__ == "__main__":
    unittest.main()
