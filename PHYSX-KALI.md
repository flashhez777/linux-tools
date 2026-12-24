# FLASH NVIDIA PhysX SDK for Kali Linux

The FLASH PhysX installer downloads and builds NVIDIA's **PhysX SDK** for the current user. The CPU library works on systems with NVIDIA, AMD or Intel graphics, including integrated GPUs (iGPUs), dedicated GPUs, hybrid-graphics laptops and systems with no GPU. PhysX is a native C++ physics library for applications and game/simulation engines; it is not a graphics driver or a system-wide game-performance switch.

## What is installed

- NVIDIA PhysX SDK **5.13.0**, sourced from upstream tag **ovphysx-0.8.1** at pinned commit **f87feb8a733d81fe168e427656bdcc11be104187**.
- Optimized Release libraries and public headers.
- CPU simulation on supported x86_64 and aarch64 Linux systems, independently of whether the display hardware is NVIDIA, AMD or Intel.
- PCI display-controller inventory covering NVIDIA, AMD and Intel devices, including iGPU-class devices.
- Optional CUDA-backed PhysX GPU simulation on compatible x86_64 NVIDIA systems only.
- A per-user install under **~/.local/opt/flash-physx/current**.
- A shell environment file at **~/.config/flash-physx/env.sh**.

The installer uses NVIDIA's upstream CMake presets as templates and creates a small local preset that disables sample applications and OmniPVD build targets. This keeps the build focused on the SDK. It verifies the SDK version, headers and core library before switching the **current** symlink.

## CPU and GPU behavior

| Component | Behavior |
|---|---|
| CPU | Built every time. Uses the upstream multithreaded, SIMD-capable PhysX implementation on NVIDIA, AMD and Intel systems, including iGPU-only computers. |
| NVIDIA GPU | Optional CUDA simulation, only with compute capability 7.0 (Volta) or newer, CUDA Toolkit 12.8+, and a driver reporting CUDA 12.8 compatibility. |
| AMD GPU / AMD iGPU | Detected and reported; PhysX simulation uses CPU. No native AMD GPU solver is provided by this SDK. |
| Intel GPU / Intel iGPU | Detected and reported; PhysX simulation uses CPU. No native Intel GPU solver is provided by this SDK. |
| Unsupported GPU setup | The default **--gpu auto** mode falls back to CPU-only. |
| Forced GPU | **--gpu on** stops with a clear error if any GPU prerequisite is missing. |
| CPU-only | **--gpu off** or **--cpu-only** skips CUDA detection and builds CPU PhysX. |

**Important:** PhysX GPU simulation is application-level CUDA physics. It is not automatically enabled for every application merely because the SDK is installed. An application must create a CUDA context manager and enable the appropriate PhysX scene flags. NVIDIA documents that the GPU path accelerates specific stages (such as broad phase, contact generation, shape/body management and the constraint solver); other work remains on the CPU.

The GPU path does not use AMD or Intel GPUs, including AMD integrated Radeon graphics and Intel UHD/Iris Xe graphics. The installer detects these devices and reports their bound Linux drivers, but PhysX simulation runs through the CPU backend on those systems. This is the upstream SDK capability boundary: PhysX 5.13.0's public Linux GPU path is CUDA-based, not a generic Vulkan-compute backend. The installer does not install or replace NVIDIA drivers or CUDA Toolkit packages, because driver installation is distribution/kernel-specific and a wrong driver can make the desktop unusable. When GPU prerequisites are absent, the CPU SDK remains usable.

## Install

Run the installer as your **normal desktop user**, not with **sudo**. It requests sudo only for the required APT build tools.

~~~~bash
tmp="$(mktemp)" &&
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-physx-kali.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp"
result=$?
rm -f -- "$tmp"
exit "$result"
~~~~

The default mode is **--gpu auto**: it selects the GPU preset only after checking the active NVIDIA driver, nvcc, CUDA compatibility and GPU compute capability.

### Select the build mode

~~~~bash
# Automatically use GPU PhysX only if all upstream requirements are satisfied
bash flash-physx-kali.sh --gpu auto

# Require a compatible NVIDIA GPU and CUDA Toolkit; fail rather than falling back
bash flash-physx-kali.sh --gpu on

# Use a CUDA compiler that is not on PATH
CUDACXX=/usr/local/cuda-12.8/bin/nvcc bash flash-physx-kali.sh --gpu on

# Build the CPU library only
bash flash-physx-kali.sh --cpu-only
~~~~

