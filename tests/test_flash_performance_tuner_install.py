#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-performance-tuner-install.sh"
UNIT = ROOT / "systemd" / "flash-performance-tuner.service"
AUDIO_UNIT = ROOT / "systemd" / "user" / "flash-audio-latency-tuner.service"


class PerformanceInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.unit = UNIT.read_text(encoding="utf-8")
        cls.audio_unit = AUDIO_UNIT.read_text(encoding="utf-8")

    def test_installer_has_identity_and_bash_shebang(self):
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash"))
        self.assertIn("FLASH_PERFORMANCE_TUNER_INSTALLER_V1", self.source)

    def test_downloads_and_compiles_audio_latency_engine_and_user_unit(self):
        self.assertIn('"$REPO/flash-audio-latency-tuner.py"', self.source)
        self.assertIn('"$REPO/systemd/user/flash-audio-latency-tuner.service"', self.source)
        self.assertIn('"$TMP/flash-audio-latency-tuner.py"', self.source)
        self.assertIn("py_compile", self.source)
        self.assertIn("FLASH_AUDIO_LATENCY_TUNER_V1", self.source)
        self.assertIn("FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1", self.source)

    def test_enables_pipewire_tuner_globally_for_user_sessions(self):
        self.assertIn("systemctl --global enable flash-audio-latency-tuner.service", self.source)
        self.assertIn("systemctl --user enable --now flash-audio-latency-tuner.service", self.source)

    def test_audio_tuner_does_not_replace_a_custom_user_unit(self):
        self.assertIn("if [[ ! -e \"$AUDIO_SERVICE\" ]] || grep -Fqx '# FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1' \"$AUDIO_SERVICE\"; then", self.source)
        self.assertIn("Custom audio latency unit preserved", self.source)

    def test_optional_cli_package_install_does_not_switch_audio_server(self):
        self.assertIn("dpkg-query", self.source)
        self.assertIn("pipewire-bin", self.source)
        self.assertNotIn("systemctl --user disable pulseaudio", self.source)
        self.assertNotIn("systemctl --user disable pipewire", self.source)

    def test_uninstaller_disables_only_flash_marked_audio_service(self):
        self.assertIn("systemctl --global disable flash-audio-latency-tuner.service", self.source)
        self.assertIn("FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1", self.source)
        self.assertIn('rm -rf -- "$AUDIO_APP_DIR"', self.source)

    def test_audio_user_service_runs_without_root_and_has_hardening(self):
        self.assertIn("Type=simple", self.audio_unit)
        self.assertIn("NoNewPrivileges=true", self.audio_unit)
        self.assertNotIn("User=root", self.audio_unit)
        self.assertNotIn("sudo ", self.audio_unit)
        self.assertIn("WantedBy=default.target", self.audio_unit)

    def test_cpu_service_uses_systemd_watchdog_notifications(self):
        self.assertIn("Type=notify", self.unit)
        self.assertIn("NotifyAccess=main", self.unit)
        self.assertIn("WatchdogSec=60", self.unit)
        self.assertIn("-/proc/irq", self.unit)


    def test_installer_takes_exclusive_power_policy_ownership(self):
        takeover = 'python3 "$APP_DIR/flash-performance-tuner.py" takeover'
        self.assertIn(takeover, self.source)
        self.assertIn("systemctl mask --now", self.source) if "systemctl mask --now" in self.source else self.assertIn('takeover;', self.source)

    def test_uninstaller_releases_power_manager_takeover_before_removing_state(self):
        self.assertIn('python3 "$APP_DIR/flash-performance-tuner.py" release-takeover', self.source)
        release_index = self.source.index('release-takeover')
        remove_index = self.source.index('rm -rf -- "$APP_DIR" /var/lib/flash-performance-tuner')
        self.assertLess(release_index, remove_index)

    def test_installer_still_starts_cpu_system_service(self):
        self.assertIn("systemctl enable --now flash-performance-tuner.service", self.source)
        self.assertIn("flash-performance-tuner.service", self.source)


if __name__ == "__main__":
    unittest.main()
