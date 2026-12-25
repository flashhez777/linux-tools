#!/usr/bin/env python3
"""Windows 10-style Start menu for the FLASH Xfce desktop session."""
# FLASH_WINDOWS10_START_MENU_V1
from __future__ import annotations

import argparse
import shutil
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk


CSS = """
window.flash-start-menu { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.start-header { background: #ffffff; border-bottom: 1px solid #d5d5d5; padding: 8px 12px; }
.start-title { color: #1f1f1f; font-size: 15px; font-weight: 600; }
.start-search { background: #ffffff; color: #1f1f1f; border: 1px solid #b8b8b8; border-radius: 0; padding: 7px 10px; }
.start-rail { background: #202020; }
.start-rail button { background: transparent; color: #ffffff; border: 0; border-radius: 0; padding: 10px 0; }
.start-rail button:hover { background: #404040; }
.start-apps { background: #f3f3f3; }
.start-section { color: #1f1f1f; font-size: 12px; font-weight: 600; padding: 9px 10px 5px 10px; }
.start-app-row { background: transparent; color: #1f1f1f; border: 0; border-radius: 0; padding: 5px 8px; }
.start-app-row:hover { background: #e6e6e6; }
.start-app-row:selected { background: #cde8ff; }
.start-tiles { background: #e9e9e9; padding: 12px; }
.start-tile { background: #0078D7; color: #ffffff; border: 1px solid #006cc1; border-radius: 0; padding: 10px; }
.start-tile:hover { background: #006cc1; border-color: #005da8; }
.start-tile-label { color: #ffffff; font-size: 11px; }
.start-subtitle { color: #525c66; font-size: 11px; }
.start-footer { background: #202020; color: #ffffff; padding: 7px 10px; }
"""

PINNED_APPS = (
    ("File Explorer", "flash-windows10-file-manager.desktop", "system-file-manager"),
    ("Browser", "flash-windows10-browser.desktop", "web-browser"),
    ("Mail", "thunderbird.desktop", "internet-mail"),
    ("Photos", "flash-windows10-photo-viewer.desktop", "applications-graphics"),
    ("Settings", "flash-windows10-settings.desktop", "preferences-system"),
    ("Task Manager", "flash-windows10-task-manager.desktop", "utilities-system-monitor"),
    ("Windows Media Player", "flash-windows10-media-player.desktop", "applications-multimedia"),
    ("Snipping Tool", "flash-windows10-snipping-tool.desktop", "applets-screenshooter"),
    ("Task View", "flash-windows10-task-view.desktop", "view-grid"),
)


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def _desktop_app(desktop_id: str) -> Gio.DesktopAppInfo | None:
    try:
        return Gio.DesktopAppInfo.new(desktop_id)
    except (GLib.Error, TypeError):
        return None


def _app_icon(app_info: Gio.AppInfo, fallback: str = "application-x-executable") -> Gtk.Image:
    icon = app_info.get_icon()
    if icon is not None:
        return Gtk.Image.new_from_gicon(icon, Gtk.IconSize.DIALOG)
    return Gtk.Image.new_from_icon_name(fallback, Gtk.IconSize.DIALOG)


