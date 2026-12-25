#!/usr/bin/env python3
"""FLASH Windows 10 Photos-style image viewer for Kali/Xfce."""
# FLASH_WINDOWS10_PHOTO_VIEWER_V1
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango


IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".jpe", ".bmp", ".gif", ".tif", ".tiff",
    ".webp", ".svg", ".avif", ".heic", ".ico",
}

CSS = """
window { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.photo-toolbar { background: #ffffff; border-bottom: 1px solid #d5d5d5; padding: 8px; }
.photo-canvas { background: #30343a; }
.photo-status { background: #f3f3f3; border-top: 1px solid #d5d5d5; padding: 6px 12px; color: #525c66; }
.photo-primary { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 6px 12px; }
.photo-button { border-radius: 2px; padding: 5px 8px; }
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def image_files(directory: Path) -> list[Path]:
    try:
        return sorted(
            (
                entry for entry in directory.iterdir()
                if entry.is_file() and entry.suffix.lower() in IMAGE_EXTENSIONS
            ),
            key=lambda item: item.name.casefold(),
        )
    except OSError:
        return []


class PhotoViewerWindow(Gtk.Window):
    """Image viewer with folder navigation, zoom, rotation and slideshow."""

    def __init__(self, initial_path: str | None = None):
        super().__init__(title="Photos")
        self.set_default_size(1120, 760)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("applications-graphics")
        install_css()

        self.current_path: Path | None = None
        self.files: list[Path] = []
        self.original_pixbuf: GdkPixbuf.Pixbuf | None = None
        self.rotation = 0
        self.zoom = 1.0
        self.slideshow_source = 0
        self.fullscreen_mode = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        toolbar.get_style_context().add_class("photo-toolbar")
        root.pack_start(toolbar, False, False, 0)
        self._add_button(toolbar, "go-previous", "Previous", lambda: self.previous_image())
        self._add_button(toolbar, "go-next", "Next", lambda: self.next_image())
        self._add_button(toolbar, "document-open", "Open", self.open_dialog)
        Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        self._add_button(toolbar, "zoom-out", "Zoom out", lambda: self.adjust_zoom(0.8))
        self.zoom_label = Gtk.Label(label="100%")
        toolbar.pack_start(self.zoom_label, False, False, 4)
        self._add_button(toolbar, "zoom-in", "Zoom in", lambda: self.adjust_zoom(1.25))
        self._add_button(toolbar, "zoom-fit-best", "Fit", self.fit_image)
        self._add_button(toolbar, "object-rotate-left", "Rotate left", lambda: self.rotate(-1))
        self._add_button(toolbar, "object-rotate-right", "Rotate right", lambda: self.rotate(1))
        self._add_button(toolbar, "view-fullscreen", "Full screen", self.toggle_fullscreen)
        self.slideshow_button = Gtk.Button(label="Slideshow")
        self.slideshow_button.get_style_context().add_class("photo-button")
        self.slideshow_button.connect("clicked", lambda *_: self.toggle_slideshow())
        toolbar.pack_end(self.slideshow_button, False, False, 0)

        self.canvas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.canvas.get_style_context().add_class("photo-canvas")
        self.scroller = Gtk.ScrolledWindow()
        self.scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.scroller.get_style_context().add_class("photo-canvas")
        self.image = Gtk.Image()
        self.image.set_halign(Gtk.Align.CENTER)
        self.image.set_valign(Gtk.Align.CENTER)
        self.scroller.add_with_viewport(self.image)
        root.pack_start(self.scroller, True, True, 0)

        self.status = Gtk.Label(label="Open a picture to get started", xalign=0)
        self.status.get_style_context().add_class("photo-status")
        root.pack_end(self.status, False, False, 0)
        self.connect("key-press-event", self._key_press)
        self.connect("delete-event", self._before_close)

        if initial_path:
            self.open_path(Path(initial_path))

    @staticmethod
    def _add_button(toolbar: Gtk.Box, icon: str, tooltip: str, callback) -> None:
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        button.set_tooltip_text(tooltip)
        button.get_style_context().add_class("photo-button")
        button.connect("clicked", lambda *_: callback())
        toolbar.pack_start(button, False, False, 0)

    def open_dialog(self, *_args) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Open picture", parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Open", Gtk.ResponseType.OK)
        dialog.set_select_multiple(False)
        image_filter = Gtk.FileFilter()
        image_filter.set_name("Pictures")
        image_filter.add_mime_type("image/*")
        for extension in IMAGE_EXTENSIONS:
            image_filter.add_pattern("*" + extension)
        dialog.add_filter(image_filter)
        all_filter = Gtk.FileFilter()
        all_filter.set_name("All files")
        all_filter.add_pattern("*")
        dialog.add_filter(all_filter)
        if self.current_path:
            dialog.set_current_folder(str(self.current_path.parent))
        response = dialog.run()
        filename = dialog.get_filename() if response == Gtk.ResponseType.OK else None
        dialog.destroy()
        if filename:
            self.open_path(Path(filename))

    def open_path(self, path: Path) -> None:
        try:
            candidate = path.expanduser().resolve(strict=True)
            if candidate.is_dir():
                files = image_files(candidate)
                if not files:
                    self._show_error("No pictures found", f"No supported images were found in:\n{candidate}")
                    return
                self.files = files
                self._load_image(self.files[0])
                return
            if not candidate.is_file() or candidate.suffix.lower() not in IMAGE_EXTENSIONS:
                self._show_error("Unsupported picture", f"This file is not a supported picture:\n{candidate}")
                return
            files = image_files(candidate.parent)
            self.files = files or [candidate]
            self._load_image(candidate)
        except OSError as error:
            self._show_error("Cannot open picture", str(error))

    def _load_image(self, path: Path) -> None:
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(path))
            if hasattr(pixbuf, "apply_embedded_orientation"):
                pixbuf = pixbuf.apply_embedded_orientation()
            if pixbuf is None:
                raise RuntimeError("The image decoder returned no image.")
        except (GLib.Error, OSError, RuntimeError) as error:
            self._show_error("Picture could not be decoded", str(error))
            return
        self.current_path = path
        self.original_pixbuf = pixbuf
        self.rotation = 0
        self.zoom = 1.0
        self._render_image()
        self.set_title(f"{path.name} - Photos")
        self.status.set_text(
            f"{path.name}    •    {pixbuf.get_width()} × {pixbuf.get_height()}    •    "
            f"{self._current_index() + 1} of {len(self.files)}"
        )

    def _current_index(self) -> int:
        if self.current_path is None:
            return 0
        try:
            return self.files.index(self.current_path)
        except ValueError:
            return 0

    def _render_image(self) -> None:
        if self.original_pixbuf is None:
            return
        pixbuf = self.original_pixbuf
        for _ in range(self.rotation % 4):
            pixbuf = pixbuf.rotate_simple(GdkPixbuf.PixbufRotation.CLOCKWISE)
        width = max(1, int(pixbuf.get_width() * self.zoom))
        height = max(1, int(pixbuf.get_height() * self.zoom))
        if (width, height) != (pixbuf.get_width(), pixbuf.get_height()):
            rendered = pixbuf.scale_simple(
                width, height, GdkPixbuf.InterpType.BILINEAR
            )
            if rendered is not None:
                pixbuf = rendered
        self.image.set_from_pixbuf(pixbuf)
        self.zoom_label.set_text(f"{self.zoom * 100:.0f}%")
        self.image.show()

    def adjust_zoom(self, factor: float) -> None:
        if self.original_pixbuf is None:
            return
        self.zoom = max(0.05, min(8.0, self.zoom * factor))
        self._render_image()

    def fit_image(self, *_args) -> None:
        if self.original_pixbuf is None:
            return
        allocation = self.scroller.get_allocation()
        available_width = max(100, allocation.width - 32)
        available_height = max(100, allocation.height - 32)
        pixbuf = self.original_pixbuf
        width, height = pixbuf.get_width(), pixbuf.get_height()
        if self.rotation % 2:
            width, height = height, width
        self.zoom = min(
            1.0,
            available_width / max(1, width),
            available_height / max(1, height),
        )
        self._render_image()

    def rotate(self, direction: int) -> None:
        if self.original_pixbuf is None:
            return
        self.rotation = (self.rotation + direction) % 4
        self._render_image()

    def previous_image(self) -> None:
        if not self.files:
            return
        self._load_image(self.files[(self._current_index() - 1) % len(self.files)])

    def next_image(self) -> None:
        if not self.files:
            return
        self._load_image(self.files[(self._current_index() + 1) % len(self.files)])

    def toggle_slideshow(self) -> None:
        if self.slideshow_source:
            GLib.source_remove(self.slideshow_source)
            self.slideshow_source = 0
            self.slideshow_button.set_label("Slideshow")
            self.status.set_text("Slideshow stopped")
        else:
            if len(self.files) < 2:
                self.status.set_text("Open a folder containing more than one picture to start a slideshow.")
                return
            self.slideshow_source = GLib.timeout_add_seconds(3, self._slideshow_tick)
            self.slideshow_button.set_label("Stop slideshow")
            self.status.set_text("Slideshow running • 3 seconds per picture")

    def _slideshow_tick(self) -> bool:
        if not self.slideshow_source:
            return GLib.SOURCE_REMOVE
        self.next_image()
        return GLib.SOURCE_CONTINUE

    def toggle_fullscreen(self, *_args) -> None:
        self.fullscreen_mode = not self.fullscreen_mode
        self.fullscreen() if self.fullscreen_mode else self.unfullscreen()

    def show_properties(self) -> None:
        if self.current_path is None:
            return
        try:
            info = self.current_path.stat()
            text = (
                f"Name: {self.current_path.name}\n"
                f"Location: {self.current_path.parent}\n"
                f"Dimensions: {self.original_pixbuf.get_width()} × {self.original_pixbuf.get_height()}\n"
                f"File size: {info.st_size:,} bytes\n"
                f"Modified: {time.ctime(info.st_mtime)}"
            )
            dialog = Gtk.MessageDialog(
                transient_for=self, modal=True,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.CLOSE, text="Picture information",
            )
            dialog.format_secondary_text(text)
            dialog.run()
            dialog.destroy()
        except OSError as error:
            self._show_error("Picture information unavailable", str(error))

    def _key_press(self, _widget, event):
        key = Gdk.keyval_name(event.keyval) or ""
        control = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if control and key.lower() == "o":
            self.open_dialog()
            return True
        if key == "Left":
            self.previous_image()
            return True
        if key == "Right":
            self.next_image()
            return True
        if key in ("plus", "equal", "KP_Add"):
            self.adjust_zoom(1.25)
            return True
        if key in ("minus", "KP_Subtract"):
            self.adjust_zoom(0.8)
            return True
        if key in ("0", "KP_0"):
            self.fit_image()
            return True
        if key == "space":
            self.toggle_slideshow()
            return True
        if key == "F11":
            self.toggle_fullscreen()
            return True
        if key == "Escape" and self.fullscreen_mode:
            self.toggle_fullscreen()
            return True
        if key in ("i", "I"):
            self.show_properties()
            return True
        return False

    def _before_close(self, *_args):
        if self.slideshow_source:
            GLib.source_remove(self.slideshow_source)
            self.slideshow_source = 0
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
    initial = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    window = PhotoViewerWindow(str(initial) if initial else None)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    if window.original_pixbuf is not None:
        GLib.idle_add(window.fit_image)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
