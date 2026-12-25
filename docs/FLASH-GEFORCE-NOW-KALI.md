# FLASH GeForce NOW for Kali Linux

FLASH GeForce NOW is a Kali-native launcher, dedicated Chromium app-window browser, and diagnostics companion for NVIDIA GeForce NOW. The FLASH browser runs Chromium directly in app mode with its own isolated profile; it does not invoke xdg-open, the desktop default-browser handler, or the user's ordinary Chromium profile. The official NVIDIA Linux Flatpak remains available as a separate, recommended compatibility path. FLASH does not reimplement NVIDIA's cloud streaming backend, provide games, or replace a GeForce NOW membership.

## Install

Run this as the normal desktop user, not with sudo:

~~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh \
  | bash
~~~~

The installer checks Kali/Debian-family dependencies, including a Chromium-family executable, requests administrator authorization for missing APT packages and for the controller bridge service, downloads and syntax-checks the launcher, creates a desktop shortcut and application-menu entry that start the dedicated FLASH Chromium window, installs/enables the controller bridge and its `python3-evdev`/`kmod` dependencies by default, then checks NVIDIA's published Flatpak runtime before any native-client installation. If NVIDIA's app still requires an EOL runtime, the native Flatpak is skipped and the FLASH browser/controller setup completes. Use `--no-controller-bridge` to skip controller service installation.

For the NVIDIA Flatpak dependency, the installer adds Flathub and NVIDIA's official remote in the same **user** installation, then reads the NVIDIA app's published Flatpak metadata to discover its exact Freedesktop runtime branch. It calculates the branch's end-of-life date from the Freedesktop SDK's two-year support lifecycle and installs the declared runtime only while it is supported. Both runtime and application use `--user`; do not install one in system scope and the other in user scope.

**Current upstream limitation (24 December 2026):** NVIDIA's published GeForce NOW manifest still declares `org.freedesktop.Platform/x86_64/24.08`. Freedesktop 24.08 support ended on 30 September 2026 (EOL from 1 October 2026). The installer therefore skips the native Flatpak rather than downloading an unsupported runtime or pretending that 26.08 is ABI-compatible. It still completes the FLASH browser and controller setup. When NVIDIA republishes the app against a supported branch (for example 25.08 or 26.08), the installer discovers that branch automatically and proceeds without a code change. This is an upstream packaging issue; forcing a different runtime is not a safe workaround.

**Automatic native-app menu integration:** when NVIDIA's native Flatpak is present, FLASH installs a reversible user-level override for `com.nvidia.geforcenow.desktop`. The GeForce NOW entry keeps its NVIDIA name and icon, but its `Exec` routes through FLASH's automatic network-tuning + Gamescope FSR pipeline. The vendor Flatpak export and NVIDIA client files are left untouched. If a custom user desktop entry already existed, FLASH backs it up under `$XDG_STATE_HOME/flash-geforce-now-kali/native-desktop/` and restores it on uninstall. This is a desktop-launch integration around the official client, not a modification of NVIDIA's proprietary application code or private preferences. If the native Flatpak is absent or its entry cannot be safely resolved, the installer skips the override.

To inspect the runtime declared by the published NVIDIA app:

~~~~bash
flatpak remote-add --user --if-not-exists GeForceNOW https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo
flatpak remote-info --user --show-metadata GeForceNOW com.nvidia.geforcenow | grep -E '^runtime='
~~~~

Do not force an EOL runtime or substitute 26.08 with `flatpak run --runtime-version`; Flatpak documents that using a runtime with a different ABI is undefined and unsupported. Re-run the FLASH installer after NVIDIA updates the manifest.

Launch from the desktop shortcut, the application menu, or:

~~~~bash
flash-geforce-now-kali
~~~~

Useful CLI commands:

~~~~bash
flash-geforce-now-kali --install-native
flash-geforce-now-kali --launch
flash-geforce-now-kali --web
flash-geforce-now-kali --browser
flash-geforce-now-kali --upscaled-native --upscaler fsr
flash-geforce-now-kali --upscaled-browser --upscaler fsr
flash-geforce-now-kali --upscaled-native --upscaler nis
flash-geforce-now-kali --upscaled-browser --upscaler nis
flash-geforce-now-kali --network-test
flash-geforce-now-kali --speed-test
flash-geforce-now-kali --network-optimize
flash-geforce-now-kali --gamepad-test
flash-geforce-now-kali --install-controller-bridge
flash-geforce-now-kali --remove-controller-bridge
flash-geforce-now-kali --ultimate-profile 5k120 --speed-test
flash-geforce-now-kali --ultimate-profile cinematic
flash-geforce-now-kali --ultimate-features
flash-geforce-now-kali --install-qos-scheduler
flash-geforce-now-kali --qos-status
flash-geforce-now-kali --remove-qos-scheduler
flash-geforce-now-kali --wifi-low-latency
flash-geforce-now-kali --restore-wifi
flash-geforce-now-kali --native-integration-status
flash-geforce-now-kali --remove-native-integration
~~~~

