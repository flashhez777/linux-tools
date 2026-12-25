#!/usr/bin/env bash
# FLASH_WINDOWS10_XFCE_INSTALLER_V1
# One-command installer for the FLASH Windows 10 Xfce desktop profile.
set -Eeuo pipefail

readonly API_PROFILE_URL="https://api.github.com/repos/flashhez777/linux-tools/contents/flash-windows10-light-oled-legacy.sh?ref=main"
readonly RAW_PROFILE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-windows10-light-oled-legacy.sh"
readonly PROFILE_MARKER="# FLASH_OLED_DARK_MODE_KALI_V1"
PROFILE_PATH="${HOME}/.local/bin/flash-oled-dark-mode-kali.sh"
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }


github_auth_token() {
  local token="${GH_TOKEN:-${GITHUB_TOKEN:-}}"
  if [[ -z "$token" ]] && command -v gh >/dev/null 2>&1; then
    token="$(gh auth token 2>/dev/null || true)"
  fi
  printf '%s' "$token"
}

download_private_profile() {
  local destination="$1" token
  token="$(github_auth_token)"

  # Use the authenticated Contents API for private repository access when a
  # token is available. If this repository is public, raw GitHub is sufficient
  # and keeps the one-command installer independent of the gh CLI.
  if [[ -n "$token" ]]; then
    if command -v curl >/dev/null 2>&1; then
      if curl --fail --location --silent --show-error --retry 3 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        -H "Authorization: Bearer $token" \
        -H 'Accept: application/vnd.github.raw+json' \
        -H 'X-GitHub-Api-Version: 2022-11-28' \
        "$API_PROFILE_URL" -o "$destination"; then
        return 0
      fi
    elif command -v wget >/dev/null 2>&1; then
      if wget --https-only --tries=3 --timeout=45 \
        --header="Authorization: Bearer $token" \
        --header='Accept: application/vnd.github.raw+json' \
        -O "$destination" "$API_PROFILE_URL"; then
        return 0
      fi
    fi
    rm -f -- "$destination"
  fi

  if command -v curl >/dev/null 2>&1; then
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$RAW_PROFILE_URL" -o "$destination"
  elif command -v wget >/dev/null 2>&1; then
    wget --https-only --tries=3 --timeout=45 -O "$destination" "$RAW_PROFILE_URL"
  else
    warn "curl or wget is unavailable; cannot download the Windows 10 profile."
    return 1
  fi
}

cleanup() {
  [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"
}
trap cleanup EXIT

usage() {
  cat <<'HELP'
FLASH WINDOWS 10 XFCE — AUTOMATED INSTALLER

Usage:
  For a private repository (GitHub CLI):
  gh auth login --hostname github.com --git-protocol https --web
  gh api -H 'Accept: application/vnd.github.raw+json' \
    'repos/flashhez777/linux-tools/contents/install-flash-windows10-xfce-legacy.sh?ref=main' | bash

Usage (with an exported GH_TOKEN that has Contents: read access):
  curl -fsSL -H "Authorization: Bearer $GH_TOKEN" \
    -H 'Accept: application/vnd.github.raw+json' \
    'https://api.github.com/repos/flashhez777/linux-tools/contents/install-flash-windows10-xfce-legacy.sh?ref=main' | bash

Saved-file usage:
  bash install-flash-windows10-xfce-legacy.sh [--skip-dependencies]

GitHub access:
  Public repository: no GitHub credentials are required.
  Private repository: authenticate with 'gh auth login' or export
  GH_TOKEN/GITHUB_TOKEN with Contents: read permission.

What it does:
  1. Checks that this is a Debian/Kali-family system running an Xfce session.
  2. Installs only missing prerequisites through apt (never upgrades the system).
  3. Downloads and validates the latest FLASH Windows 10 desktop profile.
  4. Installs the profile under ~/.local/bin and applies it persistently in balanced motion mode.
  5. Installs the dedicated Tint2 taskbar and FLASH Start menu with search,
     pinned tiles, All apps, Task View, running windows, tray and clock.

Windows 10 shell:
  Tint2 replaces the visible Xfce panel with a bottom 40px taskbar:
  FLASH Start menu, Search, Task View, pinned applications, running windows,
  notification area and clock. The custom Start menu shows pinned tiles and the
  installed application catalogue. Existing Xfce panel plug-ins/order and
  geometry remain backed up for explicit rollback. This PC and Recycle Bin
  replace the Linux-named desktop labels; Kali Undercover's appearance toggle
  is hidden through a reversible per-user menu override.

Options:
  --skip-dependencies  Do not use apt/sudo; fail when a prerequisite is missing.
  -h, --help           Show this help.
HELP
}

require_user_and_xfce() {
  (( EUID != 0 )) || fail "Run as your normal desktop user, never with sudo or as root."
  [[ -n "${HOME:-}" && "$HOME" != "/" ]] || fail "HOME is missing or unsafe."
  [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
  [[ "$(uname -s)" == "Linux" ]] || fail "This installer supports Kali/Linux only."

  # shellcheck disable=SC1091
  . /etc/os-release
  case " ${ID:-} ${ID_LIKE:-} " in
    *kali*|*debian*|*ubuntu*|*linuxmint*) ;;
    *) fail "Unsupported distribution: ${PRETTY_NAME:-unknown}. Kali, Debian, Ubuntu and Linux Mint are supported." ;;
  esac

  local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
  if [[ "$desktop" != *XFCE* && "$desktop" != *xfce* ]] &&
     ! pgrep -x xfce4-panel >/dev/null 2>&1; then
    fail "No active Xfce desktop session detected. Log in to Kali Xfce and run this installer from that desktop."
  fi
}

