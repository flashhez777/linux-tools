#!/usr/bin/env python3
"""FLASH winver-style system information window for the Windows 10 profile."""
# FLASH_WINDOWS10_WINVER_V1
from __future__ import annotations

import os
import platform
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk


CSS = """
window { background: #ffffff; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.winver-title { color: #0078d7; font-size: 30px; font-weight: 300; }
.winver-subtitle { color: #1f1f1f; font-size: 16px; }
.winver-muted { color: #616b75; }
.winver-info { background: #f3f3f3; border-top: 1px solid #d5d5d5; padding: 14px; }
.winver-close { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 6px 22px; }
"""


def read_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            key, separator, value = line.partition("=")
            if not separator or not key or key.startswith("#"):
                continue
            values[key] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def system_details() -> dict[str, str]:
    release = read_os_release()
    pretty = release.get("PRETTY_NAME") or release.get("NAME") or platform.system()
    version = release.get("VERSION") or release.get("VERSION_ID") or "Not reported"
    desktop = (
        os.environ.get("XDG_CURRENT_DESKTOP")
        or os.environ.get("XDG_SESSION_DESKTOP")
        or os.environ.get("DESKTOP_SESSION")
        or "Unknown desktop"
    )
    session = os.environ.get("XDG_SESSION_TYPE", "Unknown")
    return {
        "Operating system": pretty,
        "Distribution": release.get("ID", "unknown"),
        "Version": version,
        "Kernel": f"Linux {platform.release()}",
        "Architecture": platform.machine() or "unknown",
        "Desktop": desktop,
        "Session": session,
        "Profile": "FLASH Windows 10 Light desktop profile",
    }


class WinverWindow(Gtk.Window):
    """About dialog which reports the real host OS, kernel and session."""

    def __init__(self):
        super().__init__(title="About Windows")
        self.set_default_size(620, 480)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("computer")

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        screen = Gdk.Screen.get_default()
        if screen:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)
        main = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
        main.set_margin_top(24)
        main.set_margin_bottom(20)
        main.set_margin_start(26)
        main.set_margin_end(26)
        root.pack_start(main, True, True, 0)

        logo = Gtk.DrawingArea()
        logo.set_size_request(84, 84)
        logo.connect("draw", self._draw_windows_logo)
        main.pack_start(logo, False, False, 0)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        content.set_hexpand(True)
        main.pack_start(content, True, True, 0)

        brand = Gtk.Label(label="Windows 10")
        brand.set_xalign(0)
        brand.get_style_context().add_class("winver-title")
        content.pack_start(brand, False, False, 0)

        subtitle = Gtk.Label(label="FLASH Windows 10-style desktop")
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("winver-subtitle")
        content.pack_start(subtitle, False, False, 0)

        disclaimer = Gtk.Label(
            label="This is a Windows 10-inspired Linux desktop profile, not Microsoft Windows."
        )
        disclaimer.set_xalign(0)
        disclaimer.set_line_wrap(True)
        disclaimer.get_style_context().add_class("winver-muted")
        content.pack_start(disclaimer, False, False, 6)

        divider = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        content.pack_start(divider, False, False, 4)

        grid = Gtk.Grid(column_spacing=16, row_spacing=9)
        content.pack_start(grid, False, False, 0)
        self.info = system_details()
        for row, (label, value) in enumerate(self.info.items()):
            key = Gtk.Label(label=label, xalign=0)
            key.get_style_context().add_class("winver-muted")
            val = Gtk.Label(label=value, xalign=0)
            val.set_line_wrap(True)
            val.set_selectable(True)
            val.set_max_width_chars(42)
            grid.attach(key, 0, row, 1, 1)
            grid.attach(val, 1, row, 1, 1)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.get_style_context().add_class("winver-info")
        copyright_label = Gtk.Label(
            label="FLASH // LINUX TOOLS    •    Windows 10 visual compatibility layer",
            xalign=0,
        )
        copyright_label.get_style_context().add_class("winver-muted")
        footer.pack_start(copyright_label, True, True, 0)
        close = Gtk.Button(label="OK")
        close.get_style_context().add_class("winver-close")
        close.connect("clicked", lambda *_: self.destroy())
        footer.pack_end(close, False, False, 0)
        root.pack_end(footer, False, False, 0)

    @staticmethod
    def _draw_windows_logo(_widget, context) -> bool:
        context.set_source_rgb(0.0, 0.47, 0.84)
        # Four perspective panes, the familiar Windows 10 mark.
        context.move_to(4, 14)
        context.line_to(38, 9)
        context.line_to(38, 40)
        context.line_to(4, 40)
        context.close_path()
        context.fill()
        context.move_to(44, 8)
        context.line_to(80, 2)
        context.line_to(80, 40)
        context.line_to(44, 40)
        context.close_path()
        context.fill()
        context.move_to(4, 46)
        context.line_to(38, 46)
        context.line_to(38, 77)
        context.line_to(4, 72)
        context.close_path()
        context.fill()
        context.move_to(44, 46)
        context.line_to(80, 46)
        context.line_to(80, 83)
        context.line_to(44, 78)
        context.close_path()
        context.fill()
        return False


def main() -> int:
    window = WinverWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
