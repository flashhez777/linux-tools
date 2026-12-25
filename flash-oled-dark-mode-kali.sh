#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_OLED_V1
# Kali-first: preserve the native Kali panel, menus, icons, sound and desktop workflow.
# FLASH Arch × Kali × Linux Mint inspired true-OLED desktop profile.
# Kali-native session, panel, menus, icons and workflows remain intact.
# Reversible per-user appearance; adaptive system performance remains opt-in.
set -Eeuo pipefail

INSTALL_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flash-oled-dark-mode.desktop"
AUTOSTART_WRAPPER="${HOME}/.local/bin/flash-oled-dark-mode-autostart.sh"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode"
ARCH_KALI_MINT_OLED_VERSION=1
ARCH_KALI_MINT_PROFILE_MARKER_FILE="$STATE_DIR/arch-kali-mint-oled-v1"
ARCH_KALI_MINT_WALLPAPER="$HOME/.local/share/backgrounds/flash-arch-kali-mint-oled.svg"
ARCH_KALI_MINT_MOUSEPAD_STYLE_ID="flash-arch-kali-mint-oled"
ARCH_KALI_MINT_KDE_SCHEME="FLASH-Arch-Kali-Mint-OLED"
NATIVE_GTK_THEME="Adwaita-dark"
NATIVE_ICON_THEME="Adwaita"
NATIVE_CURSOR_THEME="Adwaita"
NATIVE_XFWM_THEME="Default"
WINDOWS10_THEME_VERSION=4
WINDOWS10_RELEASE="22H2"
WINDOWS10_DESKTOP_IDENTITY_MARKER="FLASH_WINDOWS10_DESKTOP_IDENTITY_V1"
WINDOWS10_TASKBAR_SIZE=40
WINDOWS10_TASKBAR_ICON_SIZE=24
WINDOWS10_TINT2_MARKER="FLASH_WINDOWS10_TINT2_V1"
WINDOWS10_TINT2_CONFIG="$HOME/.config/tint2/flash-windows10.tint2rc"
WINDOWS10_TINT2_WRAPPER="$HOME/.local/bin/flash-windows10-taskbar"
WINDOWS10_ICON_THEME="FLASH-Windows10-Light"
WINDOWS10_CURSOR_THEME="FLASH-Windows10-Cursors"
WINDOWS10_CURSOR_SIZE=24
WINDOWS10_CURSOR_SOURCE_COMMIT="79d13bb90eb9346a40a2da5a1f5cb24cb919f256"
WINDOWS10_CURSOR_SOURCE_URL="https://codeload.github.com/yeyushengfan258/Win10OS-cursors/tar.gz/${WINDOWS10_CURSOR_SOURCE_COMMIT}"
THUNAR_SOUND_MODULE_SOURCE_COMMIT="ed22f92485ea55af08741a69ec7336c1b38a4572"
THUNAR_SOUND_MODULE_SOURCE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/${THUNAR_SOUND_MODULE_SOURCE_COMMIT}/assets/flash_thunar_sound.c"
THUNAR_SOUND_MODULE="$HOME/.local/lib/gtk-3.0/modules/libflash-thunar-sound.so"
WINDOWS10_SOUND_THEME="FLASH-Windows10"
WINDOWS10_SOUND_THEME_DIR="$HOME/.local/share/sounds/$WINDOWS10_SOUND_THEME"
WINDOWS10_SOUND_GENERATOR_SOURCE_COMMIT="050a8e6714a7f1517c829512934f00b0ed7d9919"
WINDOWS10_SOUND_GENERATOR="$HOME/.local/lib/flash-windows10/generate_flash_windows10_sounds.py"
WINDOWS10_STARTUP_SOUND_AUTOSTART="$AUTOSTART_DIR/flash-windows10-startup-sound.desktop"
WINDOWS10_APPS_BASE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/apps"
WINDOWS10_APPS_DIR="$HOME/.local/lib/flash-windows10/apps"
WINDOWS10_DEFAULT_WALLPAPER_FILE="$HOME/.local/share/backgrounds/flash-windows10-default-hero-4k.jpg"
WINDOWS10_DEFAULT_WALLPAPER_URL="https://www.sunjw.us/blog/wp-content/uploads/2018/11/img0_3840x2160.jpg"
WINDOWS10_DEFAULT_WALLPAPER_MIRROR="https://www.deskmodder.de/blog/wp-content/uploads/2017/03/win10.jpg"
WINDOWS10_ACTIVE_WALLPAPER=""
PERFORMANCE_INSTALLER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh"
WALLPAPER_FILE="$HOME/.local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg"
BACKUP_DIR="$STATE_DIR/original"
MANIFEST="$STATE_DIR/manifest"
GNOME_BACKUP="$STATE_DIR/gnome-color-scheme"
GNOME_ANIM_BACKUP="$STATE_DIR/gnome-enable-animations"
MATE_ANIM_BACKUP="$STATE_DIR/mate-enable-animations"
MOUSEPAD_SCHEME_BACKUP="$STATE_DIR/mousepad-color-scheme"
MOUSEPAD_LINES_BACKUP="$STATE_DIR/mousepad-line-numbers"
MOUSEPAD_CURRENT_LINE_BACKUP="$STATE_DIR/mousepad-highlight-current-line"
XFCONF_BACKUP="$STATE_DIR/xfconf-manifest"
XFCONF_ARRAY_BACKUP="$STATE_DIR/xfconf-array-manifest"
UI_FONT="Sans"
MONO_FONT="Monospace"
DESKTOP_OVERRIDE="${FLASH_DESKTOP:-auto}"
MOTION_PROFILE="${FLASH_MOTION:-full}"
GTK_ANIMATIONS=1
GTK_CURSOR_BLINK=1
GTK_ANIMATIONS_BOOL=true
CSS_TRANSITION_DURATION=220ms
CSS_SPIN_DURATION=1.2s
CSS_PULSE_DURATION=900ms


github_auth_token() {
  local token="${GH_TOKEN:-${GITHUB_TOKEN:-}}"
  if [[ -z "$token" ]] && command -v gh >/dev/null 2>&1; then
    token="$(gh auth token 2>/dev/null || true)"
  fi
  printf '%s' "$token"
}

download_flash_repo_file() {
  local path="$1" ref="$2" destination="$3" token api_url raw_url
  token="$(github_auth_token)"
  api_url="https://api.github.com/repos/flashhez777/linux-tools/contents/$path?ref=$ref"
  raw_url="https://raw.githubusercontent.com/flashhez777/linux-tools/$ref/$path"

  # Prefer the authenticated Contents API when credentials are available so
  # the same installer also works when the repository is private. Public
  # repositories fall back to the immutable/raw source without requiring gh.
  if [[ -n "$token" ]]; then
    if command -v curl >/dev/null 2>&1; then
      if curl --fail --location --silent --show-error --retry 3 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        -H "Authorization: Bearer $token" \
        -H 'Accept: application/vnd.github.raw+json' \
        -H 'X-GitHub-Api-Version: 2022-11-28' \
        "$api_url" -o "$destination"; then
        return 0
      fi
    elif command -v wget >/dev/null 2>&1; then
      if wget --https-only --tries=3 --timeout=45 \
        --header="Authorization: Bearer $token" \
        --header='Accept: application/vnd.github.raw+json' \
        -O "$destination" "$api_url"; then
        return 0
      fi
    fi
    rm -f -- "$destination"
  fi

  if command -v curl >/dev/null 2>&1; then
    if curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$raw_url" -o "$destination"; then
      return 0
    fi
  elif command -v wget >/dev/null 2>&1; then
    if wget --https-only --tries=3 --timeout=45 -O "$destination" "$raw_url"; then
      return 0
    fi
  else
    warn "curl or wget is unavailable; cannot download FLASH file $path."
    return 1
  fi

  rm -f -- "$destination"
  warn "Could not download FLASH file $path. Public repositories need network access; private repositories need gh auth login or GH_TOKEN/GITHUB_TOKEN with Contents: read."
  return 1
}

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
error() { printf '[FLASH][ERROR] %s\n' "$*" >&2; }
die() { error "$*"; exit 1; }

usage() {
  cat <<'HELP'
FLASH ARCH × KALI × LINUX MINT — TRUE OLED DARK MODE

Usage:
  flash-oled-dark-mode-kali.sh install|apply [--desktop auto|xfce|plasma|gnome|cinnamon|mate] [--motion full|balanced|reduced] [--performance]
  flash-oled-dark-mode-kali.sh status
  flash-oled-dark-mode-kali.sh restore|repair|uninstall
  flash-oled-dark-mode-kali.sh performance [enable|status|restore]

Design:
  TRUE OLED surfaces: pure black (#000000) across application canvases, terminal,
  editor, menus, panels, popovers and desktop background. Raised controls use
  near-black graphite (#080D12 / #111923), not gray-filled light surfaces.
  Arch influence: restrained blue (#1793D1), clean spacing and minimal chrome.
  Kali identity: Kali dark/blue character, native menu, native panel, native icons,
  existing sound theme and the active Kali desktop workflow remain intact.
  Linux Mint influence: comfortable typography, clear control states and subtle
  Mint green (#87CF3E) focus/success accents.
  Shared accent set: Arch blue, Kali cyan (#38BDF8), Mint green and readable text.

Components:
  GTK 2, GTK 3 and GTK 4 application styling.
  Xfce Terminal true-black palette with standard terminal menus and behavior.
  Mousepad true-black editor palette with blue/cyan/green syntax accents.
  Xfwm4 native compositor, VBlank, shadow, focus and snap settings. On Xfce,
  the advanced flash-dwm panel is added to the native Settings/application menu.
  KDE Plasma color scheme; GNOME/Cinnamon/MATE dark preferences when supported.
  Native installed Kali/Arch/Mint GTK, icon and cursor themes are preferred; FLASH
  does not replace the icon pack with a Windows-like custom theme.
  OLED-black hybrid wallpaper with subtle blue/cyan/green technical artwork.

Kali compatibility:
  Existing Xfce panel layout, panel plug-ins, Whisker/Applications menu, shortcuts,
  desktop icons, file associations and Kali tools are retained. The profile does
  not replace Kali's panel, menu, icon pack, sound theme or desktop workflow.
  It does not replace the icon pack or the sound theme. It does not replace the
  panel with Tint2, install a different desktop environment, or replace Kali menus.
  On a machine previously configured with the old FLASH Windows 10 shell, the
  first update restores the original panel/shortcuts before applying the new look.

Reversibility:
  The first-run file, Xfconf and GSettings snapshot is preserved between applies.
  'restore' returns the pre-FLASH appearance and panel state.
  'uninstall' restores the snapshot and removes the per-user login apply entry.
  No system packages are upgraded and no kernel, boot or login-manager settings
  are changed by appearance mode.

Optional performance:
  --performance enables the separate FLASH adaptive performance tuner. It is
  opt-in and reversible; it is not required for OLED styling. It can tune DWM/Picom
  scheduling only when the optional service and relevant process exist.
  It does not overclock, raise voltage, disable thermal controls, force CPU/GPU
  clocks, or set real-time scheduling. It respects active power managers and
  retains thermal safeguards.

Commands:
  flash-oled-dark-mode-kali.sh performance enable
  flash-oled-dark-mode-kali.sh performance status
  flash-oled-dark-mode-kali.sh performance restore

Motion:
  --motion full       Native desktop motion and animations.
  --motion balanced   Native animation with restrained transitions.
  --motion reduced    Disable non-essential animation.
HELP
}
check_user() {
  (( EUID != 0 )) || die "Run as your normal desktop user, not root or sudo; the optional performance installer requests administrator approval itself."
  [[ -n "${HOME:-}" && "$HOME" != "/" ]] || die "HOME is missing or unsafe."
}

set_motion_profile() {
  case "$MOTION_PROFILE" in
    full)
      GTK_ANIMATIONS=1; GTK_CURSOR_BLINK=1; GTK_ANIMATIONS_BOOL=true
      CSS_TRANSITION_DURATION=220ms; CSS_SPIN_DURATION=1.2s; CSS_PULSE_DURATION=900ms
      ;;
    balanced)
      GTK_ANIMATIONS=1; GTK_CURSOR_BLINK=1; GTK_ANIMATIONS_BOOL=true
      CSS_TRANSITION_DURATION=140ms; CSS_SPIN_DURATION=1.7s; CSS_PULSE_DURATION=700ms
      ;;
    reduced)
      GTK_ANIMATIONS=0; GTK_CURSOR_BLINK=0; GTK_ANIMATIONS_BOOL=false
      CSS_TRANSITION_DURATION=0s; CSS_SPIN_DURATION=0s; CSS_PULSE_DURATION=0s
      ;;
    *)
      die "Invalid motion profile '$MOTION_PROFILE'. Choose full, balanced, or reduced."
      ;;
  esac
}

check_os() {
  [[ -r /etc/os-release ]] || die "Cannot identify the operating system (/etc/os-release is missing)."
  [[ "$(uname -s)" == "Linux" ]] || die "This installer is Kali/Linux-only and cannot be run as a Windows installer."
  # shellcheck disable=SC1091
  . /etc/os-release
  case " ${ID:-} ${ID_LIKE:-} " in
    *kali*|*debian*|*ubuntu*|*linuxmint*) ;;
    *) warn "Detected ${PRETTY_NAME:-Linux}; the theme uses user-level desktop APIs and no distro package manager." ;;
  esac
}

# Save every target only once. The manifest distinguishes pre-existing files
# from files created by FLASH, allowing an exact restore without guessing.
# Enumerate Xfce application-menu plug-ins. The taskbar routine may add a
# Whisker Start plug-in only when none exists; it never deletes or reorders
# existing panel plug-ins.
xfce_menu_plugins() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local property plugin_id plugin_type
  while IFS= read -r property; do
    [[ "$property" =~ ^/plugins/plugin-([0-9]+)$ ]] || continue
    plugin_id="${BASH_REMATCH[1]}"
    plugin_type="$(xfconf-query -c xfce4-panel -p "$property" 2>/dev/null || true)"
    plugin_type="$(printf '%s' "$plugin_type" | tr -d '\r\n')"
    case "$plugin_type" in
      whiskermenu|applicationsmenu)
        printf '%s|%s\n' "$plugin_id" "$plugin_type"
        ;;
    esac
  done < <(xfconf-query -c xfce4-panel -l 2>/dev/null || true)
}

# Discover real panel IDs from Xfconf instead of assuming panel-1. The
# original plug-in arrays are never rewritten: launchers, clock, tray and task
# list remain in place and the first-run panel snapshot makes geometry reversible.
xfce_panel_ids() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local property
  while IFS= read -r property; do
    [[ "$property" =~ ^/panels/panel-([0-9]+)/plugin-ids$ ]] || continue
    printf '%s\n' "${BASH_REMATCH[1]}"
  done < <(xfconf-query -c xfce4-panel -l 2>/dev/null || true) | sort -nu
}

windows10_desktop_dir() {
  local directory=""
  if command -v xdg-user-dir >/dev/null 2>&1; then
    directory="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
  fi
  [[ -n "$directory" && "$directory" == "$HOME/"* ]] || directory="$HOME/Desktop"
  printf '%s\n' "$directory"
}

write_managed_desktop_entry() {
  local target="$1" marker="$2" temporary current_dir
  current_dir="$(dirname "$target")"
  if [[ -L "$target" ]]; then
    warn "Refusing to replace a symbolic-link desktop entry: $target"
    return 0
  fi
  while [[ "$current_dir" == "$HOME" || "$current_dir" == "$HOME/"* ]]; do
    if [[ -L "$current_dir" ]]; then
      warn "Refusing to write a Windows desktop entry through a symbolic-link directory: $current_dir"
      return 0
    fi
    [[ "$current_dir" == "$HOME" ]] && break
    current_dir="$(dirname "$current_dir")"
  done
  if [[ -e "$target" ]] && ! grep -Fqx "X-FLASH-Owned=$marker" "$target" 2>/dev/null; then
    warn "Preserving an existing user desktop entry that FLASH does not own: $target"
    return 0
  fi
  install -d -m 0755 "$(dirname "$target")"
  temporary="$(mktemp "${target}.flash-XXXXXX")" || {
    warn "Could not stage desktop entry: $target"
    return 0
  }
  if ! cat > "$temporary"; then
    rm -f -- "$temporary"
    warn "Could not write desktop entry: $target"
    return 0
  fi
  chmod 0755 "$temporary"
  mv -f -- "$temporary" "$target" || {
    rm -f -- "$temporary"
    warn "Could not install desktop entry: $target"
    return 0
  }
}

target_files() {
  printf '%s\n' \
    '.gtkrc-2.0' \
    '.config/dolphinrc' \
    '.config/kwinrc' \
    '.config/kdeglobals' \
    '.config/kcminputrc' \
    '.config/plasma-org.kde.plasma.desktop-appletsrc' \
    '.config/gtk-3.0/gtk.css' \
    '.config/gtk-3.0/settings.ini' \
    '.config/gtk-4.0/gtk.css' \
    '.config/gtk-4.0/settings.ini' \
    '.config/xfce4/terminal/terminalrc' \
    '.local/share/backgrounds/flash-arch-kali-mint-oled.svg' \
    '.local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/gtksourceview-4/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/gtksourceview-5/styles/flash-arch-kali-mint-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-arch-kali-mint-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors' \
    '.local/lib/flash-arch-kali-mint/apps/flash_dwm.py' \
    '.local/bin/flash-dwm' \
    '.local/share/applications/flash-kali-xfwm-tuner.desktop' \
    '.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml' \
    '.config/tint2/flash-windows10.tint2rc' \
    '.config/autostart/flash-windows10-taskbar.desktop' \
    '.config/environment.d/90-flash-windows10-cursor.conf' \
    '.Xresources' \
    '.local/share/applications/flash-windows10-file-manager.desktop' \
    '.local/share/applications/flash-windows10-task-manager.desktop' \
    '.local/share/applications/flash-windows10-terminal.desktop' \
    '.local/share/applications/flash-windows10-winver.desktop' \
    '.local/share/applications/flash-windows10-dwm.desktop' \
    '.local/share/applications/flash-windows10-media-player.desktop' \
    '.local/share/applications/flash-windows10-photo-viewer.desktop' \
    '.local/share/applications/flash-windows10-settings.desktop' \
    '.local/share/applications/flash-windows10-run.desktop' \
    '.local/share/applications/flash-windows10-snipping-tool.desktop' \
    '.local/share/applications/flash-windows10-start.desktop' \
    '.local/share/applications/flash-windows10-search.desktop' \
    '.local/share/applications/flash-windows10-task-view.desktop' \
    '.local/share/applications/flash-windows10-browser.desktop' \
    '.local/share/applications/flash-windows10-terminal-pinned.desktop' \
    '.local/share/applications/kali-undercover.desktop' \
    '.local/share/applications/org.kali.kaliundercover.desktop' \
    '.config/mimeapps.list' \
    '.config/xfce4/helpers.rc' \
    '.local/share/xfce4/helpers/custom-FileManager.desktop' \
    '.local/lib/flash-windows10/apps' \
    '.local/lib/flash-windows10/generate_flash_windows10_sounds.py' \
    '.local/bin/flash-explorer' \
    '.local/bin/flash-task-manager' \
    '.local/bin/winver' \
    '.local/bin/flash-dwm' \
    '.local/bin/flash-media-player' \
    '.local/bin/flash-photo-viewer' \
    '.local/bin/flash-settings' \
    '.local/bin/flash-run' \
    '.local/bin/flash-snipping-tool' \
    '.local/bin/flash-windows10-experience' \
    '.local/bin/flash-windows10-taskbar' \
    '.local/bin/flash-task-view' \
    '.local/bin/flash-start-menu' \
    '.local/share/backgrounds/flash-elliot-mr-robot-oled-wallpaper.svg' \
    '.local/share/backgrounds/flash-fallen-angelcore-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows11-canary-oled-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows10-dark-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows10-default-hero-4k.jpg' \
    '.local/share/icons/FLASH-Windows10-Light' \
    '.local/share/icons/FLASH-Windows10-Cursors' \
    '.local/share/sounds/FLASH-Windows10' \
    '.local/lib/gtk-3.0/modules/libflash-thunar-sound.so' \
    '.xsessionrc' \
    '.local/share/color-schemes/FLASH-Elliot-OLED.colors' \
    '.local/share/color-schemes/FLASH-Fallen-Angelcore-Mono.colors' \
    '.local/share/color-schemes/FLASH-Windows11-Canary-OLED.colors' \
    '.local/share/color-schemes/FLASH-Windows10-Dark.colors' \
    '.local/share/color-schemes/FLASH-Windows10-Light-OLED.colors' \
    '.local/share/gtksourceview-3.0/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-4/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-5/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-oled-graphite.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-4/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-5/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-windows10-light-oled.xml' \
    '.local/share/gtksourceview-4/styles/flash-windows10-light-oled.xml' \
    '.local/share/gtksourceview-5/styles/flash-windows10-light-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-angelcore-mono.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-angelcore-mono.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-angelcore-mono.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-windows10-dark.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-windows10-dark.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-windows10-dark.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-windows10-light-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-windows10-light-oled.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-windows10-light-oled.xml' \
    '.themes/FLASH-Windows10/index.theme' \
    '.themes/FLASH-Windows10/xfwm4' \
    '.themes/FLASH-Elliot-OLED/index.theme' \
    '.themes/FLASH-Elliot-OLED/gtk-3.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/gtk-4.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Elliot-OLED/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/index.theme' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gtk-3.0/gtk.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gtk-4.0/gtk.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/cinnamon/metadata.json' \
    '.themes/FLASH-Fallen-Angelcore-Mono/cinnamon/cinnamon.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Windows11-Canary-OLED/index.theme' \
    '.themes/FLASH-Windows11-Canary-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Windows11-Canary-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows11-Canary-OLED/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Windows10-Dark/index.theme' \
    '.themes/FLASH-Windows10-Dark/gtk-3.0/gtk.css' \
    '.themes/FLASH-Windows10-Dark/gtk-4.0/gtk.css' \
    '.themes/FLASH-Windows10-Dark/cinnamon/metadata.json' \
    '.themes/FLASH-Windows10-Dark/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows10-Dark/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Windows10-Light-OLED/index.theme' \
    '.themes/FLASH-Windows10-Light-OLED/gtk-3.0/gtk.css' \
    '.themes/FLASH-Windows10-Light-OLED/gtk-4.0/gtk.css' \
    '.themes/FLASH-Windows10-Light-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Windows10-Light-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows10-Light-OLED/gnome-shell/gnome-shell.css'
  # Older Whisker Menu releases store settings in per-plugin RC files.
  # Snapshot only files already present; avoid spawning Xfconf probes while
  # the backup manifest is repeatedly enumerated during install and restore.
  local legacy_whisker_file
  for legacy_whisker_file in "$HOME"/.config/xfce4/panel/whiskermenu-[0-9]*.rc; do
    [[ -f "$legacy_whisker_file" && ! -L "$legacy_whisker_file" ]] || continue
    printf '.config/xfce4/panel/%s\n' "${legacy_whisker_file##*/}"
  done
  local desktop_dir
  desktop_dir="$(windows10_desktop_dir)"
  if [[ "$desktop_dir" == "$HOME/"* ]]; then
    printf '%s\n' "${desktop_dir#"$HOME"/}/This PC.desktop"
    printf '%s\n' "${desktop_dir#"$HOME"/}/Recycle Bin.desktop"
  fi
  if [[ "$WINDOWS10_STARTUP_SOUND_AUTOSTART" == "$HOME/"* ]]; then
    printf '%s\n' "${WINDOWS10_STARTUP_SOUND_AUTOSTART#"$HOME"/}"
  fi

}

# Older installers and interrupted upgrades could leave literal "\n"
# delimiters in the manifest. Convert those delimiters back to real records
# before appending or restoring; these managed paths cannot contain newlines.
normalize_file_backup_manifest() {
  [[ -f "$MANIFEST" ]] || return 0
  grep -Fq '\n' "$MANIFEST" || return 0

  local tmp line
  tmp="$(mktemp "${MANIFEST}.XXXXXX")" || die "Could not create a temporary manifest repair file."
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line//\\n/$'\n'}"
    while [[ "$line" == *$'\n' ]]; do
      line="${line%$'\n'}"
    done
    [[ -n "$line" ]] && printf '%s\n' "$line"
  done < "$MANIFEST" > "$tmp"
  chmod 0600 "$tmp"
  mv -f -- "$tmp" "$MANIFEST"
  warn "Repaired legacy escaped-newline delimiters in the FLASH backup manifest."
}

# Check whether a path is still managed by this installer. Old desktop profile
# integration entries, for example, must not be deleted by the Linux theme.
is_current_backup_target() {
  local requested="$1" candidate
  while IFS= read -r candidate; do
    [[ "$candidate" == "$requested" ]] && return 0
  done < <(target_files)
  return 1
}

# When an older FLASH release already created a manifest, extend it for new
# files without replacing any first-run snapshots.
extend_file_backup_manifest() {
  normalize_file_backup_manifest
  install -d -m 0700 "$BACKUP_DIR"
  while IFS= read -r relative; do
    [[ -n "$relative" ]] || continue
    if grep -Fqx "PRESENT|$relative" "$MANIFEST" ||
       grep -Fqx "ABSENT|$relative" "$MANIFEST"; then
      continue
    fi
    local source="$HOME/$relative"
    local backup="$BACKUP_DIR/$relative"
    if [[ -e "$source" || -L "$source" ]]; then
      install -d -m 0700 "$(dirname "$backup")"
      cp -a -- "$source" "$backup"
      printf 'PRESENT|%s\n' "$relative" >> "$MANIFEST"
    else
      printf 'ABSENT|%s\n' "$relative" >> "$MANIFEST"
    fi
  done < <(target_files)
}

create_backup() {
  if [[ -f "$MANIFEST" ]]; then
    # Upgrade backups from earlier FLASH releases without overwriting the
    # first snapshot. New managed files and settings get one original snapshot.
    extend_file_backup_manifest
    save_xfconf_backup
    save_xfconf_array_backup
    save_gsettings_key org.gnome.desktop.interface enable-animations "$GNOME_ANIM_BACKUP"
    save_gsettings_key org.mate.interface gtk-enable-animations "$MATE_ANIM_BACKUP"
    save_gsettings_key org.xfce.mousepad.preferences.view color-scheme "$MOUSEPAD_SCHEME_BACKUP"
    save_gsettings_key org.xfce.mousepad.preferences.view show-line-numbers "$MOUSEPAD_LINES_BACKUP"
    save_gsettings_key org.xfce.mousepad.preferences.view highlight-current-line "$MOUSEPAD_CURRENT_LINE_BACKUP"
    save_gsettings_appearance_backup
    info "Original configuration backup already exists; preserving the first snapshot."
    return
  fi

  install -d -m 0700 "$BACKUP_DIR"
  : > "$MANIFEST"
  chmod 0600 "$MANIFEST"
  while IFS= read -r relative; do
    [[ -n "$relative" ]] || continue
    local source="$HOME/$relative"
    local backup="$BACKUP_DIR/$relative"
    if [[ -e "$source" || -L "$source" ]]; then
      install -d -m 0700 "$(dirname "$backup")"
      cp -a -- "$source" "$backup"
      printf 'PRESENT|%s\n' "$relative" >> "$MANIFEST"
    else
      printf 'ABSENT|%s\n' "$relative" >> "$MANIFEST"
    fi
  done < <(target_files)

  # Snapshot only the scalar Xfconf properties FLASH may alter. This lets
  # restore put existing values back and remove properties that were absent.
  save_xfconf_backup
  save_xfconf_array_backup

  # Preserve only the GNOME dark-preference key when the schema is available.
  if command -v gsettings >/dev/null 2>&1 && \
     gsettings list-schemas 2>/dev/null | grep -Fxq 'org.gnome.desktop.interface' && \
     gsettings list-keys org.gnome.desktop.interface 2>/dev/null | grep -Fxq 'color-scheme'; then
    gsettings get org.gnome.desktop.interface color-scheme > "$GNOME_BACKUP"
    chmod 0600 "$GNOME_BACKUP"
  fi
  save_gsettings_key org.gnome.desktop.interface enable-animations "$GNOME_ANIM_BACKUP"
  save_gsettings_key org.mate.interface gtk-enable-animations "$MATE_ANIM_BACKUP"
  save_gsettings_key org.xfce.mousepad.preferences.view color-scheme "$MOUSEPAD_SCHEME_BACKUP"
  save_gsettings_key org.xfce.mousepad.preferences.view show-line-numbers "$MOUSEPAD_LINES_BACKUP"
  save_gsettings_key org.xfce.mousepad.preferences.view highlight-current-line "$MOUSEPAD_CURRENT_LINE_BACKUP"
  save_gsettings_appearance_backup
  info "Saved original user settings in $STATE_DIR"
}

save_gsettings_key() {
  local schema="$1" key="$2" destination="$3"
  [[ -f "$MANIFEST" ]] || return 0
  [[ -e "$destination" ]] && return 0
  if command -v gsettings >/dev/null 2>&1 &&
     gsettings list-schemas 2>/dev/null | grep -Fxq "$schema" &&
     gsettings list-keys "$schema" 2>/dev/null | grep -Fxq "$key"; then
    gsettings get "$schema" "$key" > "$destination" 2>/dev/null || {
      warn "Could not back up $schema:$key."
      return 0
    }
    chmod 0600 "$destination"
  fi
}

restore_gsettings_key() {
  local schema="$1" key="$2" backup="$3" value
  [[ -f "$backup" ]] || return 0
  command -v gsettings >/dev/null 2>&1 || return 0
  value="$(cat "$backup")"
  [[ -n "$value" ]] || return 0
  gsettings set "$schema" "$key" "$value" >/dev/null 2>&1 ||
    warn "Could not restore $schema:$key."
}

# Back up appearance and background keys only when the installed desktop
# schema actually exposes them. These are per-user GSettings values.
gsettings_appearance_targets() {
  printf '%s\n' \
    'org.gnome.desktop.interface|gtk-theme' \
    'org.gnome.desktop.interface|icon-theme' \
    'org.gnome.desktop.interface|cursor-theme' \
    'org.gnome.desktop.interface|cursor-size' \
    'org.gnome.desktop.interface|font-name' \
    'org.gnome.desktop.interface|monospace-font-name' \
    'org.gnome.desktop.interface|accent-color' \
    'org.gnome.shell.extensions.user-theme|name' \
    'org.cinnamon.desktop.interface|gtk-theme' \
    'org.cinnamon.desktop.interface|icon-theme' \
    'org.cinnamon.desktop.interface|cursor-theme' \
    'org.cinnamon.desktop.interface|cursor-size' \
    'org.cinnamon.desktop.interface|font-name' \
    'org.cinnamon.desktop.interface|monospace-font-name' \
    'org.cinnamon.desktop.interface|color-scheme' \
    'org.cinnamon.desktop.interface|enable-animations' \
    'org.cinnamon.theme|name' \
    'org.cinnamon.desktop.background|picture-uri' \
    'org.cinnamon.desktop.background|picture-options' \
    'org.gnome.desktop.background|picture-uri' \
    'org.gnome.desktop.background|picture-uri-dark' \
    'org.gnome.desktop.background|picture-options' \
    'org.gnome.desktop.background|primary-color' \
    'org.gnome.desktop.background|secondary-color' \
    'org.gnome.desktop.background|color-shading-type' \
    'org.mate.interface|gtk-theme' \
    'org.mate.interface|icon-theme' \
    'org.mate.interface|cursor-theme' \
    'org.mate.interface|cursor-size' \
    'org.mate.interface|font-name' \
    'org.mate.interface|monospace-font-name' \
    'org.mate.background|picture-filename' \
    'org.mate.background|picture-options' \
    'org.mate.background|primary-color' \
    'org.mate.background|secondary-color' \
    'org.mate.background|color-shading-type' \
    'org.xfce.mousepad.preferences.view|font-name' \
    'org.xfce.mousepad.preferences.view|use-default-monospace-font' \
    'org.xfce.mousepad.preferences.view|auto-indent' \
    'org.xfce.mousepad.preferences.view|insert-spaces' \
    'org.xfce.mousepad.preferences.view|tab-width' \
    'org.xfce.mousepad.preferences.view|word-wrap' \
    'org.xfce.mousepad.preferences.view|match-braces' \
    'org.xfce.mousepad.preferences.view|show-right-margin' \
    'org.xfce.mousepad.preferences.view|right-margin-position' \
    'org.xfce.mousepad.preferences.window|always-show-tabs' \
    'org.xfce.mousepad.preferences.window|statusbar-visible' \
    'org.xfce.mousepad.preferences.window|toolbar-visible' \
    'org.xfce.mousepad.preferences.window|client-side-decorations' \
    'org.xfce.mousepad.preferences.file|add-last-end-of-line'
}

gsettings_backup_path() {
  local schema="$1" key="$2"
  printf '%s/gsettings-%s-%s' "$STATE_DIR" "${schema//./_}" "$key"
}

save_gsettings_appearance_backup() {
  local schema key
  while IFS='|' read -r schema key; do
    [[ -n "$schema" && -n "$key" ]] || continue
    save_gsettings_key "$schema" "$key" "$(gsettings_backup_path "$schema" "$key")"
  done < <(gsettings_appearance_targets)
}

restore_gsettings_appearance_backup() {
  local schema key
  while IFS='|' read -r schema key; do
    [[ -n "$schema" && -n "$key" ]] || continue
    restore_gsettings_key "$schema" "$key" "$(gsettings_backup_path "$schema" "$key")"
  done < <(gsettings_appearance_targets)
}

font_available() {
  local candidate="$1"
  command -v fc-list >/dev/null 2>&1 || return 1
  fc-list -f '%{family}\n' 2>/dev/null |
    tr ',' '\n' |
    sed 's/^[[:space:]]*//; s/[[:space:]]*$//' |
    grep -Fxqi -- "$candidate"
}

choose_fonts() {
  local candidate
  UI_FONT="Sans"
  MONO_FONT="Monospace"
  for candidate in "Inter" "Noto Sans" "Cantarell" "DejaVu Sans" "Liberation Sans"; do
    if font_available "$candidate"; then UI_FONT="$candidate"; break; fi
  done
  for candidate in "JetBrains Mono" "Fira Code" "Hack" "Source Code Pro" "Noto Sans Mono" "DejaVu Sans Mono" "Liberation Mono"; do
    if font_available "$candidate"; then MONO_FONT="$candidate"; break; fi
  done
}

