import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAT = ROOT / "Vain-12-Finalize.bat"
CONFIG_PS = ROOT / "Executables" / "Apply-VainConfiguration.ps1"
APPS_PS = ROOT / "Executables" / "Install-VainCommonApps.ps1"

class VainFinalizeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bat = BAT.read_text(encoding="utf-8")
        cls.config = CONFIG_PS.read_text(encoding="utf-8")
        cls.apps = APPS_PS.read_text(encoding="utf-8")

    def _json_block(self, variable):
        pattern = r"\$" + re.escape(variable) + r"\s*=\s*@'\r?\n(.*?)\r?\n'@"
        match = re.search(pattern, self.config, re.S)
        self.assertIsNotNone(match, f"Missing {variable} JSON block")
        return json.loads(match.group(1))

    def test_all_common_playbook_registry_values_are_embedded(self):
        actions = self._json_block("RegistryActionsJson")
        counts = {}
        for item in actions:
            counts[item["Group"]] = counts.get(item["Group"], 0) + 1
        self.assertEqual(counts, {"01-setup": 20, "06-performance": 109, "03-apps": 273})

    def test_all_playbook_assets_and_existing_notepad_method_are_staged(self):
        for file_name in (
            "vain.pow",
            "SetFileTypeAssociation.ps1",
            "user.png",
            "blank.ico",
            "RunAsTi.reg",
            "hosts",
            "wallpaper.jpg",
            "Apply-VainUserPicture.ps1",
            "Apply-VainConfiguration.ps1",
            "Install-VainCommonApps.ps1",
            "NotepadPlusPlus-Install-Configure-ReplaceNotepad.bat",
        ):
            self.assertIn(file_name, self.bat)

    def test_wallpaper_is_checked_against_pinned_git_blob(self):
        self.assertIn("633142fab00807251f36f4e695ca2b4339ef25cf", self.bat)
        self.assertIn("Executables/wallpaper.jpg", self.bat) if "Executables/wallpaper.jpg" in self.bat else self.assertIn("wallpaper.jpg", self.bat)

    def test_vain_viewer_is_hash_pinned_and_installed_in_vain_folder(self):
        self.assertIn("VainViewer.exe", self.bat)
        self.assertIn(r"C:\Program Files\vain\VainViewer.exe", self.bat)
        self.assertIn("276B51064757A26940AC6ECDE7ABAC4C6DA1AA948BBD480E881CC3551B1811A8", self.bat.upper())
        self.assertIn("Vain Viewer.lnk", self.bat)

    def test_vain_tools_uses_highest_privilege_logon_task_and_explorer_restart(self):
        self.assertIn("-RunLevel Highest", self.bat)
        self.assertIn("Register-ScheduledTask -TaskName 'Vain Tools'", self.bat)
        self.assertIn("Start-ScheduledTask -TaskName 'Vain Tools'", self.bat)
        self.assertIn("Stop-Process -Force", self.bat)
        self.assertIn("explorer.exe", self.bat)
        self.assertNotIn("CurrentVersion\\Run", self.bat)

    def test_all_finalization_stages_are_numbered_in_execution_order(self):
        stages = [int(value) for value in re.findall(r"echo \[(\d+)/17\]", self.bat)]
        self.assertEqual(stages, list(range(1, 18)))
        self.assertIn("[DONE] VAIN finalization commands completed.", self.bat)

    def test_runasti_and_notepad_plus_plus_methods_are_invoked(self):
        self.assertIn('reg.exe import "%RUNASTI_FILE%"', self.bat)
        self.assertIn('call "%NPP_INSTALLER%"', self.bat)

    def test_common_runtime_packages_and_7zip_are_present(self):
        for item in ("2005", "2008", "2010", "2012", "2013", "2015-2026", "DirectX", "ip7z/7zip"):
            self.assertIn(item, self.apps)

    def test_optional_browser_installs_are_not_silently_selected(self):
        self.assertIn("Optional browser installs", self.apps)
        self.assertNotIn("Installing Firefox", self.apps)
        self.assertNotIn("Installing Chrome", self.apps)

if __name__ == "__main__":
    unittest.main()
