#!/usr/bin/env bash
# FLASH_OLED_DARK_MODE_KALI_V1
# FLASH Windows 10 Light OLED: Linux-native classic shell, compositor and Explorer-equivalent profile.
# Reversible, per-user styling for Kali, Linux Mint, KDE Plasma, GNOME and Xfce.
# No sudo for theme-only mode; adaptive performance is explicitly opt-in.
set -Eeuo pipefail

INSTALL_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flash-oled-dark-mode.desktop"
AUTOSTART_WRAPPER="${HOME}/.local/bin/flash-oled-dark-mode-autostart.sh"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode"
WINDOWS10_THEME_VERSION=2
WINDOWS10_RELEASE="22H2"
WINDOWS10_ICON_THEME="FLASH-Windows10-Light"
WINDOWS10_CURSOR_THEME="FLASH-Windows10-Cursors"
WINDOWS10_CURSOR_SIZE=24
WINDOWS10_CURSOR_SOURCE_COMMIT="79d13bb90eb9346a40a2da5a1f5cb24cb919f256"
WINDOWS10_CURSOR_SOURCE_URL="https://codeload.github.com/yeyushengfan258/Win10OS-cursors/tar.gz/${WINDOWS10_CURSOR_SOURCE_COMMIT}"
WINDOWS10_ICON_SOURCE_COMMIT="0f52ff2dce554146f8f76ab2c7a5968fd773400d"
WINDOWS10_ICON_SOURCE_URL="https://codeload.github.com/yeyushengfan258/We10X-icon-theme/tar.gz/${WINDOWS10_ICON_SOURCE_COMMIT}"
THUNAR_SOUND_MODULE_SOURCE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/flash_thunar_sound.c"
THUNAR_SOUND_MODULE="$HOME/.local/lib/gtk-3.0/modules/libflash-thunar-sound.so"
WINDOWS10_SOUND_THEME="FLASH-Windows10"
WINDOWS10_SOUND_THEME_DIR="$HOME/.local/share/sounds/$WINDOWS10_SOUND_THEME"
WINDOWS10_STARTUP_SOUND_AUTOSTART="$AUTOSTART_DIR/flash-windows10-startup-sound.desktop"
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

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
error() { printf '[FLASH][ERROR] %s\n' "$*" >&2; }
die() { error "$*"; exit 1; }