xfconf_targets() {
  printf '%s\n' \
    'xsettings|/Gtk/FontName' \
    'xsettings|/Gtk/MonospaceFontName' \
    'xsettings|/Gtk/DecorationLayout' \
    'xsettings|/Gtk/EnableAnimations' \
    'xsettings|/Gtk/CursorBlink' \
    'xsettings|/Gtk/CursorThemeName' \
    'xsettings|/Gtk/CursorThemeSize' \
    'xsettings|/Net/ThemeName' \
    'xsettings|/Net/IconThemeName' \
    'xsettings|/Net/EnableEventSounds' \
    'xsettings|/Net/EnableInputFeedbackSounds' \
    'xsettings|/Net/SoundThemeName' \
    'xsettings|/Gtk/Modules' \
    'xfce4-keyboard-shortcuts|/commands/custom/<Primary><Shift>Escape' \
    'xfwm4|/general/theme' \
    'xfwm4|/general/title_font' \
    'xfwm4|/general/use_compositing' \
    'xfwm4|/general/show_frame_shadow' \
    'xfwm4|/general/show_dock_shadow' \
    'xfwm4|/general/show_popup_shadow' \
    'xfwm4|/general/title_alignment' \
    'xfwm4|/general/button_layout' \
    'xfwm4|/general/inactive_opacity' \
    'xfwm4|/general/frame_opacity' \
    'xfwm4|/general/shadow_opacity' \
    'xfwm4|/general/vblank_mode' \
    'xfwm4|/general/unredirect_overlays' \
    'xfwm4|/general/mousewheel_rollup' \
    'xfwm4|/general/click_to_focus' \
    'xfwm4|/general/focus_new' \
    'xfwm4|/general/focus_hint' \
    'xfwm4|/general/prevent_focus_stealing' \
    'xfwm4|/general/focus_delay' \
    'xfwm4|/general/raise_on_focus' \
    'xfwm4|/general/show_app_icon' \
    'xfwm4|/general/full_width_title' \
    'xfwm4|/general/cycle_draw_frame' \
    'xfwm4|/general/cycle_hidden' \
    'xfwm4|/general/cycle_minimized' \
    'xfwm4|/general/cycle_preview' \
    'xfwm4|/general/cycle_apps_only' \
    'xfwm4|/general/cycle_workspaces' \
    'xfwm4|/general/wrap_cycle' \
    'xfwm4|/general/wrap_windows' \
    'xfwm4|/general/wrap_workspaces' \
    'xfwm4|/general/scroll_workspaces' \
    'xfwm4|/general/snap_width' \
    'xfwm4|/general/snap_resist' \
    'xfwm4|/general/placement_mode' \
    'xfwm4|/general/placement_ratio' \
    'xfwm4|/general/double_click_time' \
    'xfwm4|/general/double_click_distance' \
    'xfwm4|/general/move_opacity' \
    'xfwm4|/general/resize_opacity' \
    'xfwm4|/general/popup_opacity' \
    'thunar|/last-view' \
    'thunar|/last-location-bar' \
    'thunar|/last-side-pane' \
    'thunar|/last-menubar-visible' \
    'thunar|/last-show-hidden' \
    'thunar|/last-statusbar-visible' \
    'thunar|/last-window-maximized' \
    'thunar|/last-sort-column' \
    'thunar|/last-sort-order' \
    'thunar|/last-details-view-zoom-level' \
    'xfce4-terminal|/color-background' \
    'xfce4-terminal|/color-foreground' \
    'xfce4-terminal|/color-cursor' \
    'xfce4-terminal|/color-selection' \
    'xfce4-terminal|/color-palette' \
    'xfce4-terminal|/color-selection-use-default' \
    'xfce4-terminal|/color-cursor-use-default' \
    'xfce4-terminal|/font-name' \
    'xfce4-terminal|/font-use-system' \
    'xfce4-terminal|/misc-always-show-tabs' \
    'xfce4-terminal|/misc-menubar-default' \
    'xfce4-terminal|/misc-toolbar-default' \
    'xfce4-terminal|/misc-borders-default' \
    'xfce4-terminal|/misc-tab-position' \
    'xfce4-terminal|/misc-cursor-blinks' \
    'xfce4-terminal|/misc-cursor-shape' \
    'xfce4-terminal|/misc-mouse-autohide' \
    'xfce4-terminal|/misc-confirm-close' \
    'xfce4-terminal|/misc-default-geometry' \
    'xfce4-terminal|/scrolling-lines' \
    'xfce4-terminal|/scrolling-on-output' \
    'xfce4-terminal|/scrolling-on-keystroke' \
    'xfce4-terminal|/scrolling-unlimited' \
    'xfce4-terminal|/title-mode' \
    'xfce4-terminal|/title-initial' \
    'xfce4-panel|/panels/panel-1/position' \
    'xfce4-panel|/panels/panel-1/length' \
    'xfce4-panel|/panels/panel-1/size' \
    'xfce4-panel|/panels/panel-1/position-locked' \
    'xfce4-panel|/panels/panel-1/icon-size' \
    'xfce4-panel|/panels/panel-1/background-style' \
    'xfce4-panel|/panels/panel-1/autohide-behavior' \
    'xfce4-panel|/panels/panel-1/length-adjust' \
    'xfce4-panel|/panels/panel-1/span-monitors' \
    'xfce4-panel|/panels/panel-1/mode' \
    'xfce4-panel|/panels/panel-1/enter-opacity' \
    'xfce4-panel|/panels/panel-1/leave-opacity' \
    'xfce4-panel|/plugins/plugin-1' \
    'xfce4-panel|/plugins/plugin-1/button-title' \
    'xfce4-panel|/plugins/plugin-1/button-icon' \
    'xfce4-panel|/plugins/plugin-1/show-button-title' \
    'xfce4-panel|/plugins/plugin-1/show-menu-icons' \
    'xfce4-panel|/plugins/plugin-2' \
    'xfce4-panel|/plugins/plugin-3' \
    'xfce4-panel|/plugins/plugin-4' \
    'xfce4-panel|/plugins/plugin-5' \
    'xfce4-panel|/plugins/plugin-5/grouping' \
    'xfce4-panel|/plugins/plugin-5/expand' \
    'xfce4-panel|/plugins/plugin-5/include-all-monitors' \
    'xfce4-panel|/plugins/plugin-5/include-all-workspaces' \
    'xfce4-panel|/plugins/plugin-5/flat-buttons' \
    'xfce4-panel|/plugins/plugin-5/show-labels' \
    'xfce4-panel|/plugins/plugin-5/show-handle' \
    'xfce4-panel|/plugins/plugin-5/window-scrolling' \
    'xfce4-panel|/plugins/plugin-6' \
    'xfce4-panel|/plugins/plugin-6/expand' \
    'xfce4-panel|/plugins/plugin-6/style' \
    'xfce4-panel|/plugins/plugin-7' \
    'xfce4-panel|/plugins/plugin-7/square-icons' \
    'xfce4-panel|/plugins/plugin-7/icon-size' \
    'xfce4-panel|/plugins/plugin-8' \
    'xfce4-panel|/plugins/plugin-8/mode' \
    'xfce4-panel|/plugins/plugin-8/digital-format' \
    'xfce4-panel|/plugins/plugin-8/tooltip-format' \
    'xfce4-panel|/plugins/plugin-9' \
    'xfce4-keyboard-shortcuts|/commands/custom/<Primary><Shift>Escape' \
    'xfce4-desktop|/desktop-icons/style' \
    'xfce4-desktop|/desktop-icons/icon-size' \
    'xfce4-desktop|/desktop-icons/file-icons/show-home' \
    'xfce4-desktop|/desktop-icons/file-icons/show-filesystem' \
    'xfce4-desktop|/desktop-icons/file-icons/show-trash' \
    'xfce4-desktop|/desktop-icons/file-icons/show-device-fixed' \
    'xfce4-desktop|/desktop-icons/file-icons/show-device-removable' \
    'xfce4-desktop|/desktop-icons/file-icons/show-network-removable' \
    'xfwm4|/general/double_click_action' \
    'xfwm4|/general/raise_on_click' \
    'xfwm4|/general/snap_to_border' \
    'xfwm4|/general/snap_to_windows' \
    'xfwm4|/general/tile_on_move'
  # Xfce creates wallpaper settings per monitor and workspace.
  if command -v xfconf-query >/dev/null 2>&1; then
    while IFS= read -r property; do
      case "$property" in
        */last-image|*/image-style) printf 'xfce4-desktop|%s\n' "$property" ;;
      esac
    done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
  fi
  # Back up menu preferences and dynamic panel geometry before applying the
  # taskbar. Plug-in arrays are backed up but never reordered by this profile.
  local menu_plugin_id menu_plugin_type menu_property
  while IFS='|' read -r menu_plugin_id menu_plugin_type; do
    case "$menu_plugin_type" in
      whiskermenu)
        for menu_property in \
          button-icon button-title show-button-icon show-button-title \
          launcher-show-name launcher-show-description launcher-show-tooltip \
          recent-items-max favorites-in-recent default-category \
          menu-width menu-height menu-opacity; do
          printf 'xfce4-panel|/plugins/plugin-%s/%s\n' "$menu_plugin_id" "$menu_property"
        done
        ;;
      applicationsmenu)
        for menu_property in button-icon button-title show-button-title show-menu-icons show-tooltips show-generic-names; do
          printf 'xfce4-panel|/plugins/plugin-%s/%s\n' "$menu_plugin_id" "$menu_property"
        done
        ;;
    esac
  done < <(xfce_menu_plugins)

  # Snapshot the geometry of every detected panel, including extra panels.
  # All dynamic panel IDs are backed up before the Windows taskbar is applied.
  local panel_id panel_property
  while IFS= read -r panel_id; do
    [[ -n "$panel_id" ]] || continue
    for panel_property in position length size position-locked icon-size background-style \
      autohide-behavior length-adjust span-monitors mode enter-opacity leave-opacity; do
      printf 'xfce4-panel|/panels/panel-%s/%s\n' "$panel_id" "$panel_property"
    done
  done < <(xfce_panel_ids)

}

xfconf_array_targets() {
  printf '%s\n' \
    'xfce4-panel|/panels|int' \
    'xfce4-panel|/panels/panel-1/plugin-ids|int' \
    'xfce4-panel|/plugins/plugin-2/items|string' \
    'xfce4-panel|/plugins/plugin-3/items|string' \
    'xfce4-panel|/plugins/plugin-4/items|string'
  local property
  while IFS= read -r property; do
    [[ "$property" =~ ^/panels/panel-[0-9]+/plugin-ids$ ]] || continue
    printf 'xfce4-panel|%s|int\n' "$property"
  done < <(xfconf-query -c xfce4-panel -l 2>/dev/null || true)
}

save_xfconf_array_backup() {
  install -d -m 0700 "$STATE_DIR"
  touch "$XFCONF_ARRAY_BACKUP"
  chmod 0600 "$XFCONF_ARRAY_BACKUP"
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local channel property type value encoded values
  while IFS='|' read -r channel property type; do
    [[ -n "$channel" && -n "$property" && -n "$type" ]] || continue
    if grep -Fq "|$channel|$property|" "$XFCONF_ARRAY_BACKUP"; then
      continue
    fi
    if value="$(xfconf-query -c "$channel" -p "$property" 2>/dev/null)"; then
      if [[ "$value" == "Value is an array with "* ]]; then
        values="$(printf '%s\n' "$value" | sed '1d; s/^[[:space:]]*[0-9][0-9]*[[:space:]]*=[[:space:]]*//')"
      else
        values="$value"
      fi
      encoded="$(printf '%s\n' "$values" | base64 -w0)"
      printf 'ARRAY_PRESENT|%s|%s|%s|%s\n' "$channel" "$property" "$type" "$encoded" >> "$XFCONF_ARRAY_BACKUP"
    else
      printf 'ARRAY_ABSENT|%s|%s|%s|\n' "$channel" "$property" "$type" >> "$XFCONF_ARRAY_BACKUP"
    fi
  done < <(xfconf_array_targets)
}

restore_xfconf_arrays() {
  [[ -f "$XFCONF_ARRAY_BACKUP" ]] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local state channel property type encoded decoded value
  local -a arguments=()
  while IFS='|' read -r state channel property type encoded; do
    [[ -n "$channel" && -n "$property" && -n "$type" ]] || continue
    case "$state" in
      ARRAY_PRESENT)
        decoded="$(printf '%s' "$encoded" | base64 -d 2>/dev/null || true)"
        arguments=()
        while IFS= read -r value; do
          [[ -n "$value" ]] || continue
          arguments+=(--type "$type" --set "$value")
        done <<< "$decoded"
        if [[ -n "$decoded" ]]; then
          xfconf-query -c "$channel" -p "$property" --create --force-array "${arguments[@]}" >/dev/null ||
            warn "Could not restore Xfconf array $channel:$property."
        else
          xfconf-query -c "$channel" -p "$property" --reset >/dev/null 2>&1 || true
        fi
        ;;
      ARRAY_ABSENT)
        xfconf-query -c "$channel" -p "$property" --reset >/dev/null 2>&1 || true
        ;;
    esac
  done < "$XFCONF_ARRAY_BACKUP"
}

save_xfconf_backup() {
  install -d -m 0700 "$STATE_DIR"
  touch "$XFCONF_BACKUP"
  chmod 0600 "$XFCONF_BACKUP"
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local channel property value encoded
  while IFS='|' read -r channel property; do
    [[ -n "$channel" && -n "$property" ]] || continue
    if grep -Fq "|$channel|$property|" "$XFCONF_BACKUP"; then
      continue
    fi
    if value="$(xfconf-query -c "$channel" -p "$property" 2>/dev/null)"; then
      encoded="$(printf '%s' "$value" | base64 -w0)"
      printf 'PRESENT|%s|%s|%s\n' "$channel" "$property" "$encoded" >> "$XFCONF_BACKUP"
    else
      printf 'ABSENT|%s|%s|\n' "$channel" "$property" >> "$XFCONF_BACKUP"
    fi
  done < <(xfconf_targets)
}

xfconf_set() {
  local channel="$1" property="$2" value="$3" type="${4:-string}"
  command -v xfconf-query >/dev/null 2>&1 || return 1
  if xfconf-query -c "$channel" -p "$property" >/dev/null 2>&1; then
    xfconf-query -c "$channel" -p "$property" --set "$value" >/dev/null
  else
    xfconf-query -c "$channel" -p "$property" --type "$type" --set "$value" --create >/dev/null
  fi
}

restore_xfconf() {
  [[ -f "$XFCONF_BACKUP" ]] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local state channel property encoded value
  while IFS='|' read -r state channel property encoded; do
    [[ -n "$channel" && -n "$property" ]] || continue
    case "$state" in
      PRESENT)
        value="$(printf '%s' "$encoded" | base64 -d)"
        xfconf_set "$channel" "$property" "$value" ||
          warn "Could not restore Xfconf property $channel:$property."
        ;;
      ABSENT)
        xfconf-query -c "$channel" -p "$property" --reset >/dev/null 2>&1 || true
        ;;
    esac
  done < "$XFCONF_BACKUP"
}

choose_existing_theme() {
  local kind="$1" candidate directory
  local -a candidates
  if [[ "$kind" == "xfwm" ]]; then
    candidates=("FLASH-Windows10" "Greybird" "Adwaita" "Default" "Mint-Y" "Yaru")
  else
    candidates=("FLASH-Windows10-Light-OLED" "Adwaita" "Greybird" "Mint-Y" "Yaru" "Breeze" "Default")
  fi
  for candidate in "${candidates[@]}"; do
    for directory in "$HOME/.themes" "$HOME/.local/share/themes" /usr/share/themes; do
      if [[ "$kind" == "xfwm" && -d "$directory/$candidate/xfwm4" ]]; then
        printf '%s\n' "$candidate"; return 0
      elif [[ "$kind" == "gtk" && -d "$directory/$candidate" ]]; then
        printf '%s\n' "$candidate"; return 0
      fi
    done
  done
  return 1
}

write_windows10_svg_icon() {
  local target="$1" kind="$2" artwork
  case "$kind" in
    start)
      # Original Windows 10 taskbar mark: four white perspective panes on a
      # transparent surface. The blue square is not part of the taskbar glyph.
      artwork='<g fill="#1F1F1F"><path d="M4 13 28 9v20H4z"/><path d="M34 8 60 4v25H34z"/><path d="M4 35h24v20L4 51z"/><path d="M34 35h26v25l-26-5z"/></g>'
      ;;
    folder|folder-open)
      artwork='<path d="M4 13a5 5 0 0 1 5-5h15l6 6h25a5 5 0 0 1 5 5v27a6 6 0 0 1-6 6H10a6 6 0 0 1-6-6z" fill="#F4B400"/><path d="M4 21h56v25a6 6 0 0 1-6 6H10a6 6 0 0 1-6-6z" fill="#FFD65A"/><path d="M4 21h56" stroke="#E09A00" stroke-width="2"/>'
      [[ "$kind" == folder-open ]] && artwork='<path d="M4 14a5 5 0 0 1 5-5h15l6 6h25a5 5 0 0 1 5 5v4H4z" fill="#F4B400"/><path d="m3 32 8-7h48l-8 26H8z" fill="#FFD65A" stroke="#E09A00" stroke-width="2"/><path d="m11 25-8 7 6 19" fill="none" stroke="#E09A00" stroke-width="2"/>'
      ;;
    file-manager)
      artwork='<rect x="4" y="6" width="56" height="52" rx="3" fill="#FFFFFF" stroke="#64748B" stroke-width="2"/><path d="M5 10a4 4 0 0 1 4-4h47a4 4 0 0 1 4 4v9H5z" fill="#0078D7"/><circle cx="11" cy="12" r="2" fill="#FFFFFF"/><circle cx="18" cy="12" r="2" fill="#FFFFFF"/><circle cx="25" cy="12" r="2" fill="#FFFFFF"/><rect x="8" y="23" width="15" height="29" rx="1" fill="#E8F4FB"/><path d="M27 27h25M27 34h25M27 41h21M27 48h23" stroke="#94A3B8" stroke-width="3"/><path d="M10 31h11v9H10z" fill="#F4B400"/>'
      ;;
    home)
      artwork='<path d="M4 29 32 6l28 23-5 6-5-4v24H14V31l-5 4z" fill="#0078D7"/><path d="M25 55V37h14v18" fill="#FFFFFF"/><path d="M18 29h28" stroke="#8BD3FF" stroke-width="3"/>'
      ;;
    desktop|computer)
      artwork='<rect x="4" y="7" width="56" height="38" rx="3" fill="#0078D7"/><rect x="8" y="11" width="48" height="30" fill="#D9F0FF"/><path d="M32 45v9M20 55h24" stroke="#6B7280" stroke-width="4"/><path d="M8 36 56 13" stroke="#FFFFFF" stroke-width="2" opacity=".8"/>'
      ;;
    trash)
      artwork='<path d="M15 19h34l-3 38H18z" fill="#AEBBC7" stroke="#64748B" stroke-width="2"/><path d="M11 13h42v6H11zM24 8h16l3 5H21z" fill="#64748B"/><path d="M26 26v24M38 26v24" stroke="#FFFFFF" stroke-width="3"/>'
      ;;
    network)
      artwork='<g stroke="#0078D7" stroke-width="5" fill="#D9F0FF"><path d="M32 18 13 44M32 18l19 26M13 44h38" fill="none"/><circle cx="32" cy="14" r="9"/><circle cx="11" cy="49" r="9"/><circle cx="53" cy="49" r="9"/></g>'
      ;;
    drive|usb)
      artwork='<rect x="5" y="12" width="54" height="42" rx="5" fill="#9AA7B4" stroke="#526273" stroke-width="2"/><rect x="11" y="18" width="42" height="27" fill="#E8F4FB"/><circle cx="47" cy="49" r="2" fill="#16A34A"/><path d="M18 27h28M18 33h28" stroke="#94A3B8" stroke-width="3"/>'
      [[ "$kind" == usb ]] && artwork='<path d="M30 7h5v23h10l-6-6 4-4 14 14-14 14-4-4 6-6H32a7 7 0 0 1-7-7V17h-7v9h-6V17a6 6 0 0 1 6-6h13z" fill="#0078D7"/><circle cx="16" cy="42" r="6" fill="#60A5FA"/><path d="M32 48v8" stroke="#0078D7" stroke-width="4"/>'
      ;;
    taskmgr)
      artwork='<rect x="5" y="7" width="54" height="50" rx="3" fill="#E8F4FB" stroke="#0078D7" stroke-width="3"/><path d="M14 46V34h8v12M28 46V21h8v25M42 46V28h8v18" fill="#0078D7"/><path d="M12 14h40" stroke="#9CCBE8" stroke-width="3"/>'
      ;;
    terminal)
      artwork='<rect x="5" y="7" width="54" height="50" rx="3" fill="#1E293B" stroke="#0078D7" stroke-width="3"/><path d="m15 22 10 8-10 8M29 40h18" stroke="#FFFFFF" stroke-width="4" fill="none"/>'
      ;;
    settings)
      artwork='<path d="m28 4 8 0 2 7 6 3 6-3 6 7-5 6 1 7 6 4-3 9-8-1-5 5-1 7h-9l-2-7-6-3-7 3-5-8 5-6-1-7-6-4 3-9 8 1 5-5z" fill="#AAB6C2"/><circle cx="32" cy="32" r="10" fill="#0078D7"/><circle cx="32" cy="32" r="4" fill="#D9F0FF"/>'
      ;;
    pdf)
      artwork='<path d="M15 4h25l12 12v44H15z" fill="#FFFFFF" stroke="#C50F1F" stroke-width="3"/><path d="M40 4v13h12" fill="#FDE2E2"/><path d="M19 38h30v12H19z" fill="#C50F1F"/><path d="M24 47v-7h5q6 0 0 5h-2v2M35 47v-7h4q6 0 0 7z" fill="#FFFFFF"/>'
      ;;
    image)
      artwork='<rect x="5" y="8" width="54" height="48" rx="3" fill="#D9F0FF" stroke="#0078D7" stroke-width="3"/><circle cx="43" cy="21" r="6" fill="#F4B400"/><path d="m9 49 15-17 10 10 8-9 13 16z" fill="#16A34A"/>'
      ;;
    video)
      artwork='<rect x="5" y="10" width="54" height="44" rx="4" fill="#0078D7"/><path d="m25 20 18 12-18 12z" fill="#FFFFFF"/>'
      ;;
    audio)
      artwork='<path d="M37 9v35a11 11 0 1 1-6-10V18l22-6v27a11 11 0 1 1-6-10V9z" fill="#0078D7"/><path d="M37 17 53 13" stroke="#60A5FA" stroke-width="4"/>'
      ;;
    package)
      artwork='<path d="m32 5 25 13v28L32 60 7 46V18z" fill="#F4B400" stroke="#A16207" stroke-width="2"/><path d="m7 18 25 14 25-14M32 32v28" fill="none" stroke="#FFFFFF" stroke-width="3"/><path d="m19 11 25 14" stroke="#FFF1B8" stroke-width="4"/>'
      ;;
    document)
      artwork='<path d="M15 4h25l12 12v44H15z" fill="#FFFFFF" stroke="#64748B" stroke-width="2"/><path d="M40 4v13h12" fill="#D9F0FF"/><path d="M22 30h23M22 38h23M22 46h19" stroke="#0078D7" stroke-width="3"/>'
      ;;
    browser)
      artwork='<rect x="4" y="6" width="56" height="52" rx="8" fill="#E8F4FB" stroke="#0078D7" stroke-width="3"/><path d="M5 18h54" stroke="#0078D7" stroke-width="3"/><circle cx="13" cy="12" r="2" fill="#C50F1F"/><circle cx="20" cy="12" r="2" fill="#F4B400"/><circle cx="27" cy="12" r="2" fill="#16A34A"/><path d="M20 39c0-11 13-17 23-10-10-1-16 7-13 13 3 6 11 5 15 0-3 13-25 16-25-3z" fill="#0078D7"/><path d="M31 49c-6-5-4-15 5-19 7-3 13 1 14 8-3-5-11-6-15 0-3 4-2 8 1 11z" fill="#16A5A5"/>'
      ;;
    calculator)
      artwork='<rect x="10" y="4" width="44" height="56" rx="6" fill="#F3F4F6" stroke="#64748B" stroke-width="2"/><rect x="16" y="10" width="32" height="12" rx="2" fill="#D9F0FF" stroke="#0078D7" stroke-width="2"/><g fill="#0078D7"><rect x="16" y="28" width="7" height="7" rx="1"/><rect x="28" y="28" width="7" height="7" rx="1"/><rect x="40" y="28" width="7" height="7" rx="1"/><rect x="16" y="40" width="7" height="7" rx="1"/><rect x="28" y="40" width="7" height="7" rx="1"/><rect x="40" y="40" width="7" height="7" rx="1"/></g><rect x="16" y="51" width="31" height="4" rx="2" fill="#60A5FA"/>'
      ;;
    mail)
      artwork='<rect x="5" y="12" width="54" height="40" rx="5" fill="#D9F0FF" stroke="#0078D7" stroke-width="3"/><path d="m8 17 24 19 24-19" fill="none" stroke="#0078D7" stroke-width="4"/><path d="m8 47 17-15M56 47 39 32" stroke="#60A5FA" stroke-width="3"/>'
      ;;
    office)
      artwork='<path d="M15 4h25l12 12v44H15z" fill="#FFFFFF" stroke="#0078D7" stroke-width="3"/><path d="M40 4v13h12" fill="#D9F0FF"/><rect x="23" y="26" width="25" height="24" rx="3" fill="#0078D7"/><path d="m28 32 6 13 4-9 4 9 4-13" fill="none" stroke="#FFFFFF" stroke-width="3"/>'
      ;;
    store)
      artwork='<path d="M10 24h44l-4 32H14z" fill="#0078D7"/><path d="M22 25v-7a10 10 0 0 1 20 0v7" fill="none" stroke="#60A5FA" stroke-width="5"/><path d="M21 34h22" stroke="#FFFFFF" stroke-width="3"/><path d="M26 41h12" stroke="#D9F0FF" stroke-width="3"/>'
      ;;
    bluetooth)
      artwork='<circle cx="32" cy="32" r="27" fill="#0078D7"/><path d="M31 8v48l17-14-17-10 17-10zM15 20l34 25M15 44l34-25" stroke="#FFFFFF" stroke-width="4" fill="none" stroke-linejoin="round"/>'
      ;;
    keyboard)
      artwork='<rect x="4" y="16" width="56" height="34" rx="5" fill="#AAB6C2" stroke="#526273" stroke-width="2"/><g fill="#FFFFFF"><rect x="9" y="21" width="6" height="5" rx="1"/><rect x="18" y="21" width="6" height="5" rx="1"/><rect x="27" y="21" width="6" height="5" rx="1"/><rect x="36" y="21" width="6" height="5" rx="1"/><rect x="45" y="21" width="9" height="5" rx="1"/><rect x="9" y="30" width="6" height="5" rx="1"/><rect x="18" y="30" width="6" height="5" rx="1"/><rect x="27" y="30" width="6" height="5" rx="1"/><rect x="36" y="30" width="6" height="5" rx="1"/><rect x="45" y="30" width="9" height="5" rx="1"/><rect x="9" y="39" width="10" height="5" rx="1"/><rect x="22" y="39" width="25" height="5" rx="1"/><rect x="50" y="39" width="5" height="5" rx="1"/></g>'
      ;;
    mouse)
      artwork='<path d="M32 5a18 18 0 0 0-18 18v18a18 18 0 0 0 36 0V23A18 18 0 0 0 32 5z" fill="#E8F4FB" stroke="#64748B" stroke-width="3"/><path d="M32 6v17M15 24h34" stroke="#0078D7" stroke-width="3"/><rect x="29" y="11" width="6" height="9" rx="3" fill="#0078D7"/>'
      ;;
    printer)
      artwork='<path d="M17 8h30v17H17z" fill="#D9F0FF" stroke="#64748B" stroke-width="2"/><rect x="6" y="23" width="52" height="24" rx="5" fill="#AAB6C2" stroke="#526273" stroke-width="2"/><path d="M17 38h30v20H17z" fill="#FFFFFF" stroke="#64748B" stroke-width="2"/><circle cx="48" cy="30" r="2" fill="#16A34A"/><path d="M22 44h20M22 50h20" stroke="#0078D7" stroke-width="2"/>'
      ;;
    camera)
      artwork='<rect x="5" y="17" width="54" height="38" rx="6" fill="#64748B"/><path d="M18 17 23 9h17l6 8" fill="#AAB6C2"/><circle cx="32" cy="36" r="14" fill="#D9F0FF" stroke="#1F2937" stroke-width="3"/><circle cx="32" cy="36" r="8" fill="#0078D7"/><circle cx="48" cy="24" r="3" fill="#60A5FA"/>'
      ;;
    battery)
      artwork='<rect x="9" y="17" width="45" height="31" rx="4" fill="#E8F4FB" stroke="#64748B" stroke-width="3"/><path d="M54 26h5v13h-5" fill="#64748B"/><rect x="14" y="22" width="29" height="21" rx="2" fill="#16A34A"/><path d="M30 23 23 34h7l-2 8 9-13h-7z" fill="#FFFFFF"/>'
      ;;
    wifi)
      artwork='<path d="M5 24a41 41 0 0 1 54 0M14 34a28 28 0 0 1 36 0M23 44a14 14 0 0 1 18 0" fill="none" stroke="#0078D7" stroke-width="6" stroke-linecap="round"/><circle cx="32" cy="54" r="5" fill="#0078D7"/>'
      ;;
    security)
      artwork='<path d="M32 5 55 14v16c0 14-9 23-23 29C18 53 9 44 9 30V14z" fill="#0078D7"/><path d="m19 32 9 9 18-21" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
      ;;
    update)
      artwork='<path d="M52 22A23 23 0 0 0 12 17l-5 7M7 12v12h12M12 42a23 23 0 0 0 40 5l5-7m0 12V40H45" fill="none" stroke="#0078D7" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/><path d="M25 25h14M25 33h14" stroke="#60A5FA" stroke-width="3"/>'
      ;;
    user)
      artwork='<circle cx="32" cy="21" r="13" fill="#60A5FA"/><path d="M8 58a24 24 0 0 1 48 0z" fill="#0078D7"/>'
      ;;
    warning)
      artwork='<path d="M32 5 61 56H3z" fill="#F4B400" stroke="#B7791F" stroke-width="2"/><path d="M32 21v17" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round"/><circle cx="32" cy="46" r="3" fill="#FFFFFF"/>'
      ;;
    power)
      artwork='<path d="M32 6v26" stroke="#0078D7" stroke-width="7" stroke-linecap="round"/><path d="M18 15a23 23 0 1 0 28 0" fill="none" stroke="#0078D7" stroke-width="6" stroke-linecap="round"/>'
      ;;
    *)
      artwork='<circle cx="32" cy="32" r="25" fill="#0078D7"/><path d="M32 17v30M17 32h30" stroke="#FFFFFF" stroke-width="5"/>'
      ;;
  esac
  [[ ! -L "$target" ]] || { warn "Skipping symbolic-link icon asset: $target"; return 0; }
  cat > "$target" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  $artwork
</svg>
EOF
}

write_windows10_icon_theme() {
  local root="$HOME/.local/share/icons/$WINDOWS10_ICON_THEME"
  local name kind group target

  if [[ -L "$root" || -L "$root/index.theme" || -L "$root/scalable" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 icon theme path: $root"
    return 0
  fi
  for group in actions apps categories devices mimetypes places status; do
    if [[ -L "$root/scalable/$group" ]]; then
      warn "Refusing to write icons through a symbolic-link directory: $root/scalable/$group"
      return 0
    fi
    install -d -m 0755 "$root/scalable/$group"
  done

  # This is the complete FLASH-authored Windows 10-style theme. It does not
  # inherit Adwaita, Kali, Numix or any distribution icon theme.
  cat > "$root/index.theme" <<'WINDOWS10ICONINDEX'
[Icon Theme]
Name=FLASH Windows 10 Light
Comment=FLASH-authored Windows 10 Metro-style system and application icons
Inherits=hicolor
Directories=scalable/actions,scalable/apps,scalable/categories,scalable/devices,scalable/mimetypes,scalable/places,scalable/status

[scalable/actions]
Context=Actions
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/apps]
Context=Applications
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/categories]
Context=Categories
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/devices]
Context=Devices
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/mimetypes]
Context=MimeTypes
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/places]
Context=Places
Size=64
Type=Scalable
MinSize=16
MaxSize=256

[scalable/status]
Context=Status
Size=64
Type=Scalable
MinSize=16
MaxSize=256
WINDOWS10ICONINDEX

  while IFS='|' read -r name kind group; do
    [[ -n "$name" && -n "$kind" && -n "$group" ]] || continue
    target="$root/scalable/$group/$name.svg"
    if [[ -L "$target" ]]; then
      warn "Skipping an existing symbolic-link icon alias: $target"
      continue
    fi
    write_windows10_svg_icon "$target" "$kind"
    [[ -f "$target" && ! -L "$target" ]] && chmod 0644 "$target"
  done <<'WINDOWS10ICONLIST'
