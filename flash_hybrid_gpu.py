#!/usr/bin/env python3
"""FLASH Intel-host / VirtIO-GPU hybrid virtualization manager.

This manages a QEMU guest with a VirtIO GPU. It does not emulate NVIDIA PCI
hardware, load NVIDIA drivers on the host, or enable host NVIDIA PRIME offload.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Sequence

PCI_BDF_RE = re.compile(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
VM_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,47}$")
VENDOR_NAMES = {"0x8086": "intel", "0x10de": "nvidia", "0x1002": "amd", "0x1af4": "virtio"}
DEFAULT_VM_ROOT = Path.home() / ".local" / "share" / "flash-hybrid-gpu"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return ""


def _driver_name(path: Path) -> str | None:
    try:
        return (path / "driver").resolve(strict=True).name
    except OSError:
        return None


def detect_pci_display_devices(pci_root: Path | str = Path("/sys/bus/pci/devices")) -> list[dict[str, Any]]:
    """Read actual PCI display-class devices; never synthesizes entries."""
    try:
        entries = sorted(Path(pci_root).iterdir(), key=lambda item: item.name)
    except OSError:
        return []
    devices = []
    for entry in entries:
        if not PCI_BDF_RE.fullmatch(entry.name):
            continue
        vendor_id = _read(entry / "vendor").lower()
        class_id = _read(entry / "class").lower()
        if not class_id.startswith("0x03") or not re.fullmatch(r"0x[0-9a-f]{4}", vendor_id):
            continue
        devices.append({
            "pci_address": entry.name,
            "vendor_id": vendor_id,
            "device_id": _read(entry / "device").lower() or None,
            "class_id": class_id,
            "vendor": VENDOR_NAMES.get(vendor_id, "other"),
            "driver": _driver_name(entry),
            "boot_primary": _read(entry / "boot_vga") == "1",
            "source": "host PCI sysfs",
        })
    return devices


def parse_qemu_device_names(help_text: str) -> set[str]:
    names = set()
    for line in help_text.splitlines():
        match = re.search(r'\bname\s+"([^"\s]+)"', line)
        if match:
            names.add(match.group(1))
    return names


def parse_display_backends(help_text: str) -> set[str]:
    names = set()
    for line in help_text.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("available display"):
            continue
        name = re.split(r"[\s,(:]", line, maxsplit=1)[0]
        if re.fullmatch(r"[a-z][a-z0-9_-]*", name):
            names.add(name)
    return names


def select_graphics_mode(device_names: set[str], display_backends: set[str], *, enable_3d: bool = True) -> dict[str, str]:
    display = next((name for name in ("gtk", "sdl") if name in display_backends), None)
    if not display:
        raise RuntimeError("QEMU has no GTK/SDL display backend. Install qemu-system-gui and use an X11/Wayland desktop.")
    if enable_3d:
        device = next((name for name in ("virtio-vga-gl", "virtio-gpu-gl-pci") if name in device_names), None)
        if not device:
            raise RuntimeError("QEMU does not expose a 3D VirtIO GPU device (virtio-vga-gl / virtio-gpu-gl-pci). Install QEMU OpenGL/VirGL components or use --no-3d.")
        return {"device": device, "display": f"{display},gl=on", "mode": "virgl-3d"}
    device = next((name for name in ("virtio-vga", "virtio-gpu-pci") if name in device_names), None)
    if not device:
        raise RuntimeError("QEMU does not expose a supported 2D VirtIO GPU device.")
    return {"device": device, "display": display, "mode": "virtio-2d"}


def _run_capture(command: Sequence[str], timeout: int = 10) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, capture_output=True, text=True, check=False, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def qemu_runtime_inventory(qemu_binary: str | None = None) -> dict[str, Any]:
    binary = qemu_binary or shutil.which("qemu-system-x86_64")
    if not binary:
        return {"binary": None, "version": None, "devices": set(), "display_backends": set(), "error": "qemu-system-x86_64 not found"}
    version = _run_capture([binary, "--version"])
    devices = _run_capture([binary, "-device", "help"])
    displays = _run_capture([binary, "-display", "help"])
    device_text = (devices.stdout or "") + "\n" + (devices.stderr or "")
    display_text = (displays.stdout or "") + "\n" + (displays.stderr or "")
    version_text = version.stdout or version.stderr
    return {
        "binary": binary,
        "version": version_text.splitlines()[0] if version_text else None,
        "devices": parse_qemu_device_names(device_text),
        "display_backends": parse_display_backends(display_text),
        "error": None if devices.returncode == 0 else (devices.stderr or "QEMU device inventory failed").strip(),
    }


def host_gl_renderer() -> str | None:
    glxinfo = shutil.which("glxinfo")
    if not glxinfo:
        return None
    result = _run_capture([glxinfo, "-B"])
    if result.returncode != 0:
        return None
    match = re.search(r"OpenGL renderer string:\s*(.+)", result.stdout)
    return match.group(1).strip() if match else None


def build_status_report(*, host_gpus: list[dict[str, Any]], qemu_binary: str | None,
                        qemu_devices: set[str], display_backends: set[str],
                        kvm_available: bool, renderer: str | None,
                        qemu_version: str | None = None) -> dict[str, Any]:
    has_3d = bool({"virtio-vga-gl", "virtio-gpu-gl-pci"} & qemu_devices)
    has_2d = bool({"virtio-vga", "virtio-gpu-pci"} & qemu_devices)
    has_gui = bool({"gtk", "sdl"} & display_backends)
    if has_3d and has_gui:
        backend, available, mode = "virtio-gpu (VirGL 3D virtualization)", True, "virgl-3d"
    elif has_2d and has_gui:
        backend, available, mode = "virtio-gpu (2D virtualization)", True, "virtio-2d"
    else:
        backend, available, mode = "unavailable", False, None
    primary = next((gpu for gpu in host_gpus if gpu.get("boot_primary")), None)
    software_renderer = None if not renderer else bool(re.search(r"llvmpipe|softpipe|swrast|software raster", renderer, re.I))
    return {
        "platform": platform.platform(),
        "kernel_release": platform.uname().release,
        "host_gpus": host_gpus,
        "host_primary_gpu": primary,
        "host_gl_renderer": renderer,
        "host_gl_software_renderer": software_renderer,
        "qemu_binary": qemu_binary,
        "qemu_version": qemu_version,
        "kvm_available": bool(kvm_available),
        "virtual_gpu_available": available,
        "virtual_gpu_mode": mode,
        "gpu_backend": backend,
        "creates_nvidia_pci_device": False,
        "nvidia_prime_offload": False,
        "nvidia_pci_devices": [gpu for gpu in host_gpus if gpu.get("vendor") == "nvidia"],
        "warning": "VirtIO GPU is a virtual guest display/3D device rendered through the host graphics stack. It is not NVIDIA hardware and does not provide NVIDIA CUDA, NVENC, NVIDIA VRAM, or host NVIDIA PRIME. VirGL 3D performance depends on the host OpenGL driver.",
    }


def collect_status(pci_root: Path | str = Path("/sys/bus/pci/devices")) -> dict[str, Any]:
    qemu = qemu_runtime_inventory()
    return build_status_report(
        host_gpus=detect_pci_display_devices(pci_root),
        qemu_binary=qemu["binary"],
        qemu_devices=qemu["devices"],
        display_backends=qemu["display_backends"],
        kvm_available=Path("/dev/kvm").exists() and os.access("/dev/kvm", os.R_OK | os.W_OK),
        renderer=host_gl_renderer(),
        qemu_version=qemu["version"],
    )


def validate_vm_name(name: str) -> str:
    if not VM_NAME_RE.fullmatch(name) or name in {".", ".."}:
        raise ValueError("VM name must be 1-48 characters using letters, numbers, dot, underscore, or hyphen; it must begin with a letter or number.")
    return name


def ensure_vm_disk(disk_path: Path | str, disk_gb: int, *, qemu_img: str,
                   runner: Callable[..., Any] = subprocess.run) -> bool:
    """Create a QCOW2 disk only if absent. Existing disks are never overwritten."""
    disk = Path(disk_path)
    if disk.exists():
        return False
    if not 8 <= int(disk_gb) <= 4096:
        raise ValueError("Disk size must be between 8 and 4096 GiB.")
    disk.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    result = runner([qemu_img, "create", "-f", "qcow2", str(disk), f"{int(disk_gb)}G"],
                    capture_output=True, text=True, check=False, timeout=120)
    if result is not None and getattr(result, "returncode", 0) != 0:
        detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "qemu-img failed").strip()
        raise RuntimeError(f"Could not create virtual disk: {detail}")
    if not disk.exists() and runner is subprocess.run:
        raise RuntimeError("qemu-img returned success but the virtual disk was not created.")
    return True


def build_qemu_command(*, qemu_binary: str, vm_name: str, disk_path: Path | str,
                       iso_path: Path | str | None, memory_mib: int, cpus: int,
                       kvm_available: bool, graphics: dict[str, str]) -> list[str]:
    validate_vm_name(vm_name)
    if not 1024 <= int(memory_mib) <= 262144:
        raise ValueError("Memory must be between 1024 and 262144 MiB.")
    if not 1 <= int(cpus) <= 256:
        raise ValueError("CPU count must be between 1 and 256.")
    disk_text = str(Path(disk_path))
    iso_text = str(Path(iso_path)) if iso_path else None
    for value in (disk_text, iso_text):
        if value is not None and ("," in value or "\n" in value or "\r" in value):
            raise ValueError("VM disk/ISO paths cannot contain commas or line breaks because QEMU parses them as drive options.")
    command = [
        qemu_binary, "-name", f"flash-hybrid-gpu.{vm_name}", "-machine", "q35",
        "-accel", "kvm" if kvm_available else "tcg,thread=multi",
        "-cpu", "host" if kvm_available else "max",
        "-smp", str(int(cpus)), "-m", str(int(memory_mib)),
        "-device", graphics["device"], "-display", graphics["display"],
        "-drive", f"file={disk_text},if=virtio,format=qcow2",
        "-netdev", "user,id=flashnet0", "-device", "virtio-net-pci,netdev=flashnet0",
        "-rtc", "base=utc", "-boot", "order=d,menu=on" if iso_text else "order=c,menu=on",
    ]
    if iso_text:
        command.extend(["-drive", f"file={iso_text},media=cdrom,readonly=on"])
    return command


def _require_graphical_session() -> None:
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise RuntimeError("No graphical desktop session detected. Log into X11/Wayland before starting the QEMU window.")


def _total_memory_mib() -> int:
    try:
        return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024))
    except (OSError, ValueError, TypeError):
        try:
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // 1024
        except (OSError, ValueError, IndexError):
            pass
    return 0


def command_status(_: argparse.Namespace) -> int:
    print(json.dumps(collect_status(), indent=2, sort_keys=True))
    return 0


def command_create(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("[FLASH][ERROR] Create VM disks as your normal desktop user, not root.", file=sys.stderr)
        return 2
    try:
        name = validate_vm_name(args.name)
        qemu_img = shutil.which("qemu-img")
        if not qemu_img:
            raise RuntimeError("qemu-img not found. Run the FLASH hybrid GPU installer first.")
        disk = args.vm_root.expanduser().resolve() / name / "disk.qcow2"
        if ensure_vm_disk(disk, args.disk_gb, qemu_img=qemu_img):
            print(f"[FLASH][OK] Created QCOW2 virtual disk: {disk}")
        else:
            print(f"[FLASH][INFO] Existing virtual disk preserved: {disk}")
        print("[FLASH][INFO] This creates storage only; it does not create host PCI hardware or install NVIDIA drivers.")
        return 0
    except (RuntimeError, ValueError) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


def command_run(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("[FLASH][ERROR] Do not launch the desktop VM as root. Run flash-hybrid-gpu as your logged-in user.", file=sys.stderr)
        return 2
    try:
        _require_graphical_session()
        name = validate_vm_name(args.name)
        report = collect_status()
        qemu_binary = report["qemu_binary"]
        if not qemu_binary:
            raise RuntimeError("QEMU is missing. Run the FLASH hybrid GPU installer first.")
        qemu = qemu_runtime_inventory(qemu_binary)
        graphics = select_graphics_mode(set(qemu["devices"]), set(qemu["display_backends"]), enable_3d=not args.no_3d)
        iso = Path(args.iso).expanduser().resolve() if args.iso else None
        if iso is not None and not iso.is_file():
            raise RuntimeError(f"Installation ISO does not exist or is not a regular file: {iso}")
        host_memory = _total_memory_mib()
        if host_memory and args.memory_mib > host_memory * 0.75:
            raise ValueError(f"Requested guest memory ({args.memory_mib} MiB) exceeds 75% of host RAM ({host_memory} MiB).")
        disk = args.vm_root.expanduser().resolve() / name / "disk.qcow2"
        if not disk.exists() and iso is None:
            raise RuntimeError(f"No virtual disk exists for {name}. Supply --iso for the first boot or run create first.")
        qemu_img = shutil.which("qemu-img")
        if not qemu_img:
            raise RuntimeError("qemu-img not found. Run the FLASH hybrid GPU installer first.")
        if ensure_vm_disk(disk, args.disk_gb, qemu_img=qemu_img):
            print(f"[FLASH][INFO] Created new VM disk: {disk}")
        if iso:
            print(f"[FLASH][INFO] Booting installer ISO: {iso}")
        if graphics["mode"] == "virgl-3d":
            print("[FLASH][INFO] VirtIO-GPU 3D selected. QEMU will use the host OpenGL stack; this is not NVIDIA acceleration.")
            if report["host_gl_software_renderer"] is True:
                print("[FLASH][WARN] The detected host OpenGL renderer is software-based; VirGL may be CPU-rendered.")
            elif report["host_gl_renderer"] is None:
                print("[FLASH][WARN] Host OpenGL renderer could not be verified; check status before performance testing.")
        else:
            print("[FLASH][WARN] Starting a 2D VirtIO display. 3D acceleration is disabled.")
        if not report["kvm_available"]:
            print("[FLASH][WARN] /dev/kvm is unavailable to this user; QEMU will use slower software CPU emulation.")
        command = build_qemu_command(
            qemu_binary=qemu_binary, vm_name=name, disk_path=disk, iso_path=iso,
            memory_mib=args.memory_mib, cpus=args.cpus,
            kvm_available=report["kvm_available"], graphics=graphics,
        )
        print("[FLASH][INFO] Starting QEMU. Close the VM window to stop the guest.")
        return subprocess.run(command, check=False).returncode
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FLASH Intel-host / VirtIO-GPU hybrid virtualization manager")
    parser.add_argument("--vm-root", type=Path, default=DEFAULT_VM_ROOT, help="VM storage directory")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="Inspect real host GPUs, QEMU, VirGL, and KVM support").set_defaults(func=command_status)
    create = sub.add_parser("create", help="Create a non-overwriting QCOW2 guest disk")
    create.add_argument("--name", default="kali-guest")
    create.add_argument("--disk-gb", type=int, default=64)
    create.set_defaults(func=command_create)
    run = sub.add_parser("run", help="Run a QEMU guest with a VirtIO GPU")
    run.add_argument("--name", default="kali-guest")
    run.add_argument("--iso", help="Installer ISO for first boot (optional after OS installation)")
    run.add_argument("--disk-gb", type=int, default=64)
    run.add_argument("--memory-mib", type=int, default=4096)
    run.add_argument("--cpus", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    run.add_argument("--no-3d", action="store_true", help="Use basic 2D VirtIO display instead of VirGL 3D")
    run.set_defaults(func=command_run)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
