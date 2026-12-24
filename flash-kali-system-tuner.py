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

VERSION = "1.1.0"
INSTALL_ID = "FLASH_KALI_SYSTEM_TUNER_V1"
SCRIPT_DIR = Path(__file__).resolve().parent
CPU_TUNER = SCRIPT_DIR / "flash-performance-tuner.py"
CONFIG_ROOT = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
STATE_ROOT = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
FLASH_CONFIG_DIR = CONFIG_ROOT / "flash-kali-system-tuner"
PICOM_CONFIG = FLASH_CONFIG_DIR / "picom-dwm.conf"
PID_STATE = STATE_ROOT / "flash-kali-system-tuner" / "picom.pid.json"
TRIM_STATE = STATE_ROOT / "flash-kali-system-tuner" / "trim-state.json"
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
    managers = [name for name, active in status["power_managers"].items() if active]
    print(f"External power managers: {', '.join(managers) if managers else 'none detected'}")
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
    if args.enable_trim:
        print(enable_trim())
    else:
        print("Storage policy unchanged. Use --enable-trim to opt in to systemd's weekly SSD trim timer.")
    print("No packages, kernel modules, bootloader settings, /etc/fstab, permanent sysctl files, or DWM source files were changed.")
    return 0


def restore(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("Run this command as your logged-in desktop user, without sudo.", file=sys.stderr)
        return 2
    print(stop_our_picom())
    removed = remove_dwm_profile()
    print("Removed the unmodified FLASH DWM Picom profile." if removed else "DWM Picom config was not removed (missing or user-modified).")
    print(restore_trim())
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
    parser = argparse.ArgumentParser(description="Conservative Kali Linux system and suckless DWM tuner.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Read-only hardware, power, storage and DWM report")
    apply_parser = sub.add_parser("apply", help="Apply safe tuning through the existing FLASH tuner and optional DWM profile")
    apply_parser.add_argument("--skip-cpu", action="store_true", help="Do not delegate to the CPU/swap tuner")
    apply_parser.add_argument("--backend", choices=("auto", "glx", "xrender"), default="auto")
    apply_parser.add_argument("--start-picom", action="store_true", help="Start Picom only if DWM is active and no other compositor is running")
    apply_parser.add_argument("--enable-trim", action="store_true", help="Opt in to systemd weekly SSD trim, saving prior timer state")
    restore_parser = sub.add_parser("restore", help="Restore FLASH-owned DWM/Picom and optional trim changes")
    restore_parser.add_argument("--cpu", action="store_true", help="Also ask the existing CPU tuner to restore its saved policy")
    dwm_parser = sub.add_parser("dwm", help="Generate/launch the isolated low-effects Picom profile for DWM")
    dwm_parser.add_argument("--backend", choices=("auto", "glx", "xrender"), default="auto")
    dwm_parser.add_argument("--start", action="store_true", help="Start Picom after config generation if no compositor exists")
    daemon_parser = sub.add_parser("daemon", help="Continuously manage the DWM session and FLASH Picom profile")
    daemon_parser.add_argument("--interval", type=int, default=10, help="Poll interval in seconds (5..60)")
    args = parser.parse_args(argv)
    command = args.command or "status"
    if command == "daemon":
        return run_dwm_daemon(args.interval)
    if command == "status":
        print_status()
        return 0
    if command == "apply":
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