start-here|start|apps
xfce4-whiskermenu|start|apps
org.xfce.panel.whiskermenu|start|apps
xfce4-panel-menu|start|apps
applicationsmenu|start|apps
start-menu|start|apps
system-file-manager|file-manager|apps
org.xfce.Thunar|file-manager|apps
thunar|file-manager|apps
utilities-system-monitor|taskmgr|apps
org.xfce.taskmanager|taskmgr|apps
xfce4-taskmanager|taskmgr|apps
utilities-terminal|terminal|apps
org.xfce.terminal|terminal|apps
xfce4-terminal|terminal|apps
preferences-system|settings|apps
org.xfce.settings.manager|settings|apps
systemsettings|settings|apps
org.kde.systemsettings|settings|apps
firefox|browser|apps
org.mozilla.firefox|browser|apps
chromium|browser|apps
google-chrome|browser|apps
microsoft-edge|browser|apps
accessories-calculator|calculator|apps
org.gnome.Calculator|calculator|apps
galculator|calculator|apps
mail-client|mail|apps
thunderbird|mail|apps
org.mozilla.thunderbird|mail|apps
org.gnome.Evince|pdf|apps
atril|pdf|apps
libreoffice-startcenter|office|apps
libreoffice-writer|office|apps
libreoffice-calc|office|apps
libreoffice-impress|office|apps
org.gnome.TextEditor|document|apps
mousepad|document|apps
org.xfce.mousepad|document|apps
org.gnome.Software|store|apps
pamac|store|apps
org.xfce.xfce4-screenshooter|image|apps
xfce4-screenshooter|image|apps
org.gnome.Screenshot|image|apps
vlc|video|apps
org.videolan.VLC|video|apps
rhythmbox|audio|apps
org.gnome.Lollypop|audio|apps
pavucontrol|audio|apps
blueman|bluetooth|apps
nm-connection-editor|network|apps
org.gnome.Settings|settings|apps
applications-system|settings|categories
applications-utilities|document|categories
applications-accessories|document|categories
applications-office|office|categories
applications-graphics|image|categories
applications-multimedia|video|categories
applications-internet|network|categories
applications-development|terminal|categories
applications-games|document|categories
applications-education|document|categories
applications-science|settings|categories
applications-network|network|categories
applications-other|document|categories
computer|computer|places
user-home|home|places
user-desktop|desktop|places
user-trash|trash|places
user-trash-full|trash|places
folder|folder|places
folder-open|folder-open|places
folder-home|folder|places
folder-documents|folder|places
folder-download|folder|places
folder-pictures|folder|places
folder-music|folder|places
folder-videos|folder|places
folder-templates|folder|places
folder-publicshare|folder|places
folder-saved-search|folder|places
folder-root|folder|places
folder-games|folder|places
folder-code|folder|places
folder-cloud|folder|places
folder-dropbox|folder|places
network-workgroup|network|places
network-server|network|places
drive-harddisk|drive|devices
drive-harddisk-system|drive|devices
drive-removable-media|usb|devices
drive-removable-media-usb|usb|devices
drive-optical|drive|devices
drive-multidisk|drive|devices
input-keyboard|keyboard|devices
input-mouse|mouse|devices
printer|printer|devices
camera-photo|camera|devices
camera-web|camera|devices
audio-headphones|audio|devices
audio-speakers|audio|devices
battery|battery|devices
phone|computer|devices
modem|network|devices
bluetooth|bluetooth|devices
application-pdf|pdf|mimetypes
application-x-pdf|pdf|mimetypes
package-x-generic|package|mimetypes
application-zip|package|mimetypes
application-x-compressed|package|mimetypes
application-x-tar|package|mimetypes
application-x-bzip|package|mimetypes
application-x-gzip|package|mimetypes
application-x-executable|package|mimetypes
application-x-sharedlib|package|mimetypes
application-json|document|mimetypes
application-xml|document|mimetypes
application-vnd.ms-excel|office|mimetypes
application-vnd.ms-powerpoint|office|mimetypes
application-vnd.openxmlformats-officedocument.wordprocessingml.document|office|mimetypes
text-x-generic|document|mimetypes
text-plain|document|mimetypes
text-html|browser|mimetypes
text-x-script|terminal|mimetypes
text-x-python|terminal|mimetypes
text-x-csrc|terminal|mimetypes
text-x-c++src|terminal|mimetypes
image-x-generic|image|mimetypes
image-png|image|mimetypes
image-jpeg|image|mimetypes
image-svg+xml|image|mimetypes
video-x-generic|video|mimetypes
video-mp4|video|mimetypes
audio-x-generic|audio|mimetypes
audio-mpeg|audio|mimetypes
font-x-generic|document|mimetypes
edit-copy|document|actions
edit-cut|document|actions
edit-paste|document|actions
edit-delete|trash|actions
edit-undo|document|actions
edit-redo|document|actions
view-refresh|update|actions
view-home|home|actions
go-home|home|actions
go-up|document|actions
go-down|document|actions
go-next|document|actions
go-previous|document|actions
document-open|document|actions
document-save|document|actions
document-save-as|document|actions
document-print|document|actions
folder-new|folder|actions
list-add|update|actions
list-remove|document|actions
zoom-in|update|actions
zoom-out|document|actions
system-shutdown|power|actions
system-reboot|update|actions
preferences-system|settings|actions
user-available|user|status
user-busy|user|status
user-offline|user|status
network-wireless|wifi|status
network-wired|network|status
network-offline|network|status
network-vpn|security|status
security-high|security|status
software-update-available|update|status
software-update-urgent|update|status
dialog-warning|warning|status
dialog-error|warning|status
dialog-information|document|status
battery-full|battery|status
battery-low|battery|status
battery-caution|battery|status
audio-volume-high|audio|status
audio-volume-medium|audio|status
audio-volume-low|audio|status
audio-volume-muted|audio|status
bluetooth-active|bluetooth|status
bluetooth-disabled|bluetooth|status
printer-warning|printer|status
flash-explorer|file-manager|apps
flash-task-manager|taskmgr|apps
flash-dwm|settings|apps
flash-media-player|video|apps
applications-multimedia|video|apps
flash-photo-viewer|image|apps
applications-graphics|image|apps
flash-windows10-media-player|video|apps
flash-windows10-photo-viewer|image|apps
kali-menu|security|apps
kali-linux|security|apps
xfce4-appfinder|settings|apps
xfce4-power-manager|battery|apps
org.xfce.xfce4-panel|settings|apps
burpsuite|security|apps
wireshark|network|apps
metasploit-framework|security|apps
nmap|network|apps
aircrack-ng|network|apps
ghidra|settings|apps
com.visualstudio.code|document|apps
com.discordapp.Discord|mail|apps
com.valvesoftware.Steam|store|apps
org.gnome.Nautilus|file-manager|apps
org.kde.dolphin|file-manager|apps
org.kde.konsole|terminal|apps
org.gnome.Console|terminal|apps
org.gnome.Terminal|terminal|apps
org.gnome.Tweaks|settings|apps
xfce4-clipman|document|apps
xfce4-notes|document|apps
xfce4-dict|document|apps
xfce4-mouse-settings|settings|apps
xfce4-display-settings|settings|apps
xfce4-keyboard-settings|settings|apps
xfce4-session|settings|apps
gparted|drive|apps
gnome-disks|drive|apps
org.gnome.DiskUtility|drive|apps
org.gnome.NmConnectionEditor|network|apps
org.gnome.SystemMonitor|taskmgr|apps
org.gnome.baobab|drive|apps
org.gnome.Calendar|document|apps
org.gnome.Characters|document|apps
org.gnome.Contacts|user|apps
org.gnome.Logs|document|apps
org.gnome.Usage|taskmgr|apps
org.gnome.Weather|wifi|apps
org.gnome.Maps|network|apps
org.gnome.font-viewer|document|apps
org.gnome.SimpleScan|image|apps
org.gnome.Loupe|image|apps
org.gnome.Papers|pdf|apps
org.gnome.FileRoller|package|apps
org.gnome.Extensions|settings|apps
org.keepassxc.KeePassXC|security|apps
org.signal.Signal|mail|apps
com.slack.Slack|mail|apps
com.spotify.Client|audio|apps
com.obsproject.Studio|video|apps
org.kde.kdenlive|video|apps
org.gimp.GIMP|image|apps
org.inkscape.Inkscape|image|apps
org.blender.Blender|image|apps
org.audacityteam.Audacity|audio|apps
org.telegram.desktop|mail|apps
org.remmina.Remmina|network|apps
org.filezillaproject.Filezilla|network|apps
org.qbittorrent.qBittorrent|network|apps
org.gnome.Boxes|computer|apps
org.virt_manager.virt-manager|computer|apps
org.wireshark.Wireshark|network|apps
org.kali.menu|security|apps
org.kali.kaliundercover|security|apps
torbrowser|browser|apps
zen-browser|browser|apps
brave-browser|browser|apps
vivaldi|browser|apps
opera|browser|apps
google-chrome-stable|browser|apps
microsoft-edge-stable|browser|apps
org.gnome.ControlCenter|settings|apps
application-x-kali-linux|security|mimetypes
application-x-iso9660-image|drive|mimetypes
application-x-rar|package|mimetypes
application-x-7z-compressed|package|mimetypes
application-x-deb|package|mimetypes
application-x-rpm|package|mimetypes
application-x-shellscript|terminal|mimetypes
text-x-shellscript|terminal|mimetypes
text-x-markdown|document|mimetypes
text-markdown|document|mimetypes
application-x-yaml|document|mimetypes
application-yaml|document|mimetypes
application-toml|document|mimetypes
application-x-sql|document|mimetypes
application-x-httpd-php|document|mimetypes
application-x-perl|terminal|mimetypes
application-x-ruby|terminal|mimetypes
application-x-java|terminal|mimetypes
application-x-sh|terminal|mimetypes
image-webp|image|mimetypes
image-avif|image|mimetypes
image-tiff|image|mimetypes
image-gif|image|mimetypes
image-bmp|image|mimetypes
video-x-matroska|video|mimetypes
video-x-msvideo|video|mimetypes
video-webm|video|mimetypes
video-quicktime|video|mimetypes
audio-flac|audio|mimetypes
audio-x-wav|audio|mimetypes
audio-ogg|audio|mimetypes
font-ttf|document|mimetypes
font-otf|document|mimetypes
application-epub+zip|document|mimetypes
application-x-ms-dos-executable|package|mimetypes
drive-removable-media-sd|usb|devices
computer-laptop|computer|devices
computer-desktop|computer|devices
computer-server|computer|devices
input-tablet|keyboard|devices
input-gaming|keyboard|devices
input-joystick|keyboard|devices
audio-card|audio|devices
media-flash|usb|devices
media-optical|drive|devices
network-wireless-hotspot|wifi|devices
network-cellular-5g|wifi|status
network-cellular-4g|wifi|status
network-cellular-3g|wifi|status
network-cellular-connected|wifi|status
network-cellular-disconnected|network|status
network-transmit-receive|network|status
network-vpn-acquiring|security|status
network-vpn-no-route|security|status
security-medium|security|status
security-low|security|status
changes-allow|security|status
changes-prevent|security|status
system-software-update|update|status
system-suspend|power|status
system-lock-screen|security|actions
system-log-out|power|actions
system-run|terminal|actions
edit-select-all|document|actions
edit-find|document|actions
edit-find-replace|document|actions
edit-clear|document|actions
edit-paste-special|document|actions
media-playback-start|video|actions
media-playback-stop|video|actions
media-playback-pause|video|actions
media-playback-next|video|actions
media-playback-previous|video|actions
media-seek-forward|video|actions
media-seek-backward|video|actions
media-record|video|actions
media-eject|drive|actions
view-list-details|document|actions
view-grid|document|actions
view-list-icons|document|actions
view-sort-ascending|document|actions
view-sort-descending|document|actions
document-properties|document|actions
document-revert|document|actions
document-send|mail|actions
document-open-recent|document|actions
folder-remote|network|places
folder-downloads|folder|places
folder-desktop|folder|places
folder-network|network|places
drive-harddisk-usb|usb|devices
drive-removable-media-floppy|drive|devices
media-removable|usb|devices
media-optical-bd|drive|devices
media-optical-dvd|drive|devices
media-optical-cd|drive|devices
printer-network|printer|devices
scanner|image|devices
camera-video|camera|devices
phone-android|computer|devices
emblem-default|security|status
emblem-important|warning|status
emblem-synchronizing|update|status
emblem-shared|network|status
emblem-readonly|security|status
emblem-symbolic-link|document|status
emblem-favorite|update|status
emblem-photos|image|status
emblem-documents|document|status
emblem-downloads|folder|status
emblem-mail|mail|status
emblem-system|settings|status
WINDOWS10ICONLIST

  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$root" >/dev/null 2>&1 ||
      warn "The Windows 10 icon theme was written, but GTK's icon cache could not be refreshed."
  fi
  info "FLASH Windows 10 Metro-style system icon theme installed at $root."
}

find_windows_media_dir() {
  local candidate resolved
  if [[ -n "${FLASH_WINDOWS_MEDIA_DIR:-}" ]]; then
    [[ -d "$FLASH_WINDOWS_MEDIA_DIR" ]] || return 1
    resolved="$(readlink -f "$FLASH_WINDOWS_MEDIA_DIR" 2>/dev/null || true)"
    [[ -n "$resolved" && -d "$resolved" ]] || return 1
    printf '%s\n' "$resolved"
    return 0
  fi

  for candidate in \
    "$HOME/Windows/Media" "$HOME/windows/Media" \
    /mnt/Windows/Media /mnt/windows/Windows/Media \
    /media/"${USER:-$(id -un)}"/Windows/Media \
    /run/media/"${USER:-$(id -un)}"/Windows/Media \
    /media/*/Windows/Media /media/*/*/Windows/Media \
    /run/media/*/Windows/Media /run/media/*/*/Windows/Media \
    /mnt/*/Windows/Media /mnt/*/*/Windows/Media; do
    [[ -d "$candidate" ]] || continue
    resolved="$(readlink -f "$candidate" 2>/dev/null || true)"
    [[ -n "$resolved" && -d "$resolved" ]] || continue
    printf '%s\n' "$resolved"
    return 0
  done
  return 1
}

windows_wave_is_valid() {
  local file="$1" size riff wave
  [[ -f "$file" && ! -L "$file" ]] || return 1
  size="$(stat -c '%s' -- "$file" 2>/dev/null)" || return 1
  [[ "$size" =~ ^[0-9]+$ ]] || return 1
  (( size > 44 && size <= 20971520 )) || return 1
  riff="$(head -c 4 -- "$file" 2>/dev/null)" || return 1
  wave="$(dd if="$file" bs=1 skip=8 count=4 status=none 2>/dev/null)" || return 1
  [[ "$riff" == "RIFF" && "$wave" == "WAVE" ]]
}

install_windows10_sound_generator() {
  local destination="$WINDOWS10_SOUND_GENERATOR"
  local app_dir temporary source staged
  app_dir="$(dirname "$destination")"

  if [[ -L "$HOME/.local/lib" || -L "$app_dir" || -L "$destination" ]]; then
    warn "Refusing to install the Windows 10 sound generator through a symbolic-link path: $destination"
    return 1
  fi
  if [[ -f "$destination" ]] &&
     grep -Fqx '# FLASH_WINDOWS10_ORIGINAL_SOUND_GENERATOR_V1' "$destination" &&
     grep -Fqx 'GENERATOR_VERSION = 2' "$destination"; then
    return 0
  fi
  if [[ -e "$destination" ]] &&
     ! grep -Fqx '# FLASH_WINDOWS10_ORIGINAL_SOUND_GENERATOR_V1' "$destination"; then
    warn "Refusing to replace an unowned sound generator: $destination"
    return 1
  fi

  temporary="$(mktemp -d "${TMPDIR:-/tmp}/flash-win10-sounds.XXXXXX")" || {
    warn "Could not create a temporary Windows 10 sound generator directory."
    return 1
  }
  source="$temporary/generate_flash_windows10_sounds.py"
  if ! download_flash_repo_file "assets/generate_flash_windows10_sounds.py" "$WINDOWS10_SOUND_GENERATOR_SOURCE_COMMIT" "$source"; then
    warn "Could not download the original FLASH Windows 10 sound generator."
    rm -rf -- "$temporary"
    return 1
  fi
  if ! grep -Fqx '# FLASH_WINDOWS10_ORIGINAL_SOUND_GENERATOR_V1' "$source" ||
     ! grep -Fqx 'GENERATOR_VERSION = 2' "$source" ||
     ! python3 -m py_compile "$source"; then
    warn "The downloaded Windows 10 sound generator failed identity or Python syntax validation."
    rm -rf -- "$temporary"
    return 1
  fi

  install -d -m 0755 "$app_dir"
  staged="$destination.flash-new.$"
  if [[ -e "$staged" || -L "$staged" ]]; then
    warn "Temporary sound generator destination already exists: $staged"
    rm -rf -- "$temporary"
    return 1
  fi
  if ! install -m 0755 "$source" "$staged" || ! mv -f -- "$staged" "$destination"; then
    warn "Could not install the validated Windows 10 sound generator."
    rm -f -- "$staged"
    rm -rf -- "$temporary"
    return 1
  fi
  rm -rf -- "$temporary"
  info "Installed original FLASH Windows 10 event sound generator at $destination."
}

write_windows10_sound_theme() {
  local root="$WINDOWS10_SOUND_THEME_DIR"
  local generator="$WINDOWS10_SOUND_GENERATOR"
  local media="" source_name event source_file imported=0
  if [[ -L "$root" || -L "$root/stereo" || -L "$root/index.theme" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 sound-theme path: $root"
    return 0
  fi
  install -d -m 0755 "$root/stereo"
  cat > "$root/index.theme" <<'WINDOWS10SOUNDTHEME'
[Sound Theme]
Name=FLASH Windows 10
Comment=Original FLASH event sounds with optional local Windows sound imports
Inherits=freedesktop
Directories=stereo

[stereo]
OutputProfile=stereo
WINDOWS10SOUNDTHEME

  # Generate original event sounds for fresh installs. Existing WAVs are
  # preserved so a user's imported Microsoft sound files remain intact.
  if install_windows10_sound_generator; then
    python3 "$generator" --output-dir "$root/stereo" ||
      warn "The original FLASH sound generator failed; existing sound files and freedesktop fallbacks remain available."
  else
    warn "The Windows 10 sound generator is unavailable; existing sound files and freedesktop fallback remain available."
  fi
  if [[ -f "$root/stereo/desktop-login.wav" ]]; then
    info "Windows 10 startup sound asset is ready: desktop-login.wav"
  else
    warn "The Windows 10 startup sound asset is not available in the active sound theme."
  fi

  if media="$(find_windows_media_dir 2>/dev/null)"; then
    info "Importing original Windows WAV event sounds from: $media"
    while IFS='|' read -r source_name event; do
      [[ -n "$source_name" && -n "$event" ]] || continue
      source_file="$(find "$media" -maxdepth 1 -type f -iname "$source_name" -print -quit 2>/dev/null || true)"
      [[ -n "$source_file" ]] || continue
      if ! windows_wave_is_valid "$source_file"; then
        warn "Skipping an invalid or oversized Windows WAV file: ${source_file##*/}"
        continue
      fi
      install -m 0644 "$source_file" "$root/stereo/$event.wav" || {
        warn "Could not import Windows sound event '$event'."
        continue
      }
      imported=$((imported + 1))
    done <<'WINDOWS10SOUNDMAP'
Windows Logon.wav|desktop-login
Windows Logon.wav|system-bootup
Windows Logon.wav|system-ready
Windows Logoff.wav|desktop-logout
Windows Shutdown.wav|system-shutdown
Windows Navigation Start.wav|button-pressed
Windows Navigation Start.wav|window-inactive-click
Windows Error.wav|dialog-error
Windows Critical Stop.wav|dialog-error
Windows Exclamation.wav|dialog-warning
Windows Notify System Generic.wav|dialog-information
Windows Notify System Generic.wav|message-new-instant
Windows Notify Email.wav|message-new-email
Windows Notify Calendar.wav|message-new-instant
Windows Notify Messaging.wav|message-new-instant
Windows User Account Control.wav|dialog-question
Windows Recycle.wav|trash-empty
Windows Recycle.wav|file-trash
Windows Hardware Insert.wav|device-added
Windows Hardware Remove.wav|device-removed
Windows Ding.wav|bell-window-system
Windows Pop-up Blocked.wav|dialog-warning
Windows Print complete.wav|complete-copy
WINDOWS10SOUNDMAP

    # Preserve every remaining valid Windows Media WAV under a stable event
    # name derived from its filename. These are available to libcanberra even
    # when no standard desktop event maps to that specific sound.
    local all_wav slug
    while IFS= read -r -d '' all_wav; do
      if ! windows_wave_is_valid "$all_wav"; then
        warn "Skipping an invalid or oversized Windows WAV file: ${all_wav##*/}"
        continue
      fi
      slug="${all_wav##*/}"
      slug="${slug%.*}"
      slug="$(printf '%s' "$slug" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g')"
      [[ -n "$slug" ]] || continue
      if [[ ! -e "$root/stereo/$slug.wav" && ! -L "$root/stereo/$slug.wav" ]]; then
        install -m 0644 "$all_wav" "$root/stereo/$slug.wav" || {
          warn "Could not import Windows sound asset '${all_wav##*/}'."
          continue
        }
        imported=$((imported + 1))
      fi
    done < <(find "$media" -maxdepth 1 -type f -iname '*.wav' -print0 2>/dev/null)

    cat > "$root/IMPORTED-SOUNDS.txt" <<EOF
FLASH Windows 10 sound import
Source: $media
Imported from the locally mounted Windows Media folder.
These original Microsoft WAV files are user-local copies and are not distributed in the FLASH repository.
Theme: FLASH-authored Windows 10 Light icon and sound profile
EOF
    chmod 0644 "$root/IMPORTED-SOUNDS.txt"
    info "Imported $imported Windows sound-event files/aliases."
  else
    info "Original FLASH-generated Windows 10-inspired WAV events are active; no Microsoft sound files were bundled or downloaded."
    info "To import authentic WAVs from your own Windows installation, mount its Windows/Media folder or set FLASH_WINDOWS_MEDIA_DIR=/path/to/Windows/Media and reapply the profile."
  fi
}

write_windows10_thunar_sound_module() {
  local temporary source output destination session_file session_tmp module_list
  destination="$THUNAR_SOUND_MODULE"
  if [[ -L "$destination" || -L "$(dirname "$destination")" ]]; then
    warn "Refusing to install the Thunar sound module through a symbolic-link path."
    return 0
  fi
  if [[ -f "$destination" ]] &&
     grep -aFq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V2' "$destination" 2>/dev/null &&
     [[ -f "$HOME/.xsessionrc" ]] &&
     grep -Fq 'FLASH_WINDOWS10_GTK_PATH' "$HOME/.xsessionrc" 2>/dev/null; then
    module_list="$(xfconf-query -c xsettings -p /Gtk/Modules 2>/dev/null || true)"
    case ":$module_list:" in
      *":flash-thunar-sound:"*)
        info "Thunar navigation sound module is already installed and registered."
        return 0
        ;;
    esac
  fi

  if ! command -v cc >/dev/null 2>&1 ||
     ! command -v pkg-config >/dev/null 2>&1 ||
     ! pkg-config --exists gtk+-3.0 libcanberra; then
    warn "GTK 3/libcanberra development files are unavailable; Thunar navigation sounds remain disabled."
    return 0
  fi

  temporary="$(mktemp -d "${TMPDIR:-/tmp}/flash-thunar-sound.XXXXXX")" || {
    warn "Could not create a temporary Thunar sound-module build directory."
    return 0
  }
  source="$temporary/flash_thunar_sound.c"
  output="$temporary/libflash-thunar-sound.so"

  if ! download_flash_repo_file "assets/flash_thunar_sound.c" "$THUNAR_SOUND_MODULE_SOURCE_COMMIT" "$source"; then
    warn "Could not download the FLASH Thunar sound module source. Authenticate to the private repository with gh auth login or GH_TOKEN."
    rm -rf -- "$temporary"
    return 0
  fi

  grep -Fq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V2' "$source" || {
    warn "Downloaded Thunar sound source failed its FLASH identity check."
    rm -rf -- "$temporary"
    return 0
  }

  cc -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared \
    $(pkg-config --cflags gtk+-3.0 libcanberra) \
    "$source" -o "$output" \
    $(pkg-config --libs gtk+-3.0 libcanberra) || {
      warn "Could not compile the Thunar navigation sound module."
      rm -rf -- "$temporary"
      return 0
    }

  if ! command -v nm >/dev/null 2>&1; then
    warn "binutils/nm is unavailable; cannot verify the GTK module entry point."
    rm -rf -- "$temporary"
    return 0
  fi
  if ! nm -D "$output" 2>/dev/null | grep -Eq '[[:space:]]gtk_module_init$'; then
    warn "The compiled Thunar sound module does not export gtk_module_init."
    rm -rf -- "$temporary"
    return 0
  fi

  if [[ -e "$destination" ]] &&
     ! grep -aEq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V[12]' "$destination" 2>/dev/null; then
    warn "Refusing to replace an unowned GTK module at $destination."
    rm -rf -- "$temporary"
    return 0
  fi

  install -d -m 0755 "$(dirname "$destination")"
  install -m 0755 "$output" "$destination" || {
    warn "Could not install the compiled Thunar sound module."
    rm -rf -- "$temporary"
    return 0
  }
  rm -rf -- "$temporary"

  # Xsession reads this per-user file before starting the desktop. GTK_PATH
  # points at ~/.local/lib, where GTK 3 resolves gtk-3.0/modules/*.so.
  session_file="$HOME/.xsessionrc"
  if [[ -L "$session_file" ]]; then
    warn "Refusing to edit a symbolic-link ~/.xsessionrc; set GTK_PATH manually to enable the Thunar module."
  elif ! grep -Fq 'FLASH_WINDOWS10_GTK_PATH' "$session_file" 2>/dev/null; then
    session_tmp="$(mktemp "${session_file}.flash.XXXXXX")" || {
      warn "Could not stage ~/.xsessionrc for GTK module discovery."
      return 0
    }
    [[ ! -f "$session_file" ]] || cat "$session_file" > "$session_tmp"
    cat >> "$session_tmp" <<'WINDOWS10GTKPATH'
# FLASH_WINDOWS10_GTK_PATH
export GTK_PATH="${HOME}/.local/lib${GTK_PATH:+:${GTK_PATH}}"
WINDOWS10GTKPATH
    chmod 0644 "$session_tmp"
    mv -f -- "$session_tmp" "$session_file" || {
      rm -f -- "$session_tmp"
      warn "Could not enable GTK module discovery through ~/.xsessionrc."
      return 0
    }
  fi

  module_list="$(xfconf-query -c xsettings -p /Gtk/Modules 2>/dev/null || true)"
  case ":$module_list:" in
    *":flash-thunar-sound:"*) ;;
    *)
      if [[ -n "$module_list" ]]; then
        xfconf_set xsettings /Gtk/Modules "${module_list}:flash-thunar-sound" string ||
          warn "Could not register the Thunar navigation sound module in Xfconf."
      else
        xfconf_set xsettings /Gtk/Modules "flash-thunar-sound" string ||
          warn "Could not register the Thunar navigation sound module in Xfconf."
      fi
      ;;
  esac
  info "Installed the Thunar GTK 3 navigation sound hook; it reacts only inside Thunar."
}

thunar_has_event_sound_support() {
  local binary version library
  binary="$(command -v thunar 2>/dev/null || true)"
  [[ -n "$binary" && -x "$binary" ]] || return 1
  version="$(thunar --version 2>/dev/null | awk '/^Thunar / { print $2; exit }')"
  [[ -n "$version" ]] || return 1
  command -v dpkg >/dev/null 2>&1 || return 1
  dpkg --compare-versions "$version" ge "4.21.6" || return 1
  while IFS= read -r library; do
    [[ -f "$library" ]] || continue
    ldd "$library" 2>/dev/null | grep -q 'libcanberra' && return 0
  done < <(ldd "$binary" 2>/dev/null | awk '/libthunar[^ ]* =>/ && $3 ~ /^\\// { print $3 }')
  return 1
}

apply_windows10_sound_settings() {
  command -v xfconf-query >/dev/null 2>&1 || {
    warn "Xfconf is unavailable; Windows 10 sound-theme settings were written but not selected."
    return 0
  }
  xfconf_set xsettings /Net/EnableEventSounds true bool ||
    warn "Could not enable Xfce event sounds."
  xfconf_set xsettings /Net/EnableInputFeedbackSounds true bool ||
    warn "Could not enable Xfce input-feedback sounds."
  xfconf_set xsettings /Net/SoundThemeName "$WINDOWS10_SOUND_THEME" string ||
    warn "Could not select the FLASH Windows 10 sound theme."

  local modules
  modules="$(xfconf-query -c xsettings -p /Gtk/Modules 2>/dev/null || true)"
  case ":$modules:" in
    *":canberra-gtk-module:"*) ;;
    *)
      if [[ -n "$modules" ]]; then
        xfconf_set xsettings /Gtk/Modules "${modules}:canberra-gtk-module" string ||
          warn "Could not append the libcanberra GTK module without replacing existing modules."
      else
        xfconf_set xsettings /Gtk/Modules "canberra-gtk-module" string ||
          warn "Could not enable the libcanberra GTK module."
      fi
      ;;
  esac

  if [[ -f "$WINDOWS10_SOUND_THEME_DIR/stereo/desktop-login.wav" ]] &&
     command -v canberra-gtk-play >/dev/null 2>&1; then
    install -d -m 0755 "$AUTOSTART_DIR"
    if [[ ! -L "$WINDOWS10_STARTUP_SOUND_AUTOSTART" ]]; then
      cat > "$WINDOWS10_STARTUP_SOUND_AUTOSTART" <<'WINDOWS10STARTUPSOUND'
[Desktop Entry]
Type=Application
Name=Windows 10 Startup Sound
Comment=Play the FLASH Windows 10 startup sound after the desktop session starts
Exec=/usr/bin/canberra-gtk-play -i desktop-login
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=2
NoDisplay=true
WINDOWS10STARTUPSOUND
      chmod 0644 "$WINDOWS10_STARTUP_SOUND_AUTOSTART"
      info "Windows 10 startup sound is enabled at graphical login."
    else
      warn "Refusing to replace a symbolic-link startup sound autostart entry."
    fi
  else
    warn "A startup WAV or canberra-gtk-play is unavailable; no Windows 10 startup autostart was created."
  fi

  if thunar_has_event_sound_support; then
    info "Thunar has native libcanberra file-operation/trash event support; the FLASH GTK module also provides file-list and folder-activation click sounds."
  else
    info "The installed Thunar lacks native libcanberra file-operation sounds; the FLASH GTK module supplies file-list navigation clicks independently."
  fi
}

write_windows10_cursor_theme() {
  local root="$HOME/.local/share/icons/$WINDOWS10_CURSOR_THEME"
  local cursor_dir="$root/cursors"
  local env_dir="$HOME/.config/environment.d"
  local env_file="$env_dir/90-flash-windows10-cursor.conf"
  local xrdb_tmp download_dir archive source_root cursor_count item resolved
  local cursor_pack_ready=0

  # Do not follow user-controlled symlinks while writing theme or session files.
  if [[ -L "$root" || -L "$root/index.theme" || -L "$cursor_dir" ||
        -L "$root/THIRD_PARTY_LICENSE" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 cursor theme path: $root"
    return 0
  fi
  if [[ -L "$env_dir" || -L "$env_file" ]]; then
    warn "Refusing to overwrite a symbolic-link cursor environment path: $env_file"
    return 0
  fi

  install -d -m 0700 "$root" "$cursor_dir" "$env_dir"

  # Prefer the real Win10OS Xcursor pack, pinned to an immutable upstream
  # commit. The precompiled assets avoid build dependencies such as librsvg
  # and xcursorgen and work with Xcursor on X11 and supported Wayland sessions.
  if [[ -s "$cursor_dir/default" && -e "$cursor_dir/left_ptr" &&
        -e "$cursor_dir/text" && -e "$cursor_dir/watch" &&
        -e "$cursor_dir/hand2" && -e "$cursor_dir/bottom_right_corner" ]]; then
    cursor_count="$(find "$cursor_dir" -mindepth 1 -maxdepth 1 \( -type f -o -type l \) -print | wc -l | tr -d '[:space:]')"
    [[ "$cursor_count" =~ ^[0-9]+$ ]] && (( cursor_count >= 80 )) && cursor_pack_ready=1
  fi

  if (( ! cursor_pack_ready )) && command -v tar >/dev/null 2>&1 &&
     { command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1; }; then
    download_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-win10-cursors.XXXXXX")" || download_dir=""
    if [[ -n "$download_dir" ]]; then
      archive="$download_dir/win10os-cursors.tar.gz"
      source_root="$download_dir/source"
      install -d -m 0700 "$source_root"
      if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 2 --connect-timeout 10 --max-time 120 \
          --proto '=https' --tlsv1.2 "$WINDOWS10_CURSOR_SOURCE_URL" -o "$archive" >/dev/null 2>&1 || true
      else
        wget --https-only --tries=2 --timeout=45 -O "$archive" "$WINDOWS10_CURSOR_SOURCE_URL" >/dev/null 2>&1 || true
      fi

      if [[ -s "$archive" ]] &&
         tar -xzf "$archive" -C "$source_root" --strip-components=1 >/dev/null 2>&1 &&
         [[ -s "$source_root/LICENSE" && -s "$source_root/dist/cursors/default" &&
            -e "$source_root/dist/cursors/left_ptr" &&
            -e "$source_root/dist/cursors/text" &&
            -e "$source_root/dist/cursors/watch" &&
            -e "$source_root/dist/cursors/hand2" &&
            -e "$source_root/dist/cursors/bottom_right_corner" ]]; then
        cursor_count="$(find "$source_root/dist/cursors" -mindepth 1 -maxdepth 1 \( -type f -o -type l \) -print | wc -l | tr -d '[:space:]')"
        if [[ "$cursor_count" =~ ^[0-9]+$ ]] && (( cursor_count >= 80 )); then
          # Refuse archive symlinks that resolve outside the cursor directory.
          cursor_pack_ready=1
          while IFS= read -r -d '' item; do
            resolved="$(realpath -m -- "$item" 2>/dev/null || true)"
            case "$resolved" in
              "$source_root/dist/cursors/"*) ;;
              *) cursor_pack_ready=0; break ;;
            esac
          done < <(find "$source_root/dist/cursors" -mindepth 1 -maxdepth 1 -type l -print0)

          if (( cursor_pack_ready )); then
            rm -rf -- "$cursor_dir"
            install -d -m 0755 "$cursor_dir"
            cp -a -- "$source_root/dist/cursors/." "$cursor_dir/"
            cp -- "$source_root/LICENSE" "$root/THIRD_PARTY_LICENSE"
            chmod 0644 "$root/THIRD_PARTY_LICENSE"
            info "Installed the pinned Win10OS cursor pack ($cursor_count cursor names, upstream commit $WINDOWS10_CURSOR_SOURCE_COMMIT)."
          fi
        fi
      fi
      rm -rf -- "$download_dir"
    fi
  fi

  if [[ -s "$cursor_dir/default" && -e "$cursor_dir/left_ptr" &&
        -e "$cursor_dir/text" && -e "$cursor_dir/watch" &&
        -e "$cursor_dir/hand2" && -e "$cursor_dir/bottom_right_corner" ]]; then
    cursor_count="$(find "$cursor_dir" -mindepth 1 -maxdepth 1 \( -type f -o -type l \) -print | wc -l | tr -d '[:space:]')"
    [[ "$cursor_count" =~ ^[0-9]+$ ]] && (( cursor_count >= 80 )) && cursor_pack_ready=1
  fi

  if (( cursor_pack_ready )); then
    cat > "$root/index.theme" <<'WINDOWS10CURSORS'
[Icon Theme]
Name=FLASH Windows 10 Cursors
Comment=Win10OS Cursors by yeyushengfan258; GPL-3.0; pinned upstream cursor artwork
Inherits=Adwaita
WINDOWS10CURSORS
    chmod 0644 "$root/index.theme"
  else
    cat > "$root/index.theme" <<'WINDOWS10CURSORS'
[Icon Theme]
Name=FLASH Windows 10 Cursors
Comment=Offline fallback using installed white-pointer assets; Win10OS pack download unavailable
Inherits=DMZ-White,Adwaita
WINDOWS10CURSORS
    chmod 0644 "$root/index.theme"
    warn "The actual Windows 10 cursor pack could not be downloaded; using the installed DMZ-White/Adwaita pointer fallback."
  fi

  cat > "$env_file" <<EOF
XCURSOR_THEME=$WINDOWS10_CURSOR_THEME
XCURSOR_SIZE=$WINDOWS10_CURSOR_SIZE
EOF
  chmod 0644 "$env_file"

  if [[ -L "$HOME/.Xresources" ]]; then
    warn "The existing .Xresources is a symbolic link; cursor settings remain in environment.d and Xfconf."
  else
    xrdb_tmp="$(mktemp "$HOME/.Xresources.flash-XXXXXX")" || die "Could not create Xresources cursor settings."
    cat > "$xrdb_tmp" <<EOF
Xcursor.theme: $WINDOWS10_CURSOR_THEME
Xcursor.size: $WINDOWS10_CURSOR_SIZE
EOF
    merge_managed_block "$HOME/.Xresources" "$xrdb_tmp" "! FLASH_WINDOWS10_CURSOR_BEGIN" "! FLASH_WINDOWS10_CURSOR_END"
    if command -v xrdb >/dev/null 2>&1; then
      printf 'Xcursor.theme: %s\nXcursor.size: %s\n' "$WINDOWS10_CURSOR_THEME" "$WINDOWS10_CURSOR_SIZE" |
        xrdb -merge - >/dev/null 2>&1 ||
          warn "Xresources cursor preferences were saved but could not be loaded into this X11 session."
    fi
  fi

  export XCURSOR_THEME="$WINDOWS10_CURSOR_THEME"
  export XCURSOR_SIZE="$WINDOWS10_CURSOR_SIZE"
  if (( cursor_pack_ready )); then
    info "Windows 10 cursor artwork is active (theme=$WINDOWS10_CURSOR_THEME, size=$WINDOWS10_CURSOR_SIZE)."
  else
    info "Windows-style cursor fallback is active (theme=$WINDOWS10_CURSOR_THEME, size=$WINDOWS10_CURSOR_SIZE)."
  fi
}

write_windows10_desktop_identity() {
  local desktop_dir desktop_target applications desktop_id system_root system_file explorer_exec
  desktop_dir="$(windows10_desktop_dir)"
  explorer_exec="$(desktop_exec_escape "$HOME/.local/bin/flash-explorer")"
  if [[ -L "$desktop_dir" ]]; then
    warn "Refusing to write Windows desktop shortcuts through a symbolic-link Desktop directory: $desktop_dir"
    return 0
  fi
  install -d -m 0755 "$desktop_dir"

  desktop_target="$desktop_dir/This PC.desktop"
  write_managed_desktop_entry "$desktop_target" "$WINDOWS10_DESKTOP_IDENTITY_MARKER" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=This PC
Comment=Browse computer drives and mounted locations
Exec=$explorer_exec /
Icon=computer
Terminal=false
Categories=System;
X-FLASH-Owned=$WINDOWS10_DESKTOP_IDENTITY_MARKER
EOF

  desktop_target="$desktop_dir/Recycle Bin.desktop"
  write_managed_desktop_entry "$desktop_target" "$WINDOWS10_DESKTOP_IDENTITY_MARKER" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Recycle Bin
Comment=Open deleted files and restore or permanently remove them
Exec=thunar trash:///
Icon=user-trash
Terminal=false
Categories=System;FileManager;
X-FLASH-Owned=$WINDOWS10_DESKTOP_IDENTITY_MARKER
EOF

  # Mask only Kali Undercover's appearance switch in the user XDG overlay.
  # System package files and the useful Kali tools remain untouched.
  applications="$HOME/.local/share/applications"
  for desktop_id in kali-undercover.desktop org.kali.kaliundercover.desktop; do
    system_file=""
    for system_root in /usr/share/applications /usr/local/share/applications /usr/share/kali-menu/applications; do
      if [[ -f "$system_root/$desktop_id" ]]; then
        system_file="$system_root/$desktop_id"
        break
      fi
    done
    [[ -n "$system_file" ]] || continue
    desktop_target="$applications/$desktop_id"
    write_managed_desktop_entry "$desktop_target" "$WINDOWS10_DESKTOP_IDENTITY_MARKER" <<EOF
[Desktop Entry]
Type=Application
Name=Kali Undercover (hidden by FLASH Windows 10 profile)
Hidden=true
NoDisplay=true
X-FLASH-Owned=$WINDOWS10_DESKTOP_IDENTITY_MARKER
EOF
    info "Hid the Kali Undercover appearance toggle from the user application menu."
  done
}

apply_xfce_desktop_icons() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  xfconf_set xfce4-desktop /desktop-icons/style 2 int || warn "Could not enable Xfce desktop icons."
  xfconf_set xfce4-desktop /desktop-icons/icon-size 48 uint || warn "Could not set Windows 10 desktop icon size."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-home false bool || warn "Could not hide the Linux Home desktop icon."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-filesystem false bool || warn "Could not hide the Linux filesystem desktop icon."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-trash false bool || warn "Could not hide the Linux Trash desktop icon."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-fixed true bool || warn "Could not show fixed drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-removable true bool || warn "Could not show removable drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-network-removable true bool || warn "Could not show network locations on the desktop."
  write_windows10_desktop_identity
}


