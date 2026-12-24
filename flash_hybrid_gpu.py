#!/usr/bin/env python3
"""FLASH Intel-host / VirtIO-GPU hybrid virtualization manager.

This manages a QEMU guest with a VirtIO GPU. It does not emulate NVIDIA PCI
hardware, load NVIDIA drivers on the host, or enable host NVIDIA PRIME offload.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Sequence

PCI_BDF_RE = re.compile(r"^[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
VM_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,47}$")
VENDOR_NAMES = {"0x8086": "intel", "0x10de": "nvidia", "0x1002": "amd", "0x1af4": "virtio"}
DEFAULT_VM_ROOT = Path.home() / ".local" / "share" / "flash-hybrid-gpu"
KALI_QEMU_VERSION = "2026.3"
KALI_QEMU_ARCHIVE_NAME = f"kali-linux-{KALI_QEMU_VERSION}-qemu-amd64.7z"
KALI_QEMU_ARCHIVE_URL = (
    f"https://archive.kali.org/kali-images/kali-{KALI_QEMU_VERSION}/{KALI_QEMU_ARCHIVE_NAME}"
)
# Published by the official Kali 2026.3 SHA256SUMS file.
KALI_QEMU_ARCHIVE_SHA256 = "6a73c8496064cc5e6b26a82084b7a7e6d0aea92047e555af34a9208fd430bae8"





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


def sha256_file(path: Path | str, *, chunk_size: int = 1024 * 1024) -> str:
    """Hash a local download incrementally without loading it into memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def download_kali_qemu_image(
    disk_path: Path | str,
    *,
    cache_dir: Path | str,
    qemu_img: str,
    curl_binary: str | None = None,
    extractor_binary: str | None = None,
    url: str = KALI_QEMU_ARCHIVE_URL,
    expected_sha256: str = KALI_QEMU_ARCHIVE_SHA256,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    """Download, verify, extract and install the official prebuilt Kali QEMU disk.

    The archive checksum is pinned to Kali's published SHA256SUMS. Existing VM
    disks are never overwritten. The archive is kept in a cache for future use.
    """
    disk = Path(disk_path).expanduser().resolve()
    if disk.exists() or disk.is_symlink():
        return {
            "path": str(disk),
            "already_present": True,
            "downloaded_archive": False,
            "verified_checksum": False,
        }
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("Expected archive SHA-256 must be 64 lowercase hexadecimal characters.")
    if not qemu_img:
        raise RuntimeError("qemu-img is required to validate the downloaded guest disk.")
    curl = curl_binary or shutil.which("curl")
    if not curl:
        raise RuntimeError("curl is required to download the official Kali QEMU image.")
    extractor = extractor_binary or shutil.which("7zz") or shutil.which("7z")
    if not extractor:
        raise RuntimeError("7-Zip is required to extract the official Kali QEMU image. Install the '7zip' package.")
    disk.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    cache = Path(cache_dir).expanduser().resolve()
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    archive = cache / KALI_QEMU_ARCHIVE_NAME
    partial = cache / f"{KALI_QEMU_ARCHIVE_NAME}.part"
    if archive.is_symlink() or partial.is_symlink():
        raise RuntimeError("Refusing to use a symlink for the FLASH Kali image cache.")
    downloaded = False
    if archive.is_file():
        if sha256_file(archive) != expected_sha256:
            archive.unlink()
    if not archive.is_file():
        command = [
            curl, "--fail", "--location", "--retry", "5", "--retry-delay", "3",
            "--connect-timeout", "30", "--continue-at", "-", "--output", str(partial), url,
        ]
        result = runner(command, capture_output=True, text=True, check=False, timeout=60 * 60)
        if getattr(result, "returncode", 0) != 0:
            detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "curl failed").strip()
            raise RuntimeError(f"Could not download the official Kali QEMU archive: {detail}")
        if not partial.is_file():
            raise RuntimeError("curl reported success but the Kali QEMU archive was not written.")
        actual_sha256 = sha256_file(partial)
        if actual_sha256 != expected_sha256:
            partial.unlink(missing_ok=True)
            raise RuntimeError(
                "Official Kali QEMU archive SHA-256 verification failed. "
                f"Expected {expected_sha256}; received {actual_sha256}. The archive was discarded."
            )
        os.replace(partial, archive)
        downloaded = True

    if sha256_file(archive) != expected_sha256:
        archive.unlink(missing_ok=True)
        raise RuntimeError("Cached Kali QEMU archive failed SHA-256 verification and was discarded.")

    with tempfile.TemporaryDirectory(prefix=f".{disk.stem}.kali-extract-", dir=disk.parent) as temp_name:
        extraction = Path(temp_name)
        command = [extractor, "x", "-y", f"-o{extraction}", str(archive)]
        result = runner(command, capture_output=True, text=True, check=False, timeout=60 * 60)
        if getattr(result, "returncode", 0) != 0:
            detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "7-Zip extraction failed").strip()
            raise RuntimeError(f"Could not extract official Kali QEMU image: {detail}")
        candidates = sorted(
            path for path in extraction.rglob("*")
            if path.is_file() and not path.is_symlink() and path.suffix.lower() == ".qcow2"
        )
        if len(candidates) != 1:
            raise RuntimeError(
                f"Expected exactly one QCOW2 disk in the official Kali QEMU archive; found {len(candidates)}."
            )
        source = candidates[0]
        try:
            source.resolve().relative_to(extraction.resolve())
        except ValueError as exc:
            raise RuntimeError("Extracted QCOW2 escaped the temporary extraction directory.") from exc

        result = runner(
            [qemu_img, "info", "--output=json", str(source)],
            capture_output=True, text=True, check=False, timeout=60,
        )
        if getattr(result, "returncode", 0) != 0:
            detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "qemu-img info failed").strip()
            raise RuntimeError(f"Could not validate extracted Kali QCOW2 image: {detail}")
        try:
            metadata = json.loads(getattr(result, "stdout", "") or "{}")
        except json.JSONDecodeError as exc:
            raise RuntimeError("qemu-img returned invalid JSON while validating the Kali disk.") from exc
        virtual_size = metadata.get("virtual-size")
        if metadata.get("format") != "qcow2" or not isinstance(virtual_size, int) or virtual_size <= 0:
            raise RuntimeError("Extracted Kali disk is not a valid QCOW2 image with a positive virtual size.")
        if metadata.get("backing-filename"):
            raise RuntimeError("Refusing a Kali QCOW2 image with an external backing-file dependency.")

        try:
            # Hard-linking within the VM directory makes publication atomic and
            # fails rather than replacing a disk created concurrently by the user.
            os.link(source, disk)
        except FileExistsError:
            return {
                "path": str(disk),
                "already_present": True,
                "downloaded_archive": downloaded,
                "verified_checksum": True,
            }
        source.unlink()

    return {
        "path": str(disk),
        "already_present": False,
        "downloaded_archive": downloaded,
        "verified_checksum": True,
        "sha256": expected_sha256,
        "source_url": url,
        "virtual_size": virtual_size,
        "default_username": "kali",
        "default_password": "kali",
    }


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



