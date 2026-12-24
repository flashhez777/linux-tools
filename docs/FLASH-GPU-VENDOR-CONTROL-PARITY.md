# FLASH GPU Vendor Control and Colour Parity

This document describes what FLASH Intel Graphics Control Center exposes on Linux and how its controls relate to NVIDIA Control Panel (NVCP), AMD Software: Adrenalin Edition and Intel Graphics Command Center (IGCC).

FLASH is a Linux-native control centre, not a port of any Windows vendor application. It enumerates the active PCI GPU, kernel driver, connector, sysfs attributes, X display properties and installed userspace tools. A feature is marked **supported** only when the corresponding driver/compositor/userspace interface is detected. **Partial** means a Linux userspace alternative exists but is not the vendor's exact Windows implementation. **Unavailable** means there is no safe, documented interface for that setting on the detected system.

## Common display colour controls

These controls use the active Linux display pipeline and can therefore be shared by Intel, AMD and NVIDIA adapters:

| Control | Linux backend | Detection / limitation |
|---|---|---|
| Hue | DRM CRTC CTM, XRandR or compositor colour transform | Requires a writable CTM on the selected output or compositor support |
| Saturation / vibrance preset | CTM matrix and gamma LUT | FLASH presets are transforms, not firmware picture modes |
| White point / colour temperature | CTM white-balance matrix | Output must expose a writable transform |
| Brightness / contrast / gamma | XRandR gamma ramp or compositor colour management | Gamma-ramp controls are session- and output-specific; physical brightness is separate |
| ICC calibration | colord and the matched display profile | Requires a real colord device/profile mapping |
| Colour-space / RGB-YCbCr signalling | Driver-advertised DRM connector properties | Only values reported by the connector are offered |
| HDR / wide colour | EDID, DRM connector and compositor | An HDR-capable monitor alone does not mean the compositor is outputting HDR |
| Adaptive sync / VRR | Connector and compositor VRR properties | The driver, link, monitor and compositor must all support it |
| Physical panel brightness | Kernel backlight or DDC/CI | Monitor firmware may reject external DDC writes |

The colour page includes Standard, Vivid, Vivid Gaming, Cinema, Cool and Warm presets. These are explicit FLASH colour transforms; they do not enable HDR, change the panel's firmware picture mode or replace a measured ICC profile.

## NVIDIA

| NVCP setting family | FLASH implementation | Status |
|---|---|---|
| Digital Vibrance | Per-display NV-CONTROL DigitalVibrance query/set with driver-advertised bounds and read-back | Supported when the active X driver exposes it |
| Dithering / dithering depth | Per-display NV-CONTROL query/set using the discrete values advertised by the driver | Supported when exposed |
| Power management / PowerMizer | Existing nvidia-settings PowerMizer page | Driver-gated |
| GPU power limit | Existing nvidia-smi bounded power-cap backend | Driver- and hardware-gated |
| Temperature, clocks, utilisation, memory, PCIe | NVIDIA telemetry backend | Supported where nvidia-smi reports values |
| G-SYNC | Shared DRM/compositor VRR capability detection | Partial; compositor policy remains external |
| DLSS / DLAA | No global driver toggle; game/API integration | Unavailable as a global FLASH setting |
| NVIDIA Reflex / Low Latency | Game-integrated Reflex SDK | Unavailable as a global driver toggle |
| RTX HDR / RTX Video | Windows NVIDIA application stack | Unavailable on the generic Linux display pipeline |
| DSR / DLDSR | Windows driver display-scaling feature | Unavailable as a global NVCP control |
| Global antialiasing / texture-filter overrides | No safe, portable cross-API Linux driver override | Unavailable |
| CUDA device selection | Per-application CUDA environment/runtime configuration | Not exposed as a global colour/display control |

The Digital Vibrance and dithering controls do not guess values. If an attribute is not returned by nvidia-settings for a display target, it is shown as unavailable. Writes are checked against the exact advertised range or enum and verified by querying the driver again; a failed read-back attempts to restore the previous value.

## AMD

