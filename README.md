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

The project currently includes an automated **Discord Phoenix + Sunbird installer**, an **Elliot Alderson / Mr. Robot desktop setup script and live desktop widgets**, a **ThinkPad battery manager**, a **Linux-native audio enhancement installer**, and a separate **Kali Dummy Output audio repair tool**. It now also includes a **Mr. Robot application suite** that inventories existing Kali tools, installs only missing packages, and builds an **Applications → Mr. Robot** menu. The audio tools detect hardware, install appropriate Linux audio packages/firmware, and recover the active PipeWire or PulseAudio user session without forcing a sound-server migration.

### Mr. Robot application menu

Install it on Kali as your normal user:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-mrrobot-app-suite.sh -o /tmp/install-flash-mrrobot-app-suite.sh && bash /tmp/install-flash-mrrobot-app-suite.sh install
```

The installer checks existing package state first and skips APT entirely when the selected tools are already installed. See [the full guide](docs/FLASH-MRROBOT-APPLICATION-SUITE.md).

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
| <code>flash-geforcenow-kali.py</code> / <code>install-flash-geforce-now-kali.sh</code> | Kali Linux launcher with FLASH browser and diagnostics, official NVIDIA native-menu integration (automatic network tuning + optional Feral GameMode and Gamescope FSR/NIS), kernel-native Xbox 360 / DualShock 4 / DualSense remapping with per-device profiles, and adaptive CAKE/fq_codel QoS | Available |
| <code>docs/FLASH-GEFORCE-NOW-KALI.md</code> | Installation, controller support, NVIDIA network testing, server-location guidance, Ultimate membership links, Kali support limitations and uninstall procedure | Available |
| <code>flash_gfn_hid_service.py</code> + <code>systemd/flash-geforce-now-controller.service</code> | Single evdev-to-UHID controller service with virtual HID devices, per-controller profiles, hotplug/state resync and OS/Chromium integration | Available |
| <code>tests/test_flash_gfn_unified_hid.py</code> / <code>tests/test_flash_gfn_controller_bridge_install.py</code> / <code>tests/test_flash_gfn_ultimate_network.py</code> | HID descriptor/report, standard button/axis mapping, profile validation, hotplug resync, installer, Ultimate bandwidth and network-diagnostics regression tests | Available |
| <code>tests/test_flash_geforcenow_kali.py</code> / <code>tests/test_flash_geforcenow_kali_install.py</code> | Unit and installer-contract regression tests for the FLASH GeForce NOW Kali integration | Available |
| <code>install-discord-phoenix-sunbird-kali.sh</code> | Automated Discord Phoenix + Sunbird installation, loader recovery, and desktop shortcut creation | Available |
| <code>flash-mrrobot-kali.sh</code> | Mr. Robot desktop setup for MATE/XFCE, bundled wallpaper, and Kali Undercover compatibility | Available |
| <code>install-flash-mrrobot-app-suite.sh</code> / <code>flash_mrrobot_apps.py</code> | Inventory-first Kali application installer and dedicated Mr. Robot menu with launchers for recon, web, network, wireless, forensics, reverse engineering, Android, and defensive tools | Available |
| <code>docs/FLASH-MRROBOT-APPLICATION-SUITE.md</code> / <code>tests/test_flash_mrrobot_apps.py</code> | Installation guide, package behavior, XDG menu lifecycle, and regression tests | Available |
| <code>flash-elliot-desktop-widgets.sh</code> / <code>flash-elliot-widget-data.py</code> | Single Windows 10-inspired Conky performance HUD for Kali Undercover Mode, shared 5-second telemetry cache, and safe all-local-user uninstaller | Available |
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
| <code>flash-intel-color.sh</code> | Headless CLI for persistent display color, connector profiles, MPV video presets and a root-owned Intel i915/Xe boot Auto-Tune service | Available |
| <code>flash_intel_autotune_service.py</code> / <code>systemd/flash-intel-autotune@.service</code> | Root-owned, per-user boot service for capability-bounded Intel graphics Auto-Tune and persistent MPV user-profile management | Available |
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
| <code>flash-nvidia-driver.sh</code> / <code>flash_nvdriver_manager.py</code> | NVIDIA PCI inventory, isolated synthetic PCI simulation, kernel-backed VKMS virtual display tests, pinned MIT nvdriver source, offline checks, kernel build/staging, and guarded persistent PRIME DRM/KMS or compute-only secondary-dGPU installation | Available |
| <code>flash_hybrid_gpu.py</code> / <code>install-flash-hybrid-gpu.sh</code> | Intel-host QEMU/KVM hybrid virtualization with a VirGL 3D VirtIO guest GPU, truthful PCI inventory, QCOW2 creation and safe guest launch | Available |
| <code>install-flash-nvdriver-kali.sh</code> / <code>uninstall-flash-nvdriver-kali.sh</code> | One-command Kali/Debian NVIDIA installer and owned-helper-safe uninstaller, with native 580.x DRM/KMS + PRIME profile by default and compute-only fallback | Available |
| <code>flash-nvidia-offload</code> | Per-application NVIDIA PRIME render-offload launcher for GLX, Vulkan and EGL applications | Available |
| <code>flash_nvidia_display.py</code> | NVIDIA-owned DRM connector inventory and capability-checked Xorg Reverse-PRIME output-provider attachment | Available |
| <code>install-flash-igpu-control-panel.sh</code> | One-command Kali/Debian installer for the headless Intel/AMD graphics CLI and persistent Auto-Tune service | Available |
| <code>flash_gpu_control_backend.py</code> | Intel/AMD/NVIDIA PCI graphics detection, telemetry and capability-gated vendor controls; hardware capabilities are never guessed | Available |
| <code>flash_intel_kernel_backend.py</code> | Intel DRM telemetry, guarded Xe/i915 frequency writes, validated boot-time iGPU/backlight restoration, bounded AMD DPM/power-cap writes, restricted EVDI virtual outputs and sanitized inventory | Available |
| <code>flash_fan_control_backend.py</code> | Read-only inventory of laptop/desktop hwmon fan RPM, alarms, and exposed PWM channels; reports standard fancontrol tooling without overriding OEM curves | Available |
| <code>flash_intel_display_backend.py</code> | EDID/CTA HDR10, HLG and HDR10+ capability parsing, DRM connector inventory, allowlisted connector properties, ICC validation and colord mapping | Available |
| <code>flash_intel_memory_backend.py</code> | Read-only GPU VRAM/GTT accounting, explicit Graphics Stolen Memory ranges and DedicatedSegmentSize explanation | Available |
| <code>flash_intel_gaming_backend.py</code> | Per-game Mesa/MangoHud profiles, Gamescope FSR/NIS wrappers and clearly marked native DLSS/FSR/XeSS preferences | Available |
| <code>flash_intel_color_pipeline.py</code> | Tested hue/saturation CTM matrix construction, composition and RandR S31.32 conversion | Available |
| <code>flash-intel-ctm.c</code> | Unprivileged XRandR CTM probe/set helper with read-back verification and cloned-output protection | Available |
| <code>flash_intel_ddc.py</code> | DDC/CI external monitor discovery, VCP parsing and bounded brightness/contrast/RGB gain/black-level controls | Available |
| <code>flash-oled-dark-mode-kali.sh</code> | Reversible Windows 10 Light OLED desktop, white canvas, classic blue accent, compositor and Explorer-equivalent file-manager profile | Available |
| <code>flash-kali-display-dpi.py</code> / <code>flash-kali-display-dpi</code> | Persistent 96-DPI / 100% desktop override; disables supported HiDPI scaling and enables GPU/display full-stretch panel fitting where the driver advertises it, with login autostart and ownership-safe restore | Available |
| <code>install-flash-kali-display-dpi.sh</code> | Focused one-command installer for the persistent DPI override only; no packages, CPU service or system hardware tuner | Available |
| <code>flash-performance-tuner.py</code> + <code>flash-hardware-scheduler.py</code> + <code>flash-linux-runtime.py</code> | Integrated maximum-frequency CPU policy, hardware-aware workload placement, idle/IRQ telemetry, DWM watcher, session runtime and RAM-based service-host cgroups | Available |
| <code>flash-hardware-scheduler.py windows11</code> / <code>docs/FLASH-WINDOWS11-SCHEDULER.md</code> | Windows 11-inspired High/Medium/Low/Utility QoS translation using Linux HFI/ITMT/AMD CPPC, P/E placement and per-workload UCLAMP; no Windows scheduler emulation | Available |
| <code>flash-startup-manager.py</code> + <code>docs/FLASH-STARTUP-MANAGER.md</code> | Reversible XDG autostart profiles, protected desktop/session components, allowlisted optional system-service controls, and read-only per-user process memory inventory | Available |
| <code>tests/test_flash_startup_manager.py</code> | Startup classification, protected-component contracts, reversible user overrides, conflict-safe restore and optional-service allowlist tests | Available |
| <code>flash-cachyos-scheduler.py</code> + <code>systemd/flash-cachyos-scheduler.service</code> | Root-owned detection and configuration of exposed BORE sysctls and installed CachyOS sched-ext schedulers through scx_loader/scxctl, with boot-aware rollback | Available |
| <code>systemd/user/flash-hardware-scheduler-noise.service</code> | User-scoped X11 foreground/background timer-slack coalescing with per-thread identity tracking and conflict-safe restore; Wayland/no-EWMH stays observe-only | Available |
| <code>docs/FLASH-CACHYOS-SCHEDULER.md</code> + <code>tests/test_flash_cachyos_scheduler.py</code> | CachyOS BORE/sched-ext modes, kernel capability gates, tickless prerequisites, reboot idempotency and recovery tests | Available |
| <code>install-flash-memory-guardian.sh</code> | SHA-256-verifying installer for boot-enabled root-owned zram setup | Available |
| <code>assets/flash-memory-guardian.tar.xz</code> | Bundled Memory Guardian engine, systemd oneshot unit, tests and operations documentation | Available |
| <code>flash_memory_adaptive.py</code> + <code>systemd/flash-memory-adaptive.service</code> / <code>systemd/flash-memory-adaptive.timer</code> | Root-owned 30-second memory PSI, process RSS growth, swap-out and zram-pool controller; reversible swappiness/page-cluster policy, ownership-gated zram <code>mem_limit</code> tuning and guarded disk-swap fallback | Available |
| <code>docs/FLASH-MEMORY-ADAPTIVE.md</code> + <code>tests/test_flash_memory_adaptive.py</code> | Adaptive thresholds, hysteresis, swapfile safeguards, administrator-override handling and regression tests | Available |
| <code>flash-hardware-scheduler.py</code> | Intel/AMD-aware process placement, Windows 11-inspired QoS roles, CPU hybrid/ISA/NPU/TPU discovery, Linux system/idle/IRQ telemetry, kernel-thread inventory and reversible IRQ-affinity controls | Available |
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
| <code>assets/flash-network-adapter-tuner.tar.xz</code> | SHA-256-pinned source bundle for the FLASH Kali Ethernet/Wi-Fi adapter tuner, setup installer, service, timer and tests | Available |
| <code>install-flash-network-tuner.sh</code> | One-command bootstrap installer that downloads the verified bundle, installs dependencies, applies the selected profile and enables boot-time reconciliation | Available |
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
| <code>flash-win10-android-termux.sh</code> | Windows 10-inspired wallpaper for Home/Lock screens, Termux:API integration, reversible root/Shizuku tuning, safe Developer Options profile, diagnostics and restore | Available |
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

### Windows PC ADB edition — no Termux

This edition installs a **purpose-built Windows 10 / Metro-style Android Home launcher** on the **CUBOT Note 9 running Android 11 / API 30**. It uses Google's Android Debug Bridge (ADB); it does not require Termux, Shizuku, Magisk or root for the supported appearance changes.

1. On the phone, enable **Developer options → USB debugging**. Keep the phone unlocked and accept the USB debugging RSA prompt for this PC. This is the only required phone-side authorization.
2. Connect the phone with a data-capable USB cable.
3. Download the [single-file Windows launcher](https://github.com/flashhez777/linux-tools/blob/main/flash-win10-android11-cubot-note9.bat).
4. Double-click it. The launcher downloads its PowerShell installer into `%LOCALAPPDATA%\FLASH\Windows10Android`. The installer downloads Google's official Windows Platform-Tools if ADB is not installed, detects the phone, and stops if the connected model or Android version does not match.
5. The installer downloads the signed FLASH Windows 10 launcher APK and SHA-256 sidecar from the repository release, verifies the APK, installs it over ADB, configures it as the default Home app, and launches it.
6. The installer grants and verifies Android 11's `READ_EXTERNAL_STORAGE` permission through the already-authorized ADB shell. This is required by Android 11's `WallpaperManager.getDrawable()` API to read the existing wallpaper for rollback; the app does not request `MANAGE_EXTERNAL_STORAGE` / all-files access. On first launch the APK backs up the current system/Home wallpaper, generates a high-resolution Windows 10 blue-logo wallpaper sized for the phone, and applies it to both Home and Lock screens through Android's `WallpaperManager`. It also displays installed apps as Windows-style tiles. No Square Home download or wallpaper picker confirmation is needed.

The same installer supports:

```powershell
.lash-win10-android11-cubot-note9.bat
.lash-win10-android11-cubot-note9.bat -Mode Status
.lash-win10-android11-cubot-note9.bat -Mode Launcher
.lash-win10-android11-cubot-note9.bat -Mode Restore
```

The first-run settings backup is stored at `Documents\FLASH\Android11-Windows10\<serial>\first-run.json`. The launcher keeps its original system/Home wallpaper backup in its private app data. Restore returns the original Home wallpaper to both Home and Lock screens, restores the backed-up Android animation/debug settings, and selects the previous Home activity. A separately configured OEM Lock wallpaper cannot be read independently by this unprivileged backup; it will be replaced by the saved Home image during restore.

### Linux host ADB edition — no Termux

Run this on Kali or another Debian-based Linux host. It installs host-side ADB if missing, downloads and verifies the launcher APK, installs it, applies the supported settings, sets the default Home app, and launches it:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-win10-android11-cubot-note9-linux.sh \
  -o flash-win10-android11-cubot-note9-linux.sh &&
chmod 700 flash-win10-android11-cubot-note9-linux.sh &&
./flash-win10-android11-cubot-note9-linux.sh --apply
```

