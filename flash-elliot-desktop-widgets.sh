#!/usr/bin/env bash
# FLASH Elliot Desktop Widgets 3.2 — Windows 10 Undercover-compatible HUD.
set -Eeuo pipefail

APP_NAME='FLASH Elliot Desktop Widgets'
APP_VERSION='3.3.0'
REPOSITORY='https://raw.githubusercontent.com/flashhez777/linux-tools/main'
DATA_SHA256='893aa13e040bde27048e2c647c207f603ee5d34c770b121005ef37b867f6509b'
CHAT_SHA256='ad9a5cbe6963e6cd50b9362ed4c4a7190e115c7cd3b84fa207c902a2d65936a3'
CHAT_BRIDGE_SHA256='d7e03506e59e0403137dece6ed6454ca80ea3bb87c2fd5380ee8528c61b6fd3c'
CHATGPT_SDK_COMMIT='0a36fefeb913055c8c7a1a29b63d82b96b2e841a'
PANEL_SYSTEM_SHA256='eea73d31604325e45a07ff8e78df5b4defc1107038e889bb7a2f068da11e3471'
PANEL_NETWORK_SHA256='73e96ba8db0175086d318cb26e54e40c413b9321ca8c170510ab3360fe5463bf'
PANEL_PROCESSES_SHA256='0450b9731dffa56679d6d820842e5feb668de32479e14ceef4801916aea108b1'
PANEL_HARDWARE_SHA256='a491e997ff7c5b932ea8e352d5e72e1a32c399ab17599f45bf3d94fb10b1b0c6'
PANEL_STORAGE_SHA256='7a21992c4d8bb83d1ff09b09c0e13335f6a9a39f01fcab77a7ddc393f4dac57d'
PANEL_MARKET_SHA256='8010cdd5faab1ad13a924809225cbf1f2be1a9b12911a392ec5a7dfdf5be9f9e'
PANEL_SECURITY_SHA256='5f4152963c2225a058656bc2b36a0685b9ec5bb29bb44d82d7ee301fbcf2c8c5'
PANEL_DEVELOPER_SHA256='62398209041d8cb5de99bd34095624c758473a076005513fbb0f77e29938aefd'
PANEL_SYSTEM_V2_SHA256='576aef2a3d08c34bfd861851c7cbb575d0af75f4'
PANEL_NETWORK_V2_SHA256='20c35c1e208ead31081fd0b6cee365b9c4f06ae8'
PANEL_PROCESSES_V2_SHA256='2bd34b447b4d66d26152130a68e615bc13e86aac'
PANEL_HARDWARE_V2_SHA256='91bd814ae20eb4e9810c779811b8e36d2e559808'
PANEL_STORAGE_V2_SHA256='98894aaeb6251ce9a67b3fa67d4a13fa15ce15e4'
PANEL_MARKET_V2_SHA256='bc4cc7644723dfb20865210bdcb01eadfbf66a34'
PANEL_IDS=(system)
LEGACY_PANEL_IDS=(network processes hardware storage market security developer)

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
PACKET_PROGRAM="$BIN_DIR/flash-elliot-packet-monitor.py"
CHAT_PROGRAM="$BIN_DIR/flash-elliot-mini-chat"
CHAT_BRIDGE="$HOME/.local/lib/flash-elliot-widgets/flash-elliot-chatgpt-bridge.mjs"
CHAT_LIB_DIR="$HOME/.local/lib/flash-elliot-widgets"
CHAT_SDK_DIR="$CHAT_LIB_DIR/sdk"
CAPTURE_SERVICE_NAME="flash-elliot-packet-monitor.service"
CACHE_SERVICE_NAME="flash-elliot-widget-cache.service"
SYSTEMD_USER_DIR="$CONFIG_HOME/systemd/user"
SYSTEM_STATE_DIR='/var/lib/flash-elliot-widgets'
SYSTEM_PACKAGE_MANIFEST="$SYSTEM_STATE_DIR/installer-owned-packages"
CAPTURE_UNIT="$SYSTEMD_USER_DIR/$CAPTURE_SERVICE_NAME"
CACHE_UNIT="$SYSTEMD_USER_DIR/$CACHE_SERVICE_NAME"
CHAT_AUTOSTART_FILE="$AUTOSTART_DIR/flash-elliot-mini-chat.desktop"
XFCE_SHORTCUT_PROPERTY="/commands/custom/<Primary><Alt>space"
INSTALLED_CLI="$BIN_DIR/flash-elliot-desktop-widgets"
FLASH_WIDGETS_STAGE=''

cleanup_stage() { [[ -z "$FLASH_WIDGETS_STAGE" ]] || rm -rf -- "$FLASH_WIDGETS_STAGE"; }
trap cleanup_stage EXIT
log()  { printf '[FLASH Widgets] %s\n' "$*" >&2; }
warn() { printf '[FLASH Widgets] WARNING: %s\n' "$*" >&2; }
fail() { printf '[FLASH Widgets] ERROR: %s\n' "$*" >&2; exit 1; }

panel_config_path() {
  case "$1" in
    system|network|processes|hardware|storage|market|security|developer) printf '%s/%s.conf\n' "$PANEL_CONFIG_DIR" "$1" ;;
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
    security) printf 'flash-elliot-widgets-security.conkyrc\n' ;;
    developer) printf 'flash-elliot-widgets-developer.conkyrc\n' ;;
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
    security) printf '%s\n' "$PANEL_SECURITY_SHA256" ;;
    developer) printf '%s\n' "$PANEL_DEVELOPER_SHA256" ;;
    *) return 1 ;;
  esac
}



panel_legacy_hash() {
  case "$1" in
    system) printf '%s\n' "$PANEL_SYSTEM_V2_SHA256" ;;
    network) printf '%s\n' "$PANEL_NETWORK_V2_SHA256" ;;
    processes) printf '%s\n' "$PANEL_PROCESSES_V2_SHA256" ;;
    hardware) printf '%s\n' "$PANEL_HARDWARE_V2_SHA256" ;;
    storage) printf '%s\n' "$PANEL_STORAGE_V2_SHA256" ;;
    market) printf '%s\n' "$PANEL_MARKET_V2_SHA256" ;;
    *) printf '\n' ;;
  esac
}

