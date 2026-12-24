#!/usr/bin/env bash
# FLASH Mr. Robot Application Suite — Kali package installer and XDG menu setup.
# Installs missing Kali packages only; never performs a full-upgrade.
set -Eeuo pipefail

RAW_BASE='https://raw.githubusercontent.com/flashhez777/linux-tools/main'
APP_SCRIPT_BLOB_SHA='e529d743339fd0b0f4bc55af93b6723ae4ad1584'
INSTALL_DIR="${HOME}/.local/lib/flash-mrrobot-apps"
BIN_DIR="${HOME}/.local/bin"
APP_SCRIPT="${INSTALL_DIR}/flash_mrrobot_apps.py"
TMP_FILE=''

log()  { printf '[FLASH][MR-ROBOT][INFO] %s\n' "$*" >&2; }
warn() { printf '[FLASH][MR-ROBOT][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][MR-ROBOT][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { [[ -z "$TMP_FILE" ]] || rm -f -- "$TMP_FILE"; }
trap cleanup EXIT

usage() {
  cat <<'USAGE'
FLASH Mr. Robot Application Suite — Kali Linux

Usage:
  install-flash-mrrobot-app-suite.sh install [--group GROUP ...]
  install-flash-mrrobot-app-suite.sh status
  install-flash-mrrobot-app-suite.sh menu
  install-flash-mrrobot-app-suite.sh uninstall
  install-flash-mrrobot-app-suite.sh help

Groups:
  all, recon, web, network, wireless, credentials, forensics,
  reverse, defense, android, frameworks

Default:
  Installs the complete curated app catalog, but only packages that are
  currently missing. It creates a Mr. Robot folder in the desktop's
  Applications menu, containing launchers for installed applications.

Safety / package behavior:
  - Kali APT repositories only; no third-party binary download.
  - Runs apt-get update only when selected packages are missing.
  - Never runs apt upgrade or apt full-upgrade.
  - Never removes packages, changes repositories, enables services, or
    launches scans/captures/exploit modules during installation.
  - CLI launchers open help first; framework launchers open an idle console.
  - GUI tools open their normal application windows.
  - Uninstall removes only this suite's launchers/menu; packages stay installed.

Run as your normal desktop user, NOT with sudo.
USAGE
}

require_user() {
  [[ "$(id -u)" -ne 0 ]] || fail 'Run as your normal desktop user, not with sudo.'
  [[ -n "${HOME:-}" && "$HOME" != /root ]] || fail 'A normal user HOME directory is required.'
}

require_kali() {
  [[ -r /etc/os-release ]] || fail 'Cannot identify the operating system.'
  # shellcheck disable=SC1091
  . /etc/os-release
  [[ "${ID:-}" == kali ]] || fail "This application bundle targets Kali Linux; detected ${PRETTY_NAME:-unknown}."
  command -v apt-get >/dev/null 2>&1 || fail 'apt-get is required.'
  command -v dpkg-query >/dev/null 2>&1 || fail 'dpkg-query is required.'
}

fetch_app_script() {
  local actual
  command -v curl >/dev/null 2>&1 || fail 'curl is required to download the application catalog.'
  command -v sha1sum >/dev/null 2>&1 || fail 'sha1sum is required to verify the application catalog.'
  mkdir -p "$INSTALL_DIR" "$BIN_DIR"
  TMP_FILE="$(mktemp)"
  log 'Downloading the FLASH application catalog from the repository...'
  curl --fail --location --silent --show-error --retry 3 \
    --connect-timeout 10 --max-time 120 \
    "${RAW_BASE}/flash_mrrobot_apps.py" -o "$TMP_FILE" || fail 'Application catalog download failed.'
  actual="$( { printf 'blob %s\0' "$(wc -c < "$TMP_FILE" | tr -d ' ')"; cat "$TMP_FILE"; } | sha1sum | awk '{print $1}')"
  [[ "$actual" == "$APP_SCRIPT_BLOB_SHA" ]] || fail "Application catalog Git blob checksum mismatch (expected ${APP_SCRIPT_BLOB_SHA}, got ${actual})."
  python3 - "$TMP_FILE" <<'PY'
import pathlib, sys
compile(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), sys.argv[1], "exec")
PY
  install -m 0755 "$TMP_FILE" "$APP_SCRIPT"
  if [[ -e "${BIN_DIR}/flash-mrrobot-apps" && ! -L "${BIN_DIR}/flash-mrrobot-apps" ]]; then
    fail "Refusing to overwrite an existing non-symlink: ${BIN_DIR}/flash-mrrobot-apps"
  fi
  ln -sfn "$APP_SCRIPT" "${BIN_DIR}/flash-mrrobot-apps"
  log "Verified and installed application catalog at ${APP_SCRIPT}."
}

is_package_installed() {
  local state
  state="$(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null || true)"
  [[ "$state" == installed ]]
}

