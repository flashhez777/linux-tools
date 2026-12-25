#!/usr/bin/env bash
# FLASH_ARCH_KALI_MINT_OLED_INSTALLER_V1
set -Eeuo pipefail

repo_ref="$(printenv FLASH_LINUX_TOOLS_REF 2>/dev/null || true)"
[[ -n "$repo_ref" ]] || repo_ref="main"
[[ "$repo_ref" =~ ^[A-Za-z0-9._/-]+$ ]] || { printf '[FLASH][ERROR] Invalid FLASH_LINUX_TOOLS_REF.\n' >&2; exit 1; }
readonly PROFILE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/$repo_ref/flash-oled-dark-mode-kali.sh"
readonly PROFILE_API_URL="https://api.github.com/repos/flashhez777/linux-tools/contents/flash-oled-dark-mode-kali.sh?ref=$repo_ref"
readonly DWM_SOURCE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/$repo_ref/apps/flash_dwm.py"
readonly LEGACY_PROFILE_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/$repo_ref/flash-windows10-light-oled-legacy.sh"
readonly PROFILE_MARKER="# FLASH_ARCH_KALI_MINT_OLED_V1"
readonly LEGACY_PROFILE_MARKER="# FLASH_OLED_DARK_MODE_KALI_V1"
readonly PROFILE_PATH="$HOME/.local/bin/flash-oled-dark-mode-kali.sh"
state_home="$(printenv XDG_STATE_HOME 2>/dev/null || true)"
[[ -n "$state_home" ]] || state_home="$HOME/.local/state"
readonly LEGACY_STATE="$state_home/flash-oled-dark-mode/manifest"
readonly OLED_MARKER_FILE="$state_home/flash-oled-dark-mode/arch-kali-mint-oled-v1"
TMP_DIR=""
DWM_SOURCE_DOWNLOAD=""
LEGACY_DOWNLOAD=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

cleanup() {
  [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"
}
trap cleanup EXIT

usage() {
  cat <<'HELP'
FLASH ARCH × KALI × LINUX MINT — TRUE OLED DARK MODE INSTALLER

Usage:
  bash install-flash-oled-kali.sh [--desktop auto|xfce|plasma|gnome|cinnamon|mate]
                                  [--motion full|balanced|reduced]
                                  [--wallpaper oled|keep]
                                  [--skip-dependencies]

Downloads and validates the active profile from linux-tools/main, installs it
to ~/.local/bin, applies it, and verifies the OLED outputs. For Xfce it installs
only missing curl, Python 3, Terminal, Mousepad, Xfconf, GSettings and PyGObject/GTK3 prerequisites.
It does not upgrade the OS or run apt upgrade, dist-upgrade or autoremove.

Run as your normal desktop user, never with sudo. Sudo is requested only when
the package manager must add missing prerequisites.

Kali's native panel, menu, icon theme, sound theme, shortcuts and desktop
environment are preserved. It does not install another desktop environment, replace the native panel with
Tint2, or change the boot chain.

When upgrading from the old FLASH Windows 10 shell, the first update restores
the original first-run Kali snapshot and stops the FLASH-owned replacement
taskbar before applying the new true-OLED profile.

After installation:
  ~/.local/bin/flash-oled-dark-mode-kali.sh status
  ~/.local/bin/flash-oled-dark-mode-kali.sh restore
  ~/.local/bin/flash-oled-dark-mode-kali.sh uninstall
HELP
}

github_auth_token() {
  local token
  token="$(printenv GH_TOKEN 2>/dev/null || true)"
  [[ -n "$token" ]] || token="$(printenv GITHUB_TOKEN 2>/dev/null || true)"
  if [[ -z "$token" ]] && command -v gh >/dev/null 2>&1; then
    token="$(gh auth token 2>/dev/null || true)"
  fi
  printf '%s' "$token"
}

check_host() {
  (( EUID != 0 )) || fail "Run as your normal desktop user, not root or sudo."
  [[ -n "$HOME" && "$HOME" != "/" ]] || fail "HOME is missing or unsafe."
  [[ -r /etc/os-release ]] || fail "Cannot identify this operating system."
  [[ "$(uname -s)" == "Linux" ]] || fail "This installer supports Linux only."
  # shellcheck disable=SC1091
  . /etc/os-release
  case "$ID" in
    kali|debian|ubuntu|linuxmint|arch|manjaro|endeavouros) ;;
    *) warn "Detected $PRETTY_NAME; this distribution is outside the primary validation set." ;;
  esac
}

