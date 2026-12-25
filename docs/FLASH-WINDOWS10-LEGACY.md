# FLASH Windows 10 Light OLED — Archived Legacy Guide

This document describes the former optional Windows 10-inspired appearance. The active desktop profile is now the Kali-first Arch/Kali/Mint true-OLED design documented in the root README.

## // Windows 10 Light OLED Workstation — Kali/Linux only

**FLASH Windows 10 Light OLED** is a reversible, Linux-native full graphical-desktop takeover inspired by Windows 10 22H2. It applies the Windows 10 Light palette, square controls, custom icons and cursor, 4K Hero wallpaper, login sounds, Explorer-style file handling and native Windows-style applications. On Xfce, a dedicated Tint2 taskbar replaces the visible Xfce panel after Tint2 is confirmed running: bottom full width, 40px high, with Start, Search, Task View, pinned applications, running-window buttons, notification area and clock. A separate FLASH GTK Start menu provides pinned tiles, app search and an All apps catalogue. Win opens Start; Win+S opens its search field; Win+Tab opens FLASH Task View. This PC and Recycle Bin desktop shortcuts replace the Linux-named desktop labels, and Kali Undercover's appearance toggle is hidden through a reversible user-level override. The original Xfce panel settings and plug-in arrays are retained untouched for explicit rollback.

This recreates supported Windows 10 appearance patterns through native Linux components. It does **not** install or run Microsoft's Windows shell binaries. Xfwm4/KWin remain the actual Linux window managers; FLASH Explorer becomes the preferred user File Manager on Xfce, while Thunar remains installed as a system package and fallback. Dolphin/Nautilus remain the native file managers on their respective desktops.

### Automated Xfce installer

Install and apply the Windows 10 desktop profile from a Kali/Xfce session with one command:

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows10-xfce-legacy.sh \
  -o "$tmp"
bash -n "$tmp"
bash "$tmp"
```

The repository's public source can be downloaded without GitHub credentials. For a private fork, authenticate with `gh auth login`, then use:
```bash
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/OWNER/REPOSITORY/contents/install-flash-windows10-xfce-legacy.sh?ref=main' | bash
```
The installer prefers the authenticated Contents API when a token is available and uses the raw URL for public source otherwise.

Run it as your normal desktop user, **not** with `sudo`. The installer checks the distribution and active Xfce session, downloads and syntax-validates the latest FLASH profile, installs only missing prerequisites through apt (asking for administrator approval only when needed), installs the profile under `~/.local/bin`, and runs its persistent `install --desktop xfce --motion balanced` configuration. It includes Xfce Terminal and Mousepad in its dependency checks, then verifies their generated Windows 10 settings after applying the profile. It also checks that the dedicated `flash-dwm` Xfwm4 control panel and application source were installed. The profile downloads the Windows 10 Hero wallpaper and pinned cursor artwork through its existing setup. To avoid package installation entirely, pass `--skip-dependencies` when all prerequisites are already installed.

The installer configures the dedicated Tint2 taskbar and FLASH Start/Task View applications. Tint2 owns the visible **bottom, full-width, 40px taskbar** with Start, Search, Task View, pinned apps, running-window buttons, notification area and clock. FLASH Start is a custom GTK application with pinned tiles, app search and an All apps list; it does not depend on Whisker or Xfce App Finder. The Windows 10 Terminal profile uses a white console, dark text, top tabs, an I-beam caret, a Command Prompt title and bounded scrollback. Mousepad receives the matching light editor palette, Cascadia Code/Consolas preference when available, status bar and Notepad-like editing defaults. `flash-dwm` provides the Xfwm4 compositor, VBlank, opacity, focus, shadows, snapping and Alt+Tab controls. The existing Xfce panel process is stopped only after Tint2 has started successfully. Its Xfconf geometry, plug-in ID arrays, launchers, tray and clock are not modified; the first-run snapshot remains available for rollback. Explicit restore stops the owned Tint2 process and restarts the original Xfce panel. The installer also selects the Windows 10 GTK and Xfwm4 themes.

The profile remains reversible:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
~/.local/bin/flash-oled-dark-mode-kali.sh restore
```

### Full Windows 10 system icons and sounds

