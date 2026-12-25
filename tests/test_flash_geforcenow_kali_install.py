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


    def test_installer_adds_gamescope_only_when_the_package_is_available(self):
        self.assertIn("apt-cache show gamescope", self.source)
        self.assertIn("add_missing gamescope", self.source)
        self.assertIn("optional FSR/NIS upscaling runtime", self.source)
        self.assertIn("Gamescope is not available in the configured APT repositories", self.source)

    def test_installer_prints_optional_controller_bridge_info_line(self):
        self.assertIn(
            'log "Optional controller compatibility bridge is bundled but not enabled; '
            'use --install-controller-bridge from a terminal if Chromium cannot see a Linux-detected gamepad."',
            self.source,
        )

    def test_installer_enables_controller_bridge_and_dependencies_by_default(self):
        self.assertIn("INSTALL_CONTROLLER_BRIDGE=1", self.source)
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE"', self.source)
        self.assertIn("Installing the controller bridge and all required dependencies", self.source)
        self.assertIn("--no-controller-bridge", self.source)
        self.assertIn("systemctl is-active --quiet flash-geforce-now-controller-bridge.service", self.source)

    def test_uninstaller_removes_controller_bridge_before_deleting_bundle(self):
        self.assertIn('bash "$BRIDGE_INSTALLER_FILE" --uninstall', self.source)
        self.assertIn('BRIDGE_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"', self.source)

    def test_installer_delegates_native_runtime_validation_to_manifest_aware_app(self):
        self.assertIn('python3 "$APP_FILE" --install-native', self.source)
        self.assertIn("Inspecting NVIDIA's published Flatpak runtime requirement", self.source)
        self.assertIn("EOL runtimes are skipped.", self.source)
        self.assertIn("Native NVIDIA Flatpak skipped:", self.source)
        self.assertIn("--no-native", self.source)
        self.assertNotIn('FREEDESKTOP_RUNTIME="org.freedesktop.Platform//24.08"', self.source)
        self.assertNotIn('flatpak install --user --noninteractive --assumeyes --or-update "$FLATHUB_REMOTE" "$FREEDESKTOP_RUNTIME"', self.source)

    def test_installer_downloads_and_validates_reversible_native_menu_integration(self):
        self.assertIn('flash_gfn_native_integration.py', self.source)
        self.assertIn('# FLASH_GFN_NATIVE_INTEGRATION_V1', self.source)
        self.assertIn('python3 -m py_compile "$DOWNLOADED" "$NATIVE_INTEGRATION_DOWNLOADED" "$STEAM_INPUT_DOWNLOADED"', self.source)
        self.assertIn('install -m 0644 "$NATIVE_INTEGRATION_DOWNLOADED" "$NATIVE_INTEGRATION_FILE"', self.source)

    def test_installer_integrates_the_official_native_menu_entry_when_flatpak_is_present(self):
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --install --launcher "$BIN_FILE"', self.source)
        self.assertIn('flatpak info "$APP_ID"', self.source)
        self.assertIn("automatic FLASH network tuning and Gamescope FSR", self.source)

    def test_uninstaller_restores_native_menu_entry_before_removing_flash_bundle(self):
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --remove', self.source)
        self.assertIn("Restoring the original NVIDIA GeForce NOW application-menu entry", self.source)
        self.assertIn('command -v python3 >/dev/null 2>&1 || fail "python3 is required to restore the NVIDIA menu entry safely."', self.source)
        self.assertIn('python3 "$NATIVE_INTEGRATION_FILE" --remove || fail "Native GeForce NOW menu restoration failed; refusing to remove the FLASH application files."', self.source)

    def test_installer_bundles_the_steam_input_shortcut_manager(self):
        self.assertIn('flash_gfn_steam_input.py', self.source)
        self.assertIn('# FLASH_GFN_STEAM_INPUT_V1', self.source)
        self.assertIn('install -m 0644 "$STEAM_INPUT_DOWNLOADED" "$STEAM_INPUT_FILE"', self.source)
        self.assertIn('"$BIN_FILE" --steam-input-install', self.source)

    def test_installer_attempts_steam_shortcut_registration_only_when_steam_exists(self):
        self.assertIn('command -v steam >/dev/null 2>&1', self.source)
        self.assertIn('flatpak info com.valvesoftware.Steam', self.source)
        self.assertIn('Close Steam fully, sign in once if needed', self.source)

    def test_uninstaller_removes_only_managed_steam_shortcut_before_deleting_app_bundle(self):
        self.assertIn('python3 "$STEAM_INPUT_FILE" --remove', self.source)
        self.assertIn("Removing only the FLASH GeForce NOW Steam Input library shortcut", self.source)
        self.assertIn("Steam Input shortcut removal failed; close Steam and retry uninstall", self.source)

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


if __name__ == "__main__":
    unittest.main()
