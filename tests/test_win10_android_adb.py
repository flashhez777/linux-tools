import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PS1 = ROOT / "flash-win10-android11-cubot-note9.ps1"
BAT = ROOT / "flash-win10-android11-cubot-note9.bat"
LINUX = ROOT / "flash-win10-android11-cubot-note9-linux.sh"


class Win10AndroidAdbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = PS1.read_text(encoding="utf-8") if PS1.exists() else ""
        cls.launcher = BAT.read_text(encoding="utf-8") if BAT.exists() else ""
        cls.linux = LINUX.read_text(encoding="utf-8") if LINUX.exists() else ""

    def test_windows_and_linux_host_installers_exist(self):
        self.assertTrue(PS1.is_file(), "Windows PowerShell installer is missing")
        self.assertTrue(BAT.is_file(), "Windows double-click bootstrapper is missing")
        self.assertTrue(LINUX.is_file(), "Linux ADB installer is missing")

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
        self.assertIn("CUBOT Note 9 / Android 11", self.script)
        self.assertIn("$identity -notmatch '(?i)CUBOT' -or $identity -notmatch", self.script)
        self.assertIn("$api -ne '30'", self.script)
        self.assertIn("NOTE[\\s_-]*9", self.script)

    def test_requires_single_authorized_adb_device(self):
        self.assertIn("'devices', '-l'", self.script)
        self.assertIn("unauthorized", self.script)
        self.assertIn("More than one authorized", self.script)

    def test_backs_up_settings_before_writing_and_supports_restore(self):
        self.assertIn("ConvertTo-Json", self.script)
        self.assertIn("first-run.json", self.script)
        self.assertIn("function Save-FirstRunBackup", self.script)
        self.assertIn("function Restore-Profile", self.script)
        self.assertIn("'settings', 'delete'", self.script)
        self.assertIn("RESTORE_WALLPAPER", self.script)

    def test_applies_windows_light_mode_and_animation_profile_with_readback(self):
        self.assertIn("'cmd', 'uimode', 'night', 'no'", self.script)
        for key in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.assertIn(key, self.script)
        self.assertIn("Read-back", self.script)

    def test_downloads_checksum_verifies_and_adb_installs_custom_launcher(self):
        self.assertIn("win10-android-launcher-v1", self.script)
        self.assertIn("FLASH-Windows10-AndroidLauncher.apk", self.script)
        self.assertIn("Get-FileHash", self.script)
        self.assertIn("'install', '-r'", self.script)
        self.assertIn("com.flashhez777.win10launcher", self.script)
        self.assertIn("'cmd', 'package', 'set-home-activity'", self.script)
        self.assertIn("function Get-PackageHomeActivity", self.script)
        self.assertIn("Get-PackageHomeActivity -Package", self.script)
        self.assertIn("android.intent.category.HOME", self.script)
        self.assertIn("WALLPAPER_APPLIED_HOME_AND_LOCK", self.script)
        self.assertIn("'pm', 'grant', $script:LauncherPackage, 'android.permission.READ_EXTERNAL_STORAGE'", self.script)
        self.assertIn("'pm', 'check-permission', 'android.permission.READ_EXTERNAL_STORAGE'", self.script)
        self.assertNotIn("com.ss.squarehome2", self.script)

    def test_does_not_claim_to_reskin_protected_system_ui_or_flash_firmware(self):
        self.assertIn("status bar", self.script.lower())
        self.assertIn("root", self.script.lower())
        self.assertIn("bootloader", self.script.lower())
        self.assertNotIn("fastboot.exe", self.script.lower())
        self.assertNotIn("flash boot", self.script.lower())
        self.assertIn("does not replace", self.script.lower())

    def test_batch_launcher_bootstraps_powershell_from_main_without_termux(self):
        self.assertIn("powershell.exe", self.launcher.lower())
        self.assertIn("-executionpolicy bypass", self.launcher.lower())
        self.assertIn("flash-win10-android11-cubot-note9.ps1", self.launcher)
        self.assertIn("raw.githubusercontent.com/flashhez777/linux-tools/main/", self.launcher)
        self.assertIn("Invoke-WebRequest", self.launcher)
        self.assertIn("%LOCALAPPDATA%", self.launcher)
        self.assertNotIn("termux", self.launcher.lower())

    def test_linux_installer_downloads_checks_installs_and_sets_home(self):
        self.assertIn("android-tools", self.linux)
        self.assertIn('adb_cmd install -r "$apk"', self.linux)
        self.assertIn("sha256sum", self.linux)
        self.assertIn("win10-android-launcher-v1", self.linux)
        self.assertIn("cmd package set-home-activity", self.linux)
        self.assertIn("resolve-activity --brief", self.linux)
        self.assertIn('home_component="$(adb_cmd shell cmd package resolve-activity', self.linux)
        self.assertIn("WALLPAPER_APPLIED_HOME_AND_LOCK", self.linux)
        self.assertIn("pm grant", self.linux)
        self.assertIn("pm check-permission", self.linux)
        self.assertNotIn("termux-api", self.linux.lower())
        self.assertNotIn("termux-wallpaper", self.linux.lower())
        self.assertNotIn("pkg install", self.linux.lower())

    def test_linux_restore_restores_home_wallpaper_and_original_home_app(self):
        self.assertIn("RESTORE_WALLPAPER", self.linux)
        self.assertIn("Original supported settings and Home app restored", self.linux)
        self.assertIn("set-home-activity", self.linux)


if __name__ == "__main__":
    unittest.main(verbosity=2)
