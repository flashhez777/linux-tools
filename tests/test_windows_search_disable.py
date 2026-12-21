from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Disable-Windows-Telemetry.ps1"
README = ROOT / "README.md"


class WindowsSearchDisableContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = SCRIPT.read_text(encoding="utf-8-sig")
        cls.readme = README.read_text(encoding="utf-8-sig")

    def test_windows_search_service_is_disabled_and_verified(self):
        self.assertIn("'WSearch'", self.script)
        self.assertIn("verifiedService.StartMode", self.script)
        self.assertIn("verifiedService.State", self.script)

    def test_search_index_databases_are_cleared_after_stopping_service(self):
        # The default root and index directory are composed separately so custom
        # DataDirectory values can be honoured without hard-coding one full path.
        self.assertIn("$searchDataRoot = Join-Path $env:ProgramData 'Microsoft\\Search\\Data'", self.script)
        self.assertIn("$searchIndexDirectory = Join-Path $searchDataRoot 'Applications\\Windows'", self.script)
        for database in ("Windows.edb", "Windows.db", "Windows-gather.db"):
            with self.subTest(database=database):
                self.assertIn(database, self.script)
        self.assertIn("Remove-Item -LiteralPath", self.script)
        self.assertIn("Search index data directory", self.script)
        self.assertIn("Name DataDirectory", self.script)
        self.assertIn("ExpandEnvironmentVariables", self.script)

    def test_search_folder_tasks_are_disabled_when_present(self):
        self.assertIn("Get-ScheduledTask", self.script)
        self.assertIn("TaskPath -match", self.script)
        self.assertIn(r"\\Windows\\(Windows )?Search\\", self.script)


    def test_search_ui_is_fully_disabled_by_supported_windows_11_policy(self):
        self.assertIn("Name = 'DisableSearch'", self.script)
        self.assertIn("[int]$os.BuildNumber -ge 22621", self.script)
        self.assertIn("Name = 'SearchboxTaskbarMode'", self.script)

    def test_search_binaries_and_system32_libraries_are_not_deleted(self):
        forbidden = (
            r"Remove-Item[^\n]*(?:SearchIndexer|SearchProtocolHost|SearchFilterHost|SearchHost|SearchApp)\.exe",
            r"Remove-Item[^\n]*msfte\.dll",
            r"takeown[^\n]*System32",
            r"icacls[^\n]*System32",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.script, re.I))

    def test_whatif_and_no_backup_contract_remain(self):
        self.assertIn("SupportsShouldProcess = $true", self.script)
        self.assertIn("$PSCmdlet.ShouldProcess", self.script)
        for forbidden in ("Checkpoint-Computer", "Start-Transcript", "Backup_", "state.json"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.script)

    def test_readme_documents_windows_search_disablement(self):
        self.assertIn("Windows Search indexing", self.readme)
        self.assertIn("Windows.edb", self.readme)
        self.assertIn("System32 search binaries are left intact", self.readme)


if __name__ == "__main__":
    unittest.main(verbosity=2)
