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

### Synthetic PCI detection test (simulation only)

To exercise FLASH's secondary-GPU topology checks on a machine that has no NVIDIA card:

```bash
./flash-nvidia-driver.sh simulate
./flash-nvidia-driver.sh simulate --device-id 0x2684 --class-id 0x030200
```

The simulator creates a temporary fixture containing an Intel boot-VGA adapter and a synthetic NVIDIA PCI function, runs the topology checks against that fixture, prints an explicitly marked report, and deletes the fixture when it exits. It does **not** create or spoof a PCI device in the running kernel, write to `/sys`, load a driver, install packages, change boot policy, or enable GPU runtime testing. Its output always sets `installation_allowed=false` and `runtime_testable=false`. The real installer continues to inspect the host's actual `/sys/bus/pci/devices` and refuses to proceed without a physical NVIDIA PCI function. A simulator result is not evidence that an NVIDIA GPU exists.

### Kernel-backed virtual display test (VKMS)

When no NVIDIA device is present, FLASH can start Linux's existing **VKMS** kernel driver for a real kernel-managed virtual DRM/KMS device:

```bash
# Inspect whether the current kernel exposes VKMS
./flash-nvidia-driver.sh virtual-kms status

# Load the in-kernel VKMS module (root required)
sudo ./flash-nvidia-driver.sh virtual-kms start

# Enumerate VKMS connectors using libdrm's read-only modetest utility
./flash-nvidia-driver.sh virtual-kms test

# Stop VKMS only after FLASH verifies its DRM nodes are not open
sudo ./flash-nvidia-driver.sh virtual-kms stop
```

VKMS appears as a DRM card under `/sys/class/drm` and is a software-only display/KMS implementation. It can exercise the kernel DRM/KMS interface and virtual connector discovery, but it is **not a PCI GPU** and does not provide NVIDIA CUDA, NVENC, VRAM, hardware 3D execution, the `nvidia_rs` driver, or NVIDIA PRIME render offload. It does not create entries under `/sys/bus/pci/devices`, install packages, change initramfs, or create persistent boot policy.

The loader reads `CONFIG_DRM_VKMS` from the exact running kernel's `/boot/config-$(uname -r)`, matching headers, or `/proc/config.gz`. It supports both `CONFIG_DRM_VKMS=y` (built into the kernel; no `modinfo` lookup or `modprobe` is needed when its DRM card is already registered) and `CONFIG_DRM_VKMS=m` (loadable module). For the module case it calls `modprobe vkms` directly; it does not incorrectly require `modinfo` to find a built-in driver. If the matching module file exists but the dependency index is stale, it runs `depmod -a` for the running kernel and retries once. If the option is `n`, or is `m` but the matching `vkms.ko` is absent, it reports the specific kernel/configuration or module-package problem. Installing kernel headers alone cannot enable a disabled option or supply a missing module binary. The stop action refuses to unload a built-in driver and checks that each loadable VKMS DRM node is unused before removing it.

For a paravirtualized 3D device inside a virtual machine, QEMU's `virtio-gpu` is a separate option; it exposes a VirtIO GPU, not an NVIDIA PCI device. See the [Linux VKMS documentation](https://docs.kernel.org/gpu/vkms.html) and [QEMU VirtIO GPU documentation](https://www.qemu.org/docs/master/system/devices/virtio/virtio-gpu.html).

### One-command Kali secondary-dGPU installation

The default profile is **PRIME + native NVIDIA DRM/KMS**, with Intel/AMD kept as the primary display adapter:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash
```

The installer fetches FLASH and the pinned upstream submodule, installs build prerequisites, sets up the pinned Rust 1.100.0 toolchain, builds the core and standalone DRM/KMS modules, installs them under `/lib/modules/$(uname -r)/updates/nvdriver`, updates initramfs, and checks PCI binding and boot policy.

To keep the NVIDIA card compute-only, use the explicit fallback:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash -s -- --display-mode compute
```

