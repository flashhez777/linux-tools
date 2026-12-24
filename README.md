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

The project currently includes an automated **Discord Phoenix + Sunbird installer**, an **Elliot Alderson / Mr. Robot desktop setup script**, a **ThinkPad battery manager**, and a **Linux-native audio enhancement installer** for existing Kali installations. The audio tool detects supported Intel/Realtek hardware, installs matching Linux firmware and ALSA support, and adds EasyEffects speaker EQ only when PipeWire is already active.

The repository is actively evolving. This README describes functionality that is present in the repository today.

## // Tool inventory

| Tool | Purpose | Status |
|---|---|---|
| <code>install-discord-phoenix-sunbird-kali.sh</code> | Automated Discord Phoenix + Sunbird installation, loader recovery, and desktop shortcut creation | Available |
| <code>flash-mrrobot-kali.sh</code> | Mr. Robot desktop setup for MATE/XFCE, bundled wallpaper, and Kali Undercover compatibility | Available |
| <code>thinkpad-battery-manager.sh</code> | Self-updating ThinkPad battery limiter (85% start / 88% stop) and TLP laptop power management | Available |
| <code>flash-kali-cache-cleaner.sh</code> | Fast allowlist-only cache detection and cleanup; optional deep size analysis and APT archives | Available |
| <code>flash-kali-cache-cleaner-service.sh</code> | Installs and manages the weekly systemd user timer for automatic cache cleanup | Available |
| <code>flash-kali-cache-cleaner-ui.sh</code> | Installs and launches the CCleaner-style FLASH desktop application | Available |
| <code>flash-kali-cache-cleaner-ui.py</code> | Tk desktop interface for cache analysis, category selection, and cleanup activity | Available |
| <code>flash_kali_cache_cleaner_core.py</code> | Symlink-safe cache inventory, profiles, and allowlisted cache deletion engine | Available |
| <code>flash_kali_maintenance.py</code> | Read-only disk/duplicate/large-file scans, health reporting, driver inventory, APT update listing, and reversible user autostart management | Available |
| <code>flash-audio-enhancement-kali.sh</code> | Hardware-aware ALSA, Intel SOF/Realtek firmware, and optional EasyEffects speaker enhancement | Available |
| <code>flash-intel-graphics-kali.sh</code> | Intel UHD/iGPU firmware, Mesa OpenGL/Vulkan, VA-API, hardware detection, and diagnostics | Available |
| <code>flash-intel-color.sh</code> | Persistent RGB gamma LUT, brightness offset, contrast, and per-channel color tuning through X11 RandR or direct DRM/KMS | Available |
| <code>flash-intel-control-center.py</code> | IGCC-inspired control center with Graphics profiles, Display/Color, MPV Video, GPU Memory, Performance, System and Support pages | Available |
| <code>flash_intel_kernel_backend.py</code> | Intel DRM telemetry, guarded Xe frequency/backlight writes, and sanitized root-authorized read-only OS/hardware inventory | Available |
| <code>flash_intel_display_backend.py</code> | EDID decoding, kernel connector inventory, allowlisted connector-property validation, ICC file validation and colord display-profile mapping | Available |
| <code>flash_intel_memory_backend.py</code> | Read-only GPU VRAM/GTT accounting, explicit Graphics Stolen Memory ranges and DedicatedSegmentSize explanation | Available |
| <code>flash_intel_gaming_backend.py</code> | Per-game Mesa/MangoHud profiles, Gamescope FSR/NIS wrappers and clearly marked native DLSS/FSR/XeSS preferences | Available |
| <code>flash_intel_color_pipeline.py</code> | Tested hue/saturation CTM matrix construction, composition and RandR S31.32 conversion | Available |
| <code>flash-intel-ctm.c</code> | Unprivileged XRandR CTM probe/set helper with read-back verification and cloned-output protection | Available |
| <code>flash_intel_ddc.py</code> | DDC/CI external monitor discovery, VCP parsing and bounded brightness/contrast/RGB gain/black-level controls | Available |
| <code>flash-oled-dark-mode-kali.sh</code> | Reversible OLED-black GTK 2/3/4 and Xfce Terminal theme with backup and restore | Available |
| <code>flash-performance-tuner.py</code> | Adaptive CPUFreq governor/EPP tuning, thermal safeguards, RAM-aware thread limits, and GPU VRAM telemetry | Available |
| <code>flash-kali-system-tuner.py</code> | Kali system diagnostics and safe orchestration of the adaptive CPU/swap tuner, optional SSD trim, and isolated DWM/Picom profile | Available |
| <code>install-flash-kali-system-tuner.sh</code> | One-command curl installer for the Kali system tuner, optional CPU service, and DWM/Picom dependencies | Available |
| <code>tests/test_flash_kali_system_tuner_install.py</code> | Installer validation, ownership, DWM gating, and safe-uninstall contract tests | Available |
| <code>systemd/user/flash-kali-dwm-tuner.service</code> | Persistent user service that monitors DWM sessions and manages only the FLASH Picom process | Available |
| <code>tests/test_flash_kali_system_tuner.py</code> | DWM detection, Picom profile preservation, compositor conflict protection, and backend selection tests | Available |
| <code>flash-performance-tuner-install.sh</code> | Installs, enables, and removes the adaptive performance systemd service | Available |
| <code>flash-performance-suite-install.sh</code> | Hardware-aware unified installer for FLASH CPU/swap tuning, Intel Control Center and supported ThinkPad/TLP power features | Available |
| <code>systemd/flash-performance-tuner.service</code> | Boot-enabled system service for adaptive CPU and resource tuning | Available |
| <code>tests/test_flash_performance_tuner.py</code> | CPU governor selection, external power-manager detection, swap policy, restoration, EPP and RAM concurrency tests | Available |
| <code>tests/test_flash_performance_suite_installer.py</code> | Unified suite installer detection, dependency staging and hardware-gating regression tests | Available |
| <code>flash-laptop-speaker-clarity.json</code> | SHA-256-verified 10-band EasyEffects output EQ preset | Available |
| <code>tests/test_sunbird_loader_metadata.py</code> | Regression tests for current and historical Sunbird loader metadata | Available |
| <code>tests/test_thinkpad_battery_manager.py</code> | Installer contract and Bash syntax regression tests | Available |
| <code>tests/test_kali_cache_cleaner.py</code> | Cache-cleaner safety and interface contract tests | Available |
| <code>tests/test_kali_cache_cleaner_service.py</code> | systemd timer, installer, and user-only cleanup regression tests | Available |
| <code>tests/test_flash_cache_cleaner_gui.py</code> | GUI installer, allowlist, symlink safety, browser guard, and cleanup regression tests | Available |
| <code>tests/test_flash_audio_enhancement.py</code> | Audio installer safety, package selection, preset integrity, and Bash syntax regression tests | Available |
| <code>tests/test_intel_graphics_installer.py</code> | Intel graphics installer safety, PCI detection, package selection, and Bash syntax regression tests | Available |
| <code>tests/test_flash_intel_color.py</code> | Intel color-tuner CLI, display backend, persistence, and safety contract tests | Available |
| <code>tests/test_flash_intel_control_center.py</code> | Desktop UI syntax, navigation, kernel performance controls, capability-awareness and safe subprocess contract tests | Available |
| <code>tests/test_flash_intel_kernel_backend.py</code> | Intel DRM/sysfs telemetry, i915 read-only paths, Xe frequency validation, DRM fdinfo, backlight and power-sensor tests | Available |
| <code>tests/test_flash_intel_color_pipeline.py</code> | Hue/saturation transform, CTM composition, S31.32 conversion and RandR word-layout tests | Available |
| <code>tests/test_flash_intel_ctm_helper.py</code> | XRandR CTM helper, capability detection, privilege-boundary and rollback contract tests | Available |
| <code>tests/test_flash_intel_ddc.py</code> | DDC/CI monitor discovery, VCP parsing and safe write-bound tests | Available |
| <code>tests/test_flash_intel_display_backend.py</code> | EDID parsing, connector properties, ICC validation and colord matching tests | Available |
| <code>tests/test_flash_intel_memory_backend.py</code> | GPU memory-region, GTT and Intel dedicated-memory semantics tests | Available |
| <code>tests/test_flash_intel_gaming_backend.py</code> | Safe per-game profiles, Gamescope render scaling, FSR/NIS wrapper and native upscaler semantics tests | Available |
| <code>tests/test_oled_dark_mode.py</code> | OLED dark-mode syntax, safety, configuration-preservation, and restore regression tests | Available |
| <code>.github/workflows/validate-linux-tools.yml</code> | Bash syntax and Python regression-test checks on pushes and pull requests | Available |


