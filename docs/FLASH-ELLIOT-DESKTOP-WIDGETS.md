# FLASH Elliot Desktop Widgets 2.0 (Kali/Linux)

FLASH Elliot Desktop Widgets 2.0 adds a **six-window Conky observability HUD** to an existing Kali Linux desktop. The original single overlay is replaced by six independent desktop windows arranged around the screen, using an OLED-black, graphite, electric-teal and cool-blue terminal aesthetic that complements FLASH Elliot Workstation.

## The six desktop panels

| Window | Position | Telemetry |
|---|---|---|
| **SYSTEM CORE** | Top-left | Hostname, uptime, total CPU activity, load averages, RAM, swap, root filesystem capacity, temperature, GPU counters where exported, per-core CPU utilization bars and CPU/memory graphs |
| **NETWORK OPS** | Top-right | Default route/interface, local IPv4, receive/transmit rates and graphs, likely VPN-interface names, TCP/UDP socket counts, TCP state counts and local listening ports |
| **PROCESS INTEL** | Middle-left | Top CPU and RAM consumers from readable /proc/[pid] entries, with sampled CPU percentages |
| **HARDWARE WATCH** | Middle-right | CPU model/architecture/frequency, PCI GPU vendor/device/driver, GPU utilization/VRAM where exported, thermal sensors, battery, AppArmor, ASLR, kernel lockdown and Secure Boot state where readable |
| **STORAGE / I/O** | Bottom-left | Per-block-device read/write throughput, mounted filesystem usage and Linux I/O pressure averages where exported |
| **MARKET TELEMETRY** | Bottom-right | BTC, ETH and SOL market quotes and 24-hour percentage changes from CoinGecko, with a local cache |

The dashboard intentionally leaves the central desktop area less obstructed. Each window is a separate Conky process and can be individually restyled by editing its config. The windows are user-session desktop overlays, not a single maximized control-center application.

## Sampling and scope

Local system, network and process panels refresh approximately every 1–5 seconds; each panel's Conky config sets its own interval. CPU/per-process percentages are calculated from differences between kernel counters, so first samples display as sampling/zero until a baseline exists. Cryptocurrency data is external and uses a separate five-minute default cache (bounded to 60–3600 seconds).

The Python collector is read-only and unprivileged. It reads kernel-provided /proc and /sys counters, local interface statistics, block-device counters and local filesystem metadata. Connection visibility is limited to local socket state and local listening ports; it does not inspect packet payloads or enumerate remote hosts. It does not capture traffic, scan the network, change routes/firewall policy, modify kernel settings, adjust CPU/GPU clocks, or run as root.

Hardware coverage depends on the active Linux driver and exposed interfaces. NVIDIA data uses nvidia-smi when available; other GPU utilization/VRAM values are shown only when the DRM driver exports the corresponding sysfs counters. Missing sensor, frequency, battery, pressure or security interfaces remain marked unavailable. Secure Boot and lockdown state may be unreadable without firmware/securityfs exposure; the UI does not infer a state from missing data.

## Install

Run this from a terminal inside the logged-in Kali desktop session as the normal desktop user. Do **not** prefix it with sudo.

~~~bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
~~~

The installer:

1. Confirms Kali/Debian/Ubuntu-family OS and a graphical user session.
2. Installs conky-all and python3 from the configured APT repositories if missing.
3. Downloads the telemetry collector and six panel layouts over HTTPS.
4. Verifies SHA-256 checksums for every downloaded asset before installing.
5. Installs six editable Conky config files under the user's config directory.
6. Creates a user-only XDG autostart entry and starts all six panel processes.

The installer does not create a system daemon or modify the existing desktop panel/theme. If upgrading from the earlier single-window build, it stops the old Conky instance only when its saved PID command line matches the old FLASH config path, then starts the six panels.

## Manage the HUD

~~~bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-desktop-widgets start
~~~

Each panel is managed independently by a per-user PID file under ~/.cache/flash-elliot-widgets/panels/. The status command reports each panel state and PID. The dashboard starts automatically at the next desktop login and immediately after installation.

## Customize each panel

Panel configuration files live under:

~~~text
~/.config/flash-elliot-widgets/panels/
~~~

Files are named system.conf, network.conf, processes.conf, hardware.conf, storage.conf and market.conf. Edit the Conky layout directly, then restart all panels:

~~~bash
~/.local/bin/flash-elliot-desktop-widgets restart
~~~

The default layouts are compact windows anchored to the desktop corners and vertical midpoints. If the windows overlap on a smaller display, reduce minimum_width / maximum_width, adjust gap_x / gap_y, or move a panel using its alignment property. The center of the desktop is intentionally left relatively clear.

## Configure cryptocurrency quotes

Edit:

~~~text
~/.config/flash-elliot-widgets/config.json
~~~

Example:

~~~json
{
  "currency": "usd",
  "coins": ["bitcoin", "ethereum", "solana"],
  "refresh_seconds": 300,
  "api_key": ""
}
~~~

- currency is a CoinGecko-supported quote currency such as usd, eur or gbp.
- coins accepts CoinGecko coin IDs; set it to an empty list ([]) to disable market requests.
- refresh_seconds is bounded to 60–3600 seconds.
- api_key is optional. Add a CoinGecko Demo API key if the public endpoint applies a rate limit or requires one. The config file is created with user-only permissions (0600).

Prices are informational estimates, not exchange execution prices or trading signals. The widget has no exchange, wallet or trading integration.

## Compatibility and limitations

- Kali/Xfce on X11 is the primary target. Window position and transparency depend on Conky, the window manager and compositor.
- Conky desktop-window placement on Wayland depends on the installed Conky build and compositor layer-shell behavior. The six panels may be placed differently or hidden by some shells; X11 is the best-supported environment.
- GPU metrics are limited by the active driver. No fake NVIDIA hardware, synthetic PCI devices, fabricated temperatures or guessed VRAM values are shown.
- Process statistics may omit processes whose /proc entries are restricted or disappear during sampling. Per-process CPU values use sampled deltas; the first sample is a baseline.
- VPN interface detection is heuristic based on interface names and operational state. It is not proof that all traffic traverses a VPN.
- The socket panel reports local kernel socket states and local listening ports only. It is not a packet sniffer, intrusion detection system or remote host scanner.
- Security values are read-only indicators; seeing AppArmor, ASLR, Secure Boot or lockdown state does not amount to a full security audit.
- CPU/GPU temperature, power, fan, utilization, VRAM and clock metrics are available only when the kernel, driver, sensor and hardware publish them to the current user.

## Uninstall

Remove autostart and installed executables while keeping panel layouts, configuration and cached telemetry:

~~~bash
~/.local/bin/flash-elliot-desktop-widgets uninstall
~~~

Remove the retained widget configuration and cache as well:

~~~bash
~/.local/bin/flash-elliot-desktop-widgets uninstall --purge
~~~

APT packages are deliberately left installed because other applications may use Conky or Python 3.