## Included features

- Native-app management through NVIDIA's official GeForceNOW Flatpak remote and com.nvidia.geforcenow app ID.
- Transparent native menu integration: clicking NVIDIA's own GeForce NOW app icon applies FLASH's reversible network tuning and Gamescope FSR first. The installer writes a managed per-user desktop override, disables D-Bus activation for that override so its command is honored, preserves the vendor Flatpak desktop export, and restores an existing user override on uninstall.
- Dedicated FLASH Chromium browser window for https://play.geforcenow.com/mall/, using a private per-app profile under ~/.local/share/flash-geforce-now-kali/chromium-profile. It does not open the system default browser or share the user's normal browser cookies, extensions, or profile.
- Gamepad discovery from Linux input devices and a loopback-only browser Gamepad API tester. NVIDIA explicitly lists Xbox and DualSense/DualShock 4 controllers; additional controllers may work depending on Linux kernel and browser support.
- Linux evdev-to-uinput compatibility bridge for the case where a controller works in Linux but Chromium does not expose it through the Gamepad API. The main installer enables it by default and installs its Python/system dependencies; use the main installer's `--no-controller-bridge` option to skip it.
- Automatic host-side optimization on the built-in native-client launch: FLASH applies its reversible Wi-Fi low-latency / adaptive CAKE-or-fq_codel tuning first, then wraps NVIDIA's native client in Gamescope FSR 1.0. If network authorization or tuning fails, launch continues with a warning; if Gamescope/FSR is unavailable, the client falls back to a normal native launch. The installer installs Gamescope when the configured APT repositories provide it.
- Network diagnostics for gateway and public-reference ping, packet loss/jitter, Wi-Fi average signal/retries/failures, interface RX/TX errors and drops, qdisc drop/overlimit/backlog counters, negotiated link rates, NVIDIA web reachability and an opt-in bounded 8 MB throughput sample.
- Reversible `--network-optimize` workflow, also run automatically before the built-in native-client launch: Wi-Fi power-save tuning (with a saved restore state) plus the existing ownership-checked adaptive CAKE/fq_codel scheduler. Active QoS is detected and not redundantly reinstalled. It does not guess a fixed WAN bitrate or replace a pre-existing custom qdisc.
- Optional integration with FLASH's separate adaptive CAKE/fq_codel scheduler. The GUI/CLI can install it, show its status, or remove it and restore only its still-owned queue disciplines.
- Temporary Wi-Fi power-save disable on the native auto-launch path. The original state is recorded in ~/.local/state/flash-geforce-now-kali/wifi-power-save.json; `--restore-wifi` replays that state. The saved original state is retained across launches and reused idempotently. Disabling power save may increase battery use.
- Shortcuts to NVIDIA's regional membership pages, system requirements, official network-test guide, and server-location guide.



## Kernel controller driver and browser compatibility

FLASH now uses a dedicated **Linux kernel input driver** for the GeForce NOW browser path. It is separate from the NVIDIA GPU driver and separate from the earlier userspace evdev/uinput bridge. The module attaches to Linux input-core controller devices and registers one normalized Xbox 360-compatible virtual gamepad for each recognized physical controller.

### Controller-family detection and automatic mapping

| Physical controller | Detected profile | Browser-facing layout |
|---|---|---|
| Xbox 360 / Xbox-compatible devices attached to Linux `xpad` | `xbox360-xpad` | Automatic correction of the legacy Xbox X/Y alias positions; canonical A/B/X/Y |
| Sony DualShock 4 | `dualshock4` | Cross, Circle, Square and Triangle keep their standard spatial positions |
| Sony DualSense | `dualsense` | Cross, Circle, Square and Triangle keep their standard spatial positions |
| Sony DualSense Edge | `dualsense-edge` | Same standard positions as DualSense |
| Other compatible Linux gamepads | `generic-gamepad` | Capability/range-based standard controls |

The virtual output advertises a Microsoft Xbox 360-compatible input identity (`045e:028e`) so Chromium can use the normal browser Gamepad API mapping. The module normalizes left/right stick ranges to signed 16-bit axes, preserves two analog triggers as 0–255 values, and maps D-pad hats and digital D-pad buttons. It detects third-party controllers through the kernel's `xpad` driver binding as well as common Microsoft hardware IDs.

The driver skips Valve's existing virtual Steam Input pad (`28de:11ff`) rather than wrapping it again. It does not install Steam or require the Steam client.

### Install / update

The main FLASH GeForce NOW installer now installs the DKMS kernel driver by default. To install or update it separately:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh
~~~~

Uninstall only the FLASH gamepad module and its managed rules:

~~~~bash
sudo bash install-flash-gfn-gamepad-kernel.sh --uninstall
~~~~

