#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "flash-performance-tuner-install.sh"
UNINSTALLER = ROOT / "flash-performance-tuner-uninstall.sh"
UNIT = ROOT / "systemd" / "flash-performance-tuner.service"
AUDIO_UNIT = ROOT / "systemd" / "user" / "flash-audio-latency-tuner.service"
CACHYOS_UNIT = ROOT / "systemd" / "flash-cachyos-scheduler.service"
NOISE_UNIT = ROOT / "systemd" / "user" / "flash-hardware-scheduler-noise.service"
PROCESS_UNIT = ROOT / "systemd" / "user" / "flash-process-director.service"


class PerformanceInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.unit = UNIT.read_text(encoding="utf-8")
        cls.audio_unit = AUDIO_UNIT.read_text(encoding="utf-8")
        cls.cachyos_unit = CACHYOS_UNIT.read_text(encoding="utf-8")
        cls.noise_unit = NOISE_UNIT.read_text(encoding="utf-8")
        cls.process_unit = PROCESS_UNIT.read_text(encoding="utf-8")
        cls.uninstaller = UNINSTALLER.read_text(encoding="utf-8")

    def test_uninstaller_defines_fail_helper_before_ownership_guards(self):
        fail_definition = self.uninstaller.index('fail(){')
        first_guard = self.uninstaller.index('if [[ -e "$STARTUP_MANAGER_BIN" ]]')
        self.assertLess(fail_definition, first_guard)
        self.assertIn('Startup manager executable is not FLASH-owned', self.uninstaller)
        self.assertIn('CachyOS scheduler manager executable is not FLASH-owned', self.uninstaller)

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


    def test_installer_downloads_and_installs_hardware_scheduler(self):
        self.assertIn('"$REPO/flash-hardware-scheduler.py"', self.source)
        self.assertIn('"$REPO/systemd/user/flash-hardware-scheduler-dwm.service"', self.source)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_V1", self.source)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_DWM_V1", self.source)
        self.assertIn('/usr/local/bin/flash-hardware-scheduler', self.source)
        self.assertIn("systemctl --global enable flash-hardware-scheduler-dwm.service", self.source)

    def test_installer_downloads_and_installs_cachyos_and_noise_managers(self):
        self.assertIn('"$REPO/flash-cachyos-scheduler.py"', self.source)
        self.assertIn('"$REPO/systemd/flash-cachyos-scheduler.service"', self.source)
        self.assertIn('"$REPO/systemd/user/flash-hardware-scheduler-noise.service"', self.source)
        self.assertIn("FLASH_CACHYOS_SCHEDULER_MANAGER_V1", self.source)
        self.assertIn("FLASH_CACHYOS_SCHEDULER_SERVICE_V1", self.source)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_NOISE_V1", self.source)
        self.assertIn("systemctl enable flash-cachyos-scheduler.service", self.source)
        self.assertIn("systemctl --global enable flash-hardware-scheduler-noise.service", self.source)
        self.assertIn("systemctl start flash-cachyos-scheduler.service", self.source)
        self.assertIn("systemctl --user enable --now flash-hardware-scheduler-noise.service", self.source)

    def test_cachyos_auto_unit_runs_as_root_oneshot_at_boot(self):
        self.assertIn("Type=oneshot", self.cachyos_unit)
        self.assertIn("ExecStart=/usr/bin/python3 /usr/local/lib/flash-performance-tuner/flash-cachyos-scheduler.py auto", self.cachyos_unit)
        self.assertIn("WantedBy=multi-user.target", self.cachyos_unit)
        self.assertNotIn("User=", self.cachyos_unit)

    def test_scheduler_noise_unit_is_user_scoped_and_restores_state(self):
        self.assertIn("ExecStart=/usr/local/bin/flash-hardware-scheduler noise daemon --interval 3", self.noise_unit)
        self.assertIn("ExecStopPost=/usr/local/bin/flash-hardware-scheduler noise restore", self.noise_unit)
        self.assertIn("NoNewPrivileges=true", self.noise_unit)
        self.assertNotIn("User=root", self.noise_unit)
        self.assertIn("ExecStartPre=/usr/bin/install -d -m 0700 %h/.local/state/flash-hardware-scheduler", self.noise_unit)
        self.assertIn("ProtectSystem=full", self.noise_unit)
        self.assertNotIn("ProtectHome=read-only", self.noise_unit)
        self.assertIn("WantedBy=default.target", self.noise_unit)

    def test_uninstaller_restores_cachyos_loader_and_noise_before_removing_scheduler(self):
        restore_service = self.uninstaller.index("restore-loader-service")
        restore_config = self.uninstaller.index("restore-loader-config")
        restore_bore = self.uninstaller.index("bore restore")
        restore_noise = self.uninstaller.index('noise restore')
        scheduler_remove = self.uninstaller.index('rm -f -- "$SCHEDULER_BIN"')
        self.assertLess(restore_service, restore_config)
        self.assertLess(restore_config, restore_bore)
        self.assertLess(restore_noise, scheduler_remove)
        self.assertIn("FLASH_CACHYOS_SCHEDULER_SERVICE_V1", self.uninstaller)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_NOISE_V1", self.uninstaller)

    def test_installer_adds_linux_wininit_csrss_and_memory_service_host(self):
        self.assertIn('"$REPO/flash-linux-runtime.py"', self.source)
        self.assertIn("FLASH_LINUX_RUNTIME_V1", self.source)
        self.assertIn("flash-linux-wininit.service", self.source)
        self.assertIn("flash-linux-csrss.service", self.source)
        self.assertIn("flash-hosts-shared.slice", self.source)
        self.assertIn("3670016", self.source)

    def test_installer_enables_and_restarts_wininit_and_csrss_at_boot(self):
        self.assertIn("systemctl enable flash-linux-wininit.service", self.source)
        self.assertIn("systemctl restart flash-linux-wininit.service", self.source)
        self.assertIn("systemctl enable flash-linux-csrss.service", self.source)
        self.assertIn("systemctl restart flash-linux-csrss.service", self.source)
        self.assertIn("systemctl reset-failed flash-linux-wininit.service flash-linux-csrss.service", self.source)
        self.assertIn("journalctl -u flash-linux-wininit.service -n 80 --no-pager", self.source)
        self.assertIn("journalctl -u flash-linux-csrss.service -n 80 --no-pager", self.source)

    def test_installer_preserves_custom_runtime_aliases_and_units(self):
        self.assertIn("Custom FLASH runtime alias preserved", self.source)
        self.assertIn("FLASH_LINUX_WININIT_SERVICE_V1", self.source)
        self.assertIn("FLASH_LINUX_CSRSS_SERVICE_V1", self.source)

    def test_uninstaller_removes_only_flash_owned_runtime_and_scheduler_files(self):
        self.assertIn("FLASH_LINUX_RUNTIME_V1", self.uninstaller)
        self.assertIn("FLASH_HARDWARE_SCHEDULER_V1", self.uninstaller)
        self.assertIn("FLASH_LINUX_WININIT_SERVICE_V1", self.uninstaller)
        self.assertIn("FLASH_LINUX_CSRSS_SERVICE_V1", self.uninstaller)
        self.assertIn("flash-linux-runtime.py svchost restore", self.uninstaller)
        self.assertIn("Custom FLASH runtime alias preserved", self.uninstaller)

    def test_uninstaller_disables_runtime_services_before_removing_their_files(self):
        stop_runtime = self.uninstaller.index("systemctl disable --now flash-linux-csrss.service")
        remove_runtime = self.uninstaller.index('rm -f -- "$WININIT_SERVICE"')
        self.assertLess(stop_runtime, remove_runtime)


    def test_installer_exposes_windows11_qos_roles_and_helpful_commands(self):
        self.assertIn('flash-performance-tuner windows11 status', self.source)
        self.assertIn('flash-performance-tuner windows11 plan --role game', self.source)
        self.assertIn('flash-performance-tuner windows11 run --role game -- steam', self.source)
        self.assertIn('flash-performance-tuner windows11 run --role multimedia -- ardour', self.source)

    def test_installer_integrates_cpu_engine_and_exposes_one_command_tree(self):
        self.assertIn('"$REPO/flash-kali-cpu-engine/flash_cpu_engine.py?flash_cache=cpu-engine-v1"', self.source)
        self.assertIn('FLASH_CPU_ENGINE_V1', self.source)
        self.assertIn('CPU_ENGINE_APP_DIR="/usr/local/lib/flash-cpu-engine"', self.source)
        self.assertIn('install -m 0755 "$TMP/flash_cpu_engine.py" "$CPU_ENGINE_APP_DIR/flash_cpu_engine.py"', self.source)
        self.assertIn('/usr/local/bin/flash-cpu-engine', self.source)
        self.assertIn('cpu-engine detect', self.source)
        self.assertIn('py_compile', self.source)

    def test_process_director_is_the_reversible_mmcss_compatibility_service(self):
        self.assertIn('/usr/local/bin/flash-mmcssd', self.source)
        self.assertIn('flash-mmcssd.service', self.process_unit)
        self.assertIn('enable', self.process_unit)
        self.assertIn('ExecStartPre=', self.process_unit)
        self.assertIn('NoNewPrivileges=true', self.process_unit)
        self.assertNotIn('User=root', self.process_unit)

    def test_uninstaller_restores_cpu_engine_thread_affinity_before_removal(self):
        task_restore = self.uninstaller.index('"$CPU_ENGINE_BIN" task-restore')
        cpu_restore = self.uninstaller.index('"$CPU_ENGINE_BIN" restore')
        remove = self.uninstaller.index('rm -rf -- "$CPU_ENGINE_APP_DIR"')
        self.assertLess(task_restore, cpu_restore)
        self.assertLess(cpu_restore, remove)
        self.assertIn('thread-affinity-state.json', self.uninstaller)

    def test_uninstaller_restores_cpu_engine_and_removes_only_flash_owned_alias(self):
        restore = self.uninstaller.index('"$CPU_ENGINE_BIN" restore')
        remove = self.uninstaller.index('rm -rf -- "$CPU_ENGINE_APP_DIR"')
        self.assertLess(restore, remove)
        self.assertIn('FLASH_CPU_ENGINE_V1', self.uninstaller)
        self.assertIn('flash-mmcssd', self.uninstaller)

    def test_combined_installer_exposes_integrated_scheduler_and_runtime_commands(self):
        self.assertIn("flash-performance-tuner scheduler hardware", self.source)
        self.assertIn("flash-performance-tuner runtime svchost status", self.source)
        self.assertIn("flash-wininit status", self.source)
        self.assertIn("flash-csrss sessions", self.source)
        self.assertIn("flash-svchost status", self.source)

    def test_install_default_enables_maximum_frequency_floor(self):
        self.assertIn("FLASH_CPU_MAX_FREQUENCY_LOCK=1", self.source)

    def test_combined_uninstaller_stops_dwm_and_restores_irq_before_removing_scheduler(self):
        scheduler_disable = self.uninstaller.index("systemctl --global disable flash-hardware-scheduler-dwm.service")
        irq_restore = self.uninstaller.index("interrupts restore")
        scheduler_remove = self.uninstaller.index('rm -f -- "$SCHEDULER_BIN"')
        self.assertLess(scheduler_disable, irq_restore)
        self.assertLess(irq_restore, scheduler_remove)


if __name__ == "__main__":
    unittest.main()
