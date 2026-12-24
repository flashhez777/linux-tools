#!/usr/bin/env python3
"""Contract tests for the unified Python cache-cleaner systemd automation."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLEANER = ROOT / "flash-kali-cache-cleaner.sh"
CLI = ROOT / "flash_kali_cache_cleaner_cli.py"
CORE = ROOT / "flash_kali_cache_cleaner_core.py"
INSTALLER = ROOT / "flash-kali-cache-cleaner-service.sh"
SERVICE = ROOT / "systemd/user/flash-kali-cache-cleaner.service"
STARTUP_SERVICE = ROOT / "systemd/user/flash-kali-cache-cleaner-startup.service"
SYSTEM_SERVICE = ROOT / "systemd/flash-kali-cache-cleaner-system.service"
SYSTEM_HELPER = ROOT / "flash_kali_cache_cleaner_system.py"
TIMER = ROOT / "systemd/user/flash-kali-cache-cleaner.timer"
README = ROOT / "README.md"


class KaliCacheCleanerServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cleaner = CLEANER.read_text(encoding="utf-8") if CLEANER.exists() else ""
        cls.cli = CLI.read_text(encoding="utf-8") if CLI.exists() else ""
        cls.installer = INSTALLER.read_text(encoding="utf-8") if INSTALLER.exists() else ""
        cls.service = SERVICE.read_text(encoding="utf-8") if SERVICE.exists() else ""
        cls.system_service = SYSTEM_SERVICE.read_text(encoding="utf-8") if SYSTEM_SERVICE.exists() else ""
        cls.system_helper = SYSTEM_HELPER.read_text(encoding="utf-8") if SYSTEM_HELPER.exists() else ""
        cls.timer = TIMER.read_text(encoding="utf-8") if TIMER.exists() else ""

    def test_installer_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(INSTALLER.is_file(), "systemd service installer is missing")
        result = subprocess.run(
            ["bash", "-n", str(INSTALLER)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_downloads_and_installs_python_cli_and_shared_core(self):
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/", self.installer)
        self.assertIn("--proto '=https'", self.installer)
        self.assertIn('readonly CLI_MODULE="flash_kali_cache_cleaner_cli.py"', self.installer)
        self.assertIn('readonly CORE_MODULE="flash_kali_cache_cleaner_core.py"', self.installer)
        self.assertIn('fetch "$CLI_MODULE" "$temp_dir/$CLI_MODULE"', self.installer)
        self.assertIn('fetch "$CORE_MODULE" "$temp_dir/$CORE_MODULE"', self.installer)
        self.assertNotIn('fetch "systemd/user/$SERVICE_NAME"', self.installer)
        self.assertNotIn('fetch "systemd/user/$STARTUP_SERVICE_NAME"', self.installer)
        self.assertNotIn('fetch "systemd/user/$TIMER_NAME"', self.installer)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_CLI_V1", self.installer)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_CORE_V1", self.installer)
        self.assertIn("python3 -m py_compile", self.installer)
        self.assertIn('install -m 0644 "$temp_dir/$CLI_MODULE" "$LIB_DIR/$CLI_MODULE"', self.installer)
        self.assertIn('install -m 0644 "$temp_dir/$CORE_MODULE" "$LIB_DIR/$CORE_MODULE"', self.installer)
        self.assertIn('sudo install -o root -g root -m 0644 "$temp_dir/$CORE_MODULE" "$SYSTEM_LIB_DIR/$CORE_MODULE"', self.installer)
        self.assertIn("systemctl --user daemon-reload", self.installer)
        self.assertIn('systemctl --user disable --now "$SERVICE_NAME"', self.installer)
        self.assertIn('systemctl --user disable --now "$STARTUP_SERVICE_NAME"', self.installer)
        self.assertIn('systemctl --user disable --now "$TIMER_NAME"', self.installer)
        self.assertNotIn('systemctl --user enable "$SERVICE_NAME"', self.installer)
        self.assertNotIn('systemctl --user restart "$SERVICE_NAME"', self.installer)

    def test_systemd_service_runs_python_cli_without_privilege_escalation_or_apt(self):
        self.assertIn("/usr/bin/python3 %h/.local/lib/flash-kali-cache-cleaner/flash_kali_cache_cleaner_cli.py --storage-sense --disk-cleanup-on-critical --user-only --yes --quick --watch --watch-interval 1 --watch-cooldown 300 --scheduled-cleanup-interval 86400", self.service)
        self.assertIn("NoNewPrivileges=yes", self.service)
        self.assertNotIn("sudo", self.service)
        self.assertNotIn("apt-get", self.service)
        self.assertNotIn("FLASH_CACHE_CLEANER_INTERNAL", self.service)


    def test_root_service_identity_check_uses_stable_system_marker(self):
        self.assertIn("# FLASH_KALI_CACHE_CLEANER_SYSTEM_SERVICE_V1", self.system_service)
        self.assertIn(
            'grep -Fq "FLASH_KALI_CACHE_CLEANER_SYSTEM_SERVICE_V1" "$temp_dir/$SYSTEM_SERVICE_NAME"',
            self.installer,
        )

    def test_installer_uses_a_fresh_cache_buster_for_each_run(self):
        self.assertIn("build_nonce=", self.installer)
        self.assertIn("$(date +%s)", self.installer)
        self.assertIn("?build=$build_nonce", self.installer)
        self.assertNotIn("build=20261224-storage-sense1", self.installer)

    def test_startup_cleanup_unit_clears_all_allowlisted_user_caches_including_browsers(self):
        self.assertTrue(STARTUP_SERVICE.is_file(), "boot-time cleanup unit is missing")
        startup = STARTUP_SERVICE.read_text(encoding="utf-8")
        self.assertIn("# FLASH_KALI_CACHE_CLEANER_STARTUP_SERVICE_V1", startup)
        self.assertIn("Type=oneshot", startup)
        self.assertIn("RemainAfterExit=yes", startup)
        self.assertIn(
            "/usr/bin/python3 %h/.local/lib/flash-kali-cache-cleaner/flash_kali_cache_cleaner_cli.py --profile \"All user caches\" --user-only --yes --quick",
            startup,
        )
        self.assertNotIn("--storage-sense", startup)
        self.assertIn("All user caches", startup)
        self.assertNotIn("--disk-cleanup", startup)
        self.assertNotIn("apt-get", startup)
        self.assertIn("WantedBy=default.target", startup)

    def test_continuous_monitor_waits_for_startup_cleanup_to_finish(self):
        self.assertIn("Wants=flash-kali-cache-cleaner-startup.service", self.service)
        self.assertIn("After=flash-kali-cache-cleaner-startup.service", self.service)

    def test_installer_installs_enables_and_uninstalls_startup_cleanup_unit(self):
        self.assertIn('readonly STARTUP_SERVICE_NAME="flash-kali-cache-cleaner-startup.service"', self.installer)
        self.assertNotIn('fetch "systemd/user/$STARTUP_SERVICE_NAME"', self.installer)
        self.assertNotIn('install -m 0644 "$temp_dir/$STARTUP_SERVICE_NAME" "$UNIT_DIR/$STARTUP_SERVICE_NAME"', self.installer)
        self.assertIn('systemctl --user disable --now "$STARTUP_SERVICE_NAME"', self.installer)
        self.assertIn("root service now handles all managed homes", self.installer)
        self.assertIn('systemctl --user disable --now "$STARTUP_SERVICE_NAME"', self.installer)
        self.assertIn('"$UNIT_DIR/$STARTUP_SERVICE_NAME"', self.installer)

    def test_installer_installs_and_enables_root_owned_system_maintenance(self):
        self.assertIn('readonly SYSTEM_MODULE="flash_kali_cache_cleaner_system.py"', self.installer)
        self.assertIn('readonly SYSTEM_SERVICE_NAME="flash-kali-cache-cleaner-system.service"', self.installer)
        self.assertIn('fetch "$SYSTEM_MODULE" "$temp_dir/$SYSTEM_MODULE"', self.installer)
        self.assertIn('fetch "systemd/$SYSTEM_SERVICE_NAME" "$temp_dir/$SYSTEM_SERVICE_NAME"', self.installer)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_SYSTEM_V1", self.installer)
        self.assertIn("FLASH_KALI_CACHE_CLEANER_SYSTEM_SERVICE_V1", self.installer)
        self.assertIn('sudo install -o root -g root -m 0644 "$temp_dir/$SYSTEM_MODULE" "$SYSTEM_LIB_DIR/$SYSTEM_MODULE"', self.installer)
        self.assertIn('sudo install -o root -g root -m 0644 "$temp_dir/$CORE_MODULE" "$SYSTEM_LIB_DIR/$CORE_MODULE"', self.installer)
        self.assertIn('"$SYSTEM_LIB_DIR/$CORE_MODULE"', self.installer)
        self.assertIn('sudo systemctl enable "$SYSTEM_SERVICE_NAME"', self.installer)
        self.assertIn('sudo systemctl restart "$SYSTEM_SERVICE_NAME"', self.installer)
        self.assertIn('sudo systemctl disable --now "$SYSTEM_SERVICE_NAME"', self.installer)
        self.assertTrue(SYSTEM_HELPER.is_file())
        self.assertTrue(SYSTEM_SERVICE.is_file())
        self.assertIn("/usr/libexec/flash_kali_cache_cleaner_system.py", self.system_service)
        self.assertIn("User=root", self.system_service)
        self.assertIn("ProtectHome=no", self.system_service)
        self.assertIn("ProtectKernelModules=yes", self.system_service)
        self.assertIn("ProtectKernelTunables=yes", self.system_service)
        self.assertIn("NoNewPrivileges=yes", self.system_service)
        self.assertIn("Type=notify", self.system_service)
        self.assertIn("--watch --watch-interval 1 --watch-cooldown 300", self.system_service)
        self.assertIn("WatchdogSec=45s", self.system_service)
        self.assertIn("NotifyAccess=main", self.system_service)
        self.assertIn("Restart=always", self.system_service)
        self.assertIn("CPUWeight=10", self.system_service)
        self.assertIn("IOWeight=10", self.system_service)
        self.assertIn("MemoryHigh=64M", self.system_service)
        self.assertIn("Root background monitor", self.installer)
        self.assertIn("300-second cooldown", self.installer)
        self.assertIn("systemd watchdog 45-second heartbeat", self.installer)
        self.assertIn("64 MiB soft memory.high threshold", self.installer)

    def test_root_service_is_the_single_automatic_cleaner_without_user_lingering(self):
        self.assertFalse(TIMER.exists(), "daily timer must be removed from the repository")
        self.assertIn("Type=notify", self.system_service)
        self.assertIn("Restart=always", self.system_service)
        self.assertIn("RestartSec=10s", self.system_service)
        self.assertIn("WantedBy=multi-user.target", self.system_service)
        self.assertIn("--watch-interval 1", self.system_service)
        self.assertNotIn("ensure_user_linger", self.installer)
        self.assertNotIn("loginctl enable-linger", self.installer)

    def test_service_installer_removes_legacy_gui_and_shortcuts_without_deleting_user_files(self):
        self.assertIn("remove_legacy_gui()", self.installer)
        self.assertIn('"$APP_DIR/flash-kali-cache-cleaner-ui.py"', self.installer)
        self.assertIn('"$APP_DIR/flash_kali_cache_cleaner_core.py"', self.installer)
        self.assertIn('"$LAUNCHER_DIR/flash-kali-cache-cleaner.desktop"', self.installer)
        self.assertIn('"$desktop_shortcut"', self.installer)
        self.assertIn('"$HOME/Desktop/flash-kali-cache-cleaner.desktop"', self.installer)
        self.assertIn('rmdir -- "$APP_DIR"', self.installer)
        self.assertIn('[[ -L "$APP_DIR" ]]', self.installer)
        self.assertIn('[[ -L "$APP_DIR/__pycache__" ]]', self.installer)
        self.assertNotIn('rm -rf -- "$APP_DIR"', self.installer)
        self.assertIn("remove_legacy_gui", self.installer)

    def test_service_installer_does_not_install_or_launch_a_desktop_gui(self):
        self.assertNotIn("python3-tk", self.installer)
        self.assertNotIn("write_launcher()", self.installer)
        self.assertNotIn("gio set --type=string", self.installer)
        self.assertNotIn("flash-kali-cache-cleaner.desktop", self.installer.split("remove_legacy_gui()", 1)[-1].split("write_cli_launcher()", 1)[-1])

    def test_service_installer_keeps_cli_launcher_but_points_it_at_service_engine(self):
        self.assertIn('readonly BIN_DIR="$HOME/.local/bin"', self.installer)
        self.assertIn("write_cli_launcher()", self.installer)
        self.assertIn('mktemp "$BIN_DIR/.flash-kali-cache-cleaner.XXXXXX"', self.installer)
        self.assertIn('mv -fT -- "$temporary" "$destination"', self.installer)
        self.assertIn(r'exec /usr/bin/python3 "$LIB_DIR/$CLI_MODULE" "\$@"', self.installer)
        self.assertIn("write_cli_launcher", self.installer)
        self.assertIn('"$BIN_DIR/flash-kali-cache-cleaner"', self.installer)

    def test_uninstaller_removes_only_managed_timer_cli_and_python_module(self):
        self.assertIn("--uninstall", self.installer)
        self.assertIn('systemctl --user disable --now "$SERVICE_NAME"', self.installer)
        self.assertIn('systemctl --user disable --now "$TIMER_NAME"', self.installer)
        self.assertIn('"$UNIT_DIR/$TIMER_NAME"', self.installer)
        self.assertIn('"$UNIT_DIR/$SERVICE_NAME"', self.installer)
        self.assertIn('"$LIB_DIR/$CLI_MODULE"', self.installer)
        self.assertIn('"$LIB_DIR/$CORE_MODULE"', self.installer)
        self.assertNotIn('rm -rf -- "$HOME"', self.installer)

    def test_legacy_shell_entrypoint_only_bootstraps_the_python_cli(self):
        self.assertIn("flash_kali_cache_cleaner_cli.py", self.cleaner)
        self.assertIn("python3 -m py_compile", self.cleaner)
        self.assertNotIn("apt-get clean", self.cleaner)
        self.assertNotIn("find \"$target\" -mindepth", self.cleaner)

    def test_readme_documents_service_installation_and_management(self):
        readme = README.read_text(encoding="utf-8") if README.exists() else ""
        self.assertIn(
            "curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash",
            readme,
        )
        self.assertIn("sudo systemctl status flash-kali-cache-cleaner-system.service", readme)
        self.assertIn("all interactive user homes", readme.lower())
        self.assertIn("every second", readme.lower())
        self.assertIn("30 days", readme.lower())
        self.assertIn("hidden", readme.lower())
        self.assertNotIn("daily at 04:15", readme.lower())
        self.assertIn("--storage-sense", readme)
        self.assertIn("service-only", readme.lower())
        self.assertNotIn("flash-kali-cache-cleaner-ui.py", readme)
        self.assertNotIn("flash-kali-cache-cleaner-ui.sh", readme)
        self.assertNotIn("FLASH Cache Cleaner Desktop", readme)

    def test_service_uses_storage_sense_and_never_uses_root_apt_cleanup(self):
        self.assertIn("--storage-sense", self.service)
        self.assertIn("--disk-cleanup-on-critical", self.service)
        self.assertIn("--user-only", self.service)
        self.assertIn("--yes", self.service)
        self.assertIn("--quick", self.service)
        self.assertIn("--scheduled-cleanup-interval 86400", self.service)
        self.assertNotIn("sudo", self.service)
        self.assertNotIn("apt-get", self.service)

    def test_installer_documents_continuous_all_user_root_cleanup(self):
        self.assertIn("every second", self.installer.lower())
        self.assertIn("Storage Sense", self.installer)
        self.assertIn("low-space", self.installer)
        self.assertIn("daily", self.installer.lower())
        self.assertIn("24 hours", self.installer.lower())
        self.assertIn("interactive-user home directories", self.installer)
        self.assertIn("nologin/false-shell accounts", self.installer)
        self.assertIn("disabled", self.installer.lower())




    def test_installer_deploys_unified_maintenance_tools_and_cli_launcher(self):
        for value in (
            'readonly MAINTENANCE_MODULE="flash_kali_maintenance.py"',
            'readonly TOOLS_MODULE="flash_kali_cache_cleaner_tools.py"',
            'readonly TOOLS_LAUNCHER_NAME="flash-kali-cache-cleaner-tools"',
            'fetch "$MAINTENANCE_MODULE" "$temp_dir/$MAINTENANCE_MODULE"',
            'fetch "$TOOLS_MODULE" "$temp_dir/$TOOLS_MODULE"',
            "FLASH_KALI_MAINTENANCE_V1",
            "FLASH_KALI_CACHE_CLEANER_TOOLS_V1",
            'install -m 0644 "$temp_dir/$MAINTENANCE_MODULE" "$LIB_DIR/$MAINTENANCE_MODULE"',
            'install -m 0644 "$temp_dir/$TOOLS_MODULE" "$LIB_DIR/$TOOLS_MODULE"',
            "write_tools_launcher",
            'rm -f -- "$BIN_DIR/flash-kali-cache-cleaner" "$BIN_DIR/$TOOLS_LAUNCHER_NAME"',
            '"$LIB_DIR/$MAINTENANCE_MODULE"',
            '"$LIB_DIR/$TOOLS_MODULE"',
        ):
            with self.subTest(value=value):
                self.assertIn(value, self.installer)
        self.assertIn("flash-kali-cache-cleaner-tools", self.installer)
        self.assertIn("python3 -m py_compile", self.installer)


if __name__ == "__main__":
    unittest.main()
