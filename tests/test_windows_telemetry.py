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
        self.assertIn("dmwappushservice were not disabled", self.script)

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