class StartMenuWindow(Gtk.Window):
    """Searchable Start menu with pinned tiles and the installed app catalogue."""

    def __init__(self, focus_search: bool = False) -> None:
        super().__init__(title="Start")
        self.focus_search = focus_search
        self.set_default_size(720, 590)
        self.set_decorated(False)
        self.get_style_context().add_class("flash-start-menu")
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_position(Gtk.WindowPosition.NONE)
        self.apps: list[Gio.AppInfo] = []
        self.query = ""
        self._app_rows: list[tuple[Gtk.Widget, Gio.AppInfo, str]] = []
        install_css()

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        header.get_style_context().add_class("start-header")
        root.pack_start(header, False, False, 0)
        title = Gtk.Label(label="Start", xalign=0)
        title.get_style_context().add_class("start-title")
        header.pack_start(title, False, False, 0)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Type here to search apps")
        self.search.get_style_context().add_class("start-search")
        self.search.set_hexpand(True)
        self.search.connect("search-changed", self._search_changed)
        header.pack_start(self.search, True, True, 0)
        close_button = Gtk.Button.new_from_icon_name("window-close", Gtk.IconSize.BUTTON)
        close_button.set_relief(Gtk.ReliefStyle.NONE)
        close_button.connect("clicked", lambda *_: self.destroy())
        header.pack_end(close_button, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.pack_start(body, True, True, 0)

        self._build_rail(body)
        self._build_apps_column(body)
        self._build_tiles_column(body)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.get_style_context().add_class("start-footer")
        user = Gtk.Image.new_from_icon_name("avatar-default", Gtk.IconSize.BUTTON)
        footer.pack_start(user, False, False, 0)
        footer.pack_start(
            Gtk.Label(label="Local account", xalign=0), True, True, 0
        )
        self.status = Gtk.Label(label="Windows 10-style desktop", xalign=1)
        self.status.get_style_context().add_class("start-subtitle")
        footer.pack_end(self.status, False, False, 0)
        root.pack_end(footer, False, False, 0)

        self.refresh_apps()
        self.connect("key-press-event", self._key_press)
        self.connect("realize", self._position_near_taskbar)

    def _build_rail(self, parent: Gtk.Box) -> None:
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        rail.set_size_request(48, -1)
        rail.get_style_context().add_class("start-rail")
        parent.pack_start(rail, False, False, 0)

        buttons = (
            ("open-menu-symbolic", "Menu"),
            ("user-available", "Account"),
            ("preferences-system-symbolic", "Settings"),
        )
        for icon_name, tooltip in buttons:
            button = Gtk.Button.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON)
            button.set_tooltip_text(tooltip)
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.get_style_context().add_class("start-rail-button")
            if tooltip == "Settings":
                button.connect("clicked", self._launch_desktop_id, "flash-windows10-settings.desktop")
            else:
                button.set_sensitive(False)
            rail.pack_start(button, False, False, 0)

        spacer = Gtk.Box()
        rail.pack_start(spacer, True, True, 0)
        power = Gtk.Button.new_from_icon_name("system-shutdown-symbolic", Gtk.IconSize.BUTTON)
        power.set_tooltip_text("Power and session options")
        power.set_relief(Gtk.ReliefStyle.NONE)
        power.get_style_context().add_class("start-rail-button")
        power.connect("clicked", self._open_session_power_dialog)
        rail.pack_end(power, False, False, 0)

    def _build_apps_column(self, parent: Gtk.Box) -> None:
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        column.set_size_request(258, -1)
        column.get_style_context().add_class("start-apps")
        parent.pack_start(column, False, False, 0)

        heading = Gtk.Label(label="All apps", xalign=0)
        heading.get_style_context().add_class("start-section")
        column.pack_start(heading, False, False, 0)
        self.apps_scroller = Gtk.ScrolledWindow()
        self.apps_scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        column.pack_start(self.apps_scroller, True, True, 0)
        self.apps_list = Gtk.ListBox()
        self.apps_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.apps_scroller.add(self.apps_list)

    def _build_tiles_column(self, parent: Gtk.Box) -> None:
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        column.get_style_context().add_class("start-tiles")
        parent.pack_start(column, True, True, 0)

        heading = Gtk.Label(label="Pinned", xalign=0)
        heading.get_style_context().add_class("start-section")
        column.pack_start(heading, False, False, 0)
        self.tiles = Gtk.FlowBox()
        self.tiles.set_selection_mode(Gtk.SelectionMode.NONE)
        self.tiles.set_homogeneous(True)
        self.tiles.set_row_spacing(9)
        self.tiles.set_column_spacing(9)
        self.tiles.set_min_children_per_line(3)
        self.tiles.set_max_children_per_line(3)
        self.tiles.set_valign(Gtk.Align.START)
        column.pack_start(self.tiles, False, False, 0)

        suggestion = Gtk.Label(label="Suggested", xalign=0)
        suggestion.get_style_context().add_class("start-section")
        suggestion.set_margin_top(13)
        column.pack_start(suggestion, False, False, 0)
        self.suggested_label = Gtk.Label(
            label="Recently used apps appear in the All apps list.",
            xalign=0,
            wrap=True,
        )
        self.suggested_label.get_style_context().add_class("start-subtitle")
        column.pack_start(self.suggested_label, False, False, 0)

        self._render_pinned_tiles()

    def _render_pinned_tiles(self) -> None:
        for child in self.tiles.get_children():
            self.tiles.remove(child)
        for label, desktop_id, fallback_icon in PINNED_APPS:
            app = _desktop_app(desktop_id)
            if app is None:
                # A missing optional application is not replaced with a fake
                # launcher; it is simply omitted from the pinned grid.
                continue
            button = Gtk.Button()
            button.set_size_request(92, 82)
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.get_style_context().add_class("start-tile")
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            content.set_halign(Gtk.Align.CENTER)
            content.pack_start(_app_icon(app, fallback_icon), True, True, 0)
            text = Gtk.Label(label=label)
            text.get_style_context().add_class("start-tile-label")
            text.set_ellipsize(3)
            content.pack_end(text, False, False, 0)
            button.add(content)
            button.set_tooltip_text(label)
            button.connect("clicked", self._launch_app, app)
            self.tiles.add(button)
        self.tiles.show_all()

    def refresh_apps(self) -> None:
        self.apps = []
        seen: set[str] = set()
        try:
            candidates = Gio.AppInfo.get_all()
        except (GLib.Error, TypeError):
            candidates = []
        for app in candidates:
            try:
                if not app.should_show():
                    continue
                name = (app.get_display_name() or app.get_name() or "").strip()
                if not name:
                    continue
                app_id = app.get_id() or name
                if app_id in seen:
                    continue
                seen.add(app_id)
                self.apps.append(app)
            except (GLib.Error, AttributeError):
                continue
        self.apps.sort(key=lambda app: (app.get_display_name() or app.get_name() or "").casefold())
        self.filter_apps()

    def filter_apps(self) -> None:
        query = self.query.casefold()
        for row in self.apps_list.get_children():
            self.apps_list.remove(row)
        count = 0
        for app in self.apps:
            name = app.get_display_name() or app.get_name() or ""
            description = app.get_description() or ""
            if query and query not in name.casefold() and query not in description.casefold():
                continue
            row = Gtk.ListBoxRow()
            button = Gtk.Button()
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.get_style_context().add_class("start-app-row")
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            content.pack_start(_app_icon(app), False, False, 0)
            label = Gtk.Label(label=name, xalign=0)
            content.pack_start(label, True, True, 0)
            button.add(content)
            button.connect("clicked", self._launch_app, app)
            row.add(button)
            self.apps_list.add(row)
            count += 1
        self.status.set_text(f"{count} app(s)" if query else f"{len(self.apps)} installed apps")
        self.apps_list.show_all()

    def _search_changed(self, entry: Gtk.SearchEntry) -> None:
        self.query = entry.get_text().strip()
        self.filter_apps()

    def launch_app(self, app: Gio.AppInfo) -> None:
        try:
            display = Gdk.Display.get_default()
            context = display.get_app_launch_context() if display else None
            app.launch([], context)
        except (GLib.Error, OSError) as exc:
            self.status.set_text(f"Could not launch {app.get_name()}: {exc}")
            return
        self.destroy()

    def _launch_app(self, _button: Gtk.Button, app: Gio.AppInfo) -> None:
        self.launch_app(app)

    def _launch_desktop_id(self, _button: Gtk.Button, desktop_id: str) -> None:
        app = _desktop_app(desktop_id)
        if app:
            self.launch_app(app)

    def _open_session_power_dialog(self, _button: Gtk.Button) -> None:
        logout = shutil.which("xfce4-session-logout")
        if logout:
            try:
                subprocess.Popen([logout])
            except OSError as exc:
                self.status.set_text(f"Power menu unavailable: {exc}")
        else:
            self.status.set_text("Session power controls are unavailable.")

    def _position_near_taskbar(self, *_args) -> None:
        screen = self.get_screen()
        if screen is None:
            return
        monitor = screen.get_primary_monitor()
        area = screen.get_monitor_workarea(monitor)
        width, height = self.get_size()
        self.move(area.x + 8, max(area.y + 8, area.y + area.height - height - 8))

    def _key_press(self, _window: Gtk.Window, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            rows = self.apps_list.get_children()
            if rows:
                buttons = rows[0].get_children()
                if buttons:
                    buttons[0].clicked()
                    return True
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="FLASH Windows 10 Start menu")
    parser.add_argument("--search", action="store_true", help="open directly in app-search mode")
    args = parser.parse_args()
    window = StartMenuWindow(focus_search=args.search)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    if args.search:
        GLib.idle_add(window.search.grab_focus)
    else:
        GLib.idle_add(window.apps_list.grab_focus)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
