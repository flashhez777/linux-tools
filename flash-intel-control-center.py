#!/usr/bin/env python3
"""FLASH Intel Graphics Control Center — IGCC-inspired Linux desktop UI.

This is an independent Linux control panel. It only exposes driver-backed
controls as active. Video adjustments are exported as an optional MPV profile.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shlex
import subprocess
import stat
import sys
import tempfile
import time
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    import flash_intel_kernel_backend as kernel_backend
except ImportError:
    kernel_backend = None

try:
    import flash_intel_autotune as autotune_backend
except ImportError:
    autotune_backend = None

try:
    import flash_intel_color_pipeline as color_pipeline
except ImportError:
    color_pipeline = None

try:
    import flash_intel_ctm_restore as ctm_restore
except ImportError:
    ctm_restore = None

try:
    import flash_intel_ddc as ddc_controls
except ImportError:
    ddc_controls = None

try:
    import flash_intel_display_backend as display_backend
except ImportError:
    display_backend = None

try:
    import flash_intel_memory_backend as memory_backend
except ImportError:
    memory_backend = None

try:
    import flash_intel_gaming_backend as gaming_backend
except ImportError:
    gaming_backend = None

try:
    import flash_gpu_control_backend as gpu_control_backend
except ImportError:
    gpu_control_backend = None

try:
    import flash_gpu_color_backend as gpu_color_backend
except ImportError:
    gpu_color_backend = None

try:
    import flash_fan_control_backend as fan_control_backend
except ImportError:
    fan_control_backend = None

SYSTEM_KERNEL_HELPER = Path("/usr/libexec/flash-intel-kernel-control")
SYSTEM_KMS_CTM_HELPER = Path("/usr/libexec/flash-intel-kms-ctm")
CTM_HELPER_PATH = Path(__file__).with_name("flash-intel-color-ctm-helper")

APP_NAME = "FLASH Intel Graphics Control Center"
BG = "#071b2d"
SIDEBAR = "#082641"
PANEL = "#0b3152"
PANEL_ALT = "#0e3c62"
ACCENT = "#16a6d8"
ACCENT_HI = "#38c5ed"
TEXT = "#edf6fc"
MUTED = "#9bb6c9"
BORDER = "#174b70"
GOOD = "#50c99a"
WARN = "#e7b65a"
BAD = "#f07878"
NEUTRAL_COLOR = {
    "BRIGHTNESS": 0.0, "CONTRAST": 100.0, "GAMMA": 1.0,
    "RED": 100.0, "GREEN": 100.0, "BLUE": 100.0,
    "HUE": 0.0, "SATURATION": 100.0, "TEMPERATURE": 6500.0,
}
VIDEO_DEFAULTS = {
    "brightness": 0.0, "contrast": 0.0, "hue": 0.0,
    "saturation": 0.0, "gamma": 0.0, "sharpness": 0.0,
    "denoise": 0.0,
}
START_MARK = "# >>> FLASH IGCC VIDEO PROFILE >>>"
END_MARK = "# <<< FLASH IGCC VIDEO PROFILE <<<"
GAMING_OVERLAY_METRICS = (
    "fps", "frame_timing", "gpu_stats", "cpu_stats",
    "gpu_temp", "gpu_junction_temp", "gpu_fan", "gpu_name",
    "gpu_core_clock", "gpu_mem_clock", "gpu_power", "gpu_power_limit",
    "gpu_voltage", "vram", "ram", "swap", "battery", "io_read", "io_write",
    "cpu_temp", "cpu_power", "cpu_mhz", "core_load", "refresh_rate",
    "resolution", "present_mode", "vulkan_driver", "gamemode",
    "throttling_status", "throttling_status_graph",
)
VKBASALT_EFFECTS = ("cas", "dls", "fxaa", "smaa")
DEFAULT_GAMING_OVERLAY_METRICS = {"fps", "frame_timing", "gpu_stats", "cpu_stats"}
GAMING_UPSCALER_OPTIONS = {
    "Off": "off",
    "Gamescope FSR 1 (spatial)": "gamescope-fsr",
    "Gamescope NIS": "gamescope-nis",
    "DLSS (game-integrated; enable in game)": "native-dlss",
    "FSR (game-integrated; enable in game)": "native-fsr",
    "XeSS (game-integrated; enable in game)": "native-xess",
}


def run(args: list[str], timeout: int = 12) -> subprocess.CompletedProcess[str]:
    """Run a local utility without a shell or interpolated command string."""
    try:
        return subprocess.run(
            args, text=True, capture_output=True, timeout=timeout, check=False,
            shell=False, env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 127, "", str(exc))


def read_kv(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                data[key.strip()] = value.strip()
    except OSError:
        pass
    return data


class ControlCenter(tk.Tk):
    def __init__(self, cli_path: str, *, smoke_test: bool = False):
        _log_startup_event(
            f"Creating Tk root with Python {sys.version.split()[0]} and Tcl/Tk {tk.TclVersion}/{tk.TkVersion}"
        )
        super().__init__()
        _log_startup_event("Tk root created")
        self.smoke_test = bool(smoke_test)
        self.cli = str(Path(cli_path).expanduser())
        self.config_dir = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "flash-intel-color"
        self.config_file = self.config_dir / "settings.conf"
        self.profiles_file = self.config_dir / "profiles.json"
        self.gaming_profiles_file = self.config_dir / "gaming-profiles.json"
        self.ctm_state_file = self.config_dir / "ctm-state.json"
        self.display_layout_file = self.config_dir / "display-layout.json"
        # The root-owned boot service uses this canonical per-user location independent of XDG_CONFIG_HOME.
        self.hardware_settings_file = Path.home() / ".config" / "flash-intel-color" / "hardware-settings.json"
        self.autotune_state_file = self.config_dir / "auto-tune-last.json"
        self._auto_tune_current_plan: dict[str, object] | None = None
        self.autotune_profile_var = tk.StringVar(value="auto")
        self.state_dir = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "flash-intel-color"
        self.video_dir = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "mpv"
        self.color = dict(NEUTRAL_COLOR)
        self.color.update({k: self._number(v, NEUTRAL_COLOR.get(k, 0.0)) for k, v in read_kv(self.config_file).items() if k in NEUTRAL_COLOR})
        self.video = dict(VIDEO_DEFAULTS)
        self.video_enabled = tk.BooleanVar(value=True)
        self.sharp_enabled = tk.BooleanVar(value=False)
        self.hwdec_enabled = tk.BooleanVar(value=True)
        self.interpolation_enabled = tk.BooleanVar(value=False)
        self.denoise_enabled = tk.BooleanVar(value=False)
        self.deinterlace_enabled = tk.BooleanVar(value=False)
        self.deband_enabled = tk.BooleanVar(value=False)
        self.skin_enabled = tk.BooleanVar(value=False)
        self.video_profile_var = tk.StringVar(value="Standard")
        self.video_scaler_var = tk.StringVar(value="Lanczos")
        self.video_tone_map_var = tk.StringVar(value="Auto")
        self.video_hdr_mode_var = tk.StringVar(value="Automatic (Wayland)")
        self.performance_auto = tk.BooleanVar(value=False)
        self._performance_refresh_id: str | None = None
        self._engine_samples: dict[str, dict[str, float]] = {}
        self._last_engine_sample: float | None = None
        self.rgb_mode = tk.StringVar(value="RGB")
        self.output_var = tk.StringVar()
        self.icc_device_var = tk.StringVar(value="")
        self.icc_profile_var = tk.StringVar(value="")
        self.profile_var = tk.StringVar(value="Default")
        self.mode_var = tk.StringVar()
        self.rate_var = tk.StringVar()
        self.rotation_var = tk.StringVar(value="normal")
        self.scale_var = tk.StringVar(value="1.0x1.0")
        self.layout_relation_var = tk.StringVar(value="right-of")
        self.layout_reference_var = tk.StringVar(value="")
        self.custom_width_var = tk.StringVar(value="")
        self.custom_height_var = tk.StringVar(value="")
        self.custom_refresh_var = tk.StringVar(value="")
        self.custom_timing_var = tk.StringVar(value="Automatic")
        self._gpu_frequency_previous: dict[str, dict[str, int | None]] = {}
        self.last_custom_modeline: dict[str, object] | None = None
        self.colorspace_var = tk.StringVar(value="Default")
        self.ddc_display_number: int | None = None
        self.ddc_detected_values: dict[int, dict[str, int]] = {}
        self.ddc_value_vars: dict[int, tk.IntVar] = {}
        self._ctm_live_apply_id: str | None = None
        self._live_color_apply_id: str | None = None
        self._color_slider_vars: dict[str, tk.DoubleVar] = {}
        self._color_saved_values: dict[str, float] = dict(self.color)
        self._color_preview_status_label: tk.Label | None = None
        self._live_color_preview_active = False
        self.preferred_display_tab = "General"
        self.page = "Home"
        self.display_tabs: ttk.Notebook | None = None
        self.content: tk.Frame | None = None
        self.nav_buttons: dict[str, tk.Button] = {}
        self.gaming_profile_var = tk.StringVar(value="")
        self.gaming_gpu_var = tk.StringVar(value="default")
        self.gaming_mangohud_var = tk.BooleanVar(value=False)
        self.gaming_shader_cache_var = tk.BooleanVar(value=True)
        self.gaming_fps_var = tk.StringVar(value="0")
        self.gaming_shader_cache_size_var = tk.StringVar(value="1G")
        self.gaming_mesa_glthread_var = tk.BooleanVar(value=False)
        self.gaming_gamemode_var = tk.BooleanVar(value=False)
        self.gaming_vulkan_present_mode_var = tk.StringVar(value="driver")
        self.gaming_vkbasalt_var = tk.BooleanVar(value=False)
        self.gaming_vkbasalt_effects_vars = {
            effect: tk.BooleanVar(value=effect == "cas") for effect in VKBASALT_EFFECTS
        }
        self.gaming_vkbasalt_cas_sharpness_var = tk.StringVar(value="0.4")
        self.gaming_upscaler_var = tk.StringVar(value="off")
        self.gaming_render_scale_var = tk.StringVar(value="67")
        self.gaming_upscaler_sharpness_var = tk.StringVar(value="5")
        self.gaming_gamescope_scaler_var = tk.StringVar(value="auto")
        self.gaming_mangohud_vsync_var = tk.StringVar(value="driver")
        self.gaming_mangohud_gl_vsync_var = tk.StringVar(value="driver")
        self.gaming_mangohud_vsync_display_var: tk.StringVar | None = None
        self.gaming_mangohud_gl_vsync_display_var: tk.StringVar | None = None
        self.gaming_overlay_metrics_vars = {
            metric: tk.BooleanVar(value=metric in DEFAULT_GAMING_OVERLAY_METRICS)
            for metric in GAMING_OVERLAY_METRICS
        }
        self.gaming_profiles: list[dict[str, object]] = []
        self.page_errors: dict[str, str] = {}
        self.outputs = self.detect_outputs()
        _log_startup_event(f"Initial display query completed ({len(self.outputs)} connected output(s))")
        self.title(APP_NAME)
        screen_width = max(480, int(self.winfo_screenwidth()))
        screen_height = max(400, int(self.winfo_screenheight()))
        window_width = min(1220, max(480, screen_width - 40))
        window_height = min(820, max(400, screen_height - 80))
        x = max(0, (screen_width - window_width) // 2)
        y = max(0, (screen_height - window_height) // 2)
        self.geometry(f"{window_width}x{window_height}+{x}+{y}")
        self.minsize(min(1000, window_width), min(680, window_height))
        self.configure(bg=BG)
        self._configure_style()
        self._build_shell()
        self.protocol("WM_DELETE_WINDOW", self._close_control_center)
        self.show_page("Home")
        self.deiconify()
        self.update_idletasks()
        _log_startup_event("Home page construction finished; initial window deiconified")
        self.after_idle(self._raise_initial_window)
        if not self.smoke_test and not self.is_wayland_session():
            self.after(900, self.restore_saved_ctm_profiles)

    def _raise_initial_window(self) -> None:
        """Map the main window after Tk has entered its event loop."""
        try:
            self.deiconify()
            self.lift()
            self.update_idletasks()
            _log_startup_event(f"Tk window mapped (viewable={bool(self.winfo_viewable())})")
        except tk.TclError as exc:
            _log_startup_event(f"Window map callback failed: {exc}")

    def _close_control_center(self) -> None:
        """Attempt to restore an uncommitted preview, but always close the window."""
        try:
            if self._live_color_preview_active:
                self.restore_color_preview()
        except Exception as exc:
            print(f"FLASH: could not fully restore the temporary color preview: {exc}", file=sys.stderr)
        finally:
            try:
                self.destroy()
            except tk.TclError:
                pass

    def report_callback_exception(
        self, exc: type[BaseException], value: BaseException, tb: object
    ) -> None:
        """Persist Tk callback failures instead of losing them in a hidden stderr."""
        log_path = _log_startup_failure(value, tb)
        print(f"FLASH GUI action failed: {value}", file=sys.stderr)
        if log_path:
            print(f"GUI diagnostics: {log_path}", file=sys.stderr)

    @staticmethod
    def _number(value: object, default: float) -> float:
        try:
            n = float(value)
            return n if n == n and abs(n) != float("inf") else default
        except (TypeError, ValueError):
            return default

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=SIDEBAR, foreground=MUTED,
                        padding=(18, 10), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", PANEL_ALT)],
                  foreground=[("selected", TEXT)])
        style.configure("TCombobox", fieldbackground=PANEL_ALT, background=PANEL_ALT,
                        foreground=TEXT, arrowcolor=TEXT, padding=6)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL_ALT)],
                  foreground=[("readonly", TEXT)])
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT)
        style.map("TCheckbutton", background=[("active", PANEL)],
                  foreground=[("active", TEXT)])

    def _build_shell(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        sidebar = tk.Frame(self, bg=SIDEBAR, width=205)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill="x", padx=20, pady=(24, 28))
        tk.Label(brand, text="FLASH", bg=SIDEBAR, fg=ACCENT_HI,
                 font=("Arial", 19, "bold")).pack(anchor="w")
        tk.Label(brand, text="INTEL GRAPHICS CONTROL CENTER", bg=SIDEBAR, fg=TEXT,
                 font=("Arial", 9, "bold")).pack(anchor="w", pady=(1, 0))
        tk.Label(brand, text="FLASH iGPU EDITION • INTEL / AMD / MESA", bg=SIDEBAR, fg=MUTED,
                 font=("Arial", 8)).pack(anchor="w", pady=(6, 0))

        for label in ("Home", "Auto-Tune", "Graphics", "GPU Control", "Display", "Video", "Performance", "System", "Support", "Preferences"):
            button = tk.Button(
                sidebar, text="   " + label, anchor="w", relief="flat",
                borderwidth=0, bg=SIDEBAR, fg=MUTED, activebackground=PANEL_ALT,
                activeforeground=TEXT, font=("Arial", 10, "bold"),
                padx=16, pady=13, command=lambda p=label: self.show_page(p),
            )
            button.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[label] = button

        tk.Frame(sidebar, bg=BORDER, height=1).pack(fill="x", padx=18, pady=(22, 12))
        tk.Label(sidebar, text="LINUX NATIVE  •  FLASH", bg=SIDEBAR, fg=MUTED,
                 font=("Arial", 8)).pack(side="bottom", anchor="w", padx=20, pady=18)

        main = tk.Frame(self, bg=BG)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)
        top = tk.Frame(main, bg=BG, height=64)
        top.grid(row=0, column=0, sticky="ew", padx=28, pady=(18, 8))
        top.grid_columnconfigure(0, weight=1)
        self.page_title = tk.Label(top, text="Home", bg=BG, fg=TEXT,
                                   font=("Arial", 20, "bold"))
        self.page_title.grid(row=0, column=0, sticky="w")
        self.session_label = tk.Label(top, text=self.session_name(), bg=BG, fg=MUTED,
                                      font=("Arial", 9))
        self.session_label.grid(row=0, column=1, sticky="e")
        self.content_canvas = tk.Canvas(main, bg=BG, highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(main, orient="vertical", command=self.content_canvas.yview)
        self.content_canvas.configure(yscrollcommand=scrollbar.set)
        self.content_canvas.grid(row=1, column=0, sticky="nsew", padx=(28, 0), pady=(0, 24))
        scrollbar.grid(row=1, column=1, sticky="ns", padx=(0, 14), pady=(0, 24))
        self.content = tk.Frame(self.content_canvas, bg=BG)
        self.content_window = self.content_canvas.create_window(
            (0, 0), window=self.content, anchor="nw"
        )
        self.content.bind("<Configure>", self._update_scroll_region)
        self.content_canvas.bind("<Configure>", self._resize_content)
        self.content_canvas.bind_all("<MouseWheel>", self._mousewheel)
        self.content_canvas.bind_all("<Button-4>", self._scroll_up)
        self.content_canvas.bind_all("<Button-5>", self._scroll_down)

    def _update_scroll_region(self, _event: tk.Event | None = None) -> None:
        self.content_canvas.configure(scrollregion=self.content_canvas.bbox("all"))

    def _resize_content(self, event: tk.Event) -> None:
        self.content_canvas.itemconfigure(self.content_window, width=event.width)

    def _mousewheel(self, event: tk.Event) -> None:
        delta = int(-1 * (event.delta / 120)) if event.delta else 0
        if delta:
            self.content_canvas.yview_scroll(delta, "units")

    def _scroll_up(self, _event: tk.Event) -> None:
        self.content_canvas.yview_scroll(-1, "units")

    def _scroll_down(self, _event: tk.Event) -> None:
        self.content_canvas.yview_scroll(1, "units")

    @staticmethod
    def session_name() -> str:
        session = os.environ.get("XDG_SESSION_TYPE", "unknown").upper()
        return f"{session} SESSION  •  LINUX"

    def card(self, parent: tk.Widget, title: str | None = None) -> tk.Frame:
        frame = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER,
                         highlightthickness=1, bd=0)
        if title:
            tk.Label(frame, text=title.upper(), bg=PANEL, fg=ACCENT_HI,
                     font=("Arial", 9, "bold")).pack(anchor="w", padx=16, pady=(14, 8))
        return frame

    def label(self, parent: tk.Widget, text: str, *, size: int = 10,
              color: str = TEXT, bold: bool = False, bg: str = PANEL,
              **kwargs: object) -> tk.Label:
        return tk.Label(parent, text=text, bg=bg, fg=color,
                        font=("Arial", size, "bold" if bold else "normal"),
                        justify="left", anchor="w", **kwargs)

    def action_button(self, parent: tk.Widget, text: str,
                      command: object, *, primary: bool = False) -> tk.Button:
        return tk.Button(
            parent, text=text, command=command, relief="flat", bd=0,
            bg=ACCENT if primary else PANEL_ALT, fg="#ffffff",
            activebackground=ACCENT_HI, activeforeground="#061a2b",
            font=("Arial", 9, "bold"), padx=15, pady=9, cursor="hand2",
        )

    def show_page(self, name: str) -> None:
        if self.page == "Performance" and self._performance_refresh_id is not None:
            try:
                self.after_cancel(self._performance_refresh_id)
            except tk.TclError:
                pass
            self._performance_refresh_id = None
        self.page = name
        self.page_title.configure(text=name)
        for key, btn in self.nav_buttons.items():
            btn.configure(bg=PANEL_ALT if key == name else SIDEBAR,
                          fg=TEXT if key == name else MUTED)
        assert self.content is not None
        for child in self.content.winfo_children():
            child.destroy()
        # Navigation labels are presentation strings (for example
        # "Auto-Tune"), while Python method names use underscores.
        builder_name = "build_" + name.casefold().replace(" ", "_").replace("-", "_")
        # Resolve against the class itself, not Tk's dynamic Tcl attribute
        # namespace. Only methods declared by this UI class are valid pages.
        builder = getattr(type(self), builder_name, None)
        if not callable(builder):
            raise ValueError(f"Unknown control-center page: {name!r}")
        try:
            builder(self)
            self.page_errors.pop(name, None)
            _log_startup_event(f"Page rendered successfully: {name}")
        except Exception as exc:
            self.page_errors[name] = f"{type(exc).__name__}: {exc}"
            log_path = _log_startup_failure(exc)
            _log_startup_event(f"Page rendering failed: {name}: {type(exc).__name__}: {exc}")
            for child in self.content.winfo_children():
                child.destroy()
            self.page_title.configure(text="Startup recovery")
            panel = tk.Frame(
                self.content, bg=PANEL, highlightbackground=BORDER, highlightthickness=1,
            )
            panel.pack(fill="x", padx=4, pady=18)
            tk.Label(
                panel, text=f"STARTUP RECOVERY — {name} could not be loaded",
                bg=PANEL, fg=BAD, font=("Arial", 15, "bold"),
            ).pack(anchor="w", padx=18, pady=(18, 8))
            tk.Label(
                panel, text=f"{type(exc).__name__}: {exc}",
                bg=PANEL, fg=TEXT, justify="left", anchor="w", wraplength=850,
            ).pack(fill="x", padx=18, pady=6)
            tk.Label(
                panel,
                text=f"Detailed diagnostics: {log_path or 'startup log could not be written'}",
                bg=PANEL, fg=MUTED, justify="left", anchor="w", wraplength=850,
            ).pack(fill="x", padx=18, pady=6)
            actions = tk.Frame(panel, bg=PANEL)
            actions.pack(anchor="w", padx=18, pady=(10, 18))
            tk.Button(
                actions, text="RETURN TO HOME",
                command=lambda: self.show_page("Home"),
                bg=ACCENT, fg="#061a2b", relief="flat", padx=16, pady=8,
            ).pack(side="left", padx=(0, 8))
            tk.Button(
                actions, text="RETRY THIS PAGE",
                command=lambda page=name: self.show_page(page),
                bg=PANEL_ALT, fg=TEXT, relief="flat", padx=16, pady=8,
            ).pack(side="left")

    def detect_gpu(self) -> list[str]:
        """Discover all supported PCI display adapters without assuming a dGPU."""
        found: list[str] = []
        if gpu_control_backend is not None:
            try:
                devices = gpu_control_backend.detect_gpu_devices()
            except (OSError, RuntimeError, ValueError):
                devices = []
            for device in devices:
                vendor = str(device.get("vendor") or "Unknown")
                pci_address = str(device.get("pci_address") or "unknown")
                device_id = str(device.get("device_id") or "unknown")
                driver = str(device.get("driver") or "unbound")
                found.append(
                    f"{vendor} graphics controller  •  {pci_address}  •  "
                    f"{device_id}  •  {driver}"
                )
            if found:
                return found

        # Fallback discovery is still vendor-neutral and read-only.
        pci = Path("/sys/bus/pci/devices")
        if pci.exists():
            for dev in sorted(pci.glob("*")):
                try:
                    class_id = (dev / "class").read_text(encoding="ascii").strip().lower()
                    if not class_id.startswith("0x03"):
                        continue
                    vendor_id = (dev / "vendor").read_text(encoding="ascii").strip().lower()
                    vendor = {
                        "0x8086": "Intel",
                        "0x1002": "AMD",
                        "0x10de": "NVIDIA",
                    }.get(vendor_id, f"PCI vendor {vendor_id}")
                    driver = (dev / "driver").resolve().name if (dev / "driver").exists() else "unbound"
                    device_id = (dev / "device").read_text(encoding="ascii").strip()
                    found.append(
                        f"{vendor} graphics controller  •  {dev.name}  •  "
                        f"{device_id}  •  {driver}"
                    )
                except OSError:
                    continue
        return found or ["No supported PCI display controller detected"]

    def detect_outputs(self) -> list[dict[str, object]]:
        result = run(["xrandr", "--query"], timeout=4)
        outputs: list[dict[str, object]] = []
        if result.returncode != 0:
            return outputs
        lines = result.stdout.splitlines()
        current: dict[str, object] | None = None
        for line in lines:
            match = re.match(r"^(\S+)\s+connected(?:\s+primary)?(?:\s+(\d+)x(\d+)\+(-?\d+)\+(-?\d+))?", line)
            if match:
                if current:
                    outputs.append(current)
                current = {
                    "name": match.group(1),
                    "current": f"{match.group(2)}x{match.group(3)}" if match.group(2) else "unknown",
                    "modes": [],
                    "mode_names": {},
                    "raw": line,
                }
                continue
            if current is None:
                continue
            mode_match = re.match(r"^\s+(\d{3,5}x\d{3,5})\s+(.+)$", line)
            custom_match = re.match(
                r"^\s+(FLASH_(\d{3,5}x\d{3,5})_[A-Za-z0-9._+-]+)\s+(.+)$",
                line,
            )
            if mode_match or custom_match:
                mode_size = mode_match.group(1) if mode_match else custom_match.group(2)
                mode_name = None if mode_match else custom_match.group(1)
                rate_text = mode_match.group(2) if mode_match else custom_match.group(3)
                rates = []
                for item in rate_text.split():
                    cleaned = item.rstrip("*+")
                    try:
                        rate = float(cleaned)
                    except ValueError:
                        continue
                    if not math.isfinite(rate) or rate <= 0:
                        continue
                    rates.append((rate, "*" in item, "+" in item))
                current["modes"].extend((mode_size, rate, is_current, is_preferred)
                                        for rate, is_current, is_preferred in rates)
                if mode_name:
                    names = current["mode_names"]
                    for rate, _is_current, _is_preferred in rates:
                        names[(mode_size, round(rate, 3))] = mode_name
        if current:
            outputs.append(current)
        return outputs

    def selected_output(self) -> dict[str, object] | None:
        name = self.output_var.get()
        return next((o for o in self.outputs if o["name"] == name), None)

    def output_properties(self, output: str) -> str:
        result = run(["xrandr", "--prop"])
        if result.returncode != 0:
            return ""
        block: list[str] = []
        active = False
        for line in result.stdout.splitlines():
            if re.match(r"^\S+\s+(?:connected|disconnected)", line):
                if active:
                    break
                active = line.split()[0] == output
            if active:
                block.append(line)
        return "\n".join(block)

    def current_colorspace(self, output: str) -> str:
        for line in self.output_properties(output).splitlines():
            match = re.match(r"^\s*Colorspace:\s*(\S+)", line)
            if match:
                return match.group(1)
        return "Default"

    def supported_colorspaces(self, output: str) -> list[str]:
        lines = self.output_properties(output).splitlines()
        for index, line in enumerate(lines):
            match = re.match(r"^\s*Colorspace:\s*(\S+)", line)
            if not match:
                continue
            current = match.group(1)
            for detail in lines[index + 1:index + 4]:
                supported = re.search(r"supported:\s*(.+)", detail)
                if supported:
                    return [value.strip() for value in supported.group(1).split(",") if value.strip()]
            return [current]
        return []

    def build_home(self) -> None:
        assert self.content is not None
        tk.Label(self.content, text="Hello, friend.", bg=BG, fg=TEXT,
                 font=("Arial", 17, "bold")).pack(anchor="w", pady=(4, 16))
        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x")
        row.columnconfigure((0, 1), weight=1, uniform="home")
        gpu = self.card(row, "Graphics device")
        gpu.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        for item in self.detect_gpu():
            self.label(gpu, item, color=TEXT).pack(fill="x", padx=16, pady=3)
        try:
            visible_adapters = (
                gpu_control_backend.detect_gpu_devices()
                if gpu_control_backend is not None else []
            )
        except (OSError, RuntimeError, ValueError):
            visible_adapters = []
        if len(visible_adapters) == 1:
            self.label(
                gpu,
                "Only one PCI display adapter is visible to Linux. This is a topology observation, "
                "not a hardware classification; firmware-hidden devices cannot be inferred.",
                color=MUTED, wraplength=500,
            ).pack(anchor="w", padx=16, pady=(6, 8))
        driver = self.card(row, "Graphics session")
        driver.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        session = os.environ.get("XDG_SESSION_TYPE", "unknown")
        wayland = os.environ.get("WAYLAND_DISPLAY", "")
        self.label(driver, f"Session: {session}", bold=True).pack(anchor="w", padx=16, pady=3)
        self.label(driver, f"Display server: {'Wayland' if wayland else 'X11 / unknown'}",
                   color=MUTED).pack(anchor="w", padx=16, pady=3)
        self.label(driver, f"Kernel: {platform.release()}", color=MUTED).pack(anchor="w", padx=16, pady=3)

        display_card = self.card(self.content, "Connected displays")
        display_card.pack(fill="x", pady=18)
        if self.outputs:
            for output in self.outputs:
                name = str(output["name"])
                self.label(display_card, f"{name}   •   {output['current']}",
                           bold=True).pack(anchor="w", padx=16, pady=5)
        else:
            self.label(display_card, "XRandR display information is unavailable in this session.",
                       color=WARN).pack(anchor="w", padx=16, pady=6)
        action_row = tk.Frame(self.content, bg=BG)
        action_row.pack(fill="x", pady=(8, 0))
        self.action_button(
            action_row, "OPEN AUTO-TUNE ENGINE",
            lambda: self.show_page("Auto-Tune"), primary=True,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            action_row, "OPEN DISPLAY CONTROLS",
            lambda: self.show_page("Display"),
        ).pack(side="left")

        note = self.card(self.content, "Capability model")
        note.pack(fill="x", pady=16)
        self.label(
            note,
            "FLASH is an independent Linux userspace control panel, not NVIDIA software or an NVIDIA kernel driver. "
            "It uses the active Intel i915/Xe or AMDGPU kernel driver and Mesa userspace stack; it does not install "
            "or impersonate a vendor kernel driver. Display, video, gaming and performance controls are enabled "
            "only when the active driver, kernel, compositor and monitor expose the required interfaces.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 16))

    def build_display(self) -> None:
        assert self.content is not None
        top = tk.Frame(self.content, bg=BG)
        top.pack(fill="x", pady=(0, 10))
        tk.Label(top, text="Connected Displays", bg=BG, fg=TEXT,
                 font=("Arial", 15, "bold")).pack(side="left")
        self.action_button(top, "DETECT", self.refresh_outputs).pack(side="right", padx=(6, 0))
        self.action_button(
            top, "AUTO CONFIGURE & APPLY SAVED SETTINGS",
            self.auto_configure_display, primary=True,
        ).pack(side="right")
        if not self.outputs:
            self.label(self.content, "No XRandR outputs found. Display mode controls need an X11/XWayland RandR provider.",
                       color=WARN, bg=BG).pack(anchor="w", pady=20)
        tabs = ttk.Notebook(self.content)
        tabs.pack(fill="both", expand=True)
        pages = {}
        for title in ("General", "Color", "Information", "Global Settings", "HDR", "Virtual Displays"):
            frame = tk.Frame(tabs, bg=BG)
            tabs.add(frame, text=title)
            pages[title] = frame
        self.build_display_general(pages["General"])
        self.build_display_color(pages["Color"])
        self.build_display_info(pages["Information"])
        self.build_global_settings(pages["Global Settings"])
        self.build_display_hdr(pages["HDR"])
        self.build_virtual_display_controls(pages["Virtual Displays"])
        if self.preferred_display_tab in pages:
            tabs.select(pages[self.preferred_display_tab])
        self.preferred_display_tab = "General"

    def build_display_hdr(self, parent: tk.Widget) -> None:
        """Show per-connector HDR sink signalling, without inventing a global enable switch."""
        summary = self.card(parent, "HDR capabilities • all connected DRM outputs")
        summary.pack(fill="x", pady=10)
        self.label(
            summary,
            "HDR is negotiated per output. FLASH checks the monitor's CTA EDID, kernel connector metadata and exposed output depth. An Intel iGPU can drive HDR only when its generation, active DRM driver, link, mode, compositor and monitor all support the required pipeline.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))
        if display_backend is None:
            self.label(
                summary, "The display capability backend is unavailable. Re-run the FLASH installer.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        try:
            connectors = [
                item for item in display_backend.collect_connector_inventory()
                if item.get("status") == "connected"
            ]
        except (OSError, RuntimeError, ValueError) as exc:
            self.label(
                summary, f"Could not read DRM connector inventory: {exc}",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        if not connectors:
            self.label(
                summary, "No connected DRM connectors were detected.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return

        for connector in connectors:
            info = connector.get("edid")
            card = self.card(parent, f"{connector.get('connector', 'Display')} • {connector.get('card', 'DRM')}")
            card.pack(fill="x", pady=8)
            if not isinstance(info, dict) or not info.get("checksum_valid"):
                self.label(
                    card, "Sink HDR capability is unknown because a valid EDID was not available.",
                    color=WARN, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 10))
                continue
            hdr = info.get("hdr_capabilities", {})
            eotf = hdr.get("eotf", {}) if isinstance(hdr, dict) else {}
            metadata = bool(hdr.get("static_metadata_block")) if isinstance(hdr, dict) else False
            pq = metadata and bool(eotf.get("pq"))
            hlg = metadata and bool(eotf.get("hlg"))
            hdr10_plus = bool(hdr.get("hdr10_plus_advertised")) if isinstance(hdr, dict) else False
            self.label(
                card, f"Monitor: {info.get('manufacturer', 'Unknown')} {info.get('name', 'Display')}",
                color=TEXT, bold=True,
            ).pack(anchor="w", padx=16, pady=(0, 6))
            for title, supported in (
                ("HDR10 static metadata (SMPTE ST 2084 / PQ)", pq),
                ("HLG transfer function", hlg),
                ("HDR10+ dynamic metadata sink signalling", hdr10_plus),
                ("CTA static HDR metadata block", metadata),
            ):
                self.label(
                    card, f"{title}: {'Advertised' if supported else 'Not advertised'}",
                    color=GOOD if supported else MUTED,
                ).pack(anchor="w", padx=16, pady=3)
            output_name = str(connector.get("connector", ""))
            properties = ""
            try:
                properties = self.output_properties(output_name)
            except (OSError, RuntimeError, ValueError):
                pass
            hdr_property = "HDR_OUTPUT_METADATA" in properties.upper()
            self.label(
                card,
                "DRM HDR_OUTPUT_METADATA property: " +
                ("exposed through XRandR" if hdr_property else "not exposed through this XRandR connector"),
                color=GOOD if hdr_property else MUTED,
            ).pack(anchor="w", padx=16, pady=3)
            bpc = self.randr_property_info(output_name, "max bpc") if output_name else None
            if bpc and bpc.get("current"):
                self.label(
                    card,
                    f"Driver max-bpc request: {bpc.get('current')}  •  advertised range {bpc.get('minimum', '?')}–{bpc.get('maximum', '?')}",
                    color=MUTED,
                ).pack(anchor="w", padx=16, pady=3)
            self.label(
                card,
                "EDID advertises sink capability; it does not prove HDR is currently active or that the GPU/link can drive this mode. The compositor-managed display pipeline must perform color management and submit frame metadata.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(7, 12))

        note = self.card(parent, "HDR10+ • capability versus activation")
        note.pack(fill="x", pady=10)
        self.label(
            note,
            "HDR10+ is reported only when the sink EDID contains its vendor-specific signalling or a recognised dynamic-metadata type. The standard Linux DRM HDR_OUTPUT_METADATA connector property carries static HDR metadata; it is not a universal HDR10+ dynamic-metadata control. FLASH will not force HDR10+ on an SDR sink or claim that a generic Intel driver toggle creates dynamic metadata support.",
            color=WARN, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def build_virtual_display_controls(self, parent: tk.Widget) -> None:
        """Manage EVDI DRM virtual outputs using the restricted root-owned helper."""
        card = self.card(parent, "Virtual display driver • EVDI")
        card.pack(fill="x", pady=10)
        self.label(
            card,
            "EVDI creates virtual DRM display connectors that desktop display tools can manage like additional outputs. The driver can reserve its virtual-device count at boot, so the outputs can return after reboot. This is a genuine Linux kernel display driver, not an XRandR-only logical monitor.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        if kernel_backend is None or not hasattr(kernel_backend, "collect_virtual_display_snapshot"):
            self.label(
                card, "The virtual-display backend is unavailable. Re-run the FLASH installer.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        try:
            snapshot = kernel_backend.collect_virtual_display_snapshot()
            evdi = snapshot.get("providers", {}).get("evdi", {})
            vkms = snapshot.get("providers", {}).get("vkms", {})
        except (OSError, RuntimeError, ValueError) as exc:
            self.label(
                card, f"Virtual-display inventory failed: {exc}",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        self.label(
            card,
            f"EVDI module: {'loaded' if evdi.get('module_loaded') else 'not loaded'}  •  "
            f"available: {'yes' if evdi.get('module_available') else 'no'}  •  "
            f"version: {evdi.get('version') or 'not reported'}  •  "
            f"current virtual devices: {evdi.get('device_count') if evdi.get('device_count') is not None else 'unknown'}",
            color=GOOD if evdi.get("module_available") else WARN,
            wraplength=850,
        ).pack(anchor="w", padx=16, pady=4)
        outputs = evdi.get("outputs", [])
        if outputs:
            for output in outputs:
                self.label(
                    card,
                    f"{output.get('connector', 'output')} ({output.get('card', 'card?')}): "
                    f"{output.get('status', 'unknown')}  •  modes: {output.get('modes') or 'not reported'}",
                    color=TEXT, wraplength=850,
                ).pack(anchor="w", padx=16, pady=3)
        else:
            self.label(
                card, "No EVDI outputs are currently visible to the DRM connector inventory.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=3)
        self.label(
            card,
            f"VKMS: {'loaded' if vkms.get('module_loaded') else 'not loaded'} — headless KMS testing only; it is not a general-purpose extra monitor for the current desktop.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(3, 10))

        if not evdi.get("module_available"):
            self.action_button(
                card, "INSTALL EVDI DKMS DRIVER",
                self.install_evdi_driver, primary=True,
            ).pack(anchor="w", padx=16, pady=(0, 10))
            self.label(
                card,
                "The installer checks for evdi-dkms and headers matching the running kernel. If the distribution has no matching headers or Secure Boot rejects the unsigned module, the driver cannot be enabled until that platform issue is resolved.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
        else:
            action = tk.Frame(card, bg=PANEL)
            action.pack(fill="x", padx=16, pady=(0, 10))
            count_var = tk.StringVar(value=str(max(1, min(8, int(evdi.get("device_count") or 1)))))
            ttk.Combobox(
                action, textvariable=count_var,
                values=[str(value) for value in range(1, 9)],
                state="readonly", width=8,
            ).pack(side="left", padx=(0, 8))
            self.action_button(
                action, "CREATE + PERSIST VIRTUAL OUTPUTS",
                lambda v=count_var: self.configure_evdi_virtual_displays(v.get()),
                primary=True,
            ).pack(side="left", padx=4)
            self.action_button(
                action, "DISABLE BOOT PERSISTENCE",
                self.disable_evdi_virtual_display_persistence,
            ).pack(side="left", padx=4)
            self.label(
                card,
                "The selected count is saved through the EVDI initial_device_count module option in /etc/modprobe.d/ and /etc/modules-load.d/. Existing live outputs are not removed if you later lower the count; the lower count applies on a future module load.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 10))
        self.label(
            card,
            "After creating outputs, return to Display → General, select the new EVDI connector, choose a resolution/refresh rate, and accept the display test. Saved per-output modes are restored after the X11 session starts. Wayland compositors decide whether to expose EVDI outputs and manage their modes.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def install_evdi_driver(self) -> None:
        result = self.cli_run(["install-evdi"])
        if result.returncode == 0:
            messagebox.showinfo(
                "EVDI driver",
                (result.stdout or "The optional EVDI installation check completed.") +
                "\nRefresh the Virtual Displays page to inspect module availability.",
            )
            self.show_page("Display")
        else:
            messagebox.showerror(
                "EVDI driver installation",
                (result.stderr or result.stdout).strip() or "EVDI installation failed.",
            )

    def _invoke_kernel_helper(self, arguments: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
        helper = SYSTEM_KERNEL_HELPER
        try:
            if helper.is_symlink() or not helper.is_file():
                raise OSError("the fixed root helper is missing or is a symbolic link")
            helper_stat = helper.stat()
            parent_stat = helper.parent.stat()
            unsafe_bits = stat.S_IWGRP | stat.S_IWOTH
            if (
                helper_stat.st_uid != 0
                or helper_stat.st_mode & unsafe_bits
                or not helper_stat.st_mode & stat.S_IXUSR
                or parent_stat.st_uid != 0
                or parent_stat.st_mode & unsafe_bits
            ):
                raise OSError("the helper or its parent directory is not root-owned and protected")
        except OSError as exc:
            return subprocess.CompletedProcess(arguments, 126, "", str(exc))
        if os.geteuid() == 0:
            command = [str(helper), *arguments]
        else:
            pkexec = shutil_which("pkexec")
            if not pkexec:
                return subprocess.CompletedProcess(arguments, 127, "", "PolicyKit pkexec is unavailable.")
            command = [pkexec, str(helper), *arguments]
        return run(command, timeout=timeout)

    def configure_evdi_virtual_displays(self, count_value: str) -> None:
        try:
            count = int(count_value)
        except (TypeError, ValueError):
            messagebox.showwarning(APP_NAME, "Choose a virtual display count from 1 to 8.")
            return
        if not 1 <= count <= 8:
            messagebox.showwarning(APP_NAME, "Choose a virtual display count from 1 to 8.")
            return
        result = self._invoke_kernel_helper(["configure-evdi", "--count", str(count)], timeout=60)
        if result.returncode != 0:
            messagebox.showerror(
                "EVDI virtual displays",
                (result.stderr or result.stdout).strip() or "The EVDI driver rejected the request.",
            )
            return
        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError:
            report = {}
        messagebox.showinfo(
            "EVDI virtual displays",
            f"Configured {count} virtual display(s). Current EVDI count: {report.get('current_count', 'check status')}.\n"
            "The boot configuration is saved. The desktop compositor may need to refresh its display list.",
        )
        self.refresh_outputs()
        self.show_page("Display")

    def disable_evdi_virtual_display_persistence(self) -> None:
        if not messagebox.askyesno(
            "Disable EVDI boot persistence",
            "Remove FLASH's EVDI module-load configuration? Current EVDI outputs remain active until the driver is unloaded or the system reboots.",
        ):
            return
        result = self._invoke_kernel_helper(["disable-evdi-persistence"])
        if result.returncode != 0:
            messagebox.showerror(
                "EVDI virtual displays",
                (result.stderr or result.stdout).strip() or "Could not remove the FLASH-owned EVDI boot configuration.",
            )
            return
        messagebox.showinfo(
            "EVDI virtual displays",
            "FLASH's EVDI boot configuration was removed. The current module and outputs were left untouched.",
        )
        self.show_page("Display")

    def refresh_outputs(self) -> None:
        self.outputs = self.detect_outputs()
        if self.page == "Display":
            self.show_page("Display")

    def auto_detect_monitors(self) -> None:
        """Rescan DRM connector/EDID state and stage a mode for a connected output."""
        if display_backend is None:
            messagebox.showerror(APP_NAME, "The DRM/EDID display backend is unavailable. Re-run the FLASH installer.")
            return
        self.outputs = self.detect_outputs()
        connectors = display_backend.collect_connector_inventory()
        connected = [
            item for item in connectors
            if str(item.get("status", "")).casefold() == "connected"
        ]
        if not self.outputs:
            detail = ", ".join(
                f"{item.get('card')}-{item.get('connector')}"
                for item in connected
            ) or "No connected DRM connectors were reported."
            self.show_page("Display")
            messagebox.showwarning(
                "Monitor detection",
                "The kernel DRM connector scan completed, but XRandR did not expose a connected physical output. "
                "In Wayland, use the compositor's display settings.\n\n" + detail,
            )
            return
        names = {str(item.get("name", "")) for item in self.outputs}
        mapped = [
            item for item in connected
            if str(item.get("connector", "")) in names
        ]
        mapped_names = {str(item.get("connector", "")) for item in mapped}
        selected = next(
            (
                item for item in self.outputs
                if item.get("name") == self.output_var.get()
                and str(item.get("name", "")) in mapped_names
            ),
            None,
        )
        if selected is None:
            selected = next(
                (
                    item for item in self.outputs
                    if str(item.get("name", "")) in mapped_names
                    and re.search(r"\bprimary\b", str(item.get("raw", "")), re.I)
                ),
                None,
            )
        if selected is None:
            selected = next(
                (
                    item for item in self.outputs
                    if str(item.get("name", "")).startswith(("eDP-", "LVDS-", "DSI-"))
                    and str(item.get("name", "")) in mapped_names
                ),
                None,
            )
        if selected is None and mapped:
            mapped_name = str(mapped[0].get("connector", ""))
            selected = next((item for item in self.outputs if str(item.get("name", "")) == mapped_name), None)
        if selected is None:
            selected = self.outputs[0]
        output_name = str(selected["name"])
        self.output_var.set(output_name)
        connector = next(
            (item for item in mapped if item.get("connector") == output_name),
            None,
        )
        edid = connector.get("edid") if connector and isinstance(connector.get("edid"), dict) else None
        preferred = (
            edid.get("preferred_timing")
            if edid and edid.get("checksum_valid")
            else None
        )
        detail = f"Selected {output_name}."
        try:
            mode = display_backend.select_optimal_mode(selected.get("modes", []), preferred)
            self.mode_var.set(str(mode["mode"]))
            self.rate_var.set(f"{float(mode['refresh_hz']):g}")
            detail += f" Preferred mode candidate: {mode['mode']} at {mode['refresh_hz']:g} Hz."
        except (ValueError, TypeError):
            detail += " No usable advertised mode was available for automatic selection."
        if edid:
            identity = str(edid.get("name") or edid.get("model") or edid.get("manufacturer") or "Monitor identity unavailable")
            detail += f" Monitor identity: {identity}."
            detail += " EDID checksum " + ("valid." if edid.get("checksum_valid") else "invalid.")
        else:
            detail += " No valid EDID identity was available from the matched DRM connector."
        self.show_page("Display")
        messagebox.showinfo(
            "Automatic monitor detection",
            detail + "\n\nThe selected mode is only staged in the controls; press APPLY DISPLAY MODE to change the output.",
        )

    def build_display_general(self, parent: tk.Widget) -> None:
        card = self.card(parent, "Display settings")
        card.pack(fill="x", pady=14)
        detection = self.card(parent, "Hardware monitor detection • DRM / EDID")
        detection.pack(fill="x", pady=(0, 10))
        self.action_button(
            detection, "AUTO-DETECT MONITORS",
            self.auto_detect_monitors, primary=True,
        ).pack(anchor="w", padx=14, pady=(10, 8))
        drm_connectors = (
            display_backend.collect_connector_inventory()
            if display_backend is not None else []
        )
        connected_connectors = [
            item for item in drm_connectors
            if str(item.get("status", "")).casefold() == "connected"
        ]
        if connected_connectors:
            for connector_info in connected_connectors:
                edid = connector_info.get("edid") if isinstance(connector_info.get("edid"), dict) else {}
                identity = (
                    edid.get("name") or edid.get("model")
                    or edid.get("manufacturer") or "Monitor identity not published"
                )
                validity = "EDID checksum valid" if edid.get("checksum_valid") else "EDID unavailable / invalid"
                modes = connector_info.get("modes", [])
                self.label(
                    detection,
                    f"{connector_info.get('card')}-{connector_info.get('connector')}  •  {identity}  •  "
                    f"{len(modes)} kernel-advertised mode(s)  •  {validity}",
                    color=TEXT if edid.get("checksum_valid") else MUTED,
                    wraplength=850,
                ).pack(anchor="w", padx=14, pady=3)
        else:
            self.label(
                detection,
                "No connected monitors were reported by the DRM connector scan. This kernel hardware scan is independent of XRandR; virtual outputs may appear in XRandR only.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=14, pady=(0, 10))
        names = [str(o["name"]) for o in self.outputs]
        if names and self.output_var.get() not in names:
            self.output_var.set(names[0])
        self.label(card, "Display output", color=MUTED).pack(anchor="w", padx=16)
        output_box = ttk.Combobox(card, textvariable=self.output_var, values=names,
                                  state="readonly", width=28)
        output_box.pack(anchor="w", padx=16, pady=(4, 12))
        output_box.bind("<<ComboboxSelected>>", lambda _e: self.show_page("Display"))
        selected_for_rotation = self.selected_output()
        if selected_for_rotation:
            try:
                current_rotation, _current_transform = self.capture_output_transform(str(selected_for_rotation["name"]))
                if current_rotation:
                    self.rotation_var.set(current_rotation)
            except RuntimeError:
                pass
        line = tk.Frame(card, bg=PANEL)
        line.pack(fill="x", padx=16, pady=4)
        line.columnconfigure((0, 1, 2), weight=1)
        self.label(line, "Resolution", color=MUTED).grid(row=0, column=0, sticky="w")
        self.label(line, "Refresh rate", color=MUTED).grid(row=0, column=1, sticky="w")
        self.label(line, "Rotation", color=MUTED).grid(row=0, column=2, sticky="w")
        self.mode_box = ttk.Combobox(line, textvariable=self.mode_var, state="readonly", width=18)
        self.mode_box.bind("<<ComboboxSelected>>", lambda _e: self.update_rates())
        self.rate_box = ttk.Combobox(line, textvariable=self.rate_var, state="readonly", width=12)
        self.rotation_box = ttk.Combobox(line, textvariable=self.rotation_var,
                                         values=("normal", "left", "right", "inverted"),
                                         state="readonly", width=14)
        self.mode_box.grid(row=1, column=0, sticky="w", pady=(4, 12))
        self.rate_box.grid(row=1, column=1, sticky="w", pady=(4, 12))
        self.rotation_box.grid(row=1, column=2, sticky="w", pady=(4, 12))
        self.label(card, "Desktop transform scale (X×Y)", color=MUTED).pack(anchor="w", padx=16)
        scale_box = ttk.Combobox(
            card, textvariable=self.scale_var,
            values=("1.0x1.0", "0.5x0.5", "0.67x0.67", "0.75x0.75",
                    "0.8x0.8", "0.9x0.9", "1.1x1.1", "1.2x1.2",
                    "1.25x1.25", "1.5x1.5", "1.75x1.75", "2.0x2.0"),
            state="normal", width=18,
        )
        scale_box.pack(anchor="w", padx=16, pady=(4, 8))
        self.label(
            card,
            "Presets and custom XxY values are XRandR output transforms. They do not change the panel's native timing. "
            "Use 1.0x1.0 for no transform; extreme scaling can make the desktop clipped or blurry.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        self.build_driver_scaling_controls(card, str(output["name"]) if (output := self.selected_output()) else "")
        self.build_xrandr_multi_display_controls(parent)
        apply_mode_button = self.action_button(card, "APPLY DISPLAY MODE",
                                                self.apply_display_mode, primary=True)
        apply_mode_button.pack(anchor="w", padx=16, pady=(4, 8))
        self.build_custom_resolution_controls(parent)
        self.build_nvidia_style_signal_controls(parent, str(output["name"]) if output else "")
        if self.is_wayland_session():
            apply_mode_button.configure(state="disabled", disabledforeground=MUTED)
            self.label(card, "Wayland is compositor-managed. XRandR may expose only an XWayland virtual output, so FLASH disables physical display-mode changes in this session.",
                       color=WARN, wraplength=850).pack(anchor="w", padx=16, pady=(0, 12))
        if not self.outputs:
            self.label(card, "Display mode controls are unavailable because XRandR did not return connected outputs.",
                       color=WARN).pack(anchor="w", padx=16, pady=(0, 14))
        self.update_mode_choices()

        # Physical panel brightness is exposed separately from gamma-LUT brightness.
        backlights = kernel_backend.collect_backlights() if kernel_backend else []
        if backlights:
            for panel in backlights:
                panel_card = self.card(parent, f"Panel backlight • {panel['name']}")
                panel_card.pack(fill="x", pady=10)
                self.label(
                    panel_card,
                    f"Device type: {panel['type']}  •  Current: {panel['percent']:g}%  •  "
                    f"Kernel value: {panel['brightness']} / {panel['maximum']}",
                    color=MUTED,
                ).pack(anchor="w", padx=16, pady=(0, 6))
                percent = tk.DoubleVar(value=float(panel["percent"]))
                value_label = self.label(
                    panel_card, f"{panel['percent']:g}%", color=ACCENT_HI, bold=True
                )
                value_label.pack(anchor="e", padx=16)
                def update_panel_label(value: str, target=value_label) -> None:
                    target.configure(text=f"{float(value):g}%")
                tk.Scale(
                    panel_card, variable=percent, from_=0, to=100,
                    resolution=1, orient="horizontal", showvalue=False,
                    bd=0, highlightthickness=0, troughcolor="#164a70",
                    activebackground=ACCENT_HI, bg=PANEL, fg=TEXT,
                    sliderrelief="flat", command=update_panel_label,
                ).pack(fill="x", padx=14, pady=(0, 8))
                self.action_button(
                    panel_card, "APPLY PANEL BRIGHTNESS",
                    lambda p=panel, v=percent: self.set_panel_backlight(
                        str(p["name"]), round(v.get() * int(p["maximum"]) / 100)
                    ),
                    primary=True,
                ).pack(anchor="w", padx=16, pady=(0, 14))
            self.label(
                parent,
                "This is the kernel backlight interface for a physical internal panel. "
                "It is different from the RGB gamma brightness adjustment in the Color tab.",
                color=MUTED, wraplength=850, bg=BG,
            ).pack(anchor="w", pady=(0, 8))
        else:
            backlight_card = self.card(parent, "Panel backlight")
            backlight_card.pack(fill="x", pady=10)
            self.label(
                backlight_card,
                "No kernel backlight device was exported. Brightness may be controlled by "
                "the monitor OSD, firmware, or the desktop power manager instead.",
                color=WARN, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 14))

        note = self.card(parent, "Safety")
        note.pack(fill="x", pady=10)
        self.label(note, "Mode changes can blank the screen briefly. FLASH remembers the previous mode and offers a timed rollback before accepting the new mode.",
                   color=MUTED, wraplength=830).pack(fill="x", padx=16, pady=(0, 14))


    def build_driver_scaling_controls(self, parent: tk.Widget, output_name: str) -> None:
        card = self.card(parent, "GPU scaling • NVIDIA-style hardware scaling modes")
        card.pack(fill="x", padx=16, pady=(0, 12))
        property_info = self.randr_property_info(output_name, "scaling mode") if output_name else None
        values = property_info.get("supported", []) if property_info else []
        current = str(property_info.get("current", "")) if property_info else ""
        choices = display_backend.scaling_mode_choices(values) if display_backend else []
        if choices:
            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", padx=12, pady=10)
            label_to_value = {item["label"]: item["value"] for item in choices}
            selected_label = next(
                (item["label"] for item in choices if item["value"] == current),
                choices[0]["label"],
            )
            self.label(row, "GPU / connector hardware scaler", color=TEXT).pack(side="left")
            choice = tk.StringVar(value=selected_label)
            display = ttk.Combobox(
                row, textvariable=choice,
                values=[item["label"] for item in choices],
                state="readonly", width=28,
            )
            display.pack(side="right", padx=5)
            self.action_button(
                row, "APPLY GPU SCALING",
                lambda o=output_name, p=current, v=choice, mapping=label_to_value:
                    self.apply_randr_property_confirmed(
                        o, "scaling mode", mapping.get(v.get(), v.get()), p
                    ),
            ).pack(side="right", padx=5)
            self.label(
                card,
                "Available driver modes: " + " • ".join(item["label"] for item in choices) +
                ". The selected mode is applied through the active DRM/RandR driver's advertised scaler property.",
                color=MUTED, wraplength=840,
            ).pack(anchor="w", padx=12, pady=(0, 10))
        else:
            self.label(
                card,
                "GPU scaling is unavailable for this output: the active driver did not advertise a writable 'scaling mode' property. FLASH will not fabricate a hardware scaler control.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=12, pady=(0, 10))
        self.label(
            card,
            "Mode mapping: Full = Stretched; Full aspect = Aspect ratio; Center / None = No scaling. These are driver-managed connector/GPU scaling modes, not a universal switch for choosing the monitor's internal scaler. The separate XRandR desktop transform remains available above where the X server supports it.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=12, pady=(0, 10))

    def load_saved_custom_modeline(self, output_name: str) -> dict[str, object] | None:
        """Load the selected output's validated custom mode from its non-executable profile."""
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output_name):
            return None
        profile_file = self.config_dir / "display-modes" / f"{output_name}.conf"
        if not profile_file.is_file():
            # Read the former single-monitor profile for an existing installation.
            profile_file = self.config_dir / "display.conf"
        values = read_kv(profile_file)
        if values.get("OUTPUT") != output_name:
            return None
        name = values.get("CUSTOM_NAME", "")
        clock_text = values.get("CUSTOM_CLOCK", "")
        timing_text = values.get("CUSTOM_TIMINGS", "")
        flag_text = values.get("CUSTOM_FLAGS", "")
        if not re.fullmatch(r"FLASH_[A-Za-z0-9._+-]{1,64}", name):
            return None
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", clock_text):
            return None
        if not re.fullmatch(r"[0-9]+(?:,[0-9]+){7}", timing_text):
            return None
        try:
            clock = float(clock_text)
            timings = [int(value) for value in timing_text.split(",")]
            refresh = float(values.get("RATE", "0"))
        except (TypeError, ValueError, OverflowError):
            return None
        if not math.isfinite(clock) or not 1.0 <= clock <= 2000.0:
            return None
        if not math.isfinite(refresh) or not 24.0 <= refresh <= 360.0:
            return None
        if len(timings) != 8 or any(value <= 0 or value > 65535 for value in timings):
            return None
        hdisplay, hsync_start, hsync_end, htotal, vdisplay, vsync_start, vsync_end, vtotal = timings
        if not (hdisplay < hsync_start < hsync_end < htotal
                and vdisplay < vsync_start < vsync_end < vtotal):
            return None
        allowed = {"-hsync", "+hsync", "-vsync", "+vsync", "interlace", "doublescan"}
        flags = [value for value in flag_text.split(",") if value]
        if any(value.casefold() not in allowed for value in flags):
            return None
        computed_refresh = clock * 1_000_000.0 / (htotal * vtotal)
        if abs(computed_refresh - refresh) > max(1.0, refresh * 0.02):
            return None
        return {
            "profile_name": name,
            "pixel_clock_mhz": clock,
            "timings": timings,
            "flags": flags,
            "refresh_hz": refresh,
            "arguments": [f"{clock:.2f}", *(str(value) for value in timings), *flags],
        }

    def build_custom_resolution_controls(self, parent: tk.Widget) -> None:
        card = self.card(parent, "Custom resolution • CVT modeline")
        card.pack(fill="x", pady=10)
        output = self.selected_output()
        if output:
            self.last_custom_modeline = self.load_saved_custom_modeline(str(output["name"]))
            current = str(output.get("current", ""))
            size = re.fullmatch(r"(\d{2,5})x(\d{2,5})", current)
            if size:
                if not self.custom_width_var.get():
                    self.custom_width_var.set(size.group(1))
                if not self.custom_height_var.get():
                    self.custom_height_var.set(size.group(2))
                current_rate = next(
                    (rate for mode, rate, is_current, _preferred in output.get("modes", [])
                     if mode == current and is_current),
                    None,
                )
                if current_rate is not None and not self.custom_refresh_var.get():
                    self.custom_refresh_var.set(f"{current_rate:g}")
        self.label(
            card,
            "Select a conservative native/preferred mode or generate a CVT custom timing. TEST applies the mode only after an XRandR dry-run and opens a 15-second Keep/Revert prompt. KEEP saves the full FLASH modeline (profile identity, pixel clock, all eight timing values and sync flags) inside the same per-output display-mode profile. At X11 login, FLASH recreates and attaches that exact mode before restoring it. This is a software profile, not a physical EDID rewrite.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=14, pady=(0, 8))
        mode_actions = tk.Frame(card, bg=PANEL)
        mode_actions.pack(fill="x", padx=14, pady=(0, 8))
        self.action_button(
            mode_actions, "AUTO SELECT NATIVE + MAX REFRESH",
            self.auto_select_monitor_mode, primary=True,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            mode_actions, "APPLY NEUTRAL / D65 BASELINE",
            self.auto_tune_monitor_color_profile,
        ).pack(side="left")
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=6)
        for column, (title, variable, width) in enumerate((
            ("Width (px)", self.custom_width_var, 9),
            ("Height (px)", self.custom_height_var, 9),
            ("Refresh (Hz)", self.custom_refresh_var, 9),
        )):
            section = tk.Frame(row, bg=PANEL)
            section.grid(row=0, column=column, sticky="w", padx=(0, 16))
            self.label(section, title, color=TEXT).pack(anchor="w")
            tk.Entry(
                section, textvariable=variable, width=width,
                bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
            ).pack(anchor="w", pady=(4, 0))
        timing_row = tk.Frame(card, bg=PANEL)
        timing_row.pack(fill="x", padx=14, pady=(6, 8))
        self.label(timing_row, "Timing standard", color=TEXT).pack(side="left")
        timing_box = ttk.Combobox(
            timing_row, textvariable=self.custom_timing_var,
            values=("Automatic",), state="readonly", width=18,
        )
        timing_box.pack(side="right")
        self.label(
            card,
            "Automatic timing prefers reduced blanking when the connected monitor's EDID limits accept it; otherwise FLASH falls back to standard CVT. The final mode still requires the XRandR preflight and 15-second Keep/Revert confirmation.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=14, pady=(0, 8))
        self.action_button(
            card, "TEST CUSTOM RESOLUTION",
            lambda: self.create_custom_display_mode(persist=False),
            primary=True,
        ).pack(anchor="w", padx=14, pady=(4, 8))
        self.action_button(
            card, "ADD RESOLUTION",
            lambda: self.create_custom_display_mode(persist=True),
        ).pack(anchor="w", padx=14, pady=(0, 8))
        self.label(
            card,
            "TEST CUSTOM RESOLUTION previews the generated timing without saving it to your login profile. ADD RESOLUTION uses the same 15-second Keep/Revert safety check and saves the complete modeline into FLASH's per-output profile; boot/login restore rebuilds it with xrandr --newmode and --addmode before selecting the custom refresh. No monitor EEPROM is changed.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=14, pady=(0, 8))
        export = self.action_button(
            card, "EXPORT CRU-STYLE EDID OVERRIDE (.BIN)",
            self.export_custom_edid_override,
        )
        export.configure(state="normal" if self.last_custom_modeline else "disabled")
        export.pack(anchor="w", padx=14, pady=(0, 10))
        self.label(
            card,
            f"CVT generator: {shutil_which('cvt') or 'not installed (package: xcvt)'}",
            color=GOOD if shutil_which("cvt") else WARN,
        ).pack(anchor="w", padx=14, pady=(0, 10))

    def build_nvidia_style_signal_controls(self, parent: tk.Widget, output_name: str) -> None:
        card = self.card(parent, "Change resolution • output signal settings")
        card.pack(fill="x", pady=10)
        depth_result = run(["xdpyinfo"], timeout=8) if shutil_which("xdpyinfo") else None
        depth_match = (
            re.search(r"(?im)^\s*depth of root window:\s*(\d+)\s*planes", depth_result.stdout)
            if depth_result and depth_result.returncode == 0 else None
        )
        desktop_depth = f"{depth_match.group(1)}-bit X desktop visual" if depth_match else "not reported by xdpyinfo"
        self.label(
            card, f"Desktop color depth: {desktop_depth}",
            color=TEXT if depth_match else MUTED,
        ).pack(anchor="w", padx=14, pady=(0, 7))
        if not output_name:
            self.label(card, "Select a connected display to inspect output signal capabilities.", color=WARN).pack(
                anchor="w", padx=14, pady=(0, 10)
            )
            return

        bpc = self.randr_property_info(output_name, "max bpc")
        if bpc and isinstance(bpc.get("minimum"), int) and isinstance(bpc.get("maximum"), int):
            minimum, maximum = int(bpc["minimum"]), int(bpc["maximum"])
            current = str(bpc.get("current", ""))
            choices = [str(value) for value in range(minimum, maximum + 1)]
            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", padx=14, pady=5)
            self.label(
                row, f"Output color depth cap (max bpc): {current} • range {minimum}–{maximum}",
                color=TEXT,
            ).pack(side="left")
            choice = tk.StringVar(value=current if current in choices else str(maximum))
            ttk.Combobox(row, textvariable=choice, values=choices, state="readonly", width=8).pack(side="right")
            self.action_button(
                row, "APPLY MAX BPC",
                lambda o=output_name, p=current, v=choice:
                    self.apply_randr_property_confirmed(o, "max bpc", v.get(), p),
            ).pack(side="right", padx=6)
        else:
            self.label(
                card, "Output color depth: max bpc is not exposed as a writable connector property.",
                color=MUTED,
            ).pack(anchor="w", padx=14, pady=5)

        broadcast = self.randr_property_info(output_name, "Broadcast RGB")
        if broadcast and broadcast.get("supported"):
            values = list(broadcast["supported"])
            current = str(broadcast.get("current", ""))
            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", padx=14, pady=5)
            self.label(row, f"Output dynamic range: {current}", color=TEXT).pack(side="left")
            choice = tk.StringVar(value=current if current in values else values[0])
            ttk.Combobox(row, textvariable=choice, values=values, state="readonly", width=24).pack(side="right")
            self.action_button(
                row, "APPLY RGB RANGE",
                lambda o=output_name, p=current, v=choice:
                    self.apply_randr_property_confirmed(o, "Broadcast RGB", v.get(), p),
            ).pack(side="right", padx=6)
        else:
            self.label(
                card, "Output dynamic range: Broadcast RGB Full/Limited selection is not exposed.",
                color=MUTED,
            ).pack(anchor="w", padx=14, pady=5)

        colorspace = self.randr_property_info(output_name, "Colorspace")
        if colorspace and colorspace.get("supported"):
            values = list(colorspace["supported"])
            current = str(colorspace.get("current", ""))
            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", padx=14, pady=5)
            self.label(row, f"Output color format / connector colorspace: {current}", color=TEXT).pack(side="left")
            choice = tk.StringVar(value=current if current in values else values[0])
            ttk.Combobox(row, textvariable=choice, values=values, state="readonly", width=24).pack(side="right")
            self.action_button(
                row, "APPLY COLORSPACE",
                lambda o=output_name, p=current, v=choice:
                    self.apply_randr_property_confirmed(o, "Colorspace", v.get(), p),
            ).pack(side="right", padx=6)
        else:
            self.label(
                card, "Output color format: connector Colorspace choices are not exposed by this driver.",
                color=MUTED,
            ).pack(anchor="w", padx=14, pady=5)
        self.label(
            card,
            "After KEEP, FLASH can save this connector value for X11 login: GPU scaling mode, max BPC, Broadcast RGB and Colorspace are stored per output and reapplied only if the same writable connector property is present.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=14, pady=(4, 6))
        self.label(
            card,
            "These are connector/driver-advertised controls. Colorspace changes set colorimetry, not a universal RGB versus YCbCr 4:4:4/4:2:2/4:2:0 selector. Max BPC is a driver request ceiling; it does not prove the negotiated cable signal bit depth.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=14, pady=(5, 12))

    def _connector_for_output(self, output_name: str) -> dict[str, object] | None:
        if display_backend is None:
            return None
        return next(
            (
                item for item in display_backend.collect_connector_inventory()
                if item.get("connector") == output_name and item.get("status") == "connected"
            ),
            None,
        )

    def auto_select_monitor_mode(self) -> None:
        """Choose the monitor's preferred resolution and highest advertised rate."""
        if self.is_wayland_session():
            messagebox.showwarning(
                APP_NAME,
                "Automatic display mode selection uses XRandR. Use the Wayland compositor's display panel in a Wayland session.",
            )
            return
        output = self.selected_output()
        if not output or display_backend is None:
            messagebox.showwarning(APP_NAME, "Select a connected display with a working XRandR backend.")
            return
        output_name = str(output["name"])
        connector = self._connector_for_output(output_name)
        edid = connector.get("edid") if connector else None
        preferred = (
            edid.get("preferred_timing")
            if isinstance(edid, dict) and edid.get("checksum_valid")
            else None
        )
        try:
            choice = display_backend.select_optimal_mode(output.get("modes", []), preferred)
        except ValueError as exc:
            messagebox.showerror("Automatic monitor mode", str(exc))
            return
        self.mode_var.set(str(choice["mode"]))
        self.rate_var.set(f"{float(choice['refresh_hz']):g}")
        detail = (
            f"Selected {choice['mode']} at {choice['refresh_hz']:g} Hz "
            f"({choice['source'].replace('-', ' ')})."
        )
        if choice["source"] == "largest-advertised":
            detail += " EDID preferred timing and XRandR preferred markers were unavailable."
        self.apply_display_mode(success_message=detail)

    def auto_tune_monitor_color_profile(self) -> None:
        """Apply and persist a conservative neutral sRGB/D65 software profile."""
        output = self.selected_output()
        if not output:
            messagebox.showwarning(APP_NAME, "Select a connected monitor before applying a color profile.")
            return
        self.color.update({
            "BRIGHTNESS": 0.0,
            "CONTRAST": 100.0,
            "GAMMA": 1.0,
            "RED": 100.0,
            "GREEN": 100.0,
            "BLUE": 100.0,
            "HUE": 0.0,
            "SATURATION": 100.0,
            "TEMPERATURE": 6500.0,
        })
        if not self.apply_color(show_message=False):
            messagebox.showwarning(
                "Monitor color profile",
                "The neutral sRGB/D65 software profile could not be applied to this output. Check the display Color page for the active backend and permissions.",
            )
            return
        self.preferred_display_tab = "Color"
        messagebox.showinfo(
            "Monitor color profile",
            f"Applied and saved a neutral display baseline for {output['name']}: identity gamma, neutral RGB gains, 100% saturation and 6500 K white point. This is not a measured sRGB calibration or factory profile; an accurate monitor-specific ICC profile requires a colorimeter or a measured ICC/ICM file.",
        )
        self.show_page("Display")

    def capture_output_transform(self, output_name: str) -> tuple[str | None, list[float] | None]:
        """Capture the active output's rotation and exact RandR 3x3 transform."""
        result = run(["xrandr", "--verbose", "--query"], timeout=12)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout).strip() or "XRandR verbose query failed.")
        block: list[str] = []
        active = False
        for line in result.stdout.splitlines():
            if re.match(r"^\S+\s+(?:connected|disconnected)", line):
                if active:
                    break
                active = line.split()[0] == output_name
            if active:
                block.append(line)
        if not block:
            raise RuntimeError(f"Display {output_name} disappeared from the XRandR output list.")
        rotation = (
            display_backend.parse_xrandr_output_rotation("\n".join(block))
            if display_backend else None
        )
        transform = display_backend.parse_xrandr_transform("\n".join(block)) if display_backend else None
        return rotation, transform

    @staticmethod
    def output_mode_is_attached(query_text: str, output_name: str, mode_name: str) -> bool:
        active = False
        for line in query_text.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1] in {"connected", "disconnected"}:
                active = parts[0] == output_name and parts[1] == "connected"
                continue
            if active and parts and parts[0] == mode_name:
                return True
        return False

    @staticmethod
    def cleanup_custom_mode(output_name: str, mode_name: str,
                            created_mode: bool, added_mode: bool) -> None:
        if added_mode:
            run(["xrandr", "--output", output_name, "--delmode", mode_name], timeout=10)
        if created_mode:
            run(["xrandr", "--rmmode", mode_name], timeout=10)

    def export_custom_edid_override(self) -> None:
        """Export a checksum-validated EDID override file; never flash monitor EEPROM."""
        if display_backend is None or not self.last_custom_modeline:
            messagebox.showwarning(APP_NAME, "Create a custom CVT mode before exporting an EDID override.")
            return
        output = self.selected_output()
        if not output:
            messagebox.showwarning(APP_NAME, "Select a connected display before exporting its EDID.")
            return
        connector = self._connector_for_output(str(output["name"]))
        if not connector:
            messagebox.showerror("EDID override", "The selected connector's kernel EDID could not be located.")
            return
        edid_path = Path("/sys/class/drm") / f"{connector['card']}-{connector['connector']}" / "edid"
        try:
            original = edid_path.read_bytes()
            patched = display_backend.add_edid_detailed_timing(original, self.last_custom_modeline)
        except (OSError, ValueError) as exc:
            messagebox.showerror("EDID override", str(exc))
            return
        destination = filedialog.asksaveasfilename(
            title="Export EDID override file",
            defaultextension=".bin",
            initialfile=f"FLASH-{output['name']}-custom-edid.bin",
            filetypes=(("EDID binary", "*.bin"), ("All files", "*.*")),
        )
        if not destination:
            return
        try:
            Path(destination).write_bytes(patched)
        except OSError as exc:
            messagebox.showerror("EDID override", str(exc))
            return
        messagebox.showinfo(
            "EDID override exported",
            "A checksum-valid EDID override file was exported. It does not write monitor EEPROM or activate a kernel boot override. Kernel EDID firmware overrides require separate connector-specific configuration and a recovery plan.",
        )

    def create_custom_display_mode(self, *, persist: bool = True) -> None:
        if self.is_wayland_session():
            messagebox.showwarning(
                APP_NAME,
                "Custom display modes require a direct X11/XRandR session. Use your Wayland compositor's display controls instead.",
            )
            return
        output = self.selected_output()
        if not output:
            messagebox.showwarning(APP_NAME, "Select a connected display before creating a custom resolution.")
            return
        output_name = str(output["name"])
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output_name):
            messagebox.showerror(APP_NAME, "The selected XRandR output name is invalid.")
            return
        if display_backend is None:
            messagebox.showerror(APP_NAME, "The FLASH display backend is missing. Re-run the installer.")
            return
        try:
            request = display_backend.validate_custom_mode_request(
                int(self.custom_width_var.get().strip()),
                int(self.custom_height_var.get().strip()),
                float(self.custom_refresh_var.get().strip()),
            )
        except (ValueError, TypeError) as exc:
            messagebox.showerror("Custom resolution", str(exc))
            return
        cvt = shutil_which("cvt")
        if not cvt:
            messagebox.showerror(
                "Custom resolution",
                "The CVT timing generator is missing. Install the xcvt package, then re-open FLASH.",
            )
            return
        connector = self._connector_for_output(output_name)
        range_info = (
            connector.get("edid", {}).get("range_limits")
            if connector and isinstance(connector.get("edid"), dict)
            else None
        )
        try:
            automatic_timing = display_backend.generate_automatic_cvt_modeline(
                cvt, request["width"], request["height"], request["refresh_hz"],
                range_info,
            )
            modeline = automatic_timing["modeline"]
            edid_check = automatic_timing["edid_check"]
            scale = display_backend.validate_xrandr_scale(self.scale_var.get())
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Automatic CVT modeline rejected", str(exc))
            return

        # Capture the previous output configuration before changing the X server.
        fresh_outputs = self.detect_outputs()
        fresh_output = next((item for item in fresh_outputs if item["name"] == output_name), None)
        if not fresh_output:
            messagebox.showerror("Custom display mode", f"{output_name} is no longer connected.")
            return
        old_mode_size = str(fresh_output.get("current", ""))
        old_rate = next(
            (str(rate) for size, rate, current, _preferred in fresh_output.get("modes", [])
             if size == old_mode_size and current),
            "",
        )
        mode_names = fresh_output.get("mode_names", {})
        old_mode = (
            mode_names.get((old_mode_size, round(float(old_rate), 3)), old_mode_size)
            if old_rate and isinstance(mode_names, dict)
            else old_mode_size
        )
        try:
            old_rotation, old_transform = self.capture_output_transform(output_name)
        except RuntimeError as exc:
            messagebox.showerror("Display state unavailable", str(exc))
            return

        mode_digest = hashlib.sha256(
            " ".join(modeline["arguments"]).encode("ascii")
        ).hexdigest()[:8]
        mode_name = (
            f"FLASH_{request['width']}x{request['height']}_"
            f"{int(round(float(modeline['refresh_hz']) * 1000))}mHz_{mode_digest}"
        )
        query = run(["xrandr", "--query"], timeout=12)
        if query.returncode != 0:
            messagebox.showerror("Display query failed", (query.stderr or query.stdout).strip())
            return

        created_mode = False
        added_mode = False
        new_mode = run(["xrandr", "--newmode", mode_name, *modeline["arguments"]], timeout=15)
        if new_mode.returncode == 0:
            created_mode = True
        elif mode_name not in run(["xrandr", "--verbose"], timeout=15).stdout:
            messagebox.showerror(
                "Custom mode creation failed",
                (new_mode.stderr or new_mode.stdout).strip() or "XRandR rejected the generated mode.",
            )
            return

        if not self.output_mode_is_attached(query.stdout, output_name, mode_name):
            added = run(["xrandr", "--addmode", output_name, mode_name], timeout=15)
            if added.returncode != 0:
                self.cleanup_custom_mode(output_name, mode_name, created_mode, False)
                messagebox.showerror(
                    "Custom mode attachment failed",
                    (added.stderr or added.stdout).strip()
                    or "XRandR could not attach the generated mode to this output.",
                )
                return
            added_mode = True

        requested_rotation = (
            self.rotation_var.get()
            if self.rotation_var.get() != old_rotation else None
        )
        transaction = self.run_display_mode_transaction(
            output_name, mode_name, f"{float(modeline['refresh_hz']):g}",
            requested_rotation, scale,
            old_mode=old_mode, old_rate=old_rate,
            old_rotation=old_rotation, old_transform=old_transform,
        )
        if transaction.get("status") != "applied":
            self.cleanup_custom_mode(output_name, mode_name, created_mode, added_mode)
            detail = (
                f"XRandR {transaction.get('stage', 'configuration')} failed:\n"
                f"{transaction.get('error', 'Unknown XRandR error')}"
            )
            if transaction.get("rollback_succeeded") is True:
                detail += "\nThe previous display mode and transform were restored."
            elif transaction.get("rollback_succeeded") is False:
                detail += (
                    "\nWARNING: automatic rollback also failed: "
                    + str(transaction.get("rollback_error", "unknown error"))
                )
            detail += (
                "\n\nThe requested timing may exceed the monitor, cable, adapter, "
                "GPU link or X server framebuffer limits. No CRTC is forced."
            )
            messagebox.showerror("Custom display mode failed", detail)
            return

        self.last_custom_modeline = dict(modeline)
        self.last_custom_modeline["profile_name"] = mode_name
        self.mode_var.set(f"{request['width']}x{request['height']}")
        self.rate_var.set(f"{float(modeline['refresh_hz']):g}")
        self.custom_width_var.set(str(request["width"]))
        self.custom_height_var.set(str(request["height"]))
        self.custom_refresh_var.set(f"{float(modeline['refresh_hz']):g}")
        if not edid_check["checked"]:
            self.label(
                self.content,
                "The monitor does not publish usable EDID scan-rate limits. FLASH relied on XRandR's non-mutating preflight and still requires on-screen confirmation; this is not a guarantee of panel compatibility.",
                color=WARN, bg=BG, wraplength=850,
            ).pack(anchor="w", pady=4)
        self.confirm_display_mode(
            output_name, old_mode, old_rate, old_rotation,
            custom_mode=(mode_name, created_mode, added_mode),
            old_transform=old_transform,
            custom_modeline=self.last_custom_modeline,
            persist=persist,
        )

    def update_mode_choices(self) -> None:
        output = self.selected_output()
        if not output:
            self.mode_box.configure(values=[])
            self.rate_box.configure(values=[])
            return
        modes = output.get("modes", [])
        sizes = sorted({str(item[0]) for item in modes})
        self.mode_box.configure(values=sizes)
        if sizes and self.mode_var.get() not in sizes:
            current = str(output.get("current", ""))
            self.mode_var.set(current if current in sizes else sizes[0])
        self.update_rates()

    def update_rates(self) -> None:
        output = self.selected_output()
        mode = self.mode_var.get()
        rates = sorted({float(item[1]) for item in (output or {}).get("modes", [])
                        if item[0] == mode})
        labels = [f"{rate:g}" for rate in rates]
        self.rate_box.configure(values=labels)
        current_rate = next((str(rate) for size, rate, current, _pref in (output or {}).get("modes", [])
                             if size == mode and current), "")
        if labels and self.rate_var.get() not in labels:
            self.rate_var.set(current_rate if current_rate in labels else labels[0])

    @staticmethod
    def is_wayland_session() -> bool:
        return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))

    def build_xrandr_multi_display_controls(self, parent: tk.Widget) -> None:
        """Expose safe RandR multi-monitor placement and primary-output controls."""
        card = self.card(parent, "Multi-display layout")
        card.pack(fill="x", pady=10)
        if self.is_wayland_session():
            self.label(
                card,
                "Wayland owns physical output topology. Use the compositor's display settings; XRandR layout controls are disabled here.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=12)
            return
        selected = self.selected_output()
        output_name = str(selected.get("name", "")) if selected else ""
        references = [
            str(item.get("name", "")) for item in self.outputs
            if str(item.get("name", "")) and str(item.get("name", "")) != output_name
        ]
        if references and self.layout_reference_var.get() not in references:
            self.layout_reference_var.set(references[0])
        self.label(
            card,
            "Position the selected monitor relative to another connected output. RandR calculates the final framebuffer layout and chooses the CRTC; FLASH does not hard-code CRTC IDs. Each change is preflighted and the previous position is restored if the apply fails.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 9))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=5)
        self.label(row, "Place selected output", color=TEXT).pack(side="left")
        ttk.Combobox(
            row, textvariable=self.layout_relation_var,
            values=("left-of", "right-of", "above", "below", "same-as"),
            state="readonly", width=13,
        ).pack(side="left", padx=8)
        self.label(row, "relative to", color=TEXT).pack(side="left", padx=(6, 3))
        ttk.Combobox(
            row, textvariable=self.layout_reference_var,
            values=references, state="readonly" if references else "disabled",
            width=18,
        ).pack(side="left", padx=4)
        self.action_button(
            card, "APPLY RELATIVE POSITION", self.apply_output_layout,
            primary=True,
        ).pack(anchor="w", padx=16, pady=(8, 5))
        self.action_button(
            card, "SET PRIMARY DISPLAY", self.set_primary_output,
        ).pack(anchor="w", padx=16, pady=(0, 9))
        if not references:
            self.label(
                card,
                "Connect a second display to enable relative-position controls. Primary-display selection remains available for a single output.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 10))

    def save_xrandr_layout_profile(self) -> int:
        """Atomically save connected output positions and the primary marker."""
        if display_backend is None:
            raise RuntimeError("The FLASH XRandR display backend is missing.")
        query = run(["xrandr", "--query"], timeout=12)
        if query.returncode != 0:
            raise RuntimeError((query.stderr or query.stdout).strip() or "XRandR layout query failed.")
        layout = display_backend.parse_xrandr_layout(query.stdout)
        entries: dict[str, dict[str, object]] = {}
        for name, info in layout.get("outputs", {}).items():
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", name):
                continue
            if not isinstance(info, dict):
                continue
            position = info.get("position")
            if not isinstance(position, (tuple, list)) or len(position) != 2:
                continue
            x, y = position
            if any(isinstance(value, bool) or not isinstance(value, int) for value in (x, y)):
                continue
            if any(not -32768 <= value <= 32768 for value in (x, y)):
                continue
            entries[name] = {
                "x": x, "y": y, "primary": bool(info.get("primary")),
            }
        if not entries:
            raise RuntimeError("XRandR did not report an active output position to save.")
        if sum(bool(value["primary"]) for value in entries.values()) > 1:
            raise RuntimeError("XRandR reported more than one primary output.")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".display-layout.", dir=str(self.config_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "outputs": entries}, stream, indent=2)
                stream.write("\n")
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, self.display_layout_file)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return len(entries)

    def apply_output_layout(self) -> None:
        """Move the selected output relative to a connected reference display."""
        if self.is_wayland_session():
            messagebox.showwarning(APP_NAME, "Display layout is managed by the active Wayland compositor.")
            return
        if display_backend is None:
            messagebox.showerror(APP_NAME, "The FLASH display backend is missing. Re-run the installer.")
            return
        selected = self.selected_output()
        if not selected:
            messagebox.showwarning(APP_NAME, "Select a connected display before changing its position.")
            return
        output_name = str(selected.get("name", ""))
        reference = self.layout_reference_var.get().strip()
        relation = self.layout_relation_var.get().strip()
        query = run(["xrandr", "--query"], timeout=12)
        if query.returncode != 0:
            messagebox.showerror("XRandR layout", (query.stderr or query.stdout).strip() or "XRandR could not read the current display layout.")
            return
        try:
            layout = display_backend.parse_xrandr_layout(query.stdout)
            outputs = layout.get("outputs", {})
            target = outputs.get(output_name) if isinstance(outputs, dict) else None
            if not isinstance(target, dict) or not target.get("connected"):
                raise ValueError(f"{output_name} is no longer connected.")
            if target.get("position") is None:
                raise ValueError(
                    f"{output_name} has no active CRTC position. Enable it through the desktop display settings before moving it."
                )
            if reference not in outputs:
                raise ValueError("Choose another connected output as the reference.")
            runner = lambda args, **kwargs: run(args, timeout=int(kwargs.get("timeout", 12)))
            result = display_backend.run_xrandr_position_transaction(
                output_name, relation, reference=reference,
                old_position=target["position"], runner=runner,
            )
        except (ValueError, TypeError, OSError) as exc:
            messagebox.showerror("XRandR layout", str(exc))
            return
        if result.get("status") != "applied":
            detail = f"XRandR {result.get('stage', 'position')} failed:\n{result.get('error', 'Unknown XRandR error')}"
            if result.get("rollback_succeeded") is True:
                detail += "\nThe previous output position was restored."
            elif result.get("rollback_succeeded") is False:
                detail += "\nWARNING: automatic position rollback also failed: " + str(result.get("rollback_error", "unknown error"))
            messagebox.showerror("Display position failed", detail)
            return
        try:
            saved_count = self.save_xrandr_layout_profile()
        except (OSError, RuntimeError, ValueError) as exc:
            messagebox.showwarning(
                "Display layout applied",
                f"{output_name} was positioned {relation} {reference}, but persistence could not be saved: {exc}",
            )
            self.refresh_outputs()
            return
        self.refresh_outputs()
        messagebox.showinfo(
            "Display layout",
            f"{output_name} was positioned {relation} {reference}. Saved the positions of {saved_count} active output(s) for the next X11 login.",
        )

    def set_primary_output(self) -> None:
        """Set the selected connected output as primary and verify XRandR read-back."""
        if self.is_wayland_session():
            messagebox.showwarning(APP_NAME, "Primary display selection is managed by the active Wayland compositor.")
            return
        if display_backend is None:
            messagebox.showerror(APP_NAME, "The FLASH display backend is missing. Re-run the installer.")
            return
        selected = self.selected_output()
        if not selected:
            messagebox.showwarning(APP_NAME, "Select a connected display first.")
            return
        output_name = str(selected.get("name", ""))
        query = run(["xrandr", "--query"], timeout=12)
        if query.returncode != 0:
            messagebox.showerror("Primary display", (query.stderr or query.stdout).strip() or "XRandR could not read the current display layout.")
            return
        try:
            layout = display_backend.parse_xrandr_layout(query.stdout)
            outputs = layout.get("outputs", {})
            if output_name not in outputs:
                raise ValueError(f"{output_name} is not a connected XRandR output.")
            previous = next(
                (name for name, info in outputs.items()
                 if isinstance(info, dict) and info.get("primary")),
                None,
            )
            if previous == output_name:
                messagebox.showinfo("Primary display", f"{output_name} is already the primary output.")
                return
            dryrun = run(
                display_backend.build_xrandr_primary_command(output_name, dry_run=True),
                timeout=15,
            )
            if dryrun.returncode != 0:
                raise RuntimeError((dryrun.stderr or dryrun.stdout).strip() or "XRandR rejected the primary-output preflight.")
            applied = run(display_backend.build_xrandr_primary_command(output_name), timeout=15)
            if applied.returncode != 0:
                raise RuntimeError((applied.stderr or applied.stdout).strip() or "XRandR rejected the primary-output change.")
            verify = run(["xrandr", "--query"], timeout=12)
            verified = (
                display_backend.parse_xrandr_layout(verify.stdout)
                if verify.returncode == 0 else {"outputs": {}}
            )
            if not verified.get("outputs", {}).get(output_name, {}).get("primary"):
                if previous and previous in outputs:
                    run(display_backend.build_xrandr_primary_command(previous), timeout=15)
                raise RuntimeError("The X server did not report the requested output as primary; the previous primary output was restored where possible.")
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            messagebox.showerror("Primary display", str(exc))
            return
        try:
            self.save_xrandr_layout_profile()
        except (OSError, RuntimeError, ValueError) as exc:
            messagebox.showwarning(
                "Primary display applied",
                f"{output_name} is now primary, but persistence could not be saved: {exc}",
            )
            self.refresh_outputs()
            return
        self.refresh_outputs()
        messagebox.showinfo("Primary display", f"{output_name} is now primary and will be restored at the next X11 login.")

    def run_display_mode_transaction(
        self,
        output: str,
        mode: str,
        rate: str | None,
        rotation: str | None,
        scale: str,
        *,
        old_mode: str,
        old_rate: str,
        old_rotation: str | None,
        old_transform: list[float] | None,
    ) -> dict[str, object]:
        if display_backend is None:
            raise RuntimeError("The FLASH XRandR display backend is missing. Re-run the installer.")
        runner = lambda args, **kwargs: run(args, timeout=int(kwargs.get("timeout", 12)))
        return display_backend.run_xrandr_mode_transaction(
            output, mode, rotation, scale, rate=rate or None,
            old_mode=old_mode or None, old_rate=old_rate or None,
            old_rotation=old_rotation or None, old_transform=old_transform,
            runner=runner,
        )

    def apply_display_mode(self, *, success_message: str | None = None) -> None:
        if self.is_wayland_session():
            messagebox.showwarning(APP_NAME, "Physical display-mode changes must be made through your Wayland compositor.")
            return
        selected = self.selected_output()
        if not selected:
            messagebox.showwarning(APP_NAME, "No connected XRandR output is selected.")
            return
        output_name = str(selected["name"])
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output_name):
            messagebox.showerror(APP_NAME, "The selected XRandR output name is invalid.")
            return
        new_mode = self.mode_var.get().strip()
        new_rate = self.rate_var.get().strip()
        rotation = self.rotation_var.get()
        if not new_mode:
            messagebox.showwarning(APP_NAME, "Choose a display mode first.")
            return
        fresh_outputs = self.detect_outputs()
        output = next((item for item in fresh_outputs if item["name"] == output_name), None)
        if not output:
            messagebox.showerror("Display mode", f"{output_name} is no longer connected.")
            return
        advertised = [item for item in output.get("modes", []) if item[0] == new_mode]
        if not advertised:
            messagebox.showerror(
                "Display mode",
                f"{new_mode} is not advertised by {output_name}. Refresh the list or generate a custom CVT mode.",
            )
            return
        if new_rate:
            try:
                requested_rate = float(new_rate)
            except ValueError:
                messagebox.showerror("Display refresh rate", "Refresh rate must be numeric.")
                return
            if not any(abs(float(item[1]) - requested_rate) < 0.1 for item in advertised):
                messagebox.showerror(
                    "Display refresh rate",
                    f"{new_rate} Hz is not advertised for {new_mode} on {output_name}.",
                )
                return
        old_mode_size = str(output.get("current", ""))
        old_rate = next(
            (str(rate) for size, rate, current, _preferred in output.get("modes", [])
             if size == old_mode_size and current),
            "",
        )
        mode_names = output.get("mode_names", {})
        old_mode = (
            mode_names.get((old_mode_size, round(float(old_rate), 3)), old_mode_size)
            if old_rate and isinstance(mode_names, dict)
            else old_mode_size
        )
        try:
            old_rotation, old_transform = self.capture_output_transform(output_name)
            if display_backend is None:
                raise RuntimeError("The FLASH XRandR display backend is missing. Re-run the installer.")
            scale = display_backend.validate_xrandr_scale(self.scale_var.get())
            actual_mode = new_mode
            if new_rate and isinstance(mode_names, dict):
                actual_mode = mode_names.get((new_mode, round(float(new_rate), 3)), new_mode)
            requested_rotation = rotation if rotation != old_rotation else None
            transaction = self.run_display_mode_transaction(
                output_name, actual_mode, new_rate, requested_rotation, scale,
                old_mode=str(old_mode), old_rate=old_rate,
                old_rotation=old_rotation, old_transform=old_transform,
            )
        except (RuntimeError, ValueError, TypeError, OSError) as exc:
            messagebox.showerror("Display preflight", str(exc))
            return
        if transaction.get("status") != "applied":
            detail = (
                f"XRandR {transaction.get('stage', 'configuration')} failed:\n"
                f"{transaction.get('error', 'Unknown XRandR error')}"
            )
            if transaction.get("rollback_succeeded") is True:
                detail += "\nThe previous display mode and transform were restored."
            elif transaction.get("rollback_succeeded") is False:
                detail += (
                    "\nWARNING: automatic rollback also failed: "
                    + str(transaction.get("rollback_error", "unknown error"))
                )
            detail += (
                "\n\nCheck the monitor's advertised modes, refresh rate, cable bandwidth, "
                "other active outputs and X server framebuffer limits. FLASH does not force a CRTC."
            )
            messagebox.showerror("Display mode failed", detail)
            return
        self.confirm_display_mode(
            output_name, old_mode, old_rate, old_rotation,
            old_transform=old_transform,
            success_message=success_message,
        )

    def confirm_display_mode(
        self, output: str, old_mode: str, old_rate: str, old_rotation: str | None,
        *, custom_mode: tuple[str, bool, bool] | None = None,
        old_transform: list[float] | None = None,
        custom_modeline: dict[str, object] | None = None,
        success_message: str | None = None,
        persist: bool = True,
    ) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Test display resolution")
        dialog.configure(bg=PANEL)
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("460x205")
        tk.Label(
            dialog, text="Test this display mode. Keep or revert.", bg=PANEL, fg=TEXT,
            font=("Arial", 12, "bold"),
        ).pack(anchor="w", padx=20, pady=(18, 8))
        countdown = tk.Label(
            dialog, text="Reverting in 15 seconds unless confirmed.",
            bg=PANEL, fg=MUTED, font=("Arial", 9),
        )
        countdown.pack(anchor="w", padx=20)
        if custom_modeline is not None and persist:
            tk.Label(
                dialog,
                text="KEEP also saves this custom modeline for X11 login restoration.",
                bg=PANEL, fg=MUTED, font=("Arial", 9),
            ).pack(anchor="w", padx=20, pady=(4, 0))
        state = {"seconds": 15, "after": None, "finished": False}

        def close_dialog() -> None:
            if state["after"]:
                try:
                    dialog.after_cancel(state["after"])
                except tk.TclError:
                    pass
                state["after"] = None
            try:
                dialog.destroy()
            except tk.TclError:
                pass

        def rollback() -> None:
            if state["finished"]:
                return
            state["finished"] = True
            if not old_mode or old_mode == "unknown":
                messagebox.showerror(
                    "Display rollback unavailable",
                    "FLASH did not capture a valid previous display mode. The accepted timing was left attached so it can be selected manually.",
                )
                close_dialog()
                return
            if display_backend is not None:
                restore_args = display_backend.build_xrandr_mode_command(
                    output, old_mode, old_rotation, None, rate=old_rate or None,
                )
            else:
                restore_args = ["xrandr", "--output", output, "--mode", old_mode]
                if old_rate:
                    restore_args.extend(["--rate", old_rate])
                if old_rotation in {"normal", "left", "right", "inverted"}:
                    restore_args.extend(["--rotate", old_rotation])
            restored = run(restore_args, timeout=20)
            if restored.returncode != 0:
                messagebox.showerror(
                    "Display rollback failed",
                    (restored.stderr or restored.stdout).strip()
                    or "XRandR could not restore the previous display mode. The custom mode was left attached for manual recovery.",
                )
                close_dialog()
                return
            if display_backend is not None and old_transform is not None:
                transform_args = display_backend.build_xrandr_transform_args(old_transform)
                if transform_args:
                    transformed = run(["xrandr", "--output", output, *transform_args], timeout=15)
                    if transformed.returncode != 0:
                        messagebox.showerror(
                            "Display transform rollback failed",
                            (transformed.stderr or transformed.stdout).strip()
                            or "The previous mode was restored, but the prior output transform could not be restored.",
                        )
                        close_dialog()
                        return
            if custom_mode is not None:
                mode_name, created_mode, added_mode = custom_mode
                self.cleanup_custom_mode(output, mode_name, created_mode, added_mode)
            close_dialog()
            self.refresh_outputs()

        def tick() -> None:
            if state["finished"]:
                return
            try:
                if not dialog.winfo_exists():
                    return
            except tk.TclError:
                return
            state["seconds"] -= 1
            if state["seconds"] <= 0:
                rollback()
                return
            countdown.configure(text=f"Reverting in {state['seconds']} seconds unless confirmed.")
            state["after"] = dialog.after(1000, tick)

        def keep() -> None:
            if state["finished"]:
                return
            state["finished"] = True
            close_dialog()
            if persist:
                self.persist_display_profile(custom_modeline=custom_modeline)
            self.refresh_outputs()
            if custom_modeline is not None and persist:
                messagebox.showinfo(
                    "Custom display resolution saved",
                    "The mode is stored in your per-output FLASH profile and will be recreated on subsequent X11 logins. This is software persistence, not a physical EDID EEPROM write.",
                )
            elif custom_modeline is not None:
                messagebox.showinfo(
                    "Custom display resolution tested",
                    "The mode remains attached for this X11 session. It was not saved to your login profile. Use ADD RESOLUTION and KEEP to enable restoration at later X11 logins.",
                )
            elif success_message:
                messagebox.showinfo("Display mode", success_message)

        buttons = tk.Frame(dialog, bg=PANEL)
        buttons.pack(anchor="e", side="bottom", padx=18, pady=18)
        self.action_button(buttons, "REVERT", rollback).pack(side="left", padx=5)
        self.action_button(buttons, "KEEP", keep, primary=True).pack(side="left", padx=5)
        dialog.protocol("WM_DELETE_WINDOW", rollback)
        state["after"] = dialog.after(1000, tick)

    @staticmethod
    def _matrix_close(left: object, right: object, tolerance: float = 1e-7) -> bool:
        if not isinstance(left, list) or not isinstance(right, list) or len(left) != 9 or len(right) != 9:
            return False
        try:
            return all(abs(float(a) - float(b)) <= tolerance for a, b in zip(left, right))
        except (TypeError, ValueError):
            return False

    def load_ctm_states(self) -> dict[str, dict[str, object]]:
        try:
            raw = json.loads(self.ctm_state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict) or not isinstance(raw.get("outputs"), dict):
            return {}
        states: dict[str, dict[str, object]] = {}
        for output, value in raw["outputs"].items():
            if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9._:-]+", output):
                continue
            if not isinstance(value, dict):
                continue
            base = value.get("base_matrix")
            last = value.get("last_applied_matrix")
            if not isinstance(base, list) or not isinstance(last, list) or len(base) != 9 or len(last) != 9:
                continue
            try:
                base = [float(item) for item in base]
                last = [float(item) for item in last]
                hue = float(value.get("hue", 0.0))
                saturation = float(value.get("saturation", 100.0))
                temperature = float(value.get("temperature", 6500.0))
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(item) and abs(item) <= 4.0 for item in base + last):
                continue
            if not math.isfinite(hue) or not -180 <= hue <= 180:
                continue
            if not math.isfinite(saturation) or not 0 <= saturation <= 200:
                continue
            if not math.isfinite(temperature) or not 2500 <= temperature <= 10000:
                continue
            states[output] = {
                "base_matrix": base,
                "last_applied_matrix": last,
                "hue": hue,
                "saturation": saturation,
                "temperature": temperature,
            }
        return states

    def save_ctm_states(self, states: dict[str, dict[str, object]]) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".ctm-state.", dir=str(self.config_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "outputs": states}, stream, indent=2)
                stream.write("\n")
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, self.ctm_state_file)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def restore_saved_ctm_profiles(self) -> list[dict[str, str]]:
        """Reapply saved per-output CTM adjustments without overwriting external changes."""
        if self.is_wayland_session() or ctm_restore is None or not self.ctm_state_file.is_file():
            return []
        try:
            return ctm_restore.restore_saved_ctm_states(
                self.ctm_state_file, CTM_HELPER_PATH,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return [{"output": "", "status": f"restore-error: {exc}"}]

    def auto_configure_display(self) -> None:
        """Re-detect the active output and reapply saved, validated FLASH settings."""
        if self.is_wayland_session():
            messagebox.showwarning(
                APP_NAME,
                "Automatic display configuration uses XRandR and is available only in an X11 session. Wayland display settings belong to its compositor.",
            )
            return
        self.outputs = self.detect_outputs()
        if not self.outputs:
            messagebox.showwarning(APP_NAME, "XRandR did not report a connected display.")
            return
        names = [str(item["name"]) for item in self.outputs]
        selected = self.output_var.get()
        if selected not in names:
            selected = next(
                (str(item["name"]) for item in self.outputs if " connected primary " in str(item.get("raw", ""))),
                names[0],
            )
            self.output_var.set(selected)
        output = next(item for item in self.outputs if str(item["name"]) == selected)
        current_mode = str(output.get("current", ""))
        if current_mode and current_mode != "unknown":
            self.mode_var.set(current_mode)
            active_rate = next(
                (f"{rate:g}" for size, rate, active, _preferred in output.get("modes", [])
                 if size == current_mode and active),
                "",
            )
            if active_rate:
                self.rate_var.set(active_rate)
        self.update_mode_choices()
        result = self.cli_run(["apply", "--backend", "x11", "--quiet"])
        if result.returncode != 0:
            messagebox.showerror(
                "Automatic display configuration",
                (result.stderr or result.stdout).strip()
                or "Saved FLASH display and color settings could not be applied.",
            )
            return
        ctm_results = self.restore_saved_ctm_profiles()
        self.outputs = self.detect_outputs()
        self.update_mode_choices()
        restored = sum(item.get("status") == "restored" for item in ctm_results)
        skipped = sum(
            item.get("status") in {
                "external-change", "unavailable", "invalid-state",
                "probe-failed", "apply-failed", "verification-failed",
            }
            for item in ctm_results
        )
        message = (
            f"Detected output: {selected}\\n"
            f"Current mode: {current_mode or 'unchanged'}\\n"
            "Saved gamma LUT, per-output color and display settings were re-applied."
        )
        if ctm_results:
            message += f"\\nHue/saturation CTM profiles restored: {restored}; safely skipped: {skipped}."
        messagebox.showinfo("Automatic display configuration", message)

    def probe_ctm(self, output: str) -> dict[str, object]:
        if self.is_wayland_session():
            return {"available": False, "reason": "Wayland color management is owned by the active compositor."}
        if not CTM_HELPER_PATH.is_file() or not os.access(CTM_HELPER_PATH, os.X_OK):
            return {"available": False, "reason": "The FLASH XRandR CTM helper is missing. Re-run the installer."}
        result = run([str(CTM_HELPER_PATH), "probe", output], timeout=12)
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            return {"available": False, "reason": (result.stderr or result.stdout or "CTM probe returned invalid data.").strip()}
        if not isinstance(payload, dict):
            return {"available": False, "reason": "CTM probe returned an unexpected response."}
        return payload

    def set_ctm_matrix(self, output: str, matrix: list[float]) -> subprocess.CompletedProcess[str]:
        if len(matrix) != 9:
            return subprocess.CompletedProcess([], 2, "", "A CTM must contain nine coefficients.")
        if not CTM_HELPER_PATH.is_file() or not os.access(CTM_HELPER_PATH, os.X_OK):
            return subprocess.CompletedProcess([], 127, "", "The FLASH XRandR CTM helper is not installed.")
        args = [str(CTM_HELPER_PATH), "set", output, *(f"{value:.12g}" for value in matrix)]
        return run(args, timeout=15)

    def apply_ctm(self, *, show_messages: bool = True) -> bool:
        output_info = self.selected_output()
        if not output_info:
            if show_messages:
                messagebox.showwarning(APP_NAME, "Select a connected display before applying hue or saturation.")
            return False
        if color_pipeline is None:
            if show_messages:
                messagebox.showerror(APP_NAME, "The FLASH colour matrix module is missing. Re-run the installer.")
            return False

        output = str(output_info["name"])
        probe = self.probe_ctm(output)
        if not probe.get("available"):
            non_neutral = (abs(float(self.color.get("HUE", 0.0))) > 1e-6 or
                           abs(float(self.color.get("SATURATION", 100.0)) - 100.0) > 1e-6 or
                           abs(float(self.color.get("TEMPERATURE", 6500.0)) - 6500.0) > 1e-6)
            if show_messages and non_neutral:
                messagebox.showwarning(
                    "Hardware hue/saturation unavailable",
                    str(probe.get("reason", "This output does not expose a compatible CTM property.")),
                )
            return not non_neutral
        if probe.get("shared_crtc"):
            if show_messages:
                messagebox.showwarning(
                    "Shared display pipeline",
                    "This output shares its CRTC with another connected output. A hardware CTM would change both displays, so FLASH will not apply a per-output colour transform.",
                )
            return False

        current = probe.get("matrix")
        if not isinstance(current, list) or len(current) != 9:
            if show_messages:
                messagebox.showerror(APP_NAME, "The display server did not return a valid CTM matrix.")
            return False
        states = self.load_ctm_states()
        existing = states.get(output)
        if existing:
            last = existing["last_applied_matrix"]
            if not self._matrix_close(current, last):
                if show_messages:
                    messagebox.showwarning(
                        "Display colour transform changed externally",
                        "Another application changed this display's CTM after FLASH last applied it. FLASH will not overwrite that change. Use ADOPT CURRENT TRANSFORM to accept it as the new baseline, then reapply your adjustments.",
                    )
                return False
            base = list(existing["base_matrix"])
        else:
            base = [float(value) for value in current]

        hue = float(self.color.get("HUE", 0.0))
        saturation = float(self.color.get("SATURATION", 100.0))
        temperature = float(self.color.get("TEMPERATURE", 6500.0))
        if abs(hue) < 1e-6 and abs(saturation - 100.0) < 1e-6 and abs(temperature - 6500.0) < 1e-6:
            if not existing:
                return True
            previous_matrix = [float(value) for value in current]
            result = self.set_ctm_matrix(output, base)
            if result.returncode != 0:
                if show_messages:
                    messagebox.showerror("CTM reset failed", (result.stderr or result.stdout).strip())
                return False
            states.pop(output, None)
            try:
                self.save_ctm_states(states)
            except OSError as exc:
                rollback = self.set_ctm_matrix(output, previous_matrix)
                if show_messages:
                    messagebox.showerror(
                        "CTM state save failed",
                        f"The previous display transform was restored. Rollback status: {'success' if rollback.returncode == 0 else 'failed'}.\\n{exc}",
                    )
                return False
            return True

        try:
            hue_saturation = color_pipeline.build_hue_saturation_matrix(hue, saturation)
            white_balance = color_pipeline.build_white_balance_matrix(temperature)
            adjustment = color_pipeline.multiply_matrices(white_balance, hue_saturation)
            composed = color_pipeline.compose_color_matrix(base, adjustment)
        except ValueError as exc:
            if show_messages:
                messagebox.showerror("Invalid color transform", str(exc))
            return False

        result = self.set_ctm_matrix(output, list(composed))
        if result.returncode != 0:
            if show_messages:
                messagebox.showerror("CTM update failed", (result.stderr or result.stdout).strip())
            return False

        states[output] = {
            "base_matrix": base,
            "last_applied_matrix": list(composed),
            "hue": hue,
            "saturation": saturation,
            "temperature": temperature,
        }
        try:
            self.save_ctm_states(states)
        except OSError as exc:
            rollback = self.set_ctm_matrix(output, [float(value) for value in current])
            if show_messages:
                messagebox.showerror(
                    "CTM state save failed",
                    f"The matrix could not be recorded. FLASH attempted to restore the previous transform. Rollback status: {'success' if rollback.returncode == 0 else 'failed'}.\\n{exc}",
                )
            return False
        return True

    def reset_ctm(self, *, show_messages: bool = True) -> bool:
        output_info = self.selected_output()
        if not output_info:
            if show_messages:
                messagebox.showwarning(APP_NAME, "Select a connected display before resetting its CTM.")
            return False
        output = str(output_info["name"])
        states = self.load_ctm_states()
        existing = states.get(output)
        if not existing:
            self.color["HUE"] = 0.0
            self.color["SATURATION"] = 100.0
            self.color["TEMPERATURE"] = 6500.0
            if show_messages:
                messagebox.showinfo("Color matrix", "FLASH has no saved CTM adjustment for this output.")
            return True

        probe = self.probe_ctm(output)
        if not probe.get("available") or probe.get("shared_crtc"):
            if show_messages:
                messagebox.showwarning(APP_NAME, str(probe.get("reason", "The CTM property is no longer available.")))
            return False
        if not self._matrix_close(probe.get("matrix"), existing["last_applied_matrix"]):
            if show_messages:
                messagebox.showwarning(
                    "External CTM change detected",
                    "Another application changed the CTM. FLASH will not overwrite it. Adopt the current transform before establishing a new FLASH baseline.",
                )
            return False

        previous_matrix = list(probe["matrix"])
        result = self.set_ctm_matrix(output, list(existing["base_matrix"]))
        if result.returncode != 0:
            if show_messages:
                messagebox.showerror("CTM reset failed", (result.stderr or result.stdout).strip())
            return False
        states.pop(output, None)
        try:
            self.save_ctm_states(states)
        except OSError as exc:
            rollback = self.set_ctm_matrix(output, previous_matrix)
            if show_messages:
                messagebox.showerror(
                    "CTM reset state error",
                    f"The previous transform was restored. Rollback status: {'success' if rollback.returncode == 0 else 'failed'}.\\n{exc}",
                )
            return False
        self.color["HUE"] = 0.0
        self.color["SATURATION"] = 100.0
        self.color["TEMPERATURE"] = 6500.0
        if show_messages:
            messagebox.showinfo("Color matrix", f"Restored the original CTM for {output}.")
            self.show_page("Display")
        return True

    def adopt_current_ctm(self) -> None:
        output_info = self.selected_output()
        if not output_info:
            messagebox.showwarning(APP_NAME, "Select a connected display first.")
            return
        output = str(output_info["name"])
        probe = self.probe_ctm(output)
        if not probe.get("available") or probe.get("shared_crtc"):
            messagebox.showwarning(APP_NAME, str(probe.get("reason", "The CTM is unavailable or shared.")))
            return
        states = self.load_ctm_states()
        states.pop(output, None)
        try:
            self.save_ctm_states(states)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Could not update the CTM state file: {exc}")
            return
        self.color["HUE"] = 0.0
        self.color["SATURATION"] = 100.0
        self.color["TEMPERATURE"] = 6500.0
        messagebox.showinfo(
            "Color transform adopted",
            f"The current CTM on {output} is now the external baseline. Hue and saturation were reset to neutral. Reapply your adjustments to layer them on top.",
        )
        self.show_page("Display")

    def ctm_controls_available(self, output: str) -> tuple[bool, str]:
        probe = self.probe_ctm(output)
        if not probe.get("available"):
            return False, str(probe.get("reason", "CTM is not exposed."))
        if probe.get("shared_crtc"):
            return False, "This output shares its CRTC with another display; per-output CTM control is unsafe."
        return True, ""


    @staticmethod
    def _normalize_connector_name(value: str) -> str:
        name = value.strip().upper()
        name = name.replace("HDMI-A-", "HDMI-")
        name = name.replace("DISPLAYPORT-", "DP-")
        return name

    def scan_ddc_monitors(self) -> None:
        if ddc_controls is None:
            messagebox.showerror(APP_NAME, "The DDC/CI support module is missing. Re-run the FLASH installer.")
            return
        if not shutil_which("ddcutil"):
            messagebox.showinfo(
                "DDC/CI monitor controls",
                "ddcutil is not installed. Install the optional package with:\\n\\nsudo apt install ddcutil\\n\\nDDC/CI is generally for external monitors; internal laptop panels usually use the kernel backlight interface.",
            )
            return
        output_info = self.selected_output()
        if not output_info:
            messagebox.showwarning(APP_NAME, "Select a connected external display before scanning DDC/CI.")
            return
        output_name = self._normalize_connector_name(str(output_info["name"]))
        detect = run(["ddcutil", "detect"], timeout=40)
        if detect.returncode != 0:
            messagebox.showerror(
                "DDC/CI scan failed",
                (detect.stderr or detect.stdout or "ddcutil could not scan monitor buses.").strip(),
            )
            return
        monitors = ddc_controls.parse_detect_output(detect.stdout)
        matching = [
            monitor for monitor in monitors
            if self._normalize_connector_name(str(monitor.get("drm_output", ""))) == output_name
        ]
        if not matching:
            self.ddc_display_number = None
            self.ddc_detected_values = {}
            messagebox.showinfo(
                "DDC/CI unavailable",
                f"No DDC/CI monitor mapped to {output_info['name']} was detected. This is normal for internal laptop panels or displays without DDC/CI support.",
            )
            self.show_page("Display")
            return
        monitor = matching[0]
        display_number = int(monitor["display"])
        result = run([
            "ddcutil", "--display", str(display_number), "getvcp", "--brief",
            "10", "12", "16", "18", "1a",
        ], timeout=30)
        if result.returncode != 0:
            self.ddc_display_number = None
            self.ddc_detected_values = {}
            messagebox.showerror(
                "DDC/CI read failed",
                (result.stderr or result.stdout or "Could not read the monitor's VCP values.").strip(),
            )
            return
        values = ddc_controls.parse_vcp_output(result.stdout)
        if not values:
            self.ddc_display_number = None
            self.ddc_detected_values = {}
            messagebox.showinfo(
                "DDC/CI controls unavailable",
                "The monitor was detected, but it did not return supported continuous brightness, contrast or RGB-gain VCP values.",
            )
            return
        self.ddc_display_number = display_number
        self.ddc_detected_values = values
        self.preferred_display_tab = "Color"
        self.show_page("Display")

    def build_ddc_controls(self, parent: tk.Widget) -> None:
        card = self.card(parent, "External monitor controls — DDC/CI")
        card.pack(fill="x", pady=10)
        output = self.selected_output()
        self.label(
            card,
            "For compatible external monitors, this reads and adjusts monitor-side brightness, contrast and RGB gains over DDC/CI. It is separate from the internal panel backlight and global GPU color pipeline.",
            color=MUTED, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 10))
        if not shutil_which("ddcutil"):
            self.label(
                card, "Optional dependency: ddcutil (sudo apt install ddcutil).",
                color=WARN,
            ).pack(anchor="w", padx=16, pady=(0, 8))
        if not output:
            self.label(card, "Select a connected display before scanning.", color=WARN).pack(
                anchor="w", padx=16, pady=(0, 8)
            )
        elif self.ddc_display_number is None:
            self.label(
                card, f"Selected output: {output['name']}  •  DDC/CI not yet scanned.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 8))
        else:
            self.label(
                card, f"DDC/CI display number: {self.ddc_display_number}",
                color=GOOD,
            ).pack(anchor="w", padx=16, pady=(0, 8))
            self.ddc_value_vars = {}
            for row in ddc_controls.control_rows(self.ddc_detected_values):
                feature = int(row["code"])
                self.label(
                    card, f"{row['name']}  •  VCP 0x{feature:02X}",
                    color=TEXT, bold=True,
                ).pack(anchor="w", padx=16, pady=(6, 0))
                variable = tk.IntVar(value=int(row["current"]))
                self.ddc_value_vars[feature] = variable
                value_label = self.label(
                    card, f"{row['current']} / {row['maximum']}",
                    color=ACCENT_HI, bold=True,
                )
                value_label.pack(anchor="e", padx=16)
                def update_label(value: str, target=value_label, maximum=int(row["maximum"])) -> None:
                    target.configure(text=f"{int(float(value))} / {maximum}")
                tk.Scale(
                    card, variable=variable, from_=0, to=int(row["maximum"]),
                    resolution=1, orient="horizontal", showvalue=False,
                    bd=0, highlightthickness=0, troughcolor="#164a70",
                    activebackground=ACCENT_HI, bg=PANEL, fg=TEXT,
                    sliderrelief="flat", command=update_label,
                ).pack(fill="x", padx=14, pady=(0, 5))
            self.action_button(
                card, "APPLY MONITOR SETTINGS", self.apply_ddc_settings, primary=True,
            ).pack(anchor="w", padx=16, pady=(8, 12))
        self.action_button(
            card, "SCAN DDC/CI MONITORS", self.scan_ddc_monitors,
        ).pack(anchor="w", padx=16, pady=(0, 14))

    def apply_ddc_settings(self) -> None:
        if ddc_controls is None or self.ddc_display_number is None:
            messagebox.showwarning(APP_NAME, "Scan and select a DDC/CI-capable external monitor first.")
            return
        attempted: list[int] = []
        errors: list[str] = []
        for feature, variable in self.ddc_value_vars.items():
            value = int(variable.get())
            try:
                command = ddc_controls.build_setvcp_command(
                    self.ddc_display_number, feature, value, self.ddc_detected_values
                )
            except ValueError as exc:
                errors.append(str(exc))
                break
            attempted.append(feature)
            result = run(command, timeout=20)
            if result.returncode != 0:
                errors.append(
                    (result.stderr or result.stdout or "The monitor rejected the VCP write.").strip()
                )
                break

        if errors:
            rollback_errors: list[str] = []
            for feature in reversed(attempted):
                previous = int(self.ddc_detected_values[feature]["current"])
                try:
                    command = ddc_controls.build_setvcp_command(
                        self.ddc_display_number, feature, previous, self.ddc_detected_values
                    )
                except ValueError as exc:
                    rollback_errors.append(f"{ddc_controls.SUPPORTED_VCP[feature]}: {exc}")
                    continue
                rollback = run(command, timeout=20)
                if rollback.returncode != 0:
                    rollback_errors.append(
                        f"{ddc_controls.SUPPORTED_VCP[feature]}: "
                        f"{(rollback.stderr or rollback.stdout).strip()}"
                    )
            detail = "Monitor writes were rolled back." if not rollback_errors else (
                "Some rollback operations failed: " + "; ".join(rollback_errors)
            )
            messagebox.showerror("DDC/CI update failed", errors[0] + "\\n\\n" + detail)
            self.scan_ddc_monitors()
            return

        applied_names = [ddc_controls.SUPPORTED_VCP[feature] for feature in attempted]
        messagebox.showinfo("DDC/CI settings", "Applied monitor controls: " + ", ".join(applied_names))
        self.scan_ddc_monitors()

    def build_display_color(self, parent: tk.Widget) -> None:
        self.color = dict(NEUTRAL_COLOR)
        self.color.update({
            key: self._number(value, NEUTRAL_COLOR[key])
            for key, value in read_kv(self.config_file).items()
            if key in {"BRIGHTNESS", "CONTRAST", "GAMMA", "RED", "GREEN", "BLUE"}
        })
        output = self.selected_output()
        if output:
            output_name = str(output["name"])
            if re.fullmatch(r"[A-Za-z0-9._:-]+", output_name):
                output_config = self.config_dir / "displays" / f"{output_name}.conf"
                self.color.update({
                    key: self._number(value, NEUTRAL_COLOR[key])
                    for key, value in read_kv(output_config).items()
                    if key in {"BRIGHTNESS", "CONTRAST", "GAMMA", "RED", "GREEN", "BLUE"}
                })
        output_name = str(output["name"]) if output else ""
        if output_name:
            saved_ctm = self.load_ctm_states().get(output_name)
            if saved_ctm:
                self.color["HUE"] = float(saved_ctm["hue"])
                self.color["SATURATION"] = float(saved_ctm["saturation"])
                self.color["TEMPERATURE"] = float(saved_ctm.get("temperature", 6500.0))
        self._color_saved_values = dict(self.color)
        self._color_slider_vars = {}
        self._color_preview_status_label = None

        profile_row = self.card(parent, "Color profiles")
        profile_row.pack(fill="x", pady=(10, 4))
        profile_names = ["Default", *sorted(self.load_profiles().keys())]
        ttk.Combobox(profile_row, textvariable=self.profile_var, values=profile_names,
                     state="readonly", width=24).pack(side="left", padx=16, pady=10)
        self.action_button(profile_row, "LOAD", self.load_selected_profile).pack(side="left", padx=4)
        self.action_button(profile_row, "SAVE AS", self.save_color_profile).pack(side="left", padx=4)
        preset_card = self.card(parent, "Quick color presets")
        preset_card.pack(fill="x", pady=8)
        preset_row = tk.Frame(preset_card, bg=PANEL)
        preset_row.pack(fill="x", padx=14, pady=(0, 12))
        for title, hue, saturation, red, green, blue in (
            ("STANDARD", 0.0, 100.0, 100.0, 100.0, 100.0),
            ("VIVID", 0.0, 125.0, 100.0, 100.0, 100.0),
            ("VIVID GAMING", 0.0, 135.0, 102.0, 100.0, 98.0),
            ("CINEMA", -2.0, 105.0, 100.0, 100.0, 98.0),
            ("COOL", 0.0, 100.0, 96.0, 100.0, 106.0),
            ("WARM", 0.0, 100.0, 106.0, 100.0, 94.0),
        ):
            self.action_button(
                preset_row, title,
                lambda h=hue, s=saturation, r=red, g=green, b=blue:
                    self.apply_color_preset(h, s, r, g, b),
            ).pack(side="left", padx=3)

        card = self.card(parent, "Brightness and contrast")
        card.pack(fill="x", pady=(14, 10))
        self.label(card, "These gamma-LUT controls affect the selected X11 display output. The panel backlight is a separate control under Display > General.", color=MUTED).pack(anchor="w", padx=16)
        self._add_slider(card, "All Colors — Brightness", "BRIGHTNESS", -50, 50, 1, self.color, suffix="%")
        self._add_slider(card, "All Colors — Contrast", "CONTRAST", 0, 200, 1, self.color, suffix="%")

        channels = self.card(parent, "RGB channel intensity")
        channels.pack(fill="x", pady=10)
        self.label(channels, "Independent red, green and blue gain adjustments.", color=MUTED).pack(anchor="w", padx=16)
        for key, title in (("RED", "Red"), ("GREEN", "Green"), ("BLUE", "Blue")):
            self._add_slider(channels, title, key, 0, 200, 1, self.color, suffix="%")

        advanced = self.card(parent, "AMD Adrenalin-style display colour — Hue, saturation and white point")
        advanced.pack(fill="x", pady=10)
        available, reason = self.ctm_controls_available(output_name) if output_name else (
            False, "No connected XRandR output is selected."
        )
        if available and not self.is_wayland_session():
            self.label(
                advanced,
                "ACTIVE: writable XRandR CTM detected. Hue, saturation and white-point temperature apply automatically as you move the sliders (350 ms debounce) and are saved per output.",
                color=GOOD, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 7))
            self._add_slider(advanced, "Selected display Hue", "HUE", -180, 180, 1, self.color, suffix="°")
            self._add_slider(advanced, "Selected display Saturation", "SATURATION", 0, 200, 1, self.color, suffix="%")
            self._add_slider(advanced, "White-point temperature", "TEMPERATURE", 2500, 10000, 100, self.color, suffix=" K")
            controls = tk.Frame(advanced, bg=PANEL)
            controls.pack(anchor="w", padx=14, pady=(0, 14))
            self.action_button(controls, "APPLY CTM", lambda: self.apply_ctm(), primary=True).pack(side="left", padx=3)
            self.action_button(controls, "RESET HUE / SATURATION", self.reset_ctm).pack(side="left", padx=3)
            if self.load_ctm_states().get(output_name):
                self.action_button(controls, "ADOPT CURRENT TRANSFORM", self.adopt_current_ctm).pack(side="left", padx=3)
            self.label(
                advanced,
                "FLASH records the original CTM, verifies each write, and checks for external changes before replacing it. Temperature is referenced to 6500 K. Slider changes apply automatically; RESET restores the saved base matrix. Cloned outputs sharing one CRTC are deliberately disabled.",
                color=MUTED, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 12))
        else:
            self._add_unavailable_slider(
                advanced, "Hue", "-180° to +180°",
                reason or "The Wayland compositor owns the display color pipeline; no compositor-independent CTM interface is available.",
            )
            self._add_unavailable_slider(
                advanced, "Saturation", "0–200%",
                reason or "The Wayland compositor owns the display color pipeline; no compositor-independent CTM interface is available.",
            )
            self._add_unavailable_slider(
                advanced, "White-point temperature", "2500–10000 K",
                reason or "The active display server does not expose a writable CTM for this output.",
            )

        gamma = self.card(parent, "Gamma")
        gamma.pack(fill="x", pady=10)
        self._add_slider(gamma, "Gamma", "GAMMA", 0.1, 3.0, 0.01, self.color, suffix="×")

        color_actions = tk.Frame(parent, bg=BG)
        color_actions.pack(fill="x", pady=(6, 4))
        apply_color_button = self.action_button(
            color_actions, "APPLY AND SAVE COLOR PROFILE", self.apply_color, primary=True
        )
        apply_color_button.pack(side="left", padx=(0, 8))
        self.action_button(
            color_actions, "RESTORE SAVED COLOR", self.restore_color_preview
        ).pack(side="left")
        self._color_preview_status_label = self.label(
            parent,
            "Live preview is enabled for brightness, contrast, gamma and RGB sliders. Use Apply and Save to persist; Restore Saved Color discards the preview.",
            color=MUTED, bg=BG, wraplength=850,
        )
        self._color_preview_status_label.pack(anchor="w", pady=(0, 8))
        if self.is_wayland_session():
            apply_color_button.configure(state="disabled", disabledforeground=MUTED)
            self.label(parent, "Global gamma-LUT and CTM changes are not exposed through a compositor-independent Wayland interface. Use the compositor color-management controls or an X11 session.", color=WARN, wraplength=850).pack(anchor="w", pady=(0, 8))

        ycc = self.card(parent, "Output color space")
        ycc.pack(fill="x", pady=8)
        values = self.supported_colorspaces(output_name) if output_name else []
        ycc_options = [v for v in values if v in ("Default", "BT709_YCC", "BT2020_YCC", "SMPTE_170M_YCC", "XVYCC_601", "XVYCC_709")]
        if any(v.endswith("_YCC") for v in ycc_options):
            self.label(ycc, "Colorspace / YCbCr signaling (connector-advertised values)", color=MUTED).pack(anchor="w", padx=16)
            current_space = self.current_colorspace(output_name)
            self.colorspace_var.set(current_space if current_space in ycc_options else ("Default" if "Default" in ycc_options else ycc_options[0]))
            ttk.Combobox(ycc, textvariable=self.colorspace_var, values=ycc_options, state="readonly", width=24).pack(anchor="w", padx=16, pady=5)
            apply_space_button = self.action_button(ycc, "APPLY COLORSPACE", self.apply_colorspace)
            apply_space_button.pack(anchor="w", padx=16, pady=(4, 14))
            if self.is_wayland_session():
                apply_space_button.configure(state="disabled", disabledforeground=MUTED)
            self.label(ycc, "YCbCr signaling is hardware-dependent. The kernel driver selects the actual wire encoding based on connector, mode and sink support; a YCC colorimetry value does not guarantee YCbCr output.", color=WARN, wraplength=800).pack(anchor="w", padx=16, pady=(0, 12))
        else:
            self.label(ycc, "YCbCr controls are unavailable for this output. No compatible Colorspace property with YCC modes was advertised by the selected connector.", color=WARN, wraplength=850).pack(fill="x", padx=16, pady=(0, 14))

        self.build_nvidia_color_controls(parent)
        self.build_kms_ctm_controls(parent, output_name)
        self.build_ddc_controls(parent)
        self.build_icc_color_management(parent)

    def build_icc_color_management(self, parent: tk.Widget) -> None:
        card = self.card(parent, "ICC color management • per-display profiles")
        card.pack(fill="x", pady=10)
        output = self.selected_output()
        output_name = str(output["name"]) if output else ""
        self.label(
            card,
            "Import ICC/ICM monitor profiles, inspect colord's display-device mapping, and set a default profile for this connector. A session color-management service must be active to apply the profile to applications and the desktop.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        if not shutil_which("colormgr") or display_backend is None:
            self.label(
                card, "colord tools are unavailable. Optional Kali packages: sudo apt install colord xiccd.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return
        devices_result = run(["colormgr", "get-devices"], timeout=20)
        profiles_result = run(["colormgr", "get-profiles"], timeout=20)
        if devices_result.returncode != 0 or profiles_result.returncode != 0:
            self.label(
                card, "colord did not return its device/profile inventory. Check the colord service and session D-Bus.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return
        devices = display_backend.parse_colormgr_devices(devices_result.stdout)
        profiles = display_backend.parse_colormgr_profiles(profiles_result.stdout)
        device = display_backend.match_display_device(devices, output_name) if output_name else None
        if not device:
            self.label(
                card,
                f"No colord display device is mapped exactly to {output_name or 'a selected connector'}. Install/start xiccd or use the desktop color manager to register this output.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        device_id = str(device.get("device_id") or device.get("object_path") or "")
        self.icc_device_var.set(device_id)
        self.label(
            card, f"Display device: {device.get('model', output_name)}  •  {device_id}",
            color=GOOD,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        profile_by_label: dict[str, str] = {}
        for profile in profiles:
            profile_id = str(profile.get("object_path", ""))
            title = str(profile.get("title") or profile.get("filename") or profile_id)
            if profile_id:
                label = f"{title}  [{profile_id.rsplit('/', 1)[-1]}]"
                profile_by_label[label] = profile_id
        profile_labels = list(profile_by_label)
        if not profile_labels:
            self.label(card, "No ICC profiles are registered with colord yet. Import a valid .icc/.icm file below.", color=MUTED).pack(
                anchor="w", padx=16, pady=(0, 8)
            )
        profile_box = ttk.Combobox(
            card, textvariable=self.icc_profile_var, values=profile_labels,
            state="readonly" if profile_labels else "disabled", width=72,
        )
        profile_box.pack(fill="x", padx=16, pady=(0, 8))
        if profile_labels and self.icc_profile_var.get() not in profile_by_label:
            profile_box.current(0)
        controls = tk.Frame(card, bg=PANEL)
        controls.pack(anchor="w", padx=16, pady=(0, 14))
        self.action_button(
            controls, "IMPORT ICC / ICM PROFILE",
            self.import_icc_profile,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            controls, "SET PROFILE AS DISPLAY DEFAULT",
            lambda m=profile_by_label: self.assign_icc_profile(m),
            primary=True,
        ).pack(side="left")

    def import_icc_profile(self) -> None:
        if display_backend is None or not shutil_which("colormgr"):
            messagebox.showwarning(APP_NAME, "Install colord to import ICC profiles.")
            return
        selected = filedialog.askopenfilename(
            title="Import display ICC profile",
            filetypes=(("ICC color profiles", "*.icc *.icm"), ("All files", "*")),
        )
        if not selected:
            return
        try:
            display_backend.validate_icc_file(Path(selected))
        except (OSError, ValueError) as exc:
            messagebox.showerror("ICC profile rejected", str(exc))
            return
        result = run(["colormgr", "import-profile", selected], timeout=45)
        if result.returncode != 0:
            messagebox.showerror("ICC import failed", (result.stderr or result.stdout).strip())
            return
        self.preferred_display_tab = "Color"
        self.show_page("Display")
        messagebox.showinfo("ICC profile imported", "The ICC profile was imported into the user color-profile store. Select it in Display > Color and assign it to the selected display.")

    def assign_icc_profile(self, profiles: dict[str, str]) -> None:
        device = self.icc_device_var.get()
        profile = profiles.get(self.icc_profile_var.get())
        if display_backend is None or not profile:
            messagebox.showwarning(APP_NAME, "Select a registered ICC profile first.")
            return
        try:
            commands = display_backend.build_profile_assignment_commands(device, profile)
        except ValueError as exc:
            messagebox.showerror("ICC profile assignment rejected", str(exc))
            return
        previous = run(["colormgr", "device-get-default-profile", device], timeout=15)
        previous_match = re.search(
            r"(?im)^\s*Object Path:\s*(/org/freedesktop/ColorManager/profiles/[A-Za-z0-9_]+)\s*$",
            previous.stdout,
        )
        for command in commands:
            result = run(command, timeout=25)
            if result.returncode != 0:
                rollback = None
                if previous_match:
                    rollback = run(
                        ["colormgr", "device-make-profile-default", device, previous_match.group(1)],
                        timeout=25,
                    )
                suffix = " Previous default profile was restored." if rollback and rollback.returncode == 0 else ""
                messagebox.showerror(
                    "ICC assignment failed",
                    (result.stderr or result.stdout).strip() + suffix,
                )
                return
        messagebox.showinfo(
            "ICC display profile",
            "The selected ICC profile is now the colord default for this monitor. The active desktop/session color-management service must load it for system-wide application.",
        )

    def apply_color_preset(self, hue: float, saturation: float, red: float, green: float, blue: float) -> None:
        self.color.update({
            "HUE": hue, "SATURATION": saturation,
            "RED": red, "GREEN": green, "BLUE": blue,
        })
        if self.apply_color(show_message=False):
            self.show_page("Display")
    def load_profiles(self) -> dict[str, dict[str, float]]:
        try:
            raw = json.loads(self.profiles_file.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return {}
            valid: dict[str, dict[str, float]] = {}
            for name, values in raw.items():
                if not isinstance(name, str) or not isinstance(values, dict):
                    continue
                valid[name] = {key: self._number(values.get(key), NEUTRAL_COLOR[key])
                               for key in NEUTRAL_COLOR}
            return valid
        except (OSError, json.JSONDecodeError):
            return {}

    def save_color_profile(self) -> None:
        name = simpledialog.askstring("Save color profile", "Profile name:", parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        profiles = self.load_profiles()
        profiles[name] = dict(self.color)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.profiles_file.with_name(self.profiles_file.name + ".tmp")
        tmp.write_text(json.dumps(profiles, indent=2) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(self.profiles_file)
        self.profile_var.set(name)
        messagebox.showinfo("Color profile", f"Saved profile '{name}'.")

    def load_selected_profile(self) -> None:
        name = self.profile_var.get()
        if name == "Default":
            self.color = dict(NEUTRAL_COLOR)
        else:
            profile = self.load_profiles().get(name)
            if profile is None:
                messagebox.showerror("Color profile", "The selected profile could not be found.")
                return
            self.color = dict(NEUTRAL_COLOR)
            self.color.update(profile)
        profile_args = ["set", "--brightness", f"{self.color['BRIGHTNESS']:g}",
                        "--contrast", f"{self.color['CONTRAST']:g}",
                        "--gamma", f"{self.color['GAMMA']:g}",
                        "--red", f"{self.color['RED']:g}",
                        "--green", f"{self.color['GREEN']:g}",
                        "--blue", f"{self.color['BLUE']:g}"]
        output = self.selected_output()
        if output:
            profile_args.extend(["--output", str(output["name"])])
        result = self.cli_run(profile_args)
        if result.returncode != 0:
            messagebox.showerror("Color profile", (result.stderr or result.stdout).strip())
            return
        if not self.apply_ctm(show_messages=False):
            messagebox.showwarning(
                "Color profile partially applied",
                "The gamma/RGB profile was applied, but the selected output's hue/saturation CTM could not be applied. Inspect the Color page's hardware capability message.",
            )
            self.show_page("Display")
            return
        messagebox.showinfo("Color profile", f"Loaded profile '{name}'.")
        self.show_page("Display")

    def schedule_live_color_apply(self) -> None:
        """Debounce gamma-LUT edits into a non-persistent preview for the selected output."""
        if self.is_wayland_session() or not self.selected_output():
            return
        if self._live_color_apply_id is not None:
            try:
                self.after_cancel(self._live_color_apply_id)
            except tk.TclError:
                pass
        self._live_color_apply_id = self.after(220, self._apply_live_color_preview)

    def _apply_live_color_preview(self) -> None:
        self._live_color_apply_id = None
        output = self.selected_output()
        if self.is_wayland_session() or not output:
            return
        args = ["preview"]
        for key in ("BRIGHTNESS", "CONTRAST", "GAMMA", "RED", "GREEN", "BLUE"):
            args.extend(["--" + key.lower(), f"{self.color[key]:g}"])
        args.extend(["--output", str(output["name"])])
        result = self.cli_run(args)
        status = self._color_preview_status_label
        if result.returncode != 0:
            message = (result.stderr or result.stdout).strip() or "The color preview could not be applied."
            if status is not None:
                status.configure(text=f"Preview unavailable: {message}", fg=WARN)
            return
        ctm_ok = self.apply_ctm(show_messages=False)
        self._live_color_preview_active = True
        if status is not None:
            if ctm_ok:
                status.configure(
                    text="LIVE PREVIEW ACTIVE — apply and save to keep these values, or restore the saved profile.",
                    fg=GOOD,
                )
            else:
                status.configure(
                    text="Gamma/RGB live preview is active; the selected output did not accept its CTM adjustment.",
                    fg=WARN,
                )

    def restore_color_preview(self) -> None:
        """Return the UI and hardware to the values loaded from the saved profile."""
        if self._live_color_apply_id is not None:
            try:
                self.after_cancel(self._live_color_apply_id)
            except tk.TclError:
                pass
            self._live_color_apply_id = None
        self.color = dict(self._color_saved_values)
        for key, variable in self._color_slider_vars.items():
            if key in self.color:
                variable.set(float(self.color[key]))
        self._apply_live_color_preview()
        self._live_color_preview_active = False
        if self._color_preview_status_label is not None:
            self._color_preview_status_label.configure(
                text="Restored the saved color profile. No settings file was changed.",
                fg=GOOD,
            )

    def schedule_live_ctm_apply(self) -> None:
        """Debounce hue/saturation edits and write one verified CTM update."""
        if self.is_wayland_session() or not self.selected_output() or color_pipeline is None:
            return
        if self._ctm_live_apply_id is not None:
            try:
                self.after_cancel(self._ctm_live_apply_id)
            except tk.TclError:
                pass
        self._ctm_live_apply_id = self.after(350, self._apply_live_ctm)

    def _apply_live_ctm(self) -> None:
        self._ctm_live_apply_id = None
        self.apply_ctm(show_messages=True)

    def _add_slider(self, parent: tk.Widget, title: str, key: str,
                    low: float, high: float, resolution: float,
                    values: dict[str, float], suffix: str = "") -> None:
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(9, 3))
        tk.Label(row, text=title, bg=PANEL, fg=TEXT,
                 font=("Arial", 9, "bold")).pack(side="left")
        value_label = tk.Label(row, text=f"{values[key]:g}{suffix}", bg=PANEL,
                                fg=ACCENT_HI, font=("Arial", 9, "bold"))
        value_label.pack(side="right")
        variable = tk.DoubleVar(value=float(values[key]))
        self._color_slider_vars[key] = variable

        def changed(value: str) -> None:
            values[key] = float(value)
            value_label.configure(text=f"{float(value):g}{suffix}")
            if key in {"HUE", "SATURATION", "TEMPERATURE"}:
                self.schedule_live_ctm_apply()
            elif key in {"BRIGHTNESS", "CONTRAST", "GAMMA", "RED", "GREEN", "BLUE"}:
                self.schedule_live_color_apply()

        scale = tk.Scale(parent, variable=variable, from_=low, to=high,
                         resolution=resolution, orient="horizontal",
                         showvalue=False, bd=0, highlightthickness=0,
                         troughcolor="#164a70", activebackground=ACCENT_HI,
                         bg=PANEL, fg=TEXT, sliderrelief="flat",
                         command=changed)
        scale.pack(fill="x", padx=14, pady=(0, 6))

    def _add_unavailable_slider(self, parent: tk.Widget, name: str,
                                range_text: str, explanation: str) -> None:
        line = tk.Frame(parent, bg=PANEL)
        line.pack(fill="x", padx=16, pady=7)
        tk.Label(line, text=name, bg=PANEL, fg=MUTED,
                 font=("Arial", 9, "bold")).pack(side="left")
        tk.Label(line, text=range_text + "  •  unavailable", bg=PANEL,
                 fg=WARN, font=("Arial", 8)).pack(side="right")
        tk.Label(parent, text=explanation, bg=PANEL, fg=MUTED,
                 font=("Arial", 8), wraplength=820, justify="left").pack(
                     anchor="w", padx=16, pady=(0, 7))

    def apply_color(self, *, show_message: bool = True) -> bool:
        args = ["set"]
        for key in ("BRIGHTNESS", "CONTRAST", "GAMMA", "RED", "GREEN", "BLUE"):
            args.extend(["--" + key.lower(), f"{self.color[key]:g}"])
        output = self.selected_output()
        if not output:
            if show_message:
                messagebox.showwarning(APP_NAME, "Select a connected display before applying a display-specific color profile.")
            return False
        args.extend(["--output", str(output["name"])])
        result = self.cli_run(args)
        if result.returncode != 0:
            if show_message:
                messagebox.showerror("Color profile failed", (result.stderr or result.stdout).strip())
            return False
        if not self.apply_ctm(show_messages=show_message):
            return False
        self._color_saved_values = dict(self.color)
        self._live_color_preview_active = False
        if self._color_preview_status_label is not None:
            self._color_preview_status_label.configure(
                text="Color values applied and saved for the selected output.", fg=GOOD
            )
        if show_message:
            messagebox.showinfo(
                "Color profile",
                "The selected display's gamma LUT and any supported hue, saturation or white-point CTM adjustments were applied. Saved values are available in your color profile.",
            )
        return True

    def apply_colorspace(self) -> None:
        if self.is_wayland_session():
            messagebox.showwarning(APP_NAME, "Connector colorspace changes must be managed by the active Wayland compositor.")
            return
        output = self.selected_output()
        if not output:
            return
        prop = self.colorspace_var.get()
        previous = self.current_colorspace(str(output["name"]))
        self.apply_randr_property_confirmed(str(output["name"]), "Colorspace", prop, previous)

    def persist_display_profile(self, custom_modeline: dict[str, object] | None = None) -> None:
        output = self.selected_output()
        if not output:
            return
        mode = self.mode_var.get().strip()
        rate = self.rate_var.get().strip()
        mode_names = output.get("mode_names", {})
        active_custom_name = (
            mode_names.get((mode, round(float(rate), 3)))
            if rate and isinstance(mode_names, dict)
            else None
        )
        if custom_modeline is None and isinstance(active_custom_name, str) and active_custom_name.startswith("FLASH_"):
            if self.last_custom_modeline and self.last_custom_modeline.get("profile_name") == active_custom_name:
                custom_modeline = self.last_custom_modeline
            else:
                custom_modeline = self.load_saved_custom_modeline(str(output["name"]))
            if not custom_modeline or custom_modeline.get("profile_name") != active_custom_name:
                messagebox.showwarning(
                    "Display profile",
                    "The selected custom mode has no matching validated FLASH modeline profile. It was not overwritten or persisted.",
                )
                return
        if custom_modeline is not None:
            timings = custom_modeline.get("timings")
            if not isinstance(timings, (list, tuple)) or len(timings) != 8:
                messagebox.showwarning("Display profile", "The custom timing is incomplete and was not saved.")
                return
            mode = f"{int(timings[0])}x{int(timings[4])}"
            rate = f"{float(custom_modeline.get('refresh_hz', 0.0)):g}"
        if not mode:
            return
        args = [
            "save-display", "--output", str(output["name"]),
            "--mode", mode,
            "--rate", rate,
            "--rotation", self.rotation_var.get(),
            "--scale", self.scale_var.get(),
            "--colorspace", self.colorspace_var.get() or "Default",
        ]
        if custom_modeline is not None:
            timings = custom_modeline["timings"]
            flags = [str(flag) for flag in custom_modeline.get("flags", [])]
            args.extend([
                "--custom-name", str(custom_modeline.get("profile_name", "")),
                "--custom-clock", f"{float(custom_modeline.get('pixel_clock_mhz', 0.0)):.2f}",
                "--custom-timings", ",".join(str(int(value)) for value in timings),
                "--custom-flags", ",".join(flags),
            ])
        result = self.cli_run(args)
        if result.returncode != 0:
            messagebox.showwarning("Display profile", (result.stderr or result.stdout).strip())

    def build_display_info(self, parent: tk.Widget) -> None:
        out = self.selected_output()
        card = self.card(parent, "Display information")
        card.pack(fill="x", pady=14)
        if not out:
            self.label(card, "No XRandR display information is available.", color=WARN).pack(padx=16, pady=14)
            return
        props = self.output_properties(str(out["name"]))
        for text in (f"Output: {out['name']}", f"Current mode: {out['current']}",
                     f"Available modes: {len(out.get('modes', []))}",
                     f"Advertised Colorspace values: {', '.join(self.supported_colorspaces(str(out['name']))) or 'not exposed'}"):
            self.label(card, text).pack(anchor="w", padx=16, pady=4)
        if display_backend is not None:
            connector_records = display_backend.collect_connector_inventory()
            connector = next(
                (item for item in connector_records if item["connector"] == str(out["name"])),
                None,
            )
            if connector:
                info = connector.get("edid")
                edid_card = self.card(parent, "Kernel connector and EDID")
                edid_card.pack(fill="x", pady=8)
                lines = [
                    f"Kernel connector: {connector['card']}-{connector['connector']}",
                    f"Connection: {connector['status']}  •  enabled: {connector['enabled']}",
                    f"Kernel-advertised modes: {', '.join(connector.get('modes', [])) or 'not exposed'}",
                ]
                if info:
                    timing = info.get("preferred_timing")
                    lines.extend([
                        f"EDID: {info['manufacturer']} {info['name']}  •  product {info['product_code']}  •  serial {info['serial_number']}",
                        f"Manufactured: week {info['manufacture_week']} / {info['manufacture_year']}  •  EDID {info['version']}  •  digital: {info['digital']}",
                        f"Physical size: {info['size_cm'][0]} × {info['size_cm'][1]} cm  •  gamma: {info['gamma'] if info['gamma'] is not None else 'unspecified'}",
                        f"Chromaticity (xy): {info['chromaticity']}",
                        f"EDID blocks: {info['block_count']}  •  checksum: {'valid' if info['checksum_valid'] else 'INVALID'}",
                    ])
                    if timing:
                        lines.append(f"Preferred detailed timing: {timing['width']}×{timing['height']} @ approximately {timing['refresh_hz']} Hz")
                    if info.get("range_limits"):
                        lines.append(f"EDID timing limits: {info['range_limits']}")
                else:
                    lines.append("EDID is unavailable or failed structural validation.")
                for line in lines:
                    self.label(edid_card, line, color=MUTED, wraplength=850).pack(
                        anchor="w", padx=16, pady=3
                    )

        details = self.card(parent, "Connector properties")
        details.pack(fill="both", expand=True, pady=10)
        box = tk.Text(details, height=15, bg="#061827", fg="#bcd4e5",
                      insertbackground=TEXT, relief="flat", wrap="word",
                      font=("DejaVu Sans Mono", 8))
        box.pack(fill="both", expand=True, padx=12, pady=12)
        box.insert("1.0", props or "No connector properties were returned.")
        box.configure(state="disabled")


    def randr_property_info(self, output: str, property_name: str) -> dict[str, object] | None:
        if display_backend is None:
            return None
        return display_backend.parse_randr_properties(
            self.output_properties(output)
        ).get(property_name)

    def apply_randr_property_confirmed(
        self, output: str, property_name: str, value: str, previous_value: str
    ) -> None:
        if self.is_wayland_session():
            messagebox.showwarning(APP_NAME, "Physical connector properties must be changed through the active Wayland compositor.")
            return
        if display_backend is None or not display_backend.is_safe_connector_property(property_name):
            messagebox.showwarning(APP_NAME, "FLASH only changes allowlisted, documented display properties.")
            return
        property_info = display_backend.parse_randr_properties(self.output_properties(output)).get(property_name)
        if not property_info or property_info.get("immutable"):
            messagebox.showwarning(APP_NAME, "The selected connector property is no longer writable.")
            return
        if property_info.get("supported") and value not in property_info["supported"]:
            messagebox.showwarning(APP_NAME, f"{value!r} is not advertised by {property_name}.")
            return
        if "minimum" in property_info:
            try:
                number = int(value)
            except ValueError:
                messagebox.showwarning(APP_NAME, f"{property_name} requires an integer value.")
                return
            if not int(property_info["minimum"]) <= number <= int(property_info["maximum"]):
                messagebox.showwarning(
                    APP_NAME,
                    f"{property_name} must be between {property_info['minimum']} and {property_info['maximum']}.",
                )
                return
        if not previous_value:
            messagebox.showwarning(APP_NAME, "The current connector property value could not be read; refusing to change it without a rollback value.")
            return
        result = run(["xrandr", "--output", output, "--set", property_name, value], timeout=15)
        if result.returncode != 0:
            messagebox.showerror("Connector property update failed", (result.stderr or result.stdout).strip())
            return
        verify = self.randr_property_info(output, property_name)
        if verify is None or str(verify.get("current", "")).strip() != value:
            rollback = run(["xrandr", "--output", output, "--set", property_name, previous_value], timeout=15)
            messagebox.showerror(
                "Connector property verification failed",
                f"The display server did not report the requested value. Previous value rollback: {'success' if rollback.returncode == 0 else 'failed'}.",
            )
            return

        dialog = tk.Toplevel(self)
        dialog.title("Confirm connector setting")
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.grab_set()
        state = {"seconds": 15, "after": None, "finished": False}
        self.label(
            dialog,
            f"Keep {property_name} = {value} on {output}? The previous setting will be restored automatically in 15 seconds.",
            bg=BG, wraplength=430,
        ).pack(fill="x", padx=20, pady=20)
        countdown = self.label(dialog, "Reverting in 15 seconds unless confirmed.", color=WARN, bg=BG)
        countdown.pack(anchor="w", padx=20, pady=(0, 10))

        def rollback() -> None:
            if state["finished"]:
                return
            state["finished"] = True
            if state["after"]:
                try:
                    dialog.after_cancel(state["after"])
                except tk.TclError:
                    pass
            revert = run(["xrandr", "--output", output, "--set", property_name, previous_value], timeout=15)
            if revert.returncode != 0:
                messagebox.showerror("Connector rollback failed", (revert.stderr or revert.stdout).strip())
            dialog.destroy()

        def tick() -> None:
            if not dialog.winfo_exists():
                return
            state["seconds"] -= 1
            if state["seconds"] <= 0:
                rollback()
                return
            countdown.configure(text=f"Reverting in {state['seconds']} seconds unless confirmed.")
            state["after"] = dialog.after(1000, tick)

        def keep() -> None:
            if state["finished"]:
                return
            state["finished"] = True
            if state["after"]:
                try:
                    dialog.after_cancel(state["after"])
                except tk.TclError:
                    pass
            dialog.destroy()
            persistable = property_name.casefold() in {"scaling mode", "max bpc", "broadcast rgb", "colorspace"}
            if persistable:
                saved = self.cli_run([
                    "save-connector-property",
                    "--output", output,
                    "--property", property_name,
                    "--value", value,
                ])
                if saved.returncode == 0:
                    messagebox.showinfo(
                        "Connector property",
                        f"Kept {property_name} = {value}. Connector setting saved for X11 restoration.",
                    )
                else:
                    messagebox.showwarning(
                        "Connector property kept for this session",
                        f"Kept {property_name} = {value}, but FLASH could not save it for X11 login. "
                        f"{(saved.stderr or saved.stdout).strip()}",
                    )
            else:
                messagebox.showinfo(
                    "Connector property",
                    f"Kept {property_name} = {value} for this session. This property is not included in FLASH's persistent connector profile.",
                )

        buttons = tk.Frame(dialog, bg=BG)
        buttons.pack(anchor="e", side="bottom", padx=18, pady=18)
        self.action_button(buttons, "REVERT", rollback).pack(side="left", padx=5)
        self.action_button(buttons, "KEEP", keep, primary=True).pack(side="left", padx=5)
        dialog.protocol("WM_DELETE_WINDOW", rollback)
        state["after"] = dialog.after(1000, tick)

    def build_global_settings(self, parent: tk.Widget) -> None:
        card = self.card(parent, "Display global settings")
        card.pack(fill="x", pady=14)
        out = self.selected_output()
        output_name = str(out["name"]) if out else ""
        props = self.output_properties(output_name) if output_name else ""
        vrr = re.search(r"(?im)^\\s*(vrr_capable|VRR_ENABLED|vrr_enabled)\\s*:\\s*(.+)$", props)
        if vrr:
            self.label(card, f"Adaptive Sync / VRR property: {vrr.group(1)} = {vrr.group(2)}",
                       color=GOOD).pack(anchor="w", padx=16, pady=5)
        else:
            self.label(card, "Adaptive Sync: not exposed as a controllable XRandR property for this output.",
                       color=WARN, wraplength=850).pack(anchor="w", padx=16, pady=5)

        signal = self.card(parent, "Connector signal and color range")
        signal.pack(fill="x", pady=10)
        if not output_name:
            self.label(signal, "Select a connected output to inspect connector properties.", color=WARN).pack(
                anchor="w", padx=16, pady=(0, 14)
            )
        else:
            broadcast = self.randr_property_info(output_name, "Broadcast RGB")
            if broadcast and broadcast.get("supported"):
                values = list(broadcast["supported"])
                current = str(broadcast.get("current", ""))
                self.label(signal, f"Broadcast RGB current value: {current}", color=MUTED).pack(
                    anchor="w", padx=16, pady=(0, 5)
                )
                choice = tk.StringVar(value=current if current in values else values[0])
                line = tk.Frame(signal, bg=PANEL)
                line.pack(fill="x", padx=16, pady=(0, 10))
                ttk.Combobox(line, textvariable=choice, values=values, state="readonly", width=28).pack(side="left")
                self.action_button(
                    line, "APPLY RGB RANGE",
                    lambda o=output_name, p=str(current), v=choice: self.apply_randr_property_confirmed(
                        o, "Broadcast RGB", v.get(), p
                    ),
                ).pack(side="left", padx=8)
            else:
                self.label(
                    signal, "Broadcast RGB range control is not advertised by this connector.",
                    color=MUTED,
                ).pack(anchor="w", padx=16, pady=5)

            bpc = self.randr_property_info(output_name, "max bpc")
            if bpc and isinstance(bpc.get("minimum"), int) and isinstance(bpc.get("maximum"), int):
                minimum, maximum = int(bpc["minimum"]), int(bpc["maximum"])
                current = str(bpc.get("current", ""))
                values = [str(value) for value in range(minimum, maximum + 1)]
                self.label(
                    signal, f"Maximum bits per channel: {current}  •  advertised range {minimum}–{maximum}",
                    color=MUTED,
                ).pack(anchor="w", padx=16, pady=(4, 5))
                choice = tk.StringVar(value=current if current in values else values[-1])
                line = tk.Frame(signal, bg=PANEL)
                line.pack(fill="x", padx=16, pady=(0, 10))
                ttk.Combobox(line, textvariable=choice, values=values, state="readonly", width=10).pack(side="left")
                self.action_button(
                    line, "APPLY MAX BPC",
                    lambda o=output_name, p=current, v=choice: self.apply_randr_property_confirmed(
                        o, "max bpc", v.get(), p
                    ),
                ).pack(side="left", padx=8)
            else:
                self.label(
                    signal, "Maximum bits-per-channel selection is not exposed by this connector.",
                    color=MUTED,
                ).pack(anchor="w", padx=16, pady=5)

            hdr_supported = "HDR_OUTPUT_METADATA" in props or "HDR_OUTPUT_METADATA" in props.upper()
            self.label(
                signal,
                "HDR output metadata property detected; actual HDR mode and metadata are managed by the display server." if hdr_supported else
                "HDR output metadata property was not exposed through this XRandR connector.",
                color=GOOD if hdr_supported else MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(2, 14))

        extended = self.card(parent, "Additional standard connector controls")
        extended.pack(fill="x", pady=10)
        if output_name and display_backend is not None:
            parsed = display_backend.parse_randr_properties(props)
            controls = display_backend.safe_connector_controls(parsed)
            for item in controls:
                if item["name"].casefold() in {"broadcast rgb", "colorspace", "max bpc"}:
                    continue
                row = tk.Frame(extended, bg=PANEL)
                row.pack(fill="x", padx=16, pady=6)
                self.label(
                    row, f"{item['name']}  •  current: {item['current']}",
                    color=MUTED,
                ).pack(side="left")
                if item["kind"] == "enum":
                    values = item["supported"]
                    choice = tk.StringVar(value=item["current"] if item["current"] in values else values[0])
                    ttk.Combobox(row, textvariable=choice, values=values, state="readonly", width=25).pack(side="right", padx=5)
                    previous = item["current"]
                    self.action_button(
                        row, "APPLY",
                        lambda o=output_name, p=item["name"], v=choice, old=previous:
                            self.apply_randr_property_confirmed(o, p, v.get(), old),
                    ).pack(side="right", padx=5)
                else:
                    entry = tk.StringVar(value=item["current"])
                    tk.Entry(
                        row, textvariable=entry, width=9, bg=PANEL_ALT, fg=TEXT,
                        insertbackground=TEXT, relief="flat",
                    ).pack(side="right", padx=5)
                    previous = item["current"]
                    self.action_button(
                        row, "APPLY",
                        lambda o=output_name, p=item["name"], v=entry, old=previous:
                            self.apply_randr_property_confirmed(o, p, v.get(), old),
                    ).pack(side="right", padx=5)
            if not controls:
                self.label(
                    extended, "No additional allowlisted, writable connector controls were advertised. Other connector properties remain visible in Display > Information.",
                    color=MUTED, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 14))
        else:
            self.label(extended, "Additional controls require X11/XRandR property metadata and are not exposed in this session.", color=MUTED).pack(
                anchor="w", padx=16, pady=(0, 14)
            )

        self.label(
            card,
            "Adaptive Sync, maximum link depth and HDR metadata are hardware-, cable-, mode- and compositor-dependent. FLASH only exposes writable connector properties reported by XRandR and uses a timed rollback before accepting a signal change.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(6, 16))
        self.action_button(
            card, "OPEN DESKTOP DISPLAY SETTINGS",
            self.open_display_settings,
        ).pack(anchor="w", padx=16, pady=(0, 16))

    def open_display_settings(self) -> None:
        candidates = [
            ["xfce4-display-settings"], ["gnome-control-center", "display"],
            ["mate-display-properties"], ["kscreen-doctor", "--show"],
        ]
        for cmd in candidates:
            if shutil_which(cmd[0]):
                result = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL, shell=False)
                return
        messagebox.showinfo("Display settings", "No known desktop display-settings utility was found.")


    def _run_kernel_write(self, arguments: list[str], writable_path: Path) -> subprocess.CompletedProcess[str]:
        helper = Path(__file__).with_name("flash_intel_kernel_backend.py")
        if not helper.is_file():
            return subprocess.CompletedProcess(arguments, 2, "", "The FLASH kernel backend is missing. Re-run the installer.")
        command = [sys.executable, str(helper), *arguments]
        if os.geteuid() != 0 and os.access(writable_path, os.W_OK):
            return run(command, timeout=60)

        system_helper = SYSTEM_KERNEL_HELPER
        try:
            if system_helper.is_symlink() or not system_helper.is_file():
                raise OSError("the fixed system helper is missing or is a symbolic link")
            helper_stat = system_helper.stat()
            parent_stat = system_helper.parent.stat()
        except OSError as exc:
            return subprocess.CompletedProcess(
                arguments, 126, "", f"Safe privileged helper unavailable: {exc}. Re-run the installer."
            )
        unsafe_bits = stat.S_IWGRP | stat.S_IWOTH
        if (
            helper_stat.st_uid != 0
            or helper_stat.st_mode & unsafe_bits
            or not helper_stat.st_mode & stat.S_IXUSR
            or parent_stat.st_uid != 0
            or parent_stat.st_mode & unsafe_bits
        ):
            return subprocess.CompletedProcess(
                arguments, 126, "", "The system kernel helper is not root-owned and protected against modification."
            )

        # A root session may execute the same verified root-owned helper directly.
        if os.geteuid() == 0:
            return run([str(system_helper), *arguments], timeout=60)

        pkexec = shutil_which("pkexec")
        if not pkexec:
            return subprocess.CompletedProcess(
                arguments, 126, "", "This kernel control needs authorization, but pkexec is not installed."
            )
        # Never execute the user-writable Python backend as root.
        return run([pkexec, str(system_helper), *arguments], timeout=60)

    def set_panel_backlight(self, device: str, value: int) -> None:
        panel = next(
            (item for item in (kernel_backend.collect_backlights() if kernel_backend else [])
             if item["name"] == device),
            None,
        )
        if panel is None:
            messagebox.showerror("Panel brightness", "The selected backlight device is no longer available.")
            return
        result = self._run_kernel_write(
            ["write-backlight", "--device", device, "--value", str(value)],
            Path(str(panel["path"])) / "brightness",
        )
        if result.returncode == 0:
            saved = self.persist_backlight_profile(device, value)
            messagebox.showinfo(
                "Panel brightness",
                f"Applied {value} / {panel['maximum']} to {device}. "
                + ("The value is saved for automatic restoration at boot." if saved
                   else "The value was applied, but could not be saved for automatic restoration."),
            )
            if self.page == "Display":
                self.show_page("Display")
        else:
            messagebox.showerror("Panel brightness failed", (result.stderr or result.stdout).strip())


    def _engine_busy_sample(self, clients: list[dict[str, object]]) -> dict[str, dict[str, float]]:
        now = time.monotonic()
        elapsed_ms = (now - self._last_engine_sample) * 1000.0 if self._last_engine_sample is not None else 0.0
        current: dict[str, dict[str, float]] = {}
        busy: dict[str, dict[str, float]] = {}
        for item in clients:
            key = f"{item.get('pid')}:{item.get('fd')}:{item.get('client_id')}"
            engines = item.get("engines_ms", {})
            if not isinstance(engines, dict):
                continue
            current[key] = {str(name): float(value) for name, value in engines.items()}
            previous = self._engine_samples.get(key, {})
            if elapsed_ms > 1.0:
                busy[key] = {
                    str(name): min(100.0, max(0.0, (float(value) - float(previous.get(name, value))) * 100.0 / elapsed_ms))
                    for name, value in engines.items()
                }
        self._engine_samples = current
        self._last_engine_sample = now
        return busy

    def _toggle_performance_refresh(self) -> None:
        if not self.performance_auto.get():
            if self._performance_refresh_id is not None:
                try:
                    self.after_cancel(self._performance_refresh_id)
                except tk.TclError:
                    pass
                self._performance_refresh_id = None
            return
        self._schedule_performance_refresh()

    def _schedule_performance_refresh(self) -> None:
        if self.page != "Performance" or not self.performance_auto.get():
            return
        if self._performance_refresh_id is None:
            self._performance_refresh_id = self.after(3500, self._refresh_performance_page)

    def _refresh_performance_page(self) -> None:
        self._performance_refresh_id = None
        if self.page == "Performance" and self.performance_auto.get():
            self.show_page("Performance")


    def available_power_profiles(self) -> list[str]:
        if not shutil_which("powerprofilesctl"):
            return []
        result = run(["powerprofilesctl", "list"], timeout=8)
        if result.returncode != 0:
            return []
        if autotune_backend is not None:
            return autotune_backend.parse_power_profile_list(result.stdout)
        found: list[str] = []
        for line in result.stdout.splitlines():
            match = re.match(r"^\\s*[*]?\\s*(performance|balanced|power-saver)\\s*:\\s*$", line, re.IGNORECASE)
            if match and match.group(1).lower() not in found:
                found.append(match.group(1).lower())
        return found

    def power_profile_conflict(self) -> bool:
        """Detect competing power managers before changing system power policy."""
        managers = (
            ("tlp.service", "tlp"),
            ("auto-cpufreq.service", "auto-cpufreq"),
            ("tuned.service", "tuned"),
            ("laptop-mode.service", "laptop_mode"),
        )
        for service, process in managers:
            service_state = run(
                ["systemctl", "is-active", "--quiet", service], timeout=4
            )
            process_state = run(["pgrep", "-x", process], timeout=4)
            if service_state.returncode == 0 or process_state.returncode == 0:
                return True
        return False

    def set_power_profile(self, profile: str) -> None:
        allowed = {"performance", "balanced", "power-saver"}
        if profile not in allowed:
            messagebox.showwarning(APP_NAME, "Unsupported power profile.")
            return
        if self.power_profile_conflict():
            messagebox.showwarning(
                "Power profile not changed",
                "Another system power manager appears to be active. FLASH will not change power-profiles-daemon settings while that manager may control the same hardware.",
            )
            return
        available = self.available_power_profiles()
        if profile not in available:
            messagebox.showwarning(
                APP_NAME,
                f"The active power-profiles-daemon does not advertise '{profile}'. No power setting was changed.",
            )
            return
        result = run(["powerprofilesctl", "set", profile], timeout=12)
        if result.returncode != 0:
            messagebox.showerror("Power profile failed", (result.stderr or result.stdout).strip())
            return
        messagebox.showinfo("Power profile", f"Requested system power profile: {profile}.")
        self.show_page("Performance")

    def build_power_profile_controls(self, parent: tk.Widget) -> None:
        card = self.card(parent, "System power policy")
        card.pack(fill="x", pady=8)
        if not shutil_which("powerprofilesctl"):
            self.label(
                card,
                "power-profiles-daemon is not installed. FLASH leaves system power management unchanged.",
                color=MUTED, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 12))
            return
        if self.power_profile_conflict():
            self.label(
                card,
                "TLP appears active. Power-profile controls are disabled to avoid two managers competing for CPU/platform power policy.",
                color=WARN, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 12))
            return
        profiles = self.available_power_profiles()
        current_result = run(["powerprofilesctl", "get"], timeout=8)
        current = current_result.stdout.strip() if current_result.returncode == 0 else "unknown"
        self.label(
            card,
            f"Current system profile: {current}  •  Available: {', '.join(profiles) if profiles else 'not reported'}",
            color=TEXT,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        if not profiles:
            self.label(
                card,
                "The daemon did not report supported power profiles. FLASH will not guess platform-specific modes.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(0, 14))
        for profile in ("performance", "balanced", "power-saver"):
            if profile not in profiles:
                continue
            self.action_button(
                row, profile.upper(),
                lambda selected=profile: self.set_power_profile(selected),
                primary=(current == profile),
            ).pack(side="left", padx=3)

    def _collect_auto_tune_plan(self) -> dict[str, object]:
        if autotune_backend is None or kernel_backend is None:
            raise RuntimeError("The Auto-Tune or Intel kernel backend is missing. Re-run the FLASH installer.")
        snapshot = kernel_backend.collect_snapshot()
        power_source = autotune_backend.detect_power_source()
        available = self.available_power_profiles()
        current_result = run(["powerprofilesctl", "get"], timeout=8) if shutil_which("powerprofilesctl") else None
        current = (
            autotune_backend.parse_current_power_profile(current_result.stdout)
            if current_result is not None and current_result.returncode == 0 else None
        )
        return autotune_backend.build_plan(
            snapshot,
            profile=self.autotune_profile_var.get(),
            power_source=power_source,
            available_power_profiles=available,
            current_power_profile=current,
            power_manager_conflict=self.power_profile_conflict(),
            session_type=os.environ.get("XDG_SESSION_TYPE", "unknown"),
        )

    @staticmethod
    def _auto_tune_action_label(action: dict[str, object]) -> str:
        action_type = str(action.get("type", ""))
        if action_type == "power-profile":
            return f"System power profile: {action.get('previous')} → {action.get('target')}"
        previous = action.get("previous", {})
        target = action.get("target", {})
        identity = str(action.get("group_id") or action.get("card") or "Intel GT")
        driver = "Xe" if action_type == "xe-frequency" else "i915"
        if not isinstance(previous, dict) or not isinstance(target, dict):
            return f"{driver} {identity}: validated frequency change"
        return (
            f"Intel {driver} {identity}: "
            f"{previous.get('minimum_mhz')}–{previous.get('maximum_mhz')} → "
            f"{target.get('minimum_mhz')}–{target.get('maximum_mhz')} MHz"
        )

    def _apply_auto_tune_action(self, action: dict[str, object]) -> None:
        action_type = str(action.get("type", ""))
        if action_type == "power-profile":
            target = str(action.get("target", ""))
            result = run(["powerprofilesctl", "set", target], timeout=15)
            if result.returncode != 0:
                raise RuntimeError((result.stderr or result.stdout).strip() or "powerprofilesctl rejected the request.")
            verified = run(["powerprofilesctl", "get"], timeout=8)
            actual = (
                autotune_backend.parse_current_power_profile(verified.stdout)
                if verified.returncode == 0 else None
            )
            if actual != target:
                raise RuntimeError(
                    f"power-profiles-daemon did not retain the requested profile {target!r}; "
                    f"read-back returned {actual!r}."
                )
            return

        target = action.get("target")
        if not isinstance(target, dict):
            raise ValueError("The Auto-Tune action has no target frequency values.")
        minimum = str(target.get("minimum_mhz", ""))
        maximum = str(target.get("maximum_mhz", ""))
        card = str(action.get("card", ""))
        if action_type == "xe-frequency":
            tile = str(action.get("tile", ""))
            gt = str(action.get("gt", ""))
            path = Path(str(action.get("path", ""))) / "min_freq"
            args = [
                "write-frequency", "--card", card, "--tile", tile, "--gt", gt,
                "--min", minimum, "--max", maximum,
            ]
        elif action_type == "i915-frequency":
            path = Path(str(action.get("path", ""))) / "gt_min_freq_mhz"
            args = [
                "write-i915-frequency", "--card", card,
                "--min", minimum, "--max", maximum,
            ]
        else:
            raise ValueError(f"Unsupported Auto-Tune action: {action_type}")
        result = self._run_kernel_write(args, path)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout).strip() or "The Intel kernel helper rejected the frequency request.")

    def _rollback_auto_tune_action(self, action: dict[str, object]) -> None:
        if autotune_backend is None:
            raise RuntimeError("The Auto-Tune backend is unavailable for rollback.")
        inverse = autotune_backend.inverse_plan({"actions": [action]})["actions"][0]
        self._apply_auto_tune_action(inverse)

    def _persist_auto_tune_frequencies(self, actions: list[dict[str, object]]) -> list[str]:
        warnings: list[str] = []
        for action in actions:
            action_type = str(action.get("type", ""))
            if action_type not in {"xe-frequency", "i915-frequency"}:
                continue
            target = action.get("target", {})
            if not isinstance(target, dict):
                continue
            driver = "xe" if action_type == "xe-frequency" else "i915"
            saved = self.persist_intel_frequency_profile(
                {
                    "card": action.get("card"),
                    "pci_address": action.get("pci_address"),
                },
                driver,
                int(target["minimum_mhz"]),
                int(target["maximum_mhz"]),
                group_id=str(action.get("group_id")) if driver == "xe" else None,
            )
            if not saved:
                warnings.append(f"{driver} frequency profile for {action.get('pci_address')} was not saved for reboot.")
        return warnings

    def _restore_auto_tune_state(self, *, show_message: bool = True) -> bool:
        if autotune_backend is None:
            messagebox.showerror(APP_NAME, "The Auto-Tune backend is unavailable.")
            return False
        try:
            state = autotune_backend.read_undo_state(self.autotune_state_file)
            restore_plan = autotune_backend.inverse_plan(state)
            result = autotune_backend.execute_plan(
                restore_plan,
                apply_action=self._apply_auto_tune_action,
                rollback_action=self._rollback_auto_tune_action,
            )
            warnings = self._persist_auto_tune_frequencies(restore_plan["actions"])
            autotune_backend.remove_undo_state(self.autotune_state_file)
        except (OSError, RuntimeError, ValueError, TypeError, autotune_backend.AutoTuneExecutionError) as exc:
            detail = str(exc)
            if getattr(exc, "rollback_errors", ()):
                detail += "\nRollback errors: " + "; ".join(exc.rollback_errors)
            messagebox.showerror("Restore Auto-Tune baseline", detail)
            return False
        if show_message:
            message = f"Restored {result['count']} previous Auto-Tune setting(s)."
            if warnings:
                message += "\n" + "\n".join(warnings)
            messagebox.showinfo("Auto-Tune restored", message)
        return True

    def restore_auto_tune(self) -> None:
        if not self.autotune_state_file.exists():
            messagebox.showinfo("Auto-Tune", "There is no saved Auto-Tune baseline to restore.")
            return
        if self._restore_auto_tune_state(show_message=True):
            self.show_page("Auto-Tune")

    def run_auto_tune(self) -> None:
        if autotune_backend is None or kernel_backend is None:
            messagebox.showerror(APP_NAME, "The Auto-Tune backend is missing. Re-run the FLASH installer.")
            return

        if self.autotune_state_file.exists() or self.autotune_state_file.is_symlink():
            if not messagebox.askyesno(
                "Replace current Auto-Tune profile?",
                "A previous Auto-Tune baseline is saved. FLASH will restore that original baseline first, then analyze and apply the newly selected profile.",
            ):
                return
            if not self._restore_auto_tune_state(show_message=False):
                return

        try:
            plan = self._collect_auto_tune_plan()
        except (OSError, RuntimeError, ValueError, TypeError) as exc:
            messagebox.showerror("Auto-Tune analysis failed", str(exc))
            return
        actions = plan.get("actions", [])
        if not isinstance(actions, list) or not actions:
            details = [str(item.get("reason", "")) for item in plan.get("skipped", []) if isinstance(item, dict)]
            message = "No supported setting needs to change.\n" + "\n".join(details[:8])
            messagebox.showinfo("Auto-Tune analysis", message)
            self.show_page("Auto-Tune")
            return

        lines = [
            f"Requested profile: {plan.get('profile')}",
            f"Detected power source: {plan.get('power_source')}",
            f"Effective profile: {plan.get('effective_profile')}",
            "",
            "Changes to apply:",
        ]
        lines.extend("• " + self._auto_tune_action_label(item) for item in actions)
        lines.extend([
            "",
            "FLASH will use only documented Intel i915/Xe frequency ranges and advertised system power profiles.",
            "Firmware, workload and thermal protections remain authoritative. Existing color/ICC and display profiles are preserved.",
            "",
            "Apply these changes?",
        ])
        if not messagebox.askyesno("FLASH Intel Auto-Tune", "\n".join(lines)):
            return

        try:
            autotune_backend.write_undo_state(self.autotune_state_file, plan)
            result = autotune_backend.execute_plan(
                plan,
                apply_action=self._apply_auto_tune_action,
                rollback_action=self._rollback_auto_tune_action,
            )
        except (OSError, RuntimeError, ValueError, TypeError, autotune_backend.AutoTuneExecutionError) as exc:
            rollback_errors = getattr(exc, "rollback_errors", ())
            if not rollback_errors:
                try:
                    autotune_backend.remove_undo_state(self.autotune_state_file)
                except (OSError, ValueError):
                    pass
            detail = str(exc)
            if rollback_errors:
                detail += "\nA rollback did not complete. The protected undo file was retained for recovery."
            messagebox.showerror("Auto-Tune failed", detail)
            self.show_page("Auto-Tune")
            return

        warnings = self._persist_auto_tune_frequencies(actions)
        message = f"Applied {result['count']} supported Auto-Tune change(s)."
        message += "\nThe previous values are saved; use RESTORE LAST AUTO-TUNE to undo."
        if warnings:
            message += "\n\n" + "\n".join(warnings)
        messagebox.showinfo("FLASH Auto-Tune complete", message)
        self.show_page("Auto-Tune")

    def build_auto_tune(self) -> None:
        assert self.content is not None
        header = tk.Frame(self.content, bg=BG)
        header.pack(fill="x", pady=(0, 12))
        tk.Label(
            header, text="Intel graphics • automatic hardware tuning", bg=BG, fg=TEXT,
            font=("Arial", 15, "bold"),
        ).pack(side="left")
        tk.Label(
            self.content,
            text="Analyze the active Intel driver, AC/battery state and exposed frequency limits. Auto-Tune applies only verified settings and saves a reversible baseline.",
            bg=BG, fg=MUTED, wraplength=880, justify="left",
        ).pack(anchor="w", pady=(0, 12))

        selector = self.card(self.content, "Optimization profile")
        selector.pack(fill="x", pady=6)
        row = tk.Frame(selector, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 12))
        self.label(row, "Profile", color=TEXT).pack(side="left", padx=(0, 14))
        choices = (
            "Auto (AC / battery)", "Balanced", "Performance", "Battery saver", "Gaming",
        )
        display_to_profile = {
            "Auto (AC / battery)": "auto",
            "Balanced": "balanced",
            "Performance": "performance",
            "Battery saver": "battery",
            "Gaming": "gaming",
        }
        profile_display = next(
            (label for label, value in display_to_profile.items() if value == self.autotune_profile_var.get()),
            choices[0],
        )
        display_var = tk.StringVar(value=profile_display)
        combo = ttk.Combobox(row, textvariable=display_var, values=choices, state="readonly", width=28)
        combo.pack(side="left")
        combo.bind(
            "<<ComboboxSelected>>",
            lambda _event: (
                self.autotune_profile_var.set(display_to_profile.get(display_var.get(), "auto")),
                self.show_page("Auto-Tune"),
            ),
        )
        self.action_button(
            row, "ANALYZE",
            lambda: self.show_page("Auto-Tune"),
        ).pack(side="right", padx=(8, 0))
        self.action_button(
            row, "AUTO-TUNE EVERYTHING",
            self.run_auto_tune, primary=True,
        ).pack(side="right")

        restore = self.action_button(
            self.content, "RESTORE LAST AUTO-TUNE",
            self.restore_auto_tune,
        )
        restore.pack(anchor="w", pady=(8, 12))
        restore.configure(state="normal" if self.autotune_state_file.exists() else "disabled")

        try:
            plan = self._collect_auto_tune_plan()
            self._auto_tune_current_plan = plan
        except (OSError, RuntimeError, ValueError, TypeError) as exc:
            card = self.card(self.content, "Hardware analysis unavailable")
            card.pack(fill="x", pady=8)
            self.label(card, str(exc), color=WARN, wraplength=850).pack(anchor="w", padx=16, pady=12)
            return

        overview = self.card(self.content, "Detected tuning environment")
        overview.pack(fill="x", pady=8)
        self.label(
            overview,
            f"Power source: {plan.get('power_source')}  •  requested: {plan.get('profile')}  •  selected: {plan.get('effective_profile')}  •  session: {plan.get('session_type')}",
            color=TEXT, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        actions = plan.get("actions", [])
        changes = self.card(self.content, f"Supported changes • {len(actions) if isinstance(actions, list) else 0}")
        changes.pack(fill="x", pady=8)
        if actions:
            for action in actions:
                self.label(
                    changes, self._auto_tune_action_label(action),
                    color=GOOD, wraplength=850,
                ).pack(anchor="w", padx=16, pady=3)
        else:
            self.label(
                changes, "No supported change is currently required for this profile.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 12))

        skipped = plan.get("skipped", [])
        if skipped:
            card = self.card(self.content, "Unavailable or unchanged controls")
            card.pack(fill="x", pady=8)
            for item in skipped:
                self.label(
                    card, f"{item.get('category')}: {item.get('reason')}",
                    color=WARN, wraplength=850,
                ).pack(anchor="w", padx=16, pady=3)

        preserved = self.card(self.content, "Settings deliberately preserved")
        preserved.pack(fill="x", pady=8)
        for item in plan.get("preserved", []):
            self.label(
                preserved, f"{item.get('category')}: {item.get('reason')}",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=3)

        safety = self.card(self.content, "Hardware safety and recovery")
        safety.pack(fill="x", pady=8)
        self.label(
            safety,
            "No voltage offsets, undocumented registers, firmware writes, fan-curve overrides, VRAM resizing, driver reloads or thermal-limit changes are performed. Intel frequency requests remain inside the live kernel-reported RPn/RPe/RP0 range. The previous request and system power profile are saved before changes; a failed action triggers reverse-order rollback.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def build_performance(self) -> None:
        assert self.content is not None
        header = tk.Frame(self.content, bg=BG)
        header.pack(fill="x", pady=(0, 12))
        tk.Label(
            header, text="GPU telemetry and kernel controls", bg=BG, fg=TEXT,
            font=("Arial", 15, "bold"),
        ).pack(side="left")
        ttk.Checkbutton(
            header, text="AUTO REFRESH (3.5s)", variable=self.performance_auto,
            command=self._toggle_performance_refresh,
        ).pack(side="right", padx=(8, 10))
        self.action_button(header, "REFRESH", lambda: self.show_page("Performance")).pack(side="right")
        self.build_memory_controls(self.content)

        if kernel_backend is None:
            self.label(
                self.content,
                "The kernel backend is not installed. Run the FLASH installer again to restore it.",
                color=WARN, bg=BG,
            ).pack(anchor="w", pady=20)
            return
        try:
            snapshot = kernel_backend.collect_snapshot()
        except Exception as exc:
            self.label(
                self.content, f"Kernel telemetry could not be collected: {exc}",
                color=WARN, bg=BG, wraplength=850,
            ).pack(anchor="w", pady=20)
            return

        devices = snapshot.get("devices", [])
        if not devices:
            missing = self.card(self.content, "Intel GPU not detected")
            missing.pack(fill="x", pady=10)
            self.label(
                missing,
                "No Intel GPU was found through /sys/class/drm and its PCI vendor ID. "
                "This page will remain read-only until an Intel DRM device is available.",
                color=WARN, wraplength=860,
            ).pack(fill="x", padx=16, pady=(0, 14))
        for device in devices:
            card = self.card(self.content, f"{device['card']} • {device['driver']} • {device['pci_address']}")
            card.pack(fill="x", pady=8)
            self.label(
                card,
                f"PCI ID: {device['vendor_id']}:{device['device_id']}  •  "
                f"Kernel module version: {device['module_version']}",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=4)
            power = device.get("runtime_power", {})
            self.label(
                card,
                f"Runtime power: {power.get('status', 'unknown')}  •  "
                f"Power policy: {power.get('control', 'unknown')}  •  "
                f"Active time: {power.get('active_time_ms') if power.get('active_time_ms') is not None else 'n/a'} ms",
                color=TEXT,
            ).pack(anchor="w", padx=16, pady=(2, 12))
            for name, value in (device.get("module_parameters") or {}).items():
                self.label(card, f"Read-only module parameter • {name} = {value}", color=MUTED).pack(
                    anchor="w", padx=16, pady=2
                )

            groups = device.get("frequency_groups") or []
            if groups:
                for group in groups:
                    self._build_frequency_control(self.content, device, group)
            elif device.get("legacy_frequency"):
                legacy = device["legacy_frequency"]
                legacy_card = self.card(self.content, "i915 frequency telemetry • read only")
                legacy_card.pack(fill="x", pady=8)
                fields = (
                    ("Current", "actual_mhz"), ("Minimum request", "minimum_mhz"),
                    ("Maximum request", "maximum_mhz"), ("RPn floor", "minimum_cap_mhz"),
                    ("RPe efficient", "efficient_mhz"), ("RP0 ceiling", "maximum_cap_mhz"),
                    ("Boost", "boost_mhz"),
                )
                shown = [
                    f"{label}: {legacy[key]} MHz"
                    for label, key in fields if legacy.get(key) is not None
                ]
                if legacy.get("rc6_residency_ms") is not None:
                    shown.append(f"RC6 residency: {legacy['rc6_residency_ms']} ms")
                self.label(
                    legacy_card, "  •  ".join(shown) if shown else "No i915 frequency attributes were exported.",
                    color=TEXT, wraplength=850,
                ).pack(fill="x", padx=16, pady=(0, 12))
                self.label(
                    legacy_card,
                    "This Performance-page telemetry is read-only. The separate GPU Control page exposes "
                    "bounded i915 min/max and optional boost requests only when this running kernel marks the "
                    "documented gt_*_freq_mhz controls writable and reports valid RPn/RP0 bounds. FLASH never "
                    "writes undocumented legacy files, module parameters, MMIO or debugfs.",
                    color=WARN, wraplength=850,
                ).pack(fill="x", padx=16, pady=(0, 14))

        temperature_card = self.card(self.content, "GPU thermal sensors")
        temperature_card.pack(fill="x", pady=8)
        temperatures = snapshot.get("temperatures", [])
        if temperatures:
            for item in temperatures:
                self.label(
                    temperature_card,
                    f"{item['label']}: {item['celsius']:.1f} °C  •  {item['name']}",
                    color=TEXT,
                ).pack(anchor="w", padx=16, pady=3)
        else:
            self.label(
                temperature_card,
                "No Intel GPU temperature sensor was exported through hwmon on this driver/platform.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 14))

        fan_card = self.card(self.content, "Fan control & cooling")
        fan_card.pack(fill="x", pady=8)
        if fan_control_backend is None:
            self.label(
                fan_card,
                "System fan inventory backend is missing. Re-run the FLASH installer.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
        else:
            try:
                fan_snapshot = fan_control_backend.collect_snapshot()
                fan_records = fan_snapshot.get("fans", [])
            except (OSError, RuntimeError, ValueError) as exc:
                fan_records = []
                fan_snapshot = {"tools": {}}
                self.label(
                    fan_card, f"Fan telemetry could not be read: {exc}",
                    color=WARN, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 8))
            if fan_records:
                for fan in fan_records:
                    details = [
                        f"{fan.get('label', 'Fan')}: {fan.get('rpm', 'not reported')} RPM",
                        f"chip {fan.get('chip', 'unknown')}",
                        str(fan.get("hwmon", "hwmon?")),
                    ]
                    if fan.get("minimum_rpm") is not None:
                        details.append(f"min {fan['minimum_rpm']} RPM")
                    if fan.get("maximum_rpm") is not None:
                        details.append(f"max {fan['maximum_rpm']} RPM")
                    if fan.get("target_rpm") is not None:
                        details.append(f"target {fan['target_rpm']} RPM")
                    if fan.get("alarm") or fan.get("fault"):
                        details.append("ALARM / FAULT")
                    if fan.get("pwm_exposed"):
                        pwm_value = fan.get("pwm")
                        pwm_mode = fan.get("pwm_enable")
                        details.append(
                            f"PWM channel {fan.get('fan_index')}: "
                            f"{pwm_value if pwm_value is not None else 'not readable'}/255"
                        )
                        if pwm_mode is not None:
                            mode_text = "manual" if pwm_mode == 1 else "full speed" if pwm_mode == 0 else "automatic"
                            details.append(f"PWM policy {mode_text}")
                    self.label(
                        fan_card, "  •  ".join(details),
                        color=BAD if fan.get("alarm") or fan.get("fault") else TEXT,
                        wraplength=850,
                    ).pack(anchor="w", padx=16, pady=4)
            else:
                self.label(
                    fan_card,
                    "No fan RPM sensors are exposed through /sys/class/hwmon. Many laptops route fan control through firmware/embedded-controller interfaces that do not provide a generic Linux fan sensor.",
                    color=MUTED, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 8))
            fan_tools = fan_snapshot.get("tools", {})
            self.label(
                fan_card,
                f"pwmconfig: {fan_tools.get('pwmconfig') or 'not installed'}  •  "
                f"fancontrol: {fan_tools.get('fancontrol') or 'not installed'}",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(4, 8))
            self.label(
                fan_card,
                "FLASH inventories fan RPM and driver-advertised PWM channels but does not override fan curves or embedded-controller firmware. For compatible desktop boards, the standard pwmconfig/fancontrol workflow can configure a temperature curve; pwmconfig actively tests fan outputs and must be run manually while supervising temperatures. An RPM channel and a same-numbered PWM channel are not guaranteed to control the same physical fan.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))

        clients = snapshot.get("clients", [])
        busy_samples = self._engine_busy_sample(clients)

        tools = snapshot.get("tools", {})
        tool_card = self.card(self.content, "Low-level monitoring tools")
        tool_card.pack(fill="x", pady=8)
        self.label(
            tool_card,
            f"intel_gpu_top: {tools.get('intel_gpu_top') or 'not installed'}  •  "
            f"DRM property inspector (modetest): {tools.get('modetest') or 'not installed'}  •  "
            f"perf_event_paranoid: {tools.get('perf_event_paranoid', 'unknown')}",
            color=MUTED, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 8))
        if tools.get("intel_gpu_top"):
            self.action_button(
                tool_card, "OPEN INTEL GPU MONITOR",
                self.open_intel_gpu_top, primary=True,
            ).pack(anchor="w", padx=16, pady=(0, 14))
        else:
            self.label(
                tool_card,
                "Optional package on Kali: sudo apt install intel-gpu-tools. "
                "The monitor may require perf-counter permissions.",
                color=MUTED, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 14))

        power_card = self.card(self.content, "GPU power telemetry")
        power_card.pack(fill="x", pady=8)
        power_readings = snapshot.get("power", [])
        if power_readings:
            for reading in power_readings:
                if "watts" in reading:
                    text = f"{reading['label']}: {reading['watts']:.2f} W"
                elif "joules" in reading:
                    text = f"{reading['label']}: {reading['joules']:.2f} J"
                else:
                    continue
                self.label(power_card, text, color=TEXT).pack(anchor="w", padx=16, pady=3)
        else:
            self.label(
                power_card,
                "No GPU power or energy channel was exported through hwmon on this driver/platform.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 14))

        client_card = self.card(self.content, "DRM clients • process engine time and memory")
        client_card.pack(fill="x", pady=8)
        self.label(
            client_card,
            "Counters below come from the kernel's /proc/PID/fdinfo DRM interface. Engine time is "
            "cumulative for each DRM client, not an instantaneous utilization percentage. Memory is "
            "reported only where the driver exports it.",
            color=MUTED, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 10))
        if clients:
            columns = ("process", "pid", "busy", "engines", "memory")
            table = ttk.Treeview(client_card, columns=columns, show="headings", height=min(10, len(clients)))
            for key, title, width in (
                ("process", "PROCESS", 160), ("pid", "PID", 70),
                ("busy", "LIVE ENGINE BUSY", 170),
                ("engines", "CUMULATIVE ENGINE TIME", 300), ("memory", "RESIDENT / ALLOCATED MEMORY", 230),
            ):
                table.heading(key, text=title)
                table.column(key, width=width, anchor="w")
            for item in clients:
                engines = ", ".join(
                    f"{name}: {value:.0f} ms" for name, value in sorted(item["engines_ms"].items())
                ) or "not exported"
                memory = ", ".join(
                    f"{name}: {value:.1f} MiB" for name, value in sorted(item["memory_mib"].items())
                ) or "not exported"
                sample_key = f"{item.get('pid')}:{item.get('fd')}:{item.get('client_id')}"
                usage = busy_samples.get(sample_key, {})
                busy_text = ", ".join(
                    f"{name}: {value:.0f}%" for name, value in sorted(usage.items())
                ) or "sampling…"
                table.insert(
                    "", "end",
                    values=(f"{item['process']}  (client {item.get('client_id') or '?'})",
                            item["pid"], busy_text, engines, memory),
                )
            table.pack(fill="x", padx=12, pady=(0, 14))
        else:
            self.label(
                client_card, "No readable Intel DRM client fdinfo records were found.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 14))

        note = self.card(self.content, "Kernel access policy")
        note.pack(fill="x", pady=8)
        self.label(
            note,
            "FLASH reads the kernel's documented DRM and sysfs telemetry directly. It does not patch "
            "i915/xe, write MMIO/MSRs, change module parameters, alter permissions on /dev/dri, or "
            "force a driver reload. Frequency-limit writes are offered only for the documented Xe "
            "freq0 interface; thermal and firmware policy can still override the request.",
            color=MUTED, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 14))
        self.build_power_profile_controls(self.content)
        self._schedule_performance_refresh()

    def _build_frequency_control(
        self, parent: tk.Widget, device: dict[str, object], group: dict[str, object]
    ) -> None:
        card = self.card(parent, f"GPU frequency • {group.get('id', 'GT')}")
        card.pack(fill="x", pady=8)
        def fmt(value: object) -> str:
            return f"{value} MHz" if value is not None else "not exported"
        self.label(
            card,
            f"Actual: {fmt(group.get('actual_mhz'))}  •  "
            f"Requested: {fmt(group.get('requested_mhz'))}  •  "
            f"Supported range: {fmt(group.get('minimum_cap_mhz'))} – {fmt(group.get('maximum_cap_mhz'))}",
            color=TEXT, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        self.label(
            card, f"Hardware throttle reasons: {group.get('throttle_reasons', 'not exposed')}",
            color=WARN if group.get("throttle_reasons") not in {"none", "not exposed"} else MUTED,
            wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        if not group.get("write_supported"):
            self.label(
                card,
                "This GT is telemetry-only. Writable frequency limits are enabled only when the "
                "kernel exposes Xe min_freq/max_freq and the documented RPN/RP0 bounds.",
                color=MUTED, wraplength=850,
            ).pack(fill="x", padx=16, pady=(0, 14))
            return

        minimum_cap = int(group["minimum_cap_mhz"])
        maximum_cap = int(group["maximum_cap_mhz"])
        min_var = tk.StringVar(value=str(group["minimum_mhz"]))
        max_var = tk.StringVar(value=str(group["maximum_mhz"]))
        line = tk.Frame(card, bg=PANEL)
        line.pack(fill="x", padx=16, pady=(0, 8))
        self.label(line, f"Minimum request ({minimum_cap}–{maximum_cap} MHz)", color=MUTED).grid(
            row=0, column=0, sticky="w", padx=(0, 20)
        )
        self.label(line, "Maximum request (MHz)", color=MUTED).grid(row=0, column=1, sticky="w")
        tk.Entry(
            line, textvariable=min_var, width=12, bg=PANEL_ALT, fg=TEXT,
            insertbackground=TEXT, relief="flat",
        ).grid(row=1, column=0, sticky="w", pady=(4, 10), padx=(0, 20))
        tk.Entry(
            line, textvariable=max_var, width=12, bg=PANEL_ALT, fg=TEXT,
            insertbackground=TEXT, relief="flat",
        ).grid(row=1, column=1, sticky="w", pady=(4, 10))
        controls = tk.Frame(card, bg=PANEL)
        controls.pack(anchor="w", padx=16, pady=(0, 14))
        self.action_button(
            controls, "APPLY FREQUENCY LIMITS",
            lambda d=device, g=group, mn=min_var, mx=max_var: self.apply_kernel_frequency_limits(
                d, g, mn.get(), mx.get()
            ),
            primary=True,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            controls, "AUTOMATIC",
            lambda d=device, g=group: self.apply_kernel_frequency_limits(
                d, g, str(minimum_cap), str(maximum_cap)
            ),
        ).pack(side="left", padx=(0, 8))
        performance_minimum = int(group.get("efficient_mhz") or minimum_cap)
        self.action_button(
            controls, "PERFORMANCE",
            lambda d=device, g=group, mn=performance_minimum, mx=maximum_cap:
                self.apply_kernel_frequency_limits(d, g, str(mn), str(mx)),
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            controls, "REVERT LAST",
            lambda d=device, g=group: self.revert_kernel_frequency_limits(d, g),
        ).pack(side="left")


    def load_hardware_restore_profile(self) -> dict[str, object]:
        """Load the user-owned boot-restore document, returning an empty schema on absence."""
        empty: dict[str, object] = {
            "version": 1, "intel_frequencies": [], "backlights": {},
        }
        try:
            if self.hardware_settings_file.is_symlink():
                raise OSError("The hardware restore profile must not be a symbolic link.")
            raw = json.loads(self.hardware_settings_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return empty
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            messagebox.showwarning("Automatic hardware restore", f"Saved hardware settings could not be read: {exc}")
            return empty
        if not isinstance(raw, dict) or raw.get("version") != 1:
            messagebox.showwarning("Automatic hardware restore", "The saved hardware profile has an unsupported format.")
            return empty
        frequencies = raw.get("intel_frequencies", [])
        backlights = raw.get("backlights", {})
        if not isinstance(frequencies, list) or not isinstance(backlights, dict):
            messagebox.showwarning("Automatic hardware restore", "The saved hardware profile has invalid sections.")
            return empty
        return {
            "version": 1,
            "intel_frequencies": frequencies,
            "backlights": backlights,
        }

    def save_hardware_restore_profile(self, profile: dict[str, object]) -> bool:
        """Atomically save only the FLASH-owned user settings used by the root boot service."""
        try:
            profile_dir = self.hardware_settings_file.parent
            profile_dir.mkdir(parents=True, exist_ok=True)
            if profile_dir.is_symlink() or self.hardware_settings_file.is_symlink():
                raise OSError("The hardware restore profile path contains a symbolic link.")
            payload = {
                "version": 1,
                "updated_at": int(time.time()),
                "intel_frequencies": profile.get("intel_frequencies", []),
                "backlights": profile.get("backlights", {}),
            }
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=".hardware-settings.", dir=str(profile_dir)
            )
            try:
                with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                    json.dump(payload, stream, indent=2, allow_nan=False)
                    stream.write("\\n")
                os.chmod(temporary_name, 0o600)
                os.replace(temporary_name, self.hardware_settings_file)
            except Exception:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
                raise
            return True
        except (OSError, TypeError, ValueError) as exc:
            messagebox.showerror("Automatic hardware restore", f"Could not save hardware settings: {exc}")
            return False

    def persist_intel_frequency_profile(
        self, device: dict[str, object], driver: str, minimum: int, maximum: int,
        *, group_id: str | None = None, boost: int | None = None,
    ) -> bool:
        pci_address = str(device.get("pci_address", "")).lower()
        if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]", pci_address):
            messagebox.showwarning(
                "Automatic hardware restore",
                "The PCI device identity is unavailable. The live setting was applied but could not be matched safely across reboot.",
            )
            return False
        profile = self.load_hardware_restore_profile()
        entries = [
            item for item in profile.get("intel_frequencies", [])
            if isinstance(item, dict) and str(item.get("pci_address", "")).lower() != pci_address
        ]
        if driver == "i915":
            previous = next(
                (
                    item for item in profile.get("intel_frequencies", [])
                    if isinstance(item, dict)
                    and str(item.get("pci_address", "")).lower() == pci_address
                    and item.get("driver") == "i915"
                ),
                {},
            )
            entry: dict[str, object] = {
                "pci_address": pci_address,
                "driver": "i915",
                "minimum_mhz": int(minimum),
                "maximum_mhz": int(maximum),
                "boost_mhz": (
                    int(boost) if boost is not None
                    else previous.get("boost_mhz")
                ),
            }
            entries.append(entry)
        elif driver == "xe" and group_id and re.fullmatch(r"tile[0-9]{1,2}/gt[0-9]{1,2}", group_id):
            previous = next(
                (
                    item for item in profile.get("intel_frequencies", [])
                    if isinstance(item, dict)
                    and str(item.get("pci_address", "")).lower() == pci_address
                    and item.get("driver") == "xe"
                ),
                {},
            )
            groups = dict(previous.get("groups", {})) if isinstance(previous.get("groups"), dict) else {}
            groups[group_id] = {
                "minimum_mhz": int(minimum),
                "maximum_mhz": int(maximum),
            }
            entries.append({
                "pci_address": pci_address,
                "driver": "xe",
                "groups": groups,
            })
        else:
            return False
        profile["intel_frequencies"] = entries
        return self.save_hardware_restore_profile(profile)

    def persist_backlight_profile(self, device: str, value: int) -> bool:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", device):
            return False
        profile = self.load_hardware_restore_profile()
        backlights = dict(profile.get("backlights", {})) if isinstance(profile.get("backlights"), dict) else {}
        backlights[device] = int(value)
        profile["backlights"] = backlights
        return self.save_hardware_restore_profile(profile)

    def apply_kernel_frequency_limits(
        self, device: dict[str, object], group: dict[str, object], minimum: str, maximum: str,
        *, record_undo: bool = True,
    ) -> bool:
        if not group.get("write_supported"):
            messagebox.showwarning(APP_NAME, "This driver does not expose a supported writable frequency interface.")
            return False
        try:
            min_value = int(minimum.strip())
            max_value = int(maximum.strip())
        except (ValueError, AttributeError):
            messagebox.showwarning(APP_NAME, "Frequency values must be whole numbers in MHz.")
            return False
        freq_dir = Path(str(group["path"]))
        args = [
            "write-frequency", "--card", str(device["card"]),
            "--tile", str(group["id"]).split("/")[0],
            "--gt", str(group["id"]).split("/")[1],
            "--min", str(min_value), "--max", str(max_value),
        ]
        result = self._run_kernel_write(args, freq_dir / "min_freq")
        if result.returncode == 0:
            undo_key = f"xe:{device.get('card')}:{group.get('id')}"
            if record_undo:
                self._gpu_frequency_previous[undo_key] = {
                    "minimum_mhz": group.get("minimum_mhz"),
                    "maximum_mhz": group.get("maximum_mhz"),
                }
            self.persist_intel_frequency_profile(
                device, "xe", min_value, max_value,
                group_id=str(group.get("id", "")),
            )
            messagebox.showinfo(
                "GPU frequency limits",
                "The Xe driver accepted the requested min/max limits. Firmware, power and thermal "
                "policy still determine the actual running frequency.",
            )
            self.show_page("GPU Control" if self.page == "GPU Control" else "Performance")
            return True
        messagebox.showerror("GPU frequency update failed", (result.stderr or result.stdout).strip())
        return False

    def revert_kernel_frequency_limits(
        self, device: dict[str, object], group: dict[str, object]
    ) -> None:
        """Restore the last in-session Xe frequency range written by FLASH."""
        key = f"xe:{device.get('card')}:{group.get('id')}"
        previous = self._gpu_frequency_previous.get(key)
        if not previous:
            messagebox.showinfo(APP_NAME, "There is no saved pre-change Xe frequency range in this session.")
            return
        if self.apply_kernel_frequency_limits(
            device, group,
            str(previous["minimum_mhz"]), str(previous["maximum_mhz"]),
            record_undo=False,
        ):
            self._gpu_frequency_previous.pop(key, None)

    def _build_i915_frequency_control(
        self, parent: tk.Widget, device: dict[str, object], frequency: dict[str, object]
    ) -> None:
        """Expose i915 min/max controls only when the running kernel marks them writable."""
        card = self.card(parent, "Intel i915 GT frequency • kernel sysfs")
        card.pack(fill="x", pady=8)
        def fmt(value: object) -> str:
            return f"{value} MHz" if value is not None else "not exported"
        self.label(
            card,
            f"Actual: {fmt(frequency.get('actual_mhz'))}  •  Requested: {fmt(frequency.get('requested_mhz'))}  •  "
            f"Boost: {fmt(frequency.get('boost_mhz'))}  •  "
            f"RPn/RP0: {fmt(frequency.get('minimum_cap_mhz'))} – {fmt(frequency.get('maximum_cap_mhz'))}",
            color=TEXT, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        if not frequency.get("write_supported"):
            self.label(
                card,
                "This i915 kernel does not expose a complete writable gt_min_freq_mhz / gt_max_freq_mhz pair. Telemetry remains available; FLASH does not change file permissions to force writes.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        minimum_cap = int(frequency["minimum_cap_mhz"])
        maximum_cap = int(frequency["maximum_cap_mhz"])
        automatic_minimum = int(frequency.get("default_minimum_mhz") or minimum_cap)
        automatic_maximum = int(frequency.get("default_maximum_mhz") or maximum_cap)
        if not minimum_cap <= automatic_minimum < automatic_maximum <= maximum_cap:
            automatic_minimum, automatic_maximum = minimum_cap, maximum_cap
        minimum = tk.StringVar(value=str(frequency["minimum_mhz"]))
        maximum = tk.StringVar(value=str(frequency["maximum_mhz"]))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(0, 8))
        self.label(row, f"Minimum request ({minimum_cap}–{maximum_cap} MHz)", color=MUTED).grid(
            row=0, column=0, sticky="w", padx=(0, 16)
        )
        self.label(row, "Maximum request (MHz)", color=MUTED).grid(row=0, column=1, sticky="w")
        tk.Entry(
            row, textvariable=minimum, width=12, bg=PANEL_ALT, fg=TEXT,
            insertbackground=TEXT, relief="flat",
        ).grid(row=1, column=0, sticky="w", pady=(4, 8), padx=(0, 16))
        tk.Entry(
            row, textvariable=maximum, width=12, bg=PANEL_ALT, fg=TEXT,
            insertbackground=TEXT, relief="flat",
        ).grid(row=1, column=1, sticky="w", pady=(4, 8))
        buttons = tk.Frame(card, bg=PANEL)
        buttons.pack(anchor="w", padx=16, pady=(0, 10))
        self.action_button(
            buttons, "APPLY FREQUENCY LIMITS",
            lambda d=device, f=frequency, mn=minimum, mx=maximum:
                self.apply_i915_frequency_limits_from_ui(d, f, mn.get(), mx.get()),
            primary=True,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            buttons, "AUTOMATIC",
            lambda d=device, f=frequency, mn=automatic_minimum, mx=automatic_maximum:
                self.apply_i915_frequency_limits_from_ui(d, f, str(mn), str(mx)),
        ).pack(side="left", padx=(0, 8))
        performance_minimum = max(minimum_cap, min(
            int(frequency.get("efficient_mhz") or minimum_cap), maximum_cap - 1
        ))
        self.action_button(
            buttons, "PERFORMANCE",
            lambda d=device, f=frequency, mn=performance_minimum, mx=maximum_cap:
                self.apply_i915_frequency_limits_from_ui(d, f, str(mn), str(mx), boost=mx),
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            buttons, "REVERT LAST",
            lambda d=device, f=frequency: self.revert_i915_frequency_limits(d, f),
        ).pack(side="left")
        self.label(
            card,
            "Performance requests an RPe-or-RPn floor up to the RP0 ceiling while preserving driver frequency scaling. Automatic restores the kernel-reported default min/max range when exposed; otherwise it uses the full RPn–RP0 dynamic range. Firmware, power limits and thermal protection remain authoritative.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))

    def apply_i915_frequency_limits_from_ui(
        self, device: dict[str, object], frequency: dict[str, object],
        minimum: str, maximum: str, *, boost: int | None = None,
        save_undo: bool = True,
    ) -> bool:
        if not frequency.get("write_supported"):
            messagebox.showwarning(APP_NAME, "The active i915 driver does not expose writable min/max frequency controls.")
            return False
        try:
            min_value = int(str(minimum).strip())
            max_value = int(str(maximum).strip())
        except (ValueError, TypeError, AttributeError):
            messagebox.showwarning(APP_NAME, "Frequency values must be whole numbers in MHz.")
            return False
        card_name = str(device.get("card", ""))
        if not re.fullmatch(r"card[0-9]+", card_name):
            messagebox.showerror(APP_NAME, "The selected Intel DRM card identifier is invalid.")
            return False
        args = [
            "write-i915-frequency", "--card", card_name,
            "--min", str(min_value), "--max", str(max_value),
        ]
        if boost is not None and frequency.get("boost_write_supported"):
            args.extend(["--boost", str(int(boost))])
        card_path = Path(str(frequency.get("path", "")))
        result = self._run_kernel_write(args, card_path / "gt_min_freq_mhz")
        if result.returncode == 0:
            undo_key = f"i915:{card_name}"
            if save_undo:
                self._gpu_frequency_previous[undo_key] = {
                    "minimum_mhz": frequency.get("minimum_mhz"),
                    "maximum_mhz": frequency.get("maximum_mhz"),
                    "boost_mhz": frequency.get("boost_mhz"),
                }
            self.persist_intel_frequency_profile(
                device, "i915", min_value, max_value,
                boost=(
                    int(boost) if boost is not None and frequency.get("boost_write_supported")
                    else None
                ),
            )
            messagebox.showinfo(
                "Intel iGPU frequency limits",
                "The i915 kernel driver accepted the bounded frequency request. Actual clocks remain controlled by firmware, workload, power and thermal policy.",
            )
            self.show_page("GPU Control")
            return True
        messagebox.showerror("i915 frequency update failed", (result.stderr or result.stdout).strip())
        return False

    def revert_i915_frequency_limits(
        self, device: dict[str, object], frequency: dict[str, object]
    ) -> None:
        key = f"i915:{device.get('card')}"
        previous = self._gpu_frequency_previous.get(key)
        if not previous:
            messagebox.showinfo(APP_NAME, "There is no saved pre-change i915 frequency range in this session.")
            return
        if self.apply_i915_frequency_limits_from_ui(
            device, frequency,
            str(previous["minimum_mhz"]), str(previous["maximum_mhz"]),
            boost=previous.get("boost_mhz"),
            save_undo=False,
        ):
            self._gpu_frequency_previous.pop(key, None)

    def open_intel_gpu_top(self) -> None:
        if not shutil_which("intel_gpu_top"):
            messagebox.showwarning(APP_NAME, "intel_gpu_top is not installed. Use: sudo apt install intel-gpu-tools")
            return
        terminals = (
            ["x-terminal-emulator", "-e", "intel_gpu_top"],
            ["xfce4-terminal", "--execute", "intel_gpu_top"],
            ["gnome-terminal", "--", "intel_gpu_top"],
            ["konsole", "-e", "intel_gpu_top"],
        )
        for command in terminals:
            if shutil_which(command[0]):
                try:
                    subprocess.Popen(
                        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False
                    )
                    return
                except OSError:
                    continue
        messagebox.showwarning(
            APP_NAME,
            "No supported terminal emulator was found. Run 'intel_gpu_top' from a terminal.",
        )

    def load_gaming_profiles(self) -> list[dict[str, object]]:
        if gaming_backend is None or not self.gaming_profiles_file.exists():
            return []
        try:
            return gaming_backend.parse_profile_document(
                self.gaming_profiles_file.read_text(encoding="utf-8")
            )
        except (OSError, ValueError) as exc:
            messagebox.showwarning(
                "Gaming profiles",
                f"The saved gaming profile document could not be loaded: {exc}",
            )
            return []

    def save_gaming_profile_document(self) -> bool:
        if gaming_backend is None:
            return False
        try:
            content = gaming_backend.serialize_profile_document(self.gaming_profiles)
            self.config_dir.mkdir(parents=True, exist_ok=True)
            temporary = self.gaming_profiles_file.with_name(
                self.gaming_profiles_file.name + ".tmp"
            )
            temporary.write_text(content, encoding="utf-8")
            os.chmod(temporary, 0o600)
            temporary.replace(self.gaming_profiles_file)
            return True
        except (OSError, ValueError) as exc:
            messagebox.showerror("Gaming profiles", str(exc))
            return False

    def _gaming_gpu_choices(self) -> dict[str, str]:
        choices = {"System default GPU": "default"}
        if memory_backend is None:
            return choices
        try:
            devices = memory_backend.collect_gpu_memory().get("devices", [])
        except Exception:
            devices = []
        mesa_drivers = {"i915", "xe", "amdgpu", "radeon", "nouveau"}
        mesa_devices = [
            item for item in devices
            if str(item.get("driver", "")).casefold() in mesa_drivers
        ]
        if len(mesa_devices) > 1:
            choices["Secondary Mesa GPU (DRI_PRIME=1)"] = "secondary"
        return choices

    def apply_nvidia_powermizer_from_ui(self, gpu_index: int, selected_mode: str) -> None:
        if gpu_control_backend is None:
            messagebox.showerror("NVIDIA PowerMizer", "The FLASH GPU control backend is unavailable.")
            return
        try:
            mode = int(selected_mode)
            result = gpu_control_backend.apply_nvidia_powermizer(gpu_index, mode)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("NVIDIA PowerMizer", str(exc))
            return
        messagebox.showinfo(
            "NVIDIA PowerMizer",
            f"GPU {gpu_index}: {gpu_control_backend.NVIDIA_POWER_MIZER_MODES.get(result['previous'], result['previous'])} → {gpu_control_backend.NVIDIA_POWER_MIZER_MODES.get(result['current'], result['current'])}. This is a driver/X-session policy request; firmware and workload policy still decide actual clocks.",
        )
        self.show_page("GPU Control")

    def apply_nvidia_power_limit_from_ui(self, gpu_index: int, value: str) -> None:
        if gpu_control_backend is None:
            messagebox.showerror("NVIDIA power limit", "The FLASH GPU control backend is unavailable.")
            return
        try:
            watts = float(value.strip())
        except (ValueError, AttributeError) as exc:
            messagebox.showerror("NVIDIA power limit", f"Enter a valid power limit in watts: {exc}")
            return
        result = self._run_kernel_write(
            ["write-nvidia-power-limit", "--gpu-index", str(gpu_index), "--watts", f"{watts:g}"],
            Path("/dev/nvidiactl"),
        )
        if result.returncode != 0:
            messagebox.showerror("NVIDIA power limit", (result.stderr or result.stdout).strip())
            return
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            messagebox.showerror("NVIDIA power limit", "The privileged helper returned an invalid result.")
            return
        messagebox.showinfo(
            "NVIDIA power limit",
            f"GPU {gpu_index}: {data.get('previous_w', 'previous')} W → {data.get('current_w', watts)} W. The driver accepted and reported the new limit.",
        )
        self.show_page("GPU Control")

    def apply_amd_performance_level_from_ui(self, pci_address: str, level: str) -> None:
        if gpu_control_backend is None:
            messagebox.showerror("AMD GPU policy", "The FLASH GPU control backend is unavailable.")
            return
        try:
            requested = gpu_control_backend.validate_amd_performance_level(level)
        except ValueError as exc:
            messagebox.showerror("AMD GPU policy", str(exc))
            return
        attribute = Path("/sys/bus/pci/devices") / pci_address / "power_dpm_force_performance_level"
        result = self._run_kernel_write(
            ["write-amd-performance-level", "--pci-address", pci_address, "--level", requested],
            attribute,
        )
        if result.returncode != 0:
            messagebox.showerror("AMD GPU policy", (result.stderr or result.stdout).strip())
            return
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            data = {}
        messagebox.showinfo(
            "AMD GPU policy",
            f"{pci_address}: {data.get('previous', 'previous')} → {data.get('current', requested)}. The amdgpu driver accepted the DPM policy request.",
        )
        self.show_page("GPU Control")

    def apply_amd_power_cap_from_ui(self, pci_address: str, hwmon_path: str, value: str) -> None:
        if gpu_control_backend is None:
            messagebox.showerror("AMD GPU power cap", "The FLASH GPU control backend is unavailable.")
            return
        try:
            watts = float(value.strip())
        except (ValueError, TypeError) as exc:
            messagebox.showerror("AMD GPU power cap", f"Enter a valid power limit in watts: {exc}")
            return
        current_path = Path(hwmon_path) / "power1_cap"
        result = self._run_kernel_write(
            ["write-amd-power-cap", "--pci-address", pci_address, "--watts", f"{watts:g}"],
            current_path,
        )
        if result.returncode != 0:
            messagebox.showerror("AMD GPU power cap", (result.stderr or result.stdout).strip())
            return
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            data = {}
        messagebox.showinfo(
            "AMD GPU power cap",
            f"{pci_address}: {data.get('previous_w', 'previous')} W → {data.get('current_w', watts)} W. The kernel accepted the bounded hwmon power-cap request.",
        )
        self.show_page("GPU Control")

    def build_gpu_control(self) -> None:
        assert self.content is not None
        header = tk.Frame(self.content, bg=BG)
        header.pack(fill="x", pady=(0, 12))
        tk.Label(
            header, text="GPU control panel • Intel / AMD iGPU", bg=BG, fg=TEXT,
            font=("Arial", 15, "bold"),
        ).pack(side="left")
        self.action_button(
            header, "DETECT / REFRESH",
            lambda: self.show_page("GPU Control"),
        ).pack(side="right")

        if gpu_control_backend is None:
            unavailable = self.card(self.content, "GPU inventory backend unavailable")
            unavailable.pack(fill="x", pady=8)
            self.label(
                unavailable,
                "Run the FLASH installer again to install flash_gpu_control_backend.py.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return

        try:
            snapshot = gpu_control_backend.collect_snapshot()
        except (OSError, RuntimeError, ValueError) as exc:
            snapshot = {"devices": [], "vendors": [], "detected": False}
            self.label(
                self.content, f"GPU discovery returned an error: {exc}",
                color=WARN, bg=BG, wraplength=850,
            ).pack(anchor="w", pady=8)
        devices = snapshot.get("devices", [])
        summary = self.card(self.content, "Detected graphics adapters")
        summary.pack(fill="x", pady=8)
        if not devices:
            self.label(
                summary,
                "No supported PCI display controller was detected. FLASH will not enable controls by guessing a GPU model or driver.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
        else:
            vendors = ", ".join(snapshot.get("vendors", [])) or "Unknown"
            self.label(
                summary,
                f"Detected vendors: {vendors}  •  adapters: {len(devices)}",
                color=TEXT, bold=True,
            ).pack(anchor="w", padx=16, pady=(0, 10))
            for device in devices:
                telemetry = device.get("telemetry", {})
                vendor = str(device.get("vendor", "Unknown"))
                name = str(telemetry.get("name") or device.get("name") or vendor)
                card = self.card(self.content, f"{vendor} • {name}")
                card.pack(fill="x", pady=8)
                self.label(
                    card,
                    f"Driver: {device.get('driver', 'unknown')}  •  PCI: {device.get('pci_address', 'unknown')}  •  DRM: {device.get('drm_card') or 'not mapped'}",
                    color=MUTED, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 8))
                metrics: list[str] = []
                for key, label, suffix, digits in (
                    ("temperature_c", "Temperature", "°C", 1),
                    ("gpu_utilization_percent", "GPU load", "%", 0),
                    ("memory_utilization_percent", "Memory load", "%", 0),
                    ("memory_used_mib", "VRAM used", " MiB", 0),
                    ("memory_total_mib", "VRAM total", " MiB", 0),
                    ("graphics_clock_mhz", "Core clock", " MHz", 0),
                    ("memory_clock_mhz", "Memory clock", " MHz", 0),
                    ("power_draw_w", "Power draw", " W", 1),
                    ("power_limit_w", "Power limit", " W", 1),
                    ("fan_percent", "Fan", "%", 0),
                ):
                    value = telemetry.get(key)
                    if isinstance(value, (int, float)) and math.isfinite(float(value)):
                        metrics.append(f"{label}: {float(value):.{digits}f}{suffix}")
                for key, label, suffix in (
                    ("temperatures_c", "Temperature", "°C"),
                    ("fans_rpm", "Fan speed", " RPM"),
                    ("power_w", "Power", " W"),
                    ("frequencies_mhz", "Frequency", " MHz"),
                ):
                    values = telemetry.get(key)
                    if isinstance(values, list) and values:
                        formatted = ", ".join(f"{float(value):.1f}{suffix}" for value in values[:4])
                        metrics.append(f"{label}: {formatted}")
                self.label(
                    card, "  •  ".join(metrics) if metrics else "Live telemetry is not exported by this driver.",
                    color=TEXT if metrics else MUTED, wraplength=850,
                ).pack(anchor="w", padx=16, pady=(0, 10))

                pci_hardware = device.get("pci_hardware", {})
                pci_link = pci_hardware.get("link", {})
                pci_details: list[str] = []
                current_link: list[str] = []
                maximum_link: list[str] = []
                if isinstance(pci_link.get("current_width"), int):
                    current_link.append(f"x{pci_link['current_width']}")
                if pci_link.get("current_speed"):
                    current_link.append(str(pci_link["current_speed"]))
                if isinstance(pci_link.get("maximum_width"), int):
                    maximum_link.append(f"x{pci_link['maximum_width']}")
                if pci_link.get("maximum_speed"):
                    maximum_link.append(str(pci_link["maximum_speed"]))
                if current_link or maximum_link:
                    line = "PCIe link: " + (" @ ".join(current_link) if current_link else "current unknown")
                    if maximum_link:
                        line += " (maximum " + " @ ".join(maximum_link) + ")"
                    pci_details.append(line)
                if pci_hardware.get("revision") or pci_hardware.get("subsystem_vendor") or pci_hardware.get("subsystem_device"):
                    identifiers = [
                        str(pci_hardware.get("subsystem_vendor") or "????"),
                        str(pci_hardware.get("subsystem_device") or "????"),
                    ]
                    pci_details.append(
                        f"Revision {pci_hardware.get('revision') or 'unknown'} • subsystem "
                        + ":".join(identifiers)
                    )
                numa_node = pci_hardware.get("numa_node")
                if isinstance(numa_node, int) and numa_node >= 0:
                    pci_details.append(f"NUMA node {numa_node}")
                if pci_hardware.get("local_cpulist"):
                    pci_details.append(f"local CPUs {pci_hardware['local_cpulist']}")
                if pci_hardware.get("iommu_group") is not None:
                    pci_details.append(f"IOMMU group {pci_hardware['iommu_group']}")
                runtime_power = pci_hardware.get("runtime_power", {})
                power_status = runtime_power.get("status")
                power_policy = runtime_power.get("control")
                if power_status or power_policy:
                    state = str(power_status or "unknown")
                    if power_policy:
                        state += f" • policy {power_policy}"
                    active_ms = runtime_power.get("active_time_ms")
                    suspended_ms = runtime_power.get("suspended_time_ms")
                    if isinstance(active_ms, (int, float)):
                        state += f" • active {active_ms:g} ms"
                    if isinstance(suspended_ms, (int, float)):
                        state += f" • suspended {suspended_ms:g} ms"
                    pci_details.append(f"Runtime PM {state}")
                if pci_details:
                    self.label(
                        card, "  •  ".join(pci_details),
                        color=MUTED, wraplength=850,
                    ).pack(anchor="w", padx=16, pady=(0, 8))
                    if current_link:
                        self.label(
                            card,
                            "PCIe link speed may downshift while the GPU is idle; a lower current speed alone does not prove a fault.",
                            color=MUTED, wraplength=850,
                        ).pack(anchor="w", padx=16, pady=(0, 8))

                controls = device.get("controls", {})
                if vendor == "NVIDIA":
                    index_value = telemetry.get("index")
                    if isinstance(index_value, (int, float)):
                        gpu_index = int(index_value)
                        if controls.get("nvidia_settings"):
                            info = gpu_control_backend.collect_nvidia_powermizer(gpu_index)
                            if info and info.get("supported"):
                                row = tk.Frame(card, bg=PANEL)
                                row.pack(fill="x", padx=16, pady=5)
                                self.label(row, "NVIDIA PowerMizer", color=TEXT).pack(side="left")
                                labels = [
                                    f"{value} • {info['labels'].get(str(value), value)}"
                                    for value in info["supported"]
                                ]
                                display_var = tk.StringVar(
                                    value=next(
                                        (label for label in labels if label.startswith(f"{info['current']} •")),
                                        labels[0],
                                    )
                                )
                                ttk.Combobox(
                                    row, textvariable=display_var, values=labels,
                                    state="readonly", width=38,
                                ).pack(side="right", padx=(6, 0))
                                self.action_button(
                                    row, "APPLY",
                                    lambda idx=gpu_index, value=display_var:
                                        self.apply_nvidia_powermizer_from_ui(
                                            idx, value.get().split(" • ", 1)[0]
                                        ),
                                ).pack(side="right")
                                self.label(
                                    card,
                                    "PowerMizer is controlled through nvidia-settings and applies within the current X driver/session. It does not expose a universal clock lock.",
                                    color=MUTED, wraplength=850,
                                ).pack(anchor="w", padx=16, pady=(0, 8))
                            else:
                                self.label(
                                    card,
                                    "PowerMizer: nvidia-settings did not report this attribute as usable in the current display session.",
                                    color=MUTED, wraplength=850,
                                ).pack(anchor="w", padx=16, pady=5)
                        if controls.get("nvidia_power_limit"):
                            info = gpu_control_backend.query_nvidia_power_limit(gpu_index)
                            if info:
                                row = tk.Frame(card, bg=PANEL)
                                row.pack(fill="x", padx=16, pady=(4, 10))
                                self.label(
                                    row,
                                    f"NVIDIA board power limit ({info['minimum_w']:g}–{info['maximum_w']:g} W)",
                                    color=TEXT,
                                ).pack(side="left")
                                power_var = tk.StringVar(value=f"{info['current_w']:g}")
                                tk.Entry(
                                    row, textvariable=power_var, width=9,
                                    bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
                                ).pack(side="right", padx=(6, 0))
                                self.action_button(
                                    row, "APPLY",
                                    lambda idx=gpu_index, value=power_var:
                                        self.apply_nvidia_power_limit_from_ui(idx, value.get()),
                                ).pack(side="right")
                        elif controls.get("nvidia_smi"):
                            self.label(
                                card,
                                "NVIDIA power limit: telemetry is available, but this driver did not expose a complete writable minimum/maximum range.",
                                color=MUTED, wraplength=850,
                            ).pack(anchor="w", padx=16, pady=5)
                    else:
                        self.label(
                            card, "NVIDIA controls are unavailable because nvidia-smi did not report a GPU index.",
                            color=MUTED,
                        ).pack(anchor="w", padx=16, pady=5)

                elif vendor == "AMD":
                    pci_address = str(device.get("pci_address", ""))
                    if controls.get("amd_power_profile"):
                        attribute = Path("/sys/bus/pci/devices") / pci_address / "power_dpm_force_performance_level"
                        current = attribute.read_text(encoding="utf-8").strip() if attribute.is_file() else "unknown"
                        row = tk.Frame(card, bg=PANEL)
                        row.pack(fill="x", padx=16, pady=5)
                        self.label(row, f"AMD DPM performance level: {current}", color=TEXT).pack(side="left")
                        policy_var = tk.StringVar(value=current if current in {"auto", "low", "high"} else "auto")
                        ttk.Combobox(
                            row, textvariable=policy_var, values=("auto", "low", "high"),
                            state="readonly", width=12,
                        ).pack(side="right", padx=(6, 0))
                        self.action_button(
                            row, "APPLY",
                            lambda bdf=pci_address, value=policy_var:
                                self.apply_amd_performance_level_from_ui(bdf, value.get()),
                        ).pack(side="right")
                    else:
                        self.label(
                            card,
                            "AMD DPM performance level: not exposed by the active amdgpu driver on this device.",
                            color=MUTED, wraplength=850,
                        ).pack(anchor="w", padx=16, pady=5)
                    if controls.get("amd_power_cap"):
                        hwmon = next(
                            (
                                item for item in device.get("hwmon", [])
                                if {"power1_cap", "power1_cap_min", "power1_cap_max"}.issubset(item.get("values", {}))
                            ),
                            None,
                        )
                        if hwmon:
                            values = hwmon["values"]
                            current_w = float(values["power1_cap"]) / 1_000_000.0
                            minimum_w = float(values["power1_cap_min"]) / 1_000_000.0
                            maximum_w = float(values["power1_cap_max"]) / 1_000_000.0
                            row = tk.Frame(card, bg=PANEL)
                            row.pack(fill="x", padx=16, pady=(5, 10))
                            self.label(
                                row,
                                f"AMD board power cap ({minimum_w:g}–{maximum_w:g} W)",
                                color=TEXT,
                            ).pack(side="left")
                            cap_var = tk.StringVar(value=f"{current_w:g}")
                            tk.Entry(
                                row, textvariable=cap_var, width=9,
                                bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
                            ).pack(side="right", padx=(6, 0))
                            self.action_button(
                                row, "APPLY",
                                lambda bdf=pci_address, path=str(hwmon["path"]), value=cap_var:
                                    self.apply_amd_power_cap_from_ui(bdf, path, value.get()),
                            ).pack(side="right")

                elif vendor == "Intel":
                    if kernel_backend is not None:
                        try:
                            kernel_snapshot = kernel_backend.collect_snapshot()
                            kernel_device = next(
                                (
                                    item for item in kernel_snapshot.get("devices", [])
                                    if str(item.get("pci_address", "")).casefold()
                                    == str(device.get("pci_address", "")).casefold()
                                ),
                                None,
                            )
                        except (OSError, RuntimeError, ValueError):
                            kernel_device = None
                        if kernel_device:
                            groups = kernel_device.get("frequency_groups") or []
                            driver_name = str(kernel_device.get("driver", "unknown"))
                            module_version = str(kernel_device.get("module_version") or "version not reported")
                            discovered_gt_count = len(groups) or (1 if kernel_device.get("legacy_frequency") else 0)
                            self.label(
                                card,
                                f"Intel kernel driver {driver_name} • active device binding • {module_version} • {discovered_gt_count} GT interface(s) discovered",
                                color=GOOD, wraplength=850,
                            ).pack(anchor="w", padx=16, pady=(4, 5))
                            if groups:
                                self.label(
                                    card,
                                    "Intel Xe GT frequency controls • documented min_freq/max_freq request interface",
                                    color=GOOD, wraplength=850,
                                ).pack(anchor="w", padx=16, pady=5)
                                for group in groups:
                                    self._build_frequency_control(card, kernel_device, group)
                            elif kernel_device.get("legacy_frequency"):
                                legacy = kernel_device.get("legacy_frequency") or {}
                                self._build_i915_frequency_control(card, kernel_device, legacy)
                            else:
                                self.label(
                                    card,
                                    "No documented Intel GT frequency-control interface was exported by the active kernel.",
                                    color=MUTED, wraplength=850,
                                ).pack(anchor="w", padx=16, pady=5)
                        else:
                            self.label(
                                card,
                                "Intel GT frequency telemetry is unavailable from the kernel backend.",
                                color=MUTED, wraplength=850,
                            ).pack(anchor="w", padx=16, pady=5)
                    else:
                        self.label(
                            card,
                            "Intel kernel backend is unavailable; Xe frequency controls cannot be checked.",
                            color=WARN, wraplength=850,
                        ).pack(anchor="w", padx=16, pady=5)
                else:
                    self.label(
                        card, "No writable settings are advertised by the detected driver.",
                        color=MUTED,
                    ).pack(anchor="w", padx=16, pady=5)

        self.build_intel_kernel_driver_controls(self.content)

        self.build_vendor_feature_matrix_card(self.content)


    def _find_drm_connector_for_output(self, output_name: str) -> tuple[str, str] | None:
        if display_backend is None:
            return None
        wanted = self._normalize_connector_name(output_name)
        for record in display_backend.collect_connector_inventory():
            if record.get("status") != "connected":
                continue
            card = str(record.get("card") or "")
            connector = str(record.get("connector") or "")
            if not re.fullmatch(r"card[0-9]{1,2}", card):
                continue
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", connector):
                continue
            if self._normalize_connector_name(connector) == wanted:
                return card, f"{card}-{connector}"
        return None

    def _run_kms_ctm_helper(self, arguments: list[str]) -> subprocess.CompletedProcess[str]:
        helper = SYSTEM_KMS_CTM_HELPER
        try:
            if helper.is_symlink() or not helper.is_file():
                raise OSError("the fixed root KMS CTM helper is missing or is a symbolic link")
            helper_stat = helper.stat()
            parent_stat = helper.parent.stat()
        except OSError as exc:
            return subprocess.CompletedProcess(
                arguments, 126, "", f"Safe root KMS CTM helper unavailable: {exc}. Re-run the FLASH installer."
            )
        unsafe_bits = stat.S_IWGRP | stat.S_IWOTH
        if (
            helper_stat.st_uid != 0
            or helper_stat.st_gid != 0
            or helper_stat.st_mode & unsafe_bits
            or not helper_stat.st_mode & stat.S_IXUSR
            or parent_stat.st_uid != 0
            or parent_stat.st_mode & unsafe_bits
        ):
            return subprocess.CompletedProcess(
                arguments, 126, "", "The fixed KMS CTM helper is not root-owned and protected against modification."
            )
        if os.geteuid() == 0:
            return run([str(helper), *arguments], timeout=35)
        pkexec = shutil_which("pkexec")
        if not pkexec:
            return subprocess.CompletedProcess(
                arguments, 126, "", "Administrator authorization is required for direct KMS CTM access, but pkexec is unavailable."
            )
        return run([pkexec, str(helper), *arguments], timeout=35)

    def _kms_ctm_state_path(self) -> Path:
        return self.config_dir / "kms-ctm-state.json"

    def _load_kms_ctm_state(self) -> dict[str, dict[str, object]]:
        path = self._kms_ctm_state_path()
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            return {}
        if (
            path.is_symlink() or not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != os.geteuid()
            or stat.S_IMODE(metadata.st_mode) & 0o077
        ):
            raise OSError("The saved kernel CTM baseline has unsafe ownership or permissions.")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("version") != 1:
            raise ValueError("The saved kernel CTM baseline has an unsupported format.")
        entries = payload.get("outputs", {})
        if not isinstance(entries, dict):
            raise ValueError("The saved kernel CTM baseline is malformed.")
        valid: dict[str, dict[str, object]] = {}
        for output, item in entries.items():
            if (
                isinstance(output, str) and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", output)
                and isinstance(item, dict)
                and isinstance(item.get("baseline"), list) and len(item["baseline"]) == 9
                and isinstance(item.get("last_applied"), list) and len(item["last_applied"]) == 9
            ):
                try:
                    baseline = [float(value) for value in item["baseline"]]
                    last = [float(value) for value in item["last_applied"]]
                except (TypeError, ValueError):
                    continue
                if all(math.isfinite(value) and abs(value) <= 4.0 for value in baseline + last):
                    valid[output] = {"baseline": baseline, "last_applied": last}
        return valid

    def _save_kms_ctm_state(self, entries: dict[str, dict[str, object]]) -> None:
        path = self._kms_ctm_state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.parent.is_symlink() or path.is_symlink():
            raise OSError("Refusing to write a kernel CTM baseline through a symbolic link.")
        descriptor, temporary = tempfile.mkstemp(prefix=".kms-ctm-state.", dir=str(path.parent))
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "outputs": entries}, stream, indent=2, allow_nan=False)
                stream.write("\n")
            os.replace(temporary, path)
            os.chmod(path, 0o600)
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def probe_kms_ctm(self, output_name: str) -> dict[str, object]:
        target = self._find_drm_connector_for_output(output_name)
        if not target:
            return {
                "available": False,
                "reason": "No connected DRM connector could be mapped safely to the selected display output.",
            }
        card, connector = target
        result = self._run_kms_ctm_helper(["probe", card, connector])
        try:
            payload = json.loads(result.stdout)
        except (json.JSONDecodeError, TypeError):
            return {
                "available": False,
                "reason": (result.stderr or result.stdout or "The root DRM CTM helper returned invalid data.").strip(),
            }
        if not isinstance(payload, dict):
            return {"available": False, "reason": "The root DRM CTM helper returned an unexpected response."}
        payload["card"] = card
        payload["connector"] = connector
        payload["output"] = output_name
        if result.returncode != 0:
            payload["available"] = False
            payload.setdefault("reason", (result.stderr or "Root DRM CTM probe failed.").strip())
        return payload

    def probe_kms_ctm_from_ui(self, output_name: str) -> None:
        probe = self.probe_kms_ctm(output_name)
        self._kms_ctm_probe_state = probe
        if probe.get("available"):
            messagebox.showinfo(
                "Root DRM CTM",
                f"Writable DRM CTM found on {output_name}. This path is active only while FLASH can obtain DRM master without displacing a compositor.",
            )
        else:
            messagebox.showwarning(
                "Root DRM CTM unavailable",
                str(probe.get("reason") or "The active display server owns DRM master."),
            )
        self.show_page("Display")

    def _set_kms_ctm(self, probe: dict[str, object], matrix: list[float]) -> subprocess.CompletedProcess[str]:
        if len(matrix) != 9 or not all(math.isfinite(float(value)) and abs(float(value)) <= 4.0 for value in matrix):
            return subprocess.CompletedProcess([], 2, "", "The DRM CTM must contain nine finite, bounded coefficients.")
        return self._run_kms_ctm_helper([
            "set", str(probe["card"]), str(probe["connector"]),
            *(f"{float(value):.12g}" for value in matrix),
        ])

    def apply_kms_ctm(self, *, show_message: bool = True) -> bool:
        output = self.selected_output()
        if not output or color_pipeline is None:
            if show_message:
                messagebox.showwarning(APP_NAME, "Select a display and make sure the FLASH color pipeline is installed.")
            return False
        output_name = str(output["name"])
        probe = self.probe_kms_ctm(output_name)
        if not probe.get("available"):
            if show_message:
                messagebox.showwarning(
                    "Root DRM CTM unavailable",
                    str(probe.get("reason") or "The compositor owns DRM master; FLASH will not override it."),
                )
            return False
        matrix = probe.get("matrix")
        if not isinstance(matrix, list) or len(matrix) != 9:
            if show_message:
                messagebox.showerror(APP_NAME, "The kernel helper did not return a valid nine-coefficient CTM.")
            return False
        try:
            states = self._load_kms_ctm_state()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            if show_message:
                messagebox.showerror("Kernel CTM state", str(exc))
            return False
        existing = states.get(output_name)
        if existing:
            last = existing["last_applied"]
            if not self._matrix_close(matrix, last):
                if show_message:
                    messagebox.showwarning(
                        "External kernel CTM change",
                        "Another application changed the kernel CTM. FLASH will not overwrite it; restore or remove the saved FLASH baseline first.",
                    )
                return False
            baseline = list(existing["baseline"])
        else:
            baseline = [float(value) for value in matrix]
        try:
            hue_matrix = color_pipeline.build_hue_saturation_matrix(
                float(self.color.get("HUE", 0.0)),
                float(self.color.get("SATURATION", 100.0)),
            )
            white = color_pipeline.build_white_balance_matrix(
                float(self.color.get("TEMPERATURE", 6500.0))
            )
            adjustment = color_pipeline.multiply_matrices(white, hue_matrix)
            composed = list(color_pipeline.compose_color_matrix(baseline, adjustment))
        except (TypeError, ValueError) as exc:
            if show_message:
                messagebox.showerror("Invalid kernel colour transform", str(exc))
            return False
        result = self._set_kms_ctm(probe, composed)
        if result.returncode != 0:
            if show_message:
                messagebox.showerror("Kernel CTM update failed", (result.stderr or result.stdout).strip())
            return False
        try:
            states[output_name] = {"baseline": baseline, "last_applied": composed}
            self._save_kms_ctm_state(states)
        except (OSError, TypeError, ValueError) as exc:
            rollback = self._set_kms_ctm(probe, [float(value) for value in matrix])
            if show_message:
                messagebox.showerror(
                    "Kernel CTM state save failed",
                    f"The settings file could not be saved. Hardware rollback: {'success' if rollback.returncode == 0 else 'failed'}.\n{exc}",
                )
            return False
        if show_message:
            messagebox.showinfo(
                "Kernel colour transform",
                f"Applied hue {self.color.get('HUE', 0):g}°, saturation {self.color.get('SATURATION', 100):g}% and white point {self.color.get('TEMPERATURE', 6500):g} K through DRM atomic CTM. The baseline is saved privately for explicit restore.",
            )
        return True

    def reset_kms_ctm(self, *, show_message: bool = True) -> bool:
        output = self.selected_output()
        if not output:
            return False
        output_name = str(output["name"])
        try:
            states = self._load_kms_ctm_state()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            if show_message:
                messagebox.showerror("Kernel CTM state", str(exc))
            return False
        existing = states.get(output_name)
        if not existing:
            if show_message:
                messagebox.showinfo("Kernel CTM", "FLASH has no saved root-KMS baseline for this output.")
            return False
        probe = self.probe_kms_ctm(output_name)
        if not probe.get("available"):
            if show_message:
                messagebox.showwarning("Kernel CTM restore unavailable", str(probe.get("reason", "")))
            return False
        if not self._matrix_close(probe.get("matrix"), existing["last_applied"]):
            if show_message:
                messagebox.showwarning(
                    "External kernel CTM change",
                    "The active CTM no longer matches FLASH's last value. FLASH will not overwrite an external transform.",
                )
            return False
        result = self._set_kms_ctm(probe, list(existing["baseline"]))
        if result.returncode != 0:
            if show_message:
                messagebox.showerror("Kernel CTM restore failed", (result.stderr or result.stdout).strip())
            return False
        states.pop(output_name, None)
        try:
            self._save_kms_ctm_state(states)
        except (OSError, TypeError, ValueError) as exc:
            rollback = self._set_kms_ctm(probe, list(existing["last_applied"]))
            if show_message:
                messagebox.showerror(
                    "Kernel CTM restore state error",
                    f"The previous kernel transform was reapplied: {'success' if rollback.returncode == 0 else 'failed'}.\n{exc}",
                )
            return False
        self.color.update({"HUE": 0.0, "SATURATION": 100.0, "TEMPERATURE": 6500.0})
        if show_message:
            messagebox.showinfo("Kernel CTM", f"Restored the original root-KMS CTM baseline for {output_name}.")
            self.show_page("Display")
        return True

    def build_kms_ctm_controls(self, parent: tk.Widget, output_name: str) -> None:
        card = self.card(parent, "Privileged kernel colour fallback • DRM atomic CTM")
        card.pack(fill="x", pady=10)
        self.label(
            card,
            "This optional root-authorized path addresses the standard DRM CRTC CTM blob directly. It only operates if the fixed helper can obtain DRM master. A logged-in X11/Wayland display server normally owns DRM master; FLASH will not steal it or bypass the compositor. The usual desktop path remains XRandR CTM on X11 or the compositor's colour controls on Wayland.",
            color=WARN, wraplength=860,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        self.action_button(
            card, "PROBE ROOT KERNEL CTM",
            lambda target=output_name: self.probe_kms_ctm_from_ui(target),
        ).pack(anchor="w", padx=16, pady=(0, 10))
        probe = getattr(self, "_kms_ctm_probe_state", {})
        if output_name and probe.get("available") and probe.get("output") == output_name:
            for key, title, low, high, step, suffix in (
                ("HUE", "Kernel CTM hue", -180, 180, 1, "°"),
                ("SATURATION", "Kernel CTM saturation", 0, 200, 1, "%"),
                ("TEMPERATURE", "Kernel CTM white point", 2500, 10000, 100, " K"),
            ):
                value = tk.DoubleVar(value=float(self.color.get(key, 0.0)))
                def update_color(value_text: str, field=key) -> None:
                    self.color[field] = float(value_text)
                tk.Scale(
                    card, label=title, variable=value, from_=low, to=high,
                    resolution=step, orient="horizontal", showvalue=True,
                    bd=0, highlightthickness=0, troughcolor="#164a70",
                    activebackground=ACCENT_HI, bg=PANEL, fg=TEXT,
                    sliderrelief="flat", command=update_color,
                ).pack(fill="x", padx=14, pady=4)
            controls = tk.Frame(card, bg=PANEL)
            controls.pack(anchor="w", padx=14, pady=(0, 12))
            self.action_button(
                controls, "APPLY VIA ROOT DRM CTM",
                self.apply_kms_ctm, primary=True,
            ).pack(side="left", padx=3)
            self.action_button(
                controls, "RESTORE KMS BASELINE",
                self.reset_kms_ctm,
            ).pack(side="left", padx=3)

    def build_nvidia_color_controls(self, parent: tk.Widget) -> None:
        card = self.card(parent, "NVIDIA display colour • Digital Vibrance and dithering")
        card.pack(fill="x", pady=10)
        if gpu_control_backend is None or gpu_color_backend is None:
            self.label(
                card, "The NVIDIA colour backend is unavailable. Re-run the FLASH installer.",
                color=WARN,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        try:
            inventory = gpu_control_backend.collect_snapshot()
        except (OSError, RuntimeError, ValueError) as exc:
            self.label(card, f"NVIDIA inventory unavailable: {exc}", color=WARN).pack(
                anchor="w", padx=16, pady=(0, 12)
            )
            return
        if not any(item.get("vendor") == "NVIDIA" for item in inventory.get("devices", [])):
            self.label(
                card, "No NVIDIA display adapter detected. This section becomes active only when the NVIDIA driver and nvidia-settings expose display attributes.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        found = 0
        for display_index in range(4):
            attributes = {
                name: gpu_color_backend.query_nvidia_color_attribute(display_index, name)
                for name in ("DigitalVibrance", "Dithering", "DitheringDepth")
            }
            available = {name: value for name, value in attributes.items() if value is not None}
            if not available:
                continue
            found += 1
            display_card = self.card(card, f"NVIDIA display target :{display_index}")
            display_card.pack(fill="x", padx=12, pady=(0, 8))
            vibrance = available.get("DigitalVibrance")
            if vibrance:
                row = tk.Frame(display_card, bg=PANEL)
                row.pack(fill="x", padx=12, pady=6)
                self.label(
                    row,
                    f"Digital Vibrance ({vibrance['minimum']}–{vibrance['maximum']})",
                    color=TEXT,
                ).pack(anchor="w")
                value_label = self.label(row, f"Current: {vibrance['current']}", color=ACCENT_HI)
                value_label.pack(anchor="e")
                value_var = tk.IntVar(value=int(vibrance["current"]))
                def update_vibrance_label(value: str, target=value_label) -> None:
                    target.configure(text=f"Requested: {int(float(value))}")
                tk.Scale(
                    row, variable=value_var,
                    from_=int(vibrance["minimum"]), to=int(vibrance["maximum"]),
                    resolution=1, orient="horizontal", showvalue=False,
                    bd=0, highlightthickness=0, troughcolor="#164a70",
                    activebackground=ACCENT_HI, bg=PANEL, fg=TEXT,
                    sliderrelief="flat", command=update_vibrance_label,
                ).pack(fill="x", pady=(0, 4))
                self.action_button(
                    row, "APPLY DIGITAL VIBRANCE",
                    lambda d=display_index, v=value_var:
                        self.apply_nvidia_color_attribute_from_ui(d, "DigitalVibrance", v.get()),
                    primary=True,
                ).pack(anchor="w", pady=(4, 8))
            for name, title in (("Dithering", "Dithering"), ("DitheringDepth", "Dithering depth")):
                info = available.get(name)
                if not info or not info.get("supported"):
                    continue
                row = tk.Frame(display_card, bg=PANEL)
                row.pack(fill="x", padx=12, pady=5)
                self.label(row, title, color=TEXT).pack(side="left")
                value_var = tk.StringVar(value=str(info["current"]))
                ttk.Combobox(
                    row, textvariable=value_var,
                    values=[str(value) for value in info["supported"]],
                    state="readonly", width=16,
                ).pack(side="right", padx=(6, 0))
                self.action_button(
                    row, "APPLY",
                    lambda d=display_index, a=name, v=value_var:
                        self.apply_nvidia_color_attribute_from_ui(d, a, v.get()),
                ).pack(side="right")
        if not found:
            self.label(
                card,
                "nvidia-settings did not expose Digital Vibrance or dithering attributes for display targets :0–:7 in this X session.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
        self.label(
            card,
            "NVIDIA Digital Vibrance and dithering are queried per X display target. Values and discrete choices are taken from the active driver; this does not change NVIDIA firmware or force an unsupported attribute.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def apply_nvidia_color_attribute_from_ui(self, display_index: int, attribute: str, value: object) -> None:
        if gpu_color_backend is None:
            messagebox.showerror("NVIDIA colour", "The FLASH vendor colour backend is missing.")
            return
        try:
            result = gpu_color_backend.apply_nvidia_color_attribute(display_index, attribute, value)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("NVIDIA colour control", str(exc))
            return
        messagebox.showinfo(
            "NVIDIA colour control",
            f"Display target :{display_index} • {attribute}: {result['previous']} → {result['current']}. The driver accepted and verified the value.",
        )
        self.show_page("Display")

    def _vendor_display_capabilities(self) -> dict[str, object]:
        output = self.selected_output()
        output_name = str(output["name"]) if output else ""
        ctm, _reason = self.ctm_controls_available(output_name) if output_name else (False, "No output selected.")
        gamma_lut = bool(not self.is_wayland_session() and shutil_which("xrandr"))
        properties = self.output_properties(output_name) if output_name else ""
        colorspace = bool(self.supported_colorspaces(output_name)) if output_name else False
        connector = None
        if output_name and display_backend is not None:
            normalized = self._normalize_connector_name(output_name)
            connector = next(
                (
                    item for item in display_backend.collect_connector_inventory()
                    if item.get("status") == "connected"
                    and self._normalize_connector_name(str(item.get("connector", ""))) == normalized
                ),
                None,
            )
        edid = connector.get("edid") if connector else {}
        hdr = bool(
            isinstance(edid, dict)
            and (edid.get("hdr_static_metadata") or edid.get("hdr_eotfs") or edid.get("hdr"))
        )
        vrr = bool(re.search(r"(?im)^\s*(vrr_capable|vrr_min|vrr_max)\s*:", properties))
        icc = False
        if output_name and display_backend is not None and shutil_which("colormgr"):
            colord_devices = run(["colormgr", "get-devices"], timeout=15)
            colord_profiles = run(["colormgr", "get-profiles"], timeout=15)
            if colord_devices.returncode == 0 and colord_profiles.returncode == 0:
                try:
                    parsed_devices = display_backend.parse_colormgr_devices(colord_devices.stdout)
                    parsed_profiles = display_backend.parse_colormgr_profiles(colord_profiles.stdout)
                    matched_device = display_backend.match_display_device(parsed_devices, output_name)
                    assigned_profiles = matched_device.get("profiles", []) if matched_device else []
                    active_ids = {
                        str(profile.get("object_path") or profile.get("profile") or "")
                        for profile in parsed_profiles if isinstance(profile, dict)
                    }
                    icc = bool(
                        matched_device
                        and isinstance(assigned_profiles, list)
                        and any(str(item) in active_ids for item in assigned_profiles)
                    )
                except (OSError, ValueError, TypeError):
                    icc = False
        backlight = bool(list(Path("/sys/class/backlight").glob("*/brightness"))) or self.ddc_display_number is not None
        nvidia_color: dict[str, bool] = {}
        if gpu_control_backend is not None and gpu_color_backend is not None:
            snapshot = gpu_control_backend.collect_snapshot()
            if any(item.get("vendor") == "NVIDIA" for item in snapshot.get("devices", [])):
                for name in ("DigitalVibrance", "Dithering", "DitheringDepth"):
                    nvidia_color[name] = any(
                        gpu_color_backend.query_nvidia_color_attribute(index, name) is not None
                        for index in range(4)
                    )
        tools = {
            "mesa_profiles": bool(shutil_which("vulkaninfo") or os.environ.get("MESA_VK_DEVICE_SELECT")),
            "gamemode": bool(shutil_which("gamemoderun")),
            "gamescope": bool(shutil_which("gamescope")),
            "vkbasalt": bool(shutil_which("vkbasalt")),
            "mangohud": bool(shutil_which("mangohud")),
            "obs": bool(shutil_which("obs")),
            "vulkan": bool(shutil_which("vulkaninfo")),
            "vaapi": bool(shutil_which("vainfo")),
        }
        return {
            "display": {
                "ctm": ctm, "gamma_lut": gamma_lut, "icc": icc,
                "colorspace": colorspace, "hdr": hdr, "vrr": vrr,
                "backlight": backlight,
            },
            "tools": tools,
            "nvidia_color": nvidia_color,
        }

    def build_vendor_feature_matrix_card(self, parent: tk.Widget) -> None:
        card = self.card(parent, "Driver feature matrix • NVIDIA / AMD / Intel")
        card.pack(fill="x", pady=10)
        if gpu_control_backend is None or gpu_color_backend is None:
            self.label(
                card, "GPU discovery or vendor colour backend is unavailable. Re-run the FLASH installer.",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        try:
            snapshot = gpu_control_backend.collect_snapshot()
            capabilities = self._vendor_display_capabilities()
            rows = gpu_color_backend.build_vendor_feature_matrix(
                snapshot.get("devices", []),
                display=capabilities["display"],
                tools=capabilities["tools"],
                nvidia_color=capabilities["nvidia_color"],
            )
        except (OSError, RuntimeError, ValueError, TypeError) as exc:
            self.label(card, f"Capability scan failed: {exc}", color=WARN, wraplength=850).pack(
                anchor="w", padx=16, pady=(0, 12)
            )
            return
        if not rows:
            self.label(
                card, "No Intel, AMD or NVIDIA display adapter was detected.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 12))
            return
        for vendor in ("NVIDIA", "AMD", "Intel"):
            vendor_rows = [item for item in rows if item["vendor"] == vendor]
            if not vendor_rows:
                continue
            vendor_card = self.card(card, f"{vendor} • reported capabilities")
            vendor_card.pack(fill="x", padx=12, pady=(0, 8))
            for item in vendor_rows:
                status = str(item["status"])
                color = GOOD if status == "supported" else WARN if status == "partial" else MUTED
                row = tk.Frame(vendor_card, bg=PANEL)
                row.pack(fill="x", padx=10, pady=4)
                self.label(row, str(item["feature"]), color=TEXT, width=30).pack(side="left", anchor="w")
                self.label(row, status.upper(), color=color, width=12).pack(side="left", padx=6)
                self.label(
                    vendor_card,
                    f"{item['backend']}: {item['reason']}",
                    color=MUTED, wraplength=830,
                ).pack(anchor="w", padx=14, pady=(0, 6))
        self.label(
            card,
            "The matrix lists real Linux driver and userspace controls. Windows-only features such as DLSS, RTX Video, Radeon Anti-Lag, Dynamic Contrast or vendor-specific global game overrides are not fabricated; their game/API dependencies are shown as unavailable unless a real local backend exists.",
            color=WARN, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def build_intel_kernel_driver_controls(self, parent: tk.Widget) -> None:
        """Show Intel i915/xe module parameters and low-level interfaces read-only."""
        if gpu_control_backend is None or not hasattr(gpu_control_backend, "collect_intel_driver_inventory"):
            return
        try:
            inventory = gpu_control_backend.collect_intel_driver_inventory()
        except (OSError, RuntimeError, ValueError) as exc:
            card = self.card(parent, "Intel kernel driver inspection")
            card.pack(fill="x", pady=8)
            self.label(card, f"Driver inventory failed: {exc}", color=WARN).pack(
                anchor="w", padx=16, pady=(0, 12)
            )
            return
        if not inventory.get("devices"):
            return

        card = self.card(parent, "Intel kernel driver • i915 / xe advanced inspection")
        card.pack(fill="x", pady=10)
        self.label(
            card,
            "Kernel-level view of the active Intel driver: module parameters, numeric DWORD representations, kernel function symbols, boot-command-line overrides, modprobe options, debugfs entries and Xe configfs attributes. The values below are read from the running system; this panel does not modify the kernel driver.",
            color=MUTED, wraplength=860,
        ).pack(anchor="w", padx=16, pady=(0, 10))

        lines: list[str] = []
        for module in inventory.get("modules", []):
            lines.append(
                f"[{module.get('name')}] loaded={module.get('loaded')} "
                f"version={module.get('version') or 'not exported'} "
                f"srcversion={module.get('srcversion') or 'not exported'}"
            )
            lines.append(
                f"  Parameters: {module.get('parameter_count', 0)}; "
                f"kernel marks {module.get('runtime_writable_parameter_count', 0)} as writable"
            )
            for parameter in module.get("parameters", []):
                value = parameter.get("value")
                shown = str(value) if value is not None else "<unavailable>"
                if parameter.get("dword_hex"):
                    shown += f"  [{parameter['dword_hex']}]"
                permission = "runtime-writable bit set" if parameter.get("runtime_writable") else "read-only"
                description = str(parameter.get("description", "")).strip()
                lines.append(
                    f"  {parameter.get('name')} = {shown}  "
                    f"(mode {parameter.get('mode', '????')}; {permission})"
                )
                if description:
                    lines.append(f"      {description}")
            lines.append("")

        lines.append("[Kernel command line: i915./xe. arguments]")
        lines.extend("  " + item for item in inventory.get("kernel_cmdline_overrides", []))
        if not inventory.get("kernel_cmdline_overrides"):
            lines.append("  No i915./xe. arguments found in /proc/cmdline.")
        lines.append("")
        lines.append("[Persistent modprobe options]")
        for item in inventory.get("modprobe_overrides", []):
            lines.append(
                f"  {item.get('path')}:{item.get('line')}  "
                f"options {item.get('driver')} {item.get('options')}"
            )
        if not inventory.get("modprobe_overrides"):
            lines.append("  No matching options lines found in scanned modprobe.d directories.")
        lines.append("")
        lines.append("[Kernel function symbols: names only; not callable driver APIs]")
        for driver, symbols in inventory.get("kernel_function_symbols", {}).items():
            lines.append(
                f"  {driver}: {symbols.get('count', 0)} function symbols "
                f"(showing {len(symbols.get('names', []))})"
            )
            lines.extend("    " + name for name in symbols.get("names", []))
        if not inventory.get("kernel_function_symbols"):
            lines.append("  Intel i915/xe function symbols are unavailable in /proc/kallsyms.")
        lines.append("")
        lines.append("[Xe configfs: pre-probe configuration]")
        for device in inventory.get("xe_configfs", []):
            lines.append(f"  {device.get('pci_address')}")
            for attribute in device.get("attributes", []):
                if attribute.get("kind") == "gpu_command_buffer":
                    lines.append(
                        f"    {attribute.get('name')}: "
                        f"{'configured' if attribute.get('configured') else 'empty'}; "
                        f"{attribute.get('dword_count', 0)} DWord token(s); write disabled"
                    )
                elif attribute.get("kind") == "group":
                    lines.append(
                        f"    {attribute.get('name')}/: " + ", ".join(attribute.get("children", []))
                    )
                else:
                    lines.append(
                        f"    {attribute.get('name')} = {attribute.get('value')} "
                        f"(kernel mode {attribute.get('mode', 'unknown')}; inspector read-only)"
                    )
        if not inventory.get("xe_configfs"):
            lines.append("  Xe configfs is not mounted or exposes no device configuration directory.")
        lines.append("")
        lines.append("[DRM debugfs: names only]")
        for card_info in inventory.get("debugfs", {}).get("cards", []):
            lines.append(f"  {card_info.get('card')}: " + ", ".join(card_info.get("entries", [])))
        if not inventory.get("debugfs", {}).get("mounted"):
            lines.append("  DRM debugfs entries are unavailable or debugfs is not mounted.")
        lines.append("")
        lines.append("[Safety]")
        lines.append("  Read-only inspection; no parameter, configfs or debugfs writes, and no raw MMIO or register writes.")
        lines.append("  Module parameter permissions come from the running kernel; modinfo descriptions come from the installed module.")
        lines.append("  Xe context-restore DWords in ctx_restore_mid_bb and ctx_restore_post_bb can execute raw GPU commands/register writes and are intentionally not editable here.")

        text_box = tk.Text(
            card, height=18, bg="#061827", fg="#bcd4e5",
            insertbackground=TEXT, relief="flat", wrap="word",
            font=("DejaVu Sans Mono", 8),
        )
        text_box.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        text_box.insert("1.0", "\n".join(lines))
        text_box.configure(state="disabled")
        self.action_button(
            card, "EXPORT INTEL DRIVER REPORT",
            lambda data=inventory: self.export_intel_driver_report(data),
        ).pack(anchor="w", padx=14, pady=(0, 10))
        self.label(
            card,
            "Parameter permissions come from the running kernel; modinfo descriptions come from the installed module. debugfs is diagnostic and not a stable userspace ABI. Xe configfs entries such as engines_allowed, survivability_mode and context-restore buffers are normally configured before device binding; some choices can prevent the GPU from probing.",
            color=WARN, wraplength=860,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def export_intel_driver_report(self, inventory: dict[str, object]) -> None:
        destination = filedialog.asksaveasfilename(
            title="Export Intel kernel driver report",
            defaultextension=".json",
            initialfile="flash-intel-driver-report.json",
            filetypes=(("JSON report", "*.json"), ("All files", "*.*")),
        )
        if not destination:
            return
        try:
            Path(destination).write_text(
                json.dumps(inventory, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Intel driver report", str(exc))
            return
        messagebox.showinfo("Intel driver report", f"Read-only report exported to:\n{destination}")

    def build_graphics(self) -> None:
        assert self.content is not None
        header = self.card(self.content, "3D graphics • gaming • application profiles")
        header.pack(fill="x", pady=(8, 12))
        self.label(
            header,
            "Create per-application Intel/Mesa launch profiles. Supported controls include GPU selection, shader cache, Vulkan presentation mode, optional vkBasalt post-processing, GameMode process optimization, MangoHud telemetry and Gamescope spatial upscaling. Only controls backed by the installed Linux graphics stack are applied.",
            color=MUTED, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 12))

        capabilities = self.card(self.content, "Graphics API and driver capabilities")
        capabilities.pack(fill="x", pady=8)
        for label, command in (
            ("OpenGL / GLX", ["glxinfo", "-B"]),
            ("Vulkan", ["vulkaninfo", "--summary"]),
        ):
            self.label(
                capabilities, f"{label}: {self.command_version(command)}",
                color=TEXT, wraplength=850,
            ).pack(anchor="w", padx=16, pady=4)
        self.label(
            capabilities,
            "Mesa exposes a documented Vulkan WSI presentation-mode override; GameMode can request temporary host/process optimizations; vkBasalt adds Vulkan post-processing effects; MangoHud supplies supported telemetry and an FPS limiter. Each control is scoped to applications launched through FLASH and remains dependent on the installed driver/layer.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(4, 12))

        limitation = self.card(self.content, "DLSS / FSR / XeSS integration limits")
        limitation.pack(fill="x", pady=8)
        self.label(
            limitation,
            "Gamescope FSR 1 and NIS are real compositor-side spatial scalers and can wrap supported games. "
            "DLSS is enabled by supported games on NVIDIA RTX hardware. XeSS is enabled by supported games and "
            "depends on the GPU/API compatibility path. FSR 2+ and newer ML-based FSR modes are game-integrated. "
            "These game-native features cannot be switched on universally by a desktop driver setting or root access.",
            color=WARN, wraplength=860,
        ).pack(fill="x", padx=16, pady=(0, 14))

        if gaming_backend is None:
            missing = self.card(self.content, "Gaming profile engine unavailable")
            missing.pack(fill="x", pady=8)
            self.label(
                missing, "Run the FLASH installer again to restore flash_intel_gaming_backend.py.",
                color=WARN,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return

        self.gaming_profiles = self.load_gaming_profiles()
        profile_card = self.card(self.content, "Application profiles")
        profile_card.pack(fill="x", pady=10)
        self.label(
            profile_card,
            "Select an executable, save a named profile, then launch it from FLASH. Profiles are stored per user with mode 0600.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        profile_names = [str(item["name"]) for item in self.gaming_profiles]
        self.gaming_profile_var.set(
            self.gaming_profile_var.get()
            if self.gaming_profile_var.get() in profile_names
            else (profile_names[0] if profile_names else "")
        )
        self.load_selected_gaming_profile()
        profile_row = tk.Frame(profile_card, bg=PANEL)
        profile_row.pack(fill="x", padx=16, pady=(0, 10))
        profile_box = ttk.Combobox(
            profile_row, textvariable=self.gaming_profile_var,
            values=profile_names, state="readonly" if profile_names else "disabled",
            width=42,
        )
        profile_box.pack(side="left", padx=(0, 8))
        profile_box.bind("<<ComboboxSelected>>", lambda _event: self.load_selected_gaming_profile())
        self.action_button(
            profile_row, "ADD APPLICATION",
            self.add_gaming_profile, primary=True,
        ).pack(side="left", padx=3)
        self.action_button(
            profile_row, "REMOVE",
            self.remove_gaming_profile,
        ).pack(side="left", padx=3)

        options = self.card(self.content, "Selected profile • 3D options")
        options.pack(fill="x", pady=8)
        gpu_choices = self._gaming_gpu_choices()
        labels = list(gpu_choices)
        selected_gpu_label = next(
            (label for label, value in gpu_choices.items() if value == self.gaming_gpu_var.get()),
            labels[0],
        )
        self.gaming_gpu_var.set(gpu_choices[selected_gpu_label])
        gpu_row = tk.Frame(options, bg=PANEL)
        gpu_row.pack(fill="x", padx=16, pady=7)
        self.label(gpu_row, "Preferred GPU", color=TEXT).pack(side="left")
        gpu_display_var = tk.StringVar(value=selected_gpu_label)
        gpu_box = ttk.Combobox(
            gpu_row, textvariable=gpu_display_var, values=labels,
            state="readonly", width=38,
        )
        gpu_box.pack(side="right")
        gpu_box.bind(
            "<<ComboboxSelected>>",
            lambda _event, display=gpu_display_var, mapping=gpu_choices:
                self.gaming_gpu_var.set(mapping.get(display.get(), "default")),
        )
        if len(gpu_choices) == 1:
            self.label(
                options, "No secondary Mesa-rendered GPU was detected. GPU selection is therefore limited to the system default.",
                color=MUTED, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 6))

        ttk.Checkbutton(
            options, text="Enable MangoHud in-game overlay",
            variable=self.gaming_mangohud_var,
        ).pack(anchor="w", padx=16, pady=6)
        ttk.Checkbutton(
            options, text="Keep Mesa on-disk shader cache enabled (recommended)",
            variable=self.gaming_shader_cache_var,
        ).pack(anchor="w", padx=16, pady=6)
        fps_row = tk.Frame(options, bg=PANEL)
        fps_row.pack(fill="x", padx=16, pady=(6, 12))
        self.label(fps_row, "MangoHud FPS limit (0 = unlimited; 15–360)", color=TEXT).pack(side="left")
        tk.Entry(
            fps_row, textvariable=self.gaming_fps_var, width=8,
            bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
        ).pack(side="right")

        upscaling = self.card(self.content, "Game upscaling • DLSS / FSR / XeSS")
        upscaling.pack(fill="x", pady=8)
        self.label(
            upscaling,
            "Select Gamescope FSR 1 or NIS for a real per-game spatial scaling wrapper. "
            "Native DLSS, FSR and XeSS entries record the preferred game-integrated mode; "
            "the game must expose and enable that option itself.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        upscaler_display = tk.StringVar(value=next(
            (label for label, value in GAMING_UPSCALER_OPTIONS.items()
             if value == self.gaming_upscaler_var.get()), "Off"
        ))
        upscaler_row = tk.Frame(upscaling, bg=PANEL)
        upscaler_row.pack(fill="x", padx=16, pady=5)
        self.label(upscaler_row, "Upscaling mode", color=TEXT).pack(side="left")
        upscaler_box = ttk.Combobox(
            upscaler_row, textvariable=upscaler_display,
            values=list(GAMING_UPSCALER_OPTIONS), state="readonly", width=48,
        )
        upscaler_box.pack(side="right")
        upscaler_box.bind(
            "<<ComboboxSelected>>",
            lambda _event, display=upscaler_display:
                self.gaming_upscaler_var.set(GAMING_UPSCALER_OPTIONS.get(display.get(), "off")),
        )
        scale_row = tk.Frame(upscaling, bg=PANEL)
        scale_row.pack(fill="x", padx=16, pady=5)
        self.label(scale_row, "Gamescope render scale", color=TEXT).pack(side="left")
        ttk.Combobox(
            scale_row, textvariable=self.gaming_render_scale_var,
            values=("50", "60", "67", "70", "75", "80", "85", "90"),
            state="readonly", width=10,
        ).pack(side="right")
        sharpness_row = tk.Frame(upscaling, bg=PANEL)
        sharpness_row.pack(fill="x", padx=16, pady=(5, 10))
        self.label(sharpness_row, "Gamescope sharpness (0–20)", color=TEXT).pack(side="left")
        tk.Entry(
            sharpness_row, textvariable=self.gaming_upscaler_sharpness_var, width=8,
            bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
        ).pack(side="right")
        gamescope_status = shutil_which("gamescope")
        self.label(
            upscaling,
            f"Gamescope executable: {gamescope_status or 'not installed'}",
            color=GOOD if gamescope_status else WARN,
        ).pack(anchor="w", padx=16, pady=(0, 6))
        scaler_options = {
            "Automatic": "auto",
            "Integer (nearest integer multiples)": "integer",
            "Fit (preserve aspect ratio)": "fit",
            "Fill (crop to fill)": "fill",
            "Stretch (fill window)": "stretch",
        }
        scaler_row = tk.Frame(upscaling, bg=PANEL)
        scaler_row.pack(fill="x", padx=16, pady=(5, 10))
        self.label(scaler_row, "Gamescope scaling mode", color=TEXT).pack(side="left")
        scaler_display = tk.StringVar(value=next(
            (label for label, value in scaler_options.items()
             if value == self.gaming_gamescope_scaler_var.get()), "Automatic"
        ))
        scaler_box = ttk.Combobox(
            scaler_row, textvariable=scaler_display,
            values=list(scaler_options), state="readonly", width=42,
        )
        scaler_box.pack(side="right")
        scaler_box.bind(
            "<<ComboboxSelected>>",
            lambda _event, display=scaler_display, mapping=scaler_options:
                self.gaming_gamescope_scaler_var.set(mapping.get(display.get(), "auto")),
        )
        self.label(
            upscaling,
            "Gamescope FSR/NIS wrapper profiles apply these scaling modes to the game window. "
            "Integer uses nearest whole-number multiples; Fit preserves aspect ratio; Fill crops to the target; Stretch fills the target even when aspect ratios differ. "
            "Gamescope FSR requires gamescope. DLSS is enabled by supported games; XeSS is enabled by supported games. Native FSR and newer temporal upscalers are enabled by compatible games themselves.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 14))

        advanced = self.card(self.content, "Advanced Mesa and presentation controls")
        advanced.pack(fill="x", pady=8)
        ttk.Checkbutton(
            advanced,
            text="Request GameMode while this application runs (gamemoderun)",
            variable=self.gaming_gamemode_var,
        ).pack(anchor="w", padx=16, pady=(4, 8))
        self.label(
            advanced,
            "These are per-application environment and MangoHud settings. VSync overrides require MangoHud; "
            "Mesa threaded rendering is driver-dependent and can cause compatibility regressions in some games.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))

        ttk.Checkbutton(
            advanced, text="Enable Mesa threaded OpenGL submission (mesa_glthread; experimental)",
            variable=self.gaming_mesa_glthread_var,
        ).pack(anchor="w", padx=16, pady=5)

        cache_row = tk.Frame(advanced, bg=PANEL)
        cache_row.pack(fill="x", padx=16, pady=7)
        self.label(cache_row, "Maximum Mesa on-disk shader cache", color=TEXT).pack(side="left")
        ttk.Combobox(
            cache_row, textvariable=self.gaming_shader_cache_size_var,
            values=("256M", "512M", "1G", "2G", "4G", "8G", "16G"),
            state="readonly", width=12,
        ).pack(side="right")

        vsync_choices = {
            "Driver default": "driver",
            "Adaptive": "adaptive",
            "Off": "off",
            "Mailbox": "mailbox",
            "On": "on",
        }
        vsync_label = next(
            (label for label, value in vsync_choices.items()
             if value == self.gaming_mangohud_vsync_var.get()),
            "Driver default",
        )
        vsync_display_var = tk.StringVar(value=vsync_label)
        self.gaming_mangohud_vsync_display_var = vsync_display_var
        vsync_row = tk.Frame(advanced, bg=PANEL)
        vsync_row.pack(fill="x", padx=16, pady=5)
        self.label(vsync_row, "Vulkan presentation mode (MangoHud)", color=TEXT).pack(side="left")
        ttk.Combobox(
            vsync_row, textvariable=vsync_display_var,
            values=list(vsync_choices), state="readonly", width=18,
        ).pack(side="right")
        vsync_display_var.trace_add(
            "write",
            lambda *_args, display=vsync_display_var, mapping=vsync_choices:
                self.gaming_mangohud_vsync_var.set(mapping.get(display.get(), "driver")),
        )

        gl_vsync_choices = {
            "Driver default": "driver",
            "Off": 0,
            "Wait 1 VBlank": 1,
            "Wait 2 VBlanks": 2,
            "Wait 3 VBlanks": 3,
            "Wait 4 VBlanks": 4,
        }
        gl_vsync_label = next(
            (label for label, value in gl_vsync_choices.items()
             if value == self.gaming_mangohud_gl_vsync_var.get()),
            "Driver default",
        )
        gl_vsync_display_var = tk.StringVar(value=gl_vsync_label)
        self.gaming_mangohud_gl_vsync_display_var = gl_vsync_display_var
        gl_vsync_row = tk.Frame(advanced, bg=PANEL)
        gl_vsync_row.pack(fill="x", padx=16, pady=5)
        self.label(gl_vsync_row, "OpenGL VSync (MangoHud)", color=TEXT).pack(side="left")
        ttk.Combobox(
            gl_vsync_row, textvariable=gl_vsync_display_var,
            values=list(gl_vsync_choices), state="readonly", width=18,
        ).pack(side="right")
        gl_vsync_display_var.trace_add(
            "write",
            lambda *_args, display=gl_vsync_display_var, mapping=gl_vsync_choices:
                self.gaming_mangohud_gl_vsync_var.set(mapping.get(display.get(), "driver")),
        )

        present_choices = {
            "Driver / game default": "driver",
            "FIFO (VSync)": "fifo",
            "FIFO relaxed": "relaxed",
            "Mailbox": "mailbox",
            "Immediate (tearing possible)": "immediate",
        }
        present_label = next(
            (label for label, value in present_choices.items()
             if value == self.gaming_vulkan_present_mode_var.get()),
            "Driver / game default",
        )
        present_display_var = tk.StringVar(value=present_label)
        present_row = tk.Frame(advanced, bg=PANEL)
        present_row.pack(fill="x", padx=16, pady=6)
        self.label(present_row, "Mesa Vulkan WSI present mode", color=TEXT).pack(side="left")
        present_box = ttk.Combobox(
            present_row, textvariable=present_display_var,
            values=list(present_choices), state="readonly", width=33,
        )
        present_box.pack(side="right")
        present_box.bind(
            "<<ComboboxSelected>>",
            lambda _event, display=present_display_var, mapping=present_choices:
                self.gaming_vulkan_present_mode_var.set(mapping.get(display.get(), "driver")),
        )
        self.label(
            advanced,
            "The Mesa WSI mode changes Vulkan swapchain presentation only. Immediate can tear; FIFO follows the display's refresh cadence. It does not override an application's OpenGL VSync policy or guarantee lower latency.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(2, 8))

        vkbasalt_card = self.card(self.content, "Vulkan post-processing • vkBasalt")
        vkbasalt_card.pack(fill="x", pady=8)
        ttk.Checkbutton(
            vkbasalt_card,
            text="Enable vkBasalt for this Vulkan application",
            variable=self.gaming_vkbasalt_var,
        ).pack(anchor="w", padx=16, pady=(4, 6))
        effects_row = tk.Frame(vkbasalt_card, bg=PANEL)
        effects_row.pack(fill="x", padx=16, pady=5)
        for effect in VKBASALT_EFFECTS:
            ttk.Checkbutton(
                effects_row, text={"cas": "CAS sharpen", "dls": "DLS sharpen",
                                   "fxaa": "FXAA", "smaa": "SMAA"}[effect],
                variable=self.gaming_vkbasalt_effects_vars[effect],
            ).pack(side="left", padx=(0, 14))
        sharpness_row = tk.Frame(vkbasalt_card, bg=PANEL)
        sharpness_row.pack(fill="x", padx=16, pady=(5, 6))
        self.label(sharpness_row, "CAS sharpness (0.0–1.0)", color=TEXT).pack(side="left")
        tk.Entry(
            sharpness_row, textvariable=self.gaming_vkbasalt_cas_sharpness_var,
            width=8, bg=PANEL_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
        ).pack(side="right")
        vkbasalt_manifest = gaming_backend.find_vkbasalt_layer_manifest()
        self.label(
            vkbasalt_card,
            f"Vulkan layer: {vkbasalt_manifest or 'not installed — sudo apt install vkbasalt'}",
            color=GOOD if vkbasalt_manifest else WARN,
            wraplength=850,
        ).pack(anchor="w", padx=16, pady=(2, 4))
        self.label(
            vkbasalt_card,
            "vkBasalt is a Vulkan post-processing layer, not a driver-wide Direct3D/OpenGL override. Available effects are CAS, DLS, FXAA and SMAA. The selected effects and sharpness are written to a private per-game config file. FLASH verifies the layer manifest before enabling it.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(3, 12))

        metrics_card = self.card(self.content, "MangoHud telemetry overlay fields")
        metrics_card.pack(fill="x", pady=8)
        self.label(
            metrics_card,
            "Choose which live statistics to display when MangoHud is enabled. Availability depends on GPU telemetry support.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        metrics_grid = tk.Frame(metrics_card, bg=PANEL)
        metrics_grid.pack(fill="x", padx=16, pady=(0, 14))
        for index, metric in enumerate(GAMING_OVERLAY_METRICS):
            title = metric.replace("_", " ").title()
            ttk.Checkbutton(
                metrics_grid, text=title,
                variable=self.gaming_overlay_metrics_vars[metric],
            ).grid(
                row=index // 3, column=index % 3, sticky="w",
                padx=(0, 18), pady=4,
            )
        for column in range(3):
            metrics_grid.grid_columnconfigure(column, weight=1)

        actions = tk.Frame(profile_card, bg=PANEL)
        actions.pack(fill="x", padx=16, pady=(0, 14))
        self.action_button(
            actions, "SAVE PROFILE SETTINGS",
            self.save_selected_gaming_profile,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            actions, "LAUNCH PROFILE",
            self.launch_gaming_profile, primary=True,
        ).pack(side="left")

        if not profile_names:
            self.label(
                profile_card, "No application profiles yet. Select ADD APPLICATION to create the first one.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 12))
        overlay = self.card(self.content, "MangoHud availability")
        overlay.pack(fill="x", pady=8)
        self.label(
            overlay,
            f"MangoHud executable: {shutil_which('mangohud') or 'not installed'}",
            color=GOOD if shutil_which("mangohud") else WARN,
        ).pack(anchor="w", padx=16, pady=(0, 12))
        capture = self.card(self.content, "Game capture and recording")
        capture.pack(fill="x", pady=8)
        obs_binary = shutil_which("obs") or shutil_which("obs-studio")
        self.label(
            capture,
            f"OBS Studio: {obs_binary or 'not installed'}",
            color=GOOD if obs_binary else WARN,
        ).pack(anchor="w", padx=16, pady=(0, 6))
        self.action_button(
            capture, "OPEN OBS STUDIO",
            self.launch_obs_studio,
        ).pack(anchor="w", padx=16, pady=(0, 8))
        self.label(
            capture,
            "OBS Studio is the Linux capture/recording integration. FLASH launches the installed OBS application; recording sources, encoder choice, streams and replay buffer are configured inside OBS. This is not a ShadowPlay implementation.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 12))

    def add_gaming_profile(self) -> None:
        if gaming_backend is None:
            messagebox.showwarning(APP_NAME, "The gaming profile backend is unavailable.")
            return
        selected = filedialog.askopenfilename(
            title="Select a game or application executable",
            filetypes=(("All executable files", "*"),),
        )
        if not selected:
            return
        suggested = Path(selected).name
        name = simpledialog.askstring(
            "New application profile", "Profile name:",
            initialvalue=suggested, parent=self,
        )
        if not name:
            return
        try:
            profile = gaming_backend.validate_profile(
                name, selected, "default", False, 0, True
            )
            if any(str(item["name"]).casefold() == profile["name"].casefold()
                   for item in self.gaming_profiles):
                raise ValueError("A profile with that name already exists.")
        except ValueError as exc:
            messagebox.showerror("Application profile", str(exc))
            return
        self.gaming_profiles.append(profile)
        if self.save_gaming_profile_document():
            self.gaming_profile_var.set(profile["name"])
            self.show_page("Graphics")

    def load_selected_gaming_profile(self) -> None:
        selected = self.gaming_profile_var.get()
        profile = next(
            (item for item in self.gaming_profiles if str(item["name"]) == selected),
            None,
        )
        if not profile:
            return
        self.gaming_gpu_var.set(str(profile.get("gpu", "default")))
        self.gaming_mangohud_var.set(bool(profile.get("mangohud", False)))
        self.gaming_shader_cache_var.set(bool(profile.get("shader_cache", True)))
        self.gaming_fps_var.set(str(profile.get("fps_limit", 0)))
        self.gaming_shader_cache_size_var.set(str(profile.get("shader_cache_max_size", "1G")))
        self.gaming_mesa_glthread_var.set(bool(profile.get("mesa_glthread", False)))
        self.gaming_upscaler_var.set(str(profile.get("upscaler", "off")))
        self.gaming_render_scale_var.set(str(profile.get("render_scale", 67)))
        self.gaming_upscaler_sharpness_var.set(str(profile.get("upscaler_sharpness", 5)))
        self.gaming_gamescope_scaler_var.set(str(profile.get("gamescope_scaler", "auto")))
        self.gaming_mangohud_vsync_var.set(str(profile.get("mangohud_vsync", "driver")))
        self.gaming_mangohud_gl_vsync_var.set(profile.get("mangohud_gl_vsync", "driver"))
        self.gaming_gamemode_var.set(bool(profile.get("gamemode", False)))
        self.gaming_vulkan_present_mode_var.set(str(profile.get("vulkan_present_mode", "driver")))
        self.gaming_vkbasalt_var.set(bool(profile.get("vkbasalt", False)))
        self.gaming_vkbasalt_cas_sharpness_var.set(
            str(profile.get("vkbasalt_cas_sharpness", 0.4))
        )
        vkbasalt_effects = set(profile.get("vkbasalt_effects", []))
        for effect, variable in self.gaming_vkbasalt_effects_vars.items():
            variable.set(effect in vkbasalt_effects)
        metrics = set(profile.get("overlay_metrics", DEFAULT_GAMING_OVERLAY_METRICS))
        for metric, variable in self.gaming_overlay_metrics_vars.items():
            variable.set(metric in metrics)
        if self.gaming_mangohud_vsync_display_var is not None:
            labels = {"driver": "Driver default", "adaptive": "Adaptive", "off": "Off",
                      "mailbox": "Mailbox", "on": "On"}
            self.gaming_mangohud_vsync_display_var.set(
                next((label for value, label in labels.items()
                      if value == self.gaming_mangohud_vsync_var.get()), "Driver default")
            )
        if self.gaming_mangohud_gl_vsync_display_var is not None:
            labels = {"driver": "Driver default", 0: "Off", 1: "Wait 1 VBlank",
                      2: "Wait 2 VBlanks", 3: "Wait 3 VBlanks", 4: "Wait 4 VBlanks"}
            self.gaming_mangohud_gl_vsync_display_var.set(
                next((label for value, label in labels.items()
                      if value == self.gaming_mangohud_gl_vsync_var.get()), "Driver default")
            )

    def save_selected_gaming_profile(self, *, show_message: bool = True) -> bool:
        selected = self.gaming_profile_var.get()
        index = next(
            (i for i, item in enumerate(self.gaming_profiles)
             if str(item["name"]) == selected),
            None,
        )
        if index is None or gaming_backend is None:
            if show_message:
                messagebox.showwarning(APP_NAME, "Select an application profile first.")
            return False
        current = self.gaming_profiles[index]
        try:
            fps_limit = int(self.gaming_fps_var.get().strip())
            profile = gaming_backend.validate_profile(
                str(current["name"]),
                str(current["executable"]),
                self.gaming_gpu_var.get(),
                self.gaming_mangohud_var.get(),
                fps_limit,
                self.gaming_shader_cache_var.get(),
                mesa_glthread=self.gaming_mesa_glthread_var.get(),
                shader_cache_max_size=self.gaming_shader_cache_size_var.get(),
                overlay_metrics=[
                    metric for metric, variable in self.gaming_overlay_metrics_vars.items()
                    if variable.get()
                ],
                mangohud_vsync=self.gaming_mangohud_vsync_var.get(),
                mangohud_gl_vsync=self.gaming_mangohud_gl_vsync_var.get(),
                upscaler=self.gaming_upscaler_var.get(),
                render_scale=int(self.gaming_render_scale_var.get().strip()),
                upscaler_sharpness=int(self.gaming_upscaler_sharpness_var.get().strip()),
                gamescope_scaler=self.gaming_gamescope_scaler_var.get(),
                gamemode=self.gaming_gamemode_var.get(),
                vulkan_present_mode=self.gaming_vulkan_present_mode_var.get(),
                vkbasalt=self.gaming_vkbasalt_var.get(),
                vkbasalt_effects=[
                    effect for effect, variable in self.gaming_vkbasalt_effects_vars.items()
                    if variable.get()
                ],
                vkbasalt_cas_sharpness=float(self.gaming_vkbasalt_cas_sharpness_var.get().strip()),
            )
        except (ValueError, AttributeError) as exc:
            if show_message:
                messagebox.showerror("Gaming profile", str(exc))
            return False
        self.gaming_profiles[index] = profile
        if not self.save_gaming_profile_document():
            return False
        if show_message:
            messagebox.showinfo("Gaming profile", f"Saved settings for {profile['name']}.")
        return True

    def launch_gaming_profile(self) -> None:
        if not self.save_selected_gaming_profile(show_message=False):
            messagebox.showwarning(APP_NAME, "Select and save a valid application profile before launching it.")
            return
        selected = self.gaming_profile_var.get()
        profile = next(
            (item for item in self.gaming_profiles if str(item["name"]) == selected),
            None,
        )
        if profile is None or gaming_backend is None:
            return
        try:
            vkbasalt_config_path = None
            vkbasalt_manifest_path = None
            if profile.get("vkbasalt"):
                vkbasalt_manifest_path = gaming_backend.find_vkbasalt_layer_manifest()
                if vkbasalt_manifest_path is None:
                    raise FileNotFoundError(
                        "The vkBasalt Vulkan layer is not installed. Install it with: sudo apt install vkbasalt"
                    )
                profile_id = hashlib.sha256(str(profile["name"]).encode("utf-8")).hexdigest()[:16]
                vkbasalt_config_path = self.config_dir / "vkbasalt-profiles" / f"{profile_id}.conf"
                gaming_backend.write_vkbasalt_config(profile, vkbasalt_config_path)
            command, environment = gaming_backend.build_launch_spec(
                profile, os.environ,
                mangohud_path=shutil_which("mangohud"),
                gamescope_path=shutil_which("gamescope"),
                output_resolution=(self.winfo_screenwidth(), self.winfo_screenheight()),
                gamemoderun_path=shutil_which("gamemoderun"),
                vkbasalt_config_path=str(vkbasalt_config_path) if vkbasalt_config_path else None,
                vkbasalt_manifest_path=str(vkbasalt_manifest_path) if vkbasalt_manifest_path else None,
            )
            executable = Path(str(profile["executable"]))
            subprocess.Popen(
                command, cwd=str(executable.parent), env=environment,
                stdin=subprocess.DEVNULL, shell=False, close_fds=True,
                start_new_session=True,
            )
        except (OSError, ValueError, FileNotFoundError) as exc:
            messagebox.showerror("Launch application", str(exc))
            return
        upscaler = str(profile.get("upscaler", "off"))
        if upscaler.startswith("native-"):
            native_name = {"native-dlss": "DLSS", "native-fsr": "FSR", "native-xess": "XeSS"}.get(
                upscaler, "native upscaling"
            )
            detail = (
                f"Started {profile['name']}. FLASH did not force {native_name}; "
                f"enable it in the game's graphics settings if the game and GPU support it."
            )
        elif upscaler.startswith("gamescope-"):
            detail = (
                f"Started {profile['name']} inside Gamescope using "
                f"{'FSR 1' if upscaler == 'gamescope-fsr' else 'NIS'} spatial upscaling."
            )
        else:
            detail = f"Started {profile['name']} with its saved per-application environment profile."
        messagebox.showinfo("Application launched", detail)

    def launch_obs_studio(self) -> None:
        executable = shutil_which("obs") or shutil_which("obs-studio")
        if not executable:
            messagebox.showwarning(
                "OBS Studio",
                "OBS Studio is not installed. On Kali/Debian, install it with: sudo apt install obs-studio",
            )
            return
        try:
            subprocess.Popen(
                [executable],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                close_fds=True,
                start_new_session=True,
            )
        except OSError as exc:
            messagebox.showerror("OBS Studio", f"Could not launch OBS Studio: {exc}")

    def remove_gaming_profile(self) -> None:
        selected = self.gaming_profile_var.get()
        index = next(
            (i for i, item in enumerate(self.gaming_profiles)
             if str(item["name"]) == selected),
            None,
        )
        if index is None:
            messagebox.showwarning(APP_NAME, "Select an application profile to remove.")
            return
        if not messagebox.askyesno(
            "Remove application profile",
            f"Remove the saved profile '{selected}'? The application itself will not be deleted.",
            parent=self,
        ):
            return
        self.gaming_profiles.pop(index)
        if self.save_gaming_profile_document():
            self.gaming_profile_var.set("")
            self.show_page("Graphics")

    def build_memory_controls(self, parent: tk.Widget) -> None:
        card = self.card(parent, "GPU memory • dedicated segment size • shared system memory")
        card.pack(fill="x", pady=10)
        if memory_backend is None:
            self.label(
                card, "GPU memory backend is unavailable. Re-run the FLASH installer to restore it.",
                color=WARN,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return
        try:
            report = memory_backend.collect_gpu_memory()
        except Exception as exc:
            self.label(
                card, f"Kernel memory accounting could not be read: {exc}",
                color=WARN, wraplength=850,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return
        devices = report.get("devices", [])
        if not devices:
            self.label(
                card, "No DRM GPU memory devices were found under /sys/class/drm.",
                color=MUTED,
            ).pack(anchor="w", padx=16, pady=(0, 14))
            return
        for device in devices:
            memory = device.get("memory", {})
            fields = (
                ("Physical VRAM total", "vram_total_bytes"),
                ("Physical VRAM used", "vram_used_bytes"),
                ("Visible VRAM total", "visible_vram_total_bytes"),
                ("Visible VRAM used", "visible_vram_used_bytes"),
                ("GTT / shared graphics memory total", "gtt_total_bytes"),
                ("GTT / shared graphics memory used", "gtt_used_bytes"),
            )
            lines = [
                f"{device.get('card')} • {device.get('vendor')}:{device.get('device_id')} • driver {device.get('driver')}",
            ]
            for label, key in fields:
                value = memory.get(key)
                if value is not None:
                    lines.append(f"{label}: {memory_backend.format_bytes(int(value))}")
            stolen = device.get("stolen_memory_ranges", [])
            if stolen:
                lines.append(
                    "Firmware-reserved Graphics Stolen Memory: " +
                    ", ".join(memory_backend.format_bytes(int(item["size_bytes"])) for item in stolen)
                )
            elif str(device.get("vendor", "")).casefold() == "0x8086":
                lines.append("Firmware-reserved Graphics Stolen Memory: not exposed by the running kernel")
            for line in lines:
                self.label(card, line, color=TEXT if line.startswith(str(device.get("card"))) else MUTED,
                           wraplength=850).pack(anchor="w", padx=16, pady=3)

        intel = next(
            (item for item in devices if str(item.get("vendor", "")).casefold() == "0x8086"),
            None,
        )
        if intel and intel.get("dedicated_segment_size"):
            detail = intel["dedicated_segment_size"]
            self.label(
                card,
                "DedicatedSegmentSize: not a writable Linux hardware setting. " + str(detail["explanation"]),
                color=WARN, wraplength=860,
            ).pack(anchor="w", padx=16, pady=(8, 12))
        else:
            self.label(
                card,
                "GTT/shared graphics memory is not the same as physically dedicated VRAM. Capacity values are shown only when the kernel exports them.",
                color=MUTED, wraplength=860,
            ).pack(anchor="w", padx=16, pady=(8, 12))

    def build_video(self) -> None:
        assert self.content is not None
        intro = self.card(self.content, "Video profiles")
        intro.pack(fill="x", pady=(0, 12))
        self.label(
            intro,
            "Picture controls and post-processing are saved as an MPV application profile. They affect MPV playback only; Linux does not expose every Intel Windows video enhancement as a universal system-wide control.",
            color=MUTED, wraplength=900,
        ).pack(fill="x", padx=16, pady=(0, 14))

        presets = self.card(self.content, "Video picture presets")
        presets.pack(fill="x", pady=8)
        preset_row = tk.Frame(presets, bg=PANEL)
        preset_row.pack(fill="x", padx=16, pady=(0, 14))
        ttk.Combobox(
            preset_row, textvariable=self.video_profile_var,
            values=["Standard", "Cinema", "Vivid", "Low-light", "Natural"],
            state="readonly", width=20,
        ).pack(side="left", padx=(0, 8))
        self.action_button(
            preset_row, "LOAD PRESET", self.apply_video_preset, primary=True,
        ).pack(side="left")

        card = self.card(self.content, "Video color correction")
        card.pack(fill="x", pady=8)
        ttk.Checkbutton(
            card, text="Enable video color correction", variable=self.video_enabled,
        ).pack(anchor="w", padx=16, pady=8)
        for key, title, low, high, res in (
            ("brightness", "Brightness", -100, 100, 1),
            ("contrast", "Contrast", -100, 100, 1),
            ("hue", "Hue", -180, 180, 1),
            ("saturation", "Saturation", -100, 100, 1),
            ("gamma", "Gamma", -100, 100, 1),
        ):
            self._add_slider(card, title, key, low, high, res, self.video)

        sharp = self.card(self.content, "Detail and sharpness")
        sharp.pack(fill="x", pady=8)
        ttk.Checkbutton(
            sharp, text="Enable sharpness filter", variable=self.sharp_enabled,
        ).pack(anchor="w", padx=16, pady=6)
        self._add_slider(sharp, "Sharpness strength", "sharpness", 0, 5, 0.1, self.video)

        cleanup = self.card(self.content, "Video cleanup and motion")
        cleanup.pack(fill="x", pady=8)
        ttk.Checkbutton(
            cleanup, text="Enable deinterlacing (MPV)", variable=self.deinterlace_enabled,
        ).pack(anchor="w", padx=16, pady=5)
        ttk.Checkbutton(
            cleanup, text="Enable debanding (reduce color banding)", variable=self.deband_enabled,
        ).pack(anchor="w", padx=16, pady=5)
        ttk.Checkbutton(
            cleanup, text="Enable noise reduction (HQDN3D)", variable=self.denoise_enabled,
        ).pack(anchor="w", padx=16, pady=5)
        self._add_slider(cleanup, "Noise reduction strength", "denoise", 0, 5, 0.1, self.video)

        hardware = self.card(self.content, "Hardware decoding and motion")
        hardware.pack(fill="x", pady=8)
        ttk.Checkbutton(
            hardware,
            text="Enable hardware decoding (MPV hwdec=auto-safe)",
            variable=self.hwdec_enabled,
        ).pack(anchor="w", padx=16, pady=6)
        ttk.Checkbutton(
            hardware,
            text="Enable display-resample interpolation (MPV)",
            variable=self.interpolation_enabled,
        ).pack(anchor="w", padx=16, pady=6)
        self.label(
            hardware,
            "Hardware decoding uses the codec path exposed by MPV/FFmpeg and the installed VA-API or Vulkan driver. Interpolation is a playback timing option; it cannot increase the physical panel refresh rate.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 14))

        quality = self.card(self.content, "Scaling and HDR tone mapping")
        quality.pack(fill="x", pady=8)
        line = tk.Frame(quality, bg=PANEL)
        line.pack(fill="x", padx=16, pady=(0, 8))
        self.label(line, "Scaling filter", color=MUTED).grid(row=0, column=0, sticky="w", padx=(0, 24))
        self.label(line, "HDR tone mapping", color=MUTED).grid(row=0, column=1, sticky="w")
        ttk.Combobox(
            line, textvariable=self.video_scaler_var,
            values=["Bilinear", "Bicubic", "Lanczos", "EWA Lanczos Sharp"],
            state="readonly", width=20,
        ).grid(row=1, column=0, sticky="w", pady=(5, 8), padx=(0, 24))
        ttk.Combobox(
            line, textvariable=self.video_tone_map_var,
            values=["Auto", "Clip", "Mobius", "Reinhard", "BT.2390", "BT.2446A"],
            state="readonly", width=20,
        ).grid(row=1, column=1, sticky="w", pady=(5, 8))
        self.label(line, "HDR output hint", color=MUTED).grid(row=0, column=2, sticky="w", padx=(18, 0))
        ttk.Combobox(
            line, textvariable=self.video_hdr_mode_var,
            values=["Off", "Automatic (Wayland)", "Source (static)", "Source (dynamic)"],
            state="readonly", width=24,
        ).grid(row=1, column=2, sticky="w", pady=(5, 8), padx=(18, 0))
        self.label(
            quality,
            "These settings are passed to MPV and depend on its build, FFmpeg filters and video output. Hardware acceleration is still controlled by the active VA-API/Vulkan driver path. HDR hints are playback-only; they do not enable HDR system-wide and are not full HDR10+ metadata passthrough.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 14))

        skin = self.card(self.content, "Vendor-specific enhancements")
        skin.pack(fill="x", pady=8)
        tk.Checkbutton(
            skin, text="Intel skin-tone enhancement (not exposed by standard Linux drivers)",
            variable=self.skin_enabled, state="disabled", bg=PANEL, fg=MUTED,
            selectcolor=PANEL_ALT, activebackground=PANEL,
            disabledforeground=MUTED,
        ).pack(anchor="w", padx=16, pady=(6, 8))
        self.label(
            skin,
            "Intel Windows ProcAmp features and OEM skin-tone processing cannot be assumed to exist in i915/xe. FLASH does not imitate them with an unrelated filter.",
            color=WARN, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 14))

        row = tk.Frame(self.content, bg=BG)
        row.pack(fill="x", pady=10)
        self.action_button(
            row, "SAVE MPV VIDEO PROFILE", self.save_video_profile, primary=True,
        ).pack(side="left")
        self.action_button(row, "COPY MPV COMMAND", self.copy_mpv_command).pack(side="left", padx=8)

    def apply_video_preset(self) -> None:
        presets = {
            "Standard": {"brightness": 0.0, "contrast": 0.0, "hue": 0.0, "saturation": 0.0, "gamma": 0.0},
            "Cinema": {"brightness": 2.0, "contrast": 5.0, "hue": 0.0, "saturation": 5.0, "gamma": 0.0},
            "Vivid": {"brightness": 0.0, "contrast": 12.0, "hue": 0.0, "saturation": 20.0, "gamma": 0.0},
            "Low-light": {"brightness": 12.0, "contrast": -5.0, "hue": 0.0, "saturation": -5.0, "gamma": -5.0},
            "Natural": {"brightness": 0.0, "contrast": 0.0, "hue": 0.0, "saturation": -8.0, "gamma": 0.0},
        }
        selected = presets.get(self.video_profile_var.get())
        if selected is None:
            return
        self.video.update(selected)
        self.show_page("Video")

    def save_video_profile(self) -> None:
        self.video_dir.mkdir(parents=True, exist_ok=True)
        config = self.video_dir / "mpv.conf"
        old = config.read_text(encoding="utf-8") if config.exists() else ""
        if START_MARK in old and END_MARK in old:
            start = old.index(START_MARK)
            end = old.index(END_MARK, start) + len(END_MARK)
            old = (old[:start] + old[end:]).strip()

        values = {
            key: self.video[key] if self.video_enabled.get() else 0.0
            for key in ("brightness", "contrast", "hue", "saturation", "gamma")
        }
        scaler = {
            "Bilinear": "bilinear",
            "Bicubic": "bicubic",
            "Lanczos": "lanczos",
            "EWA Lanczos Sharp": "ewa_lanczossharp",
        }.get(self.video_scaler_var.get(), "lanczos")
        lines = [
            START_MARK, "[flash-igcc-video]",
            *(f"{key}={value:g}" for key, value in values.items()),
            f"deinterlace={'yes' if self.deinterlace_enabled.get() else 'no'}",
            f"deband={'yes' if self.deband_enabled.get() else 'no'}",
            "deband-iterations=2",
            "deband-threshold=48",
            f"scale={scaler}",
            f"cscale={scaler}",
            f"tone-mapping={self.video_tone_map_var.get().lower()}",
            f"hwdec={'auto-safe' if self.hwdec_enabled.get() else 'no'}",
            f"video-sync={'display-resample' if self.interpolation_enabled.get() else 'audio'}",
            f"interpolation={'yes' if self.interpolation_enabled.get() else 'no'}",
        ]
        hdr_hint_modes = {
            "Off": "",
            "Automatic (Wayland)": "auto",
            "Source (static)": "source",
            "Source (dynamic)": "source-dynamic",
        }
        hdr_hint_mode = hdr_hint_modes.get(self.video_hdr_mode_var.get(), "")
        if hdr_hint_mode and self.is_wayland_session():
            lines.extend([
                "target-colorspace-hint=yes",
                f"target-colorspace-hint-mode={hdr_hint_mode}",
            ])
        filters: list[str] = []
        if self.denoise_enabled.get() and self.video["denoise"] > 0:
            denoise = self.video["denoise"]
            filters.append(f"hqdn3d={denoise:g}:{denoise:g}:{denoise * 2:g}:{denoise * 2:g}")
        if self.sharp_enabled.get() and self.video["sharpness"] > 0:
            strength = self.video["sharpness"] / 5.0
            filters.append(f"unsharp=5:5:{strength:.2f}")
        if filters:
            lines.append("vf=lavfi=[" + ",".join(filters) + "]")
        lines.append(END_MARK)
        final = (old.rstrip() + "\n\n" if old.strip() else "") + "\n".join(lines) + "\n"
        tmp = config.with_name(config.name + ".flash-tmp")
        tmp.write_text(final, encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(config)
        messagebox.showinfo(
            "MPV profile saved",
            f"Saved optional profile to:\\n{config}\\n\\nUse it with:\\nmpv --profile=flash-igcc-video video.mp4",
        )

    def copy_mpv_command(self) -> None:
        self.clipboard_clear()
        self.clipboard_append("mpv --profile=flash-igcc-video")
        messagebox.showinfo("MPV command", "Copied: mpv --profile=flash-igcc-video")

    def build_system(self) -> None:
        assert self.content is not None
        inventory_card = self.card(self.content, "Root hardware & operating-system inventory")
        inventory_card.pack(fill="x", pady=10)
        self.label(
            inventory_card,
            "Read a detailed hardware and OS report through the fixed root-owned FLASH helper. "
            "This is read-only: it does not change devices, drivers, firmware, kernel settings or files. "
            "The report redacts common serial numbers, UUIDs, asset tags and MAC addresses. "
            "Sources include lshw, lspci, lsusb, lsblk, lscpu, dmidecode and systemd.",
            color=MUTED, wraplength=850,
        ).pack(anchor="w", padx=16, pady=(0, 10))
        self.action_button(
            inventory_card, "READ HARDWARE INVENTORY (ROOT)",
            self.request_system_inventory, primary=True,
        ).pack(anchor="w", padx=16, pady=(0, 14))

        card = self.card(self.content, "Graphics hardware")
        card.pack(fill="x", pady=10)
        for item in self.detect_gpu():
            self.label(card, item).pack(anchor="w", padx=16, pady=5)
        details = self.card(self.content, "Driver stack")
        details.pack(fill="x", pady=10)
        driver_versions = []
        for module in ("i915", "xe"):
            result = run(["modinfo", "-F", "version", module])
            if result.returncode == 0 and result.stdout.strip():
                driver_versions.append(f"{module}: {result.stdout.strip()}")
        for text in (f"Kernel: {platform.release()}",
                     f"Session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}",
                     f"OpenGL: {self.command_version(['glxinfo', '-B'])}",
                     f"Vulkan: {self.command_version(['vulkaninfo', '--summary'])}",
                     f"VA-API: {self.command_version(['vainfo'])}",
                     f"MangoHud: {shutil_which('mangohud') or 'not installed'}",
                     f"DDC/CI: {shutil_which('ddcutil') or 'not installed'}",
                     f"Color management: {shutil_which('colormgr') or 'not installed'}",
                     *(driver_versions or ["Kernel module version: unavailable"])):
            self.label(details, text, color=MUTED, wraplength=850).pack(anchor="w", padx=16, pady=4)

    def request_system_inventory(self) -> None:
        helper = SYSTEM_KERNEL_HELPER
        try:
            if helper.is_symlink() or not helper.is_file():
                raise OSError("the fixed root helper is missing or is a symbolic link")
            helper_stat = helper.stat()
            parent_stat = helper.parent.stat()
            unsafe_bits = stat.S_IWGRP | stat.S_IWOTH
            if (
                helper_stat.st_uid != 0
                or helper_stat.st_mode & unsafe_bits
                or not helper_stat.st_mode & stat.S_IXUSR
                or parent_stat.st_uid != 0
                or parent_stat.st_mode & unsafe_bits
            ):
                raise OSError("the helper or its parent directory is not root-owned and protected")
        except OSError as exc:
            messagebox.showerror(
                "Hardware inventory",
                f"Safe root inventory helper unavailable: {exc}. Re-run the FLASH installer.",
            )
            return

        if os.geteuid() == 0:
            command = [str(helper), "inventory"]
        else:
            pkexec = shutil_which("pkexec")
            if not pkexec:
                messagebox.showerror(
                    "Hardware inventory",
                    "PolicyKit pkexec is unavailable. Re-run the FLASH installer.",
                )
                return
            command = [pkexec, str(helper), "inventory"]

        result = run(command, timeout=90)
        if result.returncode != 0:
            messagebox.showerror(
                "Hardware inventory",
                result.stderr.strip() or "The privileged inventory operation did not complete.",
            )
            return
        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError:
            messagebox.showerror(
                "Hardware inventory",
                "The root helper returned an invalid inventory document.",
            )
            return

        rendered = json.dumps(report, indent=2, sort_keys=True)
        window = tk.Toplevel(self)
        window.title("FLASH • Hardware and OS inventory")
        window.geometry("1040x760")
        window.configure(bg=BG)
        body = tk.Frame(window, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)
        text_area = tk.Text(
            body, wrap="none", bg="#041321", fg=TEXT,
            insertbackground=TEXT, font=("monospace", 9),
            relief="flat", padx=10, pady=10,
        )
        vertical = ttk.Scrollbar(body, orient="vertical", command=text_area.yview)
        horizontal = ttk.Scrollbar(body, orient="horizontal", command=text_area.xview)
        text_area.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        text_area.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        text_area.insert("1.0", rendered)
        text_area.configure(state="disabled")
        footer = tk.Frame(window, bg=BG)
        footer.pack(fill="x", padx=12, pady=(0, 12))
        self.action_button(
            footer, "COPY REPORT",
            lambda: (self.clipboard_clear(), self.clipboard_append(rendered)),
        ).pack(side="left")
        self.label(
            footer, "Read-only report • identifiers redacted • not saved automatically",
            color=MUTED,
        ).pack(side="right")

    @staticmethod
    def command_version(command: list[str]) -> str:
        result = run(command, timeout=8)
        if result.returncode != 0:
            return "not installed / unavailable"
        lines = [line.strip() for line in (result.stdout + result.stderr).splitlines() if line.strip()]
        return " | ".join(lines[:2])[:220] if lines else "available"

    def build_support(self) -> None:
        assert self.content is not None
        card = self.card(self.content, "Diagnostics and recovery")
        card.pack(fill="x", pady=12)
        self.label(card, "Create a local diagnostic report containing GPU, kernel, session, display mode and connector-property information. The report stays on this computer.",
                   color=MUTED, wraplength=850).pack(fill="x", padx=16, pady=(0, 12))
        self.action_button(card, "GENERATE DIAGNOSTICS", self.generate_diagnostics,
                           primary=True).pack(anchor="w", padx=16, pady=(0, 12))
        self.action_button(card, "RESTORE ORIGINAL COLOR SETTINGS",
                           self.restore_colors).pack(anchor="w", padx=16, pady=(0, 16))

    def generate_diagnostics(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        lines = [
            "FLASH Intel Control Center diagnostics",
            f"Kernel: {platform.release()}",
            f"Session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}",
            f"Wayland: {os.environ.get('WAYLAND_DISPLAY', 'not set')}",
            f"GPU: {'; '.join(self.detect_gpu())}",
            "",
            "$ xrandr --query",
            run(["xrandr", "--query"]).stdout,
            "",
            "$ xrandr --prop",
            run(["xrandr", "--prop"]).stdout,
            "",
            "$ lspci -nnk",
            run(["lspci", "-nnk"]).stdout,
        ]
        path = self.state_dir / "diagnostics.txt"
        path.write_text("\n".join(lines), encoding="utf-8")
        messagebox.showinfo("Diagnostics saved", str(path))

    def restore_colors(self) -> None:
        if not messagebox.askyesno("Restore colors", "Reset FLASH global display color adjustments to neutral values?"):
            return
        result = self.cli_run(["reset"])
        if result.returncode == 0:
            self.color = dict(NEUTRAL_COLOR)
            messagebox.showinfo("Restore", "Neutral display color settings applied.")
            self.show_page("Display")
        else:
            messagebox.showerror("Restore failed", (result.stderr or result.stdout).strip())

    def build_preferences(self) -> None:
        assert self.content is not None
        card = self.card(self.content, "Startup and persistence")
        card.pack(fill="x", pady=12)
        autostart = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "autostart/flash-intel-color.desktop"
        self.label(
            card,
            "ENABLE ALL RESTORE installs the X11 login restore and a root-owned boot service. Display modes/custom timings, rotation/transform and saved connector signals are restored first; global/per-output gamma and color profiles follow; X11 CTM hue/saturation/white-point adjustments are restored last. Intel i915/Xe frequency limits and physical panel backlight are restored at boot using PCI identity and bounded driver interfaces.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 12))
        self.action_button(card, "ENABLE ALL RESTORE",
                           lambda: self.set_autostart(True), primary=True).pack(anchor="w", padx=16, pady=5)
        self.action_button(card, "DISABLE ALL RESTORE",
                           lambda: self.set_autostart(False)).pack(anchor="w", padx=16, pady=5)
        state = "enabled" if autostart.exists() else "disabled"
        hardware_state = "saved" if self.hardware_settings_file.is_file() else "no extra hardware profile yet"
        self.label(
            card, f"Login restore: {state}  •  boot hardware profile: {hardware_state}",
            color=GOOD if autostart.exists() else MUTED,
        ).pack(anchor="w", padx=16, pady=(8, 14))
        note = self.card(self.content, "Profiles and platform ownership")
        note.pack(fill="x", pady=10)
        self.label(
            note,
            "Global and per-monitor display/color profiles are stored in ~/.config/flash-intel-color. ICC defaults are retained by colord; MPV video profiles are stored in ~/.config/mpv/mpv.conf and apply when MPV is launched; gaming profiles remain in FLASH's gaming-profiles.json. External DDC/CI controls are retained by monitor firmware when the monitor supports persistent storage. Physical display modes and color management on Wayland remain owned by the active compositor; FLASH never forces XRandR or direct KMS changes over it.",
            color=MUTED, wraplength=850,
        ).pack(fill="x", padx=16, pady=(0, 14))

    def set_autostart(self, enabled: bool) -> None:
        result = self.cli_run(["autostart", "enable" if enabled else "disable"])
        if result.returncode == 0:
            messagebox.showinfo("Preferences", "Login restore updated.")
            self.show_page("Preferences")
        else:
            messagebox.showerror("Preferences", (result.stderr or result.stdout).strip())

    def cli_run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return run([self.cli, *args], timeout=35)

def shutil_which(program: str) -> str | None:
    from shutil import which
    return which(program)


def _startup_log_path() -> Path:
    state_home = Path(
        os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))
    ).expanduser()
    return state_home / "flash-intel-color" / "startup.log"


def _log_startup_event(message: str) -> Path | None:
    """Append a small startup event to a private, symlink-safe diagnostic log."""
    try:
        log_path = _startup_log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(log_path.parent, 0o700)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(log_path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S%z')}] {message}\n")
        return log_path
    except OSError:
        return None


def _log_startup_failure(
    exc: BaseException, traceback_obj: object | None = None
) -> Path | None:
    """Write a private traceback without exposing environment variables or secrets."""
    state_home = Path(
        os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))
    ).expanduser()
    log_dir = state_home / "flash-intel-color"
    log_path = log_dir / "startup.log"
    try:
        log_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(log_path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S%z')}] GUI startup failure\n")
            traceback.print_exception(
                type(exc), exc,
                traceback_obj if traceback_obj is not None else exc.__traceback__,
                file=stream,
            )
        return log_path
    except OSError:
        return None


def run_startup_smoke_test(app: ControlCenter) -> None:
    """Map the Tk window, dispatch real events, and build every primary page."""
    pages = (
        "Home", "Auto-Tune", "Graphics", "GPU Control", "Display",
        "Video", "Performance", "System", "Support", "Preferences",
    )
    try:
        app.deiconify()
        app.update_idletasks()
        app.update()
        if not app.winfo_viewable():
            raise RuntimeError("Tk created the window but the window manager did not map it.")
        for page in pages:
            app.show_page(page)
            app.update_idletasks()
            app.update()
            if page in app.page_errors:
                raise RuntimeError(f"{page} page failed to render: {app.page_errors[page]}")
        _log_startup_event("Startup smoke test passed: window mapped and all ten pages rendered")
    finally:
        app.destroy()


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--cli", required=True, help="Path to installed flash-intel-color.sh")
    parser.add_argument(
        "--smoke-test", action="store_true", help=argparse.SUPPRESS,
    )
    args = parser.parse_args()
    cli_path = Path(args.cli).expanduser()
    if not cli_path.is_file():
        print(f"FLASH CLI not found: {cli_path}", file=sys.stderr)
        return 2
    try:
        if not args.smoke_test and not os.environ.get("DISPLAY"):
            if os.environ.get("WAYLAND_DISPLAY"):
                raise tk.TclError(
                    "Tkinter needs an X11/XWayland DISPLAY. This Wayland session does not expose DISPLAY; "
                    "enable XWayland or use an X11 desktop session."
                )
            raise tk.TclError(
                "No DISPLAY was inherited by FLASH. Launch the control center from your logged-in graphical desktop, "
                "not from a text console or an unrelated root session."
            )
        _log_startup_event(
            f"Launch requested (cli_exists={cli_path.is_file()}, DISPLAY_present={bool(os.environ.get('DISPLAY'))}, "
            f"WAYLAND_present={bool(os.environ.get('WAYLAND_DISPLAY'))})"
        )
        app = ControlCenter(str(cli_path), smoke_test=args.smoke_test)
        if args.smoke_test:
            run_startup_smoke_test(app)
        else:
            app.mainloop()
            _log_startup_event("Tk mainloop exited normally")
    except tk.TclError as exc:
        log_path = _log_startup_failure(exc)
        _log_startup_event(f"Tk startup failed: {exc}")
        print(f"Cannot start the graphical interface: {exc}", file=sys.stderr)
        if log_path:
            print(f"Startup details: {log_path}", file=sys.stderr)
        return 1
    except Exception as exc:
        log_path = _log_startup_failure(exc)
        _log_startup_event(f"Application startup failed: {type(exc).__name__}: {exc}")
        print(f"FLASH Intel Graphics Control Center failed during startup: {exc}", file=sys.stderr)
        if log_path:
            print(f"Startup details: {log_path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