# Older Whisker versions use a root-level key/value RC file instead of Xfconf.
# This writer updates root keys only and preserves every other setting/section.
set_whiskermenu_rc_value() {
  local file="$1" key="$2" value="$3" temporary
  [[ -f "$file" && ! -L "$file" ]] || return 1
  temporary="$(mktemp "${file}.flash-XXXXXX")" || return 1
  awk -v key="$key" -v value="$value" '
    BEGIN { root=1; found=0 }
    /^\[[^]]+\]$/ {
      if (root && !found) { print key "=" value; found=1 }
      root=0
    }
    root && index($0, key "=") == 1 {
      if (!found) print key "=" value
      found=1
      next
    }
    { print }
    END {
      if (root && !found) print key "=" value
    }
  ' "$file" > "$temporary" || { rm -f -- "$temporary"; return 1; }
  chmod 0600 "$temporary"
  mv -f -- "$temporary" "$file"
}

apply_windows10_whiskermenu_xfconf() {
  local root="$1"
  xfconf_set xfce4-panel "$root/button-icon" "start-here" string || return 1
  xfconf_set xfce4-panel "$root/button-title" "Start" string || return 1
  xfconf_set xfce4-panel "$root/show-button-icon" true bool || return 1
  xfconf_set xfce4-panel "$root/show-button-title" false bool || return 1
  xfconf_set xfce4-panel "$root/launcher-show-name" true bool || return 1
  xfconf_set xfce4-panel "$root/launcher-show-description" false bool || return 1
  xfconf_set xfce4-panel "$root/launcher-show-tooltip" true bool || return 1
  xfconf_set xfce4-panel "$root/recent-items-max" 8 int || return 1
  xfconf_set xfce4-panel "$root/favorites-in-recent" true bool || return 1
  # Whisker 2.8+ stores the default category as an enum: Favorites = 0.
  xfconf_set xfce4-panel "$root/default-category" 0 int || return 1
  xfconf_set xfce4-panel "$root/menu-width" 520 int || return 1
  xfconf_set xfce4-panel "$root/menu-height" 580 int || return 1
  xfconf_set xfce4-panel "$root/menu-opacity" 100 int || return 1
}

apply_windows10_applicationsmenu_xfconf() {
  local root="$1"
  xfconf_set xfce4-panel "$root/button-icon" "start-here" string || return 1
  xfconf_set xfce4-panel "$root/button-title" "Start" string || return 1
  xfconf_set xfce4-panel "$root/show-button-title" false bool || return 1
  xfconf_set xfce4-panel "$root/show-menu-icons" true bool || return 1
  xfconf_set xfce4-panel "$root/show-tooltips" true bool || return 1
  xfconf_set xfce4-panel "$root/show-generic-names" false bool || return 1
}

apply_windows10_start_menu() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local plugin_id plugin_type root rc_file menu_applied=0
  while IFS='|' read -r plugin_id plugin_type; do
    root="/plugins/plugin-$plugin_id"
    case "$plugin_type" in
      whiskermenu)
        rc_file="$HOME/.config/xfce4/panel/whiskermenu-$plugin_id.rc"
        if xfconf-query -c xfce4-panel -p "$root/button-icon" >/dev/null 2>&1 ||
           xfconf-query -c xfce4-panel -p "$root/show-button-icon" >/dev/null 2>&1; then
          if apply_windows10_whiskermenu_xfconf "$root"; then
            info "Windows 10 Start icon and Whisker menu layout applied to existing plugin $plugin_id."
            menu_applied=1
          else
            warn "Whisker plugin $plugin_id exposed Xfconf settings but rejected one or more appearance preferences."
          fi
        elif [[ -f "$rc_file" && ! -L "$rc_file" ]]; then
          local key value
          while IFS='|' read -r key value; do
            set_whiskermenu_rc_value "$rc_file" "$key" "$value" ||
              warn "Could not update Whisker setting $key in $rc_file."
          done <<'WHISKERSETTINGS'
button-icon|start-here
button-title|Start
show-button-icon|true
show-button-title|false
launcher-show-name|true
launcher-show-description|false
launcher-show-tooltip|true
recent-items-max|8
favorites-in-recent|true
default-category|0
display-recent-default|false
menu-width|520
menu-height|580
menu-opacity|100
WHISKERSETTINGS
          info "Windows 10 Start icon and Whisker layout saved for legacy plugin $plugin_id; it will reload at the next panel/session start."
          menu_applied=1
        else
          warn "Whisker plugin $plugin_id has no writable supported settings backend; it was left unchanged."
        fi
        ;;
      applicationsmenu)
        if apply_windows10_applicationsmenu_xfconf "$root"; then
          info "Windows 10 Start icon applied to existing Applications Menu plugin $plugin_id."
          menu_applied=1
        else
          warn "Applications Menu plugin $plugin_id rejected one or more appearance preferences."
        fi
        ;;
    esac
  done < <(xfce_menu_plugins)

  if (( ! menu_applied )); then
    info "No existing Whisker/Applications Menu plugin was found; no panel item was created or changed."
  fi
}

choose_existing_icon_theme() {
  local candidate directory
  for candidate in "FLASH-Windows10-Light" "Papirus" "Tela" "Adwaita" "Yaru" "Mint-Y" "Breeze" "hicolor"; do
    for directory in "$HOME/.icons" "$HOME/.local/share/icons" /usr/share/icons; do
      if [[ -d "$directory/$candidate" ]]; then
        printf '%s\n' "$candidate"; return 0
      fi
    done
  done
  return 1
}

choose_existing_cursor_theme() {
  local candidate directory
  for candidate in "FLASH-Windows10-Cursors" "DMZ-White" "Adwaita" "Bibata-Modern-Ice" "Bibata-Modern-Classic"; do
    for directory in "$HOME/.icons" "$HOME/.local/share/icons" /usr/share/icons; do
      if [[ -d "$directory/$candidate" ]]; then
        printf '%s\n' "$candidate"; return 0
      fi
    done
  done
  return 1
}

write_windows10_xfwm_theme() {
  local theme_root="$HOME/.themes/FLASH-Windows10/xfwm4"
  local state piece button variant fill border glyph glyph_color button_bg
  if [[ -L "$HOME/.themes" || -L "$HOME/.themes/FLASH-Windows10" ||
        -L "$HOME/.themes/FLASH-Windows10/index.theme" ||
        -L "$theme_root" || -L "$theme_root/themerc" ]]; then
    warn "Refusing to write the FLASH Windows 10 Xfwm theme through a symbolic-link path."
    return 1
  fi
  install -d -m 0755 "$theme_root"

  # Generates top-left-active.svg, title-1-active.svg, close-active.svg,
  # close-prelight.svg, maximize-active.svg and matching inactive/pressed states.
  cat > "$theme_root/themerc" <<'WINDOWS10XFWMTHEMERC'
active_text_color=#1F1F1F
inactive_text_color=#626B75
active_text_shadow_color=#FFFFFF
inactive_text_shadow_color=#FFFFFF
button_offset=0
button_spacing=0
full_width_title=true
frame_border_top=34
maximized_offset=0
show_app_icon=true
shadow_delta_height=8
shadow_delta_width=0
shadow_delta_x=0
shadow_delta_y=3
shadow_opacity=35
title_horizontal_offset=10
title_shadow_active=false
title_shadow_inactive=false
title_vertical_offset_active=1
title_vertical_offset_inactive=1
WINDOWS10XFWMTHEMERC

  for state in active inactive; do
    if [[ "$state" == active ]]; then
      fill="#FFFFFF"
      border="#BFCAD4"
    else
      fill="#F3F3F3"
      border="#D7DCE1"
    fi

    for piece in top-left top-right title-1 title-2 title-3 title-4 title-5; do
      if [[ "$piece" == "top-left" ]]; then
        cat > "$theme_root/$piece-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="8" height="34" viewBox="0 0 8 34">
  <path d="M2 0H8V34H0V8Q0 0 8 0Z" fill="$fill"/>
  <path d="M0 8Q0 0 8 0" fill="none" stroke="$border"/>
  <path d="M0 33H8" stroke="#0078D7" stroke-width="1"/>
</svg>
EOF
      elif [[ "$piece" == "top-right" ]]; then
        cat > "$theme_root/$piece-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="8" height="34" viewBox="0 0 8 34">
  <path d="M0 0Q8 0 8 8V34H0Z" fill="$fill"/>
  <path d="M0 0Q8 0 8 8" fill="none" stroke="$border"/>
  <path d="M0 33H8" stroke="#0078D7" stroke-width="1"/>
</svg>
EOF
      else
        cat > "$theme_root/$piece-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="8" height="34" viewBox="0 0 8 34">
  <rect x="0" y="0" width="8" height="34" fill="$fill"/>
  <path d="M0 33.5H8" stroke="$border"/>
  <path d="M0 33H8" stroke="#0078D7" stroke-width="1"/>
</svg>
EOF
      fi
    done

    for piece in left right; do
      cat > "$theme_root/$piece-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="2" height="8" viewBox="0 0 2 8">
  <rect width="2" height="8" fill="$border"/>
</svg>
EOF
    done
    cat > "$theme_root/bottom-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="8" height="2" viewBox="0 0 8 2">
  <rect width="8" height="2" fill="$border"/>
</svg>
EOF
    for piece in bottom-left bottom-right; do
      cat > "$theme_root/$piece-$state.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="8" height="4" viewBox="0 0 8 4">
  <rect width="8" height="4" fill="$fill"/>
  <path d="M0 0V4M0 3H8" stroke="$border"/>
</svg>
EOF
    done
  done

  for button in close maximize hide menu shade stick; do
    for variant in active inactive prelight pressed; do
      if [[ "$variant" == inactive ]]; then
        glyph_color="#6B737C"
        button_bg="#F3F3F3"
      else
        glyph_color="#1F1F1F"
        button_bg="#FFFFFF"
      fi
      if [[ "$variant" == prelight ]]; then
        if [[ "$button" == close ]]; then
          button_bg="#C42B1C"
          glyph_color="#FFFFFF"
        else
          button_bg="#E5F3FB"
        fi
      elif [[ "$variant" == pressed ]]; then
        if [[ "$button" == close ]]; then
          button_bg="#A4262C"
          glyph_color="#FFFFFF"
        else
          button_bg="#D7EBF7"
        fi
      fi

      case "$button" in
        close) glyph='<path d="M17 11 29 23M29 11 17 23" stroke="GLYPH" stroke-width="2" stroke-linecap="square"/>' ;;
        maximize) glyph='<rect x="15" y="10" width="16" height="14" fill="none" stroke="GLYPH" stroke-width="2"/>' ;;
        hide) glyph='<path d="M15 18H31" stroke="GLYPH" stroke-width="2"/>' ;;
        menu) glyph='<path d="M13 13H33M13 18H33M13 23H33" stroke="GLYPH" stroke-width="2"/>' ;;
        shade) glyph='<path d="M14 13 23 22 32 13" fill="none" stroke="GLYPH" stroke-width="2"/>' ;;
        stick) glyph='<path d="M23 9V26M15 17H31" fill="none" stroke="GLYPH" stroke-width="2"/>' ;;
      esac
      glyph="${glyph//GLYPH/$glyph_color}"
      cat > "$theme_root/$button-$variant.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="46" height="34" viewBox="0 0 46 34">
  <rect x="0" y="0" width="46" height="34" fill="$button_bg"/>
  $glyph
</svg>
EOF
    done
  done

  for button in maximize shade stick; do
    for variant in active inactive prelight pressed; do
      fill="#FFFFFF"
      glyph_color="#1F1F1F"
      [[ "$variant" == inactive ]] && glyph_color="#6B737C"
      [[ "$variant" == prelight ]] && fill="#E5F3FB"
      [[ "$variant" == pressed ]] && fill="#D7EBF7"
      case "$button" in
        maximize) glyph='<rect x="14" y="12" width="15" height="13" fill="none" stroke="GLYPH" stroke-width="2"/><path d="M18 9H33V22" fill="none" stroke="GLYPH" stroke-width="1.5"/>' ;;
        shade) glyph='<path d="M14 22 23 13 32 22" fill="none" stroke="GLYPH" stroke-width="2"/>' ;;
        stick) glyph='<path d="M23 8V27M14 17H32" fill="none" stroke="GLYPH" stroke-width="2"/>' ;;
      esac
      glyph="${glyph//GLYPH/$glyph_color}"
      cat > "$theme_root/$button-toggled-$variant.svg" <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="46" height="34" viewBox="0 0 46 34">
  <rect width="46" height="34" fill="$fill"/>
  $glyph
</svg>
EOF
    done
  done

  cat > "$HOME/.themes/FLASH-Windows10/index.theme" <<'WINDOWS10XFWMINDEX'
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=FLASH Windows 10
Comment=FLASH Windows 10 titlebar decoration theme for Xfwm4
Encoding=UTF-8
[X-GNOME-Metatheme]
GtkTheme=FLASH-Windows10-Light-OLED
MetacityTheme=FLASH-Windows10
IconTheme=FLASH-Windows10-Light
CursorTheme=FLASH-Windows10-Cursors
WINDOWS10XFWMINDEX
  chmod 0644 "$HOME/.themes/FLASH-Windows10/index.theme"

  cat > "$theme_root/README" <<'WINDOWS10XFWMREADME'
FLASH Windows 10 Xfwm4 theme
A FLASH-authored Windows 10 light titlebar and window-control theme.
Xfwm4 remains the native Linux window manager and compositor.
No Windows binary, shell replacement or second compositor is installed.
WINDOWS10XFWMREADME
  info "Installed the FLASH Windows 10 Xfwm4 window-decoration and compositor theme."
}

apply_xfce_appearance() {
  local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
  if [[ "$desktop" != *XFCE* && "$desktop" != *xfce* ]] &&
     ! pgrep -x xfce4-panel >/dev/null 2>&1 &&
     ! pgrep -x xfdesktop >/dev/null 2>&1 &&
     [[ "$DESKTOP_OVERRIDE" != "xfce" ]]; then
    return 0
  fi
  command -v xfconf-query >/dev/null 2>&1 || {
    warn "xfconf-query is unavailable; Xfce-specific font/window settings were skipped."
    return 0
  }
  local xfwm_theme gtk_theme icon_theme cursor_theme
  write_windows10_xfwm_theme || warn "Could not install the FLASH Windows 10 Xfwm4 theme."
  xfwm_theme="FLASH-Windows10"
  gtk_theme="$(choose_existing_theme gtk || true)"
  icon_theme="$(choose_existing_icon_theme || true)"
  cursor_theme="$(choose_existing_cursor_theme || true)"
  xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" || warn "Could not set the Xfce UI font."
  xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" || warn "Could not set the Xfce monospace font."
  xfconf_set xsettings /Gtk/DecorationLayout "icon:minimize,maximize,close" || warn "Could not set Windows 10 client-side titlebar button order."
  xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK animations through Xfconf."
  xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK cursor blink through Xfconf."
  xfconf_set xsettings /Gtk/CursorThemeSize "$WINDOWS10_CURSOR_SIZE" int || warn "Could not set the Windows 10 pointer size."
  # These are desktop application entries and a keyboard shortcut, not panel items.
  write_windows10_xfce_launchers
  apply_xfce_desktop_icons
  [[ -z "$gtk_theme" ]] || xfconf_set xsettings /Net/ThemeName "$gtk_theme" || warn "Could not set light GTK theme $gtk_theme."
  [[ -z "$icon_theme" ]] || xfconf_set xsettings /Net/IconThemeName "$icon_theme" || warn "Could not set light icon theme $icon_theme."
  [[ -z "$cursor_theme" ]] || xfconf_set xsettings /Gtk/CursorThemeName "$cursor_theme" || warn "Could not set cursor theme $cursor_theme."
  # Apply the Start icon only after the FLASH icon theme is selected, so GTK
  # resolves start-here from the four-pane Windows 10 SVG artwork immediately.
  apply_windows10_start_menu
  write_windows10_thunar_sound_module
  apply_windows10_sound_settings
  [[ -z "$xfwm_theme" ]] || xfconf_set xfwm4 /general/theme "$xfwm_theme" || warn "Could not set available Xfwm theme $xfwm_theme."
  xfconf_set xfwm4 /general/title_font "$UI_FONT Bold 10" || warn "Could not set Xfwm title font."
  xfconf_set xfwm4 /general/double_click_action maximize string || warn "Could not set title-bar double-click maximize."
  xfconf_set xfwm4 /general/raise_on_click true bool || warn "Could not enable window click-to-focus raising."
  xfconf_set xfwm4 /general/snap_to_border true bool || warn "Could not enable window-edge snapping."
  xfconf_set xfwm4 /general/snap_to_windows true bool || warn "Could not enable window-to-window snapping."
  xfconf_set xfwm4 /general/tile_on_move true bool || warn "Could not enable edge tiling while moving windows."
  # Xfwm4 provides Linux-native DWM-equivalent window composition.
  xfconf_set xfwm4 /general/use_compositing true bool || warn "Could not enable Xfwm compositing."
  xfconf_set xfwm4 /general/show_frame_shadow true bool || warn "Could not enable window-frame shadows."
  xfconf_set xfwm4 /general/show_dock_shadow true bool || warn "Could not enable dock shadows."
  xfconf_set xfwm4 /general/show_popup_shadow true bool || warn "Could not enable popup shadows."
  xfconf_set xfwm4 /general/title_alignment left || warn "Could not left-align Xfwm window titles."
  xfconf_set xfwm4 /general/button_layout "O|HMC" || warn "Could not set titlebar button layout."
  xfconf_set xfwm4 /general/inactive_opacity 96 int || warn "Could not set inactive-window opacity."
  xfconf_set xfwm4 /general/frame_opacity 100 int || warn "Could not set frame opacity."
  xfconf_set xfwm4 /general/shadow_opacity 55 int || warn "Could not set frame-shadow opacity."
  # Extended Xfwm4 behavior and compositor tuning. VBlank mode supports
  # auto/glx/xpresent/off; changing it takes effect after a later Xfwm4 restart.
  xfconf_set xfwm4 /general/vblank_mode auto string || warn "Could not set Xfwm VBlank mode."
  xfconf_set xfwm4 /general/unredirect_overlays true bool || warn "Could not set full-screen compositor unredirect behavior."
  xfconf_set xfwm4 /general/mousewheel_rollup false bool || warn "Could not disable accidental titlebar roll-up."
  xfconf_set xfwm4 /general/click_to_focus true bool || warn "Could not enable click-to-focus."
  xfconf_set xfwm4 /general/focus_new true bool || warn "Could not focus newly created application windows."
  xfconf_set xfwm4 /general/focus_hint true bool || warn "Could not enable focus hints."
  xfconf_set xfwm4 /general/prevent_focus_stealing true bool || warn "Could not prevent background applications from stealing focus."
  xfconf_set xfwm4 /general/focus_delay 250 int || warn "Could not set the Xfwm focus delay."
  xfconf_set xfwm4 /general/raise_on_focus true bool || warn "Could not raise focused windows."
  xfconf_set xfwm4 /general/show_app_icon true bool || warn "Could not show application icons in titlebars."
  xfconf_set xfwm4 /general/full_width_title true bool || warn "Could not enable full-width titlebars."
  xfconf_set xfwm4 /general/cycle_draw_frame true bool || warn "Could not enable window-switcher frame drawing."
  xfconf_set xfwm4 /general/cycle_hidden false bool || warn "Could not include hidden windows in the switcher."
  xfconf_set xfwm4 /general/cycle_minimized true bool || warn "Could not include minimized windows in the switcher."
  xfconf_set xfwm4 /general/cycle_preview true bool || warn "Could not enable window-switcher previews."
  xfconf_set xfwm4 /general/cycle_apps_only false bool || warn "Could not restrict the switcher to one application."
  xfconf_set xfwm4 /general/cycle_workspaces false bool || warn "Could not cycle through other workspaces by default."
  xfconf_set xfwm4 /general/wrap_cycle true bool || warn "Could not enable window-cycle wrapping."
  xfconf_set xfwm4 /general/wrap_windows true bool || warn "Could not enable window wrapping."
  xfconf_set xfwm4 /general/wrap_workspaces false bool || warn "Could not wrap across workspaces."
  xfconf_set xfwm4 /general/scroll_workspaces false bool || warn "Could not disable accidental workspace changes while scrolling."
  xfconf_set xfwm4 /general/snap_width 10 int || warn "Could not set window snap distance."
  xfconf_set xfwm4 /general/snap_resist true bool || warn "Could not enable snap resistance."
  xfconf_set xfwm4 /general/placement_mode center string || warn "Could not set centered window placement."
  xfconf_set xfwm4 /general/placement_ratio 50 int || warn "Could not set the window placement ratio."
  xfconf_set xfwm4 /general/double_click_time 250 int || warn "Could not set titlebar double-click timing."
  xfconf_set xfwm4 /general/double_click_distance 5 int || warn "Could not set titlebar double-click distance."
  xfconf_set xfwm4 /general/move_opacity 100 int || warn "Could not set window move opacity."
  xfconf_set xfwm4 /general/resize_opacity 100 int || warn "Could not set window resize opacity."
  xfconf_set xfwm4 /general/popup_opacity 100 int || warn "Could not set popup opacity."

  # Xfce Terminal 1.1+ stores settings in this Xfconf channel. Older versions
  # continue to read terminalrc, which is also managed below.
  xfconf_set xfce4-terminal /color-background '#FFFFFF' || warn "Could not set Xfce Terminal background."
  xfconf_set xfce4-terminal /color-foreground '#1F1F1F' || warn "Could not set Xfce Terminal foreground."
  xfconf_set xfce4-terminal /color-cursor '#0078D7' || warn "Could not set Xfce Terminal cursor color."
  xfconf_set xfce4-terminal /color-selection '#CDE8FF' || warn "Could not set Xfce Terminal selection color."
  xfconf_set xfce4-terminal /color-palette '#FFFFFF;#C50F1F;#13A10E;#C19C00;#0078D7;#881798;#3A96DD;#1F1F1F;#767676;#E74856;#16C60C;#F9F1A5;#3B78FF;#B4009E;#61D6D6;#000000' || warn "Could not set Xfce Terminal palette."
  xfconf_set xfce4-terminal /color-selection-use-default false bool || warn "Could not set Xfce Terminal selection mode."
  xfconf_set xfce4-terminal /color-cursor-use-default false bool || warn "Could not set Xfce Terminal cursor mode."
  xfconf_set xfce4-terminal /font-name "$MONO_FONT 10" || warn "Could not set Xfce Terminal font."
  xfconf_set xfce4-terminal /font-use-system false bool || warn "Could not set Xfce Terminal font mode."
  xfconf_set xfce4-terminal /misc-always-show-tabs true bool || warn "Could not enable Windows Terminal-style tabs."
  xfconf_set xfce4-terminal /misc-menubar-default false bool || warn "Could not hide the legacy terminal menubar."
  xfconf_set xfce4-terminal /misc-toolbar-default false bool || warn "Could not hide the legacy terminal toolbar."
  xfconf_set xfce4-terminal /misc-borders-default false bool || warn "Could not remove legacy terminal borders."
  xfconf_set xfce4-terminal /misc-tab-position 2 int || warn "Could not set terminal tabs to the top."
  xfconf_set xfce4-terminal /misc-cursor-blinks false bool || warn "Could not set a steady terminal cursor."
  xfconf_set xfce4-terminal /misc-cursor-shape 1 int || warn "Could not set the terminal I-beam cursor."
  xfconf_set xfce4-terminal /misc-mouse-autohide true bool || warn "Could not enable terminal mouse auto-hide."
  xfconf_set xfce4-terminal /misc-confirm-close true bool || warn "Could not enable terminal close confirmation."
  xfconf_set xfce4-terminal /misc-default-geometry 100x30 || warn "Could not set terminal default geometry."
  xfconf_set xfce4-terminal /scrolling-lines 10000 int || warn "Could not set terminal scrollback."
  xfconf_set xfce4-terminal /scrolling-on-output false bool || warn "Could not auto-scroll on command output."
  xfconf_set xfce4-terminal /scrolling-on-keystroke true bool || warn "Could not enable key-triggered terminal scrolling."
  xfconf_set xfce4-terminal /scrolling-unlimited false bool || warn "Could not set bounded terminal scrollback."
  xfconf_set xfce4-terminal /title-mode 0 int || warn "Could not set terminal title mode."
  xfconf_set xfce4-terminal /title-initial "Command Prompt" || warn "Could not set terminal initial title."
  if [[ -z "$xfwm_theme" ]]; then
    warn "No installed light Xfwm4 theme (Greybird, Adwaita, Default, Mint-Y or Yaru) was found; native window borders remain on the existing theme."
  fi
}

# Set a key in an INI section without discarding unrelated settings.
ini_set() {
  local file="$1" section="$2" key="$3" value="$4" tmp
  install -d -m 0700 "$(dirname "$file")"
  [[ -f "$file" ]] || : > "$file"
  tmp="$(mktemp "${file}.XXXXXX")"
  awk -v section="$section" -v key="$key" -v value="$value" '
    BEGIN { target=0; section_seen=0; key_seen=0 }
    {
      if ($0 == "[" section "]") {
        target=1; section_seen=1; print; next
      }
      if ($0 ~ /^\[[^]]+\]$/) {
        if (target && !key_seen) { print key "=" value; key_seen=1 }
        target=0
      }
      if (target && index($0, key "=") == 1) {
        if (!key_seen) print key "=" value
        key_seen=1
        next
      }
      print
    }
    END {
      if (section_seen && target && !key_seen) print key "=" value
      if (!section_seen) { print ""; print "[" section "]"; print key "=" value }
    }
  ' "$file" > "$tmp"
  cat "$tmp" > "$file"
  rm -f -- "$tmp"
  chmod 0600 "$file"
}

merge_managed_block() {
  local target="$1" source="$2" start_marker="$3" end_marker="$4" merged
  [[ ! -L "$target" ]] || die "Refusing to overwrite a symbolic-link style file: $target"
  merged="$(mktemp "${target}.flash-XXXXXX")" || die "Could not create a temporary style file."
  if [[ -f "$target" ]]; then
    if grep -Fqx -- "$start_marker" "$target" && grep -Fqx -- "$end_marker" "$target"; then
      awk -v start="$start_marker" -v end="$end_marker" '
        $0 == start { inside=1; next }
        $0 == end { inside=0; next }
        !inside { print }
      ' "$target" > "$merged"
    else
      cat "$target" > "$merged"
    fi
  fi
  {
    printf '%s\n' "$start_marker"
    cat "$source"
    printf '\n%s\n' "$end_marker"
  } >> "$merged"
  chmod 0600 "$merged"
  mv -f -- "$merged" "$target"
  rm -f -- "$source"
}

