from pathlib import Path
import hashlib
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "Disable.Automatic.Updates.reg"
ENGINE = ROOT / "WindowsUpdateDisablePolicyEngine.ps1"
LAUNCHER = ROOT / "Disable-Windows-Update-Policies.bat"
RESTORE = ROOT / "Restore-Windows-Update-Disable-Policies.bat"
README = ROOT / "README-Windows-Update-Disable-Policies.md"


def registry_value(text: str, key: str, name: str):
    current_key = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            current_key = line[1:-1].lower()
        elif current_key == key.lower():
            match = re.match(r'^"' + re.escape(name) + r'"=(.*)$', line, re.I)
            if match:
                return match.group(1).lower()
    return None


class WindowsUpdateDisableContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = REG.read_text(encoding="utf-8-sig")
        cls.engine = ENGINE.read_text(encoding="utf-8-sig")
        cls.launcher = LAUNCHER.read_text(encoding="utf-8-sig")
        cls.restore = RESTORE.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")

    def test_automatic_updates_are_disabled_by_policy(self):
        key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
        self.assertEqual(registry_value(self.reg, key, "NoAutoUpdate"), "dword:00000001")
        self.assertEqual(registry_value(self.reg, key, "AUOptions"), "dword:00000001")

    def test_windows_update_scan_and_user_access_are_blocked(self):
        key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
        expected = {
            "DisableWindowsUpdateAccess": "dword:00000001",
            "DoNotConnectToWindowsUpdateInternetLocations": "dword:00000001",
            "SetDisableUXWUAccess": "dword:00000001",
            "SetDisablePauseUXAccess": "dword:00000001",
            "ExcludeWUDriversInQualityUpdate": "dword:00000001",
            "SetAllowOptionalContent": "dword:00000000",
            "ManagePreviewBuildsPolicyValue": "dword:00000001",
        }
        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertEqual(registry_value(self.reg, key, name), value)

    def test_store_delivery_optimization_and_driver_policies_are_scoped(self):
        self.assertEqual(
            registry_value(
                self.reg,
                r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\WindowsStore",
                "AutoDownload",
            ),
            "dword:00000002",
        )
        self.assertEqual(
            registry_value(
                self.reg,
                r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
                "DODownloadMode",
            ),
            "dword:00000000",
        )
        driver_key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching"
        self.assertEqual(registry_value(self.reg, driver_key, "SearchOrderConfig"), "dword:00000000")
        self.assertEqual(registry_value(self.reg, driver_key, "DontSearchWindowsUpdate"), "dword:00000001")

    def test_related_update_and_preview_controls_are_explicitly_disabled(self):
        wu_key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
        au_key = wu_key + r"\AU"
        self.assertEqual(registry_value(self.reg, wu_key, "AllowTemporaryEnterpriseFeatureControl"), "dword:00000000")
        self.assertEqual(registry_value(self.reg, wu_key, "AllowAutoWindowsUpdateDownloadOverMeteredNetwork"), "dword:00000000")
        self.assertEqual(registry_value(self.reg, au_key, "AllowMUUpdateService"), "dword:00000000")
        self.assertIn("ManagePreviewBuildsPolicyValue' -Value 1", self.engine)

    def test_device_metadata_download_policy_is_disabled(self):
        key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\Device Metadata"
        self.assertEqual(registry_value(self.reg, key, "PreventDeviceMetadataFromNetwork"), "dword:00000001")
        self.assertIn("Device Metadata", self.engine)
        self.assertIn("PreventDeviceMetadataFromNetwork", self.engine)

    def test_microsoft_update_registration_is_backed_up_and_restored(self):
        self.assertIn("MicrosoftUpdateWasRegistered", self.engine)
        self.assertIn("Microsoft.Update.ServiceManager", self.engine)
        self.assertIn("RemoveService", self.engine)
        self.assertIn("AddService2", self.engine)
        self.assertIn("Microsoft Update registration state", self.engine)

    def test_restore_manifest_is_checked_before_registry_mutation(self):
        self.assertIn("duplicate registry key entries", self.engine)
        self.assertIn("missing required registry key", self.engine)
        self.assertIn("Validate every manifest entry and export before changing any registry key", self.engine)

    def test_old_enablement_values_are_removed_from_direct_import(self):
        key = r"HKEY_LOCAL_MACHINE\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
        self.assertEqual(registry_value(self.reg, key, "BranchReadinessLevel"), "-")
        self.assertEqual(registry_value(self.reg, key, "SetPolicyDrivenUpdateSourceForQualityUpdates"), "-")
        self.assertEqual(registry_value(self.reg, key, "SetPolicyDrivenUpdateSourceForFeatureUpdates"), "-")
        self.assertEqual(registry_value(self.reg, key, "SetPolicyDrivenUpdateSourceForDriverUpdates"), "-")
        self.assertEqual(registry_value(self.reg, key, "SetPolicyDrivenUpdateSourceForOtherUpdates"), "-")

    def test_engine_has_backup_restore_and_managed_device_guard(self):
        for required in (
            "Save-RegistrySnapshot",
            "Restore-RegistrySnapshot",
            "Test-ManagedUpdateConfiguration",
            "NoAutoUpdate",
            "SetDisableUXWUAccess",
            "DODownloadMode",
            "Start-Transcript",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.engine)
        self.assertIn("PartOfDomain", self.engine)
        self.assertIn("AzureAdJoined", self.engine)

    def test_engine_does_not_remove_protected_windows_binaries_or_service_security(self):
        forbidden = (
            r"takeown\s+.*WindowsUpdate",
            r"icacls\s+.*(?:UsoSvc|WaaSMedicSvc)",
            r"sc(?:\.exe)?\s+sdset\s+(?:UsoSvc|WaaSMedicSvc)",
            r"Unregister-ScheduledTask",
            r"Remove-Item\s+.*(?:wuaueng|wuapi|wups|usosvc|waasmedic).*\.(?:dll|exe)",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.engine, re.I))

    def test_engine_snapshots_and_attempts_to_disable_update_services(self):
        for service in ("wuauserv", "UsoSvc", "WaaSMedicSvc", "BITS", "DoSvc", "uhssvc", "sedsvc"):
            with self.subTest(service=service):
                self.assertIn(service, self.engine)
        for required in (
            "Get-UpdateServiceSnapshot",
            "Disable-UpdateServices",
            "Restore-UpdateServices",
            "Set-Service",
            "Stop-Service",
            "ServiceSnapshot",
            "WasRunning",
            "StartMode",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.engine)
        self.assertNotIn("Stop-Service -Name $serviceName -Force", self.engine)
        self.assertNotIn("return ,@($snapshot)", self.engine)
        self.assertIn("refusing to create an incomplete restore point", self.engine)

    def test_update_orchestrator_and_medic_tasks_are_snapshotted_disabled_and_restored(self):
        for task_path in (
            "\\Microsoft\\Windows\\UpdateOrchestrator\\",
            "\\Microsoft\\Windows\\WindowsUpdate\\",
            "\\Microsoft\\Windows\\WaaSMedic\\",
            "\\Microsoft\\Windows\\UpdateAssistant\\",
        ):
            with self.subTest(task_path=task_path):
                self.assertIn(task_path, self.engine)
        for required in (
            "Get-UpdateTaskSnapshot",
            "Disable-UpdateTasks",
            "Restore-UpdateTasks",
            "TaskSnapshot",
            "WasEnabled",
            "Disable-ScheduledTask",
            "Enable-ScheduledTask",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.engine)

    def test_service_and_task_restore_metadata_is_validated_and_backward_compatible(self):
        self.assertIn("ServiceSnapshot", self.engine)
        self.assertIn("TaskSnapshot", self.engine)
        self.assertIn("Older backups without service/task metadata", self.engine)
        self.assertIn("Restore-UpdateServices", self.engine)
        self.assertIn("Restore-UpdateTasks", self.engine)
        self.assertIn("$null -eq $Entries -or $Entries.Count -eq 0", self.engine)
        self.assertIn("Scheduled-task restore verification failed", self.engine)

    def test_restore_reports_partial_protected_service_or_task_recovery(self):
        self.assertIn("$script:RestoreWarnings", self.engine)
        self.assertIn("Restore was partial", self.engine)
        self.assertIn("throw 'Restore was partial.", self.engine)
        self.assertIn("Scheduled-task restore operation failed", self.engine)
        self.assertIn("Restore-UpdateServices -Entries", self.engine)
        self.assertIn("Restore-UpdateTasks -Entries", self.engine)
        self.assertIn("$script:DisableWarnings", self.engine)
        self.assertIn("$exitCode = 4", self.engine)

    def test_active_update_workers_are_reported_but_not_terminated(self):
        self.assertIn("Write-ActiveUpdateWorkerStatus", self.engine)
        self.assertIn("It was not forcibly terminated", self.engine)
        self.assertNotRegex(self.engine, r"(?im)^\s*Stop-Process\b")

    def test_engine_adds_service_scoped_outbound_update_blocks(self):
        for service in ("wuauserv", "UsoSvc", "WaaSMedicSvc", "BITS", "DoSvc", "uhssvc", "sedsvc"):
            with self.subTest(service=service):
                self.assertIn(service, self.engine)
        self.assertIn("New-NetFirewallRule", self.engine)
        self.assertIn("Direction Outbound", self.engine)
        self.assertIn("Action Block", self.engine)
        self.assertIn("Get-NetFirewallServiceFilter", self.engine)
        self.assertIn("Get-NetFirewallApplicationFilter", self.engine)
        self.assertIn("Resolve-ServiceExecutablePath", self.engine)
        self.assertIn("PolicyStore ActiveStore", self.engine)

    def test_firewall_rules_are_owned_and_removed_by_restore(self):
        self.assertIn("ManagedFirewallRuleNames", self.engine)
        self.assertIn("ManagedFirewallRuleStates", self.engine)
        self.assertIn("WasPresent", self.engine)
        self.assertIn("WasEnabled", self.engine)
        self.assertIn("pre-existing FLASH firewall rule state", self.engine)
        self.assertIn("Remove-NetFirewallRule", self.engine)
        self.assertIn("PersistentStore", self.engine)
        self.assertIn("FLASH-WU-Block-", self.engine)

    def test_firewall_rules_are_service_scoped_not_binary_deny_rules(self):
        self.assertIn("-Service $entry.Service", self.engine)
        self.assertNotIn("AppLocker", self.engine)
        self.assertNotIn("Unregister-ScheduledTask", self.engine)
        self.assertNotIn("Remove-WindowsCapability", self.engine)
        self.assertNotRegex(self.engine, r"(?im)^\s*sc(?:\.exe)?\s+delete\s+")
        self.assertRegex(self.readme, re.compile(r"firewall.*service", re.I | re.S))
        self.assertRegex(self.readme, re.compile(r"does not.*block.*DLL|does not.*block.*executable", re.I | re.S))
        self.assertIn("Disable-UpdateServices", self.engine)
        self.assertIn("Disable-UpdateTasks", self.engine)
        self.assertIn("WaaSMedicSvc", self.engine)

    def test_launchers_call_the_power_shell_engine(self):
        self.assertIn("WindowsUpdateDisablePolicyEngine.ps1", self.launcher)
        self.assertIn("-Mode Disable", self.launcher)
        self.assertNotRegex(self.launcher, r"(?im)^\s*necho\b")
        self.assertIn("WindowsUpdateDisablePolicyEngine.ps1", self.restore)
        self.assertIn("-Mode Restore", self.restore)

    def test_both_launchers_recover_a_missing_or_modified_helper(self):
        pinned_commit = "09ad59858b629f5960c91bc3d9ebb937bf97b84d"
        pinned_sha256 = "bcb4796aefac6bd3f57e5f985d2c30a133dbd00f97798565c86d5386890afd66"
        self.assertEqual(hashlib.sha256(ENGINE.read_bytes()).hexdigest(), pinned_sha256)
        expected_url = (
            "https://raw.githubusercontent.com/flashhez777/windows-tools/"
            + pinned_commit
            + "/WindowsUpdateDisablePolicyEngine.ps1"
        )
        for name, content in (
            ("disable", self.launcher),
            ("restore", self.restore),
        ):
            with self.subTest(launcher=name):
                self.assertIn(expected_url, content)
                self.assertIn(pinned_sha256, content)
                self.assertIn("Get-FileHash", content)
                self.assertIn("Invoke-WebRequest", content)
                self.assertIn("[Net.SecurityProtocolType]::Tls12", content)
                self.assertIn("Move-Item -LiteralPath $temp -Destination $target", content)
                self.assertIn("WindowsUpdateDisablePolicyEngine.ps1", content)
                self.assertIn("goto :VERIFY_LOCAL", content)
                self.assertIn(":VERIFY_CACHE", content)
                self.assertIn(":DOWNLOAD_ENGINE", content)
                self.assertIn(":RUN_ENGINE", content)
                self.assertNotIn("[ERROR] Missing helper:", content)

    def test_docs_describe_policy_scope_and_delivery_optimization_accurately(self):
        self.assertRegex(self.readme, re.compile(r"security[- ]update|security and feature updates", re.I))
        self.assertRegex(self.readme, re.compile(r"peer[- ]to[- ]peer", re.I))
        self.assertRegex(self.readme, re.compile(r"learn\.microsoft\.com", re.I))


if __name__ == "__main__":
    unittest.main(verbosity=2)
