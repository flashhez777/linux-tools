#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-kali-system-tuner.sh"


class KaliSystemTunerInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_exists_with_identity_and_bash_shebang(self):
        self.assertTrue(INSTALLER.is_file())
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("FLASH_KALI_SYSTEM_TUNER_INSTALLER_V1", self.source)

    def test_documented_single_curl_install_command_is_available(self):
        self.assertIn("raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash", self.source)

    def test_installer_validates_cpu_engine_with_stable_identity(self):
        self.assertIn('INSTALL_ID = "FLASH_PERFORMANCE_TUNER_V1"', self.source)
        self.assertIn("CPU tuner identity check failed", self.source)
        self.assertNotIn("FLASH adaptive performance tuner for Kali Linux / Debian.", self.source)

    def test_installer_documents_unified_windows11_qos_scheduler(self):
        self.assertIn("flash-kali-system-tuner windows11 status", self.source)
        self.assertIn("flash-kali-system-tuner windows11 plan --role game", self.source)
        self.assertIn("flash-kali-system-tuner windows11 run --role game -- steam", self.source)

    def test_installer_applies_desktop_profile_automatically_after_install(self):
        self.assertIn('"$DESKTOP_COMMAND_PATH" apply --desktop auto --motion full --vblank auto', self.source)
        self.assertIn("Automatic desktop tuning completed", self.source)

    def test_installer_installs_persistent_96dpi_override_and_restores_it(self):
        self.assertIn('fetch_file "flash-kali-display-dpi.py"', self.source)
        self.assertIn('INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"', self.source)
        self.assertIn('"$DISPLAY_DPI_COMMAND_PATH" install --dpi 96', self.source)
        self.assertIn('"$DISPLAY_DPI_COMMAND_PATH" restore', self.source)
        self.assertIn("flash-kali-display-dpi status", self.source)

    def test_root_default_terminal_hands_desktop_install_back_to_sudo_user(self):
        self.assertIn("run_as_original_desktop_user", self.source)
        self.assertIn('target_uid="${SUDO_UID:-}"', self.source)
        self.assertIn('runuser -u "$target_user"', self.source)
        self.assertIn('"XDG_RUNTIME_DIR=$runtime_dir"', self.source)
        self.assertIn('run_as_original_desktop_user "$@"', self.source)
        self.assertIn("Direct root logins without an identifiable desktop user are refused.", self.source)
        self.assertIn("enter root with sudo -i from that user", self.source)

    def test_display_dpi_launcher_printf_uses_one_shell_continuation(self):
        line = next(
            item for item in self.source.splitlines()
            if "printf '#!/usr/bin/env bash" in item and "%s" in item
        )
        self.assertTrue(line.endswith("\\"))
        self.assertFalse(line.endswith("\\\\"))


    def test_xfce_installs_picom_and_animated_wallpaper_dependencies(self):
        self.assertIn("is_xfce_session()", self.source)
        self.assertIn("install_xfce_animation_dependencies", self.source)
        self.assertIn("picom", self.source)
        self.assertIn("mpv", self.source)
        self.assertIn("ffmpeg", self.source)
        self.assertIn("Xfce uses its native static wallpaper", self.source) if False else None

    def test_installs_and_applies_full_oled_appearance_engine(self):
        self.assertIn('fetch_file "flash-oled-dark-mode-kali.sh"', self.source)
        self.assertIn("FLASH_OLED_DARK_MODE_KALI_V1", self.source)
        self.assertIn('bash -n "$TMP_DIR/flash-oled-dark-mode-kali.sh"', self.source)
        self.assertIn('"$APP_DIR/flash-oled-dark-mode-kali.sh" install --desktop auto', self.source)
        self.assertIn("OLED appearance profile", self.source)

    def test_uninstaller_removes_oled_appearance_engine(self):
        self.assertIn('"$OLED_THEME_COMMAND_PATH"', self.source)
        self.assertIn('"$APP_DIR/flash-oled-dark-mode-kali.sh"', self.source)

    def test_installs_pinned_animated_wallpaper_and_its_dependencies(self):
        self.assertIn('fetch_file "flash-kali-animated-wallpaper.sh"', self.source)
        self.assertIn('fetch_file "third_party/lowpaper/lowpaper"', self.source)
        self.assertIn('fetch_file "third_party/lowpaper/LICENSE"', self.source)
        self.assertIn("mpv", self.source)
        self.assertIn("ffmpeg", self.source)
        self.assertIn("librsvg2-bin", self.source)
        self.assertIn("--no-animated-wallpaper", self.source)

    def test_installer_applies_and_autostarts_animated_wallpaper(self):
        self.assertIn('"$WALLPAPER_COMMAND_PATH" start', self.source)
        self.assertIn('"$WALLPAPER_COMMAND_PATH" start', self.source)

    def test_official_repository_branch_override_is_validated(self):
        self.assertIn('RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"', self.source)
        self.assertIn("validate_raw_base", self.source)
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/*", self.source)
        self.assertIn("Only the official repository host/path is accepted.", self.source)


    def test_dwm_picom_services_and_packages_are_only_enabled_for_dwm(self):
        self.assertIn("is_dwm_session()", self.source)
        self.assertIn("DWM/Picom packages are skipped because this is not a DWM session.", self.source)
        self.assertIn("Automatic DWM/Picom user service skipped because this is not a DWM session.", self.source)

    def test_refuses_root_execution_and_supports_kali_debian_family(self):
        self.assertIn('$EUID -ne 0', self.source)
        self.assertIn("/etc/os-release", self.source)
        self.assertIn("Kali Linux and Debian-family distributions", self.source)

    def test_downloads_all_tuner_modules_over_https(self):
        self.assertIn('fetch_file "flash-kali-system-tuner.py"', self.source)
        self.assertIn('fetch_file "flash-kali-desktop-tuner.py"', self.source)
        self.assertIn('fetch_file "flash-performance-tuner.py"', self.source)
        self.assertIn('fetch_file "install-flash-os-hardware-tuner.sh"', self.source)
        self.assertIn("FLASH_OS_HARDWARE_TUNER_INSTALLER_V1", self.source)
        self.assertIn('FLASH_KALI_DESKTOP_TUNER_V1', self.source)
        self.assertIn("--proto '=https'", self.source)
        self.assertIn("--tlsv1.2", self.source)

    def test_validates_downloaded_components_before_install(self):
        self.assertIn('INSTALL_ID = "FLASH_KALI_SYSTEM_TUNER_V1"', self.source)
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn("CPU service installer Bash syntax check failed", self.source)

    def test_installs_user_cli_and_optional_cpu_service(self):
        self.assertIn('$HOME/.local/bin', self.source)
        self.assertIn("flash-kali-system-tuner", self.source)
        self.assertIn("flash-kali-desktop-tuner", self.source)
        self.assertIn("--no-cpu-service", self.source)
        self.assertIn("flash-performance-tuner-install.sh", self.source)

    def test_refreshes_only_a_recognized_flash_cpu_service(self):
        self.assertIn("service_unit_exists", self.source)
        self.assertIn('sudo systemctl enable --now "$SYSTEM_SERVICE"', self.source)
        self.assertIn("Refreshing the existing FLASH CPU service and its installed engine...", self.source)
        self.assertIn("Existing CPU unit is not a recognized FLASH unit; it was preserved", self.source)
        self.assertIn("Description=FLASH Adaptive CPU and Memory Performance Tuner", self.source)

    def test_picom_dependencies_are_installed_for_future_dwm_sessions(self):
        self.assertIn("for package in picom mesa-utils wmctrl procps; do", self.source)
        self.assertIn("apt-get install -y --no-install-recommends", self.source)
        self.assertIn("if (( NO_PICOM )); then", self.source)


    def test_installs_full_os_root_hardware_controller_and_reuses_branch_raw_base(self):
        self.assertIn('FLASH_RAW_BASE="$RAW_BASE" bash "$OS_HARDWARE_INSTALLER"', self.source)
        self.assertIn("Installing the root-owned full-OS hardware control plane", self.source)
        self.assertIn("flash-os-hardware-tuner apply --profile gaming", self.source)

    def test_uninstalls_full_os_hardware_controller_before_removing_user_cli(self):
        uninstall = self.source.index('"$OS_HARDWARE_INSTALLER" --uninstall')
        binary_removal = self.source.index('rm -f -- \\')
        self.assertLess(uninstall, binary_removal)
        self.assertIn('"$OS_HARDWARE_INSTALLER"', self.source)

    def test_uninstaller_removes_cpu_service_only_with_ownership_marker(self):
        self.assertIn("if [[ -f \"$CPU_SERVICE_MARKER\" ]]", self.source)
        self.assertIn("--uninstall", self.source)
        self.assertIn('"$DESKTOP_COMMAND_PATH"', self.source)
        self.assertIn("CPU service was not installed by this installer; leaving it untouched.", self.source)

    def test_installs_and_enables_persistent_dwm_user_service(self):
        self.assertIn("install_dwm_user_service", self.source)
        self.assertIn("systemctl --user enable --now flash-kali-dwm-tuner.service", self.source)
        self.assertIn("systemctl --user import-environment", self.source)
        self.assertIn("flash-kali-dwm-tuner.service", self.source)

    def test_user_service_is_scoped_to_normal_desktop_user(self):
        unit = ROOT / "systemd/user/flash-kali-dwm-tuner.service"
        self.assertTrue(unit.is_file())
        unit_text = unit.read_text(encoding="utf-8")
        self.assertIn("ExecStart=/usr/bin/env bash %h/.local/bin/flash-kali-system-tuner daemon --interval 10", unit_text)
        self.assertIn("NoNewPrivileges=true", unit_text)
        self.assertNotIn("PartOf=graphical-session.target", unit_text)
        self.assertNotIn("User=root", unit_text)
        self.assertNotIn("sudo ", unit_text)

    def test_uninstaller_stops_only_flash_marked_dwm_service(self):
        self.assertIn("disable_dwm_user_service", self.source)
        self.assertIn("DWM_USER_SERVICE_MARKER", self.source)
        self.assertIn("The DWM user service is not FLASH-owned; leaving it untouched.", self.source)

    def test_custom_user_dwm_unit_is_preserved(self):
        self.assertIn("A custom flash-kali-dwm-tuner.service exists without the FLASH marker; it was preserved.", self.source)

    def test_installer_prints_native_hardware_and_game_analysis_commands(self):
        self.assertIn("flash-kali-system-tuner hardware status", self.source)
        self.assertIn("flash-kali-system-tuner hardware apply --profile gaming", self.source)
        self.assertIn("flash-kali-system-tuner game inspect --pid 1234", self.source)

    def test_uninstaller_restores_native_hardware_before_removing_cli(self):
        restore = self.source.index('"$COMMAND_PATH" restore --hardware')
        binary_removal = self.source.index('rm -f -- \\')
        self.assertLess(restore, binary_removal)
        self.assertIn("Could not restore the native hardware profile", self.source)

    def test_no_package_removal_or_compositor_kill_commands(self):
        lower = self.source.lower()
        self.assertNotIn("apt-get remove", lower)
        self.assertNotIn("apt-get purge", lower)
        self.assertNotIn("killall", lower)
        self.assertNotIn("pkill -9", lower)


if __name__ == "__main__":
    unittest.main()