write_gtk3_css() {
  local target="$HOME/.config/gtk-3.0/gtk.css" style_tmp
  install -d -m 0700 "$HOME/.config/gtk-3.0"
  style_tmp="$(mktemp "$HOME/.config/gtk-3.0/.flash-gtk3.XXXXXX")"
  cat > "$style_tmp" <<'GTK3'
/* FLASH Windows 10 Light OLED — scoped GTK3 monochrome surfaces */
/* Theme color definitions are overridden in the base GTK3 stylesheet. */
@define-color flash_ink #1F1F1F;
@define-color flash_surface #F6F6F6;
@define-color flash_surface_raised #E3E3E3;
@define-color flash_border #D0D0D0;
@define-color flash_silver #FFFFFF;
@define-color flash_muted #666666;

window, dialog {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
window.background, .background {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
.view, textview, treeview, iconview, list, row {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
headerbar, .titlebar, toolbar {
  background-color: #F6F6F6;
  color: #1F1F1F;
  border-color: #D0D0D0;
}
headerbar:backdrop, .titlebar:backdrop {
  background-color: #F6F6F6;
  color: #666666;
}
button, entry, spinbutton, combobox, dropdown, .linked > button {
  background-color: #E3E3E3;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
button:hover, entry:hover, spinbutton:hover, combobox:hover {
  background-color: #EAEAEA;
  border-color: #909090;
}
button:active, button:checked, row:selected, treeview.view:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
button:disabled, entry:disabled {
  color: #777F8B;
  background-color: #F6F6F6;
}
*:focus, entry:focus, button:focus {
  outline-color: #0078D7;
  border-color: #0078D7;
}
entry selection, textview text selection {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #FFFFFF;
  color: #303030;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 6px 9px;
  border-radius: 0;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
  border-left: 2px solid #0078D7;
}
.card, .view.card, .content-view.card {
  background-color: #F6F6F6;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
menu, .menu, popover contents, .popover, tooltip {
  background-color: #F6F6F6;
  color: #1F1F1F;
  border: 1px solid #CDE8FF;
  border-radius: 0;
}
menuitem, .menuitem {
  color: #1F1F1F;
  padding: 6px 11px;
}
menuitem:hover, .menuitem:hover, menuitem:focus {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
button.suggested-action, .suggested-action {
  background-color: #0078D7;
  color: #FFFFFF;
  border-color: #0078D7;
}
button.suggested-action:hover, .suggested-action:hover {
  background-color: #006CC1;
  color: #FFFFFF;
}
button.destructive-action, .destructive-action {
  background-color: #C50F1F;
  color: #FFFFFF;
  border-color: #A4262C;
}
switch:checked, check:checked, radio:checked {
  background-color: #0078D7;
  color: #FFFFFF;
}
scale highlight, progressbar progress {
  background-color: #C8C8C8;
}
progressbar trough {
  background-color: #EAEAEA;
  border: 1px solid #D0D0D0;
}
separator {
  background-color: #D0D0D0;
}
scrollbar trough {
  background-color: #F6F6F6;
}
scrollbar slider {
  background-color: #909090;
  border: 1px solid #B0B0B0;
  border-radius: 0;
}
tooltip {
  background-color: #EEEEEE;
  color: #1F1F1F;
  border: 1px solid #CDE8FF;
}
.xfce4-panel.background {
  background-color: #FFFFFF;
  color: #1F1F1F;
  border-top: 1px solid #D0D0D0;
}
.xfce4-panel .tasklist button {
  background-color: transparent;
  border-color: transparent;
  border-radius: 0;
  padding: 3px 9px;
  margin: 3px 2px;
}
.xfce4-panel .tasklist button:hover {
  background-color: #EAEAEA;
  border-color: #CDE8FF;
}
.xfce4-panel .tasklist button:checked {
  background-color: #EAEAEA;
  color: #1F1F1F;
  border-bottom: 2px solid #0078D7;
  border-radius: 0;
}
XfdesktopIconView.view, .xfdesktop-icon-view {
  background-color: transparent;
  color: #303030;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.85);
}
XfdesktopIconView.view:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
GTK3
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-application-prefer-dark-theme 0
  cat >> "$style_tmp" <<EOF
/* Restrained motion: short surface transitions and one-shot focus feedback. */
@keyframes flash-windows10-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-windows10-focus {
  0% { background-color: #EAEAEA; }
  50% { background-color: #CDE8FF; }
  100% { background-color: #EAEAEA; }
}
button, entry, dropdown, combobox, spinbutton, switch, scale slider,
notebook tab, .tasklist button, .xfce4-panel .panel-button {
  transition-property: background-color, border-color, color;
  transition-duration: ${CSS_TRANSITION_DURATION};
  transition-timing-function: ease-out;
}
.suggested-action:focus {
  animation-name: flash-windows10-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-out;
  animation-iteration-count: 1;
}
spinner {
  animation-name: flash-windows10-spin;
  animation-duration: ${CSS_SPIN_DURATION};
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}
.xfce4-panel .tasklist button:checked {
  animation-name: flash-windows10-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-in-out;
  animation-iteration-count: 1;
}
headerbar, .titlebar { border-bottom: 1px solid #D0D0D0; }
EOF
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK3_BEGIN */" "/* FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK3_END */"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-enable-animations "$GTK_ANIMATIONS"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-cursor-blink "$GTK_CURSOR_BLINK"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
}

write_gtk4_css() {
  local target="$HOME/.config/gtk-4.0/gtk.css" style_tmp
  install -d -m 0700 "$HOME/.config/gtk-4.0"
  style_tmp="$(mktemp "$HOME/.config/gtk-4.0/.flash-gtk4.XXXXXX")"
  cat > "$style_tmp" <<'GTK4'
/* FLASH Windows 10 Light OLED — scoped GTK4 monochrome surfaces */
@define-color window_bg_color #FFFFFF;
@define-color window_fg_color #1F1F1F;
@define-color view_bg_color #FFFFFF;
@define-color view_fg_color #1F1F1F;
@define-color headerbar_bg_color #EEEEEE;
@define-color headerbar_fg_color #1F1F1F;
@define-color card_bg_color #EEEEEE;
@define-color card_fg_color #1F1F1F;
@define-color popover_bg_color #EEEEEE;
@define-color popover_fg_color #1F1F1F;
@define-color dialog_bg_color #FFFFFF;
@define-color dialog_fg_color #1F1F1F;
@define-color sidebar_bg_color #F6F6F6;
@define-color secondary_sidebar_bg_color #EEEEEE;
@define-color accent_bg_color #0078D7;
@define-color accent_fg_color #FFFFFF;
@define-color borders #D0D0D0;
@define-color theme_base_color #FFFFFF;
@define-color theme_text_color #1F1F1F;
@define-color theme_selected_bg_color #CDE8FF;
@define-color theme_selected_fg_color #1F1F1F;
@define-color flash_surface_1 #F6F6F6;
@define-color flash_surface_2 #E3E3E3;
@define-color flash_silver #FFFFFF;

window, dialog {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
window.background, .background, .view, textview,
listview, gridview, columnview, .sidebar, .navigation-sidebar {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
headerbar, .titlebar, .card {
  background-color: #F6F6F6;
  color: #1F1F1F;
  border-color: #D0D0D0;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #E3E3E3;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
button:hover, row:hover {
  background-color: #EAEAEA;
  border-color: #909090;
}
button:checked, button:active, row:selected, listview row:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
*:focus { outline-color: #0078D7; }
entry selection, textview text selection {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
popover, menu, tooltip {
  background-color: #F6F6F6;
  color: #1F1F1F;
  border: 1px solid #CDE8FF;
  border-radius: 0;
}
button.suggested-action {
  background-color: #0078D7;
  color: #FFFFFF;
  border-color: #0078D7;
}
button.suggested-action:hover {
  background-color: #006CC1;
  color: #FFFFFF;
}
separator { background-color: #D0D0D0; }
scrollbar trough { background-color: #F6F6F6; }
scrollbar slider { background-color: #909090; border-radius: 0; }
progressbar trough { background-color: #EAEAEA; border: 1px solid #D0D0D0; }
progressbar progress { background-color: #C8C8C8; }
GTK4
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-application-prefer-dark-theme 0
  cat >> "$style_tmp" <<EOF
/* Restrained motion layer, disabled automatically by the reduced profile. */
@keyframes flash-windows10-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-windows10-focus {
  0% { background-color: #EAEAEA; }
  50% { background-color: #CDE8FF; }
  100% { background-color: #EAEAEA; }
}
button, entry, dropdown, combobox, spinbutton, switch, scale slider,
notebook tab, listview row, gridview child {
  transition-property: background-color, border-color, color;
  transition-duration: ${CSS_TRANSITION_DURATION};
  transition-timing-function: ease-out;
}
.suggested-action:focus {
  animation-name: flash-windows10-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-out;
  animation-iteration-count: 1;
}
spinner {
  animation-name: flash-windows10-spin;
  animation-duration: ${CSS_SPIN_DURATION};
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}
headerbar, .titlebar { border-bottom: 1px solid #D0D0D0; }
EOF
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK4_BEGIN */" "/* FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK4_END */"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-enable-animations "$GTK_ANIMATIONS"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-cursor-blink "$GTK_CURSOR_BLINK"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
}

apply_thunar_explorer_preferences() {
  # Thunar is the Explorer-equivalent on Kali/Xfce. Xfconf values are
  # snapshotted before apply and restored by the existing restore command.
  local desktop="${SELECTED_DESKTOP:-$DESKTOP_OVERRIDE}"
  if [[ "$desktop" == "xfce" ]] && command -v xfconf-query >/dev/null 2>&1; then
    xfconf_set thunar /last-view ThunarDetailsView string || warn "Could not set Thunar details view."
    xfconf_set thunar /last-location-bar ThunarLocationButtons string || warn "Could not set Thunar breadcrumb navigation."
    xfconf_set thunar /last-side-pane ThunarShortcutsPane string || warn "Could not keep the navigation pane."
    xfconf_set thunar /last-menubar-visible false bool || warn "Could not hide the legacy Thunar menu bar."
    xfconf_set thunar /last-show-hidden false bool || warn "Could not set the default hidden-file view."
    xfconf_set thunar /last-statusbar-visible true bool || warn "Could not retain the Thunar status bar."
    xfconf_set thunar /last-window-maximized true bool || warn "Could not maximize new Thunar windows."
    xfconf_set thunar /last-sort-column THUNAR_COLUMN_NAME string || warn "Could not sort Explorer details by name."
    xfconf_set thunar /last-sort-order GTK_SORT_ASCENDING string || warn "Could not sort Explorer details ascending."
    xfconf_set thunar /last-details-view-zoom-level THUNAR_ZOOM_LEVEL_100_PERCENT string || warn "Could not set Explorer details zoom."
  fi

  # Dolphin inherits the Plasma color scheme. Preserve the user's view mode,
  # tabs and split-pane layout while enabling path context and tooltips.
  [[ "$desktop" == "plasma" ]] || return 0
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file dolphinrc --group General --key ShowFullPath true || warn "Could not enable Dolphin full paths."
    kwriteconfig6 --file dolphinrc --group General --key ShowToolTips true || warn "Could not enable Dolphin tooltips."
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwriteconfig5 --file dolphinrc --group General --key ShowFullPath true || warn "Could not enable Dolphin full paths."
    kwriteconfig5 --file dolphinrc --group General --key ShowToolTips true || warn "Could not enable Dolphin tooltips."
  else
    ini_set "$HOME/.config/dolphinrc" General ShowFullPath true
    ini_set "$HOME/.config/dolphinrc" General ShowToolTips true
  fi
}

xfconf_array_set() {
  local channel="$1" property="$2" type="$3"
  shift 3
  local -a arguments=() create_args=()
  local value
  for value in "$@"; do
    arguments+=(--type "$type" --set "$value")
  done
  (("$#" > 0)) || return 1
  if ! xfconf-query -c "$channel" -p "$property" >/dev/null 2>&1; then
    create_args=(--create)
  fi
  xfconf-query -c "$channel" -p "$property" "${create_args[@]}" "${arguments[@]}" --array >/dev/null
}

restart_xfce_panel() {
  command -v xfce4-panel >/dev/null 2>&1 || return 0
  if pgrep -x xfce4-panel >/dev/null 2>&1; then
    xfce4-panel --restart >/dev/null 2>&1 ||
      warn "Could not restart Xfce panel; the taskbar layout will apply on the next login."
  else
    xfce4-panel --disable-wm-check >/dev/null 2>&1 &
  fi
}

desktop_exec_escape() {
  local value="$1"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  value="${value// /\\ }"
  value="${value//%/%%}"
  printf '%s' "$value"
}

write_windows10_exo_file_manager_helper() {
  local helper_dir="$HOME/.local/share/xfce4/helpers"
  local helper_file="$helper_dir/custom-FileManager.desktop"
  local helpers_rc="$HOME/.config/xfce4/helpers.rc"
  local escaped_launcher staged

  if [[ -L "$HOME/.local/share/xfce4" || -L "$helper_dir" ||
        -L "$helper_file" || -L "$HOME/.config/xfce4" || -L "$helpers_rc" ]]; then
    warn "Refusing to configure the Xfce preferred File Manager through a symbolic-link path."
    return 0
  fi
  install -d -m 0755 "$helper_dir" "$(dirname "$helpers_rc")"

  if [[ -e "$helper_file" ]] &&
     ! grep -Fq 'FLASH_WINDOWS10_EXO_HELPER_V1' "$helper_file" 2>/dev/null &&
     ! grep -Fqx 'X-XFCE-Commands=/home/legacy/.local/bin/flash-explorer' "$helper_file" 2>/dev/null; then
    warn "Refusing to replace an unowned Xfce custom File Manager helper."
    return 0
  fi

  escaped_launcher="$(desktop_exec_escape "$HOME/.local/bin/flash-explorer")"
  staged="$helper_file.flash-new.$$"
  [[ ! -e "$staged" && ! -L "$staged" ]] || {
    warn "Refusing to overwrite an existing Xfce helper staging path."
    return 0
  }
  cat > "$staged" <<EOF
[Desktop Entry]
# FLASH_WINDOWS10_EXO_HELPER_V1
NoDisplay=true
Version=1.0
Type=X-XFCE-Helper
X-XFCE-Category=FileManager
X-XFCE-CommandsWithParameter=$escaped_launcher "%s"
Icon=system-file-manager
Name=FLASH Windows 10 File Explorer
X-XFCE-Commands=$escaped_launcher
EOF
  chmod 0644 "$staged"
  mv -f -- "$staged" "$helper_file" || {
    rm -f -- "$staged"
    warn "Could not install the Xfce preferred File Manager helper."
    return 0
  }

  staged="$(mktemp "$(dirname "$helpers_rc")/.helpers.rc.flash.XXXXXX")" || {
    warn "Could not stage Xfce preferred application settings."
    return 0
  }
  if [[ -f "$helpers_rc" ]]; then
    awk '
      BEGIN { written=0 }
      /^FileManager=/ {
        if (!written) print "FileManager=custom-FileManager"
        written=1
        next
      }
      { print }
      END {
        if (!written) print "FileManager=custom-FileManager"
      }
    ' "$helpers_rc" > "$staged" || {
      rm -f -- "$staged"
      warn "Could not update the Xfce preferred File Manager setting."
      return 0
    }
  else
    printf '%s\n' 'FileManager=custom-FileManager' > "$staged"
  fi
  chmod 0644 "$staged"
  mv -f -- "$staged" "$helpers_rc" || {
    rm -f -- "$staged"
    warn "Could not activate the FLASH Xfce File Manager helper."
    return 0
  }
  info "Xfce exo-open now uses FLASH File Explorer as its preferred File Manager."
}

install_windows10_shell_apps() {
  local apps_dir="$WINDOWS10_APPS_DIR"
  local bin_dir="$HOME/.local/bin"
  local applications="$HOME/.local/share/applications"
  local temporary filename marker target wrapper command escaped_command desktop_id
  local directory entry staged icon categories mime extra_args
  local -a app_files=(
    "flash_explorer.py|FLASH_WINDOWS10_EXPLORER_V1"
    "flash_task_manager.py|FLASH_WINDOWS10_TASK_MANAGER_V1"
    "flash_winver.py|FLASH_WINDOWS10_WINVER_V1"
    "flash_dwm.py|FLASH_WINDOWS10_DWM_CONTROL_V1"
    "flash_media_player.py|FLASH_WINDOWS10_MEDIA_PLAYER_V1"
    "flash_photo_viewer.py|FLASH_WINDOWS10_PHOTO_VIEWER_V1"
    "flash_windows10_settings.py|FLASH_WINDOWS10_SETTINGS_CENTER_V1"
    "flash_windows10_run.py|FLASH_WINDOWS10_RUN_DIALOG_V1"
    "flash_windows10_snipping_tool.py|FLASH_WINDOWS10_SNIPPING_TOOL_V1"
    "flash_windows10_shortcuts.py|FLASH_WINDOWS10_SHORTCUT_MANAGER_V1"
    "flash_windows10_task_view.py|FLASH_WINDOWS10_TASK_VIEW_V1"
    "flash_windows10_start.py|FLASH_WINDOWS10_START_MENU_V1"
  )

  command -v python3 >/dev/null 2>&1 || {
    warn "python3 is unavailable; FLASH Windows 10 shell applications were not installed."
    return 0
  }
  if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
    warn "curl or wget is unavailable; FLASH Windows 10 shell application sources could not be downloaded."
    return 0
  fi
  for directory in "$HOME/.local" "$HOME/.local/lib" "$HOME/.local/share" "$apps_dir" "$bin_dir" "$applications"; do
    [[ ! -L "$directory" ]] || {
      warn "Refusing to install shell applications through a symbolic-link directory: $directory"
      return 0
    }
  done
  install -d -m 0755 "$apps_dir" "$bin_dir" "$applications"
  temporary="$(mktemp -d "${TMPDIR:-/tmp}/flash-windows10-apps.XXXXXX")" || {
    warn "Could not create a temporary shell-app download directory."
    return 0
  }

  for entry in "${app_files[@]}"; do
    filename="${entry%%|*}"
    marker="${entry#*|}"
    target="$apps_dir/$filename"
    if [[ -L "$target" ]] ||
       { [[ -e "$target" ]] && ! grep -Fq "$marker" "$target" 2>/dev/null; }; then
      warn "Refusing to replace an unowned shell application: $target"
      continue
    fi
    if [[ "${FLASH_WINDOWS10_UPDATE_APPS:-0}" != "1" ]] &&
       [[ -f "$target" ]] && grep -Fq "$marker" "$target" 2>/dev/null; then
      continue
    fi

    if ! download_flash_repo_file "apps/$filename" "main" "$temporary/$filename"; then
      warn "Could not download $filename from the private FLASH repository; authenticate with gh auth login or GH_TOKEN."
      continue
    fi

    if ! grep -Fq "$marker" "$temporary/$filename" ||
       ! python3 -m py_compile "$temporary/$filename"; then
      warn "Shell application identity or Python syntax validation failed: $filename"
      continue
    fi

    local staged="$target.flash-new.$$"
    [[ ! -e "$staged" && ! -L "$staged" ]] || {
      warn "Refusing to overwrite an existing staging path: $staged"
      continue
    }
    install -m 0644 "$temporary/$filename" "$staged" || {
      warn "Could not stage $filename."
      rm -f -- "$staged"
      continue
    }
    mv -f -- "$staged" "$target" || {
      warn "Could not atomically install $filename."
      rm -f -- "$staged"
      continue
    }
  done
  rm -rf -- "$temporary"

  write_wrapper() {
    local command_name="$1" script_name="$2" path
    path="$bin_dir/$command_name"
    if [[ -L "$path" ]] ||
       { [[ -e "$path" ]] && ! grep -Fq '# FLASH_WINDOWS10_APP_LAUNCHER_V1' "$path" 2>/dev/null; }; then
      warn "Refusing to replace an unowned launcher: $path"
      return 1
    fi
    if [[ ! -f "$apps_dir/$script_name" ]] ||
       ! grep -Fq "FLASH_WINDOWS10_" "$apps_dir/$script_name" 2>/dev/null; then
      warn "Cannot create $command_name: its FLASH application source is missing."
      return 1
    fi
    local staged="$path.flash-new.$$"
    [[ ! -e "$staged" && ! -L "$staged" ]] || {
      warn "Refusing to overwrite an existing launcher staging path: $staged"
      return 1
    }
    cat > "$staged" <<EOF
#!/usr/bin/env bash
# FLASH_WINDOWS10_APP_LAUNCHER_V1
set -Eeuo pipefail
app="$apps_dir/$script_name"
[[ -r "\$app" ]] || { printf 'FLASH application not installed: %s\\n' "\$app" >&2; exit 127; }
exec /usr/bin/python3 "\$app" "\$@"
EOF
    chmod 0755 "$staged"
    mv -f -- "$staged" "$path"
  }

  write_wrapper flash-explorer flash_explorer.py || true
  write_wrapper flash-task-manager flash_task_manager.py || true
  write_wrapper winver flash_winver.py || true
  write_wrapper flash-dwm flash_dwm.py || true
  write_wrapper flash-media-player flash_media_player.py || true
  write_wrapper flash-photo-viewer flash_photo_viewer.py || true
  write_wrapper flash-settings flash_windows10_settings.py || true
  write_wrapper flash-run flash_windows10_run.py || true
  write_wrapper flash-snipping-tool flash_windows10_snipping_tool.py || true
  write_wrapper flash-windows10-experience flash_windows10_shortcuts.py || true
  write_wrapper flash-task-view flash_windows10_task_view.py || true
  write_wrapper flash-start-menu flash_windows10_start.py || true

  write_desktop_entry() {
    local desktop_id="$1" name="$2" comment="$3" command_name="$4"
    local icon_name="$5" category_list="$6" mime_types="$7" field_codes="$8"
    local desktop_path="$applications/$desktop_id"
    local launcher="$bin_dir/$command_name"
    if [[ ! -x "$launcher" ]]; then
      warn "Cannot register $name: its FLASH launcher is unavailable."
      return 1
    fi
    if [[ -L "$desktop_path" ]]; then
      warn "Refusing to replace a symbolic-link desktop entry: $desktop_path"
      return 1
    fi
    if [[ -e "$desktop_path" ]] && ! grep -Fq 'FLASH_WINDOWS10_SHELL_APP_V1' "$desktop_path" 2>/dev/null; then
      case "$desktop_id" in
        flash-windows10-file-manager.desktop)
          grep -Fqx 'Name=File Explorer' "$desktop_path" &&
            grep -Fqx 'Icon=system-file-manager' "$desktop_path" || {
              warn "Refusing to replace an unowned desktop entry: $desktop_path"
              return 1
            }
          ;;
        flash-windows10-task-manager.desktop)
          grep -Fqx 'Name=Task Manager' "$desktop_path" &&
            grep -Fqx 'Icon=utilities-system-monitor' "$desktop_path" || {
              warn "Refusing to replace an unowned desktop entry: $desktop_path"
              return 1
            }
          ;;
        flash-windows10-settings.desktop)
          grep -Fqx 'Name=Settings' "$desktop_path" &&
            grep -Fqx 'Icon=preferences-system' "$desktop_path" || {
              warn "Refusing to replace an unowned desktop entry: $desktop_path"
              return 1
            }
          ;;
        flash-windows10-run.desktop)
          grep -Fqx 'Name=Run' "$desktop_path" &&
            grep -Fqx 'Icon=system-run' "$desktop_path" || {
              warn "Refusing to replace an unowned desktop entry: $desktop_path"
              return 1
            }
          ;;
        flash-windows10-snipping-tool.desktop)
          grep -Fqx 'Name=Snipping Tool' "$desktop_path" &&
            grep -Fqx 'Icon=applets-screenshooter' "$desktop_path" || {
              warn "Refusing to replace an unowned desktop entry: $desktop_path"
              return 1
            }
          ;;
        *)
          warn "Refusing to replace an unowned desktop entry: $desktop_path"
          return 1
          ;;
      esac
    fi
    escaped_command="$(desktop_exec_escape "$launcher")"
    local staged="$desktop_path.flash-new.$$"
    [[ ! -e "$staged" && ! -L "$staged" ]] || {
      warn "Refusing to overwrite an existing desktop-entry staging path: $staged"
      return 1
    }
    cat > "$staged" <<EOF
[Desktop Entry]
# FLASH_WINDOWS10_SHELL_APP_V1
Type=Application
Name=$name
Comment=$comment
Exec=$escaped_command $field_codes
Icon=$icon_name
Terminal=false
StartupNotify=true
Categories=$category_list
MimeType=$mime_types
EOF
    chmod 0644 "$staged"
    mv -f -- "$staged" "$desktop_path"
  }

  write_desktop_entry flash-windows10-file-manager.desktop \
    "File Explorer" "Windows 10-style file and folder manager" \
    flash-explorer system-file-manager "System;FileTools;" \
    "inode/directory;" "%F" || true
  write_desktop_entry flash-windows10-task-manager.desktop \
    "Task Manager" "Processes, performance, startup and services" \
    flash-task-manager utilities-system-monitor "System;Monitor;" \
    "" "" || true
  write_desktop_entry flash-windows10-winver.desktop \
    "About Windows" "Windows 10-style system information" \
    winver computer "System;" "" "" || true
  write_desktop_entry flash-windows10-dwm.desktop \
    "Desktop Window Manager" "Windows 10 window composition and effects" \
    flash-dwm preferences-system "Settings;System;" \
    "" "" || true
  write_desktop_entry flash-windows10-media-player.desktop \
    "Windows Media Player" "FLASH Windows 10 audio and video player" \
    flash-media-player applications-multimedia "AudioVideo;Player;" \
    "video/mp4;video/x-matroska;video/x-msvideo;video/quicktime;video/webm;audio/mpeg;audio/mp4;audio/flac;audio/wav;audio/ogg;audio/x-opus+ogg;" "%F" || true
  write_desktop_entry flash-windows10-photo-viewer.desktop \
    "Photos" "FLASH Windows 10 picture viewer" \
    flash-photo-viewer applications-graphics "Graphics;Viewer;" \
    "image/jpeg;image/png;image/gif;image/bmp;image/webp;image/tiff;image/svg+xml;" "%F" || true
  write_desktop_entry flash-windows10-settings.desktop \
    "Settings" "Windows 10-style hub for native Linux settings" \
    flash-settings preferences-system "Settings;System;" "" "" || true
  write_desktop_entry flash-windows10-run.desktop \
    "Run" "Open an application, file, folder or URL" \
    flash-run system-run "System;" "" "" || true
  write_desktop_entry flash-windows10-snipping-tool.desktop \
    "Snipping Tool" "Capture a region, window or full screen" \
    flash-snipping-tool applets-screenshooter "Graphics;Utility;" "" "" || true
  write_desktop_entry flash-windows10-task-view.desktop \
    "Task View" "Switch between open windows and virtual desktops" \
    flash-task-view view-grid "System;Utility;" "" "" || true

  write_windows10_exo_file_manager_helper
  if command -v xdg-mime >/dev/null 2>&1; then
    xdg-mime default flash-windows10-file-manager.desktop inode/directory ||
      warn "Could not register FLASH File Explorer as the directory default."
    xdg-mime default flash-windows10-media-player.desktop \
      video/mp4 video/x-matroska video/x-msvideo video/quicktime video/webm \
      audio/mpeg audio/mp4 audio/flac audio/wav audio/ogg audio/x-opus+ogg ||
      warn "Could not register every audio/video MIME type to FLASH Media Player."
    xdg-mime default flash-windows10-photo-viewer.desktop \
      image/jpeg image/png image/gif image/bmp image/webp image/tiff image/svg+xml ||
      warn "Could not register every picture MIME type to FLASH Photos."
  fi
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$applications" >/dev/null 2>&1 ||
      warn "Could not refresh the per-user desktop application database."
  fi
  xfconf_set xfce4-keyboard-shortcuts \
    '/commands/custom/<Primary><Shift>Escape' "$bin_dir/flash-task-manager" string ||
    warn "Could not bind Ctrl+Shift+Esc to FLASH Task Manager."
  info "Installed FLASH Explorer, Task Manager, Task View, Settings, Run, Snipping Tool, winver, DWM controls, Windows Media Player, and Photos as user applications."
}

write_windows10_xfce_launchers() {
  local applications="$HOME/.local/share/applications"
  local terminal_cmd
  install_windows10_shell_apps
  install -d -m 0755 "$applications"

  terminal_cmd="$(command -v xfce4-terminal || command -v x-terminal-emulator || true)"
  # Debian's xfce4-clipman package already supplies its own XDG session
  # autostart entry. Do not write a second user-level autostart instance.
  if [[ -x "$HOME/.local/bin/flash-windows10-experience" ]]; then
    "$HOME/.local/bin/flash-windows10-experience" apply ||
      warn "Could not apply every Windows-key shortcut; existing custom shortcuts were preserved."
  fi
  if [[ -n "$terminal_cmd" ]]; then
    cat > "$applications/flash-windows10-terminal.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Terminal
Comment=Open a terminal window
Exec=$terminal_cmd
Icon=utilities-terminal
Terminal=false
StartupNotify=true
Categories=System;TerminalEmulator;
EOF
    chmod 0644 "$applications/flash-windows10-terminal.desktop"
  fi
}

write_windows10_tint2_taskbar() {
  local config_dir="$HOME/.config/tint2"
  local autostart_dir="$HOME/.config/autostart"
  local applications="$HOME/.local/share/applications"
  local bin_dir="$HOME/.local/bin"
  local config="$WINDOWS10_TINT2_CONFIG"
  local wrapper="$WINDOWS10_TINT2_WRAPPER"
  local autostart="$autostart_dir/flash-windows10-taskbar.desktop"
  local start_entry="$applications/flash-windows10-start.desktop"
  local search_entry="$applications/flash-windows10-search.desktop"
  local task_view_entry="$applications/flash-windows10-task-view.desktop"
  local browser_entry="$applications/flash-windows10-browser.desktop"
  local terminal_entry="$applications/flash-windows10-terminal-pinned.desktop"
  local start_tmp wrapper_tmp escaped_wrapper
  local marker="$WINDOWS10_TINT2_MARKER"

  for required in tint2 wmctrl; do
    command -v "$required" >/dev/null 2>&1 || {
      warn "The Windows 10 shell requires '$required'; the existing Xfce panel was not replaced."
      return 0
    }
  done
  for directory in "$HOME/.config" "$config_dir" "$autostart_dir" "$applications" "$bin_dir"; do
    if [[ -L "$directory" ]]; then
      warn "Refusing to install the Windows 10 taskbar through a symbolic-link directory: $directory"
      return 0
    fi
  done
  for target in "$config" "$wrapper" "$autostart"; do
    if [[ -L "$target" ]]; then
      warn "Refusing to replace a symbolic-link Windows 10 taskbar file: $target"
      return 0
    fi
  done
  if [[ -e "$config" ]] && ! grep -Fqx "# $marker" "$config" 2>/dev/null; then
    warn "Preserving an existing user Tint2 configuration: $config"
    return 0
  fi
  if [[ -e "$wrapper" ]] && ! grep -Fq "FLASH_WINDOWS10_TINT2_SESSION_V1" "$wrapper" 2>/dev/null; then
    warn "Preserving an existing user taskbar launcher: $wrapper"
    return 0
  fi

  install -d -m 0755 "$config_dir" "$autostart_dir" "$applications" "$bin_dir"
  write_managed_desktop_entry "$start_entry" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Start
Comment=Open the Windows 10 Start menu
Exec=flash-start-menu
Icon=start-here
Terminal=false
Categories=System;
X-FLASH-Owned=$marker
EOF
  write_managed_desktop_entry "$search_entry" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Search
Comment=Search applications and files
Exec=flash-start-menu --search
Icon=system-search
Terminal=false
Categories=System;
X-FLASH-Owned=$marker
EOF
  write_managed_desktop_entry "$task_view_entry" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Task View
Comment=Switch between open windows and virtual desktops
Exec=flash-task-view
Icon=view-grid
Terminal=false
Categories=System;Utility;
X-FLASH-Owned=$marker
EOF
  write_managed_desktop_entry "$browser_entry" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Browser
Comment=Open the preferred web browser
Exec=exo-open --launch WebBrowser
Icon=web-browser
Terminal=false
Categories=Network;WebBrowser;
X-FLASH-Owned=$marker
EOF
  write_managed_desktop_entry "$terminal_entry" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Terminal
Comment=Open a terminal window
Exec=xfce4-terminal
Icon=utilities-terminal
Terminal=false
Categories=System;TerminalEmulator;
X-FLASH-Owned=$marker
EOF

  start_tmp="$(mktemp "$config.flash-XXXXXX")" || {
    warn "Could not stage the Windows 10 Tint2 configuration."
    return 0
  }
  cat > "$start_tmp" <<EOF
# $marker
# Windows 10 22H2-style taskbar: Start, Search, Task View, pinned apps,
# running windows, notification area and clock. No system files are changed.
panel_monitor = primary
panel_position = bottom center horizontal
panel_size = 100% 40
panel_margin = 0 0
panel_padding = 4 0 4
panel_items = LTSC
panel_shrink = 0
panel_dock = 0
panel_layer = top
strut_policy = follow_size
autohide = 0
autohide_show_timeout = 0.2
autohide_hide_timeout = 0.5
autohide_height = 1
wm_menu = 0
panel_background_id = 1
font_shadow = 0
urgent_nb_of_blink = 5
launcher_padding = 7 4 6
launcher_background_id = 0
launcher_icon_size = 24
launcher_icon_theme = FLASH-Windows10-Light
launcher_icon_theme_override = 1
launcher_tooltip = 1
launcher_item_app = ~/.local/share/applications/flash-windows10-start.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-search.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-task-view.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-file-manager.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-browser.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-settings.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-photo-viewer.desktop
launcher_item_app = ~/.local/share/applications/flash-windows10-terminal-pinned.desktop
taskbar_mode = single_desktop
taskbar_name = 0
taskbar_padding = 0 0 4
task_align = left
task_font = Segoe UI 9
task_font_color = #1F1F1F 100
task_icon = 1
task_text = 1
task_maximum_size = 160 32
task_centered = 0
task_background_id = 0
task_active_background_id = 2
task_urgent_background_id = 3
task_tooltip = 1
systray_padding = 5 3 5
systray_background_id = 0
systray_icon_size = 18
systray_icon_asb = 100 0 0
clock_padding = 9 2
clock_background_id = 0
clock_font = Segoe UI 9
clock_font_color = #1F1F1F 100
clock_tooltip = %A, %d %B %Y
tooltip_background_id = 5
tooltip_font = Segoe UI 9
time1_format = %H:%M
time2_format = %d.%m.%Y
time1_font = Segoe UI 9
time2_font = Segoe UI 8
tooltip_padding = 5 5
tooltip_show_timeout = 0.5
tooltip_hide_timeout = 0.1
rounded = 0
border_width = 1
background_color = #F3F3F3 98
border_color = #D5D5D5 100
rounded = 0
border_width = 0
background_color = #000000 0
border_color = #000000 0
rounded = 0
border_width = 1
background_color = #E6F3FC 100
border_color = #0078D7 100
rounded = 0
border_width = 1
background_color = #FDE7E9 100
border_color = #C50F1F 100
rounded = 0
border_width = 1
background_color = #FFFFFF 100
border_color = #B8B8B8 100
EOF
  chmod 0644 "$start_tmp"
  mv -f -- "$start_tmp" "$config" || {
    rm -f -- "$start_tmp"
    warn "Could not install the Windows 10 Tint2 configuration."
    return 0
  }

  wrapper_tmp="$wrapper.flash-new.$$"
  [[ ! -e "$wrapper_tmp" && ! -L "$wrapper_tmp" ]] || {
    warn "Refusing to overwrite an existing taskbar launcher staging path."
    return 0
  }
  cat > "$wrapper_tmp" <<'FLASH_TASKBAR_WRAPPER'
#!/usr/bin/env bash
# FLASH_WINDOWS10_TINT2_SESSION_V1
set -Eeuo pipefail

config="${HOME}/.config/tint2/flash-windows10.tint2rc"
state_dir="${XDG_RUNTIME_DIR:-${HOME}/.local/state/flash-oled-dark-mode}"
pid_file="${state_dir}/flash-windows10-tint2.pid"
log_file="${state_dir}/tint2.log"
lock_dir="${pid_file}.lock"

valid_owned_pid() {
  local candidate="${1:-}" stat_line process_state
  [[ "$candidate" =~ ^[0-9]+$ && -r "/proc/$candidate/cmdline" ]] || return 1
  kill -0 "$candidate" 2>/dev/null || return 1
  stat_line="$(cat "/proc/$candidate/stat" 2>/dev/null || true)"
  stat_line="${stat_line##*) }"
  process_state="${stat_line%% *}"
  [[ -n "$process_state" && "$process_state" != Z ]] || return 1
  tr '\0' ' ' < "/proc/$candidate/cmdline" | grep -Fq -- "$config"
}

stop_owned_taskbar() {
  local old_pid="" attempt
  if [[ -r "$pid_file" ]]; then
    read -r old_pid < "$pid_file" || true
  fi
  if valid_owned_pid "$old_pid"; then
    kill -TERM "$old_pid" 2>/dev/null || return 1
    for attempt in {1..30}; do
      valid_owned_pid "$old_pid" || break
      sleep 0.1
    done
    if valid_owned_pid "$old_pid"; then
      printf 'Tint2 process %s did not exit after SIGTERM; keeping its PID record.\n' "$old_pid" >&2
      return 1
    fi
  fi
  rm -f -- "$pid_file"
}

case "${1:-start}" in
  stop)
    mkdir -p -- "$state_dir"
    acquired=0
    for attempt in {1..30}; do
      if mkdir -m 0700 -- "$lock_dir" 2>/dev/null; then
        acquired=1
        break
      fi
      sleep 0.1
    done
    (( acquired == 1 )) || exit 1
    trap 'rmdir -- "$lock_dir" 2>/dev/null || true' EXIT
    stop_owned_taskbar
    ;;
  start)
    mkdir -p -- "$state_dir"
    if ! mkdir -m 0700 -- "$lock_dir" 2>/dev/null; then
      exit 0
    fi
    trap 'rmdir -- "$lock_dir" 2>/dev/null || true' EXIT
    [[ -r "$config" ]] || exit 1
    command -v tint2 >/dev/null 2>&1 || exit 127

    if [[ -r "$pid_file" ]]; then
      existing_pid=""
      read -r existing_pid < "$pid_file" || true
      if valid_owned_pid "$existing_pid"; then
        kill -USR1 "$existing_pid" 2>/dev/null || true
        exit 0
      fi
      rm -f -- "$pid_file"
    fi
    if pgrep -x tint2 >/dev/null 2>&1; then
      printf 'An unrelated Tint2 instance is already running; refusing to create an overlapping taskbar. Stop it or use its configuration before applying FLASH.\n' >&2
      exit 1
    fi

    : > "$log_file"
    chmod 0600 "$log_file"
    nohup tint2 -c "$config" >> "$log_file" 2>&1 </dev/null &
    taskbar_pid=$!
    started=0
    for attempt in {1..30}; do
      if valid_owned_pid "$taskbar_pid"; then
        started=1
        break
      fi
      if ! kill -0 "$taskbar_pid" 2>/dev/null; then
        break
      fi
      sleep 0.1
    done
    if (( started == 0 )); then
      kill "$taskbar_pid" 2>/dev/null || true
      wait "$taskbar_pid" 2>/dev/null || true
      printf 'Tint2 failed to start with configuration: %s\n' "$config" >&2
      exit 1
    fi

    pid_tmp="${pid_file}.tmp.$$"
    if ! printf '%s\n' "$taskbar_pid" > "$pid_tmp" ||
       ! chmod 0600 "$pid_tmp" ||
       ! mv -f -- "$pid_tmp" "$pid_file"; then
      rm -f -- "$pid_tmp"
      kill -TERM "$taskbar_pid" 2>/dev/null || true
      printf 'Could not record the Tint2 process ID safely.\n' >&2
      exit 1
    fi

    # Hide XFCE only after the replacement taskbar is confirmed alive and owned.
    if command -v xfce4-panel >/dev/null 2>&1 && pgrep -x xfce4-panel >/dev/null 2>&1; then
      if ! xfce4-panel --quit >/dev/null 2>&1; then
        printf 'Tint2 is running, but XFCE panel shutdown failed.\n' >&2
        stop_owned_taskbar
        exit 1
      fi
    fi
    ;;
  *)
    printf 'Usage: %s [start|stop]\n' "$0" >&2
    exit 2
    ;;
esac
FLASH_TASKBAR_WRAPPER
  bash -n "$wrapper_tmp" || {
    rm -f -- "$wrapper_tmp"
    warn "The generated Windows 10 taskbar launcher failed Bash syntax validation."
    return 0
  }
  chmod 0755 "$wrapper_tmp"
  mv -f -- "$wrapper_tmp" "$wrapper" || {
    rm -f -- "$wrapper_tmp"
    warn "Could not install the Windows 10 Tint2 session launcher."
    return 0
  }

  escaped_wrapper="$(desktop_exec_escape "$wrapper")"
  write_managed_desktop_entry "$autostart" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Windows 10 Taskbar
Comment=Start the FLASH Windows 10 taskbar and hide the native Xfce panel
Exec=$escaped_wrapper start
Terminal=false
OnlyShowIn=XFCE;
X-XFCE-Autostart-Override=true
X-FLASH-Owned=$marker
EOF

  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$applications" >/dev/null 2>&1 || true
  fi
  if "$wrapper" start; then
    info "Dedicated Windows 10 Tint2 shell active: Start, Search, Task View, pinned apps, running-window taskbar, notification area and clock."
  else
    warn "The Windows 10 Tint2 shell could not be activated. The original Xfce panel was left in place; see $HOME/.local/state/flash-oled-dark-mode/tint2.log."
  fi
}

stop_windows10_tint2_taskbar() {
  if [[ -x "$WINDOWS10_TINT2_WRAPPER" ]] &&
     grep -Fq 'FLASH_WINDOWS10_TINT2_SESSION_V1' "$WINDOWS10_TINT2_WRAPPER" 2>/dev/null; then
    "$WINDOWS10_TINT2_WRAPPER" stop ||
      die "Could not stop the managed Windows 10 Tint2 taskbar. Refusing rollback to prevent two desktop panels from overlapping."
  fi
}

apply_xfce_windows10_taskbar() {
  command -v xfconf-query >/dev/null 2>&1 || {
    warn "xfconf-query is unavailable; the Xfce Start-menu appearance cannot be configured."
    return 0
  }

  # Preserve the Xfce panel and all of its plug-ins. Tint2 becomes the visible
  # taskbar, so no geometry or plug-in arrays are changed on the hidden panel.
  # Existing Whisker/Applications Menu settings are retained for rollback and
  # receive the matching white/blue Start icon when such a plug-in exists.
  if [[ -n "$(xfce_menu_plugins)" ]]; then
    apply_windows10_start_menu
  fi
  write_windows10_tint2_taskbar
}
write_windows10_light_oled_shell() {
  local target style_tmp theme
  # FLASH_WINDOWS10_LIGHT_OLED: GTK and Qt classic desktop skin.
  target="$HOME/.config/gtk-3.0/gtk.css"
  style_tmp="$(mktemp "$HOME/.config/gtk-3.0/.flash-win10-gtk3.XXXXXX")"
  cat > "$style_tmp" <<'WIN10GTK3'
/* Windows 10 Light OLED — classic light shell and Explorer surfaces. */
@define-color theme_bg_color #FFFFFF;
@define-color theme_base_color #FFFFFF;
@define-color theme_fg_color #1F1F1F;
@define-color theme_text_color #1F1F1F;
@define-color theme_selected_bg_color #CDE8FF;
@define-color theme_selected_fg_color #1F1F1F;
@define-color accent_color #0078D7;
window, dialog, window.background, .background, .view, textview,
treeview, iconview, list, listview, gridview, columnview {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
headerbar, .titlebar, toolbar {
  background-color: #EEEEEE;
  color: #1F1F1F;
  border-color: #D0D0D0;
  min-height: 38px;
}
headerbar:backdrop, .titlebar:backdrop {
  background-color: #F6F6F6;
  color: #666666;
}
button, entry, spinbutton, combobox, dropdown, .linked > button {
  background-color: #E3E3E3;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
  padding: 6px 11px;
}
button:hover, entry:hover, spinbutton:hover, combobox:hover, dropdown:hover {
  background-color: #EAEAEA;
  border-color: #B8B8B8;
}
button:active, button:checked, row:selected, treeview.view:selected,
listview row:selected, .view:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
button:disabled, entry:disabled {
  color: #7E8794;
  background-color: #EEEEEE;
  border-color: #B8B8B8;
}
*:focus, entry:focus, button:focus {
  outline-color: #0078D7;
  border-color: #0078D7;
}
entry selection, textview text selection {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 7px 10px;
  border-radius: 0;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
  border-left: 3px solid #0078D7;
}
.ThunarWindow .view, .ThunarWindow .standard-view,
.NautilusWindow .view, .DolphinView, .dolphin-view, .file-list {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
.ThunarWindow .sidebar-pane, .ThunarWindow .shortcuts-pane,
.NautilusWindow .sidebar, .DolphinSidebar, .places-panel {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
.ThunarWindow .path-bar button, .location-toolbar button,
.pathbar button, .breadcrumb button {
  border-radius: 0;
  background-color: transparent;
  border-color: transparent;
}
.ThunarWindow .path-bar button:hover, .location-toolbar button:hover,
.pathbar button:hover, .breadcrumb button:hover {
  background-color: #EAEAEA;
  border-color: #B8B8B8;
}
.card, .view.card, .content-view.card {
  background-color: #EEEEEE;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
menu, .menu, popover contents, .popover, tooltip {
  background-color: rgba(246, 246, 246, 0.98);
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
menuitem, .menuitem {
  color: #1F1F1F;
  padding: 7px 12px;
}
menuitem:hover, .menuitem:hover, menuitem:focus {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
button.suggested-action, .suggested-action {
  background-color: #0078D7;
  color: #FFFFFF;
  border-color: #0078D7;
}
button.suggested-action:hover, .suggested-action:hover {
  background-color: #006CC1;
  color: #FFFFFF;
}
button.destructive-action, .destructive-action {
  background-color: #C50F1F;
  color: #FFFFFF;
  border-color: #A4262C;
}
switch:checked, check:checked, radio:checked {
  background-color: #0078D7;
  color: #FFFFFF;
}
scale highlight, progressbar progress { background-color: #0078D7; }
progressbar trough { background-color: #E3E3E3; border: 1px solid #D0D0D0; }
separator { background-color: #D0D0D0; }
scrollbar trough { background-color: #EEEEEE; }
scrollbar slider {
  background-color: #B8B8B8;
  border: 1px solid #B8B8B8;
  border-radius: 0;
}
tooltip {
  background-color: #E3E3E3;
  color: #1F1F1F;
  border: 1px solid #B8B8B8;
}
/* Windows 10 22H2 light-neutral taskbar surface. */
.xfce4-panel.background, #panel, .panel {
  background-color: rgba(243, 243, 243, 0.98);
  color: #1F1F1F;
  border-top: 1px solid #D0D0D0;
}
.xfce4-panel .tasklist button, #panel .panel-button {
  background-color: transparent;
  border-color: transparent;
  border-radius: 0;
  padding: 5px 10px;
  margin: 3px 3px;
}
.xfce4-panel .tasklist button:hover, #panel .panel-button:hover {
  background-color: #EAEAEA;
  border-color: #B8B8B8;
}
.xfce4-panel .tasklist button:checked, #panel .panel-button:checked {
  background-color: #E6F3FC;
  color: #1F1F1F;
  border-bottom: 2px solid #0078D7;
  border-radius: 0;
}
WIN10GTK3
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN */" "/* FLASH_WINDOWS10_LIGHT_OLED_GTK3_END */"

  target="$HOME/.config/gtk-4.0/gtk.css"
  style_tmp="$(mktemp "$HOME/.config/gtk-4.0/.flash-win10-gtk4.XXXXXX")"
  cat > "$style_tmp" <<'WIN10GTK4'
/* Windows 10 Light OLED — GTK4 light surfaces and Explorer layout. */
/* Theme color definitions are overridden in the base GTK4 stylesheet. */
window, dialog, window.background, .background, .view, textview,
listview, gridview, columnview, .sidebar, .navigation-sidebar {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
headerbar, .titlebar, .card {
  background-color: #EEEEEE;
  color: #1F1F1F;
  border-color: #D0D0D0;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #E3E3E3;
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
  padding: 6px 11px;
}
button:hover, row:hover {
  background-color: #EAEAEA;
  border-color: #B8B8B8;
}
button:checked, button:active, row:selected, listview row:selected {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
*:focus { outline-color: #0078D7; }
entry selection, textview text selection {
  background-color: #CDE8FF;
  color: #1F1F1F;
}
popover, menu, tooltip {
  background-color: rgba(246, 246, 246, 0.98);
  color: #1F1F1F;
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
button.suggested-action {
  background-color: #0078D7;
  color: #FFFFFF;
  border-color: #0078D7;
}
button.suggested-action:hover { background-color: #006CC1; color: #FFFFFF; }
separator { background-color: #D0D0D0; }
scrollbar trough { background-color: #EEEEEE; }
scrollbar slider { background-color: #B8B8B8; border-radius: 0; }
progressbar trough { background-color: #E3E3E3; border: 1px solid #D0D0D0; }
progressbar progress { background-color: #0078D7; }
.ThunarWindow .view, .ThunarWindow .standard-view,
.NautilusWindow .view, .DolphinView, .dolphin-view {
  background-color: #FFFFFF;
  color: #1F1F1F;
}
.ThunarWindow .sidebar-pane, .NautilusWindow .sidebar,
.DolphinSidebar, .places-panel {
  background-color: #F6F6F6;
  color: #1F1F1F;
}
WIN10GTK4
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN */" "/* FLASH_WINDOWS10_LIGHT_OLED_GTK4_END */"

  theme="$HOME/.themes/FLASH-Windows10-Light-OLED"
  if [[ -f "$theme/cinnamon/cinnamon.css" ]]; then
    cat >> "$theme/cinnamon/cinnamon.css" <<'WIN10CINNAMON'

/* FLASH Windows 10 Light OLED shell override. */
#panel, .panel, .panel-top, .panel-bottom, .panel-left, .panel-right {
  background-color: #FFFFFF;
  color: #1F1F1F;
  border-color: #D0D0D0;
}
#panel .panel-button, .panel .panel-button {
  color: #1F1F1F;
  border-radius: 0;
  padding: 4px 9px;
  transition-duration: 140ms;
}
#panel .panel-button:hover, .panel .panel-button:hover {
  color: #1F1F1F;
  background-color: #EAEAEA;
}
#panel .panel-button:checked, .panel .panel-button:checked {
  color: #1F1F1F;
  background-color: #E6F3FC;
  border-bottom: 2px solid #0078D7;
}
.popup-menu, .menu, .menu-background, .popup-menu-content,
.modal-dialog, .notification-applet, .calendar {
  color: #1F1F1F;
  background-color: rgba(246, 246, 246, 0.98);
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
.popup-menu-item, .menu-item {
  color: #1F1F1F;
  border-radius: 0;
}
.popup-menu-item:hover, .menu-item:hover,
.popup-menu-item:focus, .menu-item:focus {
  color: #1F1F1F;
  background-color: #CDE8FF;
}
WIN10CINNAMON
  fi
  if [[ -f "$theme/gnome-shell/gnome-shell.css" ]]; then
    cat >> "$theme/gnome-shell/gnome-shell.css" <<'WIN10GNOME'

/* FLASH Windows 10 Light OLED shell override. */
#panel {
  background-color: #FFFFFF;
  color: #1F1F1F;
  border-bottom: 1px solid #D0D0D0;
}
#panel .panel-button {
  color: #1F1F1F;
  border-radius: 0;
}
#panel .panel-button:hover {
  color: #1F1F1F;
  background-color: #EAEAEA;
}
#panel .panel-button:active, #panel .panel-button:checked {
  color: #1F1F1F;
  box-shadow: inset 0 -2px #0078D7;
}
.popup-menu, .calendar, .modal-dialog {
  color: #1F1F1F;
  background-color: rgba(246, 246, 246, 0.98);
  border: 1px solid #D0D0D0;
  border-radius: 0;
}
.popup-menu-item:hover, .popup-menu-item:focus {
  color: #1F1F1F;
  background-color: #CDE8FF;
}
WIN10GNOME
  fi

  write_windows10_xfce_gtk_theme || warn "Could not package the FLASH Windows 10 GTK metatheme; per-user GTK stylesheets remain active."
  apply_thunar_explorer_preferences
  info "Windows 10 Light OLED styling applied to GTK apps, native shells and file-manager surfaces."
}

copy_windows10_managed_css_block() {
  local source="$1" target="$2" start_marker="$3" end_marker="$4" temporary
  [[ -f "$source" && ! -L "$source" ]] || {
    warn "Cannot read the managed Windows 10 stylesheet source: $source"
    return 1
  }
  [[ ! -L "$target" ]] || {
    warn "Refusing to overwrite a symbolic-link Windows 10 stylesheet: $target"
    return 1
  }
  temporary="$(mktemp "${target}.flash-XXXXXX")" || return 1
  if ! awk -v start="$start_marker" -v end="$end_marker" '
      $0 == start { inside=1; found_start=1 }
      inside { print }
      $0 == end { inside=0; found_end=1 }
      END { if (!found_start || !found_end || inside) exit 2 }
    ' "$source" > "$temporary"; then
    rm -f -- "$temporary"
    warn "The managed Windows 10 stylesheet block is missing or incomplete in $source."
    return 1
  fi
  chmod 0644 "$temporary"
  mv -f -- "$temporary" "$target"
}

write_windows10_xfce_gtk_theme() {
  local root="$HOME/.themes/FLASH-Windows10-Light-OLED"
  local gtk3="$root/gtk-3.0/gtk.css"
  local gtk4="$root/gtk-4.0/gtk.css"
  if [[ -L "$HOME/.themes" || -L "$root" || -L "$root/index.theme" ||
        -L "$root/gtk-3.0" || -L "$root/gtk-4.0" ]]; then
    warn "Refusing to write the FLASH Windows 10 GTK theme through a symbolic-link path."
    return 1
  fi

  install -d -m 0755 "$root/gtk-3.0" "$root/gtk-4.0"
  copy_windows10_managed_css_block \
    "$HOME/.config/gtk-3.0/gtk.css" "$gtk3" \
    "/* FLASH_WINDOWS10_LIGHT_OLED_GTK3_BEGIN */" \
    "/* FLASH_WINDOWS10_LIGHT_OLED_GTK3_END */" || return 1
  copy_windows10_managed_css_block \
    "$HOME/.config/gtk-4.0/gtk.css" "$gtk4" \
    "/* FLASH_WINDOWS10_LIGHT_OLED_GTK4_BEGIN */" \
    "/* FLASH_WINDOWS10_LIGHT_OLED_GTK4_END */" || return 1

  cat > "$root/index.theme" <<'WINDOWS10GTKINDEX'
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=FLASH Arch Kali Mint OLED
Comment=Windows 10 22H2 light desktop surfaces, blue accents and square controls
Encoding=UTF-8
[X-GNOME-Metatheme]
GtkTheme=FLASH-Windows10-Light-OLED
MetacityTheme=FLASH-Windows10-Light-OLED
IconTheme=FLASH-Windows10-Light
CursorTheme=FLASH-Windows10-Cursors
WINDOWS10GTKINDEX
  chmod 0644 "$root/index.theme"
  info "Built the selectable FLASH Windows 10 GTK metatheme (GTK 3/4); Xfce can now activate its own theme instead of a stock fallback."
}

write_gtk2_theme() {
  local target="$HOME/.gtkrc-2.0" style_tmp
  style_tmp="$(mktemp "$HOME/.gtkrc-2.0.flash-XXXXXX")"
  cat > "$style_tmp" <<'GTK2'
# FLASH Windows 10 Light OLED — GTK2 monochrome palette
style "flash-windows10-light-oled" {
  bg[NORMAL] = "#FFFFFF"
  bg[ACTIVE] = "#EEEEEE"
  bg[PRELIGHT] = "#EAEAEA"
  bg[SELECTED] = "#CDE8FF"
  bg[INSENSITIVE] = "#EEEEEE"
  fg[NORMAL] = "#1F1F1F"
  fg[ACTIVE] = "#1F1F1F"
  fg[PRELIGHT] = "#1F1F1F"
  fg[SELECTED] = "#1F1F1F"
  fg[INSENSITIVE] = "#777F8B"
  base[NORMAL] = "#FFFFFF"
  base[ACTIVE] = "#EEEEEE"
  base[SELECTED] = "#CDE8FF"
  text[NORMAL] = "#1F1F1F"
  text[SELECTED] = "#1F1F1F"
}
gtk-font-name = "$UI_FONT 10"
class "*" style "flash-windows10-light-oled"
GTK2
  merge_managed_block "$target" "$style_tmp" "# FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK2_BEGIN" "# FLASH_WINDOWS10_LIGHT_OLED_EDITOR_GTK2_END"
}

write_xfce_terminal() {
  local file="$HOME/.config/xfce4/terminal/terminalrc"
  # Windows 10 Terminal-inspired light console: title/tab strip at the top,
  # steady I-beam caret, Segoe/Cascadia-family typography, white canvas and
  # the classic Windows console color set. All values remain per-user.
  ini_set "$file" Configuration ColorForeground '#1F1F1F'
  ini_set "$file" Configuration ColorBackground '#FFFFFF'
  ini_set "$file" Configuration ColorBold '#000000'
  ini_set "$file" Configuration ColorBoldUseDefault 'FALSE'
  ini_set "$file" Configuration ColorCursor '#0078D7'
  ini_set "$file" Configuration ColorCursorForeground '#FFFFFF'
  ini_set "$file" Configuration ColorSelection '#CDE8FF'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#FFFFFF;#C50F1F;#13A10E;#C19C00;#0078D7;#881798;#3A96DD;#1F1F1F;#767676;#E74856;#16C60C;#F9F1A5;#3B78FF;#B4009E;#61D6D6;#000000'
  ini_set "$file" Configuration FontName "$MONO_FONT 10"
  ini_set "$file" Configuration MiscUseSystemFont 'FALSE'
  ini_set "$file" Configuration MiscDefaultGeometry '100x30'
  ini_set "$file" Configuration MiscAlwaysShowTabs 'TRUE'
  ini_set "$file" Configuration MiscMenubarDefault 'FALSE'
  ini_set "$file" Configuration MiscToolbarDefault 'FALSE'
  ini_set "$file" Configuration MiscBordersDefault 'FALSE'
  ini_set "$file" Configuration MiscTabPosition 'GTK_POS_TOP'
  ini_set "$file" Configuration MiscCursorBlinks 'FALSE'
  ini_set "$file" Configuration MiscCursorShape 'TERMINAL_CURSOR_SHAPE_IBEAM'
  ini_set "$file" Configuration MiscMouseAutohide 'TRUE'
  ini_set "$file" Configuration MiscConfirmClose 'TRUE'
  ini_set "$file" Configuration MiscRightClickAction 'TERMINAL_RIGHT_CLICK_ACTION_CONTEXT_MENU'
  ini_set "$file" Configuration ScrollingLines '10000'
  ini_set "$file" Configuration ScrollingOnOutput 'FALSE'
  ini_set "$file" Configuration ScrollingOnKeystroke 'TRUE'
  ini_set "$file" Configuration ScrollingUnlimited 'FALSE'
  ini_set "$file" Configuration TitleMode 'TERMINAL_TITLE_REPLACE'
  ini_set "$file" Configuration TitleInitial 'Command Prompt'
}

write_mousepad_colorscheme() {
  local xml
  for directory in \
    "$HOME/.local/share/gtksourceview-3.0/styles" \
    "$HOME/.local/share/gtksourceview-4/styles" \
    "$HOME/.local/share/gtksourceview-5/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-4/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-5/styles"; do
    install -d -m 0700 "$directory"
    xml="$directory/flash-windows10-light-oled.xml"
    cat > "$xml" <<'MOUSEPAD'
<?xml version="1.0" encoding="UTF-8"?>
<style-scheme id="flash-windows10-light-oled" name="Windows 10 Light OLED" version="2.0">
  <author>FLASH Linux Tools</author>
  <_description>Bright white OLED canvas, dark text, classic Windows blue cursor and pale-blue selection.</_description>
  <color name="paper" value="#FFFFFF"/>
  <color name="ink" value="#1F1F1F"/>
  <color name="blue" value="#0078D7"/>
  <color name="muted" value="#666666"/>
  <color name="panel" value="#F3F3F3"/>
  <color name="selection" value="#CDE8FF"/>
  <color name="line" value="#F0F0F0"/>
  <style name="text" foreground="ink" background="paper"/>
  <style name="selection" foreground="#1F1F1F" background="selection"/>
  <style name="cursor" foreground="blue"/>
  <style name="def:link" foreground="#0063B1" underline="true"/>
  <style name="current-line" background="line"/>
  <style name="line-numbers" foreground="#777777" background="paper"/>
  <style name="current-line-number" foreground="#1F1F1F" background="line" bold="true"/>
  <style name="right-margin" foreground="#B8B8B8" background="paper"/>
  <style name="bracket-match" foreground="#1F1F1F" background="selection" bold="true"/>
  <style name="bracket-mismatch" foreground="#C50F1F" background="#FDE7E9" bold="true"/>
  <style name="search-match" foreground="#1F1F1F" background="#FFF2CC" bold="true"/>
  <style name="def:comment" foreground="#008000" italic="true"/>
  <style name="def:doc-comment" foreground="#008000" italic="true"/>
  <style name="def:doc-comment-element" foreground="#267F99"/>
  <style name="def:keyword" foreground="#0000FF" bold="true"/>
  <style name="def:statement" foreground="#AF00DB" bold="true"/>
  <style name="def:type" foreground="#267F99"/>
  <style name="def:builtin" foreground="#795E26"/>
  <style name="def:constant" foreground="#0070C1"/>
  <style name="def:string" foreground="#A31515"/>
  <style name="def:special-char" foreground="#C50F1F" bold="true"/>
  <style name="def:decimal" foreground="#098658"/>
  <style name="def:floating-point" foreground="#098658"/>
  <style name="def:identifier" foreground="#1F1F1F"/>
  <style name="def:function" foreground="#795E26"/>
  <style name="def:operator" foreground="#333333"/>
  <style name="def:preprocessor" foreground="#AF00DB"/>
  <style name="def:warning" foreground="#9A6700" bold="true"/>
  <style name="def:error" foreground="#C50F1F" bold="true"/>
  <style name="xml:element-name" foreground="#800000"/>
  <style name="xml:attribute-name" foreground="#FF0000"/>
  <style name="xml:attribute-value" foreground="#A31515"/>
  <style name="xml:tag" foreground="#800000"/>
  <style name="xml:comment" foreground="#008000" italic="true"/>
  <style name="xml:entity" foreground="#0070C1"/>
  <style name="sh:variable" foreground="#1F1F1F"/>
  <style name="sh:keyword" foreground="#0000FF" bold="true"/>
  <style name="sh:string" foreground="#A31515"/>
  <style name="sh:comment" foreground="#008000" italic="true"/>
  <style name="python:decimal" foreground="#098658"/>
  <style name="python:escape" foreground="#C50F1F" bold="true"/>
  <style name="python:module" foreground="#267F99"/>
</style-scheme>
MOUSEPAD
    chmod 0600 "$xml"
  done

  if command -v gsettings >/dev/null 2>&1 &&
     gsettings list-schemas 2>/dev/null | grep -Fxq 'org.xfce.mousepad.preferences.view'; then
    local schema='org.xfce.mousepad.preferences.view'
    if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq 'color-scheme'; then
      gsettings set "$schema" color-scheme 'flash-windows10-light-oled' ||
        warn "Could not select the FLASH Windows 10 Light OLED Mousepad color scheme."
    else
      warn "Mousepad is installed, but its color-scheme preference is unavailable."
    fi
    if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq 'show-line-numbers'; then
      gsettings set "$schema" show-line-numbers true ||
        warn "Could not enable Mousepad line numbers."
    fi
    if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq 'highlight-current-line'; then
      gsettings set "$schema" highlight-current-line true ||
        warn "Could not enable Mousepad current-line highlighting."
    fi
    # Mousepad is configured as a Windows 10 Notepad-style editor while
    # retaining useful source-editing behavior and its GTK SourceView palette.
    gsettings_set_if_available "$schema" font-name "$MONO_FONT 10"
    gsettings_set_if_available "$schema" use-default-monospace-font false
    gsettings_set_if_available "$schema" auto-indent true
    gsettings_set_if_available "$schema" insert-spaces true
    gsettings_set_if_available "$schema" tab-width 4
    gsettings_set_if_available "$schema" word-wrap true
    gsettings_set_if_available "$schema" match-braces true
    gsettings_set_if_available "$schema" show-right-margin false
    gsettings_set_if_available "$schema" right-margin-position 100
    local window_schema='org.xfce.mousepad.preferences.window'
    gsettings_set_if_available "$window_schema" always-show-tabs false
    gsettings_set_if_available "$window_schema" statusbar-visible true
    gsettings_set_if_available "$window_schema" toolbar-visible false
    gsettings_set_if_available "$window_schema" client-side-decorations true
    gsettings_set_if_available org.xfce.mousepad.preferences.file add-last-end-of-line true
    info "Mousepad configured with Windows 10 light surfaces, Cascadia/Consolas-style editor font, status bar and Notepad-like editing preferences."
  else
    warn "Mousepad GSettings schema is not installed; its Windows 10 Light OLED style file is staged for selection in Edit > Preferences > View."
  fi
}

gsettings_has_key() {
  local schema="$1" key="$2"
  command -v gsettings >/dev/null 2>&1 || return 1
  gsettings list-schemas 2>/dev/null | grep -Fxq "$schema" || return 1
  gsettings list-keys "$schema" 2>/dev/null | grep -Fxq "$key"
}

gsettings_set_if_available() {
  local schema="$1" key="$2" value="$3"
  if gsettings_has_key "$schema" "$key"; then
    gsettings set "$schema" "$key" "$value" >/dev/null 2>&1 ||
      warn "Could not set $schema:$key."
  fi
}

create_windows10_light_oled_svg_fallback() {
  local tmp
  install -d -m 0700 "$(dirname "$WALLPAPER_FILE")"
  if [[ -s "$WALLPAPER_FILE" ]] &&
     grep -q '<svg' "$WALLPAPER_FILE" &&
     grep -q 'viewBox="0 0 3840 2160"' "$WALLPAPER_FILE" &&
     grep -q "data-flash-windows10-light-oled-release=\"$WINDOWS10_RELEASE\"" "$WALLPAPER_FILE"; then
    return 0
  fi
  tmp="$(mktemp "${WALLPAPER_FILE}.XXXXXX")" || return 1
  cat > "$tmp" <<'WINDOWS10LIGHTSVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3840 2160" width="3840" height="2160" data-flash-windows10-light-oled-release="22H2">
  <title>FLASH Windows 10 Light OLED 4K desktop wallpaper</title>
  <defs>
    <linearGradient id="paper" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/>
      <stop offset="0.62" stop-color="#F8FBFF"/>
      <stop offset="1" stop-color="#EAF4FF"/>
    </linearGradient>
    <linearGradient id="blue" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#55B9F5"/>
      <stop offset="0.48" stop-color="#0078D7"/>
      <stop offset="1" stop-color="#005A9E"/>
    </linearGradient>
    <linearGradient id="blue-light" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#BFE6FF"/>
      <stop offset="1" stop-color="#1689E8"/>
    </linearGradient>
    <linearGradient id="ribbon" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#D9EEFF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#A9D9FF" stop-opacity=".7"/>
      <stop offset="1" stop-color="#D9EEFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="soft-shadow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="30"/>
    </filter>
  </defs>
  <rect width="3840" height="2160" fill="url(#paper)"/>
  <circle cx="2980" cy="370" r="700" fill="#D9EEFF" opacity=".28"/>
  <path d="M0 1660 C760 1510 1260 1280 1970 1100 C2630 930 3170 680 3840 430 L3840 720 C3180 970 2710 1180 2040 1370 C1320 1580 770 1790 0 1940 Z" fill="url(#ribbon)"/>
  <path d="M0 1840 C760 1660 1350 1450 2060 1240 C2760 1040 3250 850 3840 620" fill="none" stroke="#C9E6FB" stroke-width="12" opacity=".72"/>
  <g transform="translate(1920 565) skewY(-8)">
    <rect x="95" y="130" width="900" height="760" rx="8" fill="#0078D7" opacity=".13" filter="url(#soft-shadow)"/>
    <path d="M130 190 L520 125 L520 480 L130 540 Z" fill="url(#blue-light)"/>
    <path d="M555 118 L960 52 L960 415 L555 478 Z" fill="url(#blue)"/>
    <path d="M130 585 L520 525 L520 900 L130 963 Z" fill="url(#blue)"/>
    <path d="M555 515 L960 452 L960 820 L555 885 Z" fill="url(#blue-light)"/>
    <path d="M130 190 L520 125 L520 480 L130 540 Z" fill="none" stroke="#FFFFFF" stroke-opacity=".72" stroke-width="7"/>
    <path d="M555 118 L960 52 L960 415 L555 478 Z" fill="none" stroke="#DDF2FF" stroke-opacity=".8" stroke-width="7"/>
  </g>
  <path d="M0 0 H3840 V2160 H0 Z" fill="none" stroke="#D6EAF8" stroke-width="4"/>
</svg>
WINDOWS10LIGHTSVG
  if grep -q '<svg' "$tmp" &&
     grep -q 'viewBox="0 0 3840 2160"' "$tmp" &&
     grep -q "data-flash-windows10-light-oled-release=\"$WINDOWS10_RELEASE\"" "$tmp"; then
    mv -f -- "$tmp" "$WALLPAPER_FILE"
    chmod 0644 "$WALLPAPER_FILE"
    info "Generated the FLASH Windows 10 Light OLED 4K wallpaper locally."
    return 0
  fi
  rm -f -- "$tmp"
  warn "The generated Windows 10 Light OLED wallpaper failed SVG validation; the existing desktop background was left unchanged."
  return 1
}

jpeg_is_3840x2160() {
  local image="$1"
  [[ -s "$image" && -f "$image" ]] || return 1
  command -v python3 >/dev/null 2>&1 || return 1
  python3 - "$image" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
try:
    if path.stat().st_size < 4096 or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("unexpected JPEG file size")
    data = path.read_bytes()
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("not a JPEG stream")
    i = 2
    sof = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in {0xD8, 0xD9, 0x01, *range(0xD0, 0xD8)}:
            continue
        if i + 2 > len(data):
            break
        length = int.from_bytes(data[i:i + 2], "big")
        if length < 2 or i + length > len(data):
            break
        if marker in sof and length >= 7:
            height = int.from_bytes(data[i + 3:i + 5], "big")
            width = int.from_bytes(data[i + 5:i + 7], "big")
            sys.exit(0 if (width, height) == (3840, 2160) else 1)
        i += length
except (OSError, ValueError):
    pass
sys.exit(1)
PY
}

create_windows10_light_oled_wallpaper() {
  local source tmp local_image
  install -d -m 0700 "$(dirname "$WINDOWS10_DEFAULT_WALLPAPER_FILE")"
  WINDOWS10_ACTIVE_WALLPAPER="$WINDOWS10_DEFAULT_WALLPAPER_FILE"

  if jpeg_is_3840x2160 "$WINDOWS10_DEFAULT_WALLPAPER_FILE"; then
    info "Validated the cached Windows 10 Hero wallpaper at exactly 3840x2160."
    return 0
  fi

  # Prefer the Windows 10 1903+ light-theme Hero original. It is not stored in
  # this repository; the user's machine downloads a validated 4K JPEG.
  for source in "$WINDOWS10_DEFAULT_WALLPAPER_URL" "$WINDOWS10_DEFAULT_WALLPAPER_MIRROR"; do
    tmp="$(mktemp "$WINDOWS10_DEFAULT_WALLPAPER_FILE.XXXXXX")" || return 1
    if command -v curl >/dev/null 2>&1; then
      curl -fsSL --retry 2 --connect-timeout 10 --max-time 150 \
        --proto '=https' --tlsv1.2 "$source" -o "$tmp" >/dev/null 2>&1 || true
    elif command -v wget >/dev/null 2>&1; then
      wget --https-only --tries=2 --timeout=45 -O "$tmp" "$source" >/dev/null 2>&1 || true
    fi
    if jpeg_is_3840x2160 "$tmp"; then
      mv -f -- "$tmp" "$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      chmod 0644 "$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      WINDOWS10_ACTIVE_WALLPAPER="$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      info "Downloaded and validated the Windows 10 4K Hero wallpaper (3840x2160)."
      return 0
    fi
    rm -f -- "$tmp"
  done

  # If offline, reuse the authentic 4K image shipped by Kali Undercover when it
  # exists. Do not copy any external artwork into this repository.
  for local_image in \
    /usr/share/kali-undercover/backgrounds/Windows-10_org.jpg \
    /usr/share/kali-undercover/backgrounds/Windows-10.jpg \
    /mnt/c/Windows/Web/4K/Wallpaper/Windows/img0_3840x2160.jpg; do
    if jpeg_is_3840x2160 "$local_image"; then
      cp -f -- "$local_image" "$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      chmod 0644 "$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      WINDOWS10_ACTIVE_WALLPAPER="$WINDOWS10_DEFAULT_WALLPAPER_FILE"
      info "Reused an existing Windows 10 4K Hero wallpaper from this machine."
      return 0
    fi
  done

  # The local SVG is used only as a network-failure fallback when no validated
  # Windows 10 3840x2160 JPEG is already present on the machine.
  if create_windows10_light_oled_svg_fallback; then
    WINDOWS10_ACTIVE_WALLPAPER="$WALLPAPER_FILE"
    warn "The Windows 10 4K JPEG could not be retrieved; using the locally generated 4K SVG fallback."
    return 0
  fi
  warn "No valid Windows 10 wallpaper could be prepared; the existing desktop background was left untouched."
  return 1
}

apply_xfce_wallpaper() {
  local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}" property applied=0
  if [[ "$desktop" != *XFCE* && "$desktop" != *xfce* ]] &&
     ! pgrep -x xfce4-panel >/dev/null 2>&1 &&
     ! pgrep -x xfdesktop >/dev/null 2>&1 &&
     [[ "$DESKTOP_OVERRIDE" != "xfce" ]]; then
    return 0
  fi
  [[ -n "$WINDOWS10_ACTIVE_WALLPAPER" && -s "$WINDOWS10_ACTIVE_WALLPAPER" ]] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  while IFS= read -r property; do
    case "$property" in
      */last-image)
        xfconf_set xfce4-desktop "$property" "$WINDOWS10_ACTIVE_WALLPAPER" string &&
          applied=1 || warn "Could not set Xfce wallpaper property $property."
        ;;
      */image-style)
        xfconf_set xfce4-desktop "$property" 5 int ||
          warn "Could not set Xfce wallpaper scaling property $property."
        ;;
    esac
  done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
  if (( applied )); then
    info "Applied the Windows 10 Light OLED wallpaper to existing Xfce monitor/workspace slots."
  else
    warn "Xfce exposes no existing wallpaper slots; its wallpaper configuration was left unchanged."
  fi
}


detect_desktop() {
  local session
  session="$(printf '%s %s %s' "${XDG_CURRENT_DESKTOP:-}" "${XDG_SESSION_DESKTOP:-}" "${DESKTOP_SESSION:-}" | tr '[:upper:]' '[:lower:]')"
  case "$session" in
    *cinnamon*|*x-cinnamon*) printf 'cinnamon\n' ;;
    *plasma*|*kde*) printf 'plasma\n' ;;
    *gnome*) printf 'gnome\n' ;;
    *xfce*) printf 'xfce\n' ;;
    *mate*) printf 'mate\n' ;;
    *)
      if pgrep -x cinnamon >/dev/null 2>&1 || pgrep -x cinnamon-session >/dev/null 2>&1; then
        printf 'cinnamon\n'
      elif pgrep -x plasmashell >/dev/null 2>&1; then
        printf 'plasma\n'
      elif pgrep -x gnome-shell >/dev/null 2>&1; then
        printf 'gnome\n'
      elif pgrep -x xfce4-panel >/dev/null 2>&1 || pgrep -x xfdesktop >/dev/null 2>&1; then
        printf 'xfce\n'
      elif pgrep -x mate-session >/dev/null 2>&1; then
        printf 'mate\n'
      else
        printf 'generic\n'
      fi
      ;;
  esac
}


write_windows10_light_oled_kde_colorscheme() {
  local file="$HOME/.local/share/color-schemes/FLASH-Windows10-Light-OLED.colors"
  install -d -m 0700 "$(dirname "$file")"
  cat > "$file" <<'WIN10KDE'
[General]
Name=FLASH Arch Kali Mint OLED
ColorScheme=FLASH-Windows10-Light-OLED

[Colors:Window]
BackgroundAlternate=245,245,245
BackgroundNormal=255,255,255
DecorationFocus=0,120,215
DecorationHover=0,108,193
ForegroundActive=31,31,31
ForegroundInactive=102,102,102
ForegroundLink=0,120,215
ForegroundNegative=197,15,31
ForegroundNeutral=193,156,0
ForegroundNormal=31,31,31
ForegroundPositive=16,124,16
ForegroundVisited=102,102,102

[Colors:View]
BackgroundAlternate=245,245,245
BackgroundNormal=255,255,255
DecorationFocus=0,120,215
DecorationHover=0,108,193
ForegroundActive=31,31,31
ForegroundInactive=102,102,102
ForegroundLink=0,120,215
ForegroundNegative=197,15,31
ForegroundNeutral=193,156,0
ForegroundNormal=31,31,31
ForegroundPositive=16,124,16
ForegroundVisited=102,102,102

[Colors:Button]
BackgroundAlternate=232,232,232
BackgroundNormal=244,244,244
DecorationFocus=0,120,215
DecorationHover=0,108,193
ForegroundActive=31,31,31
ForegroundInactive=102,102,102
ForegroundLink=0,120,215
ForegroundNegative=197,15,31
ForegroundNeutral=193,156,0
ForegroundNormal=31,31,31
ForegroundPositive=16,124,16
ForegroundVisited=102,102,102

[Colors:Selection]
BackgroundAlternate=205,232,255
BackgroundNormal=205,232,255
DecorationFocus=0,120,215
DecorationHover=0,120,215
ForegroundActive=31,31,31
ForegroundInactive=31,31,31
ForegroundLink=0,90,158
ForegroundNegative=160,0,20
ForegroundNeutral=140,100,0
ForegroundNormal=31,31,31
ForegroundPositive=0,100,0
ForegroundVisited=80,60,120

[Colors:Tooltip]
BackgroundAlternate=250,250,250
BackgroundNormal=250,250,250
DecorationFocus=0,120,215
DecorationHover=0,108,193
ForegroundActive=31,31,31
ForegroundInactive=102,102,102
ForegroundLink=0,120,215
ForegroundNegative=197,15,31
ForegroundNeutral=193,156,0
ForegroundNormal=31,31,31
ForegroundPositive=16,124,16
ForegroundVisited=102,102,102

[WM]
activeBackground=245,245,245
activeBlend=31,31,31
activeForeground=31,31,31
inactiveBackground=235,235,235
inactiveBlend=102,102,102
inactiveForeground=102,102,102
WIN10KDE
  chmod 0600 "$file"
}

apply_plasma_appearance() {
  local kwrite="" animation_factor=1.0
  case "$MOTION_PROFILE" in
    balanced) animation_factor=0.65 ;;
    reduced) animation_factor=0 ;;
  esac
  write_windows10_light_oled_kde_colorscheme
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig6)"
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig5)"
  fi
  if [[ -n "$kwrite" ]]; then
    "$kwrite" --file kdeglobals --group General --key ColorScheme "FLASH-Windows10-Light-OLED" ||
      warn "Could not set the Windows 10 Light OLED Plasma color scheme."
    "$kwrite" --file kdeglobals --group General --key AccentColor "0,120,215" ||
      warn "Could not set the Windows 10 blue accent."
    # Windows 10 icon theme and pointer settings use KDE native config files.
    if command -v kwriteconfig6 >/dev/null 2>&1; then
      kwriteconfig6 --file kdeglobals --group Icons --key Theme "$WINDOWS10_ICON_THEME" || warn "Could not set the Windows 10 Plasma icon theme."
      kwriteconfig6 --file kcminputrc --group Mouse --key cursorTheme "$WINDOWS10_CURSOR_THEME" || warn "Could not set the Windows-style Plasma pointer theme."
      kwriteconfig6 --file kcminputrc --group Mouse --key cursorSize 24 || warn "Could not set the Windows-style Plasma pointer size."
    elif command -v kwriteconfig5 >/dev/null 2>&1; then
      kwriteconfig5 --file kdeglobals --group Icons --key Theme "$WINDOWS10_ICON_THEME" || warn "Could not set the Windows 10 Plasma icon theme."
      kwriteconfig5 --file kcminputrc --group Mouse --key cursorTheme "$WINDOWS10_CURSOR_THEME" || warn "Could not set the Windows-style Plasma pointer theme."
      kwriteconfig5 --file kcminputrc --group Mouse --key cursorSize 24 || warn "Could not set the Windows-style Plasma pointer size."
    fi
    "$kwrite" --file kdeglobals --group KDE --key AnimationDurationFactor "$animation_factor" ||
      warn "Could not set the Plasma animation duration."
  else
    ini_set "$HOME/.config/kdeglobals" General ColorScheme "FLASH-Windows10-Light-OLED"
    ini_set "$HOME/.config/kdeglobals" General AccentColor "0,120,215"
    ini_set "$HOME/.config/kdeglobals" KDE AnimationDurationFactor "$animation_factor"
  fi
  if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme "FLASH-Windows10-Light-OLED" ||
      warn "Plasma could not activate the new color scheme immediately; it remains installed."
  else
    warn "plasma-apply-colorscheme is unavailable; the color scheme is installed and selected in kdeglobals."
  fi
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true || warn "Could not enable KWin blur for transient flyouts."
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwriteconfig5 --file kwinrc --group Plugins --key blurEnabled true || warn "Could not enable KWin blur for transient flyouts."
  fi
  if [[ -n "$WINDOWS10_ACTIVE_WALLPAPER" && -s "$WINDOWS10_ACTIVE_WALLPAPER" ]] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
    plasma-apply-wallpaperimage "$WINDOWS10_ACTIVE_WALLPAPER" ||
      warn "Plasma wallpaper could not be changed; the existing wallpaper was left in place."
  fi
  info "KDE Plasma configured with Windows 10 Light OLED Qt surfaces, classic blue accent and native KWin composition."
}

write_cinnamon_theme() {
  local theme="$HOME/.themes/FLASH-Windows10-Light-OLED"
  install -d -m 0700 "$theme/cinnamon" "$theme/gnome-shell"
  cat > "$theme/index.theme" <<'CINNAMONINDEX'
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=FLASH Arch Kali Mint OLED
Comment=Windows 10 light neutral shell styling and classic blue accent
CINNAMONINDEX
  chmod 0644 "$theme/index.theme"
  cat > "$theme/cinnamon/metadata.json" <<'CINNAMONMETA'
{
  "uuid": "FLASH-Windows10-Light-OLED",
  "name": "FLASH Windows 10 Light OLED",
  "description": "Windows 10 light neutral Cinnamon panel, menus and applets",
  "author": "FLASH",
  "version": "1.0"
}
CINNAMONMETA
  chmod 0644 "$theme/cinnamon/metadata.json"
  cat > "$theme/cinnamon/cinnamon.css" <<'CINNAMONCSS'
/* FLASH Windows 10 Light OLED — Cinnamon desktop shell */
#panel, .panel, .panel-top, .panel-bottom, .panel-left, .panel-right {
  background-color: #FFFFFF;
  color: #1F1F1F;
  border-color: #D0D0D0;
}
#panel .panel-button, .panel .panel-button {
  color: #1F1F1F;
  border: 0;
  background-color: transparent;
  transition-duration: 160ms;
}
#panel .panel-button:hover, .panel .panel-button:hover {
  color: #1F1F1F;
  background-color: #EAEAEA;
}
#panel .panel-button:checked, .panel .panel-button:checked {
  color: #1F1F1F;
  background-color: #E3E3E3;
  border-bottom: 2px solid #0078D7;
}
.popup-menu, .menu, .menu-background, .popup-menu-content {
  color: #1F1F1F;
  background-color: #F6F6F6;
  border: 1px solid #CDE8FF;
}
.popup-menu-item, .menu-item {
  color: #1F1F1F;
  background-color: transparent;
}
.popup-menu-item:hover, .menu-item:hover,
.popup-menu-item:focus, .menu-item:focus {
  color: #1F1F1F;
  background-color: #CDE8FF;
}
.popup-menu-item:active, .menu-item:active {
  color: #1F1F1F;
}
.modal-dialog, .notification-applet, .calendar {
  color: #1F1F1F;
  background-color: #F6F6F6;
  border-color: #CDE8FF;
}
CINNAMONCSS
  chmod 0644 "$theme/cinnamon/cinnamon.css"
  cat > "$theme/gnome-shell/gnome-shell.css" <<'GNOMESHELL'
/* Optional GNOME User Themes extension stylesheet. */
#panel {
  background-color: #FFFFFF;
  color: #1F1F1F;
  border-bottom: 1px solid #D0D0D0;
}
#panel .panel-button:hover {
  color: #1F1F1F;
  background-color: #EAEAEA;
}
#panel .panel-button:active,
#panel .panel-button:checked {
  color: #1F1F1F;
}
.popup-menu {
  color: #1F1F1F;
  background-color: #F6F6F6;
  border: 1px solid #CDE8FF;
}
.popup-menu-item:hover {
  color: #1F1F1F;
  background-color: #CDE8FF;
}
GNOMESHELL
  chmod 0644 "$theme/gnome-shell/gnome-shell.css"
}

apply_cinnamon_appearance() {
  gsettings_set_if_available org.cinnamon.theme name "'FLASH-Windows10-Light-OLED'"
  gsettings_set_if_available org.cinnamon.desktop.interface enable-animations "$GTK_ANIMATIONS_BOOL"
  gsettings_set_if_available org.cinnamon.desktop.interface gtk-enable-animations "$GTK_ANIMATIONS_BOOL"
  gsettings_set_if_available org.cinnamon.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface icon-theme "'$WINDOWS10_ICON_THEME'"
  gsettings_set_if_available org.cinnamon.desktop.interface cursor-theme "'$WINDOWS10_CURSOR_THEME'"
  gsettings_set_if_available org.cinnamon.desktop.interface cursor-size "$WINDOWS10_CURSOR_SIZE"
  if [[ -n "$WINDOWS10_ACTIVE_WALLPAPER" && -s "$WINDOWS10_ACTIVE_WALLPAPER" ]]; then
    local escaped uri
    escaped="${WINDOWS10_ACTIVE_WALLPAPER//%/%25}"
    escaped="${escaped// /%20}"
    escaped="${escaped//#/%23}"
    uri="file://$escaped"
    gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
    gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
    gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#FFFFFF'"
    gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#FFFFFF'"
    gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"
  fi
  info "Cinnamon shell configured with the Windows 10 Light OLED theme."
}

apply_gsettings_appearance() {
  local uri escaped
  # Preserve the user's installed GTK, icon and cursor themes. FLASH styles
  # application surfaces in per-user GTK CSS and only adjusts typography.
  gsettings_set_if_available org.gnome.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.gnome.desktop.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.gnome.desktop.interface icon-theme "'$WINDOWS10_ICON_THEME'"
  gsettings_set_if_available org.gnome.desktop.interface cursor-theme "'$WINDOWS10_CURSOR_THEME'"
  gsettings_set_if_available org.gnome.desktop.interface cursor-size "$WINDOWS10_CURSOR_SIZE"
  gsettings_set_if_available org.mate.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.mate.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.mate.interface icon-theme "'$WINDOWS10_ICON_THEME'"
  gsettings_set_if_available org.mate.interface cursor-theme "'$WINDOWS10_CURSOR_THEME'"
  gsettings_set_if_available org.mate.interface cursor-size "$WINDOWS10_CURSOR_SIZE"
  gsettings_set_if_available org.cinnamon.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface icon-theme "'$WINDOWS10_ICON_THEME'"
  gsettings_set_if_available org.cinnamon.desktop.interface cursor-theme "'$WINDOWS10_CURSOR_THEME'"
  gsettings_set_if_available org.cinnamon.desktop.interface cursor-size "$WINDOWS10_CURSOR_SIZE"

  [[ -n "$WINDOWS10_ACTIVE_WALLPAPER" && -s "$WINDOWS10_ACTIVE_WALLPAPER" ]] || return 0
  escaped="${WINDOWS10_ACTIVE_WALLPAPER//%/%25}"
  escaped="${escaped// /%20}"
  escaped="${escaped//#/%23}"
  uri="file://$escaped"

  gsettings_set_if_available org.gnome.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-uri-dark "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.gnome.desktop.background primary-color "'#FFFFFF'"
  gsettings_set_if_available org.gnome.desktop.background secondary-color "'#FFFFFF'"
  gsettings_set_if_available org.gnome.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#FFFFFF'"
  gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#FFFFFF'"
  gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.mate.background picture-filename "'$WINDOWS10_ACTIVE_WALLPAPER'"
  gsettings_set_if_available org.mate.background picture-options "'zoom'"
  gsettings_set_if_available org.mate.background primary-color "'#FFFFFF'"
  gsettings_set_if_available org.mate.background secondary-color "'#FFFFFF'"
  gsettings_set_if_available org.mate.background color-shading-type "'solid'"
}

apply_gnome_light_preference() {
  if gsettings_has_key org.gnome.desktop.interface color-scheme; then
    gsettings set org.gnome.desktop.interface color-scheme prefer-light ||
      warn "Could not set the GNOME light color preference."
  fi
  # GNOME's supported blue accent is the closest native monochrome option.
  gsettings_set_if_available org.gnome.desktop.interface accent-color "'blue'"
  # Shell themes are not activated unless the user enables them separately.
}

apply_motion_profile() {
  case "$SELECTED_DESKTOP" in
    gnome)
      gsettings_set_if_available org.gnome.desktop.interface enable-animations "$GTK_ANIMATIONS_BOOL"
      ;;
    cinnamon)
      gsettings_set_if_available org.cinnamon.desktop.interface enable-animations "$GTK_ANIMATIONS_BOOL"
      ;;
    mate)
      gsettings_set_if_available org.mate.interface gtk-enable-animations "$GTK_ANIMATIONS_BOOL"
      ;;
    xfce)
      xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool ||
        warn "Could not set Xfce GTK animation preference."
      xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool ||
        warn "Could not set Xfce cursor blink preference."
      ;;
    plasma)
      # Plasma owns its own compositor animation policy; leave it untouched.
      ;;
  esac
  info "Motion profile applied: $MOTION_PROFILE (GTK animations=$GTK_ANIMATIONS_BOOL, transitions=$CSS_TRANSITION_DURATION)."
}

