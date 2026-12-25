#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_OLED_INSTALLER_V1
# One-command, reversible installer for the native Kali OLED appearance profile.
set -Eeuo pipefail

readonly PROFILE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-oled-dark-mode-kali.sh"
readonly LEGACY_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-windows10-light-oled-legacy.sh"
readonly PROFILE_MARKER="# FLASH_OLED_DARK_MODE_KALI_V2"
STATE_HOME="$(printenv XDG_STATE_HOME 2>/dev/null || printf "%s" "$HOME/.local/state")"
readonly LEGACY_STATE="$STATE_HOME/flash-oled-dark-mode/manifest"
readonly PROFILE_PATH="$HOME/.local/bin/flash-oled-dark-mode-kali.sh"

DESKTOP="auto"
MOTION="balanced"
WALLPAPER="oled"
SKIP_DEPENDENCIES=false
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

cleanup() {
  [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"
}
trap cleanup EXIT

usage() {
  cat <<'HELP'
FLASH ARCH × KALI × MINT — OLED DARK MODE INSTALLER

Run:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-arch-kali-mint.sh | bash

Options when saved locally:
  bash install-flash-arch-kali-mint.sh [--desktop auto|xfce|cinnamon|plasma|gnome|mate]
                                      [--motion full|balanced|reduced]
                                      [--wallpaper oled|keep]
                                      [--skip-dependencies]

What it does:
  1. Detects Kali/Debian-family Linux and the active desktop.
  2. Installs only missing optional Xfce, terminal, editor, icon and font packages.
  3. Downloads and validates the current FLASH Kali OLED profile.
  4. Safely restores the previous FLASH Windows 10 profile first when its backup exists.
  5. Installs the new profile and applies balanced Arch × Kali × Mint OLED styling.
  6. Verifies GTK, Terminal, Mousepad, OLED wallpaper and Xfwm4 outputs.

The new profile uses pitch-black application canvases, graphite elevated surfaces,
Kali-blue identity, Arch-cyan focus and Mint-green state accents. Kali panels,
menus, launchers, tool categories, applications and desktop layout remain native.

Run as your normal desktop user, never with sudo. Administrator authentication is
requested only when apt must install missing packages. The installer does not run
apt upgrade, dist-upgrade, autoremove or any system cleanup.
HELP
}

require_user_and_os() {
  (( EUID != 0 )) || fail "Run as your normal desktop user, never with sudo."
  [[ -n "$HOME" && "$HOME" != "/" ]] || fail "HOME is missing or unsafe."
  [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
  [[ "$(uname -s)" == Linux ]] || fail "This installer supports Linux only."
  # shellcheck disable=SC1091
  . /etc/os-release
  case " $ID $ID_LIKE " in
    *kali*|*debian*|*ubuntu*|*linuxmint*) ;;
    *) fail "Unsupported distribution: $PRETTY_NAME. Kali/Debian-family systems are supported." ;;
  esac
}

detect_desktop() {
  local current
  current="$(printenv XDG_CURRENT_DESKTOP 2>/dev/null || true) $(printenv XDG_SESSION_DESKTOP 2>/dev/null || true) $(printenv DESKTOP_SESSION 2>/dev/null || true)"
  if [[ "$DESKTOP" == auto ]]; then
    case "$current" in
      *XFCE*|*xfce*) DESKTOP=xfce ;;
      *Cinnamon*|*cinnamon*) DESKTOP=cinnamon ;;
      *KDE*|*PLASMA*|*plasma*) DESKTOP=plasma ;;
      *GNOME*|*gnome*) DESKTOP=gnome ;;
      *MATE*|*mate*) DESKTOP=mate ;;
      *) if command -v xfconf-query >/dev/null 2>&1; then DESKTOP=xfce
         elif command -v kwriteconfig6 >/dev/null 2>&1 || command -v kwriteconfig5 >/dev/null 2>&1; then DESKTOP=plasma
         elif command -v gsettings >/dev/null 2>&1; then DESKTOP=gnome
         else fail "Could not detect a desktop session. Pass --desktop explicitly."; fi ;;
    esac
  fi
  case "$DESKTOP" in xfce|cinnamon|plasma|gnome|mate) ;; *) fail "Unsupported desktop '$DESKTOP'." ;; esac
}

package_installed() {
  command -v dpkg-query >/dev/null 2>&1 || return 1
  [[ "$(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null || true)" == installed ]]
}

