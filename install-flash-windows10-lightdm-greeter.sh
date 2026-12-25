#!/usr/bin/env bash
# FLASH_WINDOWS10_LIGHTDM_GREETER_V1
# Optional, reversible Windows 10 styling for the LightDM GTK greeter.
# This is a GTK/session configuration layer, not a kernel driver or policy bypass.
set -Eeuo pipefail

readonly MARKER="FLASH_WINDOWS10_LIGHTDM_GREETER_V1"
SYSTEM_ROOT="${FLASH_SYSTEM_ROOT:-/}"
STATE_REL="var/lib/flash-windows10-lightdm-greeter"
STATE_DIR="${SYSTEM_ROOT%/}/${STATE_REL}"
BACKUP_DIR="$STATE_DIR/original"
MANIFEST="$STATE_DIR/manifest"
CONFIG_REL="etc/lightdm/lightdm-gtk-greeter.conf"
THEME_REL="usr/local/share/themes/FLASH-Windows10-Light-OLED"
ICON_REL="usr/local/share/icons/FLASH-Windows10-Light"
CURSOR_REL="usr/local/share/icons/FLASH-Windows10-Cursors"
WALLPAPER_JPG_REL="usr/local/share/backgrounds/flash-windows10-greeter.jpg"
WALLPAPER_SVG_REL="usr/local/share/backgrounds/flash-windows10-greeter.svg"
INSTALL_IN_PROGRESS=0
BACKUP_STAGE=""
SOURCE_HOME="${FLASH_SOURCE_HOME:-}"

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

target_path() {
  printf '%s/%s' "${SYSTEM_ROOT%/}" "$1"
}

usage() {
  cat <<'HELP'
FLASH WINDOWS 10 LIGHTDM GREETER

Usage:
  sudo bash install-flash-windows10-lightdm-greeter.sh install --source-home /home/USER
  sudo bash install-flash-windows10-lightdm-greeter.sh restore
  bash install-flash-windows10-lightdm-greeter.sh status

Commands:
  install, apply   Install the generated Windows 10 GTK theme, icons, cursor and
                   wallpaper where the LightDM greeter can read them, then set
                   only LightDM GTK greeter appearance keys.
  restore          Restore the exact first-run LightDM config and asset paths.
  status           Read-only status report.
  help             Show this help.

Requirements:
  - LightDM must already be the selected display manager.
  - lightdm-gtk-greeter must already be installed.
  - Run install/restore with sudo. No display manager is installed or switched.
  - Run the main FLASH Windows 10 Xfce profile first, so its assets exist.

The greeter configuration is applied on the next login screen. The script does
not restart LightDM, log out the active desktop, change authentication, enable
autologin, alter PAM, write kernel state, or bypass system security controls.

Rollback:
  sudo bash install-flash-windows10-lightdm-greeter.sh restore
HELP
}

test_mode() {
  [[ "${FLASH_TEST_MODE:-0}" == "1" ]]
}

require_privilege() {
  if test_mode; then
    [[ "$SYSTEM_ROOT" != "/" ]] || fail "FLASH_TEST_MODE requires a temporary FLASH_SYSTEM_ROOT; refusing to target the host root."
    return
  fi
  (( EUID == 0 )) || fail "Run install/restore with sudo. The LightDM configuration is system-wide."
  [[ "$SYSTEM_ROOT" == "/" ]] || fail "FLASH_SYSTEM_ROOT is test-only; production operations must target /."
}

safe_path_chain() {
  local relative="$1" current part
  current="${SYSTEM_ROOT%/}"
  [[ -n "$current" ]] || current="/"
  IFS='/' read -r -a _parts <<< "$relative"
  for part in "${_parts[@]}"; do
    [[ -n "$part" ]] || continue
    if [[ "$current" == "/" ]]; then current="/$part"; else current="$current/$part"; fi
    [[ ! -L "$current" ]] || fail "Refusing to follow a symbolic-link system path: $current"
  done
}