apply_desktop_specific() {
  # Windows 10 Light OLED hierarchy: quiet navigation groups, visible state cues,
  # layered monochrome surfaces and consistent active/selected states; Linux-native only.
  local selected="$DESKTOP_OVERRIDE"
  if [[ "$selected" == "auto" ]]; then
    selected="$(detect_desktop)"
  fi
  case "$selected" in
    cinnamon|gnome) write_cinnamon_theme ;;
  esac
  case "$selected" in
    plasma)
      apply_plasma_appearance
      ;;
    cinnamon)
      apply_cinnamon_appearance
      ;;
    gnome)
      gsettings_set_if_available org.gnome.shell.extensions.user-theme name "'FLASH-Windows10-Light-OLED'"
      ;;
    xfce)
      apply_xfce_appearance
      apply_xfce_wallpaper
      apply_xfce_windows10_taskbar
      ;;
    mate)
      ;;
    generic)
      ;;
    *)
      die "Unsupported desktop '$selected'. Choose auto, xfce, plasma, gnome, cinnamon, or mate."
      ;;
  esac
  # Shared GTK preferences and wallpaper should also be consistent on Plasma,
  # Xfce and MATE sessions that expose the GNOME background/interface schemas.
  apply_gsettings_appearance
  # Keep the light preference aligned for GTK apps on every supported session.
  apply_gnome_light_preference
  SELECTED_DESKTOP="$selected"
  info "Desktop profile selected: $SELECTED_DESKTOP"
}