| <code>flash-android11-termux-tuner.sh</code> | Android 11 Termux maintenance, device diagnostics, root/Shizuku detection, reversible UI animation tuning and restore | Available |
 
### Android 11 / Termux tuner

Run this from **Termux**:

```bash
pkg install -y curl
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-android11-termux-tuner.sh -o "$HOME/flash-android11-termux-tuner.sh" &&
chmod +x "$HOME/flash-android11-termux-tuner.sh" &&
bash "$HOME/flash-android11-termux-tuner.sh" --auto
```

The tuner performs Termux package maintenance and read-only device diagnostics without root. When root or an authorized Shizuku `rish` shell is already available, it can also apply reversible Android animation-scale settings after saving the original values. It does not exploit the device, self-grant root, bypass ADB pairing, silently unlock the bootloader, change CPU voltage/governors/thermal limits, disable Android packages, or delete user data. Use `--restore` to restore the saved animation values and `--adb-guide` for the supported ADB/Shizuku setup guidance.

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

## // Intel display color tuning

The FLASH Intel Color Tuner changes the display pipeline's per-CRTC RGB gamma lookup table. It offers brightness offset, contrast, gamma, and independent red/green/blue gain controls. Settings are saved in the user's configuration directory and automatically reapplied at login in X11 sessions. Run it as your normal desktop user; do not start the installer with `sudo`.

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


### FLASH Intel Graphics Control Center UI

The installer creates an executable **FLASH Graphics Control Center** shortcut on your XDG Desktop folder and an application-menu entry under Settings. Both launch the UI through <code>~/.local/bin/flash-intel-color.sh ui</code>. The launcher downloads and validates the UI, Intel kernel backend, colour-matrix maths, DDC/CI, EDID/colord, GPU memory and Mesa gaming-profile backends plus the XRandR CTM helper over HTTPS. It also installs a fixed, root-owned helper at <code>/usr/libexec/flash-intel-kernel-control</code>; this requires authorization during installation. The GUI checks helper ownership and permissions before requesting an individual privileged operation. The helper now includes a read-only hardware/OS inventory command covering DMI/firmware, CPU, memory, PCI, USB, block devices, loaded kernel modules and failed systemd units. Inventory commands are fixed and allowlisted, output identifiers are redacted, and the GUI remains unprivileged. Uninstall removes only FLASH-created launchers, installed application files and this exact helper. Run the installer as your normal desktop user, not as root.

The navy desktop combines feature categories found in **NVIDIA Control Panel / NVIDIA App**, **AMD Software: Adrenalin Edition**, **Intel Graphics Software** and **Intel Graphics Command Center**. Its pages are Home, Graphics, Display, Video, Performance, System, Support and Preferences. Display contains General, Color, Information and Global Settings tabs. FLASH provides Linux equivalents where the active Mesa/kernel/monitor stack exposes the underlying function; it is not a binary or feature-for-feature clone of those Windows drivers.

**3D and gaming profiles:** The Graphics page supports named per-application profiles. A profile can select the default GPU or a secondary Mesa GPU via <code>DRI_PRIME</code> when hybrid graphics are detected; enable/disable Mesa's disk shader cache and set its maximum cache size; optionally enable Mesa's experimental <code>mesa_glthread</code>; and configure MangoHud overlay fields including FPS, frame timing, CPU/GPU statistics, temperatures, clocks, power, VRAM/RAM, battery and per-process I/O. MangoHud profiles can also set an FPS limit, a Vulkan present/VSync mode and an OpenGL VSync interval. Profiles wrap games with **Gamescope FSR 1 spatial upscaling** or **Gamescope NIS** and now expose Gamescope's documented scaler modes: automatic, integer, fit, fill and stretch. Integer scaling uses whole-number nearest-neighbour multiples; Fit preserves aspect ratio, Fill crops to the target, and Stretch fills it. The wrapper uses the detected desktop output resolution and validated render-scale/sharpness settings. Gamescope is installed only when an APT candidate exists in the configured repositories. **DLSS, native FSR (including temporal/ML variants) and XeSS** are represented as game-integrated preferences: FLASH never pretends that an environment variable or root permission can activate them. Their actual activation remains inside each compatible game's renderer/settings. NVIDIA DLSS requires supported GeForce RTX hardware; XeSS availability depends on the game's API path, implementation and GPU compatibility; AMD's latest ML-based FSR feature set has its own generation-specific hardware requirements. Gamescope's FSR filter is FSR 1 and is not equivalent to FSR 2/3/4 or the newer ML-based FSR technologies. Launches use validated executable paths, argument arrays and a child-process environment; they do not modify system-wide driver files. See the [Gamescope options](https://github.com/ValveSoftware/gamescope#options), [NVIDIA DLSS hardware matrix](https://www.nvidia.com/en-us/geforce/technologies/dlss/), [AMD FSR support table](https://www.amd.com/en/products/graphics/technologies/fidelityfx/super-resolution.html) and [Intel XeSS developer guide](https://www.intel.com/content/www/us/en/developer/topic-technology/gamedev/xess.html). <Cite refs={["turn929194search0","turn335998search0","turn929194search6","turn261201search0","turn781225search1","turn781225search0","turn781225search3","turn645477search0"]}/>
**GPU memory and DedicatedSegmentSize:** The Performance page reports VRAM and GTT totals/usage only when the kernel exports those counters, and reports explicit **Graphics Stolen Memory** ranges if the kernel publishes them in <code>/proc/iomem</code>. It distinguishes these values from each other. Intel's historical <code>DedicatedSegmentSize</code> is a Windows graphics-driver compatibility/reporting value; it changes the memory amount reported to WDDM applications and does not create physical VRAM. Linux does not expose this as a supported writable hardware control. Actual DVMT/stolen-memory reservation is configured by system firmware during boot, so FLASH reports it only when the running kernel exposes it and does not provide a fake runtime slider. <Cite refs={["turn332665search55","turn332665search3","turn335998search10"]}/>


