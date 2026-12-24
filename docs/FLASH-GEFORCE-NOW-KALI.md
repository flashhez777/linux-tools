# FLASH GeForce NOW for Kali Linux

FLASH GeForce NOW is a Kali-native launcher and diagnostics companion for NVIDIA GeForce NOW. It uses NVIDIA's unmodified official Linux Flatpak (com.nvidia.geforcenow) as its preferred client and opens NVIDIA's official browser client as a fallback. It does not reimplement NVIDIA's cloud streaming backend, provide games, or replace a GeForce NOW membership.

## Install

Run this as the normal desktop user, not with sudo:

~~~~bash
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh \
  | bash
~~~~

The installer checks Kali/Debian-family dependencies, requests administrator authorization only when APT packages are missing, downloads and syntax-checks the launcher, creates a desktop shortcut and application-menu entry, then attempts the official NVIDIA user-scope Flatpak installation.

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
flash-geforce-now-kali --network-test
flash-geforce-now-kali --speed-test
flash-geforce-now-kali --gamepad-test
flash-geforce-now-kali --wifi-low-latency
flash-geforce-now-kali --restore-wifi
~~~~

## Included features

- Native-app management through NVIDIA's official GeForceNOW Flatpak remote and com.nvidia.geforcenow app ID.
- Browser fallback to https://play.geforcenow.com/mall/.
- Gamepad discovery from Linux input devices and a loopback-only browser Gamepad API tester. NVIDIA explicitly lists Xbox and DualSense/DualShock 4 controllers; additional controllers may work depending on Linux kernel and browser support.
- Network checks for the active interface, Wi-Fi power-save state, local reference ping/loss, NVIDIA web-host DNS and HTTPS reachability, plus an opt-in bounded 8 MB Cloudflare throughput test.
- Optional temporary Wi-Fi power-save disable. The original state is recorded in ~/.local/state/flash-geforce-now-kali/wifi-power-save.json; --restore-wifi replays that state. It is not enabled automatically and may increase battery use.
- Shortcuts to NVIDIA's regional membership pages, system requirements, official network-test guide, and server-location guide.

## Network tuning limits

The tool does not blindly rewrite DNS, routes, MTU, TCP sysctls, congestion-control settings, firewall policy, or queue disciplines. Such changes can reduce performance or disrupt other applications, and TCP tuning does not guarantee improvement to a real-time stream that may use UDP/QUIC. The optional Wi-Fi power-save toggle is narrow, temporary and reversible.

For diagnosed bufferbloat, the GUI links to the existing FLASH QoS scheduler guide. That separate root-owned service uses CAKE or fq_codel where available, and should only be installed/configured after measuring sustainable WAN upload and download rates. Do not copy example rates blindly; an incorrect shaper can reduce throughput. It is not installed automatically by this launcher.

Local ping to 1.1.1.1, a Cloudflare throughput test, and HTTPS setup time for play.geforcenow.com are not measurements of the selected NVIDIA streaming data center. Use the actual network test inside GeForce NOW to measure the service path. In the native client, open the top-left menu → Settings → TEST NETWORK. NVIDIA publishes a target of less than 80 ms to its data center and recommends wired Ethernet or 5 GHz Wi-Fi. NVIDIA also documents a Server Location selector in the client (Settings → Server Location), defaulting to Auto; a user can select another available service region there and then run the in-client test. This is a genuine service preference, not country spoofing, and it does not change account country, billing country, or partner eligibility.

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