The installer builds for the running kernel, requires matching kernel headers and DKMS, registers the module for boot, and grants the active desktop seat access only to the synthetic FLASH gamepad. It does not add the user to the broad `input` group, disable Secure Boot, change module-signing policy, or modify other controller drivers. If Secure Boot rejects the unsigned module, enroll a signing key and sign the DKMS module; the installer stops rather than disabling Secure Boot.

The driver uses an exclusive grab of recognized physical gamepads by default. This prevents a game from receiving both physical and virtual events, but other local applications will not receive events from the grabbed physical node. Uninstall the module to restore the normal kernel input path.

### Per-controller keybinds and calibration

Each virtual controller exposes its detected profile and per-device controls under:

~~~~text
/sys/class/input/inputN/flash_gfn/
~~~~

Find the current profile directory:

~~~~bash
for p in /sys/class/input/input*/device/flash_gfn/profile; do
    [ -r "$p" ] && printf '%s: ' "$p" && cat "$p"
done
~~~~

Available attributes:

| Attribute | Function |
|---|---|
| `profile` | Read-only detected controller family |
| `deadzone` | Stick deadzone in normalized units, 0–8192; default 1966 |
| `invert_axes` | Bitmask: bit 0 left X, bit 1 left Y, bit 2 right X, bit 3 right Y |
| `button_map` | Per-device evdev button remaps, written as decimal `source:target` pairs |

Example: swap South/East for one controller only:

~~~~bash
echo '304:305 305:304' | sudo tee /sys/class/input/inputN/flash_gfn/button_map
~~~~

Set the stick deadzone to 5%:

~~~~bash
echo 1638 | sudo tee /sys/class/input/inputN/flash_gfn/deadzone
~~~~

Invert left and right Y axes (bits 1 and 3):

~~~~bash
echo 10 | sudo tee /sys/class/input/inputN/flash_gfn/invert_axes
~~~~

These settings apply to the individual virtual controller, not to all connected devices. FLASH also persists profiles across reconnects and reboots. Every virtual device exposes a stable hashed `profile_id`; the original device serial is never printed. The root-owned profile store is:

~~~~text
/etc/flash-geforce-now-gamepad/profiles.json
~~~~

List each connected controller's profile ID and detected family:

~~~~bash
for path in /sys/class/input/input*/flash_gfn/profile_id; do
    [ -r "$path" ] || continue
    printf '%s  ' "$(cat "$path")"
    cat "${path%/profile_id}/profile"
done
~~~~

Example:

~~~~json
{
  "version": 1,
  "controllers": {
    "0123456789abcdef": {
      "deadzone": 1200,
      "invert_axes": 10,
      "button_map": {
        "304": 305,
        "305": 304
      }
    }
  }
}
~~~~

Edit the JSON with root privileges, validate it, and apply it to connected pads:

~~~~bash
sudo nano /etc/flash-geforce-now-gamepad/profiles.json
sudo python3 /usr/local/lib/flash-geforce-now-gamepad/flash_gfn_gamepad_profiles.py --validate
sudo python3 /usr/local/lib/flash-geforce-now-gamepad/flash_gfn_gamepad_profiles.py --apply-all
~~~~
The kernel udev rule also runs the profile applier automatically for each newly created virtual controller. You can apply the saved profiles manually after editing them without rebooting.

The udev rule also applies the matching saved profile automatically when a new virtual gamepad is created. Profiles are keyed per physical controller identity, not per game/process. The profile manager rejects unknown fields, invalid button codes, duplicate output buttons, out-of-range deadzones and symbolic-link paths.

### Browser / GeForce NOW verification

Open **Controller profiles / browser input test** in FLASH, or run:

~~~~bash
flash-geforce-now-kali --gamepad-test
~~~~

The tester reads Chromium's actual `navigator.getGamepads()` result. Confirm that the virtual gamepad appears with **Mapping: standard**, then test:

- A / Cross, B / Circle, X / Square, Y / Triangle.
- LB/RB and both analog triggers.
- Left/right sticks, stick clicks and neutral centers.
- D-pad up/down/left/right.
- Back/Share, Start/Options and Guide where the kernel driver exposes them.

The browser page does not send controller data to a remote server. If Linux sees the physical device but the browser tester does not see the virtual one, inspect the kernel module and device access:

~~~~bash
lsmod | grep flash_gfn_gamepad
dmesg | grep -i flash_gfn_gamepad
grep -l 'FLASH Steam Input Compatible Xbox 360 Gamepad' /sys/class/input/input*/name
~~~~

### What “Steam Input-compatible” means here

This is a **kernel-level controller normalizer and per-device remapper**. It provides standard virtual gamepad input to browser games, exposes per-device button/deadzone/axis controls, and avoids double-wrapping a Valve Steam Input virtual device.

