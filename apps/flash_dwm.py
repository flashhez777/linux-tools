#!/usr/bin/env python3
"""FLASH Arch/Kali/Mint OLED control panel for Xfwm4."""
# FLASH_WINDOWS10_DWM_CONTROL_V1
# FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1
from __future__ import annotations

import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk


CSS = """
window { background: #000000; color: #E6EDF3; font-family: 'Inter', 'Noto Sans', sans-serif; }
.dwm-header { background: #080D12; border-bottom: 1px solid #263747; padding: 18px; }
.dwm-title { color: #1793D1; font-size: 24px; font-weight: 500; }
.dwm-card { background: #080D12; color: #E6EDF3; border: 1px solid #263747; border-radius: 6px; padding: 12px; }
.dwm-muted { color: #91A4B8; }
.dwm-section { color: #38BDF8; font-size: 15px; font-weight: 600; margin-top: 8px; }
.dwm-primary { background: #12364A; color: #FFFFFF; border: 1px solid #1793D1; border-radius: 5px; padding: 7px 14px; }
.dwm-value { color: #87CF3E; font-weight: 600; min-width: 34px; }
button, entry, spinbutton, combobox, dropdown { background: #111923; color: #E6EDF3; border: 1px solid #263747; border-radius: 5px; }
button:hover { background: #172635; border-color: #38BDF8; }
check, radio { color: #38BDF8; }
scale highlight, progressbar progress { background: #87CF3E; }
selection { background: #12364A; color: #FFFFFF; }
"""

BOOLEAN_OPTIONS = (
    ("use_compositing", "Desktop composition", "Enable Xfwm4's built-in compositor and transparent effects.", True),
    ("show_frame_shadow", "Window shadows", "Soft shadows around normal application windows.", True),
    ("show_dock_shadow", "Dock and panel shadows", "Shadows beneath docks and desktop panels.", True),
    ("show_popup_shadow", "Popup shadows", "Shadows on menus, tooltips and popup windows.", True),
    ("unredirect_overlays", "Allow full-screen compositor bypass", "Let full-screen video and games bypass composition when the client requests it.", True),
    ("show_app_icon", "Show application icons in titlebars", "Keep each application's identity at the left of its titlebar.", True),
    ("full_width_title", "Full-width titlebar text", "Let the window title use the full available titlebar width.", True),
    ("click_to_focus", "Click to focus", "Use the familiar Windows desktop click-to-focus behavior.", True),
    ("focus_new", "Focus new windows", "Focus newly created application windows.", True),
    ("focus_hint", "Honor application focus hints", "Use focus hints sent by applications.", True),
    ("prevent_focus_stealing", "Prevent background focus stealing", "Stop background applications unexpectedly taking keyboard focus.", True),
    ("raise_on_click", "Raise window on click", "Bring the clicked window to the foreground.", True),
    ("raise_on_focus", "Raise focused windows", "Raise a window when it receives focus.", True),
    ("snap_to_border", "Snap to screen edges", "Snap windows to the monitor edges.", True),
    ("snap_to_windows", "Snap windows together", "Align windows when they are moved close to each other.", True),
    ("tile_on_move", "Edge tiling", "Tile windows when dragged against screen edges.", True),
    ("mousewheel_rollup", "Roll windows up with the mouse wheel", "Legacy titlebar roll-up remains disabled in the Kali OLED profile.", False),
    ("snap_resist", "Resist edge snapping", "Require a little movement before a window snaps to the screen edge.", True),
    ("cycle_draw_frame", "Show frame in window switcher", "Draw the window frame while cycling through open windows.", True),
    ("cycle_hidden", "Include hidden windows in switcher", "Include hidden windows in Alt+Tab cycling.", False),
    ("cycle_minimized", "Include minimized windows in switcher", "Include minimized windows in Alt+Tab cycling, like Windows.", True),
    ("cycle_preview", "Show window switcher previews", "Show window previews while cycling through applications.", True),
    ("cycle_apps_only", "Limit switcher to current application", "Restrict the switcher to windows from the current application.", False),
    ("cycle_workspaces", "Cycle across workspaces", "Include windows from other workspaces during Alt+Tab cycling.", False),
    ("wrap_cycle", "Wrap Alt+Tab cycling", "Continue cycling from the last window back to the first.", True),
    ("wrap_windows", "Wrap window navigation", "Allow navigation to wrap around the window list.", True),
    ("wrap_workspaces", "Wrap workspace navigation", "Allow navigation to wrap from the final workspace to the first.", False),
    ("scroll_workspaces", "Scroll to change workspaces", "Allow mouse-wheel workspace changes on the desktop.", False),
)

