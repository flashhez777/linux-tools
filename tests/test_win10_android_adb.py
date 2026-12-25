import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PS1 = ROOT / "flash-win10-android11-cubot-note9.ps1"
BAT = ROOT / "flash-win10-android11-cubot-note9.bat"


class Win10AndroidAdbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = PS1.read_text(encoding="utf-8") if PS1.exists() else ""
        cls.launcher = BAT.read_text(encoding="utf-8") if BAT.exists() else ""

    def test_windows_installer_files_exist(self):
        self.assertTrue(PS1.is_file(), "Windows ADB PowerShell installer is missing")
        self.assertTrue(BAT.is_file(), "double-click BAT launcher is missing")

    def test_bootstraps_official_google_platform_tools_without_termux(self):
        self.assertIn("https://dl.google.com/android/repository/platform-tools-latest-windows.zip", self.script)
        self.assertIn("adb.exe", self.script)
        self.assertIn("Expand-Archive", self.script)
        self.assertNotIn("termux-api", self.script.lower())
        self.assertNotIn("termux-wallpaper", self.script.lower())
        self.assertNotIn("pkg install", self.script.lower())

    def test_refuses_wrong_device_or_android_version(self):
        self.assertIn("ro.product.manufacturer", self.script)
        self.assertIn("ro.product.model", self.script)
        self.assertIn("ro.build.version.sdk", self.script)
        self.assertIn("Note", self.script)
        self.assertIn("30", self.script)
        self.assertIn("CUBOT Note 9 / Android 11", self.script)
        self.assertIn("$identity -notmatch '(?i)CUBOT' -or $identity -notmatch", self.script)

    def test_requires_single_authorized_adb_device(self):
        self.assertIn("'devices', '-l'", self.script)
        self.assertIn("unauthorized", self.script)
        self.assertIn("more than one", self.script.lower())

    def test_backs_up_settings_before_writing_and_supports_restore(self):
        self.assertIn("ConvertTo-Json", self.script)
        self.assertIn("first-run.json", self.script)
        self.assertIn("function Save-FirstRunBackup", self.script)
        self.assertIn("function Restore-Profile", self.script)
        self.assertIn("'settings', 'delete'", self.script)

    def test_applies_windows_light_mode_and_animation_profile_with_readback(self):
        self.assertIn("'cmd', 'uimode', 'night', 'no'", self.script)
        for key in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.assertIn(key, self.script)
        self.assertIn("Read-back", self.script)

    def test_generates_device_sized_windows_10_wallpaper_and_hands_to_wallpaper_picker(self):
        self.assertIn("System.Drawing", self.script)
        self.assertIn("'wm', 'size'", self.script)
        self.assertIn("FLASH-Windows10", self.script)
        self.assertIn("android.intent.action.ATTACH_DATA", self.script)
        self.assertIn("Wallpaper", self.script)

    def test_offers_official_square_home_and_sets_default_only_when_installed(self):
        self.assertIn("com.ss.squarehome2", self.script)
        self.assertIn("market://details?id=com.ss.squarehome2", self.script)
        self.assertIn("'cmd', 'package', 'set-home-activity'", self.script)
        self.assertIn("function Test-PackageInstalled", self.script)
        self.assertIn("function Get-PackageHomeActivity", self.script)
        self.assertIn("android.intent.category.HOME", self.script)
        self.assertIn("$homeActivity", self.script)

    def test_does_not_claim_to_reskin_protected_system_ui_or_flash_firmware(self):
        self.assertIn("status bar", self.script.lower())
        self.assertIn("root", self.script.lower())
        self.assertIn("bootloader", self.script.lower())
        self.assertNotIn("fastboot.exe", self.script.lower())
        self.assertNotIn("flash boot", self.script.lower())
        self.assertIn("does not replace", self.script.lower())

    def test_batch_launcher_bootstraps_the_powershell_installer_without_termux(self):
        self.assertIn("powershell.exe", self.launcher.lower())
        self.assertIn("-executionpolicy bypass", self.launcher.lower())
        self.assertIn("flash-win10-android11-cubot-note9.ps1", self.launcher)
        self.assertIn("raw.githubusercontent.com/flashhez777/linux-tools/", self.launcher)
        self.assertIn("Invoke-WebRequest", self.launcher)
        self.assertIn("%LOCALAPPDATA%", self.launcher)
        self.assertNotIn("termux", self.launcher.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
