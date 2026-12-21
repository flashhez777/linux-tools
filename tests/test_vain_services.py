import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE_PS = ROOT / "Executables" / "Disable-VainServices.ps1"
CONNECTIVITY_PS = ROOT / "Executables" / "Disable-VainConnectivity.ps1"


class VainServiceOptimizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SERVICE_PS.read_text(encoding="utf-8")
        cls.connectivity = CONNECTIVITY_PS.read_text(encoding="utf-8")

    def _policy_names(self, variable):
        match = re.search(
            r"\$script:" + re.escape(variable) + r"\s*=\s*@\((.*?)\n\)",
            self.script,
            re.S,
        )
        self.assertIsNotNone(match, f"Missing explicit service policy: {variable}")
        return {name.casefold() for name in re.findall(r"'([^']+)'", match.group(1))}

    def test_only_named_optional_services_are_disabled(self):
        names = self._policy_names("DisabledServices")
        expected = {
            "sysmain",
            "mapsbroker",
            "fhsvc",
            "semgrsvc",
            "wisvc",
            "diagnosticshub.standardcollector.service",
            "dusmsvc",
            "wecsvc",
        }
        self.assertTrue(expected.issubset(names))
        self.assertNotIn("diagtrack", names)  # Owned by the connectivity snapshot helper.

    def test_conditional_diagnostics_and_shell_services_are_manual(self):
        names = self._policy_names("ManualServices")
        expected = {
            "shellhwdetection",
            "cloudbackuprestoresvc",
            "wdisystemhost",
            "wdiservicehost",
            "troubleshootingsvc",
            "diagsvc",
            "pla",
            "wersvc",
            "svsvc",
            "wercplsupport",
            "dps",
            "pcasvc",
        }
        self.assertTrue(expected.issubset(names))

    def test_one_sync_per_user_instances_are_matched_explicitly(self):
        self.assertIn("OneSyncSvc", self.script)
        self.assertRegex(self.script, r"OneSyncSvc\(\?:_\[A-Za-z0-9\]\+\)\?")
        self.assertNotIn("Get-Service -Name '*'", self.script)

    def test_security_network_audio_power_and_driver_services_are_excluded(self):
        names = self._policy_names("NeverChangeServices")
        protected = {
            "bdesvc", "cldflt", "ucpd", "cloudidsvc", "wpcmonsvc", "themes",
            "dssvc", "intelpmt", "kdnic", "ndu", "wlanSvc".casefold(),
            "dhcp", "dnscache", "nlasvc", "mpssvc", "windefend", "wuauserv",
            "bits", "cryptsvc", "rpcss", "dcomlaunch", "plugplay", "eventlog",
            "winmgmt", "audiosrv", "audioendpointbuilder", "diagtrack",
            "acpipagr", "acpipmi", "prm", "acpitime", "bam", "dam",
            "vmbus", "hvhost",
        }
        self.assertTrue(protected.issubset(names))
        disabled = self._policy_names("DisabledServices")
        manual = self._policy_names("ManualServices")
        self.assertFalse((disabled | manual) & protected)

    def test_service_state_is_saved_atomically_before_any_startup_change(self):
        self.assertIn("MachineGuid", self.script)
        self.assertIn("Version = 1", self.script)
        self.assertIn("Write-StateAtomically", self.script)
        apply = self.script.split("function Invoke-Apply", 1)[1]
        self.assertLess(
            apply.index("Write-StateAtomically"),
            apply.index("Set-Service -Name $service.Name -StartupType"),
        )

    def test_snapshot_preserves_start_mode_delayed_start_and_running_state(self):
        for token in (
            "Start = [int]$key.GetValue('Start',3)",
            "DelayedAutoStartExists",
            "DelayedAutoStart",
            "WasRunning",
            "Set-ServiceSnapshot",
        ):
            self.assertIn(token, self.script)

    def test_restore_checks_machine_identity_and_keeps_snapshot_on_partial_failure(self):
        self.assertIn("Saved service state belongs to another Windows installation", self.script)
        self.assertIn("if ($restoreFailures.Count -eq 0)", self.script)
        self.assertIn("original service snapshot was retained", self.script)

    def test_services_with_running_dependents_are_not_stopped_or_disabled(self):
        self.assertIn("DependentServices", self.script)
        self.assertIn("running dependent service", self.script.lower())
        self.assertIn("Skipping", self.script)

    def test_helper_does_not_change_optional_features_bcd_or_security_policy(self):
        for token in (
            "Disable-WindowsOptionalFeature",
            "bcdedit.exe",
            "Set-NetFirewallProfile",
            "Set-MpPreference",
            "WinDefend",
        ):
            self.assertNotIn(token, self.script)

    def test_connectivity_owned_service_targets_are_not_duplicated(self):
        for service in ("DiagTrack", "Spooler", "Fax", "PrintNotify", "WlanSvc", "WwanSvc"):
            self.assertIn(service, self.connectivity)
            self.assertNotIn("'" + service + "'", self.script)

    def test_apply_and_restore_are_separate_and_exit_codes_are_explicit(self):
        self.assertIn("[switch]$Restore", self.script)
        self.assertIn("if ($Restore)", self.script)
        self.assertIn("exit 0", self.script)
        self.assertIn("exit 1", self.script)
        self.assertIn("exit 2", self.script)


if __name__ == "__main__":
    unittest.main()