It is not Valve's proprietary Steam Input userspace engine. Steam's per-game action sets, action layers, radial menus, gyro-to-mouse behavior, overlay controller configurator and per-game profile UI remain Steam client functionality; those are not Linux kernel input APIs. The FLASH module does not claim to implement those features in kernel space.

The first driver version targets controllers that expose their gamepad buttons and axes through one Linux input node. Devices with split button/axis collections need a later composite-input layer. The module does not yet forward force feedback/rumble, DualSense adaptive-trigger effects, touchpad gestures, gyro/IMU, battery telemetry or proprietary Sony auxiliary controls. It also does not promise every third-party controller clone without hardware-specific testing.

CI compiles the module against Ubuntu kernel headers and checks mapping primitives. That is not equivalent to physical validation. Xbox 360, DualShock 4 and DualSense devices still need to be tested on the target Kali hardware and browser before claiming complete compatibility.

### Previous userspace bridge

Earlier FLASH versions installed `flash-geforce-now-controller-bridge.service`, a userspace evdev/uinput bridge. The new main installer removes that legacy service before enabling the kernel module so two input owners do not grab the same physical controller. The standalone userspace bridge remains available for manual fallback, but do not run it alongside the kernel module.


## Network tuning limits

The FLASH Chromium instance uses a clean, isolated profile with browser sync and extensions disabled to avoid unrelated profile activity. Chromium retains its normal platform GPU, video-decoder, WebRTC and QUIC selection; the launcher does not force unverified codec or GPU flags. FLASH does not rewrite DNS, routes, MTU, TCP sysctls, congestion-control settings, firewall policy, or arbitrary queue disciplines.

When the NVIDIA native Flatpak is installed, the normal **GeForce NOW** app-menu entry is routed through FLASH automatically; there is no separate network or upscaler command to run. The same pipeline is available from the built-in FLASH window's **Launch NVIDIA native app · Auto network + FSR** action. Network tuning runs before the client starts. The first QoS install or Wi-Fi change may request PolicyKit authorization. To inspect or undo the menu integration:

~~~~bash
flash-geforce-now-kali --native-integration-status
flash-geforce-now-kali --remove-native-integration
~~~~

The desktop override changes only the host launch command: Gamescope applies FSR to the native app's output, and FLASH adjusts the local host network. It does not write NVIDIA's private client preferences or account settings, set a forced streaming bitrate, or repair packet loss outside the local network. The original NVIDIA vendor desktop file stays untouched. The standalone optimization command remains available for manual maintenance:

~~~~bash
flash-geforce-now-kali --network-optimize
flash-geforce-now-kali --network-test
flash-geforce-now-kali --speed-test
~~~~

On Wi-Fi, this workflow saves the original power-save state and temporarily disables Wi-Fi power save. On wired connections it does not touch Wi-Fi settings. It then invokes the existing FLASH QoS installer; that service uses CAKE when available and fq_codel only as its safe fallback, checks existing qdisc ownership, and attempts CAKE `autorate-ingress` for download traffic where it can install the required IFB/ingress path. The default configuration does not impose a guessed fixed upload/download cap. If an existing root qdisc is custom or cannot be proven safe to replace, the scheduler relinquishes control instead of taking it over. QoS changes require administrator authorization. This helps address local queue buildup/bufferbloat; it cannot repair congestion or packet loss deeper in the ISP or NVIDIA network.

Restore only the reversible changes FLASH owns:

~~~~bash
flash-geforce-now-kali --restore-wifi
flash-geforce-now-kali --remove-qos-scheduler
~~~~

The expanded network report includes gateway and public-reference ping loss/jitter, Wi-Fi average signal, transmit retries/failures and receive-drop counters when the driver exposes them, interface RX/TX error/drop counters, qdisc dropped/overlimit/requeue/backlog counters, and the active qdisc. These are diagnostic samples, not measurements of the selected NVIDIA data center. A clean gateway test and bad public-reference test suggests a problem beyond the local Wi-Fi hop; drops/retries already present on the local interface point to the local link, driver, access point or cable. A public ping can also be deprioritized by a router; do not treat ICMP loss alone as proof that the GeForce NOW UDP stream loses the same percentage.

For GeForce NOW streaming quality, use the NVIDIA client's own controls:
- Keep **Max bit rate** on **Auto**, which NVIDIA recommends. Do not force a fixed high bitrate if the WAN path cannot sustain it.
- Use **Optimal Latency** under *Adjust for network conditions* when responsiveness is the priority, or **Optimal Quality** when image fidelity is the priority. Adaptive resolution changes can occur during temporary network trouble.
- Use NVIDIA's **HUD Sharpness Filter** when available on an eligible Ultimate client. This sharpens the HUD; it is not general video super-resolution.
- Enable **L4S** only when both the ISP path and router/network equipment support L4S/ECN. Otherwise NVIDIA says it has no effect.
- Prefer wired Ethernet; otherwise use a clean 5 GHz Wi-Fi link with strong signal and no congested repeater hop.

