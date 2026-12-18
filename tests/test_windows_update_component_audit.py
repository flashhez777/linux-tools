from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "Audit-Windows-Update-Components.ps1"
README = ROOT / "README-Windows-Update-Disable-Policies.md"


class WindowsUpdateComponentAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = AUDIT.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")

    def test_audit_covers_update_and_shared_servicing_services(self):
        for service in (
            "'wuauserv'",
            "'UsoSvc'",
            "'WaaSMedicSvc'",
            "'BITS'",
            "'CryptSvc'",
            "'DoSvc'",
            "'TrustedInstaller'",
        ):
            with self.subTest(service=service):
                self.assertIn(service, self.audit)

    def test_audit_discovers_service_dlls_binary_paths_and_triggers(self):
        for required in (
            "ServiceDll",
            "ImagePath",
            "Win32_Service",
            "qtriggerinfo",
            "ScTriggerInfo",
            "BinaryPath",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.audit)

    def test_audit_collects_tasks_processes_file_versions_and_signatures(self):
        for required in (
            "Get-ScheduledTask",
            "UpdateOrchestrator",
            "WindowsUpdate",
            "WaaSMedic",
            "Win32_Process",
            "Get-AuthenticodeSignature",
            "FileVersion",
            "ExecutablePath",
        ):
            with self.subTest(required=required):
                self.assertIn(required, self.audit)

    def test_audit_does_not_change_windows_configuration(self):
        forbidden = (
            r"(?im)^\s*(?:Set-Service|Stop-Service|Start-Service|Restart-Service)\b",
            r"(?im)^\s*(?:Disable-ScheduledTask|Enable-ScheduledTask|Unregister-ScheduledTask)\b",
            r"(?im)^\s*(?:Set-ItemProperty|New-ItemProperty|Remove-ItemProperty|Remove-Item)\b",
            r"(?im)^\s*&?\s*sc(?:\.exe)?\s+(?:config|delete)\b",
            r"(?im)^\s*(?:Set-Acl|takeown|icacls)\b",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.audit))

        self.assertIn("AuditOnly = $true", self.audit)
        self.assertIn("ChangesServices = $false", self.audit)
        self.assertIn("ChangesRegistry = $false", self.audit)
        self.assertIn("ChangesScheduledTasks = $false", self.audit)
        self.assertIn("ChangesSystemFiles = $false", self.audit)

    def test_documentation_explains_supported_policy_boundary_and_audit(self):
        self.assertIn("Audit-Windows-Update-Components.ps1", self.readme)
        self.assertRegex(self.readme, re.compile(r"WaaSMedicSvc", re.I))
        self.assertRegex(self.readme, re.compile(r"UsoSvc", re.I))
        self.assertRegex(self.readme, re.compile(r"AppLocker|DLL rules", re.I))


if __name__ == "__main__":
    unittest.main(verbosity=2)