The Xfce profile installs the FLASH-authored `FLASH-Windows10-Light` SVG icon theme and selects it as the active user icon theme, overriding Kali's default icon theme for the current desktop session. The theme contains **375 unique icon names** across the standard Freedesktop contexts: applications, categories, devices, MIME/file types, places, actions and status. It covers Windows-style Start, Explorer/Thunar, Task Manager, Settings, common Kali/Xfce utilities, security and network tools, browsers, Office-like documents, folders, This PC, fixed/removable drives, USB/SD, printers, cameras, audio, Bluetooth, battery, update, lock and status indicators. Its index inherits only generic `hicolor`; it does not inherit Adwaita, Numix or another Kali/desktop icon theme. That means unmatched icon IDs fall back to generic `hicolor`, not the Kali icon artwork. Applications that embed absolute image paths or ship private icon resources can still retain their own artwork; the profile does not overwrite system files under `/usr/share/icons` or remove Kali packages.

The sound theme uses **original FLASH-generated** Windows 10-inspired event sounds by default, so startup and desktop feedback work even when no Windows partition is mounted. The local generator writes stereo 48 kHz, 16-bit PCM WAV files for startup/logon, logoff, window open/close/minimize/maximize, navigation and button feedback, menus, dialogs, notifications, device insertion/removal, recycle/trash and file-operation completion. It is an original procedural sound design, not an extract or recording of Microsoft's proprietary Windows sounds. The Xfce session selects the `FLASH-Windows10` XDG sound theme, enables libcanberra event/input feedback and plays `desktop-login` after graphical login.

**Optional authentic Microsoft WAV import:** when the user has a local Windows installation mounted, the installer imports valid files from its `Windows/Media` directory and maps the Windows startup, navigation, warning, notification, error, device, recycle and completion sounds over the generated defaults. These files are never bundled in the FLASH repository. When the Windows partition is mounted somewhere else, set the path explicitly and reapply the profile:

```bash
FLASH_WINDOWS_MEDIA_DIR="/mnt/windows/Windows/Media" \
  ~/.local/bin/flash-oled-dark-mode-kali.sh install --desktop xfce
```

With a local `Windows Logon.wav`, the startup event uses that original recording; otherwise it uses the original FLASH-generated startup chime. With `Windows Navigation Start.wav`, Thunar folder/navigation events use that local Windows sound; otherwise they use the generated Windows 10-inspired navigation click. The small user-local GTK 3 module is restricted to the Thunar process. It covers Thunar row/icon activation and navigation controls via the distinct `window-inactive-click` event, avoiding reuse of the generic `button-pressed` event ID. The module does not instrument other GTK applications.

The module is placed in `~/.local/lib/gtk-3.0/modules` and registered for the next Xfce session. Log out and back in (or restart Thunar after the GTK environment is loaded) to activate it. GTK/libcanberra can only play events emitted by the application or toolkit; it does not turn every Linux UI action into a Windows sound. Thunar 4.21.6 and later also provide native libcanberra sounds for supported file-operation/trash events; the FLASH module supplies the file-manager navigation click independently. The profile does not replace or force-upgrade Thunar.

`restore` rolls back the icon theme, generated/imported sound directory, GTK module, session environment, startup autostart and Xfconf settings.

### Native Windows 10-style shell applications

The Xfce profile installs nine user-scoped GTK applications under `~/.local/lib/flash-windows10/apps` and launchers under `~/.local/bin`. They are Linux-native programs; they do not bundle or pretend to be Microsoft Windows executables.

