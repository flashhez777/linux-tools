#!/usr/bin/env python3
"""FLASH Cache Cleaner Desktop — a conservative, cache-only Kali GUI."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import flash_kali_cache_cleaner_core as core
import flash_kali_maintenance as maintenance


APP_MARKER = "FLASH_KALI_CACHE_CLEANER_GUI_V1"
BG = "#1b222b"
PANEL = "#242d38"
SIDEBAR = "#141b23"
CARD = "#202a34"
FG = "#e7edf3"
MUTED = "#9eacba"
ACCENT = "#21b6a8"
ACCENT_DARK = "#167d78"
WARNING = "#e2b45a"
BROWSER_PROCESSES = core.BROWSER_PROCESSES


PROFILE_OPTIONS = core.PROFILE_OPTIONS
PROFILE_CHOICES = PROFILE_OPTIONS + ("Custom selection",)



def human_size(value: int) -> str:
    return core.format_bytes(value)


def clean_apt_archives() -> tuple:
    """Run the shared APT policy through Polkit for desktop sessions."""
    return core.clean_apt_archives(authorizer="pkexec")


class FlashCacheCleanerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FLASH Cache Cleaner")
        self.root.geometry("1120x780")
        self.root.minsize(940, 660)
        self.root.configure(bg=BG)

        self.results = {}
        self.scan_data = {}
        self.detect_data = {}
        self.vars = {}
        self.category_rows = {}
        self.category_groups = {}
        self.last_cleanup = []
        self.last_scan_at = None
        self.last_tool_result = None
        self.tool_export_button = None
        self.queue = queue.Queue()
        self.busy = False
        self.apt_var = tk.BooleanVar(value=False)

        self._configure_theme()
        self._build_layout()
        self._log("FLASH Cache Cleaner ready. Select categories, then Analyze.")
        self._log("Only explicitly listed cache folders are eligible; system files and personal data are excluded.")
        self.root.after(120, self._poll_queue)
        self.quick_detect()

    def _configure_theme(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=FG, font=("Sans", 10))
        style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("Sans", 9))
        style.configure("Panel.TLabel", background=PANEL, foreground=FG, font=("Sans", 10))
        style.configure("PanelMuted.TLabel", background=PANEL, foreground=MUTED, font=("Sans", 9))
        style.configure("Heading.TLabel", background=BG, foreground=FG, font=("Sans", 17, "bold"))
        style.configure("Metric.TLabel", background=CARD, foreground=ACCENT, font=("Sans", 18, "bold"))
        style.configure("TButton", font=("Sans", 9, "bold"), padding=(12, 8))
        style.configure("Accent.TButton", background=ACCENT_DARK, foreground="#ffffff")
        style.map("Accent.TButton", background=[("active", ACCENT), ("disabled", "#45515d")])
        style.configure("Horizontal.TProgressbar", troughcolor=SIDEBAR, background=ACCENT, bordercolor=SIDEBAR)
        style.configure("TLabelframe", background=PANEL, foreground=FG, bordercolor="#394653")
        style.configure("TLabelframe.Label", background=PANEL, foreground=ACCENT, font=("Sans", 10, "bold"))

    def _build_layout(self) -> None:
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        sidebar = tk.Frame(outer, bg=SIDEBAR, width=205)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill="x", padx=18, pady=(24, 22))
        tk.Label(brand, text="FLASH", bg=SIDEBAR, fg=ACCENT, font=("Sans", 22, "bold")).pack(anchor="w")
        tk.Label(brand, text="SYSTEM CLEANER", bg=SIDEBAR, fg=MUTED, font=("Sans", 8, "bold")).pack(anchor="w", pady=(1, 0))

        tk.Label(sidebar, text="CLEANING", bg=SIDEBAR, fg="#728191", font=("Sans", 8, "bold")).pack(anchor="w", padx=20, pady=(8, 8))
        nav = tk.Label(sidebar, text="▣   Custom Clean", bg="#263640", fg=FG, font=("Sans", 10, "bold"), padx=18, pady=12)
        nav.pack(fill="x", padx=10)
        tk.Label(sidebar, text="CACHE-ONLY MODE", bg=SIDEBAR, fg=ACCENT, font=("Sans", 8, "bold")).pack(anchor="w", padx=20, pady=(28, 4))
        tk.Label(
            sidebar,
            text="No registry cleaners.\nNo system-file deletion.\nNo package removal.\nNo browser profile deletion.",
            bg=SIDEBAR, fg=MUTED, justify="left", font=("Sans", 9), padx=20,
        ).pack(anchor="w")
        spacer = tk.Frame(sidebar, bg=SIDEBAR)
        spacer.pack(fill="both", expand=True)
        tk.Label(sidebar, text="FLASH // LINUX TOOLS\nKali / Debian", bg=SIDEBAR, fg="#6f7d8b", justify="left", font=("Sans", 8), padx=20, pady=18).pack(anchor="w")

        main = tk.Frame(outer, bg=BG)
        main.pack(side="left", fill="both", expand=True, padx=24, pady=20)

        top = tk.Frame(main, bg=BG)
        top.pack(fill="x")
        title_area = tk.Frame(top, bg=BG)
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text="Custom Clean", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text="Review regenerable caches and choose what to remove.", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        self.status_var = tk.StringVar(value="Ready")
        self.status_label = tk.Label(top, textvariable=self.status_var, bg="#243b3d", fg=ACCENT, padx=12, pady=7, font=("Sans", 9, "bold"))
        self.status_label.pack(side="right", anchor="n")

        metrics = tk.Frame(main, bg=BG)
        metrics.pack(fill="x", pady=(18, 12))
        self.metric_count = self._metric_card(metrics, "SELECTED CATEGORIES", "0")
        self.metric_size = self._metric_card(metrics, "ESTIMATED SPACE", "0 B")
        self.metric_scan = self._metric_card(metrics, "LAST SCAN", "Not scanned")

        tools_panel = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground="#394653", padx=10, pady=8)
        tools_panel.pack(fill="x", pady=(0, 12))
        tk.Label(tools_panel, text="MAINTENANCE SUITE", bg=PANEL, fg=ACCENT, font=("Sans", 9, "bold")).pack(anchor="w", pady=(0, 6))
        tool_row_one = tk.Frame(tools_panel, bg=PANEL)
        tool_row_one.pack(fill="x")
        tool_row_two = tk.Frame(tools_panel, bg=PANEL)
        tool_row_two.pack(fill="x", pady=(5, 0))
        tool_actions = (
            ("Health Check", self.open_health_check),
            ("Disk Analyzer", self.open_disk_analyzer),
            ("Large Files", self.open_large_file_finder),
            ("Duplicate Finder", self.open_duplicate_finder),
            ("Startup Apps", self.open_startup_manager),
            ("Software Updates", self.open_software_updates),
            ("Hardware & Drivers", self.open_driver_report),
            ("Scheduled Clean", self.open_schedule_manager),
        )
        for index, (label, action) in enumerate(tool_actions):
            parent = tool_row_one if index < 4 else tool_row_two
            ttk.Button(parent, text=label, command=action).pack(side="left", fill="x", expand=True, padx=2)
        self.tool_export_button = ttk.Button(
            tool_row_two, text="Export Tool Report",
            command=self.export_tool_report, state="disabled",
        )
        self.tool_export_button.pack(side="left", fill="x", expand=True, padx=2)

        toolbar = tk.Frame(main, bg=BG)
        toolbar.pack(fill="x", pady=(0, 10))
        self.profile_var = tk.StringVar(value="Recommended")
        self.profile_box = ttk.Combobox(
            toolbar, textvariable=self.profile_var, values=PROFILE_CHOICES,
            state="readonly", width=23,
        )
        self.profile_box.pack(side="left")
        self.profile_box.bind("<<ComboboxSelected>>", self.apply_profile)
        self._button(toolbar, "Clear selection", self.select_none).pack(side="left", padx=(7, 0))
        self._button(toolbar, "Export report", self.export_report).pack(side="right")
        self._button(toolbar, "Preview", self.preview_selected).pack(side="right", padx=(0, 7))
        self._button(toolbar, "Analyze", self.analyze).pack(side="right", padx=(0, 7))
        self.clean_button = ttk.Button(toolbar, text="Clean selected", style="Accent.TButton", command=self.clean_selected)
        self.clean_button.pack(side="right", padx=(0, 7))

        content = tk.Frame(main, bg=BG)
        content.pack(fill="both", expand=True)

        list_panel = tk.Frame(content, bg=PANEL, highlightthickness=1, highlightbackground="#394653")
        list_panel.pack(side="left", fill="both", expand=True, padx=(0, 12))
        list_header = tk.Frame(list_panel, bg=PANEL)
        list_header.pack(fill="x", padx=14, pady=(13, 8))
        tk.Label(list_header, text="CLEANING CATEGORIES", bg=PANEL, fg=ACCENT, font=("Sans", 9, "bold")).pack(anchor="w")
        tk.Label(list_header, text="Search, filter, inspect, and choose cache types.", bg=PANEL, fg=MUTED, font=("Sans", 8)).pack(anchor="w", pady=(3, 6))
        search_row = tk.Frame(list_header, bg=PANEL)
        search_row.pack(fill="x")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._filter_categories)
        ttk.Entry(search_row, textvariable=self.search_var).pack(side="left", fill="x", expand=True)
        self._button(search_row, "Reset", lambda: self.search_var.set("")).pack(side="left", padx=(6, 0))

        canvas_wrap = tk.Frame(list_panel, bg=PANEL)
        canvas_wrap.pack(fill="both", expand=True, padx=(8, 3), pady=(0, 8))
        self.canvas = tk.Canvas(canvas_wrap, bg=PANEL, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.category_frame = tk.Frame(self.canvas, bg=PANEL)
        self.canvas_window = self.canvas.create_window((0, 0), window=self.category_frame, anchor="nw")
        self.category_frame.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._resize_category_frame)
        self._build_categories()

        right = tk.Frame(content, bg=BG, width=265)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        apt_frame = ttk.LabelFrame(right, text="System cache", padding=12)
        apt_frame.pack(fill="x")
        apt_check = tk.Checkbutton(
            apt_frame,
            text="APT downloaded packages",
            variable=self.apt_var,
            command=self._update_summary,
            bg=PANEL, fg=FG, activebackground=PANEL, activeforeground=FG,
            selectcolor=SIDEBAR, font=("Sans", 9, "bold"),
        )
        apt_check.pack(anchor="w")
        ttk.Label(
            apt_frame,
            text="Optional. Uses Polkit authentication to run apt-get clean/autoclean. It does not uninstall software.",
            style="PanelMuted.TLabel", wraplength=220, justify="left",
        ).pack(anchor="w", pady=(7, 0))

        activity = ttk.LabelFrame(right, text="Activity", padding=10)
        activity.pack(fill="both", expand=True, pady=(12, 0))
        self.log_box = tk.Text(activity, bg="#141b23", fg="#cbd5df", insertbackground=FG, relief="flat", wrap="word", font=("Monospace", 8), padx=8, pady=8, height=20)
        self.log_box.pack(fill="both", expand=True)
        self.log_box.configure(state="disabled")

        footer = tk.Frame(main, bg=BG)
        footer.pack(fill="x", pady=(10, 0))
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=160)
        self.progress.pack(side="right")
        self.footer_var = tk.StringVar(value="Safe mode • User cache folders only unless APT is explicitly selected")
        tk.Label(footer, textvariable=self.footer_var, bg=BG, fg=MUTED, font=("Sans", 8)).pack(side="left")

    def _metric_card(self, parent: tk.Widget, label: str, value: str) -> tk.StringVar:
        card = tk.Frame(parent, bg=CARD, padx=14, pady=10, highlightthickness=1, highlightbackground="#35414d")
        card.pack(side="left", fill="both", expand=True, padx=(0, 9))
        tk.Label(card, text=label, bg=CARD, fg=MUTED, font=("Sans", 8, "bold")).pack(anchor="w")
        variable = tk.StringVar(value=value)
        tk.Label(card, textvariable=variable, bg=CARD, fg=ACCENT, font=("Sans", 16, "bold")).pack(anchor="w", pady=(4, 0))
        return variable

    @staticmethod
    def _button(parent: tk.Widget, label: str, command):
        return ttk.Button(parent, text=label, command=command)

    def _build_categories(self) -> None:
        groups = {}
        for target in core.CACHE_TARGETS:
            groups.setdefault(target["group"], []).append(target)

        self.category_frame.grid_columnconfigure(0, weight=1)
        for group_index, (group_name, targets) in enumerate(groups.items()):
            group = ttk.LabelFrame(self.category_frame, text=group_name, padding=(9, 8))
            group.grid(row=group_index, column=0, sticky="ew", padx=8, pady=(4, 6))
            group.grid_columnconfigure(0, weight=1)
            self.category_groups[group_name] = (group, group_index)

            for row_index, target in enumerate(targets):
                item_box = tk.Frame(group, bg=PANEL)
                item_box.grid(row=row_index, column=0, sticky="ew", pady=3)
                item_box.grid_columnconfigure(0, weight=1)
                row = tk.Frame(item_box, bg=PANEL)
                row.pack(fill="x")
                variable = tk.BooleanVar(value=target["default"])
                self.vars[target["id"]] = variable
                check = tk.Checkbutton(
                    row,
                    text=target["label"],
                    variable=variable,
                    command=self._mark_custom_selection,
                    bg=PANEL, fg=FG, activebackground=PANEL, activeforeground=FG,
                    selectcolor=SIDEBAR, anchor="w", font=("Sans", 9, "bold"),
                )
                check.pack(side="left", fill="x", expand=True)
                size_var = tk.StringVar(value="—")
                self.results[target["id"]] = {
                    "size": 0,
                    "size_var": size_var,
                    "description": target["description"],
                }
                tk.Label(
                    row, textvariable=size_var, bg=PANEL, fg=ACCENT,
                    font=("Sans", 8, "bold"), width=10, anchor="e",
                ).pack(side="right")
                tk.Label(
                    item_box, text=target["description"], bg=PANEL, fg=MUTED,
                    font=("Sans", 8), anchor="w", wraplength=600, justify="left",
                ).pack(fill="x", padx=(25, 4), pady=(0, 2))
                searchable = " ".join((
                    target["id"], target["label"], target["group"], target["description"]
                )).casefold()
                self.category_rows[target["id"]] = (item_box, group, searchable)

    def _filter_categories(self, *_args) -> None:
        query = self.search_var.get().strip().casefold()
        visible_groups = set()
        for row, group, searchable in self.category_rows.values():
            if not query or query in searchable:
                row.grid()
                visible_groups.add(group)
            else:
                row.grid_remove()

        for group, _row_index in self.category_groups.values():
            if group in visible_groups:
                group.grid()
            else:
                group.grid_remove()
        self._update_scroll_region()

    def _update_scroll_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_category_frame(self, event) -> None:
        self.canvas.itemconfigure(self.canvas_window, width=event.width)

    def _log(self, message: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message.rstrip() + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_busy(self, busy: bool, message: str) -> None:
        self.busy = busy
        self.status_var.set(message)
        self.footer_var.set(message)
        if busy:
            self.clean_button.configure(state="disabled")
            self.progress.start(12)
        else:
            self.clean_button.configure(state="normal")
            self.progress.stop()
            self.progress.configure(mode="indeterminate", value=0)

    def _update_summary(self) -> None:
        selected = [key for key, var in self.vars.items() if var.get()]
        sizes_known = all(
            key in self.scan_data and self.scan_data[key].get("size_measured", True)
            for key in selected
        )
        total = sum(self.results.get(key, {}).get("size", 0) for key in selected)
        if self.apt_var.get():
            total += self._apt_size()
        self.metric_count.set(str(len(selected) + int(self.apt_var.get())))
        self.metric_size.set(human_size(total) if sizes_known or not selected else "Not measured")
        self.metric_scan.set(
            "Measured" if self.last_scan_at
            else ("Quick check" if self.detect_data else "Not scanned")
        )

    @staticmethod
    def _apt_size() -> int:
        return core.apt_archive_size()

    def select_recommended(self) -> None:
        self.profile_var.set("Recommended")
        for target in core.CACHE_TARGETS:
            self.vars[target["id"]].set(bool(target["default"]))
        self.apt_var.set(False)
        self._update_summary()

    def select_all(self) -> None:
        self.profile_var.set("All user caches")
        for variable in self.vars.values():
            variable.set(True)
        self._update_summary()

    def select_none(self) -> None:
        self.profile_var.set("Custom selection")
        for variable in self.vars.values():
            variable.set(False)
        self.apt_var.set(False)
        self._update_summary()

    def apply_profile(self, _event=None) -> None:
        if self.profile_var.get() == "Custom selection":
            return
        try:
            selected = set(core.target_ids_for_profile(self.profile_var.get()))
        except ValueError as exc:
            messagebox.showerror("FLASH Cache Cleaner", str(exc), parent=self.root)
            return
        for target_id, variable in self.vars.items():
            variable.set(target_id in selected)
        # APT is deliberately never part of a preset; it remains a separate opt-in.
        self.apt_var.set(False)
        self._update_summary()
        self._log(f"Applied profile: {self.profile_var.get()} ({len(selected)} categories).")

    def _mark_custom_selection(self) -> None:
        self.profile_var.set("Custom selection")
        self._update_summary()

    def _selected_ids(self) -> list:
        return [key for key, variable in self.vars.items() if variable.get()]

    def _show_text_window(self, title: str, content: str) -> None:
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry("760x560")
        window.configure(bg=BG)
        text_frame = tk.Frame(window, bg=BG)
        text_frame.pack(fill="both", expand=True, padx=12, pady=12)
        text_box = tk.Text(
            text_frame, bg="#141b23", fg=FG, insertbackground=FG,
            wrap="word", relief="flat", font=("Monospace", 9), padx=12, pady=12,
        )
        scroll = ttk.Scrollbar(text_frame, orient="vertical", command=text_box.yview)
        text_box.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text_box.pack(side="left", fill="both", expand=True)
        text_box.insert("1.0", content)
        text_box.configure(state="disabled")
        ttk.Button(window, text="Close", command=window.destroy).pack(anchor="e", padx=12, pady=(0, 12))

    def preview_selected(self) -> None:
        selected = self._selected_ids()
        apt_selected = bool(self.apt_var.get())
        if not selected and not apt_selected:
            messagebox.showinfo("Nothing selected", "Choose a profile or select at least one cache category.", parent=self.root)
            return

        scan_by_id = {**self.detect_data, **self.scan_data}
        sizes_known = True
        lines = [
            "FLASH CACHE CLEANER — CLEANUP PREVIEW",
            "=" * 58,
            "This is a read-only preview. Nothing will be deleted from this window.",
            "",
        ]
        estimate = 0
        for target in core.CACHE_TARGETS:
            if target["id"] not in selected:
                continue
            scanned = scan_by_id.get(target["id"], {})
            size = int(scanned.get("size", 0))
            measured = bool(scanned.get("size_measured", False))
            if measured:
                estimate += size
            else:
                sizes_known = False
            size_label = human_size(size) if measured else "not measured (quick mode)"
            lines.append(f"[SELECTED] {target['label']} — {size_label}")
            lines.append(f"  {target['description']}")
            found = set(scanned.get("found_paths", ()))
            for relative in target["paths"]:
                state = "present" if relative in found else "not found / not detected"
                lines.append(f"  - {relative} ({state})")
            if target["id"] == "browser":
                active = core.find_running_browsers()
                if "process-check-unavailable" in active:
                    lines.append("  WARNING: browser processes cannot be checked; this category will be skipped for safety.")
                elif active:
                    lines.append("  WARNING: browser process detected; this category will be skipped until browsers are closed.")
            lines.append("")

        if apt_selected:
            apt_size = self._apt_size()
            estimate += apt_size
            lines.extend((
                "[SELECTED] APT downloaded package archives — " + human_size(apt_size),
                "  Separate Polkit action: apt-get clean && apt-get autoclean.",
                "  Installed packages are not removed or upgraded.",
                "",
            ))
        lines.extend((
            "-" * 58,
            (
                f"Estimated reclaimable space: {human_size(estimate)}"
                if sizes_known else "Size estimate skipped: quick detection does not walk cache files."
            ),
            "A second confirmation is required before any cleanup starts.",
            "Only the fixed cache allowlist and the separately selected APT archive cache are eligible.",
        ))
        self._show_text_window("FLASH Cache Cleaner — Preview", "\n".join(lines))

    def export_report(self) -> None:
        if not self.scan_data:
            messagebox.showinfo("Scan required", "Run Analyze before exporting a scan report.", parent=self.root)
            return
        suggested = "flash-cache-scan-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".json"
        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export cache scan report",
            initialfile=suggested,
            defaultextension=".json",
            filetypes=(("JSON report", "*.json"), ("All files", "*.*")),
        )
        if not destination:
            return

        report = core.build_scan_report(
            list(self.scan_data.values()),
            selected_ids=set(self._selected_ids()),
            apt_selected=bool(self.apt_var.get()),
            apt_size=self._apt_size() if self.apt_var.get() else 0,
            generated_at=self.last_scan_at,
        )
        try:
            Path(destination).write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Report export failed", str(exc), parent=self.root)
            return
        self._log(f"Scan report exported: {Path(destination).name}")
        messagebox.showinfo("Report exported", f"Saved scan report to:\n{destination}", parent=self.root)

    def _show_cleanup_summary(self) -> None:
        if not self.last_cleanup:
            return
        lines = ["Cleanup results", "=" * 44]
        for item in self.last_cleanup:
            lines.append(f"{item['label']}: {item['status']} — {item['message']}")
        successful = sum(1 for item in self.last_cleanup if item["status"] in ("cleaned", "empty", "success"))
        skipped = sum(1 for item in self.last_cleanup if item["status"] == "skipped")
        failed = sum(1 for item in self.last_cleanup if item["status"] in ("error", "failed"))
        lines.extend(("", f"Completed: {successful}   Skipped: {skipped}   Issues: {failed}"))
        self._show_text_window("FLASH Cache Cleaner — Results", "\n".join(lines))

    def quick_detect(self) -> None:
        """Check allowlisted cache directory presence without recursive size analysis."""
        if self.busy:
            return
        selected_ids = self._selected_ids()
        if not selected_ids:
            self.status_var.set("Nothing selected")
            self.footer_var.set("Select cache categories to check.")
            self.metric_scan.set("Nothing selected")
            return

        self.scan_data = {}
        self.last_scan_at = None
        self._set_busy(True, f"Quick-checking {len(selected_ids)} selected categories...")
        self.metric_scan.set("Quick check...")
        self.progress.stop()
        self.progress.configure(mode="indeterminate", value=0)
        self._log(f"Quick-checking {len(selected_ids)} selected cache categories without recursive size measurement.")
        threading.Thread(
            target=self._detect_worker,
            args=(tuple(selected_ids),),
            daemon=True,
        ).start()

    def _detect_worker(self, selected_ids: tuple) -> None:
        try:
            results = core.detect_targets(target_ids=selected_ids)
            self.queue.put(("detect", results))
        except Exception as exc:
            self.queue.put(("error", f"Quick detection failed: {exc}"))

    def analyze(self) -> None:
        if self.busy:
            return
        selected_ids = self._selected_ids()
        if not selected_ids:
            self.status_var.set("Nothing selected")
            self.footer_var.set("Select cache categories, then run Analyze.")
            self.metric_scan.set("Nothing selected")
            self._log("Analysis skipped: no cache categories are selected.")
            return

        self._set_busy(True, f"Analyzing {len(selected_ids)} selected categories...")
        self.metric_scan.set("Scanning...")
        self.progress.stop()
        self.progress.configure(mode="determinate", maximum=len(selected_ids), value=0)
        self._log(f"Analyzing {len(selected_ids)} selected cache categories...")
        threading.Thread(
            target=self._scan_worker,
            args=(tuple(selected_ids),),
            daemon=True,
        ).start()

    def _scan_worker(self, selected_ids: tuple) -> None:
        try:
            def report_progress(current: int, total: int, label: str) -> None:
                self.queue.put(("scan_progress", (current, total, label)))

            results = core.scan_targets(
                target_ids=selected_ids,
                progress_callback=report_progress,
            )
            self.queue.put(("scan", results))
        except Exception as exc:
            self.queue.put(("error", f"Scan failed: {exc}"))

    def clean_selected(self) -> None:
        if self.busy:
            return
        selected = [key for key, variable in self.vars.items() if variable.get()]
        apt_selected = bool(self.apt_var.get())
        if not selected and not apt_selected:
            messagebox.showinfo("Nothing selected", "Select at least one cache category first.", parent=self.root)
            return

        sizes_known = all(
            key in self.scan_data and self.scan_data[key].get("size_measured", True)
            for key in selected
        )
        total = sum(self.results.get(key, {}).get("size", 0) for key in selected)
        apt_size = self._apt_size() if apt_selected else 0
        total += apt_size
        estimate_label = human_size(total) if sizes_known or not selected else "Not measured (quick mode)"
        if apt_selected and selected and not sizes_known:
            estimate_label += f"; APT archives {human_size(apt_size)}"
        labels = [next(item["label"] for item in core.CACHE_TARGETS if item["id"] == key) for key in selected]
        if apt_selected:
            labels.append("APT downloaded package archive")
        description = "\n".join(f"• {label}" for label in labels)
        confirmed = messagebox.askyesno(
            "Confirm cache cleanup",
            f"Selected: {len(labels)} categories\nReclaimable space: {estimate_label}\n\n{description}\n\nOnly the listed cache folders will be cleared. Continue?",
            parent=self.root,
        )
        if not confirmed:
            return

        self.last_cleanup = []
        self._set_busy(True, "Cleaning selected caches...")
        self._log(f"Starting cleanup for {len(labels)} selected categories.")
        threading.Thread(target=self._clean_worker, args=(selected, apt_selected), daemon=True).start()

    def _clean_worker(self, selected: list, apt_selected: bool) -> None:
        for target_id in selected:
            target = next(item for item in core.CACHE_TARGETS if item["id"] == target_id)
            try:
                result = core.clean_target(target_id)
                self.queue.put(("cleanup_result", {
                    "label": target["label"],
                    "status": result["status"],
                    "message": result["message"],
                }))
                if result.get("errors"):
                    self.queue.put(("log", "  " + "; ".join(result["errors"][:3])))
            except Exception as exc:
                self.queue.put(("cleanup_result", {
                    "label": target["label"],
                    "status": "error",
                    "message": str(exc),
                }))
        if apt_selected:
            ok, message = clean_apt_archives()
            self.queue.put(("cleanup_result", {
                "label": "APT downloaded package archives",
                "status": "success" if ok else "failed",
                "message": message,
            }))
        self.queue.put(("clean_done", None))

    def _choose_scan_root(self, title: str):
        chosen = filedialog.askdirectory(
            parent=self.root,
            title=title,
            initialdir=str(Path.home()),
            mustexist=True,
        )
        return Path(chosen) if chosen else None

    def _start_tool_inspection(self, label: str, function, **kwargs) -> None:
        if self.busy:
            messagebox.showinfo("FLASH Cache Cleaner", "Another scan or cleanup is already running.", parent=self.root)
            return
        self._set_busy(True, f"Running {label.lower()}...")
        self._log(f"Started {label.lower()}.")
        threading.Thread(
            target=self._tool_worker,
            args=(label, function, kwargs),
            daemon=True,
        ).start()

    def _tool_worker(self, label: str, function, kwargs: dict) -> None:
        try:
            result = function(**kwargs)
            self.queue.put(("tool_result", (label, result)))
        except Exception as exc:
            self.queue.put(("tool_error", (label, str(exc))))

    def _display_tool_result(self, label: str, result: dict) -> None:
        self.last_tool_result = {"tool": label, "result": result}
        if self.tool_export_button is not None:
            self.tool_export_button.configure(state="normal")
        lines = [f"FLASH // {label.upper()}", "=" * 66, "Read-only inspection. No files or packages were changed.", ""]
        if label == "Health Check":
            for key in ("platform", "kernel"):
                lines.append(f"{key.replace('_', ' ').title()}: {result.get(key, 'Unavailable')}")
            for key in ("root_disk", "home_disk"):
                record = result[key]
                lines.extend((
                    "",
                    key.replace("_", " ").title(),
                    f"  Used: {human_size(record['used_bytes'])} / {human_size(record['total_bytes'])} ({record['used_percent']}%)",
                    f"  Free: {human_size(record['free_bytes'])} ({record['free_percent']}%)",
                ))
            memory = result.get("memory", {})
            lines.extend(("", "Memory"))
            if memory.get("available"):
                lines.append(f"  Used: {memory['used_percent']}%")
                lines.append(f"  Available: {human_size(memory['available_bytes'])} / {human_size(memory['total_bytes'])}")
            else:
                lines.append("  Memory information is unavailable.")
            lines.extend(("", "Recommendations"))
            lines.extend(f"  • {item}" for item in result.get("recommendations", []))

        elif label == "Disk Analyzer":
            lines.extend((
                f"Location: {result['root']}",
                f"Files scanned: {result['file_count']:,}",
                f"Total regular-file size: {human_size(result['total_bytes'])}",
            ))
            if result["limit_reached"]:
                lines.append("WARNING: scan file limit reached; totals are partial.")
            lines.extend(("", "Largest top-level folders"))
            lines.extend(f"  {item['name']}: {human_size(item['bytes'])}" for item in result["top_directories"])
            lines.extend(("", "File types"))
            lines.extend(f"  {item['extension']}: {human_size(item['bytes'])}" for item in result["file_types"])
            lines.extend(("", "This tool only measures usage; it does not delete anything."))

        elif label == "Large File Finder":
            lines.extend((
                f"Location: {result['root']}",
                f"Files above threshold: {result['total_matches']:,}",
                f"Combined size of listed matches: {human_size(result['total_bytes'])}",
            ))
            if result["scan_limited"]:
                lines.append("WARNING: scan limit reached; results are partial.")
            if result["results_limited"]:
                lines.append("Only the largest matching files are displayed.")
            lines.append("")
            lines.extend(f"  {human_size(item['size_bytes']):>10}  {item['path']}" for item in result["files"])
            lines.extend(("", "No files were moved or deleted."))

        elif label == "Duplicate Finder":
            lines.extend((
                f"Location: {result['root']}",
                f"Files hashed: {result['scanned_files']:,}",
                f"Duplicate groups: {result['total_groups']:,}",
                f"Potential duplicate storage: {human_size(result['total_wasted_bytes'])}",
            ))
            if result["scan_limited"]:
                lines.append("WARNING: scan limit reached; results are partial.")
            if result["results_limited"]:
                lines.append("Only the largest duplicate groups are displayed.")
            for index, group in enumerate(result["groups"], 1):
                lines.extend(("", f"Group {index}: {human_size(group['size_bytes'])} each; potential waste {human_size(group['wasted_bytes'])}"))
                lines.extend(f"  {path}" for path in group["files"])
            lines.extend(("", "This is a report only. FLASH does not delete duplicates."))

        elif label == "Software Updates":
            lines.append(result.get("message", "Update check completed."))
            if not result.get("available"):
                lines.append("The installed package manager could not provide an update list.")
            for item in result.get("packages", []):
                lines.append(f"  {item['package']}: {item['installed']} → {item['candidate']}")
            lines.extend((
                "",
                "This checks the existing local APT index only.",
                "It does not run apt update, upgrade, install, or remove packages.",
                "Review system updates through your normal Kali package-management workflow.",
            ))

        elif label == "Hardware & Drivers":
            lines.extend((
                f"Kernel: {result['kernel']}",
                f"Architecture: {result['architecture']}",
                "",
                "PCI device and active kernel-driver inventory",
                result["devices"],
                "",
                "USB device inventory",
                result["usb_devices"],
                "",
                result["notice"],
            ))

        self._show_text_window(f"FLASH — {label}", "\n".join(lines))
        self._log(f"{label} finished.")

    def open_health_check(self) -> None:
        self._start_tool_inspection("Health Check", maintenance.system_health)

    def open_disk_analyzer(self) -> None:
        root = self._choose_scan_root("Choose a folder for Disk Analyzer")
        if root:
            self._start_tool_inspection("Disk Analyzer", maintenance.scan_disk_usage, root=root)

    def open_large_file_finder(self) -> None:
        root = self._choose_scan_root("Choose a folder for Large File Finder")
        if not root:
            return
        minimum_mb = simpledialog.askinteger(
            "Large File Finder",
            "List files at least this large (MiB):",
            parent=self.root,
            initialvalue=500,
            minvalue=1,
            maxvalue=1_000_000,
        )
        if minimum_mb is not None:
            self._start_tool_inspection(
                "Large File Finder",
                maintenance.find_large_files,
                root=root,
                min_size=minimum_mb * 1024 * 1024,
            )

    def open_duplicate_finder(self) -> None:
        root = self._choose_scan_root("Choose a folder for Duplicate Finder")
        if root:
            self._start_tool_inspection(
                "Duplicate Finder",
                maintenance.find_duplicate_files,
                root=root,
                min_size=1024,
            )

    def open_software_updates(self) -> None:
        self._start_tool_inspection("Software Updates", maintenance.check_apt_updates)

    def open_driver_report(self) -> None:
        self._start_tool_inspection("Hardware & Drivers", maintenance.driver_report)

    def export_tool_report(self) -> None:
        if not self.last_tool_result:
            messagebox.showinfo("No inspection report", "Run one of the maintenance tools first.", parent=self.root)
            return
        label = self.last_tool_result["tool"].lower().replace(" ", "-").replace("&", "and")
        suggested = f"flash-{label}-report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export maintenance report",
            initialfile=suggested,
            defaultextension=".json",
            filetypes=(("JSON report", "*.json"), ("All files", "*.*")),
        )
        if not destination:
            return
        payload = {
            "application": "FLASH Cache Cleaner",
            "tool": self.last_tool_result["tool"],
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "result": self.last_tool_result["result"],
            "note": "Local report. FLASH does not upload this file.",
        }
        try:
            Path(destination).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except (OSError, TypeError, ValueError) as exc:
            messagebox.showerror("Report export failed", str(exc), parent=self.root)
            return
        self._log(f"Maintenance report exported: {Path(destination).name}")
        messagebox.showinfo("Report exported", f"Saved report to:\n{destination}", parent=self.root)

    def open_schedule_manager(self) -> None:
        timer = "flash-kali-cache-cleaner.timer"
        window = tk.Toplevel(self.root)
        window.title("FLASH — Scheduled Cleaning")
        window.geometry("720x430")
        window.configure(bg=BG)
        tk.Label(
            window,
            text="Manage the FLASH systemd user timer. It runs only in your user session and never performs APT cleanup.",
            bg=BG, fg=MUTED, justify="left", wraplength=670,
        ).pack(anchor="w", padx=14, pady=(14, 8))
        status_var = tk.StringVar(value="Checking timer status...")
        tk.Label(window, textvariable=status_var, bg=PANEL, fg=ACCENT, anchor="w", justify="left", padx=12, pady=12).pack(fill="x", padx=14, pady=8)
        detail = tk.Text(window, bg="#141b23", fg=FG, insertbackground=FG, relief="flat", wrap="word", font=("Monospace", 8), padx=10, pady=10, height=8)
        detail.pack(fill="both", expand=True, padx=14, pady=8)

        def refresh():
            try:
                enabled = subprocess.run(
                    ["systemctl", "--user", "is-enabled", timer],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                state = (enabled.stdout or enabled.stderr).strip() or "unknown"
                listed = subprocess.run(
                    ["systemctl", "--user", "list-timers", timer, "--no-pager", "--no-legend"],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                detail.configure(state="normal")
                detail.delete("1.0", "end")
                if listed.returncode == 0 and listed.stdout.strip():
                    detail.insert("end", listed.stdout.strip() + "\n")
                else:
                    detail.insert("end", "No timer schedule is currently listed.\n")
                detail.insert("end", "\nThe bundled schedule is Sunday at 04:15 local time with up to 30 minutes of randomized delay.\n")
                detail.insert("end", "Install it from a terminal if it is missing:\n")
                detail.insert("end", "curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash\n")
                detail.configure(state="disabled")
                status_var.set(f"Timer state: {state}")
            except (OSError, subprocess.TimeoutExpired) as exc:
                status_var.set(f"Could not query systemd user timer: {exc}")

        def change(action: str):
            question = (
                "Enable the weekly FLASH user timer?"
                if action == "enable"
                else "Disable the weekly FLASH user timer?"
            )
            if not messagebox.askyesno("Scheduled Cleaning", question, parent=window):
                return
            try:
                result = subprocess.run(
                    ["systemctl", "--user", "enable" if action == "enable" else "disable",
                     "--now", timer],
                    capture_output=True, text=True, timeout=30, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                messagebox.showerror("Scheduled Cleaning", str(exc), parent=window)
                return
            if result.returncode != 0:
                messagebox.showerror(
                    "Scheduled Cleaning",
                    (result.stderr or "The systemd user timer could not be changed.").strip(),
                    parent=window,
                )
            refresh()

        buttons = tk.Frame(window, bg=BG)
        buttons.pack(fill="x", padx=14, pady=(0, 14))
        ttk.Button(buttons, text="Enable weekly cleaning", command=lambda: change("enable")).pack(side="left")
        ttk.Button(buttons, text="Disable weekly cleaning", command=lambda: change("disable")).pack(side="left", padx=8)
        ttk.Button(buttons, text="Refresh", command=refresh).pack(side="right")
        refresh()

    def open_startup_manager(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("FLASH — Startup Apps")
        window.geometry("760x480")
        window.configure(bg=BG)
        tk.Label(
            window,
            text="Manage only your user-session autostart entries. System-wide startup entries are not changed.",
            bg=BG, fg=MUTED, justify="left", wraplength=700,
        ).pack(anchor="w", padx=14, pady=(14, 8))

        columns = ("name", "state", "filename")
        tree = ttk.Treeview(window, columns=columns, show="headings", height=14)
        tree.heading("name", text="Application")
        tree.heading("state", text="State")
        tree.heading("filename", text="Desktop entry")
        tree.column("name", width=250)
        tree.column("state", width=100, anchor="center")
        tree.column("filename", width=300)
        tree.pack(fill="both", expand=True, padx=14, pady=8)
        records = {}

        def refresh():
            for item in tree.get_children():
                tree.delete(item)
            records.clear()
            for item in maintenance.list_user_startup_entries():
                records[item["filename"]] = item
                tree.insert(
                    "", "end", iid=item["filename"],
                    values=(item["name"], "Disabled" if item["disabled"] else "Enabled", item["filename"]),
                )

        def selected_name():
            selected = tree.selection()
            return selected[0] if selected else None

        def disable_selected():
            name = selected_name()
            if not name:
                messagebox.showinfo("Startup Apps", "Select a user startup entry.", parent=window)
                return
            item = records[name]
            if item["disabled"]:
                messagebox.showinfo("Startup Apps", "This entry is already disabled.", parent=window)
                return
            if not messagebox.askyesno(
                "Disable startup entry",
                f"Disable {item['name']} for your user account?\n\nFLASH saves an exact backup so it can be restored.",
                parent=window,
            ):
                return
            try:
                maintenance.disable_user_startup(name)
            except Exception as exc:
                messagebox.showerror("Could not disable startup entry", str(exc), parent=window)
                return
            refresh()

        def restore_selected():
            name = selected_name()
            if not name:
                messagebox.showinfo("Startup Apps", "Select a disabled entry to restore.", parent=window)
                return
            item = records[name]
            if not item["disabled"]:
                messagebox.showinfo("Startup Apps", "This entry is already enabled.", parent=window)
                return
            try:
                maintenance.restore_user_startup(name)
            except Exception as exc:
                messagebox.showerror("Could not restore startup entry", str(exc), parent=window)
                return
            refresh()

        actions = tk.Frame(window, bg=BG)
        actions.pack(fill="x", padx=14, pady=(0, 14))
        ttk.Button(actions, text="Disable selected", command=disable_selected).pack(side="left")
        ttk.Button(actions, text="Restore selected", command=restore_selected).pack(side="left", padx=8)
        ttk.Button(actions, text="Refresh", command=refresh).pack(side="right")
        refresh()

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "detect":
                    self.detect_data = {item["id"]: item for item in payload}
                    for item in payload:
                        record = self.results[item["id"]]
                        record["size"] = 0
                        record["size_var"].set("Ready" if item["found_paths"] else "—")
                    found_count = sum(bool(item["found_paths"]) for item in payload)
                    self.metric_scan.set("Quick check")
                    self._log(
                        f"Quick check complete: {found_count} of {len(payload)} selected cache categories have eligible directories. No size scan was run."
                    )
                    self._set_busy(False, "Ready")
                    self._update_summary()
                elif kind == "scan_progress":
                    current, total, label = payload
                    self.progress.configure(
                        mode="determinate",
                        maximum=max(1, total),
                        value=current,
                    )
                    message = f"Analyzing {label} ({current}/{total})..."
                    self.status_var.set(message)
                    self.footer_var.set(message)
                elif kind == "scan":
                    self.scan_data = {item["id"]: item for item in payload}
                    self.last_scan_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    for item in payload:
                        record = self.results[item["id"]]
                        record["size"] = item["size"]
                        record["size_var"].set(human_size(item["size"]))
                    self.metric_scan.set(f"{len(payload)} scanned")
                    self._log(f"Analysis complete: {len(payload)} selected cache categories inspected.")
                    self._set_busy(False, "Ready")
                    self._update_summary()
                elif kind == "cleanup_result":
                    self.last_cleanup.append(payload)
                    self._log(f"{payload['label']}: {payload['status']} — {payload['message']}")
                elif kind == "tool_result":
                    label, result = payload
                    self._set_busy(False, "Ready")
                    self._display_tool_result(label, result)
                elif kind == "tool_error":
                    label, error = payload
                    self._set_busy(False, "Error")
                    self._log(f"{label} failed: {error}")
                    messagebox.showerror(f"{label} failed", error, parent=self.root)
                elif kind == "log":
                    self._log(payload)
                elif kind == "error":
                    self._log(payload)
                    self._set_busy(False, "Error")
                    messagebox.showerror("FLASH Cache Cleaner", payload, parent=self.root)
                elif kind == "clean_done":
                    self._log("Cleanup pass completed. Quickly rechecking allowlisted cache paths...")
                    self._show_cleanup_summary()
                    self._set_busy(False, "Refreshing cache presence...")
                    self.quick_detect()
        except queue.Empty:
            pass
        self.root.after(120, self._poll_queue)


def main() -> None:
    root = tk.Tk()
    FlashCacheCleanerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
