# FLASH Intel Graphics Control Center: NVIDIA feature parity research

**Research snapshot:** 24 December 2026  
**Target:** Intel integrated/discrete graphics on Linux using the supported `i915`/`xe`, DRM/KMS, Mesa, Vulkan and desktop-compositor interfaces.

This document maps the major NVIDIA Control Panel and NVIDIA App feature groups to supported Linux/Intel equivalents. It is intentionally capability-based: an NVIDIA-specific driver switch is not recreated as a checkbox unless the Intel Linux stack provides a documented control with comparable semantics.

## Feature map

| NVIDIA feature family | FLASH / Intel Linux equivalent | Status and scope |
|---|---|---|
| Global and per-program 3D profiles | FLASH per-application launch profiles | **Partial.** Profiles configure supported Mesa environment variables and launch wrappers for applications launched from FLASH. There is no general NVAPI-like global profile interface for Intel's Linux driver. |
| Preferred GPU / GPU selection | Mesa `DRI_PRIME` | **Supported where hybrid/multi-GPU Mesa selection is exposed.** A single Intel GPU has no alternate device to select. |
| Power management / maximum-performance requests | Optional GameMode launch wrapper; Intel GT frequency interface on supported kernels | **Partial.** GameMode requests its documented process/host optimizations. FLASH's separate Intel frequency page can request documented sysfs min/max values when exposed. Neither disables thermal, firmware or platform limits. |
| Low Latency Mode / frame queue policy | Vulkan WSI present-mode request; MangoHud VSync controls | **Partial.** `MESA_VK_WSI_PRESENT_MODE` overrides Vulkan WSI presentation mode on Mesa. The application, API and compositor still determine actual present behavior. It is not equivalent to NVIDIA Reflex or a universal driver queue override. |
| Maximum Frame Rate | MangoHud FPS limiter | **Supported per launched application** when MangoHud is installed and the application path is supported. It is not a global compositor FPS cap. |
| Shader cache size / enablement | Mesa shader-cache environment variables | **Supported per launched application.** FLASH validates the configured cache size and toggles the documented Mesa cache variables. |
| Image sharpening / anti-aliasing filters | vkBasalt CAS, DLS, FXAA and SMAA | **Partial.** Vulkan post-processing only, via an installed vkBasalt Vulkan layer. It does not force driver-level Direct3D/OpenGL AA/AF or replace a game's native renderer settings. |
| DLSS / Frame Generation / Smooth Motion | Gamescope FSR 1 / NIS wrapper; game-integrated FSR/XeSS entries | **Partial.** Gamescope spatial scaling is usable where supported. DLSS, frame generation, modern temporal FSR and XeSS are game/hardware/API-integrated features; FLASH does not invent a driver override. |
| Performance overlay / monitoring | MangoHud + Intel DRM/sysfs telemetry + `intel_gpu_top` | **Supported to the extent sensors export data.** Some Intel iGPUs do not expose temperature, power, VRAM or memory-clock telemetry. Missing readings remain unavailable rather than fabricated. |
| Screenshots, gameplay recording and streaming | OBS Studio launch integration | **External integration.** FLASH can open installed OBS Studio. Capture sources, encoders, streaming, replay buffer and recording profiles remain configured in OBS; this is not a ShadowPlay clone. |
| Display resolution, refresh rate, rotation, scaling and layout | DRM/KMS inventory; XRandR controls on X11; compositor settings on Wayland | **Supported with session limits.** X11 operations use preflight/rollback and per-output persistence. Wayland display modes and layout are compositor-managed. |
| Custom resolutions / modelines | FLASH CVT timing generator and XRandR custom mode profiles | **Supported on X11 subject to monitor, link, GPU and framebuffer constraints.** KEEP stores the modeline name, pixel clock, eight timing values and sync flags in the same per-output display-mode profile. Login restoration recreates it with `xrandr --newmode`, attaches it with `--addmode`, then restores the selected timing. This does not rewrite monitor EDID/EEPROM. |
| Multiple displays / primary output | FLASH relative layout, primary output and saved layout | **Supported on X11.** Monitor connection, available CRTCs, bandwidth and X server framebuffer limits still apply. |
| Scaling mode / aspect ratio / GPU scaling | Driver-advertised XRandR scaling properties and XRandR transforms | **Partial.** Only modes exposed by the active driver are offered; generic software transform is not equivalent to a dedicated GPU scaling engine. |
| Color depth / RGB range / colorspace | Writable XRandR connector properties such as `max bpc`, `Broadcast RGB` and `Colorspace` | **Hardware/driver-dependent.** Values are exposed only when the connector advertises them. A requested max-BPC is not proof of negotiated cable signal depth. |
| Color adjustments / Digital Vibrance | Per-output gamma LUT and DRM CTM controls | **Partial.** FLASH can apply supported per-output color transforms. It does not pretend that every NVIDIA Digital Vibrance or vendor color control has a generic Intel equivalent. |
| ICC color management | colord profile assignment and per-display ICC workflows | **Supported where colord and the display stack expose the device.** |
| HDR / HDR metadata | EDID capability inspection, connector metadata inspection and compositor-managed HDR | **Partial.** The driver, monitor, display cable, kernel and compositor must all support the pipeline. Detecting an HDR capability is not the same as enabling HDR. |
| G-SYNC / Adaptive Sync | DRM/connector VRR capability inspection and compositor policy | **Partial.** XRandR does not provide a universal VRR enable switch. FLASH reports exposed capability but does not force VRR through an unsupported property. |
| Surround / Mosaic / bezel correction | XRandR multi-output placement | **Partial.** Basic multi-display arrangement is supported; NVIDIA-specific bezel compensation, Mosaic groups and proprietary synchronization are not recreated. |
| Video color / enhancement controls | Saved MPV video profile and VA-API/Vulkan playback paths | **Application-scoped.** Processing applies to MPV playback, not all video applications system-wide. |
| Driver download/update and game optimization | Distribution packages for kernel, Mesa and firmware; optional diagnostics | **Not an in-app replacement.** Driver lifecycle belongs to the distribution package manager and kernel/firmware packaging. FLASH does not download and install arbitrary vendor driver bundles. |
| CUDA / PhysX / RTX AI filters / RTX Video | No Intel driver-level substitute | **Unavailable as NVIDIA-specific technologies.** Game-native or open alternatives may exist, but they are not an equivalent Intel driver feature. |
| Automatic GPU overclock scan, voltage curve and fan curve | Intel documented frequency bounds / hardware telemetry | **Unavailable as a generic Intel iGPU interface.** FLASH does not write undocumented MMIO/MSR registers, override firmware fan control or promise an automatic overclock. |
| NVIDIA App driver downloads, release notes and rollback | Distribution packages for kernel, Mesa and firmware; package-manager history | **External lifecycle.** FLASH should report installed kernel/Mesa/firmware versions and link to distribution updates rather than install arbitrary driver bundles or offer a Windows-style vendor rollback. |
| NVIDIA cloud Optimal Playable Settings / automatic game optimization | Existing per-game profile editor and measured local diagnostics | **No equivalent cloud optimizer.** FLASH stores user-selected settings but does not upload hardware inventories or claim cloud-computed game recommendations. |
| NVIDIA DLSS Override / model updates / Frame Generation / Multi Frame Generation / Ray Reconstruction | Game-integrated FSR/XeSS and Gamescope FSR 1/NIS spatial scaling | **No generic Intel driver-level equivalent.** These depend on NVIDIA hardware, game integrations, supported models and proprietary driver paths; FLASH does not pretend to force them. |
| NVIDIA Smooth Motion | No generic Intel driver-level frame-generation override | **Unavailable as a general Intel control.** Gamescope scaling is spatial and is not frame generation. |
| NVIDIA Freestyle / RTX Dynamic Vibrance / RTX HDR / RTX Video Super Resolution | vkBasalt Vulkan filters, FLASH display CTM/color controls and MPV video filters | **Partial, different pipeline.** vkBasalt is a Vulkan layer; CTM changes display output color; MPV filters affect MPV only. These are not NVIDIA's AI driver-level per-game filters or system-wide RTX video processing. |
| ShadowPlay Instant Replay, Highlights, screenshots and Gallery | OBS Studio launch integration | **External integration, not feature parity.** OBS supports capture, recording, replay buffer and streaming when configured; it does not automatically reproduce ShadowPlay Highlights or NVIDIA's in-game capture hooks. |
| NVIDIA in-game overlay, 1% lows, latency and Reflex Analyzer | MangoHud telemetry and optional OBS capture | **Partial.** MangoHud exposes supported FPS/frametime and hardware metrics. It does not reproduce Reflex Analyzer's end-to-end system-latency measurement or the proprietary NVIDIA overlay. |
| NVIDIA one-click automatic GPU tuning / scanner | Intel documented GT frequency bounds and existing monitoring | **Unavailable as an equivalent.** FLASH can request bounded driver-exposed min/max frequency settings where supported; it has no generic Intel voltage/frequency curve scanner or safe universal auto-overclock interface. |
| CUDA GPU selection and NVIDIA PhysX configuration | Mesa DRI_PRIME for compatible rendering; CPU PhysX SDK path where available | **No Intel CUDA equivalent.** CUDA is NVIDIA-specific. A separate PhysX CPU SDK installation is not an Intel GPU compute path. |
| Driver-side anisotropic filtering, antialiasing, ambient occlusion, texture filtering, triple buffering, and per-API overrides | Game settings, selected Mesa profile variables and optional vkBasalt | **Partial.** These are generally renderer/API/game-owned on Linux; FLASH does not inject arbitrary undocumented driver options or force a Windows Direct3D profile onto Vulkan/OpenGL applications. |

