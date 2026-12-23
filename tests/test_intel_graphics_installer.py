#!/usr/bin/env python3
"""Contract tests for the FLASH Kali Intel graphics installer."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-intel-graphics-kali.sh"


class IntelGraphicsInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8") if SCRIPT.exists() else ""

    def test_script_exists_and_parses(self):
        self.assertTrue(SCRIPT.is_file())
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installs_linux_native_intel_stack(self):
        for value in ("i915", "xe", "firmware-intel-graphics", "libgl1-mesa-dri",
                      "mesa-utils", "mesa-vulkan-drivers", "intel-media-va-driver"):
            self.assertIn(value, self.source)

    def test_detects_intel_display_pci_class(self):
        for value in ("0x8086", "0x03", "VGA compatible controller", "3D controller",
                      "Display controller"):
            self.assertIn(value, self.source)

    def test_diagnostics_do_not_install(self):
        self.assertIn("--diagnose", self.source)
        self.assertIn("glxinfo", self.source)
        self.assertIn("vainfo", self.source)
        self.assertIn("vulkaninfo", self.source)

    def test_no_nvidia_or_fake_device_installation(self):
        for value in ("nvidia-driver", "nvidia-kernel", "kali-linux-firmware-graphics",
                      "setpci", "new_id", "pci-stub"):
            self.assertNotIn(value, self.source)

    def test_download_is_validated_before_sudo(self):
        self.assertIn("FLASH_INTEL_GRAPHICS_INSTALLER_V1", self.source)
        self.assertIn('bash -n "$LATEST_SCRIPT"', self.source)
        self.assertIn('sudo bash "$LATEST_SCRIPT" --root-install', self.source)
        self.assertNotIn("curl | sudo bash", self.source)

    def test_waits_for_dpkg_lock_safely(self):
        self.assertIn("DPkg::Lock::Timeout=600", self.source)
        self.assertIn("Never delete dpkg lock files", self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)
        self.assertNotIn("fuser -k", self.source)

    def test_no_system_upgrade_or_bootloader_changes(self):
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("apt-get upgrade", self.source)
        self.assertNotIn("update-grub", self.source)
        self.assertNotIn("grub-mkconfig", self.source)

    def test_no_module_unload_or_desktop_restart(self):
        self.assertNotIn("modprobe -r", self.source)
        self.assertNotIn("rmmod ", self.source)
        self.assertNotIn("systemctl restart display-manager", self.source)
        self.assertIn("does not unload or reload graphics modules", self.source)

    def test_gpu_count_guards_use_valid_bash_arithmetic(self):
        self.assertIn('if ((${#INTEL_GPU_PATHS[@]} == 0)); then', self.source)
        self.assertIn('((${#INTEL_GPU_PATHS[@]} > 0)) ||', self.source)
        self.assertNotIn('"${#INTEL_GPU_PATHS[@]}"', self.source)

    def test_no_automatic_reboot(self):
        self.assertIn("No automatic reboot will be performed", self.source)


if __name__ == "__main__":
    unittest.main()
