#!/usr/bin/env python3
"""Generate original Windows 10-inspired desktop event sounds.

The generated WAVs are original procedural assets, not copies of Microsoft audio.
When the user has a local Windows/Media folder, the FLASH shell installer can
replace matching generated event IDs with the user's own Windows WAV files.
"""

from __future__ import annotations

# FLASH_WINDOWS10_ORIGINAL_SOUND_GENERATOR_V1
GENERATOR_VERSION = 2

import argparse
import math
import os
import sys
import wave
from array import array
from pathlib import Path
from typing import Iterable

SAMPLE_RATE = 48_000
CHANNELS = 2
SAMPLE_WIDTH = 2
MARKER = "# FLASH_WINDOWS10_ORIGINAL_SOUND_GENERATOR_V1"


def tone(
    start: float,
    duration: float,
    start_hz: float,
    end_hz: float | None = None,
    level: float = 0.18,
    pan: float = 0.0,
    decay: float = 2.4,
    attack: float = 0.004,
    release: float = 0.045,
) -> tuple[float, float, float, float, float, float, float, float, float]:
    """Describe one deterministic, softly band-limited synthetic tone."""
    if end_hz is None:
        end_hz = start_hz
    return (start, duration, start_hz, end_hz, level, pan, decay, attack, release)


def event(
    duration: float,
    *notes: tuple[float, float, float, float, float, float, float, float, float],
) -> tuple[float, tuple[tuple[float, float, float, float, float, float, float, float, float], ...]]:
    return duration, tuple(notes)