package_installed() {
  local package="$1"
  command -v dpkg-query >/dev/null 2>&1 || return 1
  [[ "$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)" == "installed" ]]
}

install_missing_packages() {
  (($# > 0)) || return 0
  local package
  log "Installing missing prerequisites: $*"
  command -v apt-get >/dev/null 2>&1 || fail "apt-get is unavailable; cannot install: $*"
  command -v sudo >/dev/null 2>&1 || fail "sudo is required only to install missing packages."
  sudo -v || fail "Administrator authentication was not granted."
  sudo apt-get update || fail "apt package index refresh failed."
  sudo apt-get install -y --no-install-recommends "$@" ||
    fail "Could not install required packages: $*"
}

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

ensure_dependencies() {
  local skip="$1"
  local -a missing=()
  command -v xfconf-query >/dev/null 2>&1 || missing+=(xfconf)
  command -v xfce4-panel >/dev/null 2>&1 || missing+=(xfce4-panel)
  command -v gtk-update-icon-cache >/dev/null 2>&1 || missing+=(libgtk-3-bin)
  for package in \
    xfce4-terminal mousepad \
    python3 python3-gi gir1.2-gtk-3.0 python3-psutil xdg-utils \
    python3-gst-1.0 gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 \
    gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly gstreamer1.0-libav gstreamer1.0-gtk3 \
    build-essential pkg-config libgtk-3-dev libcanberra-dev libcanberra0 \
    libcanberra-gtk3-module libcanberra-pulse \
    gnome-session-canberra sound-theme-freedesktop \
    xfce4-screenshooter xfce4-clipman tint2 wmctrl exo-utils; do
    package_installed "$package" || missing+=("$package")
  done
  if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
    missing+=(curl)
  fi

  if (("${#missing[@]}" > 0)); then
    [[ "$skip" == false ]] || fail "Missing prerequisites: ${missing[*]}. Re-run without --skip-dependencies."
    install_missing_packages "${missing[@]}"
  fi

  for command_name in xfconf-query xfce4-panel xfce4-terminal mousepad tint2 wmctrl exo-open; do
    command -v "$command_name" >/dev/null 2>&1 ||
      fail "Required command is still missing after dependency installation: $command_name"
  done

  # FLASH supplies its own Windows 10 Start menu. An existing Whisker menu
  # plug-in is kept untouched for rollback; it is not required by the taskbar.
}

download_profile() {
  TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-windows10-xfce.XXXXXX")" ||
    fail "Could not create a temporary download directory."
  local downloaded="$TMP_DIR/flash-windows10-light-oled-legacy.sh"

  download_private_profile "$downloaded" ||
    fail "Download failed: Windows 10 desktop profile. Check network access; if the repository is private, authenticate with 'gh auth login' or GH_TOKEN/GITHUB_TOKEN with Contents: read permission."

  [[ -s "$downloaded" ]] || fail "Downloaded profile is empty."
  grep -Fqx -- "$PROFILE_MARKER" "$downloaded" ||
    fail "Downloaded file does not have the expected FLASH profile identity."
  grep -Fq 'xfce_menu_plugins() {' "$downloaded" ||
    fail "Downloaded profile is missing Xfce menu detection."
  grep -Fq 'apply_xfce_windows10_taskbar() {' "$downloaded" ||
    fail "Downloaded profile is missing Xfce shell integration."
  grep -Fq 'write_windows10_tint2_taskbar() {' "$downloaded" ||
    fail "Downloaded profile is missing the dedicated Windows 10 Tint2 taskbar."
  grep -Fq 'panel_position = bottom center horizontal' "$downloaded" ||
    fail "Downloaded profile is missing the bottom taskbar position."
  grep -Fq 'panel_size = 100% 40' "$downloaded" ||
    fail "Downloaded profile is missing the full-width 40px taskbar."
  grep -Fq 'Exec=flash-start-menu' "$downloaded" ||
    fail "Downloaded profile is missing the custom FLASH Start launcher."
  grep -Fq 'Exec=flash-start-menu --search' "$downloaded" ||
    fail "Downloaded profile is missing the custom Start search action."
  grep -Fq 'write_windows10_desktop_identity() {' "$downloaded" ||
    fail "Downloaded profile is missing the Windows desktop identity shortcuts."
  grep -Fqx 'WINDOWS10_THEME_VERSION=4' "$downloaded" ||
    fail "Downloaded profile is not the current Windows 10 theme release (v4)."
  grep -Fq 'write_xfce_terminal() {' "$downloaded" ||
    fail "Downloaded profile is missing Windows Terminal configuration."
  grep -Fq 'write_mousepad_colorscheme() {' "$downloaded" ||
    fail "Downloaded profile is missing Windows 10 Mousepad configuration."
  grep -Fq 'flash_dwm.py|FLASH_WINDOWS10_DWM_CONTROL_V1' "$downloaded" ||
    fail "Downloaded profile is missing the Xfwm4/DWM control panel."
  bash -n "$downloaded" || fail "Downloaded profile failed Bash syntax validation."
}

install_profile_file() {
  local downloaded="$1"
  [[ ! -L "$PROFILE_PATH" ]] || fail "Refusing to overwrite a symbolic-link profile path: $PROFILE_PATH"
  if [[ -e "$PROFILE_PATH" ]] && ! grep -Fqx -- "$PROFILE_MARKER" "$PROFILE_PATH"; then
    fail "Refusing to replace a non-FLASH file: $PROFILE_PATH"
  fi

  install -d -m 0755 "$(dirname "$PROFILE_PATH")"
  local staged="$PROFILE_PATH.flash-new.$$"
  [[ ! -e "$staged" && ! -L "$staged" ]] || fail "Temporary destination already exists: $staged"
  install -m 0755 "$downloaded" "$staged" || fail "Could not stage the Windows 10 profile."
  mv -f -- "$staged" "$PROFILE_PATH" || fail "Could not atomically install the Windows 10 profile."
  log "Installed profile: $PROFILE_PATH"
}

verify_start_menu() {
  local start_entry="$HOME/.local/share/applications/flash-windows10-start.desktop"
  local tint2_config="$HOME/.config/tint2/flash-windows10.tint2rc"
  local taskbar_wrapper="$HOME/.local/bin/flash-windows10-taskbar"
  local start_wrapper="$HOME/.local/bin/flash-start-menu"
  local taskbar_pid_file="${XDG_RUNTIME_DIR:-$HOME/.local/state/flash-oled-dark-mode}/flash-windows10-tint2.pid"
  local taskbar_pid="" taskbar_cmdline=""
  [[ -f "$start_entry" && ! -L "$start_entry" ]] ||
    fail "The custom FLASH Start desktop entry was not installed."
  grep -Fqx 'Exec=flash-start-menu' "$start_entry" ||
    fail "The custom FLASH Start entry is not wired to its launcher."
  [[ -r "$tint2_config" && ! -L "$tint2_config" ]] ||
    fail "The Windows 10 Tint2 taskbar configuration is missing."
  grep -Fqx '# FLASH_WINDOWS10_TINT2_V1' "$tint2_config" ||
    fail "The Tint2 taskbar configuration does not have the FLASH identity marker."
  grep -Fq 'launcher_item_app = ~/.local/share/applications/flash-windows10-start.desktop' "$tint2_config" ||
    fail "The Tint2 taskbar is missing its Start launcher."
  [[ -x "$taskbar_wrapper" && ! -L "$taskbar_wrapper" ]] ||
    fail "The Windows 10 taskbar session launcher is missing."
  grep -Fq 'FLASH_WINDOWS10_TINT2_SESSION_V1' "$taskbar_wrapper" ||
    fail "The Windows 10 taskbar session launcher identity is invalid."
  [[ -x "$start_wrapper" && ! -L "$start_wrapper" ]] ||
    fail "The FLASH Start menu launcher is missing."
  [[ -f "$HOME/.local/lib/flash-windows10/apps/flash_windows10_start.py" ]] ||
    fail "The FLASH Start menu application source is missing."
  grep -Fq 'FLASH_WINDOWS10_START_MENU_V1' "$HOME/.local/lib/flash-windows10/apps/flash_windows10_start.py" ||
    fail "The FLASH Start menu application identity is invalid."
  [[ -r "$taskbar_pid_file" && ! -L "$taskbar_pid_file" ]] ||
    fail "Tint2 did not publish its taskbar PID; the original Xfce panel has not been replaced."
  read -r taskbar_pid < "$taskbar_pid_file" || true
  [[ "$taskbar_pid" =~ ^[0-9]+$ && -r "/proc/$taskbar_pid/cmdline" ]] ||
    fail "The Windows 10 Tint2 taskbar process is not running."
  taskbar_cmdline="$(tr '\0' ' ' < "/proc/$taskbar_pid/cmdline" 2>/dev/null || true)"
  [[ "$taskbar_cmdline" == *"$tint2_config"* ]] ||
    fail "The recorded Tint2 process does not own the FLASH taskbar configuration."
  log "Windows 10 Tint2 taskbar process and custom FLASH Start menu verified."
}

verify_desktop_extras() {
  local terminal_config="$HOME/.config/xfce4/terminal/terminalrc"
  local mousepad_scheme="$HOME/.local/share/gtksourceview-3.0/styles/flash-windows10-light-oled.xml"
  local dwm_app="$HOME/.local/lib/flash-windows10/apps/flash_dwm.py"
  local dwm_launcher="$HOME/.local/bin/flash-dwm"

  [[ -f "$terminal_config" && ! -L "$terminal_config" ]] ||
    fail "The Windows 10 Terminal configuration is missing."
  grep -Fqx 'ColorBackground=#FFFFFF' "$terminal_config" ||
    fail "Xfce Terminal is missing the Windows 10 white console background."
  grep -Fqx 'MiscCursorShape=TERMINAL_CURSOR_SHAPE_IBEAM' "$terminal_config" ||
    fail "Xfce Terminal is missing the Windows-style I-beam caret."
  grep -Fqx 'TitleInitial=Command Prompt' "$terminal_config" ||
    fail "Xfce Terminal is missing the Command Prompt title profile."

  [[ -f "$mousepad_scheme" && ! -L "$mousepad_scheme" ]] ||
    fail "The Windows 10 Mousepad color scheme is missing."
  grep -Fq 'id="flash-windows10-light-oled"' "$mousepad_scheme" ||
    fail "The Mousepad color scheme does not have the expected FLASH identity."
  grep -Fq 'value="#FFFFFF"' "$mousepad_scheme" ||
    fail "The Mousepad color scheme is missing its white editor canvas."

  [[ -f "$dwm_app" && ! -L "$dwm_app" ]] ||
    fail "The FLASH Xfwm4/DWM control-panel source is missing."
  grep -Fq 'FLASH_WINDOWS10_DWM_CONTROL_V1' "$dwm_app" ||
    fail "The FLASH Xfwm4/DWM control-panel identity is invalid."
  [[ -x "$dwm_launcher" && ! -L "$dwm_launcher" ]] ||
    fail "The flash-dwm control-panel launcher is missing."
  grep -Fq 'flash_dwm.py' "$dwm_launcher" ||
    fail "The flash-dwm launcher is not connected to its application."

  log "Windows 10 Terminal, Mousepad and Xfwm4 controls verified."
}

main() {
  local skip_dependencies=false
  while (($#)); do
    case "$1" in
      --skip-dependencies) skip_dependencies=true ;;
      -h|--help|help) usage; return 0 ;;
      *) fail "Unknown option: $1. Run with --help." ;;
    esac
    shift
  done

  require_user_and_xfce
  ensure_dependencies "$skip_dependencies"
  download_profile
  install_profile_file "$TMP_DIR/flash-windows10-light-oled-legacy.sh"

  log "Applying and enabling the persistent Windows 10 Xfce profile."
  "$PROFILE_PATH" install --desktop xfce --motion balanced
  verify_start_menu
  verify_desktop_extras
  log "Windows 10 Xfce profile installation finished."
  log "Status: $PROFILE_PATH status"
  log "Restore: $PROFILE_PATH restore"
}

# This installer is designed to work both as a saved file and through curl | bash.
main "$@"
