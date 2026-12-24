import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-magisk-termux-setup.sh"
API = "https://api.github.com/repos/topjohnwu/Magisk/releases/latest"


class FlashMagiskTermuxSetupTests(unittest.TestCase):
    def make_termux(self, root_access=False):
        temp = tempfile.TemporaryDirectory()
        base = pathlib.Path(temp.name)
        prefix = base / "prefix"
        (prefix / "bin").mkdir(parents=True)
        (prefix / "bin" / "pkg").write_text("#!/bin/sh\nexit 0\n")
        (prefix / "bin" / "pkg").chmod(0o755)
        home = base / "home"
        home.mkdir()
        bindir = base / "bin"
        bindir.mkdir()
        log = base / "commands.log"
        cache = home / ".cache/flash-magisk-termux"
        release_file = base / "release.json"
        release_file.write_text(json.dumps({
            "tag_name": "v99.1-test",
            "assets": [{
                "name": "Magisk-v99.1-test.apk",
                "browser_download_url":
                    "https://github.com/topjohnwu/Magisk/releases/download/v99.1-test/Magisk-v99.1-test.apk",
                "digest": "",
            }],
        }))

        def stub(name, body):
            path = bindir / name
            path.write_text(body)
            path.chmod(0o755)

        stub("pkg", '#!/bin/bash\necho "pkg $*" >> "$FLASH_LOG"\n')
        stub("getprop", "#!/bin/sh\ncase \"$1\" in ro.build.version.sdk) echo 35 ;; ro.product.model) echo TestDevice ;; ro.product.manufacturer) echo TestVendor ;; *) echo test ;; esac\n")
        stub("curl", """#!/usr/bin/env python3
import os, pathlib, shutil, sys
args = sys.argv[1:]
url = args[-1]
out = args[args.index("-o") + 1]
if url == "https://api.github.com/repos/topjohnwu/Magisk/releases/latest":
    shutil.copyfile(os.environ["FLASH_RELEASE_FILE"], out)
elif url.startswith("https://github.com/topjohnwu/Magisk/releases/download/"):
    pathlib.Path(out).write_bytes(b"X" * 600000)
else:
    raise SystemExit("unexpected URL: " + url)
""")
        stub("termux-open", '#!/bin/bash\necho "termux-open $*" >> "$FLASH_LOG"\n')
        stub("pm", "#!/bin/sh\nexit 1\n")
        if root_access:
            stub("su", "#!/bin/bash\nif [[ \"$1\" == -c && \"$2\" == \"id -u\" ]]; then echo 0; exit 0; fi\nif [[ \"$1\" == -c && \"$2\" == \"magisk -v\" ]]; then echo 99.1; exit 0; fi\nexit 1\n")
        else:
            stub("su", "#!/bin/sh\nexit 1\n")

        env = os.environ.copy()
        env.update({
            "PREFIX": str(prefix),
            "HOME": str(home),
            "PATH": str(bindir) + os.pathsep + os.environ.get("PATH", ""),
            "FLASH_LOG": str(log),
            "FLASH_RELEASE_FILE": str(release_file),
        })
        return temp, env, log, cache, release_file

    def run_script(self, env, *args):
        return subprocess.run(
            ["/bin/bash", str(SCRIPT), *args], env=env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30,
        )

    def test_bash_syntax_is_valid(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_works_outside_termux(self):
        env = os.environ.copy()
        env.pop("PREFIX", None)
        result = self.run_script(env, "--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("--verify-root", result.stdout)
        self.assertIn("No fastboot flash", result.stdout)

    def test_setup_requires_termux(self):
        env = os.environ.copy()
        env.pop("PREFIX", None)
        result = self.run_script(env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Run this script inside Termux", result.stdout)

    def test_setup_installs_prerequisites_and_official_apk(self):
        temp, env, log, cache, _release = self.make_termux()
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--setup")
        self.assertEqual(result.returncode, 0, result.stdout)
        commands = log.read_text()
        self.assertIn("pkg update -y", commands)
        self.assertIn("pkg install -y curl python termux-tools openssl-tool", commands)
        self.assertIn("termux-open --content-type application/vnd.android.package-archive", commands)
        apk = cache / "Magisk-v99.1-test.apk"
        self.assertTrue(apk.exists())
        self.assertGreater(apk.stat().st_size, 500000)
        self.assertIn("NEXT STEPS", result.stdout)
        self.assertIn("DEVICE-SPECIFIC, NOT AUTOMATED", result.stdout)

    def test_parser_rejects_non_official_download_host(self):
        temp, env, _log, _cache, release_file = self.make_termux()
        self.addCleanup(temp.cleanup)
        data = json.loads(release_file.read_text())
        data["assets"][0]["browser_download_url"] = "https://example.invalid/Magisk-v99.1-test.apk"
        release_file.write_text(json.dumps(data))
        result = self.run_script(env, "--setup")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No official Magisk APK found", result.stdout)

    def test_verify_root_requires_and_confirms_uid_zero(self):
        temp, env, _log, _cache, _release = self.make_termux(root_access=True)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--verify-root")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Root verified: su returned UID 0", result.stdout)
        self.assertIn("99.1", result.stdout)

    def test_status_does_not_execute_su(self):
        temp, env, log, _cache, _release = self.make_termux()
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--status")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("not tested", result.stdout)
        self.assertFalse(log.exists())

    def test_script_contains_no_automatic_partition_flashing(self):
        content = SCRIPT.read_text().lower()
        self.assertNotIn("fastboot flash", content)
        self.assertNotIn("dd if=", content)
        self.assertNotIn("flash_image", content)


if __name__ == "__main__":
    unittest.main()
