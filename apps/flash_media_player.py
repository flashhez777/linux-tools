#!/usr/bin/env python3
"""FLASH Windows 10 Movies & TV-style audio/video player."""
# FLASH_WINDOWS10_MEDIA_PLAYER_V1
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gdk, GLib, Gst, Gtk, Pango

Gst.init(None)

MEDIA_EXTENSIONS = {
    ".mp4", ".m4v", ".mkv", ".mov", ".avi", ".wmv", ".webm",
    ".mpg", ".mpeg", ".m2v", ".ts", ".mts", ".m2ts", ".3gp",
    ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".oga",
    ".opus", ".wma", ".aiff", ".ape",
}

CSS = """
window { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.media-toolbar { background: #ffffff; border-bottom: 1px solid #d5d5d5; padding: 8px; }
.media-canvas { background: #15191e; }
.media-playlist { background: #ffffff; border-left: 1px solid #d5d5d5; }
.media-playlist row { padding: 6px 8px; }
.media-playlist row:selected { background: #cde8ff; color: #1f1f1f; }
.media-primary { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 6px 13px; }
.media-status { background: #f3f3f3; border-top: 1px solid #d5d5d5; padding: 6px 10px; color: #505b65; }
scale trough { min-height: 5px; background: #d7dce1; }
scale highlight { background: #0078d7; }
scale slider { background: #ffffff; border: 1px solid #0078d7; min-width: 13px; min-height: 13px; }
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def format_time(nanoseconds: int) -> str:
    seconds = max(0, int(nanoseconds / Gst.SECOND))
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class MediaPlayerWindow(Gtk.Window):
    """GTK-integrated GStreamer player with playlist and transport controls."""

    def __init__(self, initial_files: list[str] | None = None):
        super().__init__(title="Windows Media Player")
        self.set_default_size(1200, 760)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("applications-multimedia")
        install_css()

        self.playlist: list[Path] = []
        self.current_index = -1
        self.duration = 0
        self.seeking = False
        self.is_playing = False
        self.is_fullscreen = False
        self.position_timer = 0
        self.pipeline = Gst.ElementFactory.make("playbin", "flash-player")
        if self.pipeline is None:
            raise RuntimeError("GStreamer playbin is unavailable. Install gstreamer1.0-plugins-base.")
        self.pipeline.set_property("volume", 0.75)
        self.video_sink_name = "none"
        self.video_widget: Gtk.Widget | None = None
        self._configure_video_sink()

        self.bus = self.pipeline.get_bus()
        self.bus.add_signal_watch()
        self.bus.connect("message", self._on_bus_message)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        toolbar.get_style_context().add_class("media-toolbar")
        root.pack_start(toolbar, False, False, 0)
        open_button = Gtk.Button.new_from_icon_name("document-open", Gtk.IconSize.BUTTON)
        open_button.set_tooltip_text("Open media")
        open_button.connect("clicked", lambda *_: self.open_dialog())
        toolbar.pack_start(open_button, False, False, 0)
        self.window_title = Gtk.Label(label="Windows Media Player", xalign=0)
        self.window_title.get_style_context().add_class("media-title")
        self.window_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.window_title.set_hexpand(True)
        toolbar.pack_start(self.window_title, True, True, 8)
        self.playlist_toggle = Gtk.ToggleButton(label="Playlist")
        self.playlist_toggle.set_active(True)
        toolbar.pack_end(self.playlist_toggle, False, False, 0)

        body = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        root.pack_start(body, True, True, 0)
        video_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        video_box.get_style_context().add_class("media-canvas")
        self.video_area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.video_area.get_style_context().add_class("media-canvas")
        if self.video_widget is not None:
            self.video_area.pack_start(self.video_widget, True, True, 0)
        else:
            placeholder = Gtk.Label(label="FLASH MEDIA PLAYER")
            placeholder.set_markup("<span foreground='#B8C6D4' size='xx-large'>FLASH MEDIA PLAYER</span>")
            self.video_area.pack_start(placeholder, True, True, 0)
        body.pack1(self.video_area, True, False)

        playlist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        playlist_box.set_size_request(270, -1)
        playlist_box.get_style_context().add_class("media-playlist")
        playlist_title = Gtk.Label(label="Now playing", xalign=0)
        playlist_title.set_margin_start(12)
        playlist_title.set_margin_top(12)
        playlist_title.set_margin_bottom(8)
        playlist_box.pack_start(playlist_title, False, False, 0)
        self.playlist_model = Gtk.ListStore(str, str)
        self.playlist_tree = Gtk.TreeView(model=self.playlist_model)
        self.playlist_tree.set_headers_visible(False)
        renderer = Gtk.CellRendererText()
        renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
        column = Gtk.TreeViewColumn("Title", renderer, text=0)
        self.playlist_tree.append_column(column)
        self.playlist_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        self.playlist_tree.connect("row-activated", self._playlist_activated)
        playlist_scroll = Gtk.ScrolledWindow()
        playlist_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        playlist_scroll.add(self.playlist_tree)
        playlist_box.pack_start(playlist_scroll, True, True, 0)
        body.pack2(playlist_box, False, False)
        self.playlist_toggle.connect("toggled", self._toggle_playlist)
        self._toggle_playlist(self.playlist_toggle)

        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        controls.set_margin_start(12)
        controls.set_margin_end(12)
        controls.set_margin_top(7)
        controls.set_margin_bottom(5)
        root.pack_start(controls, False, False, 0)

        seek_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.elapsed_label = Gtk.Label(label="0:00")
        self.progress = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1000, 1)
        self.progress.set_draw_value(False)
        self.progress.set_hexpand(True)
        self.progress.connect("button-press-event", self._seek_started)
        self.progress.connect("button-release-event", self._seek_finished)
        self.progress.connect("key-release-event", self._seek_finished)
        self.total_label = Gtk.Label(label="0:00")
        seek_row.pack_start(self.elapsed_label, False, False, 0)
        seek_row.pack_start(self.progress, True, True, 0)
        seek_row.pack_start(self.total_label, False, False, 0)
        controls.pack_start(seek_row, False, False, 0)

        transport = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        transport.set_halign(Gtk.Align.CENTER)
        self.previous_button = self._transport_button("media-skip-backward", "Previous")
        self.previous_button.connect("clicked", lambda *_: self.previous_track())
        self.stop_button = self._transport_button("media-playback-stop", "Stop")
        self.stop_button.connect("clicked", lambda *_: self.stop())
        self.play_button = self._transport_button("media-playback-start", "Play")
        self.play_button.get_style_context().add_class("media-primary")
        self.play_button.connect("clicked", lambda *_: self.toggle_play())
        self.next_button = self._transport_button("media-skip-forward", "Next")
        self.next_button.connect("clicked", lambda *_: self.next_track())
        for widget in (
            self.previous_button, self.stop_button, self.play_button, self.next_button
        ):
            transport.pack_start(widget, False, False, 0)

        volume_icon = Gtk.Image.new_from_icon_name("audio-volume-high", Gtk.IconSize.BUTTON)
        transport.pack_start(volume_icon, False, False, 8)
        self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.volume.set_value(75)
        self.volume.set_draw_value(False)
        self.volume.set_size_request(105, -1)
        self.volume.connect("value-changed", self._volume_changed)
        transport.pack_start(self.volume, False, False, 0)
        controls.pack_start(transport, False, False, 0)

        self.status = Gtk.Label(label="Open a video or audio file", xalign=0)
        self.status.get_style_context().add_class("media-status")
        root.pack_end(self.status, False, False, 0)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._shutdown)
        self.position_timer = GLib.timeout_add(250, self._update_position)

        if initial_files:
            self.add_files(initial_files)
            if self.playlist:
                self.load_index(0, autoplay=True)

    def _configure_video_sink(self) -> None:
        sink = Gst.ElementFactory.make("gtksink", "flash-video-sink")
        if sink is not None:
            try:
                self.pipeline.set_property("video-sink", sink)
                self.video_widget = sink.get_property("widget")
                self.video_sink_name = "gtksink"
                return
            except (TypeError, AttributeError, GLib.Error):
                pass
        fallback = Gst.ElementFactory.make("autovideosink", "flash-video-sink")
        if fallback is not None:
            self.pipeline.set_property("video-sink", fallback)
            self.video_sink_name = "autovideosink"
        else:
            self.video_sink_name = "audio-only"

    @staticmethod
    def _transport_button(icon: str, tooltip: str) -> Gtk.Button:
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        button.set_tooltip_text(tooltip)
        return button

    def _toggle_playlist(self, button) -> None:
        parent = self.playlist_tree.get_parent()
        if parent is not None:
            container = parent.get_parent()
            paned = container.get_parent() if container else None
            if isinstance(paned, Gtk.Paned):
                if button.get_active():
                    paned.set_position(max(500, paned.get_allocated_width() - 280))
                    container.show_all()
                else:
                    paned.set_position(max(500, paned.get_allocated_width()))
                    container.hide()

    def open_dialog(self) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Open media", parent=self, action=Gtk.FileChooserAction.OPEN
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Open", Gtk.ResponseType.OK)
        dialog.set_select_multiple(True)
        media_filter = Gtk.FileFilter()
        media_filter.set_name("Video and audio")
        media_filter.add_mime_type("video/*")
        media_filter.add_mime_type("audio/*")
        for extension in MEDIA_EXTENSIONS:
            media_filter.add_pattern("*" + extension)
        dialog.add_filter(media_filter)
        all_filter = Gtk.FileFilter()
        all_filter.set_name("All files")
        all_filter.add_pattern("*")
        dialog.add_filter(all_filter)
        response = dialog.run()
        filenames = dialog.get_filenames() if response == Gtk.ResponseType.OK else []
        dialog.destroy()
        if filenames:
            self.add_files(filenames)
            self.load_index(max(0, len(self.playlist) - len(filenames)), autoplay=True)

    def add_files(self, filenames: list[str]) -> None:
        for filename in filenames:
            path = Path(filename).expanduser()
            try:
                if path.is_dir():
                    candidates = sorted(
                        child for child in path.iterdir()
                        if child.is_file() and child.suffix.lower() in MEDIA_EXTENSIONS
                    )
                    for candidate in candidates:
                        self._add_one(candidate)
                elif path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS:
                    self._add_one(path)
            except OSError as error:
                self.status.set_text(f"Could not read {path}: {error}")
        self._render_playlist()

    def _add_one(self, path: Path) -> None:
        resolved = path.resolve()
        if resolved not in self.playlist:
            self.playlist.append(resolved)

    def _render_playlist(self) -> None:
        self.playlist_model.clear()
        for path in self.playlist:
            self.playlist_model.append((path.name, str(path)))

    def _playlist_activated(self, _tree, tree_path, _column) -> None:
        iterator = self.playlist_model.get_iter(tree_path)
        path = self.playlist_model.get_value(iterator, 1)
        try:
            self.load_index(self.playlist.index(Path(path)), autoplay=True)
        except (ValueError, OSError):
            self.status.set_text("The selected media file is no longer available.")

    def load_index(self, index: int, autoplay: bool = True) -> None:
        if not self.playlist:
            return
        index %= len(self.playlist)
        path = self.playlist[index]
        if not path.is_file():
            self.status.set_text(f"Media file not found: {path}")
            return
        self.pipeline.set_state(Gst.State.NULL)
        self.current_index = index
        self.duration = 0
        self.progress.set_value(0)
        self.elapsed_label.set_text("0:00")
        self.total_label.set_text("0:00")
        self.window_title.set_text(path.name)
        self.set_title(f"{path.name} - Windows Media Player")
        self.status.set_text(f"Loading {path.name}")
        self.pipeline.set_property("uri", path.as_uri())
        try:
            selection = self.playlist_tree.get_selection()
            selection.select_path(Gtk.TreePath.new_from_indices([index]))
        except (TypeError, ValueError):
            pass
        target = Gst.State.PLAYING if autoplay else Gst.State.PAUSED
        result = self.pipeline.set_state(target)
        if result == Gst.StateChangeReturn.FAILURE:
            self.status.set_text(f"GStreamer could not open {path.name}")
            self.play_button.set_image(Gtk.Image.new_from_icon_name("media-playback-start", Gtk.IconSize.BUTTON))
            return
        self.is_playing = autoplay
        self._update_play_button()

    def toggle_play(self) -> None:
        if self.current_index < 0:
            self.open_dialog()
            return
        if self.is_playing:
            self.pipeline.set_state(Gst.State.PAUSED)
            self.is_playing = False
        else:
            self.pipeline.set_state(Gst.State.PLAYING)
            self.is_playing = True
        self._update_play_button()

    def _update_play_button(self) -> None:
        icon = "media-playback-pause" if self.is_playing else "media-playback-start"
        image = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        self.play_button.set_image(image)
        self.play_button.set_tooltip_text("Pause" if self.is_playing else "Play")

    def stop(self) -> None:
        if self.pipeline is None:
            return
        self.pipeline.set_state(Gst.State.READY)
        self.is_playing = False
        self.progress.set_value(0)
        self.elapsed_label.set_text("0:00")
        self._update_play_button()

    def next_track(self) -> None:
        if self.playlist:
            self.load_index((self.current_index + 1) % len(self.playlist), autoplay=True)

    def previous_track(self) -> None:
        if self.playlist:
            self.load_index((self.current_index - 1) % len(self.playlist), autoplay=True)

    def _volume_changed(self, scale) -> None:
        if self.pipeline is not None:
            self.pipeline.set_property("volume", max(0.0, min(1.0, scale.get_value() / 100.0)))

    def _seek_started(self, *_args):
        self.seeking = True
        return False

    def _seek_finished(self, *_args):
        if self.seeking and self.duration > 0 and self.pipeline is not None:
            fraction = max(0.0, min(1.0, self.progress.get_value() / 1000.0))
            target = int(self.duration * fraction)
            self.pipeline.seek_simple(
                Gst.Format.TIME,
                Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT,
                target,
            )
        self.seeking = False
        return False

    def _update_position(self) -> bool:
        if self.pipeline is None:
            return GLib.SOURCE_REMOVE
        if self.current_index >= 0:
            success, position = self.pipeline.query_position(Gst.Format.TIME)
            duration_success, duration = self.pipeline.query_duration(Gst.Format.TIME)
            if duration_success and duration > 0:
                self.duration = duration
                self.total_label.set_text(format_time(duration))
            if success and position >= 0:
                self.elapsed_label.set_text(format_time(position))
                if self.duration > 0 and not self.seeking:
                    self.progress.set_value(position * 1000.0 / self.duration)
        return GLib.SOURCE_CONTINUE

    def _on_bus_message(self, _bus, message) -> None:
        if message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            detail = error.message
            if debug:
                detail += f"\n{debug}"
            self.is_playing = False
            self._update_play_button()
            self.status.set_text(f"Playback error: {error.message}")
            self._show_error("Media playback failed", detail)
        elif message.type == Gst.MessageType.EOS:
            self.next_track()
        elif message.type == Gst.MessageType.STATE_CHANGED and message.src == self.pipeline:
            old, new, pending = message.parse_state_changed()
            if new == Gst.State.PLAYING:
                self.is_playing = True
                self._update_play_button()
                if self.current_index >= 0:
                    self.status.set_text(f"Playing {self.playlist[self.current_index].name}")
            elif new == Gst.State.PAUSED and not self.seeking:
                self.is_playing = False
                self._update_play_button()

    def _key_press(self, _widget, event):
        key = Gdk.keyval_name(event.keyval) or ""
        control = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if control and key.lower() == "o":
            self.open_dialog()
            return True
        if key == "space":
            self.toggle_play()
            return True
        if key == "Right":
            self.next_track()
            return True
        if key == "Left":
            self.previous_track()
            return True
        if key == "Escape" and self.is_fullscreen:
            self.unfullscreen()
            self.is_fullscreen = False
            return True
        if key == "F11":
            self.is_fullscreen = not self.is_fullscreen
            self.fullscreen() if self.is_fullscreen else self.unfullscreen()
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

    def _shutdown(self, *_args) -> None:
        if self.position_timer:
            GLib.source_remove(self.position_timer)
            self.position_timer = 0
        if self.bus:
            self.bus.remove_signal_watch()
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)


def main() -> int:
    try:
        initial = sys.argv[1:]
        player = MediaPlayerWindow(initial)
    except (RuntimeError, GLib.Error) as error:
        print(f"FLASH Media Player: {error}", file=sys.stderr)
        return 2
    player.connect("destroy", Gtk.main_quit)
    player.show_all()
    if player.video_widget is not None:
        player.video_widget.show()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
