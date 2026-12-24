#!/usr/bin/env bash
# FLASH_OLED_DARK_MODE_KALI_V1
# FLASH Windows 10 Dark: Linux-native Fluent shell, compositor and Explorer-equivalent profile.
# Reversible, per-user styling for Kali, Linux Mint, KDE Plasma, GNOME and Xfce.
# No sudo for theme-only mode; adaptive performance is explicitly opt-in.
set -Eeuo pipefail

INSTALL_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flash-oled-dark-mode.desktop"
AUTOSTART_WRAPPER="${HOME}/.local/bin/flash-oled-dark-mode-autostart.sh"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode"
WINDOWS10_THEME_VERSION=1
WINDOWS10_RELEASE="22H2"
PERFORMANCE_INSTALLER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh"
WALLPAPER_FILE="$HOME/.local/share/backgrounds/flash-windows10-dark-wallpaper.svg"
BACKUP_DIR="$STATE_DIR/original"
MANIFEST="$STATE_DIR/manifest"
GNOME_BACKUP="$STATE_DIR/gnome-color-scheme"
GNOME_ANIM_BACKUP="$STATE_DIR/gnome-enable-animations"
MATE_ANIM_BACKUP="$STATE_DIR/mate-enable-animations"
MOUSEPAD_SCHEME_BACKUP="$STATE_DIR/mousepad-color-scheme"
MOUSEPAD_LINES_BACKUP="$STATE_DIR/mousepad-line-numbers"
MOUSEPAD_CURRENT_LINE_BACKUP="$STATE_DIR/mousepad-highlight-current-line"
XFCONF_BACKUP="$STATE_DIR/xfconf-manifest"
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
FLASH WINDOWS 10 DARK — GRAPHITE DESKTOP

Usage:
  flash-oled-dark-mode-kali.sh [install|apply] [--desktop auto|xfce|plasma|gnome|cinnamon|mate] [--motion full|balanced|reduced] [--performance]
  flash-oled-dark-mode-kali.sh status
  flash-oled-dark-mode-kali.sh restore|repair|uninstall
  flash-oled-dark-mode-kali.sh performance [enable|status|restore]

Theme profile:
  A Windows 10 dark palette with graphite surfaces, classic Windows blue focus,
  square-corner controls, compact Explorer-like navigation and a 4K Windows 10-inspired wallpaper.
  GTK 2, GTK 3, GTK 4 and Qt applications receive dark surfaces while existing
  icon/cursor themes and user CSS remain intact. Xfwm4/KWin stay the Linux-native window
  managers (DWM-equivalent); Thunar/Dolphin/Nautilus remain the file managers
  (Explorer-equivalent). This does not install Windows EXEs. Translucent flyout
  styling uses KWin blur where supported. Existing panel positions and plugins
  are preserved. Motion profiles remain full, balanced or reduced.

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
  --desktop gnome      GNOME dark preference and blue accent when supported.
  --desktop xfce       Existing Kali/Xfce profile.
  --desktop mate       MATE appearance profile.
  --motion full        Enable GTK/shell animations and cursor blink (default).
  --motion balanced    Keep native animations with shorter UI transitions.
  --motion reduced     Disable non-essential motion and cursor blinking.

Design language:
  Windows 10 Dark / Experimental (Future Platforms) design target: build
  22H2 (Microsoft preview dated 2026-12-14). Pitch-black OLED base,
  Fluent dark surfaces, cyan-blue accent, rounded controls and subtle motion.

Commands:
  install                 Apply theme, install CLI, and enable login apply.
  apply                   Apply the theme now.
  install --performance   Also install/enable the adaptive performance service.
  apply --performance     Apply theme and enable the adaptive performance service.
  performance enable      Install or update the adaptive performance service.
  performance status      Show service and hardware-tuner status.
  performance restore     Stop the service and restore its managed system settings.
  restore                 Restore the original user theme/settings backup.
  repair                  Restore the saved pre-FLASH UI, then re-apply Windows 10 Dark.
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
target_files() {
  printf '%s\n' \
    '.gtkrc-2.0' \
    '.local/share/backgrounds/flash-elliot-mr-robot-oled-wallpaper.svg' \
    '.local/share/backgrounds/flash-fallen-windows10-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows10-dark-wallpaper.svg' \
    '.local/share/backgrounds/flash-windows11-canary-oled-wallpaper.svg' \
    '.local/share/color-schemes/FLASH-Windows11-Canary-OLED.colors' \
    '.local/share/color-schemes/FLASH-Fallen-Angelcore-Mono.colors' \
    '.local/share/gtksourceview-3.0/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-4/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-5/styles/flash-angelcore-mono.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-angelcore-mono.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-angelcore-mono.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-angelcore-mono.xml' \
    '.themes/FLASH-Windows11-Canary-OLED/index.theme' \
    '.themes/FLASH-Windows11-Canary-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Windows11-Canary-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows11-Canary-OLED/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/index.theme' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gtk-3.0/gtk.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gtk-4.0/gtk.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/cinnamon/metadata.json' \
    '.themes/FLASH-Fallen-Angelcore-Mono/cinnamon/cinnamon.css' \
    '.themes/FLASH-Fallen-Angelcore-Mono/gnome-shell/gnome-shell.css' \
    '.config/dolphinrc' \
    '.config/kwinrc' \
    '.local/share/color-schemes/FLASH-Windows10-Dark.colors' \
    '.config/gtk-3.0/gtk.css' \
    '.config/gtk-3.0/settings.ini' \
    '.config/gtk-4.0/gtk.css' \
    '.config/gtk-4.0/settings.ini' \
    '.config/xfce4/terminal/terminalrc' \
    '.local/share/gtksourceview-3.0/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-4/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-5/styles/flash-windows10-dark.xml' \
    '.local/share/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-windows10-dark.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-windows10-dark.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-windows10-dark.xml' \
    '.config/kdeglobals' \
    '.config/plasma-org.kde.plasma.desktop-appletsrc' \
    '.local/share/color-schemes/FLASH-Elliot-OLED.colors' \
    '.local/share/color-schemes/FLASH-Windows10-Dark.colors' \
    '.local/share/color-schemes/FLASH-Windows10-Dark.colors' \
    '.themes/FLASH-Elliot-OLED/index.theme' \
    '.themes/FLASH-Elliot-OLED/gtk-3.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/gtk-4.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Elliot-OLED/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Windows10-Dark/index.theme' \
    '.themes/FLASH-Windows10-Dark/gtk-3.0/gtk.css' \
    '.themes/FLASH-Windows10-Dark/gtk-4.0/gtk.css' \
    '.themes/FLASH-Windows10-Dark/cinnamon/metadata.json' \
    '.themes/FLASH-Windows10-Dark/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows10-Dark/gnome-shell/gnome-shell.css' \
    '.themes/FLASH-Windows10-Dark/index.theme' \
    '.themes/FLASH-Windows10-Dark/cinnamon/metadata.json' \
    '.themes/FLASH-Windows10-Dark/cinnamon/cinnamon.css' \
    '.themes/FLASH-Windows10-Dark/gnome-shell/gnome-shell.css'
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
    'org.gnome.desktop.interface|font-name' \
    'org.gnome.desktop.interface|monospace-font-name' \
    'org.gnome.desktop.interface|accent-color' \
    'org.gnome.shell.extensions.user-theme|name' \
    'org.cinnamon.desktop.interface|gtk-theme' \
    'org.cinnamon.desktop.interface|icon-theme' \
    'org.cinnamon.desktop.interface|cursor-theme' \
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
    'xsettings|/Net/ThemeName' \
    'xsettings|/Net/IconThemeName' \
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
    'xfce4-terminal|/color-background' \
    'xfce4-terminal|/color-foreground' \
    'xfce4-terminal|/color-cursor' \
    'xfce4-terminal|/color-selection' \
    'xfce4-terminal|/color-palette' \
    'xfce4-terminal|/color-selection-use-default' \
    'xfce4-terminal|/color-cursor-use-default' \
    'xfce4-terminal|/font-name' \
    'xfce4-terminal|/font-use-system'
  # Xfce creates wallpaper settings per monitor and workspace.
  if command -v xfconf-query >/dev/null 2>&1; then
    while IFS= read -r property; do
      case "$property" in
        */last-image|*/image-style) printf 'xfce4-desktop|%s\n' "$property" ;;
      esac
    done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
  fi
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
    candidates=("Kali-Dark" "Adwaita-dark" "Yaru-dark" "DustBlue" "Dust-Blue")
  else
    candidates=("B00merang Dark" "Kali-Dark" "Adwaita-dark" "Yaru-dark" "BlackMATE" "BlackMate")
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

