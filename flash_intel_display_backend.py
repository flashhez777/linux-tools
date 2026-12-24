#!/usr/bin/env python3
"""Read-only display inventory, EDID decoding and guarded connector/color helpers.

Mutable display properties are deliberately limited to documented, reversible
connector controls. This module never writes sysfs, DRM registers, or firmware.
"""
from __future__ import annotations

import math
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

DRM_ROOT = Path("/sys/class/drm")
MAX_ICC_BYTES = 64 * 1024 * 1024
EDID_HEADER = bytes.fromhex("00 ff ff ff ff ff ff 00")

# Only documented, user-facing connector properties are eligible for editing.
# Unknown/vendor properties and link/protection/status properties remain read-only.
SAFE_CONNECTOR_PROPERTIES = {
    "broadcast rgb": "enum",
    "colorspace": "enum",
    "scaling mode": "enum",
    "content type": "enum",
    "underscan": "enum",
    "underscan hborder": "range",
    "underscan vborder": "range",
    "max bpc": "range",
    "privacy-screen sw-state": "enum",
}

READ_ONLY_CONNECTOR_PROPERTIES = {
    "link-status", "vrr_capable", "vrr_enabled", "hdr_output_metadata",
    "content protection", "hdcp_content_type",
}



CUSTOM_MODE_MIN_WIDTH = 320
CUSTOM_MODE_MAX_WIDTH = 16384
CUSTOM_MODE_MIN_HEIGHT = 240
CUSTOM_MODE_MAX_HEIGHT = 8640
CUSTOM_MODE_MIN_REFRESH_HZ = 24.0
CUSTOM_MODE_MAX_REFRESH_HZ = 360.0
CUSTOM_MODE_MAX_PIXEL_CLOCK_MHZ = 2000.0
SCALING_MODE_LABELS = {
    "full": "Stretched",
    "full aspect": "Aspect ratio",
    "center": "No scaling (centered)",
    "none": "No scaling",
}


def scaling_mode_choices(values: list[object]) -> list[dict[str, str]]:
    """Map only driver-advertised RandR scaling modes to user-facing labels."""
    if not isinstance(values, list):
        return []
    choices: list[dict[str, str]] = []
    used_labels: set[str] = set()
    for item in values:
        value = str(item).strip()
        if not value or len(value) > 64:
            continue
        label = SCALING_MODE_LABELS.get(value.casefold(), value)
        if label in used_labels:
            label = f"{label} ({value})"
        used_labels.add(label)
        choices.append({"label": label, "value": value})
    return choices


CVT_MODELINE_FLAGS = {"-hsync", "+hsync", "-vsync", "+vsync", "interlace", "doublescan"}


def validate_custom_mode_request(width: int, height: int, refresh_hz: float) -> dict[str, int | float]:
    """Validate bounded CVT dimensions/rate before calling the external generator."""
    if isinstance(width, bool) or not isinstance(width, int):
        raise ValueError("Custom resolution width must be an integer.")
    if isinstance(height, bool) or not isinstance(height, int):
        raise ValueError("Custom resolution height must be an integer.")
    if not CUSTOM_MODE_MIN_WIDTH <= width <= CUSTOM_MODE_MAX_WIDTH:
        raise ValueError(
            f"Width must be between {CUSTOM_MODE_MIN_WIDTH} and {CUSTOM_MODE_MAX_WIDTH} pixels."
        )
    if not CUSTOM_MODE_MIN_HEIGHT <= height <= CUSTOM_MODE_MAX_HEIGHT:
        raise ValueError(
            f"Height must be between {CUSTOM_MODE_MIN_HEIGHT} and {CUSTOM_MODE_MAX_HEIGHT} pixels."
        )
    if width * height > 80_000_000:
        raise ValueError("Custom resolution exceeds the 80-megapixel safety limit.")
    if isinstance(refresh_hz, bool):
        raise ValueError("Refresh rate must be a number.")
    try:
        refresh = float(refresh_hz)
    except (TypeError, ValueError) as exc:
        raise ValueError("Refresh rate must be a number.") from exc
    if not 0 < refresh or not CUSTOM_MODE_MIN_REFRESH_HZ <= refresh <= CUSTOM_MODE_MAX_REFRESH_HZ:
        raise ValueError(
            f"Refresh rate must be between {CUSTOM_MODE_MIN_REFRESH_HZ:g} and {CUSTOM_MODE_MAX_REFRESH_HZ:g} Hz."
        )
    return {"width": width, "height": height, "refresh_hz": round(refresh, 3)}


def validate_xrandr_scale(value: str) -> str:
    """Validate an XRandR XxY transform without permitting malformed or extreme values."""
    if not isinstance(value, str):
        raise ValueError("Desktop scaling must be an XxY value.")
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)x([0-9]+(?:\.[0-9]+)?)\s*", value)
    if not match:
        raise ValueError("Desktop scaling must use the format XxY, for example 1.0x1.0.")
    horizontal, vertical = map(float, match.groups())
    if not all(0.25 <= item <= 4.0 for item in (horizontal, vertical)):
        raise ValueError("Each desktop scaling axis must be between 0.25x and 4.0x.")
    return f"{horizontal:g}x{vertical:g}"


def build_xrandr_mode_command(
    output: str,
    mode_name: str,
    rotation: str | None,
    scale: str | None,
    rate: str | float | None = None,
    *,
    dry_run: bool = False,
) -> list[str]:
    """Build a validated XRandR mode command without pinning a CRTC.

    Identity scaling is deliberately omitted. Passing --scale 1x1 is an
    unnecessary transform/CRTC reconfiguration and can make drivers reject an
    otherwise valid mode change with "Configure crtc N failed".
    """
    if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output):
        raise ValueError("Invalid XRandR output name.")
    if not isinstance(mode_name, str) or not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", mode_name):
        raise ValueError("Invalid XRandR mode name.")
    args = ["xrandr"]
    if dry_run:
        args.append("--dryrun")
    args.extend(["--output", output, "--mode", mode_name])
    if rate is not None and str(rate).strip():
        try:
            numeric_rate = float(rate)
        except (TypeError, ValueError) as exc:
            raise ValueError("Refresh rate must be a finite number.") from exc
        if not math.isfinite(numeric_rate) or not 1.0 <= numeric_rate <= 1000.0:
            raise ValueError("Refresh rate must be between 1 and 1000 Hz.")
        args.extend(["--rate", f"{numeric_rate:g}"])
    if rotation is not None:
        if rotation not in {"normal", "left", "right", "inverted"}:
            raise ValueError("Rotation must be normal, left, right, or inverted.")
        args.extend(["--rotate", rotation])
    if scale is not None:
        normalized_scale = validate_xrandr_scale(scale)
        if normalized_scale != "1x1":
            args.extend(["--scale", normalized_scale])
    return args


