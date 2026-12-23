#!/usr/bin/env python3
"""Safe per-application Mesa/DRI_PRIME and MangoHud launch profiles."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Mapping

PROFILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$")
GPU_SELECTORS = {"default", "secondary"}
PCI_SELECTOR = re.compile(r"^pci-[0-9a-fA-F]{4}_[0-9a-fA-F]{2}_[0-9a-fA-F]{2}_[0-7]$")
SHADER_CACHE_SIZES = {"256M", "512M", "1G", "2G", "4G", "8G", "16G"}

MANGOHUD_METRICS = {
    "fps",
    "frame_timing",
    "gpu_stats",
    "cpu_stats",
    "gpu_temp",
    "cpu_temp",
    "gpu_core_clock",
    "gpu_mem_clock",
    "gpu_power",
    "vram",
    "ram",
    "battery",
    "io_read",
    "io_write",
}

# MangoHud's Vulkan Present Mode selector: 0 adaptive, 1 off, 2 mailbox, 3 on.
MANGOHUD_VSYNC = {
    "driver": None,
    "adaptive": 0,
    "off": 1,
    "mailbox": 2,
    "on": 3,
}


def _validate_profile_options(
    *,
    gpu: str,
    mangohud: bool,
    fps_limit: int,
    shader_cache: bool,
    opengl_vsync: str,
    mesa_glthread: bool,
    shader_cache_max_size: str,
    overlay_metrics: list[str] | None,
    mangohud_vsync: str,
    mangohud_gl_vsync: int | str,
) -> dict[str, Any]:
    """Validate portable Mesa variables and MangoHud's documented config keys."""
    if not isinstance(gpu, str) or (
        gpu not in GPU_SELECTORS and not PCI_SELECTOR.fullmatch(gpu)
    ):
        raise ValueError("GPU selection must be Default, Secondary Mesa GPU or a validated PCI selector.")
    if not isinstance(mangohud, bool) or not isinstance(shader_cache, bool):
        raise ValueError("Overlay and shader-cache settings must be boolean values.")
    if isinstance(fps_limit, bool) or not isinstance(fps_limit, int) or not (
        fps_limit == 0 or 15 <= fps_limit <= 360
    ):
        raise ValueError("FPS limit must be 0 (unlimited) or between 15 and 360.")
    if opengl_vsync not in {"driver", "off", "on"}:
        raise ValueError("OpenGL VSync must be driver default, off or on.")
    if not isinstance(mesa_glthread, bool):
        raise ValueError("Mesa threaded rendering must be a boolean value.")
    if shader_cache_max_size not in SHADER_CACHE_SIZES:
        raise ValueError("Shader-cache size must be one of 256M, 512M, 1G, 2G, 4G, 8G or 16G.")
    if mangohud_vsync not in MANGOHUD_VSYNC:
        raise ValueError("MangoHud VSync must be driver default, adaptive, off, mailbox or on.")
    if (
        isinstance(mangohud_gl_vsync, bool)
        or not (
            mangohud_gl_vsync == "driver"
            or isinstance(mangohud_gl_vsync, int) and 0 <= mangohud_gl_vsync <= 4
        )
    ):
        raise ValueError("MangoHud OpenGL VSync must be driver default or an integer from 0 to 4.")

    metrics = overlay_metrics if overlay_metrics is not None else []
    if not isinstance(metrics, list) or any(
        not isinstance(item, str) or item not in MANGOHUD_METRICS for item in metrics
    ):
        raise ValueError("The MangoHud overlay contains an unsupported metric.")
    if len(set(metrics)) != len(metrics):
        raise ValueError("MangoHud overlay metrics must not contain duplicates.")

    wants_overlay = bool(mangohud or fps_limit > 0 or metrics or mangohud_vsync != "driver"
                         or mangohud_gl_vsync != "driver")
    return {
        "gpu": gpu,
        "mangohud": wants_overlay,
        "fps_limit": fps_limit,
        "shader_cache": shader_cache,
        "opengl_vsync": opengl_vsync,
        "mesa_glthread": mesa_glthread,
        "shader_cache_max_size": shader_cache_max_size,
        "overlay_metrics": list(metrics),
        "mangohud_vsync": mangohud_vsync,
        "mangohud_gl_vsync": mangohud_gl_vsync,
    }