detect_desktop() {
  local requested="$1" current
  if [[ "$requested" != auto ]]; then
    printf '%s' "$requested"
    return 0
  fi
  current="$(printenv XDG_CURRENT_DESKTOP 2>/dev/null || true)"
  current="$current $(printenv XDG_SESSION_DESKTOP 2>/dev/null || true)"
  current="$current $(printenv DESKTOP_SESSION 2>/dev/null || true)"
  case "$current" in
    *XFCE*|*xfce*) printf xfce ;;
    *Cinnamon*|*cinnamon*) printf cinnamon ;;
    *KDE*|*PLASMA*|*plasma*) printf plasma ;;
    *GNOME*|*gnome*) printf gnome ;;
    *MATE*|*mate*) printf mate ;;
    *) printf auto ;;
  esac
}

package_installed() {
  local package="$1"
  case "$package" in
    curl) command -v curl >/dev/null 2>&1; return $? ;;
    python3) command -v python3 >/dev/null 2>&1; return $? ;;
  esac
  if [[ -r /etc/debian_version ]] && command -v dpkg-query >/dev/null 2>&1; then
    dpkg-query -s "$package" 2>/dev/null | grep -Fqx 'Status: install ok installed'
    return $?
  fi
  # Arch-family dependencies are checked by executable and import availability.
  case "$package" in
    xfconf) command -v xfconf-query >/dev/null 2>&1 ;;
    xfce4-terminal) command -v xfce4-terminal >/dev/null 2>&1 ;;
    mousepad) command -v mousepad >/dev/null 2>&1 ;;
    gsettings-desktop-schemas) command -v gsettings >/dev/null 2>&1 ;;
    python3-gi|python-gobject) python3 -c 'import gi' >/dev/null 2>&1 ;;
    gir1.2-gtk-3.0|gtk3) python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}

install_missing_packages() {
  (($# > 0)) || return 0
  command -v sudo >/dev/null 2>&1 || fail "sudo is required only to add missing prerequisites: $*"
  log "Installing missing prerequisites: $*"
  sudo -v || fail "Administrator authentication was not granted."
  if [[ -r /etc/debian_version ]]; then
    command -v apt-get >/dev/null 2>&1 || fail "apt-get is unavailable; install prerequisites manually: $*"
    sudo apt-get update || fail "APT index refresh failed."
    sudo apt-get install -y --no-install-recommends "$@" || fail "Could not install required prerequisites: $*"
  elif command -v pacman >/dev/null 2>&1; then
    local package
    local -a mapped=() unique=()
    local -A seen=()
    for package in "$@"; do
      case "$package" in
        python3) mapped+=(python) ;;
        python3-gi|python-gobject) mapped+=(python-gobject) ;;
        gir1.2-gtk-3.0|gtk3) mapped+=(gtk3) ;;
        *) mapped+=("$package") ;;
      esac
    done
    for package in "${mapped[@]}"; do
      [[ -n "${seen[$package]:-}" ]] && continue
      seen["$package"]=1
      unique+=("$package")
    done
    sudo pacman -S --needed --noconfirm "${unique[@]}" || fail "Could not install required Arch prerequisites: ${unique[*]}"
  else
    fail "No supported package manager found; install prerequisites manually: $*"
  fi
}

ensure_download_dependency() {
  local skip="$1"
  command -v curl >/dev/null 2>&1 && return 0
  [[ "$skip" == false ]] || fail "curl is missing; rerun without --skip-dependencies to install the download prerequisite."
  install_missing_packages curl
  command -v curl >/dev/null 2>&1 || fail "curl is still unavailable after dependency installation."
}

ensure_xfce_dependencies() {
  local skip="$1" package missing_text=""
  for package in curl python3 xfconf xfce4-terminal mousepad gsettings-desktop-schemas python3-gi gir1.2-gtk-3.0; do
    if ! package_installed "$package"; then
      if [[ -n "$missing_text" ]]; then
        missing_text="$missing_text $package"
      else
        missing_text="$package"
      fi
    fi
  done
  if [[ -n "$missing_text" ]]; then
    [[ "$skip" == false ]] || fail "Missing Xfce prerequisites: $missing_text. Re-run without --skip-dependencies."
    install_missing_packages $missing_text
  fi
  command -v xfconf-query >/dev/null 2>&1 || fail "xfconf-query is missing."
  command -v xfce4-terminal >/dev/null 2>&1 || fail "xfce4-terminal is missing."
  command -v mousepad >/dev/null 2>&1 || fail "Mousepad is missing."
  python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1 || fail "Python GTK 3 bindings are missing."
}

