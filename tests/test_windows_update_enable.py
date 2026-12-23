from pathlib import Path
import hashlib
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "WindowsUpdatePolicyEngine.ps1"
REG = ROOT / "Enable-Windows-Update-Policies.reg"
ENABLE = ROOT / "Enable-Windows-Update-Policies.bat"
RESTORE = ROOT / "Restore-Windows-Update-Policies.bat"
README = ROOT / "README.md"

HELPER_COMMIT = "b6f0068c5a096bda14b762c13ec55e98bba63858"
HELPER_SHA256 = "ea828186bf3718dcae001d8634f2341bbd7813c0de3a2d36f92ebd665367efb7"


class WindowsUpdateEnableContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ENGINE.read_text(encoding="utf-8-sig")
        cls.reg = REG.read_text(encoding="utf-8-sig")
        cls.enable = ENABLE.read_text(encoding="utf-8-sig")
        cls.restore = RESTORE.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")

    def test_enable_engine_is_pinned_to_the_recoverable_helper_bytes(self):
        self.assertEqual(hashlib.sha256(ENGINE.read_bytes()).hexdigest(), HELPER_SHA256)
        expected = (
            "https://raw.githubusercontent.com/flashhez777/windows-tools/"
            + HELPER_COMMIT
            + "/WindowsUpdatePolicyEngine.ps1"
        )
        self.assertIn(expected, self.enable)
        self.assertIn(expected, self.restore)

    def test_both_enable_launchers_recover_missing_or_modified_helpers(self):
        for name, content in (("enable", self.enable), ("restore", self.restore)):
            with self.subTest(launcher=name):
                self.assertIn("WindowsUpdatePolicyEngine.ps1", content)
                self.assertIn("FLASH_ENGINE_LOCAL", content)
                self.assertIn("FLASH_ENGINE_CACHE", content)
                self.assertIn("FLASH_ENGINE_SHA256", content)
                self.assertIn("Get-FileHash", content)
                self.assertIn("Invoke-WebRequest", content)
                self.assertIn("[Net.SecurityProtocolType]::Tls12", content)
                self.assertIn("Move-Item -LiteralPath $temp -Destination $target", content)
                self.assertIn(":VERIFY_LOCAL", content)
                self.assertIn(":VERIFY_CACHE", content)
                self.assertIn(":DOWNLOAD_ENGINE", content)
                self.assertIn(":RUN_ENGINE", content)
                self.assertNotIn("[ERROR] Missing helper:", content)

    def test_launcher_defaults_to_all_and_passes_channel_selection(self):
        self.assertIn('if not defined INSIDER_CHANNEL set "INSIDER_CHANNEL=All"', self.enable)
        self.assertIn('-InsiderChannel "%INSIDER_CHANNEL%"', self.enable)
        self.assertIn("set \"INSIDER_CHANNEL=%~1\"", self.enable)

    def test_launcher_banner_reports_the_effective_windows_10_channel(self):
        self.assertIn('set "FLASH_BUILD=0"', self.enable)
        self.assertIn("CurrentBuildNumber", self.enable)
        self.assertIn(
            'if %FLASH_BUILD% GEQ 10240 if %FLASH_BUILD% LSS 22000 set "FLASH_IS_WINDOWS10=1"',
            self.enable,
        )
        self.assertIn(
            'if "%FLASH_IS_WINDOWS10%"=="1" set "FLASH_CHANNEL_LABEL=Public (Windows 10; Insider previews unavailable)"',
            self.enable,
        )
        self.assertIn("Selected servicing channel: %FLASH_CHANNEL_LABEL%.", self.enable)
        self.assertNotIn("Default channel: All (current Experimental preview track).", self.enable)
        self.assertLess(
            self.enable.index('set "FLASH_BUILD=0"'),
            self.enable.index("Selected servicing channel: %FLASH_CHANNEL_LABEL%."),
        )

    def test_launcher_does_not_duplicate_the_engine_success_summary(self):
        self.assertEqual(
            self.engine.count("Write-Host '[SUCCESS] Windows Update policies have been configured.'"),
            1,
        )
        self.assertNotIn("echo [SUCCESS] Windows Update policies have been configured.", self.enable)
        self.assertNotIn("Review the selected channel and eligibility notes above.", self.enable)
        self.assertIn(
            'if "%RESULT%"=="0" (\n    call :OPEN_UPDATE_SETTINGS',
            self.enable,
        )

    def test_legacy_canary_and_dev_aliases_map_to_current_experimental(self):
        for channel in ("All", "Canary", "Dev", "Experimental"):
            self.assertIn("'" + channel + "'", self.engine)
        self.assertIn("$RequestedChannel -in @('All', 'Canary', 'Dev', 'Experimental')", self.engine)
        self.assertIn("$branchReadinessLevel = 2", self.engine)
        self.assertIn("Microsoft consolidated the former Canary and Dev channels into", self.engine)

    def test_beta_and_release_preview_have_separate_channel_values(self):
        self.assertIn("$RequestedChannel -eq 'Beta'", self.engine)
        self.assertIn("$branchReadinessLevel = 4", self.engine)
        self.assertIn("$RequestedChannel -eq 'ReleasePreview'", self.engine)
        self.assertIn("$branchReadinessLevel = 8", self.engine)

    def test_preview_mode_enables_preview_policy_and_optional_diagnostics(self):
        self.assertIn("-Name 'ManagePreviewBuilds' -Value 2", self.engine)
        self.assertIn("-Name 'ManagePreviewBuildsPolicyValue' -Value 2", self.engine)
        self.assertIn("-Name 'BranchReadinessLevel' -Value $branchReadinessLevel", self.engine)
        self.assertIn("-Name 'AllowTelemetry' -Value 3", self.engine)
        self.assertIn("Insider eligibility verification failed", self.engine)

    def test_required_policy_values_use_direct_registry_api_for_write_and_verification(self):
        self.assertIn("[Microsoft.Win32.RegistryKey]::OpenBaseKey", self.engine)
        self.assertIn("[Microsoft.Win32.RegistryHive]::LocalMachine", self.engine)
        self.assertIn("[Microsoft.Win32.RegistryView]::Registry64", self.engine)
        self.assertIn(".CreateSubKey($subKeyPath)", self.engine)
        self.assertIn(".SetValue($Name, [int]$Value, [Microsoft.Win32.RegistryValueKind]::DWord)", self.engine)
        self.assertIn("function Remove-RegistryValue", self.engine)
        self.assertIn("$registryKey.DeleteValue($Name, $false)", self.engine)
        self.assertNotIn("Remove-ItemProperty -LiteralPath", self.engine)
        self.assertIn("Get-OptionalRegistryValue -Path $item.Path -Name $item.Name", self.engine)
        self.assertNotIn("Get-ItemPropertyValue -LiteralPath $item.Path", self.engine)

    def test_public_channel_verification_treats_absent_registry_values_as_absent(self):
        public_verification_start = self.engine.rindex("if ($resolvedChannel -eq 'Public') {")
        public_section = self.engine[public_verification_start:].split("\n    else {", 1)[0]
        self.assertNotIn("Get-ItemPropertyValue", public_section)
        self.assertIn("Get-OptionalRegistryValue -Path $WindowsUpdatePath -Name $name", public_section)
        self.assertIn("Get-OptionalRegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'", public_section)
        self.assertIn("function Get-OptionalRegistryValue", self.engine)
        self.assertIn("$registryKey.GetValueNames()", self.engine)

    def test_public_mode_removes_preview_channel_and_diagnostic_overrides(self):
        self.assertIn("-Name 'ManagePreviewBuilds' -Value 0", self.engine)
        self.assertIn("@('ManagePreviewBuildsPolicyValue', 'BranchReadinessLevel')", self.engine)
        self.assertIn("Public-channel verification failed", self.engine)
        self.assertIn("Remove-RegistryValue -Path $DataCollectionPath -Name 'AllowTelemetry'", self.engine)

    def test_windows_10_falls_back_to_public_servicing(self):
        self.assertIn("$BuildNumber -lt 22000", self.engine)
        self.assertIn("Windows 10 is not enrolled in the current Windows 11 Insider channel model", self.engine)
        self.assertIn("falls back to public Windows Update policies on Windows 10", self.readme)

    def test_direct_registry_import_requests_experimental_policy_without_faking_enrollment(self):
        self.assertIn('"ManagePreviewBuilds"=dword:00000002', self.reg)
        self.assertIn('"ManagePreviewBuildsPolicyValue"=dword:00000002', self.reg)
        self.assertIn('"BranchReadinessLevel"=dword:00000002', self.reg)
        self.assertIn('"AllowTelemetry"=dword:00000003', self.reg)
        self.assertIn("Experimental Windows Insider preview channel", self.reg)
        self.assertIn("A .reg file cannot authenticate an account or accept terms", self.reg)

    def test_successful_windows_11_apply_opens_insider_settings_for_account_enrollment(self):
        self.assertIn('ms-settings:windowsinsiderprogram', self.enable)
        self.assertIn("Finish Windows Insider enrollment in Settings", self.enable)
        self.assertIn("link your registered Microsoft account", self.enable)
        self.assertIn("call :OPEN_UPDATE_SETTINGS", self.enable)
        self.assertIn(":OPEN_UPDATE_SETTINGS", self.enable)
        self.assertEqual(
            self.enable.count('if /I "%INSIDER_CHANNEL%"=="Public" goto :OPEN_NORMAL_UPDATE_SETTINGS'),
            1,
        )
        self.assertIn("if %FLASH_BUILD% GEQ 22000 (", self.enable)
        self.assertIn("Do not direct-import", self.reg)
        self.assertIn("on Windows 10", self.reg)

    def test_update_deferrals_are_removed_without_disabling_safeguard_holds(self):
        self.assertIn("'DeferFeatureUpdatesPeriodInDays'", self.engine)
        self.assertIn("'DeferQualityUpdatesPeriodInDays'", self.engine)
        self.assertIn("'TargetReleaseVersion'", self.engine)
        self.assertIn("Microsoft safeguard holds, account eligibility, channel availability and phased rollouts remain in effect.", self.engine)
        self.assertNotRegex(self.engine, r"(?im)DisableWUfBSafeguards.{0,80}(?:-Value\s+1|dword:00000001)")

    def test_managed_device_guard_still_prevents_policy_mutation(self):
        self.assertIn("Test-ManagedUpdateSource", self.engine)
        self.assertIn("No registry changes were made", self.engine)
        self.assertIn("DomainJoined", self.engine)
        self.assertIn("AzureAdJoined", self.engine)

    def test_readme_explains_single_channel_selection_and_windows_10_limits(self):
        self.assertIn("A device can select only one Insider preview channel at a time", self.readme)
        self.assertIn("Experimental", self.readme)
        self.assertIn("Beta", self.readme)
        self.assertIn("Release Preview", self.readme)
        self.assertIn("October 14, 2025", self.readme)
        self.assertIn("AllowTelemetry=3", self.readme)


if __name__ == "__main__":
    unittest.main(verbosity=2)
