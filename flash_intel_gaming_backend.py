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

def validate_profile(name: str, executable: str, gpu: str = "default", mangohud: bool = False, fps_limit: int = 0, shader_cache: bool = True) -> dict[str, Any]:
    if not isinstance(name, str) or not PROFILE_NAME.fullmatch(name.strip()):
        raise ValueError("Profile name must be 1–64 safe letters, numbers, spaces, dots, underscores or hyphens.")
    path = Path(executable).expanduser()
    if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Select an existing, executable application or game file using an absolute path.")
    if gpu not in GPU_SELECTORS and not (isinstance(gpu, str) and PCI_SELECTOR.fullmatch(gpu)):
        raise ValueError("GPU selection must be Default, Secondary Mesa GPU or a validated PCI selector.")
    if not isinstance(mangohud, bool) or not isinstance(shader_cache, bool):
        raise ValueError("Overlay and shader-cache settings must be boolean values.")
    if isinstance(fps_limit, bool) or not isinstance(fps_limit, int) or not (fps_limit == 0 or 15 <= fps_limit <= 360):
        raise ValueError("FPS limit must be 0 (unlimited) or between 15 and 360.")
    return {"name": name.strip(), "executable": str(path), "gpu": gpu, "mangohud": mangohud or fps_limit > 0, "fps_limit": fps_limit, "shader_cache": shader_cache}

def parse_profile_document(content: str) -> list[dict[str, Any]]:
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
        seen.add(name.casefold())
        gpu = profile.get("gpu", "default")
        if gpu not in GPU_SELECTORS and not (isinstance(gpu, str) and PCI_SELECTOR.fullmatch(gpu)):
            continue
        fps_limit = profile.get("fps_limit", 0)
        if isinstance(fps_limit, bool) or not isinstance(fps_limit, int) or not (fps_limit == 0 or 15 <= fps_limit <= 360):
            continue
        mangohud, shader_cache = profile.get("mangohud", False), profile.get("shader_cache", True)
        if not isinstance(mangohud, bool) or not isinstance(shader_cache, bool):
            continue
        profiles.append({"name": name, "executable": executable, "gpu": gpu, "mangohud": mangohud or fps_limit > 0, "fps_limit": fps_limit, "shader_cache": shader_cache})
    return profiles

def serialize_profile_document(profiles: list[dict[str, Any]]) -> str:
    validated: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in profiles:
        profile = validate_profile(item.get("name"), item.get("executable"), item.get("gpu", "default"), item.get("mangohud", False), item.get("fps_limit", 0), item.get("shader_cache", True))
        if profile["name"].casefold() in seen:
            raise ValueError("Duplicate gaming profile names are not allowed.")
        seen.add(profile["name"].casefold())
        validated.append(profile)
    return json.dumps({"version": 1, "applications": validated}, indent=2) + "\n"

def build_launch_spec(profile: Mapping[str, Any], environ: Mapping[str, str], *, mangohud_path: str | None = None) -> tuple[list[str], dict[str, str]]:
    clean = validate_profile(str(profile.get("name", "")), str(profile.get("executable", "")), str(profile.get("gpu", "default")), profile.get("mangohud", False), profile.get("fps_limit", 0), profile.get("shader_cache", True))
    command = [clean["executable"]]
    env = dict(environ)
    if clean["gpu"] == "secondary":
        env["DRI_PRIME"] = "1"
    elif str(clean["gpu"]).startswith("pci-"):
        env["DRI_PRIME"] = clean["gpu"]
    else:
        env.pop("DRI_PRIME", None)
    if clean["shader_cache"]:
        env.pop("MESA_SHADER_CACHE_DISABLE", None)
    else:
        env["MESA_SHADER_CACHE_DISABLE"] = "true"
    if clean["mangohud"]:
        if not mangohud_path or not Path(mangohud_path).is_file():
            raise FileNotFoundError("MangoHud is required for the selected overlay/FPS-limit profile. Install the mangohud package.")
        command = [mangohud_path, "--dlsym", *command]
        env["MANGOHUD"] = "1"
        if clean["fps_limit"]:
            env["MANGOHUD_CONFIG"] = "fps_limit=" + str(clean["fps_limit"])
        else:
            env.pop("MANGOHUD_CONFIG", None)
    else:
        env.pop("MANGOHUD", None)
        env.pop("MANGOHUD_CONFIG", None)
    return command, env