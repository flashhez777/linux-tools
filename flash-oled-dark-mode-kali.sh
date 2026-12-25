#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_OLED_V1
# Kali-first Arch × Kali × Linux Mint palette; Kali desktop identity and layout are preserved.
set -Eeuo pipefail

readonly PROFILE_MARKER="FLASH_ARCH_KALI_MINT_OLED_V1"
readonly PROFILE_VERSION=1
readonly INSTALL_PATH="$HOME/.local/bin/flash-oled-dark-mode-kali.sh"
STATE_HOME="$(printenv XDG_STATE_HOME 2>/dev/null || true)"
[[ -n "$STATE_HOME" ]] || STATE_HOME="$HOME/.local/state"
readonly STATE_DIR="$STATE_HOME/flash-oled-dark-mode"
readonly OLED_MARKER_FILE="$STATE_DIR/arch-kali-mint-oled-v1"
readonly BACKUP_DIR="$STATE_DIR/original"
readonly FILE_MANIFEST="$STATE_DIR/manifest"
readonly GSETTINGS_MANIFEST="$STATE_DIR/gsettings.manifest"
readonly XFCONF_MANIFEST="$STATE_DIR/xfconf.manifest"
readonly WALLPAPER_FILE="$HOME/.local/share/backgrounds/flash-arch-kali-mint-oled.svg"
readonly MOUSEPAD_STYLE_ID="flash-arch-kali-mint-oled"

DESKTOP_OVERRIDE="auto"
MOTION_PROFILE="balanced"
WALLPAPER_MODE="oled"
DESKTOP="unknown"
GTK_THEME="Adwaita-dark"
ICON_THEME="Adwaita"
CURSOR_THEME="Adwaita"
WM_THEME="Default"
UI_FONT="Sans"
MONO_FONT="Monospace"

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

check_user() {
  (( EUID != 0 )) || fail "Run as your normal desktop user, never with sudo or as root."
  [[ -n "$HOME" && "$HOME" != "/" ]] || fail "HOME is missing or unsafe."
  [[ "$(uname -s)" == Linux ]] || fail "This profile supports Linux desktop sessions only."
}

usage() {
  cat <<'HELP'
FLASH KALI TRUE OLED — ARCH × KALI × LINUX MINT

Usage:
  flash-oled-dark-mode-kali.sh install|apply [options]
  flash-oled-dark-mode-kali.sh status
  flash-oled-dark-mode-kali.sh restore|repair|uninstall

Options:
  --desktop auto|xfce|cinnamon|plasma|gnome|mate
  --motion full|balanced|reduced
  --wallpaper oled|keep

True OLED: pure black (#000000) application and terminal canvases, graphite elevated
surfaces, reduced visual noise and readable high-contrast text.
Arch blue: restrained #1793D1 focus accents and clean, minimal interface chrome.
Kali cyan: #38BDF8 highlights while retaining Kali's native panels, menus and tools.
Mint green: #87CF3E state indicators with readable typography and comfortable spacing.

Per-user appearance only. No desktop-environment replacement, panel replacement,
app removal, repository changes, kernel/boot/login-manager changes or security
control disabling. Performance tuning is separate; this profile changes appearance
only. First apply creates a backup; reapply preserves that snapshot.
HELP
}

detect_desktop() {
  local current
  current="$(printenv XDG_CURRENT_DESKTOP 2>/dev/null || true) $(printenv XDG_SESSION_DESKTOP 2>/dev/null || true) $(printenv DESKTOP_SESSION 2>/dev/null || true)"
  case "$DESKTOP_OVERRIDE" in
    auto)
      case "$current" in
        *XFCE*|*xfce*) DESKTOP="xfce" ;;
        *Cinnamon*|*cinnamon*) DESKTOP="cinnamon" ;;
        *KDE*|*PLASMA*|*plasma*) DESKTOP="plasma" ;;
        *GNOME*|*gnome*) DESKTOP="gnome" ;;
        *MATE*|*mate*) DESKTOP="mate" ;;
        *) if command -v xfconf-query >/dev/null 2>&1; then DESKTOP="xfce"
           elif command -v kwriteconfig6 >/dev/null 2>&1 || command -v kwriteconfig5 >/dev/null 2>&1; then DESKTOP="plasma"
           elif command -v gsettings >/dev/null 2>&1; then DESKTOP="gnome"
           else fail "Could not detect a supported desktop session."; fi ;;
      esac ;;
    xfce|cinnamon|plasma|gnome|mate) DESKTOP="$DESKTOP_OVERRIDE" ;;
    *) fail "Unsupported desktop '$DESKTOP_OVERRIDE'." ;;
  esac
}

theme_exists() {
  [[ -d "$HOME/.themes/$1" || -d "$HOME/.local/share/themes/$1" || -d "/usr/share/themes/$1" ]]
}

icon_exists() {
  [[ -d "$HOME/.icons/$1" || -d "$HOME/.local/share/icons/$1" || -d "/usr/share/icons/$1" ]]
}

read_xfconf() {
  command -v xfconf-query >/dev/null 2>&1 || return 0
  xfconf-query -c "$1" -p "$2" 2>/dev/null || true
}