choose_existing_icon_theme() {
  local candidate directory
  for candidate in "Papirus-Dark" "Tela-dark" "Fluent-dark" "kora-dark" "Adwaita" "RaveH2O" "raveh2o"; do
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
  for candidate in "Bibata-Modern-Ice" "Bibata-Modern-Classic" "Adwaita" "DMZ-White"; do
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
  local xfwm_theme
  xfwm_theme="$(choose_existing_theme xfwm || true)"
  xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" || warn "Could not set the Xfce UI font."
  xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" || warn "Could not set the Xfce monospace font."
  xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK animations through Xfconf."
  xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK cursor blink through Xfconf."
  [[ -z "$xfwm_theme" ]] || xfconf_set xfwm4 /general/theme "$xfwm_theme" || warn "Could not set available Xfwm theme $xfwm_theme."
  xfconf_set xfwm4 /general/title_font "$UI_FONT Bold 10" || warn "Could not set Xfwm title font."
  # Xfwm4 provides Linux-native DWM-equivalent window composition.
  xfconf_set xfwm4 /general/use_compositing true bool || warn "Could not enable Xfwm compositing."
  xfconf_set xfwm4 /general/show_frame_shadow true bool || warn "Could not enable window-frame shadows."
  xfconf_set xfwm4 /general/show_dock_shadow true bool || warn "Could not enable dock shadows."
  xfconf_set xfwm4 /general/show_popup_shadow true bool || warn "Could not enable popup shadows."
  xfconf_set xfwm4 /general/title_alignment left || warn "Could not center Xfwm window titles."
  xfconf_set xfwm4 /general/button_layout "O|HMC" || warn "Could not set titlebar button layout."
  xfconf_set xfwm4 /general/inactive_opacity 96 int || warn "Could not set inactive-window opacity."
  xfconf_set xfwm4 /general/frame_opacity 100 int || warn "Could not set frame opacity."
  xfconf_set xfwm4 /general/shadow_opacity 55 int || warn "Could not set frame-shadow opacity."

  # Xfce Terminal 1.1+ stores settings in this Xfconf channel. Older versions
  # continue to read terminalrc, which is also managed below.
  xfconf_set xfce4-terminal /color-background '#1E1E1E' || warn "Could not set Xfce Terminal background."
  xfconf_set xfce4-terminal /color-foreground '#F1F1F1' || warn "Could not set Xfce Terminal foreground."
  xfconf_set xfce4-terminal /color-cursor '#FFFFFF' || warn "Could not set Xfce Terminal cursor color."
  xfconf_set xfce4-terminal /color-selection '#094771' || warn "Could not set Xfce Terminal selection color."
  xfconf_set xfce4-terminal /color-palette '#1E1E1E;#C4CAD3;#FFFFFF;#C4CAD3;#FFFFFF;#B4BAC4;#C4CAD3;#F1F1F1;#707884;#C4CAD3;#FFFFFF;#FFFFFF;#E4E7ED;#D8B4FE;#22D3EE;#FFFFFF' || warn "Could not set Xfce Terminal palette."
  xfconf_set xfce4-terminal /color-selection-use-default false bool || warn "Could not set Xfce Terminal selection mode."
  xfconf_set xfce4-terminal /color-cursor-use-default false bool || warn "Could not set Xfce Terminal cursor mode."
  xfconf_set xfce4-terminal /font-name "$MONO_FONT 10" || warn "Could not set Xfce Terminal font."
  xfconf_set xfce4-terminal /font-use-system false bool || warn "Could not set Xfce Terminal font mode."
  if pgrep -x xfce4-panel >/dev/null 2>&1; then
    info "Xfce panel left running; updated GTK styling will load as panels/applications are restarted."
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
/* FLASH Windows 10 Dark — scoped GTK3 monochrome surfaces */
/* Theme color definitions are overridden in the base GTK3 stylesheet. */
@define-color flash_ink #1E1E1E;
@define-color flash_surface #252526;
@define-color flash_surface_raised #333337;
@define-color flash_border #3F3F46;
@define-color flash_silver #FFFFFF;
@define-color flash_muted #9AA1AD;

window, dialog {
  background-color: #1E1E1E;
  color: #F1F1F1;
}
window.background, .background {
  background-color: #252526;
  color: #F1F1F1;
}
.view, textview, treeview, iconview, list, row {
  background-color: #252526;
  color: #F1F1F1;
}
headerbar, .titlebar, toolbar {
  background-color: #252526;
  color: #F4F5F7;
  border-color: #3F3F46;
}
headerbar:backdrop, .titlebar:backdrop {
  background-color: #0A0C11;
  color: #AEB4BF;
}
button, entry, spinbutton, combobox, dropdown, .linked > button {
  background-color: #333337;
  color: #F1F1F1;
  border: 1px solid #3F3F46;
  border-radius: 0;
}
button:hover, entry:hover, spinbutton:hover, combobox:hover {
  background-color: #1B202A;
  border-color: #626A76;
}
button:active, button:checked, row:selected, treeview.view:selected {
  background-color: #094771;
  color: #FFFFFF;
}
button:disabled, entry:disabled {
  color: #777F8B;
  background-color: #252526;
}
*:focus, entry:focus, button:focus {
  outline-color: #FFFFFF;
  border-color: #AEB5C0;
}
entry selection, textview text selection {
  background-color: #094771;
  color: #FFFFFF;
}
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #1E1E1E;
  color: #D9DCE2;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 6px 9px;
  border-radius: 0;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #094771;
  color: #FFFFFF;
  border-left: 2px solid #FFFFFF;
}
.card, .view.card, .content-view.card {
  background-color: #252526;
  color: #F1F1F1;
  border: 1px solid #3F3F46;
  border-radius: 0;
}
menu, .menu, popover contents, .popover, tooltip {
  background-color: #252526;
  color: #F1F1F1;
  border: 1px solid #094771;
  border-radius: 0;
}
menuitem, .menuitem {
  color: #F1F1F1;
  padding: 6px 11px;
}
menuitem:hover, .menuitem:hover, menuitem:focus {
  background-color: #094771;
  color: #FFFFFF;
}
button.suggested-action, .suggested-action {
  background-color: #FFFFFF;
  color: #08090C;
  border-color: #F4F5F7;
}
button.suggested-action:hover, .suggested-action:hover {
  background-color: #F4F5F7;
  color: #08090C;
}
button.destructive-action, .destructive-action {
  background-color: #282D35;
  color: #F2F3F5;
  border-color: #555D68;
}
switch:checked, check:checked, radio:checked {
  background-color: #FFFFFF;
  color: #08090C;
}
scale highlight, progressbar progress {
  background-color: #C4CAD3;
}
progressbar trough {
  background-color: #3E3E42;
  border: 1px solid #303641;
}
separator {
  background-color: #3F3F46;
}
scrollbar trough {
  background-color: #252526;
}
scrollbar slider {
  background-color: #555D68;
  border: 1px solid #6A727F;
  border-radius: 0;
}
tooltip {
  background-color: #12151C;
  color: #F4F5F7;
  border: 1px solid #094771;
}
.xfce4-panel.background {
  background-color: #1E1E1E;
  color: #F1F1F1;
  border-top: 1px solid #3F3F46;
}
.xfce4-panel .tasklist button {
  background-color: transparent;
  border-color: transparent;
  border-radius: 0;
  padding: 3px 9px;
  margin: 3px 2px;
}
.xfce4-panel .tasklist button:hover {
  background-color: #3E3E42;
  border-color: #094771;
}
.xfce4-panel .tasklist button:checked {
  background-color: #3E3E42;
  color: #FFFFFF;
  border-bottom: 2px solid #FFFFFF;
  border-radius: 0;
}
XfdesktopIconView.view, .xfdesktop-icon-view {
  background-color: transparent;
  color: #E2E5EA;
  text-shadow: 1px 1px 3px #1E1E1E;
}
XfdesktopIconView.view:selected {
  background-color: #094771;
  color: #FFFFFF;
}
GTK3
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
  cat >> "$style_tmp" <<EOF
