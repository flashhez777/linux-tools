#!/usr/bin/env python3
"""FLASH Windows 10 File Explorer-style file manager for Kali/Xfce."""
# FLASH_WINDOWS10_EXPLORER_V1
from __future__ import annotations

import mimetypes
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango


CSS = """
window { background: #ffffff; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.explorer-toolbar { background: #f3f3f3; border-bottom: 1px solid #d5d5d5; padding: 7px; }
.explorer-sidebar { background: #f5f6f7; border-right: 1px solid #d9dce0; }
.explorer-sidebar row { padding: 7px 10px; }
.explorer-sidebar row:selected { background: #cde8ff; color: #1f1f1f; border-left: 3px solid #0078d7; }
.explorer-sidebar row:hover { background: #e8f4fc; }
.explorer-address { background: #ffffff; border: 1px solid #aeb8c2; border-radius: 2px; padding: 6px 9px; }
.explorer-search { background: #ffffff; border: 1px solid #aeb8c2; border-radius: 2px; padding: 6px 9px; }
.explorer-primary { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 6px 12px; }
.explorer-primary:hover { background: #1687df; }
.explorer-status { background: #f3f3f3; border-top: 1px solid #d9dce0; padding: 5px 10px; color: #515c66; }
treeview { -GtkTreeView-horizontal-separator: 8; -GtkTreeView-vertical-separator: 5; }
treeview.view:selected { background: #cde8ff; color: #1f1f1f; }
treeview.view:hover { background: #edf7ff; }
button { border-radius: 2px; }
button:focus { border: 1px solid #0078d7; }
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def human_size(size: int) -> str:
    value = float(max(0, size))
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{int(value)} {unit}" if unit == "bytes" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def file_kind(path: str, is_directory: bool) -> str:
    if is_directory:
        return "File folder"
    mime, _ = mimetypes.guess_type(path)
    if not mime:
        return "File"
    major, _, minor = mime.partition("/")
    return {
        "image": "PNG image" if minor == "png" else "Image file",
        "audio": "Audio file",
        "video": "Video file",
        "text": "Text document",
        "application": "PDF document" if minor == "pdf" else "Application/file",
    }.get(major, "File")


def special_locations() -> list[tuple[str, str, str]]:
    home = str(Path.home())
    names = [
        ("Quick access", home, "starred"),
        ("Desktop", os.path.join(home, "Desktop"), "user-desktop"),
        ("Documents", os.path.join(home, "Documents"), "folder-documents"),
        ("Downloads", os.path.join(home, "Downloads"), "folder-download"),
        ("Pictures", os.path.join(home, "Pictures"), "folder-pictures"),
        ("Music", os.path.join(home, "Music"), "folder-music"),
        ("Videos", os.path.join(home, "Videos"), "folder-videos"),
        ("This PC", "/", "computer"),
        ("Home", home, "user-home"),
    ]
    result = []
    seen = set()
    for label, path, icon in names:
        if os.path.isdir(path) and os.path.realpath(path) not in seen:
            result.append((label, path, icon))
            seen.add(os.path.realpath(path))
    try:
        monitor = Gio.VolumeMonitor.get()
        for mount in monitor.get_mounts():
            root = mount.get_default_location()
            path = root.get_path() if root else None
            if path and os.path.isdir(path) and os.path.realpath(path) not in seen:
                result.append((mount.get_name(), path, "drive-removable-media"))
                seen.add(os.path.realpath(path))
    except (AttributeError, GLib.Error):
        pass
    return result


class FileExplorerWindow(Gtk.Window):
    """A user-scoped Explorer-like file manager using Gio and GTK."""

    def __init__(self, initial_path: str | None = None):
        super().__init__(title="File Explorer")
        self.set_default_size(1120, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("system-file-manager")
        install_css()

        self.current_path = os.path.realpath(os.path.expanduser(initial_path or str(Path.home())))
        if not os.path.isdir(self.current_path):
            self.current_path = str(Path.home())
        self.history_back: list[str] = []
        self.history_forward: list[str] = []
        self.clipboard_paths: list[str] = []
        self.clipboard_mode = "copy"
        self.entries: list[dict] = []

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        toolbar.get_style_context().add_class("explorer-toolbar")
        root.pack_start(toolbar, False, False, 0)

        self.back_button = self._icon_button("go-previous", "Back")
        self.forward_button = self._icon_button("go-next", "Forward")
        self.up_button = self._icon_button("go-up", "Up")
        self.refresh_button = self._icon_button("view-refresh", "Refresh")
        self.back_button.connect("clicked", lambda *_: self.go_back())
        self.forward_button.connect("clicked", lambda *_: self.go_forward())
        self.up_button.connect("clicked", lambda *_: self.go_up())
        self.refresh_button.connect("clicked", lambda *_: self.refresh_directory())
        for button in (self.back_button, self.forward_button, self.up_button, self.refresh_button):
            toolbar.pack_start(button, False, False, 0)

        self.address_entry = Gtk.Entry()
        self.address_entry.set_text(self.current_path)
        self.address_entry.set_placeholder_text("Enter a folder path")
        self.address_entry.get_style_context().add_class("explorer-address")
        self.address_entry.connect("activate", self._address_activated)
        self.address_entry.set_hexpand(True)
        toolbar.pack_start(self.address_entry, True, True, 4)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search this folder")
        self.search_entry.set_size_request(210, -1)
        self.search_entry.get_style_context().add_class("explorer-search")
        self.search_entry.connect("search-changed", self._search_changed)
        toolbar.pack_start(self.search_entry, False, False, 0)

        new_folder = Gtk.Button(label="New folder")
        new_folder.get_style_context().add_class("explorer-primary")
        new_folder.connect("clicked", lambda *_: self.create_folder())
        toolbar.pack_start(new_folder, False, False, 0)

        body = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        root.pack_start(body, True, True, 0)

        sidebar_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sidebar_box.get_style_context().add_class("explorer-sidebar")
        sidebar_box.set_size_request(210, -1)
        sidebar_title = Gtk.Label(label="Quick access", xalign=0)
        sidebar_title.set_margin_top(12)
        sidebar_title.set_margin_start(14)
        sidebar_title.set_margin_bottom(8)
        sidebar_box.pack_start(sidebar_title, False, False, 0)
        self.sidebar = Gtk.ListBox()
        self.sidebar.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.sidebar.get_style_context().add_class("explorer-sidebar")
        self.sidebar.connect("row-activated", self._sidebar_activated)
        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.add(self.sidebar)
        sidebar_box.pack_start(sidebar_scroll, True, True, 0)
        body.pack1(sidebar_box, False, False)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        body.pack2(content, True, False)
        content_title = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        content_title.set_margin_start(12)
        content_title.set_margin_end(12)
        content_title.set_margin_top(10)
        content_title.set_margin_bottom(5)
        self.location_label = Gtk.Label(label=self.current_path, xalign=0)
        self.location_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.location_label.set_hexpand(True)
        content_title.pack_start(self.location_label, True, True, 0)
        details_label = Gtk.Label(label="Details")
        details_label.set_xalign(1)
        content_title.pack_end(details_label, False, False, 0)
        content.pack_start(content_title, False, False, 0)

        self.model = Gtk.ListStore(
            GdkPixbuf.Pixbuf, str, str, str, str, str, bool
        )
        self.tree = Gtk.TreeView(model=self.model)
        self.tree.set_headers_visible(True)
        self.tree.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.tree.set_rules_hint(True)
        self.tree.set_enable_search(True)
        self.tree.set_search_column(1)
        self.tree.connect("row-activated", self.open_selected)
        self.tree.connect("button-press-event", self._tree_button_press)
        self._build_columns()
        tree_scroll = Gtk.ScrolledWindow()
        tree_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        tree_scroll.add(self.tree)
        content.pack_start(tree_scroll, True, True, 0)

        self.status = Gtk.Label(label="", xalign=0)
        self.status.get_style_context().add_class("explorer-status")
        root.pack_end(self.status, False, False, 0)

        self._populate_sidebar()
        self.navigate(self.current_path, add_history=False)
        self.connect("key-press-event", self._key_press)

    @staticmethod
    def _icon_button(icon: str, tooltip: str) -> Gtk.Button:
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        button.set_tooltip_text(tooltip)
        return button

    def _build_columns(self) -> None:
        name_column = Gtk.TreeViewColumn("Name")
        icon = Gtk.CellRendererPixbuf()
        name = Gtk.CellRendererText()
        name.set_property("ellipsize", Pango.EllipsizeMode.END)
        name_column.pack_start(icon, False)
        name_column.add_attribute(icon, "pixbuf", 0)
        name_column.pack_start(name, True)
        name_column.add_attribute(name, "text", 1)
        name_column.set_expand(True)
        self.tree.append_column(name_column)
        for title, index, width in (
            ("Date modified", 2, 170),
            ("Type", 3, 150),
            ("Size", 4, 105),
        ):
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(title, renderer, text=index)
            column.set_min_width(width)
            column.set_resizable(True)
            self.tree.append_column(column)

    def _populate_sidebar(self) -> None:
        for child in self.sidebar.get_children():
            self.sidebar.remove(child)
        self.sidebar_rows = []
        for label, path, icon_name in special_locations():
            row = Gtk.ListBoxRow()
            line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            try:
                image = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.MENU)
            except Exception:
                image = Gtk.Image.new_from_icon_name("folder", Gtk.IconSize.MENU)
            text = Gtk.Label(label=label, xalign=0)
            text.set_ellipsize(Pango.EllipsizeMode.END)
            line.pack_start(image, False, False, 0)
            line.pack_start(text, True, True, 0)
            line.set_margin_start(5)
            row.add(line)
            row.location_path = path
            self.sidebar.add(row)
            self.sidebar_rows.append(row)
        self.sidebar.show_all()

    def _sidebar_activated(self, _sidebar, row) -> None:
        self.navigate(row.location_path)

    def _icon_for(self, path: str, is_directory: bool, is_symlink: bool) -> GdkPixbuf.Pixbuf | None:
        if is_symlink:
            icon_name = "emblem-symbolic-link"
        elif is_directory:
            icon_name = "folder"
        else:
            mime, _ = mimetypes.guess_type(path)
            icon_name = "text-x-generic"
            if mime:
                major = mime.split("/", 1)[0]
                icon_name = {
                    "image": "image-x-generic",
                    "video": "video-x-generic",
                    "audio": "audio-x-generic",
                    "application": "application-x-executable" if os.access(path, os.X_OK) else "application-x-generic",
                    "text": "text-x-generic",
                }.get(major, "text-x-generic")
                if mime == "application/pdf":
                    icon_name = "application-pdf"
        try:
            return Gtk.IconTheme.get_default().load_icon(icon_name, 20, Gtk.IconLookupFlags.FORCE_SIZE)
        except (GLib.Error, AttributeError):
            try:
                return Gtk.IconTheme.get_default().load_icon("text-x-generic", 20, 0)
            except GLib.Error:
                return None

    @staticmethod
    def _format_date(timestamp: float) -> str:
        try:
            return time.strftime("%d/%m/%Y %H:%M", time.localtime(timestamp))
        except (OverflowError, OSError, ValueError):
            return ""

    def navigate(self, path: str, add_history: bool = True) -> None:
        destination = os.path.realpath(os.path.expanduser(path.strip()))
        if not os.path.isdir(destination):
            self._show_error("Location unavailable", f"This folder cannot be opened:\n{path}")
            return
        if add_history and destination != self.current_path:
            self.history_back.append(self.current_path)
            self.history_forward.clear()
        self.current_path = destination
        self.address_entry.set_text(destination)
        self.location_label.set_text(destination)
        self.refresh_directory()
        self._update_navigation_buttons()

    def refresh_directory(self) -> None:
        self.entries = []
        try:
            with os.scandir(self.current_path) as directory:
                for entry in directory:
                    try:
                        info = entry.stat(follow_symlinks=False)
                        is_symlink = stat.S_ISLNK(info.st_mode)
                        is_directory = stat.S_ISDIR(info.st_mode)
                        size = 0 if is_directory else info.st_size
                        self.entries.append({
                            "name": entry.name,
                            "path": entry.path,
                            "directory": is_directory,
                            "symlink": is_symlink,
                            "date": self._format_date(info.st_mtime),
                            "type": "File folder" if is_directory else file_kind(entry.path, False),
                            "size": "" if is_directory else human_size(size),
                        })
                    except OSError:
                        continue
        except OSError as error:
            self._show_error("Cannot open folder", str(error))
            return
        self._render_entries()
        self._update_navigation_buttons()

    def _render_entries(self) -> None:
        query = self.search_entry.get_text().strip().casefold()
        self.model.clear()
        visible = 0
        for item in sorted(self.entries, key=lambda x: (not x["directory"], x["name"].casefold())):
            if query and query not in item["name"].casefold():
                continue
            self.model.append((
                self._icon_for(item["path"], item["directory"], item["symlink"]),
                item["name"],
                item["date"],
                item["type"],
                item["size"],
                item["path"],
                item["directory"],
            ))
            visible += 1
        self.status.set_text(
            f"{visible} item(s)    •    {self.current_path}"
        )

    def _search_changed(self, _entry) -> None:
        self._render_entries()

    def _address_activated(self, entry) -> None:
        self.navigate(entry.get_text())

    def _update_navigation_buttons(self) -> None:
        self.back_button.set_sensitive(bool(self.history_back))
        self.forward_button.set_sensitive(bool(self.history_forward))
        self.up_button.set_sensitive(os.path.dirname(self.current_path) != self.current_path)

    def go_back(self) -> None:
        if self.history_back:
            target = self.history_back.pop()
            self.history_forward.append(self.current_path)
            self.navigate(target, add_history=False)

    def go_forward(self) -> None:
        if self.history_forward:
            target = self.history_forward.pop()
            self.history_back.append(self.current_path)
            self.navigate(target, add_history=False)

    def go_up(self) -> None:
        parent = os.path.dirname(self.current_path)
        if parent and parent != self.current_path:
            self.navigate(parent)

    def _selected_path(self) -> str | None:
        model, iterator = self.tree.get_selection().get_selected()
        return model.get_value(iterator, 5) if iterator else None

    def _selected_paths(self) -> list[str]:
        model, paths = self.tree.get_selection().get_selected_rows()
        result = []
        for tree_path in paths:
            iterator = model.get_iter(tree_path)
            result.append(model.get_value(iterator, 5))
        return result

    def open_selected(self, _tree, tree_path, _column) -> None:
        iterator = self.model.get_iter(tree_path)
        path = self.model.get_value(iterator, 5)
        is_directory = self.model.get_value(iterator, 6)
        if is_directory:
            self.navigate(path)
            return
        try:
            Gio.AppInfo.launch_default_for_uri(
                Gio.File.new_for_path(path).get_uri(), None
            )
        except GLib.Error as error:
            self._show_error("Cannot open file", str(error))

    def copy_selected(self) -> None:
        paths = self._selected_paths()
        if paths:
            self.clipboard_paths = paths
            self.clipboard_mode = "copy"
            self.status.set_text(f"{len(paths)} item(s) copied")

    def cut_selected(self) -> None:
        paths = self._selected_paths()
        if paths:
            self.clipboard_paths = paths
            self.clipboard_mode = "cut"
            self.status.set_text(f"{len(paths)} item(s) ready to move")

    def paste_clipboard(self) -> None:
        if not self.clipboard_paths:
            return
        completed = 0
        try:
            for source in list(self.clipboard_paths):
                if not os.path.lexists(source):
                    continue
                destination = os.path.join(self.current_path, os.path.basename(source.rstrip(os.sep)))
                if os.path.abspath(source) == os.path.abspath(destination):
                    continue
                if os.path.lexists(destination):
                    raise FileExistsError(destination)
                if self.clipboard_mode == "cut":
                    shutil.move(source, destination)
                elif os.path.islink(source):
                    os.symlink(os.readlink(source), destination)
                elif os.path.isdir(source):
                    shutil.copytree(source, destination, symlinks=True)
                else:
                    shutil.copy2(source, destination, follow_symlinks=False)
                completed += 1
            if self.clipboard_mode == "cut":
                self.clipboard_paths.clear()
            self.refresh_directory()
            self.status.set_text(f"{completed} item(s) pasted")
        except (OSError, shutil.Error) as error:
            self._show_error("Paste failed", str(error))

    def create_folder(self) -> None:
        dialog = Gtk.Dialog(
            title="New folder", transient_for=self, modal=True,
            flags=Gtk.DialogFlags.DESTROY_WITH_PARENT,
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Create", Gtk.ResponseType.OK)
        entry = Gtk.Entry()
        entry.set_placeholder_text("New folder")
        entry.set_activates_default(True)
        dialog.set_default_response(Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.pack_start(entry, False, False, 0)
        dialog.show_all()
        response = dialog.run()
        name = entry.get_text().strip()
        dialog.destroy()
        if response == Gtk.ResponseType.OK and name:
            try:
                os.mkdir(os.path.join(self.current_path, name))
                self.refresh_directory()
            except OSError as error:
                self._show_error("Cannot create folder", str(error))

    def rename_selected(self) -> None:
        source = self._selected_path()
        if not source:
            return
        dialog = Gtk.Dialog(title="Rename", transient_for=self, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Rename", Gtk.ResponseType.OK)
        entry = Gtk.Entry()
        entry.set_text(os.path.basename(source))
        entry.select_region(0, -1)
        dialog.get_content_area().pack_start(entry, False, False, 12)
        dialog.show_all()
        response = dialog.run()
        name = entry.get_text().strip()
        dialog.destroy()
        if response == Gtk.ResponseType.OK and name and name != os.path.basename(source):
            destination = os.path.join(os.path.dirname(source), name)
            try:
                if os.path.lexists(destination):
                    raise FileExistsError(destination)
                os.rename(source, destination)
                self.refresh_directory()
            except OSError as error:
                self._show_error("Rename failed", str(error))

    def trash_selected(self) -> None:
        paths = self._selected_paths()
        if not paths:
            return
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="Move selected items to the Recycle Bin?",
        )
        dialog.format_secondary_text(f"{len(paths)} item(s) will be moved to Trash.")
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        errors = []
        for path in paths:
            try:
                Gio.File.new_for_path(path).trash(None)
            except GLib.Error as error:
                errors.append(f"{os.path.basename(path)}: {error.message}")
        self.refresh_directory()
        if errors:
            self._show_error("Some items could not be moved to Trash", "\n".join(errors))

    def show_properties(self) -> None:
        paths = self._selected_paths()
        if len(paths) != 1:
            return
        path = paths[0]
        try:
            info = os.lstat(path)
            kind = "Symbolic link" if stat.S_ISLNK(info.st_mode) else (
                "File folder" if stat.S_ISDIR(info.st_mode) else file_kind(path, False)
            )
            details = (
                ("Name", os.path.basename(path)),
                ("Type", kind),
                ("Location", os.path.dirname(path)),
                ("Size", human_size(info.st_size)),
                ("Modified", self._format_date(info.st_mtime)),
                ("Permissions", stat.filemode(info.st_mode)),
            )
            dialog = Gtk.Dialog(title="Properties", transient_for=self, modal=True)
            dialog.add_button("Close", Gtk.ResponseType.CLOSE)
            grid = Gtk.Grid(column_spacing=16, row_spacing=8)
            grid.set_margin_top(16)
            grid.set_margin_bottom(16)
            grid.set_margin_start(18)
            grid.set_margin_end(18)
            for row, (label, value) in enumerate(details):
                key = Gtk.Label(label=label, xalign=0)
                val = Gtk.Label(label=value, xalign=0)
                val.set_selectable(True)
                val.set_line_wrap(True)
                grid.attach(key, 0, row, 1, 1)
                grid.attach(val, 1, row, 1, 1)
            dialog.get_content_area().pack_start(grid, True, True, 0)
            dialog.show_all()
            dialog.run()
            dialog.destroy()
        except OSError as error:
            self._show_error("Properties unavailable", str(error))

    def show_context_menu(self, event) -> None:
        menu = Gtk.Menu()
        actions = (
            ("Open", self._open_current_selection),
            ("Cut", self.cut_selected),
            ("Copy", self.copy_selected),
            ("Paste", self.paste_clipboard),
            ("Rename", self.rename_selected),
            ("Move to Recycle Bin", self.trash_selected),
            ("Properties", self.show_properties),
        )
        for label, callback in actions:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _item, fn=callback: fn())
            menu.append(item)
        menu.show_all()
        menu.popup_at_pointer(event)

    def _open_current_selection(self) -> None:
        path = self._selected_path()
        if path:
            if os.path.isdir(path):
                self.navigate(path)
            else:
                try:
                    Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(path).get_uri(), None)
                except GLib.Error as error:
                    self._show_error("Cannot open file", str(error))

    def _tree_button_press(self, tree, event):
        if event.button == 3:
            try:
                result = tree.get_path_at_pos(int(event.x), int(event.y))
                if result:
                    tree.get_selection().select_path(result[0])
            except (TypeError, ValueError):
                pass
            self.show_context_menu(event)
            return True
        return False

    def _key_press(self, _widget, event):
        key = Gdk.keyval_name(event.keyval) or ""
        control = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        if control and key.lower() == "l":
            self.address_entry.grab_focus()
            self.address_entry.select_region(0, -1)
            return True
        if control and shift and key.lower() == "n":
            self.create_folder()
            return True
        if control and key.lower() == "c":
            self.copy_selected()
            return True
        if control and key.lower() == "x":
            self.cut_selected()
            return True
        if control and key.lower() == "v":
            self.paste_clipboard()
            return True
        if alt and key == "Left":
            self.go_back()
            return True
        if alt and key == "Right":
            self.go_forward()
            return True
        if alt and key == "Up":
            self.go_up()
            return True
        if key in ("Return", "KP_Enter"):
            self._open_current_selection()
            return True
        if key == "Home":
            self.navigate(str(Path.home()))
            return True
        if key == "F5":
            self.refresh_directory()
            return True
        if control and key.lower() == "a":
            self.tree.get_selection().select_all()
            return True
        if key == "BackSpace":
            self.go_up()
            return True
        if key == "F2":
            self.rename_selected()
            return True
        if key == "Delete":
            self.trash_selected()
            return True
        return False

    def _show_error(self, title: str, message: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE, text=title,
        )
        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()


def main() -> int:
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    window = FileExplorerWindow(initial)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