**Color pipeline and white point:** On X11, the Color page probes the selected output for a writable RandR <code>CTM</code> property. If present, FLASH enables Hue (-180° to +180°), Saturation (0–200%) and white-point temperature (2500–10000 K). Temperature uses a Bradford chromatic-adaptation matrix in linear RGB; hue and saturation use a separate YIQ chroma transform. These are real display-pipeline CTM transforms, not gamma-slider or MPV-only approximations. The selected display's existing CTM is preserved as the baseline, checked for outside changes, and restored on reset. Cloned outputs sharing one CRTC are rejected. Controls remain unavailable if the driver/X server does not expose a writable CTM. Wayland color transforms remain compositor-managed. <Cite refs={["turn245340view0","turn245340view1","turn245340view2","turn686314search12"]}/>

The Color page also includes brightness, contrast, gamma and independent RGB gains through the gamma LUT, quick presets, and saved color profiles. Gamma-LUT profiles are scoped to the selected output: a dedicated XRandR helper identifies its CRTC, refuses shared/cloned CRTCs, and saves each monitor's settings separately for login restoration. The global CLI behavior remains available when no output is specified. Color transforms and LUT values are still limited by the active display server and hardware.

**Display and Change Resolution:** The Display General page selects the connected output, advertised resolution and refresh rate, rotation and an XRandR desktop transform. The transform selector now includes fractional, unity and larger X/Y scale presets and accepts bounded custom XxY values (0.25x–4x per axis). Where the connector exposes a writable **scaling mode**, FLASH offers only the exact driver-advertised values (commonly Full, Full aspect or Center); it does not fabricate GPU-versus-display scaling switches. Global integer scaling is not a universal desktop control; integer scaling is offered in Gamescope game profiles. The page also includes an NVCP-inspired output-signal panel: desktop X root visual depth via <code>xdpyinfo</code>; output maximum BPC through the connector's <code>max bpc</code> property; connector colorspace choices; and Full/Limited/Automatic RGB range through <code>Broadcast RGB</code>. These controls are capability-gated and use a 15-second confirm/rollback. Max BPC is a driver request ceiling rather than proof of the negotiated wire depth, and Colorspace is colorimetry rather than a universal chroma-subsampling selector.
>
> **Custom resolutions and refresh rates:** On X11, the Custom Resolution panel generates a VESA CVT or reduced-blanking modeline using <code>cvt</code> from the <code>xcvt</code> package. FLASH bounds dimensions (320×240 through 16384×8640), refresh (24–360 Hz), pixel clock and timing fields; validates the modeline; checks EDID vertical/horizontal scan-rate and pixel-clock ranges where the monitor reports them; registers the mode with XRandR; and asks for confirmation with automatic rollback. This does not guarantee that a panel, cable, adapter or GPU link can handle a mode. Custom modes are temporary for the current X11 session and are intentionally not saved into login restoration. Wayland mode changes must be configured through the compositor.

For compatible **external** monitors, DDC/CI now exposes brightness (0x10), contrast (0x12), red/green/blue gain (0x16/0x18/0x1A) and RGB black levels (0x6C/0x6E/0x70) only when continuous values are returned by the monitor. Install <code>ddcutil</code> with <code>sudo apt install ddcutil</code>; the user must have access to the monitor's I²C device. These controls are separate from the laptop's physical panel backlight. FLASH bounds values to the monitor-reported range and attempts rollback if a multi-control update fails. <Cite refs={["turn378337search0","turn378337search2","turn378337search4","turn378337search6"]}/>

**ICC profiles:** The Color page can import validated <code>.icc</code>/<code>.icm</code> files and assign a default profile to the selected colord display device. This requires the optional <code>colord</code> service and a session display enumerator such as <code>xiccd</code> (Kali: <code>sudo apt install colord xiccd</code>). FLASH imports profiles into the user color-profile store and maps only a device whose <code>XRANDR_name</code> metadata exactly matches the selected connector. colord profile assignment does not by itself guarantee desktop-wide correction: a compatible session color-management service and application support must load the profile. <Cite refs={["turn397105search6","turn397105search3","turn397105search1"]}/>

**Performance:** The Performance page reads Intel DRM/PCI identity, i915/Xe frequency telemetry, Xe throttle reasons, runtime power state, RC6 residency where exposed, temperature and power/energy hwmon channels, plus per-process engine-time and memory counters from <code>/proc/PID/fdinfo</code>. Optional 3.5-second refresh calculates per-process busy percentages from the difference between successive cumulative engine counters. The first sample is marked as sampling; unavailable counters remain unavailable. When <code>power-profiles-daemon</code> is installed, FLASH offers only the profiles it reports (performance, balanced and/or power-saver). The control is disabled when TLP appears active. This changes the system power policy, not an Intel GPU voltage or overclock setting. Optional <code>intel_gpu_top</code> provides an additional live monitor; on Kali install it with <code>sudo apt install intel-gpu-tools</code> if desired.

For Xe devices whose GT exposes <code>freq0/min_freq</code>, <code>max_freq</code>, <code>rpn_freq</code> and <code>rp0_freq</code>, FLASH enables minimum/maximum frequency requests within driver-reported bounds. Changes are validated and verified after writing; rejected changes trigger a rollback. When direct access is not permitted, the UI requests authorization through <code>pkexec</code> for the fixed root-owned helper. The GUI never runs its user-writable Python backend as root. The same helper offers a separate read-only inventory operation; it executes only fixed diagnostic commands and does not accept paths, commands or write requests from the GUI. Firmware, thermal and power policy still determine the actual running frequency, and may throttle below the requested maximum. These limits are runtime requests, not a persistent overclock or a guarantee of higher performance.

**i915 policy:** The app reads available legacy and newer GT frequency/RC6 telemetry, but deliberately keeps i915 frequency controls read-only. It does not write undocumented legacy frequency files or module parameters. The exact attributes exposed vary by kernel and driver version.

