#!/usr/bin/env python3
"""Contract tests for the FLASH ThinkPad battery manager."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "thinkpad-battery-manager.sh"


class ThinkPadBatteryManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SCRIPT.exists():
            cls.source = SCRIPT.read_text(encoding="utf-8")
        else:
            cls.source = ""

    def test_installer_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "ThinkPad battery installer is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unprivileged_entrypoint_downloads_latest_repository_copy(self):
        self.assertIn(
            "https://raw.githubusercontent.com/flashhez777/linux-tools/main/thinkpad-battery-manager.sh",
            self.source,
        )
        self.assertIn("sudo", self.source)
        self.assertIn("bash -n", self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_default_thresholds_are_85_and_88(self):
        self.assertIn("START_THRESHOLD=85", self.source)
        self.assertIn("STOP_THRESHOLD=88", self.source)

    def test_installs_tlp_without_full_system_upgrade(self):
        self.assertIn("apt-get update", self.source)
        self.assertIn("apt-get install", self.source)
        self.assertIn("tlp", self.source)
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)

    def test_discovers_battery_devices_instead_of_hardcoding_bat0(self):
        self.assertIn("/sys/class/power_supply/BAT", self.source)
        self.assertIn("charge_control_start_threshold", self.source)
        self.assertIn("charge_control_end_threshold", self.source)
        self.assertNotIn('BATTERY_ID="BAT0"', self.source)

    def test_backups_existing_tlp_config_and_preserves_unmanaged_settings(self):
        self.assertIn(".bak.$(date +%Y%m%d-%H%M%S)", self.source)
        self.assertIn("BEGIN FLASH THINKPAD BATTERY MANAGER", self.source)
        self.assertIn("END FLASH THINKPAD BATTERY MANAGER", self.source)

    def test_warns_about_conflicting_power_managers_without_disabling_them(self):
        self.assertIn("auto-cpufreq.service", self.source)
        self.assertIn("power-profiles-daemon.service", self.source)
        self.assertIn("tuned.service", self.source)
        self.assertNotIn("systemctl disable --now auto-cpufreq.service", self.source)
        self.assertNotIn("systemctl disable --now power-profiles-daemon.service", self.source)

    def test_live_thresholds_are_verified_after_tlp_application(self):
        self.assertIn("tlp start", self.source)
        self.assertIn("LIVE_STOP", self.source)
        self.assertIn('"$STOP_THRESHOLD"', self.source)

    def test_systemd_automates_thresholds_at_boot_and_after_resume(self):
        self.assertIn("systemctl enable tlp.service", self.source)
        self.assertIn("systemctl is-enabled --quiet tlp.service", self.source)
        self.assertIn("/usr/lib/systemd/system-sleep/tlp", self.source)
        self.assertIn("/lib/systemd/system-sleep/tlp", self.source)
        self.assertIn("TLP suspend/resume automation detected", self.source)
        self.assertIn("tlp start", self.source)


if __name__ == "__main__":
    unittest.main()
