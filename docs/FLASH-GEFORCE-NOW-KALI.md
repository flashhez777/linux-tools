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
flash-geforce-now-kali --network-test
flash-geforce-now-kali --speed-test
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
~~~~

## Included features

- Native-app management through NVIDIA's official GeForceNOW Flatpak remote and com.nvidia.geforcenow app ID.
- Dedicated FLASH Chromium browser window for https://play.geforcenow.com/mall/, using a private per-app profile under ~/.local/share/flash-geforce-now-kali/chromium-profile. It does not open the system default browser or share the user's normal browser cookies, extensions, or profile.
- Gamepad discovery from Linux input devices and a loopback-only browser Gamepad API tester. NVIDIA explicitly lists Xbox and DualSense/DualShock 4 controllers; additional controllers may work depending on Linux kernel and browser support.
- Linux evdev-to-uinput compatibility bridge for the case where a controller works in Linux but Chromium does not expose it through the Gamepad API. The main installer enables it by default and installs its Python/system dependencies; use the main installer's `--no-controller-bridge` option to skip it.
- Network checks for the active interface, Wi-Fi signal/frequency/transmit bitrate, Ethernet link speed where available, local reference ping/loss, NVIDIA web-host DNS/HTTPS reachability, active qdisc and TCP congestion-control label, plus an opt-in bounded 8 MB Cloudflare throughput test.
- Optional integration with FLASH's separate adaptive CAKE/fq_codel scheduler. The GUI/CLI can install it, show its status, or remove it and restore only its still-owned queue disciplines.
- Optional temporary Wi-Fi power-save disable. The original state is recorded in ~/.local/state/flash-geforce-now-kali/wifi-power-save.json; --restore-wifi replays that state. It is not enabled automatically and may increase battery use.
- Shortcuts to NVIDIA's regional membership pages, system requirements, official network-test guide, and server-location guide.



## Controller recognition and browser compatibility

The normal Gamepad API tester reports only devices Chromium exposes to the page. A controller appearing in `/proc/bus/input/devices`, `/dev/input/event*`, `/dev/input/js*`, Steam or `evtest` does **not** prove that Chromium's `navigator.getGamepads()` layer can enumerate it. A Chromium Gamepad API issue reported in 2026 documents this exact Linux failure pattern: the gamepad works at OS level but is absent from Chromium and cloud-gaming pages.

First connect/wake the controller before launching GeForce NOW, then run:

~~~~bash
flash-geforce-now-kali --gamepad-test
~~~~

If Linux sees the controller but the browser tester remains empty, the FLASH controller bridge re-presents joystick-class evdev input as a virtual Xbox-compatible uinput gamepad. The main FLASH installer installs and enables it automatically. To install/retry the bridge separately:

~~~~bash
flash-geforce-now-kali --install-controller-bridge
~~~~

The bridge installer requests administrator authorization and installs `python3-evdev` plus `kmod` if missing, loads the kernel's `uinput` module, persists module loading across boots, and enables `flash-geforce-now-controller-bridge.service`. The bridge requires systemd and a kernel with `CONFIG_INPUT_UINPUT`. It does not add the account to the broad `input` group. The service only selects devices with both joystick-style axes and gamepad-button codes; keyboard and mouse devices are excluded. The main FLASH installer's `--no-controller-bridge` option skips automatic service installation.

**Input ownership:** while the bridge is active, it takes an exclusive grab on each selected physical controller and forwards its key/axis events to a virtual Xbox-compatible device. This avoids duplicate physical/virtual input reaching a game, but other local applications will see the virtual device rather than the physical one. Stop and remove the bridge with:

~~~~bash
flash-geforce-now-kali --remove-controller-bridge
~~~~

This is a compatibility workaround, not a universal controller mapper. It preserves Linux EV_KEY and EV_ABS codes and exposes a Microsoft Xbox 360-compatible VID/PID to Chromium. Controllers whose kernel driver uses unusual/non-standard axis or button layouts may still need a device-specific mapping. Disconnecting/reconnecting is handled by the service's hot-plug scan. Inspect service activity with `systemctl status flash-geforce-now-controller-bridge.service` and logs with `journalctl -u flash-geforce-now-controller-bridge.service -b`.