usage() {
  cat <<'USAGE'
FLASH Elliot Desktop Widgets — minimal local workstation HUD

Usage:
  ./flash-elliot-desktop-widgets.sh install
  ~/.local/bin/flash-elliot-desktop-widgets start|stop|restart|status
  ~/.local/bin/flash-elliot-desktop-widgets uninstall [--purge]
  ~/.local/bin/flash-elliot-desktop-widgets uninstall --all-users --purge [--remove-deps]
  ~/.local/bin/flash-elliot-mini-chat

One compact panel — Windows 10-style Performance view:
  CPU usage, load, memory, swap, temperature when exported, and uptime
  Network throughput for the default-route interface
  Top five local processes by CPU or resident-memory pressure

Performance profile:
  One Conky window; 5-second display refresh
  CPU/memory and network sampling every 5 seconds
  Process ranking every 30 seconds; two bounded workers
  Cache service: nice 10, 2% CPU quota, 96 MiB memory cap
  No packet capture, socket-owner scans, external market polling, hardware
  inventory, developer-tool inventory, journal scans or chat autostart.

Mini-chat remains available on demand. Run it manually to open ChatGPT, Gemini
or DeepSeek. Provider auth remains separate from the monitoring HUD.

Run as your logged-in desktop user, NOT with sudo. Xfce/X11 is the primary
target. The appearance is designed to blend with Kali Undercover Mode but does
not toggle or modify it. Unavailable temperature counters remain unavailable.
The installer stops and retires old panel/packet-capture services. Customized
legacy panels are moved to disabled backup files rather than deleted.
ChatGPT sign-in uses an upstream SDK licensed for noncommercial use only.
Use uninstall --purge to remove this account's configuration and data. Use
uninstall --all-users --purge to remove every local user's FLASH widgets. Add
--remove-deps to purge only packages recorded as installed by this installer.
The uninstaller never removes unrelated Conky configs or changes user groups.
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
package_is_installed() {
  dpkg-query -s "$1" 2>/dev/null | grep -q '^Status: install ok installed
  local node_major=0
  local -a required_packages=() gui_packages=() keyring_packages=()
  command -v conky >/dev/null 2>&1 || required_packages+=(conky-all)
  command -v python3 >/dev/null 2>&1 || required_packages+=(python3)
  if ! python3 -c 'import tkinter' >/dev/null 2>&1; then gui_packages+=(python3-tk); fi
  command -v secret-tool >/dev/null 2>&1 || keyring_packages+=(libsecret-tools gnome-keyring)
  if (( ${#required_packages[@]} + ${#gui_packages[@]} + ${#keyring_packages[@]} == 0 )); then
    log 'Required Conky/Python dependencies are already present.'
  else
    command -v apt-get >/dev/null 2>&1 || {
      (( ${#required_packages[@]} == 0 )) || fail 'APT is required to install Conky/Python dependencies.'
      warn 'APT is unavailable; optional GUI and keyring dependencies were skipped.'
    }
    if command -v apt-get >/dev/null 2>&1; then
      command -v sudo >/dev/null 2>&1 || {
        (( ${#required_packages[@]} == 0 )) || fail 'sudo is required to install Conky/Python dependencies.'
        warn 'sudo is unavailable; optional dependencies were skipped.'
        gui_packages=()
        keyring_packages=()
      }
      if command -v sudo >/dev/null 2>&1; then
        log 'Refreshing APT metadata before installing missing dependencies...'
        if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update; then
          :
        elif (( ${#required_packages[@]} > 0 )); then
          fail 'APT metadata refresh failed; required Conky/Python packages cannot be installed safely.'
        else
          warn 'APT metadata refresh failed; continuing with installed dashboard dependencies.'
          gui_packages=()
          keyring_packages=()
        fi
      fi
      if (( ${#required_packages[@]} > 0 )); then
        log "Installing required dashboard packages: ${required_packages[*]}"
        sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
          install -y --no-install-recommends "${required_packages[@]}" ||
          fail 'Required Conky/Python package installation failed.'
      fi
      if (( ${#gui_packages[@]} > 0 )); then
        apt_try_optional_install 'Python GUI' "${gui_packages[@]}"
      fi
      if (( ${#keyring_packages[@]} > 0 )); then
        apt_try_optional_install 'Secret Service keyring' "${keyring_packages[@]}"
      fi
    fi
  fi
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed.'
  command -v python3 >/dev/null 2>&1 || fail 'Python 3 is not installed.'
  python3 -c 'import tkinter' >/dev/null 2>&1 ||
    warn 'Tkinter is unavailable; the HUD will run, but the on-demand mini-chat GUI cannot start.'
  command -v secret-tool >/dev/null 2>&1 ||
    warn 'Secret Service tools unavailable; provider credentials cannot be stored in the system keyring.'
  if command -v node >/dev/null 2>&1; then
    node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
    [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
    (( node_major >= 22 )) || warn "Node.js $node_major detected. ChatGPT sign-in requires Node.js 22+."
    command -v npm >/dev/null 2>&1 ||
      warn 'npm is unavailable. The installer will not add Kali npm alongside NodeSource Node.js; the ChatGPT SDK build will be skipped.'
  else
    warn 'Node.js unavailable; ChatGPT OAuth SDK will not be installed. Other mini-chat providers remain available.'
  fi
}

verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install."
}
download_assets() {
  local stage="$1" source expected
  command -v curl >/dev/null 2>&1 || fail 'curl is required to fetch verified assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-widget-data.py" -o "$stage/flash-elliot-widget-data.py"
  verify_download "$stage/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-mini-chat.py" -o "$stage/flash-elliot-mini-chat.py"
  verify_download "$stage/flash-elliot-mini-chat.py" "$CHAT_SHA256" 'Mini-chat client'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-chatgpt-bridge.mjs" -o "$stage/flash-elliot-chatgpt-bridge.mjs"
  verify_download "$stage/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE_SHA256" 'ChatGPT sign-in bridge'
  source="$(panel_source_name system)"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/$source" -o "$stage/system.conkyrc"
  expected="$(panel_hash system)"
  verify_download "$stage/system.conkyrc" "$expected" 'Compact system panel'
  python3 -m py_compile "$stage/flash-elliot-widget-data.py" "$stage/flash-elliot-mini-chat.py"
}

install_chatgpt_sdk() {
  local stage="$1" sdk_tmp node_major
  sdk_tmp="$stage/sdk-source"
  command -v node >/dev/null 2>&1 || { warn 'ChatGPT OAuth requires Node.js 22+; API providers remain available.'; return 0; }
  command -v npm >/dev/null 2>&1 || { warn 'npm unavailable; ChatGPT OAuth SDK not installed.'; return 0; }
  node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
  [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
  if (( node_major < 22 )); then
    warn "Node.js $node_major is below the SDK's Node.js 22 requirement; ChatGPT sign-in is disabled."
    return 0
  fi
  mkdir -p "$sdk_tmp" "$stage/chatgpt-sdk"
  log "Fetching official Sign in with ChatGPT DevKit at pinned commit $CHATGPT_SDK_COMMIT..."
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 \
    "https://codeload.github.com/openai/sign-in-with-chatgpt-devkit/tar.gz/$CHATGPT_SDK_COMMIT" \
    -o "$stage/chatgpt-devkit.tar.gz" || { warn 'Could not download the official ChatGPT sign-in SDK.'; return 0; }
  tar -xzf "$stage/chatgpt-devkit.tar.gz" -C "$sdk_tmp" --strip-components=1 --wildcards \
    '*/packages/local/*' '*/tsconfig.base.json' '*/LICENSE' ||
    { warn 'Could not extract the official ChatGPT sign-in SDK.'; return 0; }
  [[ -f "$sdk_tmp/packages/local/src/index.ts" && -f "$sdk_tmp/tsconfig.base.json" && -f "$sdk_tmp/LICENSE" ]] ||
    { warn 'Pinned ChatGPT SDK archive was incomplete.'; return 0; }
  cp -a "$sdk_tmp/packages/local" "$stage/chatgpt-sdk/local"
  cp "$sdk_tmp/tsconfig.base.json" "$stage/chatgpt-sdk/tsconfig.base.json"
  cp "$sdk_tmp/LICENSE" "$stage/chatgpt-sdk/LICENSE"
  sed -i 's#../../tsconfig.base.json#../tsconfig.base.json#' "$stage/chatgpt-sdk/local/tsconfig.json"
  cat > "$stage/chatgpt-sdk/package.json" <<'JSON'
{
  "name": "flash-elliot-chatgpt-sdk-runtime",
  "private": true,
  "type": "module",
  "dependencies": {
    "jose": "^6.1.0",
    "openai": "^7.21.0",
    "proper-lockfile": "^4.1.2"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "@types/proper-lockfile": "^4.1.4",
    "typescript": "^7.0.2"
  }
}
JSON
  if ! npm install --prefix "$stage/chatgpt-sdk" --no-audit --no-fund --ignore-scripts; then
    warn 'ChatGPT SDK dependencies could not be installed; other providers remain available.'
    return 0
  fi
  if ! npm exec --prefix "$stage/chatgpt-sdk" -- tsc --project "$stage/chatgpt-sdk/local/tsconfig.json"; then
    warn 'ChatGPT SDK compilation failed; other providers remain available.'
    return 0
  fi
  install -d "$CHAT_LIB_DIR"
  [[ ! -L "$CHAT_SDK_DIR" ]] || fail "Refusing to replace symlinked SDK directory: $CHAT_SDK_DIR"
  local previous="$CHAT_LIB_DIR/sdk.previous"
  [[ ! -L "$previous" ]] || fail "Refusing to replace symlinked SDK backup: $previous"
  rm -rf -- "$previous"
  [[ ! -e "$CHAT_SDK_DIR" ]] || mv "$CHAT_SDK_DIR" "$previous"
  if mv "$stage/chatgpt-sdk" "$CHAT_SDK_DIR"; then
    rm -rf -- "$previous"
    log 'Official ChatGPT sign-in SDK installed and compiled.'
  else
    [[ ! -e "$previous" ]] || mv "$previous" "$CHAT_SDK_DIR"
    warn 'Could not activate ChatGPT SDK; other providers remain available.'
  fi
}


write_cache_service() {
  mkdir -p "$SYSTEMD_USER_DIR"
  [[ ! -L "$CACHE_UNIT" ]] || fail "Refusing to overwrite symlinked cache unit: $CACHE_UNIT"
  python3 - "$CACHE_UNIT" "$DATA_PROGRAM" "$CACHE_DIR" "$CONFIG_HOME" <<'PY'
import os
import sys
import tempfile
unit, program, cache, config = sys.argv[1:]
home = os.path.expanduser("~")
def q(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "") + '"'
content = "\n".join([
    "[Unit]",
    "Description=FLASH Elliot shared telemetry cache",
    "After=default.target",
    "",
    "[Service]",
    "Type=simple",
    "ExecStart=" + q(sys.executable) + " " + q(program) + " serve",
    "Restart=always",
    "RestartSec=2",
    "StartLimitIntervalSec=0",
    "UMask=0077",
    "Environment=" + q("HOME=" + home),
    "Environment=" + q("XDG_CACHE_HOME=" + os.path.dirname(cache)),
    "Environment=" + q("XDG_CONFIG_HOME=" + config),
    "NoNewPrivileges=yes",
    "ProtectSystem=strict",
    "ReadWritePaths=" + q(cache),
    "ProtectKernelTunables=yes",
    "ProtectControlGroups=yes",
    "MemoryMax=96M",
    "CPUQuota=2%",
    "CPUWeight=10",
    "IOWeight=10",
    "Nice=10",
    "TasksMax=8",
    "KillMode=control-group",
    "TimeoutStopSec=5",
    "StandardOutput=journal",
    "StandardError=journal",
    "",
    "[Install]",
    "WantedBy=default.target",
    "",
])
os.makedirs(os.path.dirname(unit), mode=0o700, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".flash-cache.", dir=os.path.dirname(unit), text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(temporary, 0o600)
    os.replace(temporary, unit)
except Exception:
    try: os.unlink(temporary)
    except OSError: pass
    raise
PY
}
start_background_services() {
  command -v systemctl >/dev/null 2>&1 || { warn 'systemd user manager unavailable; telemetry will warm only when Conky requests it.'; return 0; }
  systemctl --user daemon-reload >/dev/null 2>&1 || { warn 'systemd user manager is unavailable in this graphical session.'; return 0; }
  if systemctl --user enable --now "$CACHE_SERVICE_NAME" >/dev/null 2>&1; then
    log 'Low-priority telemetry cache service is active.'
  else
    warn 'Could not start the shared telemetry cache; Conky will show cache-warming messages.'
  fi
}
stop_background_services() {
  command -v systemctl >/dev/null 2>&1 || return 0
  systemctl --user stop "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
}
remove_background_services() {
  command -v systemctl >/dev/null 2>&1 || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  rm -f -- "$CAPTURE_UNIT" "$CACHE_UNIT"
}
remove_chat_autostart() {
  rm -f -- "$CHAT_AUTOSTART_FILE"
  if command -v xfconf-query >/dev/null 2>&1; then
    local current_shortcut
    current_shortcut="$(xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" 2>/dev/null || true)"
    if [[ "$current_shortcut" == "$CHAT_PROGRAM --toggle" ]]; then
      xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" --reset >/dev/null 2>&1 || true
    fi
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
    "Comment=Single low-overhead CPU, memory, network and process HUD",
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
  nohup nice -n 10 conky -c "$config" >/dev/null 2>&1 &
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
  for panel in "${PANEL_IDS[@]}"; do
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
stop_obsolete_panels() {
  local panel failed=0
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
}
backup_active_system_panel() {
  local config="$1" backup suffix=1
  [[ -e "$config" || -L "$config" ]] || return 0
  [[ ! -L "$config" ]] || fail "Refusing to move symlinked system panel config: $config"
  [[ -f "$config" ]] || fail "Existing system panel config is not a regular file: $config"
  backup="$config.pre-v3.1.bak"
  while [[ -e "$backup" || -L "$backup" ]]; do
    backup="$config.pre-v3.1.bak.$suffix"
    suffix=$((suffix + 1))
  done
  mv -- "$config" "$backup"
  log "Saved previous system panel config: $backup"
}
cleanup_obsolete_panel_configs() {
  local panel config current_hash old_hash expected destination suffix
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    config="$(panel_config_path "$panel")"
    if [[ -L "$config" ]]; then
      warn "Preserving symlinked legacy config without following it: $config"
    elif [[ -f "$config" ]]; then
      current_hash="$(sha256sum "$config" | awk '{print $1}')"
      old_hash="$(panel_legacy_hash "$panel")"
      expected="$(panel_hash "$panel")"
      if [[ "$current_hash" == "$expected" || ( -n "$old_hash" && "$current_hash" == "$old_hash" ) ]]; then
        rm -f -- "$config"
        log "Removed obsolete managed $panel panel."
      else
        destination="$config.disabled"
        suffix=1
        while [[ -e "$destination" || -L "$destination" ]]; do
          destination="$config.disabled.$suffix"
          suffix=$((suffix + 1))
        done
        mv -- "$config" "$destination"
        warn "Disabled obsolete customized $panel panel and preserved it at $destination"
      fi
    fi
    rm -f -- "$PANEL_PID_DIR/$panel.pid"
  done
  rm -f -- "$PACKET_PROGRAM" "$CACHE_DIR/packet-state.json" \
    "$CACHE_DIR/packet-metadata.jsonl" "$CACHE_DIR/packet-metadata.jsonl.1"
}
start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -x "$DATA_PROGRAM" ]] || fail 'Telemetry collector missing/not executable. Run install first.'
  mkdir -p "$PANEL_PID_DIR" "$CACHE_DIR"
  chmod 700 "$CACHE_DIR" "$PANEL_PID_DIR"
  stop_legacy_widgets || fail 'Could not stop the old single-window dashboard.'
  stop_obsolete_panels || fail 'Could not stop all obsolete FLASH panels.'
  start_background_services
  local panel
  for panel in "${PANEL_IDS[@]}"; do
    if ! start_panel "$panel"; then
      warn 'Panel startup was incomplete; stopping already-started FLASH panels.'
      stop_widgets || true
      fail "Could not start the $panel panel. Check Conky and the panel config."
    fi
  done
  log 'One compact, low-priority desktop HUD is active.'
  if [[ "$(printenv XDG_SESSION_TYPE || true)" == wayland ]]; then
    log 'Wayland placement depends on compositor support for Conky desktop windows; Xfce/X11 is the primary target.'
  fi
}
stop_widgets() {
  local panel failed=0
  stop_background_services
  stop_legacy_widgets || failed=1
  for panel in "${PANEL_IDS[@]}" "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
  log 'Compact HUD and all obsolete FLASH panels/background capture services stopped.'
}
install_widgets() {
  require_user_session
  is_supported_system
  stop_widgets || fail 'Could not stop the previous FLASH widget processes safely.'
  remove_background_services
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  rm -f -- "$CHAT_AUTOSTART_FILE"
  install_dependencies
  local source_path config
  source_path="$(readlink -f -- "$0")"
  [[ -f "$source_path" ]] || fail 'Cannot locate installer source. Download it to a file before running.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"
  mkdir -p "$APP_DIR" "$PANEL_CONFIG_DIR" "$BIN_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  chmod 700 "$APP_DIR" "$PANEL_CONFIG_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then install -m 0755 "$source_path" "$INSTALLED_CLI"; fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  rm -f -- "$PACKET_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-mini-chat.py" "$CHAT_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE"
  install_chatgpt_sdk "$FLASH_WIDGETS_STAGE"
  config="$(panel_config_path system)"
  [[ ! -L "$config" ]] || fail "Refusing to overwrite symlinked panel config: $config"
  backup_active_system_panel "$config"
  install -m 0600 "$FLASH_WIDGETS_STAGE/system.conkyrc" "$config"
  log 'Activated the compact 5-second system panel.'
  cleanup_obsolete_panel_configs
  write_cache_service
  write_autostart
  log 'Installed one compact telemetry panel and retained mini-chat for manual launch.'
  log "Panel config: $config"
  log "Mini-chat command: $CHAT_PROGRAM"
  start_widgets
}
uninstall_widgets() {
  local purge=0
  if [[ $# -gt 0 && "$1" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop all managed panels and services; uninstall was not completed.'
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  remove_background_services
  remove_chat_autostart
  rm -f -- "$AUTOSTART_FILE" "$CHAT_AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM" "$PACKET_PROGRAM" "$CHAT_PROGRAM" "$CHAT_BRIDGE"
  [[ ! -L "$CHAT_LIB_DIR" ]] || fail "Refusing to remove symlinked chat library directory: $CHAT_LIB_DIR"
  rm -rf -- "$CHAT_LIB_DIR"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    if command -v secret-tool >/dev/null 2>&1; then
      secret-tool clear service flash-elliot-mini-chat account deepseek-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat account gemini-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat item oauth-encryption-key >/dev/null 2>&1 || true
    fi
    log 'Removed app settings, telemetry cache, encrypted local OAuth state, and provider keyring entries (--purge).'
  else
    log 'Preserved compact panel configuration, provider settings and OAuth state. Use uninstall --purge to remove local data and keyring secrets.'
  fi
  log 'FLASH HUD and mini-chat executables removed. APT dependencies and the wireshark group were left unchanged.'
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
    printf 'Panel config: %s\n' "$(panel_config_path system)"
    running=0
    file="$PANEL_PID_DIR/system.pid"
    config="$(panel_config_path system)"
    if [[ -f "$file" && ! -L "$file" ]] && process_matches_config "$(cat "$file" 2>/dev/null || true)" "$config"; then
      printf 'Compact HUD: running (PID %s)\n' "$(cat "$file")"
      running=1
    else
      printf 'Compact HUD: stopped\n'
    fi
    printf 'Running panels: %s/1\n' "$running"
    printf 'Telemetry cache service: %s\n' "$(systemctl --user is-active "$CACHE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Packet capture service: %s\n' "$(systemctl --user is-active "$CAPTURE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Mini-chat: %s\n' "$(if [[ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/flash-elliot-mini-chat.sock" ]]; then printf 'running'; else printf 'stopped/on-demand'; fi)"
    ;;
  uninstall) uninstall_widgets "$@" ;;
  help|-h|--help) [[ $# -eq 0 ]] || fail 'Usage: help'; usage ;;
  *) usage >&2; fail "Unknown command: $COMMAND" ;;
esac

}

record_installer_owned_packages() {
  local package
  (( $# > 0 )) || return 0
  command -v sudo >/dev/null 2>&1 || { warn 'Could not record APT ownership: sudo is unavailable.'; return 0; }
  sudo test ! -L "$SYSTEM_STATE_DIR" 2>/dev/null || { warn 'Unsafe APT state directory; not recording ownership.'; return 0; }
  sudo install -d -m 0755 "$SYSTEM_STATE_DIR" || { warn 'Could not create APT ownership directory.'; return 0; }
  sudo test ! -L "$SYSTEM_PACKAGE_MANIFEST" 2>/dev/null || { warn 'Unsafe APT ownership manifest; not recording ownership.'; return 0; }
  for package in "$@"; do
    case "$package" in conky-all|python3-tk|libsecret-tools|gnome-keyring) ;; *) continue ;; esac
    if package_is_installed "$package"; then
      printf '%s\n' "$package" | sudo tee -a "$SYSTEM_PACKAGE_MANIFEST" >/dev/null || { warn 'Could not persist APT package ownership.'; return 0; }
    fi
  done
  sudo sort -u "$SYSTEM_PACKAGE_MANIFEST" -o "$SYSTEM_PACKAGE_MANIFEST" && sudo chmod 0644 "$SYSTEM_PACKAGE_MANIFEST" || warn 'Could not normalize APT ownership manifest.'
}

apt_try_optional_install() {
  local label="$1" output status
  shift
  (( $# > 0 )) || return 0
  output="$(mktemp)"
  if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
      install -y --no-install-recommends "$@" >"$output" 2>&1; then
    cat "$output"
    rm -f -- "$output"
    return 0
  else
    status=$?
    tail -n 18 "$output" >&2 || true
    rm -f -- "$output"
    warn "Optional $label dependencies were not installed (APT exit $status). The related feature will remain unavailable; the dashboard installation will continue."
    return 0
  fi
}

install_dependencies() {
  local node_major=0
  local -a required_packages=() gui_packages=() keyring_packages=()
  command -v conky >/dev/null 2>&1 || required_packages+=(conky-all)
  command -v python3 >/dev/null 2>&1 || required_packages+=(python3)
  if ! python3 -c 'import tkinter' >/dev/null 2>&1; then gui_packages+=(python3-tk); fi
  command -v secret-tool >/dev/null 2>&1 || keyring_packages+=(libsecret-tools gnome-keyring)
  if (( ${#required_packages[@]} + ${#gui_packages[@]} + ${#keyring_packages[@]} == 0 )); then
    log 'Required Conky/Python dependencies are already present.'
  else
    command -v apt-get >/dev/null 2>&1 || {
      (( ${#required_packages[@]} == 0 )) || fail 'APT is required to install Conky/Python dependencies.'
      warn 'APT is unavailable; optional GUI and keyring dependencies were skipped.'
    }
    if command -v apt-get >/dev/null 2>&1; then
      command -v sudo >/dev/null 2>&1 || {
        (( ${#required_packages[@]} == 0 )) || fail 'sudo is required to install Conky/Python dependencies.'
        warn 'sudo is unavailable; optional dependencies were skipped.'
        gui_packages=()
        keyring_packages=()
      }
      if command -v sudo >/dev/null 2>&1; then
        log 'Refreshing APT metadata before installing missing dependencies...'
        if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update; then
          :
        elif (( ${#required_packages[@]} > 0 )); then
          fail 'APT metadata refresh failed; required Conky/Python packages cannot be installed safely.'
        else
          warn 'APT metadata refresh failed; continuing with installed dashboard dependencies.'
          gui_packages=()
          keyring_packages=()
        fi
      fi
      if (( ${#required_packages[@]} > 0 )); then
        log "Installing required dashboard packages: ${required_packages[*]}"
        sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
          install -y --no-install-recommends "${required_packages[@]}" ||
          fail 'Required Conky/Python package installation failed.'
      fi
      if (( ${#gui_packages[@]} > 0 )); then
        apt_try_optional_install 'Python GUI' "${gui_packages[@]}"
      fi
      if (( ${#keyring_packages[@]} > 0 )); then
        apt_try_optional_install 'Secret Service keyring' "${keyring_packages[@]}"
      fi
    fi
  fi
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed.'
  command -v python3 >/dev/null 2>&1 || fail 'Python 3 is not installed.'
  python3 -c 'import tkinter' >/dev/null 2>&1 ||
    warn 'Tkinter is unavailable; the HUD will run, but the on-demand mini-chat GUI cannot start.'
  command -v secret-tool >/dev/null 2>&1 ||
    warn 'Secret Service tools unavailable; provider credentials cannot be stored in the system keyring.'
  if command -v node >/dev/null 2>&1; then
    node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
    [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
    (( node_major >= 22 )) || warn "Node.js $node_major detected. ChatGPT sign-in requires Node.js 22+."
    command -v npm >/dev/null 2>&1 ||
      warn 'npm is unavailable. The installer will not add Kali npm alongside NodeSource Node.js; the ChatGPT SDK build will be skipped.'
  else
    warn 'Node.js unavailable; ChatGPT OAuth SDK will not be installed. Other mini-chat providers remain available.'
  fi
}

verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install."
}
download_assets() {
  local stage="$1" source expected
  command -v curl >/dev/null 2>&1 || fail 'curl is required to fetch verified assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-widget-data.py" -o "$stage/flash-elliot-widget-data.py"
  verify_download "$stage/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-mini-chat.py" -o "$stage/flash-elliot-mini-chat.py"
  verify_download "$stage/flash-elliot-mini-chat.py" "$CHAT_SHA256" 'Mini-chat client'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-chatgpt-bridge.mjs" -o "$stage/flash-elliot-chatgpt-bridge.mjs"
  verify_download "$stage/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE_SHA256" 'ChatGPT sign-in bridge'
  source="$(panel_source_name system)"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/$source" -o "$stage/system.conkyrc"
  expected="$(panel_hash system)"
  verify_download "$stage/system.conkyrc" "$expected" 'Compact system panel'
  python3 -m py_compile "$stage/flash-elliot-widget-data.py" "$stage/flash-elliot-mini-chat.py"
}

install_chatgpt_sdk() {
  local stage="$1" sdk_tmp node_major
  sdk_tmp="$stage/sdk-source"
  command -v node >/dev/null 2>&1 || { warn 'ChatGPT OAuth requires Node.js 22+; API providers remain available.'; return 0; }
  command -v npm >/dev/null 2>&1 || { warn 'npm unavailable; ChatGPT OAuth SDK not installed.'; return 0; }
  node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
  [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
  if (( node_major < 22 )); then
    warn "Node.js $node_major is below the SDK's Node.js 22 requirement; ChatGPT sign-in is disabled."
    return 0
  fi
  mkdir -p "$sdk_tmp" "$stage/chatgpt-sdk"
  log "Fetching official Sign in with ChatGPT DevKit at pinned commit $CHATGPT_SDK_COMMIT..."
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 \
    "https://codeload.github.com/openai/sign-in-with-chatgpt-devkit/tar.gz/$CHATGPT_SDK_COMMIT" \
    -o "$stage/chatgpt-devkit.tar.gz" || { warn 'Could not download the official ChatGPT sign-in SDK.'; return 0; }
  tar -xzf "$stage/chatgpt-devkit.tar.gz" -C "$sdk_tmp" --strip-components=1 --wildcards \
    '*/packages/local/*' '*/tsconfig.base.json' '*/LICENSE' ||
    { warn 'Could not extract the official ChatGPT sign-in SDK.'; return 0; }
  [[ -f "$sdk_tmp/packages/local/src/index.ts" && -f "$sdk_tmp/tsconfig.base.json" && -f "$sdk_tmp/LICENSE" ]] ||
    { warn 'Pinned ChatGPT SDK archive was incomplete.'; return 0; }
  cp -a "$sdk_tmp/packages/local" "$stage/chatgpt-sdk/local"
  cp "$sdk_tmp/tsconfig.base.json" "$stage/chatgpt-sdk/tsconfig.base.json"
  cp "$sdk_tmp/LICENSE" "$stage/chatgpt-sdk/LICENSE"
  sed -i 's#../../tsconfig.base.json#../tsconfig.base.json#' "$stage/chatgpt-sdk/local/tsconfig.json"
  cat > "$stage/chatgpt-sdk/package.json" <<'JSON'
{
  "name": "flash-elliot-chatgpt-sdk-runtime",
  "private": true,
  "type": "module",
  "dependencies": {
    "jose": "^6.1.0",
    "openai": "^7.21.0",
    "proper-lockfile": "^4.1.2"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "@types/proper-lockfile": "^4.1.4",
    "typescript": "^7.0.2"
  }
}
JSON
  if ! npm install --prefix "$stage/chatgpt-sdk" --no-audit --no-fund --ignore-scripts; then
    warn 'ChatGPT SDK dependencies could not be installed; other providers remain available.'
    return 0
  fi
  if ! npm exec --prefix "$stage/chatgpt-sdk" -- tsc --project "$stage/chatgpt-sdk/local/tsconfig.json"; then
    warn 'ChatGPT SDK compilation failed; other providers remain available.'
    return 0
  fi
  install -d "$CHAT_LIB_DIR"
  [[ ! -L "$CHAT_SDK_DIR" ]] || fail "Refusing to replace symlinked SDK directory: $CHAT_SDK_DIR"
  local previous="$CHAT_LIB_DIR/sdk.previous"
  [[ ! -L "$previous" ]] || fail "Refusing to replace symlinked SDK backup: $previous"
  rm -rf -- "$previous"
  [[ ! -e "$CHAT_SDK_DIR" ]] || mv "$CHAT_SDK_DIR" "$previous"
  if mv "$stage/chatgpt-sdk" "$CHAT_SDK_DIR"; then
    rm -rf -- "$previous"
    log 'Official ChatGPT sign-in SDK installed and compiled.'
  else
    [[ ! -e "$previous" ]] || mv "$previous" "$CHAT_SDK_DIR"
    warn 'Could not activate ChatGPT SDK; other providers remain available.'
  fi
}


write_cache_service() {
  mkdir -p "$SYSTEMD_USER_DIR"
  [[ ! -L "$CACHE_UNIT" ]] || fail "Refusing to overwrite symlinked cache unit: $CACHE_UNIT"
  python3 - "$CACHE_UNIT" "$DATA_PROGRAM" "$CACHE_DIR" "$CONFIG_HOME" <<'PY'
import os
import sys
import tempfile
unit, program, cache, config = sys.argv[1:]
home = os.path.expanduser("~")
def q(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "") + '"'
content = "\n".join([
    "[Unit]",
    "Description=FLASH Elliot shared telemetry cache",
    "After=default.target",
    "",
    "[Service]",
    "Type=simple",
    "ExecStart=" + q(sys.executable) + " " + q(program) + " serve",
    "Restart=always",
    "RestartSec=2",
    "StartLimitIntervalSec=0",
    "UMask=0077",
    "Environment=" + q("HOME=" + home),
    "Environment=" + q("XDG_CACHE_HOME=" + os.path.dirname(cache)),
    "Environment=" + q("XDG_CONFIG_HOME=" + config),
    "NoNewPrivileges=yes",
    "ProtectSystem=strict",
    "ReadWritePaths=" + q(cache),
    "ProtectKernelTunables=yes",
    "ProtectControlGroups=yes",
    "MemoryMax=96M",
    "CPUQuota=2%",
    "CPUWeight=10",
    "IOWeight=10",
    "Nice=10",
    "TasksMax=8",
    "KillMode=control-group",
    "TimeoutStopSec=5",
    "StandardOutput=journal",
    "StandardError=journal",
    "",
    "[Install]",
    "WantedBy=default.target",
    "",
])
os.makedirs(os.path.dirname(unit), mode=0o700, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".flash-cache.", dir=os.path.dirname(unit), text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(temporary, 0o600)
    os.replace(temporary, unit)
except Exception:
    try: os.unlink(temporary)
    except OSError: pass
    raise
PY
}
start_background_services() {
  command -v systemctl >/dev/null 2>&1 || { warn 'systemd user manager unavailable; telemetry will warm only when Conky requests it.'; return 0; }
  systemctl --user daemon-reload >/dev/null 2>&1 || { warn 'systemd user manager is unavailable in this graphical session.'; return 0; }
  if systemctl --user enable --now "$CACHE_SERVICE_NAME" >/dev/null 2>&1; then
    log 'Low-priority telemetry cache service is active.'
  else
    warn 'Could not start the shared telemetry cache; Conky will show cache-warming messages.'
  fi
}
stop_background_services() {
  command -v systemctl >/dev/null 2>&1 || return 0
  systemctl --user stop "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
}
remove_background_services() {
  command -v systemctl >/dev/null 2>&1 || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  rm -f -- "$CAPTURE_UNIT" "$CACHE_UNIT"
}
remove_chat_autostart() {
  rm -f -- "$CHAT_AUTOSTART_FILE"
  if command -v xfconf-query >/dev/null 2>&1; then
    local current_shortcut
    current_shortcut="$(xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" 2>/dev/null || true)"
    if [[ "$current_shortcut" == "$CHAT_PROGRAM --toggle" ]]; then
      xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" --reset >/dev/null 2>&1 || true
    fi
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
    "Comment=Single low-overhead CPU, memory, network and process HUD",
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
  nohup nice -n 10 conky -c "$config" >/dev/null 2>&1 &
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
  for panel in "${PANEL_IDS[@]}"; do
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
stop_obsolete_panels() {
  local panel failed=0
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
}
backup_active_system_panel() {
  local config="$1" backup suffix=1
  [[ -e "$config" || -L "$config" ]] || return 0
  [[ ! -L "$config" ]] || fail "Refusing to move symlinked system panel config: $config"
  [[ -f "$config" ]] || fail "Existing system panel config is not a regular file: $config"
  backup="$config.pre-v3.1.bak"
  while [[ -e "$backup" || -L "$backup" ]]; do
    backup="$config.pre-v3.1.bak.$suffix"
    suffix=$((suffix + 1))
  done
  mv -- "$config" "$backup"
  log "Saved previous system panel config: $backup"
}
cleanup_obsolete_panel_configs() {
  local panel config current_hash old_hash expected destination suffix
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    config="$(panel_config_path "$panel")"
    if [[ -L "$config" ]]; then
      warn "Preserving symlinked legacy config without following it: $config"
    elif [[ -f "$config" ]]; then
      current_hash="$(sha256sum "$config" | awk '{print $1}')"
      old_hash="$(panel_legacy_hash "$panel")"
      expected="$(panel_hash "$panel")"
      if [[ "$current_hash" == "$expected" || ( -n "$old_hash" && "$current_hash" == "$old_hash" ) ]]; then
        rm -f -- "$config"
        log "Removed obsolete managed $panel panel."
      else
        destination="$config.disabled"
        suffix=1
        while [[ -e "$destination" || -L "$destination" ]]; do
          destination="$config.disabled.$suffix"
          suffix=$((suffix + 1))
        done
        mv -- "$config" "$destination"
        warn "Disabled obsolete customized $panel panel and preserved it at $destination"
      fi
    fi
    rm -f -- "$PANEL_PID_DIR/$panel.pid"
  done
  rm -f -- "$PACKET_PROGRAM" "$CACHE_DIR/packet-state.json" \
    "$CACHE_DIR/packet-metadata.jsonl" "$CACHE_DIR/packet-metadata.jsonl.1"
}
start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -x "$DATA_PROGRAM" ]] || fail 'Telemetry collector missing/not executable. Run install first.'
  mkdir -p "$PANEL_PID_DIR" "$CACHE_DIR"
  chmod 700 "$CACHE_DIR" "$PANEL_PID_DIR"
  stop_legacy_widgets || fail 'Could not stop the old single-window dashboard.'
  stop_obsolete_panels || fail 'Could not stop all obsolete FLASH panels.'
  start_background_services
  local panel
  for panel in "${PANEL_IDS[@]}"; do
    if ! start_panel "$panel"; then
      warn 'Panel startup was incomplete; stopping already-started FLASH panels.'
      stop_widgets || true
      fail "Could not start the $panel panel. Check Conky and the panel config."
    fi
  done
  log 'One compact, low-priority desktop HUD is active.'
  if [[ "$(printenv XDG_SESSION_TYPE || true)" == wayland ]]; then
    log 'Wayland placement depends on compositor support for Conky desktop windows; Xfce/X11 is the primary target.'
  fi
}
stop_widgets() {
  local panel failed=0
  stop_background_services
  stop_legacy_widgets || failed=1
  for panel in "${PANEL_IDS[@]}" "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
  log 'Compact HUD and all obsolete FLASH panels/background capture services stopped.'
}
install_widgets() {
  require_user_session
  is_supported_system
  stop_widgets || fail 'Could not stop the previous FLASH widget processes safely.'
  remove_background_services
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  rm -f -- "$CHAT_AUTOSTART_FILE"
  install_dependencies
  local source_path config
  source_path="$(readlink -f -- "$0")"
  [[ -f "$source_path" ]] || fail 'Cannot locate installer source. Download it to a file before running.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"
  mkdir -p "$APP_DIR" "$PANEL_CONFIG_DIR" "$BIN_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  chmod 700 "$APP_DIR" "$PANEL_CONFIG_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then install -m 0755 "$source_path" "$INSTALLED_CLI"; fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  rm -f -- "$PACKET_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-mini-chat.py" "$CHAT_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE"
  install_chatgpt_sdk "$FLASH_WIDGETS_STAGE"
  config="$(panel_config_path system)"
  [[ ! -L "$config" ]] || fail "Refusing to overwrite symlinked panel config: $config"
  backup_active_system_panel "$config"
  install -m 0600 "$FLASH_WIDGETS_STAGE/system.conkyrc" "$config"
  log 'Activated the compact 5-second system panel.'
  cleanup_obsolete_panel_configs
  write_cache_service
  write_autostart
  log 'Installed one compact telemetry panel and retained mini-chat for manual launch.'
  log "Panel config: $config"
  log "Mini-chat command: $CHAT_PROGRAM"
  start_widgets
}
uninstall_widgets() {
  local purge=0
  if [[ $# -gt 0 && "$1" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop all managed panels and services; uninstall was not completed.'
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  remove_background_services
  remove_chat_autostart
  rm -f -- "$AUTOSTART_FILE" "$CHAT_AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM" "$PACKET_PROGRAM" "$CHAT_PROGRAM" "$CHAT_BRIDGE"
  [[ ! -L "$CHAT_LIB_DIR" ]] || fail "Refusing to remove symlinked chat library directory: $CHAT_LIB_DIR"
  rm -rf -- "$CHAT_LIB_DIR"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    if command -v secret-tool >/dev/null 2>&1; then
      secret-tool clear service flash-elliot-mini-chat account deepseek-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat account gemini-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat item oauth-encryption-key >/dev/null 2>&1 || true
    fi
    log 'Removed app settings, telemetry cache, encrypted local OAuth state, and provider keyring entries (--purge).'
  else
    log 'Preserved compact panel configuration, provider settings and OAuth state. Use uninstall --purge to remove local data and keyring secrets.'
  fi
  log 'FLASH HUD and mini-chat executables removed. APT dependencies and the wireshark group were left unchanged.'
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
    printf 'Panel config: %s\n' "$(panel_config_path system)"
    running=0
    file="$PANEL_PID_DIR/system.pid"
    config="$(panel_config_path system)"
    if [[ -f "$file" && ! -L "$file" ]] && process_matches_config "$(cat "$file" 2>/dev/null || true)" "$config"; then
      printf 'Compact HUD: running (PID %s)\n' "$(cat "$file")"
      running=1
    else
      printf 'Compact HUD: stopped\n'
    fi
    printf 'Running panels: %s/1\n' "$running"
    printf 'Telemetry cache service: %s\n' "$(systemctl --user is-active "$CACHE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Packet capture service: %s\n' "$(systemctl --user is-active "$CAPTURE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Mini-chat: %s\n' "$(if [[ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/flash-elliot-mini-chat.sock" ]]; then printf 'running'; else printf 'stopped/on-demand'; fi)"
    ;;
  uninstall) uninstall_widgets "$@" ;;
  help|-h|--help) [[ $# -eq 0 ]] || fail 'Usage: help'; usage ;;
  *) usage >&2; fail "Unknown command: $COMMAND" ;;
esac

}

record_installer_owned_packages() {
  local package
  (( $# > 0 )) || return 0
  command -v sudo >/dev/null 2>&1 || { warn 'Could not record APT ownership: sudo is unavailable.'; return 0; }
  sudo test ! -L "$SYSTEM_STATE_DIR" 2>/dev/null || { warn 'Unsafe APT state directory; not recording ownership.'; return 0; }
  sudo install -d -m 0755 "$SYSTEM_STATE_DIR" || { warn 'Could not create APT ownership directory.'; return 0; }
  sudo test ! -L "$SYSTEM_PACKAGE_MANIFEST" 2>/dev/null || { warn 'Unsafe APT ownership manifest; not recording ownership.'; return 0; }
  for package in "$@"; do
    case "$package" in conky-all|python3-tk|libsecret-tools|gnome-keyring) ;; *) continue ;; esac
    if package_is_installed "$package"; then
      printf '%s\n' "$package" | sudo tee -a "$SYSTEM_PACKAGE_MANIFEST" >/dev/null || { warn 'Could not persist APT package ownership.'; return 0; }
    fi
  done
  sudo sort -u "$SYSTEM_PACKAGE_MANIFEST" -o "$SYSTEM_PACKAGE_MANIFEST" && sudo chmod 0644 "$SYSTEM_PACKAGE_MANIFEST" || warn 'Could not normalize APT ownership manifest.'
}

apt_try_optional_install() {
  local label="$1" output status package
  local -a newly_installed=()
  shift
  (( $# > 0 )) || return 0
  for package in "$@"; do package_is_installed "$package" || newly_installed+=("$package"); done
  output="$(mktemp)"
  if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
      install -y --no-install-recommends "$@" >"$output" 2>&1; then
    cat "$output"
    rm -f -- "$output"
    record_installer_owned_packages "${newly_installed[@]}"
    return 0
  else
    status=$?
    tail -n 18 "$output" >&2 || true
    rm -f -- "$output"
    warn "Optional $label dependencies were not installed (APT exit $status). The related feature will remain unavailable; the dashboard installation will continue."
    return 0
  fi
}

install_dependencies() {
  local node_major=0
  local -a required_packages=() gui_packages=() keyring_packages=()
  command -v conky >/dev/null 2>&1 || required_packages+=(conky-all)
  command -v python3 >/dev/null 2>&1 || required_packages+=(python3)
  if ! python3 -c 'import tkinter' >/dev/null 2>&1; then gui_packages+=(python3-tk); fi
  command -v secret-tool >/dev/null 2>&1 || keyring_packages+=(libsecret-tools gnome-keyring)
  if (( ${#required_packages[@]} + ${#gui_packages[@]} + ${#keyring_packages[@]} == 0 )); then
    log 'Required Conky/Python dependencies are already present.'
  else
    command -v apt-get >/dev/null 2>&1 || {
      (( ${#required_packages[@]} == 0 )) || fail 'APT is required to install Conky/Python dependencies.'
      warn 'APT is unavailable; optional GUI and keyring dependencies were skipped.'
    }
    if command -v apt-get >/dev/null 2>&1; then
      command -v sudo >/dev/null 2>&1 || {
        (( ${#required_packages[@]} == 0 )) || fail 'sudo is required to install Conky/Python dependencies.'
        warn 'sudo is unavailable; optional dependencies were skipped.'
        gui_packages=()
        keyring_packages=()
      }
      if command -v sudo >/dev/null 2>&1; then
        log 'Refreshing APT metadata before installing missing dependencies...'
        if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update; then
          :
        elif (( ${#required_packages[@]} > 0 )); then
          fail 'APT metadata refresh failed; required Conky/Python packages cannot be installed safely.'
        else
          warn 'APT metadata refresh failed; continuing with installed dashboard dependencies.'
          gui_packages=()
          keyring_packages=()
        fi
      fi
      if (( ${#required_packages[@]} > 0 )); then
        log "Installing required dashboard packages: ${required_packages[*]}"
        sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
          install -y --no-install-recommends "${required_packages[@]}" ||
          fail 'Required Conky/Python package installation failed.'
      fi
      if (( ${#gui_packages[@]} > 0 )); then
        apt_try_optional_install 'Python GUI' "${gui_packages[@]}"
      fi
      if (( ${#keyring_packages[@]} > 0 )); then
        apt_try_optional_install 'Secret Service keyring' "${keyring_packages[@]}"
      fi
    fi
  fi
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed.'
  command -v python3 >/dev/null 2>&1 || fail 'Python 3 is not installed.'
  python3 -c 'import tkinter' >/dev/null 2>&1 ||
    warn 'Tkinter is unavailable; the HUD will run, but the on-demand mini-chat GUI cannot start.'
  command -v secret-tool >/dev/null 2>&1 ||
    warn 'Secret Service tools unavailable; provider credentials cannot be stored in the system keyring.'
  if command -v node >/dev/null 2>&1; then
    node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
    [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
    (( node_major >= 22 )) || warn "Node.js $node_major detected. ChatGPT sign-in requires Node.js 22+."
    command -v npm >/dev/null 2>&1 ||
      warn 'npm is unavailable. The installer will not add Kali npm alongside NodeSource Node.js; the ChatGPT SDK build will be skipped.'
  else
    warn 'Node.js unavailable; ChatGPT OAuth SDK will not be installed. Other mini-chat providers remain available.'
  fi
}

verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install."
}
download_assets() {
  local stage="$1" source expected
  command -v curl >/dev/null 2>&1 || fail 'curl is required to fetch verified assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-widget-data.py" -o "$stage/flash-elliot-widget-data.py"
  verify_download "$stage/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-mini-chat.py" -o "$stage/flash-elliot-mini-chat.py"
  verify_download "$stage/flash-elliot-mini-chat.py" "$CHAT_SHA256" 'Mini-chat client'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-chatgpt-bridge.mjs" -o "$stage/flash-elliot-chatgpt-bridge.mjs"
  verify_download "$stage/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE_SHA256" 'ChatGPT sign-in bridge'
  source="$(panel_source_name system)"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/$source" -o "$stage/system.conkyrc"
  expected="$(panel_hash system)"
  verify_download "$stage/system.conkyrc" "$expected" 'Compact system panel'
  python3 -m py_compile "$stage/flash-elliot-widget-data.py" "$stage/flash-elliot-mini-chat.py"
}

install_chatgpt_sdk() {
  local stage="$1" sdk_tmp node_major
  sdk_tmp="$stage/sdk-source"
  command -v node >/dev/null 2>&1 || { warn 'ChatGPT OAuth requires Node.js 22+; API providers remain available.'; return 0; }
  command -v npm >/dev/null 2>&1 || { warn 'npm unavailable; ChatGPT OAuth SDK not installed.'; return 0; }
  node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
  [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
  if (( node_major < 22 )); then
    warn "Node.js $node_major is below the SDK's Node.js 22 requirement; ChatGPT sign-in is disabled."
    return 0
  fi
  mkdir -p "$sdk_tmp" "$stage/chatgpt-sdk"
  log "Fetching official Sign in with ChatGPT DevKit at pinned commit $CHATGPT_SDK_COMMIT..."
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 \
    "https://codeload.github.com/openai/sign-in-with-chatgpt-devkit/tar.gz/$CHATGPT_SDK_COMMIT" \
    -o "$stage/chatgpt-devkit.tar.gz" || { warn 'Could not download the official ChatGPT sign-in SDK.'; return 0; }
  tar -xzf "$stage/chatgpt-devkit.tar.gz" -C "$sdk_tmp" --strip-components=1 --wildcards \
    '*/packages/local/*' '*/tsconfig.base.json' '*/LICENSE' ||
    { warn 'Could not extract the official ChatGPT sign-in SDK.'; return 0; }
  [[ -f "$sdk_tmp/packages/local/src/index.ts" && -f "$sdk_tmp/tsconfig.base.json" && -f "$sdk_tmp/LICENSE" ]] ||
    { warn 'Pinned ChatGPT SDK archive was incomplete.'; return 0; }
  cp -a "$sdk_tmp/packages/local" "$stage/chatgpt-sdk/local"
  cp "$sdk_tmp/tsconfig.base.json" "$stage/chatgpt-sdk/tsconfig.base.json"
  cp "$sdk_tmp/LICENSE" "$stage/chatgpt-sdk/LICENSE"
  sed -i 's#../../tsconfig.base.json#../tsconfig.base.json#' "$stage/chatgpt-sdk/local/tsconfig.json"
  cat > "$stage/chatgpt-sdk/package.json" <<'JSON'
{
  "name": "flash-elliot-chatgpt-sdk-runtime",
  "private": true,
  "type": "module",
  "dependencies": {
    "jose": "^6.1.0",
    "openai": "^7.21.0",
    "proper-lockfile": "^4.1.2"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "@types/proper-lockfile": "^4.1.4",
    "typescript": "^7.0.2"
  }
}
JSON
  if ! npm install --prefix "$stage/chatgpt-sdk" --no-audit --no-fund --ignore-scripts; then
    warn 'ChatGPT SDK dependencies could not be installed; other providers remain available.'
    return 0
  fi
  if ! npm exec --prefix "$stage/chatgpt-sdk" -- tsc --project "$stage/chatgpt-sdk/local/tsconfig.json"; then
    warn 'ChatGPT SDK compilation failed; other providers remain available.'
    return 0
  fi
  install -d "$CHAT_LIB_DIR"
  [[ ! -L "$CHAT_SDK_DIR" ]] || fail "Refusing to replace symlinked SDK directory: $CHAT_SDK_DIR"
  local previous="$CHAT_LIB_DIR/sdk.previous"
  [[ ! -L "$previous" ]] || fail "Refusing to replace symlinked SDK backup: $previous"
  rm -rf -- "$previous"
  [[ ! -e "$CHAT_SDK_DIR" ]] || mv "$CHAT_SDK_DIR" "$previous"
  if mv "$stage/chatgpt-sdk" "$CHAT_SDK_DIR"; then
    rm -rf -- "$previous"
    log 'Official ChatGPT sign-in SDK installed and compiled.'
  else
    [[ ! -e "$previous" ]] || mv "$previous" "$CHAT_SDK_DIR"
    warn 'Could not activate ChatGPT SDK; other providers remain available.'
  fi
}


write_cache_service() {
  mkdir -p "$SYSTEMD_USER_DIR"
  [[ ! -L "$CACHE_UNIT" ]] || fail "Refusing to overwrite symlinked cache unit: $CACHE_UNIT"
  python3 - "$CACHE_UNIT" "$DATA_PROGRAM" "$CACHE_DIR" "$CONFIG_HOME" <<'PY'
import os
import sys
import tempfile
unit, program, cache, config = sys.argv[1:]
home = os.path.expanduser("~")
def q(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "") + '"'
content = "\n".join([
    "[Unit]",
    "Description=FLASH Elliot shared telemetry cache",
    "After=default.target",
    "",
    "[Service]",
    "Type=simple",
    "ExecStart=" + q(sys.executable) + " " + q(program) + " serve",
    "Restart=always",
    "RestartSec=2",
    "StartLimitIntervalSec=0",
    "UMask=0077",
    "Environment=" + q("HOME=" + home),
    "Environment=" + q("XDG_CACHE_HOME=" + os.path.dirname(cache)),
    "Environment=" + q("XDG_CONFIG_HOME=" + config),
    "NoNewPrivileges=yes",
    "ProtectSystem=strict",
    "ReadWritePaths=" + q(cache),
    "ProtectKernelTunables=yes",
    "ProtectControlGroups=yes",
    "MemoryMax=96M",
    "CPUQuota=2%",
    "CPUWeight=10",
    "IOWeight=10",
    "Nice=10",
    "TasksMax=8",
    "KillMode=control-group",
    "TimeoutStopSec=5",
    "StandardOutput=journal",
    "StandardError=journal",
    "",
    "[Install]",
    "WantedBy=default.target",
    "",
])
os.makedirs(os.path.dirname(unit), mode=0o700, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".flash-cache.", dir=os.path.dirname(unit), text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(temporary, 0o600)
    os.replace(temporary, unit)
except Exception:
    try: os.unlink(temporary)
    except OSError: pass
    raise
PY
}
start_background_services() {
  command -v systemctl >/dev/null 2>&1 || { warn 'systemd user manager unavailable; telemetry will warm only when Conky requests it.'; return 0; }
  systemctl --user daemon-reload >/dev/null 2>&1 || { warn 'systemd user manager is unavailable in this graphical session.'; return 0; }
  if systemctl --user enable --now "$CACHE_SERVICE_NAME" >/dev/null 2>&1; then
    log 'Low-priority telemetry cache service is active.'
  else
    warn 'Could not start the shared telemetry cache; Conky will show cache-warming messages.'
  fi
}
stop_background_services() {
  command -v systemctl >/dev/null 2>&1 || return 0
  systemctl --user stop "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
}
remove_background_services() {
  command -v systemctl >/dev/null 2>&1 || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  rm -f -- "$CAPTURE_UNIT" "$CACHE_UNIT"
}
remove_chat_autostart() {
  rm -f -- "$CHAT_AUTOSTART_FILE"
  if command -v xfconf-query >/dev/null 2>&1; then
    local current_shortcut
    current_shortcut="$(xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" 2>/dev/null || true)"
    if [[ "$current_shortcut" == "$CHAT_PROGRAM --toggle" ]]; then
      xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" --reset >/dev/null 2>&1 || true
    fi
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
    "Comment=Single low-overhead CPU, memory, network and process HUD",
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
  nohup nice -n 10 conky -c "$config" >/dev/null 2>&1 &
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
  for panel in "${PANEL_IDS[@]}"; do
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
stop_obsolete_panels() {
  local panel failed=0
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
}
backup_active_system_panel() {
  local config="$1" backup suffix=1
  [[ -e "$config" || -L "$config" ]] || return 0
  [[ ! -L "$config" ]] || fail "Refusing to move symlinked system panel config: $config"
  [[ -f "$config" ]] || fail "Existing system panel config is not a regular file: $config"
  backup="$config.pre-v3.1.bak"
  while [[ -e "$backup" || -L "$backup" ]]; do
    backup="$config.pre-v3.1.bak.$suffix"
    suffix=$((suffix + 1))
  done
  mv -- "$config" "$backup"
  log "Saved previous system panel config: $backup"
}
cleanup_obsolete_panel_configs() {
  local panel config current_hash old_hash expected destination suffix
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    config="$(panel_config_path "$panel")"
    if [[ -L "$config" ]]; then
      warn "Preserving symlinked legacy config without following it: $config"
    elif [[ -f "$config" ]]; then
      current_hash="$(sha256sum "$config" | awk '{print $1}')"
      old_hash="$(panel_legacy_hash "$panel")"
      expected="$(panel_hash "$panel")"
      if [[ "$current_hash" == "$expected" || ( -n "$old_hash" && "$current_hash" == "$old_hash" ) ]]; then
        rm -f -- "$config"
        log "Removed obsolete managed $panel panel."
      else
        destination="$config.disabled"
        suffix=1
        while [[ -e "$destination" || -L "$destination" ]]; do
          destination="$config.disabled.$suffix"
          suffix=$((suffix + 1))
        done
        mv -- "$config" "$destination"
        warn "Disabled obsolete customized $panel panel and preserved it at $destination"
      fi
    fi
    rm -f -- "$PANEL_PID_DIR/$panel.pid"
  done
  rm -f -- "$PACKET_PROGRAM" "$CACHE_DIR/packet-state.json" \
    "$CACHE_DIR/packet-metadata.jsonl" "$CACHE_DIR/packet-metadata.jsonl.1"
}
start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -x "$DATA_PROGRAM" ]] || fail 'Telemetry collector missing/not executable. Run install first.'
  mkdir -p "$PANEL_PID_DIR" "$CACHE_DIR"
  chmod 700 "$CACHE_DIR" "$PANEL_PID_DIR"
  stop_legacy_widgets || fail 'Could not stop the old single-window dashboard.'
  stop_obsolete_panels || fail 'Could not stop all obsolete FLASH panels.'
  start_background_services
  local panel
  for panel in "${PANEL_IDS[@]}"; do
    if ! start_panel "$panel"; then
      warn 'Panel startup was incomplete; stopping already-started FLASH panels.'
      stop_widgets || true
      fail "Could not start the $panel panel. Check Conky and the panel config."
    fi
  done
  log 'One compact, low-priority desktop HUD is active.'
  if [[ "$(printenv XDG_SESSION_TYPE || true)" == wayland ]]; then
    log 'Wayland placement depends on compositor support for Conky desktop windows; Xfce/X11 is the primary target.'
  fi
}
stop_widgets() {
  local panel failed=0
  stop_background_services
  stop_legacy_widgets || failed=1
  for panel in "${PANEL_IDS[@]}" "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
  log 'Compact HUD and all obsolete FLASH panels/background capture services stopped.'
}
install_widgets() {
  require_user_session
  is_supported_system
  stop_widgets || fail 'Could not stop the previous FLASH widget processes safely.'
  remove_background_services
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  rm -f -- "$CHAT_AUTOSTART_FILE"
  install_dependencies
  local source_path config
  source_path="$(readlink -f -- "$0")"
  [[ -f "$source_path" ]] || fail 'Cannot locate installer source. Download it to a file before running.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"
  mkdir -p "$APP_DIR" "$PANEL_CONFIG_DIR" "$BIN_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  chmod 700 "$APP_DIR" "$PANEL_CONFIG_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then install -m 0755 "$source_path" "$INSTALLED_CLI"; fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  rm -f -- "$PACKET_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-mini-chat.py" "$CHAT_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE"
  install_chatgpt_sdk "$FLASH_WIDGETS_STAGE"
  config="$(panel_config_path system)"
  [[ ! -L "$config" ]] || fail "Refusing to overwrite symlinked panel config: $config"
  backup_active_system_panel "$config"
  install -m 0600 "$FLASH_WIDGETS_STAGE/system.conkyrc" "$config"
  log 'Activated the compact 5-second system panel.'
  cleanup_obsolete_panel_configs
  write_cache_service
  write_autostart
  log 'Installed one compact telemetry panel and retained mini-chat for manual launch.'
  log "Panel config: $config"
  log "Mini-chat command: $CHAT_PROGRAM"
  start_widgets
}
uninstall_widgets() {
  local purge=0
  if [[ $# -gt 0 && "$1" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop all managed panels and services; uninstall was not completed.'
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  remove_background_services
  remove_chat_autostart
  rm -f -- "$AUTOSTART_FILE" "$CHAT_AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM" "$PACKET_PROGRAM" "$CHAT_PROGRAM" "$CHAT_BRIDGE"
  [[ ! -L "$CHAT_LIB_DIR" ]] || fail "Refusing to remove symlinked chat library directory: $CHAT_LIB_DIR"
  rm -rf -- "$CHAT_LIB_DIR"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    if command -v secret-tool >/dev/null 2>&1; then
      secret-tool clear service flash-elliot-mini-chat account deepseek-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat account gemini-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat item oauth-encryption-key >/dev/null 2>&1 || true
    fi
    log 'Removed app settings, telemetry cache, encrypted local OAuth state, and provider keyring entries (--purge).'
  else
    log 'Preserved compact panel configuration, provider settings and OAuth state. Use uninstall --purge to remove local data and keyring secrets.'
  fi
  log 'FLASH HUD and mini-chat executables removed. APT dependencies and the wireshark group were left unchanged.'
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
    printf 'Panel config: %s\n' "$(panel_config_path system)"
    running=0
    file="$PANEL_PID_DIR/system.pid"
    config="$(panel_config_path system)"
    if [[ -f "$file" && ! -L "$file" ]] && process_matches_config "$(cat "$file" 2>/dev/null || true)" "$config"; then
      printf 'Compact HUD: running (PID %s)\n' "$(cat "$file")"
      running=1
    else
      printf 'Compact HUD: stopped\n'
    fi
    printf 'Running panels: %s/1\n' "$running"
    printf 'Telemetry cache service: %s\n' "$(systemctl --user is-active "$CACHE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Packet capture service: %s\n' "$(systemctl --user is-active "$CAPTURE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Mini-chat: %s\n' "$(if [[ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/flash-elliot-mini-chat.sock" ]]; then printf 'running'; else printf 'stopped/on-demand'; fi)"
    ;;
  uninstall) uninstall_widgets "$@" ;;
  help|-h|--help) [[ $# -eq 0 ]] || fail 'Usage: help'; usage ;;
  *) usage >&2; fail "Unknown command: $COMMAND" ;;
esac

}

record_installer_owned_packages() {
  local package
  (( $# > 0 )) || return 0
  command -v sudo >/dev/null 2>&1 || { warn 'Could not record APT ownership: sudo is unavailable.'; return 0; }
  sudo test ! -L "$SYSTEM_STATE_DIR" 2>/dev/null || { warn 'Unsafe APT state directory; not recording ownership.'; return 0; }
  sudo install -d -m 0755 "$SYSTEM_STATE_DIR" || { warn 'Could not create APT ownership directory.'; return 0; }
  sudo test ! -L "$SYSTEM_PACKAGE_MANIFEST" 2>/dev/null || { warn 'Unsafe APT ownership manifest; not recording ownership.'; return 0; }
  for package in "$@"; do
    case "$package" in conky-all|python3-tk|libsecret-tools|gnome-keyring) ;; *) continue ;; esac
    if package_is_installed "$package"; then
      printf '%s\n' "$package" | sudo tee -a "$SYSTEM_PACKAGE_MANIFEST" >/dev/null || { warn 'Could not persist APT package ownership.'; return 0; }
    fi
  done
  sudo sort -u "$SYSTEM_PACKAGE_MANIFEST" -o "$SYSTEM_PACKAGE_MANIFEST" && sudo chmod 0644 "$SYSTEM_PACKAGE_MANIFEST" || warn 'Could not normalize APT ownership manifest.'
}

apt_try_optional_install() {
  local label="$1" output status
  shift
  (( $# > 0 )) || return 0
  output="$(mktemp)"
  if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
      install -y --no-install-recommends "$@" >"$output" 2>&1; then
    cat "$output"
    rm -f -- "$output"
    return 0
  else
    status=$?
    tail -n 18 "$output" >&2 || true
    rm -f -- "$output"
    warn "Optional $label dependencies were not installed (APT exit $status). The related feature will remain unavailable; the dashboard installation will continue."
    return 0
  fi
}

install_dependencies() {
  local node_major=0
  local -a required_packages=() gui_packages=() keyring_packages=()
  command -v conky >/dev/null 2>&1 || required_packages+=(conky-all)
  command -v python3 >/dev/null 2>&1 || required_packages+=(python3)
  if ! python3 -c 'import tkinter' >/dev/null 2>&1; then gui_packages+=(python3-tk); fi
  command -v secret-tool >/dev/null 2>&1 || keyring_packages+=(libsecret-tools gnome-keyring)
  if (( ${#required_packages[@]} + ${#gui_packages[@]} + ${#keyring_packages[@]} == 0 )); then
    log 'Required Conky/Python dependencies are already present.'
  else
    command -v apt-get >/dev/null 2>&1 || {
      (( ${#required_packages[@]} == 0 )) || fail 'APT is required to install Conky/Python dependencies.'
      warn 'APT is unavailable; optional GUI and keyring dependencies were skipped.'
    }
    if command -v apt-get >/dev/null 2>&1; then
      command -v sudo >/dev/null 2>&1 || {
        (( ${#required_packages[@]} == 0 )) || fail 'sudo is required to install Conky/Python dependencies.'
        warn 'sudo is unavailable; optional dependencies were skipped.'
        gui_packages=()
        keyring_packages=()
      }
      if command -v sudo >/dev/null 2>&1; then
        log 'Refreshing APT metadata before installing missing dependencies...'
        if sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' update; then
          :
        elif (( ${#required_packages[@]} > 0 )); then
          fail 'APT metadata refresh failed; required Conky/Python packages cannot be installed safely.'
        else
          warn 'APT metadata refresh failed; continuing with installed dashboard dependencies.'
          gui_packages=()
          keyring_packages=()
        fi
      fi
      if (( ${#required_packages[@]} > 0 )); then
        log "Installing required dashboard packages: ${required_packages[*]}"
        sudo env DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
          install -y --no-install-recommends "${required_packages[@]}" ||
          fail 'Required Conky/Python package installation failed.'
      fi
      if (( ${#gui_packages[@]} > 0 )); then
        apt_try_optional_install 'Python GUI' "${gui_packages[@]}"
      fi
      if (( ${#keyring_packages[@]} > 0 )); then
        apt_try_optional_install 'Secret Service keyring' "${keyring_packages[@]}"
      fi
    fi
  fi
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed.'
  command -v python3 >/dev/null 2>&1 || fail 'Python 3 is not installed.'
  python3 -c 'import tkinter' >/dev/null 2>&1 ||
    warn 'Tkinter is unavailable; the HUD will run, but the on-demand mini-chat GUI cannot start.'
  command -v secret-tool >/dev/null 2>&1 ||
    warn 'Secret Service tools unavailable; provider credentials cannot be stored in the system keyring.'
  if command -v node >/dev/null 2>&1; then
    node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
    [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
    (( node_major >= 22 )) || warn "Node.js $node_major detected. ChatGPT sign-in requires Node.js 22+."
    command -v npm >/dev/null 2>&1 ||
      warn 'npm is unavailable. The installer will not add Kali npm alongside NodeSource Node.js; the ChatGPT SDK build will be skipped.'
  else
    warn 'Node.js unavailable; ChatGPT OAuth SDK will not be installed. Other mini-chat providers remain available.'
  fi
}

verify_download() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256sum "$file" | awk '{print $1}')"
  [[ "$actual" == "$expected" ]] || fail "$label checksum mismatch; refusing to install."
}
download_assets() {
  local stage="$1" source expected
  command -v curl >/dev/null 2>&1 || fail 'curl is required to fetch verified assets.'
  command -v sha256sum >/dev/null 2>&1 || fail 'sha256sum is required to verify downloaded assets.'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-widget-data.py" -o "$stage/flash-elliot-widget-data.py"
  verify_download "$stage/flash-elliot-widget-data.py" "$DATA_SHA256" 'Telemetry collector'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-mini-chat.py" -o "$stage/flash-elliot-mini-chat.py"
  verify_download "$stage/flash-elliot-mini-chat.py" "$CHAT_SHA256" 'Mini-chat client'
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/flash-elliot-chatgpt-bridge.mjs" -o "$stage/flash-elliot-chatgpt-bridge.mjs"
  verify_download "$stage/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE_SHA256" 'ChatGPT sign-in bridge'
  source="$(panel_source_name system)"
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 90 --proto '=https' --tlsv1.2 \
    "$REPOSITORY/$source" -o "$stage/system.conkyrc"
  expected="$(panel_hash system)"
  verify_download "$stage/system.conkyrc" "$expected" 'Compact system panel'
  python3 -m py_compile "$stage/flash-elliot-widget-data.py" "$stage/flash-elliot-mini-chat.py"
}

install_chatgpt_sdk() {
  local stage="$1" sdk_tmp node_major
  sdk_tmp="$stage/sdk-source"
  command -v node >/dev/null 2>&1 || { warn 'ChatGPT OAuth requires Node.js 22+; API providers remain available.'; return 0; }
  command -v npm >/dev/null 2>&1 || { warn 'npm unavailable; ChatGPT OAuth SDK not installed.'; return 0; }
  node_major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || printf '0')"
  [[ "$node_major" =~ ^[0-9]+$ ]] || node_major=0
  if (( node_major < 22 )); then
    warn "Node.js $node_major is below the SDK's Node.js 22 requirement; ChatGPT sign-in is disabled."
    return 0
  fi
  mkdir -p "$sdk_tmp" "$stage/chatgpt-sdk"
  log "Fetching official Sign in with ChatGPT DevKit at pinned commit $CHATGPT_SDK_COMMIT..."
  curl -fsSL --retry 3 --connect-timeout 10 --max-time 180 --proto '=https' --tlsv1.2 \
    "https://codeload.github.com/openai/sign-in-with-chatgpt-devkit/tar.gz/$CHATGPT_SDK_COMMIT" \
    -o "$stage/chatgpt-devkit.tar.gz" || { warn 'Could not download the official ChatGPT sign-in SDK.'; return 0; }
  tar -xzf "$stage/chatgpt-devkit.tar.gz" -C "$sdk_tmp" --strip-components=1 --wildcards \
    '*/packages/local/*' '*/tsconfig.base.json' '*/LICENSE' ||
    { warn 'Could not extract the official ChatGPT sign-in SDK.'; return 0; }
  [[ -f "$sdk_tmp/packages/local/src/index.ts" && -f "$sdk_tmp/tsconfig.base.json" && -f "$sdk_tmp/LICENSE" ]] ||
    { warn 'Pinned ChatGPT SDK archive was incomplete.'; return 0; }
  cp -a "$sdk_tmp/packages/local" "$stage/chatgpt-sdk/local"
  cp "$sdk_tmp/tsconfig.base.json" "$stage/chatgpt-sdk/tsconfig.base.json"
  cp "$sdk_tmp/LICENSE" "$stage/chatgpt-sdk/LICENSE"
  sed -i 's#../../tsconfig.base.json#../tsconfig.base.json#' "$stage/chatgpt-sdk/local/tsconfig.json"
  cat > "$stage/chatgpt-sdk/package.json" <<'JSON'
{
  "name": "flash-elliot-chatgpt-sdk-runtime",
  "private": true,
  "type": "module",
  "dependencies": {
    "jose": "^6.1.0",
    "openai": "^7.21.0",
    "proper-lockfile": "^4.1.2"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "@types/proper-lockfile": "^4.1.4",
    "typescript": "^7.0.2"
  }
}
JSON
  if ! npm install --prefix "$stage/chatgpt-sdk" --no-audit --no-fund --ignore-scripts; then
    warn 'ChatGPT SDK dependencies could not be installed; other providers remain available.'
    return 0
  fi
  if ! npm exec --prefix "$stage/chatgpt-sdk" -- tsc --project "$stage/chatgpt-sdk/local/tsconfig.json"; then
    warn 'ChatGPT SDK compilation failed; other providers remain available.'
    return 0
  fi
  install -d "$CHAT_LIB_DIR"
  [[ ! -L "$CHAT_SDK_DIR" ]] || fail "Refusing to replace symlinked SDK directory: $CHAT_SDK_DIR"
  local previous="$CHAT_LIB_DIR/sdk.previous"
  [[ ! -L "$previous" ]] || fail "Refusing to replace symlinked SDK backup: $previous"
  rm -rf -- "$previous"
  [[ ! -e "$CHAT_SDK_DIR" ]] || mv "$CHAT_SDK_DIR" "$previous"
  if mv "$stage/chatgpt-sdk" "$CHAT_SDK_DIR"; then
    rm -rf -- "$previous"
    log 'Official ChatGPT sign-in SDK installed and compiled.'
  else
    [[ ! -e "$previous" ]] || mv "$previous" "$CHAT_SDK_DIR"
    warn 'Could not activate ChatGPT SDK; other providers remain available.'
  fi
}


write_cache_service() {
  mkdir -p "$SYSTEMD_USER_DIR"
  [[ ! -L "$CACHE_UNIT" ]] || fail "Refusing to overwrite symlinked cache unit: $CACHE_UNIT"
  python3 - "$CACHE_UNIT" "$DATA_PROGRAM" "$CACHE_DIR" "$CONFIG_HOME" <<'PY'
import os
import sys
import tempfile
unit, program, cache, config = sys.argv[1:]
home = os.path.expanduser("~")
def q(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "") + '"'
content = "\n".join([
    "[Unit]",
    "Description=FLASH Elliot shared telemetry cache",
    "After=default.target",
    "",
    "[Service]",
    "Type=simple",
    "ExecStart=" + q(sys.executable) + " " + q(program) + " serve",
    "Restart=always",
    "RestartSec=2",
    "StartLimitIntervalSec=0",
    "UMask=0077",
    "Environment=" + q("HOME=" + home),
    "Environment=" + q("XDG_CACHE_HOME=" + os.path.dirname(cache)),
    "Environment=" + q("XDG_CONFIG_HOME=" + config),
    "NoNewPrivileges=yes",
    "ProtectSystem=strict",
    "ReadWritePaths=" + q(cache),
    "ProtectKernelTunables=yes",
    "ProtectControlGroups=yes",
    "MemoryMax=96M",
    "CPUQuota=2%",
    "CPUWeight=10",
    "IOWeight=10",
    "Nice=10",
    "TasksMax=8",
    "KillMode=control-group",
    "TimeoutStopSec=5",
    "StandardOutput=journal",
    "StandardError=journal",
    "",
    "[Install]",
    "WantedBy=default.target",
    "",
])
os.makedirs(os.path.dirname(unit), mode=0o700, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".flash-cache.", dir=os.path.dirname(unit), text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.chmod(temporary, 0o600)
    os.replace(temporary, unit)
except Exception:
    try: os.unlink(temporary)
    except OSError: pass
    raise
PY
}
start_background_services() {
  command -v systemctl >/dev/null 2>&1 || { warn 'systemd user manager unavailable; telemetry will warm only when Conky requests it.'; return 0; }
  systemctl --user daemon-reload >/dev/null 2>&1 || { warn 'systemd user manager is unavailable in this graphical session.'; return 0; }
  if systemctl --user enable --now "$CACHE_SERVICE_NAME" >/dev/null 2>&1; then
    log 'Low-priority telemetry cache service is active.'
  else
    warn 'Could not start the shared telemetry cache; Conky will show cache-warming messages.'
  fi
}
stop_background_services() {
  command -v systemctl >/dev/null 2>&1 || return 0
  systemctl --user stop "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
}
remove_background_services() {
  command -v systemctl >/dev/null 2>&1 || true
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now "$CAPTURE_SERVICE_NAME" "$CACHE_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user daemon-reload >/dev/null 2>&1 || true
  fi
  rm -f -- "$CAPTURE_UNIT" "$CACHE_UNIT"
}
remove_chat_autostart() {
  rm -f -- "$CHAT_AUTOSTART_FILE"
  if command -v xfconf-query >/dev/null 2>&1; then
    local current_shortcut
    current_shortcut="$(xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" 2>/dev/null || true)"
    if [[ "$current_shortcut" == "$CHAT_PROGRAM --toggle" ]]; then
      xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" --reset >/dev/null 2>&1 || true
    fi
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
    "Comment=Single low-overhead CPU, memory, network and process HUD",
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
  nohup nice -n 10 conky -c "$config" >/dev/null 2>&1 &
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
  for panel in "${PANEL_IDS[@]}"; do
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
stop_obsolete_panels() {
  local panel failed=0
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
}
backup_active_system_panel() {
  local config="$1" backup suffix=1
  [[ -e "$config" || -L "$config" ]] || return 0
  [[ ! -L "$config" ]] || fail "Refusing to move symlinked system panel config: $config"
  [[ -f "$config" ]] || fail "Existing system panel config is not a regular file: $config"
  backup="$config.pre-v3.1.bak"
  while [[ -e "$backup" || -L "$backup" ]]; do
    backup="$config.pre-v3.1.bak.$suffix"
    suffix=$((suffix + 1))
  done
  mv -- "$config" "$backup"
  log "Saved previous system panel config: $backup"
}
cleanup_obsolete_panel_configs() {
  local panel config current_hash old_hash expected destination suffix
  for panel in "${LEGACY_PANEL_IDS[@]}"; do
    config="$(panel_config_path "$panel")"
    if [[ -L "$config" ]]; then
      warn "Preserving symlinked legacy config without following it: $config"
    elif [[ -f "$config" ]]; then
      current_hash="$(sha256sum "$config" | awk '{print $1}')"
      old_hash="$(panel_legacy_hash "$panel")"
      expected="$(panel_hash "$panel")"
      if [[ "$current_hash" == "$expected" || ( -n "$old_hash" && "$current_hash" == "$old_hash" ) ]]; then
        rm -f -- "$config"
        log "Removed obsolete managed $panel panel."
      else
        destination="$config.disabled"
        suffix=1
        while [[ -e "$destination" || -L "$destination" ]]; do
          destination="$config.disabled.$suffix"
          suffix=$((suffix + 1))
        done
        mv -- "$config" "$destination"
        warn "Disabled obsolete customized $panel panel and preserved it at $destination"
      fi
    fi
    rm -f -- "$PANEL_PID_DIR/$panel.pid"
  done
  rm -f -- "$PACKET_PROGRAM" "$CACHE_DIR/packet-state.json" \
    "$CACHE_DIR/packet-metadata.jsonl" "$CACHE_DIR/packet-metadata.jsonl.1"
}
start_widgets() {
  command -v conky >/dev/null 2>&1 || fail 'Conky is not installed. Run install first.'
  [[ -x "$DATA_PROGRAM" ]] || fail 'Telemetry collector missing/not executable. Run install first.'
  mkdir -p "$PANEL_PID_DIR" "$CACHE_DIR"
  chmod 700 "$CACHE_DIR" "$PANEL_PID_DIR"
  stop_legacy_widgets || fail 'Could not stop the old single-window dashboard.'
  stop_obsolete_panels || fail 'Could not stop all obsolete FLASH panels.'
  start_background_services
  local panel
  for panel in "${PANEL_IDS[@]}"; do
    if ! start_panel "$panel"; then
      warn 'Panel startup was incomplete; stopping already-started FLASH panels.'
      stop_widgets || true
      fail "Could not start the $panel panel. Check Conky and the panel config."
    fi
  done
  log 'One compact, low-priority desktop HUD is active.'
  if [[ "$(printenv XDG_SESSION_TYPE || true)" == wayland ]]; then
    log 'Wayland placement depends on compositor support for Conky desktop windows; Xfce/X11 is the primary target.'
  fi
}
stop_widgets() {
  local panel failed=0
  stop_background_services
  stop_legacy_widgets || failed=1
  for panel in "${PANEL_IDS[@]}" "${LEGACY_PANEL_IDS[@]}"; do
    stop_panel "$panel" || failed=1
  done
  (( failed == 0 )) || return 1
  log 'Compact HUD and all obsolete FLASH panels/background capture services stopped.'
}
install_widgets() {
  require_user_session
  is_supported_system
  stop_widgets || fail 'Could not stop the previous FLASH widget processes safely.'
  remove_background_services
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  rm -f -- "$CHAT_AUTOSTART_FILE"
  install_dependencies
  local source_path config
  source_path="$(readlink -f -- "$0")"
  [[ -f "$source_path" ]] || fail 'Cannot locate installer source. Download it to a file before running.'
  FLASH_WIDGETS_STAGE="$(mktemp -d)"
  download_assets "$FLASH_WIDGETS_STAGE"
  mkdir -p "$APP_DIR" "$PANEL_CONFIG_DIR" "$BIN_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  chmod 700 "$APP_DIR" "$PANEL_CONFIG_DIR" "$CACHE_DIR" "$PANEL_PID_DIR" "$CHAT_LIB_DIR"
  if [[ "$source_path" != "$INSTALLED_CLI" ]]; then install -m 0755 "$source_path" "$INSTALLED_CLI"; fi
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-widget-data.py" "$DATA_PROGRAM"
  rm -f -- "$PACKET_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-mini-chat.py" "$CHAT_PROGRAM"
  install -m 0755 "$FLASH_WIDGETS_STAGE/flash-elliot-chatgpt-bridge.mjs" "$CHAT_BRIDGE"
  install_chatgpt_sdk "$FLASH_WIDGETS_STAGE"
  config="$(panel_config_path system)"
  [[ ! -L "$config" ]] || fail "Refusing to overwrite symlinked panel config: $config"
  backup_active_system_panel "$config"
  install -m 0600 "$FLASH_WIDGETS_STAGE/system.conkyrc" "$config"
  log 'Activated the compact 5-second system panel.'
  cleanup_obsolete_panel_configs
  write_cache_service
  write_autostart
  log 'Installed one compact telemetry panel and retained mini-chat for manual launch.'
  log "Panel config: $config"
  log "Mini-chat command: $CHAT_PROGRAM"
  start_widgets
}
uninstall_widgets() {
  local purge=0
  if [[ $# -gt 0 && "$1" == --purge ]]; then purge=1; shift; fi
  [[ $# -eq 0 ]] || fail 'Usage: uninstall [--purge]'
  stop_widgets || fail 'Could not stop all managed panels and services; uninstall was not completed.'
  "$CHAT_PROGRAM" --stop >/dev/null 2>&1 || true
  "$CHAT_PROGRAM" --stop-bridge >/dev/null 2>&1 || true
  remove_background_services
  remove_chat_autostart
  rm -f -- "$AUTOSTART_FILE" "$CHAT_AUTOSTART_FILE" "$INSTALLED_CLI" "$DATA_PROGRAM" "$PACKET_PROGRAM" "$CHAT_PROGRAM" "$CHAT_BRIDGE"
  [[ ! -L "$CHAT_LIB_DIR" ]] || fail "Refusing to remove symlinked chat library directory: $CHAT_LIB_DIR"
  rm -rf -- "$CHAT_LIB_DIR"
  if (( purge )); then
    [[ ! -L "$APP_DIR" ]] || fail "Refusing to remove symlinked app directory: $APP_DIR"
    [[ ! -L "$CACHE_DIR" ]] || fail "Refusing to remove symlinked cache directory: $CACHE_DIR"
    rm -rf -- "$APP_DIR" "$CACHE_DIR"
    if command -v secret-tool >/dev/null 2>&1; then
      secret-tool clear service flash-elliot-mini-chat account deepseek-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat account gemini-api-key >/dev/null 2>&1 || true
      secret-tool clear service flash-elliot-mini-chat item oauth-encryption-key >/dev/null 2>&1 || true
    fi
    log 'Removed app settings, telemetry cache, encrypted local OAuth state, and provider keyring entries (--purge).'
  else
    log 'Preserved compact panel configuration, provider settings and OAuth state. Use uninstall --purge to remove local data and keyring secrets.'
  fi
  log 'FLASH HUD and mini-chat executables removed. APT dependencies and the wireshark group were left unchanged.'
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
    printf 'Panel config: %s\n' "$(panel_config_path system)"
    running=0
    file="$PANEL_PID_DIR/system.pid"
    config="$(panel_config_path system)"
    if [[ -f "$file" && ! -L "$file" ]] && process_matches_config "$(cat "$file" 2>/dev/null || true)" "$config"; then
      printf 'Compact HUD: running (PID %s)\n' "$(cat "$file")"
      running=1
    else
      printf 'Compact HUD: stopped\n'
    fi
    printf 'Running panels: %s/1\n' "$running"
    printf 'Telemetry cache service: %s\n' "$(systemctl --user is-active "$CACHE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Packet capture service: %s\n' "$(systemctl --user is-active "$CAPTURE_SERVICE_NAME" 2>/dev/null || printf 'inactive')"
    printf 'Mini-chat: %s\n' "$(if [[ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/flash-elliot-mini-chat.sock" ]]; then printf 'running'; else printf 'stopped/on-demand'; fi)"
    ;;
  uninstall) uninstall_widgets "$@" ;;
  help|-h|--help) [[ $# -eq 0 ]] || fail 'Usage: help'; usage ;;
  *) usage >&2; fail "Unknown command: $COMMAND" ;;
esac
