#!/usr/bin/env python3
"""FLASH Windows 10 Task Manager-style process and performance monitor."""
# FLASH_WINDOWS10_TASK_MANAGER_V1
from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

try:
    import psutil
except ImportError as error:  # pragma: no cover - package is installed by the profile
    psutil = None
    PSUTIL_ERROR = str(error)
else:
    PSUTIL_ERROR = ""


CSS = """
window { background: #ffffff; color: #1f1f1f; font-family: 'Segoe UI', 'Noto Sans', sans-serif; }
.task-toolbar { background: #f3f3f3; border-bottom: 1px solid #d5d5d5; padding: 8px; }
.task-tabs { background: #ffffff; border-bottom: 1px solid #d9dce0; }
.task-panel { padding: 14px; }
.task-primary { background: #0078d7; color: #ffffff; border: 1px solid #006cc1; border-radius: 2px; padding: 6px 12px; }
.task-danger { background: #c42b1c; color: #ffffff; border: 1px solid #a91f14; border-radius: 2px; padding: 6px 12px; }
.task-muted { color: #59636d; }
.task-metric { font-size: 23px; font-weight: 300; color: #0078d7; }
.task-status { background: #f3f3f3; border-top: 1px solid #d9dce0; padding: 5px 10px; }
treeview { -GtkTreeView-horizontal-separator: 8; -GtkTreeView-vertical-separator: 5; }
treeview.view:selected { background: #cde8ff; color: #1f1f1f; }
progressbar trough { min-height: 16px; background: #e5e7eb; border-radius: 2px; }
progressbar progress { background: #0078d7; border-radius: 2px; }
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS.encode("utf-8"))
    screen = Gdk.Screen.get_default()
    if screen:
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def human_bytes(value: float) -> str:
    amount = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"


class TaskManagerWindow(Gtk.Window):
    """Native GTK process manager; termination is explicit and user-scoped."""

    def __init__(self):
        super().__init__(title="Task Manager")
        self.set_default_size(1120, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("utilities-system-monitor")
        install_css()

        self.process_model = Gtk.ListStore(int, str, str, str, float, str, str)
        self.details_model = Gtk.ListStore(int, str, str, str, float, str)
        self.startup_model = Gtk.ListStore(str, str, str)
        self.users_model = Gtk.ListStore(str, int, str, str)
        self.services_model = Gtk.ListStore(str, str, str)
        self._refreshing = False
        self._processes_seen = 0
        self._last_refresh = time.monotonic()
        self._cpu_history: list[float] = []

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        toolbar.get_style_context().add_class("task-toolbar")
        root.pack_start(toolbar, False, False, 0)
        self.end_button = Gtk.Button(label="End task")
        self.end_button.get_style_context().add_class("task-danger")
        self.end_button.connect("clicked", lambda *_: self.end_selected_task())
        toolbar.pack_start(self.end_button, False, False, 0)
        run_button = Gtk.Button(label="Run new task")
        run_button.connect("clicked", lambda *_: self.run_new_task())
        toolbar.pack_start(run_button, False, False, 0)
        refresh_button = Gtk.Button.new_from_icon_name("view-refresh", Gtk.IconSize.BUTTON)
        refresh_button.set_tooltip_text("Refresh")
        refresh_button.connect("clicked", lambda *_: self.refresh_all())
        toolbar.pack_end(refresh_button, False, False, 0)

        self.notebook = Gtk.Notebook()
        self.notebook.get_style_context().add_class("task-tabs")
        root.pack_start(self.notebook, True, True, 0)
        self._build_processes_tab()
        self._build_performance_tab()
        self._build_startup_tab()
        self._build_users_tab()
        self._build_details_tab()
        self._build_services_tab()

        self.status = Gtk.Label(label="Ready", xalign=0)
        self.status.get_style_context().add_class("task-status")
        root.pack_end(self.status, False, False, 0)
        self.connect("destroy", self._on_destroy)

        self.refresh_all()
        self.timer_id = GLib.timeout_add_seconds(1, self.refresh_all)

    def _append_tab(self, label: str, child: Gtk.Widget) -> None:
        self.notebook.append_page(child, Gtk.Label(label=label))

    @staticmethod
    def _scrolled(child: Gtk.Widget) -> Gtk.ScrolledWindow:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(child)
        return scroll

    @staticmethod
    def _add_text_columns(tree: Gtk.TreeView, columns: tuple[tuple[str, int, int], ...]) -> None:
        for title, index, width in columns:
            renderer = Gtk.CellRendererText()
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            column = Gtk.TreeViewColumn(title, renderer, text=index)
            column.set_resizable(True)
            if width:
                column.set_min_width(width)
            tree.append_column(column)

    def _build_processes_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.get_style_context().add_class("task-panel")
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="Processes", xalign=0)
        title.set_markup("<span size='large' weight='bold'>Processes</span>")
        header.pack_start(title, True, True, 0)
        self.process_search = Gtk.SearchEntry()
        self.process_search.set_placeholder_text("Search by name or PID")
        self.process_search.set_size_request(230, -1)
        self.process_search.connect("search-changed", lambda *_: self._render_processes())
        header.pack_end(self.process_search, False, False, 0)
        page.pack_start(header, False, False, 0)

        self.process_tree = Gtk.TreeView(model=self.process_model)
        self.process_tree.set_headers_visible(True)
        self.process_tree.set_rules_hint(True)
        self.process_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        self.process_tree.connect("row-activated", lambda *_: self.end_selected_task())
        self._add_text_columns(self.process_tree, (
            ("Name", 1, 260), ("PID", 0, 75), ("Status", 3, 120),
            ("CPU", 4, 90), ("Memory", 5, 120), ("User", 6, 160),
        ))
        page.pack_start(self._scrolled(self.process_tree), True, True, 0)
        self._append_tab("Processes", page)

    def _build_performance_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        page.get_style_context().add_class("task-panel")
        self.metric_labels: dict[str, Gtk.Label] = {}
        self.metric_bars: dict[str, Gtk.ProgressBar] = {}
        self.metric_details: dict[str, Gtk.Label] = {}
        for key, label in (
            ("cpu", "CPU"),
            ("memory", "Memory"),
            ("swap", "Swap"),
            ("disk", "Disk"),
        ):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            name = Gtk.Label(label=label, xalign=0)
            name.set_size_request(105, -1)
            row.pack_start(name, False, False, 0)
            details_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            value = Gtk.Label(label="0%", xalign=0)
            value.get_style_context().add_class("task-metric")
            bar = Gtk.ProgressBar()
            detail = Gtk.Label(label="Collecting system metrics…", xalign=0)
            detail.get_style_context().add_class("task-muted")
            details_box.pack_start(value, False, False, 0)
            details_box.pack_start(bar, False, False, 0)
            details_box.pack_start(detail, False, False, 0)
            row.pack_start(details_box, True, True, 0)
            page.pack_start(row, False, False, 0)
            self.metric_labels[key] = value
            self.metric_bars[key] = bar
            self.metric_details[key] = detail
        self.uptime_label = Gtk.Label(label="Uptime: —", xalign=0)
        page.pack_start(self.uptime_label, False, False, 10)
        self._append_tab("Performance", self._scrolled(page))

    def _build_startup_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.get_style_context().add_class("task-panel")
        page.pack_start(Gtk.Label(label="Startup applications", xalign=0), False, False, 0)
        self.startup_tree = Gtk.TreeView(model=self.startup_model)
        self._add_text_columns(self.startup_tree, (
            ("Name", 0, 280), ("Command", 1, 520), ("Location", 2, 220),
        ))
        page.pack_start(self._scrolled(self.startup_tree), True, True, 0)
        self._append_tab("Startup", page)

    def _build_users_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.get_style_context().add_class("task-panel")
        page.pack_start(Gtk.Label(label="Users with active processes", xalign=0), False, False, 0)
        self.users_tree = Gtk.TreeView(model=self.users_model)
        self._add_text_columns(self.users_tree, (
            ("User", 0, 220), ("Processes", 1, 120), ("CPU", 2, 100), ("Memory", 3, 130),
        ))
        page.pack_start(self._scrolled(self.users_tree), True, True, 0)
        self._append_tab("Users", page)

    def _build_details_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.get_style_context().add_class("task-panel")
        page.pack_start(Gtk.Label(label="All running processes", xalign=0), False, False, 0)
        self.details_tree = Gtk.TreeView(model=self.details_model)
        self.details_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        self._add_text_columns(self.details_tree, (
            ("PID", 0, 75), ("Image name", 1, 250), ("User name", 2, 180),
            ("Status", 3, 120), ("CPU", 4, 90), ("Memory", 5, 130),
        ))
        page.pack_start(self._scrolled(self.details_tree), True, True, 0)
        self._append_tab("Details", page)

    def _build_services_tab(self) -> None:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.get_style_context().add_class("task-panel")
        page.pack_start(Gtk.Label(label="User services (read-only)", xalign=0), False, False, 0)
        self.services_tree = Gtk.TreeView(model=self.services_model)
        self._add_text_columns(self.services_tree, (
            ("Service", 0, 340), ("State", 1, 120), ("Description", 2, 440),
        ))
        page.pack_start(self._scrolled(self.services_tree), True, True, 0)
        self._append_tab("Services", page)

    @staticmethod
    def _safe_process_info(process) -> tuple:
        try:
            info = process.info
            memory = process.memory_info().rss
            return (
                int(info.get("pid") or process.pid),
                str(info.get("name") or f"PID {process.pid}"),
                str(info.get("username") or "—"),
                str(info.get("status") or "unknown"),
                float(process.cpu_percent(interval=None)),
                human_bytes(memory),
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            return None

    def refresh_processes(self) -> bool:
        if psutil is None:
            self.status.set_text(f"python3-psutil is required: {PSUTIL_ERROR}")
            return False
        if self._refreshing:
            return True
        self._refreshing = True
        process_rows = []
        detail_rows = []
        user_totals: dict[str, dict] = {}
        for process in psutil.process_iter(
            attrs=["pid", "name", "username", "status"], ad_value="—"
        ):
            row = self._safe_process_info(process)
            if row is None:
                continue
            pid, name, username, status, cpu, memory = row
            process_rows.append((pid, name, status, cpu, memory, username))
            detail_rows.append((pid, name, username, status, cpu, memory))
            total = user_totals.setdefault(username, {"count": 0, "cpu": 0.0, "memory": 0})
            total["count"] += 1
            total["cpu"] += cpu
            try:
                total["memory"] += process.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        self._processes_seen = len(process_rows)
        self._all_process_rows = process_rows
        self.details_model.clear()
        for row in sorted(detail_rows, key=lambda x: (x[1].casefold(), x[0])):
            self.details_model.append(row)
        self._render_processes()
        self.users_model.clear()
        for user, data in sorted(user_totals.items()):
            self.users_model.append((
                user, data["count"], f'{data["cpu"]:.1f}%',
                human_bytes(data["memory"]),
            ))
        self._refreshing = False
        return True

    def _render_processes(self) -> None:
        if not hasattr(self, "_all_process_rows"):
            return
        query = self.process_search.get_text().strip().casefold()
        self.process_model.clear()
        for pid, name, status, cpu, memory, username in sorted(
            self._all_process_rows, key=lambda row: (-row[3], row[1].casefold())
        ):
            if query and query not in name.casefold() and query not in str(pid):
                continue
            self.process_model.append((
                pid, name, str(pid), status, cpu, memory, username,
            ))
        self.status.set_text(f"{self._processes_seen} process(es)    •    Refresh interval: 1 second")

    def refresh_performance(self) -> None:
        if psutil is None:
            return
        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        try:
            disk = psutil.disk_usage(str(Path.home()))
            disk_percent = disk.percent
            disk_detail = f"{human_bytes(disk.used)} used of {human_bytes(disk.total)} on home volume"
        except (OSError, PermissionError):
            disk_percent = 0.0
            disk_detail = "Disk usage unavailable"
        metrics = {
            "cpu": (cpu, f"{psutil.cpu_count(logical=True) or 1} logical processor(s)"),
            "memory": (memory.percent, f"{human_bytes(memory.used)} used of {human_bytes(memory.total)}"),
            "swap": (swap.percent, f"{human_bytes(swap.used)} used of {human_bytes(swap.total)}"),
            "disk": (disk_percent, disk_detail),
        }
        for key, (percent, detail) in metrics.items():
            self.metric_labels[key].set_text(f"{percent:.0f}%")
            self.metric_bars[key].set_fraction(max(0.0, min(1.0, percent / 100.0)))
            self.metric_details[key].set_text(detail)
        uptime = max(0, int(time.time() - psutil.boot_time()))
        hours, remainder = divmod(uptime, 3600)
        minutes, seconds = divmod(remainder, 60)
        self.uptime_label.set_text(
            f"Uptime: {hours} hours, {minutes} minutes, {seconds} seconds"
        )

    def refresh_startup(self) -> None:
        self.startup_model.clear()
        locations = (
            (Path.home() / ".config" / "autostart", "Current user"),
            (Path("/etc/xdg/autostart"), "All users"),
        )
        seen = set()
        for directory, label in locations:
            try:
                for file in sorted(directory.glob("*.desktop")):
                    if file.name in seen:
                        continue
                    seen.add(file.name)
                    name = file.stem
                    command = ""
                    try:
                        for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
                            if line.startswith("Name="):
                                name = line.partition("=")[2]
                            elif line.startswith("Exec="):
                                command = line.partition("=")[2]
                    except OSError:
                        pass
                    self.startup_model.append((name, command, label))
            except OSError:
                continue

    def refresh_services(self) -> None:
        self.services_model.clear()
        if not shutil_which("systemctl"):
            self.services_model.append(("systemctl", "Unavailable", "systemd user services cannot be queried"))
            return
        try:
            result = subprocess.run(
                ["systemctl", "--user", "list-units", "--type=service", "--all",
                 "--no-legend", "--no-pager"],
                capture_output=True, text=True, timeout=4, check=False,
            )
            if result.returncode not in (0, 1):
                raise RuntimeError(result.stderr.strip() or "systemctl returned an error")
            for line in result.stdout.splitlines():
                parts = line.split(None, 4)
                if len(parts) >= 4:
                    self.services_model.append((
                        parts[0], parts[2], parts[4] if len(parts) > 4 else parts[3]
                    ))
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            self.services_model.append(("User services", "Unavailable", str(error)))

    def refresh_all(self) -> bool:
        if psutil is None:
            self.status.set_text(f"python3-psutil is required: {PSUTIL_ERROR}")
            return False
        self.refresh_processes()
        self.refresh_performance()
        self.refresh_startup()
        self.refresh_services()
        return True

    def end_selected_task(self) -> None:
        model, iterator = self.process_tree.get_selection().get_selected()
        if iterator is None:
            return
        pid = int(model.get_value(iterator, 0))
        name = str(model.get_value(iterator, 1))
        if pid == os.getpid():
            self._show_info("Task Manager cannot end itself.")
            return
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=f"End {name}?",
        )
        dialog.format_secondary_text(
            f"PID {pid} will receive SIGTERM. Unsaved data in that application may be lost."
        )
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        try:
            process = psutil.Process(pid)
            process.terminate()
            self.status.set_text(f"Termination requested for {name} (PID {pid})")
            GLib.timeout_add(350, self.refresh_processes)
        except psutil.NoSuchProcess:
            self.status.set_text(f"{name} has already exited")
        except psutil.AccessDenied:
            self._show_error("Access denied", "This process belongs to another user or requires administrator privileges.")
        except psutil.Error as error:
            self._show_error("Could not end task", str(error))

    def run_new_task(self) -> None:
        dialog = Gtk.Dialog(title="Run new task", transient_for=self, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("OK", Gtk.ResponseType.OK)
        entry = Gtk.Entry()
        entry.set_placeholder_text("Program or command")
        entry.set_activates_default(True)
        dialog.set_default_response(Gtk.ResponseType.OK)
        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.pack_start(Gtk.Label(label="Open a program using your current user account.", xalign=0), False, False, 0)
        box.pack_start(entry, False, False, 0)
        dialog.show_all()
        response = dialog.run()
        command = entry.get_text().strip()
        dialog.destroy()
        if response != Gtk.ResponseType.OK or not command:
            return
        try:
            subprocess.Popen(shlex.split(command), close_fds=True)
        except (OSError, ValueError) as error:
            self._show_error("Unable to start task", str(error))

    def _show_info(self, message: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.CLOSE, text=message,
        )
        dialog.run()
        dialog.destroy()

    def _show_error(self, title: str, message: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE, text=title,
        )
        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()

    def _on_destroy(self, *_args) -> None:
        timer = getattr(self, "timer_id", None)
        if timer:
            GLib.source_remove(timer)


def shutil_which(name: str) -> str | None:
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def main() -> int:
    if psutil is None:
        print(f"Task Manager dependency missing: install python3-psutil ({PSUTIL_ERROR})", file=sys.stderr)
        return 2
    window = TaskManagerWindow()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