usage() {
  cat <<'HELP'
FLASH WINDOWS 10 LIGHT OLED — WHITE DESKTOP

Usage:
  flash-oled-dark-mode-kali.sh [install|apply] [--desktop auto|xfce|plasma|gnome|cinnamon|mate] [--motion full|balanced|reduced] [--performance]
  flash-oled-dark-mode-kali.sh status
  flash-oled-dark-mode-kali.sh restore|repair|uninstall
  flash-oled-dark-mode-kali.sh performance [enable|status|restore]

Theme profile:
  A Windows 10 light palette with neutral surfaces, classic blue focus, square-corner controls,
  Explorer navigation, a full Windows 10X-style icon theme with FLASH Start/System aliases,
  Windows-style 24px cursor and desktop icons, plus the 4K Hero wallpaper. GTK 2/3/4 and Qt
  receive supported light surfaces. On Xfce, libcanberra events, a local Windows WAV import,
  graphical-login startup audio and a Thunar-only folder/navigation click module are configured.
  Original Microsoft WAV files are imported from a local Windows\\Media directory and are never
  bundled or downloaded by FLASH.
  On Xfce, the installer preserves panel geometry, plugin IDs/order and unrelated items. It only
  changes menu-owned settings on an existing Whisker/Applications Menu item to show the Windows 10
  Start icon. It never creates, deletes, moves, reorders or restarts panel items. Xfwm4 remains the
  Linux-native window manager and Thunar remains the file manager. Panel snapshots remain available
  only for rollback compatibility with earlier FLASH versions. Other desktops keep their native shell
  structure and receive the supported light styling; no Windows binaries are installed.

Responsive performance profile (opt-in):
  --performance installs the existing FLASH Adaptive Performance Tuner
  after validating its downloaded installer. It selects supported CPU
  performance governors/EPP when thermally safe, respects active power
  managers, sizes parallel build jobs from available RAM/GPU memory, adapts
  swap only when active, and can raise DWM/Picom thread priority to nice -5.
  This is adaptive low-latency tuning, not literal zero latency.

Desktop selection:
  --desktop auto       Detect the running desktop from the session environment.
  --desktop plasma     KDE Plasma color scheme, fonts and wallpaper.
  --desktop cinnamon   Linux Mint/Cinnamon theme, panel and GTK styling.
  --desktop gnome      GNOME light preference and blue accent when supported.
  --desktop xfce       Kali/Xfce styling; panel layout/order stay fixed; an existing menu button is styled.
  --desktop mate       MATE appearance profile.
  --motion full        Enable GTK/shell animations and cursor blink (default).
  --motion balanced    Keep native animations with shorter UI transitions.
  --motion reduced     Disable non-essential motion and cursor blinking.

Design language:
  Windows 10 icons: full pinned We10X GPL-3.0 base plus original FLASH Windows Start/System aliases.
  Sounds: local Windows 10 Media WAVs mapped into the FLASH XDG sound theme; startup plays at login.
  Thunar: GTK activation/navigation sound hook is scoped to Thunar and requires a new Xfce login.
  Windows-style cursor: 24px.
  Wallpaper: Windows 10 1903+ Hero JPEG, validated at 3840x2160 before use.
  Desktop icons: Home, This PC, Recycle Bin and attached drives on supported Xfce sessions.
  File Explorer and Task Manager: native desktop entries; Task Manager uses Ctrl+Shift+Esc.
  These application entries never add, remove, reorder or replace any existing panel items.
  Windows 10 22H2 Light OLED target: white canvas (#FFFFFF), light chrome (#F3F3F3),
  dark text (#1F1F1F), classic blue (#0078D7), pale-blue selection (#CDE8FF) and square controls.

Commands:
  install                 Apply theme, install CLI, and enable login apply.
  apply                   Apply the theme now.
  install --performance   Also install/enable the adaptive performance service.
  apply --performance     Apply theme and enable the adaptive performance service.
  performance enable      Install or update the adaptive performance service.
  performance status      Show service and hardware-tuner status.
  performance restore     Stop the service and restore its managed system settings.
  restore                 Restore the original theme and prior FLASH-managed appearance settings.
  repair                  Restore the saved pre-FLASH UI, then re-apply Windows 10 Light OLED.
  uninstall               Restore the theme and remove its CLI/autostart entry.
  status                  Show theme and performance service status.

The performance service is optional and separately reversible. Its thermal
safeguards remain enabled. FLASH does not overclock, raise voltage, force CPU
frequency limits, disable thermal controls, set real-time scheduling, force
GPU clocks, or change kernel/boot settings. It respects TLP and other active
power managers rather than competing with them.

Run as your normal desktop user, never with sudo. This is a Kali/Linux-only
visual profile; all theme changes stay in your home directory. Only the
explicitly requested Linux performance service uses sudo.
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
# Enumerate only existing Xfce application-menu plugins. This does not
# create, remove, reorder, move, resize or restart any panel item.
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
    '.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml' \
    '.config/environment.d/90-flash-windows10-cursor.conf' \
    '.Xresources' \
    '.local/share/applications/flash-windows10-file-manager.desktop' \
    '.local/share/applications/flash-windows10-task-manager.desktop' \
    '.local/share/applications/flash-windows10-terminal.desktop' \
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
  if [[ "$WINDOWS10_STARTUP_SOUND_AUTOSTART" == "$HOME/"* ]]; then
    printf '%s\\n' "${WINDOWS10_STARTUP_SOUND_AUTOSTART#"$HOME"/}"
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
    'org.mate.background|color-shading-type'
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
  for candidate in "Segoe UI" "Inter" "Noto Sans" "DejaVu Sans" "Liberation Sans"; do
    if font_available "$candidate"; then UI_FONT="$candidate"; break; fi
  done
  for candidate in "JetBrains Mono" "Hack" "Fira Code" "Source Code Pro" "Cascadia Code" "DejaVu Sans Mono" "Liberation Mono"; do
    if font_available "$candidate"; then MONO_FONT="$candidate"; break; fi
  done
}

xfconf_targets() {
  printf '%s\n' \
    'xsettings|/Gtk/FontName' \
    'xsettings|/Gtk/MonospaceFontName' \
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
  # Back up only the menu preferences that FLASH will change. Plugin IDs are
  # discovered from the current panel; panel arrays and geometry are never set.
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

}

xfconf_array_targets() {
  printf '%s\n' \
    'xfce4-panel|/panels|int' \
    'xfce4-panel|/panels/panel-1/plugin-ids|int' \
    'xfce4-panel|/plugins/plugin-2/items|string' \
    'xfce4-panel|/plugins/plugin-3/items|string' \
    'xfce4-panel|/plugins/plugin-4/items|string'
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
          xfconf-query -c "$channel" -p "$property" "${arguments[@]}" --array >/dev/null ||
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
    candidates=("Greybird" "Adwaita" "Default" "Mint-Y" "Yaru")
  else
    candidates=("Adwaita" "Greybird" "Mint-Y" "Yaru" "Breeze" "Default")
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
      artwork='<g fill="#0078D7"><path d="M5 10 29 6v23H5z"/><path d="M35 5 59 1v28H35z"/><path d="M5 35h24v23L5 54z"/><path d="M35 35h24v27l-24-4z"/></g>'
      ;;
    folder|folder-open|file-manager)
      artwork='<path d="M4 13a5 5 0 0 1 5-5h15l6 6h25a5 5 0 0 1 5 5v27a6 6 0 0 1-6 6H10a6 6 0 0 1-6-6z" fill="#F4B400"/><path d="M4 21h56v25a6 6 0 0 1-6 6H10a6 6 0 0 1-6-6z" fill="#FFD65A"/><path d="M4 21h56" stroke="#E09A00" stroke-width="2"/>'
      [[ "$kind" == folder-open ]] && artwork='<path d="M4 14a5 5 0 0 1 5-5h15l6 6h25a5 5 0 0 1 5 5v4H4z" fill="#F4B400"/><path d="m3 32 8-7h48l-8 26H8z" fill="#FFD65A" stroke="#E09A00" stroke-width="2"/><path d="m11 25-8 7 6 19" fill="none" stroke="#E09A00" stroke-width="2"/>'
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

install_windows10_icon_base() {
  local root="$1" temporary archive index_file source_root group link resolved marker
  marker="$root/.flash-we10x-source"
  if [[ -f "$marker" ]] && grep -Fqx "$WINDOWS10_ICON_SOURCE_COMMIT" "$marker"; then
    return 0
  fi

  temporary="$(mktemp -d "\${TMPDIR:-/tmp}/flash-we10x-icons.XXXXXX")" || return 1
  archive="$temporary/we10x-icon-theme.tar.gz"
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      -H 'Cache-Control: no-cache' "$WINDOWS10_ICON_SOURCE_URL" -o "$archive" || {
        warn "Could not download the pinned GPL Windows 10X icon base."
        rm -rf -- "$temporary"
        return 1
      }
  elif command -v wget >/dev/null 2>&1; then
    wget --https-only --tries=3 --timeout=45 -O "$archive" "$WINDOWS10_ICON_SOURCE_URL" || {
      warn "Could not download the pinned GPL Windows 10X icon base."
      rm -rf -- "$temporary"
      return 1
    }
  else
    warn "curl or wget is required to download the full Windows icon set."
    rm -rf -- "$temporary"
    return 1
  fi

  tar -tzf "$archive" >/dev/null 2>&1 || {
    warn "The downloaded icon archive is not a valid gzip tarball."
    rm -rf -- "$temporary"
    return 1
  }
  tar -xzf "$archive" -C "$temporary" || {
    warn "Could not extract the pinned icon theme archive."
    rm -rf -- "$temporary"
    return 1
  }

  local -a index_files=()
  mapfile -t index_files < <(
    find "$temporary" -mindepth 3 -maxdepth 3 -type f -path '*/src/index.theme' -print
  )
  if (("\${#index_files[@]}" != 1)); then
    warn "Icon archive did not contain exactly one src/index.theme; refusing an ambiguous payload."
    rm -rf -- "$temporary"
    return 1
  fi
  index_file="\${index_files[0]}"
  source_root="\${index_file%/src/index.theme}"

  if [[ ! -f "$source_root/COPYING" ]] ||
     ! grep -Fq "GNU GENERAL PUBLIC LICENSE" "$source_root/COPYING" ||
     ! grep -Fq "Version 3" "$source_root/COPYING" ||
     [[ ! -f "$source_root/AUTHORS" ]]; then
    warn "The icon archive failed its GPL-3.0 and attribution checks."
    rm -rf -- "$temporary"
    return 1
  fi

  for group in actions animations apps categories devices emblems emotes mimes places preferences status; do
    if [[ ! -d "$source_root/src/$group" ]]; then
      warn "The icon archive is missing required category '$group'."
      rm -rf -- "$temporary"
      return 1
    fi
  done

  # Resolve every source symlink before copying and reject links escaping the
  # pinned source tree. The upstream installer is never executed.
  while IFS= read -r -d '' link; do
    resolved="$(readlink -m "$link" 2>/dev/null || true)"
    case "$resolved" in
      "$source_root/src/"*) ;;
      *)
        warn "Icon archive contains an unsafe symlink: \${link#"$source_root/src/"}"
        rm -rf -- "$temporary"
        return 1
        ;;
    esac
  done < <(find "$source_root/src" -type l -print0)

  cp -a "$source_root/src/." "$root/" || {
    warn "Could not stage the full icon theme."
    rm -rf -- "$temporary"
    return 1
  }
  if [[ -d "$source_root/colors/color-blue" && -d "$root/places/scalable" ]]; then
    cp -f "$source_root"/colors/color-blue/*.svg "$root/places/scalable/" 2>/dev/null || true
  fi
  install -m 0644 "$source_root/COPYING" "$root/COPYING"
  install -m 0644 "$source_root/AUTHORS" "$root/AUTHORS"
  sed -i \
    -e 's/^Name=We10X$/Name=FLASH Windows 10 Light/' \
    -e 's/^Comment=.*/Comment=Windows 10 style full icon theme; We10X GPL-3.0 base with FLASH Start assets/' \
    -e 's/^Inherits=.*/Inherits=hicolor/' \
    "$root/index.theme" || {
      warn "Could not finalize the icon theme index."
      rm -rf -- "$temporary"
      return 1
    }
  printf '%s\n' "$WINDOWS10_ICON_SOURCE_COMMIT" > "$marker"
  chmod 0644 "$marker"
  rm -rf -- "$temporary"
  info "Installed the pinned full We10X icon base (GPL-3.0) with hicolor-only fallback."
  return 0
}