choose_arch_kali_mint_assets() {
  local candidate current_icon current_cursor
  current_icon="$(read_xfconf xsettings /Net/IconThemeName)"
  if [[ "$current_icon" == *Kali* || "$current_icon" == Flat-Remix-Blue-Dark ]]; then
    ICON_THEME="$current_icon"
  else
    ICON_THEME="Adwaita"
    for candidate in Flat-Remix-Blue-Dark Papirus-Dark Papirus; do
      if icon_exists "$candidate"; then ICON_THEME="$candidate"; break; fi
    done
  fi

  GTK_THEME="Adwaita-dark"
  for candidate in Kali-Dark Kali Arc-Dark Mint-Y-Dark Adwaita-dark; do
    if theme_exists "$candidate"; then GTK_THEME="$candidate"; break; fi
  done
  WM_THEME="Default"
  for candidate in Kali-Dark Kali Arc-Dark Mint-Y-Dark Default; do
    if theme_exists "$candidate"; then WM_THEME="$candidate"; break; fi
  done

  current_cursor="$(read_xfconf xsettings /Net/CursorThemeName)"
  CURSOR_THEME="$current_cursor"
  [[ -n "$CURSOR_THEME" ]] || CURSOR_THEME="Adwaita"
  if [[ ! -d "$HOME/.icons/$CURSOR_THEME" && ! -d "/usr/share/icons/$CURSOR_THEME" ]]; then CURSOR_THEME="Adwaita"; fi

  if command -v fc-list >/dev/null 2>&1; then
    if fc-list : family 2>/dev/null | grep -qi '^Inter$'; then UI_FONT="Inter"
    elif fc-list : family 2>/dev/null | grep -qi 'Noto Sans'; then UI_FONT="Noto Sans"; fi
    if fc-list : family 2>/dev/null | grep -qi 'JetBrains Mono'; then MONO_FONT="JetBrains Mono"
    elif fc-list : family 2>/dev/null | grep -qi 'Fira Code'; then MONO_FONT="Fira Code"
    elif fc-list : family 2>/dev/null | grep -qi 'Noto Sans Mono'; then MONO_FONT="Noto Sans Mono"; fi
  fi
}

target_files() {
  printf '%s\n' \
    '.gtkrc-2.0' \
    '.config/gtk-3.0/gtk.css' \
    '.config/gtk-3.0/settings.ini' \
    '.config/gtk-4.0/gtk.css' \
    '.config/gtk-4.0/settings.ini' \
    '.config/xfce4/terminal/terminalrc' \
    '.config/kdeglobals' \
    '.local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/gtksourceview-4/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/gtksourceview-5/styles/flash-arch-kali-mint-oled.xml' \
    '.local/share/backgrounds/flash-arch-kali-mint-oled.svg' \
    '.local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors' \
    '.local/lib/flash-arch-kali-mint/apps/flash_dwm.py' \
    '.local/bin/flash-dwm' \
    '.local/share/applications/flash-dwm.desktop'
}

valid_relative_path() {
  local path="$1"
  [[ -n "$path" && "$path" != /* && "$path" != .. && "$path" != ../* && "$path" != */../* && "$path" != */.. ]]
}

ensure_compatible_backup_state() {
  if [[ -f "$FILE_MANIFEST" && ! -f "$OLED_MARKER_FILE" ]]; then
    fail "A legacy FLASH appearance backup is present. Run install-flash-oled-kali.sh so the previous shell can be restored safely before this profile is applied."
  fi
}

backup_files() {
  local relative target backup
  if [[ -f "$FILE_MANIFEST" ]]; then
    extend_file_backup_manifest
    return 0
  fi
  install -d -m 0700 "$BACKUP_DIR"
  : > "$FILE_MANIFEST"
  while IFS= read -r relative; do
    target="$HOME/$relative"
    backup="$BACKUP_DIR/$relative"
    [[ ! -L "$target" ]] || fail "Refusing to back up symbolic-link target: $target"
    if [[ -e "$target" ]]; then
      install -d -m 0700 "$(dirname "$backup")"
      cp -a -- "$target" "$backup"
      printf 'present\t%s\n' "$relative" >> "$FILE_MANIFEST"
    else
      printf 'absent\t%s\n' "$relative" >> "$FILE_MANIFEST"
    fi
  done < <(target_files)
  printf '%s\n' "FLASH_ARCH_KALI_MINT_OLED_V1" > "$OLED_MARKER_FILE"
  info "Original appearance snapshot created: $BACKUP_DIR"
}

extend_file_backup_manifest() {
  local relative target backup
  [[ -f "$FILE_MANIFEST" ]] || return 0
  install -d -m 0700 "$BACKUP_DIR"
  while IFS= read -r relative; do
    grep -Fqx -- "present"$'\t'"$relative" "$FILE_MANIFEST" ||
      grep -Fqx -- "absent"$'\t'"$relative" "$FILE_MANIFEST" && continue
    target="$HOME/$relative"
    backup="$BACKUP_DIR/$relative"
    [[ ! -L "$target" ]] || { warn "Skipping new symlink backup target: $target"; continue; }
    if [[ -e "$target" ]]; then
      install -d -m 0700 "$(dirname "$backup")"
      cp -a -- "$target" "$backup"
      printf 'present\t%s\n' "$relative" >> "$FILE_MANIFEST"
    else
      printf 'absent\t%s\n' "$relative" >> "$FILE_MANIFEST"
    fi
  done < <(target_files)
}

gsettings_key_exists() {
  command -v gsettings >/dev/null 2>&1 || return 1
  gsettings list-schemas 2>/dev/null | grep -Fxq "$1" || return 1
  gsettings list-keys "$1" 2>/dev/null | grep -Fxq "$2"
}

backup_gsetting() {
  local schema="$1" key="$2" value
  gsettings_key_exists "$schema" "$key" || return 0
  [[ -f "$GSETTINGS_MANIFEST" ]] || : > "$GSETTINGS_MANIFEST"
  grep -Fq "$schema"$'\t'"$key"$'\t' "$GSETTINGS_MANIFEST" && return 0
  value="$(gsettings get "$schema" "$key" 2>/dev/null)" || return 0
  printf '%s\t%s\t%s\n' "$schema" "$key" "$value" >> "$GSETTINGS_MANIFEST"
}

