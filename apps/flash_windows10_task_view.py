#!/usr/bin/env python3
"""Windows 10-style Task View for the FLASH Xfce session."""
# FLASH_WINDOWS10_TASK_VIEW_V1
from __future__ import annotations

import shutil
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk


CSS = """
window.flash-task-view { background: #f3f3f3; color: #1f1f1f; }
.task-view-header { background: #0078d7; color: #ffffff; padding: 14px 18px; }
.task-view-title { color: #ffffff; font-family: 'Segoe UI', 'Noto Sans', sans-serif; font-size: 17px; font-weight: 600; }
.task-view-search { padding: 10px 12px; background: #ffffff; border: 1px solid #c8c8c8; border-radius: 0; }
.task-view-workspace { background: #e7f2fa; border: 1px solid #c6dff2; border-radius: 0; padding: 7px 12px; }
.task-view-window { background: #ffffff; border: 1px solid #d5d5d5; border-radius: 0; padding: 12px; }
.task-view-window:hover { border: 1px solid #0078d7; background: #f6fbff; }
.task-view-muted { color: #5c6570; }
"""

def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def _run_wmctrl(*arguments: str) -> str:
    binary = shutil.which("wmctrl")
    if not binary:
        return ""
    try:
        result = subprocess.run(
            [binary, *arguments],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout if result.returncode == 0 else ""


def _window_title(title: str) -> str:
    title = " ".join(title.split())
    return title if title else "(Untitled window)"


def list_windows() -> list[tuple[str, str, str, str]]:
    """Return (window ID, desktop ID, WM_CLASS, title) from the EWMH window list."""
    windows: list[tuple[str, str, str, str]] = []
    for line in _run_wmctrl("-lx").splitlines():
        fields = line.split(maxsplit=3)
        if len(fields) != 4:
            continue
        window_id, desktop_id, wm_class, title = fields
        if not window_id.startswith("0x"):
            continue
        windows.append((window_id, desktop_id, wm_class, _window_title(title)))
    return sorted(windows, key=lambda row: (row[1], row[2].casefold(), row[3].casefold()))


def list_workspaces() -> list[tuple[str, str]]:
    workspaces: list[tuple[str, str]] = []
    for line in _run_wmctrl("-d").splitlines():
        fields = line.split()
        if not fields or not fields[0].isdigit():
            continue
        number = fields[0]
        name = " ".join(fields[8:]) if len(fields) > 8 else f"Desktop {int(number) + 1}"
        workspaces.append((number, name or f"Desktop {int(number) + 1}"))
    return workspaces


class TaskViewWindow(Gtk.Window):
    """Window overview with workspace switching and safe EWMH activation."""

    def __init__(self) -> None:
        super().__init__(title="Task View")
        self.add_css_class("flash-task-view") if hasattr(self, "add_css_class") else None
        self.set_default_size(920, 590)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.get_style_context().add_class("flash-task-view")
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        install_css()

        self.query = ""
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(self.root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        header.get_style_context().add_class("task-view-header")
        self.root.pack_start(header, False, False, 0)
        title = Gtk.Label(label="Task View", xalign=0)
        title.get_style_context().add_class("task-view-title")
        header.pack_start(title, True, True, 0)
        close_button = Gtk.Button.new_from_icon_name("window-close", Gtk.IconSize.BUTTON)
        close_button.set_relief(Gtk.ReliefStyle.NONE)
        close_button.connect("clicked", lambda *_: self.destroy())
        header.pack_end(close_button, False, False, 0)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search open windows")
        self.search.get_style_context().add_class("task-view-search")
        self.search.connect("search-changed", self._search_changed)
        search_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        search_box.set_border_width(14)
        search_box.pack_start(self.search, False, False, 0)
        self.root.pack_start(search_box, False, False, 0)

        self.workspace_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.workspace_box.set_border_width(0)
        self.workspace_box.set_margin_start(14)
        self.workspace_box.set_margin_end(14)
        self.workspace_box.set_margin_bottom(12)
        self.root.pack_start(self.workspace_box, False, False, 0)

        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroller.set_border_width(14)
        self.root.pack_start(self.scroller, True, True, 0)
        self.grid = Gtk.FlowBox()
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_homogeneous(True)
        self.grid.set_row_spacing(12)
        self.grid.set_column_spacing(12)
        self.grid.set_max_children_per_line(3)
        self.scroller.add(self.grid)

        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class("task-view-muted")
        self.status.set_margin_start(16)
        self.status.set_margin_end(16)
        self.status.set_margin_bottom(12)
        self.root.pack_start(self.status, False, False, 0)

        self.refresh_windows()
        GLib.timeout_add_seconds(3, self.refresh_windows)

    def _search_changed(self, entry: Gtk.SearchEntry) -> None:
        self.query = entry.get_text().strip().casefold()
        self.refresh_windows()

    def _render_workspaces(self) -> None:
        child = self.workspace_box.get_children()
        for widget in child:
            self.workspace_box.remove(widget)
        workspaces = list_workspaces()
        for number, name in workspaces:
            button = Gtk.Button(label=name)
            button.get_style_context().add_class("task-view-workspace")
            button.connect("clicked", self._activate_workspace, number)
            self.workspace_box.pack_start(button, False, False, 0)
        self.workspace_box.show_all()

    def refresh_windows(self) -> bool:
        for child in self.grid.get_children():
            self.grid.remove(child)
        self._render_workspaces()
        windows = list_windows()
        visible = [
            row for row in windows
            if not self.query or self.query in row[2].casefold() or self.query in row[3].casefold()
        ]
        for window_id, desktop_id, wm_class, title in visible:
            button = Gtk.Button()
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.get_style_context().add_class("task-view-window")
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            image = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
            content.pack_start(image, False, False, 0)
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            primary = Gtk.Label(label=title, xalign=0)
            primary.set_ellipsize(3)
            secondary = Gtk.Label(label=wm_class, xalign=0)
            secondary.get_style_context().add_class("task-view-muted")
            labels.pack_start(primary, False, False, 0)
            labels.pack_start(secondary, False, False, 0)
            content.pack_start(labels, True, True, 0)
            button.add(content)
            button.connect("clicked", self.activate_window, window_id)
            self.grid.add(button)
        self.status.set_text(
            f"{len(visible)} open window(s)" if windows
            else "No open windows. Launch an application from Start or the taskbar."
        )
        self.grid.show_all()
        return True

    def activate_window(self, _button: Gtk.Button, window_id: str) -> None:
        binary = shutil.which("wmctrl")
        if not binary or not window_id.startswith("0x"):
            return
        try:
            subprocess.run(
                [binary, "-ia", window_id],
                capture_output=True,
                text=True,
                check=False,
                timeout=3,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        self.destroy()

    def _activate_workspace(self, _button: Gtk.Button, desktop_id: str) -> None:
        binary = shutil.which("wmctrl")
        if not binary or not desktop_id.isdigit():
            return
        try:
            subprocess.run(
                [binary, "-s", desktop_id],
                capture_output=True,
                text=True,
                check=False,
                timeout=3,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        self.refresh_windows()


def main() -> int:
    window = TaskViewWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