## Newly exposed application controls

- **GameMode:** wraps the entire launch command with `gamemoderun` only when selected. The GameMode daemon may request configured CPU governor, I/O priority, process niceness, scheduler and related optimizations. Its documentation lists GPU performance-mode support for NVIDIA and AMD, not Intel; therefore FLASH does not describe this as an Intel GPU overclock or GPU power-limit control.
- **Vulkan WSI present mode:** `driver`, `fifo`, `relaxed`, `mailbox` and `immediate` map to Mesa's documented `MESA_VK_WSI_PRESENT_MODE` values. It is Vulkan-only.
- **vkBasalt:** CAS, DLS, FXAA and SMAA effects are serialized into a per-application mode-0600 configuration file and enabled with `ENABLE_VKBASALT=1` and `VKBASALT_CONFIG_FILE`. The user must install the vkBasalt Vulkan layer. Profiles remain backward-compatible; applications without these keys use driver defaults.
- **MangoHud:** expanded allowlisted telemetry selection includes clocks, temperature/power metrics, memory, process I/O, present mode and throttling indicators. The actual metric availability is driver/device-dependent.
- **OBS Studio:** optional launch hand-off. OBS owns capture, encoding and streaming settings. OBS documents recording-path, quality, encoder and replay-buffer settings; hardware encoders appear only when the system's OBS/driver stack exposes one.

