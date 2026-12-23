#!/usr/bin/env python3
"""Contract tests for the FLASH Mr. Robot Kali desktop installer."""

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "flash-mrrobot-kali.sh"


class MrRobotKaliInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")

    def test_bash_syntax(self):
        result = subprocess.run(
            ["bash", "-n", str(SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_requires_existing_kali_and_normal_user(self):
        self.assertIn('is_kali || fail "This installer is for an existing Kali Linux system."', self.source)
        self.assertIn('[[ "$EUID" -ne 0 ]] || fail "Run as your normal desktop user, without sudo."', self.source)

    def test_does_not_run_full_upgrade_or_remove_desktop_packages(self):
        self.assertNotIn("apt-get full-upgrade", self.source)
        self.assertNotIn("apt-get dist-upgrade", self.source)
        self.assertNotIn("apt-get remove", self.source)
        self.assertNotIn("apt-get purge", self.source)

    def test_retries_real_apt_lock_failures_without_deleting_or_killing(self):
        self.assertIn("APT_LOCK_TIMEOUT_SECONDS=900", self.source)
        self.assertIn("APT_LOCK_RETRY_SECONDS=5", self.source)
        self.assertIn("APT_NATIVE_LOCK_TIMEOUT_SECONDS=60", self.source)
        self.assertIn("apt_get()", self.source)
        self.assertIn("tee \"$log_file\"", self.source)
        self.assertIn("Could not get lock|Unable to acquire .*lock|Waiting for cache lock", self.source)
        self.assertIn("DPkg::Lock::Timeout=${APT_NATIVE_LOCK_TIMEOUT_SECONDS}", self.source)
        self.assertIn('ps -p "$holder"', self.source)
        self.assertNotIn("rm -f /var/lib/dpkg/lock", self.source)
        self.assertNotIn("kill -9", self.source)

    def test_preserves_existing_theme_and_icon_directories(self):
        self.assertIn("preserving the existing theme directory", self.source)
        self.assertIn("already exists; preserving it.", self.source)

    def test_uses_repository_wallpaper_and_svg_support(self):
        self.assertIn(
            'WALLPAPER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/elliot-mr-robot-wallpaper.svg"',
            self.source,
        )
        self.assertIn("fetch_wallpaper_from_repo()", self.source)
        self.assertNotIn("WALLPAPER_PAGE", self.source)
        self.assertIn("librsvg2-common", self.source)

    def test_restore_point_and_restore_action_exist(self):
        self.assertIn(".baseline-captured", self.source)
        self.assertIn("dconf load /org/mate/", self.source)
        self.assertIn("restore) restore_mode ;;", self.source)

    def test_wallpaper_argument_can_be_used_without_explicit_install_word(self):
        self.assertIn('ACTION="install"', self.source)
        self.assertIn('if [[ $# -gt 0 && "$1" != --* ]]; then', self.source)
        self.assertIn("--wallpaper", self.source)

    def test_xfce_installer_supports_kali_undercover(self):
        self.assertIn("install_xfce_mode()", self.source)
        self.assertIn("detect_undercover_mode()", self.source)
        self.assertIn("kali-undercover", self.source)
        self.assertIn("xfce4-terminal", self.source)
        self.assertIn("Windows 10 Undercover theme detected.", self.source)

    def test_undercover_mode_preserves_windows_desktop_configuration(self):
        appearance_start = self.source.index("apply_xfce_appearance() {")
        appearance_end = self.source.index("install_xfce_mode() {", appearance_start)
        appearance = self.source[appearance_start:appearance_end]
        self.assertIn('if [[ "${UNDERCOVER_ACTIVE:-0}" == "1" ]]; then', appearance)
        undercover_branch = appearance.split('if [[ "${UNDERCOVER_ACTIVE:-0}" == "1" ]]; then', 1)[1].split("\n  else", 1)[0]
        self.assertNotIn("set_xfconf_value", undercover_branch)
        self.assertIn("Preserving Undercover GTK theme", undercover_branch)
        self.assertIn("Applying the requested FLASH wallpaper", undercover_branch)
        wallpaper_index = appearance.index('if [[ -n "${WALLPAPER_PATH:-}"')
        undercover_end = appearance.index("\n  fi\n", appearance.index("\n  else\n", 0))
        self.assertGreater(wallpaper_index, undercover_end)
        self.assertIn("Applied the FLASH Mr. Robot-inspired wallpaper", appearance)

    def test_xfce_path_does_not_install_mate_or_change_default_session(self):
        xfce_start = self.source.index("install_xfce_mode() {")
        xfce_end = self.source.index("\ninstall_mode() {", xfce_start)
        xfce = self.source[xfce_start:xfce_end]
        self.assertIn('is_kali || fail "This installer is for an existing Kali Linux system."', xfce)
        self.assertNotIn("kali-desktop-mate", xfce)
        self.assertNotIn("update-alternatives --set", xfce)

    def test_xfce_terminal_profile_and_restore_point(self):
        self.assertIn('"FontName": "Hack Regular 12"', self.source)
        self.assertIn('"ColorForeground": "#AAAAAA"', self.source)
        self.assertIn('"ColorBackground": "#000000"', self.source)
        self.assertIn('"ScrollingBar": "TERMINAL_SCROLLBAR_NONE"', self.source)
        self.assertIn(".xfce-baseline-captured", self.source)
        self.assertIn("Restored saved Xfce appearance and XFCE Terminal configuration.", self.source)


if __name__ == "__main__":
    unittest.main()