**Video:** The Video page saves a named MPV profile with brightness, contrast, hue, saturation and gamma, plus optional hardware decoding (<code>hwdec=auto-safe</code>), display-resample interpolation, sharpness, HQDN3D noise reduction, deinterlacing, debanding, scaling filters and HDR tone-mapping selection. Quick presets include Standard, Cinema, Vivid, Low-light and Natural. These settings apply to MPV playback only and depend on MPV/FFmpeg filter support, installed VA-API/Vulkan drivers and the active video output. FLASH does not represent them as system-wide Intel video post-processing. Vendor/OEM skin-tone processing, DPST and panel self-refresh are not made into fake Linux controls. <Cite refs={["turn301761view3","turn301761view4","turn378337search9"]}/>

**Automatic dependencies:** The installer's APT routine checks the complete package set and installs missing compiler/X11/DRM development libraries, Python/Tkinter, XRandR, X11 diagnostics (<code>xdpyinfo</code>), CVT modeline generation (<code>xcvt</code>/<code>cvt</code>), Xfce settings tools, GSettings, Intel graphics firmware, DDC/CI and I²C utilities, colord/xiccd, MPV, Intel GPU tools, VA-API and Vulkan drivers/utilities, Mesa utilities, MangoHud, PCI/hardware inventory tools (<code>lshw</code>, <code>dmidecode</code>, <code>usbutils</code>, <code>util-linux</code>, <code>procps</code> and <code>kmod</code>), PolicyKit/<code>pkexec</code> and XDG utilities. Gamescope is installed as an optional dependency only when the configured APT repositories expose a candidate package; its absence does not block the rest of the control center. It waits for active APT/dpkg processes and never removes package-manager lock files. <code>xiccd</code> is a colord bridge for X11; do not run it alongside native desktop colour management on GNOME/KDE. <Cite refs={["turn605112search1","turn605112search12","turn605112search13","turn272416search1","turn644871search0"]}/>

**Low-level access policy:** FLASH uses documented DRM, RandR, sysfs, hwmon, runtime-PM, procfs and colord interfaces. The desktop UI is never run as root. Privilege elevation is limited to fixed commands in a root-owned helper: currently documented Xe frequency requests, named panel-backlight updates and a read-only system inventory. It does not provide a generic root shell or arbitrary command/path execution. FLASH does not patch kernel modules, write arbitrary MMIO or MSRs, use debugfs as a control API, modify undocumented driver parameters, change <code>/dev/dri</code> permissions, change GPU voltage or firmware, or reload the graphics driver. Missing hardware interfaces remain visibly unavailable instead of being simulated.

Open the graphical interface after installation:

<code>~/.local/bin/flash-intel-color.sh ui</code>

## // OLED pitch-black dark mode

FLASH OLED Dark Mode applies an **Elliot Alderson / Mr. Robot-inspired OLED pitch-black profile** to the appearance settings exposed by Kali's active desktop. Application surfaces remain pure black (`#000000`), with high-contrast light text, restrained graphite separators, teal accent (`#00A6A6`), deeper teal selection (`#003E46`) and a subtle mint cursor (`#5EEAD4`). It pairs these settings with a bundled 4K wallpaper whose base layer is pure black and whose teal glow, scanlines and circuit details are deliberately low-contrast. The design evokes the workstation's atmosphere without claiming to reproduce a fictional computer's exact configuration.

Install and apply it as your normal desktop user (do **not** use `sudo`):

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-kali.sh -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
```

The installer manages these user-level appearance settings:

| Area | Customization |
|---|---|
| GTK 2/3/4 applications | Pure-black surfaces, light text, teal accent/selection, graphite separators and consistent dark widgets |
| Motion and cursor | Disables GTK toolkit animations and cursor blinking, and removes GTK CSS transitions/animations |
| Xfce panel/taskbar | Pitch-black panel, transparent task buttons, restrained teal hover/active marker; existing panel layout/plugins remain unchanged |
| GTK Task Manager/System Monitor | Black list/table surfaces and deep-teal selected rows through GTK styling |
| Mousepad (Kali/Xfce Notepad) | Dedicated GtkSourceView style: pure-black editor canvas, white text, mint cursor, teal selection, restrained syntax colors, line numbers and current-line marker |
| Window decorations | Prefers already-installed Dust Blue / Kali-Dark / Adwaita-dark-compatible themes; otherwise leaves the current theme unchanged |
| Fonts | Selects an installed Linux UI font and prefers Hack for monospace, with generic fallbacks; no fonts are installed |
| Icons and cursor | Prefers already-installed RaveH2O / Papirus-Dark / Adwaita icon themes and an available light cursor theme; no theme packages are installed |
| Xfce Terminal | Pitch-black background, teal selection/mint cursor, restrained teal/graphite 16-color palette and selected monospace font |
| PowerShell | Adds a user-scoped PSReadLine color scheme and prompt when `pwsh` exists or a profile already exists |
| GNOME/MATE appearance | Sets the wallpaper, black background colours, dark-compatible installed theme/icon/cursor choices and font preferences only when schemas and keys are available |

The wallpaper is saved as `~/.local/share/backgrounds/flash-elliot-mr-robot-oled-wallpaper.svg`. On Xfce, the installer updates each already-existing monitor/workspace `last-image` and `image-style` property. On GNOME/MATE, it updates the supported background URI or filename, scaling mode and solid-black background colours. The SVG is validated before replacing the local copy. If the wallpaper cannot be retrieved or the current desktop exposes no compatible property, the existing background is left unchanged. Xfce/GNOME/MATE theme, icon, cursor, font and wallpaper values are backed up and restored individually. Xfce Terminal settings continue to use its Xfconf channel, with legacy `terminalrc` preferences for older releases.

**Animation scope:** GTK's toolkit-wide animation preference is disabled through GTK settings/Xfce Xsettings; GNOME/MATE animation preferences are disabled when their schemas and keys exist. GTK CSS transitions and animations are set to none, and GTK cursor blinking is disabled. This covers toolkit-level effects, not animation implemented privately inside an application, browser page, Electron/Qt UI, video, or a desktop component with its own independent animation engine. Xfce compositing is deliberately left enabled so transparency, shadows, and normal rendering are not broken; this does not claim to suppress every Xfwm/compositor effect.

Mousepad receives a dedicated `FLASH OLED Pitch Black` GtkSourceView style scheme using the same black/white/teal palette rather than relying only on the application window theme. The installer writes the scheme to per-user GtkSourceView 3.0, 4 and 5 style directories and also stages it in the Mousepad Flatpak data directory when present. For a native installation, it selects the scheme through `org.xfce.mousepad.preferences.view color-scheme` when that GSettings key exists and enables line numbers/current-line highlighting when supported. A Flatpak build may keep its own GSettings database; in that case select **FLASH OLED Pitch Black** under Mousepad **Edit → Preferences → View → Color scheme**. The scheme XML files and original Mousepad color-scheme/view preferences are included in rollback; existing files with the same scheme filename are backed up first.

The installer runs as the normal desktop user and does not use sudo, apt, install packages, download third-party theme packs, replace system theme files, change login/display managers, or modify drivers. It uses only appearance themes/icons/cursor assets that are already installed. It does not change panel geometry, panel position, plugins or compositor state. Toolkit and GTK CSS animations are disabled where supported, while Xfce compositing is deliberately preserved. Application-private animation engines, browsers, Qt/Electron themes, websites, login screens, boot screens and TTY consoles remain outside these desktop theme APIs.

Original settings are backed up under `~/.local/state/flash-oled-dark-mode/original` (plus Xfconf and GSettings snapshots). The installer also creates `~/.config/autostart/flash-oled-dark-mode.desktop` and a user-owned launcher so the theme and reduced-motion preferences are reapplied at graphical login. No systemd service or root access is required. Existing installations are upgraded by adding backups only for newly-managed preferences; the original first-run snapshots are retained.

Check or restore the theme:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
~/.local/bin/flash-oled-dark-mode-kali.sh restore
```

