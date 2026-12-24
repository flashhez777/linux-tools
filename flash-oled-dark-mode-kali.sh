#!/usr/bin/env bash
# FLASH_OLED_DARK_MODE_KALI_V1
# FLASH Elliot Workstation: multi-desktop OLED Pitch-Black profile for Linux.
# Reversible, per-user styling for Kali, Linux Mint, KDE Plasma, GNOME and Xfce.
# No sudo for theme-only mode; adaptive performance is explicitly opt-in.
set -Eeuo pipefail

INSTALL_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flash-oled-dark-mode.desktop"
AUTOSTART_WRAPPER="${HOME}/.local/bin/flash-oled-dark-mode-autostart.sh"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode"
OLED_PITCH_BLACK_VERSION=3
PERFORMANCE_INSTALLER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-performance-tuner-install.sh"
WALLPAPER_FILE="$HOME/.local/share/backgrounds/flash-elliot-mr-robot-oled-wallpaper.svg"
WALLPAPER_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/elliot-mr-robot-oled-wallpaper.svg"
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
FLASH ELLIOT WORKSTATION — OLED PITCH-BLACK V3

Usage:
  flash-oled-dark-mode-kali.sh [install|apply] [--desktop auto|xfce|plasma|gnome|cinnamon|mate] [--motion full|balanced|reduced] [--performance]
  flash-oled-dark-mode-kali.sh status
  flash-oled-dark-mode-kali.sh restore|uninstall
  flash-oled-dark-mode-kali.sh performance [enable|status|restore]

Theme profile:
  Pure-black (#000000) application surfaces, graphite micro-surfaces,
  high-contrast text, electric-teal focus/selection, cool-blue secondary
  syntax accents, refreshed 4K wallpaper, terminal and Mousepad palette.
  GTK 2, GTK 3 and GTK 4, Xfce, KDE Plasma, GNOME, Linux Mint/Cinnamon and MATE receive
  desktop-aware styling, with a Windows-11-inspired compact shell layout.
  Modern interaction design adds responsive hover/focus transitions, animated
  spinners and focus pulses, rounded graphite controls, refined panels and
  native desktop animation preferences. Motion can be set to full, balanced
  or reduced without replacing the dark color palette.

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
  --desktop gnome      GNOME dark preference and teal accent when supported.
  --desktop xfce       Existing Kali/Xfce profile.
  --desktop mate       MATE appearance profile.
  --motion full        Enable GTK/shell animations and cursor blink (default).
  --motion balanced    Keep native animations with shorter UI transitions.
  --motion reduced     Disable non-essential motion and cursor blinking.

Design language:
  Elliot cyber-noir, OLED-black surfaces, graphite glass-like controls, teal
  focus states, cool-blue accents, rounded widgets and animated microinteractions.

Commands:
  install                 Apply theme, install CLI, and enable login apply.
  apply                   Apply the theme now.
  install --performance   Also install/enable the adaptive performance service.
  apply --performance     Apply theme and enable the adaptive performance service.
  performance enable      Install or update the adaptive performance service.
  performance status      Show service and hardware-tuner status.
  performance restore     Stop the service and restore its managed system settings.
  restore                 Restore the original user theme/settings backup.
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
    '.config/gtk-3.0/gtk.css' \
    '.config/gtk-3.0/settings.ini' \
    '.config/gtk-4.0/gtk.css' \
    '.config/gtk-4.0/settings.ini' \
    '.config/xfce4/terminal/terminalrc' \
    '.local/share/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.local/share/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-3.0/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-4/styles/flash-oled-pitch-black.xml' \
    '.var/app/org.xfce.mousepad/data/gtksourceview-5/styles/flash-oled-pitch-black.xml' \
    '.config/kdeglobals' \
    '.config/plasma-org.kde.plasma.desktop-appletsrc' \
    '.local/share/color-schemes/FLASH-Elliot-OLED.colors' \
    '.themes/FLASH-Elliot-OLED/index.theme' \
    '.themes/FLASH-Elliot-OLED/gtk-3.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/gtk-4.0/gtk.css' \
    '.themes/FLASH-Elliot-OLED/cinnamon/metadata.json' \
    '.themes/FLASH-Elliot-OLED/cinnamon/cinnamon.css' \
    '.themes/FLASH-Elliot-OLED/gnome-shell/gnome-shell.css'
}