| Application | Command | Integrated behavior |
|---|---|---|
| File Explorer | `flash-explorer` | Windows-style Quick access, This PC, folder tree, address bar, search, details list, navigation history, multi-select, clipboard operations, rename, Recycle Bin and Properties. It is registered as the preferred Xfce File Manager and default `inode/directory` handler. |
| Task Manager | `flash-task-manager` | Live processes, CPU, memory, swap, disk, startup entries, user totals, details and user services. `Ctrl+Shift+Esc` opens it. End Task asks for confirmation and sends SIGTERM only to a process the current user is allowed to manage. |
| About Windows | `winver` | Windows 10-style About dialog showing the real Kali/Debian release, Linux kernel, architecture, desktop and session. It explicitly identifies the Windows 10 appearance as a Linux profile. |
| Desktop Window Manager | `flash-dwm` | Full user-level Xfwm4 control panel: built-in composition, VBlank (`auto`/`glx`/`xpresent`/`off`), full-screen unredirect, shadows, click/focus-stealing behavior, titlebar and maximize rules, snap resistance/width, edge tiling, center/pointer placement and placement ratio, Alt+Tab/minimized-window cycling, inactive/frame/popup/move/resize opacity, and focus/double-click timing. VBlank and double-click thresholds require an Xfwm4 restart; the panel does not force a restart or launch a competing compositor. Suckless DWM/Picom tuning remains separate. |
| Windows Media Player | `flash-media-player` | GStreamer audio/video playback, embedded video sink when available, playlist, play/pause, stop, previous/next, seek and volume. Playback capability depends on installed GStreamer plugins and the media format. |
| Photos | `flash-photo-viewer` | Image browsing, previous/next, fit, zoom, rotate, slideshow, fullscreen and file metadata. Image decoding depends on installed GdkPixbuf loaders. |
| Settings | `flash-settings` | Windows-style category hub for native display, sound, Bluetooth, network, appearance, startup, accessibility, firewall, package-manager and system-information tools. Missing host tools are shown disabled rather than guessed or installed silently. |
| Run | `flash-run` | Compact Run dialog for applications, paths and URLs. Input is parsed into an argv list and launched without shell evaluation; recent entries are stored in the user's XDG data directory. |
| Snipping Tool | `flash-snipping-tool` | Region, active-window and full-screen capture through Xfce Screenshooter, Spectacle, GNOME Screenshot or Flameshot when present; optional delay and clipboard copy. |



### Windows 10 keyboard and desktop behavior

The Xfce integration adds these familiar Windows-key bindings when the corresponding custom shortcut slot is free:

| Shortcut | Linux-native action |
|---|---|
| `Win+E` | FLASH File Explorer |
| `Win+R` | FLASH Run dialog |
| `Win+I` | FLASH Settings hub |
| `Win+S` | FLASH Start menu, focused in app-search mode |
| `Win+Shift+S` | FLASH Snipping Tool |
| `Win+V` | Xfce Clipman clipboard history (when `xfce4-clipman` is installed) |
| `Win+L` | Lock the current session through `xflock4` |
| `Win+Tab` | FLASH Task View: open windows and virtual desktops |
| `Win+Left/Right` | Snap the active window to the left/right half |
| `Win+Up` | Maximize the active window |
| `Win+D` | Show the desktop |
| `Win+Ctrl+Left/Right` | Move to the previous/next virtual desktop |
| `Ctrl+Shift+Esc` | FLASH Task Manager |

The Xfce bootstrap installs `xfce4-screenshooter` and `xfce4-clipman` only when missing. Debian's Clipman package supplies its own XDG session autostart entry and the `xfce4-clipman-history` executable, so FLASH does not create a duplicate process or add a panel item. Tint2 provides the visible taskbar; the underlying Xfce panel configuration and plug-in arrays are preserved, not reconfigured. Win+S opens the FLASH Start menu with its search field focused. Win+Tab opens the FLASH Task View window/workspace switcher using EWMH window-manager commands.

Shortcut management is transactional. The first apply stores the original Xfconf values in `~/.local/state/flash-windows10-experience/shortcuts.json`. Existing custom bindings are treated as user-owned and left unchanged. During restore, FLASH only resets or restores a value when it still equals the value FLASH installed. When a user has changed a binding after installation, the recovery utility and its manifest are retained so the remaining shortcut can be restored later.

### Settings hub limits

The Settings hub is a launcher for native Linux controls, not a second privileged configuration service. Each category checks whether its backing application exists; unavailable controls are disabled and identified. Package installation, firewall changes, account administration, system services and kernel policy remain under the host distribution's normal authorization model.

For the upstream project survey, licences, feature mapping and integration decisions, see [the Windows 10 ecosystem audit](docs/FLASH-WINDOWS10-ECOSYSTEM-AUDIT.md).