| Adrenalin setting family | FLASH implementation | Status |
|---|---|---|
| Custom Color: hue, saturation, brightness, contrast, colour temperature | Shared DRM CTM, gamma LUT and ICC path | Supported when the display path exposes the controls |
| FreeSync | Shared connector/compositor VRR detection | Partial; final policy belongs to driver/compositor |
| GPU workload policy | amdgpu DPM performance-level sysfs interface | Supported only if the active driver exports the writable attribute |
| Board power limit | amdgpu hwmon power1_cap with kernel min/max bounds | Supported only when the driver exports writable bounded values |
| Radeon Super Resolution | Gamescope scaling | Partial; Gamescope is not AMD RSR |
| Radeon Image Sharpening | vkBasalt post-processing | Partial; vkBasalt is not AMD RIS |
| Radeon Anti-Lag / Anti-Lag 2 | Game/Mesa/RADV integration | Unavailable as a generic amdgpu sysfs setting |
| Radeon Chill | Game frame pacing | Unavailable as a generic driver setting |
| Radeon Boost | Game-integrated dynamic resolution | Unavailable as a generic driver setting |
| Enhanced Sync | Adrenalin-specific driver/compositor policy | Unavailable as a portable Linux control |
| Fluid Motion Frames / HYPR-RX | Vendor/game-stack feature | Unavailable as a generic Linux switch |
| Dynamic Contrast | No standard DRM property | Unavailable unless a specific driver API is detected |

## Intel

| Intel Graphics / Arc setting family | FLASH implementation | Status |
|---|---|---|
| Hue, saturation and white point | Shared DRM CTM / XRandR / compositor pipeline | Supported when exposed by the selected output |
| Gamma / brightness / contrast | Shared gamma-LUT, compositor, backlight and DDC/CI controls | Driver/output-gated |
| i915 GPU frequency limits | Writable gt_min_freq_mhz / gt_max_freq_mhz with validated RPn/RP0 bounds | Supported on kernels exposing writable controls |
| Xe per-GT frequency limits | Documented per-GT freq0 min/max controls | Supported per GT when exposed |
| Auto-Tune | Auto, Balanced, Performance, Battery Saver and Gaming profiles | Uses only live kernel-reported limits; previous values are saved for explicit restore |
| Power profile | power-profiles-daemon | Skipped when a competing power manager is detected or the previous value cannot be read |
| XeSS / XeSS Frame Generation | Game-integrated XeSS SDK | Unavailable as a global driver switch |
| DPST / panel self-refresh policy | Platform firmware and driver-specific power policy | Not forced through undocumented parameters |
| Arc global low-latency / game overrides | Game/API-specific functionality | Unavailable as a generic Linux global override |

## Root-authorized DRM CTM fallback

The optional flash-intel-kms-ctm helper accesses the standard DRM CRTC CTM blob property through libdrm atomic KMS. It is installed at /usr/libexec/flash-intel-kms-ctm as root:root mode 0755; it is not setuid. The graphical application stays unprivileged and requests a fixed command through PolicyKit.

The helper requires DRM master, tests an atomic commit, rejects a CRTC shared by multiple connected outputs, validates each S31.32 coefficient and verifies the active property after commit. If verification fails it attempts to restore the original blob. **It does not steal DRM master.** A running X server or Wayland compositor normally owns DRM master, so direct KMS access is expected to be unavailable during a normal desktop session. In that case, FLASH uses XRandR on X11 or the compositor's colour-management interface on Wayland.

The baseline and last-applied matrix are stored in a user-owned private file. Restore is refused if the active CTM no longer matches FLASH's last value, preventing FLASH from overwriting a transform another application has changed.

## Safety and scope

FLASH does not write arbitrary MMIO/MSRs, private debugfs control files, undocumented module parameters, GPU firmware, voltage offsets or thermal limits. Telemetry does not imply a writable fan control. Shared-memory/stolen-memory allocation is not exposed as a runtime VRAM slider. Display-server ownership is respected.

A feature marked partial or unavailable is not silently replaced by an unrelated control. For example, Gamescope scaling is not described as DLSS or RSR, and vkBasalt sharpening is not described as Radeon Image Sharpening. The matrix is a per-machine capability report, not a promise that every vendor setting can be reproduced on every Linux GPU.