Status and restore:

```bash
./flash-win10-android11-cubot-note9-linux.sh --status
./flash-win10-android11-cubot-note9-linux.sh --restore
```

If more than one device is connected, specify the serial with `--serial DEVICE_ID`. Enable USB debugging and accept the RSA prompt on the phone first.

**Scope:** the custom launcher, wallpaper, Android light-mode preference, animation scales and touch/pointer/key debug overlays are configured automatically. The CUBOT/AOSP status bar, notification shade/Quick Settings, Settings app, Recents, system dialogs and lock-screen framework are protected Android components and are not replaced with Windows binaries. A full framework replacement needs a compatible custom ROM/system image, not an ordinary ADB install. The host installer does not root, unlock the bootloader, or flash firmware.

**Troubleshooting:** if ADB reports `unauthorized`, unlock the phone and accept the RSA prompt. If multiple devices are connected, use the Windows `-Serial` option or Linux `--serial` option. If the launcher APK release is not available yet, the build/publish workflow has not completed; run the installer after the release asset appears.

### Windows 10-style Android appearance

Run this directly from **Termux**. The script generates a Windows 10-inspired PNG at the detected display resolution, then applies it to both the Home screen and Lock screen through Android's `WallpaperManager` using the official `termux-wallpaper` command:

```bash
pkg install -y curl
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-win10-android-termux.sh \
  -o "$HOME/flash-win10-android-termux.sh" &&
chmod 700 "$HOME/flash-win10-android-termux.sh" &&
bash "$HOME/flash-win10-android-termux.sh" --auto
```

Wallpaper support requires both the `termux-api` command-line package (the script installs it if missing) and the separate **Termux:API Android companion app**, installed from the same source/signing channel as Termux. The script serves its generated PNG over a short-lived localhost HTTP endpoint, checks the WallpaperManager success response for each screen, and shuts the temporary server down. If the companion app is missing or signature-mismatched, it reports the issue and opens its installation page. Some OEMs may deny lock-screen wallpaper updates.

The Android performance profile runs only with already-authorized **Magisk/SU root** (UID 0) or **Shizuku `rish` shell** (normally UID 2000). Root is explicitly detected and requested through the normal SU authorization flow; Shizuku is not represented as full root. A Termux script cannot grant itself root or bypass a Magisk denial. Without either privilege, the wallpaper can still be applied, but protected settings are left unchanged.

To install the official Magisk manager APK from Termux, run:

