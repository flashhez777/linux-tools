#!/usr/bin/env python3
"""Contract tests for the unified FLASH performance suite installer."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-performance-suite-install.sh"
ENGINE_SCRIPT = ROOT / "flash-performance-tuner.py"


class FlashPerformanceSuiteInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""
        cls.engine_source = ENGINE_SCRIPT.read_text(encoding="utf-8") if ENGINE_SCRIPT.exists() else ""

    def test_installer_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "Unified performance suite installer is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_runs_as_desktop_user_and_requests_sudo_explicitly(self):
        self.assertIn("[[ $EUID -ne 0 ]]", self.source)
        self.assertIn("sudo -v", self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_downloads_and_validates_every_existing_performance_component(self):
        for filename in (
            "flash-performance-tuner.py",
            "flash-performance-tuner-install.sh",
            "systemd/flash-performance-tuner.service",
            "flash-intel-color.sh",
            "thinkpad-battery-manager.sh",
        ):
            self.assertIn(filename, self.source)
        self.assertIn("bash -n", self.source)
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn("FLASH_THINKPAD_BATTERY_MANAGER_V1", self.source)


    def test_adaptive_engine_identity_uses_a_stable_versioned_marker(self):
        marker = "# FLASH_PERFORMANCE_TUNER_ENGINE_V1"
        self.assertIn(marker, self.engine_source)
        self.assertIn(f"grep -Fq '{marker}' \"$engine\"", self.source)
        self.assertNotIn("grep -Fq 'FLASH Adaptive Performance Tuner'", self.source)

    def test_engine_download_bypasses_raw_file_caches(self):
        self.assertIn("Cache-Control: no-cache", self.source)
        self.assertIn("Pragma: no-cache", self.source)
        self.assertIn("flash_cache=", self.source)

    def test_engine_identity_accepts_marker_or_verified_compatible_versioned_engine(self):
        self.assertIn("FLASH_PERFORMANCE_TUNER_ENGINE_V1", self.source)
        self.assertIn("ast.parse", self.source)
        self.assertIn("run_daemon", self.source)
        self.assertIn("VERSION", self.source)
        self.assertIn("module_doc", self.source)
        self.assertIn("legacy-compatible", self.source)

    def test_graphics_control_center_is_gated_to_supported_vendor_display_devices(self):
        for vendor in ("0x8086", "0x1002", "0x10de"):
            self.assertIn(vendor, self.source)
        self.assertIn('[[ "$class" == 0x03* ]]', self.source)
        self.assertIn('bash "$TMP/flash-intel-color.sh" install', self.source)
        self.assertNotIn('sudo bash "$TMP/flash-intel-color.sh" install', self.source)
        self.assertIn('bash "$TMP/flash-intel-color.sh" autostart enable', self.source)

    def test_thinkpad_tlp_is_gated_by_model_battery_support_and_conflicts(self):
        self.assertIn("*ThinkPad*", self.source)
        self.assertIn("charge_control_start_threshold", self.source)
        self.assertIn("charge_control_end_threshold", self.source)
        self.assertIn('sudo bash "$TMP/thinkpad-battery-manager.sh" --root-install', self.source)
        for service in (
            "power-profiles-daemon.service",
            "auto-cpufreq.service",
            "tuned.service",
            "intel-lpmd.service",
            "laptop-mode.service",
            "system76-power.service",
        ):
            self.assertIn(service, self.source)

    def test_competing_power_managers_are_never_disabled(self):
        for command in (
            "systemctl disable --now power-profiles-daemon.service",
            "systemctl disable --now auto-cpufreq.service",
            "systemctl disable --now tuned.service",
            "systemctl disable --now intel-lpmd.service",
        ):
            self.assertNotIn(command, self.source)

    def test_supports_respect_power_managers_mode_without_forcing_takeover(self):
        self.assertIn("--respect-power-managers", self.source)
        self.assertIn('if (( RESPECT_POWER_MANAGERS )); then', self.source)
        self.assertIn('--respect-power-managers', self.source)
        self.assertIn("--respect-power-managers", self.source)
        self.assertIn('sudo bash "$TMP/flash-performance-tuner-install.sh" --respect-power-managers', self.source)

    def test_can_skip_optional_thinkpad_charge_threshold_changes(self):
        self.assertIn("--skip-thinkpad-battery", self.source)
        self.assertIn("SKIP_THINKPAD_BATTERY=1", self.source)
        self.assertIn("ThinkPad battery policy skipped by request", self.source)

    def test_control_center_is_enabled_for_supported_intel_amd_and_nvidia_display_devices(self):
        for vendor in ('0x8086', '0x1002', '0x10de'):
            self.assertIn(vendor, self.source)
        self.assertIn('DISPLAY_GPU=1', self.source)
        self.assertIn('bash "$TMP/flash-intel-color.sh" install', self.source)

    def test_graphics_installer_failure_is_logged_and_does_not_abort_cpu_ram_suite(self):
        self.assertIn("graphics-install.log", self.source)
        self.assertIn("tee \"$GRAPHICS_LOG\"", self.source)
        self.assertIn("tail -n", self.source)
        self.assertIn("GRAPHICS_STATUS", self.source)
        self.assertNotIn('fail "Graphics Control Center installation failed.', self.source)

    def test_adaptive_service_is_installed_and_verified(self):
        self.assertIn('sudo bash "$TMP/flash-performance-tuner-install.sh"', self.source)
        self.assertIn("systemctl is-enabled --quiet flash-performance-tuner.service", self.source)
        self.assertIn("systemctl is-active --quiet flash-performance-tuner.service", self.source)


if __name__ == "__main__":
    unittest.main()