/* Restrained motion: short surface transitions and one-shot focus feedback. */
@keyframes flash-windows10-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-windows10-focus {
  0% { background-color: #3E3E42; }
  50% { background-color: #094771; }
  100% { background-color: #3E3E42; }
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
headerbar, .titlebar { border-bottom: 1px solid #3F3F46; }
EOF
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_DARK_EDITOR_GTK3_BEGIN */" "/* FLASH_WINDOWS10_DARK_EDITOR_GTK3_END */"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-enable-animations "$GTK_ANIMATIONS"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-cursor-blink "$GTK_CURSOR_BLINK"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
}

write_gtk4_css() {
  local target="$HOME/.config/gtk-4.0/gtk.css" style_tmp
  install -d -m 0700 "$HOME/.config/gtk-4.0"
  style_tmp="$(mktemp "$HOME/.config/gtk-4.0/.flash-gtk4.XXXXXX")"
  cat > "$style_tmp" <<'GTK4'
/* FLASH Windows 10 Dark — scoped GTK4 monochrome surfaces */
@define-color window_bg_color #1E1E1E;
@define-color window_fg_color #F3F4F6;
@define-color view_bg_color #1E1E1E;
@define-color view_fg_color #F3F4F6;
@define-color headerbar_bg_color #2D2D30;
@define-color headerbar_fg_color #F3F4F6;
@define-color card_bg_color #2D2D30;
@define-color card_fg_color #F3F4F6;
@define-color popover_bg_color #0A0D13;
@define-color popover_fg_color #F3F4F6;
@define-color dialog_bg_color #1E1E1E;
@define-color dialog_fg_color #F3F4F6;
@define-color sidebar_bg_color #05070A;
@define-color secondary_sidebar_bg_color #2D2D30;
@define-color accent_bg_color #0078D7;
@define-color accent_fg_color #00131F;
@define-color borders #3F3F46;
@define-color theme_base_color #1E1E1E;
@define-color theme_text_color #F3F4F6;
@define-color theme_selected_bg_color #094771;
@define-color theme_selected_fg_color #FFFFFF;
@define-color flash_surface_1 #252526;
@define-color flash_surface_2 #333337;
@define-color flash_silver #FFFFFF;

window, dialog {
  background-color: #1E1E1E;
  color: #F1F1F1;
}
window.background, .background, .view, textview,
listview, gridview, columnview, .sidebar, .navigation-sidebar {
  background-color: #252526;
  color: #F1F1F1;
}
headerbar, .titlebar, .card {
  background-color: #252526;
  color: #F4F5F7;
  border-color: #3F3F46;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #333337;
  color: #F1F1F1;
  border: 1px solid #3F3F46;
  border-radius: 0;
}
button:hover, row:hover {
  background-color: #1B202A;
  border-color: #626A76;
}
button:checked, button:active, row:selected, listview row:selected {
  background-color: #094771;
  color: #FFFFFF;
}
*:focus { outline-color: #FFFFFF; }
entry selection, textview text selection {
  background-color: #094771;
  color: #FFFFFF;
}
popover, menu, tooltip {
  background-color: #252526;
  color: #F1F1F1;
  border: 1px solid #094771;
  border-radius: 0;
}
button.suggested-action {
  background-color: #FFFFFF;
  color: #08090C;
  border-color: #F4F5F7;
}
button.suggested-action:hover {
  background-color: #F4F5F7;
  color: #08090C;
}
separator { background-color: #3F3F46; }
scrollbar trough { background-color: #252526; }
scrollbar slider { background-color: #555D68; border-radius: 0; }
progressbar trough { background-color: #3E3E42; border: 1px solid #303641; }
progressbar progress { background-color: #C4CAD3; }
GTK4
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
  cat >> "$style_tmp" <<EOF
/* Restrained motion layer, disabled automatically by the reduced profile. */
@keyframes flash-windows10-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-windows10-focus {
  0% { background-color: #3E3E42; }
  50% { background-color: #094771; }
  100% { background-color: #3E3E42; }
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
headerbar, .titlebar { border-bottom: 1px solid #3F3F46; }
EOF
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_DARK_EDITOR_GTK4_BEGIN */" "/* FLASH_WINDOWS10_DARK_EDITOR_GTK4_END */"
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

write_windows10_dark_shell() {
  local target style_tmp theme
  # FLASH_WINDOWS10_DARK: GTK and Qt Fluent desktop skin.
  target="$HOME/.config/gtk-3.0/gtk.css"
  style_tmp="$(mktemp "$HOME/.config/gtk-3.0/.flash-win11-gtk3.XXXXXX")"
  cat > "$style_tmp" <<'WIN11GTK3'
/* Windows 10 Dark — Fluent dark shell and Explorer surfaces. */
@define-color theme_bg_color #1E1E1E;
@define-color theme_base_color #1E1E1E;
@define-color theme_fg_color #F3F4F6;
@define-color theme_text_color #F3F4F6;
@define-color theme_selected_bg_color #094771;
@define-color theme_selected_fg_color #FFFFFF;
@define-color accent_color #0078D7;
window, dialog, window.background, .background, .view, textview,
treeview, iconview, list, listview, gridview, columnview {
  background-color: #1E1E1E;
  color: #F3F4F6;
}
headerbar, .titlebar, toolbar {
  background-color: #2D2D30;
  color: #F3F4F6;
  border-color: #3F3F46;
  min-height: 38px;
}
headerbar:backdrop, .titlebar:backdrop {
  background-color: #05070A;
  color: #A1A7B2;
}
button, entry, spinbutton, combobox, dropdown, .linked > button {
  background-color: #333337;
  color: #F3F4F6;
  border: 1px solid #3F3F46;
  border-radius: 0;
  padding: 6px 11px;
}
button:hover, entry:hover, spinbutton:hover, combobox:hover, dropdown:hover {
  background-color: #3E3E42;
  border-color: #4A4A4F;
}
button:active, button:checked, row:selected, treeview.view:selected,
listview row:selected, .view:selected {
  background-color: #094771;
  color: #FFFFFF;
}
button:disabled, entry:disabled {
  color: #7E8794;
  background-color: #2D2D30;
  border-color: #1A1F28;
}
*:focus, entry:focus, button:focus {
  outline-color: #0078D7;
  border-color: #0078D7;
}
entry selection, textview text selection {
  background-color: #005A9E;
  color: #FFFFFF;
}
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #05070A;
  color: #DDE2EA;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 7px 10px;
  border-radius: 0;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #094771;
  color: #FFFFFF;
  border-left: 3px solid #0078D7;
}
.ThunarWindow .view, .ThunarWindow .standard-view,
.NautilusWindow .view, .DolphinView, .dolphin-view, .file-list {
  background-color: #1E1E1E;
  color: #F3F4F6;
}
.ThunarWindow .sidebar-pane, .ThunarWindow .shortcuts-pane,
.NautilusWindow .sidebar, .DolphinSidebar, .places-panel {
  background-color: #05070A;
  color: #DDE2EA;
}
.ThunarWindow .path-bar button, .location-toolbar button,
.pathbar button, .breadcrumb button {
  border-radius: 0;
  background-color: transparent;
  border-color: transparent;
}
.ThunarWindow .path-bar button:hover, .location-toolbar button:hover,
.pathbar button:hover, .breadcrumb button:hover {
  background-color: #151B24;
  border-color: #293242;
}
.card, .view.card, .content-view.card {
  background-color: #2D2D30;
  color: #F3F4F6;
  border: 1px solid #3F3F46;
  border-radius: 0;
}
menu, .menu, popover contents, .popover, tooltip {
  background-color: rgba(10, 13, 19, 0.97);
  color: #F3F4F6;
  border: 1px solid #2B3442;
  border-radius: 0;
}
menuitem, .menuitem {
  color: #F3F4F6;
  padding: 7px 12px;
}
menuitem:hover, .menuitem:hover, menuitem:focus {
  background-color: #094771;
  color: #FFFFFF;
}
button.suggested-action, .suggested-action {
  background-color: #0078D7;
  color: #00131F;
  border-color: #0078D7;
}
button.suggested-action:hover, .suggested-action:hover {
  background-color: #8AD9FF;
  color: #00131F;
}
button.destructive-action, .destructive-action {
  background-color: #2A1116;
  color: #FFDDE1;
  border-color: #6C2C38;
}
switch:checked, check:checked, radio:checked {
  background-color: #0078D7;
  color: #00131F;
}
scale highlight, progressbar progress { background-color: #0078D7; }
progressbar trough { background-color: #333337; border: 1px solid #3F3F46; }
separator { background-color: #3F3F46; }
scrollbar trough { background-color: #2D2D30; }
scrollbar slider {
  background-color: #4A4A4F;
  border: 1px solid #4A4A4F;
  border-radius: 0;
}
tooltip {
  background-color: #333337;
  color: #F3F4F6;
  border: 1px solid #4A4A4F;
}
/* Windows 10-style OLED taskbar; panel position remains user-controlled. */
.xfce4-panel.background, #panel, .panel {
  background-color: rgba(0, 0, 0, 0.96);
  color: #F3F4F6;
  border-top: 1px solid #3F3F46;
}
.xfce4-panel .tasklist button, #panel .panel-button {
  background-color: transparent;
  border-color: transparent;
  border-radius: 0;
  padding: 5px 10px;
  margin: 3px 3px;
}
.xfce4-panel .tasklist button:hover, #panel .panel-button:hover {
  background-color: #3E3E42;
  border-color: #293242;
}
.xfce4-panel .tasklist button:checked, #panel .panel-button:checked {
  background-color: #111925;
  color: #FFFFFF;
  border-bottom: 2px solid #0078D7;
  border-radius: 0;
}
WIN11GTK3
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_DARK_GTK3_BEGIN */" "/* FLASH_WINDOWS10_DARK_GTK3_END */"

  target="$HOME/.config/gtk-4.0/gtk.css"
  style_tmp="$(mktemp "$HOME/.config/gtk-4.0/.flash-win11-gtk4.XXXXXX")"
  cat > "$style_tmp" <<'WIN11GTK4'
/* Windows 10 Dark — GTK4 Fluent surfaces and Explorer layout. */
/* Theme color definitions are overridden in the base GTK4 stylesheet. */
window, dialog, window.background, .background, .view, textview,
listview, gridview, columnview, .sidebar, .navigation-sidebar {
  background-color: #1E1E1E;
  color: #F3F4F6;
}
headerbar, .titlebar, .card {
  background-color: #2D2D30;
  color: #F3F4F6;
  border-color: #3F3F46;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #333337;
  color: #F3F4F6;
  border: 1px solid #3F3F46;
  border-radius: 0;
  padding: 6px 11px;
}
button:hover, row:hover {
  background-color: #3E3E42;
  border-color: #4A4A4F;
}
button:checked, button:active, row:selected, listview row:selected {
  background-color: #094771;
  color: #FFFFFF;
}
*:focus { outline-color: #0078D7; }
entry selection, textview text selection {
  background-color: #005A9E;
  color: #FFFFFF;
}
popover, menu, tooltip {
  background-color: rgba(10, 13, 19, 0.97);
  color: #F3F4F6;
  border: 1px solid #2B3442;
  border-radius: 0;
}
button.suggested-action {
  background-color: #0078D7;
  color: #00131F;
  border-color: #0078D7;
}
button.suggested-action:hover { background-color: #8AD9FF; }
separator { background-color: #3F3F46; }
scrollbar trough { background-color: #2D2D30; }
scrollbar slider { background-color: #4A4A4F; border-radius: 0; }
progressbar trough { background-color: #333337; border: 1px solid #3F3F46; }
progressbar progress { background-color: #0078D7; }
.ThunarWindow .view, .ThunarWindow .standard-view,
.NautilusWindow .view, .DolphinView, .dolphin-view {
  background-color: #1E1E1E;
  color: #F3F4F6;
}
.ThunarWindow .sidebar-pane, .NautilusWindow .sidebar,
.DolphinSidebar, .places-panel {
  background-color: #05070A;
  color: #DDE2EA;
}
WIN11GTK4
  merge_managed_block "$target" "$style_tmp" "/* FLASH_WINDOWS10_DARK_GTK4_BEGIN */" "/* FLASH_WINDOWS10_DARK_GTK4_END */"

  theme="$HOME/.themes/FLASH-Windows10-Dark"
  if [[ -f "$theme/cinnamon/cinnamon.css" ]]; then
    cat >> "$theme/cinnamon/cinnamon.css" <<'WIN11CINNAMON'

/* FLASH Windows 10 Dark shell override. */
#panel, .panel, .panel-top, .panel-bottom, .panel-left, .panel-right {
  background-color: #1E1E1E;
  color: #F3F4F6;
  border-color: #3F3F46;
}
#panel .panel-button, .panel .panel-button {
  color: #F3F4F6;
  border-radius: 0;
  padding: 4px 9px;
  transition-duration: 140ms;
}
#panel .panel-button:hover, .panel .panel-button:hover {
  color: #FFFFFF;
  background-color: #3E3E42;
}
#panel .panel-button:checked, .panel .panel-button:checked {
  color: #FFFFFF;
  background-color: #111925;
  border-bottom: 2px solid #0078D7;
}
.popup-menu, .menu, .menu-background, .popup-menu-content,
.modal-dialog, .notification-applet, .calendar {
  color: #F3F4F6;
  background-color: rgba(10, 13, 19, 0.97);
  border: 1px solid #2B3442;
  border-radius: 0;
}
.popup-menu-item, .menu-item {
  color: #F3F4F6;
  border-radius: 0;
}
.popup-menu-item:hover, .menu-item:hover,
.popup-menu-item:focus, .menu-item:focus {
  color: #FFFFFF;
  background-color: #094771;
}
WIN11CINNAMON
  fi
  if [[ -f "$theme/gnome-shell/gnome-shell.css" ]]; then
    cat >> "$theme/gnome-shell/gnome-shell.css" <<'WIN11GNOME'

/* FLASH Windows 10 Dark shell override. */
#panel {
  background-color: #1E1E1E;
  color: #F3F4F6;
  border-bottom: 1px solid #3F3F46;
}
#panel .panel-button {
  color: #F3F4F6;
  border-radius: 0;
}
#panel .panel-button:hover {
  color: #FFFFFF;
  background-color: #3E3E42;
}
#panel .panel-button:active, #panel .panel-button:checked {
  color: #FFFFFF;
  box-shadow: inset 0 -2px #0078D7;
}
.popup-menu, .calendar, .modal-dialog {
  color: #F3F4F6;
  background-color: rgba(10, 13, 19, 0.97);
  border: 1px solid #2B3442;
  border-radius: 0;
}
.popup-menu-item:hover, .popup-menu-item:focus {
  color: #FFFFFF;
  background-color: #094771;
}
WIN11GNOME
  fi

  apply_thunar_explorer_preferences
  info "Windows 10 Dark styling applied to GTK apps, native shells and file-manager surfaces."
}

write_gtk2_theme() {
  local target="$HOME/.gtkrc-2.0" style_tmp
  style_tmp="$(mktemp "$HOME/.gtkrc-2.0.flash-XXXXXX")"
  cat > "$style_tmp" <<'GTK2'
# FLASH Windows 10 Dark — GTK2 monochrome palette
style "flash-windows10-dark" {
  bg[NORMAL] = "#1E1E1E"
  bg[ACTIVE] = "#2D2D30"
  bg[PRELIGHT] = "#3E3E42"
  bg[SELECTED] = "#094771"
  bg[INSENSITIVE] = "#2D2D30"
  fg[NORMAL] = "#F3F4F6"
  fg[ACTIVE] = "#FFFFFF"
  fg[PRELIGHT] = "#FFFFFF"
  fg[SELECTED] = "#FFFFFF"
  fg[INSENSITIVE] = "#777F8B"
  base[NORMAL] = "#1E1E1E"
  base[ACTIVE] = "#2D2D30"
  base[SELECTED] = "#094771"
  text[NORMAL] = "#F3F4F6"
  text[SELECTED] = "#FFFFFF"
}
gtk-font-name = "$UI_FONT 10"
class "*" style "flash-windows10-dark"
GTK2
  merge_managed_block "$target" "$style_tmp" "# FLASH_WINDOWS10_DARK_EDITOR_GTK2_BEGIN" "# FLASH_WINDOWS10_DARK_EDITOR_GTK2_END"
}

write_xfce_terminal() {
  local file="$HOME/.config/xfce4/terminal/terminalrc"
  # Preserve unrelated Terminal settings while applying a legible grayscale palette.
  ini_set "$file" Configuration ColorForeground '#F3F4F6'
  ini_set "$file" Configuration ColorBackground '#1E1E1E'
  ini_set "$file" Configuration ColorCursor '#0078D7'
  ini_set "$file" Configuration ColorSelection '#094771'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#1E1E1E;#B5BAC4;#C4CAD3;#D1D5DD;#FFFFFF;#AEB5C0;#D5D9E1;#EFF1F5;#555D68;#D0D4DC;#FFFFFF;#E5E7EC;#C4CAD3;#B8BEC8;#E7E9ED;#FFFFFF'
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
    xml="$directory/flash-windows10-dark.xml"
    cat > "$xml" <<'MOUSEPAD'
<?xml version="1.0" encoding="UTF-8"?>
<style-scheme id="flash-windows10-dark" name="Windows 10 Dark" version="2.0">
  <author>FLASH Linux Tools</author>
  <_description>Gothic monochrome editor palette: obsidian canvas, pearl text, ash comments and silver syntax hierarchy.</_description>
  <color name="black" value="#1E1E1E"/>
  <color name="white" value="#F3F4F6"/>
  <color name="silver" value="#0078D7"/>
  <color name="muted" value="#9299A5"/>
  <color name="panel" value="#2D2D30"/>
  <color name="selection" value="#094771"/>
  <color name="line" value="#333337"/>
  <style name="text" foreground="white" background="black"/>
  <style name="selection" foreground="#FFFFFF" background="selection"/>
  <style name="cursor" foreground="silver"/>
  <style name="def:link" foreground="#FFFFFF" underline="true"/>
  <style name="current-line" background="line"/>
  <style name="line-numbers" foreground="#707884" background="black"/>
  <style name="current-line-number" foreground="#F1F1F1" background="black" bold="true"/>
  <style name="right-margin" foreground="#252B35" background="black"/>
  <style name="bracket-match" foreground="#FFFFFF" background="#094771" bold="true"/>
  <style name="bracket-mismatch" foreground="#F1F2F5" background="#5B626E" bold="true"/>
  <style name="search-match" foreground="#FFFFFF" background="#555D68" bold="true"/>
  <style name="def:comment" foreground="muted" italic="true"/>
  <style name="def:doc-comment" foreground="#AEB4BF" italic="true"/>
  <style name="def:doc-comment-element" foreground="#CDD1D9"/>
  <style name="def:keyword" foreground="#E4E7ED" bold="true"/>
  <style name="def:statement" foreground="#D6DAE1" bold="true"/>
  <style name="def:type" foreground="#C2C8D1"/>
  <style name="def:builtin" foreground="#C2C8D1"/>
  <style name="def:constant" foreground="#E8EAF0"/>
  <style name="def:string" foreground="#B9C0CA"/>
  <style name="def:special-char" foreground="#E8EAF0" bold="true"/>
  <style name="def:decimal" foreground="#D1D5DD"/>
  <style name="def:floating-point" foreground="#D1D5DD"/>
  <style name="def:identifier" foreground="#F1F1F1"/>
  <style name="def:function" foreground="#F1F2F5"/>
  <style name="def:operator" foreground="#AEB5C0"/>
  <style name="def:preprocessor" foreground="#C4CAD3"/>
  <style name="def:warning" foreground="#D6DAE1" bold="true"/>
  <style name="def:error" foreground="#FFFFFF" bold="true"/>
  <style name="xml:element-name" foreground="#E4E7ED"/>
  <style name="xml:attribute-name" foreground="#C2C8D1"/>
  <style name="xml:attribute-value" foreground="#B9C0CA"/>
  <style name="xml:tag" foreground="#AEB5C0"/>
  <style name="xml:comment" foreground="muted" italic="true"/>
  <style name="xml:entity" foreground="#D1D5DD"/>
  <style name="sh:variable" foreground="#C2C8D1"/>
  <style name="sh:keyword" foreground="#E4E7ED" bold="true"/>
  <style name="sh:string" foreground="#B9C0CA"/>
  <style name="sh:comment" foreground="muted" italic="true"/>
  <style name="python:decimal" foreground="#D1D5DD"/>
  <style name="python:escape" foreground="#E8EAF0" bold="true"/>
  <style name="python:module" foreground="#C2C8D1"/>
</style-scheme>
MOUSEPAD
    chmod 0600 "$xml"
  done

  if command -v gsettings >/dev/null 2>&1 &&
     gsettings list-schemas 2>/dev/null | grep -Fxq 'org.xfce.mousepad.preferences.view'; then
    local schema='org.xfce.mousepad.preferences.view'
    if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq 'color-scheme'; then
      gsettings set "$schema" color-scheme 'flash-windows10-dark' ||
        warn "Could not select the FLASH Windows 10 Mousepad color scheme."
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
    info "Mousepad editor set to Windows 10 Dark with a readable grayscale syntax hierarchy."
  else
    warn "Mousepad GSettings schema is not installed; its Windows 10 style file is staged for selection in Edit > Preferences > View."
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

create_windows10_wallpaper() {
  local tmp
  install -d -m 0700 "$(dirname "$WALLPAPER_FILE")"
  if [[ -s "$WALLPAPER_FILE" ]] &&
     grep -q '<svg' "$WALLPAPER_FILE" &&
     grep -q 'viewBox="0 0 3840 2160"' "$WALLPAPER_FILE" &&
     grep -q "data-flash-windows10-release=\"$WINDOWS10_RELEASE\"" "$WALLPAPER_FILE"; then
    return 0
  fi

  tmp="$(mktemp "${WALLPAPER_FILE}.XXXXXX")" || return 1
  cat > "$tmp" <<'WINDOWS10SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3840 2160" width="3840" height="2160" data-flash-windows10-release="22H2">
  <title>FLASH Windows 10 Dark 4K desktop wallpaper</title>
  <defs>
    <linearGradient id="background" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#101A2D"/>
      <stop offset="0.48" stop-color="#071A35"/>
      <stop offset="1" stop-color="#020810"/>
    </linearGradient>
    <linearGradient id="pane" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#6CC7FF"/>
      <stop offset="0.42" stop-color="#1689E8"/>
      <stop offset="1" stop-color="#0053A6"/>
    </linearGradient>
    <linearGradient id="pane2" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#004A96"/>
      <stop offset="0.6" stop-color="#0B78D0"/>
      <stop offset="1" stop-color="#84D6FF"/>
    </linearGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#0078D7" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#34A6FF" stop-opacity=".38"/>
      <stop offset="1" stop-color="#0078D7" stop-opacity="0"/>
    </linearGradient>
    <filter id="glow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="55"/>
    </filter>
  </defs>
  <rect width="3840" height="2160" fill="url(#background)"/>
  <path d="M1700 0 L3840 0 L3840 2160 L2380 2160 Z" fill="#0A2B52" opacity=".18"/>
  <path d="M0 1640 L3840 520 L3840 760 L0 1880 Z" fill="url(#beam)" opacity=".55"/>
  <path d="M0 1880 L3840 890 L3840 1010 L0 2000 Z" fill="url(#beam)" opacity=".25"/>
  <path d="M2250 0 L3840 0 L3840 2160 L2960 2160 Z" fill="#0B3562" opacity=".12"/>
  <g transform="translate(1930 510) skewY(-8)">
    <rect x="80" y="130" width="770" height="600" fill="#0078D7" opacity=".38" filter="url(#glow)"/>
    <path d="M120 210 L495 150 L495 505 L120 558 Z" fill="url(#pane)"/>
    <path d="M530 145 L920 82 L920 445 L530 500 Z" fill="url(#pane2)"/>
    <path d="M120 600 L495 548 L495 908 L120 964 Z" fill="url(#pane2)"/>
    <path d="M530 540 L920 485 L920 838 L530 895 Z" fill="url(#pane)"/>
    <path d="M120 210 L495 150 L495 505 L120 558 Z" fill="none" stroke="#B5E5FF" stroke-opacity=".7" stroke-width="8"/>
    <path d="M530 145 L920 82 L920 445 L530 500 Z" fill="none" stroke="#B5E5FF" stroke-opacity=".55" stroke-width="8"/>
  </g>
  <rect x="0" y="0" width="3840" height="2160" fill="none" stroke="#1B4F83" stroke-opacity=".16" stroke-width="3"/>
</svg>
WINDOWS10SVG
  if grep -q '<svg' "$tmp" &&
     grep -q 'viewBox="0 0 3840 2160"' "$tmp" &&
     grep -q "data-flash-windows10-release=\"$WINDOWS10_RELEASE\"" "$tmp"; then
    mv -f -- "$tmp" "$WALLPAPER_FILE"
    chmod 0644 "$WALLPAPER_FILE"
    info "Generated the FLASH Windows 10 Dark 4K wallpaper locally."
    return 0
  fi
  rm -f -- "$tmp"
  warn "The generated Windows 10 wallpaper failed SVG validation; the existing desktop background was left unchanged."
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
  [[ -s "$WALLPAPER_FILE" ]] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  while IFS= read -r property; do
    case "$property" in
      */last-image)
        xfconf_set xfce4-desktop "$property" "$WALLPAPER_FILE" string &&
          applied=1 || warn "Could not set Xfce wallpaper property $property."
        ;;
      */image-style)
        xfconf_set xfce4-desktop "$property" 5 int ||
          warn "Could not set Xfce wallpaper scaling property $property."
        ;;
    esac
  done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
  if (( applied )); then
    info "Applied the Windows 10 Dark wallpaper to existing Xfce monitor/workspace slots."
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

write_kde_colorscheme() {
  local file="$HOME/.local/share/color-schemes/FLASH-Windows10-Dark.colors"
  install -d -m 0700 "$(dirname "$file")"
  cat > "$file" <<'KDECOLORS'
[General]
Name=FLASH Windows 10 Dark
ColorScheme=FLASH-Windows10-Dark

[ColorEffects:Disabled]
Color=70,76,86
ColorAmount=0
ColorEffect=0
ContrastAmount=0
ContrastEffect=0
IntensityAmount=0
IntensityEffect=0

[Colors:Window]
BackgroundAlternate=45,45,48
BackgroundNormal=30,30,30
DecorationFocus=0,120,215
DecorationHover=0,84,153
ForegroundActive=233,235,240
ForegroundInactive=146,153,165
ForegroundLink=0,120,215
ForegroundNegative=196,202,211
ForegroundNeutral=174,181,192
ForegroundNormal=233,235,240
ForegroundPositive=221,225,232
ForegroundVisited=174,181,192

[Colors:View]
BackgroundAlternate=45,45,48
BackgroundNormal=37,37,38
DecorationFocus=221,225,232
DecorationHover=174,181,192
ForegroundActive=233,235,240
ForegroundInactive=146,153,165
ForegroundLink=221,225,232
ForegroundNegative=196,202,211
ForegroundNeutral=174,181,192
ForegroundNormal=233,235,240
ForegroundPositive=221,225,232
ForegroundVisited=174,181,192

[Colors:Button]
BackgroundAlternate=62,62,66
BackgroundNormal=51,51,55
DecorationFocus=221,225,232
DecorationHover=174,181,192
ForegroundActive=233,235,240
ForegroundInactive=146,153,165
ForegroundLink=221,225,232
ForegroundNegative=196,202,211
ForegroundNeutral=174,181,192
ForegroundNormal=233,235,240
ForegroundPositive=221,225,232
ForegroundVisited=174,181,192

[Colors:Selection]
BackgroundAlternate=9,71,113
BackgroundNormal=9,71,113
DecorationFocus=221,225,232
DecorationHover=221,225,232
ForegroundActive=255,255,255
ForegroundInactive=233,235,240
ForegroundLink=255,255,255
ForegroundNegative=233,235,240
ForegroundNeutral=233,235,240
ForegroundNormal=255,255,255
ForegroundPositive=255,255,255
ForegroundVisited=233,235,240

[Colors:Tooltip]
BackgroundAlternate=15,18,24
BackgroundNormal=13,16,22
DecorationFocus=221,225,232
DecorationHover=174,181,192
ForegroundActive=233,235,240
ForegroundInactive=146,153,165
ForegroundLink=221,225,232
ForegroundNegative=196,202,211
ForegroundNeutral=174,181,192
ForegroundNormal=233,235,240
ForegroundPositive=221,225,232
ForegroundVisited=174,181,192

[WM]
activeBackground=30,30,30
activeBlend=233,235,240
activeForeground=241,242,245
inactiveBackground=45,45,48
inactiveBlend=146,153,165
inactiveForeground=174,181,192
KDECOLORS
  chmod 0600 "$file"
}

write_windows10_kde_colorscheme() {
  local file="$HOME/.local/share/color-schemes/FLASH-Windows10-Dark.colors"
  install -d -m 0700 "$(dirname "$file")"
  cat > "$file" <<'WIN11KDE'
[General]
Name=FLASH Windows 10 Dark
ColorScheme=FLASH-Windows10-Dark

[Colors:Window]
BackgroundAlternate=8,11,16
BackgroundNormal=0,0,0
DecorationFocus=0,120,215
DecorationHover=0,84,153
ForegroundActive=243,244,246
ForegroundInactive=161,167,178
ForegroundLink=0,120,215
ForegroundNegative=255,190,195
ForegroundNeutral=255,214,150
ForegroundNormal=243,244,246
ForegroundPositive=142,232,180
ForegroundVisited=174,190,205

[Colors:View]
BackgroundAlternate=8,11,16
BackgroundNormal=0,0,0
DecorationFocus=96,205,255
DecorationHover=138,217,255
ForegroundActive=243,244,246
ForegroundInactive=161,167,178
ForegroundLink=96,205,255
ForegroundNegative=255,190,195
ForegroundNeutral=255,214,150
ForegroundNormal=243,244,246
ForegroundPositive=142,232,180
ForegroundVisited=174,190,205

[Colors:Button]
BackgroundAlternate=24,30,40
BackgroundNormal=45,45,48
DecorationFocus=96,205,255
DecorationHover=138,217,255
ForegroundActive=243,244,246
ForegroundInactive=161,167,178
ForegroundLink=96,205,255
ForegroundNegative=255,190,195
ForegroundNeutral=255,214,150
ForegroundNormal=243,244,246
ForegroundPositive=142,232,180
ForegroundVisited=174,190,205

[Colors:Selection]
BackgroundAlternate=0,62,104
BackgroundNormal=0,62,104
DecorationFocus=96,205,255
DecorationHover=96,205,255
ForegroundActive=255,255,255
ForegroundInactive=243,244,246
ForegroundLink=255,255,255
ForegroundNegative=255,255,255
ForegroundNeutral=255,255,255
ForegroundNormal=255,255,255
ForegroundPositive=255,255,255
ForegroundVisited=255,255,255

[Colors:Tooltip]
BackgroundAlternate=8,11,16
BackgroundNormal=17,21,28
DecorationFocus=96,205,255
DecorationHover=138,217,255
ForegroundActive=243,244,246
ForegroundInactive=161,167,178
ForegroundLink=96,205,255
ForegroundNegative=255,190,195
ForegroundNeutral=255,214,150
ForegroundNormal=243,244,246
ForegroundPositive=142,232,180
ForegroundVisited=174,190,205

[WM]
activeBackground=0,0,0
activeBlend=243,244,246
activeForeground=243,244,246
inactiveBackground=8,11,16
inactiveBlend=161,167,178
inactiveForeground=180,187,198
WIN11KDE
  chmod 0600 "$file"
}

apply_plasma_appearance() {
  local kwrite="" animation_factor=1.0
  case "$MOTION_PROFILE" in
    balanced) animation_factor=0.65 ;;
    reduced) animation_factor=0 ;;
  esac
  write_kde_colorscheme
  write_windows10_kde_colorscheme
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig6)"
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig5)"
  fi
  if [[ -n "$kwrite" ]]; then
    "$kwrite" --file kdeglobals --group General --key ColorScheme "FLASH-Windows10-Dark" ||
      warn "Could not set the Windows 10 Dark Plasma color scheme."
    "$kwrite" --file kdeglobals --group General --key AccentColor "0,120,215" ||
      warn "Could not set the Windows 10 blue accent."
    "$kwrite" --file kdeglobals --group KDE --key AnimationDurationFactor "$animation_factor" ||
      warn "Could not set the Plasma animation duration."
  else
    ini_set "$HOME/.config/kdeglobals" General ColorScheme "FLASH-Windows10-Dark"
    ini_set "$HOME/.config/kdeglobals" General AccentColor "96,205,255"
    ini_set "$HOME/.config/kdeglobals" KDE AnimationDurationFactor "$animation_factor"
  fi
  if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme "FLASH-Windows10-Dark" ||
      warn "Plasma could not activate the new color scheme immediately; it remains installed."
  else
    warn "plasma-apply-colorscheme is unavailable; the color scheme is installed and selected in kdeglobals."
  fi
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file kwinrc --group Plugins --key blurEnabled true || warn "Could not enable KWin blur for transient flyouts."
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwriteconfig5 --file kwinrc --group Plugins --key blurEnabled true || warn "Could not enable KWin blur for transient flyouts."
  fi
  if [[ -s "$WALLPAPER_FILE" ]] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
    plasma-apply-wallpaperimage "$WALLPAPER_FILE" ||
      warn "Plasma wallpaper could not be changed; the existing wallpaper was left in place."
  fi
  info "KDE Plasma configured with Windows 10 Dark Qt surfaces, classic blue accent and native KWin composition."
}

write_cinnamon_theme() {
  local theme="$HOME/.themes/FLASH-Windows10-Dark"
  install -d -m 0700 "$theme/cinnamon" "$theme/gnome-shell"
  cat > "$theme/index.theme" <<'CINNAMONINDEX'
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=FLASH Windows 10 Dark
Comment=Pitch-black Fluent shell styling and Windows blue accent
CINNAMONINDEX
  chmod 0644 "$theme/index.theme"
  cat > "$theme/cinnamon/metadata.json" <<'CINNAMONMETA'
{
  "uuid": "FLASH-Windows10-Dark",
  "name": "FLASH Windows 10 Dark",
  "description": "Pitch-black Fluent Cinnamon panel, flyouts and applets",
  "author": "FLASH",
  "version": "1.0"
}
CINNAMONMETA
  chmod 0644 "$theme/cinnamon/metadata.json"
  cat > "$theme/cinnamon/cinnamon.css" <<'CINNAMONCSS'
/* FLASH Windows 10 Dark — Cinnamon desktop shell */
#panel, .panel, .panel-top, .panel-bottom, .panel-left, .panel-right {
  background-color: #1E1E1E;
  color: #F1F1F1;
  border-color: #3F3F46;
}
#panel .panel-button, .panel .panel-button {
  color: #F1F1F1;
  border: 0;
  background-color: transparent;
  transition-duration: 160ms;
}
#panel .panel-button:hover, .panel .panel-button:hover {
  color: #FFFFFF;
  background-color: #3E3E42;
}
#panel .panel-button:checked, .panel .panel-button:checked {
  color: #FFFFFF;
  background-color: #333337;
  border-bottom: 2px solid #FFFFFF;
}
.popup-menu, .menu, .menu-background, .popup-menu-content {
  color: #F1F1F1;
  background-color: #252526;
  border: 1px solid #094771;
}
.popup-menu-item, .menu-item {
  color: #F1F1F1;
  background-color: transparent;
}
.popup-menu-item:hover, .menu-item:hover,
.popup-menu-item:focus, .menu-item:focus {
  color: #FFFFFF;
  background-color: #094771;
}
.popup-menu-item:active, .menu-item:active {
  color: #FFFFFF;
}
.modal-dialog, .notification-applet, .calendar {
  color: #F1F1F1;
  background-color: #252526;
  border-color: #094771;
}
CINNAMONCSS
  chmod 0644 "$theme/cinnamon/cinnamon.css"
  cat > "$theme/gnome-shell/gnome-shell.css" <<'GNOMESHELL'
/* Optional GNOME User Themes extension stylesheet. */
#panel {
  background-color: #1E1E1E;
  color: #F1F1F1;
  border-bottom: 1px solid #3F3F46;
}
#panel .panel-button:hover {
  color: #FFFFFF;
  background-color: #3E3E42;
}
#panel .panel-button:active,
#panel .panel-button:checked {
  color: #FFFFFF;
}
.popup-menu {
  color: #F1F1F1;
  background-color: #252526;
  border: 1px solid #094771;
}
.popup-menu-item:hover {
  color: #FFFFFF;
  background-color: #094771;
}
GNOMESHELL
  chmod 0644 "$theme/gnome-shell/gnome-shell.css"
}

apply_cinnamon_appearance() {
  gsettings_set_if_available org.cinnamon.theme name "'FLASH-Windows10-Dark'"
  gsettings_set_if_available org.cinnamon.desktop.interface enable-animations "$GTK_ANIMATIONS_BOOL"
  gsettings_set_if_available org.cinnamon.desktop.interface gtk-enable-animations "$GTK_ANIMATIONS_BOOL"
  gsettings_set_if_available org.cinnamon.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface monospace-font-name "'$MONO_FONT 10'"
  if [[ -s "$WALLPAPER_FILE" ]]; then
    local escaped uri
    escaped="${WALLPAPER_FILE//%/%25}"
    escaped="${escaped// /%20}"
    escaped="${escaped//#/%23}"
    uri="file://$escaped"
    gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
    gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
    gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#1E1E1E'"
    gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#1E1E1E'"
    gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"
  fi
  info "Cinnamon shell configured with the Windows 10 Dark Fluent theme."
}

apply_gsettings_appearance() {
  local uri escaped
  # Preserve the user's installed GTK, icon and cursor themes. FLASH styles
  # application surfaces in per-user GTK CSS and only adjusts typography.
  gsettings_set_if_available org.gnome.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.gnome.desktop.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.mate.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.mate.interface monospace-font-name "'$MONO_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface font-name "'$UI_FONT 10'"
  gsettings_set_if_available org.cinnamon.desktop.interface monospace-font-name "'$MONO_FONT 10'"

  [[ -s "$WALLPAPER_FILE" ]] || return 0
  escaped="${WALLPAPER_FILE//%/%25}"
  escaped="${escaped// /%20}"
  escaped="${escaped//#/%23}"
  uri="file://$escaped"

  gsettings_set_if_available org.gnome.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-uri-dark "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.gnome.desktop.background primary-color "'#1E1E1E'"
  gsettings_set_if_available org.gnome.desktop.background secondary-color "'#1E1E1E'"
  gsettings_set_if_available org.gnome.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#1E1E1E'"
  gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#1E1E1E'"
  gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.mate.background picture-filename "'$WALLPAPER_FILE'"
  gsettings_set_if_available org.mate.background picture-options "'zoom'"
  gsettings_set_if_available org.mate.background primary-color "'#1E1E1E'"
  gsettings_set_if_available org.mate.background secondary-color "'#1E1E1E'"
  gsettings_set_if_available org.mate.background color-shading-type "'solid'"
}

apply_gnome_dark_preference() {
  if gsettings_has_key org.gnome.desktop.interface color-scheme; then
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark ||
      warn "Could not set the GNOME dark color preference."
  fi
  # GNOME's supported slate accent is the closest native monochrome option.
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
  # Windows 10 Dark hierarchy: quiet navigation groups, visible state cues,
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
      gsettings_set_if_available org.gnome.shell.extensions.user-theme name "'FLASH-Windows10-Dark'"
      ;;
    xfce)
      apply_xfce_appearance
      apply_xfce_wallpaper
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
  # Keep the dark preference aligned for GTK apps on every supported session.
  apply_gnome_dark_preference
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
# FLASH Windows 10 Dark — apply after the graphical desktop session starts.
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
Name=FLASH Windows 10 Dark
Comment=Re-apply the Windows 10 Dark desktop design at login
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
      warn "Legacy neon FLASH styling detected; restoring the saved first-run settings before applying Windows 10 Mono."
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
  write_gtk3_css
  write_gtk4_css
  write_gtk2_theme
  write_xfce_terminal
  write_mousepad_colorscheme
  create_windows10_wallpaper || true
  apply_desktop_specific
  write_windows10_dark_shell
  apply_motion_profile

  info "FLASH Windows 10 Dark applied: graphite surfaces, square-corner controls, classic blue taskbar/focus accents and $MOTION_PROFILE motion."
  info "Kali/Linux desktop profile configured for $SELECTED_DESKTOP: GTK/Qt Fluent styling, Linux-native compositor and Explorer-equivalent file-manager preferences, terminal/editor colors and $MOTION_PROFILE motion where supported."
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
          rm -f -- "$target"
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
          rm -f -- "$target"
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
  info "Desktop repair completed: backed-up settings restored, then Windows 10 Dark applied."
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
  printf 'FLASH Windows 10 Dark (release %s)\n' "$WINDOWS10_RELEASE"
  printf '  User: %s\n' "${USER:-$(id -un)}"
  printf '  Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
  printf '  Session: %s\n' "${XDG_SESSION_TYPE:-unknown}"
  printf '  Desktop profile: %s\n' "${SELECTED_DESKTOP:-$(detect_desktop)}"
  printf '  Windows release: Windows 10 %s\n' "$WINDOWS10_RELEASE"
  printf '  Motion profile: %s\n' "$MOTION_PROFILE"
  if [[ -f "$MANIFEST" ]]; then
    printf '  Theme backup: present (%s)\n' "$STATE_DIR"
    printf '  GTK3 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-3.0/gtk.css" ]] && echo present || echo missing )"
    printf '  GTK4 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-4.0/gtk.css" ]] && echo present || echo missing )"
    printf '  Windows 10 wallpaper: %s\n' "$( [[ -s "$WALLPAPER_FILE" ]] && echo present || echo missing )"
  else
    printf '  Theme backup: not created\n'
  fi
  printf '  Installed command: %s\n' "$( [[ -x "$INSTALL_PATH" ]] && echo yes || echo no )"
  printf '\n'
  performance_status
}
install_self() {
  local source="${BASH_SOURCE[0]}"
  if [[ -f "$source" ]]; then
    install -d -m 0755 "$(dirname "$INSTALL_PATH")"
    install -m 0755 "$(readlink -f "$source")" "$INSTALL_PATH"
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
      info "FLASH Windows 10 Dark Workstation theme uninstalled. The separate performance service was left unchanged; use 'performance restore' to remove it."
      ;;
    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"
