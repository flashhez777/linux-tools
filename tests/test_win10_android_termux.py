import hashlib
import json
import os
import pathlib
import struct
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'flash-win10-android-termux.sh'


class Win10AndroidTermuxTests(unittest.TestCase):
    def make_fake_termux(self, root_access=True, wallpaper_api=True, shizuku=False):
        temp = tempfile.TemporaryDirectory()
        base = pathlib.Path(temp.name)
        bindir = base / 'bin'
        bindir.mkdir()
        home = base / 'home'
        home.mkdir()
        log = base / 'commands.log'
        settings_state = base / 'settings.tsv'
        wallpaper_home = base / 'home-wallpaper.png'
        wallpaper_lock = base / 'lock-wallpaper.png'

        def stub(name, body):
            path = bindir / name
            path.write_text('#!/bin/bash\n' + body + '\n')
            path.chmod(0o755)

        stub('getprop', 'case "$1" in ro.build.version.release) echo 16 ;; ro.build.version.sdk) echo 36 ;; ro.product.model) echo TestDevice ;; ro.build.display.id) echo TEST_BUILD ;; ro.build.fingerprint) echo test/fingerprint ;; ro.boot.flash.locked) echo 1 ;; ro.boot.vbmeta.device_state) echo locked ;; ro.boot.verifiedbootstate) echo green ;; ro.oem_unlock_supported) echo 1 ;; sys.oem_unlock_allowed) echo 1 ;; *) echo test ;; esac')
        stub('id', 'if [[ "$1" == "-u" ]]; then echo 10000; else /usr/bin/id "$@"; fi')
        if root_access:
            stub('su', 'if [[ "$1" == "-c" && "$2" == "id -u" ]]; then echo 0; exit 0; fi; if [[ "$1" == "-c" ]]; then shift; exec /bin/bash -c "$1"; fi; exit 1')
        else:
            stub('su', 'echo su_probe >> "$FLASH_COMMAND_LOG"; exit 1')
        if shizuku:
            stub('rish', 'if [[ "$1" == "-c" && "$2" == "id -u" ]]; then echo 2000; exit 0; fi; if [[ "$1" == "-c" ]]; then shift; exec /bin/bash -c "$1"; fi; exit 1')
        stub('settings', r'''
ns="$2"; key="$3"
case "$1" in
  get)
    value="$(awk -F '\t' -v n="$ns" -v k="$key" '$1==n && $2==k {v=$3} END {if (v=="") print "null"; else print v}' "$FLASH_SETTINGS_STATE" 2>/dev/null)"
    printf '%s\n' "${value:-null}"
    ;;
  put)
    value="$4"
    tmp="${FLASH_SETTINGS_STATE}.tmp"
    awk -F '\t' -v n="$ns" -v k="$key" '$1!=n || $2!=k {print $0}' "$FLASH_SETTINGS_STATE" 2>/dev/null > "$tmp" || true
    printf '%s\t%s\t%s\n' "$ns" "$key" "$value" >> "$tmp"
    mv "$tmp" "$FLASH_SETTINGS_STATE"
    echo "settings put $ns $key $value" >> "$FLASH_COMMAND_LOG"
    ;;
  delete)
    tmp="${FLASH_SETTINGS_STATE}.tmp"
    awk -F '\t' -v n="$ns" -v k="$key" '$1!=n || $2!=k {print $0}' "$FLASH_SETTINGS_STATE" 2>/dev/null > "$tmp" || true
    mv "$tmp" "$FLASH_SETTINGS_STATE"
    echo "settings delete $ns $key" >> "$FLASH_COMMAND_LOG"
    ;;
  *) exit 2 ;;
esac
''')
        stub('wm', 'echo "Physical size: 360x800"')
        stub('termux-open-url', 'echo "open-url $*" >> "$FLASH_COMMAND_LOG"')
        stub('termux-open', 'echo "termux-open $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub('pm', r'''
case "$1" in
  path)
    count=0
    [[ -f "$FLASH_MAGISK_QUERY_COUNT" ]] && count="$(cat "$FLASH_MAGISK_QUERY_COUNT")"
    count=$((count + 1))
    printf '%s' "$count" > "$FLASH_MAGISK_QUERY_COUNT"
    if [[ "${FLASH_MAGISK_INSTALL_AFTER_QUERIES:-0}" =~ ^[0-9]+$ ]] &&
       [ "${FLASH_MAGISK_INSTALL_AFTER_QUERIES:-0}" -gt 0 ] &&
       [ "$count" -ge "$FLASH_MAGISK_INSTALL_AFTER_QUERIES" ]; then
      echo 'package:/data/app/com.topjohnwu.magisk/base.apk'
      exit 0
    fi
    exit 1
    ;;
  *) exit 0 ;;
