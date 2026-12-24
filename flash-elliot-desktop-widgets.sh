#!/usr/bin/env bash
# FLASH Elliot Desktop Widgets — user-session Conky dashboard for Kali/Debian.
# Installs read-only system/network telemetry and an optional public crypto feed.

set -Eeuo pipefail

APP_NAME='FLASH Elliot Desktop Widgets'
APP_VERSION='1.0.0'
REPOSITORY='https://raw.githubusercontent.com/flashhez777/linux-tools/main'
DATA_SHA256='1be799fc5a6b7dbb560e7b76d84ff999d8e35b28396cc660f41fffa487bc07e9'
CONKY_SHA256='71ce33936097d1d7fa1729c2761476a00afe54f40b802f99907705f88617ed7a'

CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
CACHE_HOME="${XDG_CACHE_HOME:-${HOME}/.cache}"
APP_DIR="${CONFIG_HOME}/flash-elliot-widgets"
CACHE_DIR="${CACHE_HOME}/flash-elliot-widgets"
BIN_DIR="${HOME}/.local/bin"
AUTOSTART_DIR="${CONFIG_HOME}/autostart"
AUTOSTART_FILE="${AUTOSTART_DIR}/flash-elliot-desktop-widgets.desktop"
CONKY_CONFIG="${APP_DIR}/conky.conf"
PID_FILE="${CACHE_DIR}/conky.pid"
DATA_PROGRAM="${BIN_DIR}/flash-elliot-widget-data.py"
INSTALLED_CLI="${BIN_DIR}/flash-elliot-desktop-widgets"
FLASH_WIDGETS_STAGE=''

cleanup_stage() {
  [[ -z "$FLASH_WIDGETS_STAGE" ]] || rm -rf -- "$FLASH_WIDGETS_STAGE"
}
trap cleanup_stage EXIT

log()  { printf '[FLASH Widgets] %s\n' "$*" >&2; }
warn() { printf '[FLASH Widgets] WARNING: %s\n' "$*" >&2; }
fail() { printf '[FLASH Widgets] ERROR: %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'USAGE'
FLASH Elliot Desktop Widgets — Kali/Linux desktop overlay

Usage:
  ./flash-elliot-desktop-widgets.sh install
  ~/.local/bin/flash-elliot-desktop-widgets start|stop|restart|status
  ~/.local/bin/flash-elliot-desktop-widgets uninstall [--purge]
  ./flash-elliot-desktop-widgets.sh help

Install:
  - Installs Conky and Python 3 from configured APT repositories if missing.
  - Installs a translucent OLED-black / electric-teal desktop overlay.
  - Shows CPU, memory, swap, temperature, GPU (where exposed), disk and uptime.
  - Shows default-route interface, local IPv4, RX/TX rates and likely VPN interfaces.
  - Shows BTC, ETH and SOL market quotes using CoinGecko's public simple-price API.
  - Adds a per-user XDG autostart entry; no root service is installed.

Run the installer as the logged-in desktop user, NOT with sudo.
The widgets are read-only and do not capture packets or change network policy.
Crypto data is optional; edit ~/.config/flash-elliot-widgets/config.json.

Uninstall removes the autostart entry and installed executables. Use --purge
only when you also want to remove the widget configuration and cached data.
USAGE
}

require_user_session() {
  [[ "$(id -u)" -ne 0 ]] || fail 'Run as your normal desktop user, not with sudo.'
  [[ -n "${HOME:-}" && "$HOME" != /root ]] || fail 'A normal user HOME directory is required.'
  [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] || fail 'Run from a logged-in graphical desktop session.'
}

is_supported_system() {
  [[ -r /etc/os-release ]] || fail 'Cannot identify the operating system (/etc/os-release missing).'
  # shellcheck disable=SC1091
  . /etc/os-release
  local identity=" ${ID:-} ${ID_LIKE:-} "
  [[ "$identity" == *' kali '* || "$identity" == *' debian '* || "$identity" == *' ubuntu '* ]] ||
    fail 'This installer supports Kali Linux and Debian/Ubuntu-family systems.'
}

