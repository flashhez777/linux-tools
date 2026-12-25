# FLASH Elliot Desktop Widgets 3.4 — Windows 10 Undercover HUD

FLASH Elliot is a **single-window, low-overhead Conky HUD** designed to blend into Kali Linux when Windows 10-style Kali Undercover Mode is already enabled. It keeps only the measurements useful during normal desktop and gaming use. The HUD uses a compact Windows 10 Performance/Task Manager-inspired surface; it does not activate, toggle or modify Kali Undercover, Xfce themes, panels, icons or wallpaper.

1. **System:** aggregate CPU utilization, load average, memory, swap, CPU temperature when exported, and uptime.
2. **Network:** default-route interface, local IPv4 address, receive rate and transmit rate.
3. **Processes:** five processes with the strongest combined CPU or resident-memory usage, refreshed every 30 seconds.

These are sections in one compact Conky window, not separate desktop widgets. The visible panel intentionally avoids Kali, FLASH and Undercover branding, and omits the Linux hostname.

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

## Install / upgrade

Run in a logged-in graphical desktop session as your normal user. Do not run the installer with `sudo`.

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh?cache=$(date +%s)" \
  -o "$tmp" &&
grep -Fq "APP_VERSION='3.4.0'" "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" install
```

The installer keeps the one-window HUD, retires old panel/packet-capture services, and preserves customized legacy panel files as disabled backups. It does not modify Kali Undercover Mode.

## Commands

```bash
~/.local/bin/flash-elliot-desktop-widgets status
~/.local/bin/flash-elliot-desktop-widgets restart
~/.local/bin/flash-elliot-desktop-widgets stop
~/.local/bin/flash-elliot-desktop-widgets start
~/.local/bin/flash-elliot-mini-chat
~/.local/bin/flash-elliot-mini-chat --stop
```

## Uninstall one account

Stop and remove the current account's FLASH Elliot executables and services while retaining local configuration:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall
```

Remove that account's FLASH Elliot configuration, cache and tagged provider keyring entries too:

```bash
~/.local/bin/flash-elliot-desktop-widgets uninstall --purge
```

## Remove FLASH Elliot widgets from the entire Kali machine

Run this as the logged-in desktop user, not with `sudo`. The downloaded uninstaller requests administrator authentication automatically and removes FLASH Elliot components from every eligible local login account:

```bash
tmp="$(mktemp)" || exit 1
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
  "https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-elliot-desktop-widgets.sh?cache=$(date +%s)" \
  -o "$tmp" &&
grep -Fq "APP_VERSION='3.3.0'" "$tmp" &&
bash -n "$tmp" &&
bash "$tmp" uninstall --all-users --purge --purge-apt
```

The all-user operation requires `--purge`. It enumerates local accounts from `/etc/passwd` and processes accounts with UID 1000 or higher, a login shell, and an existing non-symlink home directory owned by that UID. It excludes root, system/service accounts and remote directory accounts.

Per eligible account, it stops only Conky processes whose config points into that account's `flash-elliot-widgets` directory and only mini-chat/collector/bridge processes whose command line identifies the FLASH Elliot executable. It then removes the FLASH-owned panel/config and cache directories, mini-chat SDK library, binaries, user systemd unit files and enablement links, autostart entries, and the exact mini-chat Xfce shortcut. Known legacy system-level Elliot service/autostart files are also removed.

**Unrelated desktop state is preserved.** The operation does not kill other Conky instances, remove other Conky configuration, change Kali Undercover/GTK/Xfce themes, touch other desktop panels or wallpaper, remove user accounts, or change group membership.

### APT dependency ownership and removal

New 3.4 installs record package provenance. Immediately before installing missing dependencies, the installer snapshots the installed dpkg package set. After APT completes, it writes only newly installed package names—including packages pulled in as dependencies—to the root-owned, mode-0600 manifest:

`/var/lib/flash-elliot-desktop-widgets/apt-installed-by-flash.txt`

During `uninstall --all-users --purge`, the uninstaller runs an APT simulation against only those recorded package names. It refuses the entire package purge if APT proposes removing any package outside the ledger. It then executes the verified purge with `--no-auto-remove`. It never runs `apt autoremove`, and it always preserves the system Python interpreter and its core runtime packages because Kali tools depend on them.

Installations made by 3.3 or earlier have no ownership ledger. Their package history cannot reliably distinguish packages that predated FLASH from packages introduced by the widget installer. For those legacy installs, `--purge-apt` is an explicit opt-in that adds only the known direct package names from the old installer: Conky variants, `python3-tk`, `libsecret-tools` and `gnome-keyring`. The same APT simulation rejects plans that would remove any other package. Because those older installs did not record their transitive package delta, the legacy option does not run autoremove or claim to remove every transitive dependency. Use it only when you intend those direct packages to be removed, even if they were installed before FLASH.

Keyring cleanup is attempted through each active user's Secret Service session. A logged-out user's locked keyring may not be accessible; the uninstaller never deletes the whole keyring database because it can contain credentials for unrelated applications.

## Paths and diagnostics

- Panel: `~/.config/flash-elliot-widgets/panels/system.conf`
- Shared cache: `~/.cache/flash-elliot-widgets/dashboard.json`
- Cache service: `systemctl --user status flash-elliot-widget-cache.service`
- Cache logs: `journalctl --user -u flash-elliot-widget-cache.service -n 60 --no-pager`

## Scope

The installer and uninstaller manage FLASH Elliot assets only. They do not attempt to remove the Linux desktop environment, Kali packages generally, other users' unrelated data, or any component not owned by this widget suite.