download_performance_installer() {
  local destination="$1"
  download_flash_repo_file "flash-performance-tuner-install.sh" "main" "$destination" || return 1
  [[ -s "$destination" ]] || return 1
  grep -Fqx '# FLASH_PERFORMANCE_TUNER_INSTALLER_V1' "$destination" || {
    error "Downloaded performance installer identity check failed."
    return 1
  }
  bash -n "$destination" || {
    error "Downloaded performance installer failed Bash syntax validation."
    return 1
  }
  return 0
}

run_performance_installer() {
  local action="${1:-install}" temporary result=0
  command -v systemctl >/dev/null 2>&1 || {
    error "systemd is required for the persistent adaptive performance service."
    return 1
  }
  command -v sudo >/dev/null 2>&1 || {
    error "sudo is required to install or restore system CPU policy."
    return 1
  }
  temporary="$(mktemp "${TMPDIR:-/tmp}/flash-performance-installer.XXXXXX")" || {
    error "Could not create temporary installer file."
    return 1
  }
  if ! download_performance_installer "$temporary"; then
    rm -f -- "$temporary"
    error "Could not download and validate the FLASH performance installer. No system settings were changed."
    return 1
  fi
  info "Performance installer identity and Bash syntax validated."
  if ! sudo -v; then
    rm -f -- "$temporary"
    error "Administrator authorization was not granted. No system settings were changed."
    return 1
  fi
  if sudo bash "$temporary" "$action"; then
    result=0
  else
    result=$?
  fi
  rm -f -- "$temporary"
  return "$result"
}

enable_performance_tuner() {
  if systemctl is-active --quiet flash-performance-tuner.service 2>/dev/null; then
    info "FLASH Adaptive Performance Tuner is already active; existing CPU policy ownership is preserved."
    return 0
  fi
  run_performance_installer install || {
    error "Could not enable the adaptive performance service. Windows 10 theme remains applied."
    return 1
  }
  if systemctl is-active --quiet flash-performance-tuner.service 2>/dev/null; then
    info "Adaptive CPU/RAM/swap and supported DWM/Picom thread tuning is active."
    info "Governor and EPP selection remains thermal-aware and respects other power managers."
    return 0
  fi
  error "Performance installer returned, but flash-performance-tuner.service is not active."
  return 1
}

restore_performance_tuner() {
  if ! systemctl is-active --quiet flash-performance-tuner.service 2>/dev/null &&
     ! systemctl is-enabled --quiet flash-performance-tuner.service 2>/dev/null; then
    warn "FLASH Adaptive Performance Tuner is not active or enabled; nothing to restore."
    return 0
  fi
  run_performance_installer --uninstall || {
    error "Performance tuner uninstall/restore failed. Inspect its service and logs."
    return 1
  }
  info "FLASH Adaptive Performance Tuner removed; its managed CPU, power-profile, thread-priority and swappiness values were restored where still owned by FLASH."
}



install_autostart() {
  [[ -x "$INSTALL_PATH" ]] || die "Cannot enable login apply: installed command is missing at $INSTALL_PATH."
  install -d -m 0755 "$AUTOSTART_DIR" "$(dirname "$AUTOSTART_WRAPPER")"
  cat > "$AUTOSTART_WRAPPER" <<EOF
#!/usr/bin/env bash
# FLASH Arch × Kali × Mint OLED — apply after the graphical desktop session starts.
FLASH_MOTION="$MOTION_PROFILE"
export FLASH_MOTION
FLASH_DESKTOP="$DESKTOP_OVERRIDE" FLASH_OLED_AUTOSTART=1 "$INSTALL_PATH" apply --motion "\$FLASH_MOTION" >/dev/null 2>&1 || true
if [[ -x "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" ]] && grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$HOME/.local/bin/flash-kali-animated-wallpaper.sh"; then
  if [[ "\$FLASH_MOTION" == "reduced" ]]; then
    "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" stop >/dev/null 2>&1 || true
  else
    "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" start >/dev/null 2>&1 || true
  fi
fi
EOF
  chmod 0755 "$AUTOSTART_WRAPPER"
  cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH Arch Kali Mint OLED
Comment=Re-apply the Arch/Kali/Mint true OLED dark desktop at login
Exec="$AUTOSTART_WRAPPER"
Terminal=false
X-GNOME-Autostart-enabled=true
NoDisplay=true
EOF
  chmod 0644 "$AUTOSTART_FILE"
  info "Automatic desktop-login apply enabled: $AUTOSTART_FILE"
}

remove_autostart() {
  rm -f -- "$AUTOSTART_FILE" "$AUTOSTART_WRAPPER"
}


arch_theme_available() {
  local candidate="$1"
  [[ -d "$HOME/.themes/$candidate" || -d "$HOME/.local/share/themes/$candidate" || -d "/usr/share/themes/$candidate" ]]
}

arch_icon_available() {
  local candidate="$1"
  [[ -d "$HOME/.icons/$candidate" || -d "$HOME/.local/share/icons/$candidate" || -d "/usr/share/icons/$candidate" ]]
}

arch_xfwm_available() {
  local candidate="$1" directory
  for directory in "$HOME/.themes" "$HOME/.local/share/themes" /usr/share/themes; do
    [[ -d "$directory/$candidate/xfwm4" ]] && return 0
  done
  return 1
}

choose_arch_kali_mint_assets() {
  local distro=""
  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    distro="$ID"
  fi

  case "$distro" in
    kali)
      for candidate in Kali-Dark Arc-Dark Mint-Y-Dark-Aqua Adwaita-dark; do
        if arch_theme_available "$candidate"; then NATIVE_GTK_THEME="$candidate"; break; fi
      done
      for candidate in Flat-Remix-Blue-Dark Papirus-Dark Adwaita; do
        if arch_icon_available "$candidate"; then NATIVE_ICON_THEME="$candidate"; break; fi
      done
      ;;
    linuxmint)
      for candidate in Mint-Y-Dark-Aqua Mint-Y-Dark Arc-Dark Adwaita-dark; do
        if arch_theme_available "$candidate"; then NATIVE_GTK_THEME="$candidate"; break; fi
      done
      for candidate in Mint-Y-Dark Papirus-Dark Adwaita; do
        if arch_icon_available "$candidate"; then NATIVE_ICON_THEME="$candidate"; break; fi
      done
      ;;
    arch|manjaro|endeavouros)
      for candidate in Arc-Dark Adwaita-dark Breeze-Dark; do
        if arch_theme_available "$candidate"; then NATIVE_GTK_THEME="$candidate"; break; fi
      done
      for candidate in Papirus-Dark Adwaita; do
        if arch_icon_available "$candidate"; then NATIVE_ICON_THEME="$candidate"; break; fi
      done
      ;;
    *)
      for candidate in Kali-Dark Arc-Dark Mint-Y-Dark-Aqua Adwaita-dark; do
        if arch_theme_available "$candidate"; then NATIVE_GTK_THEME="$candidate"; break; fi
      done
      for candidate in Flat-Remix-Blue-Dark Papirus-Dark Mint-Y-Dark Adwaita; do
        if arch_icon_available "$candidate"; then NATIVE_ICON_THEME="$candidate"; break; fi
      done
      ;;
  esac

  for candidate in Bibata-Modern-Ice Breeze_Snow Adwaita DMZ-White; do
    if arch_icon_available "$candidate"; then NATIVE_CURSOR_THEME="$candidate"; break; fi
  done
  for candidate in Kali-Dark Arc-Dark Mint-Y-Dark Default; do
    if arch_xfwm_available "$candidate"; then NATIVE_XFWM_THEME="$candidate"; break; fi
  done

  # On Xfce, preserve the existing Kali icon/cursor identity whenever the
  # selected theme still exists locally. Only the GTK chrome is switched to
  # an installed dark variant when the current GTK theme is not already dark.
  if command -v xfconf-query >/dev/null 2>&1; then
    local current_icon current_cursor current_gtk current_wm
    current_icon="$(xfconf-query -c xsettings -p /Net/IconThemeName 2>/dev/null || true)"
    current_cursor="$(xfconf-query -c xsettings -p /Gtk/CursorThemeName 2>/dev/null || true)"
    current_gtk="$(xfconf-query -c xsettings -p /Net/ThemeName 2>/dev/null || true)"
    current_wm="$(xfconf-query -c xfwm4 -p /general/theme 2>/dev/null || true)"
    if [[ -n "$current_icon" ]] && arch_icon_available "$current_icon"; then
      NATIVE_ICON_THEME="$current_icon"
    fi
    if [[ -n "$current_cursor" ]] && arch_icon_available "$current_cursor"; then
      NATIVE_CURSOR_THEME="$current_cursor"
    fi
    if [[ "$current_gtk" == *Dark* || "$current_gtk" == *dark* ]]; then
      if arch_theme_available "$current_gtk"; then NATIVE_GTK_THEME="$current_gtk"; fi
    fi
    if [[ -n "$current_wm" && ( "$current_wm" == *Dark* || "$current_wm" == *dark* ) ]]; then
      if arch_xfwm_available "$current_wm"; then NATIVE_XFWM_THEME="$current_wm"; fi
    fi
  fi

  info "Native assets: GTK=$NATIVE_GTK_THEME, icons=$NATIVE_ICON_THEME, cursor=$NATIVE_CURSOR_THEME, Xfwm4=$NATIVE_XFWM_THEME"
}