def _is_identity_transform(matrix: list[float] | tuple[float, ...] | None) -> bool:
    if matrix is None or len(matrix) != 9:
        return True
    identity = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    try:
        return all(abs(float(left) - right) <= 1e-7 for left, right in zip(matrix, identity))
    except (TypeError, ValueError):
        return False


def build_xrandr_scale_command(
    output: str,
    scale: str,
    *,
    current_transform: list[float] | tuple[float, ...] | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Build a separate XRandR transform command.

    Identity is a no-op unless a non-identity current transform is supplied;
    in that case --transform none explicitly clears the old transform.
    """
    if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output):
        raise ValueError("Invalid XRandR output name.")
    normalized_scale = validate_xrandr_scale(scale)
    if normalized_scale == "1x1":
        if _is_identity_transform(current_transform):
            return []
        transform_args = ["--transform", "none"]
    else:
        transform_args = ["--scale", normalized_scale]
    args = ["xrandr"]
    if dry_run:
        args.append("--dryrun")
    args.extend(["--output", output, *transform_args])
    return args


def _xrandr_result_error(result: Any) -> str:
    stderr = str(getattr(result, "stderr", "") or "").strip()
    stdout = str(getattr(result, "stdout", "") or "").strip()
    return stderr or stdout or "XRandR rejected the requested configuration."


def run_xrandr_mode_transaction(
    output: str,
    mode_name: str,
    rotation: str | None,
    scale: str,
    rate: str | float | None = None,
    *,
    old_mode: str | None = None,
    old_rate: str | float | None = None,
    old_rotation: str | None = None,
    old_transform: list[float] | tuple[float, ...] | None = None,
    runner: Any = subprocess.run,
) -> dict[str, Any]:
    """Preflight and apply timing first, then the optional output transform.

    RandR automatically chooses a compatible CRTC. FLASH never supplies a
    numeric CRTC ID. Identity transforms are skipped unless the captured old
    transform proves a previous non-identity transform must be cleared.
    """
    calls: list[list[str]] = []
    rollback_succeeded: bool | None = None
    rollback_error = ""
    mode_applied = False
    mode_attempted = False

    def execute(args: list[str], timeout: int) -> Any:
        calls.append(list(args))
        return runner(
            args, text=True, capture_output=True, timeout=timeout,
            check=False, shell=False,
        )

    def rollback() -> bool:
        nonlocal rollback_error
        if not old_mode or not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", old_mode):
            rollback_error = "No valid previous mode was captured."
            return False
        try:
            restore = build_xrandr_mode_command(
                output, old_mode, old_rotation, None, rate=old_rate,
            )
            restored = execute(restore, 20)
            if getattr(restored, "returncode", 1) != 0:
                rollback_error = _xrandr_result_error(restored)
                return False
            if old_transform is not None:
                if _is_identity_transform(old_transform):
                    transform_args = ["--transform", "none"]
                else:
                    transform_args = build_xrandr_transform_args(list(old_transform))
                if transform_args:
                    transformed = execute(
                        ["xrandr", "--output", output, *transform_args], 15,
                    )
                    if getattr(transformed, "returncode", 1) != 0:
                        rollback_error = _xrandr_result_error(transformed)
                        return False
            return True
        except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
            rollback_error = str(exc)
            return False

    def failure(stage: str, result: Any, *, should_rollback: bool) -> dict[str, Any]:
        nonlocal rollback_succeeded
        error = _xrandr_result_error(result)
        if should_rollback and mode_attempted:
            rollback_succeeded = rollback()
        return {
            "status": "failed",
            "stage": stage,
            "error": error,
            "rollback_succeeded": rollback_succeeded,
            "rollback_error": rollback_error,
            "commands": calls,
        }

    try:
        mode_args = build_xrandr_mode_command(
            output, mode_name, rotation, None, rate=rate,
        )
        preflight = execute(["xrandr", "--dryrun", *mode_args[1:]], 15)
        if getattr(preflight, "returncode", 1) != 0:
            return failure("preflight-mode", preflight, should_rollback=False)

        mode_attempted = True
        applied = execute(mode_args, 20)
        if getattr(applied, "returncode", 1) != 0:
            return failure("apply-mode", applied, should_rollback=True)
        mode_applied = True

        scale_args = build_xrandr_scale_command(
            output, scale, current_transform=old_transform,
        )
        if scale_args:
            scale_preflight = execute(
                ["xrandr", "--dryrun", *scale_args[1:]], 15,
            )
            if getattr(scale_preflight, "returncode", 1) != 0:
                return failure("preflight-scale", scale_preflight, should_rollback=True)
            scaled = execute(scale_args, 20)
            if getattr(scaled, "returncode", 1) != 0:
                return failure("apply-scale", scaled, should_rollback=True)

        return {
            "status": "applied",
            "stage": "complete",
            "error": "",
            "rollback_succeeded": None,
            "rollback_error": "",
            "commands": calls,
        }
    except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
        if mode_applied:
            rollback_succeeded = rollback()
        return {
            "status": "failed",
            "stage": "execution",
            "error": str(exc),
            "rollback_succeeded": rollback_succeeded,
            "rollback_error": rollback_error,
            "commands": calls,
        }


def parse_xrandr_layout(query_text: str) -> dict[str, Any]:
    """Parse active screen geometry and connected outputs from xrandr --query."""
    if not isinstance(query_text, str):
        raise ValueError("XRandR query output must be text.")
    screen: dict[str, Any] = {"current": None, "maximum": None}
    screen_match = re.search(
        r"(?m)^Screen\s+\d+:\s+minimum\s+\d+\s+x\s+\d+,\s+"
        r"current\s+(\d+)\s+x\s+(\d+),\s+maximum\s+(\d+)\s+x\s+(\d+)",
        query_text,
    )
    if screen_match:
        screen["current"] = (int(screen_match.group(1)), int(screen_match.group(2)))
        screen["maximum"] = (int(screen_match.group(3)), int(screen_match.group(4)))

    outputs: dict[str, dict[str, Any]] = {}
    for line in query_text.splitlines():
        match = re.match(
            r"^([A-Za-z0-9._:-]{1,64})\s+connected\b(.*)$",
            line,
        )
        if not match:
            continue
        name, rest = match.groups()
        geometry = re.search(r"(?<!\d)(\d{2,5})x(\d{2,5})([+-]\d+)([+-]\d+)", rest)
        outputs[name] = {
            "name": name,
            "primary": bool(re.search(r"\bprimary\b", rest)),
            "connected": True,
            "width": int(geometry.group(1)) if geometry else None,
            "height": int(geometry.group(2)) if geometry else None,
            "position": (
                int(geometry.group(3)), int(geometry.group(4))
            ) if geometry else None,
        }
    return {"screen": screen, "outputs": outputs}


def build_xrandr_position_command(
    output: str,
    relation: str,
    *,
    reference: str | None = None,
    position: tuple[int, int] | list[int] | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Build a safe relative or absolute output-position command."""
    if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output):
        raise ValueError("Invalid XRandR output name.")
    args = ["xrandr"]
    if dry_run:
        args.append("--dryrun")
    args.extend(["--output", output])
    if relation in {"left-of", "right-of", "above", "below", "same-as"}:
        if not isinstance(reference, str) or not re.fullmatch(
            r"[A-Za-z0-9._:-]{1,64}", reference
        ):
            raise ValueError("A valid reference output is required for relative positioning.")
        if reference == output:
            raise ValueError("An output cannot be positioned relative to itself.")
        args.extend([f"--{relation}", reference])
    elif relation == "absolute":
        if not isinstance(position, (tuple, list)) or len(position) != 2:
            raise ValueError("Absolute output positioning requires an X/Y coordinate pair.")
        x, y = position
        if any(isinstance(value, bool) or not isinstance(value, int) for value in (x, y)):
            raise ValueError("Output X/Y positions must be integers.")
        if any(not -32768 <= value <= 32768 for value in (x, y)):
            raise ValueError("Output X/Y coordinates must be between -32768 and 32768.")
        args.extend(["--pos", f"{x}x{y}"])
    else:
        raise ValueError("Position relation must be left-of, right-of, above, below, same-as or absolute.")
    return args


