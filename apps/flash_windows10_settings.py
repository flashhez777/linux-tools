#!/usr/bin/env python3
"""FLASH Windows 10-style Settings hub for Linux desktops."""
# FLASH_WINDOWS10_SETTINGS_CENTER_V1
from __future__ import annotations

import shutil
import subprocess
import sys


CATEGORIES = [
    {
        "id": "system",
        "name": "System",
        "summary": "Display, sound, notifications, power and device information.",
        "actions": [
            {"label": "Display", "detail": "Resolution, refresh rate and monitor layout", "command": "xfce4-display-settings"},
            {"label": "Sound", "detail": "Output devices, input devices and volume", "command": "pavucontrol"},
            {"label": "Notifications", "detail": "Desktop notification behavior", "command": "xfce4-notifyd-config"},
            {"label": "Power", "detail": "Power manager and laptop behavior", "command": "xfce4-power-manager-settings"},
            {"label": "About this PC", "detail": "Linux distribution, kernel and hardware", "command": "winver"},
        ],
    },
    {
        "id": "devices",
        "name": "Devices",
        "summary": "Bluetooth, mouse, keyboard, printers and connected hardware.",
        "actions": [
            {"label": "Bluetooth", "detail": "Pair and manage Bluetooth devices", "command": "blueman-manager"},
            {"label": "Mouse and touchpad", "detail": "Pointer speed, acceleration and touchpad", "command": "xfce4-mouse-settings"},
            {"label": "Keyboard", "detail": "Keyboard layout and shortcuts", "command": "xfce4-keyboard-settings"},
            {"label": "Printers", "detail": "Printer queue and device setup", "command": "system-config-printer"},
        ],
    },
    {
        "id": "network",
        "name": "Network & Internet",
        "summary": "Wi-Fi, wired networks, VPN profiles and Bluetooth networking.",
        "actions": [
            {"label": "Network connections", "detail": "Manage NetworkManager connections", "command": "nm-connection-editor"},
            {"label": "Network status", "detail": "Open the network settings panel", "command": "xfce4-settings-manager"},
        ],
    },
    {
        "id": "personalization",
        "name": "Personalization",
        "summary": "Windows-style colors, wallpaper, icons, cursor and window behavior.",
        "actions": [
            {"label": "Colors and appearance", "detail": "GTK theme, fonts and controls", "command": "xfce4-appearance-settings"},
            {"label": "Background", "detail": "Desktop wallpaper and desktop icons", "command": "xfdesktop-settings"},
            {"label": "Window decorations", "detail": "Titlebars, buttons, focus and snapping", "command": "xfwm4-settings"},
            {"label": "Desktop effects", "detail": "Compositor and window effects", "command": "xfwm4-tweaks-settings"},
        ],
    },
    {
        "id": "apps",
        "name": "Apps",
        "summary": "Default applications, file associations and session startup.",
        "actions": [
            {"label": "Default apps", "detail": "Preferred browser, mail and file manager", "command": "exo-preferred-applications"},
            {"label": "Startup apps", "detail": "Applications launched when you sign in", "command": "xfce4-session-settings"},
            {"label": "File Explorer", "detail": "Open the FLASH Windows 10 file manager", "command": "flash-explorer"},
            {"label": "Task Manager", "detail": "Processes, CPU, memory and services", "command": "flash-task-manager"},
        ],
    },
    {
        "id": "accounts",
        "name": "Accounts",
        "summary": "User and session management provided by the host distribution.",
        "actions": [
            {"label": "Session and login", "detail": "Session startup and saved sessions", "command": "xfce4-session-settings"},
            {"label": "User accounts", "detail": "Open the distribution account manager when installed", "command": "users-admin"},
        ],
    },
    {
        "id": "time-language",
        "name": "Time & Language",
        "summary": "Keyboard layouts, language preferences and regional settings.",
        "actions": [
            {"label": "Keyboard layouts", "detail": "Input methods and keyboard layout", "command": "xfce4-keyboard-settings"},
            {"label": "Regional preferences", "detail": "Open the system settings manager", "command": "xfce4-settings-manager"},
        ],
    },
    {
        "id": "gaming",
        "name": "Gaming",
        "summary": "Game launchers and host gaming controls, when installed.",
        "actions": [
            {"label": "Steam", "detail": "Game library and controller configuration", "command": "steam"},
            {"label": "Game performance", "detail": "FLASH hardware and gaming controls", "command": "flash-windows-gaming-kali-ui"},
        ],
    },
    {
        "id": "accessibility",
        "name": "Accessibility",
        "summary": "Magnification, keyboard, pointer and assistive settings.",
        "actions": [
            {"label": "Accessibility settings", "detail": "Open the desktop settings manager", "command": "xfce4-settings-manager"},
            {"label": "Mouse settings", "detail": "Pointer size, speed and touchpad behavior", "command": "xfce4-mouse-settings"},
            {"label": "Keyboard settings", "detail": "Keyboard repeat, layout and accessibility", "command": "xfce4-keyboard-settings"},
        ],
    },
    {
        "id": "privacy-security",
        "name": "Privacy & Security",
        "summary": "Firewall, session lock and notification privacy.",
        "actions": [
            {"label": "Firewall", "detail": "Open the graphical firewall manager when installed", "command": "gufw"},
            {"label": "Lock screen", "detail": "Lock the current desktop session", "command": "xflock4"},
            {"label": "Notifications", "detail": "Configure desktop notification visibility", "command": "xfce4-notifyd-config"},
        ],
    },
    {
        "id": "update-security",
        "name": "Update & Security",
        "summary": "Use the package manager supplied by the Linux distribution.",
        "actions": [
            {"label": "Package manager", "detail": "Review and install distribution packages", "command": "synaptic"},
            {"label": "Software sources", "detail": "Manage configured APT repositories", "command": "software-properties-gtk"},
        ],
    },
    {
        "id": "about",
        "name": "About",
        "summary": "FLASH Windows 10 Experience running on a real Linux system.",
        "actions": [
            {"label": "About this PC", "detail": "Distribution, kernel, architecture and desktop", "command": "winver"},
            {"label": "Settings manager", "detail": "All available native desktop settings", "command": "xfce4-settings-manager"},
        ],
    },
]


