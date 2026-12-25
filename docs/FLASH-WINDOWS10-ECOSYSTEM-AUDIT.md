# FLASH Windows 10 Linux Desktop — Ecosystem Audit

**Survey date:** 2026-12-24  
**Target:** Kali Linux first; native integrations for Xfce, KDE Plasma, Cinnamon, GNOME and MATE.  
**Policy:** preserve Linux desktop ownership, user data, package-manager boundaries and reversible configuration.

## Executive decisions

FLASH keeps its own Linux-native Windows 10 22H2 experience instead of flattening other distributions' theme directories into the user's home or replacing the desktop environment. The existing profile already owns GTK 2/3/4 styling, a Windows 10 icon set, a pinned Xcursor pack, a 4K Hero wallpaper, login/event audio, Xfwm4 decoration, file-manager integration, and native Explorer, Task Manager, Photos, Media Player, About and DWM applications.

This expansion also adds **Settings**, **Run**, **Snipping Tool**, a conflict-aware **Windows-key shortcut manager**, a custom GTK **Start menu**, a dedicated **Tint2 taskbar**, and **Task View**. Tint2 owns the visible taskbar and tray; FLASH Start provides pinned tiles, app search and All apps; Task View displays open windows and virtual desktops through EWMH. The original Xfce panel settings, plug-in arrays, geometry and order are snapshotted and never rewritten. The Xfce panel process is stopped only after Tint2 is confirmed running, then explicitly restarted during rollback. The installer also integrates Xfce Screenshooter and Clipman when missing.

This is not a claim that Linux can become the Windows kernel or run Microsoft's Explorer, DWM, services, drivers, shell APIs or proprietary application binaries. The Settings hub opens real host controls; it does not impersonate a privileged Windows Settings backend.

## Repository survey

The repositories below were evaluated for their platform, functionality and licensing. “Reference only” means the implementation was studied for feature ideas but no source or artwork was copied into FLASH.