def build_xrandr_primary_command(output: str, *, dry_run: bool = False) -> list[str]:
    """Build a validated command to mark one connected output as primary."""
    if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", output):
        raise ValueError("Invalid XRandR output name.")
    args = ["xrandr"]
    if dry_run:
        args.append("--dryrun")
    args.extend(["--output", output, "--primary"])
    return args


def run_xrandr_position_transaction(
    output: str,
    relation: str,
    *,
    reference: str | None = None,
    position: tuple[int, int] | list[int] | None = None,
    old_position: tuple[int, int] | list[int] | None = None,
    runner: Any = subprocess.run,
) -> dict[str, Any]:
    """Preflight and apply output positioning, restoring its last position on failure."""
    calls: list[list[str]] = []

    def execute(args: list[str], timeout: int) -> Any:
        calls.append(list(args))
        return runner(
            args, text=True, capture_output=True, timeout=timeout,
            check=False, shell=False,
        )

    try:
        command = build_xrandr_position_command(
            output, relation, reference=reference, position=position,
        )
        preflight = execute(["xrandr", "--dryrun", *command[1:]], 15)
        if getattr(preflight, "returncode", 1) != 0:
            return {
                "status": "failed", "stage": "preflight-position",
                "error": _xrandr_result_error(preflight),
                "rollback_succeeded": None, "commands": calls,
            }
        applied = execute(command, 20)
        if getattr(applied, "returncode", 1) == 0:
            return {
                "status": "applied", "stage": "complete",
                "error": "", "rollback_succeeded": None, "commands": calls,
            }
        rollback_succeeded: bool | None = None
        rollback_error = ""
        if old_position is not None:
            try:
                restore = build_xrandr_position_command(
                    output, "absolute", position=old_position,
                )
                restored = execute(restore, 20)
                rollback_succeeded = getattr(restored, "returncode", 1) == 0
                if not rollback_succeeded:
                    rollback_error = _xrandr_result_error(restored)
            except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
                rollback_succeeded = False
                rollback_error = str(exc)
        return {
            "status": "failed", "stage": "apply-position",
            "error": _xrandr_result_error(applied),
            "rollback_succeeded": rollback_succeeded,
            "rollback_error": rollback_error,
            "commands": calls,
        }
    except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
        return {
            "status": "failed", "stage": "execution",
            "error": str(exc), "rollback_succeeded": None,
            "commands": calls,
        }


def parse_xrandr_output_rotation(output_block: str) -> str | None:
    """Read the active rotation token, not the list of supported rotations."""
    if not isinstance(output_block, str) or not output_block:
        return None
    header = output_block.splitlines()[0]
    outside_parentheses = re.sub(r"\([^)]*\)", " ", header)
    parts = outside_parentheses.split()
    if len(parts) < 3 or parts[1] != "connected":
        return None
    for token in parts[2:]:
        if token in {"normal", "left", "right", "inverted"}:
            return token
    return None


def parse_xrandr_transform(output_block: str) -> list[float] | None:
    """Parse the nine-value RandR transform matrix from one verbose output block."""
    if not isinstance(output_block, str):
        return None
    lines = output_block.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)Transform:\s*(.*)$", line)
        if not match:
            continue
        base_indent = len(match.group(1))
        values: list[float] = []
        candidates = [match.group(2), *lines[index + 1:]]
        for candidate_index, candidate in enumerate(candidates):
            if candidate_index:
                if not candidate.strip():
                    continue
                indent = len(candidate) - len(candidate.lstrip())
                if indent <= base_indent:
                    break
                if re.match(r"^\s*[A-Za-z][A-Za-z0-9 _-]*:", candidate):
                    break
            for token in re.findall(
                r"(?<![A-Za-z])[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?",
                candidate,
            ):
                try:
                    value = float(token)
                except ValueError:
                    return None
                if not math.isfinite(value):
                    return None
                values.append(value)
                if len(values) == 9:
                    return values
                if len(values) > 9:
                    return None
        return None
    return None