Local gateway ping, a Cloudflare throughput test, and HTTPS setup time for play.geforcenow.com are not substitutes for the NVIDIA streaming-path test. In the native client, open the top-left menu → Settings → TEST NETWORK. NVIDIA's test checks bandwidth, packet loss, jitter and round-trip ping to its data center. Use its result to choose the right service region and stream profile.



### Automatic native-client integration

The default **Launch NVIDIA native app · Auto network + FSR** action applies the existing FLASH network optimizer before starting the NVIDIA Flatpak. On Wi-Fi it saves and reuses the original power-save state; on wired links it does not touch Wi-Fi. It checks whether the FLASH QoS service is already active to avoid reinstalling it on every launch. The network operation runs in a worker thread and does not freeze the launcher UI.

After tuning, FLASH starts the NVIDIA client under Gamescope FSR 1.0. If local tuning is unavailable or authorization is declined, the client still starts and the status pane records the reason. If Gamescope, the display mode, or FSR startup fails, FLASH retries the native client without Gamescope. Restore the host-side network changes using the restore controls or the maintenance commands above.

This integration is implemented by FLASH around the official client. It does **not** inject code into NVIDIA's proprietary application, rewrite its private configuration, force an encoded bitrate, or alter NVIDIA account/server settings. Keep the NVIDIA client's **Max bit rate** on Auto and choose its own network-adaptation mode there. FSR is local spatial output upscaling; it does not improve the encoded stream bitrate or repair loss outside the local network.

### Dynamic upscaling and image-quality limits

FLASH provides an optional local GPU upscaling path through Valve's **Gamescope** compositor. It does not intercept the protected stream or copy decoded frames through a second process.

Launch with FSR 1.0:

~~~~bash
flash-geforce-now-kali --upscaled-native --upscaler fsr
flash-geforce-now-kali --upscaled-browser --upscaler fsr
~~~~

Or use NVIDIA Image Scaling (NIS):

~~~~bash
flash-geforce-now-kali --upscaled-native --upscaler nis
flash-geforce-now-kali --upscaled-browser --upscaler nis
~~~~

The launcher reads the current output mode with `wlr-randr`, `kscreen-doctor`, or `xrandr`, chooses a nested render size at approximately two-thirds of the monitor dimensions, and asks Gamescope to upscale to the detected output resolution. The upscaled Chromium launch uses a separate profile so it cannot collide with an already-running direct Chromium session. The built-in native-client launch now selects FSR automatically; NIS remains available through the explicit `--upscaler nis` path. The main installer adds Gamescope to the APT install set when it is available from the configured repositories. If FSR cannot start, FLASH falls back to a normal native launch.

FSR 1.0 and NIS are **spatial shader upscalers**, not neural super-resolution. They can improve edge definition and perceived sharpness when the stream is rendered below the monitor's native size; they cannot restore detail already destroyed by video compression, raise NVIDIA's encoded bitrate, or repair packet loss. They may also add GPU/compositor work and a small amount of display-path latency. Compare the direct and Gamescope paths on the actual GPU; keep the direct path when latency or GPU headroom is more important than sharpness. The Linux client feature matrix still lists NVIDIA AI Scaling as unavailable, and FLASH does not claim to implement DLSS/AI reconstruction without an exposed NVIDIA frame-processing API.

For stream artifacts caused by congestion, keep Max bit rate on Auto, use NVIDIA's Optimal Quality network-adaptation setting when the path is stable, and use the in-client network test. Use the HUD Sharpness Filter only as a separate HUD-specific control where exposed; it is not a full-frame upscaler.



## FLASH Chromium engine browser

The desktop shortcut and the FLASH Browser action use a Chromium-family executable directly with:

- `--app=https://play.geforcenow.com/mall/` for a dedicated application window without the ordinary browser tab strip.
- `--user-data-dir=~/.local/share/flash-geforce-now-kali/chromium-profile` for a separate, per-FLASH login/session/cache profile.
- `--no-first-run` and `--no-default-browser-check` to avoid first-run/default-browser prompts.
- `--disable-extensions` and `--disable-sync` to keep extensions and browser synchronization out of the gaming profile.

The profile is created with user-only directory permissions. HTTPS pages and the FLASH loopback-only gamepad test can be opened; unsafe `file:` and arbitrary non-local HTTP URLs are rejected. The FLASH browser process is launched by executable path with argument arrays, not through a shell or the desktop default-browser integration.

This is a dedicated FLASH browser application using the installed Chromium engine, **not a newly written browser engine or a Chromium fork**. The installer installs Kali's Chromium package when no Chromium-family browser is present. Chromium remains separately updateable through Kali's package manager.