```bash
bash "$HOME/flash-win10-android-termux.sh" --magisk-prepare
```

The script verifies the official GitHub release SHA-256, opens Android Package Installer, waits for Package Manager to report `com.topjohnwu.magisk`, and then opens Magisk. Approve the install in Android; on first use Android may require you to allow Termux as an app-install source. If Termux is suspended while the installer is onscreen, return to Termux and run `bash "$HOME/flash-win10-android-termux.sh" --magisk-resume`. That command verifies the installed package before opening Magisk.

**Installing the manager APK is not rooting the phone.** Initial root still requires an unlocked bootloader, the stock firmware image matching the exact installed build, the correct image type and partition, patching in Magisk, and a device-specific flash procedure. Bootloader unlocking may erase user data. The script will not silently grant unknown-app permission, unlock the bootloader, erase data, guess a partition, flash firmware, or reboot.

The reversible allowlist sets the three framework animation scales to `0`, enables the Developer Options switch, restores standard background-process behavior (`-1`), keeps **Don't keep activities** disabled, keeps forced GPU rendering/4x MSAA disabled, keeps hardware overlays enabled, and turns off touch/pointer/key-press debug overlays. Each write is read back. Unsupported OEM settings are reported rather than silently claimed as successful. It does not change ADB authentication, security controls, thermal limits, CPU voltages, package states, or every OEM-specific setting.

Square Home remains an optional manual launcher step for the Windows 10/Metro tile home screen. Android requires the user to install and select a third-party launcher; a Termux script cannot silently replace the system Home app or re-skin every protected Settings/status-bar component.

Inspect the device and permission state:

```bash
bash "$HOME/flash-win10-android-termux.sh" --report
```

Restore the Android settings saved on first apply:

```bash
bash "$HOME/flash-win10-android-termux.sh" --restore
```

The previous wallpaper is not backed up by Android's Termux:API interface; choose the prior image again in Wallpaper settings to undo the wallpaper change. The setting backups are retained if any restoration write fails.

### Magisk root preparation — device-specific flash required

Download and open the latest **official** Magisk APK from `topjohnwu/Magisk`. The preparation mode reads GitHub's official latest-release metadata, accepts only the official `Magisk-v*.apk` asset, validates its published SHA-256 digest, stores a private device/build/bootloader report, and opens Android's package installer:

```bash
bash "$HOME/flash-win10-android-termux.sh" --magisk-prepare
```

This installs only the Magisk **manager APK** after the user confirms Android's package-install prompt. It does not install root by itself. Initial Magisk installation requires an unlocked bootloader, identifying whether the device uses `boot`, `init_boot`, `vendor_boot`, or `recovery`, patching the exact stock image for the installed build inside Magisk, and flashing the matching partition using the device's documented procedure. Never flash an image patched on another phone. Bootloader unlocking commonly factory-resets the device; make a complete backup first.

The script deliberately does not unlock the bootloader, disable verified boot, guess a partition, flash boot images, or reboot immediately after installing the APK. Those actions cannot be made universal or safe from a Termux process. After the correct image has been flashed and Magisk is installed, Magisk may request its own environment setup/reboot. A separately requested `--reboot` is guarded by a verified UID-0 root check and a typed `REBOOT` confirmation:

```bash
bash "$HOME/flash-win10-android-termux.sh" --reboot
```