## Custom modeline profile lifecycle

1. FLASH generates and validates a CVT timing against the EDID data where usable limits exist.
2. TEST is temporary and uses the existing timed Keep/Revert workflow.
3. KEEP writes the modeline identity, pixel clock, all eight horizontal/vertical timing values and sync flags into `~/.config/flash-intel-color/display-modes/<output>.conf`, alongside mode, rate, rotation, scale and colorspace.
4. On X11 login, the autostart restore path waits a bounded time for the configured output, validates the profile fields, issues `xrandr --newmode` when needed, attaches the mode to the output, preflights the timing, and applies the saved mode/rate before the color pipeline.
5. On Wayland, FLASH leaves physical display mode and layout restoration to the compositor.

The integration test drives the actual CLI with a fake XRandR executable: it saves the custom profile, invokes the boot/apply path, and verifies that the exact mode creation, attachment and selection commands are issued.

## Safety and compatibility

- Per-game profile launch always uses an argv array with `shell=False`; no arbitrary shell fragments are accepted.
- The vkBasalt config is allowlisted and written atomically with private file permissions.
- Missing optional tools fail with a specific install/use message only when the corresponding feature is selected.
- FLASH never claims that unsupported settings were applied, never writes unvalidated PCI/MMIO/MSR controls, and does not disable thermal or firmware protections.
- XRandR/modeline persistence applies to X11. Wayland compositors own display output configuration.

## Research sources

### NVIDIA official documentation
- [NVIDIA Control Panel — Manage 3D Settings reference](https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/nv3d/Manage_3D_Settings_%28reference%29.htm)
- [NVIDIA Control Panel — Surround display configuration](https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/nvdisplay/Set_Up_Multiple_Displays.htm)
- [NVIDIA App — GPU Control Center, DLSS, tuning, overlay and capture features](https://www.nvidia.com/en-us/software/nvidia-app/)
- [NVIDIA App — release highlights and feature additions](https://www.nvidia.com/en-us/software/nvidia-app/release-highlights/)
- [NVIDIA App — official feature overview, including drivers, overlay, recording, filters and display/system tools](https://www.nvidia.com/en-us/geforce/news/nvidia-app-download-and-features/)

### Intel and Linux graphics documentation
- [Intel Graphics Command Center FAQ](https://www.intel.com/content/www/us/en/support/articles/000058987/graphics.html)
- [Linux kernel Xe GT frequency management](https://docs.kernel.org/gpu/xe/xe_gt_freq.html)
- [Linux kernel i915 driver documentation](https://docs.kernel.org/gpu/i915.html)
- [Mesa environment variables](https://docs.mesa3d.org/envvars.html)

### Linux application and layer documentation
- [GameMode documentation](https://feralinteractive.github.io/gamemode/)
- [vkBasalt README and built-in effects](https://github.com/DadSchoorse/vkBasalt)
- [vkBasalt configuration reference](https://github.com/DadSchoorse/vkBasalt/blob/master/config/vkBasalt.conf)
- [MangoHud configuration and telemetry options](https://github.com/flightlessmango/MangoHud/blob/master/README.md)
- [OBS Studio](https://obsproject.com/)
- [OBS Studio overview — recording, hardware encoders and replay buffer](https://obsproject.com/kb/obs-studio-overview)
