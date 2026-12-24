# FLASH Intel Graphics — Headless and Persistent Operation

The FLASH Intel graphics tuner is now installed as a **headless CLI and systemd policy service**. It does not install or launch the old Tkinter control-center window. The former Tkinter control-center source and GUI-only regression suite have been removed from the repository.

## Install or repair

Run from the normal logged-in desktop account. Do not start the installer with `sudo`; FLASH requests administrator authorization only for the root-owned service, helper and system-file operations.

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

The installer builds the documented X11/DRM color helpers, installs the color/display/GPU/video support modules, removes old FLASH desktop shortcuts and GUI files from the user's installed data directory, writes a default MPV Standard profile only when no FLASH MPV profile exists, and enables a root-owned systemd service for the current desktop user.

## Persistent Auto-Tune policy

The policy is saved in `~/.config/flash-intel-color/autotune-policy.json`. The systemd unit is:

```text
flash-intel-autotune@USERNAME.service
```

The default profile is `auto`, checked every 30 seconds. The daemon re-discovers the active DRM device, power source and exported controls; when the policy or power source changes, it generates a new bounded plan and verifies the accepted values.

| Profile | Policy |
|---|---|
| `auto` | Balanced dynamic frequency range on AC/unknown power; capped battery profile on battery |
| `balanced` | Return to kernel-reported defaults / full dynamic range |
| `performance` | Request the driver's documented efficient-to-maximum range |
| `gaming` | Same capability-bounded GPU request as performance |
| `battery` | Cap the GPU request at the driver's efficient frequency when the driver exports it |

```bash
# Inspect policy and service state
~/.local/bin/flash-intel-color.sh autotune show

# Select the automatic power-aware policy
~/.local/bin/flash-intel-color.sh autotune set-profile auto

# Explicit profiles
~/.local/bin/flash-intel-color.sh autotune set-profile balanced
~/.local/bin/flash-intel-color.sh autotune set-profile performance
~/.local/bin/flash-intel-color.sh autotune set-profile gaming
~/.local/bin/flash-intel-color.sh autotune set-profile battery

# Service status and current-boot logs
systemctl status "flash-intel-autotune@$(id -un).service"
journalctl -u "flash-intel-autotune@$(id -un).service" -b --no-pager
```

The service uses documented, live-driver controls:
- Intel `i915` / `xe` frequency requests within kernel-advertised RPn/RPe/RP0 bounds.
- AMD `amdgpu` DPM policy: `auto` for balanced, `high` for performance/gaming, and `low` for battery, only when the driver exports `power_dpm_force_performance_level`.
- Explicit AMD/NVIDIA board power caps, configured per PCI BDF and checked against the current driver-provided minimum/maximum on each service cycle. No power cap is set by default.

`power-profiles-daemon` integration is used only when available; the service avoids competing with active TLP or auto-cpufreq services. If a driver or hardware feature is missing, FLASH reports it as skipped. It does not install a replacement GPU driver, alter kernel parameters, change voltage, set undocumented clocks, or write firmware/MMIO/MSRs/debugfs.

To set an explicit AMD/NVIDIA power cap, first read the device BDF from `lspci -D` or FLASH's PCI inventory, then choose a value that the hardware cooling and vendor documentation support:

```bash
# Example only: replace the PCI address and watts with values for your GPU
~/.local/bin/flash-intel-color.sh autotune gpu-limit set 0000:01:00.0 180
~/.local/bin/flash-intel-color.sh autotune show

# Remove the explicit cap and return to driver-managed power behavior
~/.local/bin/flash-intel-color.sh autotune gpu-limit clear 0000:01:00.0
```

The service uses the PCI BDF to avoid applying a saved NVIDIA power limit to a different GPU after device-index ordering changes. NVIDIA power caps use a protected `nvidia-smi`; AMD power caps use the kernel-exported hwmon power-cap trio. A requested cap outside the driver range is skipped, and each write is read back by the backend with rollback on mismatch.

