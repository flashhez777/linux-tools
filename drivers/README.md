# FLASH NVIDIA Driver Integration

FLASH pins the upstream **[nvdriver/nvdriver](https://github.com/nvdriver/nvdriver)** project as a Git submodule at:

- Upstream: `https://github.com/nvdriver/nvdriver.git`
- Pinned commit: `8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0`
- Upstream licence: MIT; preserve the upstream `LICENSE`, `NOTICE.txt`, and every file-specific licence/notice.

The upstream project is a clean-room `#![no_std]` Rust Linux kernel driver for **real NVIDIA GPUs**. It is not a way to make an NVIDIA device appear on an Intel/AMD-only laptop. The FLASH iGPU control panel continues to use the kernel's Intel `i915`/`xe` or AMD `amdgpu` driver plus Mesa.

## Get the complete upstream source

Clone FLASH with the submodule:

```bash
git clone --recurse-submodules https://github.com/flashhez777/linux-tools.git
cd linux-tools
```

For an existing checkout:

```bash
git submodule update --init --recursive drivers/nvdriver
```

The submodule pins a specific upstream commit. It keeps all upstream source, documentation, build files and licence notices available without copying the upstream repository's large analysis/capture/report artifacts into the main FLASH Git history.

## FLASH commands

Read-only and build commands run as a normal user from the repository:

```bash
# PCI/module/source report; does not execute nvidia-smi.
./flash-nvidia-driver.sh status

# Fetch the pinned upstream submodule if it is not initialized.
./flash-nvidia-driver.sh init

# Upstream offline source, Rust, codegen and test checks.
./flash-nvidia-driver.sh check

# Build kernel modules without installing or loading them.
./flash-nvidia-driver.sh build

# Stage modules outside system directories.
./flash-nvidia-driver.sh stage --stage-dir "$HOME/nvdriver-stage"
```

### One-command Kali secondary-dGPU installation

For a laptop with an Intel/AMD iGPU driving the display and a real, secondary NVIDIA PCI device, run:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash
```

The installer downloads FLASH and the pinned upstream submodule, installs Kali/Debian build prerequisites, installs the Rust 1.100.0 toolchain required by the pinned source, builds the module, and invokes the upstream installer with a secondary-GPU policy. To run the hardware checks without building or changing driver policy:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash -s -- --dry-run
```

The manager installs the module under `/lib/modules/$(uname -r)/updates/nvdriver`, runs `depmod`, updates the current initramfs, configures module and udev policy, enables `nvidia_rs` at boot, and verifies that the NVIDIA PCI function is bound to the module.

**Secondary mode is compute-only.** It sets `LOAD_DESKTOP_KMS=0`, does not load `nvidia_rs_drm` or `nvidia_rs_modeset`, and leaves the Intel/AMD display driver in charge of the desktop. It is not a promise of full PRIME graphics offload or NVIDIA display-output support.

The installer fails closed unless it can confirm all of the following: a visible NVIDIA PCI GPU; an Intel/AMD `boot_vga=1` primary adapter; NVIDIA is not marked `boot_vga=1` (some 3D-class devices do not expose `boot_vga`); no connected display output owned by NVIDIA; no VFIO binding; matching running-kernel headers; and a successful Secure Boot state check. It builds first and checks the resulting module's PCI aliases before installing. It will not convert an Intel-only laptop into an NVIDIA system.

Builds require Python 3, Make, a C toolchain, the pinned Rust toolchain, and headers matching the running kernel. If Secure Boot is enabled, an enrolled MOK key pair is required; the script does not silently disable Secure Boot or attempt an interactive key enrollment.

## Driver support and recovery

The upstream project is an active-development kernel driver. A PCI alias only confirms that the module advertises a device ID; it does not prove that the exact GPU has passed physical bring-up or that every feature works. Read the upstream [GPU support matrix](https://github.com/nvdriver/nvdriver/blob/8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0/docs/GPU_SUPPORT_MATRIX.md) before relying on it. Some GPU families are offline-only or partially validated, and upstream warns that failed hardware bring-up can hang a host. A secondary Intel/AMD display path reduces display-takeover risk but does not eliminate kernel-level risk.

The installer preserves NVIDIA userspace libraries and firmware already supplied by the distribution; it does not bundle proprietary NVIDIA RM code, CUDA libraries, or firmware, and it does not install/replace the proprietary userspace stack. CUDA/NVML applications still require a compatible NVIDIA userspace package version supported by upstream. Never mix firmware or userspace versions arbitrarily.

The persistent profile globally blacklists the stock `nouveau` and `nvidia*` kernel modules and autoloads `nvidia_rs` at boot. This affects all NVIDIA PCI devices on the host; it is not a per-device blacklist and is not a side-by-side setup with the proprietary kernel module. It does not configure NVIDIA display KMS. Do not run this on a machine where NVIDIA is the only display adapter or owns an active display output.

To remove the integration and restore the stock module policy, use the pinned submodule's upstream uninstaller, then rebuild initramfs:

```bash
cd /opt/flash/linux-tools-nvdriver/drivers/nvdriver
sudo bash uninstall.sh
sudo update-initramfs -u -k "$(uname -r)"
```

If the repository was cloned somewhere else, use that checkout path. The upstream uninstaller removes the nvdriver module files and managed configuration; firmware files copied from an existing NVIDIA package are intentionally preserved.

## Attribution and source ownership

The upstream project is MIT-licensed. The pinned source remains in its own submodule with its copyright, MIT permission notice, `NOTICE.txt`, and additional licence files intact. FLASH's `flash_nvdriver_manager.py` and `flash-nvidia-driver.sh` are original integration tooling; they do not claim authorship of the upstream NVIDIA GPU driver implementation.

This submodule is a pinned upstream dependency, not an independently maintained fork. FLASH-specific driver changes should be developed in separate, clearly attributable patches and tested against the upstream validation requirements before claiming support.