esac
''')
        stub('am', 'echo "am $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub('curl', r'''
out=""; url=""
args=("$@")
for ((i=0; i<${#args[@]}; i++)); do
  if [[ "${args[$i]}" == "-o" && $((i+1)) -lt ${#args[@]} ]]; then out="${args[$((i+1))]}"; fi
  if [[ "${args[$i]}" == http://* || "${args[$i]}" == https://* ]]; then url="${args[$i]}"; fi
done
case "$url" in
  https://api.github.com/repos/topjohnwu/Magisk/releases/latest)
    [[ -n "$out" ]] || exit 2
    printf '%s' "$FLASH_MAGISK_RELEASE_JSON" > "$out"
    ;;
  https://github.com/topjohnwu/Magisk/releases/download/*/Magisk-v*.apk)
    [[ -n "$out" ]] || exit 2
    printf '%s' "$FLASH_MAGISK_APK_PAYLOAD" > "$out"
    ;;
  http://127.0.0.1:*)
    exec /usr/bin/curl "$@"
    ;;
  *)
    exec /usr/bin/curl "$@"
    ;;
esac
''')
        stub('termux-wallpaper', r'''
lock=0; url=""
while (($#)); do
  case "$1" in
    -l) lock=1; shift ;;
    -u) shift; url="$1"; shift ;;
    *) shift ;;
  esac
done
[[ -n "$url" ]] || { echo "Error: URL missing"; exit 1; }
if [[ "$lock" == 1 ]]; then curl -fsS "$url" -o "$FLASH_WALLPAPER_LOCK"; echo "lock $url" >> "$FLASH_COMMAND_LOG"; else curl -fsS "$url" -o "$FLASH_WALLPAPER_HOME"; echo "home $url" >> "$FLASH_COMMAND_LOG"; fi
[[ -s "$FLASH_WALLPAPER_HOME" || -s "$FLASH_WALLPAPER_LOCK" ]] || exit 1
echo 'Wallpaper set successfully!'
''')
        if not wallpaper_api:
            (bindir / 'termux-wallpaper').unlink()

        env = os.environ.copy()
        env.update({
            'HOME': str(home),
            'PATH': str(bindir) + os.pathsep + os.environ.get('PATH', ''),
            'FLASH_COMMAND_LOG': str(log),
            'FLASH_SETTINGS_STATE': str(settings_state),
            'FLASH_WALLPAPER_HOME': str(wallpaper_home),
            'FLASH_WALLPAPER_LOCK': str(wallpaper_lock),
            'FLASH_MAGISK_RELEASE_JSON': '',
            'FLASH_MAGISK_APK_PAYLOAD': '',
            'FLASH_MAGISK_QUERY_COUNT': str(base / 'magisk-query-count'),
            'FLASH_MAGISK_INSTALL_AFTER_QUERIES': '0',
            'FLASH_MAGISK_INSTALL_TIMEOUT': '1',
        })
        return temp, env, log, settings_state, wallpaper_home, wallpaper_lock, home

    def run_script(self, env, *args):
        return subprocess.run(
            ['/bin/bash', str(SCRIPT), *args], env=env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
        )

    def test_bash_syntax_is_valid(self):
        result = subprocess.run(['bash', '-n', str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_documents_wallpaper_root_and_restore(self):
        result = self.run_script(os.environ.copy(), '--help')
        self.assertEqual(result.returncode, 0, result.stdout)
        for token in ('--wallpaper', '--tune', '--restore', 'Termux:API', 'root'):
            self.assertIn(token.lower(), result.stdout.lower())

    def test_root_auto_sets_home_and_lock_wallpapers_and_safe_profile(self):
        temp, env, log, state, home_png, lock_png, home = self.make_fake_termux(root_access=True)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--auto')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(home_png.exists(), 'Home wallpaper was not applied through Termux:API')
        self.assertTrue(lock_png.exists(), 'Lock-screen wallpaper was not applied through Termux:API')
        data = home_png.read_bytes()
        self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('!II', data[16:24]), (360, 800))
        values = { (a, b): c for a, b, c in (line.split('\t') for line in state.read_text().splitlines()) }
        for key in ('window_animation_scale', 'transition_animation_scale', 'animator_duration_scale'):
            self.assertEqual(values[('global', key)], '0')
        self.assertEqual(values[('global', 'development_settings_enabled')], '1')
        self.assertEqual(values[('global', 'always_finish_activities')], '0')
        self.assertEqual(values[('global', 'background_process_limit')], '-1')
        self.assertEqual(values[('system', 'show_touches')], '0')
        self.assertEqual(values[('system', 'pointer_location')], '0')
        self.assertEqual(values[('system', 'show_key_presses')], '0')
        self.assertEqual(values[('global', 'force_gpu_rendering')], '0')
        self.assertEqual(values[('global', 'force_msaa')], '0')
        self.assertEqual(values[('global', 'disable_overlays')], '0')
        self.assertIn('root access was authorized', result.stdout.lower())
        self.assertIn('wallpaper set successfully', result.stdout.lower())

    def test_restore_reverts_saved_settings(self):
        temp, env, _log, state, _home_png, _lock_png, home = self.make_fake_termux(root_access=True)
        self.addCleanup(temp.cleanup)
        # Seed non-default user values which must survive apply/restore.
        state.write_text('global\twindow_animation_scale\t1.0\nglobal\tbackground_process_limit\t2\nsystem\tshow_touches\t1\n')
        applied = self.run_script(env, '--tune')
        self.assertEqual(applied.returncode, 0, applied.stdout)
        restored = self.run_script(env, '--restore')
        self.assertEqual(restored.returncode, 0, restored.stdout)
        values = { (a, b): c for a, b, c in (line.split('\t') for line in state.read_text().splitlines()) }
        self.assertEqual(values[('global', 'window_animation_scale')], '1.0')
        self.assertEqual(values[('global', 'background_process_limit')], '2')
        self.assertEqual(values[('system', 'show_touches')], '1')

    def test_non_root_still_applies_wallpaper_but_does_not_claim_settings_root(self):
        temp, env, log, state, home_png, lock_png, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--auto')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(home_png.exists())
        self.assertTrue(lock_png.exists())
        self.assertIn('root or authorized shizuku', result.stdout.lower())
        self.assertFalse(state.exists(), 'Unprivileged Termux must not fake global settings writes')

    def test_missing_termux_api_opens_companion_app_install_page(self):
        temp, env, log, _state, _home_png, _lock_png, _home = self.make_fake_termux(root_access=False, wallpaper_api=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--wallpaper')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('termux:api', result.stdout.lower())
        self.assertIn('f-droid.org/packages/com.termux.api', log.read_text())

    def test_wallpaper_action_does_not_request_root(self):
        temp, env, log, _state, home_png, lock_png, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--wallpaper')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(home_png.exists())
        self.assertTrue(lock_png.exists())
        self.assertNotIn('su_probe', log.read_text())

    def test_authorized_shizuku_shell_can_apply_the_allowlisted_profile(self):
        temp, env, _log, state, _home_png, _lock_png, _home = self.make_fake_termux(root_access=False, shizuku=True)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--tune')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('shizuku', result.stdout.lower())
        values = { (a, b): c for a, b, c in (line.split('\t') for line in state.read_text().splitlines()) }
        self.assertEqual(values[('global', 'window_animation_scale')], '0')
        self.assertEqual(values[('global', 'development_settings_enabled')], '1')


    def test_magisk_prepare_downloads_official_apk_verifies_digest_and_opens_android_installer(self):
        payload = 'test-official-magisk-apk-payload'
        digest = hashlib.sha256(payload.encode()).hexdigest()
        release = {
            'tag_name': 'v31.1',
            'assets': [{
                'name': 'Magisk-v31.1.apk',
                'browser_download_url': 'https://github.com/topjohnwu/Magisk/releases/download/v31.1/Magisk-v31.1.apk',
                'digest': 'sha256:' + digest,
                'size': len(payload),
            }],
        }
        temp, env, log, _state, _home_png, _lock_png, home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        env['FLASH_MAGISK_RELEASE_JSON'] = json.dumps(release)
        env['FLASH_MAGISK_APK_PAYLOAD'] = payload

        result = self.run_script(env, '--magisk-prepare')
        self.assertEqual(result.returncode, 0, result.stdout)
        apk = home / '.cache/flash-win10-android/Magisk-v31.1.apk'
        self.assertEqual(apk.read_bytes(), payload.encode())
        self.assertIn('termux-open --view --content-type application/vnd.android.package-archive ' + str(apk), log.read_text())
        self.assertIn('Bootloader locked property: 1', result.stdout)
        self.assertIn('does NOT install root', result.stdout)
        self.assertNotIn('su_probe', log.read_text(), 'Magisk APK preparation must not request root')

    def test_magisk_prepare_waits_for_android_install_and_opens_magisk_after_confirmation(self):
        payload = 'test-official-magisk-apk-payload'
        digest = hashlib.sha256(payload.encode()).hexdigest()
        release = {
            'tag_name': 'v31.1',
            'assets': [{
                'name': 'Magisk-v31.1.apk',
                'browser_download_url': 'https://github.com/topjohnwu/Magisk/releases/download/v31.1/Magisk-v31.1.apk',
                'digest': 'sha256:' + digest,
                'size': len(payload),
            }],
        }
        temp, env, log, _state, _home_png, _lock_png, home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        env['FLASH_MAGISK_RELEASE_JSON'] = json.dumps(release)
        env['FLASH_MAGISK_APK_PAYLOAD'] = payload
        env['FLASH_MAGISK_INSTALL_AFTER_QUERIES'] = '2'

        result = self.run_script(env, '--magisk-prepare')
        self.assertEqual(result.returncode, 0, result.stdout)
        commands = log.read_text()
        self.assertIn('termux-open ', commands, 'Android package installer was not opened')
        self.assertIn('am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p com.topjohnwu.magisk', commands)
        self.assertIn('Magisk app installation was detected', result.stdout)
        self.assertIn('Magisk app opened', result.stdout)

    def test_magisk_prepare_reports_pending_approval_without_claiming_installation(self):
        payload = 'test-official-magisk-apk-payload'
        digest = hashlib.sha256(payload.encode()).hexdigest()
        release = {
            'tag_name': 'v31.1',
            'assets': [{
                'name': 'Magisk-v31.1.apk',
                'browser_download_url': 'https://github.com/topjohnwu/Magisk/releases/download/v31.1/Magisk-v31.1.apk',
                'digest': 'sha256:' + digest,
                'size': len(payload),
            }],
        }
        temp, env, log, _state, _home_png, _lock_png, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        env['FLASH_MAGISK_RELEASE_JSON'] = json.dumps(release)
        env['FLASH_MAGISK_APK_PAYLOAD'] = payload
        env['FLASH_MAGISK_INSTALL_TIMEOUT'] = '0'

        result = self.run_script(env, '--magisk-prepare')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('installer was opened but android has not confirmed installation', result.stdout.lower())
        self.assertIn('--magisk-resume', result.stdout)
        self.assertNotIn('am start ', log.read_text())

    def test_magisk_resume_opens_only_after_package_install_is_detected(self):
        temp, env, log, _state, _home_png, _lock_png, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--magisk-resume')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('Magisk app is not installed', result.stdout)
        self.assertNotIn('am start ', log.read_text() if log.exists() else '')

        env['FLASH_MAGISK_INSTALL_AFTER_QUERIES'] = '1'
        result = self.run_script(env, '--magisk-resume')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('Magisk app opened', result.stdout)
        self.assertIn('am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p com.topjohnwu.magisk', log.read_text())

    def test_magisk_prepare_rejects_apk_digest_mismatch_and_never_opens_it(self):
        payload = 'tampered-magisk-apk-payload'
        release = {
            'tag_name': 'v31.1',
            'assets': [{
                'name': 'Magisk-v31.1.apk',
                'browser_download_url': 'https://github.com/topjohnwu/Magisk/releases/download/v31.1/Magisk-v31.1.apk',
                'digest': 'sha256:' + ('0' * 64),
                'size': len(payload),
            }],
        }
        temp, env, log, _state, _home_png, _lock_png, home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        env['FLASH_MAGISK_RELEASE_JSON'] = json.dumps(release)
        env['FLASH_MAGISK_APK_PAYLOAD'] = payload

        result = self.run_script(env, '--magisk-prepare')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('SHA-256 mismatch', result.stdout)
        self.assertNotIn('termux-open ', log.read_text() if log.exists() else '')
        self.assertFalse((home / '.cache/flash-win10-android/Magisk-v31.1.apk').exists())

    def test_reboot_action_refuses_to_reboot_without_verified_root(self):
        temp, env, log, _state, _home_png, _lock_png, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--reboot')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('verified UID-0 root shell is required', result.stdout)
        self.assertNotIn('reboot', log.read_text() if log.exists() else '')



if __name__ == '__main__':
    unittest.main()