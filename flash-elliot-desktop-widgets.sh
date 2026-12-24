#!/usr/bin/env bash
# FLASH Elliot Desktop Widgets 2.0 — six-window, user-session Conky observability HUD.
set -Eeuo pipefail

APP_NAME='FLASH Elliot Desktop Widgets'
APP_VERSION='2.0.0'
REPOSITORY='https://raw.githubusercontent.com/flashhez777/linux-tools/main'
DATA_SHA256='eb894b8644e5287c359f84df7d39600764cae3dd3583369900ea88813f92e59b'
PANEL_SYSTEM_SHA256='1820d67f041a70e62878686000179f76f8fb74a900d8f072ca12117d80a467d0'
PANEL_NETWORK_SHA256='0ca613b7973a37dc271206ef8f6da32887432f5c8742d580565aee3e770f03a2'
PANEL_PROCESSES_SHA256='9ce40bb2298e81777e0b4320d5f04ce4a70c451ace647869f1609b8faa94e001'
PANEL_HARDWARE_SHA256='8154e6a66020d69a1e796268923eb3416bd1c304f155bb61e3da481ed640189f'
PANEL_STORAGE_SHA256='56dc6a822f17bc4eb6251640ce654338dcc3d9c3c11aea06902eb3da276430bc'
PANEL_MARKET_SHA256='dae6eb8d99df660f72774e4e8ff797f838b5d47a5ad12fa2835a01ab79b6a7f7'
PANEL_IDS=(system network processes hardware storage market)

CONFIG_HOME="$(printenv XDG_CONFIG_HOME || printf '%s/.config' "$HOME")"
CACHE_HOME="$(printenv XDG_CACHE_HOME || printf '%s/.cache' "$HOME")"
APP_DIR="$CONFIG_HOME/flash-elliot-widgets"
PANEL_CONFIG_DIR="$APP_DIR/panels"
CACHE_DIR="$CACHE_HOME/flash-elliot-widgets"
PANEL_PID_DIR="$CACHE_DIR/panels"
LEGACY_CONFIG="$APP_DIR/conky.conf"
LEGACY_PID_FILE="$CACHE_DIR/conky.pid"
BIN_DIR="$HOME/.local/bin"
AUTOSTART_DIR="$CONFIG_HOME/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flash-elliot-desktop-widgets.desktop"
DATA_PROGRAM="$BIN_DIR/flash-elliot-widget-data.py"
INSTALLED_CLI="$BIN_DIR/flash-elliot-desktop-widgets"
FLASH_WIDGETS_STAGE=''

cleanup_stage() { [[ -z "$FLASH_WIDGETS_STAGE" ]] || rm -rf -- "$FLASH_WIDGETS_STAGE"; }
trap cleanup_stage EXIT
log()  { printf '[FLASH Widgets] %s\n' "$*" >&2; }
warn() { printf '[FLASH Widgets] WARNING: %s\n' "$*" >&2; }
fail() { printf '[FLASH Widgets] ERROR: %s\n' "$*" >&2; exit 1; }

panel_config_path() {
  case "$1" in
    system|network|processes|hardware|storage|market) printf '%s/%s.conf\n' "$PANEL_CONFIG_DIR" "$1" ;;
    *) return 1 ;;
  esac
}
panel_source_name() {
  case "$1" in
    system) printf 'flash-elliot-widgets.conkyrc\n' ;;
    network) printf 'flash-elliot-widgets-network.conkyrc\n' ;;
    processes) printf 'flash-elliot-widgets-processes.conkyrc\n' ;;
    hardware) printf 'flash-elliot-widgets-hardware.conkyrc\n' ;;
    storage) printf 'flash-elliot-widgets-storage.conkyrc\n' ;;
    market) printf 'flash-elliot-widgets-market.conkyrc\n' ;;
    *) return 1 ;;
  esac
}
panel_hash() {
  case "$1" in
    system) printf '%s\n' "$PANEL_SYSTEM_SHA256" ;;
    network) printf '%s\n' "$PANEL_NETWORK_SHA256" ;;
    processes) printf '%s\n' "$PANEL_PROCESSES_SHA256" ;;
    hardware) printf '%s\n' "$PANEL_HARDWARE_SHA256" ;;
    storage) printf '%s\n' "$PANEL_STORAGE_SHA256" ;;
    market) printf '%s\n' "$PANEL_MARKET_SHA256" ;;
    *) return 1 ;;
  esac
}