def build_xrandr_transform_args(matrix: list[float] | tuple[float, ...] | None) -> list[str]:
    """Convert a validated RandR 3x3 matrix into --transform argv."""
    if matrix is None:
        return []
    if not isinstance(matrix, (list, tuple)) or len(matrix) != 9:
        raise ValueError("An XRandR transform must contain exactly nine numbers.")
    values: list[str] = []
    for item in matrix:
        if isinstance(item, bool):
            raise ValueError("An XRandR transform must contain finite numeric values.")
        try:
            number = float(item)
        except (TypeError, ValueError) as exc:
            raise ValueError("An XRandR transform must contain finite numeric values.") from exc
        if not math.isfinite(number) or abs(number) > 10000:
            raise ValueError("An XRandR transform contains an out-of-range value.")
        values.append(f"{number:.12g}")
    if _is_identity_transform([float(item) for item in values]):
        return ["--transform", "none"]
    return ["--transform", ",".join(values)]


def add_edid_detailed_timing(raw: bytes, modeline: dict[str, Any]) -> bytes:
    """Return a checksum-correct EDID with one CVT DTD in an unused base descriptor.

    This creates an EDID override file payload. It never writes monitor EEPROM or
    activates a kernel/boot override. Only an all-zero 18-byte base descriptor is
    considered free; existing monitor descriptors and extension blocks are kept.
    """
    if not isinstance(raw, bytes):
        raise ValueError("EDID input must be immutable bytes.")
    info = parse_edid(raw)
    if not info.get("checksum_valid"):
        raise ValueError("Cannot export an EDID override from a checksum-invalid source EDID.")
    if raw[126] != len(raw) // 128 - 1:
        raise ValueError("EDID extension count does not match the supplied EDID data.")
    if not isinstance(modeline, dict):
        raise ValueError("A parsed CVT modeline is required.")
    try:
        pixel_clock_mhz = float(modeline["pixel_clock_mhz"])
        timing = modeline["timings"]
        flags = [str(flag).casefold() for flag in modeline.get("flags", [])]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("The custom modeline is incomplete.") from exc
    if not math.isfinite(pixel_clock_mhz) or not 0 < pixel_clock_mhz <= 655.35:
        raise ValueError("EDID detailed timings support pixel clocks up to 655.35 MHz.")
    if not isinstance(timing, (list, tuple)) or len(timing) != 8:
        raise ValueError("The custom modeline must contain eight timing integers.")
    if any(isinstance(value, bool) or not isinstance(value, int) or value <= 0 for value in timing):
        raise ValueError("The custom modeline contains invalid timing values.")
    hdisplay, hsync_start, hsync_end, htotal, vdisplay, vsync_start, vsync_end, vtotal = timing
    if not (hdisplay < hsync_start < hsync_end < htotal and
            vdisplay < vsync_start < vsync_end < vtotal):
        raise ValueError("The custom modeline timing sequence is invalid.")
    if "doublescan" in flags:
        raise ValueError("EDID export does not support doublescan modelines.")
    allowed_flags = {"-hsync", "+hsync", "-vsync", "+vsync", "interlace"}
    if any(flag not in allowed_flags for flag in flags):
        raise ValueError("The custom modeline contains unsupported EDID sync flags.")

    hblank, vblank = htotal - hdisplay, vtotal - vdisplay
    hsync_offset, hsync_width = hsync_start - hdisplay, hsync_end - hsync_start
    vsync_offset, vsync_width = vsync_start - vdisplay, vsync_end - vsync_start
    if (hdisplay > 4095 or hblank > 4095 or vdisplay > 4095 or vblank > 4095 or
            hsync_offset > 1023 or hsync_width > 1023 or
            vsync_offset > 63 or vsync_width > 63):
        raise ValueError("The custom timing exceeds EDID detailed-timing field limits.")

    clock_units = int(round(pixel_clock_mhz * 100))
    if not 1 <= clock_units <= 65535:
        raise ValueError("The custom pixel clock cannot be represented in an EDID descriptor.")
    dtd = bytearray(18)
    dtd[0:2] = clock_units.to_bytes(2, "little")
    dtd[2] = hdisplay & 0xFF
    dtd[3] = hblank & 0xFF
    dtd[4] = ((hdisplay >> 8) << 4) | (hblank >> 8)
    dtd[5] = vdisplay & 0xFF
    dtd[6] = vblank & 0xFF
    dtd[7] = ((vdisplay >> 8) << 4) | (vblank >> 8)
    dtd[8] = hsync_offset & 0xFF
    dtd[9] = hsync_width & 0xFF
    dtd[10] = ((vsync_offset & 0x0F) << 4) | (vsync_width & 0x0F)
    dtd[11] = (
        ((hsync_offset >> 8) & 0x03) << 6 |
        ((hsync_width >> 8) & 0x03) << 4 |
        ((vsync_offset >> 4) & 0x03) << 2 |
        ((vsync_width >> 4) & 0x03)
    )
    image_width_mm, image_height_mm = raw[21] * 10, raw[22] * 10
    dtd[12] = image_width_mm & 0xFF
    dtd[13] = image_height_mm & 0xFF
    dtd[14] = ((image_width_mm >> 8) << 4) | (image_height_mm >> 8)
    dtd[15] = 0
    dtd[16] = 0x18
    if "+hsync" in flags:
        dtd[16] |= 0x02
    if "+vsync" in flags:
        dtd[16] |= 0x04
    if "interlace" in flags:
        dtd[16] |= 0x80
    dtd[17] = 0

    free_offset = next(
        (offset for offset in range(54, 126, 18)
         if raw[offset:offset + 18] == bytes(18)),
        None,
    )
    if free_offset is None:
        raise ValueError("The EDID base block has no unused detailed-timing descriptor slot.")
    patched = bytearray(raw)
    patched[free_offset:free_offset + 18] = dtd
    patched[127] = (-sum(patched[:127])) & 0xFF
    verified = parse_edid(bytes(patched))
    if not verified.get("checksum_valid"):
        raise ValueError("Generated EDID checksum verification failed.")
    return bytes(patched)