# The motifs use restrained sine/second-harmonic synthesis and are authored for
# this project. They are Windows 10-style UI feedback, not Microsoft recordings.
EVENTS = {
    "desktop-login": event(
        1.95,
        tone(0.00, 0.52, 493.88, 523.25, 0.12, -0.10, 1.5),
        tone(0.20, 0.60, 587.33, 659.25, 0.13, 0.05, 1.7),
        tone(0.48, 0.68, 698.46, 783.99, 0.14, 0.10, 1.8),
        tone(0.78, 1.05, 880.00, 1046.50, 0.15, 0.00, 2.0),
    ),
    "desktop-logout": event(
        1.30,
        tone(0.00, 0.48, 880.00, 783.99, 0.12, 0.08, 2.6),
        tone(0.28, 0.55, 698.46, 587.33, 0.13, -0.08, 2.8),
        tone(0.62, 0.62, 523.25, 440.00, 0.14, 0.00, 3.0),
    ),
    "button-pressed": event(
        0.060,
        tone(0.000, 0.052, 2350.0, 980.0, 0.23, 0.00, 26.0, 0.0008, 0.030),
    ),
    "button-released": event(
        0.055,
        tone(0.000, 0.047, 1400.0, 1780.0, 0.12, 0.00, 28.0, 0.001, 0.028),
    ),
    "window-new": event(
        0.47,
        tone(0.00, 0.22, 659.25, 740.00, 0.12, -0.10, 5.0),
        tone(0.14, 0.30, 880.00, 987.77, 0.13, 0.10, 4.5),
    ),
    "window-close": event(
        0.42,
        tone(0.00, 0.27, 987.77, 740.00, 0.12, 0.08, 5.0),
        tone(0.13, 0.29, 740.00, 587.33, 0.12, -0.08, 5.5),
    ),
    "window-minimized": event(
        0.31,
        tone(0.00, 0.27, 880.00, 440.00, 0.14, 0.00, 7.0),
    ),
    "window-unminimized": event(
        0.31,
        tone(0.00, 0.27, 440.00, 880.00, 0.14, 0.00, 7.0),
    ),
    "window-maximized": event(
        0.36,
        tone(0.00, 0.30, 523.25, 1046.50, 0.13, 0.00, 6.5),
    ),
    "window-unmaximized": event(
        0.36,
        tone(0.00, 0.30, 1046.50, 523.25, 0.13, 0.00, 6.5),
    ),
    "dialog-error": event(
        0.55,
        tone(0.00, 0.28, 310.00, 290.00, 0.17, -0.05, 3.5),
        tone(0.20, 0.33, 246.94, 233.08, 0.16, 0.05, 3.8),
    ),
    "dialog-warning": event(
        0.52,
        tone(0.00, 0.20, 587.33, 587.33, 0.12, -0.08, 4.0),
        tone(0.24, 0.23, 493.88, 440.00, 0.13, 0.08, 4.0),
    ),
    "dialog-information": event(
        0.48,
        tone(0.00, 0.33, 783.99, 783.99, 0.12, -0.08, 4.2),
        tone(0.17, 0.30, 987.77, 987.77, 0.11, 0.08, 4.2),
    ),
    "dialog-question": event(
        0.44,
        tone(0.00, 0.35, 523.25, 698.46, 0.13, 0.00, 4.5),
    ),
    "dialog-ok": event(
        0.37,
        tone(0.00, 0.24, 659.25, 783.99, 0.12, -0.08, 5.0),
        tone(0.12, 0.24, 880.00, 1046.50, 0.12, 0.08, 5.0),
    ),
    "dialog-cancel": event(
        0.32,
        tone(0.00, 0.26, 587.33, 440.00, 0.12, 0.00, 5.5),
    ),
    "menu-popup": event(
        0.16,
        tone(0.00, 0.13, 520.0, 760.0, 0.075, 0.00, 13.0, 0.002, 0.035),
    ),
    "menu-popdown": event(
        0.16,
        tone(0.00, 0.13, 760.0, 520.0, 0.075, 0.00, 13.0, 0.002, 0.035),
    ),
    "menu-click": event(
        0.060,
        tone(0.00, 0.050, 1850.0, 1250.0, 0.14, 0.00, 26.0, 0.001, 0.028),
    ),
    "button-toggle-on": event(
        0.14,
        tone(0.00, 0.12, 620.0, 880.0, 0.10, 0.00, 12.0),
    ),
    "button-toggle-off": event(
        0.14,
        tone(0.00, 0.12, 880.0, 620.0, 0.10, 0.00, 12.0),
    ),
    "notebook-tab-changed": event(
        0.12,
        tone(0.00, 0.095, 1174.66, 1046.50, 0.09, 0.00, 16.0),
    ),
    "device-added": event(
        0.53,
        tone(0.00, 0.25, 587.33, 698.46, 0.13, -0.08, 4.0),
        tone(0.22, 0.30, 783.99, 987.77, 0.14, 0.08, 4.2),
    ),
    "device-removed": event(
        0.48,
        tone(0.00, 0.26, 783.99, 587.33, 0.13, 0.08, 4.0),
        tone(0.20, 0.27, 523.25, 392.00, 0.13, -0.08, 4.3),
    ),
    "trash-empty": event(
        0.28,
        tone(0.00, 0.24, 720.0, 360.0, 0.11, 0.00, 8.0),
    ),
    "file-trash": event(
        0.22,
        tone(0.00, 0.18, 920.0, 520.0, 0.10, 0.00, 10.0),
    ),
    "complete-copy": event(
        0.48,
        tone(0.00, 0.20, 659.25, 783.99, 0.10, -0.08, 5.0),
        tone(0.18, 0.28, 783.99, 987.77, 0.12, 0.08, 5.0),
    ),
    "complete": event(
        0.48,
        tone(0.00, 0.19, 587.33, 698.46, 0.11, -0.08, 5.0),
        tone(0.17, 0.29, 783.99, 880.00, 0.12, 0.08, 5.0),
    ),
    "message-new-instant": event(
        0.37,
        tone(0.00, 0.30, 880.00, 1046.50, 0.11, 0.00, 4.8),
    ),
    "message-new-email": event(
        0.48,
        tone(0.00, 0.22, 698.46, 880.00, 0.11, -0.08, 4.8),
        tone(0.20, 0.28, 987.77, 1174.66, 0.10, 0.08, 4.8),
    ),
    "bell-window-system": event(
        0.55,
        tone(0.00, 0.52, 1046.50, 1046.50, 0.12, 0.00, 3.8, 0.002, 0.14),
        tone(0.018, 0.48, 1567.98, 1567.98, 0.035, 0.00, 4.2, 0.002, 0.13),
    ),
}

ALIASES = {
    "system-bootup": "desktop-login",
    "system-ready": "desktop-login",
    "system-shutdown": "desktop-logout",
    "window-inactive-click": "button-pressed",
}


