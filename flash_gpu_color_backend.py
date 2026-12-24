#!/usr/bin/env python3
"""Capability-gated display colour controls shared by Intel, AMD and NVIDIA.

This module never assumes that a Windows vendor feature exists on Linux. It
queries NVIDIA's display-scoped NV-CONTROL attributes when available and
builds an explicit feature matrix from observed Linux driver interfaces.
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
from typing import Any, Callable, Mapping, Sequence

NVIDIA_COLOR_ATTRIBUTES = {
    "DigitalVibrance",
    "Dithering",
    "DitheringDepth",
}
NVIDIA_DISPLAY_LIMIT = 15
RANGE_RE = re.compile(
    r"(?i)\bbetween\s+(-?\d+)\s+and\s+(-?\d+)\b"
)
ATTRIBUTE_RE = re.compile(
    r"(?im)^\s*Attribute\s+['\"](?P<name>[A-Za-z][A-Za-z0-9]*)['\"]"
    r"\s+\([^)]*\):\s*(?P<value>-?\d+)\."
)
VALID_VALUES_RE = re.compile(
    r"(?im)^\s*Valid values for\s+['\"](?P<name>[A-Za-z][A-Za-z0-9]*)['\"]"
    r"\s+are:\s*(?P<values>[^\r\n]+)"
)


def _run(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    command: list[str],
    *,
    timeout: int = 10,
) -> subprocess.CompletedProcess[str]:
    try:
        return runner(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def parse_nvidia_integer_attribute(output: str, attribute: str) -> dict[str, Any] | None:
    """Parse current and advertised integer values for a single NV-CONTROL item."""
    if not isinstance(output, str) or attribute not in NVIDIA_COLOR_ATTRIBUTES:
        return None
    current_match = next(
        (m for m in ATTRIBUTE_RE.finditer(output) if m.group("name") == attribute),
        None,
    )
    if current_match is None:
        return None
    current = int(current_match.group("value"))
    range_match = RANGE_RE.search(output)
    if range_match:
        minimum, maximum = int(range_match.group(1)), int(range_match.group(2))
        if minimum > maximum or not minimum <= current <= maximum:
            return None
        return {
            "current": current,
            "minimum": minimum,
            "maximum": maximum,
            "supported": [],
        }

    valid_match = next(
        (m for m in VALID_VALUES_RE.finditer(output) if m.group("name") == attribute),
        None,
    )
    if valid_match is None:
        return None
    values = [int(token) for token in re.findall(r"(?<![A-Za-z])[-+]?\d+", valid_match.group("values"))]
    # The parser accepts integer lists only. A prose fragment without values
    # or a range cannot establish a writable domain.
    if not values:
        return None
    supported = list(dict.fromkeys(values))
    minimum, maximum = min(supported), max(supported)
    if current not in supported:
        return None
    return {
        "current": current,
        "minimum": minimum,
        "maximum": maximum,
        "supported": supported,
    }


def query_nvidia_color_attribute(
    display_index: int,
    attribute: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    nvidia_settings: str = "nvidia-settings",
) -> dict[str, Any] | None:
    """Query one allowlisted display-scoped NVIDIA color attribute."""
    if isinstance(display_index, bool) or not isinstance(display_index, int):
        return None
    if not 0 <= display_index <= NVIDIA_DISPLAY_LIMIT:
        return None
    if attribute not in NVIDIA_COLOR_ATTRIBUTES:
        raise ValueError(f"NVIDIA color attribute is not allowlisted: {attribute!r}.")
    if not nvidia_settings or "\x00" in nvidia_settings:
        return None
    target = f"[dpy:{display_index}]/{attribute}"
    result = _run(runner, [nvidia_settings, "-q", target])
    if result.returncode != 0:
        return None
    return parse_nvidia_integer_attribute(result.stdout, attribute)


def apply_nvidia_color_attribute(
    display_index: int,
    attribute: str,
    value: object,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    nvidia_settings: str = "nvidia-settings",
) -> dict[str, int]:
    """Apply a driver-advertised NVIDIA display color value with rollback."""
    info = query_nvidia_color_attribute(
        display_index, attribute, runner=runner, nvidia_settings=nvidia_settings,
    )
    if info is None:
        raise ValueError(
            f"NVIDIA {attribute} is unavailable in this X session or is not exposed by the driver."
        )
    if isinstance(value, bool):
        raise ValueError("NVIDIA color values must be integers.")
    try:
        requested = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("NVIDIA color values must be integers.") from exc
    if isinstance(value, float) and not value.is_integer():
        raise ValueError("NVIDIA color values must be integers.")
    supported = info["supported"]
    if supported:
        valid = requested in supported
    else:
        valid = int(info["minimum"]) <= requested <= int(info["maximum"])
    if not valid:
        raise ValueError(
            f"NVIDIA {attribute} value {requested} is outside the driver-advertised range."
        )
    previous = int(info["current"])
    if requested == previous:
        return {"previous": previous, "current": previous}

    target = f"[dpy:{display_index}]/{attribute}"
    applied = _run(
        runner,
        [nvidia_settings, "-a", f"{target}={requested}"],
        timeout=12,
    )
    if applied.returncode != 0:
        raise OSError(
            (applied.stderr or applied.stdout).strip()
            or f"NVIDIA driver rejected {attribute}."
        )

    verified = query_nvidia_color_attribute(
        display_index, attribute, runner=runner, nvidia_settings=nvidia_settings,
    )
    if verified is not None and int(verified["current"]) == requested:
        return {"previous": previous, "current": requested}

    rollback = _run(
        runner,
        [nvidia_settings, "-a", f"{target}={previous}"],
        timeout=12,
    )
    after_rollback = query_nvidia_color_attribute(
        display_index, attribute, runner=runner, nvidia_settings=nvidia_settings,
    )
    if (
        rollback.returncode != 0
        or after_rollback is None
        or int(after_rollback["current"]) != previous
    ):
        raise OSError(
            f"NVIDIA {attribute} read-back failed and the previous value could not be restored."
        )
    raise OSError(
        f"NVIDIA driver did not retain {attribute}; previous value {previous} was restored."
    )


def _row(
    vendor: str,
    feature: str,
    *,
    supported: bool,
    backend: str,
    reason: str,
    partial: bool = False,
) -> dict[str, str]:
    return {
        "vendor": vendor,
        "feature": feature,
        "status": "supported" if supported and not partial else (
            "partial" if supported or partial else "unavailable"
        ),
        "backend": backend if supported or partial else "not exposed",
        "reason": reason,
    }


def build_vendor_feature_matrix(
    devices: Sequence[Mapping[str, Any]],
    *,
    display: Mapping[str, Any] | None = None,
    tools: Mapping[str, Any] | None = None,
    nvidia_color: Mapping[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Build per-vendor support rows from discovered controls, never feature parity guesses."""
    display = display or {}
    tools = tools or {}
    nvidia_color = nvidia_color or {}
    vendors = sorted({
        str(device.get("vendor", "")).strip()
        for device in devices
        if isinstance(device, Mapping)
        and str(device.get("vendor", "")).strip() in {"Intel", "AMD", "NVIDIA"}
    })
    rows: list[dict[str, str]] = []

    for vendor in vendors:
        device_list = [
            device for device in devices
            if isinstance(device, Mapping) and device.get("vendor") == vendor
        ]
        controls: dict[str, bool] = {}
        for device in device_list:
            candidate = device.get("controls", {})
            if isinstance(candidate, Mapping):
                for name, available in candidate.items():
                    controls[str(name)] = controls.get(str(name), False) or bool(available)

        ctm = bool(display.get("ctm"))
        gamma = bool(display.get("gamma_lut"))
        icc = bool(display.get("icc"))
        colorspace = bool(display.get("colorspace"))
        vrr = bool(display.get("vrr"))
        backlight = bool(display.get("backlight"))
        rows.extend([
            _row(
                vendor, "Hue / saturation / white point",
                supported=ctm, backend="DRM CRTC CTM via XRandR or compositor",
                reason=(
                    "The selected output exposes a writable CTM; colour transforms are shared Linux display-pipeline controls."
                    if ctm else
                    "The selected output does not expose a writable DRM CTM; use the compositor or a measured ICC pipeline."
                ),
            ),
            _row(
                vendor, "Brightness / contrast / gamma",
                supported=gamma, backend="DRM gamma LUT / XRandR",
                reason=(
                    "A gamma LUT is available for this display session."
                    if gamma else
                    "No writable gamma LUT was detected for this display session."
                ),
            ),
            _row(
                vendor, "ICC / calibrated display profiles",
                supported=icc, backend="colord / ICC",
                reason=(
                    "colord and a matching display profile are available."
                    if icc else
                    "No active colord display/profile mapping was detected."
                ),
            ),
            _row(
                vendor, "Vivid Gaming / colour presets",
                supported=ctm or gamma, backend="FLASH CTM and gamma presets",
                reason=(
                    "FLASH presets use the available shared CTM/gamma pipeline; they are not vendor firmware effects."
                    if ctm or gamma else
                    "No writable CTM or gamma LUT was detected."
                ),
            ),
            _row(
                vendor, "Colour space / YCbCr signalling",
                supported=colorspace, backend="driver-advertised DRM connector properties",
                reason=(
                    "The selected connector advertises writable colour-space values."
                    if colorspace else
                    "No supported writable connector colour-space property was detected."
                ),
            ),
            _row(
                vendor, "HDR / wide colour",
                supported=bool(display.get("hdr")), backend="EDID + DRM connector + compositor",
                reason=(
                    "The active display path reports HDR capability; the compositor still controls final HDR output."
                    if display.get("hdr") else
                    "HDR capability or an HDR-enabled compositor path was not detected."
                ),
            ),
            _row(
                vendor, "Variable refresh rate",
                supported=vrr, backend="connector/compositor VRR properties",
                reason=(
                    "The display pipeline advertises VRR."
                    if vrr else
                    "No VRR-capable connector and compositor path was detected."
                ),
            ),
            _row(
                vendor, "Physical panel brightness",
                supported=backlight, backend="kernel backlight or DDC/CI",
                reason=(
                    "A writable backlight or DDC/CI interface was detected."
                    if backlight else
                    "No writable physical panel brightness interface was detected."
                ),
            ),
        ])

        if vendor == "NVIDIA":
            for attribute, label in (
                ("DigitalVibrance", "Digital Vibrance"),
                ("Dithering", "Dithering"),
                ("DitheringDepth", "Dithering depth"),
            ):
                rows.append(_row(
                    vendor, label,
                    supported=bool(nvidia_color.get(attribute)),
                    backend="NV-CONTROL / nvidia-settings",
                    reason=(
                        "The active NVIDIA X driver reports this display attribute and its supported values."
                        if nvidia_color.get(attribute) else
                        "The active NVIDIA display driver did not expose this attribute in the current X session."
                    ),
                ))
            rows.extend([
                _row(
                    vendor, "PowerMizer",
                    supported=controls.get("nvidia_settings", False),
                    backend="NV-CONTROL / nvidia-settings",
                    reason=(
                        "PowerMizer can be queried in this X session."
                        if controls.get("nvidia_settings") else
                        "nvidia-settings is unavailable or PowerMizer was not detected."
                    ),
                ),
                _row(
                    vendor, "Board power limit",
                    supported=controls.get("nvidia_power_limit", False),
                    backend="nvidia-smi, driver-bounded",
                    reason=(
                        "The driver advertises a writable board-power range."
                        if controls.get("nvidia_power_limit") else
                        "The driver does not expose a writable power range for this GPU."
                    ),
                ),
            ])
        elif vendor == "AMD":
            rows.extend([
                _row(
                    vendor, "AMD DPM performance policy",
                    supported=controls.get("amd_power_profile", False),
                    backend="amdgpu power_dpm_force_performance_level",
                    reason=(
                        "The amdgpu driver exposes a documented DPM policy control."
                        if controls.get("amd_power_profile") else
                        "The active amdgpu driver does not expose a writable DPM policy."
                    ),
                ),
                _row(
                    vendor, "Board power cap",
                    supported=controls.get("amd_power_cap", False),
                    backend="amdgpu hwmon power1_cap",
                    reason=(
                        "The driver reports a bounded writable hwmon power cap."
                        if controls.get("amd_power_cap") else
                        "No writable bounded AMD hwmon power cap was detected."
                    ),
                ),
                _row(
                    vendor, "Dynamic contrast",
                    supported=bool(display.get("amd_dynamic_contrast")),
                    backend="driver-specific display pipeline",
                    reason=(
                        "The driver exposes a device-specific dynamic-contrast control."
                        if display.get("amd_dynamic_contrast") else
                        "AMD Adrenalin Dynamic Contrast is not a generic Linux DRM control; no driver-specific API was detected."
                    ),
                ),
            ])
        elif vendor == "Intel":
            intel_freq = controls.get("intel_xe_frequency", False) or controls.get("intel_i915_frequency", False)
            rows.extend([
                _row(
                    vendor, "Intel GPU frequency range",
                    supported=intel_freq,
                    backend="i915 / Xe sysfs interfaces",
                    reason=(
                        "The active Intel driver exposes a writable bounded frequency interface."
                        if intel_freq else
                        "The active Intel kernel driver does not expose a writable frequency range."
                    ),
                ),
            ])

        rows.extend([
            _row(
                vendor, "Per-game graphics profiles",
                supported=bool(tools.get("mesa_profiles") or tools.get("gamemode")),
                backend="Mesa / GameMode / application launch profiles",
                reason=(
                    "Linux application-scoped graphics profiles are available."
                    if tools.get("mesa_profiles") or tools.get("gamemode") else
                    "No application-scoped profile integration was detected."
                ),
            ),
            _row(
                vendor, "Upscaling / sharpening",
                supported=bool(tools.get("gamescope") or tools.get("vkbasalt")),
                backend="Gamescope / vkBasalt / application API",
                reason=(
                    "A supported userspace scaler or post-process layer is installed."
                    if tools.get("gamescope") or tools.get("vkbasalt") else
                    "No compatible userspace scaler or sharpening layer was detected."
                ),
                partial=True,
            ),
            _row(
                vendor, "Dynamic contrast",
                supported=bool(display.get("dynamic_contrast")),
                backend="driver-specific content-adaptive pipeline",
                reason=(
                    "A driver-specific dynamic-contrast API was detected."
                    if display.get("dynamic_contrast") else
                    "No standard Linux DRM dynamic-contrast API was detected; a vendor Windows feature is not emulated."
                ),
            ),
            _row(
                vendor, "Fan / cooling policy",
                supported=controls.get("fan_curve", False),
                backend="driver/OEM-specific hwmon",
                reason=(
                    "A verified writable fan-control interface was detected."
                    if controls.get("fan_curve") else
                    "No verified writable fan-curve API was detected; telemetry alone does not permit fan control."
                ),
            ),
        ])

    return rows