write_windows10_icon_theme() {
  local root="$HOME/.local/share/icons/$WINDOWS10_ICON_THEME"
  local name kind group target
  if [[ -L "$root" || -L "$root/index.theme" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 icon theme path: $root"
    return 0
  fi
  for group in actions animations apps categories devices emblems emotes mimes places preferences status scalable; do
    if [[ -L "$root/$group" ]]; then
      warn "Refusing to write icons through a symbolic-link directory: $root/$group"
      return 0
    fi
  done
  install -d -m 0755 "$root"
  if ! install_windows10_icon_base "$root"; then
    warn "Full icon download was unavailable; retaining FLASH's built-in Windows 10 SVG fallback."
  fi

  for group in actions apps categories devices mimetypes places status; do
    install -d -m 0755 "$root/scalable/$group"
  done

  if [[ -f "$root/index.theme" ]]; then
    if ! grep -Fq 'scalable/actions' "$root/index.theme"; then
      sed -i '/^Directories=/ s/$/,scalable\/actions,scalable\/apps,scalable\/categories,scalable\/devices,scalable\/mimetypes,scalable\/places,scalable\/status/' "$root/index.theme"
    fi
  else
    cat > "$root/index.theme" <<'WINDOWS10ICONFALLBACK'
[Icon Theme]
Name=FLASH Windows 10 Light
Comment=FLASH Windows 10 SVG fallback icon theme
Inherits=hicolor
Directories=scalable/actions,scalable/apps,scalable/categories,scalable/devices,scalable/mimetypes,scalable/places,scalable/status
WINDOWS10ICONFALLBACK
  fi
  for group in actions apps categories devices mimetypes places status; do
    if ! grep -Fqx "[scalable/$group]" "$root/index.theme"; then
      cat >> "$root/index.theme" <<EOF
[scalable/$group]
Context=$(case "$group" in actions) printf Actions ;; apps) printf Applications ;; categories) printf Categories ;; devices) printf Devices ;; mimetypes) printf MimeTypes ;; places) printf Places ;; status) printf Status ;; esac)
Size=64
Type=Scalable
MinSize=16
MaxSize=256