Use `restore` to restore files and Xfconf/GSettings preferences and disable automatic login apply. Use `uninstall` to restore settings and remove the installed FLASH command. Re-running `install` or `apply` preserves the first-run backup.

**Compatibility limits:** the theme applies to GTK applications and the Xfce desktop components described above. Qt applications, Electron apps with their own UI themes, browser websites, LightDM/login screens, boot splash, and TTY consoles are not forcibly modified. These applications use different theme systems; globally overriding them could break their existing toolkit or platform configuration. A black software theme only saves display power on panels that can actually turn black pixels off (such as OLED); it does not convert an LCD panel into OLED. Restart affected applications or log out and back in to reload every setting.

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


## // Safe cache cleanup

The FLASH Kali Cache Cleaner removes only selected regenerable caches. Run it as your normal desktop user (not with `sudo`):

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh | bash
```

**Quick detection is the default.** It checks only the existence and safety of the allowlisted cache directories, then cleans selected cache contents after confirmation. It does not recursively measure every file first.

Preview the quick cleanup plan without deleting anything:

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner.sh | bash -s -- --dry-run --user-only
```

Run a full recursive size analysis only when you need exact cache-size estimates:

```bash
flash-kali-cache-cleaner --analyze --dry-run --user-only
```

The normal run asks for confirmation through your terminal. Use `--yes` only when you intend to approve cleanup without a prompt. The recommended profile clears regenerable thumbnail, Fontconfig, Mesa shader, pip, uv, npm, Yarn, and Go build caches. APT downloaded archives are a separate optional operation using only `apt-get clean` and `apt-get autoclean`; it never uninstalls packages.

It does **not** remove installed packages, run `autoremove`, upgrade the system, delete browser profiles, touch documents or downloads, clear logs, or delete arbitrary files from `/etc`, `/usr`, `/var/lib`, `/boot`, `/tmp`, or `/var/tmp`. The CLI records filesystem capacity without crawling the disk. Actual space reclaimed depends on which allowlisted caches exist.



### FLASH Cache Cleaner Desktop

For a graphical interface inspired by CCleaner, install the FLASH desktop application:

```bash
curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' 'https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh?v=20261224-quick1' | bash
```

Open **FLASH Cache Cleaner** from the Kali application menu or double-click `flash-kali-cache-cleaner.desktop` on your Desktop. The installer uses the configured XDG Desktop folder (`xdg-user-dir DESKTOP`) and falls back to `~/Desktop`; it marks the shortcut executable and sets desktop trust metadata when `gio` is available. The installer uses the system Python Tk interface; when `python3-tk` is missing, it asks for administrator authentication and installs that GUI dependency only.

#### Cleaner