set_gsetting() {
  local schema="$1" key="$2" value="$3" kind="$4" variant
  gsettings_key_exists "$schema" "$key" || return 0
  backup_gsetting "$schema" "$key"
  case "$kind" in string) variant="'$value'" ;; *) variant="$value" ;; esac
  gsettings set "$schema" "$key" "$variant" >/dev/null 2>&1 || warn "Could not set $schema:$key."
}

backup_xfconf() {
  local channel="$1" property="$2" type="$3" value state
  command -v xfconf-query >/dev/null 2>&1 || return 0
  [[ -f "$XFCONF_MANIFEST" ]] || : > "$XFCONF_MANIFEST"
  grep -Fq "$channel"$'\t'"$property"$'\t' "$XFCONF_MANIFEST" && return 0
  if value="$(xfconf-query -c "$channel" -p "$property" 2>/dev/null)"; then state="present"
  else value=""; state="absent"; fi
  printf '%s\t%s\t%s\t%s\t%s\n' "$state" "$channel" "$property" "$type" "$value" >> "$XFCONF_MANIFEST"
}

set_xfconf() {
  local channel="$1" property="$2" type="$3" value="$4"
  command -v xfconf-query >/dev/null 2>&1 || return 0
  backup_xfconf "$channel" "$property" "$type"
  if xfconf-query -c "$channel" -p "$property" >/dev/null 2>&1; then
    xfconf-query -c "$channel" -p "$property" -s "$value" >/dev/null
  else
    xfconf-query -c "$channel" -p "$property" --create -t "$type" -s "$value" >/dev/null
  fi
}

write_ini_value() {
  local file="$1" section="$2" key="$3" value="$4" tmp
  [[ ! -L "$file" ]] || fail "Refusing to edit symbolic-link configuration: $file"
  install -d -m 0700 "$(dirname "$file")"
  [[ -f "$file" ]] || : > "$file"
  tmp="$(mktemp /tmp/flash-ini.XXXXXX)"
  awk -v section="$section" -v key="$key" -v value="$value" '
    BEGIN { active=0; found_section=0; found_key=0 }
    {
      if ($0 == "[" section "]") { active=1; found_section=1; print; next }
      if ($0 ~ /^\[[^]]+\]$/) {
        if (active && !found_key) { print key "=" value; found_key=1 }
        active=0
      }
      if (active && index($0, key "=") == 1) {
        if (!found_key) print key "=" value
        found_key=1
        next
      }
      print
    }
    END {
      if (found_section && active && !found_key) print key "=" value
      if (!found_section) { print ""; print "[" section "]"; print key "=" value }
    }
  ' "$file" > "$tmp"
  cat "$tmp" > "$file"
  rm -f -- "$tmp"
  chmod 0600 "$file"
}

write_managed_css() {
  local file="$1" body="$2" start="/* FLASH_KALI_OLED_BEGIN */" end="/* FLASH_KALI_OLED_END */" tmp
  [[ ! -L "$file" ]] || fail "Refusing to edit symbolic-link stylesheet: $file"
  install -d -m 0700 "$(dirname "$file")"
  tmp="$(mktemp /tmp/flash-css.XXXXXX)"
  if [[ -f "$file" ]]; then
    awk -v start="$start" -v end="$end" '$0 == start {skip=1;next} $0 == end {skip=0;next} !skip {print}' "$file" > "$tmp"
  else : > "$tmp"; fi
  { printf '\n%s\n' "$start"; printf '%s\n' "$body"; printf '%s\n' "$end"; } >> "$tmp"
  chmod 0600 "$tmp"
  mv -f -- "$tmp" "$file"
}

