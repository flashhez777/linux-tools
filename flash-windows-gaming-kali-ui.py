#!/usr/bin/env python3
# FLASH_WINDOWS_GAMING_KALI_UI_V1
"""Windows 11-inspired desktop console for FLASH Windows Gaming Compatibility.

This is a Linux desktop application, not a Windows 11 shell. It is not a Windows NT kernel emulator and does not provide universal game support. Kernel-mode anti-cheat and Windows-only kernel drivers are not supported.
"""
from __future__ import annotations

import importlib.util
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

CORE_PATH = Path(__file__).with_name("flash-windows-gaming-kali.py")


def load_core():
    spec = importlib.util.spec_from_file_location("flash_windows_gaming_kali", CORE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load FLASH gaming core: {CORE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FlashGamingUI:
    def __init__(self, root, core):
        self.root, self.core = root, core
        self.colors = {
            "bg":"#eef2f8", "panel":"#ffffff", "nav":"#f7f9fc",
            "text":"#172033", "muted":"#66738a", "accent":"#2563eb",
            "soft":"#e6efff", "border":"#dfe5ef", "green":"#16834b"
        }
        root.title("FLASH Gaming | Windows 11-inspired compatibility center")
        root.geometry("1240x820")
        root.minsize(1000, 680)
        root.configure(bg=self.colors["bg"])
        root.option_add("*Font", "Segoe UI 10")
        self.style = ttk.Style(root)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self.style.configure("TFrame", background=self.colors["bg"])
        self.style.configure("Panel.TFrame", background=self.colors["panel"])
        self.style.configure("TLabel", background=self.colors["bg"], foreground=self.colors["text"])
        self.style.configure("Muted.TLabel", foreground=self.colors["muted"])
        self.style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        self.style.configure("CardTitle.TLabel", font=("Segoe UI", 12, "bold"), background=self.colors["panel"])
        self.style.configure("TButton", padding=(12, 8))
        self.style.configure("Accent.TButton", background=self.colors["accent"], foreground="#ffffff", padding=(14, 9))
        self.style.map("Accent.TButton", background=[("active", "#1d4ed8")])
        self.style.configure("Treeview", rowheight=27, font=("Segoe UI", 9))
        self.style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        shell = tk.Frame(root, bg=self.colors["bg"])
        shell.pack(fill="both", expand=True)
        sidebar = tk.Frame(shell, bg=self.colors["nav"], width=220, highlightthickness=1,
                           highlightbackground=self.colors["border"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="◈  FLASH", bg=self.colors["nav"], fg=self.colors["accent"],
                 font=("Segoe UI", 19, "bold"), anchor="w", padx=20, pady=22).pack(fill="x")
        tk.Label(sidebar, text="GAMING CENTER", bg=self.colors["nav"], fg=self.colors["muted"],
                 font=("Segoe UI", 8, "bold"), anchor="w", padx=22, pady=4).pack(fill="x")
        self.content = ttk.Frame(shell, padding=(22, 18))
        self.content.pack(side="right", fill="both", expand=True)
        self.nav = {}
        for key, title in (
            ("Home","⌂   Home"), ("Games","▣   Games"),
            ("Hardware","◇   Hardware"), ("Engines","▤   Engines"),
            ("DirectX & Updates","↻   DirectX & Updates"),
            ("Anti-cheat","◇   Anti-cheat")
        ):
            button = tk.Button(sidebar, text=title, anchor="w", relief="flat", bd=0,
                bg=self.colors["nav"], fg=self.colors["text"],
                activebackground=self.colors["soft"], activeforeground=self.colors["accent"],
                padx=20, pady=12, command=lambda item=key:self.show(item))
            button.pack(fill="x", padx=8, pady=2)
            self.nav[key] = button
        tk.Frame(sidebar, bg=self.colors["border"], height=1).pack(fill="x", padx=18, pady=16)
        tk.Label(sidebar, text="LINUX-NATIVE COMPATIBILITY\nWine · Proton · Vulkan · SDL",
                 bg=self.colors["nav"], fg=self.colors["muted"], justify="left",
                 font=("Segoe UI", 8), padx=20, pady=6).pack(side="bottom", fill="x")
        self.status_var = tk.StringVar(value="Ready")
        tk.Label(root, textvariable=self.status_var, bg="#e4eaf3", fg=self.colors["muted"],
                 anchor="w", padx=16, pady=6, font=("Segoe UI", 9)).pack(side="bottom", fill="x")
        self.game_path = tk.StringVar()
        self.anticheat_path = tk.StringVar()
        self.prefix = tk.StringVar(value="default")
        self.engine_key = tk.StringVar(value="custom")
        self.runner = tk.StringVar(value="Wine")
        self.use_gamemode = tk.BooleanVar(value=True)
        self.use_mangohud = tk.BooleanVar(value=True)
        self.use_gamescope = tk.BooleanVar(value=False)
        self.fps_limit = tk.StringVar(value="0")
        self.show("Home")

    def heading(self, title, subtitle=""):
        ttk.Label(self.content, text=title, style="Title.TLabel").pack(anchor="w", pady=(0, 2))
        if subtitle:
            ttk.Label(self.content, text=subtitle, style="Muted.TLabel").pack(anchor="w", pady=(0, 16))

    def card(self, parent, title):
        frame = ttk.Frame(parent, style="Panel.TFrame", padding=16)
        frame.pack(fill="x", pady=7)
        ttk.Label(frame, text=title, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        return frame

    def show(self, page):
        for child in self.content.winfo_children():
            child.destroy()
        for key, button in self.nav.items():
            button.configure(bg=self.colors["soft"] if key == page else self.colors["nav"],
                             fg=self.colors["accent"] if key == page else self.colors["text"])
        pages = {
            "Home":self.page_home, "Games":self.page_games, "Hardware":self.page_hardware,
            "Engines":self.page_engines, "DirectX & Updates":self.page_directx_updates,
            "Anti-cheat":self.page_anticheat
        }
        pages[page]()

    def game_row(self, parent):
        ttk.Label(parent, text="Windows executable (.exe)", style="Muted.TLabel").pack(anchor="w")
        line = ttk.Frame(parent, style="Panel.TFrame")
        line.pack(fill="x", pady=(3, 10))
        ttk.Entry(line, textvariable=self.game_path).pack(side="left", fill="x", expand=True)
        ttk.Button(line, text="Choose…", command=self.browse).pack(side="left", padx=(8, 0))
        settings = ttk.Frame(parent, style="Panel.TFrame")
        settings.pack(fill="x")
        ttk.Label(settings, text="Wine prefix").grid(row=0, column=0, sticky="w")
        ttk.Entry(settings, textvariable=self.prefix, width=17).grid(row=0, column=1, padx=8, sticky="w")
        ttk.Label(settings, text="Runner").grid(row=0, column=2, sticky="w", padx=(18, 0))
        ttk.Combobox(settings, textvariable=self.runner, values=("Wine", "Steam Proton"), state="readonly", width=14).grid(row=0, column=3, padx=8, sticky="w")
        ttk.Label(settings, text="Engine profile").grid(row=0, column=4, sticky="w", padx=(12, 0))
        keys = [item["key"] for item in self.core.engine_compatibility_catalog()]
        ttk.Combobox(settings, textvariable=self.engine_key, values=keys, state="readonly", width=16).grid(row=0, column=5, padx=8, sticky="w")
        options = ttk.Frame(parent, style="Panel.TFrame")
        options.pack(fill="x", pady=(10, 0))
        ttk.Checkbutton(options, text="GameMode", variable=self.use_gamemode).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(options, text="MangoHud", variable=self.use_mangohud).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(options, text="Gamescope", variable=self.use_gamescope).pack(side="left", padx=(0, 12))
        ttk.Label(options, text="FPS cap (0 = unlimited)").pack(side="left", padx=(12, 5))
        ttk.Combobox(options, textvariable=self.fps_limit, values=("0","30","45","60","90","120","144","165","240"), width=7).pack(side="left")

    def browse(self):
        chosen = filedialog.askopenfilename(title="Select Windows game executable",
                  filetypes=[("Windows executable","*.exe"),("All files","*")])
        if chosen:
            self.game_path.set(chosen)

    def launch(self):
        path = self.game_path.get().strip()
        name = self.prefix.get().strip() or "default"
        if not path:
            messagebox.showwarning("Select a game", "Choose a Windows .exe file first.")
            return
        try:
            fps = int(self.fps_limit.get())
            self.core.validate_prefix_name(name)
            self.core.get_engine_profile(self.engine_key.get())
        except Exception as exc:
            messagebox.showerror("Invalid game configuration", str(exc))
            return
        runner = "proton" if self.runner.get() == "Steam Proton" else "wine"
        def worker():
            try:
                if runner == "proton":
                    self.core.prepare_proton_prefix(name)
                elif not self.core.prefix_path(name).exists():
                    self.root.after(0, lambda:self.status_var.set("Creating Wine prefix…"))
                    self.core.initialize_prefix(name)
                self.core.launch_game(path, [], name=name, performance=self.use_gamemode.get(),
                    mangohud=self.use_mangohud.get(), gamescope=self.use_gamescope.get(),
                    fps_limit=fps, runner=runner)
                self.root.after(0, lambda:self.status_var.set("Game process exited."))
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc):messagebox.showerror("Launch failed", msg))
        threading.Thread(target=worker, daemon=True).start()
        self.status_var.set("Launching game…")

    def page_home(self):
        self.heading("Gaming", "Your Windows game compatibility workspace on Kali Linux")
        status = self.core.build_status()
        row = ttk.Frame(self.content)
        row.pack(fill="x", pady=5)
        for title, value in (("Compatibility","Wine / Proton"),
            ("Graphics","DXVK · VKD3D-Proton"),
            ("Input",str(len(status["input"]["input_devices"])) + " devices visible"),
            ("Engine profiles",str(status["engine_profiles"]))):
            box = ttk.Frame(row, style="Panel.TFrame", padding=14)
            box.pack(side="left", fill="both", expand=True, padx=(0, 8))
            ttk.Label(box, text=title, style="Muted.TLabel").pack(anchor="w")
            ttk.Label(box, text=value, style="CardTitle.TLabel").pack(anchor="w", pady=(5, 0))
        c = self.card(self.content, "Quick launch")
        self.game_row(c)
        ttk.Button(c, text="Launch game", style="Accent.TButton", command=self.launch).pack(anchor="w", pady=12)
        c2 = self.card(self.content, "Compatibility boundary")
        ttk.Label(c2, text="Wine/Proton translates Windows user-mode APIs. This is not a Windows 11 shell, "
            "Windows NT kernel emulator, or a universal anti-cheat solution.",
            wraplength=900, style="Muted.TLabel").pack(anchor="w")

    def page_games(self):
        self.heading("Games", "Create isolated Wine prefixes and launch Windows executables")
        c = self.card(self.content, "Game profile")
        self.game_row(c)
        buttons = ttk.Frame(c, style="Panel.TFrame")
        buttons.pack(anchor="w", pady=12)
        ttk.Button(buttons, text="Initialize prefix", command=self.initialize).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Launch", style="Accent.TButton", command=self.launch).pack(side="left")
        ttk.Button(buttons, text="Agility inspection", command=self.inspect_agility).pack(side="left", padx=8)
        note = self.card(self.content, "Engine compatibility")
        ttk.Label(note, text="The engine selector provides graphics/API guidance only. It does not patch game engines, "
            "disable anti-cheat, or guarantee a title will launch.", wraplength=900, style="Muted.TLabel").pack(anchor="w")

    def initialize(self):
        name = self.prefix.get().strip() or "default"
        def worker():
            try:
                result = self.core.initialize_prefix(name)
                self.root.after(0, lambda:messagebox.showinfo("Wine prefix", result))
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc):messagebox.showerror("Prefix initialization failed", msg))
        threading.Thread(target=worker, daemon=True).start()
        self.status_var.set("Initializing prefix…")

    def page_hardware(self):
        self.heading("Hardware", "USB · Bluetooth · HID · gamepads · joysticks · keyboard and mouse")
        report = self.core.input_device_report()
        table = ttk.Treeview(self.content, columns=("type","handlers"), show="tree headings", height=12)
        table.heading("#0", text="Device")
        table.heading("type", text="Type")
        table.heading("handlers", text="Linux input nodes")
        table.column("#0", width=350)
        table.column("type", width=190)
        table.column("handlers", width=220)
        table.pack(fill="both", expand=True, pady=6)
        for item in report["input_devices"]:
            table.insert("", "end", text=item["name"], values=(item["type"],", ".join(item["handlers"])))
        c = self.card(self.content, "USB and Bluetooth discovery")
        for label, key in (("USB","usb_devices"),("Bluetooth","bluetooth_devices"),
                           ("SDL gamepads","sdl_gamepad_devices"),("HID raw nodes","hidraw_devices")):
            ttk.Label(c, text=f"{label}: {len(report[key])}", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(c, text=report["note"], wraplength=900, style="Muted.TLabel").pack(anchor="w", pady=(8,0))
        ttk.Button(self.content, text="Refresh report", command=lambda:self.show("Hardware")).pack(anchor="w", pady=8)

    def page_engines(self):
        self.heading("Game engines", "Graphics API routes and known compatibility blockers")
        layout = ttk.Frame(self.content)
        layout.pack(fill="both", expand=True)
        left = ttk.Frame(layout, style="Panel.TFrame", padding=10)
        left.pack(side="left", fill="y", padx=(0,12))
        right = ttk.Frame(layout, style="Panel.TFrame", padding=16)
        right.pack(side="left", fill="both", expand=True)
        listing = tk.Listbox(left, width=27, height=22, bd=0, highlightthickness=0,
            bg=self.colors["panel"], fg=self.colors["text"],
            selectbackground=self.colors["soft"], selectforeground=self.colors["accent"])
        listing.pack(fill="y")
        profiles = self.core.engine_compatibility_catalog()
        detail = tk.Text(right, wrap="word", bd=0, height=24, bg=self.colors["panel"],
                         fg=self.colors["text"], font=("Segoe UI",10))
        detail.pack(fill="both", expand=True)
        for item in profiles:
            listing.insert("end", item["name"])
        def selected(_event=None):
            index = listing.curselection()
            if not index:
                return
            item = profiles[index[0]]
            self.engine_key.set(item["key"])
            text = (f"{item['name']}\n\nSupport classification: {item['support_level']}\n\n"
                    f"Graphics APIs: {', '.join(item['graphics_apis'])}\n\n"
                    f"Translation path: {item['translation_path']}\n\n"
                    f"Caveats: {item['caveats']}\n\n"
                    "Compatibility varies by exact game build, launcher, runtime, DRM, GPU driver and anti-cheat.")
            detail.configure(state="normal")
            detail.delete("1.0","end")
            detail.insert("1.0",text)
            detail.configure(state="disabled")
        listing.bind("<<ListboxSelect>>", selected)
        listing.selection_set(0)
        selected()

    def page_anticheat(self):
        self.heading("Anti-cheat preflight", "Identify known protection files and check the correct compatibility route")
        c = self.card(self.content, "Select a game folder")
        ttk.Label(c, text="Choose the game's installation directory or select the executable on the Games page.",
                  style="Muted.TLabel", wraplength=900).pack(anchor="w")
        line = ttk.Frame(c, style="Panel.TFrame")
        line.pack(fill="x", pady=(8, 8))
        ttk.Entry(line, textvariable=self.anticheat_path).pack(side="left", fill="x", expand=True)
        ttk.Button(line, text="Choose folder", command=self.browse_anticheat).pack(side="left", padx=(8, 0))
        ttk.Button(line, text="Use selected game", command=self.use_game_for_anticheat).pack(side="left", padx=(8, 0))
        ttk.Button(c, text="Scan anti-cheat markers", style="Accent.TButton",
                   command=self.scan_anticheat).pack(anchor="w")
        note = self.card(self.content, "What this scan can and cannot tell you")
        ttk.Label(note, text=(
            "This is a bounded filename scan, not a live attestation or a guarantee of compatibility. "
            "Easy Anti-Cheat and BattlEye can work with Proton only when the publisher enables support "
            "for that exact game. Windows kernel anti-cheat cannot be loaded by Wine/Proton. "
            "A Windows VM may still be rejected. FLASH never disables, spoofs, hides from, or modifies anti-cheat."
        ), wraplength=900, style="Muted.TLabel").pack(anchor="w")
        result = self.card(self.content, "Preflight result")
        self.anticheat_output = tk.Text(result, height=13, wrap="word", bd=0,
                                        bg=self.colors["panel"], fg=self.colors["text"],
                                        font=("Segoe UI", 9))
        self.anticheat_output.pack(fill="both", expand=True)
        self.anticheat_output.insert("1.0", "Choose a game folder and run the preflight scan.")
        self.anticheat_output.configure(state="disabled")

    def browse_anticheat(self):
        chosen = filedialog.askdirectory(title="Select game installation directory")
        if chosen:
            self.anticheat_path.set(chosen)

    def use_game_for_anticheat(self):
        path = self.game_path.get().strip()
        if path:
            self.anticheat_path.set(path)
        else:
            messagebox.showinfo("Select a game", "Choose a game executable on the Games page first.")

    def scan_anticheat(self):
        path = self.anticheat_path.get().strip() or self.game_path.get().strip()
        if not path:
            messagebox.showwarning("Select a game", "Choose a game folder or executable first.")
            return
        output = getattr(self, "anticheat_output", None)
        if output is None:
            return
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", "Scanning bounded game-directory file names…")
        output.configure(state="disabled")
        self.status_var.set("Running anti-cheat preflight…")
        def worker():
            try:
                report = self.core.anti_cheat_preflight(path)
                lines = [
                    "Classification: " + report["classification"],
                    "Game folder: " + report["game_root"],
                    "Files examined: " + str(report["files_scanned"]),
                    "",
                    "Detected protections:"
                ]
                if report["detected"]:
                    for item in report["detected"]:
                        lines.append("- " + item["name"] + " [" + item["support"] + "]")
                        lines.append("  " + item["reason"])
                        for evidence in item["evidence"]:
                            lines.append("  Evidence: " + evidence)
                        if item["official_reference"]:
                            lines.append("  Reference: " + item["official_reference"])
                else:
                    lines.append("- No recognized anti-cheat filenames found.")
                if report["windows_driver_files"]:
                    lines.extend(["", "Windows driver filename markers:"] +
                                 ["- " + item for item in report["windows_driver_files"]])
                lines.extend(["", "Recommendation:", report["recommendation"], "",
                              "Limitations:"] + ["- " + item for item in report["limitations"]])
                lines.extend(["", report["policy"]])
                content = "\n".join(lines)
                def update_ui():
                    widget = getattr(self, "anticheat_output", None)
                    if widget is not None and widget.winfo_exists():
                        widget.configure(state="normal")
                        widget.delete("1.0", "end")
                        widget.insert("1.0", content)
                        widget.configure(state="disabled")
                    self.status_var.set("Anti-cheat preflight complete.")
                self.root.after(0, update_ui)
            except Exception as exc:
                def show_error(message=str(exc)):
                    messagebox.showerror("Anti-cheat scan failed", message)
                    self.status_var.set("Anti-cheat preflight failed.")
                self.root.after(0, show_error)
        threading.Thread(target=worker, daemon=True).start()

    def page_directx_updates(self):
        self.heading("DirectX & updates", "Agility SDK awareness, D3D12 translation, and managed application updates")
        status = self.core.directx_agility_status()
        c = self.card(self.content, "DirectX 12 Agility SDK · Retail " + status["latest_retail"])
        ttk.Label(c, text=f"D3D12SDKVersion: {status['d3d12sdk_version']}  ·  Released: {status['release_date']}\n"
            f"Latest preview: {status['latest_preview']}", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(c, text="Agility SDK is an app-local Windows runtime selected by game exports. "
            "It is not a Linux driver and cannot be installed globally into Wine. VKD3D-Proton has "
            "its own D3D12 implementation; it does not guarantee every Agility SDK feature.",
            wraplength=900, style="Muted.TLabel").pack(anchor="w", pady=8)
        row = ttk.Frame(c, style="Panel.TFrame")
        row.pack(anchor="w")
        ttk.Button(row, text="Inspect selected game", command=self.inspect_agility).pack(side="left", padx=(0,8))
        ttk.Button(row, text="Download SDK developer package", command=self.download_agility).pack(side="left")
        c2 = self.card(self.content, "FLASH auto-update")
        timer = Path.home()/".config/systemd/user/flash-windows-gaming-kali-update.timer"
        timer_state = "Enabled (weekly)" if timer.is_file() else "Not installed"
        ttk.Label(c2, text=f"User systemd timer: {timer_state}\nUpdates FLASH core and UI. "
            "Wine, Steam/Proton, Mesa and system packages use their own update channels.",
            wraplength=900, style="Muted.TLabel").pack(anchor="w")
        actions = ttk.Frame(c2, style="Panel.TFrame")
        actions.pack(anchor="w", pady=8)
        ttk.Button(actions, text="Check updates", command=self.check_updates).pack(side="left", padx=(0,8))
        ttk.Button(actions, text="Update now", style="Accent.TButton", command=self.update_now).pack(side="left")

    def inspect_agility(self):
        try:
            info = self.core.directx_agility_status(self.game_path.get().strip() or None)
            game = info.get("game")
            message = (f"Latest retail SDK: {info['latest_retail']} (SDK version {info['d3d12sdk_version']})\n\n"
                f"{info['linux_status']}\n\n"
                + (f"Game inspection:\n{game}\n\n" if game else "Select a .exe on the Games page to inspect app-local redist files.\n\n")
                + info["wine_compatibility"])
            messagebox.showinfo("DirectX Agility SDK", message)
        except Exception as exc:
            messagebox.showerror("Agility inspection failed", str(exc))

    def download_agility(self):
        def worker():
            try:
                result = self.core.download_agility_sdk_reference()
                self.root.after(0, lambda:messagebox.showinfo("SDK package downloaded",
                    f"Agility SDK {result['version']} developer reference:\n{result['path']}\n\n"
                    "This does not install Microsoft's Windows D3D12 runtime into Wine."))
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc):messagebox.showerror("SDK download failed", msg))
        threading.Thread(target=worker, daemon=True).start()
        self.status_var.set("Downloading official SDK package…")

    def check_updates(self):
        def worker():
            try:
                result = self.core.update_flash_files(apply=False)
                self.root.after(0, lambda:messagebox.showinfo("FLASH updates",
                    f"Latest Git commit: {result['latest_commit']}\n\n{result['note']}"))
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc):messagebox.showerror("Update check failed", msg))
        threading.Thread(target=worker, daemon=True).start()
        self.status_var.set("Checking GitHub for updates…")

    def update_now(self):
        if not messagebox.askyesno("Update FLASH", "Apply verified FLASH core and UI updates? A backup will be kept."):
            return
        def worker():
            try:
                result = self.core.update_flash_files(apply=True)
                self.root.after(0, lambda:messagebox.showinfo("FLASH updated",
                    f"Updated to {result['latest_commit']}\nBackup: {result['backup_directory']}\n\nRestart the UI to load changes."))
            except Exception as exc:
                self.root.after(0, lambda msg=str(exc):messagebox.showerror("Update failed", msg))
        threading.Thread(target=worker, daemon=True).start()
        self.status_var.set("Applying verified update…")


def main():
    core = load_core()
    root = tk.Tk()
    FlashGamingUI(root, core)
    root.mainloop()


if __name__ == "__main__":
    main()