The cleaner provides category profiles, category search, a read-only cleanup preview, and JSON reports. On startup and after cleanup it uses quick path detection instead of a recursive size scan; the Analyze button remains available when you need size estimates. Cleanup requires a separate confirmation.
The terminal CLI and desktop GUI now share the same Python cache engine and fixed target allowlist. The legacy \`flash-kali-cache-cleaner.sh\` command is only an HTTPS-validated Python bootstrap; all analysis and deletion logic runs in \`flash_kali_cache_cleaner_cli.py\` and \`flash_kali_cache_cleaner_core.py\`. The desktop installer also creates \`~/.local/bin/flash-kali-cache-cleaner\`.

Quick detection is the default; use `--analyze` (or `--measure`) for recursive size measurement. Use the terminal command to preview or clean selected profiles:

\`\`\`bash
flash-kali-cache-cleaner --dry-run --user-only
flash-kali-cache-cleaner --analyze --dry-run --user-only
flash-kali-cache-cleaner --profile "Developer caches" --dry-run --user-only
flash-kali-cache-cleaner --profile "All user caches" --dry-run --user-only
flash-kali-cache-cleaner --yes --user-only
\`\`\`

\`--target ID\` can be repeated to choose individual allowlisted categories. \`--json\` writes a machine-readable report to stdout, and \`--report PATH\` saves a local JSON report. \`--user-only\` excludes APT; without it, APT archives are a separate operation protected by a package-manager activity check and sudo authentication.
Analyze now scans only the categories you selected, uses GNU `du` for native directory-size measurement, and shows category-by-category progress while scanning in the background. Quick detection is the default on GUI startup, post-clean refresh, CLI runs, and the scheduled user service; it checks allowlisted directory paths only. If GNU `du` is unavailable or cannot report a path during explicit analysis, the scanner falls back to the Python walker.

| Category | Cache targets |
|---|---|
| Desktop & graphics | Thumbnails, Fontconfig, Mesa shader cache |
| Package-manager caches | pip, uv, npm, Yarn, pnpm, Poetry, Composer |
| Developer caches | Go build, ccache, Meson, Cargo downloaded archives, Gradle caches |
| Browser caches | Firefox, Chromium, Chrome, Brave temporary cache directories |
| Media & application caches | Electron, GStreamer, OBS Studio, JetBrains, yt-dlp cache folders |
| System cache (optional) | APT downloaded package archives, with Polkit authentication |

Recommended categories are selected by default. Developer, browser, and media/application caches are optional. Browser cache cleanup is skipped while a supported browser process is running. Gradle, Cargo, and package-manager caches can require downloads or rebuilds again later.

#### Maintenance suite

The main window also includes these Linux-native maintenance tools:

| Tool | Function | Modification policy |
|---|---|---|
| Health Check | Reports root/home disk capacity, memory use, and conservative recommendations | Read-only |
| Disk Analyzer | Totals storage by top-level directory and file extension | Read-only |
| Large File Finder | Lists large files under a folder you choose, with a configurable size threshold | Read-only |
| Duplicate Finder | Hashes files and groups byte-identical duplicates; reports potential space savings | Read-only; no delete button |
| Startup Apps | Lists user-session autostart entries and can disable/restore them | Reversible; saves exact original file bytes before disabling |
| Software Updates | Lists packages marked upgradable in the local APT index | Read-only; does not refresh indexes or install updates |
| Hardware & Drivers | Displays kernel, PCI kernel-driver bindings, and USB device inventory | Read-only; no driver replacement |
| Scheduled Clean | Enables/disables the existing FLASH systemd user timer | User-level timer only |
| Tool Report Export | Saves the latest maintenance inspection results as local JSON | Local file export only |

Disk, large-file, and duplicate scans operate on a folder you explicitly select. They do not follow symbolic links or cross into other filesystems. Large-file and duplicate results are informational; FLASH does not delete or move those files.

Startup management is restricted to entries in your user autostart directory. Disabling an entry saves an exact recovery copy under `~/.local/state/flash-kali-cache-cleaner/startup-backups`; restoring it writes the saved original back. System-wide autostart entries are not listed or changed. Uninstalling the GUI deliberately preserves these startup backups.

The scheduled-cleaning screen manages only `flash-kali-cache-cleaner.timer` in your systemd **user** manager. The separate service installer creates the weekly Sunday 04:15 local schedule with up to 30 minutes of randomized delay. Its background cleanup runs `/usr/bin/python3` against the same CLI and core modules used by the desktop app; it remains user-cache-only and does not run APT.

**Protected data and unsupported Windows-only functions:** the GUI does not target browser profiles, cookies, saved passwords, browsing history, bookmarks, application settings, project folders, source code, installed packages, system configuration, system logs, `/tmp`, or `/var/tmp`. APT cleanup only runs `apt-get clean` and `apt-get autoclean`; it does not uninstall or upgrade packages. Linux has no Windows Registry, so registry repair is not applicable. Secure drive wiping, automatic driver replacement, cloud-account cleaning, and automatic package removal are not included.

Remove the desktop interface, its Desktop shortcut, and its application-menu entry without changing the weekly timer or deleting cache contents:

```bash
curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' 'https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh?v=20261224-quick1' | bash -s -- --uninstall
```

### Automatic weekly cleanup service

Install and enable the systemd **user timer** (no `sudo` required):

```bash
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash
```

The timer runs every **Sunday at 04:15 local time**, with up to 30 minutes of randomized delay. It uses `Persistent=true`, so a missed run is started when your systemd user manager next becomes active. It runs only while your user manager is available; on a normal desktop this means after you log in. The background service cleans only the allowlisted caches in your home directory. It does not invoke sudo or touch APT, avoiding password prompts and privileged background deletion.

Check the timer and recent logs:

```bash
systemctl --user status flash-kali-cache-cleaner.timer
systemctl --user list-timers flash-kali-cache-cleaner.timer
journalctl --user -u flash-kali-cache-cleaner.service -n 50 --no-pager
```

Run a cleanup immediately:

```bash
systemctl --user start flash-kali-cache-cleaner.service
```

Disable the schedule, or fully uninstall the user service and installed cleaner:

```bash
systemctl --user disable --now flash-kali-cache-cleaner.timer
curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall
```

The uninstaller removes only the FLASH-managed unit files and installed cleaner; it does not delete cache contents. To refresh the installed cleaner and unit files after repository updates, rerun the installation command.

## // Compatibility

| Requirement | Supported configuration |
|---|---|
| Primary distribution | Kali Linux |
| Compatible distributions | Debian-family systems, including Debian and Ubuntu |
| CPU architectures | x86-64 and ARM64 |
| Package manager | APT |
| Runtime | Bash and Python 3 |
| Desktop | XDG-compatible Linux desktop session |

The installer checks the operating system and CPU architecture before proceeding. Unsupported architectures and non-Debian-family distributions are rejected.

### Dependencies

The installer checks for the required utilities and installs missing APT packages when needed:

- <code>curl</code>, <code>ca-certificates</code>
- <code>tar</code>, <code>brotli</code>
- <code>python3</code>
- <code>util-linux</code> (for <code>setsid</code>)
- <code>xdg-user-dirs</code>

A working APT configuration and network connection are required.

## // Installation and recovery

The installer is designed to be safe to re-run after an interrupted setup.

1. It checks the operating system, architecture, and required dependencies.
2. It downloads the official Sunbird installer over HTTPS and checks the downloaded shell script with <code>sh -n</code>.
3. It runs the upstream installer non-interactively so the recommended Phoenix build can be selected automatically.
4. If the first Sunbird loader update fails after Phoenix has been installed, FLASH attempts a separate loader recovery.
5. Recovery resolves the correct current or historical loader from Sunbird's published metadata, downloads it with retries, and validates its CRC32 before replacing the installed loader.
6. On a later run, an existing Phoenix installation is reused; the installer checks the loader rather than downloading the large Phoenix package again.
7. It verifies the Sunbird launcher and creates a Desktop shortcut.

A loader that fails checksum validation is not installed. If recovery cannot complete, the script exits with an error instead of reporting a successful installation.

## // Run the tests

Run the repository checks locally:

~~~~bash
bash -n install-discord-phoenix-sunbird-kali.sh
bash -n flash-mrrobot-kali.sh
bash -n thinkpad-battery-manager.sh
bash -n flash-audio-enhancement-kali.sh
bash -n flash-intel-graphics-kali.sh
bash -n flash-intel-color.sh
python3 -m py_compile flash-intel-control-center.py flash_intel_kernel_backend.py
bash -n flash-oled-dark-mode-kali.sh
bash -n flash-performance-tuner-install.sh
python3 -m py_compile flash-performance-tuner.py
systemd-analyze verify systemd/flash-performance-tuner.service
bash -n flash-kali-cache-cleaner.sh
bash -n flash-kali-cache-cleaner-service.sh
bash -n flash-kali-cache-cleaner-ui.sh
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
│   ├── test_flash_cache_cleaner_gui.py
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
│   └── test_flash_performance_suite_installer.py
├── install-discord-phoenix-sunbird-kali.sh
├── flash-mrrobot-kali.sh
├── thinkpad-battery-manager.sh
├── flash-kali-cache-cleaner.sh
├── flash-kali-cache-cleaner-service.sh
├── flash-kali-cache-cleaner-ui.sh
├── flash-kali-cache-cleaner-ui.py
├── flash_kali_cache_cleaner_core.py
├── flash_kali_maintenance.py
├── systemd/
│   ├── flash-performance-tuner.service
│   └── user/
│       ├── flash-kali-cache-cleaner.service
│       └── flash-kali-cache-cleaner.timer
├── flash-audio-enhancement-kali.sh
├── flash-intel-graphics-kali.sh
├── flash-intel-color.sh
├── flash-intel-control-center.py
├── flash_intel_kernel_backend.py
├── flash_intel_display_backend.py
├── flash_intel_memory_backend.py
├── flash_intel_gaming_backend.py
├── flash_intel_color_pipeline.py
├── flash_intel_ddc.py
├── flash-intel-ctm.c
├── flash-oled-dark-mode-kali.sh
├── flash-performance-tuner.py
├── flash-performance-tuner-install.sh
├── flash-performance-suite-install.sh
├── flash-laptop-speaker-clarity.json
└── README.md
~~~~

## // Security notes

- The installers must be run as the normal desktop user, not as root.
- The cache cleaner uses a fixed allowlist and requests sudo only for APT archive cleanup; it does not remove installed packages or personal files.
- APT elevation is requested only when system dependencies are missing.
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

- Always installs the FLASH Adaptive Performance Tuner systemd service for CPU governor/EPP policy, CPU/RAM-aware thread hints, GPU-memory telemetry and adaptive swap.
- Detects Intel display controllers by PCI vendor and device class. On Intel graphics systems, it runs the existing FLASH Intel Control Center installer as the desktop user. That installer resolves and installs its full feature dependencies (X11/DRM build tools, Python Tk, Intel graphics/VA-API/Vulkan diagnostics, MangoHud, MPV, DDC/CI, ICC and related tools), compiles its helper, and installs the protected kernel backend and desktop shortcuts.
- Detects Lenovo/IBM ThinkPad models and checks for both native battery charge-threshold controls. Only when both controls exist and no competing power manager is active does it install the repository's TLP-based ThinkPad manager. This component configures the repository's 85% charge-resume / 88% stop policy and enables TLP boot and suspend/resume handling. It is not installed on other laptops.

**CPU policy ownership:** FLASH writes CPUFreq governor/EPP controls only when no external CPU power manager owns them. It uses `powerprofilesctl` when Power Profiles Daemon is active and defers to active TLP, `auto-cpufreq`, `tuned`, Intel LPMD, Laptop Mode or System76 Power services instead of competing with them. The service continues RAM/thread recommendations, swap management and telemetry where supported. The suite does not disable or remove existing power managers.

The ThinkPad battery manager is deliberately hardware-gated because its 85% / 88% charge thresholds change battery charging policy. The installer will report when this feature is skipped due to unsupported hardware or a competing power manager. A later component failure can leave earlier successfully installed components in place; rerunning the suite installer is safe and completes missing setup.

Check the final state:

```bash
sudo flash-performance-tuner status
sudo systemctl status flash-performance-tuner
sudo journalctl -u flash-performance-tuner -f
```

---

## FLASH Adaptive Performance Tuner

The FLASH Adaptive Performance Tuner is a systemd-managed service for Kali Linux laptops and desktops. It polls hardware state every 15 seconds and adjusts only interfaces exposed by the active Linux CPU driver.

**What it adapts:**
- CPU governor selection using AC/battery state, CPU load, available governors, and thermal readings. It uses the `performance` governor only for sustained demand when a temperature sensor is available and reports a safe temperature; otherwise it prefers `schedutil` or another supported governor.
- Energy Performance Preference (EPP) where the CPU driver exposes it.
- Build and compute concurrency hints from online CPU threads and available RAM. New login shells source `/run/flash-performance-tuner/limits.env`, which exports `MAKEFLAGS`, `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, and FLASH resource variables.
- GPU memory telemetry through `nvidia-smi` or DRM sysfs when available. Integrated Intel graphics is identified as shared system memory. High reported dedicated-VRAM pressure reserves one parallel-job slot.
- Active swap detection from `/proc/swaps`, including zram, disk/SSD, mixed-priority and zswap-backed configurations.
- Adaptive `vm.swappiness` tuning based on available RAM, active swap type and thermal state. zram can use a higher target; disk-backed swap stays more conservative. With no active swap, FLASH leaves swappiness unchanged.
- Swap telemetry (total/used/free, active devices and zram compression metadata) in the status report.

