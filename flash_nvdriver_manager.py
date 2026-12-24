#!/usr/bin/env python3
"""FLASH's safe integration layer for the MIT-licensed nvdriver project.

This manager only detects hardware, initializes the pinned source submodule,
runs offline checks, builds modules, or stages module files in a non-system
directory. It never loads, installs, unloads, signs, or tunes a kernel driver.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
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
            }
        )
    return devices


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
            "kernel-module build, and non-system staging only; no live driver installation."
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_argument_parser()
    args = parser.parse_args(argv)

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
                    for name in ("nvidia", "nvidia_rs", "nvidia_drm", "nvidia_rs_drm")
                },
                "source": source,
                "runtime_testable": bool(devices),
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