def select_optimal_mode(
    modes: list[tuple[str, float, bool, bool]] | list[dict[str, Any]],
    preferred_timing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Choose a safe server-advertised monitor mode without inventing timings.

    Priority: EDID preferred detailed timing, then XRandR's preferred mode,
    then the largest advertised pixel area. Within the selected resolution,
    choose the highest refresh rate advertised by the active display server.
    """
    candidates: list[dict[str, Any]] = []
    for item in modes:
        try:
            if isinstance(item, dict):
                mode = str(item.get("mode", item.get("resolution", "")))
                refresh = float(item.get("refresh_hz", item.get("rate")))
                is_preferred = bool(item.get("preferred", False))
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                mode = str(item[0])
                refresh = float(item[1])
                is_preferred = bool(item[3]) if len(item) >= 4 else False
            else:
                continue
            match = re.fullmatch(r"(\d{3,5})x(\d{3,5})", mode)
            if not match or not math.isfinite(refresh) or not 24.0 <= refresh <= 1000.0:
                continue
            width, height = int(match.group(1)), int(match.group(2))
            if width < 320 or height < 240 or width > 16384 or height > 8640:
                continue
            candidates.append({
                "mode": mode,
                "width": width,
                "height": height,
                "pixels": width * height,
                "refresh_hz": refresh,
                "preferred": is_preferred,
            })
        except (TypeError, ValueError, OverflowError):
            continue
    if not candidates:
        raise ValueError("The connected display has no usable XRandR modes to select automatically.")

    preferred_dimensions = None
    if isinstance(preferred_timing, dict):
        try:
            width = int(preferred_timing["width"])
            height = int(preferred_timing["height"])
            if 320 <= width <= 16384 and 240 <= height <= 8640:
                preferred_dimensions = (width, height)
        except (KeyError, TypeError, ValueError, OverflowError):
            preferred_dimensions = None

    native = [
        item for item in candidates
        if preferred_dimensions == (item["width"], item["height"])
    ] if preferred_dimensions else []
    if native:
        selected_resolution = preferred_dimensions
        source = "edid-preferred"
    else:
        marked = [item for item in candidates if item["preferred"]]
        if marked:
            selected_resolution = max(
                ((item["width"], item["height"]) for item in marked),
                key=lambda size: (size[0] * size[1], size[0], size[1]),
            )
            source = "xrandr-preferred"
        else:
            selected = max(
                candidates,
                key=lambda item: (item["pixels"], item["refresh_hz"], item["width"], item["height"]),
            )
            selected_resolution = (selected["width"], selected["height"])
            source = "largest-advertised"

    at_resolution = [
        item for item in candidates
        if (item["width"], item["height"]) == selected_resolution
    ]
    chosen = max(at_resolution, key=lambda item: item["refresh_hz"])
    return {
        "mode": chosen["mode"],
        "width": chosen["width"],
        "height": chosen["height"],
        "refresh_hz": chosen["refresh_hz"],
        "source": source,
        "advertised_rates_hz": sorted({item["refresh_hz"] for item in at_resolution}),
    }


def parse_cvt_modeline(output: str) -> dict[str, Any]:
    """Parse and validate one VESA CVT Modeline, rejecting arbitrary/unsafe flags."""
    if not isinstance(output, str):
        raise ValueError("CVT modeline output must be text.")
    tokens: list[str] | None = None
    for line in output.splitlines():
        if line.strip().startswith("Modeline "):
            try:
                tokens = shlex.split(line.strip())
            except ValueError as exc:
                raise ValueError("CVT returned malformed modeline quoting.") from exc
            break
    if not tokens or len(tokens) < 11 or tokens[0] != "Modeline":
        raise ValueError("CVT did not return a usable Modeline.")
    mode_name = tokens[1]
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", mode_name):
        raise ValueError("CVT returned an invalid mode name.")
    try:
        pixel_clock = float(tokens[2])
        timing = [int(value, 10) for value in tokens[3:11]]
    except (ValueError, OverflowError) as exc:
        raise ValueError("CVT returned invalid pixel clock or timing values.") from exc
    if not 1.0 <= pixel_clock <= CUSTOM_MODE_MAX_PIXEL_CLOCK_MHZ:
        raise ValueError("CVT pixel clock is outside FLASH's supported safety bounds.")
    if len(timing) != 8 or any(value <= 0 for value in timing):
        raise ValueError("CVT returned incomplete or non-positive display timings.")
    hdisplay, hsync_start, hsync_end, htotal, vdisplay, vsync_start, vsync_end, vtotal = timing
    if not (hdisplay < hsync_start < hsync_end < htotal):
        raise ValueError("CVT horizontal timing sequence is invalid.")
    if not (vdisplay < vsync_start < vsync_end < vtotal):
        raise ValueError("CVT vertical timing sequence is invalid.")
    flags = tokens[11:]
    if any(flag.casefold() not in CVT_MODELINE_FLAGS for flag in flags):
        raise ValueError("CVT returned an unsupported modeline flag.")
    horizontal_khz = pixel_clock * 1000.0 / htotal
    refresh_hz = pixel_clock * 1_000_000.0 / (htotal * vtotal)
    arguments = [f"{pixel_clock:.2f}", *(str(value) for value in timing), *flags]
    return {
        "mode_name": mode_name,
        "pixel_clock_mhz": pixel_clock,
        "timings": timing,
        "horizontal_total": htotal,
        "vertical_total": vtotal,
        "horizontal_khz": horizontal_khz,
        "refresh_hz": refresh_hz,
        "flags": flags,
        "arguments": arguments,
    }


def validate_modeline_against_edid(
    modeline: dict[str, Any], range_limits: dict[str, Any] | None
) -> dict[str, Any]:
    """Reject modelines outside monitor EDID range limits when the EDID supplies them."""
    if not isinstance(modeline, dict) or not isinstance(modeline.get("pixel_clock_mhz"), (int, float)):
        raise ValueError("A parsed CVT modeline is required.")
    if not range_limits:
        return {
            "checked": False,
            "valid": True,
            "reason": "The monitor does not publish usable EDID range limits; hardware acceptance cannot be predicted.",
        }
    checks = (
        ("minimum_vertical_hz", "maximum_vertical_hz", float(modeline["refresh_hz"]), "vertical refresh", 0.5),
        ("minimum_horizontal_khz", "maximum_horizontal_khz", float(modeline["horizontal_khz"]), "horizontal scan rate", 0.5),
    )
    for low_key, high_key, value, label, tolerance in checks:
        low, high = range_limits.get(low_key), range_limits.get(high_key)
        if isinstance(low, (int, float)) and isinstance(high, (int, float)) and low > 0 and high >= low:
            if value < float(low) - tolerance or value > float(high) + tolerance:
                raise ValueError(
                    f"The generated {label} {value:.2f} is outside the monitor's EDID range {low}–{high}."
                )
    maximum_clock = range_limits.get("maximum_pixel_clock_mhz")
    if isinstance(maximum_clock, (int, float)) and maximum_clock > 0:
        if float(modeline["pixel_clock_mhz"]) > float(maximum_clock):
            raise ValueError(
                f"The generated pixel clock {modeline['pixel_clock_mhz']:.2f} MHz exceeds the monitor's EDID limit of {maximum_clock} MHz."
            )
    return {"checked": True, "valid": True, "reason": "Generated mode is within the EDID range limits."}



def generate_automatic_cvt_modeline(
    cvt_binary: str,
    width: int,
    height: int,
    refresh_hz: float,
    range_limits: dict[str, Any] | None,
    *,
    runner: Any = subprocess.run,
) -> dict[str, Any]:
    """Choose a safe CVT timing automatically using EDID limits when available.

    Reduced blanking is preferred because it lowers transport bandwidth on
    compatible flat panels. If that timing fails EDID range validation or CVT
    generation, try conventional CVT. When EDID limits are absent, the first
    reduced-blanking candidate is still only a candidate: the caller must keep
    its XRandR dry-run and on-screen confirmation workflow.
    """
    request = validate_custom_mode_request(width, height, refresh_hz)
    errors: list[str] = []
    for timing_standard, extra_args in (
        ("reduced-blanking", ["-r"]),
        ("standard", []),
    ):
        command = [
            str(cvt_binary), *extra_args,
            str(request["width"]), str(request["height"]),
            f"{request['refresh_hz']:g}",
        ]
        try:
            generated = runner(
                command, text=True, capture_output=True, timeout=12,
                check=False, shell=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(f"{timing_standard}: {exc}")
            continue
        if generated.returncode != 0:
            errors.append(
                f"{timing_standard}: "
                + ((generated.stderr or generated.stdout).strip()
                   or "CVT rejected the request.")
            )
            continue
        try:
            modeline = parse_cvt_modeline(generated.stdout)
            difference = abs(float(modeline["refresh_hz"]) - float(request["refresh_hz"]))
            tolerance = max(1.0, float(request["refresh_hz"]) * 0.015)
            if difference > tolerance:
                raise ValueError(
                    f"CVT generated {modeline['refresh_hz']:.2f} Hz instead of "
                    f"{request['refresh_hz']:g} Hz."
                )
            edid_check = validate_modeline_against_edid(modeline, range_limits)
            return {
                "modeline": modeline,
                "edid_check": edid_check,
                "timing_standard": timing_standard,
                "attempts": len(errors) + 1,
            }
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(f"{timing_standard}: {exc}")
    raise ValueError(
        "No automatic CVT timing passed validation. " + " | ".join(errors)
    )


def _read_text(path: Path, default: str = "not exposed") -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return default


def _manufacturer_id(raw: bytes) -> str:
    code = int.from_bytes(raw[8:10], "big")
    letters = ((code >> 10) & 31, (code >> 5) & 31, code & 31)
    if any(value < 1 or value > 26 for value in letters):
        return "unknown"
    return "".join(chr(64 + value) for value in letters)


def _decode_chromaticity(raw: bytes) -> dict[str, list[float]]:
    low = raw[25:27]
    high = raw[27:35]
    values = {
        "red": (((high[0] << 2) | ((low[0] >> 6) & 3)) / 1024.0,
                ((high[1] << 2) | ((low[0] >> 4) & 3)) / 1024.0),
        "green": (((high[2] << 2) | ((low[0] >> 2) & 3)) / 1024.0,
                  ((high[3] << 2) | (low[0] & 3)) / 1024.0),
        "blue": (((high[4] << 2) | ((low[1] >> 6) & 3)) / 1024.0,
                 ((high[5] << 2) | ((low[1] >> 4) & 3)) / 1024.0),
        "white": (((high[6] << 2) | ((low[1] >> 2) & 3)) / 1024.0,
                  ((high[7] << 2) | (low[1] & 3)) / 1024.0),
    }
    return {name: [round(x, 5), round(y, 5)] for name, (x, y) in values.items()}


def _detailed_timing(raw: bytes) -> dict[str, int] | None:
    if len(raw) != 18:
        return None
    clock = int.from_bytes(raw[0:2], "little") * 10_000
    if not clock:
        return None
    width = raw[2] | ((raw[4] & 0xF0) << 4)
    hblank = raw[3] | ((raw[4] & 0x0F) << 8)
    height = raw[5] | ((raw[7] & 0xF0) << 4)
    vblank = raw[6] | ((raw[7] & 0x0F) << 8)
    if width <= 0 or height <= 0 or hblank <= 0 or vblank <= 0:
        return None
    return {"width": width, "height": height, "pixel_clock_hz": clock,
            "refresh_hz": round(clock / ((width + hblank) * (height + vblank)), 2)}


def _parse_cta_hdr_capabilities(blocks: list[bytes]) -> dict[str, Any]:
    """Parse CTA-861 HDR sink capabilities without assuming every EDID has CTA data."""
    result: dict[str, Any] = {
        "cta_extension_count": 0,
        "static_metadata_block": False,
        "eotf": {
            "traditional_sdr": False,
            "traditional_hdr": False,
            "pq": False,
            "hlg": False,
        },
        "static_metadata_types": [],
        "smpte_st2086": False,
        "dynamic_metadata_types": [],
        "hdr10_plus_vendor_block": False,
        "hdr10_plus_advertised": False,
    }
    for extension in blocks[1:]:
        if len(extension) != 128 or extension[0] != 0x02:
            continue
        result["cta_extension_count"] += 1
        data_end = extension[2] or 127
        if data_end < 4 or data_end > 127:
            continue
        cursor = 4
        while cursor < data_end:
            header = extension[cursor]
            if header == 0:
                break
            block_tag = (header >> 5) & 0x07
            payload_length = header & 0x1F
            start = cursor + 1
            end = start + payload_length
            if end > data_end:
                break
            payload = extension[start:end]
            cursor = end
            if block_tag == 3 and len(payload) >= 4:
                # CTA Vendor-Specific Data Block uses a little-endian IEEE OUI.
                oui = int.from_bytes(payload[:3], "little")
                if oui == 0x90848B:
                    result["hdr10_plus_vendor_block"] = True
                continue
            if block_tag != 7 or not payload:
                continue
            extended_tag = payload[0]
            extended = payload[1:]
            if extended_tag == 0x06 and len(extended) >= 2:
                # HDR Static Metadata Data Block (CTA-861.3): EOTF and metadata type.
                eotf_bits, metadata_bits = extended[0], extended[1]
                result["static_metadata_block"] = True
                result["eotf"] = {
                    "traditional_sdr": bool(eotf_bits & 0x01),
                    "traditional_hdr": bool(eotf_bits & 0x02),
                    "pq": bool(eotf_bits & 0x04),
                    "hlg": bool(eotf_bits & 0x08),
                }
                if metadata_bits & 0x01:
                    result["static_metadata_types"].append(1)
                    result["smpte_st2086"] = True
            elif extended_tag == 0x07 and extended:
                # HDR Dynamic Metadata Data Block. The first byte may be the
                # following-data length; retain only explicit non-zero type IDs.
                dynamic_data = extended
                if dynamic_data[0] != len(dynamic_data) - 1:
                    continue
                dynamic_data = dynamic_data[1:]
                if dynamic_data:
                    metadata_type = dynamic_data[0]
                    if metadata_type not in result["dynamic_metadata_types"]:
                        result["dynamic_metadata_types"].append(metadata_type)
            elif extended_tag == 0x01 and len(extended) >= 3:
                # HDR10+ vendor-specific video signalling seen in CTA extended
                # data blocks: OUI 90-84-8B (stored least-significant byte first).
                if extended[:3] in (bytes((0x8B, 0x84, 0x90)), bytes((0x90, 0x84, 0x8B))):
                    result["hdr10_plus_vendor_block"] = True

    result["hdr10_plus_advertised"] = bool(
        result["hdr10_plus_vendor_block"]
        or 4 in result["dynamic_metadata_types"]
    )
    return result


def parse_edid(raw: bytes) -> dict[str, Any]:
    """Decode monitor identity, physical size, chromaticity and preferred timing."""
    if len(raw) < 128 or len(raw) % 128:
        raise ValueError("EDID must contain one or more complete 128-byte blocks.")
    if raw[:8] != EDID_HEADER:
        raise ValueError("EDID header is invalid.")
    blocks = [raw[offset:offset + 128] for offset in range(0, len(raw), 128)]
    checksum_valid = all(sum(block) % 256 == 0 for block in blocks)
    name = ""
    serial_text = ""
    range_limits = None
    for offset in range(54, 126, 18):
        descriptor = raw[offset:offset + 18]
        if descriptor[:3] != b"\x00\x00\x00":
            continue
        tag = descriptor[3]
        value = descriptor[5:18].decode("ascii", errors="replace").replace("\n", "").replace("\r", "").strip(" \x00")
        if tag == 0xFC:
            name = value
        elif tag == 0xFF:
            serial_text = value
        elif tag == 0xFD:
            range_limits = {
                "minimum_vertical_hz": descriptor[5],
                "maximum_vertical_hz": descriptor[6],
                "minimum_horizontal_khz": descriptor[7],
                "maximum_horizontal_khz": descriptor[8],
                "maximum_pixel_clock_mhz": descriptor[9] * 10,
            }
    first_timing = _detailed_timing(raw[54:72])
    detailed_timings = []
    for descriptor_offset in range(54, 126, 18):
        timing = _detailed_timing(raw[descriptor_offset:descriptor_offset + 18])
        if timing:
            timing["descriptor_offset"] = descriptor_offset
            detailed_timings.append(timing)
    gamma_raw = raw[23]
    return {
        "valid": True,
        "manufacturer": _manufacturer_id(raw),
        "product_code": f"{int.from_bytes(raw[10:12], 'little'):04X}",
        "serial_number": int.from_bytes(raw[12:16], "little"),
        "serial_text": serial_text,
        "name": name or "not specified",
        "manufacture_week": raw[16],
        "manufacture_year": 1990 + raw[17],
        "version": f"{raw[18]}.{raw[19]}",
        "digital": bool(raw[20] & 0x80),
        "size_cm": [raw[21], raw[22]],
        "gamma": None if gamma_raw == 0xFF else round(1.0 + gamma_raw / 100.0, 2),
        "chromaticity": _decode_chromaticity(raw),
        "preferred_timing": first_timing,
        "detailed_timings": detailed_timings,
        "range_limits": range_limits,
        "hdr_capabilities": _parse_cta_hdr_capabilities(blocks),
        "extension_count": raw[126],
        "block_count": len(blocks),
        "checksum_valid": checksum_valid,
    }


def collect_connector_inventory(drm_root: Path = DRM_ROOT) -> list[dict[str, Any]]:
    """Read kernel connector status, modes, and EDID from /sys/class/drm."""
    records: list[dict[str, Any]] = []
    try:
        entries = sorted(drm_root.iterdir())
    except OSError:
        return records
    for entry in entries:
        match = re.fullmatch(r"(card\d+)-(.+)", entry.name)
        if not match or not entry.is_dir():
            continue
        status = _read_text(entry / "status", "unknown")
        modes = [line.strip() for line in _read_text(entry / "modes", "").splitlines()
                 if re.fullmatch(r"\d{2,5}x\d{2,5}", line.strip())]
        edid_info = None
        try:
            edid_bytes = (entry / "edid").read_bytes()
            if edid_bytes:
                edid_info = parse_edid(edid_bytes)
        except (OSError, ValueError):
            pass
        records.append({
            "card": match.group(1),
            "connector": match.group(2),
            "status": status,
            "enabled": _read_text(entry / "enabled"),
            "modes": modes,
            "edid": edid_info,
        })
    return records


def parse_randr_properties(output_block: str) -> dict[str, dict[str, Any]]:
    """Parse XRandR connector properties using their relative indentation.

    Real xrandr output commonly indents property names by four spaces and
    nested supported/range metadata by another four. The actual depth can
    vary, so the first property line establishes the property indentation.
    """
    properties: dict[str, dict[str, Any]] = {}
    property_indent: int | None = None
    current_name: str | None = None

    for line in output_block.splitlines():
        stripped = line.lstrip(" ")
        if not stripped:
            continue
        indent = len(line) - len(stripped)

        if indent == 0:
            continue
        heading = re.match(r"^([A-Za-z][A-Za-z0-9 _-]*):\s*(.*?)\s*$", stripped)

        if property_indent is None:
            if not heading or heading.group(1).casefold() in {"supported", "range", "immutable"}:
                continue
            property_indent = indent
        if indent == property_indent and heading:
            current_name = heading.group(1).strip()
            read_only = current_name.casefold() in READ_ONLY_CONNECTOR_PROPERTIES
            properties[current_name] = {
                "current": heading.group(2).strip(),
                "supported": [],
                "immutable": read_only,
                "writable": not read_only,
            }
            continue

        if current_name is None or indent <= property_indent:
            continue
        value = stripped.strip()
        if value.casefold() == "immutable":
            properties[current_name]["immutable"] = True
            properties[current_name]["writable"] = False
        supported = re.match(r"^supported:\s*(.+)$", value, re.IGNORECASE)
        if supported:
            properties[current_name]["supported"] = [
                item.strip() for item in supported.group(1).split(",") if item.strip()
            ]
        range_match = re.match(
            r"^range:\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)$",
            value,
            re.IGNORECASE,
        )
        if range_match:
            properties[current_name]["minimum"] = int(range_match.group(1))
            properties[current_name]["maximum"] = int(range_match.group(2))

    for info in properties.values():
        info["writable"] = bool(info["writable"] and not info["immutable"])
    return properties


def is_safe_connector_property(name: str) -> bool:
    """Return true only for the explicit standard-property editing allowlist."""
    return name.strip().casefold() in SAFE_CONNECTOR_PROPERTIES


def safe_connector_controls(properties: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Return allowlisted mutable controls with their kernel-advertised choices/ranges."""
    result = []
    for name, info in properties.items():
        kind = SAFE_CONNECTOR_PROPERTIES.get(name.casefold())
        if not kind or not info.get("writable"):
            continue
        item = {"name": name, "kind": kind, "current": str(info.get("current", ""))}
        if kind == "enum":
            choices = info.get("supported")
            if not isinstance(choices, list) or not choices:
                continue
            item["supported"] = [str(value) for value in choices]
        else:
            minimum, maximum = info.get("minimum"), info.get("maximum")
            if not isinstance(minimum, int) or not isinstance(maximum, int) or maximum < minimum:
                continue
            item["minimum"], item["maximum"] = minimum, maximum
        result.append(item)
    return result


def _parse_colormgr_records(output: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for block in re.split(r"\n\s*\n", output.strip()):
        fields: dict[str, Any] = {}
        metadata: dict[str, str] = {}
        profiles: list[str] = []
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            key, value = key.strip(), value.strip()
            if key.lower() == "metadata":
                if "=" in value:
                    meta_key, meta_value = value.split("=", 1)
                    metadata[meta_key.strip()] = meta_value.strip()
            elif re.fullmatch(r"Profile\s+\d+", key, re.IGNORECASE):
                profiles.append(value)
            else:
                fields[key.lower().replace(" ", "_")] = value
        if fields:
            fields["metadata"] = metadata
            fields["profiles"] = profiles
            records.append(fields)
    return records


def parse_colormgr_devices(output: str) -> list[dict[str, Any]]:
    return _parse_colormgr_records(output)


def parse_colormgr_profiles(output: str) -> list[dict[str, Any]]:
    return _parse_colormgr_records(output)


def match_display_device(devices: list[dict[str, Any]], output: str) -> dict[str, Any] | None:
    """Match only a colord display with exact XRandR connector metadata."""
    for device in devices:
        if str(device.get("kind", "")).casefold() != "display":
            continue
        metadata = device.get("metadata")
        if isinstance(metadata, dict) and metadata.get("XRANDR_name") == output:
            return device
    return None


def validate_icc_file(path: Path) -> dict[str, Any]:
    """Validate a bounded ICC file by its required header signature."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("Select an existing regular ICC profile file.")
    size = path.stat().st_size
    if size < 128 or size > MAX_ICC_BYTES:
        raise ValueError("ICC profile must be between 128 bytes and 64 MiB.")
    with path.open("rb") as stream:
        header = stream.read(128)
    if len(header) < 128 or header[36:40] != b"acsp":
        raise ValueError("The selected file does not contain a valid ICC profile signature.")
    declared_size = int.from_bytes(header[0:4], "big")
    if declared_size < 128 or declared_size > size:
        raise ValueError("ICC profile header declares an invalid file size.")
    return {"valid": True, "size": size, "declared_size": declared_size,
            "version": f"{header[8] >> 4}.{header[8] & 15}"}


def build_profile_assignment_commands(device: str, profile: str) -> list[list[str]]:
    """Build exact colormgr argv after validating object paths/IDs."""
    valid = re.compile(r"^[A-Za-z0-9._:/-]{1,512}$")
    if not isinstance(device, str) or not valid.fullmatch(device):
        raise ValueError("Invalid colord display device ID.")
    if not isinstance(profile, str) or not valid.fullmatch(profile):
        raise ValueError("Invalid colord ICC profile ID.")
    return [
        ["colormgr", "device-add-profile", device, profile],
        ["colormgr", "device-make-profile-default", device, profile],
    ]
