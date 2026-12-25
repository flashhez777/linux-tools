#!/usr/bin/env python3
import importlib.util
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "flash-root-terminal.py"
WRAPPER = ROOT / "flash-root-login-shell.py"
INSTALLER = ROOT / "install-flash-root-terminal-kali.sh"


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class UniversalRootTerminalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = CLI.read_text(encoding="utf-8")
        cls.installer = INSTALLER.read_text(encoding="utf-8")
        cls.wrapper = load_module(WRAPPER, "flash_root_login_shell")

    def test_terminal_shell_wrapper_elevates_interactive_sessions_for_target_account(self):
        self.assertTrue(self.wrapper.should_elevate(
            uid=1000, target_uid=1000, is_tty=True, shell_args=[]
        ))
        self.assertTrue(self.wrapper.should_elevate(
            uid=1000, target_uid=1000, is_tty=True, shell_args=["-i"]
        ))

    def test_noninteractive_commands_and_other_accounts_are_not_elevated(self):
        self.assertFalse(self.wrapper.should_elevate(
            uid=1000, target_uid=1000, is_tty=False, shell_args=[]
        ))
        self.assertFalse(self.wrapper.should_elevate(
            uid=1000, target_uid=1000, is_tty=True, shell_args=["-c", "id"]
        ))
        self.assertFalse(self.wrapper.should_elevate(
            uid=1001, target_uid=1000, is_tty=True, shell_args=[]
        ))
        self.assertFalse(self.wrapper.should_elevate(
            uid=1000, target_uid=1000, is_tty=True, shell_args=["/tmp/maintenance.sh"]
        ))

    def test_wrapper_preserves_login_shell_semantics_when_delegating(self):
        self.assertEqual(
            self.wrapper.build_original_argv("/bin/zsh", ["-flash-root-login-shell"], True),
            ["-zsh"],
        )
        self.assertEqual(
            self.wrapper.build_original_argv("/bin/bash", ["-c", "echo ok"], False),
            ["/bin/bash", "-c", "echo ok"],
        )

    def test_system_shell_registration_is_idempotent_and_removes_only_flash_entry(self):
        marker = "# FLASH_ROOT_TERMINAL_SHELL_UID_1000"
        wrapper = "/usr/local/libexec/flash-root-terminal/flash-root-login-shell"
        original = ["/bin/sh", "/bin/bash", "/usr/bin/zsh"]
        added = self.wrapper.add_shell_registration(original, marker, wrapper)
        self.assertEqual(added.count(wrapper), 1)
        self.assertEqual(self.wrapper.add_shell_registration(added, marker, wrapper), added)
        removed = self.wrapper.remove_shell_registration(
            added + ["/usr/local/bin/custom-shell"], marker, wrapper
        )
        self.assertNotIn(marker, removed)
        self.assertNotIn(wrapper, removed)
        self.assertIn("/usr/local/bin/custom-shell", removed)
        self.assertEqual(self.wrapper.remove_shell_registration(original, marker, wrapper), original)
        shared = added + ["# FLASH_ROOT_TERMINAL_SHELL_UID_1001", wrapper]
        self.assertEqual(self.wrapper.remove_all_shell_registrations(shared, wrapper), original)

    def test_root_owned_state_is_readable_by_the_user_but_not_writable(self):
        self.assertIn('"0644",', self.cli)  # installed per-user state is readable by its login-shell adapter
        self.assertIn('stat.S_IMODE(info.st_mode) & 0o004', self.wrapper)
        self.assertIn('stat.S_IMODE(info.st_mode) & 0o022', self.wrapper)

    def test_cli_changes_the_account_default_shell_instead_of_one_terminal_profile(self):
        self.assertIn("chsh", self.cli)
        self.assertIn("/etc/shells", self.cli)
        self.assertIn("pwd.getpwuid", self.cli)
        self.assertIn("FLASH_ROOT_TERMINAL_V2", self.cli)
        self.assertNotIn("xfce4-terminal is not installed", self.cli)

    def test_cli_has_reversible_install_status_uninstall_and_user_shell_actions(self):
        for action in ('("install", install,', '("status", status,', '("uninstall", uninstall,', '("user-shell", user_shell,'):
            self.assertIn(action, self.cli)
        self.assertIn("original_shell", self.cli)
        self.assertIn("SUDO_UID", self.cli)

    def test_installer_downloads_both_components_and_installs_global_manager(self):
        self.assertTrue(self.installer.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("FLASH_ROOT_TERMINAL_INSTALLER_V2", self.installer)
        self.assertIn("flash-root-login-shell.py", self.installer)
        self.assertIn("/usr/local/bin/flash-root-terminal", self.installer)
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-root-terminal-kali.sh", self.installer)
        self.assertIn("--proto '=https'", self.installer)
        self.assertIn("--tlsv1.2", self.installer)
        self.assertNotIn("xfce4-terminal", self.installer)
        self.assertNotIn("NOPASSWD", self.installer)

    def test_previous_user_local_command_is_migrated_without_overwriting_custom_files(self):
        self.assertIn("_migrate_legacy_command", self.cli)
        self.assertIn('INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"', self.cli)
        self.assertIn("FLASH_ROOT_TERMINAL_COMMAND_V2", self.cli)
        self.assertIn('exec /usr/local/bin/flash-root-terminal "$@"', self.cli)

    def test_python_components_compile_and_cli_help(self):
        compile_result = subprocess.run(
            [__import__("sys").executable, "-m", "py_compile", str(CLI), str(WRAPPER)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
        help_result = subprocess.run(
            [__import__("sys").executable, str(CLI), "--help"],
            text=True,
            capture_output=True,
        )
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("user-shell", help_result.stdout)

    def test_shell_installer_parses(self):
        result = subprocess.run(
            ["bash", "-n", str(INSTALLER)], text=True, capture_output=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
