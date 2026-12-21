from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
BAT = ROOT / "Set-Windows-Display-DPI-70.bat"
README = ROOT / "README.md"


class DisplayDpi70Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bat = BAT.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_batch_targets_the_current_users_desktop_dpi_values(self):
        self.assertIn(r"HKCU\Control Panel\Desktop", self.bat)
        self.assertIn("/v LogPixels /t REG_DWORD /d 0x43", self.bat)
        self.assertIn("/v Win8DpiScaling /t REG_DWORD /d 0x1", self.bat)
        self.assertNotIn(r"HKLM\Control Panel\Desktop", self.bat)

    def test_batch_has_a_scoped_restore_snapshot(self):
        self.assertIn("original-state.ini", self.bat)
        self.assertIn("LOGPIXELS_PRESENT", self.bat)
        self.assertIn("WIN8_PRESENT", self.bat)
        self.assertIn(":RESTORE_STATE", self.bat)
        self.assertIn('if /i "%~1"=="restore" goto :RESTORE', self.bat)

    def test_batch_does_not_elevate_or_modify_machine_wide_settings(self):
        lowered = self.bat.lower()
        self.assertNotIn("runas", lowered)
        self.assertNotIn("net session", lowered)
        self.assertNotIn('reg add "hklm', lowered)
        self.assertNotIn("sc.exe", lowered)
        self.assertNotIn("taskkill", lowered)

    def test_batch_documents_the_unsupported_sub_100_percent_limit(self):
        self.assertIn("below the Windows-supported custom scaling range", self.bat)
        self.assertIn("normalize it to 100%%", self.bat)
        self.assertIn("Text size cannot be set below 100%%", self.bat)

    def test_readme_documents_scope_and_rollback(self):
        self.assertIn("FLASH custom display DPI override (70%)", self.readme)
        self.assertIn("Set-Windows-Display-DPI-70.bat", self.readme)
        self.assertIn("original-state.ini", self.readme)
        self.assertIn("100% to 500%", self.readme)


if __name__ == "__main__":
    unittest.main()