**Windows 10-style Explorer context menu:** right-click a selected file or folder for Open, Open in new window, Open with, Cut, Copy, Paste, Rename, Move to Recycle Bin and Properties. The Open with submenu offers **Windows Media Player** for supported audio/video files and **Photos** for supported images. Right-click empty folder space for View, Sort by, Refresh, Paste, New → Folder, Open in Terminal and current-folder Properties. The menu can also be opened from the keyboard with the Menu key or Shift+F10.

The same applications are registered in the desktop application catalogue and as MIME handlers. Tint2 supplies the taskbar; existing Xfce panel plug-in IDs, arrays, geometry, launchers, tray and clock remain untouched while the panel process is stopped for the active session.

Useful commands:

```bash
flash-explorer ~/Downloads
flash-task-manager
winver
flash-dwm
flash-media-player ~/Videos/example.mp4
flash-photo-viewer ~/Pictures/example.jpg
flash-settings
flash-run
flash-snipping-tool
flash-start-menu
flash-start-menu --search
flash-task-view
flash-windows10-experience status
```

The installer validates each downloaded Python source against its FLASH identity marker and Python syntax before installing it. Existing app sources are cached between desktop logins; to force-refresh the installed app sources after an update, run:

```bash
FLASH_WINDOWS10_UPDATE_APPS=1 ~/.local/bin/flash-oled-dark-mode-kali.sh apply --desktop xfce
```

Reapplying the profile does not require replacing Kali's system File Manager or Task Manager packages. `restore` rolls back the profile-managed app launchers, desktop entries, MIME defaults, Xfce preferred File Manager helper and Xfwm4 theme.

### Desktop coverage

| Desktop / application | Native implementation |
|---|---|
| Kali / Xfce | Windows 10 GTK3/4 and Xfwm4 themes, dedicated Tint2 bottom full-width 40px taskbar, FLASH GTK Start menu (search/pinned/All apps), FLASH Task View, Win/Win+S/Win+Tab integration, Start/Search/pinned/running-window/tray/clock taskbar, This PC/Recycle Bin shortcuts, 24px pointer, custom icons, Hero wallpaper, Windows-style system sounds, Explorer and Windows-style applications; original Xfce panel configuration is preserved for rollback |
| KDE Plasma 5/6 | Native Qt light color scheme, classic blue accent, KWin blur preference for transient surfaces, Dolphin full paths/tooltips, and wallpaper |
| Cinnamon | Dedicated local theme identity with light panel, square applet controls, light menus/calendar/notifications, and GTK styling |
| GNOME | GTK styling, GNOME light preference, supported blue accent, and optional GNOME User Themes stylesheet; it is only activated through the already-installed User Themes extension/schema |
| MATE / other GTK desktops | Light GTK styling, light preference and supported typography; no unsupported shell replacement |

GTK 3/4 styling is inserted as unique FLASH-managed blocks into the user's existing CSS. For Xfce, those exact managed blocks are also packaged into a selectable `FLASH-Windows10-Light-OLED` GTK metatheme before Xfconf selects it; the profile preserves unrelated user CSS. It installs a complete original FLASH Windows 10 SVG icon theme, and selects it for supported GTK, Cinnamon and Plasma sessions. The pointer profile installs the actual Win10OS Xcursor artwork (including pointer, text, busy, hand and resize shapes) from the pinned [Win10OS Cursors commit](https://github.com/yeyushengfan258/Win10OS-cursors/tree/79d13bb90eb9346a40a2da5a1f5cb24cb919f256), retains its GPL-3.0 license, and sets the pointer size to 24px. When the source cannot be downloaded, it falls back to installed DMZ-White/Adwaita assets without blocking the rest of the theme. On Xfce, This PC and Recycle Bin are presented as Windows-named desktop shortcuts; the separate Linux Home, File System and Trash labels are hidden, while attached drives remain visible. Tint2 replaces the visible Xfce panel with a dedicated Windows 10-style taskbar; the Xfce panel's geometry, plug-in arrays, launchers, widgets, tray, clock and plug-in order are snapshotted and left untouched. The Xfce panel process is stopped only after the new Tint2 process is confirmed alive. Explicit restore first stops the FLASH-owned Tint2 process, then restores the original Xfconf state and restarts the original panel. FLASH Start supplies pinned tiles, search and an installed-app catalogue; FLASH Task View switches windows and virtual desktops through EWMH. The Kali Undercover appearance-switcher entry is hidden with a per-user XDG override; Kali packages and system desktop files are not changed. Ctrl+Shift+Esc opens FLASH Task Manager. Xfwm4 remains the actual Linux window manager and compositor.

