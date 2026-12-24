import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'flash-android11-termux-tuner.sh'


class Android11TermuxTunerTests(unittest.TestCase):
    def make_fake_termux(self, root_access=False):
        temp = tempfile.TemporaryDirectory()
        base = pathlib.Path(temp.name)
        prefix = base / 'prefix'
        (prefix / 'bin').mkdir(parents=True)
        (prefix / 'bin' / 'pkg').write_text('#!/bin/sh\nexit 0\n')
        (prefix / 'bin' / 'pkg').chmod(0o755)
        home = base / 'home'
        home.mkdir()
        bindir = base / 'bin'
        bindir.mkdir()
        log = base / 'commands.log'
        settings_log = base / 'settings.log'

        def stub(name, body):
            path = bindir / name
            path.write_text('#!/bin/bash\n' + body + '\n')
            path.chmod(0o755)

        stub('pkg', 'echo "pkg $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub('apt', 'echo "apt $*" >> "$FLASH_COMMAND_LOG"; exit 0')
        stub('getprop', 'case "$1" in ro.build.version.sdk) echo 30 ;; ro.product.model) echo TestDevice ;; ro.product.manufacturer) echo TestVendor ;; *) echo test ;; esac')
        stub('id', 'if [[ "$1" == "-u" ]]; then echo 10000; else /usr/bin/id "$@"; fi')
        if root_access:
            stub('su', 'if [[ "$1" == "-c" && "$2" == "id -u" ]]; then echo 0; exit 0; fi; if [[ "$1" == "-c" ]]; then shift; exec /bin/bash -c "$1"; fi; exit 1')
        else:
            stub('su', 'exit 1')
        stub('settings', 'case "$1 $2" in "get global") echo 1.0 ;; "put global") echo "$*" >> "$FLASH_SETTINGS_LOG" ;; "delete global") echo "$*" >> "$FLASH_SETTINGS_LOG" ;; *) exit 2 ;; esac')

        env = os.environ.copy()
        env.update({
            'PREFIX': str(prefix),
            'HOME': str(home),
            'PATH': str(bindir) + os.pathsep + os.environ.get('PATH', ''),
            'FLASH_COMMAND_LOG': str(log),
            'FLASH_SETTINGS_LOG': str(settings_log),
        })
        return temp, env, log, settings_log, home

    def run_script(self, env, *args):
        return subprocess.run(
            ['/bin/bash', str(SCRIPT), *args],
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=30,
        )

    def test_bash_syntax_is_valid(self):
        result = subprocess.run(['bash', '-n', str(SCRIPT)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_works_without_termux_environment(self):
        env = os.environ.copy()
        env.pop('PREFIX', None)
        result = self.run_script(env, '--help')
        self.assertEqual(result.returncode, 0)
        self.assertIn('--auto', result.stdout)
        self.assertIn('--adb-guide', result.stdout)

    def test_default_run_rejects_non_termux_environment(self):
        env = os.environ.copy()
        env.pop('PREFIX', None)
        result = self.run_script(env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('must run inside Termux', result.stdout)

    def test_non_root_auto_mode_only_performs_termux_maintenance(self):
        temp, env, log, settings_log, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--auto')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('NON-ROOT mode', result.stdout)
        commands = log.read_text()
        self.assertIn('pkg update -y', commands)
        self.assertIn('pkg upgrade -y', commands)
        self.assertIn('apt clean', commands)
        self.assertFalse(settings_log.exists(), 'Non-root mode must not attempt global settings writes')

    def test_root_mode_backs_up_before_setting_and_restore_uses_backup(self):
        temp, env, _log, settings_log, home = self.make_fake_termux(root_access=True)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--auto')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('ROOT mode', result.stdout)
        backup = home / '.local/share/flash-android11-tuner/animation-scales.tsv'
        self.assertTrue(backup.exists())
        saved = backup.read_text()
        self.assertIn('window_animation_scale\t1.0', saved)
        writes = settings_log.read_text()
        self.assertIn('put global window_animation_scale 0.5', writes)

        restored = self.run_script(env, '--restore')
        self.assertEqual(restored.returncode, 0, restored.stdout)
        self.assertIn('restored', restored.stdout.lower())
        restored_writes = settings_log.read_text()
        self.assertIn('put global window_animation_scale 1.0', restored_writes)
        self.assertFalse(backup.exists(), 'Successful restore should remove the consumed backup')

    def test_invalid_animation_scale_is_rejected(self):
        temp, env, _log, _settings_log, _home = self.make_fake_termux(root_access=False)
        self.addCleanup(temp.cleanup)
        result = self.run_script(env, '--auto', '--animation-scale', '2')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('Animation scale must be 0, 0.5, or 1', result.stdout)


if __name__ == '__main__':
    unittest.main()