install_dependencies() {
  local missing=0
  command -v conky >/dev/null 2>&1 || missing=1
  command -v python3 >/dev/null 2>&1 || missing=1
  (( missing == 0 )) && return 0

  command -v apt-get >/dev/null 2>&1 || fail 'APT is required to install Conky and Python 3.'
  command -v sudo >/dev/null 2>&1 || fail 'sudo is required to install missing APT packages.'
  log 'Installing required packages from the configured APT repositories...'
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' install -y --no-install-recommends conky-all python3
  command -v conky >/dev/null 2>&1 || fail 'APT completed, but the conky executable is still unavailable.'
  command -v python3 >/dev/null 2>&1 || fail 'APT completed, but python3 is still unavailable.'
}
verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install the downloaded asset."
}

download_assets() {
  local stage="$1"
  command -v curl >/dev/null 2>&1 || fail 'curl is required to download the verified widget assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "${REPOSITORY}/flash-elliot-widget-data.py" -o "${stage}/flash-elliot-widget-data.py"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "${REPOSITORY}/flash-elliot-widgets.conkyrc" -o "${stage}/flash-elliot-widgets.conkyrc"
  verify_download "${stage}/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  verify_download "${stage}/flash-elliot-widgets.conkyrc" "$CONKY_SHA256" 'Conky configuration'
  python3 -m py_compile "${stage}/flash-elliot-widget-data.py"
}

write_default_crypto_config() {
  local path="${APP_DIR}/config.json"
  if [[ -L "$path" ]]; then
    fail "Refusing to overwrite symlinked configuration: $path"
  fi
  if [[ ! -e "$path" ]]; then
    cat > "$path" <<'JSON'
{
  "currency": "usd",
  "coins": ["bitcoin", "ethereum", "solana"],
  "refresh_seconds": 300,
  "api_key": ""
}
JSON
    chmod 600 "$path"
    log "Created default crypto configuration: $path"
  else
    log 'Preserving existing crypto configuration.'
  fi
}

write_autostart() {
  mkdir -p "$AUTOSTART_DIR"
  [[ ! -L "$AUTOSTART_FILE" ]] || fail "Refusing to overwrite symlinked autostart entry: $AUTOSTART_FILE"
  python3 - "$AUTOSTART_FILE" "$INSTALLED_CLI" <<'PY'
import os
import sys
import tempfile

path, executable = sys.argv[1:]
def quote(value: str) -> str:
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$') + '"'

content = "\n".join([
    "[Desktop Entry]",
    "Type=Application",
    "Version=1.0",
    "Name=FLASH Elliot Desktop Widgets",
    "Comment=Read-only system, network and crypto telemetry overlay",
    "Exec=" + quote(executable) + " start",
    "Terminal=false",
    "NoDisplay=true",
    "X-GNOME-Autostart-enabled=true",
    "",
])
os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".flash-elliot-widgets.", dir=os.path.dirname(path), text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
except Exception:
    try:
        os.unlink(temporary)
    except OSError:
        pass
    raise
PY
}

process_matches_our_conky() {
  local pid="$1" command_line
  [[ "$pid" =~ ^[0-9]+$ && -r "/proc/${pid}/cmdline" ]] || return 1
  command_line="$(tr '\0' ' ' < "/proc/${pid}/cmdline" 2>/dev/null || true)"
  [[ "$command_line" == *"$CONKY_CONFIG"* ]]
}

start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -f "$CONKY_CONFIG" && -x "$DATA_PROGRAM" ]] || fail 'Widget files are missing. Run install first.'
  mkdir -p "$CACHE_DIR"
  chmod 700 "$CACHE_DIR"
  if [[ -f "$PID_FILE" && ! -L "$PID_FILE" ]]; then
    local old_pid
    old_pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    if process_matches_our_conky "$old_pid"; then
      log "Dashboard is already running (PID $old_pid)."
      return 0
    fi
    rm -f -- "$PID_FILE"
  fi

  nohup conky -c "$CONKY_CONFIG" >/dev/null 2>&1 &
  local pid=$!
  printf '%s\n' "$pid" > "$PID_FILE"
  chmod 600 "$PID_FILE"
  sleep 1
  if process_matches_our_conky "$pid"; then
    log "Dashboard started (PID $pid)."
    if [[ "${XDG_SESSION_TYPE:-}" == wayland ]]; then
      log 'Wayland placement depends on compositor layer-shell support; use the normal window mode if desktop placement is not visible.'
    fi
  else
    rm -f -- "$PID_FILE"
    fail 'Conky exited during startup. Check the installed Conky version and ~/.config/flash-elliot-widgets/conky.conf.'
  fi
}

