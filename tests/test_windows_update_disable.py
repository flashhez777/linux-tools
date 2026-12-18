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

    def test_engine_does_not_disable_servicing_services_or_tasks(self):
        forbidden = (
            r"Set-Service\s+-Name\s+['\"](?:wuauserv|UsoSvc|WaaSMedicSvc|BITS)['\"]\s+-StartupType\s+Disabled",
            r"Stop-Service\s+-Name\s+['\"](?:wuauserv|UsoSvc|WaaSMedicSvc|BITS)['\"]",
            r"Disable-ScheduledTask",
            r"takeown\s+.*WindowsUpdate",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.engine, re.I))

    def test_engine_adds_service_scoped_outbound_update_blocks(self):
        for service in ("wuauserv", "UsoSvc", "WaaSMedicSvc", "BITS", "DoSvc"):
            with self.subTest(service=service):
                self.assertIn(service, self.engine)
        self.assertIn("New-NetFirewallRule", self.engine)
        self.assertIn("Direction Outbound", self.engine)
        self.assertIn("Action Block", self.engine)
        self.assertIn("Get-NetFirewallServiceFilter", self.engine)
        self.assertIn("PolicyStore ActiveStore", self.engine)

    def test_firewall_rules_are_owned_and_removed_by_restore(self):
        self.assertIn("ManagedFirewallRuleNames", self.engine)
        self.assertIn("Remove-NetFirewallRule", self.engine)
        self.assertIn("PersistentStore", self.engine)
        self.assertIn("FLASH-WU-Block-", self.engine)

    def test_firewall_rules_are_service_scoped_not_binary_deny_rules(self):
        self.assertIn("-Service $entry.Service", self.engine)
        self.assertNotIn("AppLocker", self.engine)
        self.assertNotIn("Set-Service", self.engine)
        self.assertNotIn("Disable-ScheduledTask", self.engine)
        self.assertRegex(self.readme, re.compile(r"firewall.*service", re.I | re.S))
        self.assertRegex(self.readme, re.compile(r"does not.*block.*DLL|does not.*block.*executable", re.I | re.S))

    def test_launchers_call_the_power_shell_engine(self):
        self.assertIn("WindowsUpdateDisablePolicyEngine.ps1", self.launcher)
        self.assertIn("-Mode Disable", self.launcher)
        self.assertNotRegex(self.launcher, r"(?im)^\s*necho\b")
        self.assertIn("WindowsUpdateDisablePolicyEngine.ps1", self.restore)
        self.assertIn("-Mode Restore", self.restore)

    def test_both_launchers_recover_a_missing_or_modified_helper(self):
        pinned_commit = "41f0e9da1bdcda414124b29b996363f2b090239e"
        pinned_sha256 = "afc92649207c45f9e93285240bd316c68512140561def844d6d2497b1c572268"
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
