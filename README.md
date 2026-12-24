<!--
  FLASH // LINUX TOOLS
  A Kali Linux / Mr. Robot-inspired project README.
-->

<div align="center">

# FLASH // LINUX TOOLS

### Hello, friend.

**Linux-first utilities. Reproducible installs. No unnecessary noise.**

A Kali Linux–focused toolkit with a terminal-first aesthetic inspired by *Mr. Robot* and Elliot Alderson's workstation.

<br />

![Kali Linux](https://img.shields.io/badge/Kali_Linux-primary-557C94?style=flat-square&logo=kalilinux&logoColor=white)
![Bash](https://img.shields.io/badge/Bash-automation-4EAA25?style=flat-square&logo=gnubash&logoColor=white)
![Python](https://img.shields.io/badge/Python-test_support-3776AB?style=flat-square&logo=python&logoColor=white)
![Architecture](https://img.shields.io/badge/Architecture-x86__64%20%7C%20ARM64-222222?style=flat-square)
[![Validate Linux tools](https://github.com/flashhez777/linux-tools/actions/workflows/validate-linux-tools.yml/badge.svg?branch=main)](https://github.com/flashhez777/linux-tools/actions/workflows/validate-linux-tools.yml)

</div>

---

~~~~text
┌──────────────────────────────────────────────────────────────┐
│  FLASH :: LINUX TOOLS                                        │
│                                                              │
│  USER      flash                                             │
│  SYSTEM    Kali Linux / Debian-family                        │
│  SHELL     bash                                              │
│  MODE      automate • verify • recover                       │
│                                                              │
│  "Control is an illusion."                                   │
└──────────────────────────────────────────────────────────────┘
~~~~

## // What is this?

<code>linux-tools</code> is the Linux home for FLASH utilities: small, focused tools that automate setup and maintenance tasks without hiding what they do.

The project currently includes an automated **Discord Phoenix + Sunbird installer**, an **Elliot Alderson / Mr. Robot desktop setup script and live desktop widgets**, a **ThinkPad battery manager**, a **Linux-native audio enhancement installer**, and a separate **Kali Dummy Output audio repair tool**. The audio tools detect hardware, install appropriate Linux audio packages/firmware, and recover the active PipeWire or PulseAudio user session without forcing a sound-server migration.

The repository is actively evolving. This README describes functionality that is present in the repository today.

## // Tool inventory

| Tool | Purpose | Status |
|---|---|---|
| <code>flash-windows-gaming-kali.py anticheat</code> | Read-only per-game anti-cheat signature preflight with Proton/native-Windows recommendations; no bypass or driver tampering | Available |
| <code>flash-windows-gaming-kali-ui.py</code> | Tkinter gaming control center with asynchronous startup, runtime/graphics compatibility audit, CPU/RAM/GPU telemetry, engine profiles, controllers, DirectX and updates | Available |
| DirectX Agility SDK | Retail-version detection, app-local redist inspection and optional NuGet developer-reference download; no fake Wine runtime injection | Available |
| <code>flash-windows-gaming-kali.py</code> / <code>install-flash-windows-gaming-kali.sh</code> | Proton-first Windows .exe handler, Steam runtime setup, 32/64-bit graphics/audio dependencies, Wine fallback, managed prefixes, DXVK/VKD3D, GameMode/MangoHud/Gamescope and HID/SDL diagnostics | Available |
| <code>docs/FLASH-WINDOWS-GAMING-KALI.md</code> | Installation, DirectX translation, Steam/Proton, controller/HID coverage, performance profiles and kernel/anti-cheat limits | Available |
| <code>tests/test_flash_windows_gaming_kali.py</code> | Installer, safe Wine-prefix, controller parsing, HID diagnostics and launch-contract regression tests | Available |
| <code>flash-geforcenow-kali.py</code> / <code>install-flash-geforce-now-kali.sh</code> | Kali Linux launcher with a dedicated FLASH Chromium app window and isolated profile, NVIDIA's official native Flatpak option, Gamepad API tester, network diagnostics, bounded throughput test, reversible Wi-Fi power-save toggle, and CAKE/fq_codel QoS guide | Available |
| <code>docs/FLASH-GEFORCE-NOW-KALI.md</code> | Installation, controller support, NVIDIA network testing, server-location guidance, Ultimate membership links, Kali support limitations and uninstall procedure | Available |
| <code>tests/test_flash_geforcenow_kali.py</code> / <code>tests/test_flash_geforcenow_kali_install.py</code> | Unit and installer-contract regression tests for the FLASH GeForce NOW Kali integration | Available |
| <code>install-discord-phoenix-sunbird-kali.sh</code> | Automated Discord Phoenix + Sunbird installation, loader recovery, and desktop shortcut creation | Available |
| <code>flash-mrrobot-kali.sh</code> | Mr. Robot desktop setup for MATE/XFCE, bundled wallpaper, and Kali Undercover compatibility | Available |
| <code>flash-elliot-desktop-widgets.sh</code>, <code>flash-elliot-widget-data.py</code>, <code>flash-elliot-packet-monitor.py</code> | Eight-panel security/developer HUD, shared telemetry cache, bounded local packet-metadata capture, process/network visibility and hardware/kernel telemetry | Available |
| <code>flash-elliot-mini-chat.py</code> / <code>flash-elliot-chatgpt-bridge.mjs</code> | Compact desktop chat window with ChatGPT OAuth, Gemini Google account/API authentication, and DeepSeek account/API-key connection | Available |
| <code>flash-elliot-widgets.conkyrc</code> / <code>docs/FLASH-ELLIOT-DESKTOP-WIDGETS.md</code> | Eight OLED-black / electric-teal panels, packet capture privacy boundary, AI provider setup, shared-cache performance and uninstall guide | Available |
| <code>tests/test_flash_elliot_desktop_widgets.py</code> | Installer, hash pin, telemetry parsing, network selection, market-cache, and dashboard layout regression tests | Available |
| <code>thinkpad-battery-manager.sh</code> | Self-updating ThinkPad battery limiter (85% start / 88% stop) and TLP laptop power management | Available |
| <code>flash-kali-cache-cleaner.sh</code> | Fast allowlist-only cache detection and cleanup; optional deep size analysis and APT archives | Available |
| <code>flash-kali-cache-cleaner-service.sh</code> | Service-only installer for the persistent all-user root cache/log sweeper and one-second Storage Sense monitor | Available |
| <code>flash_kali_cache_cleaner_cli.py</code> | Quick CLI with low-space Storage Sense automation and manual Disk Cleanup mode | Available |
| <code>flash_kali_cache_cleaner_core.py</code> | Symlink-safe user-cache detection, free-space thresholds, profiles, and allowlisted cache deletion engine | Available |
| <code>flash_kali_cache_cleaner_system.py</code> | Root-scoped allowlisted OS maintenance: APT download archives, age-expired system temporary/cache files, and bounded system-journal retention | Available |
| <code>systemd/flash-kali-cache-cleaner-system.service</code> | Root-owned all-user cache/log/browser maintenance plus bounded OS temporary-file, APT-archive and journal maintenance | Available |
| <code>flash_kali_maintenance.py</code> | Read-only disk/duplicate/large-file scans, health reporting, driver inventory, APT update listing, and reversible user autostart management | Available |
| <code>flash-audio-enhancement-kali.sh</code> | Hardware-aware ALSA, Intel SOF/Realtek firmware, and optional EasyEffects speaker enhancement | Available |
| <code>flash-kali-audio-repair.sh</code> | Cross-vendor PipeWire/PulseAudio/ALSA recovery, firmware/initramfs refresh, automatic EasyEffects Dynamic profile, adaptive XRUN-aware latency service and per-user recovery watchdog | Available |
| <code>flash-audio-latency-tuner.py</code> / <code>systemd/user/flash-audio-latency-tuner.service</code> | Reversible PipeWire graph-quantum adaptation using <code>pw-top</code> XRUN telemetry, min/max/forced-quantum checks and original-value restoration | Available |
| <code>flash-kali-intel-avs-audio-fix.sh</code> | Reversible Intel AVS-to-legacy-HDA fallback, Intel sound firmware, modprobe/GRUB configuration and integrated audio enhancements | Available |
| <code>flash_audio_control_center.py</code> | User-session panel, six tuned EasyEffects profiles, intensity, login persistence, PipeWire latency selection, recovery watchdog, HRTF surround and Dolby capability reporting | Available |
| <code>flash-intel-graphics-kali.sh</code> | Intel UHD/iGPU firmware, Mesa OpenGL/Vulkan, VA-API, hardware detection, and diagnostics | Available |
| <code>flash-physx-kali.sh</code> | Pinned NVIDIA PhysX 5.13.0 source build, NVIDIA/AMD/Intel and iGPU inventory, CPU SDK installation, and NVIDIA CUDA-gated optional GPU PhysX | Available |
| <code>flash-intel-color.sh</code> | Persistent color tuning and complete FLASH Graphics Control Center installer/repair, normal-desktop-user re-entry, Tk interpreter selection, GUI smoke testing and startup doctor | Available |
| <code>flash_vain_viewer.py</code> | VAIN-inspired hardware telemetry GUI for CPU, GPU, DIMM/SPD, BIOS/board, sensors, PCI/USB, NIC offload/queue state, plus a per-user process/thread Governor and CPU-profile rule editor | Available |
| <code>flash_vain_viewer_core.py</code> | Portable CPU/SMBIOS/SPD parsers with serial-number redaction and explicit unknown-value handling | Available |
| <code>flash_vain_viewer_advanced.py</code> | Expanded CPU-Z/CPUID, GPU-Z NVIDIA/DRM, PCIe/VBIOS/VRAM, HWiNFO-style sensor hierarchy, SMART health and live kernel-access capability inventory | Available |
| <code>flash_vain_viewer_root.py</code> | Fixed-action privileged helper for SMBIOS, SPD and vendor-gated read-only MSR probes; no arbitrary register or memory writes | Available |
| <code>install-flash-vain-viewer.sh</code> | Automated Kali/Debian installer with Tkinter, dmidecode, i2c-tools, lm-sensors, PCI and MSR readout dependencies | Available |
| <code>docs/FLASH-VAIN-VIEWER.md</code> | Hardware coverage, memory timing accuracy, privileged-access boundaries and installation guide | Available |
| <code>tests/test_flash_vain_viewer.py</code> | CPU, SMBIOS DIMM, DDR generation, serial redaction and formatting regression tests | Available |
| <code>tests/test_flash_vain_viewer_hardware.py</code> | GPU/Network page rendering, NVIDIA telemetry parsing, ethtool features and privacy regression tests | Available |
| <code>tests/test_flash_vain_viewer_governor.py</code> | Process/thread inspection, per-user rules validation, atomic config writes and permission checks | Available |
| <code>tests/test_flash_vain_viewer_advanced.py</code> | Sensor unit conversion, GPU identity, NVIDIA VBIOS/PCIe/VRAM queries, SMART device validation and HWiNFO page rendering | Available |
| <code>flash-intel-control-center.py</code> | FLASH NVIDIA-style iGPU control panel for Intel/AMD laptop graphics, plus cross-vendor GPU controls, display/color/video, memory, gaming and performance pages | Available |
| <code>flash-nvidia-driver.sh</code> / <code>flash_nvdriver_manager.py</code> | NVIDIA PCI inventory, isolated synthetic PCI simulation, kernel-backed VKMS virtual display tests, pinned MIT nvdriver source, offline checks, kernel build/staging, and guarded persistent PRIME DRM/KMS or compute-only secondary-dGPU installation | Available |
| <code>flash_hybrid_gpu.py</code> / <code>install-flash-hybrid-gpu.sh</code> | Intel-host QEMU/KVM hybrid virtualization with a VirGL 3D VirtIO guest GPU, truthful PCI inventory, QCOW2 creation and safe guest launch | Available |
| <code>install-flash-nvdriver-kali.sh</code> / <code>uninstall-flash-nvdriver-kali.sh</code> | One-command Kali/Debian NVIDIA installer and owned-helper-safe uninstaller, with native 580.x DRM/KMS + PRIME profile by default and compute-only fallback | Available |
| <code>flash-nvidia-offload</code> | Per-application NVIDIA PRIME render-offload launcher for GLX, Vulkan and EGL applications | Available |
| <code>flash_nvidia_display.py</code> | NVIDIA-owned DRM connector inventory and capability-checked Xorg Reverse-PRIME output-provider attachment | Available |
| <code>install-flash-igpu-control-panel.sh</code> | One-command Kali/Debian installer for the Intel/AMD iGPU control panel and NVIDIA Control Panel desktop shortcut | Available |
| <code>flash_gpu_control_backend.py</code> | Intel/AMD/NVIDIA PCI graphics detection, telemetry and capability-gated vendor controls; hardware capabilities are never guessed | Available |
| <code>flash_intel_kernel_backend.py</code> | Intel DRM telemetry, guarded Xe/i915 frequency writes, validated boot-time iGPU/backlight restoration, bounded AMD DPM/power-cap writes, restricted EVDI virtual outputs and sanitized inventory | Available |
| <code>flash_fan_control_backend.py</code> | Read-only inventory of laptop/desktop hwmon fan RPM, alarms, and exposed PWM channels; reports standard fancontrol tooling without overriding OEM curves | Available |
| <code>flash_intel_display_backend.py</code> | EDID/CTA HDR10, HLG and HDR10+ capability parsing, DRM connector inventory, allowlisted connector properties, ICC validation and colord mapping | Available |
| <code>flash_intel_memory_backend.py</code> | Read-only GPU VRAM/GTT accounting, explicit Graphics Stolen Memory ranges and DedicatedSegmentSize explanation | Available |
| <code>flash_intel_gaming_backend.py</code> | Per-game Mesa/MangoHud profiles, Gamescope FSR/NIS wrappers and clearly marked native DLSS/FSR/XeSS preferences | Available |
| <code>flash_intel_color_pipeline.py</code> | Tested hue/saturation CTM matrix construction, composition and RandR S31.32 conversion | Available |
| <code>flash-intel-ctm.c</code> | Unprivileged XRandR CTM probe/set helper with read-back verification and cloned-output protection | Available |
| <code>flash_intel_ddc.py</code> | DDC/CI external monitor discovery, VCP parsing and bounded brightness/contrast/RGB gain/black-level controls | Available |
| <code>flash-oled-dark-mode-kali.sh</code> | Reversible OLED-black GTK 2/3/4 and Xfce Terminal theme with backup and restore | Available |
| <code>flash-performance-tuner.py</code> + <code>flash-hardware-scheduler.py</code> + <code>flash-linux-runtime.py</code> | Integrated maximum-frequency CPU policy, hardware-aware workload placement, idle/IRQ telemetry, DWM watcher, session runtime and RAM-based service-host cgroups | Available |
| <code>flash-startup-manager.py</code> + <code>docs/FLASH-STARTUP-MANAGER.md</code> | Reversible XDG autostart profiles, protected desktop/session components, allowlisted optional system-service controls, and read-only per-user process memory inventory | Available |
| <code>tests/test_flash_startup_manager.py</code> | Startup classification, protected-component contracts, reversible user overrides, conflict-safe restore and optional-service allowlist tests | Available |
| <code>flash-cachyos-scheduler.py</code> + <code>systemd/flash-cachyos-scheduler.service</code> | Root-owned detection and configuration of exposed BORE sysctls and installed CachyOS sched-ext schedulers through scx_loader/scxctl, with boot-aware rollback | Available |
| <code>systemd/user/flash-hardware-scheduler-noise.service</code> | User-scoped X11 foreground/background timer-slack coalescing with per-thread identity tracking and conflict-safe restore; Wayland/no-EWMH stays observe-only | Available |
| <code>docs/FLASH-CACHYOS-SCHEDULER.md</code> + <code>tests/test_flash_cachyos_scheduler.py</code> | CachyOS BORE/sched-ext modes, kernel capability gates, tickless prerequisites, reboot idempotency and recovery tests | Available |
| <code>install-flash-memory-guardian.sh</code> | SHA-256-verifying installer for boot-enabled root-owned zram setup | Available |
| <code>assets/flash-memory-guardian.tar.xz</code> | Bundled Memory Guardian engine, systemd oneshot unit, tests and operations documentation | Available |
| <code>flash_memory_adaptive.py</code> + <code>systemd/flash-memory-adaptive.service</code> / <code>systemd/flash-memory-adaptive.timer</code> | Root-owned 30-second memory PSI, process RSS growth, swap-out and zram-pool controller; reversible swappiness/page-cluster policy, ownership-gated zram <code>mem_limit</code> tuning and guarded disk-swap fallback | Available |
| <code>docs/FLASH-MEMORY-ADAPTIVE.md</code> + <code>tests/test_flash_memory_adaptive.py</code> | Adaptive thresholds, hysteresis, swapfile safeguards, administrator-override handling and regression tests | Available |
| <code>flash-hardware-scheduler.py</code> | Intel/AMD-aware process placement, CPU hybrid/ISA/NPU/TPU discovery, Linux system/idle/IRQ telemetry, kernel-thread inventory and reversible IRQ-affinity controls | Available |
| <code>install-flash-hardware-scheduler.sh</code> / <code>uninstall-flash-hardware-scheduler.sh</code> | TLS-validated scheduler install/update and ownership-checked IRQ rollback | Available |
| <code>systemd/user/flash-hardware-scheduler-dwm.service</code> | Optional per-user DWM interactive CPU-affinity watcher | Available |
| <code>docs/FLASH-HARDWARE-SCHEDULER.md</code> / <code>tests/test_flash_hardware_scheduler.py</code> | Scheduler architecture, Linux idle/interrupt semantics, and regression coverage | Available |
| <code>flash-grub-performance-tuner.py</code> | Reversible GRUB menu plus capability-gated gaming/latency/throughput CPU and kernel-preemption profiles, with syntax validation, first-install backup and rollback | Available |
| <code>flash-grub-performance-tuner.py --hardware</code> | CPUFreq/EPP/turbo, CPU vendor P-State mode, PREEMPT_DYNAMIC kernel config, RAM/swap, GPU driver, VRAM/GTT and BIOS/UEFI limits | Available |
| <code>flash-qos-scheduler.py</code> | Offline autonomous network QoS policy engine using CAKE/fq_codel, throughput, queue backlog and latency telemetry | Available |
| <code>install-flash-qos-scheduler.sh</code> | Validated installer for the privileged systemd network QoS service | Available |
| <code>flash-qos-scheduler-uninstall.sh</code> | Ownership-checked service removal and qdisc restore | Available |
| <code>systemd/flash-qos-scheduler.service</code> | Hardened CAP_NET_ADMIN/CAP_NET_RAW service with automatic startup and restart | Available |
| <code>docs/FLASH-QOS-SCHEDULER.md</code> | Network shaping configuration, offline policy-engine scope, safety boundaries and recovery guide | Available |
| <code>tests/test_flash_qos_scheduler.py</code> | Route detection, congestion policy, hysteresis, command validation, config and service contract tests | Available |
| <code>install-flash-grub-performance-tuner.sh</code> | Validated one-command installer for the hardware-aware GRUB CPU profile and adaptive runtime CPU/RAM/GPU suite | Available |
| <code>tests/test_flash_grub_performance_tuner.py</code> | GRUB config preservation, idempotency, backup/rollback, syntax-failure recovery and installer contract tests | Available |
| <code>flash-kali-system-tuner.py</code> | Kali-native hardware power/latency profiles for USB/PCIe/SATA/Ethernet, GPU/clock/thermal telemetry, DARKSTAR-inspired read-only game-thread classification, SSD trim and DWM/Picom orchestration | Available |
| <code>docs/FLASH-KALI-HYYOTE-NATIVE-PORT.md</code> | Native Kali mapping of Hyyote/DARKSTAR ideas, supported controls, opt-in performance profile, recovery and excluded Windows-only operations | Available |
| <code>install-flash-kali-system-tuner.sh</code> | One-command curl installer for the Kali system tuner, optional CPU service, and DWM/Picom dependencies | Available |
| <code>tests/test_flash_kali_system_tuner_install.py</code> | Installer validation, ownership, DWM gating, and safe-uninstall contract tests | Available |
| <code>systemd/user/flash-kali-dwm-tuner.service</code> | Persistent user service that monitors DWM sessions and manages only the FLASH Picom process | Available |
| <code>tests/test_flash_kali_system_tuner.py</code> | DWM detection, Picom profile preservation, compositor conflict protection, and backend selection tests | Available |
| <code>flash-performance-tuner-install.sh</code> | Installs/enables the CPU tuner, SMT/P+E-aware hardware scheduler, per-thread placement, Linux runtime roles and memory-aware service-host layout | Available |
| <code>flash-performance-suite-install.sh</code> | Hardware-aware unified installer for FLASH CPU/swap tuning, graphics controls and supported ThinkPad/TLP power features | Available |
| <code>systemd/flash-performance-tuner.service</code> | Boot-enabled system service for adaptive CPU and resource tuning | Available |
| <code>tests/test_flash_performance_tuner.py</code> | Performance-first governor/EPP selection, thermal fallback, reversible desktop thread priorities, power-manager detection, swap restoration and RAM concurrency | Available |
| <code>tests/test_flash_performance_suite_installer.py</code> | Unified suite installer detection, dependency staging and hardware-gating regression tests | Available |
| <code>flash-laptop-speaker-clarity.json</code> | SHA-256-verified 10-band EasyEffects output EQ preset | Available |
| <code>tests/test_sunbird_loader_metadata.py</code> | Regression tests for current and historical Sunbird loader metadata | Available |
| <code>tests/test_thinkpad_battery_manager.py</code> | Installer contract and Bash syntax regression tests | Available |
| <code>tests/test_kali_cache_cleaner.py</code> | Cache-cleaner safety and interface contract tests | Available |
| <code>tests/test_kali_cache_cleaner_service.py</code> | systemd timer, installer, and user-only cleanup regression tests | Available |
| <code>tests/test_flash_audio_enhancement.py</code> | Audio installer safety, package selection, preset integrity, and Bash syntax regression tests | Available |
| <code>tests/test_flash_kali_audio_repair.py</code> | Dummy Output repair, active-stack preservation, valid launcher generation, EasyEffects and adaptive tuner installation, module-index/initramfs persistence and safety tests | Available |
| <code>tests/test_flash_audio_latency_tuner.py</code> | PipeWire metadata parsing, XRUN counters, adaptive quantum policy, forced-quantum handling and rollback ownership tests | Available |
| <code>tests/test_flash_audio_control_center.py</code> | Dolby parsing, EasyEffects profiles, intensity bounds, latency configs, recovery watchdog thresholds, HRTF and login-persistence tests | Available |
| <code>tests/test_flash_kali_intel_avs_audio_fix.py</code> | Intel PCI gating, DSP driver parameter, firmware, GRUB/initramfs persistence, rollback and safety regression tests | Available |
| <code>tests/test_intel_graphics_installer.py</code> | Intel graphics installer safety, PCI detection, package selection, and Bash syntax regression tests | Available |
| <code>tests/test_flash_intel_color.py</code> | Intel color-tuner CLI, display backend, persistence, and safety contract tests | Available |
| <code>tests/test_flash_intel_control_center.py</code> | Desktop UI syntax, navigation, vendor GPU controls, per-monitor display profiles, kernel performance and safe subprocess contract tests | Available |
| <code>tests/test_flash_gpu_control_backend.py</code> | Cross-vendor GPU detection, NVIDIA telemetry/PowerMizer/power-limit read-back, and driver-bounded AMD capability tests | Available |
| <code>tests/test_flash_intel_kernel_backend.py</code> | Intel DRM/sysfs telemetry, i915 read-only paths, Xe frequency validation, DRM fdinfo, backlight and power-sensor tests | Available |
| <code>tests/test_flash_intel_color_pipeline.py</code> | Hue/saturation transform, CTM composition, S31.32 conversion and RandR word-layout tests | Available |
| <code>tests/test_flash_intel_ctm_helper.py</code> | XRandR CTM helper, capability detection, privilege-boundary and rollback contract tests | Available |
| <code>tests/test_flash_intel_ddc.py</code> | DDC/CI monitor discovery, VCP parsing and safe write-bound tests | Available |
| <code>tests/test_flash_intel_display_backend.py</code> | EDID parsing, connector properties, ICC validation and colord matching tests | Available |
| <code>tests/test_flash_intel_memory_backend.py</code> | GPU memory-region, GTT and Intel dedicated-memory semantics tests | Available |
| <code>tests/test_flash_intel_gaming_backend.py</code> | Safe per-game profiles, Gamescope render scaling, FSR/NIS wrapper and native upscaler semantics tests | Available |
| <code>tests/test_oled_dark_mode.py</code> | OLED dark-mode syntax, safety, configuration-preservation, and restore regression tests | Available |
| <code>tests/test_nodejs_termux_installer.py</code> | Termux Node.js installer syntax, package selection, npm installation, and runtime verification tests | Available |
| <code>.github/workflows/validate-linux-tools.yml</code> | Bash syntax and Python regression-test checks on pushes and pull requests | Available |


| <code>flash-android11-termux-tuner.sh</code> | Android 11 Termux maintenance, device diagnostics, root/Shizuku detection, reversible UI animation tuning and restore | Available |
| <code>install-nodejs-termux.sh</code> | Automatic Termux Node.js LTS installer with npm verification and a Node.js fallback | Available |
 
### FLASH NVIDIA secondary dGPU — PRIME + native DRM/KMS

Install the pinned upstream NVDriver on Kali with **native NVIDIA DRM/KMS and PRIME render offload**. Intel/AMD remains the primary display adapter:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-nvdriver-kali.sh | sudo bash
```

This builds and registers `nvidia_rs.ko`, `nvidia_rs_modeset.ko`, and `nvidia_rs_drm.ko`, enables `modeset=1`, updates initramfs, and checks PCI binding and DRM-node ownership. It installs `flash-nvidia-offload` for per-application rendering and `flash-nvidia-display` for NVIDIA DRM connector inspection and guarded Xorg Reverse-PRIME output attachment.

Run applications on the NVIDIA dGPU:

```bash
flash-nvidia-offload glxinfo -B
flash-nvidia-offload vulkaninfo --summary
flash-nvidia-offload steam
```

Inspect/attach an NVIDIA-connected output on Xorg:

```bash
flash-nvidia-display status
flash-nvidia-display enable
```

To install the compute-only profile instead, use `--display-mode compute`. The native standalone DRM/KMS profile requires matching **NVIDIA 580.x CUDA, GLX and EGL userspace**, a parseable Vulkan ICD whose library path resolves to that same release, the matching `VK_LAYER_NV_optimus` implicit layer, and a kernel with DRM/KMS helpers enabled. Kali's published `550.163.01-7` driver package does not satisfy this 580.x profile; the installer stops before replacing the current driver if any required component is missing or mismatched. It also refuses Intel-only systems, NVIDIA-primary display layouts, VFIO-bound GPUs, unsupported PCI aliases, missing headers, and unresolved Secure Boot signing.

The native standalone KMS path has been physically validated upstream on selected GPUs, including an RTX 4060; that is not blanket validation for every laptop, port-wiring layout, GPU generation, Xorg/Wayland compositor, or kernel. Xorg output routing requires RandR providers with the correct capabilities; Wayland connectors are exposed for the compositor and desktop display settings to manage. Read [drivers/README.md](drivers/README.md) for mode selection, compatibility checks, hardware coverage and recovery.

To remove the integration and its FLASH helper programs:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/uninstall-flash-nvdriver-kali.sh | sudo bash
```

### FLASH Hybrid GPU Virtualization — Intel host + VirtIO guest GPU

Install the QEMU/KVM guest virtualization path with a VirtIO GPU and VirGL 3D rendering:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-hybrid-gpu.sh | sudo bash
```

Inspect the actual host PCI GPUs, OpenGL renderer, QEMU VirtIO device support and KVM access:

```bash
flash-hybrid-gpu status
```

Create and run a prebuilt Kali guest without an installer ISO. On first run FLASH downloads the official Kali QEMU disk, checks its pinned SHA-256, extracts the QCOW2 image and starts it:

```bash
flash-hybrid-gpu run --name kali-guest --memory-mib 4096 --cpus 4
```

Or download and verify the image without launching it:

```bash
flash-hybrid-gpu bootstrap --name kali-guest
```

The initial prebuilt image login is `kali` / `kali`; change the password after first login. The archive is approximately 3.6 GiB. See [docs/FLASH-HYBRID-GPU.md](docs/FLASH-HYBRID-GPU.md) for the cache, checksum and blank-disk/ISO fallback details.

The host Intel iGPU remains the real host adapter; the guest sees a VirtIO GPU rendered through the host Mesa/OpenGL stack. This is not an NVIDIA emulator and does not provide NVIDIA CUDA, NVENC, VRAM, PCI identity, or host PRIME. See [docs/FLASH-HYBRID-GPU.md](docs/FLASH-HYBRID-GPU.md) for requirements, 2D fallback, operation and removal.

Enable automatic startup after desktop login (run as your normal user, after the guest OS is installed):

```bash
flash-hybrid-gpu autostart install --name kali-guest --memory-mib 4096 --cpus 4
flash-hybrid-gpu autostart status --name kali-guest
```

Remove autostart:

```bash
flash-hybrid-gpu autostart remove --name kali-guest
```

This is a user-level graphical-session service, not a pre-login kernel display driver. It does not create or emulate NVIDIA hardware.

### FLASH Autonomous Network QoS Scheduler

Install the autonomous, offline network service on Kali Linux or Debian/Ubuntu:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-qos-scheduler.sh | sudo bash
```

The root-owned service detects the default-route interface, monitors throughput, queue backlog and latency, and adapts CAKE queue policy with hysteresis. It falls back to fq_codel when CAKE is unavailable and the interface can safely be managed. Fresh installs enable download shaping automatically when the ingress ownership checks pass: CAKE uses `autorate-ingress` by default, `FLASH_QOS_ENABLE_DOWNLOAD=0` disables it, and a positive measured `FLASH_QOS_DOWNLOAD_KBIT` selects a fixed-rate shaper. The in-repository policy engine is a constrained offline decision model, not a general-purpose pretrained LLM; it has no Ollama, OpenAI, hosted inference, model download or telemetry-upload dependency.

Status and logs:

```bash
sudo flash-qos-scheduler status
sudo journalctl -u flash-qos-scheduler -f
```

See [docs/FLASH-QOS-SCHEDULER.md](docs/FLASH-QOS-SCHEDULER.md) for configuration, capability limits, ownership checks and the uninstaller.

### Android 11 / Termux tuner

Run this from **Termux**:

```bash
pkg install -y curl
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-android11-termux-tuner.sh -o "$HOME/flash-android11-termux-tuner.sh" &&
chmod +x "$HOME/flash-android11-termux-tuner.sh" &&
bash "$HOME/flash-android11-termux-tuner.sh" --auto
```

The tuner performs Termux package maintenance and read-only device diagnostics without root. When root or an authorized Shizuku `rish` shell is already available, it can also apply reversible Android animation-scale settings after saving the original values. It does not exploit the device, self-grant root, bypass ADB pairing, silently unlock the bootloader, change CPU voltage/governors/thermal limits, disable Android packages, or delete user data. Use `--restore` to restore the saved animation values and `--adb-guide` for the supported ADB/Shizuku setup guidance.

### Termux Node.js LTS installer

Run this directly inside **Termux**. It installs the official Termux Node.js LTS package, verifies both `node` and `npm`, and installs the separate `npm` package only when the command is missing:

```bash
pkg install -y curl
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  -H 'Cache-Control: no-cache' \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-nodejs-termux.sh | bash
```

The installer refreshes package indexes but does not run a full Termux package upgrade. It falls back to the standard `nodejs` package only if `nodejs-lts` cannot be installed. To skip the index refresh, use `curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-nodejs-termux.sh | bash -s -- --skip-update`. No root privileges or desktop Linux package manager are required.

## // Quick start

**1. Clone the repository**

~~~~bash
git clone https://github.com/flashhez777/linux-tools.git
cd linux-tools
~~~~

**2. Make the installer executable**

~~~~bash
chmod +x install-discord-phoenix-sunbird-kali.sh
~~~~

**3. Run it as your normal desktop user**

~~~~bash
./install-discord-phoenix-sunbird-kali.sh
~~~~

Do **not** run the script with <code>sudo</code>. It installs applications into the user's home directory and requests elevated privileges only when APT dependencies need to be installed.

### Mr. Robot / Elliot desktop setup

This installer configures an **existing Kali Linux installation** from the desktop session you are currently using. It supports both XFCE and MATE; it does not reinstall Kali, remove a desktop environment, or change the default login session when running its XFCE path.

~~~~bash
chmod +x flash-mrrobot-kali.sh
./flash-mrrobot-kali.sh
~~~~

On **XFCE**, the installer installs/uses XFCE Terminal and configures Hack Regular 12, #AAAAAA foreground and palette, a #000000 background, and no scrollbar. It detects Kali Undercover by reading the active XFCE GTK, icon, and window-manager theme names. When the Windows 10 Undercover theme is active, it preserves the Undercover GTK theme, Windows icons, window borders, panel profile, and desktop icons, while applying the bundled FLASH dark-teal wallpaper. It does not run <code>kali-undercover</code>, because that command toggles the mode rather than reporting its state. It also does not install MATE or change the login-session default in this path.

When Undercover is not active, the XFCE path may apply the downloaded Mr. Robot GTK theme, icon pack, window theme, and wallpaper where compatible theme/property names are available. On **MATE**, it retains the existing MATE Terminal and MATE theme configuration. Both paths create <code>Desktop/payloads</code> and <code>Desktop/wordlists</code>. The default wallpaper is stored in <code>assets/elliot-mr-robot-wallpaper.svg</code> in this repository and is downloaded directly from the project, without relying on the old third-party wallpaper page. The RaveH2O icon-pack download remains best-effort.

The first run saves the relevant MATE or XFCE configuration under <code>~/.local/share/flash-mrrobot-kali/original-state</code>. XFCE backup includes its theme, window-manager, desktop wallpaper, and terminal configuration. Restore the saved settings with:

~~~~bash
./flash-mrrobot-kali.sh restore
~~~~

Run the installer from a terminal inside your logged-in graphical session as your normal user, not as root. Kali Undercover is an XFCE feature; use an XFCE session to retain its Windows 10 appearance. After a restore, log out and back in so XFCE reloads the restored configuration.

When installation completes, open **Sunbird** from the application menu or the <code>Sunbird.desktop</code> shortcut on your Desktop.

## // Audio drivers & speaker enhancement

The FLASH Audio Enhancement installer provides a **Linux-native** setup for audio hardware on Kali and Debian-family systems. Linux kernel drivers remain responsible for the actual hardware; the installer adds common ALSA utilities/UCM profiles and checks firmware packages against the detected PCI audio controller. Intel audio devices trigger checks for `firmware-sof-signed` and `firmware-intel-sound`; PCI Realtek audio devices trigger a check for `firmware-realtek`.

When PipeWire is already active in the current desktop session, the installer also installs EasyEffects and adds the FLASH 10-band **Laptop Speaker Clarity** output preset. It does not force a PulseAudio-to-PipeWire migration, restart the sound server, reset mixer values, blacklist drivers, or overwrite audio configuration. PulseAudio-only sessions are left as they are.

For the separate **Dummy Output** problem, <code>flash-kali-audio-repair.sh</code> detects whether the current desktop is using PipeWire or native PulseAudio, installs the matching audio packages and ALSA/UCM profiles, checks Intel SOF firmware when Intel PCI audio hardware is detected, restores kernel driver probing, restarts only that user's detected audio services, and verifies whether a real output sink returns. It does not remove <code>pipewire-pulse</code>, remove either sound server, switch stacks, reset mixer levels, or force an Intel boot override on every machine. If ALSA still has no hardware card and the Intel AVS call-trace evidence is present, it invokes the dedicated, reversible <code>flash-kali-intel-avs-audio-fix.sh</code>. Use that script's <code>--rollback</code> option to undo only the GRUB/modprobe changes. The general repair must run as the normal logged-in desktop user, not with <code>sudo</code>. Without the matching AVS evidence it reports the remaining kernel/firmware/BIOS/VM issue instead of pretending that a userspace reinstall fixed it.

The separate <code>flash-kali-intel-avs-audio-fix.sh</code> targets Intel systems where the kernel log shows the Intel AVS probe path (<code>snd_soc_avs</code> / <code>avs_pci_probe</code>) but ALSA registers no card. It installs <code>firmware-intel-sound</code> and <code>firmware-sof-signed</code> when available, checks the kernel's <code>snd_intel_dspcfg.dsp_driver</code> parameter, and applies a reversible workaround: blacklist <code>snd_soc_avs</code> through modprobe and the kernel command line, then select legacy HDA (<code>dsp_driver=1</code>). It rebuilds initramfs and GRUB, preserves the original backups across repair reruns, and provides rollback. This fallback may restore speakers/headphones but can disable digital-microphone capture or DSP features; a reboot and hardware test are required. The supplied diagnostic excerpt does not contain the exact PCI audio device ID, so the script gates on a real Intel PCI audio controller rather than a hard-coded model.

Apply the reversible Intel fallback from the logged-in desktop as the normal user (not <code>sudo</code>):

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

After reboot, check <code>aplay -l</code> and <code>cat /proc/asound/cards</code>. To restore the original GRUB and modprobe configuration, run:

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-intel-avs-audio-fix.sh -o "$tmp" && bash "$tmp" --rollback; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

### FLASH Audio Control Center and enhancement profiles

The audio repair installer installs the shared <code>flash-audio-control-center</code> launcher and Python CLI; the graphical window additionally requires Python Tkinter. On PipeWire systems, the general repair automatically installs the available EasyEffects package, generates the FLASH Dynamic preset, applies it immediately when the user session is available, and saves it for the next desktop login. The general <code>flash-kali-audio-repair.sh</code> installer is the normal cross-vendor route for Intel, AMD, Realtek, USB and HDMI audio. When ALSA still has no hardware card, Intel PCI audio is present, and the kernel log contains the Intel AVS probe symbols together with a kernel call trace, the general installer downloads and validates the dedicated AVS repair and applies its reversible legacy-HDA boot fallback. It does not apply that Intel-specific workaround to other vendors, systems with a working ALSA card, or systems without the AVS failure evidence. The standalone <code>flash-kali-intel-avs-audio-fix.sh</code> remains available for targeted diagnosis, manual application and rollback. Neither route removes or migrates the active sound server.

Launch the panel from the application menu or run:

~~~~bash
flash-audio-control-center
~~~~

**Audio routing:** inspect available output sinks, select the default output, set volume, and mute/unmute. The Dolby section reports only formats exposed by the active endpoint/ALSA ELD metadata; it does not guess capabilities from a device brand or model.

**FLASH Soft:** conservative EQ, gentle upward compression and peak limiting for everyday playback.

**FLASH Dynamic — loudness leveling:** downward compression reduces loud peaks, restrained makeup gain raises average loudness, EQ output headroom reduces clipping risk, and a final true-peak limiter constrains peaks. The profile-intensity slider scales EQ and compression strength from 0–100; at zero, compressor ratios and makeup gain are neutral while the final peak ceiling remains. This is a Linux-native dynamics chain, not Microsoft's Windows Audio Processing Object and not a calibrated loudspeaker correction.

**FLASH Night:** stronger dynamic-range reduction with restrained high frequencies for lower-volume listening. **FLASH Voice:** low-frequency cleanup and midrange/presence emphasis for speech and dialogue. **FLASH Bass:** a modest low-frequency shelf with headroom and peak limiting. **FLASH Cinema:** a restrained movie-oriented tonal curve and mild downward compression.

All six profiles are applied in the logged-in user session through EasyEffects on PipeWire. The repair installer automatically installs EasyEffects and available LSP plugins when PipeWire is detected, writes the default **FLASH Dynamic 65%** preset into the current user's EasyEffects preset directory, applies it immediately when PipeWire responds, and saves a per-user login entry. Generated presets use a collision-safe filename and do not overwrite existing user presets. Native PulseAudio is preserved; EasyEffects processing is not installed or forced onto that stack.

**PipeWire latency tuning:** the repair installer writes a FLASH-owned user drop-in with a conservative **Balanced** quantum of 512 frames (approximately 10.7 ms at 48 kHz), with a larger 1024-frame default on systems with two or fewer logical CPUs. The selectable **Low-latency** tier uses 128 frames (approximately 2.7 ms at 48 kHz) and can increase CPU use or cause xruns on busy hardware; **Powersave** uses 1024 frames (approximately 21.3 ms at 48 kHz) with a 1024-frame minimum so the adaptive tuner preserves the larger buffer. PipeWire scales quantum values when the sample rate changes, and FLASH does not force the sample rate. The values follow PipeWire's documented <code>default.clock.quantum</code>, <code>default.clock.min-quantum</code> and <code>default.clock.max-quantum</code> properties. [PipeWire configuration reference](https://docs.pipewire.org/page_man_pipewire_conf_5.html).

Apply a latency tier or restore the original user configuration:

~~~~bash
flash-audio-control-center --latency-profile balanced
flash-audio-control-center --latency-profile low-latency
flash-audio-control-center --latency-profile powersave
flash-audio-control-center --restore-latency
~~~~

Applying a tier stops the adaptive tuner first, restarts the current user's PipeWire service so the drop-in takes effect, then re-enables the tuner with the new limits. The restore action restores the first pre-FLASH configuration backup, removes only the FLASH-owned drop-in if there was no previous file, and disables adaptive tuning until a tier is applied again. The repair installer also installs the `flash-audio-latency-tuner` CLI and starts the XRUN-aware `flash-audio-latency-tuner.service` automatically on PipeWire systems.

**Automatic audio recovery:** installation enables <code>flash-audio-recovery.service</code> in the current user's systemd manager. It checks the detected sound server every 20 seconds and restarts only that stack's installed user units after three consecutive failed checks, with a cooldown between recovery attempts. A live audio server with no hardware sink is reported rather than repeatedly restarted; ALSA/driver/firmware failures need the kernel-level diagnostics above. Inspect it with:

~~~~bash
systemctl --user status flash-audio-recovery.service
journalctl --user -u flash-audio-recovery.service -f
~~~~

Disable or re-enable the recovery monitor without removing the audio repair:

~~~~bash
systemctl --user disable --now flash-audio-recovery.service
systemctl --user enable --now flash-audio-recovery.service
~~~~

This is a user-session watchdog, not a root daemon. It does not run PipeWire, PulseAudio or EasyEffects as root, and it does not switch between sound servers. The installer recreates the FLASH launcher using a validated multiline shell wrapper, replacing older malformed wrappers that may contain a literal '\n' in their interpreter line.

**Virtual surround (HRTF):** the panel can optionally create a PipeWire 5.1-PCM-to-binaural-stereo virtual sink using the system SOFA HRTF data. It spatializes front/centre/rear channels and low-passes the LFE channel into the stereo mix. Enable it from the panel; this requires PipeWire's SOFA filter support and a suitable 5.1 PCM source, and restarts the current user's PipeWire service. Ordinary stereo content is not automatically converted into discrete 5.1.

**Dolby passthrough:** the panel displays advertised Dolby Digital (AC-3), Dolby Digital Plus (E-AC-3) or TrueHD formats when the active sink/EDID metadata exposes them. For passthrough, connect a compatible HDMI/S/PDIF receiver or soundbar, choose its advertised digital profile in the mixer, and enable the matching bitstream option in a compatible player. Encoded passthrough bypasses EasyEffects, EQ, loudness leveling and HRTF processing. Turn passthrough off and output decoded PCM when you want software enhancements.

**Dolby Access limitation:** Dolby Access is a Windows 10/11 and Xbox application. This Linux implementation does not bundle Dolby binaries, provide licensed Dolby Atmos decoding, or claim Dolby certification. AC-3/E-AC-3 support does not by itself prove Atmos support; Atmos requires the content, app, transport and receiving device to support the corresponding Atmos path. See [Dolby Access platform information](https://www.dolby.com/experience/headphones/xbox-wireless-headset/) and the [PipeWire SOFA filter documentation](https://docs.pipewire.org/devel/page_module_filter_chain.html).

**Login persistence:** the GUI has an opt-in **Apply selected profile automatically at desktop login** setting. It writes one FLASH-owned XDG autostart entry under the current user's configuration directory; it does not install a root audio daemon, run PipeWire as root, or replace unrelated autostart entries. The currently saved profile and intensity are loaded back into the GUI. Disable the checkbox to remove only that FLASH-owned entry.

Apply a profile from a terminal in the logged-in desktop session:

~~~~bash
flash-audio-control-center --apply-profile dynamic --intensity 70
flash-audio-control-center --apply-profile night --intensity 75
flash-audio-control-center --apply-profile voice --intensity 65
~~~~

**Persistent kernel/firmware recovery:** the general repair runs <code>depmod -a</code> for each installed <code>/lib/modules/*</code> tree, asks the kernel module alias database to probe the detected PCI/USB audio devices, and waits for udev. If it newly installs Intel SOF/Intel sound firmware, it updates existing initramfs images with <code>update-initramfs -u -k all</code> so the firmware is available during subsequent boots. The Intel AVS-to-HDA workaround remains a separate, reversible boot-time configuration change and is applied only when Intel PCI audio is present, ALSA has no hardware card, and the AVS probe trace plus kernel warning/call trace is observed. Reboot is required for this fallback. These are persistent supported driver/firmware configuration steps, not an arbitrary kernel patch or a guarantee that every hardware defect can be repaired in software.

**Rollback and scope:** the Intel AVS script's <code>--rollback</code> restores the original GRUB and modprobe configuration. It does not uninstall EasyEffects, the control panel or optional packages. The general audio repair preserves the detected audio server; its AVS fallback is conditional on Intel hardware, no ALSA card, and the AVS probe call trace. Root access is confined to APT/firmware, module-index maintenance, initramfs regeneration, driver probing and the validated AVS boot workaround. PipeWire/EasyEffects processing remains in the normal desktop user's session.

Repair the audio stack:

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-audio-repair.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

Print diagnostics without installing packages or restarting services:

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-audio-repair.sh -o "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

Install from a terminal as your normal desktop user (do not run with `sudo`):

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh -o "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

Run a hardware and audio-stack report without installing anything:

~~~~bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-audio-enhancement-kali.sh -o "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
~~~~

After installation on PipeWire, open EasyEffects → Output → Presets and select **FLASH Laptop Speaker Clarity**. The preset is a conservative equalizer starting point, not a calibrated profile for every speaker.

**Dolby / Windows driver limitation:** Windows Dolby Audio components are commonly OEM-specific and may include proprietary Windows Audio Processing Objects (APOs). They are not Linux kernel drivers and cannot be installed on Kali as Windows driver packages. This utility provides Linux firmware and audio EQ; it does not install genuine Dolby software, Dolby Atmos licensing, or a proprietary OEM DSP chain.

## // Windows game compatibility & HID hardware for Kali

FLASH Windows Gaming Compatibility creates a Linux-native Wine environment for supported Windows games. It installs available Wine/Winetricks, Vulkan/Mesa, SDL/HIDAPI, Steam device rules, controller diagnostics and optional GameMode/MangoHud/Gamescope tooling. It creates a private 64-bit Wine prefix and configures DXVK/VKD3D where the required tools and downloads are available.

Install as your normal desktop user (not with `sudo`):

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows-gaming-kali.sh \
  -o /tmp/install-flash-windows-gaming-kali.sh &&
bash -n /tmp/install-flash-windows-gaming-kali.sh &&
bash /tmp/install-flash-windows-gaming-kali.sh
```

**Controller/HID support:** the hardware report covers USB and Bluetooth devices, kernel input nodes, HID raw nodes, relevant loaded modules and SDL-visible controllers. The intended Linux-native stack includes generic USB HID, Xbox-style, PlayStation, Nintendo, keyboard/mouse, joystick and many wheel/HOTAS devices where the active kernel and firmware provide drivers. SDL/Steam Input add standardized mappings and per-game remapping. Check devices with `flash-windows-gaming-kali controllers` or `flash-windows-gaming-kali --json controllers`. The report is metadata-only and never records keystrokes or button presses.

**Launch with per-game performance tools:**

```bash
flash-windows-gaming-kali init --prefix my-game
flash-windows-gaming-kali run --prefix my-game --performance --mangohud --gamescope -- \
  "$HOME/Games/My Game/game.exe"
```

The `--performance`, `--mangohud`, `--gamescope` and `--fps-limit` options are per-launch. The installer does not force GPU clocks, disable thermal controls, modify kernel scheduling, change BIOS settings, grant broad input-device permissions or build third-party kernel modules. See [the full gaming and hardware guide](docs/FLASH-WINDOWS-GAMING-KALI.md) for prefix management, Steam/Proton setup, supported peripherals and limitations.

**Kernel and driver limitation:** Wine/Proton provide Windows user-mode API compatibility; they do not emulate/boot the Windows NT kernel or load arbitrary Windows `.sys` drivers. Kernel-mode anti-cheat and vendor-only Windows hardware features are not generally available. Hardware compatibility depends on Linux kernel drivers, firmware, udev, SDL/HIDAPI and the specific game. This is not a claim of universal Windows 11 hardware parity.

---

## // Windows 11-inspired gaming compatibility UI

FLASH Windows Gaming has a Windows 11-inspired Linux desktop control center for game launch, Wine prefixes, controller/HID diagnostics, engine guidance, DirectX 12 Agility SDK inspection and update controls. It does not replace Kali's desktop shell or emulate Windows NT.

The UI includes engine-oriented graphics guidance for Unreal, Unity, Godot, CRYENGINE, Source/Source 2, id Tech, GameMaker, RPG Maker, Ren'Py, Frostbite, Creation Engine, MonoGame/XNA, Electron and custom engines. Profiles explain probable Direct3D/Vulkan translation paths, not guaranteed compatibility for every game.

DirectX Agility SDK: as checked December 24, 2026, latest retail package is 1.621.0 (D3D12SDKVersion 621), with preview 1.722.1-preview. FLASH detects app-local D3D12Core.dll and can download the official NuGet developer package as a reference. It does not install Microsoft's Windows D3D12Core runtime into Wine. VKD3D-Proton is a separate D3D12 implementation, not full Agility SDK support.

Auto-update: a weekly user-level systemd timer checks an immutable Git commit, downloads only FLASH core/UI files, validates identity markers and Python syntax, and keeps backups. APT, Steam/Proton and game components continue to use their own update channels. Run flash-windows-gaming-kali update --apply for a manual update.

See docs/FLASH-WINDOWS-GAMING-KALI.md for compatibility limits and operations.

---

## // Intel UHD graphics & 3D acceleration

The FLASH Intel Graphics installer sets up the **Linux-native Intel graphics stack** for Intel UHD and other Intel GPUs. Linux supplies the in-kernel `i915` or `xe` driver; the installer adds Intel graphics firmware where available, Mesa OpenGL/3D support, Mesa Vulkan, and VA-API video acceleration packages.

Run it as your normal desktop user (not with `sudo`):

```bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-graphics-kali.sh -o "$tmp" && bash -n "$tmp" && bash "$tmp"; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
```

Run hardware and acceleration diagnostics without installing anything:

```bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-graphics-kali.sh -o "$tmp" && bash -n "$tmp" && bash "$tmp" --diagnose; flash_exit_code=$?; rm -f -- "$tmp"; exit "$flash_exit_code"
```

**Important hardware limitation:** Intel UHD is an integrated GPU and uses shared system memory. Installing drivers enables the capabilities supported by the actual GPU, but it cannot turn the iGPU into a physically dedicated GPU or create a missing PCI device. Many Intel iGPUs are correctly identified as a **VGA compatible controller**, not a **3D controller**. The script does not install NVIDIA packages, alter BIOS/UEFI or bootloader settings, force a kernel-module reload, restart the desktop, or reboot automatically.

## // NVIDIA PhysX SDK for Kali Linux

The FLASH PhysX installer downloads and builds the native **NVIDIA PhysX SDK 5.13.0** for your current user. Its CPU backend works across NVIDIA, AMD and Intel systems, including laptops using only integrated graphics. It inventories PCI display devices and reports their bound kernel drivers. Optional CUDA GPU PhysX is a separate NVIDIA-only backend: it requires an x86_64 NVIDIA GPU with compute capability 7.0 or newer, CUDA Toolkit 12.8+, and a driver reporting CUDA 12.8 compatibility. AMD and Intel GPUs (including Radeon and UHD/Iris Xe iGPUs) are detected, but PhysX simulation uses the CPU on those systems.

Run as your normal desktop user (not with `sudo`):

```bash
tmp="$(mktemp)" &&
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-physx-kali.sh -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp"
result=$?
rm -f -- "$tmp"
exit "$result"
```

Use `--diagnose` for a read-only NVIDIA/AMD/Intel GPU inventory and CUDA report, `--gpu on` to require NVIDIA CUDA GPU build support, or `--cpu-only` to skip CUDA. The installer uses a pinned upstream source tag, installs under `~/.local/opt/flash-physx/current`, writes a shell environment file at `~/.config/flash-physx/env.sh`, and verifies the headers/core libraries before activating the installation. Source the environment file with `source ~/.config/flash-physx/env.sh` before building an application.

This is a physics SDK for programs and engines, not a graphics driver or system-wide GPU acceleration toggle. PhysX 5.13.0 does not expose a generic Vulkan GPU solver, so installation cannot move AMD/Intel physics workloads onto their GPUs. GPU simulation on supported NVIDIA hardware must also be enabled by the application using the PhysX CUDA context manager and scene flags. The installer does not install/replace NVIDIA drivers, alter kernel modules, clocks or boot settings, or reboot automatically. See [PHYSX-KALI.md](PHYSX-KALI.md) for detailed requirements, diagnostics, CMake integration, and uninstall behavior.

## // Intel display color tuning

The FLASH Intel Color Tuner changes the display pipeline's per-CRTC RGB gamma lookup table. It offers brightness offset, contrast, gamma, and independent red/green/blue gain controls. Settings are saved in the user's configuration directory and automatically reapplied at login in X11 sessions. Run it as your normal desktop user; do not start the installer with `sudo`.

### GUI launch, repair, and diagnostics

Start the installer from a terminal inside the logged-in desktop session, as the normal desktop user. Do not prefix it with `sudo`; FLASH requests elevation only for the fixed system operations that need it. The launcher can recover the invoking desktop user when an install is started through `sudo`, but normal-user installation avoids losing the display-session environment.

**First installation or repair from the current repository version:**

~~~bash
tmp="$(mktemp)" || exit 1
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-color.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
result=$?
rm -f -- "$tmp"
exit "$result"
~~~

**After the launcher is installed:**

~~~bash
~/.local/bin/flash-intel-color.sh repair
~/.local/bin/flash-intel-color.sh doctor
~/.local/bin/flash-intel-color.sh ui
~~~

`repair` refreshes the UI and backend modules, rebuilds the display helpers and verifies GUI startup. `doctor` checks the Python/Tk interpreter, desktop display, backend imports, window mapping and all ten main pages.

FLASH selects an interpreter that can actually import Tkinter, preferring `/usr/bin/python3` so it uses the distro-managed `python3-tk` runtime instead of an unrelated pyenv/Conda interpreter. Tkinter needs an X11/XWayland `DISPLAY`; a Wayland session without XWayland cannot host this Tk interface.

The launcher records Python selection, display-session presence, Tk initialization and the complete startup traceback in the private `~/.local/state/flash-intel-color/startup.log` (or `$XDG_STATE_HOME/flash-intel-color/startup.log`). Read it with:

~~~bash
tail -n 120 "$HOME/.local/state/flash-intel-color/startup.log"
~~~

During installation, FLASH performs a real Tk window-mapping smoke test against the active display, or under Xvfb when no display is inherited. It dispatches the Tk event loop and builds all ten top-level pages. Test mode suppresses delayed display-profile restoration so testing never changes hardware settings. GitHub Actions performs the same GUI smoke test in addition to Python compilation and the unit/contract tests.

**Automatic reboot restoration:** accepted per-output resolution/refresh/custom timing, rotation, X/Y transform and allowlisted connector settings are stored under `~/.config/flash-intel-color/`. At X11 desktop login, FLASH waits for XRandR to become available, restores display modes and connector signalling first, then the global and per-output gamma/color profiles, then saved hue/saturation/white-point CTM adjustments. A restore log is written to `~/.local/state/flash-intel-color/restore-last.log` (or `$XDG_STATE_HOME/flash-intel-color/restore-last.log`).

Intel i915/Xe frequency limits and physical panel backlight values are saved in a private `hardware-settings.json` profile. The installer enables the root-owned `flash-intel-hardware-restore@USER.service`; it starts after kernel module loading, udev settle and the display manager, matches the GPU by PCI address (not unstable `card0` numbering), retries hardware discovery for a bounded period, validates the user-owned profile and writes only the documented bounded driver/backlight sysfs controls. Inspect boot restoration with:

```bash
systemctl status "flash-intel-hardware-restore@$(id -un).service"
journalctl -u "flash-intel-hardware-restore@$(id -un).service" -b --no-pager
cat "${XDG_STATE_HOME:-$HOME/.local/state}/flash-intel-color/restore-last.log"
```

Use `~/.local/bin/flash-intel-color.sh autostart enable` to enable both restore paths, or `autostart disable` to disable them while keeping saved profiles. ICC profile assignments are retained by colord; MPV and gaming profiles remain in their respective application configuration files; compatible monitors retain DDC/CI values in monitor firmware. Wayland display modes and system-wide color management remain compositor-owned; FLASH does not force XRandR or direct KMS changes over a Wayland compositor.

Download to a temporary file, validate its Bash syntax, then install:

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-color.sh -o "$tmp" && bash -n "$tmp" && bash "$tmp" install
```

Example adjustments after installation:

```bash
~/.local/bin/flash-intel-color.sh set --brightness 4 --contrast 108 --gamma 1.05
~/.local/bin/flash-intel-color.sh set --red 105 --green 100 --blue 94
~/.local/bin/flash-intel-color.sh status
~/.local/bin/flash-intel-color.sh reset
```


### FLASH NVIDIA Driver Integration (real NVIDIA hardware only)

FLASH pins the upstream `nvdriver/nvdriver` MIT-licensed clean-room Rust Linux kernel driver as a submodule at commit `8e6115c3e55b41fd3e98ca43b0080c30c4d20ca0`. The complete upstream source, documentation and licence notices are available at `drivers/nvdriver` after submodule initialization. This avoids copying hundreds of megabytes of upstream analysis, capture and report artifacts into the main FLASH Git history.

Initialize the source and inspect the machine:

```bash
git submodule update --init --recursive drivers/nvdriver
./flash-nvidia-driver.sh status
```

FLASH's own manager exposes source initialization, offline validation, build and staging:

```bash
./flash-nvidia-driver.sh init
./flash-nvidia-driver.sh check
./flash-nvidia-driver.sh build
./flash-nvidia-driver.sh stage --stage-dir "$HOME/nvdriver-stage"
```

The build produces kernel modules for real NVIDIA hardware; the stage command writes only to the selected non-system directory. The wrapper does not load or install modules, unload the stock NVIDIA driver, alter Secure Boot, change boot policy, or enable tuning services. This is separate from the iGPU control panel, which continues to use Intel `i915`/`xe` or AMD `amdgpu` and Mesa. A laptop with no visible NVIDIA PCI device can inspect and compile the source, but it cannot runtime-test an NVIDIA driver. See [the FLASH driver integration guide](drivers/README.md), the [upstream nvdriver source](https://github.com/nvdriver/nvdriver), its [GPU support matrix](https://github.com/nvdriver/nvdriver/blob/master/docs/GPU_SUPPORT_MATRIX.md), and its [MIT licence](https://github.com/nvdriver/nvdriver/blob/master/LICENSE).

The upstream support matrix distinguishes live physical-silicon testing from offline/emulated support. Building the module does not prove that a given NVIDIA card, display path, suspend/resume cycle or CUDA workload is supported. A live replacement install requires a separate hardware-specific recovery plan.

### FLASH NVIDIA Control Panel (iGPU Edition)

The installer creates an executable **FLASH Graphics Control Center** shortcut and a second Desktop/application-menu shortcut named **NVIDIA Control Panel**. Both launch the same FLASH iGPU control panel through <code>~/.local/bin/flash-intel-color.sh ui</code>. The NVIDIA-named shortcut is a compatibility name for the requested interface; its desktop-entry comment and in-app notice explicitly state that it is not NVIDIA software or an NVIDIA kernel driver. The panel uses the laptop's existing Linux <code>i915</code>, <code>xe</code> or <code>amdgpu</code> kernel driver and Mesa userspace drivers. It does not create an NVIDIA GPU or replace vendor kernel drivers.

Install the iGPU control panel on Kali/Debian-family laptops:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-igpu-control-panel.sh | bash
```

Vendor-specific extras are hardware-gated: Intel firmware/telemetry/media packages are considered only when an Intel PCI display controller is detected, and <code>firmware-amd-graphics</code> is considered only when an AMD PCI display controller is detected. Packages are installed only when an APT candidate is available; missing candidates produce a warning instead of changing repository configuration. The shared UI uses the existing cross-vendor GPU backend and does not require a separate NVIDIA dGPU. The launcher downloads and validates the UI, Intel kernel backend, colour-matrix maths, DDC/CI, EDID/colord, GPU memory and Mesa gaming-profile backends plus the XRandR CTM helper over HTTPS. It also installs a fixed, root-owned helper at <code>/usr/libexec/flash-intel-kernel-control</code>; this requires authorization during installation. The GUI checks helper ownership and permissions before requesting an individual privileged operation. The helper now includes a read-only hardware/OS inventory command covering DMI/firmware, CPU, memory, PCI, USB, block devices, loaded kernel modules and failed systemd units. Inventory commands are fixed and allowlisted, output identifiers are redacted, and the GUI remains unprivileged. Uninstall removes only FLASH-created launchers, installed application files and this exact helper. Run the installer as your normal desktop user, not as root.

The navy desktop combines feature categories found in **NVIDIA Control Panel / NVIDIA App**, **AMD Software: Adrenalin Edition**, **Intel Graphics Software** and **Intel Graphics Command Center**. Its pages are Home, Graphics, GPU Control, Display, Video, Performance, System, Support and Preferences. Display contains General, Color, Information and Global Settings tabs. FLASH provides Linux equivalents where the active GPU driver, kernel, display server and monitor expose the underlying interface; it is not a binary or feature-for-feature clone of those Windows products. See the [NVIDIA-to-Intel Linux feature parity research](docs/intel-graphics-nvidia-feature-parity.md) for a feature-by-feature capability matrix and source references.

The Home page reports every supported PCI display adapter. When exactly one adapter is enumerated, it states that **only one PCI display adapter is visible to Linux**; this is deliberately not treated as proof of the silicon's integrated/discrete classification, since firmware can hide devices. The control panel targets laptops using Intel and AMD integrated graphics, including single-GPU systems that have no separate dGPU. It remains able to inspect other supported PCI graphics devices when present.

The iGPU control panel is a userspace manager, not a replacement driver. Intel Xe frequency requests are bounded and the kernel's PCODE/firmware and thermal controls still decide actual clocks. AMD DPM and hwmon controls are shown only when <code>amdgpu</code> publishes them. On AMD APUs, the documented <code>power1_average</code>/<code>power1_input</code> values may represent SoC power including the CPU, not GPU-only power. [Linux Xe frequency documentation](https://www.kernel.org/doc/html/latest/gpu/xe/xe_gt_freq.html) · [Linux AMDGPU thermal and power interfaces](https://docs.kernel.org/gpu/amdgpu/thermal.html) · [Mesa driver platforms](https://docs.mesa3d.org/systems.html) · [Mesa DRI_PRIME environment variables](https://docs.mesa3d.org/envvars.html).

**Cross-vendor GPU control:** The GPU Control page identifies NVIDIA, AMD and Intel PCI display adapters, associates NVIDIA telemetry with its PCI device, and displays live temperature/load/memory/clock/power/fan data only where the driver exports it. NVIDIA settings include PowerMizer when <code>nvidia-settings</code> reports a usable <code>GPUPowerMizerMode</code> attribute and board power-limit adjustment only when <code>nvidia-smi</code> returns a valid current/minimum/maximum range; the power-limit write uses the fixed root-owned helper, is read back and rolled back if the driver does not retain it. AMD controls include the documented <code>amdgpu</code> DPM policy (<code>auto</code>, <code>low</code>, <code>high</code>) and hwmon power cap only when the active driver exports a complete range; both are bounded, use the fixed root-owned helper and verify read-back. Intel Xe frequency requests are available on both GPU Control and Performance through the documented per-GT <code>freq0</code> interface. i915 min/max/boost controls are available only when the running kernel exports writable <code>gt_min_freq_mhz</code>, <code>gt_max_freq_mhz</code> and optional <code>gt_boost_freq_mhz</code> attributes with valid RPn/RP0 bounds. Both drivers expose bounded Automatic and Performance requests plus an in-session Revert Last action; kernel/firmware, workload and thermal policy still decide actual clocks. Fan curves, voltage offsets, firmware settings and undocumented clock registers are not fabricated or written. DLSS/DLAA/Reflex/RTX HDR/RTX Video and NVIDIA capture/filter features remain driver-, RTX-hardware-, API- or game-integrated. MangoHud and OBS provide Linux overlay/capture workflows, not a feature-equivalent ShadowPlay/Freestyle clone.

**GPU driver and PCIe diagnostics:** GPU Control also reports PCIe current/maximum speed and link width, revision/subsystem IDs, NUMA/local CPU placement, IOMMU group and runtime power-management status/counters where sysfs exports them. Optional NVIDIA utility failures are isolated so an absent `nvidia-smi` does not hide Intel/AMD devices, and non-NVIDIA systems do not invoke NVIDIA tools. The i915/xe driver inspector remains read-only for module parameters, debugfs and configfs; writable min/max frequency controls are a separate narrowly-scoped sysfs feature.

**3D and gaming profiles:** The Graphics page supports named per-application profiles. A profile can select the default GPU or a secondary Mesa GPU via <code>DRI_PRIME</code> when hybrid graphics are detected; enable/disable Mesa's disk shader cache and set its maximum cache size; optionally enable Mesa's experimental <code>mesa_glthread</code>; request GameMode through <code>gamemoderun</code>; choose Mesa's documented Vulkan WSI presentation mode; and enable per-game vkBasalt CAS, DLS, FXAA or SMAA post-processing using a private generated config. MangoHud overlay fields include FPS, frame timing, CPU/GPU statistics, temperatures, clocks, power, memory, battery, process I/O, present mode and throttling indicators where the hardware exports them. MangoHud profiles can set an FPS limit, a Vulkan present/VSync mode and an OpenGL VSync interval. Profiles wrap games with **Gamescope FSR 1 spatial upscaling** or **Gamescope NIS** and expose Gamescope scaler modes: automatic, integer, fit, fill and stretch. The wrapper uses the detected desktop output resolution and validated render-scale/sharpness settings. OBS Studio can be launched as an external recording/streaming integration; capture and encoder setup remain in OBS. GameMode's documented CPU/process optimizations are not an Intel GPU overclock, vkBasalt is Vulkan-only, and Mesa WSI is Vulkan-only. Gamescope is installed only when an APT candidate exists in the configured repositories. **DLSS, native FSR (including temporal/ML variants) and XeSS** remain game-integrated; FLASH does not pretend an environment variable or root permission can activate them. Their actual activation remains inside each compatible game's renderer/settings. NVIDIA DLSS requires supported GeForce RTX hardware; XeSS availability depends on the game's API path, implementation and GPU compatibility; AMD's ML-based FSR feature set has generation-specific hardware requirements. Gamescope's FSR filter is FSR 1 and is not equivalent to newer FSR versions. Launches use validated executable paths, argument arrays and a child-process environment; they do not modify system-wide driver files.
**GPU memory and DedicatedSegmentSize:** The Performance page reports VRAM and GTT totals/usage only when the kernel exports those counters, and reports explicit **Graphics Stolen Memory** ranges if the kernel publishes them in <code>/proc/iomem</code>. It distinguishes these values from each other. Intel's historical <code>DedicatedSegmentSize</code> is a Windows graphics-driver compatibility/reporting value; it changes the memory amount reported to WDDM applications and does not create physical VRAM. Linux does not expose this as a supported writable hardware control. Actual DVMT/stolen-memory reservation is configured by system firmware during boot, so FLASH reports it only when the running kernel exposes it and does not provide a fake runtime slider.


**Color pipeline and white point:** On X11, the Color page probes the selected output for a writable RandR <code>CTM</code> property. If present, FLASH enables Hue (-180° to +180°), Saturation (0–200%) and white-point temperature (2500–10000 K); slider changes are debounced and applied live. The CTM state and selected values are restored on X11 login only when the current transform still matches FLASH's saved baseline or previous applied value; if another application changed the CTM, FLASH leaves it untouched. The Display page's neutral/D65 baseline action resets software gamma/RGB gains, Hue and Saturation to neutral and white point to 6500 K; it is not a measured sRGB calibration. Temperature uses a Bradford chromatic-adaptation matrix in linear RGB; hue and saturation use a separate YIQ chroma transform. These are real display-pipeline CTM transforms, not gamma-slider or MPV-only approximations. The selected display's existing CTM is preserved as the baseline, checked for outside changes, and restored on reset. Cloned outputs sharing one CRTC are rejected. Controls remain unavailable if the driver/X server does not expose a writable CTM. Wayland color transforms remain compositor-managed.

The Color page also includes brightness, contrast, gamma and independent RGB gains through the gamma LUT, quick presets, and saved color profiles. Gamma-LUT profiles are scoped to the selected output: a dedicated XRandR helper identifies its CRTC, refuses shared/cloned CRTCs, and saves each monitor's settings separately for login restoration. The global CLI behavior remains available when no output is specified. Color transforms and LUT values are still limited by the active display server and hardware.

**HDR sink capability and HDR10+ signalling:** The Display → HDR page scans every connected DRM connector and parses valid CTA EDID extensions. It reports the sink's static HDR metadata block, PQ/SMPTE ST 2084 (HDR10), HLG and HDR10+ vendor/dynamic-metadata signalling separately. These are advertised sink capabilities, not proof that HDR is currently active. The Linux DRM <code>HDR_OUTPUT_METADATA</code> connector property is a userspace metadata transport used by the compositor/display server; it is not a universal switch for forcing HDR. The compositor must negotiate the output mode, compose SDR/HDR layers, tone-map as needed and submit metadata. HDR10+ requires a compatible source, dynamic metadata path, compositor/driver, link and sink; the standard static <code>HDR_OUTPUT_METADATA</code> property alone does not provide generic HDR10+ passthrough. MPV profiles offer Wayland color-space hint modes for compatible output paths, but those settings are playback-scoped and are not an HDR10+ enable switch. HDR controls are therefore reported per monitor and per driver rather than advertised as universally available across all Intel UHD generations.

**Virtual displays:** Display → Virtual Displays uses the optional EVDI DRM kernel module when available. The installer checks for <code>evdi-dkms</code>, DKMS and headers matching the running kernel; unavailable packages, custom kernels without matching headers, DKMS build errors and Secure Boot signing requirements are reported rather than bypassed. The UI can create 1–8 EVDI virtual DRM devices and persist <code>initial_device_count</code> through FLASH-owned files in <code>/etc/modprobe.d/</code> and <code>/etc/modules-load.d/</code>. The root helper writes only the documented EVDI <code>/sys/devices/evdi/add</code> interface and these exact configuration files. It refuses to overwrite unrelated administrator files and does not unload or remove live outputs. EVDI outputs are standard DRM connectors; XRandR/compositor support determines whether they join the current desktop. A userspace consumer is needed to stream/export their rendered frames. VKMS is detected for headless KMS testing, not marketed as an additional desktop monitor. Once an EVDI output appears, its resolution, refresh rate and custom modes use the ordinary per-output display profiles. At graphical login, FLASH waits up to 20 seconds for saved X11 outputs to appear before replaying their modes; Wayland display modes remain compositor-managed.

**Display persistence:** FLASH enables its XDG login-restore entry during installation. It waits up to 20 seconds for saved X11 connectors to appear, then restores each output's resolution, refresh rate, rotation, transform, custom timing, driver-advertised GPU scaling mode, max BPC, Broadcast RGB range and Colorspace. When a custom timing is accepted, the same per-output display-mode profile stores the custom mode name, pixel clock, eight horizontal/vertical timing values and sync flags. At login, FLASH validates the stored modeline, recreates it with <code>xrandr --newmode</code> when needed, attaches it with <code>xrandr --addmode</code>, preflights it and then selects the saved mode/refresh before restoring color. The four connector properties are saved per output only after the user accepts the 15-second Keep test; on restore they are applied after the mode and verified by reading the property back. If the connector or property is no longer available, FLASH skips it rather than changing a different display. XRandR physical mode/property changes are X11-only; Wayland compositors retain ownership of their output configuration. Saved profiles live under <code>~/.config/flash-intel-color/</code> and remain until explicitly reset or uninstalled settings are removed.



**Multi-display layout:** Display → General → Multi-display layout can position the selected connected output left/right/above/below/identical to another output and set the primary display. Position changes are preflighted with XRandR and revert to the captured coordinates if the apply fails. Accepted positions and the primary-output marker are saved in a private <code>~/.config/flash-intel-color/display-layout.json</code> profile. At X11 login, FLASH restores the saved per-output modes first, then preflights and applies the complete connected-output position set in one RandR command, and restores the primary output last. Disconnected outputs are skipped; invalid, symlinked, non-user-owned or group/world-accessible profile files are rejected. Wayland display topology remains compositor-managed.

**Display and Change Resolution:** The Display General page inventories physical connectors directly from <code>/sys/class/drm</code>, reports kernel connector status, modes and EDID monitor identity/checksum, and offers AUTO-DETECT MONITORS to rescan and stage a connected output. It then selects each output independently, its advertised resolution and refresh rate, rotation and an XRandR desktop transform. The automatic monitor selector prefers a valid EDID preferred/native timing, then an XRandR preferred mode, then the largest advertised resolution; within that resolution it selects the highest refresh rate actually advertised by the active X server. It never invents a timing in automatic mode. The transform selector now includes fractional, unity and larger X/Y scale presets and accepts bounded custom XxY values (0.25x–4x per axis). Where the connector exposes a writable **scaling mode**, FLASH offers only the exact driver-advertised values (commonly Full, Full aspect or Center); it does not fabricate GPU-versus-display scaling switches. Global integer scaling is not a universal desktop control; integer scaling is offered in Gamescope game profiles. The page also includes an NVCP-inspired output-signal panel: desktop X root visual depth via <code>xdpyinfo</code>; output maximum BPC through the connector's <code>max bpc</code> property; connector colorspace choices; and Full/Limited/Automatic RGB range through <code>Broadcast RGB</code>. These controls are capability-gated and use a 15-second confirm/rollback. Max BPC is a driver request ceiling rather than proof of the negotiated wire depth, and Colorspace is colorimetry rather than a universal chroma-subsampling selector.
>
> **Custom resolutions and refresh rates:** On X11, the Custom Resolution panel generates a VESA CVT or reduced-blanking modeline using <code>cvt</code> from the <code>xcvt</code> package. The Timing standard selector is Automatic-only: FLASH prefers CVT reduced blanking when EDID scan-rate/pixel-clock limits accept it, then falls back to conventional CVT when the reduced-blanking candidate is rejected. FLASH bounds dimensions (320×240 through 16384×8640), refresh (24–360 Hz), pixel clock and timing fields; validates the modeline; checks EDID vertical/horizontal scan-rate and pixel-clock ranges where the monitor reports them; attaches the timing to the selected output; and asks for confirmation with automatic rollback. Every mode change is preflighted with XRandR's non-mutating <code>--dryrun</code>, leaving CRTC allocation to RandR rather than forcing CRTC 0. Accepted custom modes are saved into a separate per-output profile under <code>~/.config/flash-intel-color/display-modes/</code>; the X11 login restore recreates/attaches that timing before applying it. Standard and custom mode profiles are kept per output so an internal panel and external monitor do not overwrite each other's settings. This does not guarantee that a panel, cable, adapter or GPU link can handle a mode. Wayland mode changes must be configured through the compositor.

For compatible **external** monitors, DDC/CI now exposes brightness (0x10), contrast (0x12), red/green/blue gain (0x16/0x18/0x1A) and RGB black levels (0x6C/0x6E/0x70) only when continuous values are returned by the monitor. Install <code>ddcutil</code> with <code>sudo apt install ddcutil</code>; the user must have access to the monitor's I²C device. These controls are separate from the laptop's physical panel backlight. FLASH bounds values to the monitor-reported range and attempts rollback if a multi-control update fails.

**ICC profiles:** The Color page can import validated <code>.icc</code>/<code>.icm</code> files and assign a default profile to the selected colord display device. This requires the optional <code>colord</code> service and a session display enumerator such as <code>xiccd</code> (Kali: <code>sudo apt install colord xiccd</code>). FLASH imports profiles into the user color-profile store and maps only a device whose <code>XRANDR_name</code> metadata exactly matches the selected connector. colord profile assignment does not by itself guarantee desktop-wide correction: a compatible session color-management service and application support must load the profile.

**Performance:** The Performance page reads Intel DRM/PCI identity, i915/Xe frequency telemetry, Xe throttle reasons, runtime power state, RC6 residency where exposed, temperature and power/energy hwmon channels, plus per-process engine-time and memory counters from <code>/proc/PID/fdinfo</code>. Optional 3.5-second refresh calculates per-process busy percentages from the difference between successive cumulative engine counters. The first sample is marked as sampling; unavailable counters remain unavailable. When <code>power-profiles-daemon</code> is installed, FLASH offers only the profiles it reports (performance, balanced and/or power-saver). The control is disabled when TLP appears active. This changes the system power policy, not an Intel GPU voltage or overclock setting. Optional <code>intel_gpu_top</code> provides an additional live monitor; on Kali install it with <code>sudo apt install intel-gpu-tools</code> if desired.

For Xe devices whose GT exposes <code>freq0/min_freq</code>, <code>max_freq</code>, <code>rpn_freq</code> and <code>rp0_freq</code>, FLASH enables minimum/maximum frequency requests within driver-reported bounds. Changes are validated and verified after writing; rejected changes trigger a rollback. When direct access is not permitted, the UI requests authorization through <code>pkexec</code> for the fixed root-owned helper. The GUI never runs its user-writable Python backend as root. The same helper offers a separate read-only inventory operation; it executes only fixed diagnostic commands and does not accept paths, commands or write requests from the GUI. Firmware, thermal and power policy still determine the actual running frequency, and may throttle below the requested maximum. These limits are runtime requests, not a persistent overclock or a guarantee of higher performance.

**i915 policy:** The Performance page reports legacy i915 frequency/RC6 telemetry. The separate GPU Control page can apply bounded min/max requests and an optional boost value only when the running kernel exports writable `gt_min_freq_mhz`, `gt_max_freq_mhz` and (optionally) `gt_boost_freq_mhz` attributes with valid RPn/RP0 bounds. FLASH does not write undocumented legacy frequency files, module parameters, MMIO or debugfs. Accepted i915/Xe frequency settings are saved for the root-owned boot restore service; requests remain subject to driver, firmware, power and thermal policy.

**FLASH Intel Auto-Tune:** The Auto-Tune page combines supported Intel i915/Xe frequency controls and system power profiles into a hardware-aware plan. **Auto** detects AC versus battery and selects Balanced or Battery Saver. Balanced returns i915 to kernel-reported defaults or Xe to its RPN–RP0 dynamic range; Performance/Gaming requests an RPe/RPN floor and RP0 ceiling; Battery Saver caps at RPe. All writes stay within live kernel-advertised bounds, use the fixed root-owned kernel helper, and save old values for explicit restore. TLP, auto-cpufreq, tuned and laptop-mode conflicts prevent FLASH from competing for system power policy. This is adaptive control of exposed Linux interfaces, not an overclock scanner or a guarantee of higher frame rates.

**Cross-vendor colour and graphics controls:** The updated control centre uses an AMD Adrenalin-style colour layout with per-display hue, saturation, white point, gamma, brightness/contrast, ICC profile management and Vivid Gaming presets. Shared colour adjustments use the selected output's writable DRM CTM or gamma LUT; they do not depend on the GPU vendor. When the NVIDIA X driver exposes them, FLASH can query and set display-scoped Digital Vibrance and dithering values through NV-CONTROL, validating the driver's advertised range and reading the value back. A per-vendor capability matrix inventories major NVIDIA Control Panel, AMD Adrenalin and Intel Graphics categories and labels each as supported, partial or unavailable. Linux userspace equivalents such as Gamescope scaling, vkBasalt sharpening, GameMode, MangoHud and OBS are identified as alternatives, not presented as the exact Windows vendor implementation.

**Root DRM CTM fallback:** An optional fixed C helper uses the standard DRM atomic CRTC CTM property for hue/saturation/white-point access when direct DRM master is legitimately available. It is installed root:root mode 0755, never setuid; the UI requests authorization through PolicyKit. It refuses to displace an active X11/Wayland compositor, rejects shared CRTCs and out-of-range matrices, tests the atomic commit, verifies the active CTM blob and attempts rollback on failure. In normal desktop sessions use the existing XRandR path or the Wayland compositor's colour management. The privileged helper is not a way to bypass display-server ownership.

**Vendor feature boundary:** DLSS/DLAA, NVIDIA Reflex, RTX HDR/RTX Video, DSR/DLDSR, Radeon Anti-Lag, Chill, Boost, Enhanced Sync, Fluid Motion Frames/HYPR-RX and XeSS are game-, API-, Windows-driver- or vendor-stack-integrated features. Where Linux does not expose a documented equivalent, the capability matrix marks them unavailable. Gamescope or vkBasalt may provide a partial userspace alternative but are not claimed to be the original vendor feature.

**Video:** The Video page saves a named MPV profile with brightness, contrast, hue, saturation and gamma, plus optional hardware decoding (<code>hwdec=auto-safe</code>), display-resample interpolation, sharpness, HQDN3D noise reduction, deinterlacing, debanding, scaling filters, HDR tone mapping and optional Wayland target-colorspace hints. Quick presets include Standard, Cinema, Vivid, Low-light and Natural. These settings apply to MPV playback only and depend on MPV/FFmpeg filter support, installed VA-API/Vulkan drivers and the active video output. Wayland color-space hints are not a system-wide HDR switch and do not guarantee HDR10+ dynamic-metadata passthrough. FLASH does not represent them as system-wide Intel video post-processing. Vendor/OEM skin-tone processing, DPST and panel self-refresh are not made into fake Linux controls.

**Automatic dependencies:** The installer checks the complete package set and installs missing compiler/X11/DRM development libraries, Python/Tkinter, XRandR, X11 diagnostics (<code>xdpyinfo</code>), CVT modeline generation (<code>xcvt</code>/<code>cvt</code>), Xfce settings tools, GSettings, Intel graphics firmware, DDC/CI and I²C utilities, colord/xiccd, MPV, Intel GPU tools, VA-API and Vulkan drivers/utilities, Mesa utilities, MangoHud, PCI/hardware inventory tools, PolicyKit/<code>pkexec</code> and XDG utilities. EVDI is an optional kernel add-on: where the repositories provide <code>evdi-dkms</code> and matching <code>linux-headers-$(uname -r)</code>, FLASH installs those with DKMS; otherwise the physical-display control centre remains usable and virtual EVDI outputs stay unavailable. Gamescope is also installed only when a configured APT candidate exists. The installer waits for active APT/dpkg processes and never removes package-manager lock files. <code>xiccd</code> is a colord bridge for X11; do not run it alongside native desktop colour management on GNOME/KDE.

**Low-level access policy:** FLASH uses documented DRM, RandR, sysfs, hwmon, runtime-PM, procfs and colord interfaces. The desktop UI is never run as root. Privilege elevation is limited to fixed commands in a root-owned helper: documented Xe frequency requests, named panel-backlight updates, EVDI virtual-device creation and FLASH-owned EVDI boot configuration, plus a read-only system inventory. It does not provide a generic root shell or arbitrary command/path execution. FLASH does not patch kernel modules, write arbitrary MMIO or MSRs, use debugfs as a control API, modify undocumented driver parameters, change <code>/dev/dri</code> permissions, change GPU voltage or firmware, or reload the graphics driver. Missing hardware interfaces remain visibly unavailable instead of being simulated.

Open the graphical interface after installation with <code>~/.local/bin/flash-intel-color.sh ui</code>. When it does not appear, run <code>~/.local/bin/flash-intel-color.sh doctor</code> from the same desktop terminal; the doctor requires the actual X11/XWayland display rather than accepting an Xvfb-only pass.

## // Fallen Angelcore Mono Workstation — Kali/Linux only

**FLASH Fallen Angelcore Mono** is a reversible, Linux-native monochrome desktop profile for Kali Linux and compatible Debian-family systems. Its direction is gothic angelcore / darkcode: obsidian backgrounds, layered charcoal surfaces, ash-grey borders, pearl typography, silver focus states, gothic cathedral geometry, broken halos and feathered wings. It deliberately avoids neon colours and does not imitate a Windows shell.

**Palette:** obsidian #07080B, deep surface #090B10, raised graphite #0D1016 / #141821, borders #2A303A, selection #343A45, silver #DDE1E8, pearl text #E9EBF0, and muted ash #9299A5.

### Desktop coverage

| Desktop / application | Native configuration |
|---|---|
| Kali / Xfce | GTK 2/3/4 monochrome styling, Xfce Terminal palette, Mousepad / GtkSourceView grayscale syntax scheme, panel tasklist CSS, Xfwm's existing native dark theme and the static Angelcore wallpaper |
| KDE Plasma 5/6 | Generated FLASH monochrome KDE colour scheme, silver accent and supported animation-duration preference; KWin retains compositor ownership |
| Cinnamon | A user-level Cinnamon shell theme for panels, menus and applets, GTK application styling, fonts and wallpaper |
| GNOME / MATE | GTK application styling, dark preference, supported typography and monochrome wallpaper; GNOME Shell's private theme system is not forcibly replaced |
| Other GTK desktops | Scoped GTK CSS overlay with the user's installed GTK, icon and cursor themes preserved |

GTK 3/4 styles are inserted as identifiable FLASH-managed blocks in the user's existing stylesheet. Existing custom CSS is retained. The profile does not select an incomplete GTK theme, globally recolour every widget, change panel geometry, replace panel plugins, restart the Xfce panel, or take ownership of an existing compositor. The original configuration files and native desktop preferences are recorded in a first-run snapshot.

### Design and interaction

- **Gothic atmosphere:** a new 3840×2160 Fallen Angelcore wallpaper with a dark cathedral nave, rose-window geometry, fractured silver halo, layered wings, bowed angelic silhouette and restrained silver detail.
- **Darkcode applications:** GTK views, dialogs, sidebars, menus, popovers, buttons, entries, selection states and tooltips use a coordinated obsidian / ash / pearl palette.
- **Technical typography:** available Inter/Noto Sans and JetBrains Mono/Hack/Fira Code fonts are detected; no font packages are installed as part of the theme.
- **Terminal and editor:** Xfce Terminal receives a sixteen-step grayscale palette. Mousepad and GtkSourceView 3/4/5 receive a monochrome syntax scheme with readable keyword, string, comment, type and line-number contrast.
- **Motion profiles:** full, balanced and reduced modes control native animation preferences, short hover/focus transitions, spinners and a one-shot active-task pulse. Reduced mode disables non-essential motion and cursor blinking.
- **Wallpaper motion:** supported non-Xfce X11/Wayland sessions can render an eight-second, 960×540, 12 FPS H.264 loop locally from the Angelcore SVG. Its movement is grayscale: slow silver light shafts, a subtle ash grid and a restrained luminance pulse. Fullscreen/maximized pause is handled by the pinned lowpaper renderer.
- **Xfce safety:** Xfce uses its native static wallpaper and keeps xfdesktop responsible for desktop icons. The previous transparent video overlay and its LD_PRELOAD shim are not used; recovery restarts xfdesktop only when the old preload is actually detected.

### Install on Kali Linux

Run this as your normal desktop user, **not with sudo**. The following installs the current development branch, keeps the optional CPU service disabled and lets Xfce use its native static wallpaper:

<pre><code>curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh \
  | env FLASH_RAW_BASE=https://raw.githubusercontent.com/flashhez777/linux-tools/main \
    bash -s -- --no-cpu-service</code></pre>

Check the state and apply the theme:

<pre><code>flash-kali-desktop-tuner status
flash-oled-dark-mode-kali.sh status
flash-kali-animated-wallpaper.sh status</code></pre>

### Repair and rollback

Use the repair command to restore the saved pre-FLASH configuration and then apply Fallen Angelcore Mono again:

<pre><code>flash-kali-desktop-tuner repair
# Or use the appearance engine directly:
flash-oled-dark-mode-kali.sh repair</code></pre>

Use restore to return to the original saved desktop appearance rather than reapplying the theme:

<pre><code>flash-kali-desktop-tuner restore
# Or restore only the appearance engine:
flash-oled-dark-mode-kali.sh restore</code></pre>

Xfce's video overlay is intentionally disabled. Other supported desktops retain the animated wallpaper path. The CPU performance service is optional and separate from appearance. The profile does not alter kernel parameters, boot settings, GPU clocks, firmware, voltage, or hardware state.

---

### Optional adaptive Linux performance profile

Performance tuning is a separate, explicit opt-in. The `--performance` option reuses the repository's existing FLASH Adaptive Performance Tuner; it does not create a second CPU governor daemon.

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-kali.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install --desktop auto --performance
```

The existing tuner manages supported CPUFreq governor/EPP policy with thermal safeguards, respects other active power managers, derives build parallelism hints from CPU/RAM/GPU memory, adjusts live swap policy only where supported, and can raise DWM/Picom threads to nice -5 using the normal scheduler. It does not overclock, raise voltage, force CPU frequency limits, disable thermal controls, set real-time priorities, force GPU clocks, change kernel/boot parameters, disable security controls, or alter Windows Update/Defender settings.

**Zero latency is not physically possible.** Reducing toolkit animation and using supported adaptive CPU policy cannot remove application, storage, display, driver, hardware or network latency. No fixed FPS or latency gain is claimed.

Check the visual and performance profile:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
~/.local/bin/flash-oled-dark-mode-kali.sh performance status
sudo flash-performance-tuner status
```

### Restore and uninstall

```bash
# Restore original user theme/settings and disable FLASH theme autostart
~/.local/bin/flash-oled-dark-mode-kali.sh restore

# Remove the FLASH theme CLI and autostart entry after restoration
~/.local/bin/flash-oled-dark-mode-kali.sh uninstall

# Separately restore/uninstall the optional Linux performance service
~/.local/bin/flash-oled-dark-mode-kali.sh performance restore
```

The theme restore does not remove the independently installed performance service. Run its separate restore command when you want to undo that system-level component.

### Compatibility and safety limits

- GTK applications and the explicitly supported desktop settings receive the theme. Qt, Electron, browser websites, games, login screens, boot splash and TTY consoles are not forcibly re-themed.
- Plasma receives a native KDE colour scheme; panel layout and plasmoid geometry are deliberately preserved. Cinnamon receives a local Cinnamon theme; the existing panel arrangement is preserved. GNOME Shell CSS only activates if the GNOME User Themes extension is already installed and exposes its settings schema.
- The script does not add VAIN-style GPU controls, interrupt-affinity editors, NIC tuning pages, firmware changes, overclocking or process/thread manager tools. Those require separate hardware-aware tools and should not be inferred from a visual theme.
- It does not disable telemetry/security services, system updates, Defender, UAC, Secure Boot, firewall protections or package-manager safeguards.
- A pitch-black theme reduces pixel power only on emissive displays such as OLED. Kali laptops and desktops with IPS/LCD panels still display black as backlit pixels.
- Restart affected applications or log out and back in where a desktop does not reload its theme immediately.

## // FLASH Elliot Security & Developer Workstation — eight-panel HUD

**FLASH Elliot Desktop Widgets 3.0** adds live packet-metadata capture, security events, developer diagnostics, kernel pressure telemetry and an integrated mini-chat to the existing Conky HUD.

| Panel | Live telemetry |
|---|---|
| **System core** | CPU load/per-core activity, RAM, swap, uptime, temperature and GPU counters where exported |
| **Network operations** | Interface rates, local sockets/listeners, process/PID-to-socket ownership where exposed, local packet metadata, top peers/protocols and recent packet headers |
| **Process intel** | Top CPU and memory consumers from readable procfs entries |
| **Hardware watch** | CPU/GPU identity, PCI drivers, sensors, power data, kernel PSI and tracing tool inventory |
| **Security events** | Failed services, local firewall/security-service state and recent kernel errors |
| **Developer workbench** | Compilers, runtimes, debuggers, tracing utilities and local Docker/Podman inventory |
| **Storage / I/O** | Block read/write rates, mounted filesystem capacity and Linux I/O pressure |
| **Market telemetry** | Cached BTC/ETH/SOL reference quotes |

### Local packet metadata

The TShark capture worker runs non-promiscuously on the local default-route interface, with a 128-byte snap length and an explicit header-field allow-list. It records packet timing, size, protocol, source/destination IP/port metadata, TCP flags and a DNS query/response indicator. TShark transiently receives up to 128 bytes per packet for protocol dissection, but FLASH does not render or persist packet payloads, write PCAP, store DNS names, scan remote hosts or modify firewall/routes. The log is bounded and stored locally with owner-only permissions. Only dumpcap receives packet-capture privileges through the wireshark group.

### Performance

A single user-level cache service uses four bounded workers to sample system sections independently and serves snapshots to all eight panels. Slow developer-tool inventory, journal queries and external market requests do not block CPU/network refreshes. The cache reduces duplicated procfs/sysfs scans, hardware probes, service checks and tool-version discovery. Developer inventory is sampled every 120 seconds; market quotes use a 300-second cache; CPU and packet metadata remain fast.

### Desktop AI mini-chat

- **ChatGPT:** official Sign in with ChatGPT OAuth for eligible accounts, with explicit opt-in to optional ChatGPT plan usage.
- **Gemini:** Google Cloud browser OAuth through Application Default Credentials/Vertex AI, or a Gemini API key.
- **DeepSeek:** DeepSeek account login followed by API-key creation through its official platform. The official API uses Bearer API keys; FLASH does not scrape browser cookies or claim unsupported OAuth.

API keys and OAuth encryption keys are held in Linux Secret Service. Chat transcripts remain in memory. Ctrl+Alt+Space toggles the chat window on Xfce when the shortcut is available. The upstream OpenAI Sign-in DevKit is licensed for noncommercial use only; review its license before commercial use or redistribution.

Install or upgrade from a logged-in desktop as the normal user (not with sudo):

~~~bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
~~~

Manage:

~~~bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-mini-chat --toggle
~~~

The installer SHA-256-verifies downloaded assets, installs required APT dependencies, enables two user-level systemd services (shared telemetry and packet metadata capture), and configures per-user autostart. ChatGPT sign-in requires Node.js 22+ and an unlocked Linux Secret Service keyring. Gemini OAuth requires Google Cloud CLI, a Cloud project with Vertex AI enabled and billing. DeepSeek uses its API key after account login.

Packet metadata is sensitive even without payloads: IP/port pairs, protocols, timing and peer relationships can reveal usage patterns. It is not uploaded by FLASH. Use uninstall --purge to remove local telemetry, packet logs, provider settings and saved keyring secrets. System packages and the wireshark group remain installed.

See [the full Elliot workstation guide](docs/FLASH-ELLIOT-DESKTOP-WIDGETS.md) for provider setup, local data boundaries, sample intervals, service diagnostics, limitations and uninstall instructions. Xfce/X11 is the primary target; Wayland placement depends on compositor support.

## // GRUB + hardware performance boot profile

The FLASH boot-performance installer configures the visible GRUB menu, applies the default **gaming** kernel profile when the detected CPU and running kernel expose supported controls, and installs the existing adaptive runtime hardware services. GRUB handles boot-time CPU P-State mode and preemption selection; the systemd services handle supported CPU frequency/EPP, turbo permission, GPU controls and memory policy after Linux starts.

Run one command from Kali as your normal user (do not prefix it with <code>sudo</code>):

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash
```

By default, the installer:

1. Validates and installs the FLASH GRUB tuner, saves the original <code>/etc/default/grub</code>, sets a visible two-second menu, evaluates the gaming profile against CPU/kernel capabilities, and runs <code>update-grub</code>.
2. Installs and enables the FLASH Adaptive Performance Tuner system service for boot-time CPUFreq/EPP policy where FLASH owns that interface, hardware turbo permission where the kernel exposes it, memory-aware worker hints, GPU-memory telemetry and adaptive live swap policy.
3. Detects Intel, AMD and NVIDIA PCI display controllers. When supported display hardware is present, it installs the cross-vendor FLASH Graphics Control Center and enables its saved-profile restore service.
4. Preserves active TLP, Power Profiles Daemon, auto-cpufreq and tuned policies rather than stopping or masking them. FLASH defers CPUFreq/EPP writes when another manager owns that policy.
5. Skips the optional ThinkPad battery charge-threshold policy so this installation does not silently change battery charging limits.

The graphics control center exposes only controls advertised by the active driver: Intel i915/Xe GT frequency requests when the kernel exports safe writable bounds, AMDGPU DPM/power-cap interfaces when available, and NVIDIA PowerMizer/power-limit controls when the NVIDIA driver exposes them. NVIDIA PowerMizer is session-scoped; not every vendor setting can be made persistent across a reboot. Saved Intel GT/backlight profiles can be restored by the installed root-owned service after the user explicitly saves and accepts them.

Check the live report and service:

```bash
sudo flash-grub-performance-tuner --hardware
sudo flash-performance-tuner status
sudo systemctl status flash-performance-tuner
sudo journalctl -u flash-performance-tuner -f
```

The hardware report includes CPU model, CPUFreq driver/governor/EPP, Intel/AMD P-State status, kernel preemption model and PREEMPT_DYNAMIC availability, kernel command line, BIOS vendor/version, RAM and swap, Transparent Huge Pages and zswap state, GPU vendor/driver, and driver-reported dedicated VRAM or shared GTT. Serial numbers and system UUIDs are not queried. The GRUB editor also preserves double-quoted shell variable references and command substitutions without executing them, appends supported profile arguments inside the existing quotes, and checks the visible literal text for conflicts. Unsupported unquoted dynamic shell syntax is rejected with a targeted diagnostic.

Available boot profiles are <code>balanced</code> (no added kernel arguments), <code>gaming</code> (full preemption where supported), <code>latency</code> (full preemption plus threaded IRQs where appropriate), and <code>throughput</code> (no preemption where dynamic preemption is supported). Intel/AMD P-State mode selection is added only when its existing driver/status proves the target mode is supported. Existing kernel parameters always take precedence. Preview a profile with <code>sudo flash-grub-performance-tuner --dry-run --profile gaming</code>; apply a selected profile with <code>sudo flash-grub-performance-tuner --apply --profile gaming</code>.

GRUB cannot manufacture VRAM, increase a GPU's physical memory, raise firmware power limits, overclock a CPU/GPU, or unlock BIOS/UEFI settings. Intel iGPUs use shared system memory/GTT; the firmware's UMA/stolen-memory reservation, if exposed, must be changed in BIOS/UEFI. AMD/NVIDIA dedicated VRAM is physical. The installer does not use AMDGPU's VRAM testing limit or deprecated GTT sizing as fake upgrades.

Optional installer arguments:

```bash
# Keep the default two-second GRUB timeout but skip all runtime hardware services
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash -s -- --grub-only

# Install all services and hardware controls without changing /etc/default/grub
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash -s -- --install-only

# Use a three-second GRUB menu wait
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash -s -- --timeout 3

# Select a different boot-time CPU profile
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-grub-performance-tuner.sh | bash -s -- --profile latency

# Preview without editing /etc/default/grub
sudo flash-grub-performance-tuner --dry-run --profile gaming
```

Rollback the original GRUB file:

```bash
sudo flash-grub-performance-tuner --rollback
```

**Firmware limitation:** GRUB cannot unlock BIOS/UEFI setup menus, bypass firmware passwords, unlock CPU multipliers, change voltage, enable XMP/EXPO, or remove OEM power/thermal limits. Those are controlled by platform firmware and silicon. FLASH does not try to bypass them, manufacture VRAM, write undocumented MSRs/MMIO, or disable thermal protections, watchdogs, or security mitigations. The runtime tuner can only request controls the installed kernel and hardware driver actually expose.

The installer does not reboot automatically. Reboot manually when convenient to use the new GRUB menu and start the enabled system services.

## // ThinkPad battery & power management

The ThinkPad Battery Manager configures an **85% charging-resume threshold and an 88% charging-stop threshold** using TLP and the Linux ThinkPad ACPI battery interface. It also enables TLP laptop power management at boot.

Run this from your normal desktop user account (do **not** prefix the command with `sudo`). The bootstrap downloads the latest installer from this repository, validates its Bash syntax, then requests administrator privileges to install TLP and apply the settings.

~~~~bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/thinkpad-battery-manager.sh | bash
~~~~

The installer backs up the existing `/etc/tlp.conf`, preserves unrelated settings, detects batteries that expose both threshold controls, enables and verifies TLP's **systemd boot service**, and checks for TLP's systemd sleep hook. TLP reapplies power settings and battery charge thresholds at system startup; its sleep hook handles suspend/resume. This is the supported automated service integration, so FLASH does not install a duplicate always-running daemon. It warns about active competing power managers such as `power-profiles-daemon` and `auto-cpufreq`; it does **not** disable or remove those services automatically.

Check the automation status with:

~~~~bash
systemctl is-enabled tlp.service
sudo tlp-stat -s
~~~~

TLP's service is a boot/shutdown unit, not a daemon that stays running. TLP's systemd sleep hook handles suspend/resume; use `sudo tlp start` to apply a configuration change immediately.

Before using APT, the installer waits for active dpkg/APT lock holders (including the frontend, dpkg database, package lists, and download cache) for up to **15 minutes**, polling every five seconds and displaying the holding PID where available. Package installation also uses APT's native `DPkg::Lock::Timeout` as a second safeguard. It never removes lock files or terminates another package manager. If the timeout expires, it exits with the lock owner paths so the other operation can finish before retrying.

**Hardware note:** the 88% limit requires firmware and a Linux kernel driver that expose writable `charge_control_start_threshold` and `charge_control_end_threshold` attributes. Unsupported hardware is reported rather than silently treated as configured. A battery already above 88% will not be discharged by the threshold.


## // FLASH Cache Cleaner — Storage Sense and Disk Cleanup

FLASH Cache Cleaner is distributed as a **single persistent root-owned systemd service** plus an unprivileged CLI. There is no desktop GUI, Tk application, application-menu entry, or Desktop shortcut.

Install and enable the automation as your normal desktop user (do not use `sudo`):

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash
```

The installer migrates older FLASH desktop and user-service installations. It retires the previous per-user automatic cleanup units to prevent duplicate cleaners from racing over the same files, installs the shared cache engine for the root service under `/usr/libexec`, and leaves the normal-user CLI at `~/.local/bin/flash-kali-cache-cleaner`. Administrator authentication is required to install and start the system service. User-manager lingering is not required.

**System-wide account scope:** FLASH now handles all interactive user homes: the root service includes UID 0 (root) and accounts with UID 1000 or higher that have a configured interactive login shell and an existing, non-symlinked home directory. System-range UIDs, nologin/false-shell accounts, missing homes, symlinked home paths and ambiguous shared home directories are excluded. The service uses the same fixed cache discovery/deletion engine as the CLI, passing the target UID to open-file checks so another user's files are not treated as idle merely because the cleaner itself runs as root.

**Automatic all-user cleanup:** at service startup and every 24 hours, the root service scans managed home directories for rebuildable application caches and expired application logs. It discovers hidden XDG, Flatpak, Snap, desktop-app and common developer/package-cache locations. It deletes only closed `.log` and rotated `.log` files older than **30 days**. It checks supported browsers system-wide and clears browser temporary-cache directories only when no supported browser is running and open-file checks succeed. A failed or unavailable browser/process/file-handle check causes the affected cache to be preserved, not forcibly removed.

**Reactive Storage Sense:** the root service checks `/`, `/var` and each discovered managed home filesystem once every second using lightweight free-space queries. When the configured low-space threshold is reached (**15% free or 10 GiB free**), it runs the bounded all-user cache/log maintenance pass, subject to a minimum **300-second cooldown**. Scheduled daily maintenance takes priority when both conditions are due. The one-second cadence is not a one-second deletion loop.

**System maintenance:** each maintenance pass also runs `systemd-tmpfiles --clean` according to configured file ages, runs `apt-get clean` only when package management is idle and process checks succeed, rotates the system journal, and vacuums archived journal data to a **14-day / 200 MiB** retention target. APT indexes, installed packages, dependencies, kernels, drivers and package-manager databases are preserved. Ordinary files in `/var/log` remain under logrotate policy; `/tmp` and `/var/tmp` are never blindly emptied.

**Safety boundaries:** the cache engine rejects symlink traversal, bounds discovery to 20,000 directories and a depth of 8, preserves cache roots, skips active/open cache trees, and never targets Downloads, Trash, documents, project folders, game installs, browser profiles, cookies, passwords, bookmarks, history, extensions, sessions, application settings or arbitrary system directories. The root service has access to the selected home trees (`ProtectHome=no`) but retains `NoNewPrivileges=yes`, `ProtectKernelModules=yes`, `ProtectKernelTunables=yes` and `ProtectControlGroups=yes`. No custom kernel module, unrestricted kernel interface, Secure Boot change or kernel security relaxation is needed for file/cache maintenance.

**Manual CLI:** commands continue to run as the normal logged-in user and apply only to that user's home. Use the wider profile when explicitly reclaiming more user-space cache storage:

```bash
flash-kali-cache-cleaner --disk-cleanup --analyze --user-only

# Include supported browser temporary-cache directories too (close browsers first)
flash-kali-cache-cleaner --profile "All user caches" --analyze --user-only

# Inspect the current user's automatic Storage Sense policy without deleting anything
flash-kali-cache-cleaner --storage-sense --dry-run --user-only
```

Check or inspect the system-wide service:

```bash
sudo systemctl status flash-kali-cache-cleaner-system.service
sudo systemctl show flash-kali-cache-cleaner-system.service -p ActiveState -p SubState -p WatchdogUSec -p MemoryCurrent
sudo journalctl -u flash-kali-cache-cleaner-system.service -f
sudo journalctl -u flash-kali-cache-cleaner-system.service -b --no-pager
```

Stop or restart automatic all-user maintenance:

```bash
sudo systemctl disable --now flash-kali-cache-cleaner-system.service
sudo systemctl enable --now flash-kali-cache-cleaner-system.service
```

Uninstall the system service and user CLI:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall
```

The uninstaller removes the FLASH service and its installed helpers but does not delete cache contents, user documents, unrelated files, packages or system data.

## // Run the tests

Run the repository checks locally:

~~~~bash
bash -n install-discord-phoenix-sunbird-kali.sh
bash -n flash-mrrobot-kali.sh
bash -n thinkpad-battery-manager.sh
bash -n flash-audio-enhancement-kali.sh
bash -n flash-intel-graphics-kali.sh
bash -n flash-intel-color.sh
python3 -m py_compile flash-intel-control-center.py flash_intel_kernel_backend.py flash_gpu_control_backend.py flash_intel_ctm_restore.py
bash -n flash-oled-dark-mode-kali.sh
bash -n flash-performance-tuner-install.sh
bash -n install-flash-grub-performance-tuner.sh
python3 -m py_compile flash-performance-tuner.py flash-grub-performance-tuner.py
python3 -m unittest discover -s tests -p test_flash_grub_performance_tuner.py -v
systemd-analyze verify systemd/flash-performance-tuner.service
bash -n flash-kali-cache-cleaner.sh
bash -n flash-kali-cache-cleaner-service.sh
python3 -m unittest discover -s tests -v
~~~~

GitHub Actions runs the same checks for pushes and pull requests targeting <code>main</code>.

The regression tests cover current loader metadata, historical build mappings, ARM64 fallback behavior, and incomplete or missing metadata.

## // Repository layout

~~~~text
linux-tools/
├── .github/
│   └── workflows/
│       └── validate-linux-tools.yml
├── assets/
│   └── elliot-mr-robot-wallpaper.svg
├── tests/
│   ├── test_sunbird_loader_metadata.py
│   ├── test_thinkpad_battery_manager.py
│   ├── test_kali_cache_cleaner.py
│   ├── test_kali_cache_cleaner_service.py
│   ├── test_flash_kali_cache_cleaner_core.py
│   └── test_flash_kali_maintenance.py
│   ├── test_flash_audio_enhancement.py
│   ├── test_intel_graphics_installer.py
│   ├── test_flash_intel_color.py
│   ├── test_flash_intel_control_center.py
│   ├── test_flash_intel_kernel_backend.py
│   ├── test_flash_intel_color_pipeline.py
│   ├── test_flash_intel_ctm_helper.py
│   ├── test_flash_intel_ddc.py
│   └── test_oled_dark_mode.py
│   └── test_flash_performance_tuner.py
│   ├── test_flash_performance_suite_installer.py
│   └── test_flash_grub_performance_tuner.py
├── install-discord-phoenix-sunbird-kali.sh
├── flash-mrrobot-kali.sh
├── thinkpad-battery-manager.sh
├── flash-kali-cache-cleaner.sh
├── flash-kali-cache-cleaner-service.sh
├── flash_kali_cache_cleaner_cli.py
├── flash_kali_cache_cleaner_core.py
├── flash_kali_maintenance.py
├── systemd/
│   ├── flash-performance-tuner.service
│   └── user/
│       └── flash-kali-cache-cleaner.service
├── flash-audio-enhancement-kali.sh
├── flash-intel-graphics-kali.sh
├── flash-intel-color.sh
├── flash-intel-control-center.py
├── flash_intel_kernel_backend.py
├── flash_gpu_control_backend.py
├── flash_intel_ctm_restore.py
├── flash_intel_display_backend.py
├── flash_intel_memory_backend.py
├── flash_intel_gaming_backend.py
├── flash_intel_color_pipeline.py
├── flash_intel_ddc.py
├── flash-intel-ctm.c
├── flash-oled-dark-mode-kali.sh
├── flash-performance-tuner.py
├── flash-performance-tuner-install.sh
├── flash-grub-performance-tuner.py
├── install-flash-grub-performance-tuner.sh
├── flash-performance-suite-install.sh
├── flash-laptop-speaker-clarity.json
└── README.md
~~~~

## // Security notes

- The installers must be run as the normal desktop user, not as root.
- User-cache cleanup runs as an unprivileged systemd service with a fixed allowlist. A separate hardened root-owned systemd unit performs only the documented APT archive, age-expired tmpfiles, and bounded journal cleanup; it never uninstalls packages or touches personal files.
- Administrator access for the OS maintenance service is limited to fixed cleanup commands; it never installs, upgrades, removes, or runs `autoremove`.
- The upstream installer is downloaded from the official Sunbird asset endpoint: [install-discord.sh](https://assets.sunbird.tools/plugins/install-discord.sh).
- FLASH validates the downloaded loader against the CRC32 published in Sunbird's metadata. CRC32 detects transfer or file mismatches; it is **not** a cryptographic authenticity signature.
- The upstream installer is a separately maintained component. Review its source and behavior before running it in environments with strict software-supply-chain requirements.

## // Project direction

The aim is a coherent Linux toolkit: practical shell automation, explicit system checks, recoverable operations, and regression tests for failure-prone behavior.

New tools should be documented here only after they exist in the repository and have been validated.

---

<div align="center">

**FLASH // LINUX TOOLS**

*Inspired by the atmosphere of* **Mr. Robot**. *Built independently.*

[Repository](https://github.com/flashhez777/linux-tools) · [Issues](https://github.com/flashhez777/linux-tools/issues) · [Actions](https://github.com/flashhez777/linux-tools/actions)

</div>

## FLASH NetHunter Direct ADB

Preferred method for rooted NetHunter Lite/Full phones: a live interactive Kali shell over USB using ADB directly. No SSH, Termux, password, key, or phone-side network daemon.

PC installer and immediate connection:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-adb-direct.sh | bash
```

After installation, run `nethunter-adb`. Use `nethunter-adb check` to verify root and the installed chroot launcher. Android USB debugging must be authorized and Magisk/su root access must be approved.

**Edition limitation:** Direct ADB chroot access requires a rooted NetHunter Lite/Full installation with `bootkali_login`. NetHunter Rootless uses Termux to host its Kali userspace and cannot use this direct-chroot method. See [NETHUNTER-ADB-DIRECT.md](NETHUNTER-ADB-DIRECT.md).

### Legacy Rootless SSH bridge

The previous [NetHunter Rootless SSH Bridge](NETHUNTER-PC-BRIDGE.md) is retained as `flash-nethunter-rootless-ssh-legacy.sh` for Termux-based Rootless installations. It uses SSH and is not required by the Direct ADB method. The former `flash-nethunter-pc-bridge.sh` entry point now redirects to Direct ADB.

## FLASH Unified Performance Suite

Use the suite installer to set up the repository's related CPU and platform power components in one hardware-aware run. Run it as your normal desktop user (not with `sudo`):

```bash
tmp="$(mktemp)" &&
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-suite-install.sh -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp"
result=$?
rm -f -- "$tmp"
exit "$result"
```

The installer stages and validates the component installers before changing the system, asks for administrator authorization once, and then performs these steps:

- Installs the FLASH Adaptive Performance Tuner system service for CPU governor/EPP policy, hardware turbo permission where safely exposed, hybrid CPU topology, process/thread inspection, memory-aware worker hints, GPU telemetry, adaptive swap and automatic recovery.
- Installs a separate unprivileged user service for adaptive PipeWire audio latency. It does not replace PulseAudio or rewrite the user's PipeWire/WirePlumber configuration.
- Detects Intel display controllers by PCI vendor and device class. On Intel graphics systems, it runs the existing FLASH Intel Control Center installer as the desktop user. That installer resolves and installs its full feature dependencies (X11/DRM build tools, Python Tk, Intel graphics/VA-API/Vulkan diagnostics, MangoHud, MPV, DDC/CI, ICC and related tools), compiles its helper, and installs the protected kernel backend and desktop shortcuts.
- Detects Lenovo/IBM ThinkPad models and checks for both native battery charge-threshold controls. Only when both controls exist and no competing power manager is active does it install the repository's TLP-based ThinkPad manager. This component configures the repository's 85% charge-resume / 88% stop policy and enables TLP boot and suspend/resume handling. It is not installed on other laptops.

**CPU policy ownership:** FLASH writes CPUFreq governor/EPP controls only when no external CPU power manager owns them. It uses `powerprofilesctl` when Power Profiles Daemon is active and defers to active TLP, `auto-cpufreq`, `tuned`, Intel LPMD, Laptop Mode or System76 Power services instead of competing with them. The service continues RAM/thread recommendations, swap management and telemetry where supported. The suite does not disable or remove existing power managers.

The ThinkPad battery manager is deliberately hardware-gated because its 85% / 88% charge thresholds change battery charging policy. The installer will report when this feature is skipped due to unsupported hardware or a competing power manager. A later component failure can leave earlier successfully installed components in place; rerunning the suite installer is safe and completes missing setup.

Check the final state:

```bash
sudo flash-performance-tuner status
sudo flash-performance-tuner hardware
sudo systemctl status flash-performance-tuner
sudo journalctl -u flash-performance-tuner -f
```

---

### Intel kernel-driver controls and low-level inspection

The GPU Control page includes an **Intel kernel driver • i915 / xe advanced inspection** section. It inventories the active Intel driver, module version and source version, all currently exported module parameters, parameter permissions, installed modinfo descriptions, numeric DWORD representations, kernel function symbol names, active i915./xe. command-line overrides, modprobe options, DRM debugfs entry names and Xe configfs pre-probe attributes. A sanitized JSON report can be exported from the page.

This is a low-level inspection feature, not a generic kernel register editor:

- Linux module parameters are not Windows registry DWORDs. Numeric values are shown in decimal and, when representable, as a 32-bit hexadecimal DWORD for reference. This representation is not a GPU MMIO address and the inspector does not write it.
- Module parameter permissions and lifetimes differ by driver. The panel reports the actual permissions on the running kernel and obtains descriptions from modinfo; it does not assume each parameter can be changed live. Current upstream i915 source declares its module parameter sysfs entries read-only and directs selected runtime parameter changes through driver-specific debugfs. See the [upstream i915 parameter implementation](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/i915/i915_params.c).
- Kernel function names are read from /proc/kallsyms, with symbol addresses deliberately omitted. These are diagnostic symbols, not a supported API and not callable controls.
- debugfs is a diagnostic developer interface, not a stable userspace ABI. FLASH lists available nodes but does not write them. See the [Linux debugfs documentation](https://dri.freedesktop.org/docs/drm/filesystems/debugfs.html).
- Xe configfs can expose pre-probe device attributes such as GT/engine filters, survivability settings and context-restore buffers. Those are not ordinary live tuning toggles; several apply before binding and some invalid choices can prevent the GPU from probing. Context-restore DWords can execute raw GPU commands and register writes during context switches; FLASH reports whether a buffer is configured and its DWord token count, but withholds the payload and does not offer a write path. See the [Xe configfs documentation](https://docs.kernel.org/gpu/xe/xe_configfs.html).
- Runtime Xe GT frequency limits are exposed on the Performance page and in GPU Control, and are applied only through the documented min_freq / max_freq interface within the driver's rpn_freq / rp0_freq bounds. i915 controls use only writable gt_min_freq_mhz / gt_max_freq_mhz and optional gt_boost_freq_mhz attributes; the Automatic profile restores driver-reported default min/max values when exported (otherwise RPn/RP0), Performance raises the requested floor toward RPe while retaining the RP0 ceiling, and Revert Last restores the previous in-session values. No driver module reload, PCI rebind, firmware write or undocumented control is needed. See the [Xe GT frequency documentation](https://www.kernel.org/doc/html/latest/gpu/xe/xe_gt_freq.html).

No arbitrary modprobe option changes, module reload, PCI unbind/rebind, firmware override, debugfs write, context-restore batch buffer, MMIO access or register modification is performed by this inspector. This prevents a GUI action from unexpectedly detaching the active display driver or leaving the desktop without a working display.


## FLASH Adaptive Performance Tuner

The FLASH Adaptive Performance Tuner is a systemd-managed service for Kali Linux laptops and desktops. It polls hardware state every 15 seconds and adjusts only interfaces exposed by the active Linux CPU driver.

**What it adapts:**
- CPUFreq policy prefers the `performance` governor whenever exposed. A confirmed CPU temperature at or above 85 C takes precedence and selects a cooler available governor; a missing temperature reading does not block the performance request. The service snapshots per-thread niceness before any DWM/Picom adjustment so it can roll back safely.
- EPP prefers `performance` whenever supported, with a less aggressive preference under the thermal guard. The system service also applies a reversible nice-level boost to DWM/Picom threads only; it retains the normal Linux scheduler class and never assigns real-time FIFO/RR priorities.
- Build and compute concurrency hints from online CPU threads and available RAM. New login shells source `/run/flash-performance-tuner/limits.env`, which exports `MAKEFLAGS`, `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, and FLASH resource variables.
- GPU memory telemetry through `nvidia-smi` or DRM sysfs when available. Integrated Intel graphics is identified as shared system memory. High reported dedicated-VRAM pressure reserves one parallel-job slot.
- Active swap detection from `/proc/swaps`, including zram, disk/SSD, mixed-priority and zswap-backed configurations.
- Adaptive `vm.swappiness` tuning based on available RAM, active swap type and thermal state. zram can use a higher target; disk-backed swap stays more conservative. With no active swap, FLASH leaves swappiness unchanged.
- Swap telemetry (total/used/free, active devices and zram compression metadata) in the status report.
- Hybrid CPU topology from kernel-provided capacity, Intel CPU-type lists and sibling maps: P/performance, E/efficiency and explicitly identified LP-E groups where the kernel exposes them. It reports physical cores, logical CPUs and SMT state; Linux HFI/Thread Director remains responsible for its dynamic per-thread capability feedback and scheduler placement.
- A per-process profile launcher and process/thread inspector. Profiles include <code>responsive</code>, <code>performance</code>, <code>throughput</code>, <code>balanced</code>, <code>background</code> and <code>efficiency</code>. They set process-local CPU affinity; the background profile also uses a lower normal-scheduler priority. This is an explicit launcher, not a daemon that silently rewrites every running process.
- A device IRQ inventory for audio, GPU, USB and network interrupts. <code>irq-plan</code> is read-only. The explicit <code>irq-apply --profile latency</code> command refuses to compete with <code>irqbalance</code>, skips managed IRQs, and records rollback values; it reserves at most two primary performance cores and preserves at least one P-core for foreground work. Use <code>irq-restore</code> or the normal <code>restore</code> operation to revert unchanged FLASH assignments.
- cgroup-v2-aware memory budgeting: worker counts are constrained by the tightest finite memory limit across the process's cgroup and its parent slices, not just host-wide <code>MemAvailable</code>.
- CPU turbo permission is enabled only through a supported kernel control, with readable temperature telemetry and no competing CPU power manager. FLASH never changes PL1/PL2, voltage, BCLK, current limits or firmware power limits. An enabled boost permission does not guarantee a particular GHz.
- Memory transfer rate is read-only SMBIOS telemetry. FLASH does not change RAM frequency, XMP/EXPO, timings, voltage or memory-controller training.

### CachyOS scheduler integration

The integrated CachyOS manager detects BORE and sched-ext support on the running kernel. It applies the referenced BORE defaults only when the matching sysctls exist, and uses installed sched-ext schedulers through scx_loader/scxctl. It does not patch the running kernel, download unverified BPF schedulers, or overwrite unsupported/custom scheduler configurations.

~~~bash
sudo flash-performance-tuner cachyos status
sudo flash-performance-tuner cachyos list
sudo flash-performance-tuner cachyos auto
sudo flash-performance-tuner cachyos switch --sched lavd --profile gaming
sudo flash-performance-tuner cachyos stop
sudo flash-performance-tuner cachyos bore status
sudo flash-performance-tuner cachyos bore restore
~~~

The installer enables a root oneshot service to perform capability-gated setup at boot. sched-ext requires CONFIG_SCHED_CLASS_EXT, a compatible loader and an installed scheduler binary. BORE requires BORE kernel code. The legacy scx.service and scx_loader.service are not allowed to manage schedulers concurrently. Experimental scx_tickless is never auto-selected and requires an existing nohz_full= boot configuration.

### Adaptive scheduler noise

The per-user hardware-scheduler-noise service identifies the foreground X11/EWMH window and coalesces timer wakeups for eligible background processes. It uses per-thread timerslack_ns values (5,000 ns foreground / 1,000,000 ns background), protects audio/network/session/input/browser/communication/media processes, and records original values for conflict-safe rollback. It does not change the global kernel tick rate or set nohz_full. Wayland, an unknown foreground window, or an active-window PID that is not a live process owned by the desktop user causes the manager to restore its prior values and skip that cycle.

~~~bash
flash-performance-tuner scheduler noise status
flash-performance-tuner scheduler noise scan
flash-performance-tuner scheduler noise restore
journalctl --user -u flash-hardware-scheduler-noise -f
~~~

### Startup applications and processes

The Startup Manager inventories XDG desktop autostart entries, protects core desktop/session components, and only bulk-defers recognized optional applications. Cloud sync and unknown entries remain review-only. System services are handled one at a time from a small allowlist. Process-memory inventory is read-only.

~~~bash
flash-performance-tuner startup scan
flash-performance-tuner startup plan --profile gaming
flash-performance-tuner startup apply --profile gaming
flash-performance-tuner startup restore
flash-performance-tuner startup services
flash-performance-tuner startup processes --top 30
~~~

See [docs/FLASH-STARTUP-MANAGER.md](docs/FLASH-STARTUP-MANAGER.md) and [docs/FLASH-CACHYOS-SCHEDULER.md](docs/FLASH-CACHYOS-SCHEDULER.md) for the full control and recovery model.


**Safety boundaries:** The service does not overclock, raise voltage, force CPU frequency limits, disable thermal controls, allocate VRAM, or set GPU clocks. It does not run `swapon`, `swapoff`, create/resize/delete swap devices, edit `/etc/fstab`, or write permanent `sysctl.d` configuration. It changes only the live `/proc/sys/vm/swappiness` control when an active swap device exists; the original value is saved and restored on a normal service stop. A reboot starts with the system's normal boot configuration and FLASH reapplies its runtime policy. The daemon attempts automatic rollback and re-baselining after three consecutive failed tuning cycles; systemd also supervises the process with a watchdog and restarts it if it stops responding. It does not compete with active external power managers (TLP, Power Profiles Daemon, auto-cpufreq, tuned, Intel LPMD, Laptop Mode or System76 Power). When `power-profiles-daemon` is active, it uses `powerprofilesctl`; with other managers it defers CPUFreq writes. Unsupported governor/EPP controls are left untouched. Original CPU policy or power profile is restored on a normal service stop.

Install and enable the service:

```bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh -o "$tmp" && bash -n "$tmp" && sudo bash "$tmp"; result=$?; rm -f -- "$tmp"; exit "$result"
```

Inspect the live hardware report and service logs:

```bash
sudo flash-performance-tuner status
sudo systemctl status flash-performance-tuner
sudo journalctl -u flash-performance-tuner -f
```

Stop the service (which restores the startup CPU policy):

```bash
sudo systemctl disable --now flash-performance-tuner
```

Remove the tuner with its separate, dedicated remover:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-uninstall.sh -o /tmp/flash-performance-tuner-uninstall.sh && sudo bash /tmp/flash-performance-tuner-uninstall.sh
```

For systems with temperature or VRAM telemetry unavailable, those fields are reported as unavailable; the service will not invent readings or attempt unsupported hardware controls.

**VAIN-style Linux process and device controls:**

```bash
# Detailed read-only CPU, SMBIOS BIOS, processor and DIMM inventory
sudo flash-performance-tuner hardware

# Machine topology, P/E/LP-E lists, SMT, turbo, memory and device telemetry
sudo flash-performance-tuner status

# Read-only process / thread placement and priority view
sudo flash-performance-tuner processes

# Read-only device IRQ inventory and proposed affinity plan
sudo flash-performance-tuner irq-plan

# Apply only after reviewing the plan; refused when irqbalance is active
sudo flash-performance-tuner irq-apply --profile latency

# Restore only unchanged FLASH-owned IRQ assignments
sudo flash-performance-tuner irq-restore

# Launch a single application with a process-local hybrid CPU profile
flash-performance-tuner run --profile responsive -- firefox
flash-performance-tuner run --profile throughput -- blender
flash-performance-tuner run --profile background -- file-indexer
```

The profile launcher does not use real-time FIFO/RR priorities and does not change global CPU scheduler policy. It does not inject itself into existing applications. Linux's own scheduler and Intel HFI/Thread Director continue to manage dynamic per-thread placement.

**Saved per-process/thread Governor rules:**

The per-user <code>flash-process-director.service</code> starts with an empty rules array. It applies only explicit exact-name rules to threads belonging to the logged-in user. Rules are applied to new matching threads as they appear; when a rule is changed or the service stops, FLASH restores its saved affinity/nice values only if they still match FLASH's previous writes. If a user or another program has changed the values, FLASH yields.

```bash
# Inspect and create the initially-empty rules file
flash-process-director init
flash-process-director status

# Edit ~/.config/flash-performance-tuner/process-rules.json:
{
  "version": 1,
  "rules": [
    { "match": "firefox", "profile": "responsive" },
    { "match": "steam", "profile": "performance" },
    { "match": "blender", "profile": "throughput" },
    { "match": "updatedb", "profile": "background" }
  ]
}

# Apply once or inspect the persistent service
flash-process-director apply
systemctl --user status flash-process-director.service
journalctl --user -u flash-process-director.service -f
```

The responsive profile selects primary P-core siblings where kernel topology exposes them; performance allows all P-core logical siblings; throughput uses all permitted logical CPUs including SMT; background and efficiency choose E/LP-E groups where the kernel reports them. The background profile uses a lower normal-scheduler priority (nice +5), never real-time FIFO/RR. It never writes global scheduler policy and starts with no app rules until you add them.

**FLASH VAIN hardware viewer:**

<code>flash-performance-tuner hardware</code> uses the bundled portable parser to show CPU family/model/microcode, live kernel CPU topology, SMBIOS BIOS/processor information, DIMM size/type/rate and memory capacity. Firmware serial numbers, UUIDs and asset tags are redacted; the raw DMI dump is not returned. Nova Lake-S/L recognition uses the public Linux CPU model identifiers; actual P/E/LP-E counts, SMT state and process placement are taken from the running kernel's sysfs topology, never assumed from a marketing SKU.

For the full desktop interface, install the separate Tkinter viewer and its optional hardware-probe dependencies:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-vain-viewer.sh | sudo bash
```

Launch it from the application menu or run `flash-vain-viewer`. Version 0.6.0 adds a dedicated **HWiNFO** page: CPU-Z-style `lscpu -J`/optional CPUID detail; GPU-Z-style NVIDIA VBIOS, PCIe, VRAM, clock, fan, temperature, utilization and power fields where `nvidia-smi` supports them; Intel/AMD/NVIDIA DRM identity and driver telemetry; a hierarchical HWiNFO-style hwmon sensor tree with unit conversion; verbose read-only PCI/USB capability output; and privileged SMART extended reports for validated storage device paths. Existing CPU/cache/CPUFreq, hybrid topology, DIMM/SPD, EDAC, platform, network, thermal, powercap, NUMA, IOMMU, IRQ/softIRQ, pressure and kernel-lockdown diagnostics remain. Privileged probes use PolicyKit and fixed arguments; the helper does not accept arbitrary commands or hardware addresses. Unsupported fields remain unavailable rather than inferred. The installer configures available standard MSR and SPD telemetry modules for boot-time loading. See [the viewer guide](docs/FLASH-VAIN-VIEWER.md) and [the kernel hardware-access guide](docs/KERNEL-HARDWARE-ACCESS.md) for the interface map and limitations. The GUI is separate from background services so headless installations do not need Tkinter or desktop packages.

**Adaptive PipeWire audio latency:**

The general <code>flash-kali-audio-repair.sh</code> installer downloads and installs <code>pipewire-bin</code>, the adaptive tuner and its CLI when their APT candidates are available. <code>pipewire-bin</code> supplies <code>pw-metadata</code> and <code>pw-top</code>, which the tuner uses for live quantum metadata and XRUN observations ([Debian package file list](https://packages.debian.org/trixie/amd64/pipewire-bin/filelist)). When it detects PipeWire, the repair creates and enables <code>flash-audio-latency-tuner.service</code> alongside <code>flash-audio-recovery.service</code>. Both run as the logged-in user. The tuner begins at a moderate graph quantum, increases it when the aggregate PipeWire <code>pw-top</code> ERR counter rises, and reduces it only after six stable samples. The supported range is 128–2048 frames, further constrained by PipeWire's current min/max settings; the selected latency tier sets the minimum allowed quantum. It yields if an application forces the quantum or another component changes it. On clean service stop it restores the original value only when the live value still matches the last FLASH write. It does not change ALSA mixer levels, write WirePlumber/PipeWire files, request real-time scheduling, or switch an active PulseAudio session.

```bash
flash-audio-latency-tuner status
systemctl --user status flash-audio-latency-tuner.service
journalctl --user -u flash-audio-latency-tuner.service -f
```

Disable the service to stop adaptive changes and trigger its guarded quantum restore; enable it again to resume automatic adaptation:

```bash
systemctl --user disable --now flash-audio-latency-tuner.service
systemctl --user enable --now flash-audio-latency-tuner.service
```

The manual <code>flash-audio-latency-tuner restore</code> command is for recovery after an unexpected daemon exit; stop the service before invoking it so the running tuner does not immediately apply another cycle. The graph-quantum estimate is not the same as end-to-end device round-trip latency; driver buffers, USB/Bluetooth transport, DAC/ADC and application buffering also contribute. The automatic repair uses the adaptive tuner on PipeWire; on native PulseAudio it preserves the server and only enables the separate recovery watchdog.

**VAIN playbook mapping and limits:** This is a Linux-native implementation of the playbook's OS-level ideas (workload profiles, saved per-process/thread rules, device IRQ planning, hardware telemetry, a CLI hardware viewer and recovery), not a copy of VAIN's Windows internals or a claim of feature parity. Windows-only registry controls such as HAGS/MPO and Windows shell replacement have no direct Linux equivalent. The Linux tools intentionally do not disable security updates, firewall protections or kernel mitigations. Firmware setup pages, BIOS unlocks, voltage changes, RAM timings and undocumented MSRs are not altered.

---

### One-command automatic installation

Install the FLASH Kali System & DWM Tuner directly from GitHub. Run this as your normal desktop user, without prefixing the command with <code>sudo</code>:

~~~~bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash
~~~~

The installer downloads the system tuner and CPU tuning engine, validates Python compilation and component identity, installs the command at <code>~/.local/bin/flash-kali-system-tuner</code>, and enables/starts the existing FLASH CPU performance service. It preserves a CPU service it did not install when uninstalling. By default it installs missing Picom, Mesa utilities, wmctrl and procps packages, creates <code>~/.config/systemd/user/flash-kali-dwm-tuner.service</code>, and enables that service in the logged-in user manager. The DWM service runs continuously, discovers the display environment from the current user's DWM process, prepares the isolated profile, starts Picom only when no other compositor is active, and stops only the Picom process it started when DWM exits. It also waits safely when DWM is not running, so the configuration is ready for future DWM sessions.

Options:

~~~~bash
# Install the CLI without creating/enabling the CPU background service
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash -s -- --no-cpu-service

# Skip optional Picom packages and the automatic DWM user service
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash -s -- --no-picom

# Uninstall the CLI and only a CPU service originally installed by this installer
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash -s -- --uninstall
~~~~

APT and system service installation may request your administrator password through <code>sudo</code>. The installer itself must remain unprivileged. It does not remove packages, disable existing power managers, replace another compositor, or overwrite user DWM configuration. The CPU policy controller is a root-authorized system service; the DWM/Picom session controller is an unprivileged systemd user service.

## FLASH Kali System, Hardware & DWM Tuner

<code>flash-kali-system-tuner.py</code> is the conservative top-level entry point for Kali Linux performance maintenance. It reuses the repository's existing **FLASH Adaptive Performance Tuner** rather than introducing a competing CPU or swap controller.

Run all commands from your logged-in desktop session as your normal user. Do **not** run this tool itself with <code>sudo</code>:

~~~~bash
python3 flash-kali-system-tuner.py status
python3 flash-kali-system-tuner.py apply
~~~~

**What it handles:**
- The CPU tuner prefers the <code>performance</code> governor and <code>performance</code> EPP whenever the hardware exposes them, including on battery; a confirmed temperature of 85 C or higher invokes a conservative governor/EPP or power-profile fallback. It also retains RAM/VRAM-aware worker limits and live swap policy. If the systemd performance service is already active, the system tuner does not start a second controller.
- Hardware, kernel, memory, CPUFreq, PCIe ASPM, USB low-latency peripherals, PCI runtime-PM controls, SATA link policy, Ethernet EEE, GPU driver, clocksource/clockevents, CPU idle states, thermal zones, active power managers, storage discard capability, current window manager and compositor are reported without changing them.
- The explicit gaming/low-latency hardware profile uses only native sysfs/ethtool controls: selected HID/audio/network USB devices, active GPU/NIC/audio/USB-controller runtime PM, kernel-supported PCIe ASPM performance, advertised SATA max-performance link policy and supported active Ethernet EEE. It refuses to compete with TLP, power-profiles-daemon, auto-cpufreq, tuned or intel-lpmd. Original values are saved under <code>/var/lib/flash-kali-system-tuner/hardware-state.json</code> and restored only when the current value still matches FLASH's last write. The profile can increase idle power and heat; it is opt-in. The uninstaller restores the root-owned profile first and stops if a device is missing or externally changed, preserving the recovery journal and user CLI.
- DARKSTAR-inspired <code>game inspect</code> reads Linux per-thread names, wait channels and schedstat counters to identify likely main/render/audio/network/worker roles. It is read-only and heuristic; it does not automatically pin or boost threads.
- Optional <code>--enable-trim</code> enables systemd's weekly <code>fstrim.timer</code> only after a discard-capable non-rotational block device is detected. The previous timer state is saved for restoration. It does not run <code>fstrim</code> directly or erase filesystem data.
- When suckless **DWM** is active, the managed Picom profile enables VSync, subtle low-opacity shadows, damage tracking and disables fading/full-screen unredirection. GLX is selected only when <code>glxinfo</code> confirms direct rendering and OpenGL 3.3 or newer; otherwise the profile uses XRender. VSync favours tear-free presentation over the absolute lowest possible input latency. The user's existing Picom configuration is never overwritten.
- The persistent <code>flash-kali-dwm-tuner.service</code> user service checks the session every 10 seconds, obtains X11 display variables from the current user's DWM process when needed, prepares the low-latency profile, and starts Picom only when no known compositor is active. The root CPU service applies a reversible <code>nice -5</code> boost to DWM and Picom threads only, retaining the normal Linux fair scheduler and restoring original priorities when it stops. When DWM exits, it stops only the Picom PID recorded by FLASH. If another compositor is already active, it leaves it alone.
- The DWM service waits when DWM is not active and automatically applies the profile in a later DWM session. It does not edit DWM's C source, keybindings, layouts, status bar or login command.

Examples:

~~~~bash
# Read-only report
python3 flash-kali-system-tuner.py status

# Apply the existing adaptive CPU/swap policy and prepare DWM's low-effects profile
python3 flash-kali-system-tuner.py apply

# Opt in to the weekly SSD trim timer
python3 flash-kali-system-tuner.py apply --enable-trim

# Inspect and preview native Linux hardware controls (read-only)
python3 flash-kali-system-tuner.py hardware status
python3 flash-kali-system-tuner.py hardware plan --profile gaming

# Apply the reversible device-power/latency profile (requests sudo for writes)
python3 flash-kali-system-tuner.py hardware apply --profile gaming
# Or combine it with the CPU/desktop apply:
python3 flash-kali-system-tuner.py apply --hardware-profile gaming

# Analyze a running game process without changing its threads
python3 flash-kali-system-tuner.py game inspect --pid 1234

# Restore only hardware values that still match FLASH's applied values
python3 flash-kali-system-tuner.py hardware restore

# DWM-specific profile; optionally start Picom when no compositor is active
python3 flash-kali-system-tuner.py dwm --backend auto
python3 flash-kali-system-tuner.py dwm --backend auto --start

# Monitor DWM automatically through the persistent user service
systemctl --user status flash-kali-dwm-tuner.service
journalctl --user -u flash-kali-dwm-tuner.service -f

# Restore FLASH-owned desktop/trim changes; optional hardware and CPU rollback
python3 flash-kali-system-tuner.py restore
python3 flash-kali-system-tuner.py restore --hardware
python3 flash-kali-system-tuner.py restore --cpu --hardware
~~~~

**DWM scope:** suckless DWM's layout, border, bar and keybinding settings are compiled from its C configuration. This utility does not overwrite <code>config.h</code>, patch arbitrary DWM forks, rebuild the window manager, or change the login-session command. The DWM user service automatically manages the separate Picom compositor profile; it does not pretend to make DWM's compile-time C options dynamically configurable. DWM's official documentation describes its compile-time configuration model: [suckless DWM](https://dwm.suckless.org/).

**Safety boundaries:** normal installation and plain <code>apply</code> do not alter device power policy. The explicit hardware profile writes only supported runtime sysfs/ethtool controls and keeps a root-owned rollback journal. It does not modify CPU voltage/frequency limits, GPU clocks or VRAM allocation, disable thermal controls, patch the bootloader, change HPET/NO_HZ/clocksource, disable C-states globally, perform raw MSR/PCI/MMIO writes, or remove security/update/audit services. It refuses to compete with recognized external power managers. Game-thread role analysis is read-only and heuristic. <code>--enable-trim</code> is explicitly opt-in. The DWM service runs without root privileges, preserves custom Picom files, and records the exact PID/config pair for the compositor it launches. Uninstall stops/removes only the FLASH-marked DWM user unit; a custom unit is left untouched. The DWM profile is written under <code>~/.config/flash-kali-system-tuner/</code> and only an unchanged FLASH-generated file is removed by <code>restore</code>. See [the Hyyote/DARKSTAR native port guide](docs/FLASH-KALI-HYYOTE-NATIVE-PORT.md).

The script uses Python 3's standard library. <code>picom</code>, <code>glxinfo</code>, <code>wmctrl</code>, <code>systemctl</code> and <code>sudo</code> are optional; missing utilities cause the related feature to be skipped rather than installed automatically.
---

## FLASH Kali Desktop Tuner

The separate flash-kali-desktop-tuner adds reversible Linux-native file-manager preferences, motion controls, VBlank selection and desktop recovery. It adapts the system concepts described by the [Noverse animations](https://github.com/nohuto/win-config/blob/main/visibility/docs/animations.md), [Noverse Explorer options](https://github.com/nohuto/win-config/blob/main/visibility/docs/explorer-options.md), and [Noverse DWM values](https://github.com/nohuto/win-config/blob/main/system/docs/dwm-values.md) without importing Windows registry values or running PowerShell.

### Native desktop controls

- **Thunar (Xfce):** details view, folders-first, hidden items off by default, useful path/status information and local-only thumbnails.
- **Nautilus / Nemo:** list view, local-only thumbnails where supported, clear path navigation and hidden files off by default.
- **Dolphin (KDE):** global details view, folders-first sorting, hidden items off, full paths/title bar, persistent tabs and compact non-preview rows. Per-folder overrides remain user-owned.
- **Xfce / GNOME / Cinnamon / MATE / Plasma:** native motion settings and reversible preferences where schemas exist. Unsupported keys are skipped.
- **DWM / Picom:** the optional user service and package installation are enabled only when a DWM session is detected. KWin, Mutter and Xfwm retain compositor ownership; Picom is not launched on top of them.

### Commands

All commands run as the normal logged-in user, never with sudo:

<pre><code>flash-kali-desktop-tuner status
flash-kali-desktop-tuner apply --motion full --vblank auto
flash-kali-desktop-tuner repair
flash-kali-desktop-tuner restore
flash-kali-animated-wallpaper.sh status
flash-kali-animated-wallpaper.sh pause
flash-kali-animated-wallpaper.sh resume
flash-kali-animated-wallpaper.sh stop
flash-oled-dark-mode-kali.sh status
flash-oled-dark-mode-kali.sh repair
flash-oled-dark-mode-kali.sh restore</code></pre>

The desktop tuner keeps its own preference snapshot under the user's XDG state directory. The appearance engine keeps the first-run file and Xfconf snapshot under ~/.local/state/flash-oled-dark-mode. The repair command restores the saved pre-FLASH UI settings and re-applies Fallen Angelcore Mono; restore returns to the saved original appearance.

### Wallpaper and compositor boundaries

The Fallen Angelcore wallpaper is a local 4K SVG. Supported non-Xfce X11/Wayland sessions can render a grayscale 8-second H.264 loop locally; playback pauses under fullscreen/maximized applications when the compositor/backend exposes the required state. Xfce intentionally uses its native static wallpaper because the previous transparent desktop-video overlay could disrupt xfdesktop and desktop icons. Recovery stops the old FLASH layer and restarts xfdesktop only when its environment contains the old LD_PRELOAD shim or the desktop process is missing.

The profile does not edit DWM source or config.h, change panel geometry/plugin layout, replace a user's icon/cursor theme, install a GNOME Shell extension, start Picom outside DWM, alter kernel/boot settings, change GPU clocks, or modify firmware. VBlank is a visual-stability tradeoff, not a guarantee of minimum input latency. The DWM color fragment remains a manual compile-time integration.

---

## // Android Elliot OLED pitch-black profile — CUBOT NOTE 9

### Termux-native edition — runs directly on the phone

The separate `flash-oled-dark-mode-termux.sh` runs inside Termux on the CUBOT NOTE 9 / Android 11. It does not use ADB, a PC, Shizuku, or Termux:API. Bootstrap the Termux packages and run it:

```bash
pkg update -y &&
pkg install -y curl python &&
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-termux.sh \
  -o "$HOME/flash-oled-dark-mode-termux.sh" &&
bash "$HOME/flash-oled-dark-mode-termux.sh" apply
```

By default, the script runs **without root**. It verifies the CUBOT NOTE 9 model and Android API 30, generates the 720 × 1600 black/teal wallpaper, requests shared-storage permission, and opens the image. Confirm **Set as wallpaper** in the image viewer. It opens Display settings and prints the manual steps to enable Dark theme and turn off Window, Transition, and Animator duration scales under Developer options. Android 11 blocks ordinary Termux apps from writing those protected global settings, so this mode does not pretend to change them. Choose a teal accent manually only if the CUBOT firmware exposes that control.

On an already-rooted phone, the explicitly opted-in root mode can apply those settings directly after the `su` root-manager prompt:

```bash
bash "$HOME/flash-oled-dark-mode-termux.sh" --root apply
bash "$HOME/flash-oled-dark-mode-termux.sh" --root status
bash "$HOME/flash-oled-dark-mode-termux.sh" --root restore
```

The first root-mode apply preserves the original night-mode and animation-scale values in Termux's private app storage. Reapplying does not overwrite that original snapshot. The wallpaper remains a user-confirmed Android action and is not automatically reverted. Use `--no-wallpaper` to skip wallpaper generation. The script does not change CPU/GPU tuning, brightness, resolution, refresh rate, private app themes, or system files. The Note 9 uses an IPS LCD; pitch-black styling is aesthetic and does not provide OLED pixel-level power savings.

### ADB edition — runs from a Linux PC

`flash-oled-dark-mode-android.sh` is the separate FLASH Android OLED appearance profile for the **CUBOT NOTE 9 running stock Android 11 (API 30)**. It runs on your Linux PC and controls the phone over authorized ADB. It is not a OnePlus/OxygenOS script and does not need Termux, Shizuku, root, or an app installation.

CUBOT lists the Note 9 with Android 11, a 5.99-inch 18:9 display, and the Unisoc SC9863A platform. The generated wallpaper is rendered at 720 × 1600 portrait resolution to match the panel's 18:9 aspect ratio. [CUBOT Note 9 specifications](https://cubot.net/phones/smartphones/Note9-specs/68?l=en-us) · [Display resolution reference](https://www.notebookcheck.net/Cubot-Note-9.586404.0.html). The Note 9 uses an IPS LCD, so the pitch-black styling is aesthetic and should not be expected to provide the OLED pixel-level power savings associated with emissive displays.

**Appearance and controls:**

| Area | CUBOT NOTE 9 implementation |
|---|---|
| System theme | Enables Android 11 dark mode with `cmd uimode night yes` |
| Animations | Sets window, activity-transition and animator duration scales to `0.0` |
| Wallpaper | Generates a 720 × 1600 OLED-black image with restrained teal circuit details and copies it to Pictures |
| Teal accent | No undocumented overlays are forced. Select teal manually only if this firmware exposes an accent-colour control |
| App appearance | Apps that follow Android's system dark theme use their supported dark palettes; apps with private theme engines are not forcibly modified |
| Rollback | Restores the original night-mode setting and each original animation-scale value from a per-device PC backup |

The Android dark theme and the three animation-scale settings are standard framework controls. Zero animation scales affect framework-managed transitions; they do not disable animations implemented privately by an app.

### Install from Ubuntu / Linux

On the CUBOT, enable **Developer options → USB debugging**, connect it to the PC, and approve the computer's RSA debugging prompt. If Developer options are hidden, tap **Build number** repeatedly in About phone until Android enables them; use Settings search for “USB debugging” if the menu labels differ.

The installer automatically checks the Linux host and installs missing dependencies before contacting the phone. On Ubuntu, Debian, and Kali it uses the configured APT repositories to install `adb`, `android-sdk-platform-tools-common` (Android USB udev rules), `curl`, and `python3` as required. It asks for your administrator password only when one or more host packages are missing; it does not run the Android device commands as root and does not perform a system upgrade. After the udev rules are installed, unplug and reconnect a phone that was already attached. Run this script as your normal Linux user, not with `sudo`.

```bash
tmp="$(mktemp)" &&
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-android.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" apply
result=$?
rm -f -- "$tmp"
exit "$result"
```

The first run installs `adb` automatically when it is missing, then starts the ADB server and checks for an authorized phone. You can inspect the connection afterward with `adb devices -l`. A device shown as `unauthorized` needs you to accept the RSA debugging prompt on the CUBOT.

The installer verifies that the connected device identifies itself as CUBOT NOTE 9 and reports Android 11/API 30 before changing settings. It refuses to apply the profile to a different model or Android release. It automatically selects a single authorized device; with multiple phones or emulators, pass the exact serial shown by `adb devices -l`:

```bash
bash flash-oled-dark-mode-android.sh --serial YOUR_ADB_SERIAL apply
```

The generated PNG is copied to `/sdcard/Pictures/` and Android's image attachment flow is opened. Confirm **Set wallpaper** on the phone and choose Home screen, Lock screen, or both. If the attachment flow is unavailable, open the PNG in the phone's image viewer and set it as wallpaper there.

Android 11 does not provide a universal, supported ADB interface for changing arbitrary system accent colours. The script therefore leaves private overlays and accent settings alone. Choose teal manually only if this CUBOT firmware exposes an accent-colour option.

### Check and restore

```bash
bash flash-oled-dark-mode-android.sh --serial YOUR_ADB_SERIAL status
bash flash-oled-dark-mode-android.sh --serial YOUR_ADB_SERIAL restore
```

Use the serial shown by `adb devices -l`; `YOUR_ADB_SERIAL` is a placeholder. The first-run backup is kept on the PC under `~/.local/state/flash-oled-dark-mode-android/<serial>/first-run`. Re-applying the profile preserves the original snapshot. The `status` and `restore` commands remain available even if the device's Android build changes later, so you can inspect or roll back an existing backup.

**Wallpaper rollback limitation:** Android does not provide a standard, unprivileged ADB command to export the current OEM wallpaper for exact restoration. `restore` returns the dark-mode and animation settings; choose your previous wallpaper again in the phone's wallpaper settings. The generated image remains in Pictures so it is not removed while Android may still be displaying it.

**Safety scope:** no root, Shizuku, Termux, app installs, package changes, bootloader unlock, private overlays, or system-file edits. The script requires one unambiguous authorized ADB device, checks the CUBOT/NOTE 9 identity and Android API 30 before applying, saves original settings first, verifies each change, and rolls settings back if an apply operation fails. It does not change CPU/GPU settings, refresh rate, brightness, resolution, fonts, launcher layout, fingerprint animation, or app-specific themes.


### FLASH Windows Gaming control center

Launch the installed graphical control center with `flash-windows-gaming-kali-ui`. Its Home page starts before hardware probes finish; **Compatibility** audits the local runtime and graphics stack, while **Performance** reports read-only CPU, memory, GPU and load telemetry. Startup errors are logged to `~/.local/state/flash-windows-gaming-kali/ui-startup.log` (or the configured `XDG_STATE_HOME`). See [the full gaming guide](docs/FLASH-WINDOWS-GAMING-KALI.md).