def command_bootstrap(args: argparse.Namespace) -> int:
    if os.geteuid() == 0:
        print("[FLASH][ERROR] Download guest images as your normal desktop user, not root.", file=sys.stderr)
        return 2
    try:
        name = validate_vm_name(args.name)
        qemu_img = shutil.which("qemu-img")
        if not qemu_img:
            raise RuntimeError("qemu-img not found. Run the FLASH hybrid GPU installer first.")
        root = args.vm_root.expanduser().resolve()
        disk = root / name / "disk.qcow2"
        result = download_kali_qemu_image(
            disk, cache_dir=root / ".downloads", qemu_img=qemu_img,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        print("[FLASH][OK] Prebuilt Kali guest is ready; no installer ISO was needed.")
        print("[FLASH][INFO] Default guest login is kali / kali. Change the password after first login.")
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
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
        qemu_img = shutil.which("qemu-img")
        if not qemu_img:
            raise RuntimeError("qemu-img not found. Run the FLASH hybrid GPU installer first.")
        if not disk.exists() and iso is None:
            print("[FLASH][INFO] No guest disk found and no ISO was supplied; bootstrapping the official prebuilt Kali QEMU image.")
            bootstrap = download_kali_qemu_image(
                disk,
                cache_dir=args.vm_root.expanduser().resolve() / ".downloads",
                qemu_img=qemu_img,
            )
            if bootstrap.get("verified_checksum"):
                print("[FLASH][OK] Official Kali QEMU image SHA-256 verified and QCOW2 disk installed.")
            if bootstrap.get("default_username"):
                print("[FLASH][INFO] Default guest login is kali / kali. Change the password after first login.")
        if ensure_vm_disk(disk, args.disk_gb, qemu_img=qemu_img):
            print(f"[FLASH][INFO] Created new blank QCOW2 disk: {disk}")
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



AUTOSTART_MARKER = "# Managed by FLASH Hybrid GPU; edits will be replaced by the FLASH CLI."


def systemd_quote_argument(value: str) -> str:
    """Quote one systemd ExecStart argument (no shell is involved)."""
    if "\x00" in value or "\n" in value or "\r" in value:
        raise ValueError("systemd service arguments cannot contain NUL or line breaks.")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return '"' + escaped + '"'


def autostart_unit_name(vm_name: str) -> str:
    return f"flash-hybrid-gpu-{validate_vm_name(vm_name)}.service"


def render_user_autostart_unit(
    *,
    vm_name: str,
    vm_root: Path | str,
    manager_binary: str,
    memory_mib: int = 4096,
    cpus: int = 4,
    no_3d: bool = False,
) -> str:
    """Render a per-user service that starts the VM after the graphical session."""
    name = validate_vm_name(vm_name)
    if not 1024 <= int(memory_mib) <= 262144:
        raise ValueError("Memory must be between 1024 and 262144 MiB.")
    if not 1 <= int(cpus) <= 256:
        raise ValueError("CPU count must be between 1 and 256.")
    root = Path(vm_root).expanduser().resolve()
    command = [
        str(Path(manager_binary).expanduser().resolve()),
        "--vm-root", str(root),
        "run", "--name", name,
        "--memory-mib", str(int(memory_mib)),
        "--cpus", str(int(cpus)),
    ]
    if no_3d:
        command.append("--no-3d")
    exec_start = " ".join(systemd_quote_argument(item) for item in command)
    return "\n".join((
        AUTOSTART_MARKER,
        "[Unit]",
        f"Description=FLASH VirtIO hybrid GPU guest ({name})",
        "Documentation=https://github.com/flashhez777/linux-tools/blob/main/docs/FLASH-HYBRID-GPU.md",
        "After=graphical-session.target",
        "PartOf=graphical-session.target",
        "",
        "[Service]",
        "Type=simple",
        f"ExecStart={exec_start}",
        "Restart=no",
        "KillMode=control-group",
        "TimeoutStopSec=30",
        "Nice=5",
        "Environment=PYTHONUNBUFFERED=1",
        "",
        "[Install]",
        "WantedBy=graphical-session.target",
        "",
    ))


def _atomic_write_text(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def _systemctl_call(
    systemctl_binary: str,
    arguments: Sequence[str],
    *,
    runner: Callable[..., Any] = subprocess.run,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    command = [systemctl_binary, "--user", *arguments]
    result = runner(command, capture_output=True, text=True, check=False, timeout=45)
    if check and getattr(result, "returncode", 0) != 0:
        detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "systemctl failed").strip()
        raise RuntimeError(f"{' '.join(arguments)} failed: {detail}")
    return result


def install_user_autostart(
    *,
    vm_name: str,
    vm_root: Path | str = DEFAULT_VM_ROOT,
    memory_mib: int = 4096,
    cpus: int = 4,
    no_3d: bool = False,
    config_home: Path | str | None = None,
    manager_binary: str = "/usr/local/bin/flash-hybrid-gpu",
    systemctl_binary: str | None = None,
    environment: dict[str, str] | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    """Install/enable a user service; start immediately only inside a GUI session."""
    if os.geteuid() == 0:
        raise RuntimeError("Install graphical autostart as the normal desktop user, not root.")
    name = validate_vm_name(vm_name)
    root = Path(vm_root).expanduser().resolve()
    disk = root / name / "disk.qcow2"
    if not disk.is_file():
        raise RuntimeError(
            f"Guest disk is missing: {disk}. Create/install the guest before enabling autostart."
        )
    systemctl = systemctl_binary or shutil.which("systemctl")
    if not systemctl:
        raise RuntimeError("systemctl is required for graphical-session autostart.")
    config = Path(config_home).expanduser() if config_home is not None else (
        Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    )
    unit_path = config / "systemd" / "user" / autostart_unit_name(name)
    unit_content = render_user_autostart_unit(
        vm_name=name, vm_root=root, manager_binary=manager_binary,
        memory_mib=memory_mib, cpus=cpus, no_3d=no_3d,
    )
    previous_content: str | None = None
    if unit_path.exists():
        previous_content = unit_path.read_text(encoding="utf-8")
        if AUTOSTART_MARKER not in previous_content:
            raise RuntimeError(f"Refusing to overwrite an unowned systemd unit: {unit_path}")
    _atomic_write_text(unit_path, unit_content)
    try:
        _systemctl_call(systemctl, ["daemon-reload"], runner=runner)
        env = dict(os.environ if environment is None else environment)
        graphical = bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
        imported = [
            key for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR")
            if env.get(key)
        ]
        if graphical and imported:
            _systemctl_call(systemctl, ["import-environment", *imported], runner=runner)
        _systemctl_call(systemctl, ["enable", autostart_unit_name(name)], runner=runner)
        started = False
        start_warning = None
        if graphical:
            start_result = _systemctl_call(
                systemctl, ["start", autostart_unit_name(name)], runner=runner, check=False
            )
            started = getattr(start_result, "returncode", 0) == 0
            if not started:
                start_warning = (
                    getattr(start_result, "stderr", "") or getattr(start_result, "stdout", "")
                    or "The service is enabled for the next graphical login but did not start in this session."
                ).strip()
        return {
            "unit": autostart_unit_name(name),
            "unit_path": str(unit_path),
            "enabled": True,
            "started_now": started,
            "starts_on": "graphical-session.target",
            "warning": start_warning,
        }
    except Exception:
        if previous_content is None:
            try:
                unit_path.unlink()
            except OSError:
                pass
        else:
            _atomic_write_text(unit_path, previous_content)
        try:
            _systemctl_call(systemctl, ["daemon-reload"], runner=runner, check=False)
        except Exception:
            pass
        raise


def remove_user_autostart(
    *,
    vm_name: str,
    config_home: Path | str | None = None,
    systemctl_binary: str | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    """Disable and remove only the FLASH-owned unit for the selected guest."""
    if os.geteuid() == 0:
        raise RuntimeError("Remove graphical autostart as the normal desktop user, not root.")
    name = validate_vm_name(vm_name)
    config = Path(config_home).expanduser() if config_home is not None else (
        Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    )
    unit_name = autostart_unit_name(name)
    unit_path = config / "systemd" / "user" / unit_name
    if not unit_path.is_file():
        return {"unit": unit_name, "removed": False, "reason": "unit-not-found"}
    existing = unit_path.read_text(encoding="utf-8")
    if AUTOSTART_MARKER not in existing:
        raise RuntimeError(f"Refusing to remove an unowned systemd unit: {unit_path}")
    systemctl = systemctl_binary or shutil.which("systemctl")
    if not systemctl:
        raise RuntimeError("systemctl is required to safely disable graphical-session autostart.")
    _systemctl_call(systemctl, ["disable", "--now", unit_name], runner=runner)
    unit_path.unlink()
    _systemctl_call(systemctl, ["daemon-reload"], runner=runner)
    return {"unit": unit_name, "removed": True}


def user_autostart_status(
    *,
    vm_name: str,
    config_home: Path | str | None = None,
    systemctl_binary: str | None = None,
    runner: Callable[..., Any] = subprocess.run,
) -> dict[str, Any]:
    name = validate_vm_name(vm_name)
    config = Path(config_home).expanduser() if config_home is not None else (
        Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    )
    unit_name = autostart_unit_name(name)
    unit_path = config / "systemd" / "user" / unit_name
    systemctl = systemctl_binary or shutil.which("systemctl")
    if not systemctl:
        return {"unit": unit_name, "unit_file_present": unit_path.is_file(), "enabled": False, "active": False,
                "error": "systemctl not found"}
    enabled = _systemctl_call(systemctl, ["is-enabled", unit_name], runner=runner, check=False)
    active = _systemctl_call(systemctl, ["is-active", unit_name], runner=runner, check=False)
    return {
        "unit": unit_name,
        "unit_file_present": unit_path.is_file(),
        "enabled": getattr(enabled, "returncode", 1) == 0,
        "enable_state": (getattr(enabled, "stdout", "") or "").strip() or "disabled",
        "active": getattr(active, "returncode", 1) == 0,
        "active_state": (getattr(active, "stdout", "") or "").strip() or "inactive",
        "starts_on": "graphical-session.target",
    }


def command_autostart_install(args: argparse.Namespace) -> int:
    try:
        manager_binary = shutil.which("flash-hybrid-gpu") or "/usr/local/bin/flash-hybrid-gpu"
        result = install_user_autostart(
            vm_name=args.name, vm_root=args.vm_root,
            memory_mib=args.memory_mib, cpus=args.cpus, no_3d=args.no_3d,
            manager_binary=manager_binary,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        print("[FLASH][OK] Guest autostart is enabled for the next graphical login.")
        if result["started_now"]:
            print("[FLASH][INFO] Guest start was requested in the current graphical session.")
        if result["warning"]:
            print(f"[FLASH][WARN] {result['warning']}", file=sys.stderr)
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


def command_autostart_remove(args: argparse.Namespace) -> int:
    try:
        result = remove_user_autostart(vm_name=args.name)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"[FLASH][ERROR] {exc}", file=sys.stderr)
        return 2


def command_autostart_status(args: argparse.Namespace) -> int:
    try:
        print(json.dumps(user_autostart_status(vm_name=args.name), indent=2, sort_keys=True))
        return 0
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
    bootstrap = sub.add_parser("bootstrap", help="Download and verify the official prebuilt Kali QEMU guest without an ISO")
    bootstrap.add_argument("--name", default="kali-guest")
    bootstrap.set_defaults(func=command_bootstrap)
    run = sub.add_parser("run", help="Run a QEMU guest with a VirtIO GPU; downloads prebuilt Kali when no disk/ISO exists")
    run.add_argument("--name", default="kali-guest")
    run.add_argument("--iso", help="Optional installer ISO; without it FLASH downloads a verified prebuilt Kali QEMU VM on first run.")
    run.add_argument("--disk-gb", type=int, default=64)
    run.add_argument("--memory-mib", type=int, default=4096)
    run.add_argument("--cpus", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    run.add_argument("--no-3d", action="store_true", help="Use basic 2D VirtIO display instead of VirGL 3D")
    run.set_defaults(func=command_run)
    autostart = sub.add_parser("autostart", help="Manage graphical-session guest autostart")
    autostart_sub = autostart.add_subparsers(dest="autostart_action", required=True)
    auto_install = autostart_sub.add_parser("install", help="Enable guest startup after desktop login")
    auto_install.add_argument("--name", default="kali-guest")
    auto_install.add_argument("--memory-mib", type=int, default=4096)
    auto_install.add_argument("--cpus", type=int, default=4)
    auto_install.add_argument("--no-3d", action="store_true")
    auto_install.set_defaults(func=command_autostart_install)
    auto_remove = autostart_sub.add_parser("remove", help="Disable and remove FLASH guest autostart")
    auto_remove.add_argument("--name", default="kali-guest")
    auto_remove.set_defaults(func=command_autostart_remove)
    auto_status = autostart_sub.add_parser("status", help="Inspect guest autostart state")
    auto_status.add_argument("--name", default="kali-guest")
    auto_status.set_defaults(func=command_autostart_status)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