**Linux GeForce NOW compatibility caveat:** NVIDIA's current browser requirements page lists Chrome on Windows, macOS and Chromebook, but does not list desktop Linux browsers as supported. NVIDIA's native Linux Flatpak is the official Linux path and is recommended for the full native feature set. The FLASH Chromium window is an experimental browser route on Kali; a successful login or launch does not make it NVIDIA-certified, nor guarantee Ultimate-only resolutions, frame rates, HDR or controller behavior. Use the separate **Launch NVIDIA native app** control when browser streaming is unsupported or lacks features.

### Video acceleration and network behavior

The FLASH browser leaves Chromium's GPU and media backend on automatic platform selection. It does not force `--ignore-gpu-blocklist`, experimental VA-API, Vulkan, NVIDIA VA-API, decoder or encoder flags. Chromium's Linux VA-API documentation warns that Linux VA-API acceleration may not be supported by all builds and drivers; NVIDIA drivers in particular have known limitations with Chromium VA-API. Verify actual behavior in `chrome://gpu` and `chrome://media-internals`; the active decoder should be checked during video playback rather than assumed from a command-line flag.

No browser flag can reduce physical network distance to an NVIDIA data center or repair packet loss on the WAN. FLASH keeps Chromium's WebRTC/QUIC behavior at normal defaults. Use Ethernet or stable 5 GHz Wi-Fi, and configure the separate CAKE/fq_codel scheduler only from measured sustainable WAN rates.



## Ultimate streaming profiles and Linux support matrix

The **native NVIDIA Linux app** is the correct client for Ultimate high-resolution and high-frame-rate modes. NVIDIA announced that the native Linux app left beta on August 13, 2026. The FLASH Chromium window remains experimental: NVIDIA's current browser matrix does not list Linux desktop browsers.

Run the current Linux feature matrix:

~~~~bash
flash-geforce-now-kali --ultimate-features
~~~~

NVIDIA's Linux-specific setup guide lists these network floors:

| FLASH profile | Streaming target | NVIDIA Linux guide bandwidth |
|---|---:|---:|
| `qhd120` | 2560×1440 at 120 FPS | 35 Mbps |
| `fhd240` | 1920×1080 at 240 FPS | 35 Mbps |
| `competitive-240` | 2560×1440 at 240 FPS | 55 Mbps |
| `competitive-360` | 1920×1080 at 360 FPS | 55 Mbps |
| `4k120` | 3840×2160 at 120 FPS | 45 Mbps |
| `5k120` | 5120×2180 at 120 FPS | 65 Mbps |
| `cinematic` | Cinematic Quality Streaming | 100 Mbps recommended for best quality |

NVIDIA's Linux guide has a small internal discrepancy: its summary line groups FHD/QHD 240/360 FPS at 55 Mbps, while its detailed Internet Requirements list specifies 35 Mbps for FHD/240 FPS. FLASH follows the specific 35 Mbps FHD/240 requirement and uses 55 Mbps for QHD/240 and FHD/360. The NVIDIA general FAQ separately quotes 48 Mbps for FHD/360; FLASH retains the Linux-specific 55 Mbps figure for additional headroom.

Run a measured preflight:

~~~~bash
flash-geforce-now-kali --ultimate-profile 5k120 --speed-test
flash-geforce-now-kali --ultimate-profile cinematic --speed-test
~~~~

The 8 MB Cloudflare test is a throughput reference only. It does **not** measure latency or throughput to the selected NVIDIA data center. NVIDIA requires latency below 80 ms to its data center and recommends below 40 ms; run the GeForce NOW **in-app network test** for the real service route.

### Hardware and mode eligibility

NVIDIA's Linux support table specifies different local decoder/display requirements per stream mode. Examples:

- **5K/120 FPS:** Ultimate + an RTX 5080 Ready game; NVIDIA GeForce 30 Series+, Intel Iris Xe 12th Gen+, or AMD RDNA 3+.
- **4K/QHD/UW-QHD/120 FPS:** Ultimate; NVIDIA GeForce 10 Series+, Intel UHD 730/750 (11th Gen+), or AMD RDNA 1+.
- **FHD/240 FPS:** Ultimate; supported NVIDIA GeForce 10 Series+, Intel Iris Xe 12th Gen+, or AMD RDNA 1+.
- **QHD/240 FPS and FHD/360 FPS:** Ultimate + an RTX 5080 Ready game; supported NVIDIA GeForce 10 Series+, Intel Iris Xe 12th Gen+, or AMD RDNA 1+.
- NVIDIA's Linux app requires a Vulkan H.264/H.265-capable GPU. NVIDIA lists driver 580.126.07+ for NVIDIA GPUs and Mesa 24.2.8 as the recommended Intel/AMD Mesa version.

These are eligibility examples, not guarantees. The current game, server rig, account, display EDID/refresh rate, decoder capability and client build all affect what the app exposes.

### Balanced, Custom and low-latency settings

