from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Set-Windows-Legacy-Media.ps1"
README = ROOT / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "windows-update-disable-ci.yml"


class WindowsLegacyMediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_enables_directplay_and_legacy_windows_media_player(self):
        self.assertIn("FeatureName 'DirectPlay'", self.script)
        self.assertIn("'WindowsMediaPlayer'", self.script)
        self.assertIn("'MediaPlayback'", self.script)
        self.assertIn("Media.MediaFeaturePack", self.script)
        self.assertIn("NamePattern 'Media.WindowsMediaPlayer*'", self.script)

    def test_registers_windows_photo_viewer_without_forcing_user_defaults(self):
        self.assertIn("PhotoViewer.FileAssoc.Tiff", self.script)
        self.assertIn("Windows Photo Viewer", self.script)
        self.assertIn("FileAssociations", self.script)
        self.assertIn("ms-settings:defaultapps", self.script)
        lowered = self.script.lower()
        self.assertNotIn(r"hkcu:\software\microsoft\windows\currentversion\explorer\fileexts", lowered)
        self.assertNotIn("set-userchoice", lowered)

    def test_registers_native_windows_imaging_component_image_formats(self):
        expected_extensions = (
            ".bmp", ".dib", ".gif", ".ico", ".jfif", ".jpe", ".jpeg",
            ".jpg", ".jxr", ".png", ".tif", ".tiff", ".wdp",
        )
        for extension in expected_extensions:
            with self.subTest(extension=extension):
                self.assertIn(f"'{extension}'", self.script)
                self.assertIn(extension, self.readme)

    def test_installs_capabilities_through_native_dism(self):
        lowered = self.script.lower()
        self.assertIn("function invoke-dismcapabilityinstall", lowered)
        self.assertIn("dism.exe", lowered)
        self.assertIn("/add-capability", lowered)
        self.assertIn("/norestart", lowered)
        self.assertIn("redirectstandardoutput", lowered)
        self.assertIn("redirectstandarderror", lowered)
        self.assertIn("exitcode", lowered)
        self.assertNotIn("add-windowscapability -online", lowered)

    def test_registers_windows_media_player_video_and_playlist_formats(self):
        expected_extensions = (
            ".asf", ".asx", ".avi", ".dvr-ms", ".m1v", ".m2ts", ".m4v",
            ".mov", ".mp4", ".mp4v", ".mpg", ".mpeg", ".mpe", ".wm",
            ".wmv", ".wmx", ".wmd", ".wax", ".wvx", ".wpl",
            ".3g2", ".3gp", ".3gp2", ".3gpp", ".ivf",
        )
        for extension in expected_extensions:
            with self.subTest(extension=extension):
                self.assertIn(f"'{extension}'", self.script)
        self.assertIn("FLASH.WindowsMediaPlayer.", self.script)
        self.assertIn("Windows Media Player Legacy", self.script)

    def test_sets_machine_default_association_policy_for_supported_editions(self):
        self.assertIn("DefaultAssociationsConfiguration", self.script)
        self.assertIn("HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\System", self.script)
        self.assertIn("/Import-DefaultAppAssociations", self.script)
        self.assertIn("DefaultAssociations.xml", self.script)
        self.assertIn("new user profiles", self.script.lower())
        self.assertIn("at sign-in for every user", self.readme.lower())

    def test_registry_writes_use_the_explicit_64_bit_machine_view(self):
        self.assertIn("RegistryKey]::OpenBaseKey", self.script)
        self.assertIn("RegistryView]::Registry64", self.script)
        self.assertIn("Registry read-back verification failed", self.script)

    def test_process_failures_are_reported_with_process_and_exit_code(self):
        lowered = self.script.lower()
        self.assertIn("function invoke-checkedprocess", lowered)
        self.assertIn("processname", lowered)
        self.assertIn("exit code", lowered)
        self.assertIn("start-process", lowered)
        self.assertIn("could not start process or wait for process", lowered)

    def test_console_pauses_after_fatal_failure(self):
        self.assertIn("function wait-forfailureacknowledgement", self.script.lower())
        self.assertIn("read-host", self.script.lower())
        self.assertIn("wait-forfailureacknowledgement", self.script.lower())
        self.assertIn("press enter to close this window", self.script.lower())
        self.assertIn("flash_no_failure_pause", self.script.lower())

    def test_failure_pause_happens_before_nonzero_exit(self):
        lowered = self.script.lower()
        self.assertIn("wait-forfailureacknowledgement", lowered)
        self.assertIn("if ($script:failures.count -gt 0)", lowered)
        self.assertIn("exit 1", lowered)

    def test_unattended_mode_can_disable_the_failure_pause(self):
        self.assertIn("$env:FLASH_NO_FAILURE_PAUSE -eq '1'", self.script)
        self.assertIn("FLASH_NO_FAILURE_PAUSE=1", self.readme)

    def test_child_processes_use_the_checked_process_runner(self):
        self.assertIn("DISM Add-Capability", self.script)
        self.assertIn("DISM Import-DefaultAppAssociations", self.script)
        self.assertIn("DirectX June 2010 package extraction", self.script)
        self.assertIn("DirectX June 2010 runtime setup", self.script)
        self.assertEqual(self.script.count("Start-Process @startParameters"), 1)

    def test_enables_netfx3_on_older_windows_builds(self):
        self.assertIn("function Install-NetFx3Framework", self.script)
        self.assertIn("FeatureName 'NetFx3'", self.script)
        self.assertIn("CurrentBuild", self.script)
        self.assertIn("28000", self.script)
        self.assertIn("Windows 11 26H1", self.readme)
        self.assertIn("MediaPlayback", self.readme)
        self.assertIn("LegacyComponents", self.readme)

    def test_uses_microsoft_standalone_netfx3_installer_on_windows_11_26h1(self):
        self.assertIn("https://go.microsoft.com/fwlink/?LinkID=2337635", self.script)
        self.assertIn("Get-AuthenticodeSignature", self.script)
        self.assertIn("Microsoft Corporation", self.script)
        self.assertIn("'.NET Framework 3.5 standalone installer'", self.script)
        self.assertIn("'/q'", self.script)

    def test_enables_windows_media_playback_and_wmp_legacy_features(self):
        self.assertIn("'MediaPlayback'", self.script)
        self.assertIn("FeatureName 'WindowsMediaPlayer'", self.script)
        self.assertIn("function Enable-WindowsMediaFeatures", self.script)
        self.assertIn("Media.MediaFeaturePack", self.script)

    def test_enables_legacy_components_parent_and_directplay(self):
        self.assertIn("FeatureName 'LegacyComponents'", self.script)
        self.assertIn("FeatureName 'DirectPlay'", self.script)

    def test_uses_windows_media_player_capability_fallback(self):
        self.assertIn("NamePattern 'Media.WindowsMediaPlayer*'", self.script)

    def test_uses_inbox_dism_for_optional_features_without_dism_powershell_module(self):
        lowered = self.script.lower()
        self.assertIn("function invoke-dismcommand", lowered)
        self.assertIn("function get-dismoptionalfeaturestate", lowered)
        self.assertIn("/get-featureinfo", lowered)
        self.assertIn("/enable-feature", lowered)
        self.assertIn("dism.exe", lowered)
        self.assertNotIn("import-module dism", lowered)
        self.assertNotIn("get-windowsoptionalfeature", lowered)
        self.assertNotIn("enable-windowsoptionalfeature", lowered)

    def test_has_wmp_feature_and_capability_fallback_for_windows_10_and_11(self):
        self.assertIn("Media.WindowsMediaPlayer~~~~0.0.12.0", self.script)
        self.assertIn("WindowsMediaPlayer", self.script)
        self.assertIn("function Get-OnlineWindowsCapabilities", self.script)
        self.assertIn("function Enable-WindowsMediaFeatures", self.script)
        self.assertIn("Media.MediaFeaturePack", self.script)
        self.assertIn("Windows Media Player Legacy is not available", self.script)

    def test_netfx3_can_use_matching_windows_installation_media(self):
        self.assertIn("$NetFx3SourcePath", self.script)
        self.assertIn("/Source:", self.script)
        self.assertIn("/LimitAccess", self.script)
        self.assertIn("NetFx3SourcePath", self.readme)

    def test_all_windows_optional_feature_servicing_uses_inbox_dism(self):
        for forbidden in (
            "Import-Module Dism",
            "Get-WindowsOptionalFeature",
            "Enable-WindowsOptionalFeature",
            "Get-WindowsCapability",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.script)
        self.assertIn("function Get-DismExecutablePath", self.script)
        self.assertIn("function Get-OnlineWindowsCapabilities", self.script)
        self.assertIn("function Invoke-DismCommand", self.script)

    def test_documents_windows_10_build_19044_dism_netfx3_recovery(self):
        self.assertIn("Windows 10 version 21H2/build 19044", self.readme)
        self.assertIn("NetFx3", self.readme)
        self.assertIn("NetFx3SourcePath", self.readme)

    def test_netfx_source_path_is_quoted_across_both_relaunch_paths(self):
        self.assertIn("$quoteCharacter = [char]34", self.script)
        self.assertIn("$quotedScriptPath", self.script)
        self.assertIn("$quotedNetFx3SourcePath", self.script)
        self.assertIn("$childArguments += $quotedNetFx3SourcePath", self.script)
        self.assertIn("$hostArguments += $quotedNetFx3SourcePath", self.script)

    def test_photo_viewer_registry_registration_falls_back_to_current_user(self):
        self.assertIn("function Register-WindowsPhotoViewerForScope", self.script)
        self.assertIn("function Register-WindowsMediaPlayerForScope", self.script)
        self.assertIn("HKCU:\\Software\\Classes", self.script)
        self.assertIn("PhotoViewerRegistryScope", self.script)
        self.assertIn("CurrentUser", self.script)
        self.assertIn("OpenSubKey($subKey, $true)", self.script)

    def test_machine_default_associations_only_use_machine_registered_progids(self):
        self.assertIn("PhotoViewerRegistryScope -eq 'Machine'", self.script)
        self.assertIn("MediaPlayerRegistryScope -eq 'Machine'", self.script)

    def test_windows_version_detection_supports_build_based_servicing(self):
        self.assertIn("CurrentBuild", self.script)
        self.assertIn("Windows 11 26H1", self.script)
        self.assertIn("Windows 10 and Windows 11", self.readme)

    def test_uses_only_official_microsoft_legacy_directx_package(self):
        self.assertIn(
            "https://download.microsoft.com/download/8/4/a/84a35bf1-dafe-4ae8-82af-ad2ae20b6b14/directx_Jun2010_redist.exe",
            self.script,
        )
        self.assertIn("Get-AuthenticodeSignature", self.script)
        self.assertIn("DXSETUP.exe", self.script)
        self.assertIn("/silent", self.script)

    def test_documents_directx_scope_and_default_app_limitation(self):
        self.assertIn("Windows legacy media and DirectX setup", self.readme)
        self.assertIn("UserChoice", self.readme)
        self.assertIn("DirectX End-User Runtimes (June 2010)", self.readme)

    def test_ci_parses_the_script_and_runs_the_contract_tests(self):
        self.assertIn('"Set-Windows-Legacy-Media.ps1"', self.workflow)
        self.assertIn('"tests/test_windows_legacy_media.py"', self.workflow)
        self.assertIn("Set-Windows-Legacy-Media.ps1", self.workflow)


if __name__ == "__main__":
    unittest.main()