# When an older FLASH release already created a manifest, extend it for new
# files without replacing any first-run snapshots.
extend_file_backup_manifest() {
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
  for candidate in "Inter" "Noto Sans" "DejaVu Sans" "Liberation Sans"; do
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
    candidates=("FLASH-Elliot-OLED" "B00merang Dark" "Kali-Dark" "Adwaita-dark" "Yaru-dark" "BlackMATE" "BlackMate")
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
  local desktop="${XDG_CURRENT_DESKTOP:-} ${DESKTOP_SESSION:-}"
  if [[ "$desktop" != *XFCE* && "$desktop" != *xfce* ]] &&
     ! pgrep -x xfce4-panel >/dev/null 2>&1 &&
     [[ "$DESKTOP_OVERRIDE" != "xfce" ]]; then
    return 0
  fi
  command -v xfconf-query >/dev/null 2>&1 || {
    warn "xfconf-query is unavailable; Xfce-specific font/window settings were skipped."
    return 0
  }
  local gtk_theme xfwm_theme icon_theme cursor_theme
  gtk_theme="$(choose_existing_theme gtk || true)"
  xfwm_theme="$(choose_existing_theme xfwm || true)"
  icon_theme="$(choose_existing_icon_theme || true)"
  cursor_theme="$(choose_existing_cursor_theme || true)"
  xfconf_set xsettings /Gtk/FontName "$UI_FONT 10" || warn "Could not set the Xfce UI font."
  xfconf_set xsettings /Gtk/MonospaceFontName "$MONO_FONT 10" || warn "Could not set the Xfce monospace font."
  xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK animations through Xfconf."
  xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool || warn "Could not set GTK cursor blink through Xfconf."
  [[ -z "$gtk_theme" ]] || xfconf_set xsettings /Net/ThemeName "$gtk_theme" || warn "Could not set available GTK theme $gtk_theme."
  [[ -z "$icon_theme" ]] || xfconf_set xsettings /Net/IconThemeName "$icon_theme" || warn "Could not set available icon theme $icon_theme."
  [[ -z "$cursor_theme" ]] || xfconf_set xsettings /Gtk/CursorThemeName "$cursor_theme" || warn "Could not set available cursor theme $cursor_theme."
  [[ -z "$xfwm_theme" ]] || xfconf_set xfwm4 /general/theme "$xfwm_theme" || warn "Could not set available Xfwm theme $xfwm_theme."
  xfconf_set xfwm4 /general/title_font "$UI_FONT Bold 10" || warn "Could not set Xfwm title font."

  # Xfce Terminal 1.1+ stores settings in this Xfconf channel. Older versions
  # continue to read terminalrc, which is also managed below.
  xfconf_set xfce4-terminal /color-background '#000000' || warn "Could not set Xfce Terminal background."
  xfconf_set xfce4-terminal /color-foreground '#F2F5FA' || warn "Could not set Xfce Terminal foreground."
  xfconf_set xfce4-terminal /color-cursor '#00E5C0' || warn "Could not set Xfce Terminal cursor color."
  xfconf_set xfce4-terminal /color-selection '#003A42' || warn "Could not set Xfce Terminal selection color."
  xfconf_set xfce4-terminal /color-palette '#000000;#F07178;#00E5C0;#FDE68A;#60A5FA;#C4B5FD;#67E8F9;#F2F5FA;#526174;#FB7185;#6EE7B7;#FACC15;#93C5FD;#D8B4FE;#22D3EE;#FFFFFF' || warn "Could not set Xfce Terminal palette."
  xfconf_set xfce4-terminal /color-selection-use-default false bool || warn "Could not set Xfce Terminal selection mode."
  xfconf_set xfce4-terminal /color-cursor-use-default false bool || warn "Could not set Xfce Terminal cursor mode."
  xfconf_set xfce4-terminal /font-name "$MONO_FONT 10" || warn "Could not set Xfce Terminal font."
  xfconf_set xfce4-terminal /font-use-system false bool || warn "Could not set Xfce Terminal font mode."
  if pgrep -x xfce4-panel >/dev/null 2>&1; then
    xfce4-panel --restart >/dev/null 2>&1 || warn "Could not restart xfce4-panel; new CSS loads at next login."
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

write_gtk3_css() {
  install -d -m 0700 "$HOME/.config/gtk-3.0"
  cat > "$HOME/.config/gtk-3.0/gtk.css" <<'GTK3'
/* FLASH Elliot Workstation V3 / cyber-noir graphite + electric teal */
@define-color theme_bg_color #000000;
@define-color theme_base_color #000000;
@define-color theme_fg_color #F2F5FA;
@define-color theme_text_color #F2F5FA;
@define-color theme_selected_bg_color #003A42;
@define-color theme_selected_fg_color #FFFFFF;
@define-color accent_color #00E5C0;
@define-color flash_surface_1 #05080D;
@define-color flash_surface_2 #081119;
@define-color flash_border #14232D;
@define-color flash_blue #60A5FA;
@define-color insensitive_bg_color #000000;
@define-color insensitive_fg_color #758391;

* {
  color: #F2F5FA;
}
window, dialog, popover, menu, .background, .view, textview,
treeview, iconview, notebook, menubar, infobar, statusbar,
list, row, frame {
  background-color: #000000;
  color: #F2F5FA;
}
headerbar, titlebar, toolbar {
  background-color: #05080D;
  background-image: linear-gradient(90deg, #000000, #05080D);
  color: #FFFFFF;
  border-color: #14232D;
}
entry, spinbutton, combobox, button, switch, .frame, .sidebar {
  background-color: #05080D;
  color: #F2F5FA;
  border-color: #14232D;
}
button:hover, menuitem:hover, row:hover, treeview.view:hover {
  background-color: #081119;
  border-color: #17434A;
}
button:active, button:checked, row:selected, treeview.view:selected, *:selected {
  background-color: #003A42;
  color: #FFFFFF;
}
*:focus, entry:focus {
  outline-color: #00E5C0;
  border-color: #00E5C0;
}
entry selection, textview text selection {
  background-color: #003A42;
  color: #FFFFFF;
}
separator { background-color: #14232D; }
scrollbar trough { background-color: #05080D; }
scrollbar slider {
  background-color: #1A343C;
  border: 1px solid #234752;
  border-radius: 6px;
}
progressbar trough { background-color: #081119; border: 1px solid #14232D; }
progressbar progress { background-color: #00E5C0; }

/* VAIN-inspired playbook hierarchy adapted to native GTK widgets. */
.sidebar, .navigation-sidebar, .sidebar-pane, .content-view {
  background-color: #000000;
  color: #DCE7EF;
}
.navigation-sidebar row, .sidebar row {
  padding: 6px 9px;
  border-radius: 4px;
}
.navigation-sidebar row:selected, .sidebar row:selected {
  background-color: #003A42;
  color: #FFFFFF;
  border-left: 2px solid #00E5C0;
}

/* Compact Windows-11-inspired task/navigation surfaces; still GTK-native. */
headerbar, .titlebar {
  min-height: 34px;
}
button, entry, dropdown {
  border-radius: 6px;
}
popover contents, menu {
  background-color: #05080D;
  color: #F2F5FA;
  border: 1px solid #14232D;
  border-radius: 8px;
}
menuitem {
  color: #F2F5FA;
  padding: 6px 12px;
}
menuitem:hover {
  background-color: #003A42;
  color: #FFFFFF;
}

.card, .view.card {
  background-color: #05080D;
  color: #F2F5FA;
  border: 1px solid #14232D;
  border-radius: 7px;
}
button.suggested-action {
  background-color: #003A42;
  color: #FFFFFF;
  border-color: #00A995;
}
button.suggested-action:hover {
  background-color: #07545A;
  color: #FFFFFF;
}
button.destructive-action {
  background-color: #251014;
  color: #FCA5A5;
  border-color: #632A34;
}
switch:checked, check:checked, radio:checked {
  background-color: #00E5C0;
  color: #00110F;
}
scale highlight, progressbar progress { background-color: #00E5C0; }
headerbar .title, .titlebar .title { color: #FFFFFF; font-weight: 600; }
.dim-label, .subtitle, .secondary { color: #8A9AAF; }

tooltip {
  background-color: #05080D;
  color: #F2F5FA;
  border: 1px solid #14232D;
}

/* VAIN-inspired playbook hierarchy: grouped navigation, compact data rows,
   quiet section separators and one restrained primary-action accent. */
.sidebar, .navigation-sidebar, .source-list, .places-treeview,
.sidebar-pane, .content-view {
  background-color: #000000;
  color: #DCE7EF;
}
.sidebar row, .navigation-sidebar row, .source-list row {
  padding: 6px 9px;
  border-radius: 4px;
}
.sidebar row:selected, .navigation-sidebar row:selected,
.source-list row:selected {
  background-color: #003A42;
  color: #FFFFFF;
  border-left: 2px solid #00E5C0;
}
.card, .view.card, .content-view.card {
  background-color: #05080D;
  color: #F2F5FA;
  border: 1px solid #14232D;
  border-radius: 7px;
}
button.suggested-action, .suggested-action {
  background-color: #003A42;
  color: #FFFFFF;
  border-color: #00A995;
}
button.suggested-action:hover, .suggested-action:hover {
  background-color: #07545A;
  color: #FFFFFF;
}
button.destructive-action, .destructive-action {
  background-color: #251014;
  color: #FCA5A5;
  border-color: #632A34;
}
switch:checked, check:checked, radio:checked {
  background-color: #00E5C0;
  color: #00110F;
}
scale highlight, progressbar progress {
  background-color: #00E5C0;
}
headerbar .title, .titlebar .title {
  color: #FFFFFF;
  font-weight: 600;
}
.dim-label, .subtitle, .secondary {
  color: #8A9AAF;
}


/* Xfce panel: true-black base, fine graphite edges, restrained teal state line. */
.xfce4-panel.background, #XfcePanelWindow {
  background-color: #000000;
  color: #F2F5FA;
}
.xfce4-panel.background button,
.xfce4-panel.background button.flat,
.xfce4-panel.background .tasklist button,
.xfce4-panel.background .tasklist button.flat {
  background-color: transparent;
  background-image: none;
  border-color: transparent;
  color: #F2F5FA;
  box-shadow: none;
}
.xfce4-panel.background button:hover,
.xfce4-panel.background .tasklist button:hover {
  background-color: #081119;
  border-color: transparent;
}
.xfce4-panel.background .tasklist button:checked,
.xfce4-panel.background .tasklist button:active {
  background-color: #000000;
  border-bottom: 2px solid #00E5C0;
  color: #FFFFFF;
}

/* Windows 11-inspired compact shell treatment, rendered by Linux GTK. */
.xfce4-panel.background {
  background-color: #000000;
  border-top: 1px solid #14232D;
}
.xfce4-panel .tasklist button {
  border-radius: 6px;
  padding: 3px 8px;
  margin: 3px 2px;
}
.xfce4-panel .tasklist button:checked {
  border-bottom: 2px solid #00E5C0;
  border-radius: 5px 5px 2px 2px;
}
menu, .menu, .popup, popover contents {
  background-color: #05080D;
  color: #F2F5FA;
  border: 1px solid #14232D;
  border-radius: 7px;
}
menuitem, .menuitem {
  color: #F2F5FA;
  padding: 6px 12px;
}
menuitem:hover, .menuitem:hover, menuitem:focus {
  background-color: #003A42;
  color: #FFFFFF;
}

XfdesktopIconView.view, .xfdesktop-icon-view {
  background-color: transparent;
  color: #DCE7EF;
  text-shadow: 1px 1px 2px #000000;
}
XfdesktopIconView.view:selected {
  background-color: #003A42;
  color: #FFFFFF;
}
treeview.view:selected, .view:selected, row:selected {
  background-color: #003A42;
  color: #FFFFFF;
}
GTK3
  chmod 0600 "$HOME/.config/gtk-3.0/gtk.css"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-theme-name "FLASH-Elliot-OLED"
  cat >> "$HOME/.config/gtk-3.0/gtk.css" <<EOF
/* FLASH modern motion layer: native GTK transitions and keyframe animation. */
@keyframes flash-oled-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-oled-focus {
  0% { background-color: #003A42; }
  45% { background-color: #0A5960; }
  100% { background-color: #003A42; }
}
button, entry, dropdown, combobox, spinbutton, switch, scale slider,
notebook tab, .tasklist button, .xfce4-panel .panel-button {
  transition-property: background-color, border-color, color;
  transition-duration: ${CSS_TRANSITION_DURATION};
  transition-timing-function: ease-out;
}
button, entry, dropdown, combobox, spinbutton, switch { border-radius: 8px; }
button:hover, .tasklist button:hover { border-color: #1B5960; }
button:active, button:checked { transition-duration: 80ms; }
.suggested-action:focus {
  animation-name: flash-oled-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-out;
  animation-iteration-count: 1;
}
spinner {
  animation-name: flash-oled-spin;
  animation-duration: ${CSS_SPIN_DURATION};
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}
.xfce4-panel.background .tasklist button:checked {
  animation-name: flash-oled-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-in-out;
  animation-iteration-count: infinite;
}
headerbar, .titlebar { border-bottom: 1px solid #14232D; }
popover contents, menu, .menu {
  border: 1px solid #1B303C;
  border-radius: 10px;
}
tooltip { border: 1px solid #1B303C; border-radius: 7px; }
EOF
  chmod 0600 "$HOME/.config/gtk-3.0/gtk.css"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-enable-animations "$GTK_ANIMATIONS"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-cursor-blink "$GTK_CURSOR_BLINK"
  ini_set "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
}

write_gtk4_css() {
  install -d -m 0700 "$HOME/.config/gtk-4.0"
  cat > "$HOME/.config/gtk-4.0/gtk.css" <<'GTK4'
/* FLASH Elliot Workstation V3 / GTK4 */
@define-color window_bg_color #000000;
@define-color window_fg_color #F2F5FA;
@define-color view_bg_color #000000;
@define-color view_fg_color #F2F5FA;
@define-color headerbar_bg_color #05080D;
@define-color headerbar_fg_color #FFFFFF;
@define-color card_bg_color #05080D;
@define-color card_fg_color #F2F5FA;
@define-color popover_bg_color #05080D;
@define-color popover_fg_color #F2F5FA;
@define-color dialog_bg_color #000000;
@define-color dialog_fg_color #F2F5FA;
@define-color sidebar_bg_color #000000;
@define-color secondary_sidebar_bg_color #05080D;
@define-color accent_bg_color #00E5C0;
@define-color accent_fg_color #00110F;
@define-color borders #14232D;
@define-color theme_base_color #000000;
@define-color theme_text_color #F2F5FA;
@define-color theme_selected_bg_color #003A42;
@define-color theme_selected_fg_color #FFFFFF;
@define-color flash_surface_1 #05080D;
@define-color flash_surface_2 #081119;
@define-color flash_blue #60A5FA;

* {
  color: #F2F5FA;
}
window, dialog, popover, menu, tooltip, .background, .view,
textview, listview, gridview, columnview, .sidebar,
.navigation-sidebar, .toolbar, .osd {
  background-color: #000000;
  color: #F2F5FA;
}
headerbar, .titlebar, .card {
  background-color: #05080D;
  background-image: linear-gradient(90deg, #000000, #05080D);
  color: #FFFFFF;
  border-color: #14232D;
}
entry, button, dropdown, combobox, spinbutton, switch {
  background-color: #05080D;
  color: #F2F5FA;
  border-color: #14232D;
}
button:hover, row:hover {
  background-color: #081119;
  border-color: #17434A;
}
button:checked, button:active, row:selected, *:selected {
  background-color: #003A42;
  color: #FFFFFF;
}
*:focus { outline-color: #00E5C0; }
entry selection, textview text selection {
  background-color: #003A42;
  color: #FFFFFF;
}
separator { background-color: #14232D; }
scrollbar trough { background-color: #05080D; }
scrollbar slider { background-color: #1A343C; border-radius: 6px; }
progressbar trough { background-color: #081119; border: 1px solid #14232D; }
progressbar progress { background-color: #00E5C0; }
GTK4
  chmod 0600 "$HOME/.config/gtk-4.0/gtk.css"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-theme-name "FLASH-Elliot-OLED"
  cat >> "$HOME/.config/gtk-4.0/gtk.css" <<EOF
/* FLASH modern motion layer: native GTK4 transitions and keyframe animation. */
@keyframes flash-oled-spin {
  to { -gtk-icon-transform: rotate(1turn); }
}
@keyframes flash-oled-focus {
  0% { background-color: #003A42; }
  45% { background-color: #0A5960; }
  100% { background-color: #003A42; }
}
button, entry, dropdown, combobox, spinbutton, switch, scale slider,
notebook tab, listview row, gridview child {
  transition-property: background-color, border-color, color;
  transition-duration: ${CSS_TRANSITION_DURATION};
  transition-timing-function: ease-out;
}
button, entry, dropdown, combobox, spinbutton, switch { border-radius: 8px; }
button:active, button:checked { transition-duration: 80ms; }
.suggested-action:focus {
  animation-name: flash-oled-focus;
  animation-duration: ${CSS_PULSE_DURATION};
  animation-timing-function: ease-out;
  animation-iteration-count: 1;
}
spinner {
  animation-name: flash-oled-spin;
  animation-duration: ${CSS_SPIN_DURATION};
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}
headerbar, .titlebar { border-bottom: 1px solid #14232D; }
popover contents, menu {
  border: 1px solid #1B303C;
  border-radius: 10px;
}
tooltip { border: 1px solid #1B303C; border-radius: 7px; }
EOF
  chmod 0600 "$HOME/.config/gtk-4.0/gtk.css"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-enable-animations "$GTK_ANIMATIONS"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-cursor-blink "$GTK_CURSOR_BLINK"
  ini_set "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
}

write_gtk2_theme() {
  cat > "$HOME/.gtkrc-2.0" <<'GTK2'
# FLASH OLED Dark Mode — generated; restore with flash-oled-dark-mode-kali.sh restore
style "flash-oled-dark" {
  bg[NORMAL] = "#000000"
  bg[ACTIVE] = "#000000"
  bg[PRELIGHT] = "#081119"
  bg[SELECTED] = "#00E5C0"
  bg[INSENSITIVE] = "#080808"
  fg[NORMAL] = "#F2F5FA"
  fg[ACTIVE] = "#ffffff"
  fg[PRELIGHT] = "#ffffff"
  fg[SELECTED] = "#ffffff"
  fg[INSENSITIVE] = "#758391"
  base[NORMAL] = "#000000"
  base[ACTIVE] = "#000000"
  base[SELECTED] = "#003A42"
  text[NORMAL] = "#F2F5FA"
  text[SELECTED] = "#ffffff"
}
gtk-font-name = "$UI_FONT 10"
class "*" style "flash-oled-dark"
GTK2
  chmod 0600 "$HOME/.gtkrc-2.0"
}

write_xfce_terminal() {
  local file="$HOME/.config/xfce4/terminal/terminalrc"
  # Keep the user's existing terminal profile and alter only color-related keys.
  ini_set "$file" Configuration ColorForeground '#F2F5FA'
  ini_set "$file" Configuration ColorBackground '#000000'
  ini_set "$file" Configuration ColorCursor '#00E5C0'
  ini_set "$file" Configuration ColorSelection '#003A42'
  ini_set "$file" Configuration ColorSelectionUseDefault 'FALSE'
  ini_set "$file" Configuration ColorPalette '#000000;#F07178;#00E5C0;#FDE68A;#60A5FA;#C4B5FD;#67E8F9;#F2F5FA;#526174;#FB7185;#6EE7B7;#FACC15;#93C5FD;#D8B4FE;#22D3EE;#FFFFFF'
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
    xml="$directory/flash-oled-pitch-black.xml"
    cat > "$xml" <<'MOUSEPAD'
<?xml version="1.0" encoding="UTF-8"?>
<style-scheme id="flash-oled-pitch-black" name="FLASH Elliot Workstation V3" version="2.0">
  <author>FLASH Linux Tools</author>
  <_description>Pure-black editor canvas, clear white text, restrained blue accents, and readable syntax colors.</_description>
  <color name="black" value="#000000"/>
  <color name="white" value="#F2F5FA"/>
  <color name="blue" value="#60A5FA"/>
  <color name="teal" value="#00E5C0"/>
  <color name="cyan" value="#67E8F9"/>
  <color name="green" value="#86EFAC"/>
  <color name="yellow" value="#FDE68A"/>
  <color name="purple" value="#C4B5FD"/>
  <color name="muted" value="#718096"/>
  <color name="line" value="#05080D"/>
  <color name="selection" value="#003A42"/>
  <style name="text" foreground="white" background="black"/>
  <style name="selection" foreground="#FFFFFF" background="selection"/>
  <style name="cursor" foreground="#00E5C0"/>
  <style name="def:link" foreground="#60A5FA" underline="true"/>
  <style name="current-line" background="line"/>
  <style name="line-numbers" foreground="#526174" background="black"/>
  <style name="current-line-number" foreground="#00E5C0" background="black" bold="true"/>
  <style name="right-margin" foreground="#1D2938" background="black"/>
  <style name="bracket-match" foreground="#FFFFFF" background="#123A5A" bold="true"/>
  <style name="bracket-mismatch" foreground="#FFFFFF" background="#8B1E2D" bold="true"/>
  <style name="search-match" foreground="#FFFFFF" background="#665000" bold="true"/>
  <style name="def:comment" foreground="muted" italic="true"/>
  <style name="def:doc-comment" foreground="#8A9AAF" italic="true"/>
  <style name="def:doc-comment-element" foreground="cyan"/>
  <style name="def:keyword" foreground="blue" bold="true"/>
  <style name="def:statement" foreground="blue" bold="true"/>
  <style name="def:type" foreground="cyan"/>
  <style name="def:builtin" foreground="cyan"/>
  <style name="def:constant" foreground="purple"/>
  <style name="def:string" foreground="green"/>
  <style name="def:special-char" foreground="yellow" bold="true"/>
  <style name="def:decimal" foreground="yellow"/>
  <style name="def:floating-point" foreground="yellow"/>
  <style name="def:identifier" foreground="white"/>
  <style name="def:function" foreground="#93C5FD"/>
  <style name="def:operator" foreground="#A5B4C7"/>
  <style name="def:preprocessor" foreground="#C084FC"/>
  <style name="def:warning" foreground="#FBBF24" bold="true"/>
  <style name="def:error" foreground="#F87171" bold="true"/>
  <style name="xml:element-name" foreground="blue"/>
  <style name="xml:attribute-name" foreground="cyan"/>
  <style name="xml:attribute-value" foreground="green"/>
  <style name="xml:tag" foreground="#A5B4C7"/>
  <style name="xml:comment" foreground="muted" italic="true"/>
  <style name="xml:entity" foreground="yellow"/>
  <style name="sh:variable" foreground="cyan"/>
  <style name="sh:keyword" foreground="blue" bold="true"/>
  <style name="sh:string" foreground="green"/>
  <style name="sh:comment" foreground="muted" italic="true"/>
  <style name="python:decimal" foreground="yellow"/>
  <style name="python:escape" foreground="yellow" bold="true"/>
  <style name="python:module" foreground="cyan"/>
</style-scheme>
MOUSEPAD
    chmod 0600 "$xml"
  done

  if command -v gsettings >/dev/null 2>&1 &&
     gsettings list-schemas 2>/dev/null | grep -Fxq 'org.xfce.mousepad.preferences.view'; then
    local schema='org.xfce.mousepad.preferences.view'
    if gsettings list-keys "$schema" 2>/dev/null | grep -Fxq 'color-scheme'; then
      gsettings set "$schema" color-scheme 'flash-oled-pitch-black' ||
        warn "Could not select the FLASH Mousepad color scheme."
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
    info "Mousepad editor canvas set to pure black with white text and blue accents."
  else
    warn "Mousepad GSettings schema is not installed; its OLED style file is staged for selection in Edit > Preferences > View."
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

download_elliot_wallpaper() {
  local tmp
  install -d -m 0700 "$(dirname "$WALLPAPER_FILE")"
  if [[ -s "$WALLPAPER_FILE" ]] && grep -q '<svg' "$WALLPAPER_FILE" &&
     grep -q 'viewBox="0 0 3840 2160"' "$WALLPAPER_FILE" &&
     grep -q 'data-flash-oled-version="3"' "$WALLPAPER_FILE"; then
    return 0
  fi
  command -v curl >/dev/null 2>&1 || {
    warn "curl is unavailable; the Elliot OLED wallpaper was not downloaded."
    return 1
  }
  tmp="$(mktemp "${WALLPAPER_FILE}.XXXXXX")" || return 1
  if curl -fsSL --retry 2 --connect-timeout 8 --max-time 45 "$WALLPAPER_URL" -o "$tmp" &&
     grep -q '<svg' "$tmp" && grep -q 'viewBox="0 0 3840 2160"' "$tmp" && grep -q 'data-flash-oled-version="3"' "$tmp"; then
    mv -f -- "$tmp" "$WALLPAPER_FILE"
    chmod 0644 "$WALLPAPER_FILE"
    info "Installed the FLASH Elliot Workstation V3 4K wallpaper."
    return 0
  fi
  rm -f -- "$tmp"
  warn "The Elliot OLED wallpaper download or SVG validation failed; the existing desktop background was left unchanged."
  return 1
}

apply_xfce_wallpaper() {
  local desktop="${XDG_CURRENT_DESKTOP:-} ${DESKTOP_SESSION:-}" property applied=0
  if [[ "$desktop" != *XFCE* && "$desktop" != *xfce* ]] &&
     ! pgrep -x xfce4-panel >/dev/null 2>&1 &&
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
    info "Applied the Mr. Robot-inspired wallpaper to existing Xfce monitor/workspace slots."
  else
    warn "Xfce exposes no existing wallpaper slots; its wallpaper configuration was left unchanged."
  fi
}


detect_desktop() {
  local session
  session="$(printf '%s %s' "${XDG_CURRENT_DESKTOP:-}" "${DESKTOP_SESSION:-}" | tr '[:upper:]' '[:lower:]')"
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
      elif pgrep -x xfce4-panel >/dev/null 2>&1; then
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
  local file="$HOME/.local/share/color-schemes/FLASH-Elliot-OLED.colors"
  install -d -m 0700 "$(dirname "$file")"
  cat > "$file" <<'KDECOLORS'
[General]
Name=FLASH Elliot OLED
ColorScheme=FLASH-Elliot-OLED

[ColorEffects:Disabled]
Color=56,64,76
ColorAmount=0
ColorEffect=0
ContrastAmount=0
ContrastEffect=0
IntensityAmount=0
IntensityEffect=0

[Colors:Window]
BackgroundAlternate=8,17,25
BackgroundNormal=0,0,0
DecorationFocus=0,229,192
DecorationHover=0,166,153
ForegroundActive=0,229,192
ForegroundInactive=113,128,150
ForegroundLink=96,165,250
ForegroundNegative=248,113,113
ForegroundNeutral=253,230,138
ForegroundNormal=242,245,250
ForegroundPositive=134,239,172
ForegroundVisited=196,181,253

[Colors:View]
BackgroundAlternate=5,8,13
BackgroundNormal=0,0,0
DecorationFocus=0,229,192
DecorationHover=0,166,153
ForegroundActive=0,229,192
ForegroundInactive=113,128,150
ForegroundLink=96,165,250
ForegroundNegative=248,113,113
ForegroundNeutral=253,230,138
ForegroundNormal=242,245,250
ForegroundPositive=134,239,172
ForegroundVisited=196,181,253

[Colors:Button]
BackgroundAlternate=8,17,25
BackgroundNormal=5,8,13
DecorationFocus=0,229,192
DecorationHover=0,166,153
ForegroundActive=0,229,192
ForegroundInactive=113,128,150
ForegroundLink=96,165,250
ForegroundNegative=248,113,113
ForegroundNeutral=253,230,138
ForegroundNormal=242,245,250
ForegroundPositive=134,239,172
ForegroundVisited=196,181,253

[Colors:Selection]
BackgroundAlternate=0,58,66
BackgroundNormal=0,58,66
DecorationFocus=0,229,192
DecorationHover=0,229,192
ForegroundActive=255,255,255
ForegroundInactive=220,231,239
ForegroundLink=147,197,253
ForegroundNegative=254,202,202
ForegroundNeutral=254,243,199
ForegroundNormal=255,255,255
ForegroundPositive=187,247,208
ForegroundVisited=221,214,254

[Colors:Tooltip]
BackgroundAlternate=8,17,25
BackgroundNormal=5,8,13
DecorationFocus=0,229,192
DecorationHover=0,166,153
ForegroundActive=0,229,192
ForegroundInactive=113,128,150
ForegroundLink=96,165,250
ForegroundNegative=248,113,113
ForegroundNeutral=253,230,138
ForegroundNormal=242,245,250
ForegroundPositive=134,239,172
ForegroundVisited=196,181,253

[WM]
activeBackground=0,0,0
activeBlend=242,245,250
activeForeground=242,245,250
inactiveBackground=5,8,13
inactiveBlend=113,128,150
inactiveForeground=170,181,194
KDECOLORS
  chmod 0600 "$file"
}

apply_plasma_appearance() {
  local kwrite=""
  write_kde_colorscheme
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig6)"
  elif command -v kwriteconfig5 >/dev/null 2>&1; then
    kwrite="$(command -v kwriteconfig5)"
  fi
  if [[ -n "$kwrite" ]]; then
    "$kwrite" --file kdeglobals --group General --key ColorScheme "FLASH-Elliot-OLED" ||
      warn "Could not set the Plasma color-scheme selector."
    "$kwrite" --file kdeglobals --group General --key AccentColor "0,229,192" ||
      warn "Could not set the Plasma accent color."
    "$kwrite" --file kdeglobals --group KDE --key AnimationDurationFactor "0" ||
      warn "Could not reduce Plasma animation duration."
  else
    ini_set "$HOME/.config/kdeglobals" General ColorScheme "FLASH-Elliot-OLED"
    ini_set "$HOME/.config/kdeglobals" General AccentColor "0,229,192"
    ini_set "$HOME/.config/kdeglobals" KDE AnimationDurationFactor "0"
  fi
  if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme "FLASH-Elliot-OLED" ||
      warn "Plasma could not activate the new color scheme immediately; it remains installed."
  else
    warn "plasma-apply-colorscheme is unavailable; the color scheme is installed and selected in kdeglobals."
  fi
  if [[ -s "$WALLPAPER_FILE" ]] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
    plasma-apply-wallpaperimage "$WALLPAPER_FILE" ||
      warn "Plasma wallpaper could not be changed; the existing wallpaper was left in place."
  fi
  info "KDE Plasma profile configured: pitch-black surfaces, teal accent, blue links, compact technical contrast and the shared Elliot wallpaper."
}

write_cinnamon_theme() {
  local theme="$HOME/.themes/FLASH-Elliot-OLED"
  install -d -m 0700 "$theme/gtk-3.0" "$theme/gtk-4.0" "$theme/cinnamon" "$theme/gnome-shell"
  cat > "$theme/index.theme" <<'CINNAMONINDEX'
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=FLASH-Elliot-OLED
Comment=FLASH Elliot workstation OLED pitch-black theme
CINNAMONINDEX
  chmod 0644 "$theme/index.theme"
  cp -f -- "$HOME/.config/gtk-3.0/gtk.css" "$theme/gtk-3.0/gtk.css"
  cp -f -- "$HOME/.config/gtk-4.0/gtk.css" "$theme/gtk-4.0/gtk.css"
  chmod 0644 "$theme/gtk-3.0/gtk.css" "$theme/gtk-4.0/gtk.css"
  cat > "$theme/cinnamon/metadata.json" <<'CINNAMONMETA'
{
  "uuid": "FLASH-Elliot-OLED",
  "name": "FLASH Elliot OLED",
  "description": "OLED pitch-black, compact Windows-11-inspired and VAIN-inspired Linux desktop styling",
  "author": "FLASH",
  "version": "3.0"
}
CINNAMONMETA
  chmod 0644 "$theme/cinnamon/metadata.json"
  cat > "$theme/cinnamon/cinnamon.css" <<'CINNAMONCSS'
/* FLASH Elliot Workstation — Cinnamon panel, menus and applets */
#panel, .panel, .panel-top, .panel-bottom, .panel-left, .panel-right {
  background-color: #000000;
  color: #F2F5FA;
  border-color: #14232D;
}
#panel .panel-button, .panel .panel-button {
  color: #F2F5FA;
  border: 0;
  background-color: transparent;
}
#panel .panel-button:hover, .panel .panel-button:hover {
  color: #00E5C0;
  background-color: #081119;
}
#panel .panel-button:checked, .panel .panel-button:checked {
  color: #00E5C0;
  background-color: #000000;
  border-bottom: 2px solid #00E5C0;
}
.popup-menu, .menu, .menu-background, .popup-menu-content {
  color: #F2F5FA;
  background-color: #05080D;
  border: 1px solid #14232D;
}
.popup-menu-item, .menu-item {
  color: #F2F5FA;
  background-color: transparent;
}
.popup-menu-item:hover, .menu-item:hover,
.popup-menu-item:focus, .menu-item:focus {
  color: #FFFFFF;
  background-color: #003A42;
}
.popup-menu-item:active, .menu-item:active {
  color: #00E5C0;
}
.modal-dialog, .notification-applet, .calendar {
  color: #F2F5FA;
  background-color: #05080D;
  border-color: #14232D;
}
CINNAMONCSS
  chmod 0644 "$theme/cinnamon/cinnamon.css"
  cat > "$theme/gnome-shell/gnome-shell.css" <<'GNOMESHELL'
/* Optional GNOME User Themes extension stylesheet. */
#panel {
  background-color: #000000;
  color: #F2F5FA;
  border-bottom: 1px solid #14232D;
}
#panel .panel-button:hover {
  color: #00E5C0;
  background-color: #081119;
}
#panel .panel-button:active,
#panel .panel-button:checked {
  color: #00E5C0;
}
.popup-menu {
  color: #F2F5FA;
  background-color: #05080D;
  border: 1px solid #14232D;
}
.popup-menu-item:hover {
  color: #FFFFFF;
  background-color: #003A42;
}
GNOMESHELL
  chmod 0644 "$theme/gnome-shell/gnome-shell.css"
}

apply_cinnamon_appearance() {
  gsettings_set_if_available org.cinnamon.theme name "'FLASH-Elliot-OLED'"
  gsettings_set_if_available org.cinnamon.desktop.interface gtk-theme "'FLASH-Elliot-OLED'"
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
    gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#000000'"
    gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#000000'"
    gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"
  fi
  info "Cinnamon profile configured: black panel and menus, teal selected states and compact technical styling."
}

apply_gsettings_appearance() {
  local gtk_theme icon_theme cursor_theme uri escaped schema
  gtk_theme="$(choose_existing_theme gtk || true)"
  icon_theme="$(choose_existing_icon_theme || true)"
  cursor_theme="$(choose_existing_cursor_theme || true)"

  for schema in org.gnome.desktop.interface org.mate.interface org.cinnamon.desktop.interface; do
    gsettings_has_key "$schema" gtk-theme || continue
    [[ -z "$gtk_theme" ]] || gsettings_set_if_available "$schema" gtk-theme "'$gtk_theme'"
    [[ -z "$icon_theme" ]] || gsettings_set_if_available "$schema" icon-theme "'$icon_theme'"
    [[ -z "$cursor_theme" ]] || gsettings_set_if_available "$schema" cursor-theme "'$cursor_theme'"
    gsettings_set_if_available "$schema" font-name "'$UI_FONT 10'"
    gsettings_set_if_available "$schema" monospace-font-name "'$MONO_FONT 10'"
  done

  if [[ -d "$HOME/.themes/FLASH-Elliot-OLED" ]]; then
    gsettings_set_if_available org.cinnamon.theme name "'FLASH-Elliot-OLED'"
    gsettings_set_if_available org.cinnamon.desktop.interface gtk-theme "'FLASH-Elliot-OLED'"
  fi

  [[ -s "$WALLPAPER_FILE" ]] || return 0
  escaped="${WALLPAPER_FILE//%/%25}"
  escaped="${escaped// /%20}"
  escaped="${escaped//#/%23}"
  uri="file://$escaped"

  gsettings_set_if_available org.gnome.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-uri-dark "'$uri'"
  gsettings_set_if_available org.gnome.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.gnome.desktop.background primary-color "'#000000'"
  gsettings_set_if_available org.gnome.desktop.background secondary-color "'#000000'"
  gsettings_set_if_available org.gnome.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.cinnamon.desktop.background picture-uri "'$uri'"
  gsettings_set_if_available org.cinnamon.desktop.background picture-options "'zoom'"
  gsettings_set_if_available org.cinnamon.desktop.background primary-color "'#000000'"
  gsettings_set_if_available org.cinnamon.desktop.background secondary-color "'#000000'"
  gsettings_set_if_available org.cinnamon.desktop.background color-shading-type "'solid'"

  gsettings_set_if_available org.mate.background picture-filename "'$WALLPAPER_FILE'"
  gsettings_set_if_available org.mate.background picture-options "'zoom'"
  gsettings_set_if_available org.mate.background primary-color "'#000000'"
  gsettings_set_if_available org.mate.background secondary-color "'#000000'"
  gsettings_set_if_available org.mate.background color-shading-type "'solid'"
}

apply_gnome_dark_preference() {
  if gsettings_has_key org.gnome.desktop.interface color-scheme; then
    gsettings set org.gnome.desktop.interface color-scheme prefer-dark ||
      warn "Could not set the GNOME dark color preference."
  fi
  # Newer GNOME releases expose a named accent-color preference. Older releases
  # simply skip this key and retain the GTK teal stylesheet.
  gsettings_set_if_available org.gnome.desktop.interface accent-color "'teal'"
  # Shell theme activation is only attempted when the User Themes extension
  # schema is already installed; no extension is downloaded or enabled here.
  if [[ -f "$HOME/.themes/FLASH-Elliot-OLED/gnome-shell/gnome-shell.css" ]]; then
    gsettings_set_if_available org.gnome.shell.extensions.user-theme name "'FLASH-Elliot-OLED'"
  fi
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
  if [[ "${XDG_CURRENT_DESKTOP:-} ${DESKTOP_SESSION:-}" == *[Xx][Ff][Cc][Ee]* ]] ||
     [[ "$DESKTOP_OVERRIDE" == "xfce" ]] || pgrep -x xfce4-panel >/dev/null 2>&1; then
    xfconf_set xsettings /Gtk/EnableAnimations "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce GTK animation preference."
    xfconf_set xsettings /Gtk/CursorBlink "$GTK_ANIMATIONS_BOOL" bool ||
      warn "Could not set Xfce cursor blink preference."
  fi
  info "Motion profile applied: $MOTION_PROFILE (GTK animations=$GTK_ANIMATIONS_BOOL, transitions=$CSS_TRANSITION_DURATION)."
}


apply_desktop_specific() {
  # VΛIN-inspired hierarchy: concise navigation groups, visible state cues,
  # compact tool surfaces and consistent active/selected states; Linux-native only.
  local selected="$DESKTOP_OVERRIDE"
  if [[ "$selected" == "auto" ]]; then
    selected="$(detect_desktop)"
  fi
  case "$selected" in
    plasma|cinnamon|gnome|xfce|mate) write_cinnamon_theme ;;
  esac
  case "$selected" in
    plasma)
      apply_plasma_appearance
      ;;
    cinnamon)
      apply_cinnamon_appearance
      ;;
    gnome)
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
    error "Could not enable the adaptive performance service. OLED theme remains applied."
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
# FLASH Elliot Workstation V3 — apply after the graphical desktop session starts.
FLASH_MOTION="$MOTION_PROFILE"
export FLASH_MOTION
FLASH_DESKTOP="$DESKTOP_OVERRIDE" FLASH_OLED_AUTOSTART=1 "$INSTALL_PATH" apply --motion "$FLASH_MOTION" >/dev/null 2>&1 || true
if [[ -x "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" ]] && grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$HOME/.local/bin/flash-kali-animated-wallpaper.sh"; then
  if [[ "$MOTION_PROFILE" == "reduced" ]]; then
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
Name=FLASH Elliot Workstation V3
Comment=Re-apply the FLASH Elliot OLED workstation design at login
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

apply_theme() {
  create_backup
  choose_fonts
  write_gtk3_css
  write_gtk4_css
  write_gtk2_theme
  write_xfce_terminal
  write_mousepad_colorscheme
  download_elliot_wallpaper || true
  apply_desktop_specific
  apply_motion_profile

  info "FLASH Elliot Workstation V3 applied: OLED surfaces, modern graphite controls, teal focus, blue technical accents and $MOTION_PROFILE motion."
  info "Kali/Linux desktop profile configured for $SELECTED_DESKTOP: GTK, shell/panel surfaces, terminal/editor colors, animated controls and $MOTION_PROFILE motion where supported."
  info "UI font: $UI_FONT; monospace font: $MONO_FONT."
  info "Restart affected applications or log out and back in to reload every theme setting."
}

restore_theme() {
  [[ -f "$MANIFEST" ]] || die "No FLASH backup was found. Nothing was restored."
  if [[ -x "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" ]] && grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$HOME/.local/bin/flash-kali-animated-wallpaper.sh"; then
    "$HOME/.local/bin/flash-kali-animated-wallpaper.sh" stop || warn "Could not stop the FLASH animated wallpaper cleanly."
  fi
  while IFS='|' read -r state relative; do
    [[ -n "$relative" ]] || continue
    local target="$HOME/$relative"
    case "$state" in
      PRESENT)
        local backup="$BACKUP_DIR/$relative"
        [[ -e "$backup" || -L "$backup" ]] || die "Backup file is missing: $backup"
        install -d -m 0700 "$(dirname "$target")"
        rm -f -- "$target"
        cp -a -- "$backup" "$target"
        ;;
      ABSENT)
        rm -f -- "$target"
        ;;
      *) die "Invalid backup manifest entry: $state|$relative" ;;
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
  rm -rf -- "$STATE_DIR"
  info "Original user settings restored and automatic login apply disabled. Restart affected applications or log out and back in."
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
  printf 'FLASH Elliot Workstation V3\n'
  printf '  User: %s\n' "${USER:-$(id -un)}"
  printf '  Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
  printf '  Session: %s\n' "${XDG_SESSION_TYPE:-unknown}"
  printf '  Desktop profile: %s\n' "${SELECTED_DESKTOP:-$(detect_desktop)}"
  printf '  Motion profile: %s\n' "$MOTION_PROFILE"
  if [[ -f "$MANIFEST" ]]; then
    printf '  Theme backup: present (%s)\n' "$STATE_DIR"
    printf '  GTK3 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-3.0/gtk.css" ]] && echo present || echo missing )"
    printf '  GTK4 stylesheet: %s\n' "$( [[ -f "$HOME/.config/gtk-4.0/gtk.css" ]] && echo present || echo missing )"
    printf '  OLED wallpaper: %s\n' "$( [[ -s "$WALLPAPER_FILE" ]] && echo present || echo missing )"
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
      info "FLASH Elliot Workstation theme uninstalled. The separate performance service was left unchanged; use 'performance restore' to remove it."
      ;;
    *)
      usage
      die "Unknown command: $command" ;;
  esac
}

main "$@"
