#!/usr/bin/env python3
"""FLASH Windows 10 Desktop Window Manager control panel for Xfwm4."""
# FLASH_WINDOWS10_DWM_CONTROL_V1
from __future__ import annotations

import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk


CSS = """
window { background: #ffffff; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.dwm-header { background: #f3f3f3; border-bottom: 1px solid #d5d5d5; padding: 18px; }
.dwm-title { color: #0078d7; font-size: 24px; font-weight: 300; }
.dwm-card { background: #ffffff; border: 1px solid #d9dce0; border-radius: 2px; padding: 12px; }
.dwm-muted { color: #626d78; }
.dwm-primary { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 7px 14px; }
"""


OPTIONS = (
    ("use_compositing", "Enable desktop composition", "GPU-assisted window transparency and effects.", True),
    ("show_frame_shadow", "Window shadows", "Soft shadows around normal application windows.", True),
    ("show_dock_shadow", "Dock and panel shadows", "Shadows beneath docks and desktop panels.", True),
    ("show_popup_shadow", "Popup shadows", "Shadows on menus, tooltips and popup windows.", True),
    ("snap_to_windows", "Snap windows together", "Align windows when they are moved close to each other.", True),
    ("tile_on_move", "Edge snapping and tiling", "Snap windows to screen edges while dragging.", True),
)


class DesktopWindowManagerWindow(Gtk.Window):
    """User-level settings panel for the active Xfwm4 window manager."""

    def __init__(self):
        super().__init__(title="Desktop Window Manager")
        self.set_default_size(700, 560)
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
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        header.get_style_context().add_class("dwm-header")
        title = Gtk.Label(label="Desktop Window Manager", xalign=0)
        title.get_style_context().add_class("dwm-title")
        header.pack_start(title, False, False, 0)
        sub = Gtk.Label(
            label="FLASH Windows 10 composition and window behavior controls",
            xalign=0,
        )
        sub.get_style_context().add_class("dwm-muted")
        header.pack_start(sub, False, False, 0)
        root.pack_start(header, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(16)
        body.set_margin_bottom(16)
        body.set_margin_start(18)
        body.set_margin_end(18)
        root.pack_start(body, True, True, 0)

        engine = Gtk.Label(
            label="Active engine: Xfwm4 (native Xfce window manager and compositor)",
            xalign=0,
        )
        engine.get_style_context().add_class("dwm-muted")
        body.pack_start(engine, False, False, 0)

        for key, label, description, default in OPTIONS:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            card.get_style_context().add_class("dwm-card")
            text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            name = Gtk.Label(label=label, xalign=0)
            name.set_markup(f"<b>{label}</b>")
            detail = Gtk.Label(label=description, xalign=0)
            detail.get_style_context().add_class("dwm-muted")
            detail.set_line_wrap(True)
            text_box.pack_start(name, False, False, 0)
            text_box.pack_start(detail, False, False, 0)
            card.pack_start(text_box, True, True, 0)
            toggle = Gtk.Switch()
            toggle.set_valign(Gtk.Align.CENTER)
            toggle.set_active(self._read_bool(key, default))
            toggle.connect("notify::active", self._switch_changed, key)
            card.pack_end(toggle, False, False, 0)
            self.switches[key] = toggle
            body.pack_start(card, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        apply_button = Gtk.Button(label="Apply Windows 10 preset")
        apply_button.get_style_context().add_class("dwm-primary")
        apply_button.connect("clicked", lambda *_: self.apply_preset())
        footer.pack_start(apply_button, False, False, 0)
        refresh_button = Gtk.Button(label="Refresh")
        refresh_button.connect("clicked", lambda *_: self.refresh())
        footer.pack_start(refresh_button, False, False, 0)
        body.pack_start(footer, False, False, 6)

        note = Gtk.Label(
            label="The window manager remains Xfwm4. These controls do not launch a second compositor, replace the window manager process, or require root access.",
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

    def _read_bool(self, key: str, default: bool) -> bool:
        if not self.xfconf:
            return default
        path = f"/general/{key}"
        try:
            result = subprocess.run(
                [self.xfconf, "-c", "xfwm4", "-p", path],
                capture_output=True, text=True, timeout=2, check=False,
            )
            if result.returncode == 0:
                value = result.stdout.strip().lower()
                if value in ("true", "1", "yes"):
                    return True
                if value in ("false", "0", "no"):
                    return False
        except (OSError, subprocess.SubprocessError):
            pass
        return default

    def _write_bool(self, key: str, value: bool) -> bool:
        if not self.xfconf:
            self.status.set_text("xfconf-query is unavailable; settings were not changed.")
            return False
        path = f"/general/{key}"
        text = "true" if value else "false"
        try:
            result = subprocess.run(
                [self.xfconf, "-c", "xfwm4", "-p", path, "-s", text],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if result.returncode != 0:
                # Create the channel property if this Xfwm4 version has not
                # exposed it yet. The user-level Xfconf daemon owns the value.
                result = subprocess.run(
                    [self.xfconf, "-c", "xfwm4", "-p", path,
                     "--create", "--type", "bool", "-s", text],
                    capture_output=True, text=True, timeout=3, check=False,
                )
            if result.returncode != 0:
                self.status.set_text(result.stderr.strip() or f"Could not set {key}")
                return False
            self.status.set_text(f"{key.replace('_', ' ').capitalize()} {'enabled' if value else 'disabled'}.")
            return True
        except (OSError, subprocess.SubprocessError) as error:
            self.status.set_text(str(error))
            return False

    def _switch_changed(self, switch: Gtk.Switch, _property, key: str) -> None:
        self._write_bool(key, switch.get_active())

    def apply_preset(self) -> None:
        failures = []
        for key, _label, _description, default in OPTIONS:
            switch = self.switches[key]
            if switch.get_active() != default:
                switch.set_active(default)
            elif not self._write_bool(key, default):
                failures.append(key)
        if failures:
            self.status.set_text("Could not apply: " + ", ".join(failures))
        else:
            self.status.set_text("Windows 10 composition preset applied to Xfwm4.")

    def refresh(self) -> None:
        for key, _label, _description, default in OPTIONS:
            self.switches[key].set_active(self._read_bool(key, default))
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
