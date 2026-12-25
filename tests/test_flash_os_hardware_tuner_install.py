#!/usr/bin/env python3
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-os-hardware-tuner.sh"
UNIT = ROOT / "systemd/flash-os-hardware-tuner.service"
TUNER = ROOT / "flash_os_hardware_tuner.py"
DOC = ROOT / "docs/FLASH-OS-HARDWARE-TUNER.md"


class OsHardwareTunerInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")
        cls.unit = UNIT.read_text(encoding="utf-8")

    def test_installer_and_tuner_identity(self):
        self.assertTrue(INSTALLER.is_file())
        self.assertTrue(TUNER.is_file())
        self.assertIn("FLASH_OS_HARDWARE_TUNER_INSTALLER_V1", self.source)
        self.assertIn('INSTALL_ID = "FLASH_OS_HARDWARE_TUNER_V1"', TUNER.read_text(encoding="utf-8"))

    def test_installer_uses_validated_https_branch_and_not_sudo_pipe(self):
        self.assertIn("https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-os-hardware-tuner.sh", self.source)
        self.assertIn("--proto '=https' --tlsv1.2", self.source)
        self.assertIn("FLASH_RAW_BASE must point to the official", self.source)
        self.assertIn("Run this installer as your normal user, not with sudo.", self.source)

    def test_installer_validates_download_before_installing(self):
        self.assertIn('grep -Fq \'INSTALL_ID = "FLASH_OS_HARDWARE_TUNER_V1"\'', self.source)
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn("systemd/flash-os-hardware-tuner.service", self.source)
        self.assertIn("systemctl enable --now flash-os-hardware-tuner.service", self.source)

    def test_uninstaller_restores_before_removing_root_owned_code(self):
        restore = self.source.index('"$BIN_PATH" restore')
        remove = self.source.index('sudo rm -rf -- "$LIB_DIR"')
        self.assertLess(restore, remove)
        self.assertIn("recovery journal were retained", self.source)

    def test_service_is_root_oneshot_with_narrow_write_paths(self):
        self.assertIn("FLASH_OS_HARDWARE_TUNER_SERVICE_V1", self.unit)
        self.assertIn("Type=oneshot", self.unit)
        self.assertIn("User=root", self.unit)
        self.assertIn("ExecStart=/usr/bin/python3 /usr/local/lib/flash-os-hardware-tuner/flash_os_hardware_tuner.py reconcile", self.unit)
        self.assertIn("ReadWritePaths=/sys/block /sys/devices /var/lib/flash-os-hardware-tuner", self.unit)

    def test_docs_include_install_apply_restore_and_access_boundaries(self):
        content = DOC.read_text(encoding="utf-8")
        for item in ("flash-os-hardware-tuner apply --profile gaming", "flash-os-hardware-tuner restore", "arbitrary MSR", "ReadWritePaths", "externally modified"):
            self.assertIn(item, content)

    def test_installer_help_runs_without_installing(self):
        result = subprocess.run(["bash", str(INSTALLER), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("FLASH OS Hardware Tuner installer", result.stdout)


if __name__ == "__main__":
    unittest.main()
