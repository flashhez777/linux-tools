# FLASH Elliot Desktop Widgets 3.2 — Windows 10 Undercover HUD

FLASH Elliot is a **single-window, low-overhead Conky HUD** designed to blend into Kali Linux when Windows 10-style Kali Undercover Mode is already enabled. It keeps only the measurements useful during normal desktop and gaming use. The HUD uses a compact Windows 10 Performance/Task Manager-inspired surface; it does not activate, toggle or modify Kali Undercover, Xfce themes, panels, icons or wallpaper.

1. **System:** aggregate CPU utilization, load average, memory, swap, CPU temperature when exported, and uptime.
2. **Network:** default-route interface, local IPv4 address, receive rate and transmit rate.
3. **Processes:** five processes with the strongest combined CPU or resident-memory usage, refreshed every 30 seconds.

These are sections in one compact Conky window, not separate desktop widgets. The visible panel intentionally avoids Kali, FLASH and Undercover branding, and omits the Linux hostname, so it does not advertise the underlying distribution.

## Performance profile

| Component | Policy |
|---|---|
| Conky windows | One |
| Appearance | Windows 10 light surface, blue accent, sans-serif headings and aligned monospace telemetry |
| Window placement | Desktop layer; below normal application windows and skipped in task switching |
| HUD refresh | 5 seconds |
| CPU/memory sampler | 5 seconds |
| Network sampler | 5 seconds |
| Process ranking | 30 seconds |
| Sampler worker pool | Two workers |
| Sampler scheduling | Nice 10, low CPU/I/O weight |
| Sampler resource bounds | 2% CPU quota, 96 MiB memory cap |
| Temperature | Direct sysfs read; no sensor command polling |
| Network | `/proc/net/route` and `/sys/class/net`; no packet capture |
| Process ranking | Bounded local `/proc` scan every 30 seconds |

A literal zero-cost monitor is not possible: it must read counters and draw a window. This profile minimizes work and avoids rapid polling. It does not promise zero CPU or memory consumption. The HUD is observational and does not change CPU governors, network policy or system settings.

## Removed from automatic monitoring

The v3.1 installer stops the old capture service and retires the seven extra panels: network, processes, hardware inventory, storage, market, security events and developer inventory. Network throughput and top-process visibility are retained inside the single HUD.

There is no automatic packet capture, TShark/dumpcap setup, socket-owner scan, external crypto-price request, periodic journal scan, hardware inventory scan, developer-tool version scan, or mini-chat autostart. The old packet-monitor executable and its local metadata files are removed. APT packages and the system-wide `wireshark` group are not removed because other applications may use them.

Customized legacy panel configurations are moved to a `.disabled` backup (with a numeric suffix if needed); they are not discarded. Managed default legacy panels are removed. The active system panel is always switched to the tuned 5-second layout. Any existing active system configuration is moved to `.pre-v3.1.bak`; if that backup already exists, a numbered backup is created. Customized retired panel configurations are moved to `.disabled` backups.

## Mini-chat

The ChatGPT/Gemini/DeepSeek mini-chat remains available on demand and is not launched at login:

```bash
~/.local/bin/flash-elliot-mini-chat
```

It retains the existing provider sign-in and keyring credential handling. ChatGPT's bundled upstream sign-in SDK has a noncommercial-use license; inspect its license before using or redistributing it. The mini-chat itself can consume resources while open, but it does not run as an always-on monitor.

## Install / upgrade

Run in a logged-in graphical desktop session as your normal user. Do not run the installer with `sudo`.

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh?cache=$(date +%s)" \
  -o "$tmp" &&
grep -Fq "APP_VERSION='3.2.0'" "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
```

The upgrade stops old panels and the prior packet-capture service before installing the compact HUD. It backs up the active system panel before activating the Windows 10-style layout. It does not uninstall APT packages or remove the user's `wireshark` group membership.

## Commands

```bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-desktop-widgets start
~/.local/bin/flash-elliot-mini-chat
~/.local/bin/flash-elliot-mini-chat --stop
```

## Paths and diagnostics

- Panel: `~/.config/flash-elliot-widgets/panels/system.conf`
- Shared cache: `~/.cache/flash-elliot-widgets/dashboard.json`
- Cache service: `systemctl --user status flash-elliot-widget-cache.service`
- Cache logs: `journalctl --user -u flash-elliot-widget-cache.service -n 60 --no-pager`

## Uninstall

Keep user configuration and cached data:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall
```

Remove local configuration, cache and provider keyring entries too:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall --purge
```

The uninstaller does not remove system APT packages or alter system-wide groups.