download_profile() {
  local destination="$1" desktop="${2:-auto}" token marker
  token="$(github_auth_token)"
  if [[ -n "$token" ]]; then
    if ! curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      -H "Authorization: Bearer $token" \
      -H 'Accept: application/vnd.github.raw+json' \
      -H 'X-GitHub-Api-Version: 2022-11-28' \
      "$PROFILE_API_URL" -o "$destination"; then
      rm -f -- "$destination"
      curl --fail --location --silent --show-error --retry 3 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        "$PROFILE_URL" -o "$destination" || fail "Could not download the OLED profile."
    fi
  else
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$PROFILE_URL" -o "$destination" || fail "Could not download the OLED profile."
  fi
  [[ -s "$destination" ]] || fail "Downloaded OLED profile is empty."
  grep -Fqx -- "$PROFILE_MARKER" "$destination" || fail "Downloaded profile has the wrong identity."
  for marker in "gtk3_css() {" "gtk4_css() {" "write_gtk_profile() {" \
    "write_kali_terminal() {" "write_arch_kali_mint_mousepad() {" \
    "apply_arch_kali_mint_desktop() {" "install_kali_xfwm_control_panel() {"; do
    grep -Fq -- "$marker" "$destination" || fail "Downloaded profile is missing: $marker"
  done
  bash -n "$destination" || fail "Downloaded profile failed Bash syntax validation."

  if [[ "$desktop" == xfce ]]; then
    DWM_SOURCE_DOWNLOAD="$TMP_DIR/flash_dwm.py"
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$DWM_SOURCE_URL" -o "$DWM_SOURCE_DOWNLOAD" || fail "Could not download the Xfwm4 control-panel source."
    grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1' "$DWM_SOURCE_DOWNLOAD" ||
      fail "Downloaded Xfwm4 control-panel source has the wrong identity."
    python3 - "$DWM_SOURCE_DOWNLOAD" <<'PY'
import ast
import pathlib
import sys
ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
PY
  fi

  if [[ -f "$LEGACY_STATE" && ! -f "$OLED_MARKER_FILE" ]]; then
    LEGACY_DOWNLOAD="$TMP_DIR/flash-windows10-light-oled-legacy.sh"
    curl --fail --location --silent --show-error --retry 3 \
      --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
      "$LEGACY_PROFILE_URL" -o "$LEGACY_DOWNLOAD" ||
      fail "Could not fetch the compatibility restore helper for the previous FLASH Windows desktop."
    grep -Fqx -- "$LEGACY_PROFILE_MARKER" "$LEGACY_DOWNLOAD" ||
      fail "Legacy Windows restore helper failed its identity check."
    bash -n "$LEGACY_DOWNLOAD" || fail "Legacy Windows restore helper failed Bash syntax validation."
  fi
}

migrate_legacy_windows_profile() {
  [[ -f "$LEGACY_STATE" && ! -f "$OLED_MARKER_FILE" ]] || return 0
  [[ -s "$LEGACY_DOWNLOAD" ]] || fail "Legacy FLASH Windows desktop state exists, but its validated restore helper is unavailable."
  log "Previous FLASH Windows desktop snapshot found; restoring its original Kali panel, menus and appearance before migration."
  bash "$LEGACY_DOWNLOAD" restore ||
    fail "Legacy profile restore did not finish cleanly; the new profile has not been applied."
  [[ ! -f "$LEGACY_STATE" ]] ||
    fail "Legacy backup state remains at $LEGACY_STATE; restore must finish before applying the new profile."
  log "Legacy Windows shell stopped and original Kali desktop settings restored."
}
install_profile() {
  local downloaded="$1" staged
  [[ ! -L "$PROFILE_PATH" ]] || fail "Refusing to overwrite a symbolic-link profile path."
  if [[ -e "$PROFILE_PATH" ]] &&
     ! grep -Fqx -- "$PROFILE_MARKER" "$PROFILE_PATH" 2>/dev/null &&
     ! grep -Fqx -- "# FLASH_OLED_DARK_MODE_KALI_V1" "$PROFILE_PATH" 2>/dev/null; then
    fail "Refusing to replace an unowned file at $PROFILE_PATH"
  fi
  install -d -m 0755 "$(dirname "$PROFILE_PATH")"
  staged="$PROFILE_PATH.flash-new.$$"
  [[ ! -e "$staged" && ! -L "$staged" ]] || fail "Profile staging path already exists."
  install -m 0755 "$downloaded" "$staged" || fail "Could not stage OLED profile."
  bash -n "$staged" || fail "Installed profile failed syntax validation."
  mv -f -- "$staged" "$PROFILE_PATH" || fail "Could not atomically install profile."
  log "Installed current profile: $PROFILE_PATH"
}

