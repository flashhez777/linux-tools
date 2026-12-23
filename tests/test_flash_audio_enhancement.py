#!/usr/bin/env python3
"""Contract tests for the FLASH Kali audio enhancement installer."""

import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-audio-enhancement-kali.sh"
PRESET = ROOT / "flash-laptop-speaker-clarity.json"


class FlashAudioEnhancementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_installer_exists_and_has_valid_bash_syntax(self):
        self.assertTrue(SCRIPT.is_file(), "FLASH audio installer is missing")
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unprivileged_curl_entrypoint_downloads_and_validates_latest_script(self):
        self.assertIn(
            "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh",
            self.source,
        )
        self.assertIn("FLASH_KALI_AUDIO_ENHANCEMENT_V1", self.source)
        self.assertIn("bash -n", self.source)
        self.assertIn("sudo env FLASH_AUDIO_PIPEWIRE_ACTIVE=", self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_usage_downloads_complete_script_before_execution(self):
        self.assertIn('tmp="$(mktemp)"', self.source)
        self.assertIn(' -o "$tmp" && bash "$tmp"', self.source)
        self.assertNotIn("flash-audio-enhancement-kali.sh | bash", self.source)

    def test_waits_for_dpkg_lock_without_deleting_lock_files(self):
        self.assertIn("APT_DPKG_LOCK_TIMEOUT_SECONDS=600", self.source)
        self.assertIn('DPkg::Lock::Timeout=${APT_DPKG_LOCK_TIMEOUT_SECONDS}', self.source)
        self.assertIn("Never delete dpkg lock files", self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)
        self.assertNotIn("fuser -k", self.source)

    def test_shell_commands_do_not_assign_zsh_read_only_status_variable(self):
        self.assertIn("flash_exit_code=$?", self.source)
        self.assertNotIn("status=$?", self.source)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("status=$?", readme)
        self.assertIn("flash_exit_code=$?", readme)

    def test_installs_linux_audio_firmware_and_alsa_profiles(self):
        self.assertIn("alsa-utils", self.source)
        self.assertIn("alsa-ucm-conf", self.source)
        self.assertIn("firmware-sof-signed", self.source)
        self.assertIn("firmware-intel-sound", self.source)
        self.assertIn("firmware-realtek", self.source)

    def test_only_installs_equalizer_when_pipewire_is_already_active(self):
        self.assertIn('if [[ "$FLASH_AUDIO_PIPEWIRE_ACTIVE" -eq 1 ]]; then', self.source)
        self.assertIn("PACKAGES+=(pipewire-audio easyeffects)", self.source)
        self.assertIn("PipeWire is not active", self.source)
        self.assertIn("left your current sound server unchanged", self.source)

    def test_uses_apt_install_without_full_system_upgrade(self):
        self.assertIn("apt-get update", self.source)
        self.assertIn("apt-get \\\n    -o \"DPkg::Lock::Timeout=${APT_DPKG_LOCK_TIMEOUT_SECONDS}\" \\\n    install -y --no-install-recommends", self.source)
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("apt-get upgrade", self.source)

    def test_preserves_existing_audio_configuration_and_services(self):
        self.assertIn("No audio configuration was rewritten", self.source)
        self.assertIn("No audio service was restarted", self.source)
        self.assertIn("No kernel modules were blacklisted", self.source)
        self.assertNotIn("systemctl disable --now", self.source)
        self.assertNotIn("systemctl restart", self.source)
        self.assertNotIn("alsactl init", self.source)

    def test_installs_a_sha256_verified_easy_effects_preset(self):
        self.assertTrue(PRESET.is_file(), "FLASH speaker preset is missing")
        digest = hashlib.sha256(PRESET.read_bytes()).hexdigest()
        self.assertIn(digest, self.source)
        data = json.loads(PRESET.read_text(encoding="utf-8"))
        equalizer = data["output"]["equalizer"]
        self.assertEqual(equalizer["num-bands"], 10)
        self.assertEqual(len(equalizer["left"]), 10)
        self.assertEqual(len(equalizer["right"]), 10)
        self.assertEqual(data["output"]["plugins_order"], ["equalizer"])
        self.assertLessEqual(equalizer["output-gain"], 0)
        self.assertEqual(
            [equalizer["left"][f"band{i}"]["gain"] for i in range(10)],
            [equalizer["right"][f"band{i}"]["gain"] for i in range(10)],
        )

    def test_diagnostics_mode_is_available_without_installing(self):
        self.assertIn("--diagnose", self.source)
        self.assertIn("print_diagnostics", self.source)


if __name__ == "__main__":
    unittest.main()
