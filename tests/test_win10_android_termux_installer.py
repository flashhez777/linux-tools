import hashlib
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-win10-android11-cubot-note9-termux.sh"


class Win10Android11TermuxInstallerTests(unittest.TestCase):
    def make_termux(self, model="CUBOT Note 9", release="11", api="30", install_after=2):
        temp = tempfile.TemporaryDirectory()
        base = pathlib.Path(temp.name)
        bindir = base / "bin"
        bindir.mkdir()
        home = base / "home"
        home.mkdir()
        log = base / "commands.log"
        pm_count = base / "pm-count"
        apk_payload = b"fake-but-size-valid-launcher-apk-payload" * 50
        digest = hashlib.sha256(apk_payload).hexdigest()
        release_json = {
            "tag_name": "win10-android-termux-v1",
            "assets": [{
                "name": "FLASH-Windows10-TermuxLauncher.apk",
                "browser_download_url": "https://github.com/flashhez777/linux-tools/releases/download/win10-android-termux-v1/FLASH-Windows10-TermuxLauncher.apk",
                "digest": "sha256:" + digest,
                "size": len(apk_payload),
            }],
        }

        def stub(name, body):
            path = bindir / name
            path.write_text("#!/bin/bash\n" + body + "\n", encoding="utf-8")
            path.chmod(0o755)

        stub("getprop", f'''case "$1" in
  ro.product.manufacturer) echo CUBOT ;;
  ro.product.model) echo "{model}" ;;
  ro.product.device) echo note_9 ;;
  ro.build.product) echo note_9 ;;
  ro.build.version.release) echo "{release}" ;;
  ro.build.version.sdk) echo "{api}" ;;
  *) echo test ;;
esac''')
        stub("id", 'if [[ "$1" == "-u" ]]; then echo 10000; else /usr/bin/id "$@"; fi')
        stub("su", 'echo "su-probe" >> "$FLASH_COMMAND_LOG"; exit 1')
        stub("pm", '''if [[ "$1" == "path" ]]; then
  count=0
  [[ -f "$FLASH_PM_COUNT" ]] && count="$(cat "$FLASH_PM_COUNT")"
  count=$((count + 1))
  printf "%s" "$count" > "$FLASH_PM_COUNT"
  if [ "$count" -ge "$FLASH_INSTALL_AFTER" ]; then
    echo "package:/data/app/com.flashhez777.win10launcher.termux/base.apk"
    exit 0
  fi
  exit 1
fi
exit 0''')
        stub("cmd", 'if [[ "$1 $2" == "package path" ]]; then exit 1; fi; echo "com.android.launcher3/.Launcher"')
        stub("am", 'echo "am $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub("termux-open", 'echo "termux-open $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub("curl", '''out=""; url=""; previous=""
for arg in "$@"; do
  [ "$previous" = "-o" ] && out="$arg"
  case "$arg" in http://*|https://*) url="$arg" ;; esac
  previous="$arg"
done
case "$url" in
  https://api.github.com/repos/flashhez777/linux-tools/releases/tags/win10-android-termux-v1)
    printf "%s" "$FLASH_RELEASE_JSON" > "$out"
    ;;
  https://github.com/flashhez777/linux-tools/releases/download/win10-android-termux-v1/FLASH-Windows10-TermuxLauncher.apk)
    printf "%s" "$FLASH_APK_PAYLOAD" > "$out"
    ;;
  *) exit 2 ;;
esac''')
        env = os.environ.copy()
        env.update({
            "HOME": str(home),
            "PATH": str(bindir) + os.pathsep + os.environ.get("PATH", ""),
            "FLASH_COMMAND_LOG": str(log),
            "FLASH_PM_COUNT": str(pm_count),
            "FLASH_INSTALL_AFTER": str(install_after),
            "FLASH_RELEASE_JSON": json.dumps(release_json),
            "FLASH_APK_PAYLOAD": apk_payload.decode("ascii"),
        })
        return temp, env, log, home, apk_payload

    def run_script(self, env, *args):
        return subprocess.run(
            ["/bin/bash", str(SCRIPT), *args],
            env=env, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=30
        )

    def test_bash_syntax(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_explains_termux_only_and_android_approval_boundaries(self):
        result = self.run_script(os.environ.copy(), "--help")
        self.assertEqual(result.returncode, 0, result.stdout)
        for token in ("Termux", "Package Installer", "Home role", "root", "Android 11"):
            self.assertIn(token.lower(), result.stdout.lower())

    def test_rejects_non_cubot_or_non_android_11_before_network_or_writes(self):
        temp, env, log, _home, _payload = self.make_termux(model="Pixel 8")
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--install")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("target mismatch", result.stdout.lower())
        self.assertFalse(log.exists())

    def test_downloads_hash_checks_installs_and_starts_the_termux_launcher(self):
        temp, env, log, home, payload = self.make_termux()
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--install")
        self.assertEqual(result.returncode, 0, result.stdout)
        apk = home / ".cache/flash-win10-android11-cubot-note9-termux/FLASH-Windows10-TermuxLauncher.apk"
        self.assertEqual(apk.read_bytes(), payload)
        commands = log.read_text()
        self.assertIn("termux-open --view --content-type application/vnd.android.package-archive", commands)
        self.assertIn("am start -n com.flashhez777.win10launcher.termux/com.flashhez777.win10launcher.MainActivity", commands)
        self.assertIn("SHA-256 verified", result.stdout)
        self.assertIn("Package Manager confirms", result.stdout)

    def test_rejects_bad_release_digest_without_opening_package_installer(self):
        temp, env, log, _home, _payload = self.make_termux()
        self.addCleanup(temp.cleanup)
        invalid = json.loads(env["FLASH_RELEASE_JSON"])
        invalid["assets"][0]["digest"] = "sha256:" + ("0" * 64)
        env["FLASH_RELEASE_JSON"] = json.dumps(invalid)
        result = self.run_script(env, "--install")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("APK SHA-256 mismatch", result.stdout)
        self.assertNotIn("termux-open ", log.read_text() if log.exists() else "")

    def test_unprivileged_install_never_attempts_protected_settings_writes(self):
        temp, env, log, _home, _payload = self.make_termux()
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, "--install")
        self.assertEqual(result.returncode, 0, result.stdout)
        commands = log.read_text() if log.exists() else ""
        self.assertIn("su-probe", commands)
        self.assertNotIn("settings put", commands)


if __name__ == "__main__":
    unittest.main(verbosity=2)