**Safety boundaries:** The service does not overclock, raise voltage, force CPU frequency limits, disable thermal controls, allocate VRAM, or set GPU clocks. It does not run `swapon`, `swapoff`, create/resize/delete swap devices, edit `/etc/fstab`, or write permanent `sysctl.d` configuration. It changes only the live `/proc/sys/vm/swappiness` control when an active swap device exists; the original value is saved and restored on a normal service stop. A reboot starts with the system's normal boot configuration and FLASH reapplies its runtime policy. It does not compete with active external power managers (TLP, Power Profiles Daemon, auto-cpufreq, tuned, Intel LPMD, Laptop Mode or System76 Power). When `power-profiles-daemon` is active, it uses `powerprofilesctl`; with other managers it defers CPUFreq writes. Unsupported governor/EPP controls are left untouched. Original CPU policy or power profile is restored on a normal service stop.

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

Uninstall:

```bash
tmp="$(mktemp)" && curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh -o "$tmp" && sudo bash "$tmp" --uninstall; result=$?; rm -f -- "$tmp"; exit "$result"
```

For systems with temperature or VRAM telemetry unavailable, those fields are reported as unavailable; the service will not invent readings or attempt unsupported hardware controls.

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

## FLASH Kali System & DWM Tuner

<code>flash-kali-system-tuner.py</code> is the conservative top-level entry point for Kali Linux performance maintenance. It reuses the repository's existing **FLASH Adaptive Performance Tuner** rather than introducing a competing CPU or swap controller.

Run all commands from your logged-in desktop session as your normal user. Do **not** run this tool itself with <code>sudo</code>:

~~~~bash
python3 flash-kali-system-tuner.py status
python3 flash-kali-system-tuner.py apply
~~~~

**What it handles:**
- CPU governor and EPP selection, thermal safeguards, RAM/VRAM-aware job limits, and live swap policy are delegated to <code>flash-performance-tuner.py</code>. If the systemd performance service is already active, the system tuner does not start a second controller.
- Hardware, kernel, memory, CPUFreq, active power managers, storage discard capability, current window manager, compositor and <code>fstrim.timer</code> state are reported without changing them.
- Optional <code>--enable-trim</code> enables systemd's weekly <code>fstrim.timer</code> only after a discard-capable non-rotational block device is detected. The previous timer state is saved for restoration. It does not run <code>fstrim</code> directly or erase filesystem data.
- When suckless **DWM** is the active window manager, the tool creates a dedicated Picom profile that disables shadows/fading, retains VSync and uses damage tracking. GLX is selected only when <code>glxinfo</code> confirms direct rendering and OpenGL 3.3 or newer; otherwise the profile uses XRender. The user's existing Picom configuration is never overwritten.
- The persistent <code>flash-kali-dwm-tuner.service</code> user service checks the session every 10 seconds, obtains X11 display variables from the current user's DWM process when needed, prepares the DWM profile, and starts Picom only when no known compositor is active. When DWM exits, it stops only the Picom PID recorded by FLASH. If another compositor is already active, it leaves it alone.
- The DWM service waits when DWM is not active and automatically applies the profile in a later DWM session. It does not edit DWM's C source, keybindings, layouts, status bar or login command.