RANGE_OPTIONS = (
    ("inactive_opacity", "Inactive window opacity", "Opacity of inactive windows, in percent.", 96, 0, 100),
    ("frame_opacity", "Window frame opacity", "Opacity of window frames and titlebars, in percent.", 100, 0, 100),
    ("shadow_opacity", "Window shadow opacity", "Opacity of Xfwm4 window shadows, in percent.", 55, 0, 100),
    ("move_opacity", "Window move opacity", "Opacity while moving a window, in percent.", 100, 0, 100),
    ("resize_opacity", "Window resize opacity", "Opacity while resizing a window, in percent.", 100, 0, 100),
    ("popup_opacity", "Popup opacity", "Opacity of popup windows, in percent.", 100, 0, 100),
    ("focus_delay", "Pointer focus delay", "Delay before pointer/sloppy focus activates a window, in milliseconds.", 250, 5, 1000),
    ("double_click_time", "Titlebar double-click time", "Maximum time between clicks to maximize or restore a window, in milliseconds.", 250, 100, 1000),
    ("double_click_distance", "Titlebar double-click distance", "Maximum pointer distance between the two clicks, in pixels.", 5, 1, 20),
    ("snap_width", "Window snap distance", "Distance from a window edge before snapping starts, in pixels.", 10, 5, 50),
    ("placement_ratio", "Centered placement area", "Percentage of the screen used by Xfwm4's centered initial-window placement ratio.", 50, 0, 100),
)

CHOICE_OPTIONS = (
    (
        "vblank_mode",
        "Presentation synchronization",
        "Choose the compositor's VBlank method. A change is saved immediately but requires Xfwm4 to restart.",
        "auto",
        (("auto", "Automatic"), ("glx", "GLX"), ("xpresent", "XPresent"), ("off", "Off")),
    ),
    (
        "placement_mode",
        "New window placement",
        "Choose how newly created windows are placed on the desktop.",
        "center",
        (("center", "Centered"), ("mouse", "At pointer")),
    ),
)


