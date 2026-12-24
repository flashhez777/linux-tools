#!/usr/bin/env python3
"""FLASH integration and guarded secondary-GPU installer for upstream nvdriver.

The installer keeps an Intel/AMD iGPU primary and offers either a compute-only
profile or the upstream standalone 580.x DRM/KMS + PRIME profile for a secondary
NVIDIA dGPU. It does not claim unsupported GPU/display combinations work.
"""

from __future__ import annotations

import argparse
import fnmatch
import gzip
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = ROOT / "drivers" / "nvdriver"
PINNED_UPSTREAM_COMMIT = "8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0"
PCI_BDF_RE = re.compile(r"^[0-9a-fA-F]{4,8}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
DISPLAY_CLASS_PREFIX = "0x03"
NVIDIA_VENDOR_ID = "0x10de"
REQUIRED_SOURCE_FILES = ("Makefile", "Cargo.toml", "LICENSE")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return ""


def detect_nvidia_devices(pci_root: Path | str = Path("/sys/bus/pci/devices")) -> list[dict[str, str]]:
    """Return NVIDIA PCI display controllers. No vendor tools or device opens are used."""
    root = Path(pci_root)
    try:
        entries = sorted(root.iterdir(), key=lambda item: item.name)
    except OSError:
        return []

    devices: list[dict[str, str]] = []
    for entry in entries:
        if not PCI_BDF_RE.fullmatch(entry.name):
            continue
        if _read(entry / "vendor").lower() != NVIDIA_VENDOR_ID:
            continue
        class_id = _read(entry / "class").lower()
        if not class_id.startswith(DISPLAY_CLASS_PREFIX):
            continue
        try:
            driver_link = entry / "driver"
            driver = driver_link.resolve(strict=True).name if driver_link.is_symlink() else "unbound"
        except OSError:
            driver = "unbound"
        devices.append(
            {
                "pci_address": entry.name,
                "vendor_id": NVIDIA_VENDOR_ID,
                "device_id": _read(entry / "device").lower() or "unknown",
                "class": class_id or "unknown",
                "driver": driver,
                "boot_vga": _read(entry / "boot_vga") or "unknown",
            }
        )
    return devices




def parse_kernel_drm_config(data: str) -> dict[str, Any]:
    """Parse the kernel's DRM/KMS build flags without guessing missing values."""
    required = ("CONFIG_DRM", "CONFIG_DRM_KMS_HELPER")
    values: dict[str, str] = {}
    duplicates: list[str] = []
    for line in data.splitlines():
        if line.startswith("# CONFIG_") and line.endswith(" is not set"):
            key, value = line[2:-11], "n"
        elif line.startswith("CONFIG_") and "=" in line:
            key, value = line.split("=", 1)
        else:
            continue
        if key not in required:
            continue
        if key in values:
            duplicates.append(key)
        values[key] = value
    disabled = [key for key in required if values.get(key) == "n"]
    missing = [key for key in required if key not in values]
    invalid = [key for key in required if key in values and values[key] not in {"y", "m", "n"}]
    eligible = not (disabled or missing or invalid or duplicates)
    return {
        "eligible": eligible,
        "values": {key: values.get(key) for key in required},
        "disabled": sorted(set(disabled)),
        "missing": sorted(set(missing)),
        "invalid": sorted(set(invalid + duplicates)),
    }


def kernel_drm_config_status(
    kernel_release: str,
    *,
    config_paths: Sequence[Path] | None = None,
) -> dict[str, Any]:
    """Read the running kernel config from Kali's boot config or prepared headers."""
    candidates = list(config_paths) if config_paths is not None else [
        Path(f"/boot/config-{kernel_release}"),
        Path(f"/lib/modules/{kernel_release}/build/.config"),
    ]
    for candidate in candidates:
        try:
            data = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        report = parse_kernel_drm_config(data)
        report["source"] = str(candidate)
        return report
    return {
        "eligible": False,
        "source": None,
        "values": {},
        "disabled": [],
        "missing": ["CONFIG_DRM", "CONFIG_DRM_KMS_HELPER"],
        "invalid": [],
    }


def parse_kernel_config_option(data: str, option: str) -> str | None:
    """Return one Kconfig tristate (y/m/n), or None when absent/ambiguous."""
    if not re.fullmatch(r"CONFIG_[A-Z0-9_]+", option):
        raise ValueError(f"Invalid kernel configuration key: {option}")
    values: set[str] = set()
    for line in data.splitlines():
        if line == f"# {option} is not set":
            values.add("n")
        elif line.startswith(option + "="):
            values.add(line.split("=", 1)[1].strip())
    if len(values) != 1:
        return None
    value = next(iter(values))
    return value if value in {"y", "m", "n"} else None


def kernel_config_option_status(
    option: str,
    kernel_release: str | None = None,
    *,
    config_paths: Sequence[Path] | None = None,
    proc_config: Path | None = Path("/proc/config.gz"),
) -> dict[str, str | None]:
    """Read one kernel config option from boot config, headers, or CONFIG_IKCONFIG_PROC."""
    release = kernel_release or platform.uname().release
    candidates = list(config_paths) if config_paths is not None else [
        Path(f"/boot/config-{release}"),
        Path(f"/lib/modules/{release}/build/.config"),
    ]
    for candidate in candidates:
        try:
            data = candidate.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        value = parse_kernel_config_option(data, option)
        if value is not None:
            return {"value": value, "source": str(candidate)}
    if proc_config is not None:
        try:
            with gzip.open(proc_config, "rt", encoding="utf-8") as stream:
                value = parse_kernel_config_option(stream.read(), option)
        except (OSError, EOFError, gzip.BadGzipFile, UnicodeError):
            value = None
        if value is not None:
            return {"value": value, "source": str(proc_config)}
    return {"value": None, "source": None}


def find_vkms_module_files(
    kernel_release: str | None = None,
    *,
    modules_root: Path | str = Path("/lib/modules"),
) -> list[str]:
    """Find installed VKMS module files for the running kernel, including compression."""
    release = kernel_release or platform.uname().release
    root = Path(modules_root) / release
    if not root.is_dir():
        return []
    try:
        paths = sorted(path for path in root.glob("**/vkms.ko*") if path.is_file())
    except OSError:
        return []
    return [str(path) for path in paths]


def _resolved_library_version(path: Path) -> str | None:
    try:
        if not path.exists():
            return None
        target = path.resolve(strict=True)
    except OSError:
        return None
    match = re.search(r"\.so\.(\d+(?:\.\d+){1,2})$", target.name)
    return match.group(1) if match else None


def nvidia_prime_userspace_status(
    library_roots: Sequence[Path] | None = None,
    vulkan_roots: Sequence[Path] | None = None,
    vulkan_layer_roots: Sequence[Path] | None = None,
) -> dict[str, Any]:
    """Require version-aligned 580.x CUDA/GLX/EGL libraries and Vulkan ICD/Optimus layer."""
    if library_roots is None:
        libs = [Path("/usr/lib64"), Path("/usr/lib")]
        try:
            libs.extend(sorted(Path("/usr/lib").glob("*-linux-gnu")))
        except OSError:
            pass
    else:
        libs = list(library_roots)
    icd_roots = list(vulkan_roots) if vulkan_roots is not None else [
        Path("/usr/share/vulkan/icd.d"), Path("/etc/vulkan/icd.d")
    ]
    layer_roots = list(vulkan_layer_roots) if vulkan_layer_roots is not None else [
        Path("/usr/share/vulkan/implicit_layer.d"), Path("/etc/vulkan/implicit_layer.d")
    ]

    sonames = {
        "CUDA": "libcuda.so.1",
        "GLX": "libGLX_nvidia.so.0",
        "EGL": "libEGL_nvidia.so.0",
    }
    resolved: dict[str, str | None] = {}
    versions: dict[str, str | None] = {}
    for label, soname in sonames.items():
        resolved[label] = None
        versions[label] = None
        for root in libs:
            candidate = root / soname
            version = _resolved_library_version(candidate)
            if version:
                resolved[label] = str(candidate.resolve())
                versions[label] = version
                break

    blockers: list[str] = []
    for label, soname in sonames.items():
        if not versions[label]:
            blockers.append(
                f"NVIDIA {soname} is missing; install the matching NVIDIA 580.x CUDA/GLX/EGL userspace components."
            )
    present_versions = {version for version in versions.values() if version}
    if len(present_versions) > 1:
        blockers.append(
            "NVIDIA CUDA, GLX and EGL libraries do not have one matching version "
            f"(found {versions}); align the userspace packages."
        )
    version = versions["GLX"]
    if version and not version.startswith("580."):
        blockers.append(
            f"NVIDIA userspace {version} is not compatible with this pinned native standalone DRM/KMS profile; "
            "the upstream standalone Stage 2 stack is 580.x-only."
        )

    icd_paths = [
        root / "nvidia_icd.json"
        for root in icd_roots
        if (root / "nvidia_icd.json").is_file()
    ]
    icd_libraries: list[dict[str, str]] = []
    for icd_path in icd_paths:
        try:
            manifest = json.loads(icd_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        icd = manifest.get("ICD", {}) if isinstance(manifest, dict) else {}
        library_path = icd.get("library_path") if isinstance(icd, dict) else None
        if not isinstance(library_path, str) or not library_path.strip():
            continue
        candidate = Path(library_path)
        candidates = [candidate] if candidate.is_absolute() else [root / candidate for root in libs]
        for library in candidates:
            lib_version = _resolved_library_version(library)
            if lib_version:
                icd_libraries.append({
                    "manifest": str(icd_path),
                    "library": str(library.resolve()),
                    "version": lib_version,
                })
                break
    if not icd_paths:
        blockers.append("NVIDIA Vulkan ICD nvidia_icd.json is missing; Vulkan PRIME offload cannot be enabled.")
    elif not icd_libraries:
        blockers.append("NVIDIA Vulkan ICD is invalid or its library_path does not resolve to an installed NVIDIA 580.x library.")
    elif version and any(item["version"] != version for item in icd_libraries):
        blockers.append("NVIDIA Vulkan ICD library version does not match the active GLX/EGL userspace.")

    optimus_layer = False
    layer_files: list[str] = []
    for root in layer_roots:
        try:
            candidates = sorted(root.glob("*.json"))
        except OSError:
            candidates = []
        for candidate in candidates:
            try:
                manifest = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
            if not isinstance(manifest, dict):
                continue
            layer = manifest.get("layer")
            if not isinstance(layer, dict) or layer.get("name") != "VK_LAYER_NV_optimus":
                continue
            layer_library = layer.get("library_path")
            if not isinstance(layer_library, str) or not layer_library:
                continue
            library = Path(layer_library)
            candidates_for_library = [library] if library.is_absolute() else [root_lib / library for root_lib in libs]
            layer_version = None
            for path in candidates_for_library:
                layer_version = _resolved_library_version(path)
                if layer_version:
                    break
            if version and layer_version == version:
                optimus_layer = True
                layer_files.append(str(candidate))
    if not optimus_layer:
        blockers.append(
            "NVIDIA implicit Vulkan layer VK_LAYER_NV_optimus is missing or does not match the installed 580.x libraries."
        )

    return {
        "eligible": not blockers,
        "version": version,
        "libraries": versions,
        "library_paths": resolved,
        "vulkan_icd": [str(path) for path in icd_paths],
        "vulkan_icd_libraries": icd_libraries,
        "vulkan_optimus_layer": optimus_layer,
        "vulkan_layer_files": layer_files,
        "blockers": blockers,
    }


def nvidia_drm_inventory(
    pci_root: Path | str = Path("/sys/bus/pci/devices"),
    drm_root: Path | str = Path("/sys/class/drm"),
    *,
    driver_filter: str | None = "nvidia_rs",
) -> list[dict[str, Any]]:
    """Inventory DRM cards/render nodes whose sysfs device is an NVIDIA PCI function."""
    pci, drm = Path(pci_root), Path(drm_root)
    found: list[dict[str, Any]] = []
    try:
        entries = sorted(drm.iterdir(), key=lambda item: item.name)
    except OSError:
        return found
    for entry in entries:
        if not re.fullmatch(r"(?:card\d+|renderD\d+)", entry.name):
            continue
        device_link = entry / "device"
        try:
            bdf = device_link.resolve(strict=True).name
        except OSError:
            continue
        if not PCI_BDF_RE.fullmatch(bdf) or _read(pci / bdf / "vendor").lower() != NVIDIA_VENDOR_ID:
            continue
        try:
            driver_link = pci / bdf / "driver"
            driver = driver_link.resolve(strict=True).name if driver_link.is_symlink() else "unbound"
        except OSError:
            driver = "unbound"
        if driver_filter is not None and driver != driver_filter:
            continue
        connectors = []
        if entry.name.startswith("card"):
            for status_file in sorted(drm.glob(f"{entry.name}-*/status")):
                connectors.append({
                    "name": status_file.parent.name,
                    "status": _read(status_file) or "unknown",
                })
        found.append({
            "node": entry.name,
            "pci_address": bdf,
            "driver": driver,
            "connectors": connectors,
        })
    return found

def secondary_gpu_layout_status(
    pci_root: Path | str = Path("/sys/bus/pci/devices"),
    drm_root: Path | str = Path("/sys/class/drm"),
    *,
    allow_nvidia_connected_output: bool = False,
) -> dict[str, Any]:
    """Require an Intel/AMD boot VGA and an NVIDIA non-primary, non-display dGPU."""
    pci, drm = Path(pci_root), Path(drm_root)
    controllers: list[dict[str, str]] = []
    try:
        entries = sorted(pci.iterdir(), key=lambda item: item.name)
    except OSError:
        entries = []
    for entry in entries:
        if not PCI_BDF_RE.fullmatch(entry.name):
            continue
        class_id = _read(entry / "class").lower()
        vendor = _read(entry / "vendor").lower()
        if not class_id.startswith(DISPLAY_CLASS_PREFIX) or not vendor:
            continue
        try:
            link = entry / "driver"
            driver = link.resolve(strict=True).name if link.is_symlink() else "unbound"
        except OSError:
            driver = "unbound"
        controllers.append({
            "pci_address": entry.name,
            "vendor_id": vendor,
            "device_id": _read(entry / "device").lower() or "unknown",
            "class": class_id,
            "driver": driver,
            "boot_vga": _read(entry / "boot_vga") or "unknown",
        })

    nvidia = [item for item in controllers if item["vendor_id"] == NVIDIA_VENDOR_ID]
    primary = [
        item for item in controllers
        if item["vendor_id"] in {"0x8086", "0x1002"} and item["boot_vga"] == "1"
    ]
    blockers: list[str] = []
    if not nvidia:
        blockers.append("No NVIDIA PCI display/3D controller is visible; an Intel/AMD GPU cannot be converted into an NVIDIA dGPU.")
    if not primary:
        blockers.append("No Intel/AMD boot_vga=1 primary display adapter was positively identified.")
    for item in nvidia:
        # Some 3D-class PCI devices do not expose boot_vga. A positively identified
        # Intel/AMD boot VGA plus no active NVIDIA display output is sufficient in
        # that case; an NVIDIA boot_vga=1 is always a hard stop.
        if item["boot_vga"] == "1":
            blockers.append(f"NVIDIA device {item['pci_address']} is marked as the boot display adapter.")
        elif item["boot_vga"] not in {"0", "unknown"}:
            blockers.append(f"NVIDIA device {item['pci_address']} has an unrecognized boot_vga value ({item['boot_vga']}).")
        if item["driver"] == "vfio-pci":
            blockers.append(f"NVIDIA device {item['pci_address']} is bound to vfio-pci; refusing to take it from a VM.")

    connected_nvidia: list[str] = []
    try:
        connectors = sorted(drm.glob("card*-*/status"))
    except OSError:
        connectors = []
    for status_file in connectors:
        if _read(status_file).lower() != "connected":
            continue
        card = status_file.parent.name.split("-", 1)[0]
        try:
            bdf = (drm / card / "device").resolve(strict=True).name
        except OSError:
            continue
        if PCI_BDF_RE.fullmatch(bdf) and _read(pci / bdf / "vendor").lower() == NVIDIA_VENDOR_ID:
            connected_nvidia.append(f"{bdf} ({status_file.parent.name})")
    if connected_nvidia and not allow_nvidia_connected_output:
        blockers.append(
            "An active display output is connected to NVIDIA hardware; use the PRIME/DRM/KMS profile to enable it: "
            + ", ".join(connected_nvidia)
        )
    return {
        "eligible": not blockers,
        "blockers": blockers,
        "primary": primary[0] if primary else None,
        "nvidia_devices": nvidia,
        "connected_nvidia_outputs": connected_nvidia,
        "display_controllers": controllers,
    }


def vkms_drm_inventory(
    drm_root: Path | str = Path("/sys/class/drm"),
) -> list[dict[str, Any]]:
    """Return DRM cards whose backing kernel device is bound to the vkms driver."""
    root = Path(drm_root)
    try:
        entries = sorted(root.iterdir(), key=lambda item: item.name)
    except OSError:
        return []

    devices: list[dict[str, Any]] = []
    for entry in entries:
        if not re.fullmatch(r"card\d+", entry.name):
            continue
        try:
            backing_device = (entry / "device").resolve(strict=True)
            driver = (backing_device / "driver").resolve(strict=True).name
        except OSError:
            continue
        if driver != "vkms":
            continue

        connectors: list[dict[str, str]] = []
        for status_file in sorted(root.glob(f"{entry.name}-*/status")):
            connectors.append({
                "name": status_file.parent.name,
                "status": _read(status_file) or "unknown",
            })
        devices.append({
            "node": entry.name,
            "driver": driver,
            "device_path": str(backing_device),
            "connectors": connectors,
        })
    return devices


def virtual_kms_status(
    module_root: Path | str = Path("/sys/module"),
    drm_root: Path | str = Path("/sys/class/drm"),
    *,
    kernel_release: str | None = None,
    config_paths: Sequence[Path] | None = None,
    proc_config: Path | None = Path("/proc/config.gz"),
    modules_root: Path | str = Path("/lib/modules"),
) -> dict[str, Any]:
    """Report VKMS module/built-in availability without confusing it with NVIDIA."""
    release = kernel_release or platform.uname().release
    config = kernel_config_option_status(
        "CONFIG_DRM_VKMS",
        release,
        config_paths=config_paths,
        proc_config=proc_config,
    )
    module_in_sysfs = (Path(module_root) / "vkms").is_dir()
    devices = vkms_drm_inventory(drm_root)
    module_files = find_vkms_module_files(release, modules_root=modules_root)
    module_builtin = config["value"] == "y"
    module_configured = config["value"] in {"y", "m"}
    module_available = module_builtin or module_in_sysfs or bool(module_files)
    # A built-in driver is not guaranteed to have a /sys/module entry.
    # A VKMS-bound DRM card is definitive evidence that the driver registered.
    module_loaded = module_in_sysfs or bool(devices)
    return {
        "kernel_release": release,
        "kernel_config": config,
        "module_builtin": module_builtin,
        "module_configured": module_configured,
        "module_available": module_available,
        "module_files": module_files,
        "module_loaded": module_loaded,
        "gpu_backend": "vkms (software-only virtual KMS)",
        "devices": devices,
        "creates_nvidia_pci_device": False,
        "nvidia_prime_offload": False,
        "warning": (
            "VKMS supplies a virtual DRM/KMS display device only. It has no NVIDIA PCI identity, "
            "CUDA, NVENC, VRAM, hardware 3D engine, or NVIDIA PRIME render-offload capability."
        ),
    }


def virtual_kms_command(
    args: argparse.Namespace,
    *,
    module_root: Path | str = Path("/sys/module"),
    drm_root: Path | str = Path("/sys/class/drm"),
    kernel_release: str | None = None,
    config_paths: Sequence[Path] | None = None,
    proc_config: Path | None = Path("/proc/config.gz"),
    modules_root: Path | str = Path("/lib/modules"),
) -> int:
    """Control Linux VKMS, supporting both built-in and loadable kernel configurations."""
    action = args.action

    def status() -> dict[str, Any]:
        return virtual_kms_status(
            module_root,
            drm_root,
            kernel_release=kernel_release,
            config_paths=config_paths,
            proc_config=proc_config,
            modules_root=modules_root,
        )

    if action == "status":
        _print_json(status())
        return 0

    if action in {"start", "stop"} and os.geteuid() != 0:
        print("[FLASH][ERROR] VKMS start/stop requires root; run this command with sudo.", file=sys.stderr)
        return 2

    if action == "start":
        report = status()
        if report["devices"]:
            _print_json(report)
            print("[FLASH][INFO] VKMS is already active; no changes were needed.")
            return 0

        config_value = report.get("kernel_config", {}).get("value")
        release = report.get("kernel_release") or kernel_release or platform.uname().release
        if config_value == "n":
            _print_json(report)
            print(
                "[FLASH][ERROR] The running kernel has CONFIG_DRM_VKMS disabled (n). "
                "VKMS cannot be loaded into this kernel. Boot a kernel built with "
                "CONFIG_DRM_VKMS=m or CONFIG_DRM_VKMS=y; installing headers alone cannot enable it.",
                file=sys.stderr,
            )
            return 2

        if config_value == "y":
            _print_json(report)
            print(
                "[FLASH][ERROR] VKMS is compiled into this kernel (CONFIG_DRM_VKMS=y), "
                "so it is not a loadable module. No VKMS DRM card registered; inspect "
                "'dmesg -T | grep -i vkms' and verify the booted kernel/configuration.",
                file=sys.stderr,
            )
            return 2

        if report["module_loaded"]:
            _print_json(report)
            print(
                "[FLASH][ERROR] vkms is present in /sys/module but no VKMS DRM card is registered. "
                "Inspect 'dmesg -T | grep -i vkms' before retrying.",
                file=sys.stderr,
            )
            return 2

        modprobe = shutil.which("modprobe")
        if not modprobe:
            print("[FLASH][ERROR] kmod's modprobe command is required to load VKMS.", file=sys.stderr)
            return 2

        result = subprocess.run(
            [modprobe, "vkms"], capture_output=True, text=True, check=False, timeout=30
        )
        if result.returncode != 0:
            # If the module file exists but depmod metadata is stale, rebuild only
            # the running kernel's module index and make one bounded retry.
            module_files = report["module_files"]
            depmod = shutil.which("depmod")
            if module_files and depmod:
                index = subprocess.run(
                    [depmod, "-a", release], capture_output=True, text=True,
                    check=False, timeout=60,
                )
                if index.returncode == 0:
                    result = subprocess.run(
                        [modprobe, "vkms"], capture_output=True, text=True,
                        check=False, timeout=30,
                    )
            if result.returncode != 0:
                _print_json(report)
                detail = (result.stderr or result.stdout).strip()
                if config_value == "m" and not module_files:
                    print(
                        f"[FLASH][ERROR] CONFIG_DRM_VKMS=m, but vkms.ko is missing from "
                        f"/lib/modules/{release}. The running kernel's module package is incomplete "
                        "or mismatched. Reinstall the package that supplied this exact running kernel "
                        "and boot it again; headers alone do not contain the VKMS binary.",
                        file=sys.stderr,
                    )
                else:
                    print(
                        "[FLASH][ERROR] modprobe could not load VKMS. "
                        + (detail or "No additional error text was provided."),
                        file=sys.stderr,
                    )
                return result.returncode or 1

        report = status()
        _print_json(report)
        if not report["devices"]:
            print(
                "[FLASH][ERROR] modprobe completed, but no DRM card bound to vkms appeared. "
                "Inspect 'dmesg -T | grep -i vkms' and the running kernel configuration.",
                file=sys.stderr,
            )
            return 2
        print("[FLASH][INFO] Kernel virtual KMS is active. No NVIDIA driver or PCI device was created.")
        return 0

    if action == "stop":
        report = status()
        if report["module_builtin"]:
            _print_json(report)
            print(
                "[FLASH][ERROR] VKMS is built into the running kernel and cannot be unloaded. "
                "Use a different kernel configuration to disable it.",
                file=sys.stderr,
            )
            return 2
        if not report["module_loaded"]:
            _print_json(report)
            print("[FLASH][INFO] VKMS is not loaded.")
            return 0
        if not report["devices"]:
            print("[FLASH][ERROR] VKMS has no identifiable DRM card; refusing to unload an ambiguous module.", file=sys.stderr)
            return 2
        fuser = shutil.which("fuser")
        if not fuser:
            print("[FLASH][ERROR] fuser is required to prove VKMS DRM nodes are unused; refusing to unload.", file=sys.stderr)
            return 2
        nodes = [str(Path("/dev/dri") / item["node"]) for item in report["devices"]]
        usage = subprocess.run(
            [fuser, "-s", *nodes], capture_output=True, text=True, check=False, timeout=20
        )
        if usage.returncode == 0:
            print("[FLASH][ERROR] A process is using a VKMS DRM node. Close its client and retry.", file=sys.stderr)
            return 2
        if usage.returncode != 1:
            print("[FLASH][ERROR] Could not verify VKMS DRM node usage; refusing to unload.", file=sys.stderr)
            return 2
        modprobe = shutil.which("modprobe")
        if not modprobe:
            print("[FLASH][ERROR] kmod's modprobe command is required to unload VKMS.", file=sys.stderr)
            return 2
        result = subprocess.run([modprobe, "-r", "vkms"], check=False, timeout=30)
        if result.returncode != 0:
            print("[FLASH][ERROR] Could not unload VKMS.", file=sys.stderr)
            return result.returncode or 1
        _print_json(status())
        return 0

    if action == "test":
        report = status()
        if not report["devices"]:
            print("[FLASH][ERROR] Start VKMS first: sudo ./flash-nvidia-driver.sh virtual-kms start", file=sys.stderr)
            _print_json(report)
            return 2
        modetest = shutil.which("modetest")
        if not modetest:
            print(
                "[FLASH][ERROR] modetest is not installed. Install the distribution package providing libdrm's modetest utility (commonly libdrm-tests).",
                file=sys.stderr,
            )
            return 2
        print("[FLASH][INFO] Running read-only DRM connector enumeration against VKMS; this does not test NVIDIA.")
        result = subprocess.run([modetest, "-M", "vkms", "-c"], check=False, timeout=60)
        return result.returncode

    print(f"[FLASH][ERROR] Unknown VKMS action: {action}", file=sys.stderr)
    return 2


def simulated_secondary_gpu_layout_status(
    *,
    device_id: str = "0x2684",
    class_id: str = "0x030200",
) -> dict[str, Any]:
    """Exercise secondary-GPU topology checks against temporary synthetic PCI sysfs.

    The generated data is deliberately isolated from /sys and is never accepted by
    the real installer. It validates only FLASH's PCI-layout preflight logic.
    """
    normalized_device_id = device_id.lower()
    normalized_class_id = class_id.lower()
    if not re.fullmatch(r"0x[0-9a-f]{4}", normalized_device_id):
        raise ValueError("NVIDIA device ID must be exactly four hexadecimal digits (for example 0x2684).")
    if normalized_class_id not in {"0x030000", "0x030200"}:
        raise ValueError("NVIDIA class ID must be 0x030000 (VGA) or 0x030200 (3D controller).")

    with tempfile.TemporaryDirectory(prefix="flash-nvidia-pci-simulation-") as directory:
        root = Path(directory)
        pci_root = root / "pci"
        drm_root = root / "drm"
        pci_root.mkdir()
        drm_root.mkdir()

        synthetic_functions = (
            ("0000:00:02.0", "0x8086", "0x46a6", "0x030000", "1"),
            ("0000:01:00.0", NVIDIA_VENDOR_ID, normalized_device_id, normalized_class_id, "0"),
        )
        for bdf, vendor, device, pci_class, boot_vga in synthetic_functions:
            function = pci_root / bdf
            function.mkdir()
            for filename, value in (
                ("vendor", vendor),
                ("device", device),
                ("class", pci_class),
                ("boot_vga", boot_vga),
            ):
                (function / filename).write_text(value + "\n", encoding="ascii")

        layout = secondary_gpu_layout_status(
            pci_root, drm_root, allow_nvidia_connected_output=True
        )
        inventory = detect_nvidia_devices(pci_root)

    return {
        "simulation": True,
        "hardware_present": False,
        "installation_allowed": False,
        "runtime_testable": False,
        "secondary_gpu_layout": layout,
        "synthetic_nvidia_inventory": inventory,
        "warning": (
            "Synthetic PCI data only. No device was added to the host, no real GPU was probed, "
            "and this result cannot authorize driver installation or runtime testing."
        ),
    }


def secondary_install_environment(display_mode: str = "compute") -> dict[str, str]:
    """Build the upstream install.sh environment for a secondary NVIDIA dGPU."""
    if display_mode not in {"compute", "prime"}:
        raise ValueError(f"Unknown NVIDIA display mode: {display_mode}")
    prime = display_mode == "prime"
    return {
        "AUTOLOAD": "1",
        "LOAD_DESKTOP_KMS": "1" if prime else "0",
        "STANDALONE_DESKTOP": "1" if prime else "0",
        "BUILD_BRIDGES": "0",
        "BIND_DEV_NODES": "1",
        "CONFIGURE_MODPROBE": "1",
        "CONFIGURE_UDEV": "1",
        "AUTO_TUNE": "0",
        "NVDRIVER_AUTO_TUNE": "0",
        "UNLOAD_STOCK": "1",
        "INSTALL_VOLTA_FOREVER": "0",
    }


def _os_release_values(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return values
    for line in lines:
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key] = value.strip().strip('"').strip("'")
    return values


def _module_alias_matches_device(
    alias_lines: Sequence[str],
    device_id: str,
    class_id: str = "0x030000",
) -> bool:
    """Match the PCI alias using the device's actual class/subclass/programming interface."""
    try:
        numeric_id = int(device_id, 16)
        numeric_class = int(class_id, 16)
    except (TypeError, ValueError):
        return False
    class_code = f"{numeric_class:06x}"
    base_class, subclass, programming_interface = (
        class_code[:2], class_code[2:4], class_code[4:6]
    )
    candidate = (
        f"pci:v000010DEd{numeric_id:08X}sv00000000sd00000000"
        f"bc{base_class}sc{subclass}i{programming_interface}"
    )
    return any(fnmatch.fnmatchcase(candidate.lower(), line.strip().lower()) for line in alias_lines)



def validate_owned_helper_destination(path: Path | str, ownership_marker: str) -> Path:
    """Refuse to replace an unrelated file or symlink under /usr/local/bin."""
    destination = Path(path)
    if destination.is_symlink():
        raise ValueError(f"Refusing to replace a symlink at {destination}.")
    if destination.exists() and ownership_marker not in _read(destination):
        raise ValueError(f"Refusing to overwrite an existing non-FLASH helper at {destination}.")
    return destination



def _rollback_upstream_install(source: Path, kernel: str, *, restore_nouveau: bool) -> None:
    print("[FLASH][NVDRIVER][ROLLBACK] Reverting nvdriver module files and managed boot configuration.", file=sys.stderr)
    for helper in (
        Path("/usr/local/bin/flash-nvidia-offload"),
        Path("/usr/local/bin/flash-nvidia-display"),
    ):
        if "FLASH_NVIDIA_" in _read(helper):
            try:
                helper.unlink()
            except OSError as exc:
                print(f"[FLASH][WARN] Could not remove {helper}: {exc}", file=sys.stderr)
    env = os.environ.copy()
    env.update({"UNLOAD": "1", "REMOVE_FIRMWARE": "1"})
    try:
        subprocess.run(["bash", "uninstall.sh"], cwd=source, env=env, check=False, timeout=900)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[FLASH][ERROR] Upstream rollback could not complete automatically: {exc}", file=sys.stderr)
    try:
        subprocess.run(["update-initramfs", "-u", "-k", kernel], check=False, timeout=900)
    except (OSError, subprocess.SubprocessError):
        pass
    if restore_nouveau:
        try:
            subprocess.run(["modprobe", "nouveau"], check=False, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass


def install_secondary_driver(
    args: argparse.Namespace,
    *,
    pci_root: Path | str = Path("/sys/bus/pci/devices"),
    drm_root: Path | str = Path("/sys/class/drm"),
) -> int:
    """Install upstream nvdriver as a boot-persistent secondary dGPU."""
    display_mode = getattr(args, "display_mode", "prime")
    prime_mode = display_mode == "prime"
    if os.geteuid() != 0:
        print("[FLASH][ERROR] Run as root (for example: curl ... | sudo bash).", file=sys.stderr)
        return 2

    distro = _os_release_values()
    distro_ids = {distro.get("ID", "").lower(), *distro.get("ID_LIKE", "").lower().split()}
    if not ({"kali", "debian", "ubuntu"} & distro_ids):
        print("[FLASH][ERROR] This automated installer supports Kali and Debian/Ubuntu-family systems only.", file=sys.stderr)
        return 2
    if platform.machine() not in {"x86_64", "aarch64"}:
        print(f"[FLASH][ERROR] Unsupported host architecture: {platform.machine()}.", file=sys.stderr)
        return 2

    source = Path(args.source_dir).resolve()
    usable, reason = _source_is_usable(source)
    if not usable:
        print(f"[FLASH][ERROR] {reason}", file=sys.stderr)
        return 2
    for required in ("install.sh", "uninstall.sh", "tools/install_preflight.py"):
        if not (source / required).is_file():
            print(f"[FLASH][ERROR] Required pinned upstream file is missing: {required}", file=sys.stderr)
            return 2

    layout = secondary_gpu_layout_status(
        pci_root, drm_root, allow_nvidia_connected_output=prime_mode
    )
    _print_json({"secondary_gpu_preflight": layout})
    if prime_mode:
        drm_config = kernel_drm_config_status(platform.uname().release)
        userspace = nvidia_prime_userspace_status()
        _print_json({"kernel_drm_kms": drm_config, "nvidia_prime_userspace": userspace})
        if not drm_config["eligible"]:
            print("[FLASH][ERROR] PRIME mode requires a kernel built with CONFIG_DRM and CONFIG_DRM_KMS_HELPER=y/m.", file=sys.stderr)
            print("[FLASH][ERROR] Install matching Kali kernel headers/configuration and use a DRM-enabled kernel.", file=sys.stderr)
            return 2
        if not userspace["eligible"]:
            for blocker in userspace["blockers"]:
                print(f"[FLASH][BLOCKED] {blocker}", file=sys.stderr)
            return 2
    if not layout["eligible"]:
        for blocker in layout["blockers"]:
            print(f"[FLASH][BLOCKED] {blocker}", file=sys.stderr)
        return 2

    kernel = platform.uname().release
    missing = _check_build_prerequisites(needs_kernel=True)
    for command in ("sudo", "modprobe", "depmod", "modinfo", "mokutil", "update-initramfs"):
        if not shutil.which(command):
            missing.append(command)
    if missing:
        print("[FLASH][ERROR] Missing prerequisites: " + ", ".join(missing), file=sys.stderr)
        return 2
    headers = Path(f"/lib/modules/{kernel}/build")
    if not headers.exists():
        print(f"[FLASH][ERROR] Matching headers for running kernel {kernel} are not installed at {headers}.", file=sys.stderr)
        return 2

    sb = subprocess.run(["mokutil", "--sb-state"], capture_output=True, text=True, check=False, timeout=20)
    if sb.returncode != 0:
        print("[FLASH][ERROR] mokutil could not verify Secure Boot state; refusing to proceed.", file=sys.stderr)
        if sb.stderr.strip():
            print(sb.stderr.strip(), file=sys.stderr)
        return 2
    if "secureboot enabled" in (sb.stdout + sb.stderr).lower():
        mok_priv = Path(os.environ.get("MOK_PRIV", "/var/lib/shim-signed/mok/MOK.priv"))
        mok_der = Path(os.environ.get("MOK_DER", "/var/lib/shim-signed/mok/MOK.der"))
        if not mok_priv.is_file() or not mok_der.is_file():
            print("[FLASH][ERROR] Secure Boot is enabled but the configured MOK key pair is missing.", file=sys.stderr)
            print("Create/enroll a MOK using Kali's Secure Boot procedure, reboot to enroll it, then rerun.", file=sys.stderr)
            return 2
        enrolled = subprocess.run(["mokutil", "--test-key", str(mok_der)], capture_output=True, text=True, check=False, timeout=20)
        if "is already enrolled" not in (enrolled.stdout + enrolled.stderr).lower():
            print("[FLASH][ERROR] The configured MOK certificate is not enrolled. Enroll it and reboot before installing.", file=sys.stderr)
            return 2

    if prime_mode:
        try:
            validate_owned_helper_destination(
                "/usr/local/bin/flash-nvidia-offload", "FLASH_NVIDIA_PRIME_OFFLOAD_HELPER"
            )
            validate_owned_helper_destination(
                "/usr/local/bin/flash-nvidia-display", "FLASH_NVIDIA_DISPLAY_ROUTING_HELPER"
            )
        except ValueError as exc:
            print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
            return 2
        for helper in (ROOT / "flash-nvidia-offload", ROOT / "flash_nvidia_display.py"):
            if not helper.is_file():
                print(f"[FLASH][ERROR] Required PRIME helper source is missing: {helper}", file=sys.stderr)
                return 2

    managed_paths = (
        Path("/etc/modprobe.d/nvdriver.conf"),
        Path("/etc/modules-load.d/nvdriver.conf"),
        Path("/etc/udev/rules.d/70-nvdriver.rules"),
        Path("/etc/systemd/system/nvdriver-devnodes.service"),
        Path("/etc/systemd/system/nvdriver-tune.service"),
    )
    existing = [str(path) for path in managed_paths if path.exists()]
    module_dir = Path(f"/lib/modules/{kernel}/updates/nvdriver")
    if Path("/sys/module/nvidia_rs").is_dir():
        bound = [
            item["pci_address"] for item in layout["nvidia_devices"]
            if (Path("/sys/bus/pci/drivers/nvidia_rs") / item["pci_address"]).exists()
        ]
        if bound:
            boot_file = Path("/etc/modules-load.d/nvdriver.conf")
            modprobe_file = Path("/etc/modprobe.d/nvdriver.conf")
            already_persistent = (
                module_dir.is_dir()
                and "nvidia_rs" in _read(boot_file).splitlines()
                and "blacklist nouveau" in _read(modprobe_file)
                and "blacklist nvidia" in _read(modprobe_file)
            )
            if already_persistent:
                modeset_loaded = Path("/sys/module/nvidia_rs_modeset").is_dir()
                drm_loaded = Path("/sys/module/nvidia_rs_drm").is_dir()
                boot_lines = _read(boot_file).splitlines()
                installed_prime = (
                    modeset_loaded and drm_loaded
                    and "nvidia_rs_modeset" in boot_lines
                    and "nvidia_rs_drm" in boot_lines
                    and "FLASH_NVIDIA_PRIME_OFFLOAD_HELPER" in _read(Path("/usr/local/bin/flash-nvidia-offload"))
                    and "FLASH_NVIDIA_DISPLAY_ROUTING_HELPER" in _read(Path("/usr/local/bin/flash-nvidia-display"))
                )
                installed_compute = (
                    not modeset_loaded and not drm_loaded
                    and "nvidia_rs_modeset" not in boot_lines
                    and "nvidia_rs_drm" not in boot_lines
                )
                if (installed_prime and prime_mode) or (installed_compute and not prime_mode):
                    print("[FLASH][INFO] nvdriver is already installed, boot-registered, and bound in the requested mode: " + display_mode)
                    return 0
                print(
                    "[FLASH][ERROR] nvdriver is already installed in a different display mode. "
                    "Run the documented upstream uninstall/recovery steps before switching between compute and PRIME.",
                    file=sys.stderr,
                )
                return 2
            print("[FLASH][ERROR] nvidia_rs is already bound, but its persistent secondary-GPU policy is incomplete. Refusing to overwrite a live driver.", file=sys.stderr)
            return 2
    if existing or module_dir.exists():
        print("[FLASH][ERROR] A previous nvdriver installation or managed policy already exists; refusing to overwrite it.", file=sys.stderr)
        print("[FLASH][ERROR] To switch between compute and PRIME profiles, run the upstream uninstaller, rebuild initramfs, then rerun this installer.", file=sys.stderr)
        print("[FLASH][ERROR] Review drivers/README.md for the recovery procedure.", file=sys.stderr)
        return 2

    fuser = shutil.which("fuser")
    device_nodes = sorted(str(path) for path in Path("/dev").glob("nvidia*"))
    if prime_mode:
        # Include stock nvidia/nouveau DRM cards too: their /dev/dri/card*
        # nodes may be held by the desktop even when /dev/nvidia* is not open.
        for node in nvidia_drm_inventory(pci_root, drm_root, driver_filter=None):
            devnode = Path("/dev/dri") / node["node"]
            if devnode.exists():
                device_nodes.append(str(devnode))
        device_nodes = sorted(set(device_nodes))
    if fuser and device_nodes:
        usage = subprocess.run([fuser, "-s", *device_nodes], capture_output=True, text=True, check=False, timeout=20)
        if usage.returncode == 0:
            print("[FLASH][ERROR] NVIDIA device nodes are in use. Stop GPU workloads and rerun.", file=sys.stderr)
            return 2
        if usage.returncode not in (0, 1):
            print("[FLASH][ERROR] Could not verify whether NVIDIA device nodes are in use; refusing to unload them.", file=sys.stderr)
            return 2

    had_nouveau = any(item["driver"] == "nouveau" for item in layout["nvidia_devices"])
    if args.dry_run:
        print("[FLASH][DRY-RUN] Hardware, kernel headers, Secure Boot and existing-install checks passed.")
        if prime_mode:
            print("[FLASH][DRY-RUN] Would build/install nvidia_rs_modeset.ko and nvidia_rs_drm.ko, enable modeset=1, and register both at boot.")
            print("[FLASH][DRY-RUN] Would install the flash-nvidia-offload launcher for GLX/EGL/Vulkan PRIME render offload.")
        else:
            print("[FLASH][DRY-RUN] Would install the core compute module with NVIDIA DRM/KMS disabled.")
        print("[FLASH][DRY-RUN] No driver module, boot policy, initramfs or GPU binding was changed.")
        return 0

    if had_nouveau:
        unload = subprocess.run(["modprobe", "-r", "nouveau"], check=False, timeout=60)
        if unload.returncode != 0:
            print("[FLASH][ERROR] nouveau could not be unloaded safely from the secondary GPU. Close GPU users and retry.", file=sys.stderr)
            return unload.returncode or 1

    preflight = subprocess.run(
        [sys.executable, "tools/install_preflight.py"],
        cwd=source, capture_output=True, text=True, check=False, timeout=120,
    )
    if preflight.stdout.strip():
        print("[FLASH][NVDRIVER] Upstream install preflight report:")
        print(preflight.stdout.strip())
    if preflight.returncode != 0:
        print("[FLASH][WARN] Upstream advisory preflight returned non-zero; continuing only with explicit FLASH safety gates.", file=sys.stderr)

    print("[FLASH][NVDRIVER] Building pinned upstream modules before touching the installed driver.", flush=True)
    result = _run_make(source, "modules", timeout=args.timeout)
    if result != 0:
        if had_nouveau:
            subprocess.run(["modprobe", "nouveau"], check=False, timeout=30)
        return result

    if prime_mode:
        required_kms_modules = (
            source / "kernel-open" / "nvidia_rs_modeset.ko",
            source / "kernel-open" / "nvidia_rs_drm.ko",
        )
        missing_kms = [str(path) for path in required_kms_modules if not path.is_file()]
        if missing_kms:
            print("[FLASH][ERROR] Upstream build did not produce both standalone DRM/KMS modules:", file=sys.stderr)
            for path in missing_kms:
                print(f"  - {path}", file=sys.stderr)
            if had_nouveau:
                subprocess.run(["modprobe", "nouveau"], check=False, timeout=30)
            return 2

    module_file = source / "kernel-open" / "nvidia_rs.ko"
    aliases = subprocess.run(["modinfo", "-F", "alias", str(module_file)], capture_output=True, text=True, check=False, timeout=20)
    if aliases.returncode != 0:
        print("[FLASH][ERROR] Could not inspect built-module PCI aliases; refusing installation.", file=sys.stderr)
        if had_nouveau:
            subprocess.run(["modprobe", "nouveau"], check=False, timeout=30)
        return 2
    unsupported = [
        item for item in layout["nvidia_devices"]
        if not _module_alias_matches_device(aliases.stdout.splitlines(), item["device_id"], item["class"])
    ]
    if unsupported:
        ids = ", ".join(f"{item['pci_address']}={item['device_id']}" for item in unsupported)
        print(f"[FLASH][ERROR] The built module does not advertise a PCI alias for: {ids}. Refusing installation.", file=sys.stderr)
        if had_nouveau:
            subprocess.run(["modprobe", "nouveau"], check=False, timeout=30)
        return 2

    env = os.environ.copy()
    env.update(secondary_install_environment(display_mode))
    env["PATH"] = str(Path.home() / ".cargo" / "bin") + os.pathsep + env.get("PATH", "")
    if prime_mode:
        print("[FLASH][NVDRIVER] Installing native NVIDIA DRM/KMS and PRIME render-offload support; Intel/AMD remains primary.", flush=True)
    else:
        print("[FLASH][NVDRIVER] Installing as a compute-only secondary dGPU; NVIDIA display KMS remains disabled.", flush=True)
    try:
        result = subprocess.run(["bash", "install.sh"], cwd=source, env=env, check=False, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        print("[FLASH][ERROR] Upstream install.sh timed out; attempting rollback.", file=sys.stderr)
        _rollback_upstream_install(source, kernel, restore_nouveau=had_nouveau)
        return 124
    except OSError as exc:
        print(f"[FLASH][ERROR] Could not run upstream install.sh: {exc}", file=sys.stderr)
        _rollback_upstream_install(source, kernel, restore_nouveau=had_nouveau)
        return 127
    if result.returncode != 0:
        _rollback_upstream_install(source, kernel, restore_nouveau=had_nouveau)
        return result.returncode

    initramfs = subprocess.run(["update-initramfs", "-u", "-k", kernel], check=False, timeout=900)
    bound = [
        item["pci_address"] for item in layout["nvidia_devices"]
        if (Path("/sys/bus/pci/drivers/nvidia_rs") / item["pci_address"]).exists()
    ]
    modules_loaded = Path("/sys/module/nvidia_rs").is_dir()
    module_path = subprocess.run(["modinfo", "-n", "nvidia_rs"], capture_output=True, text=True, check=False, timeout=20)
    boot_policy = Path("/etc/modules-load.d/nvdriver.conf")
    modprobe_policy = Path("/etc/modprobe.d/nvdriver.conf")
    boot_lines = _read(boot_policy).splitlines()
    modprobe_text = _read(modprobe_policy)
    policy_ok = (
        boot_policy.is_file()
        and "nvidia_rs" in boot_lines
        and "blacklist nouveau" in modprobe_text
        and "blacklist nvidia" in modprobe_text
    )
    modeset_module_loaded = Path("/sys/module/nvidia_rs_modeset").is_dir()
    drm_module_loaded = Path("/sys/module/nvidia_rs_drm").is_dir()
    kms_modules_loaded = modeset_module_loaded and drm_module_loaded
    any_kms_module_loaded = modeset_module_loaded or drm_module_loaded
    drm_inventory = nvidia_drm_inventory(pci_root, drm_root)
    nvidia_drm_cards = [item for item in drm_inventory if item["node"].startswith("card")]
    kms_module_paths: dict[str, str | None] = {}
    kms_paths_ok = True
    if prime_mode:
        for name in ("nvidia_rs_modeset", "nvidia_rs_drm"):
            info = subprocess.run(["modinfo", "-n", name], capture_output=True, text=True, check=False, timeout=20)
            path = info.stdout.strip() if info.returncode == 0 else None
            kms_module_paths[name] = path
            if not path or "/updates/nvdriver/" not in path:
                kms_paths_ok = False
    boot_lines_ok = (
        ("nvidia_rs_modeset" in boot_lines and "nvidia_rs_drm" in boot_lines)
        if prime_mode else
        ("nvidia_rs_modeset" not in boot_lines and "nvidia_rs_drm" not in boot_lines)
    )
    drm_options_ok = ("options nvidia_rs_drm modeset=1" in modprobe_text) if prime_mode else True
    policy_ok = policy_ok and boot_lines_ok and drm_options_ok
    if prime_mode:
        helper_specs = (
            (ROOT / "flash-nvidia-offload", "/usr/local/bin/flash-nvidia-offload"),
            (ROOT / "flash_nvidia_display.py", "/usr/local/bin/flash-nvidia-display"),
        )
        helper_results = []
        for source_path, destination in helper_specs:
            if not source_path.is_file():
                helper_results.append(subprocess.CompletedProcess([], 1))
            else:
                helper_results.append(subprocess.run(
                    ["install", "-D", "-m", "0755", str(source_path), destination],
                    check=False,
                    timeout=30,
                ))
        helper_ok = all(result.returncode == 0 for result in helper_results)
    else:
        helper_ok = True
    display_modules_ok = (
        kms_modules_loaded and bool(nvidia_drm_cards) and kms_paths_ok
        if prime_mode else not any_kms_module_loaded
    )
    verified = (
        initramfs.returncode == 0 and modules_loaded and bool(bound)
        and module_path.returncode == 0 and "/updates/nvdriver/" in module_path.stdout
        and policy_ok and display_modules_ok and helper_ok
    )
    if not verified:
        print("[FLASH][ERROR] Post-install verification failed; rolling back to prior boot policy.", file=sys.stderr)
        _print_json({
            "initramfs_updated": initramfs.returncode == 0,
            "module_loaded": modules_loaded,
            "bound_nvidia_devices": bound,
            "module_path": module_path.stdout.strip(),
            "boot_policy_valid": policy_ok,
            "display_mode": display_mode,
            "nvidia_kms_modules_loaded": kms_modules_loaded,
            "nvidia_modeset_module_loaded": modeset_module_loaded,
            "nvidia_drm_module_loaded": drm_module_loaded,
            "nvidia_drm_cards": nvidia_drm_cards,
            "nvidia_kms_module_paths": kms_module_paths,
            "nvidia_offload_helper_installed": helper_ok,
            "boot_policy_valid": policy_ok,
        })
        _rollback_upstream_install(source, kernel, restore_nouveau=had_nouveau)
        return 1

    _print_json({
        "status": "installed",
        "mode": "secondary-prime" if prime_mode else "secondary-compute-only",
        "primary_display_gpu": layout["primary"],
        "bound_nvidia_devices": bound,
        "kernel": kernel,
        "module_path": module_path.stdout.strip(),
        "autoload_at_boot": True,
        "nvidia_drm_kms": prime_mode,
        "nvidia_drm_cards": nvidia_drm_cards,
        "nvidia_offload_helper": "/usr/local/bin/flash-nvidia-offload" if prime_mode else None,
        "nvidia_display_helper": "/usr/local/bin/flash-nvidia-display" if prime_mode else None,
        "initramfs_updated": True,
    })
    if prime_mode:
        print("[FLASH][NVDRIVER] Native nvidia_rs_modeset + nvidia_rs_drm are loaded and registered for boot.")
        print("[FLASH][NVDRIVER] Use 'flash-nvidia-offload glxinfo -B', 'flash-nvidia-offload vulkaninfo --summary', or 'flash-nvidia-offload steam'.")
        print("[FLASH][NVDRIVER] Xorg Reverse PRIME helper: flash-nvidia-display status; attach the NVIDIA output provider with flash-nvidia-display enable.")
        print("[FLASH][NVDRIVER] On Wayland, connectors are exposed through /sys/class/drm; select them in the desktop display settings.")
    else:
        print("[FLASH][NVDRIVER] Registered and verified. Intel/AMD remains primary; NVIDIA is compute-only.")
    print(f"[FLASH][NVDRIVER] Reboot recommended after verifying recovery access. Run: python3 {ROOT / 'flash_nvdriver_manager.py'} status")
    return 0

def source_status(source_dir: Path | str = DEFAULT_SOURCE) -> dict[str, Any]:
    """Inspect the pinned submodule without fetching, building, or modifying it."""
    source = Path(source_dir)
    missing = [name for name in REQUIRED_SOURCE_FILES if not (source / name).is_file()]
    license_text = _read(source / "LICENSE")
    mit_license = (
        license_text.startswith("MIT License")
        and "Permission is hereby granted" in license_text
        and "Copyright (c) 2026 QuixiAI / Eric Hartford" in license_text
    )

    commit = ""
    clean = False
    if source.is_dir() and shutil.which("git"):
        try:
            result = subprocess.run(
                ["git", "-C", str(source), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if result.returncode == 0:
                commit = result.stdout.strip().lower()
                working_tree = subprocess.run(
                    ["git", "-C", str(source), "status", "--porcelain", "--untracked-files=no"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                clean = working_tree.returncode == 0 and not working_tree.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            commit = ""
            clean = False

    return {
        "path": str(source),
        "ready": not missing and mit_license,
        "missing": missing,
        "mit_license": mit_license,
        "commit": commit or None,
        "pinned_commit": PINNED_UPSTREAM_COMMIT,
        "pinned_match": commit == PINNED_UPSTREAM_COMMIT if commit else False,
        "working_tree_clean": clean,
    }


def validate_stage_directory(stage_dir: Path | str) -> Path:
    """Resolve and reject live system destinations before a staged modules_install."""
    stage = Path(stage_dir).expanduser().resolve(strict=False)
    if stage == Path("/"):
        raise ValueError("Refusing to stage kernel modules at filesystem root.")
    forbidden_roots = (
        Path("/lib"),
        Path("/usr/lib/modules"),
        Path("/usr/local/lib/modules"),
        Path("/boot"),
        Path("/etc"),
        Path("/usr/lib"),
        Path("/usr/local/lib"),
    )
    for forbidden in forbidden_roots:
        try:
            stage.relative_to(forbidden)
        except ValueError:
            continue
        raise ValueError(f"Staging path must not be inside the live system directory {forbidden}.")
    if stage in forbidden_roots:
        raise ValueError(f"Staging path must not be a live system directory: {stage}.")
    return stage


def _source_is_usable(source: Path) -> tuple[bool, str]:
    status = source_status(source)
    if not status["ready"]:
        return False, (
            f"nvdriver source is not initialized or is incomplete at {source}. "
            "Run: git submodule update --init --recursive drivers/nvdriver"
        )
    if not status["pinned_match"]:
        found = status.get("commit") or "unknown"
        return False, (
            f"nvdriver source is not at the pinned upstream commit "
            f"{PINNED_UPSTREAM_COMMIT} (found {found}). Refusing an unreviewed source revision."
        )
    if not status["working_tree_clean"]:
        return False, "nvdriver source has tracked local modifications; refusing to build unreviewed source."
    return True, ""


def _check_build_prerequisites(*, needs_kernel: bool) -> list[str]:
    missing: list[str] = []
    for command in ("git", "make", "cargo", "rustc", "python3"):
        if not shutil.which(command):
            missing.append(command)
    if needs_kernel:
        kernel_output = os.environ.get("KERNEL_OUTPUT")
        headers = Path(kernel_output).expanduser() if kernel_output else Path(
            f"/lib/modules/{platform.uname().release}/build"
        )
        if not headers.exists():
            missing.append(f"matching kernel headers ({headers})")
    return missing


def _run_make(
    source: Path,
    target: str,
    *,
    stage_dir: Path | None = None,
    timeout: int = 7200,
) -> int:
    environment = os.environ.copy()
    command = ["make", target]
    if stage_dir is not None:
        environment["INSTALL_MOD_PATH"] = str(stage_dir)
    print(f"[FLASH][NVDRIVER] Running {' '.join(command)} in {source}", flush=True)
    try:
        result = subprocess.run(
            command,
            cwd=source,
            env=environment,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"[FLASH][ERROR] {target} exceeded the {timeout}s safety timeout.", file=sys.stderr)
        return 124
    except OSError as exc:
        print(f"[FLASH][ERROR] Could not execute {target}: {exc}", file=sys.stderr)
        return 127
    return result.returncode


def _print_json(value: dict[str, Any]) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flash-nvidia-driver",
        description=(
            "FLASH NVIDIA driver integration. Source management, offline validation, "
            "build and guarded secondary-GPU installation with native 580.x DRM/KMS and PRIME offload."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    status = subparsers.add_parser("status", help="Read NVIDIA PCI inventory, module state, and source pin status")
    status.add_argument("--pci-root", type=Path, default=Path("/sys/bus/pci/devices"))
    status.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)

    init = subparsers.add_parser("init", help="Initialize the pinned nvdriver Git submodule")
    init.add_argument("--root", type=Path, default=ROOT)

    for name, help_text in (
        ("check", "Run upstream offline make check; does not load a kernel module"),
        ("build", "Build NVIDIA kernel modules against the selected kernel headers; does not load them"),
    ):
        command = subparsers.add_parser(name, help=help_text)
        command.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
        command.add_argument("--timeout", type=int, default=7200)

    stage = subparsers.add_parser(
        "stage",
        help="Install built modules into a non-system staging directory only",
    )
    stage.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    stage.add_argument("--stage-dir", type=Path, required=True)
    stage.add_argument("--timeout", type=int, default=7200)

    virtual_kms = subparsers.add_parser(
        "virtual-kms",
        help="Start, inspect, test, or safely stop the kernel's software-only VKMS display device",
        description=(
            "Controls Linux VKMS. It exposes a kernel DRM/KMS virtual display for testing; "
            "it is not NVIDIA hardware and cannot provide NVIDIA PRIME render offload."
        ),
    )
    virtual_kms.add_argument("action", choices=("status", "start", "test", "stop"))

    simulate = subparsers.add_parser(
        "simulate",
        help="Exercise NVIDIA secondary-GPU PCI checks using temporary synthetic data only",
        description=(
            "Creates an isolated temporary Intel-primary/NVIDIA-secondary PCI topology. "
            "This is a diagnostic simulation, not hardware spoofing, and can never install or load a driver."
        ),
    )
    simulate.add_argument(
        "--device-id",
        default="0x2684",
        help="Synthetic NVIDIA PCI device ID (four hexadecimal digits; default: 0x2684)",
    )
    simulate.add_argument(
        "--class-id",
        choices=("0x030000", "0x030200"),
        default="0x030200",
        help="Synthetic NVIDIA PCI class (default: 3D controller 0x030200)",
    )

    install = subparsers.add_parser(
        "install",
        help="Install nvdriver as a boot-persistent secondary NVIDIA dGPU with PRIME DRM/KMS or compute-only mode on Kali/Debian",
    )
    install.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE)
    install.add_argument("--timeout", type=int, default=7200)
    install.add_argument(
        "--display-mode",
        choices=("prime", "compute"),
        default="prime",
        help="prime loads the standalone 580.x DRM/KMS stack; compute leaves NVIDIA display modules disabled",
    )
    install.add_argument("--dry-run", action="store_true", help="Run safety checks without building or installing")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_argument_parser()
    args = parser.parse_args(argv)

    if args.command == "virtual-kms":
        return virtual_kms_command(args)

    if args.command == "simulate":
        try:
            report = simulated_secondary_gpu_layout_status(
                device_id=args.device_id,
                class_id=args.class_id,
            )
        except ValueError as exc:
            print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
            return 2
        _print_json(report)
        return 0 if report["secondary_gpu_layout"]["eligible"] else 2

    if args.command == "install":
        return install_secondary_driver(args)

    if args.command == "status":
        source = source_status(args.source_dir)
        devices = detect_nvidia_devices(args.pci_root)
        module_root = Path("/sys/module")
        _print_json(
            {
                "platform": platform.platform(),
                "kernel": platform.uname().release,
                "architecture": platform.machine(),
                "nvidia_devices": devices,
                "nvidia_device_count": len(devices),
                "modules": {
                    name: (module_root / name).is_dir()
                    for name in ("nvidia", "nvidia_rs", "nvidia_drm", "nvidia_rs_modeset", "nvidia_rs_drm")
                },
                "nvidia_drm_inventory": nvidia_drm_inventory(args.pci_root),
                "prime_userspace": nvidia_prime_userspace_status() if devices else None,
                "kernel_drm_kms": kernel_drm_config_status(platform.uname().release) if devices else None,
                "source": source,
                "runtime_testable": bool(devices),
                "secondary_gpu_layout": secondary_gpu_layout_status(args.pci_root, allow_nvidia_connected_output=True),
                "warning": (
                    None
                    if devices
                    else "No NVIDIA PCI display controller is visible. This laptop cannot runtime-test "
                    "an NVIDIA driver; Intel i915/Xe or AMDGPU remains the active iGPU driver."
                ),
            }
        )
        return 0

    if args.command == "init":
        root = Path(args.root).resolve()
        if not (root / ".gitmodules").is_file():
            print(f"[FLASH][ERROR] .gitmodules not found at {root}. Run this command from a linux-tools clone.", file=sys.stderr)
            return 2
        if not shutil.which("git"):
            print("[FLASH][ERROR] git is required to initialize the nvdriver submodule.", file=sys.stderr)
            return 2
        result = subprocess.run(
            ["git", "-C", str(root), "submodule", "update", "--init", "--recursive", "drivers/nvdriver"],
            check=False,
        )
        return result.returncode

    source = Path(args.source_dir).resolve()
    usable, reason = _source_is_usable(source)
    if not usable:
        print(f"[FLASH][ERROR] {reason}", file=sys.stderr)
        return 2

    if args.command == "check":
        missing = _check_build_prerequisites(needs_kernel=False)
        target = "check"
    elif args.command == "build":
        missing = _check_build_prerequisites(needs_kernel=True)
        target = "modules"
    elif args.command == "stage":
        missing = _check_build_prerequisites(needs_kernel=True)
        target = "modules_install"
    else:
        parser.error(f"unsupported command: {args.command}")
        return 2

    if missing:
        print("[FLASH][ERROR] Missing build prerequisites: " + ", ".join(missing), file=sys.stderr)
        return 2

    if not detect_nvidia_devices():
        print(
            "[FLASH][WARN] No NVIDIA GPU is visible. The offline operation can run, "
            "but no hardware bring-up or runtime compatibility test is possible on this laptop.",
            file=sys.stderr,
        )

    if args.command == "stage":
        try:
            stage_dir = validate_stage_directory(args.stage_dir)
        except ValueError as exc:
            print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
            return 2
        stage_dir.mkdir(parents=True, exist_ok=True)
        result = _run_make(source, target, stage_dir=stage_dir, timeout=args.timeout)
        if result != 0:
            return result
        modules = sorted(str(path) for path in stage_dir.rglob("*.ko"))
        if not modules:
            print(
                f"[FLASH][ERROR] No kernel modules were found under the staging directory {stage_dir}.",
                file=sys.stderr,
            )
            return 1
        _print_json({"status": "staged", "directory": str(stage_dir), "modules": modules})
        print("[FLASH][INFO] Modules were staged only; nothing was installed into the running system.")
        return 0

    return _run_make(source, target, timeout=args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