For **CUBOT Note 9**, the official download center lists multiple firmware releases (B041C V01, V02 and V03). Match the installed `ro.build.display.id` / build fingerprint from `--magisk-prepare` to the exact official package; do not assume V03 is installed merely because it is the newest listed release. Use the [CUBOT Note 9 official download center](https://cubot.net/Support/id/68/cid/18?l=en-us).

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

## // Intel display color tuning and headless graphics Auto-Tune

FLASH Intel graphics management is now a **headless CLI**. The installer does not install or start the Tkinter control-center window or create desktop shortcuts. Run it from the normal logged-in desktop account, not with a root shell; it requests elevation only for fixed systemd/helper operations.

Install or repair the full tool:

```bash
tmp="$(mktemp)" &&
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-intel-color.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" repair
flash_exit_code=$?
rm -f -- "$tmp"
exit "$flash_exit_code"
```

The root-owned `flash-intel-autotune@USERNAME.service` starts at boot and reapplies saved policy every 30 seconds. It manages Intel `i915`/`xe` frequencies within kernel-advertised bounds, AMD `amdgpu` DPM (`auto` / `high` / `low` for balanced / performance / battery), and optional AMD/NVIDIA power caps explicitly saved against a PCI BDF. Default `auto` mode adapts to AC/battery state. The daemon does not write firmware, MSRs, MMIO, debugfs, arbitrary kernel memory or undocumented driver settings.

Set optional power caps only after checking the target GPU's cooling and driver limits. FLASH verifies the active driver's minimum and maximum on every cycle; it does not automatically raise a power limit:

```bash
# Replace BDF and watts with a supported value for the selected GPU
~/.local/bin/flash-intel-color.sh autotune gpu-limit set 0000:01:00.0 180
~/.local/bin/flash-intel-color.sh autotune show
~/.local/bin/flash-intel-color.sh autotune gpu-limit clear 0000:01:00.0
```

```bash
# Inspect the saved policy and service state
~/.local/bin/flash-intel-color.sh autotune show

# Set a persistent policy; takes effect immediately and at later boots
~/.local/bin/flash-intel-color.sh autotune set-profile auto
~/.local/bin/flash-intel-color.sh autotune set-profile balanced
~/.local/bin/flash-intel-color.sh autotune set-profile performance
~/.local/bin/flash-intel-color.sh autotune set-profile gaming
~/.local/bin/flash-intel-color.sh autotune set-profile battery

systemctl status "flash-intel-autotune@$(id -un).service"
journalctl -u "flash-intel-autotune@$(id -un).service" -b --no-pager
```

Global and per-output gamma settings persist in the user's configuration directory and restore at X11 login. For example:

```bash
~/.local/bin/flash-intel-color.sh set --brightness 4 --contrast 108 --gamma 1.05
~/.local/bin/flash-intel-color.sh set --red 105 --green 100 --blue 94
~/.local/bin/flash-intel-color.sh status
~/.local/bin/flash-intel-color.sh apply
```

Accepted output modes and allowlisted connector settings can be persisted with `save-display` and `save-connector-property`. The user-session restore hook waits for XRandR, then restores display mode, connector signalling, gamma LUT and saved hue/saturation/white-point CTM. Wayland color and display configuration remain owned by the compositor; a pre-login root service cannot safely replace that session pipeline.

MPV video settings are stored in the user's `mpv.conf` and applied by MPV during playback:

```bash
~/.local/bin/flash-intel-color.sh autotune video show
~/.local/bin/flash-intel-color.sh autotune video set-profile Standard
~/.local/bin/flash-intel-color.sh autotune video set-profile Cinema
~/.local/bin/flash-intel-color.sh autotune video set-profile Vivid
~/.local/bin/flash-intel-color.sh autotune video set-profile Low-light
~/.local/bin/flash-intel-color.sh autotune video set-profile Natural
```

These are persistent MPV settings, not system-wide filters for every video application. AMD/NVIDIA power caps and AMD DPM use kernel/driver interfaces; Intel frequency policy and compatible system power profiles are handled by the same root service. Display gamma, CTM and mode restore stay in the display-session hook. NVIDIA PowerMizer/Digital Vibrance, monitor DDC/CI, ICC activation and per-game Vulkan/Mesa/Gamescope choices remain session, monitor or application scoped. Fan PWM writes are intentionally excluded from automatic root tuning.

Full CLI and persistence documentation: [docs/FLASH-INTEL-HEADLESS.md](docs/FLASH-INTEL-HEADLESS.md).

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

### Former graphical panel

The former Tkinter graphics control center is no longer installed or launched by FLASH Intel Color Tuner. The headless CLI exposes the supported persistent workflows: Intel i915/Xe Auto-Tune, display gamma/color settings, saved X11 display/connector profiles and MPV video presets. The former Tkinter control-center source and GUI-only test suite have been removed from the repository. No desktop shortcut or GUI dependency is installed. Cross-vendor capability research remains available in [the NVIDIA-to-Intel Linux feature-parity notes](docs/intel-graphics-nvidia-feature-parity.md).

## // Windows 10 Light OLED Workstation — Kali/Linux only

**FLASH Windows 10 Light OLED** is a reversible, Linux-native full graphical-desktop takeover inspired by Windows 10 22H2. It applies the Windows 10 Light palette, square controls, custom icons and cursor, 4K Hero wallpaper, login sounds, Explorer-style file handling and native Windows-style applications. On Xfce, a dedicated Tint2 taskbar replaces the visible Xfce panel after Tint2 is confirmed running: bottom full width, 40px high, with Start, Search, Task View, pinned applications, running-window buttons, notification area and clock. A separate FLASH GTK Start menu provides pinned tiles, app search and an All apps catalogue. Win opens Start; Win+S opens its search field; Win+Tab opens FLASH Task View. This PC and Recycle Bin desktop shortcuts replace the Linux-named desktop labels, and Kali Undercover's appearance toggle is hidden through a reversible user-level override. The original Xfce panel settings and plug-in arrays are retained untouched for explicit rollback.

This recreates supported Windows 10 appearance patterns through native Linux components. It does **not** install or run Microsoft's Windows shell binaries. Xfwm4/KWin remain the actual Linux window managers; FLASH Explorer becomes the preferred user File Manager on Xfce, while Thunar remains installed as a system package and fallback. Dolphin/Nautilus remain the native file managers on their respective desktops.

### Automated Xfce installer

Install and apply the Windows 10 desktop profile from a Kali/Xfce session with one command:

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows10-xfce.sh \
  -o "$tmp"
bash -n "$tmp"
bash "$tmp"
```

The repository's public source can be downloaded without GitHub credentials. For a private fork, authenticate with `gh auth login`, then use:
```bash
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/OWNER/REPOSITORY/contents/install-flash-windows10-xfce.sh?ref=main' | bash
```
The installer prefers the authenticated Contents API when a token is available and uses the raw URL for public source otherwise.

Run it as your normal desktop user, **not** with `sudo`. The installer checks the distribution and Xfce session, downloads and syntax-validates the latest FLASH profile, installs only missing prerequisites through apt (asking for administrator approval only when needed), installs the profile under `~/.local/bin`, and runs its persistent `install --desktop xfce` configuration. It downloads the Windows 10 Hero wallpaper and pinned cursor artwork through the profile's existing installer. To avoid package installation entirely, pass `--skip-dependencies` when all prerequisites are already installed.

The installer installs the dedicated Tint2 taskbar and FLASH Start/Task View applications. Tint2 owns the visible **bottom, full-width, 40px taskbar** with Start, Search, Task View, pinned apps, running-window buttons, notification area and clock. FLASH Start is a custom GTK application with pinned tiles, app search and an All apps list; it does not depend on Whisker or Xfce App Finder. The existing Xfce panel process is stopped only after Tint2 has started successfully. Its Xfconf geometry, plug-in ID arrays, launchers, tray and clock are not modified; the first-run snapshot remains available for rollback. Explicit restore stops the owned Tint2 process and restarts the original Xfce panel. The installer also selects the Windows 10 GTK and Xfwm4 themes.

The profile remains reversible:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
~/.local/bin/flash-oled-dark-mode-kali.sh restore
```

### Full Windows 10 system icons and sounds

The Xfce profile installs the FLASH-authored `FLASH-Windows10-Light` SVG icon theme and selects it as the active user icon theme, overriding Kali's default icon theme for the current desktop session. The theme contains **375 unique icon names** across the standard Freedesktop contexts: applications, categories, devices, MIME/file types, places, actions and status. It covers Windows-style Start, Explorer/Thunar, Task Manager, Settings, common Kali/Xfce utilities, security and network tools, browsers, Office-like documents, folders, This PC, fixed/removable drives, USB/SD, printers, cameras, audio, Bluetooth, battery, update, lock and status indicators. Its index inherits only generic `hicolor`; it does not inherit Adwaita, Numix or another Kali/desktop icon theme. That means unmatched icon IDs fall back to generic `hicolor`, not the Kali icon artwork. Applications that embed absolute image paths or ship private icon resources can still retain their own artwork; the profile does not overwrite system files under `/usr/share/icons` or remove Kali packages.

The sound theme uses **original FLASH-generated** Windows 10-inspired event sounds by default, so startup and desktop feedback work even when no Windows partition is mounted. The local generator writes stereo 48 kHz, 16-bit PCM WAV files for startup/logon, logoff, window open/close/minimize/maximize, navigation and button feedback, menus, dialogs, notifications, device insertion/removal, recycle/trash and file-operation completion. It is an original procedural sound design, not an extract or recording of Microsoft's proprietary Windows sounds. The Xfce session selects the `FLASH-Windows10` XDG sound theme, enables libcanberra event/input feedback and plays `desktop-login` after graphical login.

**Optional authentic Microsoft WAV import:** when the user has a local Windows installation mounted, the installer imports valid files from its `Windows/Media` directory and maps the Windows startup, navigation, warning, notification, error, device, recycle and completion sounds over the generated defaults. These files are never bundled in the FLASH repository. When the Windows partition is mounted somewhere else, set the path explicitly and reapply the profile:

```bash
FLASH_WINDOWS_MEDIA_DIR="/mnt/windows/Windows/Media" \
  ~/.local/bin/flash-oled-dark-mode-kali.sh install --desktop xfce
```

With a local `Windows Logon.wav`, the startup event uses that original recording; otherwise it uses the original FLASH-generated startup chime. With `Windows Navigation Start.wav`, Thunar folder/navigation events use that local Windows sound; otherwise they use the generated Windows 10-inspired navigation click. The small user-local GTK 3 module is restricted to the Thunar process. It covers Thunar row/icon activation and navigation controls via the distinct `window-inactive-click` event, avoiding reuse of the generic `button-pressed` event ID. The module does not instrument other GTK applications.

The module is placed in `~/.local/lib/gtk-3.0/modules` and registered for the next Xfce session. Log out and back in (or restart Thunar after the GTK environment is loaded) to activate it. GTK/libcanberra can only play events emitted by the application or toolkit; it does not turn every Linux UI action into a Windows sound. Thunar 4.21.6 and later also provide native libcanberra sounds for supported file-operation/trash events; the FLASH module supplies the file-manager navigation click independently. The profile does not replace or force-upgrade Thunar.

`restore` rolls back the icon theme, generated/imported sound directory, GTK module, session environment, startup autostart and Xfconf settings.

### Native Windows 10-style shell applications

The Xfce profile installs nine user-scoped GTK applications under `~/.local/lib/flash-windows10/apps` and launchers under `~/.local/bin`. They are Linux-native programs; they do not bundle or pretend to be Microsoft Windows executables.

| Application | Command | Integrated behavior |
|---|---|---|
| File Explorer | `flash-explorer` | Windows-style Quick access, This PC, folder tree, address bar, search, details list, navigation history, multi-select, clipboard operations, rename, Recycle Bin and Properties. It is registered as the preferred Xfce File Manager and default `inode/directory` handler. |
| Task Manager | `flash-task-manager` | Live processes, CPU, memory, swap, disk, startup entries, user totals, details and user services. `Ctrl+Shift+Esc` opens it. End Task asks for confirmation and sends SIGTERM only to a process the current user is allowed to manage. |
| About Windows | `winver` | Windows 10-style About dialog showing the real Kali/Debian release, Linux kernel, architecture, desktop and session. It explicitly identifies the Windows 10 appearance as a Linux profile. |
| Desktop Window Manager | `flash-dwm` | Full user-level Xfwm4 control panel: built-in composition, VBlank (`auto`/`glx`/`xpresent`/`off`), full-screen unredirect, shadows, click/focus-stealing behavior, titlebar and maximize rules, snap resistance/width, edge tiling, center/pointer placement and placement ratio, Alt+Tab/minimized-window cycling, inactive/frame/popup/move/resize opacity, and focus/double-click timing. VBlank and double-click thresholds require an Xfwm4 restart; the panel does not force a restart or launch a competing compositor. Suckless DWM/Picom tuning remains separate. |
| Windows Media Player | `flash-media-player` | GStreamer audio/video playback, embedded video sink when available, playlist, play/pause, stop, previous/next, seek and volume. Playback capability depends on installed GStreamer plugins and the media format. |
| Photos | `flash-photo-viewer` | Image browsing, previous/next, fit, zoom, rotate, slideshow, fullscreen and file metadata. Image decoding depends on installed GdkPixbuf loaders. |
| Settings | `flash-settings` | Windows-style category hub for native display, sound, Bluetooth, network, appearance, startup, accessibility, firewall, package-manager and system-information tools. Missing host tools are shown disabled rather than guessed or installed silently. |
| Run | `flash-run` | Compact Run dialog for applications, paths and URLs. Input is parsed into an argv list and launched without shell evaluation; recent entries are stored in the user's XDG data directory. |
| Snipping Tool | `flash-snipping-tool` | Region, active-window and full-screen capture through Xfce Screenshooter, Spectacle, GNOME Screenshot or Flameshot when present; optional delay and clipboard copy. |



### Windows 10 keyboard and desktop behavior

The Xfce integration adds these familiar Windows-key bindings when the corresponding custom shortcut slot is free:

| Shortcut | Linux-native action |
|---|---|
| `Win+E` | FLASH File Explorer |
| `Win+R` | FLASH Run dialog |
| `Win+I` | FLASH Settings hub |
| `Win+S` | FLASH Start menu, focused in app-search mode |
| `Win+Shift+S` | FLASH Snipping Tool |
| `Win+V` | Xfce Clipman clipboard history (when `xfce4-clipman` is installed) |
| `Win+L` | Lock the current session through `xflock4` |
| `Win+Tab` | FLASH Task View: open windows and virtual desktops |
| `Win+Left/Right` | Snap the active window to the left/right half |
| `Win+Up` | Maximize the active window |
| `Win+D` | Show the desktop |
| `Win+Ctrl+Left/Right` | Move to the previous/next virtual desktop |
| `Ctrl+Shift+Esc` | FLASH Task Manager |

The Xfce bootstrap installs `xfce4-screenshooter` and `xfce4-clipman` only when missing. Debian's Clipman package supplies its own XDG session autostart entry and the `xfce4-clipman-history` executable, so FLASH does not create a duplicate process or add a panel item. Tint2 provides the visible taskbar; the underlying Xfce panel configuration and plug-in arrays are preserved, not reconfigured. Win+S opens the FLASH Start menu with its search field focused. Win+Tab opens the FLASH Task View window/workspace switcher using EWMH window-manager commands.

Shortcut management is transactional. The first apply stores the original Xfconf values in `~/.local/state/flash-windows10-experience/shortcuts.json`. Existing custom bindings are treated as user-owned and left unchanged. During restore, FLASH only resets or restores a value when it still equals the value FLASH installed. When a user has changed a binding after installation, the recovery utility and its manifest are retained so the remaining shortcut can be restored later.

### Settings hub limits

The Settings hub is a launcher for native Linux controls, not a second privileged configuration service. Each category checks whether its backing application exists; unavailable controls are disabled and identified. Package installation, firewall changes, account administration, system services and kernel policy remain under the host distribution's normal authorization model.

For the upstream project survey, licences, feature mapping and integration decisions, see [the Windows 10 ecosystem audit](docs/FLASH-WINDOWS10-ECOSYSTEM-AUDIT.md).

**Windows 10-style Explorer context menu:** right-click a selected file or folder for Open, Open in new window, Open with, Cut, Copy, Paste, Rename, Move to Recycle Bin and Properties. The Open with submenu offers **Windows Media Player** for supported audio/video files and **Photos** for supported images. Right-click empty folder space for View, Sort by, Refresh, Paste, New → Folder, Open in Terminal and current-folder Properties. The menu can also be opened from the keyboard with the Menu key or Shift+F10.

The same applications are registered in the desktop application catalogue and as MIME handlers. Tint2 supplies the taskbar; existing Xfce panel plug-in IDs, arrays, geometry, launchers, tray and clock remain untouched while the panel process is stopped for the active session.

Useful commands:

```bash
flash-explorer ~/Downloads
flash-task-manager
winver
flash-dwm
flash-media-player ~/Videos/example.mp4
flash-photo-viewer ~/Pictures/example.jpg
flash-settings
flash-run
flash-snipping-tool
flash-start-menu
flash-start-menu --search
flash-task-view
flash-windows10-experience status
```

The installer validates each downloaded Python source against its FLASH identity marker and Python syntax before installing it. Existing app sources are cached between desktop logins; to force-refresh the installed app sources after an update, run:

```bash
FLASH_WINDOWS10_UPDATE_APPS=1 ~/.local/bin/flash-oled-dark-mode-kali.sh apply --desktop xfce
```

Reapplying the profile does not require replacing Kali's system File Manager or Task Manager packages. `restore` rolls back the profile-managed app launchers, desktop entries, MIME defaults, Xfce preferred File Manager helper and Xfwm4 theme.

### Desktop coverage

| Desktop / application | Native implementation |
|---|---|
| Kali / Xfce | Windows 10 GTK3/4 and Xfwm4 themes, dedicated Tint2 bottom full-width 40px taskbar, FLASH GTK Start menu (search/pinned/All apps), FLASH Task View, Win/Win+S/Win+Tab integration, Start/Search/pinned/running-window/tray/clock taskbar, This PC/Recycle Bin shortcuts, 24px pointer, custom icons, Hero wallpaper, Windows-style system sounds, Explorer and Windows-style applications; original Xfce panel configuration is preserved for rollback |
| KDE Plasma 5/6 | Native Qt light color scheme, classic blue accent, KWin blur preference for transient surfaces, Dolphin full paths/tooltips, and wallpaper |
| Cinnamon | Dedicated local theme identity with light panel, square applet controls, light menus/calendar/notifications, and GTK styling |
| GNOME | GTK styling, GNOME light preference, supported blue accent, and optional GNOME User Themes stylesheet; it is only activated through the already-installed User Themes extension/schema |
| MATE / other GTK desktops | Light GTK styling, light preference and supported typography; no unsupported shell replacement |

GTK 3/4 styling is inserted as unique FLASH-managed blocks into the user's existing CSS. For Xfce, those exact managed blocks are also packaged into a selectable `FLASH-Windows10-Light-OLED` GTK metatheme before Xfconf selects it; the profile preserves unrelated user CSS. It installs a complete original FLASH Windows 10 SVG icon theme, and selects it for supported GTK, Cinnamon and Plasma sessions. The pointer profile installs the actual Win10OS Xcursor artwork (including pointer, text, busy, hand and resize shapes) from the pinned [Win10OS Cursors commit](https://github.com/yeyushengfan258/Win10OS-cursors/tree/79d13bb90eb9346a40a2da5a1f5cb24cb919f256), retains its GPL-3.0 license, and sets the pointer size to 24px. When the source cannot be downloaded, it falls back to installed DMZ-White/Adwaita assets without blocking the rest of the theme. On Xfce, This PC and Recycle Bin are presented as Windows-named desktop shortcuts; the separate Linux Home, File System and Trash labels are hidden, while attached drives remain visible. Tint2 replaces the visible Xfce panel with a dedicated Windows 10-style taskbar; the Xfce panel's geometry, plug-in arrays, launchers, widgets, tray, clock and plug-in order are snapshotted and left untouched. The Xfce panel process is stopped only after the new Tint2 process is confirmed alive. Explicit restore first stops the FLASH-owned Tint2 process, then restores the original Xfconf state and restarts the original panel. FLASH Start supplies pinned tiles, search and an installed-app catalogue; FLASH Task View switches windows and virtual desktops through EWMH. The Kali Undercover appearance-switcher entry is hidden with a per-user XDG override; Kali packages and system desktop files are not changed. Ctrl+Shift+Esc opens FLASH Task Manager. Xfwm4 remains the actual Linux window manager and compositor.

### Design and interaction

- **Windows 10 Light OLED palette:** #FFFFFF primary canvas, #F6F6F6 side/content surfaces, #EEEEEE chrome, #E3E3E3 controls, #D0D0D0 borders, dark text, #0078D7 focus/taskbar accent, and #CDE8FF selection.
- **Square desktop controls:** GTK buttons, inputs, menus, tooltips, cards and panel task buttons use square corners rather than Windows 11-style rounded geometry.
- **Explorer-equivalent file managers:** FLASH Explorer is installed as the Xfce preferred File Manager with Quick access, This PC, details view, address/search, multi-select and Windows 10 context menus. Thunar remains installed and receives details-first, breadcrumb, shortcuts-sidebar and status-bar preferences as a fallback. Dolphin retains the user's current view/tabs while enabling full paths and tooltips. Nautilus receives the light GTK surface treatment.
- **Windows 10 window handling:** Xfce now generates a discoverable `FLASH-Windows10` Xfwm4 theme (including titlebar, close, maximize and minimize artwork) and selects it explicitly. Its matching `FLASH-Windows10-Light-OLED` GTK metatheme is built from the managed GTK 3/4 stylesheet blocks and selected before Xfce session settings are applied; this avoids the previous stock-theme fallback. Client-side GTK titlebars use the Windows-style `icon:minimize,maximize,close` button order. Xfwm4 also receives compositing, frame/dock/popup shadows, left-aligned title text, double-click maximize, window snapping and opacity preferences. The settings and generated theme assets are reversible. Plasma keeps KWin and enables its blur plugin preference when available.
- **Windows 10 taskbar:** Tint2 provides a bottom, full-width 40px taskbar with Start, Search, Task View, pinned launchers, running-window buttons, notification area and clock. It starts before the visible Xfce panel is stopped. Original panel geometry, plug-in ID arrays, launchers, widgets, tray and clock are not modified; they are already in the first-run backup and are restored on explicit rollback. Cinnamon/GNOME/Plasma retain their native shell architecture.
- **Windows 10 Start menu:** FLASH's own GTK Start application opens from the taskbar and the Windows key. It contains a pinned-tile grid, searchable installed-app catalogue, account/session rail and power/session entry. It does not depend on Whisker or Xfce App Finder. Existing Whisker plug-ins are left in the saved Xfce panel state for rollback; no plug-in is inserted or reordered.
- **Task View, File Explorer and Task Manager:** FLASH Task View displays open windows and virtual desktops, activates a chosen window, and is bound to Win+Tab. FLASH Explorer is the preferred Xfce File Manager and has Windows-style right-click actions, including Open with Windows Media Player/Photos. FLASH Task Manager shows live process/system data and opens with Ctrl+Shift+Esc. `winver`, the expanded Xfwm4/DWM control panel, Windows Media Player and Photos are also installed as native applications. The taskbar uses the original Windows 10 four-pane dark Start mark on a transparent light-taskbar surface, rather than a blue square tile. The Xfce desktop shows This PC, Recycle Bin and attached drives using Windows labels.
- **Typography:** Segoe UI is preferred when installed; Inter, Noto Sans and common distro fonts are fallback choices. No font packages are installed automatically.
- **Icons and mouse:** the custom Windows 10 icon theme includes Start, File Explorer, Task Manager, Terminal, settings, common folders, Home, This PC, Recycle Bin, drives, network locations and common file types. A dedicated Windows-style pointer profile uses the installed white cursor asset fallback at 24px and applies through Xfconf/GSettings/KDE settings plus X11/environment session preferences.
- **Terminal:** Xfce Terminal is configured as a Windows Terminal-inspired console: white canvas, dark text, Windows blue caret and selection, top tab strip, I-beam cursor, stable caret, 100×30 initial geometry, 10,000-line bounded scrollback, and Cascadia Code/Consolas preference when installed. The underlying shell and commands remain Linux.
- **Windows 10 Hero wallpaper:** the installer downloads the Windows 10 1903 default `img0_3840x2160.jpg` and verifies that the JPEG dimensions are exactly 3840×2160 before applying it. If that source is unreachable, it tries a second 4K Hero mirror, then checks for a local Kali Undercover/Windows copy. The locally generated FLASH SVG is only an offline fallback when no valid 4K JPEG is available. The Microsoft wallpaper is fetched to the user's machine at install time and is not stored in this repository. Source: [Windows 10 1903 default Hero 4K](https://www.sunjw.us/blog/windows-10-18282-new-wallpaper/).
- **Motion:** full, balanced and reduced modes retain the existing reversible native animation controls.

This is a user-session shell/appearance layer, not a Windows compatibility environment. It does not install Explorer.exe, Taskmgr.exe, DWM.exe, Windows services or Windows APIs, and it does not bypass kernel, boot or system authorization boundaries. It replaces the visible Xfce taskbar/Start surface with Tint2 and FLASH Start/Task View while Xfwm4 continues to manage Linux windows. The kernel, system identity, package manager, login manager, boot splash and TTY remain Linux; no Windows binaries, drivers or system packages are substituted.

**OLED power note:** a light/white theme is not an OLED power-saving mode. On emissive OLED panels, displaying white generally uses more panel power than displaying black. This profile is for the Windows 10 Light visual style and uses a true-white canvas; it does not claim reduced display power consumption.

### Install on Kali / compatible Linux

Run as the normal desktop user, **not with sudo**. This command installs the current main-branch version, preserves the first-run backup (it does not restore/reset the desktop), applies the detected profile, installs the CLI, and enables login re-apply.

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-kali.sh \
  -o "$tmp"

bash -n "$tmp"
bash "$tmp" install --desktop auto --motion balanced
```

For a private fork, authenticate with `gh auth login` and fetch the profile through the authenticated Contents API:
```bash
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/OWNER/REPOSITORY/contents/flash-oled-dark-mode-kali.sh?ref=main' > "$tmp"
bash -n "$tmp"
bash "$tmp" install --desktop auto --motion balanced
```

Check the state:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
```

### Repair and rollback

```bash
# Rebuild the theme after restoring the last known user snapshot
~/.local/bin/flash-oled-dark-mode-kali.sh repair

# Restore the original user settings and disable theme autostart
~/.local/bin/flash-oled-dark-mode-kali.sh restore

# Remove the CLI and autostart entry after restoration
~/.local/bin/flash-oled-dark-mode-kali.sh uninstall
```

The optional adaptive performance service is independent from appearance and remains opt-in via `--performance`. It must not be confused with DWM/Explorer appearance emulation.

### Optional Windows 10 LightDM login screen

The user-session theme intentionally does not write system configuration. For Kali/Xfce systems that already use **LightDM with lightdm-gtk-greeter**, this optional administrator-run helper extends the same Windows 10 theme to the login screen. It copies the generated GTK theme, icon theme, cursor theme and wallpaper into readable `/usr/local/share` locations, then changes only documented LightDM GTK greeter appearance keys. It does not install or switch display managers, alter PAM/authentication/autologin, restart LightDM, or write kernel state.

Run the main Windows 10 profile first as your normal desktop user. Then install the helper and apply the greeter appearance:

```bash
set -euo pipefail
install -d -m 0755 "$HOME/.local/bin"
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows10-lightdm-greeter.sh \
  -o "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
chmod 0755 "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
bash -n "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" install --source-home "$HOME"
```

Check or roll back the greeter separately:

```bash
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" status
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" restore
```

The first install snapshots the original LightDM configuration and any same-named system theme assets. Reinstallations preserve that first snapshot; `restore` returns the exact saved files/directories. The login screen uses the new appearance the next time LightDM starts. The helper refuses to run when LightDM is not the selected display manager or the GTK greeter is missing. GDM, SDDM, boot splash and TTY are not covered by this optional LightDM-only integration.

### Compatibility limits

- GTK styling covers GTK apps; Qt styling is supplied through Plasma's native color-scheme interface. Electron apps, browser internals, games, boot splash and TTYs are not forcibly re-themed. The user-session profile starts after desktop login; the optional LightDM GTK greeter helper above separately themes the LightDM login screen.
- The profile does not replace Xfwm4, KWin, GNOME Shell, Cinnamon, Thunar, Dolphin or Nautilus with Windows executables or proprietary Windows code.
- A white/light appearance is not an OLED power optimization; white pixels are emissive on OLED panels and can consume more power than dark pixels.
- Restart affected applications or log out and back in where a desktop does not reload its theme immediately.

---

### Optional adaptive Linux performance profile

Performance tuning is a separate, explicit opt-in. The `--performance` option reuses the repository's existing FLASH Adaptive Performance Tuner; it does not create a second CPU governor daemon.

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT
gh auth status >/dev/null 2>&1 || \
  gh auth login --hostname github.com --git-protocol https --web
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/flashhez777/linux-tools/contents/flash-oled-dark-mode-kali.sh?ref=main' \
  > "$tmp"
bash -n "$tmp"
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
- Plasma receives a native KDE colour scheme; panel layout and plasmoid geometry are deliberately preserved. Cinnamon receives a local Cinnamon theme; the existing panel arrangement is preserved. GNOME Shell CSS only activates if the GNOME User Themes extension is already installed and exposes its settings schema. On Xfce, Tint2 and FLASH Start/Task View replace the visible panel/Start surface; the original Xfce panel configuration and plug-in arrays are retained and explicitly restored. This remains a graphical-session makeover, not a Windows OS installation.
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

Packet metadata is sensitive even without payloads: IP/port pairs, protocols, timing and peer relationships can reveal usage patterns. It is not uploaded by FLASH. Use `uninstall --all-users --purge` to remove Elliot widgets from every eligible local login account and purge only APT packages recorded in FLASH's root-owned install ledger. Legacy installs can explicitly opt in to known direct dependency cleanup with `--purge-apt`; the system Python runtime is protected and `apt autoremove` is never run. The Wireshark group remains untouched.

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

The headless graphics tuner uses only controls advertised by the active driver: Intel i915/Xe GT frequency requests when the kernel exports safe writable bounds, AMDGPU DPM/power-cap interfaces when available, and NVIDIA PowerMizer/power-limit controls when the NVIDIA driver exposes them. NVIDIA PowerMizer is session-scoped; not every vendor setting can be made persistent across a reboot. Saved Intel GT/backlight profiles can be restored by the installed root-owned service after the user explicitly saves and accepts them.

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


## // FLASH Cache Cleaner — Linux Maintenance Suite

FLASH Cache Cleaner is a single persistent root-owned systemd service plus an integrated Linux maintenance toolkit for all interactive user homes. It uses original FLASH code and distro-native interfaces; it does not embed or copy proprietary CCleaner source.

Install as your normal desktop user (do not use `sudo`):

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash
```

The installer enables the persistent root-owned systemd service for root and eligible interactive user homes, installs the unprivileged CLI, and installs the integrated `flash-kali-cache-cleaner-tools` command. It disables the older per-user automatic cleaner units to prevent duplicate sweeps. Administrator authentication is required for the system service.

**Continuous Storage Sense:** the root monitor checks `/`, `/var` and managed home filesystems once every second. The systemd watchdog heartbeat is also sent every second, and a failed service is restarted with a one-second restart delay. These are bounded supervision checks, not a one-second recursive deletion loop. Full cleanup remains rate-limited to boot, the 24-hour schedule, or low-space recovery after its 300-second cooldown. The original user CLI remains available for read-only inspection and manual runs:

```bash
flash-kali-cache-cleaner --storage-sense --dry-run --user-only
flash-kali-cache-cleaner --storage-sense --min-free-percent 12 --min-free-gb 8 --dry-run --user-only
```
### Automatic maintenance

The root service checks `/`, `/var` and managed home filesystems every second. It runs its bounded cleanup pass at boot, every 24 hours, or after low-space thresholds when the five-minute cooldown allows. The automatic sweep visits every category in the fixed allowlist: application caches/logs, thumbnails, fontconfig, Mesa/Vulkan/NVIDIA/Steam shader caches, Discord Stable/Canary/PTB Cache/Code Cache/GPUCache directories, pip/uv/npm/Yarn/pnpm/Poetry/Composer download caches, Go/ccache/Meson/Cargo/Gradle, media applications, browser temporary caches and AI-client caches. Discord is skipped while any Discord variant is running; Steam shader caches are skipped while Steam is running; browser caches are skipped while supported browsers are running. All categories fail closed if process/open-file activity cannot be verified and preserve any tree with an open file handle. Only closed application log files older than 30 days are removed. System temporary files follow `systemd-tmpfiles` age policies; system journal retention is capped at 14 days / 200 MiB. APT archive cleanup is idle-only and does not remove installed packages or package indexes. Application/package download caches may be removed, but the personal `~/Downloads` directory, browser profiles, game installs, projects, sessions, credentials and settings are never cleanup targets.

AI-client handling is deliberately narrow: only known disposable cache, code-cache and GPU-cache directories for supported local clients are included. Conversation history, prompts, sessions, downloaded model weights, credentials, application settings and project files are not cache targets. Browser temporary caches are only cleaned while supported browsers are closed and process/open-file checks succeed.

### Integrated toolkit

Run `flash-kali-cache-cleaner-tools --help` for the complete command list.

| Area | Command | Behavior |
|---|---|---|
| Custom Clean | `flash-kali-cache-cleaner-tools clean` | Preview allowlisted cache profiles; explicit `--yes` applies cleanup |
| Health Check | `flash-kali-cache-cleaner-tools health` | Read-only disk, memory, startup, software-update and browser-extension inventory |
| Disk Analyzer | `flash-kali-cache-cleaner-tools disk-analyze` | Directory and file-type space usage |
| Large Files | `flash-kali-cache-cleaner-tools large-files` | Find large files without deleting them |
| Duplicate Finder | `flash-kali-cache-cleaner-tools duplicates` | SHA-256 comparison; optional confirmed move to desktop Trash |
| Startup Manager | `flash-kali-cache-cleaner-tools startup list` | List user autostart entries; disable/restore with byte-for-byte backups and explicit `--yes` |
| Software Updater | `flash-kali-cache-cleaner-tools updates` | Read-only APT, Flatpak and Snap update checks |
| App Manager | `flash-kali-cache-cleaner-tools apps list` | Inventory installed APT, Flatpak and Snap apps; explicit uninstall preview/confirmation |
| Browser Extensions | `flash-kali-cache-cleaner-tools browser-extensions` | Read-only Chromium and Firefox extension inventory |
| Cloud Drive Cleaner | `flash-kali-cache-cleaner-tools cloud-scan` | Local sync-folder size/large-file metadata only; no remote account access |
| Performance | `flash-kali-cache-cleaner-tools performance` | Read-only process/startup report; no automatic kill or reprioritization |
| AI App Cache | `flash-kali-cache-cleaner-tools clean-ai` | Preview explicit disposable AI-client cache directories; add `--yes` to clean |

Examples:

```bash
# Machine-readable health report
flash-kali-cache-cleaner-tools health --json

# Preview the recommended cache-cleaning profile
flash-kali-cache-cleaner-tools clean --profile "Recommended"

# Apply a selected profile after reviewing the preview
flash-kali-cache-cleaner-tools clean --profile "Disk Cleanup" --yes

# Largest files under your home
flash-kali-cache-cleaner-tools large-files --min-size 500000000

# Preview duplicate handling, preserving the newest copy
flash-kali-cache-cleaner-tools duplicates --keep newest

# Move verified duplicates to desktop Trash after reviewing the preview
flash-kali-cache-cleaner-tools duplicates --keep newest --trash --yes

# Check updates; this never installs them
flash-kali-cache-cleaner-tools updates

# Inventory apps and browser add-ons
flash-kali-cache-cleaner-tools apps list
flash-kali-cache-cleaner-tools browser-extensions

# Preview AI assistant cache cleanup; --yes explicitly applies it
flash-kali-cache-cleaner-tools clean-ai
flash-kali-cache-cleaner-tools clean-ai --yes

# Disable one startup entry with exact-byte backup, then restore later
flash-kali-cache-cleaner-tools startup disable example.desktop --yes
flash-kali-cache-cleaner-tools startup restore example.desktop --yes
```

Package updates and application removal are never run by the read-only inventory commands. Update application uses `updates --apply --yes`; uninstall uses `apps uninstall MANAGER IDENTIFIER --yes`. APT removals use `remove`, not `purge` or `autoremove`; Flatpak data deletion is not requested; Snap removal does not use purge. Review the exact command and package-manager consequences before confirmation.

### Linux-specific limits

This is a Linux-native feature-equivalent suite, not a byte-for-byte port of Windows internals. Linux has no Windows Registry, so Registry Cleaner has no direct equivalent. Secure drive wiping is not offered: SSD wear-leveling, encryption layers, filesystem snapshots and device firmware mean an ordinary file overwrite cannot promise secure erasure. Cloud scanning inspects local sync folders only; it does not sign in to cloud accounts or delete remote files. Driver inventory is read-only and does not replace kernel drivers automatically. Performance reports processes but does not freeze, terminate or reprioritize them without a separately designed and explicitly approved policy.

The root service retains `NoNewPrivileges=yes`, `ProtectKernelModules=yes` and `ProtectKernelTunables=yes`; it does not need a custom kernel module to maintain caches.

### Service management

```bash
sudo systemctl status flash-kali-cache-cleaner-system.service
sudo journalctl -u flash-kali-cache-cleaner-system.service -f
sudo systemctl disable --now flash-kali-cache-cleaner-system.service
sudo systemctl enable --now flash-kali-cache-cleaner-system.service
```

Uninstall the service and installed FLASH CLI/tool modules (cache contents and user documents are preserved):

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall
```

## // Run the tests

Run the repository checks locally:

~~~~bash
bash -n install-discord-phoenix-sunbird-kali.sh
bash -n flash-mrrobot-kali.sh
bash -n thinkpad-battery-manager.sh
bash -n flash-audio-enhancement-kali.sh
bash -n flash-intel-graphics-kali.sh
bash -n flash-intel-color.sh
python3 -m py_compile flash_intel_kernel_backend.py flash_intel_autotune.py flash_intel_autotune_service.py flash_gpu_control_backend.py flash_intel_ctm_restore.py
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
flash-performance-tuner windows11 status
flash-performance-tuner windows11 plan --role game
flash-performance-tuner windows11 run --role game -- steam
flash-performance-tuner windows11 run --role utility -- updatedb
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

The desktop tuner keeps its own preference snapshot under the user's XDG state directory. The appearance engine keeps the first-run file and Xfconf snapshot under ~/.local/state/flash-oled-dark-mode. The repair command restores the saved pre-FLASH UI settings and re-applies Windows 10 Light OLED; restore returns to the saved original appearance.

The Windows 10 profile renders its Start logo as four white panes on a solid Windows blue tile (#0078D7), regenerates the Start-menu icon aliases on every apply, and uses that identity in the FLASH Start application and Tint2 launcher. Re-running `install` or `apply` preserves the active profile and its first-run backup; it does not automatically restore the pre-FLASH desktop. Rollback remains explicit through `restore` or `repair`.

### Wallpaper and compositor boundaries

The Windows 10 Light OLED wallpaper is a local 4K SVG. Supported non-Xfce X11/Wayland sessions can render a grayscale 8-second H.264 loop locally; playback pauses under fullscreen/maximized applications when the compositor/backend exposes the required state. Xfce intentionally uses its native static wallpaper because the previous transparent desktop-video overlay could disrupt xfdesktop and desktop icons. Recovery stops the old FLASH layer and restarts xfdesktop only when its environment contains the old LD_PRELOAD shim or the desktop process is missing.

The profile does not edit DWM source or config.h, change panel geometry/plugin layout, replace a user's icon/cursor theme, install a GNOME Shell extension, start Picom outside DWM, alter kernel/boot settings, change GPU clocks, or modify firmware. VBlank is a visual-stability tradeoff, not a guarantee of minimum input latency. The DWM color fragment remains a manual compile-time integration.

## FLASH Kali Display DPI Override

The standalone installer below installs only the display DPI controller and its per-user command; it does not install packages, the CPU service or the full-OS hardware tuner. The larger Kali System Tuner installer also bundles this controller.

It applies **96 DPI / 100% (1x) scaling** by default and disables supported automatic HiDPI controls while leaving the monitor's native resolution, refresh rate and pixel output unchanged. An XDG autostart entry reapplies the override after graphical login. No root daemon is created. On X11 it also selects the driver-advertised **Full** panel-scaling mode (`scaling mode=Full` or Intel `PANEL_FITTING=full`) so lower display modes fill the panel without letterboxing; this may distort content when the selected and panel aspect ratios differ. It does not choose a lower resolution or change the current mode. Wayland has no universal cross-compositor full-stretch switch, so unsupported sessions are left unchanged.

~~~~bash
# Install only the persistent 96-DPI / no-HiDPI override
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-display-dpi.sh | bash

# Inspect the active configuration
flash-kali-display-dpi status

# Reapply / change DPI
flash-kali-display-dpi install --dpi 96

# Restore saved settings and remove the override
flash-kali-display-dpi restore

# Remove the standalone controller after restoring settings
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-display-dpi.sh | bash -s -- --uninstall
~~~~

The controller manages Xfce Xft/GDK scale, available GNOME/Cinnamon/MATE GSettings keys, KDE KConfig and per-output KScreen scale through <code>kscreen-doctor</code>, X11 <code>xrandr</code>/Xresources DPI, driver-advertised full-stretch scaling properties, and GTK/Qt environment defaults where supported. It records the original output property and restores it only if it is still set to the FLASH-applied value. Wayland sessions skip XRandR stretch and use their supported native HiDPI settings. Existing unmanaged startup/configuration files are preserved. Toolkit environment changes may require a full logout/login.

When launched from the FLASH root-default terminal opened via <code>sudo</code>, the installer re-enters as the original desktop user identified by <code>SUDO_UID</code>. Direct root logins without an identifiable desktop user are refused.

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


### FLASH Network Adapter Tuner

Install and automatically configure physical Ethernet/Wi-Fi adapters on Kali:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-network-tuner.sh | sudo bash
```

The installer places the executable at `/usr/local/sbin/flash-network-tuner`, installs required tools, applies the gaming profile, and enables a systemd reconciliation timer. Profiles include balanced, gaming, low-latency, throughput, streaming, server, power-efficient and Wi-Fi save. See [the tuner guide](docs/FLASH-NETWORK-ADAPTER-TUNER.md).

### FLASH Windows Gaming control center

Launch the installed graphical control center with `flash-windows-gaming-kali-ui`. Its Home page starts before hardware probes finish; **Compatibility** audits the local runtime and graphics stack, while **Performance** reports read-only CPU, memory, GPU and load telemetry. Startup errors are logged to `~/.local/state/flash-windows-gaming-kali/ui-startup.log` (or the configured `XDG_STATE_HOME`). See [the full gaming guide](docs/FLASH-WINDOWS-GAMING-KALI.md).


### FLASH CPU Engine

Install the capability-aware Intel/AMD CPU engine on Kali or another supported Linux distribution:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cpu-engine/install-flash-cpu-engine.sh | sudo bash
```

The installer downloads its companion Python engine automatically. Commands include hardware detection, boost permission controls, reversible CPU performance profiles, explicit SMT control, CPU placement previews, per-process thread affinity, and restoration. See [the CPU Engine guide](flash-kali-cpu-engine/README.md) and [CPU technology mapping](flash-kali-cpu-engine/docs/CPU-FEATURE-MAPPING.md). The engine uses documented Linux interfaces; PBO, Curve Optimizer, voltage and other firmware-only controls are not faked or blindly written.


### FLASH Full-OS Hardware Control Plane

The root-owned FLASH OS Hardware Tuner provides a consolidated inventory of CPU/CPUFreq, RAM and swap pressure, storage, GPU, PCI, networking, thermal/powercap, kernel and cgroup state. It complements rather than replaces the existing CPU Engine, Adaptive Performance Tuner, Hardware Scheduler, Process Director and PCIe/USB/SATA/Ethernet device-power controls.

Install as the normal user:

\`\`\`bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \\
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash
\`\`\`

Preview and apply the integrated storage profile:

\`\`\`bash
flash-os-hardware-tuner status
flash-os-hardware-tuner plan --profile gaming
flash-kali-system-tuner autotune --hardware-profile gaming
flash-kali-system-tuner restore --hardware
\`\`\`

The root service restores the selected storage queue policy at boot. Only kernel-advertised block schedulers and bounded read-ahead values are written by this new component; all changes are journaled and restored only when values still match FLASH's last write. GPU, thermal and firmware interfaces are inventoried but not blindly rewritten. The system does not expose arbitrary MSR/MMIO/physical-memory/port-I/O writes. See [the full guide](docs/FLASH-OS-HARDWARE-TUNER.md).


## FLASH Universal Root Terminal Default

Set the selected account's **default login shell** to a FLASH adapter. All terminal emulators that use the account's default shell can then start an interactive session as root, including XFCE Terminal, GNOME Terminal, Konsole, XTerm, Kitty and Alacritty:

```bash
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-root-terminal-kali.sh | bash
```

After installation, **log out of the desktop and log back in** so terminal launchers receive the updated account shell. An existing FLASH V1 user-local CLI is changed to a forwarding shim; unrelated commands are preserved. Every new interactive shell session for that account then invokes `sudo -i` and uses normal sudo authentication. Non-interactive commands such as `bash -c '...'` continue through the user's original shell.

Commands:

```bash
flash-root-terminal status
flash-root-terminal user-shell
flash-root-terminal uninstall
```

`user-shell` opens a normal-user shell inside the current root terminal. `uninstall` restores the saved original login shell and, where present, reverses the earlier FLASH XFCE-only terminal profile. The manager remains available after uninstall.

**Scope:** this changes only the selected account's login-shell field and adds a managed entry to `/etc/shells`; it does not change other accounts, edit `/etc/sudoers`, enable passwordless sudo, or recursively alter ownership or permissions. Because this is an account login-shell change, interactive SSH and local text-console logins for that same account also elevate. Terminal profiles configured with their own explicit custom command may bypass the account's default shell.