stop_widgets() {
  if [[ ! -f "$PID_FILE" || -L "$PID_FILE" ]]; then
    log 'Dashboard is not running (no managed PID file).'
    return 0
  fi
  local pid
  pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if ! process_matches_our_conky "$pid"; then
    rm -f -- "$PID_FILE"
    log 'Removed a stale widget PID file.'
    return 0
  fi
  kill -TERM "$pid" 2>/dev/null || true
  for _ in {1..25}; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.2
  done
  if process_matches_our_conky "$pid"; then
    warn "Conky PID $pid did not exit after SIGTERM; leaving it untouched."
    return 1
  fi
  rm -f -- "$PID_FILE"
  log 'Dashboard stopped.'
}

install_widgets() {
  require_user_session
  is_supported_system
  install_dependencies
  local source_path
  source_path="$(readlink -f -- "${BASH_SOURCE[0]}")"
  [[ -f "$source_path" ]] || fail 'Cannot locate the installer source file. Download it to a file before running it.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"

  mkdir -p "$APP_DIR" "$BIN_DIR" "$CACHE_DIR"
  chmod 700 "$APP_DIR" "$CACHE_DIR"
  [[ ! -L "$CONKY_CONFIG" ]] || fail "Refusing to overwrite symlinked Conky configuration: $CONKY_CONFIG"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then
    install -m 0755 "$source_path" "$INSTALLED_CLI"
  fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  if [[ ! -e "$CONKY_CONFIG" ]]; then
    install -m 0600 "$FLASH_WIDGETS_STAGE/flash-elliot-widgets.conkyrc" "$CONKY_CONFIG"
  else
    log 'Preserving existing Conky configuration; new defaults are available in the repository.'
  fi
  write_default_crypto_config
  write_autostart
  log 'Installed user-level files and enabled XDG desktop autostart.'
  log "Conky config: $CONKY_CONFIG"
  log "Crypto config: ${APP_DIR}/config.json"
  start_widgets
}

uninstall_widgets() {
  local purge=0
  if [[ "${1:-}" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop the managed Conky process; uninstall was not completed.'
  rm -f -- "$AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    log 'Removed widget configuration and cache (--purge).'
  else
    log 'Preserved widget configuration and cache. Use uninstall --purge to remove them.'
  fi
  log 'Widget autostart and installed executables removed.'
}

COMMAND="${1:-install}"
shift || true
case "$COMMAND" in
  install)
    [[ $# -eq 0 ]] || fail 'Usage: install'
    install_widgets
    ;;
  start)
    [[ $# -eq 0 ]] || fail 'Usage: start'
    require_user_session
    start_widgets
    ;;
  stop)
    [[ $# -eq 0 ]] || fail 'Usage: stop'
    stop_widgets
    ;;
  restart)
    [[ $# -eq 0 ]] || fail 'Usage: restart'
    stop_widgets
    start_widgets
    ;;
  status)
    [[ $# -eq 0 ]] || fail 'Usage: status'
    printf '%s\n' "$APP_NAME $APP_VERSION"
    printf 'Conky: %s\n' "$(command -v conky || printf 'not installed')"
    printf 'Config: %s\n' "$CONKY_CONFIG"
    if [[ -f "$PID_FILE" && ! -L "$PID_FILE" ]] && process_matches_our_conky "$(cat "$PID_FILE" 2>/dev/null || true)"; then
      printf 'State: running (PID %s)\n' "$(cat "$PID_FILE")"
    else
      printf 'State: stopped\n'
    fi
    ;;
  uninstall)
    uninstall_widgets "$@"
    ;;
  help|-h|--help)
    [[ $# -eq 0 ]] || fail 'Usage: help'
    usage
    ;;
  *)
    usage >&2
    fail "Unknown command: $COMMAND"
    ;;
esac