write_arch_kali_mint_gtk3() {
  local target="$HOME/.config/gtk-3.0/gtk.css" style_tmp
  install -d -m 0700 "$(dirname "$target")"
  style_tmp="$(mktemp "$HOME/.config/gtk-3.0/.flash-arch-kali-mint.XXXXXX")"
  cat > "$style_tmp" <<'OLEDGTK3'
/* FLASH true OLED GTK3 palette: Kali identity with Arch/Mint accents. */
@define-color theme_bg_color #000000;
@define-color theme_base_color #000000;
@define-color theme_fg_color #E6EDF3;
@define-color theme_text_color #E6EDF3;
@define-color theme_selected_bg_color #12364A;
@define-color theme_selected_fg_color #FFFFFF;
@define-color accent_color #1793D1;
@define-color flash_oled #000000;
@define-color flash_surface #080D12;
@define-color flash_surface_2 #111923;
@define-color flash_border #263747;
@define-color flash_text #E6EDF3;
@define-color flash_muted #91A4B8;
@define-color flash_arch_blue #1793D1;
@define-color flash_kali_cyan #38BDF8;
@define-color flash_mint_green #87CF3E;

window, dialog, window.background, .background,
.view, textview, treeview, iconview, list, row,
listview, gridview, columnview, viewport {
  background-color: #000000;
  color: #E6EDF3;
}
headerbar, .titlebar, toolbar, .primary-toolbar {
  background-image: none;
  background-color: #080D12;
  color: #E6EDF3;
  border-color: #263747;
  box-shadow: none;
}
headerbar:backdrop, .titlebar:backdrop {
  background-color: #05080C;
  color: #91A4B8;
}
button, entry, spinbutton, combobox, dropdown, .linked > button {
  background-image: none;
  background-color: #111923;
  color: #E6EDF3;
  border: 1px solid #263747;
  border-radius: 5px;
  padding: 5px 9px;
}
button:hover, entry:hover, spinbutton:hover, combobox:hover, dropdown:hover {
  background-color: #172635;
  border-color: #1793D1;
}
button:active, button:checked, button.suggested-action,
row:selected, treeview.view:selected, listview row:selected, .view:selected {
  background-color: #12364A;
  color: #FFFFFF;
  border-color: #38BDF8;
}
button:disabled, entry:disabled {
  color: #647487;
  background-color: #080D12;
  border-color: #182431;
}
*:focus, entry:focus, button:focus, scale:focus {
  outline-color: #38BDF8;
  border-color: #38BDF8;
}
entry selection, textview text selection {
  background-color: #12364A;
  color: #FFFFFF;
}
menu, .menu, popover, .popover, .context-menu {
  background-color: #080D12;
  color: #E6EDF3;
  border: 1px solid #263747;
}
menuitem:hover, modelbutton:hover {
  background-color: #12364A;
  color: #FFFFFF;
}
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #05080C;
  color: #E6EDF3;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 6px 9px;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #12364A;
  color: #FFFFFF;
  border-left: 2px solid #1793D1;
}
notebook > header { background-color: #080D12; border-color: #263747; }
notebook tab { color: #91A4B8; padding: 6px 10px; }
notebook tab:checked { color: #FFFFFF; border-bottom: 2px solid #38BDF8; }
progressbar progress, scale highlight, switch:checked { background-color: #87CF3E; }
check, radio { color: #38BDF8; }
tooltip { background-color: #000000; color: #E6EDF3; border: 1px solid #263747; }
scrollbar slider { background-color: #344A5E; border-radius: 8px; }
scrollbar slider:hover { background-color: #1793D1; }
/* Keep Xfce's native Kali panel, plugin order and geometry. Only recolor it. */
.xfce4-panel, #XfcePanelWindow, .xfce4-panel.background {
  background-color: #000000;
  color: #E6EDF3;
  border-color: #1B2B3A;
}
.xfce4-panel button, #XfcePanelWindow button {
  background-color: transparent;
  color: #E6EDF3;
  border-color: transparent;
}
.xfce4-panel button:hover, #XfcePanelWindow button:hover {
  background-color: #111923;
  color: #38BDF8;
}
.xfce4-panel button:checked, #XfcePanelWindow button:checked {
  border-bottom: 2px solid #1793D1;
}
OLEDGTK3
  merge_managed_block "$target" "$style_tmp" "/* FLASH_ARCH_KALI_MINT_OLED_GTK3_BEGIN */" "/* FLASH_ARCH_KALI_MINT_OLED_GTK3_END */"
}

write_arch_kali_mint_gtk4() {
  local target="$HOME/.config/gtk-4.0/gtk.css" style_tmp
  install -d -m 0700 "$(dirname "$target")"
  style_tmp="$(mktemp "$HOME/.config/gtk-4.0/.flash-arch-kali-mint.XXXXXX")"
  cat > "$style_tmp" <<'OLEDGTK4'
/* FLASH true OLED GTK4 palette: Kali identity with Arch/Mint accents. */
@define-color window_bg_color #000000;
@define-color window_fg_color #E6EDF3;
@define-color view_bg_color #000000;
@define-color view_fg_color #E6EDF3;
@define-color headerbar_bg_color #080D12;
@define-color headerbar_fg_color #E6EDF3;
@define-color card_bg_color #080D12;
@define-color card_fg_color #E6EDF3;
@define-color popover_bg_color #080D12;
@define-color popover_fg_color #E6EDF3;
@define-color dialog_bg_color #000000;
@define-color dialog_fg_color #E6EDF3;
@define-color sidebar_bg_color #05080C;
@define-color secondary_sidebar_bg_color #080D12;
@define-color accent_bg_color #1793D1;
@define-color accent_fg_color #FFFFFF;
@define-color borders #263747;
@define-color theme_base_color #000000;
@define-color theme_text_color #E6EDF3;
@define-color theme_selected_bg_color #12364A;
@define-color theme_selected_fg_color #FFFFFF;
@define-color flash_mint_green #87CF3E;
@define-color flash_kali_cyan #38BDF8;

window, dialog, .background, .view, textview,
listview, gridview, columnview, .sidebar, .navigation-sidebar {
  background-color: #000000;
  color: #E6EDF3;
}
headerbar, .titlebar, .card {
  background-color: #080D12;
  color: #E6EDF3;
  border-color: #263747;
  box-shadow: none;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #111923;
  color: #E6EDF3;
  border: 1px solid #263747;
  border-radius: 5px;
}
button:hover { background-color: #172635; border-color: #1793D1; }
button:checked, button:active, row:selected {
  background-color: #12364A;
  color: #FFFFFF;
  border-color: #38BDF8;
}
entry:focus { border-color: #38BDF8; }
selection { background-color: #12364A; color: #FFFFFF; }
popover, menu { background-color: #080D12; color: #E6EDF3; border: 1px solid #263747; }
progressbar progress, scale highlight, switch:checked { background-color: #87CF3E; }
check, radio { color: #38BDF8; }
OLEDGTK4
  merge_managed_block "$target" "$style_tmp" "/* FLASH_ARCH_KALI_MINT_OLED_GTK4_BEGIN */" "/* FLASH_ARCH_KALI_MINT_OLED_GTK4_END */"
}

write_arch_kali_mint_gtk2() {
  local target="$HOME/.gtkrc-2.0" style_tmp
  style_tmp="$(mktemp "$HOME/.gtkrc-2.0.flash-arch-kali-mint.XXXXXX")"
  cat > "$style_tmp" <<'OLEDGTK2'
# FLASH true OLED GTK2 palette: Kali identity with Arch/Mint accents.
style "flash-arch-kali-mint-oled" {
  bg[NORMAL] = "#000000"
  bg[ACTIVE] = "#080D12"
  bg[PRELIGHT] = "#111923"
  bg[SELECTED] = "#12364A"
  bg[INSENSITIVE] = "#080D12"
  fg[NORMAL] = "#E6EDF3"
  fg[ACTIVE] = "#FFFFFF"
  fg[PRELIGHT] = "#FFFFFF"
  fg[SELECTED] = "#FFFFFF"
  fg[INSENSITIVE] = "#647487"
  base[NORMAL] = "#000000"
  base[ACTIVE] = "#080D12"
  base[SELECTED] = "#12364A"
  text[NORMAL] = "#E6EDF3"
  text[SELECTED] = "#FFFFFF"
}
gtk-font-name = "Inter 10"
class "*" style "flash-arch-kali-mint-oled"
OLEDGTK2
  sed -i "s|^gtk-font-name = .*|gtk-font-name = \"$UI_FONT 10\"|" "$style_tmp"
  merge_managed_block "$target" "$style_tmp" "# FLASH_ARCH_KALI_MINT_OLED_GTK2_BEGIN" "# FLASH_ARCH_KALI_MINT_OLED_GTK2_END"
}

write_kali_oled_wallpaper() {
  local target="$ARCH_KALI_MINT_WALLPAPER"
  install -d -m 0700 "$(dirname "$target")"
  [[ ! -L "$target" ]] || die "Refusing to overwrite a symbolic-link OLED wallpaper."
  cat > "$target" <<'OLEDWALLPAPER'
<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <defs>
    <linearGradient id="black" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#000000"/>
      <stop offset=".62" stop-color="#02070B"/>
      <stop offset="1" stop-color="#000000"/>
    </linearGradient>
    <radialGradient id="arch"><stop stop-color="#1793D1" stop-opacity=".22"/><stop offset="1" stop-color="#1793D1" stop-opacity="0"/></radialGradient>
    <radialGradient id="mint"><stop stop-color="#87CF3E" stop-opacity=".10"/><stop offset="1" stop-color="#87CF3E" stop-opacity="0"/></radialGradient>
    <pattern id="grid" width="72" height="72" patternUnits="userSpaceOnUse">
      <path d="M72 0H0V72" fill="none" stroke="#38BDF8" stroke-opacity=".055" stroke-width="2"/>
    </pattern>
    <linearGradient id="trace" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="#1793D1" stop-opacity=".70"/>
      <stop offset=".62" stop-color="#38BDF8" stop-opacity=".52"/>
      <stop offset="1" stop-color="#87CF3E" stop-opacity=".42"/>
    </linearGradient>
  </defs>
  <rect width="3840" height="2160" fill="url(#black)"/>
  <ellipse cx="820" cy="620" rx="1250" ry="900" fill="url(#arch)"/>
  <ellipse cx="3150" cy="1650" rx="1250" ry="900" fill="url(#mint)"/>
  <rect width="3840" height="2160" fill="url(#grid)"/>
  <g fill="none" stroke="url(#trace)" stroke-width="5" opacity=".52">
    <path d="M-120 1620 500 1000 860 1360 1450 770 1800 1120 2390 530"/>
    <path d="M1740 2160 2370 1530 2650 1810 3320 1140 3980 1800"/>
    <path d="M0 390h470l180 180h340l140-140h480"/>
    <path d="M2860 0v370l210 210v330l-140 140v350"/>
  </g>
  <g fill="#1793D1" opacity=".7">
    <circle cx="500" cy="1000" r="10"/><circle cx="860" cy="1360" r="10"/>
    <circle cx="1450" cy="770" r="10"/><circle cx="2390" cy="530" r="10"/>
  </g>
  <g fill="#87CF3E" opacity=".72">
    <circle cx="2370" cy="1530" r="10"/><circle cx="2650" cy="1810" r="10"/>
    <circle cx="3320" cy="1140" r="10"/>
  </g>
  <g fill="none" stroke="#38BDF8" stroke-opacity=".14" stroke-width="4">
    <circle cx="3210" cy="520" r="260"/><circle cx="3210" cy="520" r="360"/>
    <circle cx="3210" cy="520" r="460"/>
  </g>
  <g transform="translate(220 1560)">
    <rect width="620" height="5" rx="2" fill="#87CF3E"/>
    <text x="0" y="115" fill="#E6EDF3" font-family="Inter, Noto Sans, sans-serif" font-size="78" letter-spacing="9">FLASH // KALI OLED</text>
    <text x="4" y="178" fill="#91A4B8" font-family="JetBrains Mono, monospace" font-size="30" letter-spacing="5">ARCH BLUE  /  KALI CYAN  /  MINT GREEN</text>
  </g>
</svg>
OLEDWALLPAPER
  chmod 0600 "$target"
}

write_kali_terminal() {
  # Kali Linux Terminal: native menu/title behavior with a true-black console palette.
  local file="$HOME/.config/xfce4/terminal/terminalrc"
  ini_set "$file" Configuration ColorForeground '#E6EDF3'
  ini_set "$file" Configuration ColorBackground '#000000'
  ini_set "$file" Configuration ColorBold '#FFFFFF'
  ini_set "$file" Configuration ColorBoldUseDefault 'FALSE'
  ini_set "$file" Configuration ColorCursor '#38BDF8'
  ini_set "$file" Configuration ColorCursorForeground '#000000'
  ini_set "$file" Configuration ColorSelection '#12364A'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#000000;#F07178;#87CF3E;#E5C07B;#1793D1;#C792EA;#38BDF8;#E6EDF3;#526579;#FF7A84;#9BE564;#F2D18B;#45A9E0;#D7A7F2;#65D8F2;#FFFFFF'
  ini_set "$file" Configuration FontName "$MONO_FONT 10"
  ini_set "$file" Configuration MiscUseSystemFont 'FALSE'
  ini_set "$file" Configuration MiscDefaultGeometry '110x32'
  ini_set "$file" Configuration MiscAlwaysShowTabs 'FALSE'
  ini_set "$file" Configuration MiscMenubarDefault 'TRUE'
  ini_set "$file" Configuration MiscToolbarDefault 'FALSE'
  ini_set "$file" Configuration MiscBordersDefault 'TRUE'
  ini_set "$file" Configuration MiscTabPosition 'GTK_POS_TOP'
  ini_set "$file" Configuration MiscCursorBlinks 'FALSE'
  ini_set "$file" Configuration MiscCursorShape 'TERMINAL_CURSOR_SHAPE_BLOCK'
  ini_set "$file" Configuration MiscMouseAutohide 'TRUE'
  ini_set "$file" Configuration MiscConfirmClose 'TRUE'
  ini_set "$file" Configuration ScrollingLines '10000'
  ini_set "$file" Configuration ScrollingOnOutput 'FALSE'
  ini_set "$file" Configuration ScrollingOnKeystroke 'TRUE'
  ini_set "$file" Configuration ScrollingUnlimited 'FALSE'
  # Remove stale Windows/Command-Prompt title overrides left by partial older installs.
  if [[ -f "$file" && ! -L "$file" ]]; then
    sed -i -e '/^TitleMode=/d' -e '/^TitleInitial=/d' "$file"
  fi
}

write_arch_kali_mint_mousepad() {
  local directory xml
  for directory in \
    "$HOME/.local/share/gtksourceview-3.0/styles" \
    "$HOME/.local/share/gtksourceview-4/styles" \
    "$HOME/.local/share/gtksourceview-5/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-4/styles" \
    "$HOME/.var/app/org.xfce.mousepad/data/gtksourceview-5/styles"; do
    install -d -m 0700 "$directory"
    xml="$directory/flash-arch-kali-mint-oled.xml"
    cat > "$xml" <<'MOUSEPADOLED'
<?xml version="1.0" encoding="UTF-8"?>
<style-scheme id="flash-arch-kali-mint-oled" name="FLASH Arch Kali Mint OLED" version="2.0">
  <author>FLASH Linux Tools</author>
  <_description>Pure-black canvas with Arch blue, Kali cyan and Mint green syntax colors.</_description>
  <color name="black" value="#000000"/>
  <color name="text" value="#E6EDF3"/>
  <color name="blue" value="#1793D1"/>
  <color name="cyan" value="#38BDF8"/>
  <color name="green" value="#87CF3E"/>
  <color name="muted" value="#91A4B8"/>
  <color name="selection" value="#12364A"/>
  <style name="text" foreground="text" background="black"/>
  <style name="selection" foreground="#FFFFFF" background="selection"/>
  <style name="cursor" foreground="green"/>
  <style name="current-line" background="#080D12"/>
  <style name="line-numbers" foreground="#647487" background="#000000"/>
  <style name="current-line-number" foreground="#E6EDF3" background="#080D12" bold="true"/>
  <style name="right-margin" foreground="#263747" background="black"/>
  <style name="bracket-match" foreground="#FFFFFF" background="#12364A" bold="true"/>
  <style name="bracket-mismatch" foreground="#FF7A84" background="#321820" bold="true"/>
  <style name="search-match" foreground="#FFFFFF" background="#4A411D" bold="true"/>
  <style name="def:comment" foreground="#78909C" italic="true"/>
  <style name="def:doc-comment" foreground="#78909C" italic="true"/>
  <style name="def:keyword" foreground="#38BDF8" bold="true"/>
  <style name="def:statement" foreground="#1793D1" bold="true"/>
  <style name="def:type" foreground="#87CF3E"/>
  <style name="def:builtin" foreground="#E5C07B"/>
  <style name="def:constant" foreground="#C792EA"/>
  <style name="def:string" foreground="#9BE564"/>
  <style name="def:special-char" foreground="#F07178" bold="true"/>
  <style name="def:decimal" foreground="#E5C07B"/>
  <style name="def:floating-point" foreground="#E5C07B"/>
  <style name="def:identifier" foreground="#E6EDF3"/>
  <style name="def:function" foreground="#65D8F2"/>
  <style name="def:operator" foreground="#AAB8C8"/>
  <style name="def:preprocessor" foreground="#C792EA"/>
  <style name="def:warning" foreground="#F2D18B" bold="true"/>
  <style name="def:error" foreground="#FF7A84" bold="true"/>
  <style name="sh:variable" foreground="#65D8F2"/>
  <style name="sh:keyword" foreground="#38BDF8" bold="true"/>
  <style name="sh:string" foreground="#9BE564"/>
  <style name="sh:comment" foreground="#78909C" italic="true"/>
  <style name="python:decimal" foreground="#E5C07B"/>
  <style name="python:escape" foreground="#F07178" bold="true"/>
  <style name="python:module" foreground="#65D8F2"/>
</style-scheme>
MOUSEPADOLED
    chmod 0600 "$xml"
  done

  if command -v gsettings >/dev/null 2>&1; then
    gsettings_set_if_available org.xfce.mousepad.preferences.view color-scheme "'$ARCH_KALI_MINT_MOUSEPAD_STYLE_ID'"
    gsettings_set_if_available org.xfce.mousepad.preferences.view font-name "'$MONO_FONT 10'"
    gsettings_set_if_available org.xfce.mousepad.preferences.view use-default-monospace-font false
    gsettings_set_if_available org.xfce.mousepad.preferences.view auto-indent true
    gsettings_set_if_available org.xfce.mousepad.preferences.view insert-spaces true
    gsettings_set_if_available org.xfce.mousepad.preferences.view tab-width 4
    gsettings_set_if_available org.xfce.mousepad.preferences.view word-wrap false
    gsettings_set_if_available org.xfce.mousepad.preferences.view match-braces true
    gsettings_set_if_available org.xfce.mousepad.preferences.view show-line-numbers true
    gsettings_set_if_available org.xfce.mousepad.preferences.view highlight-current-line true
    gsettings_set_if_available org.xfce.mousepad.preferences.view show-right-margin false
    gsettings_set_if_available org.xfce.mousepad.preferences.window statusbar-visible true
    gsettings_set_if_available org.xfce.mousepad.preferences.window toolbar-visible true
  fi
  info "Mousepad configured with a pure-black editor, syntax accents and the selected Linux monospace font."
}

write_arch_kali_mint_kde_colorscheme() {
  local target="$HOME/.local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors"
  install -d -m 0700 "$(dirname "$target")"
  [[ ! -L "$target" ]] || die "Refusing to overwrite a symbolic-link KDE color scheme."
  cat > "$target" <<'KDEOLED'
[Colors:Button]
BackgroundNormal=8,13,18
BackgroundAlternate=17,25,35
DecorationFocus=56,189,248
DecorationHover=23,147,209
ForegroundActive=135,207,62
ForegroundInactive=145,164,184
ForegroundLink=56,189,248
ForegroundNegative=240,113,120
ForegroundNeutral=229,192,123
ForegroundNormal=230,237,243
ForegroundPositive=135,207,62
ForegroundVisited=199,146,234

[Colors:Selection]
BackgroundNormal=18,54,74
BackgroundAlternate=18,54,74
DecorationFocus=56,189,248
DecorationHover=23,147,209
ForegroundActive=255,255,255
ForegroundInactive=230,237,243
ForegroundLink=255,255,255
ForegroundNegative=255,122,132
ForegroundNeutral=242,209,139
ForegroundNormal=255,255,255
ForegroundPositive=155,229,100
ForegroundVisited=230,220,255

[Colors:Tooltip]
BackgroundNormal=0,0,0
BackgroundAlternate=8,13,18
DecorationFocus=56,189,248
DecorationHover=23,147,209
ForegroundActive=135,207,62
ForegroundInactive=145,164,184
ForegroundLink=56,189,248
ForegroundNegative=240,113,120
ForegroundNeutral=229,192,123
ForegroundNormal=230,237,243
ForegroundPositive=135,207,62
ForegroundVisited=199,146,234

[Colors:View]
BackgroundNormal=0,0,0
BackgroundAlternate=8,13,18
DecorationFocus=56,189,248
DecorationHover=23,147,209
ForegroundActive=135,207,62
ForegroundInactive=145,164,184
ForegroundLink=56,189,248
ForegroundNegative=240,113,120
ForegroundNeutral=229,192,123
ForegroundNormal=230,237,243
ForegroundPositive=135,207,62
ForegroundVisited=199,146,234

[Colors:Window]
BackgroundNormal=0,0,0
BackgroundAlternate=8,13,18
DecorationFocus=56,189,248
DecorationHover=23,147,209
ForegroundActive=135,207,62
ForegroundInactive=145,164,184
ForegroundLink=56,189,248
ForegroundNegative=240,113,120
ForegroundNeutral=229,192,123
ForegroundNormal=230,237,243
ForegroundPositive=135,207,62
ForegroundVisited=199,146,234

[General]
ColorScheme=FLASH-Arch-Kali-Mint-OLED
Name=FLASH Arch Kali Mint OLED
shadeSortColumn=true

[KDE]
contrast=4
widgetStyle=Breeze

[WM]
activeBackground=8,13,18
activeBlend=230,237,243
activeForeground=230,237,243
inactiveBackground=8,13,18
inactiveBlend=145,164,184
inactiveForeground=145,164,184
KDEOLED
  chmod 0600 "$target"

  local kwrite=""
  if command -v kwriteconfig6 >/dev/null 2>&1; then kwrite="kwriteconfig6"
  elif command -v kwriteconfig5 >/dev/null 2>&1; then kwrite="kwriteconfig5"; fi
  if [[ -n "$kwrite" ]]; then
    "$kwrite" --file kdeglobals --group General --key ColorScheme "$ARCH_KALI_MINT_KDE_SCHEME" ||
      warn "Could not select the FLASH KDE OLED color scheme."
    "$kwrite" --file kdeglobals --group General --key AccentColor "23,147,209" ||
      warn "Could not set the Plasma Arch-blue accent."
    "$kwrite" --file kdeglobals --group Icons --key Theme "$NATIVE_ICON_THEME" ||
      warn "Could not preserve/select the native KDE icon theme."
    "$kwrite" --file kdeglobals --group General --key font "$UI_FONT,10,-1,5,50,0,0,0,0,0" ||
      warn "Could not set the Plasma UI font."
    "$kwrite" --file kdeglobals --group General --key fixed "$MONO_FONT,10,-1,5,50,0,0,0,0,0" ||
      warn "Could not set the Plasma monospace font."
    "$kwrite" --file kcminputrc --group Mouse --key cursorTheme "$NATIVE_CURSOR_THEME" ||
      warn "Could not set the Plasma cursor theme."
    "$kwrite" --file kcminputrc --group Mouse --key cursorSize 24 ||
      warn "Could not set the Plasma cursor size."
  fi
  if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme "$ARCH_KALI_MINT_KDE_SCHEME" >/dev/null 2>&1 ||
      warn "Could not activate the Plasma OLED color scheme."
  fi
}

install_kali_xfwm_control_panel() {
  local app_dir="$HOME/.local/lib/flash-arch-kali-mint/apps"
  local app="$app_dir/flash_dwm.py"
  local launcher="$HOME/.local/bin/flash-dwm"
  local desktop="$HOME/.local/share/applications/flash-kali-xfwm-tuner.desktop"
  local marker="FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1"
  local downloaded launcher_tmp tools_ref
  tools_ref="$(printenv FLASH_LINUX_TOOLS_REF 2>/dev/null || true)"
  [[ -n "$tools_ref" ]] || tools_ref="main"

  command -v python3 >/dev/null 2>&1 || {
    warn "python3 is unavailable; the advanced Xfwm4 panel was not installed."
    return 0
  }
  python3 -c 'import gi' >/dev/null 2>&1 || {
    warn "PyGObject is unavailable; install python3-gi and gir1.2-gtk-3.0 to use flash-dwm."
    return 0
  }

  install -d -m 0700 "$app_dir" "$HOME/.local/bin" "$HOME/.local/share/applications"
  [[ ! -L "$app" && ! -L "$launcher" && ! -L "$desktop" ]] || {
    warn "Refusing to install the Xfwm4 panel through a symbolic-link path."
    return 0
  }
  if [[ -e "$app" ]] && ! grep -Fq "$marker" "$app" 2>/dev/null; then
    warn "Preserving an existing non-FLASH Xfwm4 application: $app"
    return 0
  fi
  if [[ -e "$launcher" ]] &&
     ! grep -Fq "FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1" "$launcher" 2>/dev/null &&
     ! grep -Fq "FLASH_WINDOWS10_APP_LAUNCHER_V1" "$launcher" 2>/dev/null; then
    warn "Preserving an existing non-FLASH launcher: $launcher"
    return 0
  fi

  downloaded="$(mktemp "${TMPDIR:-/tmp}/flash-xfwm4-tuner.XXXXXX")" || {
    warn "Could not create an Xfwm4 panel download workspace."
    return 0
  }
  if ! download_flash_repo_file "apps/flash_dwm.py" "$tools_ref" "$downloaded"; then
    rm -f -- "$downloaded"
    warn "Could not download the Xfwm4 control panel; basic Xfwm4 OLED tuning remains active."
    return 0
  fi
  if ! grep -Fq "$marker" "$downloaded"; then
    rm -f -- "$downloaded"
    warn "The downloaded Xfwm4 control panel does not match the Arch/Kali/Mint OLED release."
    return 0
  fi
  if ! python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$downloaded"; then
    rm -f -- "$downloaded"
    warn "The downloaded Xfwm4 control panel failed Python syntax validation."
    return 0
  fi
  install -m 0600 "$downloaded" "$app"
  rm -f -- "$downloaded"

  launcher_tmp="$launcher.flash-new.$BASHPID"
  [[ ! -e "$launcher_tmp" && ! -L "$launcher_tmp" ]] || {
    warn "Refusing to overwrite an existing Xfwm4 launcher staging path."
    return 0
  }
  cat > "$launcher_tmp" <<EOF
#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1
set -Eeuo pipefail
app="$app"
[[ -r "\$app" ]] || { printf 'FLASH Xfwm4 control panel is not installed.\\n' >&2; exit 127; }
exec /usr/bin/python3 "\$app" "\$@"
EOF
  chmod 0755 "$launcher_tmp"
  mv -f -- "$launcher_tmp" "$launcher"

  write_managed_desktop_entry "$desktop" "$marker" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Xfwm4 Compositor Tuning
Comment=Tune the native Kali Xfce window manager and compositor
Exec=flash-dwm
Icon=preferences-desktop-effects
Terminal=false
Categories=Settings;DesktopSettings;
X-FLASH-Owned=$marker
EOF
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
  fi
  info "Installed the true-OLED Xfwm4 compositor control panel: flash-dwm."
}


migrate_windows10_profile() {
  local taskbar_autostart="$HOME/.config/autostart/flash-windows10-taskbar.desktop"
  local startup_autostart="$HOME/.config/autostart/flash-windows10-startup-sound.desktop"
  local shortcut_state="$HOME/.local/state/flash-windows10-experience/shortcuts.json"

  [[ -f "$ARCH_KALI_MINT_PROFILE_MARKER_FILE" ]] && return 0
  if [[ -f "$MANIFEST" ]]; then
    info "Restoring the original Kali desktop snapshot from the previous FLASH Windows shell before applying OLED mode."
    restore_theme
  fi

  if [[ -x "$WINDOWS10_TINT2_WRAPPER" ]] &&
     grep -Fq 'FLASH_WINDOWS10_TINT2_SESSION_V1' "$WINDOWS10_TINT2_WRAPPER" 2>/dev/null; then
    stop_windows10_tint2_taskbar
    if [[ -f "$taskbar_autostart" ]] &&
       grep -Fq "$WINDOWS10_TINT2_MARKER" "$taskbar_autostart" 2>/dev/null; then
      rm -f -- "$taskbar_autostart"
    fi
    restart_xfce_panel
  fi

  if [[ -x "$HOME/.local/bin/flash-windows10-experience" ]] &&
     grep -Fq 'FLASH_WINDOWS10_SHORTCUT_MANAGER_V1' "$WINDOWS10_APPS_DIR/flash_windows10_shortcuts.py" 2>/dev/null; then
    "$HOME/.local/bin/flash-windows10-experience" restore ||
      warn "Could not automatically restore every Windows-key shortcut; the legacy shortcut recovery utility remains available."
  fi

  if [[ -f "$startup_autostart" ]] &&
     grep -Fq 'WINDOWS10STARTUPSOUND' "$startup_autostart" 2>/dev/null; then
    rm -f -- "$startup_autostart"
  fi

  local entry
  for entry in "$HOME"/.local/share/applications/flash-windows10-*.desktop \
               "$HOME"/Desktop/"This PC.desktop" "$HOME"/Desktop/"Recycle Bin.desktop"; do
    [[ -f "$entry" && ! -L "$entry" ]] || continue
    if grep -Fq 'FLASH_WINDOWS10_SHELL_APP_V1' "$entry" 2>/dev/null ||
       grep -Fq 'X-FLASH-Owned=FLASH_WINDOWS10_DESKTOP_IDENTITY_V1' "$entry" 2>/dev/null ||
       grep -Fq 'X-FLASH-Owned=FLASH_WINDOWS10_TINT2_V1' "$entry" 2>/dev/null; then
      rm -f -- "$entry"
    fi
  done
  [[ ! -e "$shortcut_state" ]] || warn "Legacy shortcut restore state remains at $shortcut_state; inspect before deleting it."
}

apply_arch_kali_mint_desktop() {
  local selected="$DESKTOP_OVERRIDE" uri property
  if [[ "$selected" == "auto" ]]; then selected="$(detect_desktop)"; fi
  SELECTED_DESKTOP="$selected"
  uri="file://$ARCH_KALI_MINT_WALLPAPER"

  # Only mutate the active desktop's own settings. The machine may have
  # GNOME/Cinnamon/MATE schemas installed alongside Xfce; those dormant
  # preferences must not be changed by a Kali Xfce theme application.
  case "$selected" in
    xfce)
      if command -v xfconf-query >/dev/null 2>&1; then
        xfconf_set xsettings /Net/ThemeName "$NATIVE_GTK_THEME" string || warn "Could not select the installed native GTK theme."
        xfconf_set xsettings /Net/IconThemeName "$NATIVE_ICON_THEME" string || warn "Could not preserve/select the native icon theme."
        xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" string || warn "Could not set the selected UI font."
        xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" string || warn "Could not set the selected monospace font."
        xfconf_set xsettings /Gtk/CursorThemeName "$NATIVE_CURSOR_THEME" string || warn "Could not set the selected cursor theme."

        # Native Xfwm4 only; this does not launch a second compositor.
        xfconf_set xfwm4 /general/theme "$NATIVE_XFWM_THEME" string || warn "Could not select the installed dark Xfwm4 theme."
        xfconf_set xfwm4 /general/use_compositing true bool || warn "Could not enable Xfwm4 composition."
        xfconf_set xfwm4 /general/vblank_mode auto string || warn "Could not set Xfwm4 VBlank to auto."
        xfconf_set xfwm4 /general/show_frame_shadow true bool || true
        xfconf_set xfwm4 /general/show_dock_shadow true bool || true
        xfconf_set xfwm4 /general/show_popup_shadow true bool || true
        xfconf_set xfwm4 /general/click_to_focus true bool || true
        xfconf_set xfwm4 /general/focus_new true bool || true
        xfconf_set xfwm4 /general/raise_on_click true bool || true
        xfconf_set xfwm4 /general/snap_to_windows true bool || true
        xfconf_set xfwm4 /general/snap_to_border true bool || true
        xfconf_set xfwm4 /general/snap_width 10 int || true

        while IFS= read -r property; do
          case "$property" in
            */last-image) xfconf_set xfce4-desktop "$property" "$ARCH_KALI_MINT_WALLPAPER" string || warn "Could not apply the OLED wallpaper to $property." ;;
          esac
        done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
      else
        warn "xfconf-query is unavailable; GTK and application OLED styling is still installed."
      fi
      install_kali_xfwm_control_panel
      info "Xfce native panel and Kali menu layout are preserved; only appearance and native Xfwm4 preferences were tuned. The profile does not replace the sound theme."
      ;;
    plasma)
      write_arch_kali_mint_kde_colorscheme
      if command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
        plasma-apply-wallpaperimage "$ARCH_KALI_MINT_WALLPAPER" >/dev/null 2>&1 || warn "Could not set the Plasma OLED wallpaper."
      fi
      ;;
    gnome)
      gsettings_set_if_available org.gnome.desktop.interface gtk-theme "'$NATIVE_GTK_THEME'"
      gsettings_set_if_available org.gnome.desktop.interface icon-theme "'$NATIVE_ICON_THEME'"
      gsettings_set_if_available org.gnome.desktop.interface cursor-theme "'$NATIVE_CURSOR_THEME'"
      gsettings_set_if_available org.gnome.desktop.interface font-name "'$UI_FONT 10'"
      gsettings_set_if_available org.gnome.desktop.interface monospace-font-name "'$MONO_FONT 10'"
      gsettings_set_if_available org.gnome.desktop.interface color-scheme "'prefer-dark'"
      gsettings_set_if_available org.gnome.desktop.interface accent-color "'blue'"
      gsettings_set_if_available org.gnome.desktop.background picture-uri "'$uri'"
      gsettings_set_if_available org.gnome.desktop.background picture-uri-dark "'$uri'"
      gsettings_set_if_available org.gnome.desktop.background picture-options "'zoom'"
      gsettings_set_if_available org.gnome.shell.extensions.user-theme name "'$NATIVE_GTK_THEME'"
      ;;
    cinnamon)
      gsettings_set_if_available org.cinnamon.desktop.interface gtk-theme "'$NATIVE_GTK_THEME'"
      gsettings_set_if_available org.cinnamon.desktop.interface icon-theme "'$NATIVE_ICON_THEME'"
      gsettings_set_if_available org.cinnamon.desktop.interface cursor-theme "'$NATIVE_CURSOR_THEME'"
      gsettings_set_if_available org.cinnamon.desktop.interface font-name "'$UI_FONT 10'"
      gsettings_set_if_available org.cinnamon.desktop.interface monospace-font-name "'$MONO_FONT 10'"
      gsettings_set_if_available org.cinnamon.desktop.interface color-scheme "'prefer-dark'"
      gsettings_set_if_available org.cinnamon.theme name "'$NATIVE_GTK_THEME'"
      gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
      gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
      ;;
    mate)
      gsettings_set_if_available org.mate.interface gtk-theme "'$NATIVE_GTK_THEME'"
      gsettings_set_if_available org.mate.interface icon-theme "'$NATIVE_ICON_THEME'"
      gsettings_set_if_available org.mate.interface cursor-theme "'$NATIVE_CURSOR_THEME'"
      gsettings_set_if_available org.mate.interface font-name "'$UI_FONT 10'"
      gsettings_set_if_available org.mate.interface monospace-font-name "'$MONO_FONT 10'"
      gsettings_set_if_available org.mate.background picture-filename "'$ARCH_KALI_MINT_WALLPAPER'"
      gsettings_set_if_available org.mate.background picture-options "'zoom'"
      ;;
    *)
      fail "Unsupported desktop '$selected'. Choose auto, xfce, plasma, gnome, cinnamon or mate."
      ;;
  esac

  info "Native $selected desktop configured with true OLED black and Arch/Kali/Mint accents."
  info "Kali's active panel, menu, icon pack, sound theme and desktop workflow remain intact."
}

apply_theme() {
  # First migrate a legacy Windows-shell installation back to the user's
  # first-run Kali configuration. Subsequent OLED applies keep that snapshot.
  migrate_windows10_profile
  create_backup
  choose_fonts
  choose_arch_kali_mint_assets

  write_arch_kali_mint_gtk3
  write_arch_kali_mint_gtk4
  write_arch_kali_mint_gtk2
  write_kali_terminal
  write_arch_kali_mint_mousepad
  write_kali_oled_wallpaper
  apply_arch_kali_mint_desktop
  apply_motion_profile

  install -d -m 0700 "$STATE_DIR"
  printf 'FLASH_ARCH_KALI_MINT_OLED_V1\nDESKTOP=%s\nMOTION=%s\n' "$SELECTED_DESKTOP" "$MOTION_PROFILE" > "$ARCH_KALI_MINT_PROFILE_MARKER_FILE"
  chmod 0600 "$ARCH_KALI_MINT_PROFILE_MARKER_FILE"

  info "FLASH Arch × Kali × Linux Mint true OLED dark mode applied."
  info "OLED black (#000000) is used for application canvases, terminal/editor and desktop background."
  info "Arch blue, Kali cyan and Mint green accents applied; this does not replace Kali's panel, menu, icon pack, sound theme or desktop workflow."
  info "UI font: $UI_FONT; monospace font: $MONO_FONT; desktop: $SELECTED_DESKTOP."
  info "Restart affected applications or log out and back in to reload every theme setting."
}

restore_theme() {
  [[ -f "$MANIFEST" ]] || die "No FLASH backup was found. Nothing was restored."
  normalize_file_backup_manifest
  stop_windows10_tint2_taskbar

  local restore_errors=0 shortcut_recovery_pending=0
  local shortcut_state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/flash-windows10-experience"
  local shortcut_state_file="$shortcut_state_dir/shortcuts.json"
  if [[ -x "$HOME/.local/bin/flash-windows10-experience" ]] &&
     grep -Fq 'FLASH_WINDOWS10_SHORTCUT_MANAGER_V1' "$WINDOWS10_APPS_DIR/flash_windows10_shortcuts.py" 2>/dev/null; then
    "$HOME/.local/bin/flash-windows10-experience" restore ||
      warn "Could not fully restore Windows-key shortcuts; the shortcut recovery manifest was retained."
    [[ -s "$shortcut_state_file" ]] && shortcut_recovery_pending=1
  fi
  if [[ -x "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" ]] && grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$HOME/.local/bin/flash-kali-animated-wallpaper.sh"; then
    "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" stop || warn "Could not stop the FLASH animated wallpaper cleanly."
  fi
  while IFS='|' read -r state relative; do
    relative="${relative%$'\r'}"
    [[ -n "$relative" ]] || continue

    # Refuse absolute paths and traversal records in a damaged manifest.
    if [[ "$relative" == /* || "$relative" == ".." ||
          "$relative" == ../* || "$relative" == */../* || "$relative" == */.. ]]; then
      warn "Skipping unsafe backup manifest path: $relative"
      restore_errors=$((restore_errors + 1))
      continue
    fi

    local target="$HOME/$relative"
    local backup="$BACKUP_DIR/$relative"
    if (( shortcut_recovery_pending )) &&
       [[ "$relative" == ".local/lib/flash-windows10/apps" ||
          "$relative" == ".local/bin/flash-windows10-experience" ]]; then
      warn "Preserving the Windows-key shortcut recovery utility and its source until your conflicting shortcut can be restored."
      continue
    fi
    case "$state" in
      PRESENT)
        if [[ -e "$backup" || -L "$backup" ]]; then
          install -d -m 0700 "$(dirname "$target")"
          rm -rf -- "$target"
          cp -a -- "$backup" "$target"
        elif is_current_backup_target "$relative"; then
          # Never remove the live file when its original snapshot is missing.
          warn "Original backup is missing for managed file; current file left untouched: $relative"
          restore_errors=$((restore_errors + 1))
        else
          # Historical entries may refer to components this Linux installer
          # no longer manages (for example an old desktop profile profile hook).
          # Preserve the current file and allow the remaining restore to finish.
          warn "Ignoring stale legacy manifest entry with no backup; current file left untouched: $relative"
        fi
        ;;
      ABSENT)
        if is_current_backup_target "$relative"; then
          rm -rf -- "$target"
        else
          warn "Ignoring stale ABSENT manifest entry for a path no longer managed: $relative"
        fi
        ;;
      *)
        warn "Skipping invalid backup manifest entry: $state|$relative"
        restore_errors=$((restore_errors + 1))
        ;;
    esac
  done < "$MANIFEST"

  restore_xfconf
  restore_xfconf_arrays
  if [[ "$(detect_desktop)" == "xfce" || "$DESKTOP_OVERRIDE" == "xfce" ]]; then
    restart_xfce_panel
  fi

  if [[ -f "$GNOME_BACKUP" ]] && command -v gsettings >/dev/null 2>&1; then
    local old_value
    old_value="$(cat "$GNOME_BACKUP")"
    if [[ -n "$old_value" ]]; then
      gsettings set org.gnome.desktop.interface color-scheme "$old_value" ||
        warn "Could not restore the saved GNOME color preference."
    fi
  fi
  restore_gsettings_key org.gnome.desktop.interface enable-animations "$GNOME_ANIM_BACKUP"
  restore_gsettings_key org.mate.interface gtk-enable-animations "$MATE_ANIM_BACKUP"
  restore_gsettings_key org.xfce.mousepad.preferences.view color-scheme "$MOUSEPAD_SCHEME_BACKUP"
  restore_gsettings_key org.xfce.mousepad.preferences.view show-line-numbers "$MOUSEPAD_LINES_BACKUP"
  restore_gsettings_key org.xfce.mousepad.preferences.view highlight-current-line "$MOUSEPAD_CURRENT_LINE_BACKUP"
  restore_gsettings_appearance_backup
  remove_autostart
  if (( restore_errors > 0 )); then
    warn "Restore completed with unrecoverable managed backup entries. Existing files were preserved and backup state was retained at $STATE_DIR."
    info "Recover the missing snapshots, then run restore again. All other restorable settings were processed."
    return 0
  fi
  rm -rf -- "$STATE_DIR"
  info "Original user settings restored and automatic login apply disabled. Restart affected applications or log out and back in."
}

repair_theme() {
  check_user
  check_os
  if [[ -f "$MANIFEST" ]]; then
    # Extend older backups before restore so new FLASH-managed paths are removed
    # only when they were absent at first use, and pre-existing files survive.
    extend_file_backup_manifest
    restore_theme
  else
    warn "No previous FLASH snapshot exists; the previous broken appearance cannot be reconstructed automatically."
  fi
  set_motion_profile
  apply_theme
  if [[ -x "$INSTALL_PATH" ]]; then
    install_autostart
  fi
  info "Desktop repair completed: backed-up settings restored, then Arch/Kali/Mint OLED dark mode applied."
}

performance_status() {
  local active=unavailable enabled=unavailable
  if command -v systemctl >/dev/null 2>&1; then
    active="$(systemctl is-active flash-performance-tuner.service 2>/dev/null || printf unknown)"
    enabled="$(systemctl is-enabled flash-performance-tuner.service 2>/dev/null || printf unknown)"
  fi
  printf 'FLASH Adaptive Performance Tuner\n'
  printf '  Service active: %s\n' "$active"
  printf '  Service enabled: %s\n' "$enabled"
  if [[ "$active" == active ]] && command -v flash-performance-tuner >/dev/null 2>&1; then
    printf '\n'
    flash-performance-tuner status || warn "Could not read the adaptive tuner status."
  elif [[ "$active" == active ]]; then
    info "Service is active; run 'sudo flash-performance-tuner status' for detailed telemetry."
  else
    info "Performance tuning is not currently active. Use 'performance enable' or install --performance."
  fi
}

status() {
  local session selected applied_desktop applied_motion
  local gtk_theme="$NATIVE_GTK_THEME" icon_theme="$NATIVE_ICON_THEME"
  local terminal="$HOME/.config/xfce4/terminal/terminalrc"
  local gtk3="$HOME/.config/gtk-3.0/gtk.css"
  local mousepad="$HOME/.local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml"
  local wallpaper="$ARCH_KALI_MINT_WALLPAPER"

  session="$(printenv XDG_CURRENT_DESKTOP 2>/dev/null || true) $(printenv XDG_SESSION_DESKTOP 2>/dev/null || true) $(printenv DESKTOP_SESSION 2>/dev/null || true)"
  [[ "$session" =~ [A-Za-z0-9] ]] || session=unknown
  selected="$(detect_desktop)"
  applied_desktop="$(grep -m1 '^DESKTOP=' "$ARCH_KALI_MINT_PROFILE_MARKER_FILE" 2>/dev/null | cut -d= -f2- || true)"
  applied_motion="$(grep -m1 '^MOTION=' "$ARCH_KALI_MINT_PROFILE_MARKER_FILE" 2>/dev/null | cut -d= -f2- || true)"
  [[ -n "$applied_desktop" ]] || applied_desktop="$selected"
  [[ -n "$applied_motion" ]] || applied_motion=unknown

  if command -v xfconf-query >/dev/null 2>&1; then
    gtk_theme="$(xfconf-query -c xsettings -p /Net/ThemeName 2>/dev/null || printf '%s' "$NATIVE_GTK_THEME")"
    icon_theme="$(xfconf-query -c xsettings -p /Net/IconThemeName 2>/dev/null || printf '%s' "$NATIVE_ICON_THEME")"
  elif command -v gsettings >/dev/null 2>&1 &&
       gsettings list-schemas 2>/dev/null | grep -Fxq org.gnome.desktop.interface; then
    gtk_theme="$(gsettings get org.gnome.desktop.interface gtk-theme 2>/dev/null | tr -d "'" || printf '%s' "$NATIVE_GTK_THEME")"
    icon_theme="$(gsettings get org.gnome.desktop.interface icon-theme 2>/dev/null | tr -d "'" || printf '%s' "$NATIVE_ICON_THEME")"
  fi

  printf 'FLASH Arch × Kali × Linux Mint true OLED profile v%s\n' "$ARCH_KALI_MINT_OLED_VERSION"
  printf '  User: %s\n' "$(id -un)"
  printf '  Session: %s (%s)\n' "$session" "$applied_desktop"
  printf '  Profile marker: %s\n' "$([[ -f "$ARCH_KALI_MINT_PROFILE_MARKER_FILE" ]] && echo active || echo not-applied)"
  printf '  GTK theme: %s\n' "$gtk_theme"
  printf '  Icon theme: %s\n' "$icon_theme"
  printf '  OLED GTK3 canvas: %s\n' "$([[ -s "$gtk3" ]] && grep -Fq '#000000' "$gtk3" && echo verified || echo not-verified)"
  printf '  OLED Terminal: %s\n' "$([[ -s "$terminal" ]] && grep -Fqx 'ColorBackground=#000000' "$terminal" && echo verified || echo not-verified)"
  printf '  OLED Mousepad: %s\n' "$([[ -s "$mousepad" ]] && grep -Fq 'id="flash-arch-kali-mint-oled"' "$mousepad" && echo verified || echo not-verified)"
  printf '  OLED wallpaper: %s\n' "$([[ -s "$wallpaper" ]] && grep -Fq 'stop-color="#000000"' "$wallpaper" && echo verified || echo not-verified)"
  printf '  Xfwm4 control panel: %s\n' "$([[ -x "$HOME/.local/bin/flash-dwm" ]] && echo installed || echo not-installed)"
  printf '  First-run backup: %s\n' "$([[ -f "$MANIFEST" ]] && echo available || echo not-created)"
  printf '  Motion profile: %s\n' "$applied_motion"
  if command -v xfconf-query >/dev/null 2>&1 && [[ "$selected" == xfce ]]; then
    printf '  Xfwm4 compositor: %s\n' "$(xfconf-query -c xfwm4 -p /general/use_compositing 2>/dev/null || echo unavailable)"
    printf '  Xfwm4 VBlank: %s\n' "$(xfconf-query -c xfwm4 -p /general/vblank_mode 2>/dev/null || echo unavailable)"
  fi
  printf '\n'
  performance_status
}

install_self() {
  local source="$BASH_SOURCE" source_real install_real
  if [[ ! -f "$source" ]]; then
    warn "Could not locate the downloaded profile source; the appearance was applied but the CLI was not refreshed."
    return 0
  fi
  source_real="$(readlink -f "$source")"
  install_real="$(readlink -m "$INSTALL_PATH")"
  if [[ "$source_real" == "$install_real" ]]; then
    chmod 0755 "$INSTALL_PATH" || warn "Could not refresh executable permissions on $INSTALL_PATH."
    info "Installed command is already running from its target path: $INSTALL_PATH"
    return 0
  fi

  [[ ! -L "$INSTALL_PATH" ]] || die "Refusing to overwrite a symbolic-link profile path: $INSTALL_PATH"
  if [[ -e "$INSTALL_PATH" ]] &&
     ! grep -Fq '# FLASH_ARCH_KALI_MINT_OLED_V1' "$INSTALL_PATH" 2>/dev/null &&
     ! grep -Fq '# FLASH_OLED_DARK_MODE_KALI_V1' "$INSTALL_PATH" 2>/dev/null; then
    die "Refusing to replace a file not owned by FLASH: $INSTALL_PATH"
  fi
  install -d -m 0755 "$(dirname "$INSTALL_PATH")"
  local staged="$INSTALL_PATH.flash-new.$$"
  [[ ! -e "$staged" && ! -L "$staged" ]] || die "Profile staging path already exists: $staged"
  install -m 0755 "$source_real" "$staged" || die "Could not stage the updated profile."
  mv -f -- "$staged" "$INSTALL_PATH" || die "Could not atomically install the updated profile."
  info "Installed command: $INSTALL_PATH"
}
main() {
  local command="${1:-install}" performance_requested=0 action
  case "$command" in
    help|-h|--help)
      usage ;;
    status)
      (($# <= 1)) || die "status does not accept additional arguments."
      status ;;
    install|apply)
      if (($# > 0)); then shift; fi
      while (($#)); do
        case "$1" in
          --performance) performance_requested=1 ;;
          --desktop)
            (($# >= 2)) || die "--desktop needs a value."
            DESKTOP_OVERRIDE="$2"
            shift
            ;;
          --motion)
            (($# >= 2)) || die "--motion needs a value."
            MOTION_PROFILE="$2"
            shift
            ;;
          *) die "Unexpected argument: $1. Run '$0 help'." ;;
        esac
        shift
      done
      case "$DESKTOP_OVERRIDE" in
        auto|xfce|plasma|gnome|cinnamon|mate) ;;
        *) die "Invalid desktop profile '$DESKTOP_OVERRIDE'. Choose auto, xfce, plasma, gnome, cinnamon, or mate." ;;
      esac
      case "$MOTION_PROFILE" in
        full|balanced|reduced) ;;
        *) die "Invalid motion profile '$MOTION_PROFILE'. Choose full, balanced, or reduced." ;;
      esac
      check_user
      check_os
      if [[ "$command" == "install" && -f "$MANIFEST" ]]; then
        # Extend (never replace) the user's first-run snapshot before upgrading.
        # Installation keeps the current Kali OLED profile in place; rollback is
        # available only through the explicit restore/repair commands.
        extend_file_backup_manifest
        info "Existing first-run backup preserved; installation will not restore or reset user settings."
      fi
      set_motion_profile
      apply_theme
      if [[ "$command" == "install" ]]; then
        install_self
      fi
      if [[ -x "$INSTALL_PATH" && "${FLASH_OLED_AUTOSTART:-0}" != "1" ]]; then
        install_autostart
      fi
      if (( performance_requested )); then
        enable_performance_tuner
      fi
      ;;
    performance)
      action="${2:-status}"
      (($# <= 2)) || die "performance accepts one action: enable, status, or restore."
      case "$action" in
        enable|restore|status) ;;
        *) die "Unknown performance action: $action. Use enable, status, or restore." ;;
      esac
      check_user
      check_os
      case "$action" in
        enable) enable_performance_tuner ;;
        status) performance_status ;;
        restore) restore_performance_tuner ;;
      esac
      ;;
    restore)
      check_user
      (($# == 1)) || die "restore does not accept additional arguments."
      restore_theme ;;
    repair)
      (($# == 1)) || die "repair does not accept additional arguments."
      repair_theme ;;
    uninstall)
      check_user
      (($# == 1)) || die "uninstall does not accept additional arguments."
      if [[ -f "$MANIFEST" ]]; then
        restore_theme
      else
        warn "No FLASH backup exists; no theme files needed restoration."
      fi
      remove_autostart
      if [[ -L "$INSTALL_PATH" ]]; then
        warn "Preserving symbolic-link profile path: $INSTALL_PATH"
      elif [[ -f "$INSTALL_PATH" ]] &&
           { grep -Fq '# FLASH_ARCH_KALI_MINT_OLED_V1' "$INSTALL_PATH" ||
             grep -Fq '# FLASH_OLED_DARK_MODE_KALI_V1' "$INSTALL_PATH"; }; then
        rm -f -- "$INSTALL_PATH"
      elif [[ -e "$INSTALL_PATH" ]]; then
        warn "Preserving a profile path not owned by FLASH: $INSTALL_PATH"
      fi
      info "FLASH Arch × Kali × Mint OLED appearance uninstalled. The separate performance service was left unchanged; use 'performance restore' to remove it."
      ;;
    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"