def resolve_action(action: dict, which=shutil.which) -> list[str] | None:
    executable = which(action["command"])
    if not executable:
        return None
    return [executable, *action.get("args", [])]


def launch_action(action: dict) -> None:
    command = resolve_action(action)
    if command is None:
        raise FileNotFoundError(f"{action['command']} is not installed")
    subprocess.Popen(command, start_new_session=True, close_fds=True)


def main() -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception as exc:
        print(f"FLASH Settings requires GTK 3 Python bindings: {exc}", file=sys.stderr)
        return 2

    css = b"""
    window { background: #f3f3f3; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
    .settings-sidebar { background: #e9edf2; border-right: 1px solid #d0d5da; }
    .settings-category { border: 0; border-radius: 0; padding: 10px 12px; text-align: left; }
    .settings-category:checked { background: #d8ebfa; border-left: 3px solid #0078d7; }
    .settings-card { background: #ffffff; border: 1px solid #d7dce1; padding: 14px; }
    .settings-action { background: #ffffff; border: 1px solid #d0d5da; border-radius: 0; padding: 10px 14px; }
    .settings-action:hover { background: #eaf5fc; border-color: #0078d7; }
    .settings-action:disabled { color: #8a929a; }
    .settings-title { font-size: 22px; font-weight: 600; }
    .settings-subtitle { color: #58636f; }
    """

    provider = Gtk.CssProvider()
    provider.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    window = Gtk.Window(title="Settings")
    window.set_default_size(1020, 680)
    window.set_position(Gtk.WindowPosition.CENTER)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    header.set_margin_start(22)
    header.set_margin_end(22)
    header.set_margin_top(18)
    header.set_margin_bottom(14)
    heading = Gtk.Label(label="Settings")
    heading.set_xalign(0)
    heading.get_style_context().add_class("settings-title")
    header.pack_start(heading, True, True, 0)
    subtitle = Gtk.Label(label="FLASH Windows 10 Experience")
    subtitle.get_style_context().add_class("settings-subtitle")
    header.pack_end(subtitle, False, False, 0)
    outer.pack_start(header, False, False, 0)

    content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    sidebar.set_size_request(230, -1)
    sidebar.get_style_context().add_class("settings-sidebar")
    sidebar.set_margin_bottom(0)
    stack = Gtk.Stack()
    stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
    stack.set_transition_duration(100)
    content.pack_start(sidebar, False, False, 0)
    content.pack_start(stack, True, True, 0)
    outer.pack_start(content, True, True, 0)

    def show_error(message: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.CLOSE,
            text="Settings component unavailable",
        )
        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()

    buttons = []
    for category in CATEGORIES:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.set_margin_start(26)
        page.set_margin_end(26)
        page.set_margin_top(24)
        page.set_margin_bottom(24)
        title = Gtk.Label(label=category["name"])
        title.set_xalign(0)
        title.get_style_context().add_class("settings-title")
        page.pack_start(title, False, False, 0)
        summary = Gtk.Label(label=category["summary"])
        summary.set_xalign(0)
        summary.set_line_wrap(True)
        summary.get_style_context().add_class("settings-subtitle")
        page.pack_start(summary, False, False, 0)
        for action in category["actions"]:
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            row.get_style_context().add_class("settings-card")
            label = Gtk.Button(label=action["label"])
            label.set_relief(Gtk.ReliefStyle.NONE)
            label.get_style_context().add_class("settings-action")
            detail = Gtk.Label(label=action["detail"])
            detail.set_xalign(0)
            detail.get_style_context().add_class("settings-subtitle")
            command = resolve_action(action)
            label.set_sensitive(command is not None)
            label.set_tooltip_text(
                action["command"] if command else f"Not installed: {action['command']}"
            )
            label.connect(
                "clicked",
                lambda _button, selected=action: (
                    launch_action(selected)
                    if resolve_action(selected)
                    else show_error(f"Install the '{selected['command']}' package to use this control.")
                ),
            )
            row.pack_start(label, False, False, 0)
            row.pack_start(detail, False, False, 0)
            page.pack_start(row, False, False, 0)
        page.pack_start(Gtk.Box(), True, True, 0)
        stack.add_titled(page, category["id"], category["name"])

        button = Gtk.RadioButton.new_with_label_from_widget(buttons[0] if buttons else None, category["name"])
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.get_style_context().add_class("settings-category")
        button.connect("toggled", lambda item, key=category["id"]: stack.set_visible_child_name(key) if item.get_active() else None)
        sidebar.pack_start(button, False, False, 0)
        buttons.append(button)

    if buttons:
        buttons[0].set_active(True)

    footer = Gtk.Label(label="Settings are provided by your Linux desktop. FLASH does not replace system services or bypass package permissions.")
    footer.set_xalign(0)
    footer.set_line_wrap(True)
    footer.set_margin_start(18)
    footer.set_margin_end(18)
    footer.set_margin_top(9)
    footer.set_margin_bottom(12)
    footer.get_style_context().add_class("settings-subtitle")
    outer.pack_end(footer, False, False, 0)

    window.add(outer)
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
