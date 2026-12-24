#!/usr/bin/env python3
"""Contract tests for the FLASH Intel AVS/legacy-HDA audio fallback."""

from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-kali-intel-avs-audio-fix.sh"


class FlashKaliIntelAvsAudioFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "Intel AVS audio fix script is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_has_validated_self_updating_download_entrypoint(self):
        self.assertIn("FLASH_KALI_INTEL_AVS_AUDIO_FIX_V1", self.source)
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh", self.source)
        self.assertIn("bash -n", self.source)
        self.assertIn("sudo env", self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_gates_fix_to_detected_intel_pci_audio_hardware(self):
        self.assertIn("/sys/bus/pci/devices/*", self.source)
        self.assertIn('[[ "$vendor" == "0x8086" ]]', self.source)
        self.assertIn('[[ "$class" == 0x0401* || "$class" == 0x0403* ]]', self.source)
        self.assertIn("No Intel PCI audio controller was detected", self.source)

    def test_checks_dsp_driver_parameter_before_persisting_override(self):
        self.assertIn("modinfo -p snd_intel_dspcfg", self.source)
        self.assertIn("dsp_driver=1", self.source)
        self.assertIn("snd_intel_dspcfg.dsp_driver=1", self.source)

    def test_waits_for_apt_lists_lock_without_deleting_lock_files(self):
        self.assertIn("APT_METADATA_LOCK_TIMEOUT_SECONDS=600", self.source)
        self.assertIn("APT_LOCK_RETRY_INTERVAL_SECONDS=5", self.source)
        self.assertIn("run_apt_update()", self.source)
        self.assertIn("APT lists lock is busy", self.source)
        self.assertIn("Never delete package-manager lock files", self.source)
        self.assertNotIn("rm -f /var/lib/apt/lists/lock", self.source)
        self.assertNotIn("fuser -k", self.source)

    def test_installs_relevant_firmware_and_alsa_profiles(self):
        self.assertIn("firmware-intel-sound", self.source)
        self.assertIn("firmware-sof-signed", self.source)
        self.assertIn("alsa-utils", self.source)
        self.assertIn("alsa-ucm-conf", self.source)
        self.assertIn("non-free-firmware", self.source)

    def test_blacklists_failing_avs_module_and_forces_legacy_hda(self):
        self.assertIn("blacklist snd_soc_avs", self.source)
        self.assertIn("module_blacklist=snd_soc_avs", self.source)
        self.assertIn("options snd-intel-dspcfg dsp_driver=1", self.source)
        self.assertIn("snd_intel_dspcfg.dsp_driver=1", self.source)

    def test_reuses_prior_flash_backup_without_losing_original_config(self):
        self.assertIn("Preserving original settings from earlier FLASH installation", self.source)
        self.assertIn("grub.was_absent", self.source)
        self.assertIn("modprobe.was_absent", self.source)
        self.assertNotIn("A previous FLASH backup exists", self.source)

    def test_diagnostics_show_effective_boot_parameters_and_probe_context(self):
        self.assertIn("/proc/cmdline", self.source)
        self.assertIn("grep -B20 -A30", self.source)
        self.assertIn("intel/avs/skl/dsp_basefw.bin", self.source)

    def test_persists_both_modprobe_and_kernel_command_line_settings(self):
        self.assertIn("/etc/modprobe.d/flash-intel-avs-audio-fix.conf", self.source)
        self.assertIn("/etc/default/grub", self.source)
        self.assertIn("GRUB_CMDLINE_LINUX_DEFAULT", self.source)
        self.assertIn("update-initramfs -u -k all", self.source)
        self.assertIn("update-grub", self.source)

    def test_creates_backups_and_supports_rollback(self):
        self.assertIn("BACKUP_DIR", self.source)
        self.assertIn("--rollback", self.source)
        self.assertIn("--root-rollback", self.source)
        self.assertIn("grub.original", self.source)
        self.assertIn("modprobe.original", self.source)

    def test_does_not_unload_kernel_audio_drivers_or_remove_packages(self):
        for forbidden in ("modprobe -r", "rmmod ", "apt-get remove", "apt-get purge"):
            self.assertNotIn(forbidden, self.source)
        self.assertIn("blacklist snd_soc_avs", self.source)
        self.assertIn("A reboot is required", self.source)

    def test_does_not_force_a_full_system_upgrade_or_modify_audio_server_stack(self):
        for forbidden in ("apt-get upgrade", "apt-get full-upgrade", "apt-get dist-upgrade", "systemctl disable --now"):
            self.assertNotIn(forbidden, self.source)
        self.assertNotIn("apt-get remove pipewire", self.source)
        self.assertNotIn("apt-get remove pulseaudio", self.source)

    def test_has_read_only_diagnostics_mode(self):
        self.assertIn("--diagnose", self.source)
        self.assertIn("snd_soc_avs", self.source)
        self.assertIn("lspci -nnk", self.source)
        self.assertIn("/proc/asound/cards", self.source)


    def test_integrates_audio_control_center_and_dolby_endpoint_reporting(self):
        self.assertIn("flash_audio_control_center.py", self.source)
        self.assertIn("FLASH_AUDIO_CONTROL_CENTER_V1", self.source)
        self.assertIn("flash-audio-control-center.desktop", self.source)
        self.assertIn("AUDIO OUTPUT / DOLBY FORMATS", self.source)
        self.assertIn("flash-audio-control-center", self.source)

    def test_adds_pipewire_only_enhancement_dependencies_without_switching_servers(self):
        self.assertIn('FLASH_AVS_AUDIO_PIPEWIRE', self.source)
        self.assertIn('OPTIONAL_PACKAGES+=(easyeffects lsp-plugins-lv2 libmysofa1)', self.source)
        self.assertIn('OPTIONAL_PACKAGES=(pulseaudio-utils pavucontrol python3-tk)', self.source)
        self.assertIn('PipeWire was not detected', self.source)
        self.assertNotIn('apt-get remove pipewire', self.source)
        self.assertNotIn('apt-get remove pulseaudio', self.source)

    def test_audio_control_panel_failure_does_not_abort_kernel_repair(self):
        self.assertIn('Audio control panel download or Python validation failed; continuing with the kernel audio repair.', self.source)
        self.assertIn('Tkinter is unavailable; the kernel audio repair will continue', self.source)


if __name__ == "__main__":
    unittest.main()
