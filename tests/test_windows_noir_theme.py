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
        self.assertIn("$seenHives.ContainsKey($requiredHive)", self.engine)

    def test_legacy_launcher_name_is_removed(self):
        self.assertFalse((ROOT / "Set-Shell-Color1F-SegoeUI.bat").exists())

    def test_batch_runs_adjacent_engine_and_supports_restore(self):
        self.assertIn("%~dp0WindowsNoirTheme.ps1", self.bat)
        self.assertIn("-Restore", self.bat)
        self.assertIn("-ExecutionPolicy Bypass", self.bat)
        self.assertNotIn("net session", self.bat.lower())
        self.assertNotIn("runas", self.bat.lower())

    def test_theme_covers_current_default_and_machine_registry_hives(self):
        self.assertIn("[Microsoft.Win32.Registry]::CurrentUser", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::Users", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::LocalMachine", self.engine)
        self.assertIn("'HKU\\.DEFAULT\\", self.engine)
        self.assertIn("'HKLM\\", self.engine)
        self.assertIn("AppsUseLightTheme", self.engine)
        self.assertIn("SystemUsesLightTheme", self.engine)
        self.assertIn("Start-Process", self.engine)
        self.assertIn("-Verb RunAs", self.engine)
        self.assertNotIn("sc.exe", self.engine.lower())
        self.assertNotIn("taskkill", self.engine.lower())

    def test_theme_applies_full_window_oled_palette(self):
        for name in (
            "Control Panel\\Colors",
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
        self.assertIn("Set-SystemColors -Colors $configuration.SystemColors", self.engine)
        self.assertIn("Control Panel\\Colors", self.engine)
        self.assertIn("0x031A", self.engine)
        self.assertIn("EnableTransparency", self.engine)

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

    def test_shell_font_uses_documented_nonclient_metrics_api(self):
        self.assertIn("SystemParametersInfoW", self.engine)
        self.assertIn("SPI_SETNONCLIENTMETRICS", self.engine)
        self.assertIn("Segoe UI Variable", self.engine)
        self.assertIn("Segoe UI", self.engine)
        self.assertIn("InstalledFontCollection", self.engine)

    def test_noir_system_colors_remove_every_gray_accent(self):
        palette = self.engine.split("$systemColors = [ordered]@{", 1)[1]
        palette = palette.split("\n    }", 1)[0]
        values = set(re.findall(r"= '([0-9 ]+)'", palette))
        self.assertTrue(values)
        self.assertLessEqual(values, {"0 0 0", "255 255 255"})
        for key in ("Background", "Window", "Menu", "BtnFace", "AppWorkspace",
                    "ActiveTitle", "InactiveTitle", "WindowFrame", "ActiveBorder",
                    "InactiveBorder", "InfoWindow", "MenuBar"):
            self.assertRegex(palette, rf"{key} = '0 0 0'")
        for key in ("WindowText", "MenuText", "TitleText", "BtnText",
                    "InactiveTitleText", "InfoText"):
            self.assertRegex(palette, rf"{key} = '255 255 255'")
        self.assertRegex(palette, r"Hilight = '0 0 0'")
        self.assertRegex(palette, r"HotTrackingColor = '255 255 255'")
        self.assertRegex(palette, r"MenuHilight = '0 0 0'")
        for gray in ("84 86 88", "144 146 148", "204 206 208"):
            self.assertNotIn(gray, palette)
        self.assertIn("$accentColor = -16777216", self.engine)
        self.assertIn("$inactiveAccentColor = -16777216", self.engine)


    def test_aveyo_shell_palette_covers_taskbar_start_menu_and_default_profile(self):
        for name in ("AccentColorMenu", "StartColorMenu", "AccentPalette",
                     "ColorPrevalence", "AccentColorInactive"):
            self.assertIn(name, self.engine)
        self.assertIn("HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Accent", self.engine)
        self.assertIn("HKU\\.DEFAULT\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Accent", self.engine)
        self.assertIn("HKU\\.DEFAULT\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", self.engine)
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
        self.assertIn("ColorTable", self.engine)


    def test_accent_palette_contains_only_black_and_white_with_black_shell_surfaces(self):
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

    def test_aveyo_logon_and_secure_desktop_backgrounds_are_black(self):
        for name in ("DisableAcrylicBackgroundOnLogon", "DisableLogonBackgroundImage",
                     "PersonalColors_Background", "PersonalColors_Accent"):
            self.assertIn(name, self.engine)
        self.assertIn("HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon", self.engine)
        self.assertIn("HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\System", self.engine)
        self.assertIn("HKLM\\SOFTWARE\\Policies\\Microsoft\\Windows\\Personalization", self.engine)
        self.assertIn("Background'; Kind = 'String'; Value = '0 0 0'", self.engine)
        self.assertIn("PersonalColors_Background'; Kind = 'String'; Value = '#000000'", self.engine)
        self.assertIn("NoLockScreen'; Kind = 'DWord'; Value = 1", self.engine)

    def test_registry_snapshot_supports_all_managed_hives_and_v3_migration(self):
        self.assertIn("function Get-RegistryPathParts", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::Users", self.engine)
        self.assertIn("[Microsoft.Win32.Registry]::LocalMachine", self.engine)
        self.assertIn("$parts.Root.OpenSubKey", self.engine)
        self.assertIn("$parts.Root.CreateSubKey", self.engine)
        self.assertIn("Version = 3", self.engine)
        self.assertIn("$backup.Version = 3", self.engine)
        self.assertIn("Restore-RegistrySnapshot -Entries @($backup.RegistryValues)", self.engine)

    def test_personalize_prevalence_spelling_is_corrected(self):
        self.assertIn("Name = 'ColorPrevalence'", self.engine)
        self.assertNotIn("Name = 'ColorPrevalance'", self.engine)

    def test_console_theme_is_strict_black_and_white(self):
        self.assertIn("ScreenColors", self.engine)
        self.assertIn("PopupColors", self.engine)
        self.assertIn("Cascadia Mono", self.engine)
        self.assertIn("Consolas", self.engine)
        self.assertIn("ColorTable", self.engine)
        self.assertIn("0x0F", self.engine)
        self.assertIn("0xF0", self.engine)
        self.assertIn("$paletteValue = if ($index -eq 0) { 0x000000 } else { 0xFFFFFF }", self.engine)
        self.assertNotIn("$index * 0x111111", self.engine)

    def test_script_does_not_replace_desktop_or_restart_explorer(self):
        lowered = self.engine.lower()
        self.assertNotIn("setdeskwallpaper", lowered)
        self.assertNotIn("spi_setdeskwallpaper", lowered)
        self.assertNotIn("taskkill", lowered)
        self.assertNotIn("stop-process -name explorer", lowered)


if __name__ == "__main__":
    unittest.main()