To verify where the fault sits:
- If no controller appears in the Linux inventory, troubleshoot USB/Bluetooth pairing, kernel driver and firmware first.
- If Linux sees it but the standalone browser Gamepad tester does not, test the bridge and reload the FLASH browser.
- If the Gamepad tester sees buttons/axes but GeForce NOW does not, the remaining issue is in NVIDIA's browser client/platform compatibility or game support; a local uinput bridge cannot alter NVIDIA's service code.

The bridge is a root-owned input-forwarding service with no network access. The main installer enables it by default at the user's request. While it is active it exclusively grabs supported physical gamepads, so other local applications receive the virtual device instead. To stop and disable it without removing the files, run `sudo systemctl disable --now flash-geforce-now-controller-bridge.service`; the next FLASH setup run re-enables it. The FLASH application uninstaller also removes the bridge service and its installed helper, but leaves shared Debian packages such as `python3-evdev` and `kmod` installed.

## Network tuning limits

The FLASH Chromium instance uses a clean, isolated profile with browser sync and extensions disabled to avoid unrelated profile activity. Chromium retains its normal platform GPU, video-decoder, WebRTC and QUIC selection; the launcher does not force unverified codec or GPU flags. The tool does not blindly rewrite DNS, routes, MTU, TCP sysctls, congestion-control settings, firewall policy, or queue disciplines. Such changes can reduce performance or disrupt other applications, and TCP tuning does not guarantee improvement to a real-time stream that may use UDP/QUIC. The optional Wi-Fi power-save toggle is narrow, temporary and reversible.

For diagnosed bufferbloat, the GUI links to the existing FLASH QoS scheduler guide. That separate root-owned service uses CAKE or fq_codel where available, and should only be installed/configured after measuring sustainable WAN upload and download rates. Do not copy example rates blindly; an incorrect shaper can reduce throughput. It is not installed automatically by this launcher.

The network report now also records Wi-Fi signal level, frequency and transmit bitrate when available, negotiated Ethernet link speed when exposed by sysfs, the active root queue discipline (for example CAKE or fq_codel), and the TCP congestion-control name. These are inspection-only values. FLASH does not automatically change route, MTU, DNS, qdisc, TCP congestion control, CPU governor or GPU decoder flags.

Local ping to 1.1.1.1, a Cloudflare throughput test, and HTTPS setup time for play.geforcenow.com are not measurements of the selected NVIDIA streaming data center. Use the actual network test inside GeForce NOW to measure the service path. In the native client, open the top-left menu → Settings → TEST NETWORK. NVIDIA publishes a target of less than 80 ms to its data center and recommends wired Ethernet or 5 GHz Wi-Fi. NVIDIA also documents a Server Location selector in the client (Settings → Server Location), defaulting to Auto; a user can select another available service region there and then run the in-client test. This is a genuine service preference, not country spoofing, and it does not change account country, billing country, or partner eligibility.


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

## Official NVIDIA references

- [GeForce NOW Linux download and Flatpak instructions](https://www.nvidia.com/en-eu/geforce-now/download/)
- [GeForce NOW system requirements](https://www.nvidia.com/en-eu/geforce-now/system-reqs/)
- [GeForce NOW memberships](https://www.nvidia.com/en-eu/geforce-now/premium-memberships/)
- [GeForce NOW US memberships](https://www.nvidia.com/en-us/geforce-now/premium-memberships/)
- [GeForce NOW official browser client](https://play.geforcenow.com/mall/)
- [NVIDIA: test the connection to GeForce NOW data centers](https://nvidia.custhelp.com/app/answers/detail/a_id/5224)
- [NVIDIA: change GeForce NOW server location](https://nvidia.custhelp.com/app/answers/detail/a_id/5283)