gtk3_css() {
  cat <<'CSS'
@define-color flash_bg #000000;
@define-color flash_surface #080D13;
@define-color flash_surface_alt #101923;
@define-color flash_text #E6EDF3;
@define-color flash_muted #91A4B8;
@define-color flash_kali #557C94;
@define-color flash_arch #1793D1;
@define-color flash_cyan #38BDF8;
@define-color flash_mint #87CF3E;
@define-color flash_border #263544;
* { -GtkWidget-focus-line-width: 1; -GtkWidget-focus-padding: 2; }
window, .background { background-color: @flash_bg; color: @flash_text; }
headerbar, .titlebar { background-image: none; background-color: @flash_surface; color: @flash_text; border-bottom: 1px solid @flash_border; box-shadow: none; }
headerbar button, .titlebar button, button { background-image: none; background-color: @flash_surface_alt; color: @flash_text; border: 1px solid @flash_border; border-radius: 5px; padding: 5px 10px; }
button:hover { background-color: #152431; border-color: @flash_arch; }
button:checked, button:active, button.suggested-action { background-color: #163247; color: #FFFFFF; border-color: @flash_kali; }
entry, spinbutton, combobox { background-color: #000000; color: @flash_text; border: 1px solid @flash_border; border-radius: 4px; }
entry:focus, spinbutton:focus { border-color: @flash_cyan; box-shadow: 0 0 0 1px @flash_cyan; }
textview text, view, treeview, list, row { background-color: #000000; color: @flash_text; }
selection, *:selected { background-color: #1B435B; color: #FFFFFF; }
menubar, menu, .menu, popover, .popover { background-color: @flash_surface; color: @flash_text; border: 1px solid @flash_border; }
menuitem:hover, modelbutton:hover { background-color: #17364B; }
notebook > header { background-color: @flash_surface; border-color: @flash_border; }
notebook tab { color: @flash_muted; padding: 6px 11px; }
notebook tab:checked { color: @flash_text; border-bottom: 2px solid @flash_mint; }
.sidebar, placessidebar { background-color: #080D13; color: @flash_text; }
scale highlight, progressbar progress, switch:checked { background-color: @flash_mint; }
check, radio { color: @flash_cyan; }
tooltip { background-color: #000000; color: @flash_text; border: 1px solid @flash_border; }
scrollbar slider { background-color: #344A5D; border-radius: 8px; }
scrollbar slider:hover { background-color: @flash_arch; }
.xfce4-panel, #XfcePanelWindow { background-color: #000000; color: @flash_text; border-top: 1px solid @flash_border; }
CSS
}

gtk4_css() {
  cat <<'CSS'
@define-color flash_bg #000000;
@define-color flash_surface #080D13;
@define-color flash_surface_alt #101923;
@define-color flash_text #E6EDF3;
@define-color flash_muted #91A4B8;
@define-color flash_kali #557C94;
@define-color flash_arch #1793D1;
@define-color flash_cyan #38BDF8;
@define-color flash_mint #87CF3E;
@define-color flash_border #263544;
window, .background { background: @flash_bg; color: @flash_text; }
headerbar, .titlebar { background: @flash_surface; color: @flash_text; border-bottom: 1px solid @flash_border; box-shadow: none; }
button { background: @flash_surface_alt; color: @flash_text; border: 1px solid @flash_border; border-radius: 5px; padding: 5px 10px; }
button:hover { background: #152431; border-color: @flash_arch; }
button:checked, button:active, button.suggested-action { background: #163247; color: #FFFFFF; border-color: @flash_kali; }
entry, spinbutton, dropdown, combobox { background: #000000; color: @flash_text; border: 1px solid @flash_border; border-radius: 4px; }
entry:focus { border-color: @flash_cyan; }
textview text, listview, gridview, row { background: #000000; color: @flash_text; }
selection { background: #1B435B; color: #FFFFFF; }
popover, menu { background: @flash_surface; color: @flash_text; border: 1px solid @flash_border; }
.sidebar { background: #080D13; color: @flash_text; }
progressbar progress, scale highlight, switch:checked { background: @flash_mint; }
check, radio { color: @flash_cyan; }
CSS
}

write_gtk_profile() {
  local body
  body="$(gtk3_css)"
  write_managed_css "$HOME/.config/gtk-3.0/gtk.css" "$body"
  body="$(gtk4_css)"
  write_managed_css "$HOME/.config/gtk-4.0/gtk.css" "$body"
  write_ini_value "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-theme-name "$GTK_THEME"
  write_ini_value "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-icon-theme-name "$ICON_THEME"
  write_ini_value "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-cursor-theme-name "$CURSOR_THEME"
  write_ini_value "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
  write_ini_value "$HOME/.config/gtk-3.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
  write_ini_value "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-theme-name "$GTK_THEME"
  write_ini_value "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-icon-theme-name "$ICON_THEME"
  write_ini_value "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-cursor-theme-name "$CURSOR_THEME"
  write_ini_value "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-font-name "$UI_FONT 10"
  write_ini_value "$HOME/.config/gtk-4.0/settings.ini" Settings gtk-application-prefer-dark-theme 1
}

write_oled_wallpaper() {
  install -d -m 0700 "$(dirname "$WALLPAPER_FILE")"
  cat > "$WALLPAPER_FILE" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
  <defs>
    <linearGradient id="steel"><stop stop-color="#557C94"/><stop offset="1" stop-color="#1793D1"/></linearGradient>
    <radialGradient id="halo"><stop stop-color="#1793D1" stop-opacity=".14"/><stop offset="1" stop-color="#1793D1" stop-opacity="0"/></radialGradient>
    <pattern id="grid" width="80" height="80" patternUnits="userSpaceOnUse"><path d="M80 0H0V80" fill="none" stroke="#557C94" stroke-opacity=".08" stroke-width="2"/></pattern>
  </defs>
  <rect width="3840" height="2160" fill="#000000"/>
  <ellipse cx="1920" cy="1060" rx="1500" ry="940" fill="url(#halo)"/>
  <rect width="3840" height="2160" fill="url(#grid)"/>
  <g fill="none" stroke="url(#steel)" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity=".62">
    <path d="M1030 1190c-240-410 70-810 500-720 350 72 470 540 190 770-190 155-485 73-530-140-40-186 145-328 315-258"/>
    <path d="M1190 1350c210 190 520 230 780 55 360-242 450-710 160-1040"/>
    <path d="M1540 580l-170-155m170 155 200-135m-200 135 70 245"/>
    <path d="M2410 400l220 170-60 260 220 145"/>
  </g>
  <g fill="none" stroke="#38BDF8" stroke-width="5" opacity=".55">
    <path d="M0 1640h730l250-250h315m2545-650h-600l-205 205h-250"/>
    <path d="M320 0v270l210 210h390m2590 1680v-320l-250-250h-300"/>
  </g>
  <g fill="#87CF3E" opacity=".8"><circle cx="980" cy="1390" r="13"/><circle cx="1295" cy="500" r="13"/><circle cx="2630" cy="990" r="13"/><circle cx="2870" cy="1750" r="13"/></g>
  <g fill="none" stroke="#557C94" opacity=".18"><circle cx="1920" cy="1080" r="560" stroke-width="3"/><circle cx="1920" cy="1080" r="690" stroke="#1793D1" stroke-width="3"/></g>
  <g font-family="Noto Sans, sans-serif" fill="#AFC2D1">
    <text x="260" y="1880" font-size="54" letter-spacing="12">KALI LINUX</text>
    <text x="265" y="1950" font-size="25" letter-spacing="8" fill="#557C94">ARCH PRECISION / KALI IDENTITY / MINT COMFORT</text>
  </g>
</svg>
SVG
  chmod 0600 "$WALLPAPER_FILE"
}

write_kali_terminal() {
  local file="$HOME/.config/xfce4/terminal/terminalrc"
  write_ini_value "$file" Configuration ColorForeground '#E6EDF3'
  write_ini_value "$file" Configuration ColorBackground '#000000'
  write_ini_value "$file" Configuration ColorBold '#FFFFFF'
  write_ini_value "$file" Configuration ColorBoldUseDefault FALSE
  write_ini_value "$file" Configuration ColorCursor '#38BDF8'
  write_ini_value "$file" Configuration ColorCursorForeground '#000000'
  write_ini_value "$file" Configuration ColorSelection '#12364A'
  write_ini_value "$file" Configuration ColorSelectionUseDefault FALSE
  write_ini_value "$file" Configuration ColorPalette '#000000;#F07178;#87CF3E;#E5C07B;#1793D1;#C792EA;#38BDF8;#D8DEE9;#526579;#FF7A84;#9BE564;#F2D18B;#45A9E0;#D7A7F2;#65D8F2;#FFFFFF'
  write_ini_value "$file" Configuration FontName "$MONO_FONT 10"
  write_ini_value "$file" Configuration MiscUseSystemFont FALSE
  write_ini_value "$file" Configuration MiscDefaultGeometry 110x32
  write_ini_value "$file" Configuration MiscAlwaysShowTabs TRUE
  write_ini_value "$file" Configuration MiscMenubarDefault 'TRUE'
  write_ini_value "$file" Configuration MiscTabPosition GTK_POS_TOP
  write_ini_value "$file" Configuration MiscCursorBlinks FALSE
  write_ini_value "$file" Configuration MiscCursorShape TERMINAL_CURSOR_SHAPE_IBEAM
  write_ini_value "$file" Configuration MiscMouseAutohide TRUE
  write_ini_value "$file" Configuration ScrollingLines 10000
  write_ini_value "$file" Configuration ScrollingUnlimited FALSE
  write_ini_value "$file" Configuration TitleInitial 'Kali Linux Terminal'
}

write_arch_kali_mint_mousepad() {
  local directory xml
  for directory in \
    "$HOME/.local/share/gtksourceview-3.0/styles" \
    "$HOME/.local/share/gtksourceview-4/styles" \
    "$HOME/.local/share/gtksourceview-5/styles"; do
    install -d -m 0700 "$directory"
    xml="$directory/flash-arch-kali-mint-oled.xml"
    cat > "$xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<style-scheme id="flash-arch-kali-mint-oled" name="FLASH Arch Kali Mint OLED" version="2.0">
  <author>FLASH Linux Tools</author>
  <_description>Pure black editor canvas with Kali blue, Arch cyan and Mint green syntax accents.</_description>
  <color name="background" value="#000000"/><color name="foreground" value="#E6EDF3"/>
  <color name="blue" value="#1793D1"/><color name="cyan" value="#38BDF8"/>
  <color name="green" value="#87CF3E"/><color name="selection" value="#1B435B"/>
  <style name="text" foreground="foreground" background="background"/>
  <style name="selection" foreground="#FFFFFF" background="selection"/>
  <style name="cursor" foreground="green"/>
  <style name="current-line" background="#080D13"/>
  <style name="line-numbers" foreground="#71849A" background="#000000"/>
  <style name="current-line-number" foreground="#E6EDF3" background="#101923" bold="true"/>
  <style name="right-margin" foreground="#263544" background="background"/>
  <style name="bracket-match" foreground="#FFFFFF" background="#17415D" bold="true"/>
  <style name="bracket-mismatch" foreground="#FF7A84" background="#301820" bold="true"/>
  <style name="search-match" foreground="#FFFFFF" background="#5C5127" bold="true"/>
  <style name="def:comment" foreground="#78909C" italic="true"/>
  <style name="def:keyword" foreground="#38BDF8" bold="true"/>
  <style name="def:statement" foreground="#1793D1" bold="true"/>
  <style name="def:type" foreground="#87CF3E"/>
  <style name="def:builtin" foreground="#E5C07B"/>
  <style name="def:constant" foreground="#C792EA"/>
  <style name="def:string" foreground="#9BE564"/>
  <style name="def:special-char" foreground="#F07178" bold="true"/>
  <style name="def:decimal" foreground="#E5C07B"/>
  <style name="def:identifier" foreground="#E6EDF3"/>
  <style name="def:function" foreground="#65D8F2"/>
  <style name="def:operator" foreground="#AAB8C8"/>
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
XML
    chmod 0600 "$xml"
  done
  set_gsetting org.xfce.mousepad.preferences.view color-scheme "$MOUSEPAD_STYLE_ID" string
  set_gsetting org.xfce.mousepad.preferences.view font-name "$MONO_FONT 10" string
  set_gsetting org.xfce.mousepad.preferences.view show-line-numbers true bool
  set_gsetting org.xfce.mousepad.preferences.view highlight-current-line true bool
  set_gsetting org.xfce.mousepad.preferences.window statusbar-visible true bool
  set_gsetting org.xfce.mousepad.preferences.window toolbar-visible false bool
  set_gsetting org.xfce.mousepad.preferences.view auto-indent true bool
  set_gsetting org.xfce.mousepad.preferences.view insert-spaces true bool
  set_gsetting org.xfce.mousepad.preferences.view tab-width 4 uint
  set_gsetting org.xfce.mousepad.preferences.view word-wrap true bool
}

write_kde_color_scheme() {
  local file="$HOME/.local/share/color-schemes/FLASH-Arch-Kali-Mint-OLED.colors" config=""
  install -d -m 0700 "$(dirname "$file")"
  cat > "$file" <<'COLORS'
[General]
Name=FLASH Kali OLED
ColorScheme=FLASH-Arch-Kali-Mint-OLED
[Colors:Window]
BackgroundNormal=0,0,0
BackgroundAlternate=8,13,19
ForegroundNormal=230,237,243
ForegroundInactive=145,164,184
DecorationFocus=56,189,248
DecorationHover=23,147,209
[Colors:View]
BackgroundNormal=0,0,0
BackgroundAlternate=8,13,19
ForegroundNormal=230,237,243
ForegroundInactive=145,164,184
DecorationFocus=56,189,248
DecorationHover=23,147,209
[Colors:Button]
BackgroundNormal=16,25,35
BackgroundAlternate=27,39,53
ForegroundNormal=230,237,243
ForegroundInactive=145,164,184
DecorationFocus=56,189,248
DecorationHover=23,147,209
[Colors:Selection]
BackgroundNormal=27,67,91
ForegroundNormal=255,255,255
DecorationFocus=56,189,248
DecorationHover=135,207,62
[Colors:Tooltip]
BackgroundNormal=8,13,19
ForegroundNormal=230,237,243
DecorationFocus=56,189,248
DecorationHover=23,147,209
[WM]
activeBackground=8,13,19
activeForeground=230,237,243
inactiveBackground=8,13,19
inactiveForeground=145,164,184
COLORS
  chmod 0600 "$file"
  if command -v kwriteconfig6 >/dev/null 2>&1; then config="kwriteconfig6"
  elif command -v kwriteconfig5 >/dev/null 2>&1; then config="kwriteconfig5"; fi
  if [[ -n "$config" ]]; then
    "$config" --file kdeglobals --group General --key ColorScheme FLASH-Arch-Kali-Mint-OLED
    "$config" --file kdeglobals --group Icons --key Theme "$ICON_THEME"
    "$config" --file kdeglobals --group General --key font "$UI_FONT,10,-1,5,50,0,0,0,0,0"
    "$config" --file kdeglobals --group General --key fixed "$MONO_FONT,10,-1,5,50,0,0,0,0,0"
  fi
  if command -v plasma-apply-colorscheme >/dev/null 2>&1; then
    plasma-apply-colorscheme FLASH-Arch-Kali-Mint-OLED >/dev/null 2>&1 ||
      warn "Could not activate the FLASH Plasma color scheme; the saved KDE color configuration remains available."
  fi
}

apply_gsettings_desktop() {
  local schema
  for schema in org.gnome.desktop.interface org.cinnamon.desktop.interface org.mate.interface; do
    set_gsetting "$schema" color-scheme prefer-dark string
    set_gsetting "$schema" gtk-theme "$GTK_THEME" string
    set_gsetting "$schema" icon-theme "$ICON_THEME" string
    set_gsetting "$schema" cursor-theme "$CURSOR_THEME" string
    set_gsetting "$schema" font-name "$UI_FONT 10" string
    set_gsetting "$schema" monospace-font-name "$MONO_FONT 10" string
    case "$MOTION_PROFILE" in
      reduced) set_gsetting "$schema" enable-animations false bool ;;
      full|balanced) set_gsetting "$schema" enable-animations true bool ;;
    esac
  done
  if [[ "$WALLPAPER_MODE" == oled ]]; then
    set_gsetting org.gnome.desktop.background picture-uri "file://$WALLPAPER_FILE" string
    set_gsetting org.gnome.desktop.background picture-uri-dark "file://$WALLPAPER_FILE" string
    set_gsetting org.cinnamon.desktop.background picture-uri "file://$WALLPAPER_FILE" string
  fi
}

desktop_exec_escape() {
  python3 -c 'import sys; value=sys.argv[1]; value=value.replace("\\", "\\\\").replace(chr(34), "\\"+chr(34)).replace(chr(96), "\\"+chr(96)).replace(chr(36), "\\"+chr(36)); print(chr(34)+value+chr(34))' "$1"
}

write_managed_desktop_entry() {
  local path="$1" body="$2" staged
  [[ ! -L "$path" ]] || fail "Refusing to replace symbolic-link desktop entry: $path"
  if [[ -e "$path" ]] && ! grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_DESKTOP_V1' "$path"; then
    fail "Refusing to replace an unowned desktop entry: $path"
  fi
  install -d -m 0755 "$(dirname "$path")"
  staged="$path.flash-new.$$"
  [[ ! -e "$staged" && ! -L "$staged" ]] || fail "Desktop-entry staging path already exists: $staged"
  printf '%s\n' "$body" > "$staged"
  chmod 0644 "$staged"
  mv -f -- "$staged" "$path"
}

install_kali_xfwm_control_panel() {
  local source="$(printenv FLASH_DWM_SOURCE 2>/dev/null || true)"
  local app="$HOME/.local/lib/flash-arch-kali-mint/apps/flash_dwm.py"
  local launcher="$HOME/.local/bin/flash-dwm"
  local desktop="$HOME/.local/share/applications/flash-dwm.desktop"
  local staged exec_command desktop_body
  [[ -n "$source" ]] || source="$app"

  [[ -s "$source" ]] || {
    warn "Xfwm4 control-panel source is unavailable; the optional flash-dwm application was not installed."
    return 0
  }
  grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1' "$source" ||
    fail "Xfwm4 control-panel source failed its identity check."

  [[ ! -L "$app" ]] || fail "Refusing to replace symbolic-link Xfwm4 application source: $app"
  if [[ "$source" != "$app" ]]; then
    if [[ -e "$app" ]] && ! grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1' "$app"; then
      fail "Refusing to replace an unowned Xfwm4 application source: $app"
    fi
    install -d -m 0755 "$(dirname "$app")"
    staged="$app.flash-new.$$"
    install -m 0644 "$source" "$staged"
    mv -f -- "$staged" "$app"
  fi

  [[ ! -L "$launcher" ]] || fail "Refusing to replace symbolic-link flash-dwm launcher."
  if [[ -e "$launcher" ]] && ! grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1' "$launcher"; then
    fail "Refusing to replace an unowned flash-dwm launcher: $launcher"
  fi
  install -d -m 0755 "$(dirname "$launcher")"
  staged="$launcher.flash-new.$$"
  cat > "$staged" <<'LAUNCHER'
#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1
set -Eeuo pipefail
app="$HOME/.local/lib/flash-arch-kali-mint/apps/flash_dwm.py"
[[ -s "$app" ]] || { printf '[FLASH][ERROR] Xfwm4 control-panel source is missing: %s\n' "$app" >&2; exit 1; }
exec python3 "$app" "$@"
LAUNCHER
  chmod 0755 "$staged"
  mv -f -- "$staged" "$launcher"

  exec_command="$(desktop_exec_escape "$launcher")"
  desktop_body="$(cat <<EOF
[Desktop Entry]
# FLASH_ARCH_KALI_MINT_XFWM_DESKTOP_V1
Type=Application
Version=1.0
Name=Xfwm4 Compositor Tuning
Comment=Tune the native Kali Xfwm4 compositor and window behavior.
Exec=$exec_command
Icon=preferences-desktop-display
Terminal=false
Categories=Settings;DesktopSettings;
StartupNotify=true
EOF
)"
  write_managed_desktop_entry "$desktop" "$desktop_body"
  info "Installed the native Kali Xfwm4 Compositor Tuning application and launcher."
}

apply_arch_kali_mint_desktop() {
  local property
  # Xfce native panel and Kali menu layout are preserved; no panel replacement or reordering.
  install_kali_xfwm_control_panel
  command -v xfconf-query >/dev/null 2>&1 || { warn "Xfconf unavailable; GTK and application styling was still applied."; return 0; }
  set_xfconf xsettings /Net/ThemeName string "$GTK_THEME"
  set_xfconf xsettings /Net/IconThemeName string "$ICON_THEME"
  set_xfconf xsettings /Gtk/FontName string "$UI_FONT 10"
  set_xfconf xsettings /Gtk/MonospaceFontName string "$MONO_FONT 10"
  set_xfconf xsettings /Net/CursorThemeName string "$CURSOR_THEME"
  set_xfconf xsettings /Net/CursorThemeSize int 24
  # does not replace Kali's panel or application menu.
  # does not replace the installed Kali icon pack.
  # does not replace the active sound theme.
  # Native Xfwm4 compositor settings; this does not launch a second compositor.
  set_xfconf xfwm4 /general/theme string "$WM_THEME"
  set_xfconf xfwm4 /general/use_compositing bool true
  set_xfconf xfwm4 /general/vblank_mode string auto
  set_xfconf xfwm4 /general/show_frame_shadow bool true
  set_xfconf xfwm4 /general/show_dock_shadow bool true
  set_xfconf xfwm4 /general/show_popup_shadow bool true
  set_xfconf xfwm4 /general/click_to_focus bool true
  set_xfconf xfwm4 /general/focus_new bool true
  set_xfconf xfwm4 /general/raise_on_click bool true
  set_xfconf xfwm4 /general/snap_to_windows bool true
  set_xfconf xfwm4 /general/snap_to_border bool true
  set_xfconf xfwm4 /general/snap_width int 10
  if [[ "$WALLPAPER_MODE" == oled ]]; then
    while IFS= read -r property; do
      [[ "$property" == */last-image ]] || continue
      set_xfconf xfce4-desktop "$property" string "$WALLPAPER_FILE"
    done < <(xfconf-query -c xfce4-desktop -l 2>/dev/null || true)
  fi
}


restore_files() {
  local state relative target backup
  [[ -f "$FILE_MANIFEST" ]] || return 0
  while IFS=$'\t' read -r state relative; do
    [[ -n "$relative" ]] || continue
    valid_relative_path "$relative" || { warn "Skipping unsafe backup path: $relative"; continue; }
    target="$HOME/$relative"
    backup="$BACKUP_DIR/$relative"
    [[ ! -L "$target" ]] || { warn "Skipping symlink restore target: $target"; continue; }
    if [[ "$state" == present ]]; then
      [[ -f "$backup" ]] || { warn "Missing saved file; preserving target: $target"; continue; }
      install -d -m 0700 "$(dirname "$target")"
      cp -a -- "$backup" "$target"
    elif [[ "$state" == absent ]]; then rm -f -- "$target"; fi
  done < "$FILE_MANIFEST"
}

restore_gsettings() {
  local schema key value
  [[ -f "$GSETTINGS_MANIFEST" ]] || return 0
  while IFS=$'\t' read -r schema key value; do
    [[ -n "$schema" && -n "$key" && -n "$value" ]] || continue
    if gsettings_key_exists "$schema" "$key"; then
      gsettings set "$schema" "$key" "$value" >/dev/null 2>&1 || warn "Could not restore $schema:$key."
    fi
  done < "$GSETTINGS_MANIFEST"
}

restore_xfconf() {
  local state channel property type value
  [[ -f "$XFCONF_MANIFEST" ]] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  while IFS=$'\t' read -r state channel property type value; do
    [[ -n "$channel" && -n "$property" ]] || continue
    if [[ "$state" == present ]]; then
      if xfconf-query -c "$channel" -p "$property" >/dev/null 2>&1; then
        xfconf-query -c "$channel" -p "$property" -s "$value" >/dev/null 2>&1 || warn "Could not restore Xfconf $channel:$property."
      else
        xfconf-query -c "$channel" -p "$property" --create -t "$type" -s "$value" >/dev/null 2>&1 || warn "Could not recreate Xfconf $channel:$property."
      fi
    else xfconf-query -c "$channel" -p "$property" --reset >/dev/null 2>&1 || true; fi
  done < "$XFCONF_MANIFEST"
}

restore_profile() {
  restore_files
  restore_gsettings
  restore_xfconf
  info "Appearance restore processed. Restart apps or log out and back in to reload cached styles."
}

apply_theme() {
  ensure_compatible_backup_state
  backup_files
  choose_arch_kali_mint_assets
  info "Desktop: $DESKTOP | GTK: $GTK_THEME | icons: $ICON_THEME | cursor: $CURSOR_THEME"
  write_gtk_profile

  if [[ "$WALLPAPER_MODE" == oled ]]; then
    write_oled_wallpaper
  fi

  case "$DESKTOP" in
    xfce)
      write_kali_terminal
      write_arch_kali_mint_mousepad
      apply_arch_kali_mint_desktop
      ;;
    gnome|cinnamon|mate)
      apply_gsettings_desktop
      ;;
    plasma)
      write_kde_color_scheme
      if [[ "$WALLPAPER_MODE" == oled ]] && command -v plasma-apply-wallpaperimage >/dev/null 2>&1; then
        plasma-apply-wallpaperimage "$WALLPAPER_FILE" >/dev/null 2>&1 || warn "Plasma wallpaper application failed."
      fi
      ;;
  esac

  info "FLASH Kali OLED applied: pure-black canvases, Kali-blue identity, Arch-cyan focus and Mint-green state accents."
  info "Kali panels, app menus, tools, icons and existing layout were preserved."
  info "Wallpaper: $WALLPAPER_MODE; motion: $MOTION_PROFILE."
  info "Restart Terminal and Mousepad; log out and back in for a complete desktop refresh."
}


install_self() {
  local source="$1"
  [[ -f "$source" ]] || fail "Cannot locate downloaded profile source."
  if [[ "$(readlink -m "$source")" == "$(readlink -m "$INSTALL_PATH")" ]]; then chmod 0755 "$INSTALL_PATH"; return 0; fi
  [[ ! -L "$INSTALL_PATH" ]] || fail "Refusing to replace symbolic-link profile path: $INSTALL_PATH"
  if [[ -e "$INSTALL_PATH" ]] &&
     ! grep -Fqx "$PROFILE_MARKER" "$INSTALL_PATH" &&
     ! grep -Fqx "# FLASH_OLED_DARK_MODE_KALI_V1" "$INSTALL_PATH"; then
    fail "Refusing to replace an unowned file at $INSTALL_PATH."
  fi
  install -d -m 0755 "$(dirname "$INSTALL_PATH")"
  local staged="$INSTALL_PATH.flash-new.$$"
  install -m 0755 "$source" "$staged"
  mv -f -- "$staged" "$INSTALL_PATH"
  info "Installed CLI: $INSTALL_PATH"
}

status() {
  printf 'FLASH Kali OLED desktop v%s\n' "$PROFILE_VERSION"
  printf '  Desktop: %s\n' "$DESKTOP"
  printf '  Session: %s\n' "$(printenv XDG_CURRENT_DESKTOP || echo unknown)"
  printf '  First-run backup: %s\n' "$([[ -f "$FILE_MANIFEST" ]] && echo available || echo not-created)"
  printf '  OLED wallpaper: %s\n' "$([[ -f "$WALLPAPER_FILE" ]] && echo installed || echo not-generated)"
  printf '  GTK theme: %s\n' "$(read_xfconf xsettings /Net/ThemeName)"
  printf '  Icon theme: %s\n' "$(read_xfconf xsettings /Net/IconThemeName)"
  printf '  Xfwm4 compositor: %s\n' "$(read_xfconf xfwm4 /general/use_compositing)"
}

main() {
  local command="${1:-install}" source="$0"
  if (($#)); then shift; fi
  case "$command" in
    help|-h|--help) usage; return 0 ;;
    status) check_user; detect_desktop; status; return 0 ;;
    restore) check_user; restore_profile; return 0 ;;
    uninstall)
      check_user
      restore_profile
      if [[ -f "$INSTALL_PATH" ]] && grep -Fqx "$PROFILE_MARKER" "$INSTALL_PATH"; then rm -f -- "$INSTALL_PATH"; fi
      info "FLASH Kali OLED removed; saved desktop settings restored."
      return 0 ;;
    repair)
      check_user
      if [[ -f "$FILE_MANIFEST" ]]; then restore_profile; fi
      command="apply" ;;
    install|apply) ;;
    *) fail "Unknown command '$command'. Run '$0 help'." ;;
  esac
  while (($#)); do
    case "$1" in
      --desktop) (($# >= 2)) || fail "--desktop requires a value."; DESKTOP_OVERRIDE="$2"; shift ;;
      --motion) (($# >= 2)) || fail "--motion requires a value."; MOTION_PROFILE="$2"; shift ;;
      --wallpaper) (($# >= 2)) || fail "--wallpaper requires oled or keep."; WALLPAPER_MODE="$2"; shift ;;
      *) fail "Unexpected argument '$1'. Run '$0 help'." ;;
    esac
    shift
  done
  case "$MOTION_PROFILE" in full|balanced|reduced) ;; *) fail "Invalid motion profile '$MOTION_PROFILE'." ;; esac
  case "$WALLPAPER_MODE" in oled|keep) ;; *) fail "Invalid wallpaper mode '$WALLPAPER_MODE'." ;; esac
  check_user
  detect_desktop
  if [[ "$command" == install ]]; then install_self "$source"; fi
  apply_theme
}

main "$@"
