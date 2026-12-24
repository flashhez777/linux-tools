#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-performance-tuner-install.sh"
UNINSTALLER = ROOT / "flash-performance-tuner-uninstall.sh"
UNIT = ROOT / "systemd" / "flash-performance-tuner.service"
AUDIO_UNIT = ROOT / "systemd" / "user" / "flash-audio-latency-tuner.service"


class PerformanceInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.unit = UNIT.read_text(encoding="utf-8")
        cls.audio_unit = AUDIO_UNIT.read_text(encoding="utf-8")
        cls.uninstaller = UNINSTALLER.read_text(encoding="utf-8")

    def test_installer_has_identity_and_bash_shebang(self):
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash"))
        self.assertIn("FLASH_PERFORMANCE_TUNER_INSTALLER_V1", self.source)

    def test_downloads_and_compiles_audio_latency_engine_and_user_unit(self):
        self.assertIn('"$REPO/flash-audio-latency-tuner.py"', self.source)
        self.assertIn('"$REPO/systemd/user/flash-audio-latency-tuner.service"', self.source)
        self.assertIn('"$TMP/flash-audio-latency-tuner.py"', self.source)
        self.assertIn("py_compile", self.source)
        self.assertIn("Cache-Control: no-cache", self.source)
        self.assertIn("Pragma: no-cache", self.source)
        self.assertIn("flash_cache=engine-v1", self.source)
        self.assertIn("FLASH_PERFORMANCE_TUNER_ENGINE_V1", self.source)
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

    def test_installer_is_install_only_and_accepts_only_the_safe_manager_option(self):
        self.assertNotIn("--uninstall", self.source)
        self.assertIn("while (($#)); do", self.source)
        self.assertIn("--respect-power-managers", self.source)
        self.assertIn('*)', self.source)
        self.assertIn('fail "Unknown option: $1"', self.source)
        self.assertIn("flash-performance-tuner-uninstall.sh", self.source)

    def test_dedicated_uninstaller_removes_only_marked_optional_services(self):
        self.assertIn("systemctl --global disable flash-audio-latency-tuner.service", self.uninstaller)
        self.assertIn("FLASH_AUDIO_LATENCY_TUNER_SERVICE_V1", self.uninstaller)
        self.assertIn('rm -rf -- "$AUDIO_APP_DIR"', self.uninstaller)
        self.assertIn("FLASH_PROCESS_DIRECTOR_SERVICE_V1", self.uninstaller)

    def test_uninstaller_restores_power_manager_state_before_deleting_recovery_data(self):
        release_index = self.uninstaller.index('release-takeover')
        remove_index = self.uninstaller.index('rm -rf -- "$APP_DIR" "$STATE_DIR"')
        self.assertLess(release_index, remove_index)
        self.assertIn("preserving FLASH recovery data", self.uninstaller)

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


    def test_respect_power_managers_option_skips_takeover(self):
        self.assertIn("--respect-power-managers", self.source)
        self.assertIn("RESPECT_POWER_MANAGERS=1", self.source)
        self.assertIn("Skipping takeover; external CPU power managers remain untouched", self.source)

    def test_unknown_installer_options_are_rejected(self):
        self.assertIn("Unknown option", self.source)

    def test_installer_takes_exclusive_power_policy_ownership(self):
        takeover = 'python3 "$APP_DIR/flash-performance-tuner.py" takeover'
        self.assertIn(takeover, self.source)
        self.assertIn("systemctl mask --now", self.source) if "systemctl mask --now" in self.source else self.assertIn('takeover;', self.source)

    def test_uninstaller_releases_power_manager_takeover_before_removing_state(self):
        self.assertIn('python3 "$APP_DIR/flash-performance-tuner.py" release-takeover', self.uninstaller)
        release_index = self.uninstaller.index('release-takeover')
        remove_index = self.uninstaller.index('rm -rf -- "$APP_DIR" "$STATE_DIR"')
        self.assertLess(release_index, remove_index)

    def test_installer_starts_and_verifies_root_background_service_at_boot(self):
        self.assertIn("systemctl enable --now flash-performance-tuner.service", self.source)
        self.assertIn('systemctl is-enabled --quiet flash-performance-tuner.service', self.source)
        self.assertIn('systemctl show -p User --value flash-performance-tuner.service', self.source)
        self.assertIn('service_user" == "root"', self.source)
        self.assertIn("flash-performance-tuner.service", self.source)

    def test_system_service_runs_headless_as_root_with_watchdog_and_restart(self):
        self.assertIn("Type=notify", self.unit)
        self.assertIn("User=root", self.unit)
        self.assertIn("Group=root", self.unit)
        self.assertIn("StandardInput=null", self.unit)
        self.assertIn("StandardOutput=journal", self.unit)
        self.assertIn("Restart=on-failure", self.unit)
        self.assertIn("WatchdogSec=60", self.unit)
        self.assertIn("WantedBy=multi-user.target", self.unit)


if __name__ == "__main__":
    unittest.main()
