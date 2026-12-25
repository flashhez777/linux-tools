#!/usr/bin/env python3
"""FLASH Kali System Tuner.

A conservative user-facing orchestrator for Kali/Debian systems. CPU governor,
EPP, swap policy, thermal decisions and RAM/VRAM-aware concurrency are delegated
to the repository's existing flash-performance-tuner.py. This tool adds read-only
system diagnostics, optional weekly SSD trim enablement, and an isolated low-effect
Picom profile for suckless dwm. It never rewrites DWM source/configuration files.

Run as the logged-in desktop user, NOT with sudo.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.4.0"
INSTALL_ID = "FLASH_KALI_SYSTEM_TUNER_V1"
SCRIPT_DIR = Path(__file__).resolve().parent
CPU_TUNER = SCRIPT_DIR / "flash-performance-tuner.py"
UNIFIED_PERFORMANCE_TUNER = Path("/usr/local/bin/flash-performance-tuner")
HARDWARE_SCHEDULER = Path("/usr/local/bin/flash-hardware-scheduler")
CPU_ENGINE = Path("/usr/local/bin/flash-cpu-engine")
PROCESS_DIRECTOR = Path("/usr/local/bin/flash-process-director")
LINUX_RUNTIME = Path("/usr/local/bin/flash-linux-runtime.py")
OS_HARDWARE_TUNER = Path("/usr/local/sbin/flash-os-hardware-tuner")
CONFIG_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
STATE_ROOT = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
FLASH_CONFIG_DIR = CONFIG_ROOT / "flash-kali-system-tuner"
PICOM_CONFIG = FLASH_CONFIG_DIR / "picom-dwm.conf"
PID_STATE = STATE_ROOT / "flash-kali-system-tuner" / "picom.pid.json"
TRIM_STATE = STATE_ROOT / "flash-kali-system-tuner" / "trim-state.json"
SYSTEM_HARDWARE_STATE = Path("/var/lib/flash-kali-system-tuner/hardware-state.json")
SYSFS_ROOT = Path("/sys")
COMPOSITORS = ("picom", "compton", "xcompmgr", "compiz")
DAEMON_STOP = False


def run(command: Sequence[str], timeout: float = 5.0) -> subprocess.CompletedProcess[str] | None:
    """Run a fixed argv safely; never invoke a shell."""
    try:
        return subprocess.run(
            list(command), capture_output=True, text=True, timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def run_integrated_tool(executable: Path, arguments: Sequence[str], label: str) -> int:
    """Delegate to a separately installed FLASH component without shell parsing."""
    if not executable.is_file() or not os.access(executable, os.X_OK):
        print(f"{label} is unavailable. Run the combined FLASH performance-tuner installer.", file=sys.stderr)
        return 127
    try:
        completed = subprocess.run([str(executable), *list(arguments)], check=False)
        return int(completed.returncode)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"{label} could not start: {exc}", file=sys.stderr)
        return 126


def run_os_hardware_tool(arguments: Sequence[str], label: str = "FLASH OS Hardware Tuner") -> int:
    """Delegate fixed full-OS inventory/profile actions to the root-owned controller."""
    candidates = (
        shutil.which("flash-os-hardware-tuner"),
        str(Path.home() / ".local/bin/flash-os-hardware-tuner"),
        str(OS_HARDWARE_TUNER),
    )
    executable = next((item for item in candidates if item and Path(item).is_file() and os.access(item, os.X_OK)), None)
    if executable is None:
        print(f"{label} is unavailable. Reinstall the combined FLASH Kali System Tuner.", file=sys.stderr)
        return 127
    result = run([executable, *list(arguments)], timeout=90)
    if result is None:
        print(f"{label} timed out or could not start.", file=sys.stderr)
        return 2
    output = (result.stdout or "").strip()
    error = (result.stderr or "").strip()
    if output:
        print(output)
    if error:
        print(error, file=sys.stderr)
    return int(result.returncode)


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return default


def is_service_active(service: str) -> bool:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return False
    result = run([systemctl, "is-active", "--quiet", service], timeout=3)
    return result is not None and result.returncode == 0


def service_state(service: str) -> tuple[str, str]:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return "unavailable", "unavailable"
    active = run([systemctl, "is-active", service], timeout=3)
    enabled = run([systemctl, "is-enabled", service], timeout=3)
    return (
        (active.stdout.strip() if active else "unknown"),
        (enabled.stdout.strip() if enabled else "unknown"),
    )

def user_service_state(service: str) -> tuple[str, str]:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return "unavailable", "unavailable"
    active = run([systemctl, "--user", "is-active", service], timeout=3)
    enabled = run([systemctl, "--user", "is-enabled", service], timeout=3)
    return (
        (active.stdout.strip() if active else "unknown"),
        (enabled.stdout.strip() if enabled else "unknown"),
    )


def detect_window_manager() -> str:
    """Return the active WM name where detectable; do not infer from DE alone."""
    wmctrl = shutil.which("wmctrl")
    if wmctrl:
        result = run([wmctrl, "-m"], timeout=3)
        if result and result.returncode == 0:
            match = re.search(r"(?im)^Name:\s*(.+?)\s*$", result.stdout)
            if match:
                return match.group(1).strip().lower()
    pgrep = shutil.which("pgrep")
    if pgrep:
        for name in ("dwm", "xfwm4", "kwin_x11", "openbox", "i3", "bspwm", "awesome"):
            result = run([pgrep, "-u", str(os.geteuid()), "-x", name], timeout=2)
            if result and result.returncode == 0:
                return name
    return "unknown"


def detect_compositors() -> list[str]:
    """List known compositor processes; an unknown compositor is never killed."""
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return []
    found: list[str] = []
    for name in COMPOSITORS:
        result = run([pgrep, "-x", name], timeout=2)
        if result and result.returncode == 0:
            found.append(name)
    return found


def detect_dwm(wm_name: str | None = None) -> bool:
    name = (wm_name if wm_name is not None else detect_window_manager()).strip().lower()
    return name == "dwm" or name.endswith("/dwm")


def import_dwm_session_environment(proc_root: Path = Path("/proc")) -> bool:
    """Import display/session variables from this user's live DWM process."""
    pgrep = shutil.which("pgrep")
    if not pgrep:
        return bool(os.environ.get("DISPLAY"))
    result = run([pgrep, "-u", str(os.geteuid()), "-x", "dwm"], timeout=2)
    if result is None or result.returncode != 0:
        return bool(os.environ.get("DISPLAY"))
    allowed = {"DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "XDG_SESSION_TYPE"}
    for raw_pid in result.stdout.split():
        if not raw_pid.isdigit():
            continue
        process_dir = proc_root / raw_pid
        status = read_text(process_dir / "status")
        uid_match = re.search(r"(?m)^Uid:\s+\d+\s+(\d+)", status)
        if not uid_match or int(uid_match.group(1)) != os.geteuid():
            continue
        try:
            entries = (process_dir / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        imported: dict[str, str] = {}
        for entry in entries:
            key, separator, value = entry.partition(b"=")
            if not separator:
                continue
            try:
                name, text_value = key.decode("utf-8"), value.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if name in allowed and text_value:
                imported[name] = text_value
        if imported.get("DISPLAY"):
            os.environ.update(imported)
            return True
    return bool(os.environ.get("DISPLAY"))


def normalize_daemon_interval(interval: int) -> int:
    return max(5, min(int(interval), 60))


def manage_dwm_session(config_path: Path = PICOM_CONFIG) -> str:
    """Keep the FLASH Picom profile aligned with the active DWM session."""
    wm = detect_window_manager()
    if not detect_dwm(wm):
        if PID_STATE.is_file():
            return stop_our_picom()
        return f"DWM is not active (detected {wm}); waiting for a DWM session."
    import_dwm_session_environment()
    if not os.environ.get("DISPLAY"):
        return "DWM detected; waiting for its X11 DISPLAY environment."
    foreign_compositors = [name for name in detect_compositors() if name != "picom"]
    if foreign_compositors and PID_STATE.is_file():
        return f"External compositor detected ({', '.join(foreign_compositors)}); {stop_our_picom()}"
    backend = choose_picom_backend("auto")
    try:
        write_result = write_dwm_profile(config_path, backend)
    except (OSError, FileExistsError, ValueError) as exc:
        return f"User Picom configuration preserved; FLASH profile skipped: {exc}"
    if read_text(config_path) != build_picom_config(backend).strip():
        return "User Picom configuration changed; FLASH left it untouched."
    restart_note = ""
    if write_result == "upgraded-legacy-flash-profile" and PID_STATE.is_file():
        restart_note = stop_our_picom() + " "
    return f"DWM Picom profile {write_result} ({backend}). {restart_note}{start_picom(config_path)}"


def run_dwm_daemon(interval: int = 10) -> int:
    """Continuously configure DWM and manage only the Picom process FLASH owns."""
    global DAEMON_STOP
    if os.geteuid() == 0:
        print("Run the DWM session service as your normal desktop user, not root.", file=sys.stderr)
        return 2
    DAEMON_STOP = False
    previous_term, previous_int = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)
    def request_stop(_signum: int, _frame: Any) -> None:
        global DAEMON_STOP
        DAEMON_STOP = True
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    poll_interval = normalize_daemon_interval(interval)
    last_message = ""
    print(f"[FLASH][DWM] User service active; checking DWM every {poll_interval} seconds.", flush=True)
    try:
        while not DAEMON_STOP:
            message = manage_dwm_session()
            if message != last_message:
                print(f"[FLASH][DWM] {message}", flush=True)
                last_message = message
            time.sleep(poll_interval)
    finally:
        if PID_STATE.is_file():
            print(f"[FLASH][DWM] {stop_our_picom()}", flush=True)
        signal.signal(signal.SIGTERM, previous_term)
        signal.signal(signal.SIGINT, previous_int)
    return 0

def choose_picom_backend(requested: str) -> str:
    """Choose GLX only when glxinfo confirms direct rendering; otherwise XRender."""
    if requested in ("glx", "xrender"):
        return requested
    glxinfo = shutil.which("glxinfo")
    if glxinfo and os.environ.get("DISPLAY"):
        result = run([glxinfo, "-B"], timeout=4)
        if result and result.returncode == 0:
            direct = re.search(
                r"(?im)^\s*direct rendering:\s*yes\s*$", result.stdout
            )
            versions = re.findall(
                r"(?im)^\s*OpenGL (?:core profile )?version string:\s*(\d+)\.(\d+)",
                result.stdout,
            )
            opengl_33 = any((int(major), int(minor)) >= (3, 3) for major, minor in versions)
            if direct and opengl_33:
                return "glx"
    return "xrender"


def build_picom_config(backend: str = "xrender") -> str:
    """Fallen Angelcore Mono DWM profile: tear-free presentation and restrained grayscale shadows."""
    if backend not in ("glx", "xrender"):
        raise ValueError("backend must be 'glx' or 'xrender'")
    return (
        "# Generated by FLASH Kali System Tuner.\n"
        "# Dedicated DWM profile; the user's normal Picom config is untouched.\n"
        f'backend = "{backend}";\n'
        "vsync = true;\n"
        "shadow = true;\n"
        "shadow-radius = 8;\n"
        "shadow-opacity = 0.28;\n"
        "shadow-offset-x = -7;\n"
        "shadow-offset-y = -7;\n"
        "fading = false;\n"
        "use-damage = true;\n"
        "detect-client-opacity = true;\n"
        "unredir-if-possible = false;\n"
    )


def build_previous_picom_config(backend: str) -> str:
    """Exact 1.1.0 profile, retained solely for an ownership-safe upgrade."""
    if backend not in ("glx", "xrender"):
        raise ValueError("backend must be 'glx' or 'xrender'")
    return (
        "# Generated by FLASH Kali System Tuner.\n"
        "# Dedicated DWM profile; the user's normal Picom config is untouched.\n"
        f'backend = "{backend}";\n'
        "vsync = false;\n"
        "shadow = false;\n"
        "fading = false;\n"
        "use-damage = true;\n"
        "detect-client-opacity = true;\n"
        "unredir-if-possible = true;\n"
    )


def build_legacy_picom_config(backend: str) -> str:
    """Exact v1.0 FLASH profile, used only for a safe in-place upgrade."""
    if backend not in ("glx", "xrender"):
        raise ValueError("backend must be 'glx' or 'xrender'")
    return (
        "# Generated by FLASH Kali System Tuner.\n"
        "# Dedicated DWM profile; the user's normal Picom config is untouched.\n"
        f'backend = "{backend}";\n'
        "vsync = true;\n"
        "shadow = false;\n"
        "fading = false;\n"
        "use-damage = true;\n"
        "detect-client-opacity = true;\n"
    )


def write_dwm_profile(path: Path = PICOM_CONFIG, backend: str = "xrender") -> str:
    """Create or safely upgrade a known FLASH profile without replacing user files."""
    content = build_picom_config(backend)
    legacy_profiles = {
        build_legacy_picom_config("glx").strip(),
        build_legacy_picom_config("xrender").strip(),
        build_previous_picom_config("glx").strip(),
        build_previous_picom_config("xrender").strip(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise FileExistsError(f"Refusing to follow a Picom configuration symlink: {path}")
    upgrade_legacy = False
    if path.exists():
        existing = read_text(path)
        if existing == content.strip():
            return "already-current"
        if existing not in legacy_profiles:
            raise FileExistsError(f"Refusing to overwrite existing file: {path}")
        upgrade_legacy = True
    fd, temporary_name = tempfile.mkstemp(prefix=".picom-dwm-", dir=str(path.parent))
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        if upgrade_legacy:
            # Re-check immediately before replacing; preserve any concurrent user edit.
            if path.is_symlink() or read_text(path) not in legacy_profiles:
                raise FileExistsError(f"Picom configuration changed during upgrade; preserved: {path}")
            os.replace(temporary, path)
            return "upgraded-legacy-flash-profile"
        # Atomic create without replacing a file that appeared concurrently.
        try:
            os.link(temporary, path)
        except FileExistsError:
            if not path.is_symlink() and read_text(path) == content.strip():
                return "already-current"
            raise FileExistsError(f"Refusing to overwrite existing file: {path}")
        return "created"
    finally:
        try:
            temporary.unlink()
        except OSError:
            pass


def remove_dwm_profile(path: Path = PICOM_CONFIG) -> bool:
    """Remove only an unchanged current or legacy FLASH profile, never user edits."""
    if not path.exists() or path.is_symlink():
        return False
    content = read_text(path)
    allowed = {
        build_picom_config("glx").strip(),
        build_picom_config("xrender").strip(),
        build_previous_picom_config("glx").strip(),
        build_previous_picom_config("xrender").strip(),
        build_legacy_picom_config("glx").strip(),
        build_legacy_picom_config("xrender").strip(),
    }
    if content not in allowed:
        return False
    path.unlink()
    return True


def start_picom(path: Path = PICOM_CONFIG) -> str:
    """Start a dedicated foreground Picom process only when no compositor exists."""
    if not os.environ.get("DISPLAY"):
        return "No X11 DISPLAY is available; Picom was not started."
    if not shutil.which("picom"):
        return "Picom is not installed; no package was installed automatically."
    existing = detect_compositors()
    if existing:
        return f"Existing compositor detected ({', '.join(existing)}); left it running."
    if not path.is_file():
        return "Dedicated DWM Picom config is missing; generate it first."
    try:
        process = subprocess.Popen(
            [shutil.which("picom") or "picom", "--config", str(path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
    except OSError as exc:
        return f"Picom could not be started: {exc}"
    PID_STATE.parent.mkdir(parents=True, exist_ok=True)
    PID_STATE.write_text(json.dumps({"pid": process.pid, "config": str(path)}, indent=2), encoding="utf-8")
    os.chmod(PID_STATE, 0o600)
    return f"Started FLASH Picom profile (PID {process.pid}). DWM itself was not restarted."


def stop_our_picom() -> str:
    state_text = read_text(PID_STATE)
    if not state_text:
        return "No FLASH-started Picom process is recorded; no compositor was stopped."
    try:
        state = json.loads(state_text)
        pid = int(state["pid"])
        config = str(state["config"])
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return "Saved Picom process record is invalid or the process has exited; no process was signalled."
    if "picom" not in cmdline or config not in cmdline:
        return "Recorded PID no longer matches the FLASH Picom command; refusing to stop it."
    try:
        os.kill(pid, signal.SIGTERM)
        PID_STATE.unlink(missing_ok=True)
        return f"Stopped FLASH-started Picom process (PID {pid})."
    except (OSError, ProcessLookupError):
        return "Picom had already exited; no other process was changed."


def cpu_tuner_status() -> str:
    command: list[str] | None = None
    if CPU_TUNER.is_file():
        command = [sys.executable, str(CPU_TUNER), "status"]
    elif shutil.which("flash-performance-tuner"):
        command = [shutil.which("flash-performance-tuner") or "flash-performance-tuner", "status"]
    if command is None:
        return "FLASH Adaptive Performance Tuner: not found (CPU tuning is unavailable)."
    result = run(command, timeout=8)
    if result is None:
        return "FLASH Adaptive Performance Tuner: status command timed out or could not run."
    return result.stdout.strip() or result.stderr.strip() or "FLASH Adaptive Performance Tuner returned no status."


def delegate_cpu_apply(skip: bool = False) -> str:
    if skip:
        return "CPU policy delegation skipped by request."
    if is_service_active("flash-performance-tuner.service"):
        return "FLASH Adaptive Performance Tuner service is already active; it retains CPU/swap policy ownership."
    if not CPU_TUNER.is_file():
        binary = shutil.which("flash-performance-tuner")
        if not binary:
            return "CPU tuning skipped: flash-performance-tuner.py is not beside this script and no installed command was found."
        target = [binary, "apply"]
    else:
        target = [sys.executable, str(CPU_TUNER), "apply"]
    sudo = shutil.which("sudo")
    if not sudo:
        return "CPU tuning skipped: sudo is unavailable. Run the existing performance tuner with administrator authorization."
    result = run([sudo, *target], timeout=30)
    if result is None:
        return "CPU tuner could not be started (timeout or execution error)."
    output = (result.stdout or result.stderr).strip()
    if result.returncode != 0:
        return f"CPU tuner exited with status {result.returncode}. No other tuning step was rolled back.\n{output}"
    return "CPU/swap tuning delegated to FLASH Adaptive Performance Tuner.\n" + output


def detect_ssd_devices() -> list[str]:
    devices: list[str] = []
    root = Path("/sys/block")
    if not root.is_dir():
        return devices
    for device in sorted(root.iterdir()):
        if device.name.startswith(("loop", "ram", "zram", "dm-")):
            continue
        rotational = read_text(device / "queue/rotational")
        discard = read_text(device / "queue/discard_max_bytes")
        if rotational == "0" and discard.isdigit() and int(discard) > 0:
            devices.append(device.name)
    return devices


def trim_status() -> tuple[str, str]:
    active, enabled = service_state("fstrim.timer")
    return active, enabled


def enable_trim() -> str:
    devices = detect_ssd_devices()
    if not devices:
        return "No discard-capable non-rotational block device detected; fstrim.timer left unchanged."
    active, enabled = trim_status()
    if active == "active" and enabled in ("enabled", "static", "alias"):
        return f"fstrim.timer already active ({', '.join(devices)} detected)."
    sudo = shutil.which("sudo")
    systemctl = shutil.which("systemctl")
    if not sudo or not systemctl:
        return "Cannot enable fstrim.timer: sudo or systemctl is unavailable."
    # Record the exact prior state before making the optional persistent change.
    TRIM_STATE.parent.mkdir(parents=True, exist_ok=True)
    TRIM_STATE.write_text(json.dumps({"active": active, "enabled": enabled}, indent=2), encoding="utf-8")
    os.chmod(TRIM_STATE, 0o600)
    result = run([sudo, systemctl, "enable", "--now", "fstrim.timer"], timeout=20)
    if result is None or result.returncode != 0:
        return "Could not enable fstrim.timer; inspect systemctl output. No storage contents were deleted."
    return f"Enabled weekly fstrim.timer for discard-capable SSD(s): {', '.join(devices)}."


def restore_trim() -> str:
    saved = read_text(TRIM_STATE)
    if not saved:
        return "No FLASH fstrim.timer state was saved; timer was left unchanged."
    try:
        old = json.loads(saved)
    except json.JSONDecodeError:
        return "Saved fstrim.timer state is invalid; timer was left unchanged."
    sudo, systemctl = shutil.which("sudo"), shutil.which("systemctl")
    if not sudo or not systemctl:
        return "Cannot restore fstrim.timer state: sudo or systemctl is unavailable."
    old_enabled = str(old.get("enabled", "unknown"))
    old_active = str(old.get("active", "unknown"))
    actions: list[str] = []
    if old_enabled not in ("enabled", "enabled-runtime", "static", "alias"):
        result = run([sudo, systemctl, "disable", "fstrim.timer"], timeout=12)
        actions.append("disabled" if result and result.returncode == 0 else "could not disable")
    if old_active != "active":
        result = run([sudo, systemctl, "stop", "fstrim.timer"], timeout=12)
        actions.append("stopped" if result and result.returncode == 0 else "could not stop")
    TRIM_STATE.unlink(missing_ok=True)
    return "Restored prior fstrim.timer state: " + (", ".join(actions) if actions else "no change required") + "."




# Native Linux device-power and low-latency controls adapted from Hyyote's
# Windows-only device-power ideas. Only standard sysfs/ethtool interfaces are
# used. CPU policy remains owned by flash-performance-tuner.py.
LOW_LATENCY_PCI_CLASSES = ("03", "02", "04", "0c03")
SUPPORTED_HARDWARE_PROFILES = {"gaming", "low-latency"}
POWER_MANAGER_SERVICES = (
    "tlp.service", "power-profiles-daemon.service",
    "auto-cpufreq.service", "tuned.service", "intel-lpmd.service",
)


def _sysfs_read(path: Path) -> str:
    return read_text(path, "")


def _sysfs_write(path: Path, value: str) -> bool:
    try:
        with path.open("w", encoding="ascii") as handle:
            handle.write(value)
        return _sysfs_read(path) == value
    except (OSError, UnicodeError):
        return False


def parse_bracketed_choice(contents: str) -> tuple[str | None, list[str]]:
    """Parse sysfs choice files such as '[default] performance powersave'."""
    if not contents.strip():
        return None, []
    active_match = re.search(r"\[([A-Za-z0-9_-]+)\]", contents)
    values = re.findall(r"\[?([A-Za-z][A-Za-z0-9_-]*)\]?", contents)
    choices = list(dict.fromkeys(values))
    return (active_match.group(1) if active_match else (choices[0] if choices else None)), choices


def _usb_interface_classes(device: Path) -> set[str]:
    classes: set[str] = set()
    device_class = _sysfs_read(device / "bDeviceClass").lower().removeprefix("0x")
    if device_class and device_class != "00":
        classes.add(device_class.zfill(2))
    try:
        interfaces = list(device.parent.glob(f"{device.name}:*/bInterfaceClass"))
    except OSError:
        interfaces = []
    for path in interfaces:
        value = _sysfs_read(path).lower().removeprefix("0x")
        if value:
            classes.add(value.zfill(2))
    return classes


def discover_usb_low_latency_devices(sys_root: Path = SYSFS_ROOT) -> list[dict[str, str]]:
    """Find USB HID/audio/network peripherals; deliberately exclude hubs/storage."""
    root = sys_root / "bus/usb/devices"
    found: list[dict[str, str]] = []
    if not root.is_dir():
        return found
    for device in sorted(root.iterdir(), key=lambda item: item.name):
        if ":" in device.name or not re.fullmatch(r"\d+-\d+(?:\.\d+)*", device.name):
            continue
        control = device / "power/control"
        if not control.is_file():
            continue
        classes = _usb_interface_classes(device)
        has_network = (device / "net").is_dir() or any(
            (interface / "net").is_dir()
            for interface in device.parent.glob(f"{device.name}:*")
        )
        eligible_classes = bool(classes.intersection({"01", "02", "03", "0a"}))
        if not eligible_classes and not has_network:
            continue
        if classes == {"09"} or "09" in classes and not classes.intersection({"01", "02", "03", "0a"}):
            continue
        manufacturer = _sysfs_read(device / "manufacturer")
        product = _sysfs_read(device / "product")
        label = " ".join(part for part in (manufacturer, product) if part) or device.name
        role_parts = []
        if "03" in classes:
            role_parts.append("HID")
        if "01" in classes:
            role_parts.append("audio")
        if has_network or "02" in classes or "0a" in classes:
            role_parts.append("network")
        found.append({
            "name": device.name,
            "path": str(control),
            "label": label,
            "classes": ",".join(sorted(classes)),
            "roles": ",".join(role_parts) or "peripheral",
            "current": _sysfs_read(control),
        })
    return found


def discover_pci_runtime_pm_devices(sys_root: Path = SYSFS_ROOT) -> list[dict[str, str]]:
    """Find active GPU, NIC, audio and USB-controller runtime-PM controls."""
    root = sys_root / "bus/pci/devices"
    found: list[dict[str, str]] = []
    if not root.is_dir():
        return found
    for device in sorted(root.iterdir(), key=lambda item: item.name):
        control = device / "power/control"
        if not control.is_file():
            continue
        raw_class = _sysfs_read(device / "class").lower().removeprefix("0x")
        if not any(raw_class.startswith(prefix) for prefix in LOW_LATENCY_PCI_CLASSES):
            continue
        driver_link = device / "driver"
        try:
            driver = driver_link.resolve().name if driver_link.exists() else "unbound"
        except OSError:
            driver = "unknown"
        if driver in {"unbound", "unknown"}:
            continue
        vendor = _sysfs_read(device / "vendor")
        model = _sysfs_read(device / "device")
        roles = {
            "03": "GPU",
            "02": "network",
            "04": "audio",
            "0c03": "USB-controller",
        }
        role = next((name for prefix, name in roles.items() if raw_class.startswith(prefix)), "device")
        found.append({
            "name": device.name,
            "path": str(control),
            "class": raw_class,
            "vendor": vendor,
            "device": model,
            "driver": driver,
            "role": role,
            "current": _sysfs_read(control),
        })
    return found


def discover_sata_link_power(sys_root: Path = SYSFS_ROOT) -> list[dict[str, str]]:
    root = sys_root / "class/scsi_host"
    found: list[dict[str, str]] = []
    if not root.is_dir():
        return found
    for host in sorted(root.glob("host*"), key=lambda item: item.name):
        control = host / "link_power_management_policy"
        available = _sysfs_read(host / "available_link_power_management_policy").split()
        if not control.is_file():
            continue
        found.append({
            "name": host.name,
            "path": str(control),
            "current": _sysfs_read(control),
            "available": ",".join(available),
            "supports_max_performance": "max_performance" in available,
        })
    return found


def discover_aspm_status(sys_root: Path = SYSFS_ROOT) -> dict[str, Any]:
    path = sys_root / "module/pcie_aspm/parameters/policy"
    contents = _sysfs_read(path)
    current, choices = parse_bracketed_choice(contents)
    return {
        "supported": path.is_file() and bool(contents),
        "path": str(path),
        "current": current or "unavailable",
        "available": choices,
        "performance_available": "performance" in choices,
    }


def discover_network_eee(sys_root: Path = SYSFS_ROOT) -> list[dict[str, Any]]:
    """Read Energy Efficient Ethernet state; do not assume every NIC supports EEE."""
    ethtool = shutil.which("ethtool")
    root = sys_root / "class/net"
    found: list[dict[str, Any]] = []
    if not root.is_dir():
        return found
    for interface in sorted(root.iterdir(), key=lambda item: item.name):
        if interface.name == "lo" or _sysfs_read(interface / "type") != "1":
            continue
        if _sysfs_read(interface / "operstate") not in {"up", "unknown"}:
            continue
        if not ethtool:
            found.append({"interface": interface.name, "supported": False, "enabled": None, "reason": "ethtool unavailable"})
            continue
        result = run([ethtool, "--show-eee", interface.name], timeout=4)
        output = (result.stdout + result.stderr) if result else ""
        match = re.search(r"(?im)^\s*EEE status:\s*(enabled|disabled)\b.*$", output)
        if not match:
            continue
        found.append({
            "interface": interface.name,
            "supported": True,
            "enabled": match.group(1).lower() == "enabled",
            "reason": "kernel ethtool EEE interface",
        })
    return found


def discover_clock_and_thermal(sys_root: Path = SYSFS_ROOT) -> dict[str, Any]:
    clock_root = sys_root / "devices/system/clocksource/clocksource0"
    current_clock = _sysfs_read(clock_root / "current_clocksource")
    available_clocks = _sysfs_read(clock_root / "available_clocksource").split()
    clockevents: list[dict[str, str]] = []
    event_root = sys_root / "devices/system/clockevents"
    if event_root.is_dir():
        for path in sorted(event_root.glob("clockevent*/current_device"), key=lambda item: str(item)):
            clockevents.append({"device": path.parent.name, "current": _sysfs_read(path)})
    idle_states: list[dict[str, str]] = []
    cpu_root = sys_root / "devices/system/cpu"
    if cpu_root.is_dir():
        for disable in sorted(cpu_root.glob("cpu[0-9]*/cpuidle/state*/disable"), key=lambda item: str(item)):
            idle_states.append({
                "cpu_state": str(disable.parent.parent.relative_to(sys_root)),
                "disable": _sysfs_read(disable),
                "name": _sysfs_read(disable.parent / "name"),
                "latency_us": _sysfs_read(disable.parent / "latency"),
            })
    thermal: list[dict[str, str]] = []
    thermal_root = sys_root / "class/thermal"
    if thermal_root.is_dir():
        for zone in sorted(thermal_root.glob("thermal_zone*"), key=lambda item: item.name):
            raw_temp = _sysfs_read(zone / "temp")
            temperature = "unknown"
            if raw_temp.lstrip("-").isdigit():
                temperature = f"{int(raw_temp) / 1000:.1f} C"
            thermal.append({
                "zone": zone.name,
                "type": _sysfs_read(zone / "type"),
                "temperature": temperature,
            })
    cmdline = read_text(Path("/proc/cmdline"))
    return {
        "clocksource": current_clock or "unavailable",
        "available_clocksources": available_clocks,
        "clockevents": clockevents,
        "cpuidle_states": idle_states,
        "thermal_zones": thermal,
        "nohz_full_configured": bool(re.search(r"(?:^|\s)nohz_full=[^\s]+", cmdline)),
        "kernel_cmdline": cmdline,
        "note": "Clocksource, HPET, NO_HZ and CPU idle controls are diagnostic-only; FLASH does not patch timer/clock hardware or disable thermal/C-state safety.",
    }


def discover_kali_hardware_status(sys_root: Path = SYSFS_ROOT) -> dict[str, Any]:
    pci_devices = discover_pci_runtime_pm_devices(sys_root)
    usb_devices = discover_usb_low_latency_devices(sys_root)
    sata = discover_sata_link_power(sys_root)
    return {
        "pcie_aspm": discover_aspm_status(sys_root),
        "pci_runtime_power": pci_devices,
        "usb_low_latency_devices": usb_devices,
        "sata_link_power": sata,
        "network_eee": discover_network_eee(sys_root),
        "gpu_devices": [device for device in pci_devices if device["role"] == "GPU"],
        "clock_thermal": discover_clock_and_thermal(sys_root),
        "nvme_apst": {
            "path": str(sys_root / "module/nvme_core/parameters/default_ps_max_latency_us"),
            "current": _sysfs_read(sys_root / "module/nvme_core/parameters/default_ps_max_latency_us") or "unavailable",
            "write_policy": "read-only; no universal safe APST value is assumed",
        },
    }


def active_external_power_managers() -> list[str]:
    return [name for name in POWER_MANAGER_SERVICES if is_service_active(name)]


def build_kali_hardware_plan(
    profile: str = "gaming",
    sys_root: Path = SYSFS_ROOT,
) -> dict[str, Any]:
    if profile not in SUPPORTED_HARDWARE_PROFILES:
        raise ValueError(f"Unknown hardware profile: {profile}")
    targets: list[dict[str, str]] = []
    skipped: list[str] = []

    aspm = discover_aspm_status(sys_root)
    if aspm["supported"] and aspm["performance_available"]:
        if aspm["current"] != "performance":
            targets.append({
                "key": "pcie-aspm",
                "kind": "sysfs",
                "path": aspm["path"],
                "current": str(aspm["current"]),
                "target": "performance",
                "device": "system PCIe ASPM policy",
                "reason": "Use the kernel's exposed performance policy for lower PCIe link power-state latency.",
            })
    else:
        skipped.append("PCIe ASPM performance policy is not exposed by this kernel/platform.")

    for device in discover_usb_low_latency_devices(sys_root):
        if device["current"] == "auto":
            targets.append({
                "key": f"usb:{device['name']}",
                "kind": "sysfs",
                "path": device["path"],
                "current": device["current"],
                "target": "on",
                "device": device["label"],
                "reason": f"Keep latency-sensitive USB {device['roles']} device out of runtime autosuspend.",
            })

    for device in discover_pci_runtime_pm_devices(sys_root):
        if device["current"] == "auto":
            targets.append({
                "key": f"pci:{device['name']}",
                "kind": "sysfs",
                "path": device["path"],
                "current": device["current"],
                "target": "on",
                "device": f"{device['role']} ({device['name']}, {device['driver']})",
                "reason": "Keep an active latency-sensitive PCI device out of runtime autosuspend during the gaming profile.",
            })

    for host in discover_sata_link_power(sys_root):
        if host["supports_max_performance"] and host["current"] != "max_performance":
            targets.append({
                "key": f"sata:{host['name']}",
                "kind": "sysfs",
                "path": host["path"],
                "current": host["current"],
                "target": "max_performance",
                "device": host["name"],
                "reason": "Use the kernel-advertised maximum-performance SATA link policy.",
            })

    for item in discover_network_eee(sys_root):
        if item.get("supported") and item.get("enabled") is True:
            targets.append({
                "key": f"eee:{item['interface']}",
                "kind": "ethtool-eee",
                "interface": item["interface"],
                "current": "enabled",
                "target": "disabled",
                "device": item["interface"],
                "reason": "Disable Energy Efficient Ethernet on an active wired link for a latency-focused profile.",
            })

    managers = active_external_power_managers()
    return {
        "profile": profile,
        "targets": targets,
        "skipped": skipped,
        "external_power_managers": managers,
        "can_apply": not managers and bool(targets),
        "read_only": True,
        "notes": [
            "This is an explicit, reversible gaming/low-latency profile; installation does not apply it automatically.",
            "Higher idle power and heat are expected when device runtime power-saving is disabled.",
            "CPU frequency, EPP, turbo, swap, RAM and process concurrency remain owned by FLASH Adaptive Performance Tuner.",
            "GPU overclocking, voltage, power-limit, raw MSR/PCI writes and firmware settings are not changed.",
        ],
    }


def _load_hardware_state(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        return {"_invalid": True, "_reason": "recovery journal is a symbolic link"}
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {"_invalid": True, "_reason": "recovery journal is not a JSON object"}
    except (OSError, ValueError, TypeError):
        return {"_invalid": True, "_reason": "recovery journal is unreadable or corrupt"}


def _save_hardware_state(path: Path, state: dict[str, Any]) -> bool:
    if path.is_symlink() or path.parent.is_symlink():
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(path.parent, 0o700)
        fd, name = tempfile.mkstemp(prefix=".hardware-state-", dir=str(path.parent))
        temporary = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _read_hardware_record(record: dict[str, Any], sys_root: Path) -> str:
    if record.get("kind") == "ethtool-eee":
        interface = str(record.get("interface", ""))
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", interface):
            return ""
        statuses = discover_network_eee(sys_root)
        item = next((entry for entry in statuses if entry["interface"] == interface), None)
        if not item or not item.get("supported"):
            return ""
        return "enabled" if item.get("enabled") else "disabled"
    raw_path = str(record.get("path", ""))
    path = Path(raw_path)
    root = sys_root.absolute()
    absolute = path.absolute()
    try:
        absolute.relative_to(root)
    except ValueError:
        return ""
    if absolute.name == "policy" and absolute.parent.name == "parameters":
        current, _choices = parse_bracketed_choice(_sysfs_read(absolute))
        return current or ""
    return _sysfs_read(absolute)


def _write_hardware_record(record: dict[str, Any], value: str, sys_root: Path) -> bool:
    if record.get("kind") == "ethtool-eee":
        interface = str(record.get("interface", ""))
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", interface) or value not in {"enabled", "disabled"}:
            return False
        ethtool = shutil.which("ethtool")
        if not ethtool:
            return False
        target = "on" if value == "enabled" else "off"
        result = run([ethtool, "--set-eee", interface, "eee", target], timeout=6)
        return bool(result and result.returncode == 0 and _read_hardware_record(record, sys_root) == value)
    raw_path = str(record.get("path", ""))
    path = Path(raw_path)
    try:
        path.absolute().relative_to(sys_root.absolute())
    except ValueError:
        return False
    if not path.is_file():
        return False
    if path.name == "policy" and path.parent.name == "parameters":
        return _sysfs_write(path, value) and _read_hardware_record(record, sys_root) == value
    if value == "max_performance":
        host = path.parent
        available = _sysfs_read(host / "available_link_power_management_policy").split()
        if "max_performance" not in available:
            return False
    return _sysfs_write(path, value)


def apply_kali_hardware_profile(
    profile: str = "gaming",
    sys_root: Path = SYSFS_ROOT,
    state_file: Path = SYSTEM_HARDWARE_STATE,
) -> dict[str, Any]:
    if os.geteuid() != 0:
        raise PermissionError("System hardware tuning requires root; run through flash-kali-system-tuner hardware apply.")
    plan = build_kali_hardware_plan(profile, sys_root)
    if plan["external_power_managers"]:
        return {
            "applied": [], "unchanged": [], "skipped": plan["skipped"],
            "conflicts": [], "error": "External power manager detected; FLASH will not compete for device power policy.",
            "external_power_managers": plan["external_power_managers"],
        }
    state = _load_hardware_state(state_file)
    if state.get("_invalid"):
        return {
            "applied": [], "unchanged": [], "skipped": [],
            "conflicts": [str(state.get("_reason", "Invalid hardware recovery journal."))],
            "error": "FLASH refused to overwrite an invalid recovery journal.",
        }
    records = state.setdefault("controls", {})
    if not isinstance(records, dict):
        records = {}
        state["controls"] = records

    pending: list[tuple[str, dict[str, Any], str]] = []
    conflicts: list[str] = []
    unchanged: list[str] = []
    skipped = list(plan["skipped"])

    for target in plan["targets"]:
        key = str(target["key"])
        current = _read_hardware_record(target, sys_root)
        if not current:
            skipped.append(f"{key}: current state is unavailable.")
            continue
        existing = records.get(key)
        if isinstance(existing, dict):
            original = str(existing.get("original", ""))
            applied = str(existing.get("applied", ""))
            if current not in {original, applied}:
                conflicts.append(f"{key}: current value changed outside FLASH; left untouched.")
                continue
            if current == str(target["target"]):
                unchanged.append(key)
                continue
            record = dict(existing)
        else:
            if current == str(target["target"]):
                unchanged.append(key)
                continue
            record = {
                "kind": target["kind"],
                "path": target.get("path", ""),
                "interface": target.get("interface", ""),
                "device": target["device"],
                "original": current,
                "applied": str(target["target"]),
            }
        record["device"] = target["device"]
        records[key] = record
        pending.append((key, target, current))

    if not pending:
        if records:
            state["version"] = 1
            _save_hardware_state(state_file, state)
        return {
            "applied": [], "unchanged": unchanged, "skipped": skipped,
            "conflicts": conflicts, "state_file": str(state_file),
        }

    state["version"] = 1
    state["updated_at"] = int(time.time())
    if not _save_hardware_state(state_file, state):
        return {
            "applied": [], "unchanged": unchanged,
            "skipped": skipped + ["Could not save rollback state; no hardware values were changed."],
            "conflicts": conflicts, "state_file": str(state_file),
        }

    applied_keys: list[str] = []
    for key, target, current in pending:
        record = records[key]
        if current == str(target["target"]):
            unchanged.append(key)
            continue
        if _write_hardware_record(target, str(target["target"]), sys_root):
            applied_keys.append(key)
        else:
            skipped.append(f"{key}: kernel/driver rejected the requested value.")
            if record.get("original") == current:
                records.pop(key, None)
            else:
                record["applied"] = current
    state["updated_at"] = int(time.time())
    if not _save_hardware_state(state_file, state):
        skipped.append("Rollback record could not be refreshed after applying controls; inspect saved state.")
    return {
        "applied": applied_keys, "unchanged": unchanged, "skipped": skipped,
        "conflicts": conflicts, "state_file": str(state_file),
        "power_cost": "Device runtime power saving is disabled for selected devices while this profile is applied.",
    }


def restore_kali_hardware_profile(
    sys_root: Path = SYSFS_ROOT,
    state_file: Path = SYSTEM_HARDWARE_STATE,
) -> dict[str, Any]:
    if os.geteuid() != 0:
        raise PermissionError("Restoring system hardware tuning requires root; run flash-kali-system-tuner hardware restore.")
    state = _load_hardware_state(state_file)
    if state.get("_invalid"):
        return {
            "restored": [], "already_original": [], "missing": [],
            "conflicts": [str(state.get("_reason", "Invalid hardware recovery journal."))],
        }
    records = state.get("controls", {})
    if not isinstance(records, dict):
        return {"restored": [], "already_original": [], "missing": [], "conflicts": ["Invalid hardware state format."]}
    restored: list[str] = []
    already_original: list[str] = []
    missing: list[str] = []
    conflicts: list[str] = []
    for key, record in list(records.items()):
        if not isinstance(record, dict):
            conflicts.append(f"{key}: invalid recovery record.")
            continue
        original = str(record.get("original", ""))
        applied = str(record.get("applied", ""))
        current = _read_hardware_record(record, sys_root)
        if not current:
            missing.append(key)
            continue
        if current == original:
            already_original.append(key)
            records.pop(key, None)
            continue
        if current != applied:
            conflicts.append(f"{key}: external value detected; not overwritten.")
            continue
        if _write_hardware_record(record, original, sys_root):
            restored.append(key)
            records.pop(key, None)
        else:
            conflicts.append(f"{key}: restore was rejected by the kernel/driver.")
    if records:
        state["controls"] = records
        state["updated_at"] = int(time.time())
        if not _save_hardware_state(state_file, state):
            conflicts.append("Could not update recovery journal; existing file was preserved.")
    else:
        try:
            state_file.unlink(missing_ok=True)
        except OSError:
            conflicts.append("Could not remove the empty recovery journal.")
    return {
        "restored": restored, "already_original": already_original,
        "missing": missing, "conflicts": conflicts,
    }


def _print_result(value: dict[str, Any]) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _run_hardware_root_helper(action: str, profile: str = "gaming") -> int:
    if os.geteuid() == 0:
        print("Run the public Kali System Tuner command as your desktop user; the internal root helper is not a public interface.", file=sys.stderr)
        return 2
    sudo = shutil.which("sudo")
    if not sudo:
        print("sudo is required for system hardware controls.", file=sys.stderr)
        return 2
    script = str(Path(__file__).resolve())
    command = [sudo, sys.executable, script, f"_hardware-{action}"]
    if action == "apply":
        command.extend(["--profile", profile])
    result = run(command, timeout=60)
    if result is None:
        print("Privileged hardware helper timed out or could not start.", file=sys.stderr)
        return 2
    output = (result.stdout or result.stderr).strip()
    if output:
        print(output)
    return result.returncode



def request_hardware_apply(profile: str = "gaming") -> str:
    result = _run_hardware_root_helper("apply", profile)
    return "Hardware profile applied." if result == 0 else f"Hardware profile exited with status {result}; inspect the helper report above."


def request_hardware_restore() -> str:
    result = _run_hardware_root_helper("restore")
    return "Hardware values restored." if result == 0 else f"Hardware restore exited with status {result}; inspect the helper report above."


def _parse_proc_stat(path: Path) -> dict[str, Any]:
    raw = read_text(path)
    close = raw.rfind(")")
    if close < 0:
        return {}
    fields = raw[close + 1:].split()
    if len(fields) < 37:
        return {}
    try:
        return {
            "state": fields[0],
            "user_ticks": int(fields[11]),
            "system_ticks": int(fields[12]),
            "current_cpu": int(fields[36]),
        }
    except (ValueError, IndexError):
        return {}


def classify_game_thread(
    tid: int,
    process_id: int,
    name: str,
    wait_channel: str = "",
) -> dict[str, Any]:
    """Conservative name/wchan heuristic inspired by DARKSTAR's thread taxonomy."""
    # Split common CamelCase and separator-based names before matching whole
    # tokens. A substring like "main" inside "DomainManager" is not a role.
    text_value = f"{name} {wait_channel}"
    text_value = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text_value)
    text_value = re.sub(r"[_./:-]+", " ", text_value).casefold()
    rules = (
        ("render", r"\b(render|renderer|rhi|gfx|graphics|gpu|draw|present|swapchain|frame)\b", 0.88, "performance"),
        ("audio", r"\b(audio|alsa|pipewire|pulse|sound|mixer|mix|voice)\b", 0.86, "performance"),
        ("network", r"\b(network|socket|recv|receive|send|poll|epoll|http|tcp|udp)\b", 0.78, "efficiency-candidate"),
        ("main", r"\b(main|logic|simulation|game loop|gameloop|update|tick)\b", 0.80, "performance"),
        ("worker", r"\b(worker|pool|job|task|async|executor|background)\b", 0.72, "efficiency-candidate"),
    )
    for role, pattern, confidence, recommendation in rules:
        if re.search(pattern, text_value):
            return {
                "role": role, "confidence": confidence,
                "recommendation": recommendation, "reason": "thread-name/wait-channel heuristic",
            }
    if tid == process_id:
        return {
            "role": "main-candidate", "confidence": 0.68,
            "recommendation": "performance-candidate",
            "reason": "process leader TID; not proof of the game's critical path",
        }
    return {
        "role": "unknown", "confidence": 0.0,
        "recommendation": "no automatic affinity change",
        "reason": "no reliable role signature",
    }


def analyze_game_threads(pid: int, proc_root: Path = Path("/proc")) -> dict[str, Any]:
    """Read-only Linux thread analysis; never changes affinity, priority or process state."""
    if isinstance(pid, bool) or int(pid) <= 1:
        raise ValueError("pid must be a user process greater than 1")
    pid = int(pid)
    process = proc_root / str(pid)
    if not process.is_dir():
        raise FileNotFoundError(f"Process {pid} does not exist")
    status = read_text(process / "status")
    uid_match = re.search(r"(?m)^Uid:\s+(\d+)", status)
    if not uid_match:
        raise PermissionError("Cannot verify process UID; thread analysis refused.")
    owner_uid = int(uid_match.group(1))
    if os.geteuid() != 0 and owner_uid != os.getuid():
        raise PermissionError("Only the owning user or root may inspect this process.")
    command = ""
    try:
        command = (process / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
    except OSError:
        pass
    threads: list[dict[str, Any]] = []
    task_root = process / "task"
    for task in sorted(
        (entry for entry in task_root.iterdir() if entry.is_dir() and entry.name.isdigit()),
        key=lambda entry: int(entry.name),
    ):
        tid = int(task.name)
        name = read_text(task / "comm", "unknown")
        stat = _parse_proc_stat(task / "stat")
        wait_channel = read_text(task / "wchan", "")
        schedstat: dict[str, int] = {}
        values = read_text(task / "schedstat").split()
        if len(values) >= 3 and all(item.isdigit() for item in values[:3]):
            schedstat = {
                "runtime_ns": int(values[0]),
                "runqueue_wait_ns": int(values[1]),
                "timeslices": int(values[2]),
            }
        classification = classify_game_thread(tid, pid, name, wait_channel)
        threads.append({
            "tid": tid,
            "name": name,
            "state": stat.get("state", "unknown"),
            "current_cpu": stat.get("current_cpu"),
            "user_ticks": stat.get("user_ticks"),
            "system_ticks": stat.get("system_ticks"),
            "schedstat": schedstat,
            "wait_channel": wait_channel,
            **classification,
        })
    return {
        "pid": pid,
        "uid": owner_uid,
        "command": command,
        "thread_count": len(threads),
        "threads": threads,
        "read_only": True,
        "heuristic_only": True,
        "warning": "Thread names and wait channels are hints, not proof of render/main/audio roles. FLASH does not pin threads based on this classification automatically.",
    }


def system_status() -> dict[str, Any]:
    meminfo: dict[str, int] = {}
    for line in read_text(Path("/proc/meminfo")).splitlines():
        match = re.match(r"^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)", line)
        if match:
            meminfo[match.group(1)] = int(match.group(2))
    cpu_model = "unknown"
    for line in read_text(Path("/proc/cpuinfo")).splitlines():
        if line.lower().startswith(("model name", "hardware")) and ":" in line:
            cpu_model = line.split(":", 1)[1].strip()
            break
    policies: list[dict[str, str]] = []
    root = Path("/sys/devices/system/cpu/cpufreq")
    if root.exists():
        for policy in sorted(root.glob("policy*")):
            policies.append({
                "policy": policy.name,
                "governor": read_text(policy / "scaling_governor", "unavailable"),
                "available": read_text(policy / "scaling_available_governors", "unavailable"),
                "epp": read_text(policy / "energy_performance_preference", "unavailable"),
            })
    wm = detect_window_manager()
    active, enabled = trim_status()
    dwm_active, dwm_enabled = user_service_state("flash-kali-dwm-tuner.service")
    return {
        "version": VERSION,
        "distribution": read_text(Path("/etc/os-release")),
        "kernel": os.uname().release,
        "cpu_model": cpu_model,
        "online_cpus": read_text(Path("/sys/devices/system/cpu/online"), "unknown"),
        "cpufreq": policies,
        "memory_kib": meminfo,
        "swap_devices": read_text(Path("/proc/swaps")),
        "window_manager": wm,
        "is_dwm": detect_dwm(wm),
        "compositors": detect_compositors(),
        "picom_installed": bool(shutil.which("picom")),
        "ssd_discard_devices": detect_ssd_devices(),
        "fstrim_timer": {"active": active, "enabled": enabled},
        "dwm_service": {"active": dwm_active, "enabled": dwm_enabled},
        "os_hardware_tuner": {
            "installed": any(
                candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK)
                for candidate in (
                    shutil.which("flash-os-hardware-tuner"),
                    str(Path.home() / ".local/bin/flash-os-hardware-tuner"),
                    str(OS_HARDWARE_TUNER),
                )
            ),
            "active": is_service_active("flash-os-hardware-tuner.service"),
            "enabled": service_state("flash-os-hardware-tuner.service")[1],
        },
        "hardware": discover_kali_hardware_status(),
        "power_managers": {
            name: is_service_active(name) for name in (
                "tlp.service", "power-profiles-daemon.service",
                "auto-cpufreq.service", "tuned.service", "intel-lpmd.service",
            )
        },
    }


def print_status() -> None:
    status = system_status()
    print(f"[FLASH][KALI] System Tuner {VERSION}")
    print(f"Kernel: {status['kernel']}")
    print(f"CPU: {status['cpu_model']} | online: {status['online_cpus']}")
    for policy in status["cpufreq"]:
        print(f"{policy['policy']}: governor={policy['governor']} EPP={policy['epp']}")
    mem = status["memory_kib"]
    if mem:
        print(f"RAM available: {mem.get('MemAvailable', 0) // 1024} MiB / {mem.get('MemTotal', 0) // 1024} MiB")
        print(f"Swap total/free: {mem.get('SwapTotal', 0) // 1024} / {mem.get('SwapFree', 0) // 1024} MiB")
    print(f"Window manager: {status['window_manager']} (DWM={'yes' if status['is_dwm'] else 'no'})")
    print(f"Compositors: {', '.join(status['compositors']) if status['compositors'] else 'none detected'}")
    print(f"Picom installed: {'yes' if status['picom_installed'] else 'no'}")
    print(f"SSD discard devices: {', '.join(status['ssd_discard_devices']) if status['ssd_discard_devices'] else 'none detected'}")
    trim = status["fstrim_timer"]
    print(f"fstrim.timer: active={trim['active']} enabled={trim['enabled']}")
    dwm_service = status["dwm_service"]
    print(f"DWM user service: active={dwm_service['active']} enabled={dwm_service['enabled']}")
    os_hardware = status["os_hardware_tuner"]
    print(f"FLASH OS Hardware Tuner: installed={os_hardware['installed']} service_active={os_hardware['active']} service_enabled={os_hardware['enabled']}")
    managers = [name for name, active in status["power_managers"].items() if active]
    print(f"External power managers: {', '.join(managers) if managers else 'none detected'}")
    hardware = status["hardware"]
    print(f"PCIe ASPM: {hardware['pcie_aspm']['current']} (available: {', '.join(hardware['pcie_aspm']['available']) or 'none'})")
    print(f"Low-latency USB devices: {len(hardware['usb_low_latency_devices'])}")
    print(f"Active PCI runtime-PM devices: {len(hardware['pci_runtime_power'])}")
    print(f"SATA link-power controls: {len(hardware['sata_link_power'])}")
    print(f"GPU devices: {len(hardware['gpu_devices'])}")
    print(f"Ethernet EEE-capable links: {len(hardware['network_eee'])}")
    print(f"Clocksource: {hardware['clock_thermal']['clocksource']} | NO_HZ_FULL: {'configured' if hardware['clock_thermal']['nohz_full_configured'] else 'not configured'}")
    print("\nFLASH Adaptive Performance Tuner:")
    print(cpu_tuner_status())


def apply(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("Run this command as your logged-in desktop user, without sudo.", file=sys.stderr)
        return 2
    print("[FLASH][KALI] Applying conservative tuning...")
    print(delegate_cpu_apply(skip=args.skip_cpu))
    status = system_status()
    if detect_dwm(status["window_manager"]):
        backend = choose_picom_backend(args.backend)
        profile_ready = False
        try:
            result = write_dwm_profile(backend=backend)
            profile_ready = read_text(PICOM_CONFIG) == build_picom_config(backend).strip()
            print(f"DWM Picom profile: {result} ({backend}); {PICOM_CONFIG}")
        except (OSError, FileExistsError, ValueError) as exc:
            print(f"DWM profile skipped: {exc}")
        if args.start_picom and profile_ready:
            print(start_picom())
        elif args.start_picom:
            print("Picom was not started because the FLASH profile is unavailable or user-owned.")
    else:
        print("DWM not active; no DWM/Picom configuration was changed.")
    tune_status = 0
    if args.hardware_profile:
        print("Native PCIe/USB/SATA/Ethernet device-power profile:")
        print(request_hardware_apply(args.hardware_profile))
        print("Full-OS block-I/O/kernel queue profile:")
        storage_result = run_os_hardware_tool(["apply", "--profile", args.hardware_profile])
        if storage_result != 0:
            print("Full-OS hardware profile did not complete cleanly; inspect the controller report.", file=sys.stderr)
            tune_status = 2
    if args.enable_trim:
        print(enable_trim())
    else:
        print("Storage policy unchanged. Use --enable-trim to opt in to systemd's weekly SSD trim timer.")
    print("No packages, kernel modules, bootloader settings, /etc/fstab, permanent sysctl files, or DWM source files were changed.")
    return tune_status


def restore(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("Run this command as your logged-in desktop user, without sudo.", file=sys.stderr)
        return 2
    print(stop_our_picom())
    removed = remove_dwm_profile()
    print("Removed the unmodified FLASH DWM Picom profile." if removed else "DWM Picom config was not removed (missing or user-modified).")
    print(restore_trim())
    if args.hardware:
        hardware_result = _run_hardware_root_helper("restore")
        if hardware_result != 0:
            print("Hardware restore did not complete cleanly; keep FLASH installed and resolve the recovery conflicts.", file=sys.stderr)
            return 2
        storage_result = run_os_hardware_tool(["restore"])
        if storage_result != 0:
            print("Full-OS storage restore did not complete cleanly; keep FLASH installed and resolve the recovery conflicts.", file=sys.stderr)
            return 2
    if args.cpu:
        if is_service_active("flash-performance-tuner.service"):
            print("CPU restore skipped: flash-performance-tuner.service is active. Stop/disable it first so it cannot reapply settings.")
        else:
            sudo = shutil.which("sudo")
            if CPU_TUNER.is_file() and sudo:
                result = run([sudo, sys.executable, str(CPU_TUNER), "restore"], timeout=20)
                print((result.stdout or result.stderr).strip() if result else "CPU restore command failed.")
            else:
                print("CPU restore unavailable: tuner script or sudo not found.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FLASH Kali native system, hardware and game-performance tuner.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Read-only hardware, power, storage and DWM report")
    apply_parser = sub.add_parser("apply", help="Apply CPU, device-power and full-OS queue tuning through installed FLASH components")
    apply_parser.add_argument("--skip-cpu", action="store_true", help="Do not delegate to the CPU/swap tuner")
    apply_parser.add_argument("--backend", choices=("auto", "glx", "xrender"), default="auto")
    apply_parser.add_argument("--start-picom", action="store_true", help="Start Picom only if DWM is active and no other compositor is running")
    apply_parser.add_argument("--enable-trim", action="store_true", help="Opt in to systemd weekly SSD trim, saving prior timer state")
    apply_parser.add_argument("--hardware-profile", choices=("gaming", "low-latency"), default=None, help="Opt in to reversible PCIe/USB/SATA/Ethernet latency tuning (uses sudo)")
    autotune_parser = sub.add_parser("autotune", help="Run the unified CPU, device-power and full-OS hardware tuning pass; automatic services continue at boot")
    autotune_parser.add_argument("--skip-cpu", action="store_true", help="Do not ask the adaptive CPU service to apply its current policy")
    autotune_parser.add_argument("--backend", choices=("auto", "glx", "xrender"), default="auto")
    autotune_parser.add_argument("--start-picom", action="store_true", help="Start Picom only when DWM is active and no other compositor owns the session")
    autotune_parser.add_argument("--enable-trim", action="store_true", help="Opt in to the weekly SSD trim timer")
    autotune_parser.add_argument("--hardware-profile", choices=("gaming", "low-latency"), default="gaming", help="Apply reversible native PCIe/USB/SATA/Ethernet settings through supported drivers")
    scheduler_parser = sub.add_parser("scheduler", help="Control the integrated CPU topology and hardware scheduler")
    scheduler_parser.add_argument("scheduler_args", nargs=argparse.REMAINDER)
    windows11_parser = sub.add_parser("windows11", help="Use Windows 11-inspired foreground/game/background QoS roles")
    windows11_parser.add_argument("windows11_args", nargs=argparse.REMAINDER)
    cpu_engine_parser = sub.add_parser("cpu-engine", help="Control the Intel/AMD CPU capability, boost and CPPC engine")
    cpu_engine_parser.add_argument("cpu_engine_args", nargs=argparse.REMAINDER)
    mmcss_parser = sub.add_parser("mmcss", help="Control the per-user MMCSS-inspired multimedia/game scheduler")
    mmcss_parser.add_argument("mmcss_args", nargs=argparse.REMAINDER)
    runtime_parser = sub.add_parser("runtime", help="Inspect Linux session runtime and systemd service-host grouping")
    runtime_parser.add_argument("runtime_args", nargs=argparse.REMAINDER)
    restore_parser = sub.add_parser("restore", help="Restore FLASH-owned DWM/Picom, trim and optional full hardware profile")
    restore_parser.add_argument("--cpu", action="store_true", help="Also ask the existing CPU tuner to restore its saved policy")
    restore_parser.add_argument("--hardware", action="store_true", help="Also restore FLASH-owned USB/PCIe/SATA/Ethernet and block-I/O hardware values (uses sudo)")
    dwm_parser = sub.add_parser("dwm", help="Generate/launch the isolated low-effects Picom profile for DWM")
    dwm_parser.add_argument("--backend", choices=("auto", "glx", "xrender"), default="auto")
    dwm_parser.add_argument("--start", action="store_true", help="Start Picom after config generation if no compositor exists")
    daemon_parser = sub.add_parser("daemon", help="Continuously manage the DWM session and FLASH Picom profile")
    daemon_parser.add_argument("--interval", type=int, default=10, help="Poll interval in seconds (5..60)")
    hardware_parser = sub.add_parser("hardware", help="Inspect or apply native Linux device power/latency controls")
    hardware_actions = hardware_parser.add_subparsers(dest="hardware_action", required=True)
    hardware_actions.add_parser("status", help="Read-only GPU/device/clock/thermal/EEE inventory")
    hardware_plan = hardware_actions.add_parser("plan", help="Preview the reversible gaming/low-latency device profile")
    hardware_plan.add_argument("--profile", choices=("gaming", "low-latency"), default="gaming")
    hardware_apply_parser = hardware_actions.add_parser("apply", help="Apply eligible native sysfs/ethtool controls with rollback (uses sudo)")
    hardware_apply_parser.add_argument("--profile", choices=("gaming", "low-latency"), default="gaming")
    hardware_actions.add_parser("restore", help="Restore only device values still matching FLASH's last write (uses sudo)")
    game_parser = sub.add_parser("game", help="Read-only game process and thread-role analysis")
    game_actions = game_parser.add_subparsers(dest="game_action", required=True)
    game_inspect = game_actions.add_parser("inspect", help="Classify Linux game threads from comm/wchan/schedstat metadata")
    game_inspect.add_argument("--pid", type=int, required=True)
    root_apply = sub.add_parser("_hardware-apply", help=argparse.SUPPRESS)
    root_apply.add_argument("--profile", choices=("gaming", "low-latency"), default="gaming")
    sub.add_parser("_hardware-restore", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    command = args.command or "status"
    if command == "daemon":
        return run_dwm_daemon(args.interval)
    if command == "scheduler":
        return run_integrated_tool(HARDWARE_SCHEDULER, args.scheduler_args, "FLASH hardware scheduler")
    if command == "windows11":
        return run_integrated_tool(HARDWARE_SCHEDULER, ["windows11", *args.windows11_args], "FLASH Windows 11-inspired scheduler")
    if command == "cpu-engine":
        return run_integrated_tool(CPU_ENGINE, args.cpu_engine_args, "FLASH CPU Engine")
    if command == "mmcss":
        return run_integrated_tool(PROCESS_DIRECTOR, args.mmcss_args, "FLASH MMCSS process director")
    if command == "runtime":
        return run_integrated_tool(LINUX_RUNTIME, args.runtime_args, "FLASH Linux session/service runtime")
    if command == "_hardware-apply":
        if os.geteuid() != 0:
            print("Internal hardware helper requires root.", file=sys.stderr)
            return 2
        try:
            result = apply_kali_hardware_profile(args.profile)
            _print_result(result)
            return 0 if not result.get("error") and not result.get("conflicts") else 2
        except (OSError, RuntimeError, PermissionError, ValueError) as exc:
            print(f"[FLASH][KALI][ERROR] {exc}", file=sys.stderr)
            return 2
    if command == "_hardware-restore":
        if os.geteuid() != 0:
            print("Internal hardware restore helper requires root.", file=sys.stderr)
            return 2
        try:
            result = restore_kali_hardware_profile()
            _print_result(result)
            return 0 if not result.get("conflicts") and not result.get("missing") else 2
        except (OSError, RuntimeError, PermissionError, ValueError) as exc:
            print(f"[FLASH][KALI][ERROR] {exc}", file=sys.stderr)
            return 2
    if command == "hardware":
        if args.hardware_action == "status":
            print(json.dumps(discover_kali_hardware_status(), indent=2, sort_keys=True))
            return 0
        if args.hardware_action == "plan":
            print(json.dumps(build_kali_hardware_plan(args.profile), indent=2, sort_keys=True))
            return 0
        if args.hardware_action == "apply":
            return _run_hardware_root_helper("apply", args.profile)
        if args.hardware_action == "restore":
            return _run_hardware_root_helper("restore")
    if command == "game":
        if args.game_action == "inspect":
            try:
                print(json.dumps(analyze_game_threads(args.pid), indent=2, sort_keys=True))
                return 0
            except (OSError, PermissionError, ValueError) as exc:
                print(f"[FLASH][KALI][ERROR] {exc}", file=sys.stderr)
                return 2
    if command == "status":
        print_status()
        return 0
    if command in {"apply", "autotune"}:
        return apply(args)
    if command == "restore":
        return restore(args)
    if command == "dwm":
        if os.geteuid() == 0:
            print("Run this command as your logged-in desktop user, without sudo.", file=sys.stderr)
            return 2
        wm = detect_window_manager()
        if not detect_dwm(wm):
            print(f"DWM is not the active window manager (detected: {wm}). No configuration changed.")
            return 1
        backend = choose_picom_backend(args.backend)
        try:
            print(f"DWM profile {write_dwm_profile(backend=backend)} ({backend}): {PICOM_CONFIG}")
        except (OSError, FileExistsError, ValueError) as exc:
            print(f"DWM profile not changed: {exc}")
            return 1
        if args.start:
            print(start_picom())
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
