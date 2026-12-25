#!/usr/bin/env python3
"""Contract tests for the FLASH single-GPU headless graphics installer."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "flash-intel-color.sh"
INSTALLER = ROOT / "install-flash-igpu-control-panel.sh"
GUI = ROOT / "flash-intel-control-center.py"


class FlashIGPUHeadlessInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.launcher = LAUNCHER.read_text(encoding="utf-8") if LAUNCHER.exists() else ""
        cls.installer = INSTALLER.read_text(encoding="utf-8") if INSTALLER.exists() else ""

    def test_graphical_control_center_has_been_removed(self):
        self.assertFalse(GUI.exists())
        for token in ("install_ui", "run_gui", "python3-tk", "Name=NVIDIA Control Panel", "Exec=\\\"$desktop_exec\\\" ui"):
            self.assertNotIn(token, self.launcher)
        self.assertIn("NVIDIA Control Panel.desktop", self.launcher)  # legacy shortcut cleanup only

    def test_installer_validates_and_runs_headless_graphics_installer(self):
        self.assertTrue(INSTALLER.is_file())
        self.assertIn("FLASH_IGPU_CONTROL_PANEL_INSTALLER_V1", self.installer)
        self.assertIn("flash-intel-color.sh", self.installer)
        self.assertIn("bash -n", self.installer)
        self.assertIn("install_headless_components()", self.installer)
        self.assertIn('bash "$TMP_DIR/flash-intel-color.sh" install', self.installer)
        result = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_does_not_advertise_or_create_a_gui_shortcut(self):
        self.assertIn("No graphical control center or desktop shortcut is installed.", self.installer)
        self.assertNotIn("NVIDIA Control Panel desktop shortcut", self.installer)
        self.assertNotIn("Name=NVIDIA Control Panel", self.launcher)

    def test_headless_installer_exposes_boot_persistent_intel_policy(self):
        for token in ("install_autotune_service", "SYSTEMD_AUTOTUNE_UNIT",
                      "flash-intel-autotune@", "autotune set-profile",
                      "flash_intel_autotune_service.py"):
            self.assertIn(token, self.launcher)

    def test_installer_defaults_to_persistent_maximum_performance(self):
        self.assertIn("configure --profile max-performance --interval 30", self.launcher)
        self.assertIn("max-performance", self.launcher)
        self.assertIn("flash-intel-autotune@", self.launcher)

    def test_installer_automatically_configures_color_power_and_video_defaults(self):
        for token in (
            "initialize_default_color_tuning",
            "has_active_colord_display_profile",
            "install_optional_power_profiles_daemon",
            "power-profiles-daemon.service",
            "configure-video --profile Standard",
            "configure --profile max-performance --interval 30",
            "MPV applies its profile on next launch",
        ):
            self.assertIn(token, self.launcher)

    def test_user_display_and_video_profiles_are_managed_outside_the_root_kernel_policy(self):
        for token in ("write_autostart", "apply --backend auto --quiet",
                      "XDG_SESSION_TYPE", "configure-video",
                      "autotune video set-profile"):
            self.assertIn(token, self.launcher)

    def test_optional_vendor_firmware_is_gated_to_detected_hardware(self):
        for token in ("install_optional_intel_graphics()", "install_optional_amd_firmware()",
                      '"0x8086"', '"0x1002"', "firmware-intel-graphics", "firmware-amd-graphics"):
            self.assertIn(token, self.launcher)

    def test_uninstaller_removes_gui_and_services_without_claiming_driver_replacement(self):
        uninstall = self.launcher.split("    uninstall)", 1)[1].split("    *)", 1)[0]
        for token in ("remove_legacy_gui_artifacts", "remove_autotune_service",
                      "remove_kernel_restore_service", "remove_kms_ctm_helper"):
            self.assertIn(token, uninstall)
        self.assertIn("in-kernel i915/Xe", self.installer)


if __name__ == "__main__":
    unittest.main()