def validate_profile(
    name: str,
    executable: str,
    gpu: str = "default",
    mangohud: bool = False,
    fps_limit: int = 0,
    shader_cache: bool = True,
    *,
    opengl_vsync: str = "driver",
    mesa_glthread: bool = False,
    shader_cache_max_size: str = "1G",
    overlay_metrics: list[str] | None = None,
    mangohud_vsync: str = "driver",
    mangohud_gl_vsync: int | str = "driver",
) -> dict[str, Any]:
    """Validate a saved game profile and its executable before persistence."""
    if not isinstance(name, str) or not PROFILE_NAME.fullmatch(name.strip()):
        raise ValueError("Profile name must be 1–64 safe letters, numbers, spaces, dots, underscores or hyphens.")
    path = Path(executable).expanduser()
    if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Select an existing, executable application or game file using an absolute path.")
    options = _validate_profile_options(
        gpu=gpu,
        mangohud=mangohud,
        fps_limit=fps_limit,
        shader_cache=shader_cache,
        opengl_vsync=opengl_vsync,
        mesa_glthread=mesa_glthread,
        shader_cache_max_size=shader_cache_max_size,
        overlay_metrics=overlay_metrics,
        mangohud_vsync=mangohud_vsync,
        mangohud_gl_vsync=mangohud_gl_vsync,
    )
    return {
        "name": name.strip(),
        "executable": str(path),
        **options,
    }


def parse_profile_document(content: str) -> list[dict[str, Any]]:
    """Read versioned profile JSON, skipping invalid profiles without executing data."""
    try:
        document = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("Gaming profile document is not valid JSON.") from exc
    if not isinstance(document, dict):
        raise ValueError("Gaming profile document must be an object.")
    applications = document.get("applications", [])
    if not isinstance(applications, list):
        raise ValueError("Gaming profile applications must be a list.")

    profiles: list[dict[str, Any]] = []
    seen: set[str] = set()
    for profile in applications:
        if not isinstance(profile, dict):
            raise ValueError("Each application profile must be an object.")
        name, executable = profile.get("name"), profile.get("executable")
        if not isinstance(name, str) or not PROFILE_NAME.fullmatch(name):
            continue
        if not isinstance(executable, str) or not Path(executable).is_absolute():
            continue
        if name.casefold() in seen:
            raise ValueError("Duplicate gaming profile names are not allowed.")
        try:
            options = _validate_profile_options(
                gpu=profile.get("gpu", "default"),
                mangohud=profile.get("mangohud", False),
                fps_limit=profile.get("fps_limit", 0),
                shader_cache=profile.get("shader_cache", True),
                opengl_vsync=profile.get("opengl_vsync", "driver"),
                mesa_glthread=profile.get("mesa_glthread", False),
                shader_cache_max_size=profile.get("shader_cache_max_size", "1G"),
                overlay_metrics=profile.get("overlay_metrics", []),
                mangohud_vsync=profile.get("mangohud_vsync", "driver"),
                mangohud_gl_vsync=profile.get("mangohud_gl_vsync", "driver"),
            )
        except ValueError:
            continue
        seen.add(name.casefold())
        profiles.append({
            "name": name,
            "executable": executable,
            **options,
        })
    return profiles


