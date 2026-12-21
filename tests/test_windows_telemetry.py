from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Disable-Windows-Telemetry.ps1"
README = ROOT / "README.md"


class WindowsTelemetryContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")

    def test_script_is_windows_10_11_only_and_requests_elevation(self):
        self.assertIn("#requires -Version 5.1", self.script)
        self.assertIn("Test-IsAdministrator", self.script)
        self.assertIn("Start-Process -FilePath $powerShellExe -Verb RunAs", self.script)
        self.assertRegex(self.script, re.compile(r"Windows 10\|Windows 11", re.I))

    def test_diagnostic_level_is_edition_aware(self):
        self.assertIn("AllowTelemetry'; Value = $telemetryLevel", self.script)
        self.assertIn("$telemetryLevel = if ($securityLevelSupported) { 0 } else { 1 }", self.script)
        self.assertIn("Required only (AllowTelemetry=1", self.script)
        self.assertIn("diagnostic-data-off level", self.script)

    def test_windows_telemetry_and_privacy_controls_are_present(self):
        for required in (
            "DoNotShowFeedbackNotifications",
            "LimitDiagnosticLogCollection",
            "LimitDumpCollection",
            "CEIPEnable",
            "AITEnable",
            "DisableInventory",
            "DisableTailoredExperiencesWithDiagnosticData",
            "DisabledByGroupPolicy",
            "EnableActivityFeed",
            "UploadUserActivities",
            "AllowInputPersonalization",
            "RestrictImplicitTextCollection",
            "RestrictImplicitInkCollection",
            "LetAppsGetDiagnosticInfo",
            "NumberOfSIUFInPeriod",
            "Start_TrackProgs",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)

    def test_error_reporting_service_and_telemetry_tasks_are_disabled(self):
        for required in (
            "'DiagTrack'",
            "'WerSvc'",
            "Microsoft Compatibility Appraiser",
            "ProgramDataUpdater",
            "AitAgent",
            "Consolidator",
            "KernelCeipTask",
            "UsbCeip",
            "DmClient",
            "DmClientOnScenarioDownload",
            "QueueReporting",
            "Disable-ScheduledTask",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)

    def test_update_security_store_and_mdm_components_are_not_disabled(self):
        for protected in (
            "wuauserv",
            "UsoSvc",
            "WaaSMedicSvc",
            "BITS",
            "DoSvc",
            "WinDefend",
            "MpsSvc",
        ):
            with self.subTest(protected=protected):
                self.assertNotIn(protected, self.script)
        self.assertIn("dmwappushservice", self.script)
        self.assertIn("managed MDM device", self.script)

    def test_script_does_not_create_backup_or_restore_artifacts(self):
        for forbidden in (
            "Checkpoint-Computer",
            "Export-Clixml",
            "Export-Csv",
            "RestoreFrom",
            "Restore-State",
            "state.json",
            "Backup_",
            "WinTelemetryPrivacy",
            "Start-Transcript",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.script)

    def test_changes_are_verified_and_whatif_is_supported(self):
        self.assertIn("SupportsShouldProcess = $true", self.script)
        self.assertIn("$PSCmdlet.ShouldProcess", self.script)
        self.assertIn("Verification failed", self.script)
        self.assertIn("verifiedService.StartMode", self.script)
        self.assertIn("verifiedTask.State", self.script)

    def test_documentation_describes_limitations_and_no_backup_behavior(self):
        self.assertIn("Windows telemetry and privacy controls", self.readme)
        self.assertIn("AllowTelemetry=1", self.readme)
        self.assertIn("No backup", self.readme)
        self.assertIn("privacy.sexy", self.readme)
        self.assertIn("learn.microsoft.com", self.readme)

    def test_maximum_windows_tracking_and_fingerprint_surface_reduction(self):
        for required in (
            "DisableWindowsSpotlightFeatures",
            "DisableWindowsConsumerFeatures",
            "DisableCloudOptimizedContent",
            "DisableSettingSync",
            "DisableSettingSyncUserOverride",
            "EnableCdp",
            "AllowClipboardHistory",
            "AllowCrossDeviceClipboard",
            "DisableLocation",
            "DisableWindowsLocationProvider",
            "LetAppsAccessLocation",
            "DisableWebSearch",
            "ConnectedSearchUseWeb",
            "CloudServiceSyncEnabled",
            "AllowDeviceNameInTelemetry",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)

    def test_device_census_tasks_and_optional_tracking_services_are_disabled(self):
        for required in (
            "Device Information",
            "DeviceCensus",
            "'CDPSvc'",
            "'lfsvc'",
            "Test-IsManagedDevice",
            "AzureAdJoined",
            "EnterpriseMgmt",
            "EnrollmentState",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)
        self.assertIn("if (-not $managedDevice) { $serviceNames += 'dmwappushservice' }", self.script)

    def test_edge_privacy_policies_block_tracking_and_personalization(self):
        for required in (
            "HKLM:\\SOFTWARE\\Policies\\Microsoft\\Edge",
            "TrackingPrevention'; Value = 3",
            "PersonalizationReportingEnabled'; Value = 0",
            "SearchSuggestEnabled'; Value = 0",
            "UserFeedbackAllowed'; Value = 0",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)

    def test_docs_distinguish_os_telemetry_from_web_fingerprinting(self):
        self.assertIn("browser fingerprinting", self.readme.lower())
        self.assertIn("cannot completely eliminate", self.readme.lower())
        self.assertIn("Tor Browser", self.readme)


    def test_hosts_file_blocklist_is_managed_exact_and_preserves_critical_endpoints(self):
        self.assertIn("Set-HostsTelemetryBlocklist", self.script)
        self.assertIn("FLASH WINDOWS TELEMETRY BLOCKLIST", self.script)
        self.assertIn("WriteAllText", self.script)
        self.assertIn("ReadAllText", self.script)
        block = re.search(r"\$telemetryHosts\s*=\s*@\((.*?)\n\s*\)", self.script, re.S)
        self.assertIsNotNone(block, "The script must declare an explicit telemetry hostname list.")
        hosts = block.group(1)
        for endpoint in (
            "v10.events.data.microsoft.com",
            "v10c.events.data.microsoft.com",
            "v10.vortex-win.data.microsoft.com",
            "watson.telemetry.microsoft.com",
            "oca.telemetry.microsoft.com",
            "self.events.data.microsoft.com",
            "functional.events.data.microsoft.com",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertIn(endpoint, hosts)
        for protected in (
            "settings-win.data.microsoft.com",
            "login.live.com",
            "windowsupdate.com",
            "licensing.mp.microsoft.com",
            "blob.core.windows.net",
        ):
            with self.subTest(protected=protected):
                self.assertNotIn(protected, hosts)
        self.assertIn("0.0.0.0", self.script)
        self.assertIn("Clear-DnsClientCache", self.script)
        self.assertIn("$updatedContent += $remainingContent", self.script)
        self.assertNotIn("$updatedContent += $newLine + $remainingContent", self.script)
        self.assertIn("[regex]::Replace($remainingContent, $managedBlockPattern, '')", self.script)
        self.assertNotIn("[regex]::Replace($remainingContent, $managedBlockPattern, '', 1)", self.script)


    def test_egress_firewall_rules_are_scoped_to_telemetry_only(self):
        for required in (
            "New-NetFirewallRule",
            "Direction   = 'Outbound'",
            "Action      = 'Block'",
            "$ruleParameters['Service'] = $ServiceName",
            "'DiagTrack'",
            "'WerSvc'",
            "CompatTelRunner.exe",
            "DeviceCensus.exe",
            "wsqmcons.exe",
            "Get-NetFirewallApplicationFilter",
            "Get-NetFirewallServiceFilter",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.script)
        self.assertNotIn("Set-NetFirewallProfile", self.script)
        self.assertNotIn("DefaultOutboundAction", self.script)
        self.assertNotIn("-Service 'Any'", self.script)

    def test_network_hardening_is_previewable_and_does_not_create_backup_state(self):
        self.assertIn("$PSCmdlet.ShouldProcess($hostsFilePath", self.script)
        self.assertIn("$PSCmdlet.ShouldProcess($firewallTarget", self.script)
        self.assertIn("No backup, restore point, transcript, log file, or automatic rollback file", self.script)


if __name__ == "__main__":
    unittest.main(verbosity=2)