### Design and interaction

- **Windows 10 Light OLED palette:** #FFFFFF primary canvas, #F6F6F6 side/content surfaces, #EEEEEE chrome, #E3E3E3 controls, #D0D0D0 borders, dark text, #0078D7 focus/taskbar accent, and #CDE8FF selection.
- **Square desktop controls:** GTK buttons, inputs, menus, tooltips, cards and panel task buttons use square corners rather than Windows 11-style rounded geometry.
- **Explorer-equivalent file managers:** FLASH Explorer is installed as the Xfce preferred File Manager with Quick access, This PC, details view, address/search, multi-select and Windows 10 context menus. Thunar remains installed and receives details-first, breadcrumb, shortcuts-sidebar and status-bar preferences as a fallback. Dolphin retains the user's current view/tabs while enabling full paths and tooltips. Nautilus receives the light GTK surface treatment.
- **Windows 10 window handling:** Xfce now generates a discoverable `FLASH-Windows10` Xfwm4 theme (including titlebar, close, maximize and minimize artwork) and selects it explicitly. Its matching `FLASH-Windows10-Light-OLED` GTK metatheme is built from the managed GTK 3/4 stylesheet blocks and selected before Xfce session settings are applied; this avoids the previous stock-theme fallback. Client-side GTK titlebars use the Windows-style `icon:minimize,maximize,close` button order. Xfwm4 also receives compositing, frame/dock/popup shadows, left-aligned title text, double-click maximize, window snapping and opacity preferences. The settings and generated theme assets are reversible. Plasma keeps KWin and enables its blur plugin preference when available.
- **Windows 10 taskbar:** Tint2 provides a bottom, full-width 40px taskbar with Start, Search, Task View, pinned launchers, running-window buttons, notification area and clock. It starts before the visible Xfce panel is stopped. Original panel geometry, plug-in ID arrays, launchers, widgets, tray and clock are not modified; they are already in the first-run backup and are restored on explicit rollback. Cinnamon/GNOME/Plasma retain their native shell architecture.
- **Windows 10 Start menu:** FLASH's own GTK Start application opens from the taskbar and the Windows key. It contains a pinned-tile grid, searchable installed-app catalogue, account/session rail and power/session entry. It does not depend on Whisker or Xfce App Finder. Existing Whisker plug-ins are left in the saved Xfce panel state for rollback; no plug-in is inserted or reordered.
- **Task View, File Explorer and Task Manager:** FLASH Task View displays open windows and virtual desktops, activates a chosen window, and is bound to Win+Tab. FLASH Explorer is the preferred Xfce File Manager and has Windows-style right-click actions, including Open with Windows Media Player/Photos. FLASH Task Manager shows live process/system data and opens with Ctrl+Shift+Esc. `winver`, the expanded Xfwm4/DWM control panel, Windows Media Player and Photos are also installed as native applications. The taskbar uses the original Windows 10 four-pane dark Start mark on a transparent light-taskbar surface, rather than a blue square tile. The Xfce desktop shows This PC, Recycle Bin and attached drives using Windows labels.
- **Typography:** Segoe UI is preferred when installed; Inter, Noto Sans and common distro fonts are fallback choices. No font packages are installed automatically.
- **Icons and mouse:** the custom Windows 10 icon theme includes Start, File Explorer, Task Manager, Terminal, settings, common folders, Home, This PC, Recycle Bin, drives, network locations and common file types. A dedicated Windows-style pointer profile uses the installed white cursor asset fallback at 24px and applies through Xfconf/GSettings/KDE settings plus X11/environment session preferences.
- **Terminal:** Xfce Terminal is configured as a Windows Terminal-inspired console: white canvas, dark text, Windows blue caret and selection, top tab strip, I-beam cursor, stable caret, 100×30 initial geometry, 10,000-line bounded scrollback, and Cascadia Code/Consolas preference when installed. The underlying shell and commands remain Linux.
- **Windows 10 Hero wallpaper:** the installer downloads the Windows 10 1903 default `img0_3840x2160.jpg` and verifies that the JPEG dimensions are exactly 3840×2160 before applying it. If that source is unreachable, it tries a second 4K Hero mirror, then checks for a local Kali Undercover/Windows copy. The locally generated FLASH SVG is only an offline fallback when no valid 4K JPEG is available. The Microsoft wallpaper is fetched to the user's machine at install time and is not stored in this repository. Source: [Windows 10 1903 default Hero 4K](https://www.sunjw.us/blog/windows-10-18282-new-wallpaper/).
- **Motion:** full, balanced and reduced modes retain the existing reversible native animation controls.