class DesktopWindowManagerWindow(Gtk.Window):
    """User-level tuning panel for the active Xfwm4 manager and compositor."""

    def __init__(self):
        super().__init__(title="Xfwm4 Compositor Tuning")
        self.set_default_size(820, 760)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("preferences-system")
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        screen = Gdk.Screen.get_default()
        if screen:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        self.xfconf = shutil.which("xfconf-query")
        self.switches: dict[str, Gtk.Switch] = {}
        self.scales: dict[str, Gtk.Scale] = {}
        self.choices: dict[str, Gtk.ComboBoxText] = {}
        self._refreshing = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        header.get_style_context().add_class("dwm-header")
        title = Gtk.Label(label="Xfwm4 Compositor & Window Manager", xalign=0)
        title.get_style_context().add_class("dwm-title")
        header.pack_start(title, False, False, 0)
        sub = Gtk.Label(
            label="FLASH Arch / Kali / Mint OLED window, compositor and presentation controls",
            xalign=0,
        )
        sub.get_style_context().add_class("dwm-muted")
        header.pack_start(sub, False, False, 0)
        root.pack_start(header, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        root.pack_start(scroll, True, True, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(16)
        body.set_margin_bottom(16)
        body.set_margin_start(18)
        body.set_margin_end(18)
        scroll.add(body)

        engine = Gtk.Label(
            label="Active engine: Xfwm4 (native Kali/Xfce window manager and built-in compositor)",
            xalign=0,
        )
        engine.get_style_context().add_class("dwm-muted")
        body.pack_start(engine, False, False, 0)

        self._section(body, "Composition and presentation")
        for key in ("use_compositing", "show_frame_shadow", "show_dock_shadow",
                    "show_popup_shadow", "unredirect_overlays"):
            self._add_boolean(body, key)

        self._section(body, "Window behavior, focus and switcher")
        for key in (
            "show_app_icon", "full_width_title",
            "click_to_focus", "focus_new", "focus_hint",
            "prevent_focus_stealing", "raise_on_click", "raise_on_focus",
            "snap_to_border", "snap_to_windows", "tile_on_move",
            "mousewheel_rollup", "snap_resist", "cycle_draw_frame", "cycle_hidden",
            "cycle_minimized", "cycle_preview", "cycle_apps_only",
            "cycle_workspaces", "wrap_cycle", "wrap_windows",
            "wrap_workspaces", "scroll_workspaces",
        ):
            self._add_boolean(body, key)

        self._section(body, "Opacity and focus timing")
        for key, label, description, default, minimum, maximum in RANGE_OPTIONS:
            self._add_range(body, key, label, description, default, minimum, maximum)

        self._section(body, "Rendering and focus modes")
        for key, label, description, default, values in CHOICE_OPTIONS:
            self._add_choice(body, key, label, description, default, values)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        apply_button = Gtk.Button(label="Apply OLED tuning preset")
        apply_button.get_style_context().add_class("dwm-primary")
        apply_button.connect("clicked", lambda *_: self.apply_preset())
        footer.pack_start(apply_button, False, False, 0)
        refresh_button = Gtk.Button(label="Refresh")
        refresh_button.connect("clicked", lambda *_: self.refresh())
        footer.pack_start(refresh_button, False, False, 0)
        body.pack_start(footer, False, False, 6)

        note = Gtk.Label(
            label=(
                "Changes are written to the current user's Xfconf settings. "
                "VBlank and titlebar double-click timing/distance changes are saved "
                "but need an Xfwm4 restart (log out/in) to take effect. This panel "
                "never restarts the window manager automatically and does not launch a second compositor "
                "or replace Xfwm4. The separate suckless DWM "
                "session tuner targets a different window manager."
            ),
            xalign=0,
        )
        note.set_line_wrap(True)
        note.get_style_context().add_class("dwm-muted")
        body.pack_start(note, False, False, 0)

        self.status = Gtk.Label(label="Ready", xalign=0)
        self.status.set_margin_start(12)
        self.status.set_margin_end(12)
        self.status.set_margin_top(8)
        self.status.set_margin_bottom(8)
        root.pack_end(self.status, False, False, 0)

    @staticmethod
    def _section(parent: Gtk.Box, label: str) -> None:
        heading = Gtk.Label(label=label, xalign=0)
        heading.get_style_context().add_class("dwm-section")
        parent.pack_start(heading, False, False, 4)

    def _description(self, label: str, description: str) -> Gtk.Box:
        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        name = Gtk.Label(label=label, xalign=0)
        name.set_markup(f"<b>{label}</b>")
        detail = Gtk.Label(label=description, xalign=0)
        detail.get_style_context().add_class("dwm-muted")
        detail.set_line_wrap(True)
        text_box.pack_start(name, False, False, 0)
        text_box.pack_start(detail, False, False, 0)
        return text_box

    def _add_boolean(self, parent: Gtk.Box, key: str) -> None:
        _key, label, description, default = next(
            option for option in BOOLEAN_OPTIONS if option[0] == key
        )
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.get_style_context().add_class("dwm-card")
        card.pack_start(self._description(label, description), True, True, 0)
        toggle = Gtk.Switch()
        toggle.set_valign(Gtk.Align.CENTER)
        toggle.set_active(self._read_bool(key, default))
        toggle.connect("notify::active", self._switch_changed, key)
        card.pack_end(toggle, False, False, 0)
        self.switches[key] = toggle
        parent.pack_start(card, False, False, 0)

    def _add_range(self, parent, key, label, description, default, minimum, maximum):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.get_style_context().add_class("dwm-card")
        card.pack_start(self._description(label, description), True, True, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, maximum, 1)
        scale.set_value(self._read_int(key, default))
        scale.set_digits(0)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.set_size_request(190, -1)
        scale.connect("value-changed", self._scale_changed, key)
        card.pack_end(scale, False, False, 0)
        self.scales[key] = scale
        parent.pack_start(card, False, False, 0)

    def _add_choice(self, parent, key, label, description, default, values):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.get_style_context().add_class("dwm-card")
        card.pack_start(self._description(label, description), True, True, 0)
        combo = Gtk.ComboBoxText()
        for value, text in values:
            combo.append(value, text)
        current = self._read_text(key, default)
        combo.set_active_id(current if current in {item[0] for item in values} else default)
        combo.connect("changed", self._choice_changed, key)
        card.pack_end(combo, False, False, 0)
        self.choices[key] = combo
        parent.pack_start(card, False, False, 0)

    def _read_text(self, key: str, default: str) -> str:
        if not self.xfconf:
            return default
        try:
            result = subprocess.run(
                [self.xfconf, "-c", "xfwm4", "-p", f"/general/{key}"],
                capture_output=True, text=True, timeout=2, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
        return default

    def _read_bool(self, key: str, default: bool) -> bool:
        value = self._read_text(key, "true" if default else "false").lower()
        if value in ("true", "1", "yes"):
            return True
        if value in ("false", "0", "no"):
            return False
        return default

    def _read_int(self, key: str, default: int) -> int:
        try:
            return max(0, min(1000, int(self._read_text(key, str(default)))))
        except ValueError:
            return default

    def _write(self, key: str, kind: str, value) -> bool:
        if not self.xfconf:
            self.status.set_text("xfconf-query is unavailable; settings were not changed.")
            return False
        path = f"/general/{key}"
        text = str(value).lower() if isinstance(value, bool) else str(value)
        try:
            result = subprocess.run(
                [self.xfconf, "-c", "xfwm4", "-p", path, "-s", text],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if result.returncode != 0:
                result = subprocess.run(
                    [self.xfconf, "-c", "xfwm4", "-p", path,
                     "--create", "--type", kind, "-s", text],
                    capture_output=True, text=True, timeout=3, check=False,
                )
            if result.returncode != 0:
                self.status.set_text(result.stderr.strip() or f"Could not set {key}")
                return False
            return True
        except (OSError, subprocess.SubprocessError) as error:
            self.status.set_text(str(error))
            return False

    def _switch_changed(self, switch: Gtk.Switch, _property, key: str) -> None:
        if not self._refreshing:
            value = switch.get_active()
            if self._write(key, "bool", value):
                self.status.set_text(f"{key.replace('_', ' ').capitalize()} {'enabled' if value else 'disabled'}.")

    def _scale_changed(self, scale: Gtk.Scale, key: str) -> None:
        if not self._refreshing:
            value = int(round(scale.get_value()))
            if self._write(key, "int", value):
                suffix = " ms" if key.endswith("_time") or key == "focus_delay" else (
                    " px" if key in {"double_click_distance", "snap_width"} else "%"
                )
                message = f"{key.replace('_', ' ').capitalize()} saved as {value}{suffix}."
                if key in {"double_click_time", "double_click_distance"}:
                    message += " Restart Xfwm4 or log out/in to activate it."
                self.status.set_text(message)

    def _choice_changed(self, combo: Gtk.ComboBoxText, key: str) -> None:
        if not self._refreshing:
            value = combo.get_active_id()
            if value and self._write(key, "string", value):
                self.status.set_text(f"{key.replace('_', ' ').capitalize()} set to {value}.")

    def apply_preset(self) -> None:
        self._refreshing = True
        for key, _label, _description, default in BOOLEAN_OPTIONS:
            self.switches[key].set_active(default)
        for key, _label, _description, default, _minimum, _maximum in RANGE_OPTIONS:
            self.scales[key].set_value(default)
        for key, _label, _description, default, _values in CHOICE_OPTIONS:
            self.choices[key].set_active_id(default)
        self._refreshing = False

        failures = []
        for key, _label, _description, default in BOOLEAN_OPTIONS:
            if not self._write(key, "bool", default):
                failures.append(key)
        for key, _label, _description, default, _minimum, _maximum in RANGE_OPTIONS:
            if not self._write(key, "int", default):
                failures.append(key)
        for key, _label, _description, default, _values in CHOICE_OPTIONS:
            if not self._write(key, "string", default):
                failures.append(key)

        if failures:
            self.status.set_text("Could not apply: " + ", ".join(failures))
        else:
            self.status.set_text(
                "Kali OLED Xfwm4 tuning applied. VBlank and titlebar double-click settings are active after Xfwm4 restarts."
            )

    def refresh(self) -> None:
        self._refreshing = True
        for key, _label, _description, default in BOOLEAN_OPTIONS:
            self.switches[key].set_active(self._read_bool(key, default))
        for key, _label, _description, default, _minimum, _maximum in RANGE_OPTIONS:
            self.scales[key].set_value(self._read_int(key, default))
        for key, _label, _description, default, values in CHOICE_OPTIONS:
            current = self._read_text(key, default)
            allowed = {item[0] for item in values}
            self.choices[key].set_active_id(current if current in allowed else default)
        self._refreshing = False
        self.status.set_text("Xfwm4 settings refreshed.")

def main() -> int:
    if not shutil.which("xfconf-query"):
        print("Desktop Window Manager controls require xfconf-query and an Xfce session.", file=sys.stderr)
        return 2
    window = DesktopWindowManagerWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