The source tag and full commit are pinned so a future upstream branch change cannot silently alter the source used by an existing script version. The installer retains the downloaded source and build output under **~/.cache/flash-physx/** for inspection and rebuilding.

## Diagnose and verify

The diagnostic mode is read-only. It lists PCI display controllers (which includes typical integrated and discrete GPUs), their detected vendor, PCI description and bound kernel driver, and separately reports NVIDIA CUDA eligibility:

~~~~bash
bash flash-physx-kali.sh --diagnose
~~~~

Check the installed library:

~~~~bash
bash flash-physx-kali.sh --status
readlink -f ~/.local/opt/flash-physx/current
find ~/.local/opt/flash-physx/current -type f \
  \( -name '*PhysXFoundation*' -o -name '*PhysXCommon*' -o -name '*PhysXGpu*.so*' \)
~~~~

## Configure a development shell

Source the generated environment file in the shell where you build or run your application:

~~~~bash
source ~/.config/flash-physx/env.sh
printf 'PhysX root: %s\n' "$PHYSX_ROOT"
printf 'Headers:    %s\n' "$PHYSX_INCLUDE_DIR"
printf 'Libraries:  %s\n' "$PHYSX_LIBRARY_DIRS"
~~~~

This exports **PHYSX_ROOT**, **PHYSX_INCLUDE_DIR**, **PHYSX_LIBRARY_DIRS**, **CMAKE_PREFIX_PATH**, and the runtime library search path where shared libraries are present. When a compatible GPU build is installed, it also sets a default **PHYSX_GPU_DEVICE** ordinal; an application or user shell can override it.

To make this configuration load automatically, add the following line to the shell startup file you use (for example, **~/.bashrc**):

~~~~bash
[ -r "$HOME/.config/flash-physx/env.sh" ] && . "$HOME/.config/flash-physx/env.sh"
~~~~

## Link an application

The SDK exports its headers and libraries inside **$PHYSX_ROOT**. Library directories and exact library names may depend on the upstream platform preset; the environment file reports the actual paths discovered after installation.

A minimal CMake integration starts with:

~~~~cmake
if(NOT DEFINED ENV{PHYSX_ROOT})
    message(FATAL_ERROR "Source ~/.config/flash-physx/env.sh before configuring")
endif()

set(PHYSX_ROOT "$ENV{PHYSX_ROOT}")
find_path(PHYSX_INCLUDE_DIR PxPhysicsAPI.h
    HINTS "${PHYSX_ROOT}/include"
    REQUIRED)

target_include_directories(my_app PRIVATE "${PHYSX_INCLUDE_DIR}")

# Add the PhysX libraries required by your application from
# $PHYSX_LIBRARY_DIRS. NVIDIA's Linux link example is in the upstream docs.
~~~~

Use **#include <PxPhysicsAPI.h>** from C++. NVIDIA's upstream [Building with PhysX](https://nvidia-omniverse.github.io/PhysX/physx/5.8.0/docs/BuildingWithPhysX.html) guide includes the Linux static-library link example. For GPU simulation, follow the upstream [GPU Simulation](https://nvidia-omniverse.github.io/PhysX/physx/5.7.0/docs/GPURigidBodies.html) guide and build/cook the scene data required by the GPU pipeline.

## Uninstall

~~~~bash
bash flash-physx-kali.sh --uninstall
~~~~

Uninstall removes only the FLASH **current** symlink and its generated shell environment file. The SDK source, build directory, versioned install directory, and your applications are retained. Nothing is removed from system library directories.

## Safety and limitations

- No NVIDIA driver, CUDA driver, kernel module, BIOS/UEFI setting, bootloader, CPU/GPU clock, voltage or thermal limit is changed.
- No automatic reboot, display-manager restart, driver unload/reload or system upgrade is performed.
- The installer first checks whether the required build packages are already installed. When they are, it skips APT completely, avoiding an unnecessary metadata-lock wait. If packages are missing, the metadata refresh retries contention on `/var/lib/apt/lists/lock` for up to 600 seconds and reports the owning process at timeout; dependency installation asks APT to wait up to 600 seconds for the dpkg frontend lock. Never remove APT/dpkg lock files or terminate their owners blindly.
- Build parallelism is capped using CPU-thread and available-memory information; override with **MAX_JOBS** only when you understand the memory cost.
- PhysX does not render graphics. Rendering remains the responsibility of the application and its graphics API.
- Third-party component licenses remain governed by their respective upstream license files.
