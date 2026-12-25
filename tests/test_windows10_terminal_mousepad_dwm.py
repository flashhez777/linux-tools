#!/usr/bin/env python3
"""Windows 10 terminal, Mousepad and Xfwm4 tuning contracts."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROFILE = (ROOT / "flash-oled-dark-mode-kali.sh").read_text(encoding="utf-8")
DWM_APP = (ROOT / "apps/flash_dwm.py").read_text(encoding="utf-8")


class Windows10TerminalMousepadDwmTests(unittest.TestCase):
    def function_body(self, name):
        start = PROFILE.index(f"{name}() {{")
        end = PROFILE.index("\n}\n", start)
        return PROFILE[start:end]

    def test_start_button_uses_the_original_transparent_white_windows_logo(self):
        start = PROFILE.index("    start)")
        end = PROFILE.index("    ;;\n", start)
        artwork = PROFILE[start:end]
        self.assertIn('fill="#FFFFFF"', artwork)
        self.assertNotIn('fill="#0078D7"', artwork)
        self.assertRegex(artwork, r"M4 13[L ]+28 9")
        self.assertRegex(artwork, r"M34 8[L ]+60 4")
        self.assertIn("M4 35", artwork)
        self.assertIn("M34 35", artwork)

    def test_start_button_aliases_are_kept_on_the_windows_logo_asset(self):
        icon_writer = self.function_body("write_windows10_icon_theme")
        for alias in (
            "start-here|start|apps",
            "xfce4-whiskermenu|start|apps",
            "org.xfce.panel.whiskermenu|start|apps",
            "applicationsmenu|start|apps",
        ):
            self.assertIn(alias, icon_writer)

    def test_terminal_uses_windows_10_console_presentation_and_behavior(self):
        terminal = self.function_body("write_xfce_terminal")
        for value in (
            "ColorForeground '#1F1F1F'",
            "ColorBackground '#FFFFFF'",
            "ColorCursor '#0078D7'",
            "ColorSelection '#CDE8FF'",
            "MiscAlwaysShowTabs 'TRUE'",
            "MiscMenubarDefault 'FALSE'",
            "MiscToolbarDefault 'FALSE'",
            "MiscBordersDefault 'FALSE'",
            "MiscTabPosition 'GTK_POS_TOP'",
            "MiscCursorBlinks 'FALSE'",
            "MiscMouseAutohide 'TRUE'",
            "MiscConfirmClose 'TRUE'",
            "MiscDefaultGeometry '100x30'",
            "MiscCursorShape 'TERMINAL_CURSOR_SHAPE_IBEAM'",
            "ScrollingLines '10000'",
            "TitleMode 'TERMINAL_TITLE_REPLACE'",
            "TitleInitial 'Command Prompt'",
        ):
            self.assertIn(value, terminal)
        self.assertNotIn("TabPosition 'GTK_POS_TOP'", terminal)

    def test_xfce_terminal_uses_documented_xfconf_property_names(self):
        targets = self.function_body("xfconf_targets")
        for key in (
            "misc-always-show-tabs",
            "misc-menubar-default",
            "misc-toolbar-default",
            "misc-borders-default",
            "misc-tab-position",
            "misc-cursor-shape",
            "scrolling-lines",
            "title-mode",
            "title-initial",
        ):
            self.assertIn(f"xfce4-terminal|/{key}", targets)
        for invalid in ("misc-show-menubar", "misc-show-toolbar", "misc-show-borders", "/tab-position"):
            self.assertNotIn(f"xfce4-terminal|/{invalid}", targets)

    def test_xfce_terminal_enum_settings_use_native_xfconf_integer_values(self):
        appearance = self.function_body("apply_xfce_appearance")
        self.assertIn("/misc-tab-position 2 int", appearance)
        self.assertIn("/misc-cursor-shape 1 int", appearance)
        self.assertIn("/title-mode 0 int", appearance)

    def test_mousepad_uses_windows_editor_font_tabs_status_and_editing_preferences(self):
        mousepad = self.function_body("write_mousepad_colorscheme")
        for value in (
            "color-scheme",
            "font-name",
            "use-default-monospace-font",
            "show-line-numbers",
            "highlight-current-line",
            "match-braces",
            "auto-indent",
            "insert-spaces",
            "tab-width",
            "word-wrap",
            "always-show-tabs",
            "statusbar-visible",
            "toolbar-visible",
            "right-margin-position",
        ):
            self.assertIn(value, mousepad)

    def test_mousepad_new_preferences_are_backed_up_before_apply_and_restored(self):
        targets = self.function_body("gsettings_appearance_targets")
        for key in ("font-name", "use-default-monospace-font", "auto-indent",
                    "insert-spaces", "tab-width", "word-wrap", "match-braces"):
            self.assertIn(f"org.xfce.mousepad.preferences.view|{key}", targets)
        self.assertIn("save_gsettings_appearance_backup", PROFILE)
        self.assertIn("restore_gsettings_appearance_backup", PROFILE)

    def test_xfwm_compositor_profile_backups_every_new_dwm_setting(self):
        targets = self.function_body("xfconf_targets")
        for path in (
            "/general/vblank_mode",
            "/general/unredirect_overlays",
            "/general/mousewheel_rollup",
            "/general/click_to_focus",
            "/general/focus_new",
            "/general/focus_hint",
            "/general/prevent_focus_stealing",
            "/general/focus_delay",
            "/general/cycle_draw_frame",
            "/general/cycle_hidden",
            "/general/cycle_minimized",
            "/general/cycle_workspaces",
            "/general/snap_resist",
            "/general/placement_mode",
            "/general/placement_ratio",
        ):
            self.assertIn(f"xfwm4|{path}", targets)

    def test_xfwm_profile_applies_safe_windows10_behavior_and_vblank_defaults(self):
        appearance = self.function_body("apply_xfce_appearance")
        for value in (
            "/general/vblank_mode auto",
            "/general/unredirect_overlays true",
            "/general/mousewheel_rollup false",
            "/general/click_to_focus true",
            "/general/focus_new true",
            "/general/focus_hint true",
            "/general/prevent_focus_stealing true",
            "/general/focus_delay 250",
            "/general/cycle_draw_frame true",
            "/general/cycle_hidden false",
            "/general/cycle_minimized true",
            "/general/snap_resist true",
            "/general/placement_mode center",
            "/general/placement_ratio 50",
        ):
            self.assertIn(value, appearance)

    def test_dwm_control_panel_exposes_compositor_timing_opacity_and_window_behavior(self):
        for value in (
            "vblank_mode",
            "unredirect_overlays",
            "inactive_opacity",
            "frame_opacity",
            "shadow_opacity",
            "click_to_focus",
            "cycle_minimized",
            "placement_mode",
            "placement_ratio",
            "focus_delay",
            "mousewheel_rollup",
            "snap_to_border",
            "snap_to_windows",
            "tile_on_move",
        ):
            self.assertIn(value, DWM_APP)

    def test_dwm_placement_controls_match_supported_xfwm4_values(self):
        self.assertIn('( ("center", "Centered")', DWM_APP) if False else None
        self.assertIn('(("center", "Centered"), ("mouse", "At pointer"))', DWM_APP)
        self.assertNotIn('("smart", "Smart placement")', DWM_APP)
        self.assertIn('("placement_ratio",', DWM_APP)

    def test_dwm_control_panel_does_not_restart_the_window_manager_automatically(self):
        self.assertIn("restart", DWM_APP.lower())
        self.assertIn("requires", DWM_APP.lower())
        self.assertNotRegex(DWM_APP, r"xfwm4\s+--replace")
        self.assertNotRegex(DWM_APP, r"pkill\s+xfwm4")

    def test_dwm_profile_remains_unprivileged_and_does_not_start_a_second_compositor(self):
        self.assertIn("xfconf-query", DWM_APP)
        self.assertIn("does not launch a second compositor", DWM_APP.lower())
        self.assertNotIn("sudo", DWM_APP.lower())
        self.assertNotIn("picom", DWM_APP.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
