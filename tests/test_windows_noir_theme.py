from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
BAT = ROOT / "WindowsNoirTheme.bat"
ENGINE = ROOT / "WindowsNoirTheme.ps1"


class WindowsNoirThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bat = BAT.read_text(encoding="utf-8")
        cls.engine = ENGINE.read_text(encoding="utf-8")

    def test_configuration_runtime_smoke_mode_is_available(self):
        self.assertIn("[switch]$ValidateOnly", self.engine)
        self.assertIn("if ($ValidateOnly)", self.engine)
        self.assertIn("Get-ConfigurationChanges", self.engine)
        self.assertIn("Get-RegistryPathParts -Path $change.Path", self.engine)
        self.assertIn("$seenHives.ContainsKey('HKCU')", self.engine)
        self.assertIn("$forbiddenHive", self.engine)

    def test_legacy_launcher_name_is_removed(self):
        self.assertFalse((ROOT / "Set-Shell-Color1F-SegoeUI.bat").exists())

    def test_batch_runs_adjacent_engine_and_supports_restore(self):
        self.assertIn("%~dp0WindowsNoirTheme.ps1", self.bat)
        self.assertIn("-Restore", self.bat)
        self.assertIn("-ExecutionPolicy Bypass", self.bat)
        self.assertNotIn("net session", self.bat.lower())
        self.assertNotIn("runas", self.bat.lower())

    def test_restore_engine_supports_legacy_hives_but_new_theme_is_current_user_only(self):
        self.assertIn("[Microsoft.Win32.Registry]::CurrentUser", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::Users", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::LocalMachine", self.engine)
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        self.assertNotIn("'HKU\\", config)
        self.assertNotIn("'HKLM\\", config)
        self.assertIn("AppsUseLightTheme", self.engine)
        self.assertIn("SystemUsesLightTheme", self.engine)
        self.assertIn("Test-NativeExplorerDarkModeSupported", self.engine)
        self.assertIn("Start-Process", self.engine)
        self.assertIn("-Verb RunAs", self.engine)
        self.assertNotIn("sc.exe", self.engine.lower())
        self.assertNotIn("taskkill", self.engine.lower())

    def test_theme_uses_native_dark_mode_without_global_system_color_override(self):
        for name in (
            "SetSysColors",
            "GetSysColor",
            "ColorPrevalence",
            "AccentColor",
            "AccentColorInactive",
            "ActiveTitle",
            "InactiveTitle",
            "WindowText",
            "MenuText",
            "BtnFace",
            "BtnText",
            "InfoWindow",
            "MenuHilight",
        ):
            self.assertIn(name, self.engine)
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        self.assertNotIn("Control Panel\\Colors", config)
        self.assertNotIn("$systemColors", config)
        apply = self.engine.split("function Apply-Theme {", 1)[1]
        apply = apply.split("\ntry {\n    if ($ValidateOnly)", 1)[0]
        self.assertNotIn("Set-SystemColors -Colors $configuration.SystemColors", apply)
        self.assertNotIn("Set-NonClientFonts -FaceName", apply)
        self.assertIn("EnableTransparency", config)
        self.assertIn("17763", self.engine)

    def test_generic_object_list_is_materialized_without_array_subexpression(self):
        configuration = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        configuration = configuration.split("function Restore-RegistrySnapshot {", 1)[0]
        self.assertIn("RegistryChanges = $changes.ToArray()", configuration)
        self.assertNotIn("RegistryChanges = @($changes)", configuration)

    def test_console_registry_paths_do_not_wrap_generic_list_in_pipeline_array(self):
        function = self.engine.split("function Get-ConsoleRegistryPaths {", 1)[1]
        function = function.split("function Get-SystemColorIndexMap {", 1)[0]
        self.assertIn("return $paths.ToArray()", function)
        self.assertNotIn("return @($paths | Select-Object -Unique)", function)

    def test_top_level_error_reports_original_location_and_stack(self):
        self.assertIn("$failure.InvocationInfo.ScriptLineNumber", self.engine)
        self.assertIn("$failure.ScriptStackTrace", self.engine)
        self.assertIn("[FATAL]", self.engine)

    def test_theme_snapshot_restores_only_owned_values_and_migrates_v1(self):
        self.assertIn("active-backup.json", self.engine)
        self.assertIn("GetValueKind", self.engine)
        self.assertIn("SetValue", self.engine)
        self.assertIn("DeleteValue", self.engine)
        self.assertIn("[switch]$Restore", self.engine)
        self.assertIn("Save-ThemeBackup", self.engine)
        self.assertIn("SystemColors = $systemColorSnapshot", self.engine)
        self.assertIn("Upgrade an existing v1 restore point", self.engine)
        self.assertIn("Set-SystemColors -Colors $backup.SystemColors", self.engine)

    def test_native_dark_apply_does_not_replace_nonclient_fonts(self):
        self.assertIn("SystemParametersInfoW", self.engine)
        self.assertIn("SPI_SETNONCLIENTMETRICS", self.engine)
        apply = self.engine.split("function Apply-Theme {", 1)[1]
        apply = apply.split("\ntry {\n    if ($ValidateOnly)", 1)[0]
        self.assertNotIn("Set-NonClientFonts -FaceName", apply)
        self.assertNotIn("Get-InstalledFontNames", self.engine)

    def test_native_dark_mode_leaves_windows_classic_color_table_untouched(self):
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        self.assertNotIn("Control Panel\\\\Colors", config)
        self.assertNotIn("HotTrackingColor", config)
        self.assertNotIn("Hilight", config)
        self.assertNotIn("MenuHilight", config)
        self.assertNotIn("SetSysColors", config)

    def test_apply_restores_previous_theme_before_applying_native_dark_mode(self):
        apply = self.engine.split("function Apply-Theme {", 1)[1]
        apply = apply.split("\ntry {\n    if ($ValidateOnly)", 1)[0]
        self.assertIn("Test-Path -LiteralPath $script:BackupFile", apply)
        self.assertIn("Restore-Backup", apply)
        self.assertIn("$recoveredPrevious = $true", apply)
        self.assertIn("No previous FLASH Noir restore snapshot was present", apply)
        self.assertIn("Save-ThemeBackup", apply)
        self.assertLess(apply.index("Restore-Backup"), apply.index("Save-ThemeBackup"))
        self.assertIn("Native Windows dark mode was applied.", apply)

    def test_shell_dark_palette_is_black_and_white_for_current_user_only(self):
        for name in ("AccentColorMenu", "StartColorMenu", "AccentPalette",
                     "ColorPrevalence", "AccentColorInactive"):
            self.assertIn(name, self.engine)
        self.assertIn("HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Accent", self.engine)
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        self.assertIn("$accentPath = 'HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Accent'", config)
        self.assertNotIn("'HKU\\", config)
        self.assertIn("$accentPalette = [byte[]]@(", self.engine)
        self.assertIn("Kind = 'Binary'; Value = $accentPalette", self.engine)
        palette = self.engine.split("$accentPalette = [byte[]]@(", 1)[1].split(")", 1)[0]
        palette_values = [int(value, 16) for value in re.findall(r"0x([0-9A-Fa-f]{2})", palette)]
        self.assertEqual(palette_values, [
            0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
            0x00, 0x00, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
            0x00, 0x00, 0x00, 0xFF, 0x00, 0x00, 0x00, 0xFF,
            0x00, 0x00, 0x00, 0xFF, 0x00, 0x00, 0x00, 0xFF,
        ])
        self.assertIn("AccentPalette", self.engine)


    def test_accent_palette_contains_only_black_and_white_with_dark_surfaces(self):
        palette = self.engine.split("$accentPalette = [byte[]]@(", 1)[1]
        palette = palette.split(")", 1)[0]
        values = [int(value, 16) for value in re.findall(r"0x([0-9A-Fa-f]{2})", palette)]
        self.assertEqual(len(values), 32)
        expected = [
            0xFF, 0xFF, 0xFF, 0xFF,  # White hover accent
            0xFF, 0xFF, 0xFF, 0xFF,  # White accent color
            0x00, 0x00, 0x00, 0xFF,  # Black active titlebar/border
            0xFF, 0xFF, 0xFF, 0xFF,  # White Settings icons
            0x00, 0x00, 0x00, 0xFF,  # Black Start/Action Center
            0x00, 0x00, 0x00, 0xFF,  # Black taskbar foreground
            0x00, 0x00, 0x00, 0xFF,  # Black taskbar background
            0x00, 0x00, 0x00, 0xFF,  # Black unused slot
        ]
        self.assertEqual(values, expected)
        for gray in ("0x90, 0x92, 0x94", "0xB0, 0xB2, 0xB4", "0xCC, 0xCE, 0xD0"):
            self.assertNotIn(gray, palette)
        self.assertLessEqual(set(values), {0x00, 0xFF})

    def test_native_dark_theme_does_not_change_logon_or_lock_screen_policies(self):
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        for name in ("DisableAcrylicBackgroundOnLogon", "DisableLogonBackgroundImage",
                     "PersonalColors_Background", "PersonalColors_Accent", "NoLockScreen"):
            self.assertNotIn(name, config)

    def test_registry_snapshot_supports_all_managed_hives_and_v3_migration(self):
        self.assertIn("function Get-RegistryPathParts", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::Users", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::LocalMachine", self.engine)
        self.assertIn("$parts.Root.OpenSubKey", self.engine)
        self.assertIn("$parts.Root.CreateSubKey", self.engine)
        self.assertIn("Version = 3", self.engine)
        self.assertIn("$backup.Version = 3", self.engine)
        self.assertIn("Restore-RegistrySnapshot -Entries @($backup.RegistryValues)", self.engine)
        self.assertIn("if ($null -ne $backup.PSObject.Properties['SystemColors'])", self.engine)
        self.assertIn("if ($null -ne $backup.NonClientFonts)", self.engine)

    def test_personalize_prevalence_spelling_is_corrected(self):
        self.assertIn("Name = 'ColorPrevalence'", self.engine)
        self.assertNotIn("Name = 'ColorPrevalance'", self.engine)

    def test_native_dark_mode_does_not_modify_console_palette(self):
        config = self.engine.split("function Get-ConfigurationChanges {", 1)[1]
        config = config.split("function Restore-RegistrySnapshot {", 1)[0]
        for name in ("ScreenColors", "PopupColors", "FaceName", "ColorTable"):
            self.assertNotIn(name, config)
        self.assertNotIn("HKCU\\\\Console", config)

    def test_script_restarts_explorer_after_apply_and_explicit_restore(self):
        self.assertNotIn("setdeskwallpaper", self.engine.lower())
        self.assertNotIn("spi_setdeskwallpaper", self.engine.lower())

        self.assertIn("function Restart-Explorer {", self.engine)
        restart = self.engine.split("function Restart-Explorer {", 1)[1]
        restart = restart.split("\nfunction ", 1)[0]
        self.assertIn("Get-Process -Name 'explorer'", restart)
        self.assertIn("Stop-Process -Id", restart)
        self.assertIn("Start-Process -FilePath $explorerPath", restart)

        apply = self.engine.split("function Apply-Theme {", 1)[1]
        apply = apply.split("\ntry {\n    if ($ValidateOnly)", 1)[0]
        self.assertLess(apply.index("Send-ThemeChange"), apply.index("Restart-Explorer"))
        self.assertIn("Restart-Explorer", apply)

        restore = self.engine.split("if ($Restore) {", 1)[1]
        restore = restore.split("\n    }\n    else {", 1)[0]
        self.assertLess(restore.index("Restore-Backup"), restore.index("Restart-Explorer"))


if __name__ == "__main__":
    unittest.main()