assert_safe_source_tree() {
  local source="$1" base link resolved
  [[ -d "$source" && ! -L "$source" ]] || fail "Required source theme directory is missing or is a symbolic link: $source"
  base="$(realpath -e -- "$source")" || fail "Cannot resolve source directory: $source"
  while IFS= read -r -d '' link; do
    resolved="$(realpath -e -- "$link")" || fail "Broken symbolic link in source theme: $link"
    case "$resolved" in
      "$base"/*) ;;
      *) fail "Source theme contains a link outside its own directory: $link" ;;
    esac
  done < <(find "$base" -type l -print0)
}

resolve_source_home() {
  local candidate="$SOURCE_HOME"
  if [[ -z "$candidate" ]]; then
    if [[ -n "${SUDO_USER:-}" ]]; then
      candidate="$(getent passwd "$SUDO_USER" | awk -F: 'NR == 1 {print $6}')"
    else
      candidate="${HOME:-}"
    fi
  fi
  [[ -n "$candidate" && -d "$candidate" ]] || fail "Cannot resolve the desktop user's home directory; pass --source-home /home/USER."
  SOURCE_HOME="$(realpath -e -- "$candidate")" || fail "Cannot resolve source home directory: $candidate"
}

check_lightdm() {
  local greeter_bin display_link display_target fragment
  greeter_bin="$(target_path usr/sbin/lightdm-gtk-greeter)"
  [[ -x "$greeter_bin" ]] || {
    greeter_bin="$(target_path usr/lib/lightdm/lightdm-gtk-greeter)"
    [[ -x "$greeter_bin" ]] || fail "lightdm-gtk-greeter is not installed. No packages or display managers are installed by this script."
  }

  if test_mode; then
    [[ -L "$(target_path etc/systemd/system/display-manager.service)" ]] ||
      fail "Test fixture must identify its display-manager.service symlink."
    display_target="$(readlink "$(target_path etc/systemd/system/display-manager.service)")"
    [[ "$display_target" == *lightdm* ]] || fail "Test fixture does not select LightDM."
    return
  fi

  display_link="$(target_path etc/systemd/system/display-manager.service)"
  if [[ -L "$display_link" ]]; then
    display_target="$(readlink "$display_link")"
    [[ "$display_target" == *lightdm* ]] ||
      fail "LightDM is not the selected display manager ($display_target); no greeter settings were changed."
  elif command -v systemctl >/dev/null 2>&1; then
    fragment="$(systemctl show -p FragmentPath --value display-manager.service 2>/dev/null || true)"
    [[ "$fragment" == *lightdm* ]] ||
      fail "Cannot verify LightDM as the selected display manager; no greeter settings were changed."
  else
    fail "Cannot verify that LightDM is the selected display manager; no greeter settings were changed."
  fi
}

source_wallpaper() {
  local jpg="$SOURCE_HOME/.local/share/backgrounds/flash-windows10-default-hero-4k.jpg"
  local svg="$SOURCE_HOME/.local/share/backgrounds/flash-windows10-light-oled-wallpaper.svg"
  if [[ -f "$jpg" && ! -L "$jpg" ]]; then
    printf '%s|%s\n' "$jpg" "$WALLPAPER_JPG_REL"
  elif [[ -f "$svg" && ! -L "$svg" ]]; then
    printf '%s|%s\n' "$svg" "$WALLPAPER_SVG_REL"
  else
    fail "The main Windows 10 profile has not generated a usable wallpaper. Re-run its install command first."
  fi
}

managed_targets() {
  printf '%s\n' \
    "$CONFIG_REL" \
    "$THEME_REL" \
    "$ICON_REL" \
    "$CURSOR_REL" \
    "$WALLPAPER_JPG_REL" \
    "$WALLPAPER_SVG_REL"
}

create_backup() {
  local relative source backup tmp_manifest entry_state
  if [[ -f "$MANIFEST" ]]; then
    [[ -d "$BACKUP_DIR" ]] || fail "The LightDM backup manifest exists but its backup directory is missing: $BACKUP_DIR"
    while IFS='|' read -r entry_state relative; do
      [[ -n "$relative" ]] || continue
      is_managed_relative_path "$relative" || fail "Existing backup manifest contains an unexpected path: $relative"
      case "$entry_state" in
        PRESENT)
          [[ -e "$BACKUP_DIR/$relative" || -L "$BACKUP_DIR/$relative" ]] ||
            fail "A first-run backup item is missing: $BACKUP_DIR/$relative"
          ;;
        ABSENT) ;;
        *) fail "Existing backup manifest is invalid: $entry_state|$relative" ;;
      esac
    done < "$MANIFEST"
    info "Preserving the original LightDM snapshot from the first installation."
    return
  fi
  [[ ! -e "$STATE_DIR" && ! -L "$STATE_DIR" ]] ||
    fail "An incomplete state directory already exists: $STATE_DIR. Inspect it before applying."
  safe_path_chain "$STATE_REL"

  # Validate all destinations before creating a snapshot. The snapshot itself is
  # assembled in a private sibling directory and atomically moved into place.
  while IFS= read -r relative; do
    [[ -n "$relative" ]] || continue
    safe_path_chain "$relative"
  done < <(managed_targets)

  install -d -m 0755 "$(dirname "$STATE_DIR")"
  BACKUP_STAGE="$(mktemp -d "$(dirname "$STATE_DIR")/.flash-windows10-lightdm-greeter.XXXXXX")"
  chmod 0700 "$BACKUP_STAGE"
  tmp_manifest="$BACKUP_STAGE/manifest.tmp"
  : > "$tmp_manifest"
  chmod 0600 "$tmp_manifest"

  while IFS= read -r relative; do
    [[ -n "$relative" ]] || continue
    source="$(target_path "$relative")"
    backup="$BACKUP_STAGE/original/$relative"
    if [[ -e "$source" || -L "$source" ]]; then
      install -d -m 0700 "$(dirname "$backup")"
      cp -a -- "$source" "$backup"
      printf 'PRESENT|%s\n' "$relative" >> "$tmp_manifest"
    else
      printf 'ABSENT|%s\n' "$relative" >> "$tmp_manifest"
    fi
  done < <(managed_targets)

  mv -- "$tmp_manifest" "$BACKUP_STAGE/manifest"
  chmod 0600 "$BACKUP_STAGE/manifest"
  mv -- "$BACKUP_STAGE" "$STATE_DIR"
  BACKUP_STAGE=""
  info "Saved the original LightDM configuration and asset paths in $STATE_DIR."
}

is_managed_relative_path() {
  case "$1" in
    "$CONFIG_REL"|"$THEME_REL"|"$ICON_REL"|"$CURSOR_REL"|"$WALLPAPER_JPG_REL"|"$WALLPAPER_SVG_REL") return 0 ;;
    *) return 1 ;;
  esac
}

restore_saved_state() {
  [[ -f "$MANIFEST" ]] || fail "No FLASH LightDM backup was found; nothing was restored."
  local state relative target backup
  while IFS='|' read -r state relative; do
    [[ -n "$relative" ]] || continue
    is_managed_relative_path "$relative" || fail "Backup manifest contains an unexpected path: $relative"
    safe_path_chain "$relative"
    target="$(target_path "$relative")"
    case "$state" in
      PRESENT)
        backup="$BACKUP_DIR/$relative"
        [[ -e "$backup" || -L "$backup" ]] || fail "A required original backup is missing: $backup"
        install -d -m 0755 "$(dirname "$target")"
        rm -rf -- "$target"
        cp -a -- "$backup" "$target"
        ;;
      ABSENT)
        rm -rf -- "$target"
        ;;
      *)
        fail "Invalid LightDM backup manifest entry: $state|$relative"
        ;;
    esac
  done < "$MANIFEST"
  rm -rf -- "$STATE_DIR"
  info "Original LightDM configuration and asset paths restored."
  info "The restored greeter settings take effect the next time the login screen is started."
}

copy_tree_for_greeter() {
  local source="$1" relative="$2" destination
  assert_safe_source_tree "$source"
  safe_path_chain "$relative"
  destination="$(target_path "$relative")"
  install -d -m 0755 "$(dirname "$destination")"
  rm -rf -- "$destination"
  cp -aL -- "$source" "$destination"
  find "$destination" -type d -exec chmod 0755 {} +
  find "$destination" -type f -exec chmod 0644 {} +
}

copy_file_for_greeter() {
  local source="$1" relative="$2" destination
  [[ -f "$source" && ! -L "$source" ]] || fail "Wallpaper source is not a regular file: $source"
  safe_path_chain "$relative"
  destination="$(target_path "$relative")"
  install -D -m 0644 -- "$source" "$destination"
}

choose_system_font() {
  local candidate result family font_file
  if test_mode || ! command -v fc-match >/dev/null 2>&1; then
    printf '%s\n' "Sans 10"
    return
  fi
  for candidate in "Segoe UI" "Inter" "Noto Sans" "DejaVu Sans" "Liberation Sans"; do
    result="$(fc-match -f '%{family[0]}|%{file}' "$candidate" 2>/dev/null | head -n 1 || true)"
    family="${result%%|*}"
    font_file="${result#*|}"
    case "$font_file" in
      /usr/share/fonts/*|/usr/local/share/fonts/*) ;;
      *) continue ;;
    esac
    [[ "${family,,}" == "${candidate,,}" ]] || continue
    printf '%s 10\n' "$candidate"
    return
  done
  printf '%s\n' "Sans 10"
}

write_greeter_config() {
  local config background font
  config="$(target_path "$CONFIG_REL")"
  background="$1"
  font="$(choose_system_font)"
  install -d -m 0755 "$(dirname "$config")"
  if [[ -e "$config" || -L "$config" ]]; then
    [[ -f "$config" && ! -L "$config" ]] || fail "The LightDM greeter config is not a regular file: $config"
  else
    : > "$config"
    chmod 0644 "$config"
  fi

  python3 - "$config" "$background" "$font" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
background = sys.argv[2]
font = sys.argv[3]
updates = {
    "theme-name": "FLASH-Windows10-Light-OLED",
    "icon-theme-name": "FLASH-Windows10-Light",
    "cursor-theme-name": "FLASH-Windows10-Cursors",
    "cursor-theme-size": "24",
    "background": background,
    "user-background": "false",
    "font-name": font,
    "xft-antialias": "true",
    "xft-hintstyle": "slight",
    "xft-rgba": "rgb",
}
text = path.read_text(encoding="utf-8")
newline = "\r\n" if "\r\n" in text else "\n"
lines = text.splitlines(keepends=True)
out = []
section = None
greeter_seen = False
greeter_sections = 0
written = set()

def append_missing():
    for key, value in updates.items():
        if key not in written:
            out.append(f"{key} = {value}{newline}")
            written.add(key)

for line in lines:
    raw = line.rstrip("\r\n")
    header = re.match(r"^\s*\[([^\]]+)\]\s*(?:[;#].*)?$", raw)
    if header:
        if section == "greeter":
            append_missing()
        section = header.group(1).strip().lower()
        if section == "greeter":
            greeter_sections += 1
            if greeter_sections > 1:
                raise SystemExit("LightDM config has multiple [greeter] sections; refusing an ambiguous edit.")
            greeter_seen = True
        out.append(line)
        continue

    if section == "greeter":
        assignment = re.match(r"^(\s*)([A-Za-z0-9_-]+)\s*=", raw)
        if assignment:
            key = assignment.group(2).lower()
            if key in updates:
                if key not in written:
                    out.append(f"{assignment.group(1)}{key} = {updates[key]}{newline}")
                    written.add(key)
                continue
    out.append(line)

if section == "greeter":
    append_missing()

if not greeter_seen:
    if out and not out[-1].endswith(("\n", "\r")):
        out[-1] += newline
    if out and out[-1].strip():
        out.append(newline)
    out.append("[greeter]" + newline)
    append_missing()

path.write_text("".join(out), encoding="utf-8")
PY
}

install_profile() {
  local wallpaper_record wallpaper_source wallpaper_relative wallpaper_destination
  require_privilege
  resolve_source_home
  check_lightdm

  copy_source_theme="$SOURCE_HOME/.themes/FLASH-Windows10-Light-OLED"
  copy_source_icons="$SOURCE_HOME/.local/share/icons/FLASH-Windows10-Light"
  copy_source_cursors="$SOURCE_HOME/.local/share/icons/FLASH-Windows10-Cursors"
  [[ -d "$copy_source_theme" ]] || fail "The generated Windows 10 GTK theme is missing: $copy_source_theme. Run the main profile first."
  [[ -d "$copy_source_icons" ]] || fail "The generated Windows 10 icon theme is missing: $copy_source_icons. Run the main profile first."
  [[ -d "$copy_source_cursors" ]] || fail "The generated Windows 10 cursor theme is missing: $copy_source_cursors. Run the main profile first."

  wallpaper_record="$(source_wallpaper)"
  wallpaper_source="${wallpaper_record%%|*}"
  wallpaper_relative="${wallpaper_record#*|}"
  wallpaper_destination="$(target_path "$wallpaper_relative")"

  create_backup
  INSTALL_IN_PROGRESS=1
  copy_tree_for_greeter "$copy_source_theme" "$THEME_REL"
  copy_tree_for_greeter "$copy_source_icons" "$ICON_REL"
  copy_tree_for_greeter "$copy_source_cursors" "$CURSOR_REL"
  if [[ "$wallpaper_relative" == "$WALLPAPER_JPG_REL" ]]; then
    safe_path_chain "$WALLPAPER_SVG_REL"
    rm -f -- "$(target_path "$WALLPAPER_SVG_REL")"
  else
    safe_path_chain "$WALLPAPER_JPG_REL"
    rm -f -- "$(target_path "$WALLPAPER_JPG_REL")"
  fi
  copy_file_for_greeter "$wallpaper_source" "$wallpaper_relative"
  write_greeter_config "$wallpaper_destination"

  if ! test_mode && command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$(target_path "$ICON_REL")" >/dev/null 2>&1 ||
      warn "The icon theme was copied; GTK could not refresh its optional icon cache."
    gtk-update-icon-cache -f -t "$(target_path "$CURSOR_REL")" >/dev/null 2>&1 ||
      warn "The cursor theme was copied; GTK could not refresh its optional icon cache."
  fi

  INSTALL_IN_PROGRESS=0
  info "Windows 10 LightDM GTK greeter appearance installed."
  info "Theme, icons, cursor and wallpaper are staged under /usr/local/share for the lightdm account."
  info "Only LightDM GTK greeter appearance keys were changed; authentication and display-manager selection are untouched."
  info "No LightDM restart was requested. The login screen picks up the changes on its next start."
}

on_exit() {
  local result=$?
  trap - EXIT
  if [[ -n "$BACKUP_STAGE" && -d "$BACKUP_STAGE" ]]; then
    rm -rf -- "$BACKUP_STAGE"
  fi
  if (( result != 0 && INSTALL_IN_PROGRESS == 1 )) && [[ -f "$MANIFEST" ]]; then
    warn "Install failed; restoring the saved first-run LightDM state."
    restore_saved_state || warn "Automatic rollback did not finish. Run this script with 'restore' to retry."
  fi
  exit "$result"
}
trap on_exit EXIT

status() {
  local config theme icons cursors wallpaper backup_status
  config="$(target_path "$CONFIG_REL")"
  theme="$(target_path "$THEME_REL")"
  icons="$(target_path "$ICON_REL")"
  cursors="$(target_path "$CURSOR_REL")"
  wallpaper=""
  [[ -f "$(target_path "$WALLPAPER_JPG_REL")" ]] && wallpaper="$(target_path "$WALLPAPER_JPG_REL")"
  [[ -n "$wallpaper" || ! -f "$(target_path "$WALLPAPER_SVG_REL")" ]] || wallpaper="$(target_path "$WALLPAPER_SVG_REL")"
  if [[ -f "$MANIFEST" ]]; then
    backup_status="present"
  elif (( EUID == 0 )); then
    backup_status="absent"
  else
    backup_status="inaccessible (run status with sudo)"
  fi
  printf 'FLASH Windows 10 LightDM GTK greeter\n'
  printf '  LightDM config: %s\n' "$([[ -f "$config" ]] && echo present || echo missing)"
  printf '  GTK theme: %s\n' "$([[ -d "$theme" ]] && echo present || echo missing)"
  printf '  Icon theme: %s\n' "$([[ -d "$icons" ]] && echo present || echo missing)"
  printf '  Cursor theme: %s\n' "$([[ -d "$cursors" ]] && echo present || echo missing)"
  printf '  Wallpaper: %s\n' "${wallpaper:-missing}"
  printf '  First-run backup: %s\n' "$backup_status"
}

main() {
  local command="${1:-install}"
  if (($#)); then shift; fi
  case "$command" in
    help|-h|--help)
      usage
      ;;
    status)
      (($# == 0)) || fail "status does not accept additional arguments."
      status
      ;;
    restore|uninstall)
      (($# == 0)) || fail "restore does not accept additional arguments."
      require_privilege
      restore_saved_state
      ;;
    install|apply)
      while (($#)); do
        case "$1" in
          --source-home)
            (($# >= 2)) || fail "--source-home needs a path."
            SOURCE_HOME="$2"
            shift 2
            ;;
          *)
            fail "Unknown install option: $1. Run with --help."
            ;;
        esac
      done
      install_profile
      ;;
    *)
      usage
      fail "Unknown command: $command"
      ;;
  esac
}

main "$@"