Examples:

~~~~bash
# Read-only report
python3 flash-kali-system-tuner.py status

# Apply the existing adaptive CPU/swap policy and prepare DWM's low-effects profile
python3 flash-kali-system-tuner.py apply

# Opt in to the weekly SSD trim timer
python3 flash-kali-system-tuner.py apply --enable-trim

# DWM-specific profile; optionally start Picom when no compositor is active
python3 flash-kali-system-tuner.py dwm --backend auto
python3 flash-kali-system-tuner.py dwm --backend auto --start

# Monitor DWM automatically through the persistent user service
systemctl --user status flash-kali-dwm-tuner.service
journalctl --user -u flash-kali-dwm-tuner.service -f

# Restore FLASH-owned desktop/trim changes; --cpu also restores saved CPU policy
python3 flash-kali-system-tuner.py restore
python3 flash-kali-system-tuner.py restore --cpu
~~~~

**DWM scope:** suckless DWM's layout, border, bar and keybinding settings are compiled from its C configuration. This utility does not overwrite <code>config.h</code>, patch arbitrary DWM forks, rebuild the window manager, or change the login-session command. The DWM user service automatically manages the separate Picom compositor profile; it does not pretend to make DWM's compile-time C options dynamically configurable. DWM's official documentation describes its compile-time configuration model: [suckless DWM](https://dwm.suckless.org/).

**Safety boundaries:** the tool does not alter kernel parameters, bootloader settings, <code>/etc/fstab</code>, permanent <code>sysctl.d</code> files, CPU voltage/frequency limits, GPU clocks or VRAM allocation. It does not disable thermal controls, stop another compositor, disable a power manager, or rewrite DWM source. Existing CPU policy remains owned by TLP, Power Profiles Daemon, auto-cpufreq, tuned and other recognized managers. <code>--enable-trim</code> is explicitly opt-in. The DWM service runs without root privileges, preserves custom Picom files, and records the exact PID/config pair for the compositor it launches. Uninstall stops/removes only the FLASH-marked DWM user unit; a custom unit is left untouched. The DWM profile is written under <code>~/.config/flash-kali-system-tuner/</code> and only an unchanged FLASH-generated file is removed by <code>restore</code>.

The script uses Python 3's standard library. <code>picom</code>, <code>glxinfo</code>, <code>wmctrl</code>, <code>systemctl</code> and <code>sudo</code> are optional; missing utilities cause the related feature to be skipped rather than installed automatically.
---

## // Android Elliot OLED pitch-black profile

\`flash-oled-dark-mode-android.sh\` is a **separate Android implementation** of the FLASH OLED / Elliot-inspired appearance. It runs on your Linux PC and controls one explicitly selected, authorized Android device through ADB. It is designed for OnePlus OxygenOS, including the Nord 3 EU/global model \`CPH2493\`, but supports other Android 10/API 29+ devices that expose the standard ADB controls.

**Appearance and controls:**

| Area | Android implementation |
|---|---|
| System theme | Enables Android dark mode through \`cmd uimode night yes\` |
| Animations | Sets window, activity-transition and animator duration scales to \`0.0\` |
| Wallpaper | Generates a portrait 620 × 1386 OLED-black wallpaper with restrained teal circuit details, then copies it to the phone's Pictures folder |
| Teal system accent | Choose the wallpaper-derived/custom teal colour in OxygenOS **Settings → Wallpapers & style → Colors** |
| App appearance | Apps that follow Android's system dark theme use their supported dark palettes; the script does not forcibly recolour apps that ignore it |
| Rollback | Restores the original night-mode setting and each original animation-scale value from a per-device PC backup |

The Android dark theme is supported by Android 10 and newer. The three animation-scale keys are Android's documented \`Settings.Global\` controls; setting the scales to zero disables those framework-managed transitions and animations. These controls do not disable animations implemented privately by an app. [Android dark-theme documentation](https://developer.android.com/develop/ui/views/theming/darktheme) · [Android Settings.Global reference](https://developer.android.com/reference/android/provider/Settings.Global).

### Install from Ubuntu / Linux

On the phone, enable **Developer options → USB debugging**, connect it to the PC, and approve the computer's RSA debugging prompt. Install Android Platform Tools (\`adb\`) on the PC first. Do not run this script with \`sudo\`.

\`\`\`bash
adb devices -l

tmp="$(mktemp)" &&
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-android.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" apply
result=$?
rm -f -- "$tmp"
exit "$result"
\`\`\`

When exactly one authorized device is connected, it is selected automatically. With multiple phones or emulators, pass the serial shown by \`adb devices -l\`:

\`\`\`bash
bash flash-oled-dark-mode-android.sh --serial CPH2493-TEST apply
\`\`\`

The wallpaper generator uses Python 3's standard library only. The installer copies the generated PNG to \`/sdcard/Pictures/\` and opens Android's image attachment flow. Confirm **Set wallpaper** on the phone and select Home screen, Lock screen, or both. Then open **Settings → Wallpapers & style → Colors** and choose a teal wallpaper/custom accent. On OnePlus Nord 3, OxygenOS exposes wallpaper-derived and custom system colours in this picker; the exact appearance can vary by OxygenOS release. [OnePlus Nord 3 user manual](https://service.oneplus.com/content/dam/support/user-manuals/en/OnePlus_Nord_3_5G_User_Manual_EN.pdf).

### Check and restore

\`\`\`bash
bash flash-oled-dark-mode-android.sh --serial CPH2493-TEST status
bash flash-oled-dark-mode-android.sh --serial CPH2493-TEST restore
\`\`\`

The first-run backup is kept on the PC under \`~/.local/state/flash-oled-dark-mode-android/<serial>/first-run\`. Re-applying the profile preserves the original snapshot.

**Wallpaper rollback limitation:** Android does not provide a standard, unprivileged ADB command to export the current OEM wallpaper for exact restoration. The script therefore does not pretend to back it up. \`restore\` returns the dark-mode and animation settings; choose your previous wallpaper again in **Wallpapers & style**. The generated wallpaper file remains in Pictures so it is not removed while Android may still be displaying it.

**Safety scope:** no root, Shizuku, Termux, app installs, package changes, bootloader unlock, private OxygenOS overlays, or system-file edits. The script refuses Android versions older than API 29, requires one unambiguous authorized device, saves settings before changing them, verifies the applied animation values, and rolls settings back if an apply operation fails. It does not change screen refresh rate, brightness, resolution, font, launcher layout, fingerprint animation, or app-specific themes.