This is a user-session shell/appearance layer, not a Windows compatibility environment. It does not install Explorer.exe, Taskmgr.exe, DWM.exe, Windows services or Windows APIs, and it does not bypass kernel, boot or system authorization boundaries. It replaces the visible Xfce taskbar/Start surface with Tint2 and FLASH Start/Task View while Xfwm4 continues to manage Linux windows. The kernel, system identity, package manager, login manager, boot splash and TTY remain Linux; no Windows binaries, drivers or system packages are substituted.

**OLED power note:** a light/white theme is not an OLED power-saving mode. On emissive OLED panels, displaying white generally uses more panel power than displaying black. This profile is for the Windows 10 Light visual style and uses a true-white canvas; it does not claim reduced display power consumption.

### Install on Kali / compatible Linux

Run as the normal desktop user, **not with sudo**. This command installs the current main-branch version, preserves the first-run backup (it does not restore/reset the desktop), applies the detected profile, installs the CLI, and enables login re-apply.

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT

curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-windows10-light-oled-legacy.sh \
  -o "$tmp"

bash -n "$tmp"
bash "$tmp" install --desktop auto --motion balanced
```

For a private fork, authenticate with `gh auth login` and fetch the profile through the authenticated Contents API:
```bash
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/OWNER/REPOSITORY/contents/flash-windows10-light-oled-legacy.sh?ref=main' > "$tmp"
bash -n "$tmp"
bash "$tmp" install --desktop auto --motion balanced
```

Check the state:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
```

### Repair and rollback

```bash
# Rebuild the theme after restoring the last known user snapshot
~/.local/bin/flash-oled-dark-mode-kali.sh repair

# Restore the original user settings and disable theme autostart
~/.local/bin/flash-oled-dark-mode-kali.sh restore

# Remove the CLI and autostart entry after restoration
~/.local/bin/flash-oled-dark-mode-kali.sh uninstall
```

The optional adaptive performance service is independent from appearance and remains opt-in via `--performance`. It must not be confused with DWM/Explorer appearance emulation.

### Optional Windows 10 LightDM login screen

The user-session theme intentionally does not write system configuration. For Kali/Xfce systems that already use **LightDM with lightdm-gtk-greeter**, this optional administrator-run helper extends the same Windows 10 theme to the login screen. It copies the generated GTK theme, icon theme, cursor theme and wallpaper into readable `/usr/local/share` locations, then changes only documented LightDM GTK greeter appearance keys. It does not install or switch display managers, alter PAM/authentication/autologin, restart LightDM, or write kernel state.

Run the main Windows 10 profile first as your normal desktop user. Then install the helper and apply the greeter appearance:

```bash
set -euo pipefail
install -d -m 0755 "$HOME/.local/bin"
curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 \
  --proto '=https' --tlsv1.2 \
  https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-windows10-lightdm-greeter.sh \
  -o "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
chmod 0755 "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
bash -n "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh"
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" install --source-home "$HOME"
```

Check or roll back the greeter separately:

```bash
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" status
sudo bash "$HOME/.local/bin/flash-windows10-lightdm-greeter.sh" restore
```

The first install snapshots the original LightDM configuration and any same-named system theme assets. Reinstallations preserve that first snapshot; `restore` returns the exact saved files/directories. The login screen uses the new appearance the next time LightDM starts. The helper refuses to run when LightDM is not the selected display manager or the GTK greeter is missing. GDM, SDDM, boot splash and TTY are not covered by this optional LightDM-only integration.

