#!/usr/bin/env python3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install-flash-kali-system-tuner.sh"


class KaliSystemTunerInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = INSTALLER.read_text(encoding="utf-8")

    def test_installer_exists_with_identity_and_bash_shebang(self):
        self.assertTrue(INSTALLER.is_file())
        self.assertTrue(self.source.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("FLASH_KALI_SYSTEM_TUNER_INSTALLER_V1", self.source)

    def test_documented_single_curl_install_command_is_available(self):
        self.assertIn("raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash", self.source)

    def test_refuses_root_execution_and_supports_kali_debian_family(self):
        self.assertIn('$EUID -ne 0', self.source)
        self.assertIn("/etc/os-release", self.source)
        self.assertIn("Kali Linux and Debian-family distributions", self.source)

    def test_downloads_both_tuner_modules_over_https(self):
        self.assertIn('fetch_file "flash-kali-system-tuner.py"', self.source)
        self.assertIn('fetch_file "flash-performance-tuner.py"', self.source)
        self.assertIn("--proto '=https'", self.source)
        self.assertIn("--tlsv1.2", self.source)

    def test_validates_downloaded_components_before_install(self):
        self.assertIn('INSTALL_ID = "FLASH_KALI_SYSTEM_TUNER_V1"', self.source)
        self.assertIn("python3 -m py_compile", self.source)
        self.assertIn("CPU service installer Bash syntax check failed", self.source)

    def test_installs_user_cli_and_optional_cpu_service(self):
        self.assertIn('$HOME/.local/bin', self.source)
        self.assertIn("flash-kali-system-tuner", self.source)
        self.assertIn("--no-cpu-service", self.source)
        self.assertIn("flash-performance-tuner-install.sh", self.source)

    def test_preserves_an_existing_cpu_service(self):
        self.assertIn("service_unit_exists", self.source)
        self.assertIn("Existing $SYSTEM_SERVICE detected; it was left unchanged.", self.source)

    def test_picom_packages_are_gated_by_active_dwm(self):
        self.assertIn("pgrep -x dwm", self.source)
        self.assertIn("picom mesa-utils wmctrl", self.source)
        self.assertIn("apt-get install -y --no-install-recommends", self.source)

    def test_uninstaller_removes_cpu_service_only_with_ownership_marker(self):
        self.assertIn("if [[ -f \"$CPU_SERVICE_MARKER\" ]]", self.source)
        self.assertIn("--uninstall", self.source)
        self.assertIn("CPU service was not installed by this installer; leaving it untouched.", self.source)

    def test_no_package_removal_or_compositor_kill_commands(self):
        lower = self.source.lower()
        self.assertNotIn("apt-get remove", lower)
        self.assertNotIn("apt-get purge", lower)
        self.assertNotIn("killall", lower)
        self.assertNotIn("pkill -9", lower)


if __name__ == "__main__":
    unittest.main()
