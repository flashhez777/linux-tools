#!/usr/bin/env python3
"""FLASH Windows 10-style Snipping Tool front-end for native Linux capture tools."""
# FLASH_WINDOWS10_SNIPPING_TOOL_V1
from __future__ import annotations

import shutil
import subprocess
import sys


def build_capture_command(
    executable: str,
    mode: str,
    delay: int = 0,
    clipboard: bool = False,
) -> list[str]:
    if mode not in {"region", "window", "screen"}:
        raise ValueError("Capture mode must be region, window, or screen.")
    if not isinstance(delay, int) or delay < 0 or delay > 30:
        raise ValueError("Delay must be between 0 and 30 seconds.")

    name = executable.rsplit("/", 1)[-1]
    command = [executable]
    if name == "xfce4-screenshooter":
        command.append({"region": "--region", "window": "--window", "screen": "--fullscreen"}[mode])
        if delay:
            command.extend(["--delay", str(delay)])
        if clipboard:
            command.append("--clipboard")
    elif name == "spectacle":
        command.append({"region": "--region", "window": "--activewindow", "screen": "--fullscreen"}[mode])
        if delay:
            command.extend(["--delay", str(delay)])
        if clipboard:
            command.append("--clipboard")
    elif name == "gnome-screenshot":
        if mode == "region":
            command.append("--area")
        elif mode == "window":
            command.append("--window")
        # Full-screen capture is gnome-screenshot's default. Do not write to a
        # fixed /tmp path that could overwrite an earlier capture.
        if delay:
            command.extend(["--delay", str(delay)])
        if clipboard:
            command.append("--clipboard")
    elif name == "flameshot":
        if mode != "region":
            raise ValueError("Flameshot provides region capture in this integration.")
        command.extend(["gui"])
    else:
        raise ValueError(f"Unsupported screenshot backend: {name}")
    return command


def detect_backend(which=shutil.which) -> tuple[str, str] | None:
    for name in ("xfce4-screenshooter", "spectacle", "gnome-screenshot", "flameshot"):
        resolved = which(name)
        if resolved:
            return name, resolved
    return None


def main() -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception as exc:
        print(f"FLASH Snipping Tool requires GTK 3 Python bindings: {exc}", file=sys.stderr)
        return 2

    backend = detect_backend()
    css = b"""
    window { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
    .snip-title { font-size: 20px; font-weight: 600; }
    .snip-card { background: #ffffff; border: 1px solid #d0d5da; padding: 14px; }
    button { border-radius: 0; padding: 7px 14px; }
    button:default { background: #0078d7; color: #ffffff; }
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    window = Gtk.Window(title="Snipping Tool")
    window.set_default_size(540, 360)
    window.set_position(Gtk.WindowPosition.CENTER)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    outer.set_margin_start(20)
    outer.set_margin_end(20)
    outer.set_margin_top(18)
    outer.set_margin_bottom(18)

    title = Gtk.Label(label="Snipping Tool")
    title.set_xalign(0)
    title.get_style_context().add_class("snip-title")
    outer.pack_start(title, False, False, 0)
    hint = Gtk.Label(label="Capture a region, window, or the full screen with the native screenshot backend.")
    hint.set_xalign(0)
    hint.set_line_wrap(True)
    outer.pack_start(hint, False, False, 0)

    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    card.get_style_context().add_class("snip-card")
    mode = Gtk.ComboBoxText()
    mode.append("region", "Rectangular snip")
    mode.append("window", "Window snip")
    mode.append("screen", "Full-screen snip")
    mode.set_active_id("region")
    card.pack_start(Gtk.Label(label="Snip mode", xalign=0), False, False, 0)
    card.pack_start(mode, False, False, 0)

    delay_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    delay_row.pack_start(Gtk.Label(label="Delay (seconds)", xalign=0), True, True, 0)
    delay = Gtk.SpinButton.new_with_range(0, 30, 1)
    delay.set_value(0)
    delay_row.pack_end(delay, False, False, 0)
    card.pack_start(delay_row, False, False, 0)

    clipboard = Gtk.CheckButton(label="Copy capture to clipboard")
    card.pack_start(clipboard, False, False, 0)
    outer.pack_start(card, True, True, 0)

    status = Gtk.Label(label=f"Capture backend: {backend[0]}" if backend else "No supported screenshot application is installed.")
    status.set_xalign(0)
    outer.pack_start(status, False, False, 0)

    buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    close_button = Gtk.Button(label="Close")
    capture_button = Gtk.Button(label="New")
    capture_button.set_can_default(True)
    capture_button.set_sensitive(backend is not None)
    buttons.pack_end(capture_button, False, False, 0)
    buttons.pack_end(close_button, False, False, 0)
    outer.pack_start(buttons, False, False, 0)

    def capture(*_args):
        if not backend:
            status.set_text("Install xfce4-screenshooter, spectacle, gnome-screenshot, or flameshot.")
            return
        try:
            command = build_capture_command(
                backend[1],
                mode.get_active_id() or "region",
                int(delay.get_value_as_int()),
                clipboard.get_active(),
            )
            window.hide()
            subprocess.Popen(command, start_new_session=True, close_fds=True)
            window.destroy()
        except (OSError, ValueError) as exc:
            status.set_text(str(exc))
            window.show_all()

    capture_button.connect("clicked", capture)
    close_button.connect("clicked", lambda *_: window.destroy())
    window.connect("destroy", Gtk.main_quit)
    window.add(outer)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
