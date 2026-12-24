# FLASH GeForce NOW for Kali Linux

FLASH GeForce NOW is a Kali-native launcher, dedicated Chromium app-window browser, and diagnostics companion for NVIDIA GeForce NOW. The FLASH browser runs Chromium directly in app mode with its own isolated profile; it does not invoke xdg-open, the desktop default-browser handler, or the user's ordinary Chromium profile. The official NVIDIA Linux Flatpak remains available as a separate, recommended compatibility path. FLASH does not reimplement NVIDIA's cloud streaming backend, provide games, or replace a GeForce NOW membership.

## Install

Run this as the normal desktop user, not with sudo:

~~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh \
  | bash
~~~~

The installer checks Kali/Debian-family dependencies, including a Chromium-family executable, requests administrator authorization only when APT packages are missing, downloads and syntax-checks the launcher, creates a desktop shortcut and application-menu entry that start the dedicated FLASH Chromium window, then attempts the official NVIDIA user-scope Flatpak installation.

For the NVIDIA Flatpak dependency, the installer also adds the official Flathub remote in the same **user** installation and explicitly installs `org.freedesktop.Platform//24.08` before installing GeForce NOW. This resolves the common `requires the runtime org.freedesktop.Platform/x86_64/24.08 which was not found` error. Both runtime and application are installed with `--user`; do not install one in system scope and the other in user scope. The 24.08 runtime is approximately 2 GB, so allow sufficient disk space and download time. NVIDIA's own Linux installation troubleshooting instructs users to configure Flathub, and its app troubleshooting guide recommends updating the 24.08 runtime when the Flatpak graphics runtime is missing or out of sync.

To repair an existing installation without reinstalling FLASH, run:

~~~~bash
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.freedesktop.Platform//24.08
flatpak update --user org.freedesktop.Platform//24.08
flatpak install --user GeForceNOW com.nvidia.geforcenow
~~~~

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
flash-geforce-now-kali --wifi-low-latency
flash-geforce-now-kali --restore-wifi
~~~~

## Included features

- Native-app management through NVIDIA's official GeForceNOW Flatpak remote and com.nvidia.geforcenow app ID.
- Dedicated FLASH Chromium browser window for https://play.geforcenow.com/mall/, using a private per-app profile under ~/.local/share/flash-geforce-now-kali/chromium-profile. It does not open the system default browser or share the user's normal browser cookies, extensions, or profile.
- Gamepad discovery from Linux input devices and a loopback-only browser Gamepad API tester. NVIDIA explicitly lists Xbox and DualSense/DualShock 4 controllers; additional controllers may work depending on Linux kernel and browser support.
- Network checks for the active interface, Wi-Fi power-save state, local reference ping/loss, NVIDIA web-host DNS and HTTPS reachability, plus an opt-in bounded 8 MB Cloudflare throughput test.
- Optional temporary Wi-Fi power-save disable. The original state is recorded in ~/.local/state/flash-geforce-now-kali/wifi-power-save.json; --restore-wifi replays that state. It is not enabled automatically and may increase battery use.
- Shortcuts to NVIDIA's regional membership pages, system requirements, official network-test guide, and server-location guide.

## Network tuning limits

The FLASH Chromium instance uses a clean, isolated profile with browser sync and extensions disabled to avoid unrelated profile activity. Chromium retains its normal platform GPU, video-decoder, WebRTC and QUIC selection; the launcher does not force unverified codec or GPU flags. The tool does not blindly rewrite DNS, routes, MTU, TCP sysctls, congestion-control settings, firewall policy, or queue disciplines. Such changes can reduce performance or disrupt other applications, and TCP tuning does not guarantee improvement to a real-time stream that may use UDP/QUIC. The optional Wi-Fi power-save toggle is narrow, temporary and reversible.

For diagnosed bufferbloat, the GUI links to the existing FLASH QoS scheduler guide. That separate root-owned service uses CAKE or fq_codel where available, and should only be installed/configured after measuring sustainable WAN upload and download rates. Do not copy example rates blindly; an incorrect shaper can reduce throughput. It is not installed automatically by this launcher.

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