EOF
    fi
  done
  if [[ -L "$root" || -L "$root/scalable" || -L "$root/index.theme" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 icon theme path: $root"
    return 0
  fi
  for group in actions apps categories devices mimetypes places status; do
    if [[ -L "$root/scalable/$group" ]]; then
      warn "Refusing to write icons through a symbolic-link directory: $root/scalable/$group"
      return 0
    fi
  done
  install -d -m 0700 "$root"
  for group in actions apps categories devices mimetypes places status; do
    install -d -m 0755 "$root/scalable/$group"
  done
  cat > "$root/index.theme" <<'WINDOWS10ICONINDEX'
[Icon Theme]
Name=FLASH Windows 10 Light
Comment=Original Windows 10 inspired Metro icon set
Inherits=Adwaita,hicolor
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
    write_windows10_svg_icon "$target" "$kind"
    chmod 0644 "$target"
  done <<'WINDOWS10ICONLIST'
start-here|start|apps
xfce4-whiskermenu|start|apps
org.xfce.panel.whiskermenu|start|apps
xfce4-panel-menu|start|apps
applicationsmenu|start|apps
start-menu|start|apps
system-file-manager|file-manager|apps
utilities-system-monitor|taskmgr|apps
utilities-terminal|terminal|apps
preferences-system|settings|apps
applications-system|settings|apps
internet-web-browser|document|apps
system-search|document|apps
accessories-calculator|document|apps
folder|folder|places
folder-open|folder-open|places
folder-home|folder|places
folder-download|folder|places
folder-documents|folder|places
folder-pictures|folder|places
folder-music|folder|places
folder-videos|folder|places
user-home|home|places
user-desktop|desktop|places
user-trash|trash|places
user-trash-full|trash|places
computer|computer|places
network-workgroup|network|places
drive-harddisk|drive|devices
drive-removable-media|usb|devices
drive-optical|drive|devices
application-pdf|pdf|mimetypes
text-x-generic|document|mimetypes
image-x-generic|image|mimetypes
video-x-generic|video|mimetypes
audio-x-generic|audio|mimetypes
package-x-generic|package|mimetypes
application-zip|package|mimetypes
view-refresh|document|actions
system-shutdown|settings|actions
system-reboot|settings|actions
user-available|document|status
WINDOWS10ICONLIST
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$root" >/dev/null 2>&1 ||
      warn "The Windows 10 icon theme was written, but GTK's icon cache could not be refreshed."
  fi
  info "Full FLASH Windows 10 icon theme installed at $root."
}

find_windows_media_dir() {
  local candidate resolved
  if [[ -n "\${FLASH_WINDOWS_MEDIA_DIR:-}" ]]; then
    [[ -d "$FLASH_WINDOWS_MEDIA_DIR" ]] || return 1
    resolved="$(readlink -f "$FLASH_WINDOWS_MEDIA_DIR" 2>/dev/null || true)"
    [[ -n "$resolved" && -d "$resolved" ]] || return 1
    printf '%s\n' "$resolved"
    return 0
  fi

  for candidate in \
    "$HOME/Windows/Media" "$HOME/windows/Media" \
    /mnt/Windows/Media /mnt/windows/Windows/Media \
    /media/"\${USER:-$(id -un)}"/Windows/Media \
    /run/media/"\${USER:-$(id -un)}"/Windows/Media \
    /media/*/Windows/Media /run/media/*/Windows/Media \
    /mnt/*/Windows/Media; do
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

write_windows10_thunar_sound_module() {
  local temporary source output destination session_file session_tmp module_list
  destination="$THUNAR_SOUND_MODULE"
  if [[ -L "$destination" || -L "$(dirname "$destination")" ]]; then
    warn "Refusing to install the Thunar sound module through a symbolic-link path."
    return 0
  fi
  if [[ -f "$destination" ]] &&
     grep -aFq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V1' "$destination" 2>/dev/null &&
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

  temporary="$(mktemp -d "\${TMPDIR:-/tmp}/flash-thunar-sound.XXXXXX")" || {
    warn "Could not create a temporary Thunar sound-module build directory."
    return 0
  }
  source="$temporary/flash_thunar_sound.c"
  output="$temporary/libflash-thunar-sound.so"
  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 60 --proto '=https' --tlsv1.2 \
      -H 'Cache-Control: no-cache' "$THUNAR_SOUND_MODULE_SOURCE_URL" -o "$source" || {
        warn "Could not download the FLASH Thunar sound module source."
        rm -rf -- "$temporary"
        return 0
      }
  elif command -v wget >/dev/null 2>&1; then
    wget --https-only --tries=3 --timeout=30 -O "$source" "$THUNAR_SOUND_MODULE_SOURCE_URL" || {
      warn "Could not download the FLASH Thunar sound module source."
      rm -rf -- "$temporary"
      return 0
    }
  else
    warn "curl or wget is unavailable; Thunar navigation sound module was not built."
    rm -rf -- "$temporary"
    return 0
  fi

  grep -Fq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V1' "$source" || {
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
  command -v nm >/dev/null 2>&1 &&
    nm -D "$output" 2>/dev/null | grep -Eq '[[:space:]]gtk_module_init
  if [[ -L "$root" || -L "$root/stereo" || -L "$root/index.theme" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 sound-theme path: $root"
    return 0
  fi
  install -d -m 0755 "$root/stereo"
  cat > "$root/index.theme" <<'WINDOWS10SOUNDTHEME'
[Sound Theme]
Name=FLASH Windows 10
Comment=Windows 10 system sounds imported from a local Windows installation
Inherits=freedesktop
Directories=stereo

[stereo]
OutputProfile=stereo
WINDOWS10SOUNDTHEME

  if media="$(find_windows_media_dir 2>/dev/null)"; then
    info "Importing original Windows WAV event sounds from: $media"
    while IFS='|' read -r source_name event; do
      [[ -n "$source_name" && -n "$event" ]] || continue
      source_file="$(find "$media" -maxdepth 1 -type f -iname "$source_name" -print -quit 2>/dev/null || true)"
      [[ -n "$source_file" ]] || continue
      if ! windows_wave_is_valid "$source_file"; then
        warn "Skipping an invalid or oversized Windows WAV file: \${source_file##*/}"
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
    cat > "$root/IMPORTED-SOUNDS.txt" <<EOF
FLASH Windows 10 sound import
Source: $media
Imported from the locally mounted Windows Media folder.
These original Microsoft WAV files are user-local copies and are not distributed in the FLASH repository.
Theme icon-source commit: $WINDOWS10_ICON_SOURCE_COMMIT
EOF
    chmod 0644 "$root/IMPORTED-SOUNDS.txt"
    info "Imported $imported Windows sound-event files/aliases."
  else
    warn "No mounted Windows Media directory was found. FLASH will use the freedesktop fallback sounds until Windows WAV files are imported."
    warn "Mount the Windows volume or set FLASH_WINDOWS_MEDIA_DIR=/path/to/Windows/Media, then rerun the desktop installer."
  fi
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
        xfconf_set xsettings /Gtk/Modules "\${modules}:canberra-gtk-module" string ||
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
Comment=Play the imported Windows logon sound after the desktop session starts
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
    warn "Original Windows startup WAV or canberra-gtk-play is unavailable; no Windows startup autostart was created."
  fi

  if thunar_has_event_sound_support; then
    info "Thunar has native libcanberra file-operation/trash event support; the FLASH GTK module also provides folder-activation click sounds."
  else
    info "The installed Thunar lacks native libcanberra file-operation sounds; the FLASH GTK module supplies folder-activation/navigation clicks independently."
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

apply_xfce_desktop_icons() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  xfconf_set xfce4-desktop /desktop-icons/style 2 int || warn "Could not enable Xfce desktop icons."
  xfconf_set xfce4-desktop /desktop-icons/icon-size 48 uint || warn "Could not set Windows 10 desktop icon size."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-home true bool || warn "Could not show Home on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-filesystem true bool || warn "Could not show This PC on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-trash true bool || warn "Could not show Recycle Bin on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-fixed true bool || warn "Could not show fixed drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-removable true bool || warn "Could not show removable drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-network-removable true bool || warn "Could not show network locations on the desktop."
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
  xfwm_theme="$(choose_existing_theme xfwm || true)"
  gtk_theme="$(choose_existing_theme gtk || true)"
  icon_theme="$(choose_existing_icon_theme || true)"
  cursor_theme="$(choose_existing_cursor_theme || true)"
  xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" || warn "Could not set the Xfce UI font."
  xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" || warn "Could not set the Xfce monospace font."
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

write_windows10_xfce_launchers() {
  local applications="$HOME/.local/share/applications"
  local file_manager_cmd task_manager_cmd task_manager_exec terminal_cmd
  install -d -m 0700 "$applications"

  file_manager_cmd="$(command -v thunar || command -v xdg-open || true)"
  if [[ -n "$file_manager_cmd" ]]; then
    cat > "$applications/flash-windows10-file-manager.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=File Explorer
Comment=Open files and folders
Exec=$file_manager_cmd %U
Icon=system-file-manager
Terminal=false
StartupNotify=true
Categories=System;FileTools;
EOF
    chmod 0644 "$applications/flash-windows10-file-manager.desktop"
  else
    warn "No file-manager was found; the File Explorer desktop application entry was skipped."
  fi

  task_manager_cmd="$(command -v xfce4-taskmanager || command -v gnome-system-monitor || command -v mate-system-monitor || true)"
  if [[ -n "$task_manager_cmd" ]]; then
    task_manager_exec="$task_manager_cmd"
  else
    terminal_cmd="$(command -v xfce4-terminal || command -v x-terminal-emulator || command -v xterm || true)"
    if [[ -n "$terminal_cmd" ]] && command -v htop >/dev/null 2>&1; then
      task_manager_exec="$terminal_cmd -e $(command -v htop)"
    elif [[ -n "$terminal_cmd" ]] && command -v top >/dev/null 2>&1; then
      task_manager_exec="$terminal_cmd -e $(command -v top)"
    else
      task_manager_exec=""
      warn "No graphical task manager or terminal process viewer was found; the Task Manager desktop entry was skipped."
    fi
  fi
  if [[ -n "$task_manager_exec" ]]; then
    cat > "$applications/flash-windows10-task-manager.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Task Manager
Comment=Inspect and manage running processes
Exec=$task_manager_exec
Icon=utilities-system-monitor
Terminal=false
StartupNotify=true
Categories=System;Monitor;
EOF
    chmod 0644 "$applications/flash-windows10-task-manager.desktop"
    xfconf_set xfce4-keyboard-shortcuts '/commands/custom/<Primary><Shift>Escape' "$task_manager_exec" string ||
      warn "Could not bind Ctrl+Shift+Esc to Task Manager."
  fi

  terminal_cmd="$(command -v xfce4-terminal || command -v x-terminal-emulator || true)"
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

apply_xfce_windows10_taskbar() {
  # Keep the existing panel structure intact. The Start-menu button is configured
  # separately through menu-owned plugin properties; never change panel geometry,
  # plugin IDs/order, unrelated launchers, or restart xfce4-panel here.
  info "Preserving the existing Xfce panel geometry and item inventory/order; existing menu-specific settings are managed separately."
  return 0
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

  apply_thunar_explorer_preferences
  info "Windows 10 Light OLED styling applied to GTK apps, native shells and file-manager surfaces."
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
  # Preserve unrelated Terminal settings while applying a legible grayscale palette.
  ini_set "$file" Configuration ColorForeground '#1F1F1F'
  ini_set "$file" Configuration ColorBackground '#FFFFFF'
  ini_set "$file" Configuration ColorCursor '#0078D7'
  ini_set "$file" Configuration ColorSelection '#CDE8FF'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#FFFFFF;#C50F1F;#13A10E;#C19C00;#0078D7;#881798;#3A96DD;#1F1F1F;#767676;#E74856;#16C60C;#F9F1A5;#3B78FF;#B4009E;#61D6D6;#000000'
  ini_set "$file" Configuration FontName "$MONO_FONT 10"
  ini_set "$file" Configuration MiscUseSystemFont 'FALSE'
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
    info "Mousepad editor set to Windows 10 Light OLED with a readable light syntax hierarchy."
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
Name=FLASH Windows 10 Light OLED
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
Name=FLASH Windows 10 Light OLED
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
  local schema key
  if command -v gsettings >/dev/null 2>&1; then
    for schema in org.gnome.desktop.interface org.mate.interface org.cinnamon.desktop.interface; do
      if ! gsettings list-schemas 2>/dev/null | grep -Fxq "$schema"; then
        continue
      fi
      for key in enable-animations gtk-enable-animations; do
        if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq "$key"; then
          gsettings set "$schema" "$key" "$GTK_ANIMATIONS_BOOL" ||
            warn "Could not set animation preference via $schema:$key."
        fi
      done
    done
  fi
  if [[ "${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}" == *[Xx][Ff][Cc][Ee]* ]] ||
     [[ "$DESKTOP_OVERRIDE" == "xfce" ]] || pgrep -x xfce4-panel >/dev/null 2>&1 || pgrep -x xfdesktop >/dev/null 2>&1; then
    xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce GTK animation preference."
    xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce cursor blink preference."
  fi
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
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 "$PERFORMANCE_INSTALLER_URL" -o "$destination" || return 1
  elif command -v wget >/dev/null 2>&1; then
    wget --https-only --tries=3 --timeout=30 -O "$destination" "$PERFORMANCE_INSTALLER_URL" || return 1
  else
    error "Performance setup needs curl or wget; install one and rerun."
    return 1
  fi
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
# FLASH Windows 10 Light OLED — apply after the graphical desktop session starts.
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
Name=FLASH Windows 10 Light OLED
Comment=Re-apply the Windows 10 Light OLED desktop design at login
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

restore_legacy_profile_if_detected() {
  [[ -f "$MANIFEST" ]] || return 0
  local file
  for file in "$HOME/.config/gtk-3.0/gtk.css" "$HOME/.config/gtk-4.0/gtk.css" "$HOME/.gtkrc-2.0"; do
    [[ -f "$file" && ! -L "$file" ]] || continue
    if grep -Eq 'FLASH Elliot Workstation V3|flash-oled-spin|#00E5C0|#60A5FA|#003A42' "$file"; then
      warn "Legacy neon FLASH styling detected; restoring the saved first-run settings before applying Windows 10 Light OLED."
      extend_file_backup_manifest
      restore_theme
      return 0
    fi
  done
}

apply_theme() {
  restore_legacy_profile_if_detected
  create_backup
  choose_fonts
  write_windows10_icon_theme
  write_windows10_sound_theme
  write_windows10_cursor_theme
  write_gtk3_css
  write_gtk4_css
  write_gtk2_theme
  write_xfce_terminal
  write_mousepad_colorscheme
  create_windows10_light_oled_wallpaper || true
  apply_desktop_specific
  write_windows10_light_oled_shell
  apply_motion_profile

  info "FLASH Windows 10 Light OLED applied: Windows 10 light surfaces, Metro icons, Windows-style 24px pointer, 4K Hero wallpaper, square-corner controls and classic blue accents."
  info "Kali/Linux desktop profile configured for $SELECTED_DESKTOP: Windows 10 GTK/Qt styling, native window manager, Explorer-equivalent file manager, icons, pointer, wallpaper and terminal/editor colors; Xfce panel layout/order are preserved and existing menu-owned settings are managed."
  info "UI font: $UI_FONT; monospace font: $MONO_FONT."
  info "Restart affected applications or log out and back in to reload every theme setting."
}

restore_theme() {
  [[ -f "$MANIFEST" ]] || die "No FLASH backup was found. Nothing was restored."
  normalize_file_backup_manifest

  local restore_errors=0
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
  info "Desktop repair completed: backed-up settings restored, then Windows 10 Light OLED applied."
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
  local current_wallpaper=""
  if jpeg_is_3840x2160 "$WINDOWS10_DEFAULT_WALLPAPER_FILE"; then
    current_wallpaper="$WINDOWS10_DEFAULT_WALLPAPER_FILE"
  elif [[ -s "$WALLPAPER_FILE" ]]; then
    current_wallpaper="$WALLPAPER_FILE"
  fi
  printf 'FLASH Windows 10 Light OLED (release %s)\n' "$WINDOWS10_RELEASE"
  printf '  User: %s\n' "${USER:-$(id -un)}"
  printf '  Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
  printf '  Session: %s\n' "${XDG_SESSION_TYPE:-unknown}"
  printf '  Desktop profile: %s\n' "${SELECTED_DESKTOP:-$(detect_desktop)}"
  printf '  Appearance target: Windows 10 %s Light OLED\n' "$WINDOWS10_RELEASE"
  printf '  Motion profile: %s\n' "$MOTION_PROFILE"
  if [[ -f "$MANIFEST" ]]; then
    printf '  Theme backup: present (%s)\n' "$STATE_DIR"
    printf '  GTK3 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-3.0/gtk.css" ]] && echo present || echo missing )"
    printf '  GTK4 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-4.0/gtk.css" ]] && echo present || echo missing )"
    printf '  Windows 10 wallpaper: %s\n' "$( [[ -n "$current_wallpaper" ]] && echo present || echo missing )"
    printf '  Windows 10 4K Hero JPEG: %s\n' "$( jpeg_is_3840x2160 "$WINDOWS10_DEFAULT_WALLPAPER_FILE" && echo verified || echo fallback-or-missing )"
    printf '  Windows 10 icon theme: %s\n' "$( [[ -f "$HOME/.local/share/icons/$WINDOWS10_ICON_THEME/index.theme" ]] && echo present || echo missing )"
    printf '  Windows 10 icon base: %s\n' "$( [[ -f "$HOME/.local/share/icons/$WINDOWS10_ICON_THEME/.flash-we10x-source" ]] && echo full-GPL-theme || echo FLASH-SVG-fallback )"
    printf '  Windows 10 imported sounds: %s\n' "$(find "$WINDOWS10_SOUND_THEME_DIR/stereo" -maxdepth 1 -type f -name '*.wav' 2>/dev/null | wc -l | tr -d ' ') WAV event aliases"
    printf '  Windows 10 startup sound: %s\n' "$( [[ -f "$WINDOWS10_STARTUP_SOUND_AUTOSTART" ]] && echo enabled || echo not-configured )"
    printf '  Thunar navigation sound module: %s\n' "$( [[ -f "$THUNAR_SOUND_MODULE" ]] && echo installed || echo unavailable )"
    printf '  Windows 10 cursor theme: %s (%spx)\n' "$WINDOWS10_CURSOR_THEME" "$WINDOWS10_CURSOR_SIZE"
    if [[ "$(detect_desktop)" == "xfce" ]] && command -v xfconf-query >/dev/null 2>&1; then
      printf '  Existing Xfce panel: geometry and item order preserved; existing menu button settings are managed\n'
    fi
  else
    printf '  Theme backup: not created\n'
  fi
  printf '  Installed command: %s\n' "$( [[ -x "$INSTALL_PATH" ]] && echo yes || echo no )"
  printf '\n'
  performance_status
}
install_self() {
  local source="${BASH_SOURCE[0]}" source_real install_real
  if [[ -f "$source" ]]; then
    source_real="$(readlink -f "$source")"
    install_real="$(readlink -m "$INSTALL_PATH")"
    if [[ "$source_real" == "$install_real" ]]; then
      chmod 0755 "$INSTALL_PATH" || warn "Could not refresh executable permissions on $INSTALL_PATH."
      info "Installed command is already running from its target path: $INSTALL_PATH"
      return 0
    fi
    install -d -m 0755 "$(dirname "$INSTALL_PATH")"
    install -m 0755 "$source_real" "$INSTALL_PATH"
    info "Installed command: $INSTALL_PATH"
  else
    warn "Could not locate the downloaded script to install a local copy. The theme is applied; rerun from a saved file to install the command."
  fi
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
        # Upgrade from a previous FLASH build by restoring the user's first-run
        # snapshot before applying the new managed style blocks.
        extend_file_backup_manifest
        restore_theme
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
      rm -f -- "$INSTALL_PATH"
      info "FLASH Windows 10 Light OLED Workstation theme uninstalled. The separate performance service was left unchanged; use 'performance restore' to remove it."
      ;;
    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"
 || {
      warn "The compiled Thunar sound module does not export gtk_module_init."
      rm -rf -- "$temporary"
      return 0
    }

  if [[ -e "$destination" ]]; then
    if ! grep -aFq 'FLASH_THUNAR_EVENT_SOUND_MODULE_V1' "$destination" 2>/dev/null; then
      warn "Refusing to replace an unowned GTK module at $destination."
      rm -rf -- "$temporary"
      return 0
    fi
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
    session_tmp="$(mktemp "\${session_file}.flash.XXXXXX")" || {
      warn "Could not stage ~/.xsessionrc for GTK module discovery."
      return 0
    }
    [[ ! -f "$session_file" ]] || cat "$session_file" > "$session_tmp"
    cat >> "$session_tmp" <<'WINDOWS10GTKPATH'
# FLASH_WINDOWS10_GTK_PATH
export GTK_PATH="\${HOME}/.local/lib\${GTK_PATH:+:\${GTK_PATH}}"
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
        xfconf_set xsettings /Gtk/Modules "\${module_list}:flash-thunar-sound" string ||
          warn "Could not register the Thunar navigation sound module in Xfconf."
      else
        xfconf_set xsettings /Gtk/Modules "flash-thunar-sound" string ||
          warn "Could not register the Thunar navigation sound module in Xfconf."
      fi
      ;;
  esac
  info "Installed the Thunar GTK 3 navigation sound hook; it is scoped to the Thunar process."
}

write_windows10_sound_theme() {
  local root="$WINDOWS10_SOUND_THEME_DIR"
  local media="" source_name event source_file imported=0
  if [[ -L "$root" || -L "$root/stereo" || -L "$root/index.theme" ]]; then
    warn "Refusing to overwrite a symbolic-link Windows 10 sound-theme path: $root"
    return 0
  fi
  install -d -m 0755 "$root/stereo"
  cat > "$root/index.theme" <<'WINDOWS10SOUNDTHEME'
[Sound Theme]
Name=FLASH Windows 10
Comment=Windows 10 system sounds imported from a local Windows installation
Inherits=freedesktop
Directories=stereo

[stereo]
OutputProfile=stereo
WINDOWS10SOUNDTHEME

  if media="$(find_windows_media_dir 2>/dev/null)"; then
    info "Importing original Windows WAV event sounds from: $media"
    while IFS='|' read -r source_name event; do
      [[ -n "$source_name" && -n "$event" ]] || continue
      source_file="$(find "$media" -maxdepth 1 -type f -iname "$source_name" -print -quit 2>/dev/null || true)"
      [[ -n "$source_file" ]] || continue
      if ! windows_wave_is_valid "$source_file"; then
        warn "Skipping an invalid or oversized Windows WAV file: \${source_file##*/}"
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
    cat > "$root/IMPORTED-SOUNDS.txt" <<EOF
FLASH Windows 10 sound import
Source: $media
Imported from the locally mounted Windows Media folder.
These original Microsoft WAV files are user-local copies and are not distributed in the FLASH repository.
Theme icon-source commit: $WINDOWS10_ICON_SOURCE_COMMIT
EOF
    chmod 0644 "$root/IMPORTED-SOUNDS.txt"
    info "Imported $imported Windows sound-event files/aliases."
  else
    warn "No mounted Windows Media directory was found. FLASH will use the freedesktop fallback sounds until Windows WAV files are imported."
    warn "Mount the Windows volume or set FLASH_WINDOWS_MEDIA_DIR=/path/to/Windows/Media, then rerun the desktop installer."
  fi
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
        xfconf_set xsettings /Gtk/Modules "\${modules}:canberra-gtk-module" string ||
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
Comment=Play the imported Windows logon sound after the desktop session starts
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
    warn "Original Windows startup WAV or canberra-gtk-play is unavailable; no Windows startup autostart was created."
  fi

  if thunar_has_event_sound_support; then
    info "Installed Thunar build advertises libcanberra support; its file-manager event sounds are enabled through the FLASH Windows 10 theme."
  else
    warn "This Thunar build does not expose the 4.21.6+ libcanberra sound hooks. GTK event sounds are enabled, but folder-navigation click playback cannot be guaranteed without a Thunar build compiled with libcanberra support."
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

apply_xfce_desktop_icons() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  xfconf_set xfce4-desktop /desktop-icons/style 2 int || warn "Could not enable Xfce desktop icons."
  xfconf_set xfce4-desktop /desktop-icons/icon-size 48 uint || warn "Could not set Windows 10 desktop icon size."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-home true bool || warn "Could not show Home on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-filesystem true bool || warn "Could not show This PC on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-trash true bool || warn "Could not show Recycle Bin on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-fixed true bool || warn "Could not show fixed drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-device-removable true bool || warn "Could not show removable drives on the desktop."
  xfconf_set xfce4-desktop /desktop-icons/file-icons/show-network-removable true bool || warn "Could not show network locations on the desktop."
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
  xfwm_theme="$(choose_existing_theme xfwm || true)"
  gtk_theme="$(choose_existing_theme gtk || true)"
  icon_theme="$(choose_existing_icon_theme || true)"
  cursor_theme="$(choose_existing_cursor_theme || true)"
  xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" || warn "Could not set the Xfce UI font."
  xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" || warn "Could not set the Xfce monospace font."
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

write_windows10_xfce_launchers() {
  local applications="$HOME/.local/share/applications"
  local file_manager_cmd task_manager_cmd task_manager_exec terminal_cmd
  install -d -m 0700 "$applications"

  file_manager_cmd="$(command -v thunar || command -v xdg-open || true)"
  if [[ -n "$file_manager_cmd" ]]; then
    cat > "$applications/flash-windows10-file-manager.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=File Explorer
Comment=Open files and folders
Exec=$file_manager_cmd %U
Icon=system-file-manager
Terminal=false
StartupNotify=true
Categories=System;FileTools;
EOF
    chmod 0644 "$applications/flash-windows10-file-manager.desktop"
  else
    warn "No file-manager was found; the File Explorer desktop application entry was skipped."
  fi

  task_manager_cmd="$(command -v xfce4-taskmanager || command -v gnome-system-monitor || command -v mate-system-monitor || true)"
  if [[ -n "$task_manager_cmd" ]]; then
    task_manager_exec="$task_manager_cmd"
  else
    terminal_cmd="$(command -v xfce4-terminal || command -v x-terminal-emulator || command -v xterm || true)"
    if [[ -n "$terminal_cmd" ]] && command -v htop >/dev/null 2>&1; then
      task_manager_exec="$terminal_cmd -e $(command -v htop)"
    elif [[ -n "$terminal_cmd" ]] && command -v top >/dev/null 2>&1; then
      task_manager_exec="$terminal_cmd -e $(command -v top)"
    else
      task_manager_exec=""
      warn "No graphical task manager or terminal process viewer was found; the Task Manager desktop entry was skipped."
    fi
  fi
  if [[ -n "$task_manager_exec" ]]; then
    cat > "$applications/flash-windows10-task-manager.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Task Manager
Comment=Inspect and manage running processes
Exec=$task_manager_exec
Icon=utilities-system-monitor
Terminal=false
StartupNotify=true
Categories=System;Monitor;
EOF
    chmod 0644 "$applications/flash-windows10-task-manager.desktop"
    xfconf_set xfce4-keyboard-shortcuts '/commands/custom/<Primary><Shift>Escape' "$task_manager_exec" string ||
      warn "Could not bind Ctrl+Shift+Esc to Task Manager."
  fi

  terminal_cmd="$(command -v xfce4-terminal || command -v x-terminal-emulator || true)"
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

apply_xfce_windows10_taskbar() {
  # Keep the existing panel structure intact. The Start-menu button is configured
  # separately through menu-owned plugin properties; never change panel geometry,
  # plugin IDs/order, unrelated launchers, or restart xfce4-panel here.
  info "Preserving the existing Xfce panel geometry and item inventory/order; existing menu-specific settings are managed separately."
  return 0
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

  apply_thunar_explorer_preferences
  info "Windows 10 Light OLED styling applied to GTK apps, native shells and file-manager surfaces."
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
  # Preserve unrelated Terminal settings while applying a legible grayscale palette.
  ini_set "$file" Configuration ColorForeground '#1F1F1F'
  ini_set "$file" Configuration ColorBackground '#FFFFFF'
  ini_set "$file" Configuration ColorCursor '#0078D7'
  ini_set "$file" Configuration ColorSelection '#CDE8FF'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#FFFFFF;#C50F1F;#13A10E;#C19C00;#0078D7;#881798;#3A96DD;#1F1F1F;#767676;#E74856;#16C60C;#F9F1A5;#3B78FF;#B4009E;#61D6D6;#000000'
  ini_set "$file" Configuration FontName "$MONO_FONT 10"
  ini_set "$file" Configuration MiscUseSystemFont 'FALSE'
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
    info "Mousepad editor set to Windows 10 Light OLED with a readable light syntax hierarchy."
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
Name=FLASH Windows 10 Light OLED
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
Name=FLASH Windows 10 Light OLED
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
  local schema key
  if command -v gsettings >/dev/null 2>&1; then
    for schema in org.gnome.desktop.interface org.mate.interface org.cinnamon.desktop.interface; do
      if ! gsettings list-schemas 2>/dev/null | grep -Fxq "$schema"; then
        continue
      fi
      for key in enable-animations gtk-enable-animations; do
        if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq "$key"; then
          gsettings set "$schema" "$key" "$GTK_ANIMATIONS_BOOL" ||
            warn "Could not set animation preference via $schema:$key."
        fi
      done
    done
  fi
  if [[ "${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}" == *[Xx][Ff][Cc][Ee]* ]] ||
     [[ "$DESKTOP_OVERRIDE" == "xfce" ]] || pgrep -x xfce4-panel >/dev/null 2>&1 || pgrep -x xfdesktop >/dev/null 2>&1; then
    xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce GTK animation preference."
    xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce cursor blink preference."
  fi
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
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 "$PERFORMANCE_INSTALLER_URL" -o "$destination" || return 1
  elif command -v wget >/dev/null 2>&1; then
    wget --https-only --tries=3 --timeout=30 -O "$destination" "$PERFORMANCE_INSTALLER_URL" || return 1
  else
    error "Performance setup needs curl or wget; install one and rerun."
    return 1
  fi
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
# FLASH Windows 10 Light OLED — apply after the graphical desktop session starts.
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
Name=FLASH Windows 10 Light OLED
Comment=Re-apply the Windows 10 Light OLED desktop design at login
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

restore_legacy_profile_if_detected() {
  [[ -f "$MANIFEST" ]] || return 0
  local file
  for file in "$HOME/.config/gtk-3.0/gtk.css" "$HOME/.config/gtk-4.0/gtk.css" "$HOME/.gtkrc-2.0"; do
    [[ -f "$file" && ! -L "$file" ]] || continue
    if grep -Eq 'FLASH Elliot Workstation V3|flash-oled-spin|#00E5C0|#60A5FA|#003A42' "$file"; then
      warn "Legacy neon FLASH styling detected; restoring the saved first-run settings before applying Windows 10 Light OLED."
      extend_file_backup_manifest
      restore_theme
      return 0
    fi
  done
}

apply_theme() {
  restore_legacy_profile_if_detected
  create_backup
  choose_fonts
  write_windows10_icon_theme
  write_windows10_sound_theme
  write_windows10_cursor_theme
  write_gtk3_css
  write_gtk4_css
  write_gtk2_theme
  write_xfce_terminal
  write_mousepad_colorscheme
  create_windows10_light_oled_wallpaper || true
  apply_desktop_specific
  write_windows10_light_oled_shell
  apply_motion_profile

  info "FLASH Windows 10 Light OLED applied: Windows 10 light surfaces, Metro icons, Windows-style 24px pointer, 4K Hero wallpaper, square-corner controls and classic blue accents."
  info "Kali/Linux desktop profile configured for $SELECTED_DESKTOP: Windows 10 GTK/Qt styling, native window manager, Explorer-equivalent file manager, icons, pointer, wallpaper and terminal/editor colors; Xfce panel layout/order are preserved and existing menu-owned settings are managed."
  info "UI font: $UI_FONT; monospace font: $MONO_FONT."
  info "Restart affected applications or log out and back in to reload every theme setting."
}

restore_theme() {
  [[ -f "$MANIFEST" ]] || die "No FLASH backup was found. Nothing was restored."
  normalize_file_backup_manifest

  local restore_errors=0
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
  info "Desktop repair completed: backed-up settings restored, then Windows 10 Light OLED applied."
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
  local current_wallpaper=""
  if jpeg_is_3840x2160 "$WINDOWS10_DEFAULT_WALLPAPER_FILE"; then
    current_wallpaper="$WINDOWS10_DEFAULT_WALLPAPER_FILE"
  elif [[ -s "$WALLPAPER_FILE" ]]; then
    current_wallpaper="$WALLPAPER_FILE"
  fi
  printf 'FLASH Windows 10 Light OLED (release %s)\n' "$WINDOWS10_RELEASE"
  printf '  User: %s\n' "${USER:-$(id -un)}"
  printf '  Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
  printf '  Session: %s\n' "${XDG_SESSION_TYPE:-unknown}"
  printf '  Desktop profile: %s\n' "${SELECTED_DESKTOP:-$(detect_desktop)}"
  printf '  Appearance target: Windows 10 %s Light OLED\n' "$WINDOWS10_RELEASE"
  printf '  Motion profile: %s\n' "$MOTION_PROFILE"
  if [[ -f "$MANIFEST" ]]; then
    printf '  Theme backup: present (%s)\n' "$STATE_DIR"
    printf '  GTK3 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-3.0/gtk.css" ]] && echo present || echo missing )"
    printf '  GTK4 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-4.0/gtk.css" ]] && echo present || echo missing )"
    printf '  Windows 10 wallpaper: %s\n' "$( [[ -n "$current_wallpaper" ]] && echo present || echo missing )"
    printf '  Windows 10 4K Hero JPEG: %s\n' "$( jpeg_is_3840x2160 "$WINDOWS10_DEFAULT_WALLPAPER_FILE" && echo verified || echo fallback-or-missing )"
    printf '  Windows 10 icon theme: %s\n' "$( [[ -f "$HOME/.local/share/icons/$WINDOWS10_ICON_THEME/index.theme" ]] && echo present || echo missing )"
    printf '  Windows 10 icon base: %s\n' "$( [[ -f "$HOME/.local/share/icons/$WINDOWS10_ICON_THEME/.flash-we10x-source" ]] && echo full-GPL-theme || echo FLASH-SVG-fallback )"
    printf '  Windows 10 imported sounds: %s\n' "$(find "$WINDOWS10_SOUND_THEME_DIR/stereo" -maxdepth 1 -type f -name '*.wav' 2>/dev/null | wc -l | tr -d ' ') WAV event aliases"
    printf '  Windows 10 startup sound: %s\n' "$( [[ -f "$WINDOWS10_STARTUP_SOUND_AUTOSTART" ]] && echo enabled || echo not-configured )"
    printf '  Windows 10 cursor theme: %s (%spx)\n' "$WINDOWS10_CURSOR_THEME" "$WINDOWS10_CURSOR_SIZE"
    if [[ "$(detect_desktop)" == "xfce" ]] && command -v xfconf-query >/dev/null 2>&1; then
      printf '  Existing Xfce panel: geometry and item order preserved; existing menu button settings are managed\n'
    fi
  else
    printf '  Theme backup: not created\n'
  fi
  printf '  Installed command: %s\n' "$( [[ -x "$INSTALL_PATH" ]] && echo yes || echo no )"
  printf '\n'
  performance_status
}
install_self() {
  local source="${BASH_SOURCE[0]}" source_real install_real
  if [[ -f "$source" ]]; then
    source_real="$(readlink -f "$source")"
    install_real="$(readlink -m "$INSTALL_PATH")"
    if [[ "$source_real" == "$install_real" ]]; then
      chmod 0755 "$INSTALL_PATH" || warn "Could not refresh executable permissions on $INSTALL_PATH."
      info "Installed command is already running from its target path: $INSTALL_PATH"
      return 0
    fi
    install -d -m 0755 "$(dirname "$INSTALL_PATH")"
    install -m 0755 "$source_real" "$INSTALL_PATH"
    info "Installed command: $INSTALL_PATH"
  else
    warn "Could not locate the downloaded script to install a local copy. The theme is applied; rerun from a saved file to install the command."
  fi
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
        # Upgrade from a previous FLASH build by restoring the user's first-run
        # snapshot before applying the new managed style blocks.
        extend_file_backup_manifest
        restore_theme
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
      rm -f -- "$INSTALL_PATH"
      info "FLASH Windows 10 Light OLED Workstation theme uninstalled. The separate performance service was left unchanged; use 'performance restore' to remove it."
      ;;
    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"
