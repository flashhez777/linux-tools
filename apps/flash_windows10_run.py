#!/usr/bin/env python3
"""FLASH Windows 10-style Run dialog; launches argv without a shell."""
# FLASH_WINDOWS10_RUN_DIALOG_V1
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys


def parse_command_line(value: str) -> list[str]:
    expanded = os.path.expandvars(os.path.expanduser(value.strip()))
    if not expanded:
        raise ValueError("Type an application, path, or URL.")
    try:
        argv = shlex.split(expanded, posix=True)
    except ValueError as exc:
        raise ValueError(f"Check the quotation marks: {exc}") from exc
    if not argv:
        raise ValueError("Type an application, path, or URL.")
    return argv


def build_launch_command(value: str, which=shutil.which, exists=os.path.exists) -> list[str]:
    argv = parse_command_line(value)
    first = argv[0]
    is_uri = bool(re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", first)) or first.startswith("mailto:")
    is_path = exists(first) or first.startswith(("/", "./", "../", "~"))
    if is_uri or is_path:
        opener = which("xdg-open")
        if not opener:
            raise FileNotFoundError("xdg-open is not installed")
        return [opener, *argv]
    return argv


def history_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
    return base / "flash-windows10" / "run-history.json"


def load_history(path: Path | None = None) -> list[str]:
    target = path or history_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [item for item in data if isinstance(item, str)][:12]
    except (OSError, ValueError):
        pass
    return []


def save_history(value: str, path: Path | None = None) -> None:
    target = path or history_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    history = [item for item in load_history(target) if item != value]
    history.insert(0, value)
    temporary = target.with_name(target.name + f".tmp-{os.getpid()}")
    temporary.write_text(json.dumps(history[:12], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, target)


def launch(value: str) -> subprocess.Popen:
    command = build_launch_command(value)
    return subprocess.Popen(command, start_new_session=True, close_fds=True)


def main() -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception as exc:
        print(f"FLASH Run requires GTK 3 Python bindings: {exc}", file=sys.stderr)
        return 2

    css = b"""
    window { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
    .run-title { font-size: 18px; font-weight: 600; }
    .run-entry { background: #ffffff; border: 1px solid #8a969f; border-radius: 0; padding: 8px; }
    button { border-radius: 0; padding: 6px 16px; }
    button:default { background: #0078d7; color: #ffffff; }
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    window = Gtk.Window(title="Run")
    window.set_default_size(560, 190)
    window.set_position(Gtk.WindowPosition.CENTER)
    window.set_resizable(False)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    outer.set_margin_start(20)
    outer.set_margin_end(20)
    outer.set_margin_top(18)
    outer.set_margin_bottom(16)

    heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    icon = Gtk.Image.new_from_icon_name("system-run", Gtk.IconSize.DIALOG)
    heading.pack_start(icon, False, False, 0)
    labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    title = Gtk.Label(label="Open")
    title.set_xalign(0)
    title.get_style_context().add_class("run-title")
    prompt = Gtk.Label(label="Type the name of a program, folder, document, or Internet resource.")
    prompt.set_xalign(0)
    prompt.set_line_wrap(True)
    labels.pack_start(title, False, False, 0)
    labels.pack_start(prompt, False, False, 0)
    heading.pack_start(labels, True, True, 0)
    outer.pack_start(heading, False, False, 0)

    entry = Gtk.Entry()
    entry.set_placeholder_text("For example: explorer, xfce4-settings-manager, ~/Downloads")
    entry.get_style_context().add_class("run-entry")
    outer.pack_start(entry, False, False, 0)

    footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    status = Gtk.Label(label="")
    status.set_xalign(0)
    footer.pack_start(status, True, True, 0)
    cancel = Gtk.Button(label="Cancel")
    run_button = Gtk.Button(label="OK")
    run_button.set_can_default(True)
    footer.pack_end(run_button, False, False, 0)
    footer.pack_end(cancel, False, False, 0)
    outer.pack_start(footer, False, False, 0)

    def run_command(*_args):
        value = entry.get_text().strip()
        try:
            process = launch(value)
            save_history(value)
            window.destroy()
        except (ValueError, FileNotFoundError, OSError) as exc:
            status.set_text(str(exc))

    run_button.connect("clicked", run_command)
    entry.connect("activate", run_command)
    cancel.connect("clicked", lambda *_: window.destroy())
    window.connect("destroy", Gtk.main_quit)
    window.add(outer)
    window.show_all()
    entry.grab_focus()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