Preflight only (no module build, driver load, boot-policy write, or initramfs change):

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash -s -- --dry-run
```

#### What PRIME mode configures

- Builds and installs `nvidia_rs.ko`, `nvidia_rs_modeset.ko`, and `nvidia_rs_drm.ko` from the pinned upstream source.
- Loads the native modeset module and the standalone DRM module with `modeset=1`.
- Registers all three modules for boot and writes the matching modprobe/udev rules.
- Leaves the Intel/AMD iGPU as the boot/primary display adapter.
- Installs `flash-nvidia-offload` for per-application GLX, Vulkan, and EGL render-offload requests.
- Installs `flash-nvidia-display` to inspect NVIDIA DRM connectors and, on Xorg only, attach a detected NVIDIA output-sink provider to the `modesetting` output-source provider.

Launch individual applications on the NVIDIA dGPU:

```bash
flash-nvidia-offload glxinfo -B
flash-nvidia-offload vulkaninfo --summary
flash-nvidia-offload steam
```

Inspect DRM connectors and Xorg providers:

```bash
flash-nvidia-display status
flash-nvidia-display enable
```

The `enable` action is Xorg-only. It requires exactly one NVIDIA provider advertising RandR `Sink Output` and one `modesetting` provider advertising `Source Output`; otherwise it stops without changing Xorg state. It then uses `xrandr --setprovideroutputsource` and `xrandr --auto`. On Wayland, the utility reports the NVIDIA connectors and leaves output arrangement to the compositor and desktop display settings. PRIME render offload and external-output attachment are different paths: a working offload launcher does not prove that a particular laptop's HDMI/DP port is physically routed to the NVIDIA GPU.

#### Strict compatibility checks

The pinned upstream **native standalone DRM/KMS Stage 2 modules are 580.x-only**. PRIME installation therefore stops before replacing the current driver unless all of the following are true:

- A real NVIDIA PCI device is secondary to a detected Intel/AMD `boot_vga=1` primary adapter.
- NVIDIA is not marked as the boot display adapter; an active NVIDIA-connected output is allowed in PRIME mode.
- The running kernel has `CONFIG_DRM` and `CONFIG_DRM_KMS_HELPER` enabled as built-in or modules.
- NVIDIA CUDA (`libcuda.so.1`), GLX (`libGLX_nvidia.so.0`) and EGL (`libEGL_nvidia.so.0`) libraries are present and resolve to one identical 580.x version.
- The NVIDIA Vulkan ICD JSON parses, its `library_path` resolves to the same 580.x library, and the `VK_LAYER_NV_optimus` implicit layer is present with a matching library.
- The matching kernel headers are installed and Secure Boot state can be checked. If Secure Boot is enabled, an enrolled MOK key pair is required.

This version requirement matters on Kali: the Kali package tracker showed `nvidia-graphics-drivers 550.163.01-7` on 2026-12-23. That 550.x package alone does **not** satisfy the native standalone 580.x display profile. The preflight checks CUDA as well as GLX/EGL, parses and resolves the Vulkan ICD library, and verifies that the Optimus implicit layer points at the matching userspace version. It does not silently mix 550 libraries with 580 kernel modules, disable Secure Boot, or install a proprietary NVIDIA `.run` package over APT-managed files. Install a matching supported 580.x userspace stack first; otherwise the preflight reports the exact blocker and exits. See the [Kali package tracker](https://pkg.kali.org/pkg/nvidia-graphics-drivers/news/) and the upstream [desktop release compatibility logic](https://github.com/nvdriver/nvdriver/blob/8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0/tools/desktop_release.sh).

The installer also checks the built core module's PCI aliases against the device's actual class code, refuses VFIO ownership, and blocks an NVIDIA primary-display configuration. It does not convert an Intel-only laptop into an NVIDIA system.

#### Hardware coverage and limitations

The native standalone KMS path has been physically demonstrated upstream on selected GPUs, including an RTX 4060 (AD107) with HDMI KMS output and a Wayland compositor. That is not blanket validation for every NVIDIA laptop, GPU family, mux topology, connector, compositor, or kernel. Review the upstream [GPU support matrix](https://github.com/nvdriver/nvdriver/blob/8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0/docs/GPU_SUPPORT_MATRIX.md) before relying on a given device. Failed kernel bring-up can hang a host. A separate Intel/AMD primary display path reduces display-takeover risk but does not remove kernel-level risk.

The manager reports the DRM cards and connector status it can associate with the NVIDIA PCI function. Whether an HDMI/DisplayPort connector works depends on the laptop's physical wiring, firmware/mux configuration, upstream GPU support, kernel DRM implementation, and active compositor. It does not force a mux switch or overwrite the user's Xorg/Wayland configuration.

The installer preserves NVIDIA userspace libraries and firmware already supplied by the distribution; it does not bundle proprietary NVIDIA RM code, CUDA libraries, or firmware. CUDA/NVML and PRIME still require userspace libraries compatible with the loaded upstream driver profile.

#### Switch profiles or uninstall

The manager refuses to overwrite an existing nvdriver installation when changing between `prime` and `compute`. Use the FLASH uninstaller, then reinstall with the desired profile:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/uninstall-flash-nvdriver-kali.sh | sudo bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash -s -- --display-mode compute
```

For PRIME again, omit `--display-mode compute`. The uninstaller removes the upstream module and managed boot configuration, rebuilds initramfs, and removes only the two FLASH helper programs carrying the FLASH ownership markers.

The persistent profile globally blacklists the stock `nouveau` and `nvidia*` kernel modules and autoloads `nvidia_rs` at boot. This affects all NVIDIA PCI devices on the host; it is not a side-by-side setup with the proprietary NVIDIA kernel module.

## Attribution and source ownership

The upstream project is MIT-licensed. The pinned source remains in its own submodule with its copyright, MIT permission notice, `NOTICE.txt`, and additional licence files intact. FLASH's `flash_nvdriver_manager.py` and `flash-nvidia-driver.sh` are original integration tooling; they do not claim authorship of the upstream NVIDIA GPU driver implementation.

This submodule is a pinned upstream dependency, not an independently maintained fork. FLASH-specific driver changes should be developed in separate, clearly attributable patches and tested against the upstream validation requirements before claiming support.


## FLASH GeForce NOW kernel gamepad driver

The separate GPL-2.0-only module in `drivers/flash-gfn-gamepad/` is a Linux input-core handler for normalizing Xbox 360/xpad, DualShock 4 and DualSense controls into a browser-facing Xbox 360-compatible virtual gamepad. It is not part of the NVIDIA GPU driver or the VAIN telemetry driver.

- Build: `make -C /lib/modules/$(uname -r)/build M="$PWD/drivers/flash-gfn-gamepad" modules`
- Install on Kali/Debian: `sudo bash install-flash-gfn-gamepad-kernel.sh`
- Uninstall: `sudo bash install-flash-gfn-gamepad-kernel.sh --uninstall`

It exposes per-device `profile`, `deadzone`, `invert_axes`, and `button_map` sysfs attributes. The module is Steam Input-compatible at the Linux input-device layer; it does not implement Valve's userspace Steam client action sets, overlays, radial menus, or configurator.

See [drivers/flash-gfn-gamepad/README.md](flash-gfn-gamepad/README.md) for its input ownership model, sysfs controls, build requirements and limitations. Hardware validation on physical controller models is still required.
