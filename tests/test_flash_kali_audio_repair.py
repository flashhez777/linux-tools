#!/usr/bin/env python3
"""Regression tests for the FLASH Kali Dummy Output audio repair script."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-kali-audio-repair.sh"


class FlashKaliAudioRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "FLASH audio repair script is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_has_safe_download_usage_and_diagnostic_mode(self):
        self.assertIn("flash-kali-audio-repair.sh", self.source)
        self.assertIn("--diagnose", self.source)
        self.assertIn("--repair", self.source)
        self.assertIn('tmp="$(mktemp)"', self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_preserves_active_audio_stack_instead_of_removing_packages(self):
        self.assertIn("detect_audio_stack", self.source)
        self.assertIn("pipewire-audio", self.source)
        self.assertIn("pulseaudio", self.source)
        self.assertNotIn("apt-get remove", self.source)
        self.assertNotIn("apt-get purge", self.source)
        self.assertIn("pipewire-pulse will be retained", self.source)
        self.assertIn("Does not remove PulseAudio or PipeWire packages", self.source)

    def test_repairs_the_user_audio_session_without_root_systemctl(self):
        self.assertIn("systemctl --user", self.source)
        self.assertIn("ps -u", self.source)
        self.assertIn("wireplumber.service", self.source)
        self.assertIn("pipewire.service", self.source)
        self.assertIn("pipewire-pulse.service", self.source)
        self.assertIn("pulseaudio.service", self.source)
        self.assertNotIn("sudo systemctl --user", self.source)
        self.assertIn("Run this script as your normal desktop user", self.source)

    def test_native_pulseaudio_is_not_mistaken_for_pipewire(self):
        pipewire_pulse = self.source.index("unit_is_active pipewire-pulse.service")
        pulseaudio_unit = self.source.index("unit_is_active pulseaudio.service")
        pulseaudio_process = self.source.index("grep -qx 'pulseaudio'")
        pipewire_core = self.source.index("unit_is_active pipewire.service")
        self.assertLess(pipewire_pulse, pulseaudio_unit)
        self.assertLess(pulseaudio_unit, pulseaudio_process)
        self.assertLess(pulseaudio_process, pipewire_core)

    def test_installs_alsa_profiles_and_detected_intel_sof_firmware(self):
        self.assertIn("alsa-utils", self.source)
        self.assertIn("alsa-ucm-conf", self.source)
        self.assertIn("firmware-sof-signed", self.source)
        self.assertIn("8086", self.source)

    def test_never_performs_full_system_upgrade_or_destructive_audio_reset(self):
        for forbidden in (
            "apt-get upgrade",
            "apt-get full-upgrade",
            "apt-get dist-upgrade",
            "alsactl init",
            "alsactl restore",
            "modprobe -r",
            "rmmod ",
            "fuser -k",
            "rm -f /var/lib/dpkg/lock",
            "rm -rf /etc/pipewire",
            "rm -rf /etc/pulse",
        ):
            self.assertNotIn(forbidden, self.source)
        self.assertIn("No reboot is forced", self.source)

    def test_has_lock_timeout_and_no_apt_lock_file_deletion(self):
        self.assertIn("APT_DPKG_LOCK_TIMEOUT_SECONDS=600", self.source)
        self.assertIn("APT_METADATA_LOCK_TIMEOUT_SECONDS=600", self.source)
        self.assertIn("APT_LOCK_RETRY_INTERVAL_SECONDS=5", self.source)
        self.assertIn("DPkg::Lock::Timeout=$APT_DPKG_LOCK_TIMEOUT_SECONDS", self.source)
        self.assertIn("APT lists lock is busy", self.source)
        self.assertIn("Never delete dpkg or APT lock files", self.source)

    def test_reprobes_real_hardware_using_sysfs_modaliases(self):
        self.assertIn("/sys/bus/pci/devices/*", self.source)
        self.assertIn('sudo modprobe -b "$modalias"', self.source)
        self.assertIn("/sys/bus/usb/devices/*:*", self.source)
        self.assertIn('bInterfaceClass', self.source)
        self.assertIn("udevadm settle --timeout=15", self.source)

    def test_reports_missing_firmware_repository_and_kernel_diagnostics(self):
        self.assertIn("non-free-firmware", self.source)
        self.assertIn("firmware-sof-signed", self.source)
        self.assertIn("sudo dmesg | grep -Ei 'snd|sof|hda|audio|firmware'", self.source)
        self.assertIn("ALSA still reports no hardware sound cards", self.source)

    def test_reports_hardware_and_post_repair_sink_state(self):
        self.assertIn("lspci -nnk", self.source)
        self.assertIn("aplay -l", self.source)
        self.assertIn("pactl list short sinks", self.source)
        self.assertIn("wpctl status", self.source)
        self.assertIn("Dummy Output", self.source)

    def test_help_mode_runs_without_privileges_or_system_changes(self):
        result = subprocess.run(
            ["bash", str(SCRIPT), "--help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--diagnose", result.stdout)
        self.assertIn("--repair", result.stdout)


    def test_installs_audio_control_center_and_dolby_status_panel(self):
        self.assertIn("flash_audio_control_center.py", self.source)
        self.assertIn("FLASH_AUDIO_CONTROL_CENTER_V1", self.source)
        self.assertIn("flash-audio-control-center.desktop", self.source)
        self.assertIn("Dolby", self.source)
        self.assertIn("flash-audio-control-center", self.source)

    def test_installs_pipewire_only_enhancement_dependencies_without_switching_audio_stack(self):
        self.assertIn("OPTIONAL_AUDIO_PACKAGES", self.source)
        self.assertIn("easyeffects", self.source)
        self.assertIn("lsp-plugins-lv2", self.source)
        self.assertIn("libmysofa1", self.source)
        self.assertIn("pipewire-bin", self.source)
        self.assertIn("does not switch", self.source.lower())
        self.assertNotIn("apt-get remove pipewire", self.source)
        self.assertNotIn("apt-get purge pulseaudio", self.source)

    def test_optional_control_panel_failure_does_not_abort_audio_repair(self):
        self.assertIn("continuing with core audio repair", self.source)
        self.assertIn("Tkinter is unavailable", self.source)
        self.assertIn("python3 -m py_compile", self.source)

    def test_refreshes_module_indexes_for_all_installed_kernels(self):
        self.assertIn("MODULE_KERNEL_DIRS=(/lib/modules/*)", self.source)
        self.assertIn('sudo depmod -a "$kernel_version"', self.source)
        self.assertIn("Rebuilt module dependency indexes for kernel", self.source)

    def test_rebuilds_initramfs_after_new_intel_audio_firmware(self):
        self.assertIn('if [[ "$NEW_INTEL_FIRMWARE" -eq 1 ]]; then', self.source)
        self.assertIn("sudo update-initramfs -u -k all", self.source)
        self.assertIn("early-boot images may need manual repair", self.source)

    def test_launcher_is_multiline_validated_and_not_written_with_literal_backslash_n(self):
        self.assertIn('cat > "$CONTROL_CENTER_LAUNCHER_TMP" <<\'FLASH_LAUNCHER\'', self.source)
        self.assertIn('#!/bin/sh\nexec /usr/bin/python3 /usr/local/lib/flash-audio-control-center/flash_audio_control_center.py "$@"', self.source)
        self.assertIn('/bin/sh -n "$CONTROL_CENTER_LAUNCHER_TMP"', self.source)
        self.assertIn('sudo install -m 0755 "$CONTROL_CENTER_LAUNCHER_TMP" /usr/local/bin/flash-audio-control-center', self.source)
        self.assertNotIn("printf '%s\\\\n' '#!/bin/sh'", self.source)

    def test_installer_automatically_installs_and_applies_tuned_dynamics_profile(self):
        self.assertIn("CONTROL_CENTER_INSTALLED=1", self.source)
        self.assertIn("--setup-automatic --stack pipewire --apply-profile dynamic --intensity 65 --latency balanced", self.source)
        self.assertIn("--setup-automatic --stack pulseaudio", self.source)
        self.assertIn("Installed and applied FLASH Dynamic EasyEffects profile", self.source)


    def test_downloads_and_installs_validated_adaptive_latency_tuner(self):
        self.assertIn("LATENCY_TUNER_URL", self.source)
        self.assertIn("FLASH_AUDIO_LATENCY_TUNER_V1", self.source)
        self.assertIn('grep -Fq "$LATENCY_TUNER_MARKER" "$LATENCY_TUNER_TMP"', self.source)
        self.assertIn('python3 -m py_compile "$CONTROL_CENTER_TMP" "$LATENCY_TUNER_TMP"', self.source)
        self.assertIn('sudo install -m 0644 "$LATENCY_TUNER_TMP" /usr/local/lib/flash-audio-latency-tuner/flash-audio-latency-tuner.py', self.source)
        self.assertIn("LATENCY_TUNER_LAUNCHER_TMP", self.source)
        self.assertIn('sudo install -m 0755 "$LATENCY_TUNER_LAUNCHER_TMP" /usr/local/bin/flash-audio-latency-tuner', self.source)
        self.assertIn('cat > "$LATENCY_TUNER_LAUNCHER_TMP" <<\'FLASH_LATENCY_LAUNCHER\'', self.source)
        self.assertIn("sudo /bin/sh -n /usr/local/bin/flash-audio-control-center", self.source)
        self.assertIn("sudo /bin/sh -n /usr/local/bin/flash-audio-latency-tuner", self.source)
        self.assertIn("sudo test -x /usr/local/bin/flash-audio-control-center", self.source)
        self.assertIn("sudo test -x /usr/local/bin/flash-audio-latency-tuner", self.source)



    def test_kernel_privilege_boundary_keeps_audio_server_in_user_session(self):
        self.assertIn("Audio processing stays in the logged-in user session", self.source)
        self.assertIn("systemctl --user restart", self.source)
        self.assertNotIn("sudo pipewire", self.source)
        self.assertNotIn("sudo pulseaudio", self.source)

    def test_integrates_intel_avs_fallback_only_for_detected_probe_failure(self):
        self.assertIn("AVS_FIX_URL", self.source)
        self.assertIn("FLASH_KALI_INTEL_AVS_AUDIO_FIX_V1", self.source)
        self.assertIn("should_apply_intel_avs_fallback", self.source)
        self.assertIn("avs_pci_probe", self.source)
        self.assertIn("snd_intel_dsp_driver_probe", self.source)
        self.assertIn("No ALSA hardware card is registered", self.source)
        self.assertIn('if should_apply_intel_avs_fallback; then', self.source)
        self.assertIn('bash "$AVS_FIX_TMP" --apply', self.source)
        self.assertIn("A reboot is required before the Intel AVS fallback takes effect", self.source)
        self.assertNotIn('bash "$AVS_FIX_TMP" --apply\n', self.source.split("if should_apply_intel_avs_fallback; then", 1)[0])

    def test_does_not_apply_intel_avs_fallback_to_non_intel_or_working_alsa_devices(self):
        self.assertIn('[[ "$AUDIO_INTEL" -eq 1 ]]', self.source)
        self.assertIn("aplay -l", self.source)
        self.assertIn("Call Trace:", self.source)
        self.assertIn("Intel AVS probe failure was not confirmed", self.source)


if __name__ == "__main__":
    unittest.main()