- **Balanced mode:** NVIDIA says 5K, 4K, UW-QHD and QHD at 120 FPS, plus any 240/360 FPS stream, require wired Ethernet in Balanced mode.
- **Custom mode:** NVIDIA documents Custom mode for selecting 120/240/360 FPS over Wi-Fi when the network, display and hardware support it. Start with maximum bitrate **Auto**.
- **Connection:** Prefer wired Ethernet. If unavailable, use a clean 5 GHz Wi-Fi connection and avoid congested/repeater hops.
- **Latency:** Target below 40 ms to NVIDIA; 80 ms is the stated maximum requirement. Do not treat a ping to 1.1.1.1 as the service latency.
- **VSync:** NVIDIA's Linux guide recommends Adaptive for a balance of latency and smoothness. Turning VSync off may lower latency further but can introduce tearing.
- **Network adaptation:** If the current client exposes **Adjust for network conditions**, choose **Optimal Latency** for responsiveness or **Optimal Quality** for visual fidelity. This is an NVIDIA client control, not a local FLASH setting.
- **Reflex Competitive mode:** NVIDIA's Linux setup guide describes the dedicated Competitive/Reflex mode as requiring a Windows PC. FLASH therefore does not claim that Linux exposes the same dedicated Reflex Competitive mode. The Linux native app's Custom mode separately documents high-frame-rate selection.

### Linux client feature availability

NVIDIA's Linux support guide currently lists HDR, AV1, Cloud G-SYNC/VRR, AI Scaling, video recording/Instant Replay, and racing wheels/flight controls as unavailable on the native Linux app. YUV444 is limited to NVIDIA Turing GPUs and newer.

An older section of that Linux support guide also lists surround sound as unavailable, but GeForce NOW release highlights for version 2.0.89 later announced a fix for the native Linux app: Ultimate can stream stereo, 5.1 or 7.1 audio. FLASH reports this newer release information instead of repeating the older limitation.

The native Linux app is officially out of beta, but NVIDIA's current OS requirements list **Ubuntu 24.04 LTS**, not Kali. NVIDIA recommends Xorg (X11) for NVIDIA GPUs and Wayland for AMD/Intel GPUs. Kali may run the Flatpak, but remains outside the published OS support matrix.

FLASH can inspect and tune the local network path, report mode requirements and manage the optional CAKE scheduler. It cannot grant an Ultimate entitlement, allocate an RTX 5080 server, unlock HDR/AV1/VRR features, force a codec, or change NVIDIA-side resolution, FPS, Reflex or image-quality settings. Those remain controlled by NVIDIA's service and the actual client.