usage() {
  cat <<'USAGE'
FLASH Elliot Desktop Widgets — multi-panel, six-window Kali/Linux observability HUD

Usage:
  ./flash-elliot-desktop-widgets.sh install
  ~/.local/bin/flash-elliot-desktop-widgets start|stop|restart|status
  ~/.local/bin/flash-elliot-desktop-widgets uninstall [--purge]

Six separate Conky windows:
  SYSTEM     CPU load, per-core activity, memory, swap and runtime
  NETWORK    interface throughput, route, VPN hints, TCP states and listeners
  PROCESSES  top CPU and RAM consumers from /proc
  HARDWARE   CPU/GPU identity, drivers, frequencies, sensors and security state
  STORAGE    block read/write rates, filesystem capacity and I/O pressure
  MARKET     BTC/ETH/SOL market quotes with a local cache

The installer checks the graphical session, installs Conky/Python 3 from APT
when needed, downloads and SHA-256 verifies all assets, installs six editable
panel configs, enables per-user XDG autostart, and starts all six windows.

Run as the logged-in desktop user, NOT with sudo. Read-only observability:
no packet capture, scans, firewall/route changes, overclocking or root daemon.
Unavailable hardware/kernel counters remain unavailable; they are not simulated.
Use uninstall --purge only to remove user panel configuration and data cache.
USAGE
}