| Project | Relevant capability | License evidence | FLASH decision |
|---|---|---|---|
| [B00merang Windows 10](https://github.com/B00merang-Project/Windows-10) | GTK Windows 10 widget theme for GTK desktops | GPL-3.0 license file | Reference for consistent GTK widget coverage. FLASH retains its own branded stylesheet and does not overwrite the user's active theme directory with a forked upstream tree. |
| [Fake10 for XFCE](https://github.com/honu1234/fake10) | XFCE-focused Windows 10 visual theme | No LICENSE file was found at the repository root during this survey | Reference only. No theme files copied. |
| [Kali XFCE Windows 10 Theme](https://github.com/PhoenixStormJr/Kali-xfce-windows10-theme) | Re-packages Kali Undercover-style theme files | No LICENSE file was found at the repository root during this survey | No files copied. The repository README itself describes the theme as copied from Kali; FLASH does not redistribute those files without a clear upstream grant. |
| [KDE Windows Modern](https://github.com/Jeysef/KDE-Windows-Modern) | Plasma 6 panel/taskbar, Start menu, system tray, quick settings, decorations, shortcuts and applets | GPL-3.0 license file | Reference for the Plasma-specific shell surface. It is Plasma 6-specific and changes panel layout/uses separate applets, so it is not installed over Xfce or silently made a dependency. |
| [Simple Desktop](https://github.com/Sultech/simple-desktop) | GNOME Shell taskbar and Windows-style taskbar mode | A license text was not verified at the queried repository-root path | Reference only; no code or assets copied. GNOME Shell extensions are version-sensitive and should be installed as a separately verified extension rather than forced into every desktop session. |
| [tileWin](https://github.com/KsmBl/tileWin) | Wayland compositor with Windows-like taskbar/start/workspace/window-management behavior | MIT license file | Reference for compositor-level features. It replaces the compositor/session and is not suitable as a default theme dependency for an existing Kali Xfce or Plasma session. |
| [Windows 10 Remastered](https://github.com/C-EO/Windows-10-Remastered) | Raspberry Pi OS desktop theme, icons, cursor and Openbox integration | GPL-3.0 license file | Reference for the breadth of a complete desktop pack. Its Raspberry Pi OS assumptions are not copied into Kali. |
| [BESTthemes](https://github.com/t0xiclibre-gif/BESTthemes) | Reversible desktop packs, themes, icons, cursors, panels/docks and static/animated wallpapers; supports Linux Mint Xfce and Windows | GPL-3.0 badge and GPL-3.0 license file | Reference for reversible theme-pack UX and feature inventory. Its app is a separate multi-platform manager; no source or wallpaper assets were copied into the FLASH installer. |
| [Daytime Desktop](https://github.com/maginth/daytime-desktop) | Time-of-day wallpaper and automatic light/dark theme switching | No LICENSE file was found at the repository root during this survey | Reference only. No code or wallpapers copied. |
| [WinCursors](https://github.com/rushiiMachine/wincursors) | Windows-style Xcursor/Hyprcursor resources | No LICENSE file was found at the queried repository-root path | No assets copied. FLASH continues to use its separately pinned cursor source with its own license retained. |
| [Big Sur Glow](https://github.com/MarbleLabs1/bigsur-windows-glow) | GTK 2/3/4 theme and Windows account appearance controls | All-rights-reserved license explicitly prohibits copying, modification and redistribution | Not used. The repository is also a Big Sur/macOS design, not a Windows 10 theme. |

### Existing pinned cursor dependency

The current core script already pins [Win10OS Cursors](https://github.com/yeyushengfan258/Win10OS-cursors/tree/79d13bb90eb9346a40a2da5a1f5cb24cb919f256) to an immutable commit and retains its GPL-3.0 license beside the installed user cursor theme. The new experience work does not replace that pin.

## Feature coverage and implementation choices

| Windows 10 area | FLASH implementation |
|---|---|
| Light surfaces, classic blue accent, squared controls | User-scoped GTK styling and native per-desktop color preferences |
| Start menu and taskbar visuals | Tint2 supplies a bottom, full-width 40px taskbar with Start, Search, Task View, pinned apps, running-window buttons, tray and clock; FLASH Start is a custom GTK app with pinned tiles, search and All apps; the original Xfce panel process is stopped after Tint2 starts, while its Xfconf geometry and plug-in arrays remain untouched for rollback |
| Window titlebars, minimize/maximize/close and snapping | Generated Xfwm4 theme and supported Xfconf window-manager preferences; KWin stays native on Plasma. Xfwm4 remains the window manager behind the replacement taskbar/Start surfaces |
| Icons and pointer | FLASH icon theme plus pinned Windows-style Xcursor assets |
| Wallpaper | Validated 3840 × 2160 Hero image, with local SVG/offline fallback |
| Startup and event feedback | User-level XDG sound theme and optional local Windows Media WAV import |
| Explorer | Native GTK file manager with Windows-style navigation/context menu; Thunar remains available |
| Task Manager | Native process/system monitor with current-user permissions |
| Settings | Category hub that opens the host's available native configuration tools |
| Run | GTK dialog, argv parsing, XDG history, and no shell evaluation |
| Snipping Tool | Region/window/full-screen UI over an installed native screenshot backend |
| Clipboard history | Package-managed Xfce Clipman session autostart and Win+V binding when its history command exists; no duplicate FLASH autostart is written |
| Window/task navigation | FLASH Task View uses wmctrl/EWMH to enumerate windows, activate a selected window and switch virtual desktops; Win+Tab opens it. Xfwm4 retains snap, maximize, show desktop and workspace navigation bindings |
| Auto-start | XDG autostart for the FLASH profile; Clipman uses the autostart shipped by its distro package, never a duplicate FLASH process or a new root service |
| Rollback | First-run file snapshots plus an ownership-aware Xfconf shortcut journal |

## Safety and compatibility boundaries

- The appearance installer runs as the normal desktop user. It asks for administrator authorization only when it needs to install missing APT packages.
- It does not replace /usr/share/themes, /usr/share/icons, the system File Manager, Xfwm4 window manager, compositor, login manager, kernel, firmware, or system services. Tint2 and FLASH Start/Task View run as the normal graphical-session user.
- It does not force a third-party Plasma/GNOME taskbar into Xfce.
- A shortcut is installed only when its Xfconf property is empty or still equals the previous FLASH value. A conflicting user shortcut is preserved. Restore changes a property only when it still equals FLASH's own applied value; the recovery helper and manifest remain available when a user conflict needs manual resolution.
- Snipping Tool dispatches argv to an installed screenshot program; no shell=True execution is used.
- Run-dialog input is parsed into argv and never evaluated as shell text.
- A Settings tile is disabled when its native host command is unavailable. The Settings hub does not install arbitrary packages or bypass authorization.
- Theme rendering is application/toolkit-specific. GTK-aware applications receive the Windows palette; other toolkits need their own adapter. The login/greeter, boot splash and TTY are not replaced by this per-user session shell. A real Windows kernel, Explorer.exe, DWM.exe, Windows APIs or driver stack is not installed.
- A session restart may be needed for shell modules, icons, cursors, audio modules or file-manager defaults to reload.

## External project links

These projects remain independent upstreams. FLASH does not claim their code, artwork or trademarks as its own:

- https://github.com/B00merang-Project/Windows-10
- https://github.com/honu1234/fake10
- https://github.com/PhoenixStormJr/Kali-xfce-windows10-theme
- https://github.com/Jeysef/KDE-Windows-Modern
- https://github.com/Sultech/simple-desktop
- https://github.com/KsmBl/tileWin
- https://github.com/C-EO/Windows-10-Remastered
- https://github.com/t0xiclibre-gif/BESTthemes
- https://github.com/maginth/daytime-desktop
- https://github.com/rushiiMachine/wincursors
- https://github.com/MarbleLabs1/bigsur-windows-glow