def synthesize(
    duration: float,
    notes: Iterable[
        tuple[float, float, float, float, float, float, float, float, float]
    ],
) -> bytes:
    frames = max(1, int(round(duration * SAMPLE_RATE)))
    left = [0.0] * frames
    right = [0.0] * frames

    for (
        start,
        note_duration,
        start_hz,
        end_hz,
        level,
        pan,
        decay,
        attack,
        release,
    ) in notes:
        start_frame = max(0, int(start * SAMPLE_RATE))
        note_frames = max(1, int(note_duration * SAMPLE_RATE))
        end_frame = min(frames, start_frame + note_frames)
        pan = max(-0.85, min(0.85, pan))
        left_gain = math.sqrt((1.0 - pan) * 0.5)
        right_gain = math.sqrt((1.0 + pan) * 0.5)
        attack = max(0.0005, attack)
        release = max(0.0005, release)
        sweep = end_hz - start_hz

        for frame in range(start_frame, end_frame):
            local = (frame - start_frame) / SAMPLE_RATE
            phase = 2.0 * math.pi * (
                start_hz * local + 0.5 * sweep * local * local / note_duration
            )
            fade_in = min(1.0, local / attack)
            fade_out = min(1.0, max(0.0, note_duration - local) / release)
            envelope = fade_in * fade_out * math.exp(-decay * local)
            sample = (
                math.sin(phase)
                + 0.16 * math.sin(2.0 * phase)
                + 0.045 * math.sin(3.0 * phase)
            ) * level * envelope
            left[frame] += sample * left_gain
            right[frame] += sample * right_gain

    peak = max(
        max((abs(value) for value in left), default=0.0),
        max((abs(value) for value in right), default=0.0),
    )
    gain = 0.0 if peak == 0.0 else min(1.0, 0.78 / peak)
    samples = array("h")
    for left_sample, right_sample in zip(left, right):
        samples.append(int(max(-1.0, min(1.0, left_sample * gain)) * 32767))
        samples.append(int(max(-1.0, min(1.0, right_sample * gain)) * 32767))
    if sys.byteorder != "little":
        samples.byteswap()
    return samples.tobytes()


def write_event(output_dir: Path, name: str, force: bool) -> bool:
    target = output_dir / f"{name}.wav"
    metadata = output_dir / f"{name}.sound"
    if target.is_symlink() or metadata.is_symlink():
        raise OSError(f"refusing to write through a symbolic link: {target}")
    if target.exists() and not force:
        return False

    duration, notes = EVENTS[name]
    frames = synthesize(duration, notes)
    temporary = output_dir / f".{name}.wav.tmp"
    try:
        with wave.open(str(temporary), "wb") as audio:
            audio.setnchannels(CHANNELS)
            audio.setsampwidth(SAMPLE_WIDTH)
            audio.setframerate(SAMPLE_RATE)
            audio.writeframes(frames)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass

    if not metadata.exists():
        description = name.replace("-", " ").capitalize()
        metadata.write_text(
            "[Sound Data]\n"
            f"DisplayName=FLASH Windows 10-inspired {description}\n",
            encoding="utf-8",
        )
    return True


def generate(output_dir: Path, force: bool = False) -> int:
    if output_dir.is_symlink():
        raise OSError(f"refusing to use a symbolic-link sound directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    created = 0
    for name in sorted(EVENTS):
        created += int(write_event(output_dir, name, force))

    for alias, original in sorted(ALIASES.items()):
        alias_path = output_dir / f"{alias}.wav"
        metadata = output_dir / f"{alias}.sound"
        if alias_path.is_symlink() or metadata.is_symlink():
            raise OSError(f"refusing to write through a symbolic link: {alias_path}")
        if alias_path.exists() and not force:
            continue
        data = (output_dir / f"{original}.wav").read_bytes()
        temporary = output_dir / f".{alias}.wav.tmp"
        try:
            temporary.write_bytes(data)
            os.replace(temporary, alias_path)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        metadata.write_text(
            "[Sound Data]\n"
            f"DisplayName=FLASH Windows 10-inspired {alias.replace('-', ' ')}\n",
            encoding="utf-8",
        )
        created += 1
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace existing WAV files (default preserves local Windows imports)",
    )
    args = parser.parse_args()
    try:
        created = generate(args.output_dir, force=args.force)
    except (OSError, ValueError) as error:
        print(f"[FLASH][ERROR] {error}", file=sys.stderr)
        return 1
    print(
        f"[FLASH][INFO] Generated {created} original Windows 10-inspired "
        f"sound events in {args.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
