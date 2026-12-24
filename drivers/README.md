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

Run these as a normal user from the repository:

```bash
# Read-only PCI/module/source report; does not execute nvidia-smi.
./flash-nvidia-driver.sh status

# Fetch the pinned upstream submodule if it is not initialized.
./flash-nvidia-driver.sh init

# Upstream offline source, Rust, codegen and test checks; no module loading.
./flash-nvidia-driver.sh check

# Build kernel modules for the selected kernel headers; does not install or load them.
./flash-nvidia-driver.sh build

# Stage built modules in a separate directory; this does not touch /lib/modules.
./flash-nvidia-driver.sh stage --stage-dir "$HOME/nvdriver-stage"
```

Builds require a Rust toolchain from the pinned upstream `rust-toolchain.toml`, Python 3, Make, a C toolchain, and matching kernel headers for the target kernel. The upstream project documents distribution-specific prerequisites and GPU-generation support in its own README and `docs/INSTALL.md`.

## Driver safety boundary

The FLASH manager deliberately exposes only `status`, `init`, `check`, `build`, and `stage`. It does **not** call upstream `install.sh`, `uninstall.sh`, `modprobe`, `insmod`, `rmmod`, `depmod`, `mokutil`, or any tuning utility.

This restriction is intentional. The upstream install script can unload the stock NVIDIA driver, alter modprobe/udev and boot policy, install firmware, sign/load modules, and manage an optional tuning service. Those operations are not safe to automate on an unspecified laptop. Live installation and physical GPU testing require a separate, device-specific review and a recovery plan. Do not treat an offline build or QEMU check as proof of hardware support.

The upstream support matrix distinguishes live physical-silicon testing from offline/emulated support. Check that matrix for the exact PCI device and each requested feature before considering a live driver replacement. Keep stock NVIDIA userspace libraries and firmware in their supported release combinations; do not copy proprietary NVIDIA code or firmware into FLASH.

## Attribution and source ownership

The upstream project is MIT-licensed. The pinned source remains in its own submodule with its copyright, MIT permission notice, `NOTICE.txt`, and additional licence files intact. FLASH's `flash_nvdriver_manager.py` and `flash-nvidia-driver.sh` are original integration tooling; they do not claim authorship of the upstream NVIDIA GPU driver implementation.

This submodule is a pinned upstream dependency, not an independently maintained fork. FLASH-specific driver changes should be developed in separate, clearly attributable patches and tested against the upstream validation requirements before claiming support.