def serialize_profile_document(profiles: list[dict[str, Any]]) -> str:
    """Serialize a validated version-1 JSON document."""
    validated: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in profiles:
        if not isinstance(item, dict):
            raise ValueError("Each application profile must be an object.")
        profile = validate_profile(
            item.get("name"),
            item.get("executable"),
            item.get("gpu", "default"),
            item.get("mangohud", False),
            item.get("fps_limit", 0),
            item.get("shader_cache", True),
            opengl_vsync=item.get("opengl_vsync", "driver"),
            mesa_glthread=item.get("mesa_glthread", False),
            shader_cache_max_size=item.get("shader_cache_max_size", "1G"),
            overlay_metrics=item.get("overlay_metrics", []),
            mangohud_vsync=item.get("mangohud_vsync", "driver"),
            mangohud_gl_vsync=item.get("mangohud_gl_vsync", "driver"),
        )
        if profile["name"].casefold() in seen:
            raise ValueError("Duplicate gaming profile names are not allowed.")
        seen.add(profile["name"].casefold())
        validated.append(profile)
    return json.dumps({"version": 1, "applications": validated}, indent=2) + "\n"


def _mangohud_config(profile: Mapping[str, Any]) -> str:
    """Build only allowlisted MangoHud options from a validated profile."""
    parts: list[str] = []
    if profile["fps_limit"]:
        parts.append(f"fps_limit={profile['fps_limit']}")

    vsync = MANGOHUD_VSYNC[profile["mangohud_vsync"]]
    if vsync is not None:
        parts.append(f"vsync={vsync}")
    gl_vsync = profile["mangohud_gl_vsync"]
    if gl_vsync != "driver":
        parts.append(f"gl_vsync={gl_vsync}")

    metrics = set(profile["overlay_metrics"])
    for metric in sorted(MANGOHUD_METRICS):
        parts.append(f"{metric}={'1' if metric in metrics else '0'}")
    return ",".join(parts)


def build_launch_spec(
    profile: Mapping[str, Any],
    environ: Mapping[str, str],
    *,
    mangohud_path: str | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Build a safe argv/environment pair; no shell command is ever evaluated."""
    clean = validate_profile(
        str(profile.get("name", "")),
        str(profile.get("executable", "")),
        str(profile.get("gpu", "default")),
        profile.get("mangohud", False),
        profile.get("fps_limit", 0),
        profile.get("shader_cache", True),
        opengl_vsync=profile.get("opengl_vsync", "driver"),
        mesa_glthread=profile.get("mesa_glthread", False),
        shader_cache_max_size=profile.get("shader_cache_max_size", "1G"),
        overlay_metrics=profile.get("overlay_metrics", []),
        mangohud_vsync=profile.get("mangohud_vsync", "driver"),
        mangohud_gl_vsync=profile.get("mangohud_gl_vsync", "driver"),
    )
    command = [clean["executable"]]
    env = dict(environ)

    if clean["gpu"] == "secondary":
        env["DRI_PRIME"] = "1"
    elif clean["gpu"].startswith("pci-"):
        env["DRI_PRIME"] = clean["gpu"]
    else:
        env.pop("DRI_PRIME", None)

    if clean["shader_cache"]:
        env.pop("MESA_SHADER_CACHE_DISABLE", None)
        env["MESA_SHADER_CACHE_MAX_SIZE"] = clean["shader_cache_max_size"]
    else:
        env["MESA_SHADER_CACHE_DISABLE"] = "true"
        env.pop("MESA_SHADER_CACHE_MAX_SIZE", None)

    if clean["mesa_glthread"]:
        env["mesa_glthread"] = "true"
    else:
        env.pop("mesa_glthread", None)

    # OpenGL VSync is controlled through MangoHud's GL hook; it is not a
    # display-wide compositor or Vulkan presentation override.
    if clean["mangohud"]:
        if not mangohud_path or not Path(mangohud_path).is_file():
            raise FileNotFoundError(
                "MangoHud is required for the selected overlay/FPS/VSync profile. Install the mangohud package."
            )
        command = [mangohud_path, *command]
        env["MANGOHUD"] = "1"
        config = _mangohud_config(clean)
        if config:
            env["MANGOHUD_CONFIG"] = config
        else:
            env.pop("MANGOHUD_CONFIG", None)
    else:
        env.pop("MANGOHUD", None)
        env.pop("MANGOHUD_CONFIG", None)

    return command, env
