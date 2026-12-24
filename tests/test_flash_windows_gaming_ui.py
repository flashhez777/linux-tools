#!/usr/bin/env python3
"""Regression tests for the Windows 11-inspired FLASH gaming desktop UI and engine matrix."""
from pathlib import Path
import importlib.util
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "flash-windows-gaming-kali.py"
UI_PATH = ROOT / "flash-windows-gaming-kali-ui.py"
INSTALLER_PATH = ROOT / "install-flash-windows-gaming-kali.sh"

SPEC = importlib.util.spec_from_file_location("flash_windows_gaming_kali", APP_PATH)
app = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(app)


class EngineCompatibilityTests(unittest.TestCase):
    def test_engine_catalog_covers_major_engine_families(self):
        catalog = app.engine_compatibility_catalog()
        keys = {item["key"] for item in catalog}
        self.assertGreaterEqual(len(catalog), 12)
        for key in ("unreal", "unity", "godot", "cryengine", "source", "source2",
                    "idtech", "gamemaker", "rpgmaker", "renpy", "frostbite", "custom"):
            self.assertIn(key, keys)

    def test_each_engine_profile_explains_translation_and_limitations(self):
        for profile in app.engine_compatibility_catalog():
            with self.subTest(engine=profile["key"]):
                self.assertTrue(profile["graphics_apis"])
                self.assertTrue(profile["translation_path"])
                self.assertTrue(profile["caveats"])
                self.assertIn(profile["support_level"], {"varies", "limited", "native-linux"})

    def test_engine_lookup_rejects_unknown_engine(self):
        with self.assertRaises(ValueError):
            app.get_engine_profile("not-a-real-engine")


class DesktopUiContractTests(unittest.TestCase):
    def test_ui_is_a_separate_lazy_tkinter_application(self):
        source = UI_PATH.read_text(encoding="utf-8")
        self.assertIn("# FLASH_WINDOWS_GAMING_KALI_UI_V1", source)
        self.assertIn("import tkinter", source)
        self.assertIn("def main(", source)
        self.assertIn("mainloop()", source)
        self.assertIn("Windows 11", source)
        self.assertIn("engine_compatibility_catalog", source)

    def test_installer_installs_ui_and_creates_managed_desktop_entry(self):
        source = INSTALLER_PATH.read_text(encoding="utf-8")
        self.assertIn("flash-windows-gaming-kali-ui.py", source)
        self.assertIn("FLASH Windows Gaming", source)
        self.assertIn("X-FLASH-WindowsGaming-Managed=true", source)
        self.assertIn("python3-tk", source)
        self.assertIn("ui-startup.log", source)

    def test_ui_does_not_claim_windows_kernel_or_universal_game_support(self):
        source = UI_PATH.read_text(encoding="utf-8").lower()
        self.assertIn("not a windows nt kernel emulator", source)
        self.assertIn("compatibility varies", source)
        self.assertIn("kernel-mode anti-cheat", source)


    def test_directx_agility_metadata_tracks_latest_retail_and_preview(self):
        status = app.directx_agility_status()
        self.assertEqual(status["latest_retail"], "1.621.0")
        self.assertEqual(status["d3d12sdk_version"], 621)
        self.assertEqual(status["latest_preview"], "1.722.1-preview")
        self.assertIn("not installed globally into Wine", status["linux_status"])

    def test_agility_inspection_detects_app_local_d3d12core_without_claiming_support(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            game = root / "game.exe"
            game.write_bytes(b"MZ")
            (root / "D3D12").mkdir()
            (root / "D3D12" / "D3D12Core.dll").write_bytes(b"MZ")
            status = app.directx_agility_status(str(game))
        self.assertTrue(status["game"]["app_local_redist_detected"])
        self.assertIn("does not prove", status["game"]["note"])

    def test_engine_catalog_has_major_engine_families(self):
        catalog = app.engine_compatibility_catalog()
        keys = {item["key"] for item in catalog}
        self.assertGreaterEqual(len(keys), 12)
        for key in ("unreal","unity","godot","cryengine","source","source2","idtech",
                    "gamemaker","rpgmaker","renpy","frostbite","custom"):
            self.assertIn(key, keys)

    def test_engine_lookup_rejects_unknown_name(self):
        with self.assertRaises(ValueError):
            app.get_engine_profile("unknown-engine")


    def test_ui_exposes_anti_cheat_preflight_page(self):
        source = UI_PATH.read_text(encoding="utf-8")
        self.assertIn('("Anti-cheat","◇   Anti-cheat")', source)
        self.assertIn("def page_anticheat", source)
        self.assertIn("anti_cheat_preflight", source)
        self.assertIn("never disables, spoofs, hides from, or modifies anti-cheat", source)




    def test_home_page_defers_full_system_scan_until_after_window_render(self):
        source = UI_PATH.read_text(encoding="utf-8")
        home_body = source.split("def page_home", 1)[1].split("def refresh_home_status", 1)[0]
        self.assertNotIn("self.core.build_status()", home_body)
        self.assertIn("def refresh_home_status", source)
        self.assertIn("self.root.after", source)

    def test_ui_exposes_compatibility_and_performance_pages(self):
        source = UI_PATH.read_text(encoding="utf-8")
        self.assertIn('("Compatibility"', source)
        self.assertIn('("Performance"', source)
        self.assertIn("def page_compatibility", source)
        self.assertIn("def page_performance", source)
        self.assertIn("performance_report", source)

    def test_ui_has_portable_tk_default_font_and_startup_diagnostics(self):
        source = UI_PATH.read_text(encoding="utf-8")
        self.assertIn("TkDefaultFont", source)
        self.assertIn("ui-startup.log", source)
        self.assertIn("traceback.format_exc", source)




    def test_ui_defaults_to_proton_when_installed_and_wine_otherwise(self):
        source = UI_PATH.read_text(encoding="utf-8")
        self.assertIn('value="Steam Proton" if self.core.discover_proton_runtimes() else "Wine"', source)


if __name__ == "__main__":
    unittest.main()