## Persistent display color and connector settings

Color and display settings are saved separately from the kernel Auto-Tune policy:

```bash
~/.local/bin/flash-intel-color.sh set --brightness 4 --contrast 108 --gamma 1.05
~/.local/bin/flash-intel-color.sh set --red 105 --green 100 --blue 94
~/.local/bin/flash-intel-color.sh set --output eDP-1 --brightness 3 --contrast 105
~/.local/bin/flash-intel-color.sh apply
~/.local/bin/flash-intel-color.sh status
```

`set` saves accepted global or per-output gamma values. Accepted display modes and allowlisted connector settings can also be saved with `save-display` and `save-connector-property`. The XDG login hook waits for the logged-in X11 session, restores display modes and connector signalling, then restores gamma LUT and saved CTM color adjustments. This is the correct persistence boundary: gamma/CTM and display configuration belong to the active display server/compositor, not a pre-login root boot service.

Wayland compositors own display modes, global color management and CTM transforms. FLASH will not take DRM master from an active compositor or force XRandR/KMS writes over Wayland. ICC profile activation also depends on the desktop's color-management services.

## Persistent MPV video presets

Video processing is saved to the user's `~/.config/mpv/mpv.conf` (or `$XDG_CONFIG_HOME/mpv/mpv.conf`) inside a FLASH-marked block. The installer writes `Standard` only if no FLASH video profile already exists; the settings are read by MPV automatically on playback.

```bash
~/.local/bin/flash-intel-color.sh autotune video show
~/.local/bin/flash-intel-color.sh autotune video set-profile Standard
~/.local/bin/flash-intel-color.sh autotune video set-profile Cinema
~/.local/bin/flash-intel-color.sh autotune video set-profile Vivid
~/.local/bin/flash-intel-color.sh autotune video set-profile Low-light
~/.local/bin/flash-intel-color.sh autotune video set-profile Natural

# Remove only the FLASH-owned block; all other mpv.conf settings are preserved
~/.local/bin/flash-intel-color.sh autotune video reset
```

The profiles include MPV picture values, tone mapping, Lanczos scaling, safe automatic hardware decoding, and optional debanding per preset. They apply to MPV only. They do not enable HDR10+ passthrough, create unsupported VA-API/Vulkan decoder support, or alter other media players.

## Hardware boundaries

The boot service automatically applies Intel frequency and supported AMD DPM profiles, plus only the per-device AMD/NVIDIA power caps explicitly saved by the user. Other controls remain in their proper ownership scope: NVIDIA PowerMizer and NVIDIA Digital Vibrance are display-session/driver controls; monitor DDC/CI values are monitor-specific; ICC activation belongs to colord/the desktop color manager; and per-game Vulkan/Mesa/Gamescope choices belong to each game's launch profile. Fan PWM writes are intentionally not enabled by this policy service because a wrong fan curve can cause thermal damage. Unsupported or read-only controls are not simulated as writable features.

"Permanent" means **saved policy plus boot/login/application startup restoration**. It does not mean rewriting firmware or making a volatile driver request survive without the service. Kernel thermal management, firmware, the display server and application-specific capabilities remain authoritative.

## Diagnostics and service control

```bash
~/.local/bin/flash-intel-color.sh autotune show
systemctl is-enabled "flash-intel-autotune@$(id -un).service"
systemctl status "flash-intel-autotune@$(id -un).service"
journalctl -u "flash-intel-autotune@$(id -un).service" -b --no-pager

# Disable boot auto-tuning but keep saved user profiles
~/.local/bin/flash-intel-color.sh autotune disable

# Re-enable using the existing saved policy
~/.local/bin/flash-intel-color.sh autotune enable
```

Uninstall removes FLASH-managed service files, CLI modules and login restore hook. Saved user color, display and MPV configuration is retained unless explicitly reset.
