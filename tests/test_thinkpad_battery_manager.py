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
        self.assertIn('install -y --no-install-recommends tlp', self.source)
        self.assertIn('DPkg::Lock::Timeout=', self.source)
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

    def test_waits_for_active_package_manager_locks(self):
        self.assertIn("wait_for_apt_locks()", self.source)
        self.assertIn("/var/lib/dpkg/lock-frontend", self.source)
        self.assertIn("/var/lib/dpkg/lock", self.source)
        self.assertIn("/var/lib/apt/lists/lock", self.source)
        self.assertIn("/var/cache/apt/archives/lock", self.source)
        self.assertIn("fuser -s", self.source)

    def test_apt_lock_wait_has_a_bounded_timeout(self):
        self.assertIn("APT_LOCK_TIMEOUT=900", self.source)
        self.assertIn("APT_LOCK_POLL_INTERVAL=5", self.source)
        self.assertIn("Timed out waiting for APT locks", self.source)

    def test_dpkg_install_uses_native_lock_timeout(self):
        self.assertIn("DPkg::Lock::Timeout=", self.source)

    def test_never_deletes_lock_files_or_kills_package_manager(self):
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock-frontend", self.source)
        self.assertNotIn("kill -9", self.source)
        self.assertNotIn("pkill -9", self.source)


if __name__ == "__main__":
    unittest.main()