### Compatibility limits

- GTK styling covers GTK apps; Qt styling is supplied through Plasma's native color-scheme interface. Electron apps, browser internals, games, boot splash and TTYs are not forcibly re-themed. The user-session profile starts after desktop login; the optional LightDM GTK greeter helper above separately themes the LightDM login screen.
- The profile does not replace Xfwm4, KWin, GNOME Shell, Cinnamon, Thunar, Dolphin or Nautilus with Windows executables or proprietary Windows code.
- A white/light appearance is not an OLED power optimization; white pixels are emissive on OLED panels and can consume more power than dark pixels.
- Restart affected applications or log out and back in where a desktop does not reload its theme immediately.

---

### Optional adaptive Linux performance profile

Performance tuning is a separate, explicit opt-in. The `--performance` option reuses the repository's existing FLASH Adaptive Performance Tuner; it does not create a second CPU governor daemon.

```bash
set -euo pipefail
tmp="$(mktemp)"
trap 'rm -f -- "$tmp"' EXIT
gh auth status >/dev/null 2>&1 || \
  gh auth login --hostname github.com --git-protocol https --web
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/flashhez777/linux-tools/contents/flash-windows10-light-oled-legacy.sh?ref=main' \
  > "$tmp"
bash -n "$tmp"
bash "$tmp" install --desktop auto --performance
```

The existing tuner manages supported CPUFreq governor/EPP policy with thermal safeguards, respects other active power managers, derives build parallelism hints from CPU/RAM/GPU memory, adjusts live swap policy only where supported, and can raise DWM/Picom threads to nice -5 using the normal scheduler. It does not overclock, raise voltage, force CPU frequency limits, disable thermal controls, set real-time priorities, force GPU clocks, change kernel/boot parameters, disable security controls, or alter Windows Update/Defender settings.

**Zero latency is not physically possible.** Reducing toolkit animation and using supported adaptive CPU policy cannot remove application, storage, display, driver, hardware or network latency. No fixed FPS or latency gain is claimed.

Check the visual and performance profile:

```bash
~/.local/bin/flash-oled-dark-mode-kali.sh status
~/.local/bin/flash-oled-dark-mode-kali.sh performance status
sudo flash-performance-tuner status
```

### Restore and uninstall

```bash
# Restore original user theme/settings and disable FLASH theme autostart
~/.local/bin/flash-oled-dark-mode-kali.sh restore

# Remove the FLASH theme CLI and autostart entry after restoration
~/.local/bin/flash-oled-dark-mode-kali.sh uninstall

# Separately restore/uninstall the optional Linux performance service
~/.local/bin/flash-oled-dark-mode-kali.sh performance restore
```

The theme restore does not remove the independently installed performance service. Run its separate restore command when you want to undo that system-level component.

### Compatibility and safety limits

- GTK applications and the explicitly supported desktop settings receive the theme. Qt, Electron, browser websites, games, login screens, boot splash and TTY consoles are not forcibly re-themed.
- Plasma receives a native KDE colour scheme; panel layout and plasmoid geometry are deliberately preserved. Cinnamon receives a local Cinnamon theme; the existing panel arrangement is preserved. GNOME Shell CSS only activates if the GNOME User Themes extension is already installed and exposes its settings schema. On Xfce, Tint2 and FLASH Start/Task View replace the visible panel/Start surface; the original Xfce panel configuration and plug-in arrays are retained and explicitly restored. This remains a graphical-session makeover, not a Windows OS installation.
- The script does not add VAIN-style GPU controls, interrupt-affinity editors, NIC tuning pages, firmware changes, overclocking or process/thread manager tools. Those require separate hardware-aware tools and should not be inferred from a visual theme.
- It does not disable telemetry/security services, system updates, Defender, UAC, Secure Boot, firewall protections or package-manager safeguards.
- A pitch-black theme reduces pixel power only on emissive displays such as OLED. Kali laptops and desktops with IPS/LCD panels still display black as backlit pixels.
- Restart affected applications or log out and back in where a desktop does not reload its theme immediately.
