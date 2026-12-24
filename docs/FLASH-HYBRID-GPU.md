# FLASH Hybrid GPU Virtualization (Intel host + VirtIO guest GPU)

FLASH Hybrid GPU creates a QEMU/KVM virtual machine with a VirtIO GPU. On an Intel-only laptop, the Intel iGPU remains the host's real display adapter and Mesa/OpenGL renders the guest's VirGL 3D workload. The guest sees a **VirtIO** graphics adapter, not an NVIDIA PCI device.

This path is separate from `flash_nvdriver_manager.py` and the native NVIDIA PRIME installer. It does not create host PCI functions, write to `/sys`, load NVIDIA modules, install proprietary NVIDIA packages, alter initramfs/GRUB, or claim CUDA/NVENC/VRAM/host PRIME support.

## Install

```bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-hybrid-gpu.sh \
  | sudo bash
```

The installer installs the Debian/Kali QEMU x86 system emulator, QEMU utilities and GUI backends, 7-Zip, VirGL renderer library, Mesa DRI and Vulkan packages. It installs the manager as `/usr/local/bin/flash-hybrid-gpu`. Before each APT operation it waits for active APT/dpkg lock holders (default maximum 900 seconds, configurable with `FLASH_APT_LOCK_TIMEOUT`). A timeout reports the process IDs and exits without deleting lock files, killing package-manager processes, or changing dpkg state. It does not enable a system service or change the host kernel.

## Inspect host and virtual GPU support

```bash
flash-hybrid-gpu status
```

Status reports real PCI display-class devices from `/sys/bus/pci/devices`, their bound drivers and boot-primary flag, the host OpenGL renderer (when `glxinfo` can query it), QEMU's advertised device models and display backends, and whether `/dev/kvm` is accessible.

`virtual_gpu_mode` is `virgl-3d` only when QEMU exposes a 3D VirtIO device and a GTK/SDL display backend. If the build exposes only 2D VirtIO, status reports `virtio-2d`. NVIDIA fields remain false unless the separate native NVIDIA integration independently detects real hardware; this manager never synthesizes NVIDIA identities.

## Create and run a Kali guest without an installer ISO

The default first-run path downloads the official prebuilt Kali QEMU VM archive, validates the archive against the SHA-256 published by Kali, extracts the single QCOW2 disk, validates the disk metadata with `qemu-img`, and installs it without overwriting an existing guest disk. The pinned image is Kali 2026.3 amd64 QEMU; the archive is stored in `~/.local/share/flash-hybrid-gpu/.downloads/` and reused after checksum verification. The download is approximately 3.6 GiB; allow additional free space for the extracted virtual disk.

Prepare the guest without starting it:

```bash
flash-hybrid-gpu bootstrap --name kali-guest
```

Or bootstrap and start it in one command—no `.iso` path is needed:

```bash
flash-hybrid-gpu run \
  --name kali-guest \
  --memory-mib 4096 \
  --cpus 4
```

The official prebuilt Kali QEMU image's documented initial login is **username `kali`, password `kali`**. Change that password after the first login. The VM uses QEMU user-mode NAT networking by default; no inbound host port is opened by this configuration.

To create a blank disk for an installer you already have, use `create` and explicitly pass an ISO to `run`:

```bash
flash-hybrid-gpu create --name custom-guest --disk-gb 64
flash-hybrid-gpu run --name custom-guest --iso "$HOME/Downloads/your-installer.iso"
```

A missing ISO is no longer an error on the default first-run path: FLASH uses the verified prebuilt Kali QEMU image instead.

VM files are stored under `~/.local/share/flash-hybrid-gpu/<name>/`. The default network is QEMU user-mode NAT. QEMU runs as the logged-in desktop user, not root. Close the VM window to stop the guest.

By default, the manager selects `virtio-vga-gl` (VirGL 3D) and a GTK/SDL OpenGL display only when QEMU advertises those capabilities. Use `--no-3d` to select the advertised 2D VirtIO device if the host/GUI cannot initialize OpenGL:

```bash
flash-hybrid-gpu run --name kali-guest --no-3d
```

If `/dev/kvm` is available to the user, QEMU uses KVM acceleration. Otherwise it falls back to multi-threaded TCG CPU emulation, which is substantially slower. Guest memory is limited to 75% of detected host RAM to reduce the risk of exhausting the desktop session.

## Start the guest automatically at desktop login

First install an operating system into the guest disk and shut the guest down cleanly. Then, as your normal desktop user (not with `sudo`), enable graphical-session autostart:

```bash
flash-hybrid-gpu autostart install \
  --name kali-guest \
  --memory-mib 4096 \
  --cpus 4
```

FLASH writes a user-owned unit under `~/.config/systemd/user/`, enables it for `graphical-session.target`, imports the current display-session environment when available, and starts the guest immediately when run from an active graphical session. On subsequent desktop logins, systemd starts the guest after the graphical session is available. The service runs as your desktop user, not root, and stops with the graphical session. It deliberately does not enable boot-time display takeover before login and does not change the host's Intel display driver.

Check the autostart configuration:

```bash
flash-hybrid-gpu autostart status --name kali-guest
systemctl --user status flash-hybrid-gpu-kali-guest.service
```

Disable and remove the FLASH-owned unit:

```bash
flash-hybrid-gpu autostart remove --name kali-guest
```

Autostart requires an existing guest disk. FLASH refuses to overwrite an unrelated systemd unit. Closing the VM window stops the guest; the unit does not automatically relaunch a manually closed guest during the same login session.

## Guest driver requirements and limitations

A Linux guest needs `CONFIG_DRM_VIRTIO_GPU` in its kernel for the VirtIO GPU. VirGL 3D requires compatible QEMU GUI/OpenGL support and host OpenGL drivers. The OpenGL path is host rendering; it is not PCI passthrough. Host GPU/driver performance determines the result. QEMU's current documentation lists separate host and guest kernel/Mesa requirements for advanced Vulkan/blob and DRM-native-context features; FLASH does not enable those advanced modes by default.

3D acceleration gives the guest substantial access to the host GPU execution path. Use trusted guest images only. For native full-performance access to a physical secondary GPU, use PCI passthrough; for NVIDIA-specific CUDA/NVENC or vGPU features, supported NVIDIA hardware and NVIDIA's supported virtualization stack are required.

## Uninstall

```bash
sudo rm -f /usr/local/bin/flash-hybrid-gpu
sudo rm -rf /usr/local/lib/flash-hybrid-gpu
```

This removes only the FLASH manager. It deliberately leaves QEMU/Mesa packages and VM disks untouched. Remove those separately only if they are no longer needed.
