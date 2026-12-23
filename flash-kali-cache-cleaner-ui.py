#!/usr/bin/env python3
"""FLASH Cache Cleaner Desktop — a conservative, cache-only Kali GUI."""

from __future__ import annotations

import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import flash_kali_cache_cleaner_core as core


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


def human_size(value: int) -> str:
    return core.format_bytes(value)


def command_running(names: tuple) -> list:
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return ["process-check-unavailable"]
    active = []
    for name in names:
        result = subprocess.run(
            [pgrep, "-x", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            active.append(name)
    return active


def clean_apt_archives() -> tuple:
    if not shutil.which("pkexec"):
        return False, "pkexec is unavailable. APT cleanup was skipped."
    if not shutil.which("apt-get"):
        return False, "apt-get is unavailable. APT cleanup was skipped."
    active = command_running(("apt", "apt-get", "dpkg", "unattended-upgrade", "packagekitd"))
    if active:
        return False, "APT cleanup skipped because package management is active: " + ", ".join(active)
    try:
        result = subprocess.run(
            ["pkexec", "/bin/sh", "-c", "apt-get clean && apt-get autoclean"],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, "APT cleanup timed out; no package installation or removal was attempted."
    except OSError as exc:
        return False, f"Could not start the APT cleanup helper: {exc}"
    if result.returncode != 0:
        details = (result.stderr or result.stdout or "Authentication cancelled or APT returned an error.").strip()
        return False, "APT cleanup did not complete: " + details[-500:]
    return True, "APT downloaded package archives cleaned. Installed packages were not changed."


class FlashCacheCleanerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("FLASH Cache Cleaner")
        self.root.geometry("1120x780")
        self.root.minsize(940, 660)
        self.root.configure(bg=BG)

        self.results = {}
        self.vars = {}
        self.queue = queue.Queue()
        self.busy = False
        self.apt_var = tk.BooleanVar(value=False)

        self._configure_theme()
        self._build_layout()
        self._log("FLASH Cache Cleaner ready. Select categories, then Analyze.")
        self._log("Only explicitly listed cache folders are eligible; system files and personal data are excluded.")
        self.root.after(120, self._poll_queue)
        self.analyze()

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
        metrics.pack(fill="x", pady=(18, 14))
        self.metric_count = self._metric_card(metrics, "SELECTED CATEGORIES", "0")
        self.metric_size = self._metric_card(metrics, "ESTIMATED SPACE", "0 B")
        self.metric_scan = self._metric_card(metrics, "LAST SCAN", "Not scanned")

        toolbar = tk.Frame(main, bg=BG)
        toolbar.pack(fill="x", pady=(0, 10))
        self._button(toolbar, "Recommended", self.select_recommended).pack(side="left")
        self._button(toolbar, "Select all", self.select_all).pack(side="left", padx=(7, 0))
        self._button(toolbar, "Analyze", self.analyze).pack(side="right")
        self.clean_button = ttk.Button(toolbar, text="Clean selected", style="Accent.TButton", command=self.clean_selected)
        self.clean_button.pack(side="right", padx=(0, 8))

        content = tk.Frame(main, bg=BG)
        content.pack(fill="both", expand=True)

        list_panel = tk.Frame(content, bg=PANEL, highlightthickness=1, highlightbackground="#394653")
        list_panel.pack(side="left", fill="both", expand=True, padx=(0, 12))
        list_header = tk.Frame(list_panel, bg=PANEL)
        list_header.pack(fill="x", padx=14, pady=(13, 8))
        tk.Label(list_header, text="CLEANING CATEGORIES", bg=PANEL, fg=ACCENT, font=("Sans", 9, "bold")).pack(anchor="w")
        tk.Label(list_header, text="Select only the cache types you want to clear.", bg=PANEL, fg=MUTED, font=("Sans", 8)).pack(anchor="w", pady=(3, 0))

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

        for group_name, targets in groups.items():
            group = ttk.LabelFrame(self.category_frame, text=group_name, padding=(9, 8))
            group.pack(fill="x", padx=8, pady=(4, 6))
            for target in targets:
                row = tk.Frame(group, bg=PANEL)
                row.pack(fill="x", pady=3)
                variable = tk.BooleanVar(value=target["default"])
                self.vars[target["id"]] = variable
                check = tk.Checkbutton(
                    row,
                    text=target["label"],
                    variable=variable,
                    command=self._update_summary,
                    bg=PANEL, fg=FG, activebackground=PANEL, activeforeground=FG,
                    selectcolor=SIDEBAR, anchor="w", font=("Sans", 9, "bold"),
                )
                check.pack(side="left", fill="x", expand=True)
                size_var = tk.StringVar(value="—")
                self.results[target["id"]] = {"size": 0, "size_var": size_var, "description": target["description"]}
                tk.Label(row, textvariable=size_var, bg=PANEL, fg=ACCENT, font=("Sans", 8, "bold"), width=10, anchor="e").pack(side="right")
                tk.Label(group, text=target["description"], bg=PANEL, fg=MUTED, font=("Sans", 8), anchor="w", wraplength=600, justify="left").pack(fill="x", padx=(25, 4), pady=(0, 2))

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

    def _update_summary(self) -> None:
        selected = [key for key, var in self.vars.items() if var.get()]
        total = sum(self.results.get(key, {}).get("size", 0) for key in selected)
        if self.apt_var.get():
            total += self._apt_size()
        self.metric_count.set(str(len(selected) + int(self.apt_var.get())))
        self.metric_size.set(human_size(total))
        self.metric_scan.set("Ready" if self.results else "Not scanned")

    @staticmethod
    def _apt_size() -> int:
        path = Path("/var/cache/apt/archives")
        if not path.is_dir() or path.is_symlink():
            return 0
        total = 0
        try:
            for current, dirs, files in os.walk(path, followlinks=False):
                dirs[:] = [name for name in dirs if not (Path(current) / name).is_symlink()]
                for name in files:
                    file_path = Path(current) / name
                    try:
                        if file_path.is_file() and not file_path.is_symlink() and file_path.suffix in (".deb", ".udeb"):
                            total += file_path.stat().st_size
                    except OSError:
                        continue
        except OSError:
            return 0
        return total

    def select_recommended(self) -> None:
        for target in core.CACHE_TARGETS:
            self.vars[target["id"]].set(bool(target["default"]))
        self.apt_var.set(False)
        self._update_summary()

    def select_all(self) -> None:
        for variable in self.vars.values():
            variable.set(True)
        self._update_summary()

    def analyze(self) -> None:
        if self.busy:
            return
        self._set_busy(True, "Scanning selected cache locations...")
        self._log("Scanning allowlisted cache folders...")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self) -> None:
        try:
            results = core.scan_targets()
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

        total = sum(self.results.get(key, {}).get("size", 0) for key in selected)
        if apt_selected:
            total += self._apt_size()
        labels = [next(item["label"] for item in core.CACHE_TARGETS if item["id"] == key) for key in selected]
        if apt_selected:
            labels.append("APT downloaded package archive")
        description = "\n".join(f"• {label}" for label in labels)
        confirmed = messagebox.askyesno(
            "Confirm cache cleanup",
            f"Selected: {len(labels)} categories\nEstimated reclaimable: {human_size(total)}\n\n{description}\n\nOnly the listed cache folders will be cleared. Continue?",
            parent=self.root,
        )
        if not confirmed:
            return

        self._set_busy(True, "Cleaning selected caches...")
        self._log(f"Starting cleanup for {len(labels)} selected categories.")
        threading.Thread(target=self._clean_worker, args=(selected, apt_selected), daemon=True).start()

    def _clean_worker(self, selected: list, apt_selected: bool) -> None:
        for target_id in selected:
            label = next(item["label"] for item in core.CACHE_TARGETS if item["id"] == target_id)
            try:
                result = core.clean_target(target_id)
                self.queue.put(("log", f"{label}: {result['status']} — {result['message']}"))
                if result.get("errors"):
                    self.queue.put(("log", "  " + "; ".join(result["errors"][:3])))
            except Exception as exc:
                self.queue.put(("log", f"{label}: ERROR — {exc}"))
        if apt_selected:
            ok, message = clean_apt_archives()
            self.queue.put(("log", ("APT: " if ok else "APT: WARNING — ") + message))
        self.queue.put(("clean_done", None))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "scan":
                    for item in payload:
                        record = self.results[item["id"]]
                        record["size"] = item["size"]
                        record["size_var"].set(human_size(item["size"]))
                    self.metric_scan.set("Completed")
                    self._log("Scan complete.")
                    self._set_busy(False, "Ready")
                    self._update_summary()
                elif kind == "log":
                    self._log(payload)
                elif kind == "error":
                    self._log(payload)
                    self._set_busy(False, "Error")
                    messagebox.showerror("FLASH Cache Cleaner", payload, parent=self.root)
                elif kind == "clean_done":
                    self._log("Cleanup pass completed. Refreshing cache sizes...")
                    self._set_busy(False, "Refreshing scan...")
                    self.analyze()
        except queue.Empty:
            pass
        self.root.after(120, self._poll_queue)


def main() -> None:
    root = tk.Tk()
    FlashCacheCleanerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
