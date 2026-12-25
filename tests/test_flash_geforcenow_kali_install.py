#!/usr/bin/env python3
"""Installer contract tests for FLASH GeForce NOW on Kali."""
from pathlib import Path
import unittest

INSTALLER = Path(__file__).resolve().parents[1] / "install-flash-geforce-now-kali.sh"


class InstallerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_is_marked_as_the_kali_release(self):
        self.assertIn("# FLASH_GEFORCE_NOW_KALI_INSTALLER_V1", self.source)
        self.assertIn("Kali or a Debian-family distribution is required", self.source)

    def test_installer_fetches_the_flash_app_from_linux_tools_main(self):
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main", self.source)
        self.assertIn("flash-geforcenow-kali.py", self.source)
        self.assertIn("python3 -m py_compile", self.source)

    def test_installer_creates_desktop_and_menu_shortcuts(self):
        self.assertIn("FLASH GeForce NOW.desktop", self.source)
        self.assertIn("flash-geforce-now-kali.desktop", self.source)
        self.assertIn("X-FLASH-GFN-Managed=true", self.source)

    def test_installer_installs_chromium_and_desktop_launches_flash_profile(self):
        self.assertIn("add_missing chromium", self.source)
        self.assertIn('Exec="$BIN_FILE" --browser', self.source)
        self.assertIn("dedicated FLASH Chromium app profile", self.source)


    def test_installer_does_not_install_optional_gamescope_by_default(self):
        self.assertIn("INSTALL_UPSCALING=0", self.source)
        self.assertIn("--with-upscaling", self.source)
        self.assertIn('if [ "$INSTALL_UPSCALING" -eq 1 ]', self.source)
        self.assertIn("direct native-client launch", self.source)
        self.assertIn("Gamescope FSR/NIS is opt-in", self.source)

    def test_installer_describes_the_unified_kernel_hid_gamepad_path(self):
        self.assertIn("UHID", self.source)
        self.assertIn("evdev", self.source)
        self.assertIn("joydev", self.source)
        self.assertIn("Chromium", self.source)
        self.assertIn("--no-controller-bridge", self.source)

    def test_installer_propagates_the_same_pinned_ref_to_both_controller_helpers(self):
        self.assertIn('RAW_BASE="${FLASH_GFN_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"', self.source)
        self.assertIn('RAW_REF="${RAW_BASE#https://raw.githubusercontent.com/flashhez777/linux-tools/}"', self.source)
        self.assertIn("must exactly match the RAW_BASE revision", self.source)
        self.assertIn('FLASH_GFN_GAMEPAD_REF="$FLASH_GFN_GAMEPAD_REF"', self.source)
        self.assertIn('FLASH_GFN_RAW_BASE="$RAW_BASE"', self.source)
        self.assertIn('FLASH_GFN_INPUT_RAW_BASE="$RAW_BASE" bash "$BRIDGE_INSTALLER_FILE"', self.source)
        self.assertIn('bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall', self.source)

    def test_installer_enables_the_unified_uhid_controller_by_default(self):
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", self.source)
        self.assertIn("install-flash-geforce-now-controller-bridge.sh", self.source)
        self.assertIn('FLASH_GFN_INPUT_RAW_BASE="$RAW_BASE" bash "$BRIDGE_INSTALLER_FILE"', self.source)
        self.assertIn("Installing the unified FLASH UHID gamepad service", self.source)
        self.assertIn("flash-geforce-now-controller.service", self.source)
        self.assertIn("flash-hid-kernel-manager.service", self.source)
        self.assertIn("joydev", self.source)
        self.assertIn("systemctl is-active --quiet flash-geforce-now-controller.service", self.source)
        self.assertIn("--no-controller-bridge", self.source)
        self.assertNotIn('sudo env FLASH_GFN_GAMEPAD_REF="$FLASH_GFN_GAMEPAD_REF" FLASH_GFN_RAW_BASE="$RAW_BASE" \\\n        bash "$KERNEL_GAMEPAD_INSTALLER_FILE" \\\n', self.source)

    def test_uninstaller_removes_unified_service_then_legacy_kernel_driver_before_deleting_bundle(self):
        self.assertIn('sudo env FLASH_GFN_GAMEPAD_REF="$FLASH_GFN_GAMEPAD_REF" FLASH_GFN_RAW_BASE="$RAW_BASE" bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall', self.source)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE" --uninstall', self.source)
        self.assertLess(self.source.index('bash "$BRIDGE_INSTALLER_FILE" --uninstall'), self.source.index('bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall'))
        self.assertIn('HID_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller.service"', self.source)
        self.assertIn('HID_HELPER_SYSTEM_FILE="$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_hid_service.py"', self.source)
        self.assertIn('[ -f "$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_controller_bridge.py" ]', self.source)

    def test_installer_uses_live_official_flatpak_install_output(self):
        self.assertIn('if ! python3 "$APP_FILE" --install-native; then', self.source)
        self.assertIn("Download progress will remain visible in this console", self.source)
        self.assertNotIn("NATIVE_INSTALL_OUTPUT=", self.source)
        self.assertNotIn('$(python3 "$APP_FILE" --install-native', self.source)
        self.assertIn('flatpak info --user "$APP_ID"', self.source)
        self.assertIn("--no-native", self.source)
        self.assertNotIn("EOL runtimes are skipped.", self.source)
        self.assertIn('flatpak info --user "$APP_ID"', self.source)

    def test_installer_keeps_error_terminal_open_for_user_readback(self):
        self.assertIn('FLASH_INSTALL_NO_PAUSE:-0', self.source)
        self.assertIn('Press Enter to close this error message', self.source)
        self.assertIn('read -r _FLASH_INSTALL_ACK </dev/tty', self.source)

    def test_installer_downloads_and_validates_reversible_native_menu_integration(self):
        self.assertIn('flash_gfn_native_integration.py', self.source)
        self.assertIn('# FLASH_GFN_NATIVE_INTEGRATION_V1', self.source)
        self.assertIn('python3 -m py_compile "$DOWNLOADED" "$NATIVE_INTEGRATION_DOWNLOADED"', self.source)
        self.assertIn('install -m 0644 "$NATIVE_INTEGRATION_DOWNLOADED" "$NATIVE_INTEGRATION_FILE"', self.source)

    def test_installer_integrates_the_native_menu_entry_without_forcing_gamescope(self):
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --install --launcher "$BIN_FILE"', self.source)
        self.assertIn('flatpak info --user "$APP_ID"', self.source)
        self.assertIn("automatic FLASH network tuning and direct native launch", self.source)

    def test_uninstaller_restores_native_menu_entry_before_removing_flash_bundle(self):
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --remove', self.source)
        self.assertIn("Restoring the original NVIDIA GeForce NOW application-menu entry", self.source)
        self.assertIn('command -v python3 >/dev/null 2>&1 || fail "python3 is required to restore the NVIDIA menu entry safely."', self.source)
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --remove || fail "Native GeForce NOW menu restoration failed; refusing to remove the FLASH application files."', self.source)


    def test_installer_streams_internal_downloads_and_keeps_a_private_log(self):
        self.assertIn("download_file()", self.source)
        self.assertIn("--progress-bar", self.source)
        self.assertIn("--connect-timeout 15", self.source)
        self.assertIn("--proto '=https'", self.source)
        self.assertIn('INSTALL_LOG_FILE="$INSTALL_LOG_DIR/installer.log"', self.source)
        self.assertIn("Installer log:", self.source)
        self.assertIn("chmod 0600", self.source)

    def test_installer_exit_trap_preserves_terminal_on_unhandled_failure(self):
        self.assertIn("trap cleanup EXIT", self.source)
        self.assertIn("FAILURE_PROMPTED", self.source)
        self.assertIn("Installer exited unexpectedly with status", self.source)
        self.assertIn("pause_on_failure", self.source)

    def test_installer_rejects_root_and_exposes_safe_uninstall_flags(self):
        self.assertTrue('[[ $EUID -ne 0 ]]' in self.source or '$(id -u)" -ne 0' in self.source)
        self.assertIn("--uninstall", self.source)
        self.assertIn("--remove-native", self.source)

    def test_installer_does_not_spoof_location_or_rewrite_network(self):
        lowered = self.source.lower()
        self.assertNotIn("ip rule add", lowered)
        self.assertNotIn("geolocation.override", lowered)
        self.assertNotIn("ip spoof", lowered)
        self.assertTrue("spoof a country" in lowered or "does not spoof location" in lowered)


class PinnedKernelGamepadInstallContractTests(unittest.TestCase):
    def test_main_installer_pins_kernel_helper_to_same_repository_ref(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "install-flash-geforce-now-kali.sh").read_text(encoding="utf-8")
        self.assertIn("FLASH_GFN_RAW_BASE", script)
        self.assertIn("FLASH_GFN_GAMEPAD_REF", script)
        self.assertIn("install-flash-gfn-gamepad-kernel.sh", script)
        self.assertIn("sudo env", script)


if __name__ == "__main__":
    unittest.main()