Sources: [NVIDIA Linux Ultimate setup guide](https://nvidia.custhelp.com/app/answers/detail/a_id/5786), [Linux system requirements](https://www.nvidia.com/en-eu/geforce-now/system-reqs/), [native Linux app launch announcement](https://blogs.nvidia.com/blog/geforce-now-thursday-linux-native-app/), and [GeForce NOW release highlights](https://gcp-cdnx.nvidia.com/en-us/geforce-now/release-highlights/).

## Adaptive low-latency QoS integration

The GeForce NOW utility can install and manage the repository's existing **FLASH Autonomous Network QoS Scheduler**:

~~~~bash
flash-geforce-now-kali --install-qos-scheduler
flash-geforce-now-kali --qos-status
~~~~

The installer requests administrator authorization through PolicyKit when available (or interactive `sudo` from a terminal). The scheduler inspects the active route and existing qdiscs, uses CAKE where available and fq_codel as a fallback, and performs ownership checks before taking over a default root qdisc. Its optional download path uses CAKE autorate-ingress only when the interface has no conflicting ingress/clsact manager. It does not modify TCP congestion control, DNS, MTU, routes, firewall rules or other network managers.

**Rate limits are not guessed.** The default scheduler configuration avoids a fixed upload/download rate and uses CAKE's autorate-ingress where supported. This avoids applying an invented WAN speed but does not guarantee bufferbloat reduction on every ISP/router topology. For fixed-rate shaping, measure sustainable upload and download throughput first and configure conservative rates below the measured bottleneck capacity; see [FLASH QoS Scheduler documentation](FLASH-QOS-SCHEDULER.md).

To inspect and remove the scheduler:

~~~~bash
flash-geforce-now-kali --qos-status
flash-geforce-now-kali --remove-qos-scheduler
~~~~

Removal stops the service and restores only qdiscs/redirects still verified as FLASH-owned. It preserves unrelated/custom qdiscs and retains the scheduler configuration for a later reinstall. The GUI's **Remove / restore QoS** button asks for confirmation before requesting administrator authorization. This system service is separate from the per-user GeForce NOW launcher and is never enabled by the base installer.

## Kali support status

NVIDIA's current Linux system-requirements page lists Ubuntu 24.04 LTS. It does not list Kali Linux. The official Flatpak may run on Kali, but this integration cannot claim NVIDIA-supported compatibility. NVIDIA's listed native Linux requirements also include a Vulkan H.264/H.265-capable GPU, 4 GB RAM, NVIDIA driver 580.126.07 or newer for NVIDIA GPUs, and Mesa 24.2.8 recommended for Intel/AMD Mesa systems. Confirm current requirements before updating graphics drivers.

## Membership and country/region

The application links to NVIDIA's EU and US membership pages, but does not purchase, upgrade, activate, or modify any subscription. Ultimate features require an eligible Ultimate membership in the applicable service region. Membership availability, prices, server capacity and account eligibility are controlled by NVIDIA or its regional GeForce NOW Alliance partner.

The application deliberately does not spoof country, GPS, IP geolocation, account country, billing location, or service region. A US-language web page is not a US service endpoint and does not change the region used for the stream. Choose the supported country/region through NVIDIA's official regional site and account settings.

## Uninstall

Remove the FLASH launcher and its shortcuts while leaving NVIDIA's app installed:

~~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh \
  | bash -s -- --uninstall
~~~~

To also remove the user-scoped NVIDIA Flatpak and its local app data, explicitly use:

~~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh \
  | bash -s -- --uninstall --remove-native
~~~~

The uninstaller does not remove other Flatpak apps or global system settings.

## Controller/HID engineering references

- [Linux Gamepad Specification](https://docs.kernel.org/input/gamepad.html): standard face-button positions, D-pad button/hat behavior, ABS_X/ABS_Y and ABS_RX/ABS_RY stick pairs, and analog trigger conventions.
- [Linux input event codes](https://docs.kernel.org/input/event-codes.html): EV_KEY/EV_ABS event definitions and axis semantics.
- [Linux uinput documentation](https://docs.kernel.org/input/uinput.html): supported userspace virtual input-device interface.
- [python-evdev API and tutorial](https://python-evdev.readthedocs.io/en/latest/tutorial.html): AbsInfo ranges and explicit UInput capability creation.
- [Microsoft XINPUT_GAMEPAD](https://learn.microsoft.com/en-us/windows/win32/api/xinput/ns-xinput-xinput_gamepad): canonical digital button bitmask, 0–255 analog triggers and signed 16-bit stick values.
- [Microsoft HID architecture](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/hid-architecture) and [Virtual HID Framework](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/virtual-hid-framework--vhf-): HID class/transport abstraction and virtual HID source-driver architecture on Windows.
- [Microsoft Windows HID minidriver sample](https://github.com/microsoft/Windows-driver-samples/tree/main/hid/vhidmini2): source-level example of a virtual HID minidriver and report descriptor handling.
- [USB-IF HID Usage Tables](https://usb.org/document-library/hid-usage-tables-17): standardized HID usages and collections for game controllers and generic desktop controls.
- [Valve Gamescope](https://github.com/ValveSoftware/gamescope): nested output sizing, FSR/NIS spatial filters and compositor behavior.
- [ViGEmBus](https://github.com/nefarius/ViGEmBus): archived/retired Windows kernel virtual gamepad bus; studied as a report-model reference, not installed on Linux.
- [XOutput](https://github.com/csutorasa/XOutput): DirectInput-to-XInput project; its own README marks the 3.x dependency path unsupported and ViGEmBus deprecated.

## Network/streaming references

- [NVIDIA: GeForce NOW network test](https://nvidia.custhelp.com/app/answers/detail/a_id/5224): data-center bandwidth, packet loss, jitter and ping test.
- [NVIDIA: Custom Streaming Quality](https://nvidia.custhelp.com/app/answers/detail/a_id/5340): Max bit rate Auto recommendation, resolution, HUD sharpness and network-adaptation controls.
- [NVIDIA: L4S](https://nvidia.custhelp.com/app/answers/detail/a_id/5522): requires compatible ISP and network equipment.
- [Linux CAKE manual](https://manpages.ubuntu.com/manpages/noble/man8/tc-cake.8.html): fair queueing, AQM, bandwidth shaping and autorate-ingress limitations.
- [WebRTC inbound-stream statistics](https://www.w3.org/TR/2025/CRD-webrtc-stats-20250925/): packet, jitter-buffer and dropped-frame statistics when exposed by the active WebRTC implementation.

## Official NVIDIA references

- [GeForce NOW Linux download and Flatpak instructions](https://www.nvidia.com/en-eu/geforce-now/download/)
- [GeForce NOW system requirements](https://www.nvidia.com/en-eu/geforce-now/system-reqs/)
- [GeForce NOW memberships](https://www.nvidia.com/en-eu/geforce-now/premium-memberships/)
- [GeForce NOW US memberships](https://www.nvidia.com/en-us/geforce-now/premium-memberships/)
- [GeForce NOW official browser client](https://play.geforcenow.com/mall/)
- [NVIDIA: test the connection to GeForce NOW data centers](https://nvidia.custhelp.com/app/answers/detail/a_id/5224)
- [NVIDIA: change GeForce NOW server location](https://nvidia.custhelp.com/app/answers/detail/a_id/5283)
