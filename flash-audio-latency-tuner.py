#!/usr/bin/env python3
# FLASH_AUDIO_LATENCY_TUNER_V1
"""FLASH adaptive, reversible PipeWire latency tuner for a desktop user.

Changes only PipeWire's live clock.quantum metadata value. It does not write
PipeWire/WirePlumber files, restart servers, alter ALSA mixer state, or request
real-time scheduling. PulseAudio-only sessions are detected and left alone.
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
import time
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
STATE_DIR = Path(os.environ.get(
    "XDG_STATE_HOME", str(Path.home() / ".local" / "state")
)) / "flash-audio-latency-tuner"
STATE_FILE = STATE_DIR / "original-settings.json"
POLL_INTERVAL = 20
MIN_QUANTUM = 128
START_QUANTUM = 256
MAX_QUANTUM = 1024
STABLE_CYCLES_TO_LOWER = 6
STOP = False


def log(message: str) -> None:
    print(f"[FLASH][AUDIO] {message}", flush=True)


def run(
    command: list[str], timeout: int = 8,
) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def pw_metadata_command() -> str | None:
    return shutil.which("pw-metadata")


def read_pipewire_settings(output: str) -> dict[str, int]:
    """Parse PipeWire settings from metadata records and key/value tables.

    Parse one line at a time: metadata may include non-numeric or incomplete
    values, and a cross-line regular expression can accidentally associate a
    key with a different record. Only finite decimal integer values are used.
    """
    settings: dict[str, int] = {}
    keys = (
        "clock.quantum",
        "clock.min-quantum",
        "clock.max-quantum",
        "clock.force-quantum",
        "clock.rate",
    )
    for key in keys:
        escaped = re.escape(key)
        key_pattern = re.compile(
            rf"(?<![A-Za-z0-9_.-])['\"]?{escaped}['\"]?(?![A-Za-z0-9_.-])",
            re.IGNORECASE,
        )
        value_patterns = (
            re.compile(r"\bvalue\s*[:=]\s*['\"]?(\d+)\b", re.IGNORECASE),
            re.compile(rf"['\"]?{escaped}['\"]?\s*[:=]\s*['\"]?(\d+)\b", re.IGNORECASE),
            re.compile(rf"['\"]?{escaped}['\"]?\s+(\d+)\s*$", re.IGNORECASE),
        )
        for line in output.splitlines():
            if not key_pattern.search(line):
                continue
            for value_pattern in value_patterns:
                match = value_pattern.search(line)
                if match is None:
                    continue
                value = match.group(1)
                if value is not None and value.isdecimal():
                    settings[key] = int(value)
                    break
            if key in settings:
                break
    return settings


def read_settings() -> dict[str, int] | None:
    command = pw_metadata_command()
    if not command:
        return None
    result = run([command, "-n", "settings", "0"])
    if result is None or result.returncode != 0:
        return None
    settings = read_pipewire_settings(result.stdout + "\n" + result.stderr)
    return settings if "clock.quantum" in settings else None


def parse_pw_top_errors(output: str) -> int | None:
    """Parse the PipeWire pw-top ERR column without requiring terminal control."""
    totals: list[int] = []
    header: list[str] | None = None
    err_index = id_index = -1
    for line in output.splitlines():
        fields = line.strip().upper().split()
        if "ERR" in fields and "ID" in fields:
            header = fields
            err_index = fields.index("ERR")
            id_index = fields.index("ID")
            continue
        if not header:
            continue
        row = line.strip().split()
        if len(row) <= max(err_index, id_index):
            continue
        if row[id_index].isdigit() and row[err_index].isdigit():
            totals.append(int(row[err_index]))
    return sum(totals) if totals else None


def estimated_latency_ms(settings: dict[str, int]) -> float | None:
    quantum = settings.get("clock.quantum")
    rate = settings.get("clock.rate")
    if not isinstance(quantum, int) or not isinstance(rate, int) or rate <= 0:
        return None
    return round(quantum * 1000.0 / rate, 2)


def read_xrun_count() -> int | None:
    command = shutil.which("pw-top")
    if not command:
        return None
    result = run([command, "-b", "-n", "1"], timeout=8)
    if result is None or result.returncode != 0:
        return None
    return parse_pw_top_errors(result.stdout + "\n" + result.stderr)


def clamp_quantum(target: int, settings: dict[str, int]) -> int:
    minimum = max(MIN_QUANTUM, settings.get("clock.min-quantum", MIN_QUANTUM))
    maximum = min(MAX_QUANTUM, settings.get("clock.max-quantum", MAX_QUANTUM))
    if maximum < minimum:
        return settings["clock.quantum"]
    target = max(minimum, min(maximum, int(target)))
    # PipeWire graph quantum is conventionally a power of two. Do not invent
    # a value that the user or server did not permit.
    power = 1 << (target.bit_length() - 1)
    if power < minimum:
        power <<= 1
    return min(maximum, max(minimum, power))


def choose_next_quantum(
    current: int, xrun_increase: bool, stable_cycles: int,
    minimum: int = MIN_QUANTUM, maximum: int = MAX_QUANTUM,
) -> int:
    """Back off immediately on observed XRUNs; lower only after stable polls."""
    quantum = max(minimum, min(maximum, int(current)))
    if xrun_increase:
        return min(maximum, max(START_QUANTUM, quantum * 2))
    if stable_cycles >= STABLE_CYCLES_TO_LOWER and quantum > minimum:
        return max(minimum, quantum // 2)
    return quantum


def save_state(state: dict[str, Any]) -> bool:
    temporary = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(STATE_FILE)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def load_state() -> dict[str, Any] | None:
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def write_quantum(value: int) -> bool:
    """Set only the live default graph quantum and verify PipeWire accepted it."""
    if value < MIN_QUANTUM or value > MAX_QUANTUM or value & (value - 1):
        return False
    command = pw_metadata_command()
    if not command:
        return False
    result = run([
        command, "-n", "settings", "0", "clock.quantum", str(value)
    ])
    if result is None or result.returncode != 0:
        return False
    settings = read_settings()
    return bool(settings and settings.get("clock.quantum") == value)


def restore_audio_settings() -> str:
    """Restore only the quantum value still matching the last FLASH write."""
    state = load_state()
    if not state:
        return "No saved FLASH audio settings were found."
    settings = read_settings()
    if settings is None:
        return "PipeWire is not reachable; the original setting remains saved."
    original = state.get("original_quantum")
    applied = state.get("applied_quantum")
    if not isinstance(original, int):
        return "Saved original PipeWire quantum is invalid; no audio setting changed."
    current = settings.get("clock.quantum")
    if applied is None:
        STATE_FILE.unlink(missing_ok=True)
        return "FLASH did not change PipeWire quantum; saved audio state removed."
    if current != applied:
        STATE_FILE.unlink(missing_ok=True)
        return (
            f"PipeWire quantum is now {current}; another component changed it. "
            "Leaving the external setting untouched."
        )
    if write_quantum(original):
        STATE_FILE.unlink(missing_ok=True)
        return f"Restored original PipeWire graph quantum: {original} frames."
    return "Could not verify PipeWire quantum restoration; saved audio state retained."


def apply_cycle() -> dict[str, Any]:
    """Start at a moderate quantum and adapt only with an observable XRUN signal."""
    settings = read_settings()
    if settings is None:
        return {
            "active": False,
            "message": "PipeWire settings are unavailable; leaving the active audio server untouched.",
        }
    current = settings["clock.quantum"]
    if current <= 0:
        return {"active": False, "message": "PipeWire reported an invalid quantum; no change made."}
    if settings.get("clock.force-quantum", 0):
        return {
            "active": False,
            "message": "An application forces PipeWire quantum; FLASH will not override it.",
        }

    state = load_state()
    created = state is None
    if created:
        state = {
            "version": VERSION,
            "original_quantum": current,
            "applied_quantum": None,
            "stable_cycles": 0,
            "last_xruns": None,
        }
        if not save_state(state):
            return {"active": False, "message": "Could not save an audio rollback point; no change made."}
    assert state is not None
    original = state.get("original_quantum")
    applied = state.get("applied_quantum")
    if not isinstance(original, int):
        return {"active": False, "message": "Saved audio rollback state is invalid; no change made."}
    if applied is not None and current not in (original, applied):
        return {
            "active": False,
            "message": "PipeWire quantum was changed externally; FLASH yielded control.",
        }
    if not created and applied is None and current != original:
        return {
            "active": False,
            "message": "PipeWire quantum changed before FLASH applied a profile; yielding to the external setting.",
        }

    minimum = max(MIN_QUANTUM, settings.get("clock.min-quantum", MIN_QUANTUM))
    maximum = min(MAX_QUANTUM, settings.get("clock.max-quantum", MAX_QUANTUM))
    if maximum < minimum:
        return {"active": False, "message": "PipeWire quantum constraints are inconsistent; no change made."}

    xruns = read_xrun_count()
    stable = int(state.get("stable_cycles", 0))
    previous_xruns = state.get("last_xruns")
    if created:
        # Without a readable XRUN counter, do not lower latency blindly.
        target = (
            current if xruns is None or xruns > 0 or current <= START_QUANTUM
            else START_QUANTUM
        )
        stable = 0
    elif xruns is None or previous_xruns is None:
        target = current
        stable = 0
    elif xruns > int(previous_xruns):
        target = choose_next_quantum(current, True, 0, minimum, maximum)
        stable = 0
    elif xruns < int(previous_xruns):
        # pw-top counters can reset when graph nodes are recreated. Treat a
        # lower aggregate as a new baseline, not as evidence of stable audio.
        target = current
        stable = 0
    else:
        stable += 1
        target = choose_next_quantum(current, False, stable, minimum, maximum)

    target = clamp_quantum(target, settings)
    if target == current:
        state["stable_cycles"] = stable
        state["last_xruns"] = xruns
        if not save_state(state):
            return {"active": False, "message": "Could not persist audio telemetry; quantum unchanged."}
        return {
            "active": True, "quantum": current, "xruns": xruns,
            "message": "PipeWire quantum already matches the selected stable target.",
        }

    # Persist the original value and exact intended write before changing PipeWire.
    state["applied_quantum"] = target
    state["stable_cycles"] = stable
    state["last_xruns"] = xruns
    if not save_state(state):
        return {"active": False, "message": "Could not save audio rollback state; quantum unchanged."}
    if not write_quantum(target):
        state["applied_quantum"] = applied
        save_state(state)
        return {"active": False, "message": f"PipeWire rejected quantum {target}; previous setting retained."}
    return {
        "active": True,
        "quantum": target,
        "xruns": xruns,
        "message": f"PipeWire graph quantum set to {target} frames.",
    }


def signal_handler(_signum: int, _frame: Any) -> None:
    global STOP
    STOP = True


def run_daemon() -> int:
    if os.geteuid() == 0:
        log("Run this audio service as the logged-in desktop user, never as root.")
        return 1
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    log(f"Audio latency tuner {VERSION} started; checking every {POLL_INTERVAL}s.")
    consecutive_failures = 0
    while not STOP:
        try:
            result = apply_cycle()
            consecutive_failures = 0
            log(result["message"])
        except Exception as exc:
            consecutive_failures += 1
            log(f"Audio cycle failed safely ({consecutive_failures}/3): {type(exc).__name__}: {exc}")
            if consecutive_failures >= 3:
                log("Starting audio recovery: restoring FLASH quantum and clearing its adaptation baseline.")
                try:
                    log(restore_audio_settings())
                    consecutive_failures = 0
                except Exception as recovery_error:
                    log(f"Audio recovery failed safely: {type(recovery_error).__name__}: {recovery_error}")
        for _ in range(POLL_INTERVAL):
            if STOP:
                break
            time.sleep(1)
    log(restore_audio_settings())
    log("Audio latency tuner stopped.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="FLASH reversible PipeWire latency tuner."
    )
    parser.add_argument(
        "command", nargs="?", choices=("status", "apply", "restore", "daemon"),
        default="status",
    )
    args = parser.parse_args()
    if os.geteuid() == 0:
        print("Run audio commands as your normal desktop user, not sudo.", file=sys.stderr)
        return 1
    if args.command == "status":
        settings = read_settings()
        print(json.dumps({
            "version": VERSION,
            "pipewire_available": settings is not None,
            "settings": settings or {},
            "estimated_graph_quantum_ms": estimated_latency_ms(settings) if settings else None,
            "xruns": read_xrun_count(),
            "saved_state": load_state() or {},
            "min_quantum_frames": MIN_QUANTUM,
            "startup_target_frames": START_QUANTUM,
            "max_quantum_frames": MAX_QUANTUM,
        }, indent=2, sort_keys=True))
        return 0
    if args.command == "apply":
        result = apply_cycle()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("active") else 1
    if args.command == "restore":
        print(restore_audio_settings())
        return 0
    return run_daemon()


if __name__ == "__main__":
    raise SystemExit(main())