ensure_dependencies() {
  local package
  local -a missing=()
  command -v curl >/dev/null 2>&1 || missing+=(curl)
  if [[ "$DESKTOP" == xfce ]]; then
    command -v xfconf-query >/dev/null 2>&1 || missing+=(xfconf)
    command -v xfce4-terminal >/dev/null 2>&1 || missing+=(xfce4-terminal)
    command -v mousepad >/dev/null 2>&1 || missing+=(mousepad)
  fi
  if [[ ! -d /usr/share/icons/Flat-Remix-Blue-Dark && ! -d /usr/share/icons/Papirus-Dark ]]; then
    package_installed papirus-icon-theme || missing+=(papirus-icon-theme)
  fi
  if command -v fc-list >/dev/null 2>&1; then
    fc-list : family 2>/dev/null | grep -qi '^Inter$' || package_installed fonts-inter || missing+=(fonts-inter)
    fc-list : family 2>/dev/null | grep -qi 'JetBrains Mono' || package_installed fonts-jetbrains-mono || missing+=(fonts-jetbrains-mono)
  else
    package_installed fonts-inter || missing+=(fonts-inter)
    package_installed fonts-jetbrains-mono || missing+=(fonts-jetbrains-mono)
  fi

  local -a unique=()
  local seen candidate prior
  for candidate in "${missing[@]}"; do
    seen=false
    for prior in "${unique[@]}"; do [[ "$prior" == "$candidate" ]] && seen=true; done
    [[ "$seen" == true ]] || unique+=("$candidate")
  done

  if ((${#unique[@]})); then
    [[ "$SKIP_DEPENDENCIES" == false ]] || fail "Missing packages: ${unique[*]}. Re-run without --skip-dependencies."
    command -v apt-get >/dev/null 2>&1 || fail "apt-get is unavailable; cannot install: ${unique[*]}"
    command -v sudo >/dev/null 2>&1 || fail "sudo is required only for installing missing packages."
    log "Installing missing packages only: ${unique[*]}"
    sudo -v || fail "Administrator authentication was not granted."
    sudo apt-get update || fail "apt package-index refresh failed."
    sudo apt-get install -y --no-install-recommends "${unique[@]}" ||
      fail "Could not install required packages: ${unique[*]}"
  else
    log "Required optional packages are already present; skipping apt."
  fi
}

download_profile() {
  TMP_DIR="$(mktemp -d /tmp/flash-kali-oled.XXXXXX)" || fail "Could not create temporary download directory."
  PROFILE_DOWNLOAD="$TMP_DIR/flash-oled-dark-mode-kali.sh"
  LEGACY_DOWNLOAD="$TMP_DIR/flash-windows10-light-oled-legacy.sh"

  curl --fail --location --silent --show-error --retry 3 \
    --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
    "$PROFILE_URL" -o "$PROFILE_DOWNLOAD" ||
    fail "Could not download the current FLASH Kali OLED profile."
  [[ -s "$PROFILE_DOWNLOAD" ]] || fail "Downloaded profile is empty."
  grep -Fqx -- "$PROFILE_MARKER" "$PROFILE_DOWNLOAD" ||
    fail "Downloaded file is not the expected FLASH Kali OLED v2 profile."
  for required in "gtk3_css()" "gtk4_css()" "write_terminal_profile()" "write_mousepad_profile()" "apply_xfce_desktop()"; do
    grep -Fq "$required" "$PROFILE_DOWNLOAD" || fail "Downloaded profile is missing required feature: $required"
  done
  bash -n "$PROFILE_DOWNLOAD" || fail "Downloaded Kali OLED profile failed Bash syntax validation."

  if [[ -f "$LEGACY_STATE" ]]; then
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$LEGACY_URL" -o "$LEGACY_DOWNLOAD" ||
      fail "Could not fetch the compatibility restore profile for the existing Windows desktop snapshot."
    grep -Fqx '# FLASH_OLED_DARK_MODE_KALI_V1' "$LEGACY_DOWNLOAD" ||
      fail "Archived Windows restore helper failed its identity check."
    bash -n "$LEGACY_DOWNLOAD" || fail "Archived restore helper failed Bash syntax validation."
  fi
}

migrate_legacy_windows_profile() {
  [[ -f "$LEGACY_STATE" ]] || return 0
  log "Previous FLASH Windows desktop snapshot found; restoring it before Kali OLED migration."
  bash "$LEGACY_DOWNLOAD" restore ||
    fail "Legacy profile restore did not finish cleanly; the new profile has not been applied."
  [[ ! -f "$LEGACY_STATE" ]] ||
    fail "Legacy profile restore did not finish cleanly; backup state remains at ${HOME}/.local/state/flash-oled-dark-mode. Resolve it before applying the new profile."
  log "Previous Windows profile restored; Kali desktop shell layout is back under native Xfce control."
}

install_profile_file() {
  [[ ! -L "$PROFILE_PATH" ]] || fail "Refusing to overwrite symbolic-link profile path: $PROFILE_PATH"
  if [[ -e "$PROFILE_PATH" ]] &&
     ! grep -Fqx "$PROFILE_MARKER" "$PROFILE_PATH" &&
     ! grep -Fqx '# FLASH_OLED_DARK_MODE_KALI_V1' "$PROFILE_PATH"; then
    fail "Refusing to replace an unowned file at $PROFILE_PATH."
  fi
  install -d -m 0755 "$(dirname "$PROFILE_PATH")"
  local staged="$PROFILE_PATH.flash-new.$$"
  install -m 0755 "$PROFILE_DOWNLOAD" "$staged"
  mv -f -- "$staged" "$PROFILE_PATH"
  log "Installed profile: $PROFILE_PATH"
}

verify_installed_profile() {
  local gtk3="$HOME/.config/gtk-3.0/gtk.css"
  local gtk4="$HOME/.config/gtk-4.0/gtk.css"
  local terminal="$HOME/.config/xfce4/terminal/terminalrc"
  local mousepad="$HOME/.local/share/gtksourceview-3.0/styles/flash-kali-oled.xml"
  local wallpaper="$HOME/.local/share/backgrounds/flash-kali-oled.svg"

  [[ -f "$gtk3" ]] && grep -Fq 'FLASH_KALI_OLED_BEGIN' "$gtk3" || fail "GTK 3 OLED stylesheet was not installed."
  [[ -f "$gtk4" ]] && grep -Fq 'FLASH_KALI_OLED_BEGIN' "$gtk4" || fail "GTK 4 OLED stylesheet was not installed."
  if [[ "$DESKTOP" == xfce ]]; then
    [[ -f "$terminal" ]] && grep -Fqx 'ColorBackground=#000000' "$terminal" || fail "Xfce Terminal black background was not configured."
    grep -Fq 'ColorForeground=#E6EDF3' "$terminal" || fail "Xfce Terminal foreground contrast was not configured."
  fi
  [[ -f "$mousepad" ]] && grep -Fq 'id="flash-kali-oled"' "$mousepad" || fail "Mousepad OLED color scheme was not installed."
  if [[ "$WALLPAPER" == oled ]]; then
    [[ -f "$wallpaper" ]] && grep -Fq 'fill="#000000"' "$wallpaper" || fail "OLED Kali wallpaper was not generated."
  fi
  if [[ "$DESKTOP" == xfce ]] && command -v xfconf-query >/dev/null 2>&1; then
    [[ "$(xfconf-query -c xfwm4 -p /general/use_compositing 2>/dev/null || true)" == true ]] || fail "Xfwm4 compositor was not enabled."
  fi
  log "GTK 3/4, Terminal, Mousepad and desktop appearance outputs verified."
}

main() {
  while (($#)); do
    case "$1" in
      --desktop) (($# >= 2)) || fail "--desktop requires a value."; DESKTOP="$2"; shift ;;
      --motion) (($# >= 2)) || fail "--motion requires a value."; MOTION="$2"; shift ;;
      --wallpaper) (($# >= 2)) || fail "--wallpaper requires oled or keep."; WALLPAPER="$2"; shift ;;
      --skip-dependencies) SKIP_DEPENDENCIES=true ;;
      -h|--help|help) usage; return 0 ;;
      *) fail "Unknown option '$1'. Run with --help." ;;
    esac
    shift
  done

  case "$MOTION" in full|balanced|reduced) ;; *) fail "Invalid motion mode '$MOTION'." ;; esac
  case "$WALLPAPER" in oled|keep) ;; *) fail "Invalid wallpaper mode '$WALLPAPER'." ;; esac

  require_user_and_os
  detect_desktop
  ensure_dependencies
  download_profile
  migrate_legacy_windows_profile
  install_profile_file

  log "Applying Arch × Kali × Mint OLED styling without replacing Kali's shell."
  "$PROFILE_PATH" install --desktop "$DESKTOP" --motion "$MOTION" --wallpaper "$WALLPAPER"
  verify_installed_profile
  log "Installation complete."
  log "Status: $PROFILE_PATH status"
  log "Restore: $PROFILE_PATH restore"
}

main "$@"
