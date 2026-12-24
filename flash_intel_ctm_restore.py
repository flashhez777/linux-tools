#!/usr/bin/env python3
"""Safely restore saved per-output X11 CTM adjustments during desktop login.

The helper only talks to the active X server through FLASH's unprivileged
XRandR CTM bridge. It never acquires DRM master or writes kernel/device files.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

try:
    import flash_intel_color_pipeline as color_pipeline
except ImportError:  # Running tests or the installed utility without its package path.
    color_pipeline = None

OUTPUT_RE = re.compile(r"[A-Za-z0-9._:-]{1,64}")
MAX_COEFFICIENT = 4.0
MATRIX_TOLERANCE = 2e-7


def _matrix(value: object) -> list[float] | None:
    if not isinstance(value, list) or len(value) != 9:
        return None
    try:
        result = [float(item) for item in value]
    except (TypeError, ValueError, OverflowError):
        return None
    if not all(math.isfinite(item) and abs(item) <= MAX_COEFFICIENT for item in result):
        return None
    return result


def matrices_close(left: object, right: object, tolerance: float = MATRIX_TOLERANCE) -> bool:
    a, b = _matrix(left), _matrix(right)
    return bool(a is not None and b is not None and all(
        abs(x - y) <= tolerance for x, y in zip(a, b)
    ))


def compose_saved_adjustment(
    base: list[float], hue: float, saturation: float, temperature: float
) -> list[float]:
    """Compose the saved hue/saturation/white-point adjustment on its baseline."""
    if color_pipeline is None:
        raise ValueError("The FLASH color-pipeline module is not installed.")
    hue_matrix = color_pipeline.build_hue_saturation_matrix(hue, saturation)
    white_balance = color_pipeline.build_white_balance_matrix(temperature)
    adjustment = color_pipeline.multiply_matrices(white_balance, hue_matrix)
    return list(color_pipeline.compose_color_matrix(base, adjustment))


def _run(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    args: list[str],
    timeout: int = 12,
) -> subprocess.CompletedProcess[str]:
    return runner(
        args, text=True, capture_output=True, timeout=timeout,
        check=False, shell=False, env={**os.environ, "LC_ALL": "C"},
    )


def _save_state(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".ctm-state.", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2, allow_nan=False)
            stream.write("\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _valid_saved_entry(value: object) -> tuple[list[float], list[float], float, float, float] | None:
    if not isinstance(value, dict):
        return None
    base = _matrix(value.get("base_matrix"))
    last = _matrix(value.get("last_applied_matrix"))
    if base is None or last is None:
        return None
    try:
        hue = float(value.get("hue"))
        saturation = float(value.get("saturation"))
        temperature = float(value.get("temperature", 6500.0))
    except (TypeError, ValueError, OverflowError):
        return None
    if not (
        math.isfinite(hue) and -180.0 <= hue <= 180.0
        and math.isfinite(saturation) and 0.0 <= saturation <= 200.0
        and math.isfinite(temperature) and 2500.0 <= temperature <= 10000.0
    ):
        return None
    return base, last, hue, saturation, temperature


def restore_saved_ctm_states(
    state_file: str | Path,
    helper: str | Path,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> list[dict[str, str]]:
    """Restore only when current CTM is the saved baseline; preserve external changes."""
    path = Path(state_file).expanduser()
    helper_path = str(Path(helper).expanduser())
    if path.is_symlink():
        return [{"output": "", "status": "unsafe-state-file"}]
    if not path.is_file():
        return [{"output": "", "status": "no-state"}]
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return [{"output": "", "status": "invalid-state-file"}]
    if not isinstance(payload, dict) or not isinstance(payload.get("outputs"), dict):
        return [{"output": "", "status": "invalid-state-file"}]

    results: list[dict[str, str]] = []
    changed = False
    outputs = payload["outputs"]
    for output, value in list(outputs.items()):
        if not isinstance(output, str) or not OUTPUT_RE.fullmatch(output):
            results.append({"output": str(output), "status": "invalid-output"})
            continue
        entry = _valid_saved_entry(value)
        if entry is None:
            results.append({"output": output, "status": "invalid-state"})
            continue
        base, last, hue, saturation, temperature = entry

        try:
            probe = _run(runner, [helper_path, "probe", output])
        except (OSError, subprocess.SubprocessError, TypeError):
            results.append({"output": output, "status": "probe-failed"})
            continue
        if probe.returncode != 0:
            results.append({"output": output, "status": "probe-failed"})
            continue
        try:
            current_info = json.loads(probe.stdout)
        except (TypeError, json.JSONDecodeError):
            results.append({"output": output, "status": "probe-invalid"})
            continue
        if not isinstance(current_info, dict) or not current_info.get("available") or current_info.get("shared_crtc"):
            results.append({"output": output, "status": "unavailable"})
            continue
        current = _matrix(current_info.get("matrix"))
        if current is None:
            results.append({"output": output, "status": "invalid-current-matrix"})
            continue
        if matrices_close(current, last):
            results.append({"output": output, "status": "already-applied"})
            continue
        if not matrices_close(current, base):
            results.append({"output": output, "status": "external-change"})
            continue

        try:
            desired = compose_saved_adjustment(base, hue, saturation, temperature)
        except (ValueError, TypeError, OverflowError):
            results.append({"output": output, "status": "invalid-adjustment"})
            continue
        if matrices_close(desired, current):
            results.append({"output": output, "status": "already-neutral"})
            continue

        command = [helper_path, "set", output, *(f"{item:.12g}" for item in desired)]
        try:
            applied = _run(runner, command, timeout=15)
        except (OSError, subprocess.SubprocessError, TypeError):
            results.append({"output": output, "status": "apply-failed"})
            continue
        if applied.returncode != 0:
            results.append({"output": output, "status": "apply-failed"})
            continue

        try:
            verification = _run(runner, [helper_path, "probe", output])
            verified_info = json.loads(verification.stdout) if verification.returncode == 0 else {}
            verified = (
                isinstance(verified_info, dict)
                and verified_info.get("available")
                and not verified_info.get("shared_crtc")
                and matrices_close(verified_info.get("matrix"), desired)
            )
        except (OSError, subprocess.SubprocessError, TypeError, json.JSONDecodeError):
            verified = False
        if not verified:
            # Do not silently leave an unverified transform behind.
            try:
                _run(
                    runner,
                    [helper_path, "set", output, *(f"{item:.12g}" for item in current)],
                    timeout=15,
                )
            except (OSError, subprocess.SubprocessError, TypeError):
                pass
            results.append({"output": output, "status": "verification-failed"})
            continue

        value["last_applied_matrix"] = desired
        outputs[output] = value
        changed = True
        results.append({"output": output, "status": "restored"})

    if changed:
        try:
            _save_state(path, payload)
        except OSError:
            # Hardware state is already applied; report that persistence failed.
            results.append({"output": "", "status": "state-save-failed"})
    return results


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Restore saved FLASH X11 hue/saturation CTM profiles.")
    parser.add_argument("--state-file", required=True, help="Path to the user's ctm-state.json")
    parser.add_argument("--helper", required=True, help="Path to flash-intel-color-ctm-helper")
    args = parser.parse_args()
    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        print("[FLASH][INFO] CTM restore skipped: Wayland color management is compositor-owned.")
        return 0
    results = restore_saved_ctm_states(args.state_file, args.helper)
    for result in results:
        output = result.get("output") or "(all)"
        status = result["status"]
        print(f"[FLASH][CTM] {output}: {status}")
    if any(item["status"] in {"probe-failed", "apply-failed", "verification-failed", "state-save-failed"} for item in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