require_user_session() {
  [[ "$(id -u)" -ne 0 ]] || fail 'Run as your normal desktop user, not with sudo.'
  [[ -n "$HOME" && "$HOME" != /root ]] || fail 'A normal user HOME directory is required.'
  local display_value
  display_value="$(printenv DISPLAY || true)$(printenv WAYLAND_DISPLAY || true)"
  [[ -n "$display_value" ]] || fail 'Run from a logged-in graphical desktop session.'
}
is_supported_system() {
  [[ -r /etc/os-release ]] || fail 'Cannot identify the operating system (/etc/os-release missing).'
  local identity
  identity="$(grep -E '^(ID|ID_LIKE)=' /etc/os-release | tr -d '"')"
  [[ "$identity" == *'ID=kali'* || "$identity" == *'ID=debian'* || "$identity" == *'ID=ubuntu'* ||
     "$identity" == *'ID_LIKE=debian'* || "$identity" == *'ID_LIKE=ubuntu'* ]] ||
    fail 'This installer supports Kali Linux and Debian/Ubuntu-family systems.'
}
install_dependencies() {
  local missing=0
  command -v conky >/dev/null 2>&1 || missing=1
  command -v python3 >/dev/null 2>&1 || missing=1
  (( missing == 0 )) && return 0
  command -v apt-get >/dev/null 2>&1 || fail 'APT is required to install Conky and Python 3.'
  command -v sudo >/dev/null 2>&1 || fail 'sudo is required to install missing APT packages.'
  log 'Installing required packages from configured APT repositories...'
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' install -y --no-install-recommends conky-all python3
  command -v conky >/dev/null 2>&1 || fail 'APT completed, but conky is still unavailable.'
  command -v python3 >/dev/null 2>&1 || fail 'APT completed, but Python 3 is still unavailable.'
}
verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install."
}
download_assets() {
  local stage="$1" panel source expected
  command -v curl >/dev/null 2>&1 || fail 'curl is required to download verified widget assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-widget-data.py" -o "$stage/flash-elliot-widget-data.py"
  verify_download "$stage/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  for panel in system network processes hardware storage market; do
    source="$(panel_source_name "$panel")"
    curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
      "$REPOSITORY/$source" -o "$stage/$panel.conkyrc"
    expected="$(panel_hash "$panel")"
    [[ "$expected" =~ ^[0-9a-f]{64}$ ]] || fail "No valid checksum is configured for panel: $panel"
    verify_download "$stage/$panel.conkyrc" "$expected" "$panel panel"
  done
  python3 -m py_compile "$stage/flash-elliot-widget-data.py"
}
write_default_crypto_config() {
  local path="$APP_DIR/config.json"
  [[ ! -L "$path" ]] || fail "Refusing to overwrite symlinked configuration: $path"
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
content = "\n".join([
    "[Desktop Entry]", "Type=Application", "Version=1.0",
    "Name=FLASH Elliot Desktop Widgets",
    "Comment=Six-window read-only system, network and hardware telemetry HUD",
    'Exec="' + executable.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$') + '" start',
    "Terminal=false", "NoDisplay=true", "X-GNOME-Autostart-enabled=true", "",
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
process_matches_config() {
  local pid="$1" config="$2" command_line
  [[ "$pid" =~ ^[0-9]+$ && -r "/proc/$pid/cmdline" ]] || return 1
  command_line="$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)"
  [[ "$command_line" == *"$config"* ]]
}
stop_pid_for_config() {
  local pid="$1" config="$2" pid_file="$3"
  if ! process_matches_config "$pid" "$config"; then rm -f -- "$pid_file"; return 0; fi
  kill -TERM "$pid" 2>/dev/null || true
  for _ in {1..25}; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.2
  done
  if process_matches_config "$pid" "$config"; then
    warn "Conky PID $pid did not exit after SIGTERM; leaving it untouched."
    return 1
  fi
  rm -f -- "$pid_file"
}
stop_legacy_widgets() {
  if [[ -f "$LEGACY_PID_FILE" && ! -L "$LEGACY_PID_FILE" ]]; then
    local old_pid
    old_pid="$(cat "$LEGACY_PID_FILE" 2>/dev/null || true)"
    stop_pid_for_config "$old_pid" "$LEGACY_CONFIG" "$LEGACY_PID_FILE" || return 1
    log 'Stopped the legacy single-window dashboard.'
  fi
}
start_panel() {
  local panel="$1" config pid_file pid
  config="$(panel_config_path "$panel")"
  pid_file="$PANEL_PID_DIR/$panel.pid"
  [[ -f "$config" && ! -L "$config" ]] || fail "Panel config missing or unsafe: $config"
  if [[ -f "$pid_file" && ! -L "$pid_file" ]]; then
    pid="$(cat "$pid_file" 2>/dev/null || true)"
    if process_matches_config "$pid" "$config"; then log "$panel: already running (PID $pid)."; return 0; fi
    rm -f -- "$pid_file"
  fi
  nohup conky -c "$config" >/dev/null 2>&1 &
  pid=$!
  printf '%s\n' "$pid" > "$pid_file"
  chmod 600 "$pid_file"
  sleep 0.35
  if process_matches_config "$pid" "$config"; then log "$panel: started (PID $pid)."; return 0; fi
  rm -f -- "$pid_file"
  warn "$panel: Conky exited during startup."
  return 1
}
panel_pids() {
  local panel file
  for panel in system network processes hardware storage market; do
    file="$PANEL_PID_DIR/$panel.pid"
    if [[ -f "$file" && ! -L "$file" ]]; then printf '%s %s\n' "$panel" "$(cat "$file" 2>/dev/null || true)"; fi
  done
}
stop_panel() {
  local panel="$1" file config pid
  file="$PANEL_PID_DIR/$panel.pid"
  config="$(panel_config_path "$panel")"
  [[ -f "$file" && ! -L "$file" ]] || return 0
  pid="$(cat "$file" 2>/dev/null || true)"
  stop_pid_for_config "$pid" "$config" "$file"
}
start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -x "$DATA_PROGRAM" ]] || fail 'Telemetry collector missing/not executable. Run install first.'
  mkdir -p "$PANEL_PID_DIR"
  chmod 700 "$CACHE_DIR" "$PANEL_PID_DIR"
  stop_legacy_widgets || fail 'Could not stop the old single-window dashboard.'
  local panel
  for panel in system network processes hardware storage market; do
    if ! start_panel "$panel"; then
      warn 'Panel startup was incomplete; stopping already-started FLASH panels.'
      stop_widgets || true
      fail "Could not start the $panel panel. Check Conky and the panel config."
    fi
  done
  log 'Six separate desktop panels are active.'
  if [[ "$(printenv XDG_SESSION_TYPE || true)" == wayland ]]; then
    log 'Wayland placement depends on compositor support for Conky desktop windows; Xfce/X11 is the primary target.'
  fi
}
stop_widgets() {
  local panel failed=0
  stop_legacy_widgets || failed=1
  for panel in system network processes hardware storage market; do stop_panel "$panel" || failed=1; done
  (( failed == 0 )) || return 1
  log 'All managed FLASH desktop panels stopped.'
}
install_widgets() {
  require_user_session
  is_supported_system
  install_dependencies
  local source_path panel config
  source_path="$(readlink -f -- "$0")"
  [[ -f "$source_path" ]] || fail 'Cannot locate installer source. Download it to a file before running.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"
  mkdir -p "$APP_DIR" "$PANEL_CONFIG_DIR" "$BIN_DIR" "$CACHE_DIR" "$PANEL_PID_DIR"
  chmod 700 "$APP_DIR" "$PANEL_CONFIG_DIR" "$CACHE_DIR" "$PANEL_PID_DIR"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then install -m 0755 "$source_path" "$INSTALLED_CLI"; fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  for panel in system network processes hardware storage market; do
    config="$(panel_config_path "$panel")"
    [[ ! -L "$config" ]] || fail "Refusing to overwrite symlinked panel config: $config"
    if [[ ! -e "$config" ]]; then
      install -m 0600 "$FLASH_WIDGETS_STAGE/$panel.conkyrc" "$config"
    else
      log "Preserving customized $panel panel config."
    fi
  done
  write_default_crypto_config
  write_autostart
  log 'Installed six user-editable panel configs and enabled XDG desktop autostart.'
  log "Panel configs: $PANEL_CONFIG_DIR"
  log "Crypto config: $APP_DIR/config.json"
  start_widgets
}
uninstall_widgets() {
  local purge=0
  if [[ $# -gt 0 && "$1" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop all managed panels; uninstall was not completed.'
  rm -f -- "$AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    log 'Removed panel configuration and telemetry cache (--purge).'
  else
    log 'Preserved panel configuration and telemetry cache. Use uninstall --purge to remove them.'
  fi
  log 'Widget autostart and installed executables removed. APT dependencies were left installed.'
}

COMMAND=install
if [[ $# -gt 0 ]]; then COMMAND="$1"; shift; fi
case "$COMMAND" in
  install) [[ $# -eq 0 ]] || fail 'Usage: install'; install_widgets ;;
  start) [[ $# -eq 0 ]] || fail 'Usage: start'; require_user_session; start_widgets ;;
  stop) [[ $# -eq 0 ]] || fail 'Usage: stop'; stop_widgets ;;
  restart) [[ $# -eq 0 ]] || fail 'Usage: restart'; stop_widgets; start_widgets ;;
  status)
    [[ $# -eq 0 ]] || fail 'Usage: status'
    printf '%s %s\n' "$APP_NAME" "$APP_VERSION"
    printf 'Conky: %s\n' "$(command -v conky || printf 'not installed')"
    printf 'Panel configs: %s\n' "$PANEL_CONFIG_DIR"
    local_running=0
    if [[ -f "$LEGACY_PID_FILE" && ! -L "$LEGACY_PID_FILE" ]] && process_matches_config "$(cat "$LEGACY_PID_FILE" 2>/dev/null || true)" "$LEGACY_CONFIG"; then
      printf 'Legacy panel: running\n'; local_running=1
    fi
    for panel in system network processes hardware storage market; do
      file="$PANEL_PID_DIR/$panel.pid"
      config="$(panel_config_path "$panel")"
      if [[ -f "$file" && ! -L "$file" ]] && process_matches_config "$(cat "$file" 2>/dev/null || true)" "$config"; then
        printf '%-10s running (PID %s)\n' "$panel" "$(cat "$file")"
        local_running=$((local_running + 1))
      else printf '%-10s stopped\n' "$panel"; fi
    done
    printf 'Running panels: %s/6\n' "$local_running"
    ;;
  uninstall) uninstall_widgets "$@" ;;
  help|-h|--help) [[ $# -eq 0 ]] || fail 'Usage: help'; usage ;;
  *) usage >&2; fail "Unknown command: $COMMAND" ;;
esac