install_missing_packages() {
  local -a packages missing available unavailable groups
  local package install_status=0
  groups=("$@")
  if (( ${#groups[@]} )); then
    local -a args=()
    for group in "${groups[@]}"; do args+=(--group "$group"); done
    mapfile -t packages < <(python3 "$APP_SCRIPT" packages "${args[@]}")
  else
    mapfile -t packages < <(python3 "$APP_SCRIPT" packages --group all)
  fi
  missing=()
  for package in "${packages[@]}"; do
    if is_package_installed "$package"; then
      log "Already installed: ${package}"
    else
      missing+=("$package")
    fi
  done

  if (( ${#missing[@]} == 0 )); then
    log 'All selected Kali packages are already installed; skipping APT entirely.'
    return 0
  fi

  command -v sudo >/dev/null 2>&1 || fail 'sudo is required to install missing packages.'
  log "${#missing[@]} selected packages are missing. Refreshing APT metadata only (no system upgrade)..."
  sudo -v || fail 'Administrator authorization was not granted.'
  sudo env DEBIAN_FRONTEND=noninteractive apt-get \
    -o 'DPkg::Lock::Timeout=300' update || fail 'apt-get update failed. No package installation was attempted.'

  available=()
  unavailable=()
  for package in "${missing[@]}"; do
    if apt-cache show "$package" 2>/dev/null | grep -q '^Package:'; then
      available+=("$package")
    else
      unavailable+=("$package")
    fi
  done
  for package in "${unavailable[@]}"; do
    warn "Not available in the currently configured Kali APT repositories (skipped): ${package}"
  done

  if (( ${#available[@]} == 0 )); then
    warn 'No missing packages were available to install.'
    return 0
  fi
  log "Installing ${#available[@]} missing package(s) from configured Kali repositories..."
  if sudo env DEBIAN_FRONTEND=noninteractive apt-get \
      -o 'DPkg::Lock::Timeout=300' install -y --no-install-recommends "${available[@]}"; then
    log 'APT package installation completed.'
  else
    install_status=$?
    warn "APT package installation returned ${install_status}; creating launchers for tools that are installed."
  fi
  return "$install_status"
}

refresh_menu() {
  python3 "$APP_SCRIPT" menu --home "$HOME" --launcher "${BIN_DIR}/flash-mrrobot-apps"
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${HOME}/.local/share/applications" >/dev/null 2>&1 || true
  fi
  log 'Mr. Robot application menu updated. A logout/login may be needed on some desktops.'
}

main() {
  local action="${1:-install}"
  if [[ "$action" == help || "$action" == -h || "$action" == --help ]]; then usage; return 0; fi
  require_user
  shift || true
  case "$action" in
    install)
      require_kali
      local -a groups=()
      while (( $# )); do
        case "$1" in
          --group)
            (( $# >= 2 )) || fail '--group requires a group name.'
            case "$2" in all|recon|web|network|wireless|credentials|forensics|reverse|defense|android|frameworks) groups+=("$2") ;;
              *) fail "Unknown group: $2" ;;
            esac
            shift 2
            ;;
          *) fail "Unknown install option: $1" ;;
        esac
      done
      fetch_app_script
      local package_status=0
      if install_missing_packages "${groups[@]}"; then :; else package_status=$?; fi
      refresh_menu
      python3 "$APP_SCRIPT" status
      if (( package_status != 0 )); then
        fail "Some packages failed to install (APT exit ${package_status}); available launchers have still been created."
      fi
      log 'Installation complete.'
      printf '\nLaunch the suite with: %s\n' "${BIN_DIR}/flash-mrrobot-apps status"
      printf 'Open the desktop menu: Applications → Mr. Robot\n'
      ;;
    status)
      [[ -x "$APP_SCRIPT" ]] || fetch_app_script
      python3 "$APP_SCRIPT" status
      ;;
    menu)
      [[ -x "$APP_SCRIPT" ]] || fetch_app_script
      refresh_menu
      ;;
    uninstall)
      [[ -x "$APP_SCRIPT" ]] || { warn 'Suite catalog not found; removing only known menu files.'; exit 0; }
      python3 "$APP_SCRIPT" uninstall --home "$HOME"
      if [[ -L "${BIN_DIR}/flash-mrrobot-apps" ]] &&
         [[ "$(readlink -f "${BIN_DIR}/flash-mrrobot-apps" 2>/dev/null || true)" == "$(readlink -f "$APP_SCRIPT")" ]]; then
        rm -f -- "${BIN_DIR}/flash-mrrobot-apps"
      else
        warn "Leaving an unrelated launcher path untouched: ${BIN_DIR}/flash-mrrobot-apps"
      fi
      rm -f -- "$APP_SCRIPT"
      log 'Menu and launcher removed. Installed Kali tools were not removed.'
      ;;
    *) usage >&2; fail "Unknown command: ${action}" ;;
  esac
}

main "$@"
