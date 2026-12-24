# FLASH Elliot Desktop Widgets (Kali/Linux)

FLASH Elliot Desktop Widgets adds a compact, terminal-inspired Conky overlay to an existing Kali Linux desktop. The design uses an original OLED-black and electric-teal palette that complements the FLASH Elliot Workstation profile; it does not reproduce *Mr. Robot* artwork or show assets.

## Dashboard panels

- **System / performance:** hostname, uptime, CPU load and sampled CPU utilization, temperature when the kernel exports a sensor, RAM, swap, root-filesystem space, and GPU utilization/VRAM where the active driver exposes a supported interface. NVIDIA telemetry uses `nvidia-smi`; AMD/Intel GPU utilization is shown only when the relevant DRM sysfs counter exists.
- **Network:** default IPv4 route/interface, local IPv4 address, receive/transmit byte rates, and a best-effort indicator for common VPN interface names (`tun`, `tap`, `wg`, `tailscale`, `zt`, `proton`, and `warp`). VPN detection is a heuristic, not proof that all traffic is routed through a VPN.
- **Crypto market:** Bitcoin, Ethereum and Solana USD spot estimates with 24-hour percentage changes, fetched from CoinGecko's public `/api/v3/simple/price` endpoint. Quotes are cached locally and the default refresh interval is five minutes.

The collector is read-only. It reads `/proc`, `/sys`, and normal network-interface counters; it does not capture packets, scan ports, change routes, modify firewall policy, change CPU/GPU clocks, or run as root. No public IP lookup is performed. Market requests disclose only the configured coin IDs and quote currency to CoinGecko. The public API may apply rate limits or request a free Demo API key; an optional key can be stored in the user-only configuration file.

## Install

Run this from a terminal inside the logged-in Kali desktop session as the normal desktop user. Do **not** prefix it with `sudo`.

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --retry 3 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh \
  -o "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
```

The installer checks the session and OS, installs `conky-all` and `python3` from the configured APT repositories if missing, downloads the data collector and Conky layout, checks both SHA-256 hashes, installs them under the current user's home directory, creates an XDG autostart entry, and starts the dashboard. It does not install a system daemon or modify another desktop environment's theme/panel configuration.

## Manage the widgets

```bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-desktop-widgets start
```

The dashboard starts automatically at the next desktop login. The current install also starts it immediately.

## Configure crypto quotes

Edit:

```text
~/.config/flash-elliot-widgets/config.json
```

Example:

```json
{
  "currency": "usd",
  "coins": ["bitcoin", "ethereum", "solana"],
  "refresh_seconds": 300,
  "api_key": ""
}
```

- `currency` is a CoinGecko-supported quote currency such as `usd`, `eur` or `gbp`.
- `coins` is a list of CoinGecko coin IDs. Use an empty list (`[]`) to disable the market panel.
- `refresh_seconds` is bounded to 60–3600 seconds.
- `api_key` is optional. If CoinGecko requires a Demo API key for the account/network, paste it here. The configuration is created with user-only permissions (`0600`).

Restart Conky after editing the config:

```bash
~/.local/bin/flash-elliot-desktop-widgets restart
```

Conky's layout can be customized at `~/.config/flash-elliot-widgets/conky.conf`. Re-running the installer preserves an existing layout and crypto configuration.

## Compatibility notes

- Kali/Xfce on X11 is the primary target. Conky's desktop-window placement and transparency also depend on the active window manager and compositor.
- Wayland support depends on the Conky build and compositor's layer-shell support. Some desktop shells may place or hide desktop-layer surfaces differently. If the panel is not visible, inspect Conky's installed version and consult its `own_window_type`/`own_window_hints` settings in the config.
- GPU and temperature metrics are capability-gated. Missing kernel/driver counters appear as unavailable; no synthetic readings are generated.
- This is a desktop overlay, not a replacement for `htop`, `nvidia-smi`, `sensors`, `ip`, or a dedicated monitoring/security suite.
- CoinGecko prices are informational market quotes, not execution prices or trading signals. The widget does not connect to an exchange or wallet.

## Uninstall

Remove the autostart entry and installed executables while keeping configuration and cached quotes:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall
```

Remove those retained files as well:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall --purge
```

APT packages are deliberately left installed because other applications may use Conky or Python 3.