verify_profile() {
  local desktop="$1" gtk3 terminal mousepad wallpaper
  wallpaper="$HOME/.local/share/backgrounds/flash-arch-kali-mint-oled.svg"
  [[ -f "$OLED_MARKER_FILE" ]] || fail "Profile marker was not created."
  [[ -s "$wallpaper" ]] || fail "OLED wallpaper is missing."
  grep -Fq 'fill="#000000"' "$wallpaper" || fail "Wallpaper does not use a black OLED background."

  if [[ "$desktop" == xfce ]]; then
    gtk3="$HOME/.config/gtk-3.0/gtk.css"
    terminal="$HOME/.config/xfce4/terminal/terminalrc"
    mousepad="$HOME/.local/share/gtksourceview-3.0/styles/flash-arch-kali-mint-oled.xml"
    [[ -s "$gtk3" ]] || fail "GTK3 stylesheet is missing."
    grep -Fq '#000000' "$gtk3" || fail "GTK3 stylesheet lacks pure-black surface."
    [[ -s "$terminal" ]] || fail "Xfce Terminal config is missing."
    grep -Fqx 'ColorBackground=#000000' "$terminal" || fail "Xfce Terminal background is not true black."
    [[ -s "$mousepad" ]] || fail "Mousepad OLED scheme is missing."
    grep -Fq 'id="flash-arch-kali-mint-oled"' "$mousepad" || fail "Mousepad color-scheme identity mismatch."
    [[ -s "$HOME/.local/lib/flash-arch-kali-mint/apps/flash_dwm.py" ]] || fail "The Xfwm4 OLED control-panel source is missing."
    grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_CONTROL_V1' "$HOME/.local/lib/flash-arch-kali-mint/apps/flash_dwm.py" || fail "The Xfwm4 control-panel identity check failed."
    [[ -x "$HOME/.local/bin/flash-dwm" ]] || fail "The Xfwm4 OLED control-panel launcher is missing."
    grep -Fqx '# FLASH_ARCH_KALI_MINT_XFWM_LAUNCHER_V1' "$HOME/.local/bin/flash-dwm" || fail "The Xfwm4 launcher identity check failed."
    [[ -s "$HOME/.local/share/applications/flash-dwm.desktop" ]] || fail "The Xfwm4 compositor desktop entry is missing."
  fi
  log "OLED profile, black wallpaper and desktop outputs verified."
}

main() {
  local desktop=auto motion=balanced wallpaper=oled skip_dependencies=false selected tmp_root
  while (($#)); do
    case "$1" in
      --desktop) (($# >= 2)) || fail "--desktop requires a value."; desktop="$2"; shift ;;
      --motion) (($# >= 2)) || fail "--motion requires a value."; motion="$2"; shift ;;
      --wallpaper) (($# >= 2)) || fail "--wallpaper requires oled or keep."; wallpaper="$2"; shift ;;
      --skip-dependencies) skip_dependencies=true ;;
      -h|--help|help) usage; return 0 ;;
      *) fail "Unknown option: $1. Run with --help." ;;
    esac
    shift
  done

  case "$desktop" in auto|xfce|plasma|gnome|cinnamon|mate) ;; *) fail "Unsupported desktop selection: $desktop" ;; esac
  case "$motion" in full|balanced|reduced) ;; *) fail "Unsupported motion profile: $motion" ;; esac
  case "$wallpaper" in oled|keep) ;; *) fail "Unsupported wallpaper mode: $wallpaper" ;; esac
  check_host
  selected="$(detect_desktop "$desktop")"
  ensure_download_dependency "$skip_dependencies"
  if [[ "$selected" == xfce ]]; then ensure_xfce_dependencies "$skip_dependencies"; fi

  tmp_root="$(printenv TMPDIR 2>/dev/null || true)"
  [[ -n "$tmp_root" ]] || tmp_root=/tmp
  TMP_DIR="$(mktemp -d "$tmp_root/flash-arch-kali-mint.XXXXXX")" || fail "Could not create temporary workspace."
  download_profile "$TMP_DIR/flash-oled-dark-mode-kali.sh" "$selected"
  migrate_legacy_windows_profile
  install_profile "$TMP_DIR/flash-oled-dark-mode-kali.sh"

  log "Applying native desktop OLED styling: desktop=$desktop motion=$motion wallpaper=$wallpaper"
  if [[ "$selected" == xfce && -s "$DWM_SOURCE_DOWNLOAD" ]]; then
    FLASH_DWM_SOURCE="$DWM_SOURCE_DOWNLOAD" "$PROFILE_PATH" install --desktop "$desktop" --motion "$motion" --wallpaper "$wallpaper"
  else
    "$PROFILE_PATH" install --desktop "$desktop" --motion "$motion" --wallpaper "$wallpaper"
  fi
  verify_profile "$selected"
  log "Installation complete."
  log "Status: $PROFILE_PATH status"
  log "Restore: $PROFILE_PATH restore"
  log "Uninstall: $PROFILE_PATH uninstall"
}

main "$@"
