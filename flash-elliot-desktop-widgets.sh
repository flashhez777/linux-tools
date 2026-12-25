#!/usr/bin/env bash
# FLASH Elliot Desktop Widgets 3.4.0 — Windows 10 Undercover-compatible HUD.
set -Eeuo pipefail

APP_NAME='FLASH Elliot Desktop Widgets'
APP_VERSION='3.4.0'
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
CAPTURE_UNIT="$SYSTEMD_USER_DIR/$CAPTURE_SERVICE_NAME"
CACHE_UNIT="$SYSTEMD_USER_DIR/$CACHE_SERVICE_NAME"
CHAT_AUTOSTART_FILE="$AUTOSTART_DIR/flash-elliot-mini-chat.desktop"
XFCE_SHORTCUT_PROPERTY="/commands/custom/<Primary><Alt>space"
INSTALLED_CLI="$BIN_DIR/flash-elliot-desktop-widgets"
APT_STATE_DIR='/var/lib/flash-elliot-desktop-widgets'
APT_MANIFEST="$APT_STATE_DIR/apt-installed-by-flash.txt"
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
  ~/.local/bin/flash-elliot-desktop-widgets uninstall --all-users --purge
  ~/.local/bin/flash-elliot-desktop-widgets uninstall --all-users --purge --purge-apt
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
Use uninstall --purge to remove this account's configuration, cache and saved
keyring credentials. Use uninstall --all-users --purge to remove FLASH Elliot
widgets from every eligible local login account and purge only APT packages
recorded in FLASH's root-owned install ledger. Use --purge-apt with that
all-user command to opt in to purging known direct dependencies from legacy
pre-3.4 installs. The system Python runtime is always preserved; apt autoremove
is never run. Unrelated Conky configs, user groups and desktop settings remain.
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
apt_installed_package_list() {
  command -v dpkg-query >/dev/null 2>&1 || return 1
  dpkg-query -W -f='${Package}\t${db:Status-Status}\n' 2>/dev/null |
    awk -F '\t' '$2 == "installed" { print $1 }' |
    LC_ALL=C sort -u
}

ensure_apt_state_directory() {
  command -v sudo >/dev/null 2>&1 || fail 'sudo is required to maintain FLASH APT package ownership.'
  sudo install -d -o root -g root -m 0755 "$APT_STATE_DIR" ||
    fail "Could not create the root-owned APT ownership directory: $APT_STATE_DIR"
  sudo test ! -L "$APT_STATE_DIR" ||
    fail "Refusing to use a symlinked APT ownership directory: $APT_STATE_DIR"
  sudo test ! -L "$APT_MANIFEST" ||
    fail "Refusing to use a symlinked APT ownership manifest: $APT_MANIFEST"
}

record_apt_package_delta() {
  local package
  (( $# > 0 )) || return 0
  ensure_apt_state_directory
  for package in "$@"; do
    [[ "$package" =~ ^[a-z0-9][a-z0-9+.-]*$ ]] ||
      fail "Invalid package name in APT ownership delta: $package"
  done
  if sudo test -e "$APT_MANIFEST"; then
    sudo test -f "$APT_MANIFEST" && sudo test ! -L "$APT_MANIFEST" ||
      fail "APT ownership manifest is not a regular file: $APT_MANIFEST"
    printf '%s\n' "$@" | sudo tee -a "$APT_MANIFEST" >/dev/null ||
      fail 'Could not append the FLASH APT ownership manifest.'
    sudo sort -u "$APT_MANIFEST" -o "$APT_MANIFEST"
    sudo chown root:root "$APT_MANIFEST"
    sudo chmod 0600 "$APT_MANIFEST"
  else
    local temporary
    temporary="$(mktemp)"
    printf '%s\n' "$@" | LC_ALL=C sort -u > "$temporary"
    sudo install -o root -g root -m 0600 "$temporary" "$APT_MANIFEST" ||
      fail 'Could not create the FLASH APT ownership manifest.'
    rm -f -- "$temporary"
  fi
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
  local node_major=0 apt_snapshot_taken=0
  local apt_packages_before_text='' apt_packages_after_text=''
  local -a required_packages=() gui_packages=() keyring_packages=()
  local -a apt_packages_before=() apt_packages_after=() apt_packages_delta=()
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
        if (( ${#required_packages[@]} + ${#gui_packages[@]} + ${#keyring_packages[@]} > 0 )); then
          command -v dpkg-query >/dev/null 2>&1 || fail 'dpkg-query is required to record package ownership safely.'
          ensure_apt_state_directory
          apt_packages_before_text="$(apt_installed_package_list)" ||
            fail 'Could not enumerate installed APT packages before dependency installation; no APT changes were made.'
          if [[ -n "$apt_packages_before_text" ]]; then
            mapfile -t apt_packages_before <<< "$apt_packages_before_text"
          fi
          apt_snapshot_taken=1
        fi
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

  if (( apt_snapshot_taken )); then
    apt_packages_after_text="$(apt_installed_package_list)" ||
      fail 'Could not enumerate installed APT packages after dependency installation; APT package ownership could not be recorded. Review APT history before manually removing any packages.'
    if [[ -n "$apt_packages_after_text" ]]; then
      mapfile -t apt_packages_after <<< "$apt_packages_after_text"
    fi
    mapfile -t apt_packages_delta < <(
      comm -13 \
        <(printf '%s\n' "${apt_packages_before[@]}" | sed '/^$/d') \
        <(printf '%s\n' "${apt_packages_after[@]}" | sed '/^$/d') |
        sed '/^$/d'
    )
    if (( ${#apt_packages_delta[@]} > 0 )); then
      record_apt_package_delta "${apt_packages_delta[@]}"
      log "Recorded ${#apt_packages_delta[@]} newly installed APT package(s) for safe later cleanup."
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
run_user_bus_command() {
  local username="$1" uid="$2" home="$3"
  shift 3
  runuser -u "$username" -- env HOME="$home" USER="$username" LOGNAME="$username" \
    XDG_RUNTIME_DIR="/run/user/$uid" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" "$@"
}

terminate_managed_user_processes() {
  local uid="$1" home="$2"
  python3 - "$uid" "$home" <<'PY'
import os
import signal
import sys
import time

target_uid = int(sys.argv[1])
home = os.path.abspath(sys.argv[2])
local_bin = os.path.join(home, ".local", "bin")
exact_scripts = {
    os.path.join(local_bin, "flash-elliot-mini-chat"),
    os.path.join(local_bin, "flash-elliot-widget-data.py"),
    os.path.join(local_bin, "flash-elliot-packet-monitor.py"),
    os.path.join(home, ".local", "lib", "flash-elliot-widgets", "flash-elliot-chatgpt-bridge.mjs"),
}

def process_uid(pid):
    try:
        with open("/proc/" + pid + "/status", encoding="ascii") as handle:
            for line in handle:
                if line.startswith("Uid:"):
                    return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return None

def process_argv(pid):
    try:
        with open("/proc/" + pid + "/cmdline", "rb") as handle:
            return [os.fsdecode(part) for part in handle.read().split(b"\0") if part]
    except OSError:
        return []

def is_managed(pid):
    if process_uid(pid) != target_uid:
        return False
    argv = process_argv(pid)
    if not argv:
        return False
    if any(os.path.abspath(arg) in exact_scripts for arg in argv):
        return True
    if os.path.basename(argv[0]) != "conky":
        return False
    config_home = os.path.join(home, ".config")
    try:
        with open("/proc/" + pid + "/environ", "rb") as handle:
            for item in handle.read().split(b"\0"):
                if item.startswith(b"XDG_CONFIG_HOME="):
                    config_home = os.fsdecode(item.split(b"=", 1)[1])
                    break
    except OSError:
        pass
    app_dir = os.path.join(config_home, "flash-elliot-widgets")
    for index, value in enumerate(argv[:-1]):
        if value in ("-c", "--config"):
            config = os.path.abspath(argv[index + 1])
            if config == os.path.join(app_dir, "conky.conf"):
                return True
            panel_dir = os.path.join(app_dir, "panels") + os.sep
            if config.startswith(panel_dir) and config.endswith(".conf"):
                return True
    return False

selected = []
try:
    entries = os.listdir("/proc")
except OSError:
    entries = []
for entry in entries:
    if not entry.isdigit() or not is_managed(entry):
        continue
    pid = int(entry)
    try:
        os.kill(pid, signal.SIGTERM)
        selected.append(pid)
    except (ProcessLookupError, PermissionError):
        pass

deadline = time.monotonic() + 5.0
while selected and time.monotonic() < deadline:
    selected = [pid for pid in selected if is_managed(str(pid))]
    if selected:
        time.sleep(0.1)
for pid in selected:
    if is_managed(str(pid)):
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
PY
}

remove_user_xfce_shortcut() {
  local home="$1"
  python3 - "$home/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml" \
    "$home/.local/bin/flash-elliot-mini-chat --toggle" "$home" <<'PY'
import os
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET

path, command, home = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
parent = os.path.abspath(os.path.dirname(path))
while parent.startswith(home + os.sep):
    if os.path.islink(parent):
        raise SystemExit(0)
    parent = os.path.dirname(parent)
if os.path.islink(path) or not os.path.isfile(path):
    raise SystemExit(0)
try:
    original = os.stat(path, follow_symlinks=False)
    tree = ET.parse(path)
except (OSError, ET.ParseError):
    raise SystemExit(0)
changed = False
root = tree.getroot()
for parent in root.iter():
    for child in list(parent):
        if (child.tag == "property"
                and child.attrib.get("name") == "<Primary><Alt>space"
                and child.attrib.get("value") == command):
            parent.remove(child)
            changed = True
if not changed:
    raise SystemExit(0)
fd, temporary = tempfile.mkstemp(prefix=".flash-elliot-shortcut.", dir=os.path.dirname(path))
try:
    with os.fdopen(fd, "wb") as handle:
        tree.write(handle, encoding="UTF-8", xml_declaration=True)
        handle.flush()
        os.fchmod(handle.fileno(), stat.S_IMODE(original.st_mode))
        os.fchown(handle.fileno(), original.st_uid, original.st_gid)
    os.replace(temporary, path)
except Exception:
    try:
        os.unlink(temporary)
    except OSError:
        pass
    raise
PY
}

safe_remove_user_path() {
  local home="$1" target="$2" kind="$3" parent
  [[ "$target" == "$home/"* ]] || { warn "Refusing path outside user home: $target"; return 0; }
  parent="$(dirname -- "$target")"
  while [[ "$parent" == "$home/"* ]]; do
    [[ ! -L "$parent" ]] || { warn "Preserving path below symlinked directory: $parent"; return 0; }
    parent="$(dirname -- "$parent")"
  done
  [[ ! -L "$target" ]] || { warn "Preserving symlink without following it: $target"; return 0; }
  if [[ "$kind" == directory ]]; then
    [[ ! -d "$target" ]] || rm -rf -- "$target"
  elif [[ -e "$target" ]]; then
    if [[ -d "$target" ]]; then
      warn "Preserving unexpected directory at managed file path: $target"
    else
      rm -f -- "$target"
    fi
  fi
}



safe_remove_user_symlink() {
  local home="$1" target="$2" expected_name="$3" parent link_target
  [[ "$target" == "$home/"* ]] || return 0
  parent="$(dirname -- "$target")"
  while [[ "$parent" == "$home/"* ]]; do
    [[ ! -L "$parent" ]] || { warn "Preserving symlinked parent for managed unit link: $parent"; return 0; }
    parent="$(dirname -- "$parent")"
  done
  [[ -L "$target" ]] || return 0
  link_target="$(readlink -- "$target" 2>/dev/null || true)"
  if [[ "$(basename -- "$link_target")" == "$expected_name" ]]; then
    rm -f -- "$target"
  else
    warn "Preserving unexpected systemd enablement link: $target"
  fi
}

safe_remove_system_file() {
  local target="$1" parent
  parent="$(dirname -- "$target")"
  while [[ "$parent" != "/" ]]; do
    [[ ! -L "$parent" ]] || { warn "Preserving system path below symlinked directory: $parent"; return 0; }
    parent="$(dirname -- "$parent")"
  done
  if [[ -d "$target" && ! -L "$target" ]]; then
    warn "Preserving unexpected directory at legacy system path: $target"
  else
    rm -f -- "$target"
  fi
}
safe_remove_user_temp_files() {
  local home="$1" directory="$2" prefix="$3" parent
  [[ "$directory" == "$home/"* && -d "$directory" && ! -L "$directory" ]] || return 0
  parent="$(dirname -- "$directory")"
  while [[ "$parent" == "$home/"* ]]; do
    [[ ! -L "$parent" ]] || return 0
    parent="$(dirname -- "$parent")"
  done
  find "$directory" -maxdepth 1 -type f -name "$prefix*" -delete
}

uninstall_user_home() {
  local username="$1" uid="$2" home="$3" bus="/run/user/$2/bus" current_shortcut expected_shortcut
  [[ -d "$home" && ! -L "$home" ]] || { warn "Skipping unavailable or symlinked home: $home"; return 0; }
  [[ "$(stat -c '%u' -- "$home" 2>/dev/null || true)" == "$uid" ]] || { warn "Skipping home not owned by UID $uid: $home"; return 0; }
  expected_shortcut="$home/.local/bin/flash-elliot-mini-chat --toggle"
  if [[ -S "$bus" ]] && command -v runuser >/dev/null 2>&1; then
    run_user_bus_command "$username" "$uid" "$home" systemctl --user disable --now \
      flash-elliot-widget-cache.service flash-elliot-packet-monitor.service >/dev/null 2>&1 || true
    run_user_bus_command "$username" "$uid" "$home" systemctl --user daemon-reload >/dev/null 2>&1 || true
    if command -v secret-tool >/dev/null 2>&1; then
      run_user_bus_command "$username" "$uid" "$home" secret-tool clear service flash-elliot-mini-chat account deepseek-api-key >/dev/null 2>&1 || true
      run_user_bus_command "$username" "$uid" "$home" secret-tool clear service flash-elliot-mini-chat account gemini-api-key >/dev/null 2>&1 || true
      run_user_bus_command "$username" "$uid" "$home" secret-tool clear service flash-elliot-mini-chat item oauth-encryption-key >/dev/null 2>&1 || true
    fi
    if command -v xfconf-query >/dev/null 2>&1; then
      current_shortcut="$(run_user_bus_command "$username" "$uid" "$home" xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" 2>/dev/null || true)"
      if [[ "$current_shortcut" == "$expected_shortcut" ]]; then
        run_user_bus_command "$username" "$uid" "$home" xfconf-query -c xfce4-keyboard-shortcuts -p "$XFCE_SHORTCUT_PROPERTY" --reset >/dev/null 2>&1 || true
      fi
    fi
  else
    warn "No active Secret Service session for $username; locked keyring entries may remain."
  fi
  terminate_managed_user_processes "$uid" "$home" || warn "Some managed processes could not be enumerated for $username."
  remove_user_xfce_shortcut "$home" || warn "Could not remove the FLASH-only Xfce shortcut for $username."

  # Do not remove the user's other Conky configs or unrelated desktop settings.
  safe_remove_user_path "$home" "$home/.config/flash-elliot-widgets" directory
  safe_remove_user_path "$home" "$home/.cache/flash-elliot-widgets" directory
  safe_remove_user_path "$home" "$home/.local/lib/flash-elliot-widgets" directory
  safe_remove_user_path "$home" "$home/.local/share/flash-elliot-widgets" directory
  safe_remove_user_path "$home" "$home/.local/bin/flash-elliot-desktop-widgets" file
  safe_remove_user_path "$home" "$home/.local/bin/flash-elliot-widget-data.py" file
  safe_remove_user_path "$home" "$home/.local/bin/flash-elliot-packet-monitor.py" file
  safe_remove_user_path "$home" "$home/.local/bin/flash-elliot-mini-chat" file
  safe_remove_user_path "$home" "$home/.config/autostart/flash-elliot-desktop-widgets.desktop" file
  safe_remove_user_path "$home" "$home/.config/autostart/flash-elliot-mini-chat.desktop" file
  safe_remove_user_path "$home" "$home/.config/systemd/user/flash-elliot-widget-cache.service" file
  safe_remove_user_path "$home" "$home/.config/systemd/user/flash-elliot-packet-monitor.service" file
  safe_remove_user_symlink "$home" "$home/.config/systemd/user/default.target.wants/flash-elliot-widget-cache.service" "flash-elliot-widget-cache.service"
  safe_remove_user_symlink "$home" "$home/.config/systemd/user/default.target.wants/flash-elliot-packet-monitor.service" "flash-elliot-packet-monitor.service"
  safe_remove_user_temp_files "$home" "$home/.config/systemd/user" ".flash-cache."
  safe_remove_user_temp_files "$home" "$home/.config/autostart" ".flash-elliot-widgets."
  safe_remove_user_temp_files "$home" "$home/.config/xfce4/xfconf/xfce-perchannel-xml" ".flash-elliot-shortcut."
  log "Removed FLASH Elliot widgets and app files for $username ($home)."
}

remove_system_level_widget_artifacts() {
  local path
  for path in \
      /etc/systemd/system/flash-elliot-widget-cache.service \
      /etc/systemd/system/flash-elliot-packet-monitor.service \
      /etc/xdg/autostart/flash-elliot-desktop-widgets.desktop \
      /etc/xdg/autostart/flash-elliot-mini-chat.desktop; do
    safe_remove_system_file "$path"
  done
  command -v systemctl >/dev/null 2>&1 && systemctl daemon-reload >/dev/null 2>&1 || true
}

apt_package_is_installed() {
  local package="$1"
  dpkg-query -W -f='${db:Status-Status}\n' "$package" 2>/dev/null |
    grep -Fxq 'installed'
}

is_protected_system_python_package() {
  local package="$1"
  case "$package" in
    python3|python3-minimal|python3-apt|libpython3-stdlib) return 0 ;;
  esac
  [[ "$package" =~ ^python3\.[0-9]+(-minimal|-stdlib)?$ ]] && return 0
  [[ "$package" =~ ^libpython3\.[0-9]+(-minimal|-stdlib)?$ ]] && return 0
  return 1
}

prune_apt_package_manifest() {
  [[ -f "$APT_MANIFEST" && ! -L "$APT_MANIFEST" ]] || return 0
  local temporary package
  temporary="$(mktemp)"
  while IFS= read -r package; do
    [[ -n "$package" ]] || continue
    if apt_package_is_installed "$package"; then printf '%s\n' "$package" >> "$temporary"; fi
  done < "$APT_MANIFEST"
  if [[ -s "$temporary" ]]; then
    install -o root -g root -m 0600 "$temporary" "$APT_MANIFEST"
  else
    rm -f -- "$APT_MANIFEST"
    rmdir -- "$APT_STATE_DIR" 2>/dev/null || true
  fi
  rm -f -- "$temporary"
}

purge_apt_dependencies() {
  local purge_legacy="$1" package simulation status
  local -A candidate_set=()
  local -a candidates=() planned=()
  [[ "$(id -u)" -eq 0 ]] || fail 'APT dependency cleanup must run with root privileges.'
  command -v apt-get >/dev/null 2>&1 || { warn 'APT is unavailable; system package cleanup was skipped.'; return 0; }
  command -v dpkg-query >/dev/null 2>&1 || { warn 'dpkg-query is unavailable; system package cleanup was skipped.'; return 0; }

  if [[ -e "$APT_STATE_DIR" || -L "$APT_STATE_DIR" ]]; then
    [[ -d "$APT_STATE_DIR" && ! -L "$APT_STATE_DIR" ]] ||
      fail "Refusing to read a symlinked or invalid APT state directory: $APT_STATE_DIR"
  fi
  if [[ -e "$APT_MANIFEST" || -L "$APT_MANIFEST" ]]; then
    [[ -f "$APT_MANIFEST" && ! -L "$APT_MANIFEST" ]] ||
      fail "Refusing to read a symlinked or invalid APT ownership manifest: $APT_MANIFEST"
    [[ "$(stat -c '%u' -- "$APT_MANIFEST" 2>/dev/null || true)" == 0 ]] ||
      fail "APT ownership manifest is not root-owned: $APT_MANIFEST"
    while IFS= read -r package; do
      [[ -n "$package" ]] || continue
      [[ "$package" =~ ^[a-z0-9][a-z0-9+.-]*$ ]] ||
        fail "Invalid package name in APT ownership manifest: $package"
      if is_protected_system_python_package "$package"; then
        warn "Preserving system Python package recorded by FLASH: $package"
      elif apt_package_is_installed "$package"; then
        candidate_set["$package"]=1
      fi
    done < "$APT_MANIFEST"
  fi

  if [[ "$purge_legacy" == 1 ]]; then
    # These direct package names are the complete known APT request set from
    # pre-3.4 installers. They are considered only after explicit user opt-in.
    for package in conky-all conky-std conky-cli conky python3-tk libsecret-tools gnome-keyring; do
      if is_protected_system_python_package "$package"; then
        warn "Preserving protected system package: $package"
      elif apt_package_is_installed "$package"; then
        candidate_set["$package"]=1
      fi
    done
  elif [[ ! -f "$APT_MANIFEST" ]]; then
    warn 'No FLASH APT ownership ledger exists (legacy install). Use --purge-apt to opt in to removing known legacy direct dependencies.'
  fi

  if (( ${#candidate_set[@]} == 0 )); then
    log 'No installed, removable FLASH-owned APT packages were found.'
    return 0
  fi
  mapfile -t candidates < <(printf '%s\n' "${!candidate_set[@]}" | LC_ALL=C sort -u)
  simulation="$(mktemp)"
  if ! LC_ALL=C apt-get -s -o 'DPkg::Lock::Timeout=300' purge --no-auto-remove "${candidates[@]}" > "$simulation" 2>&1; then
    warn 'APT purge simulation failed; no packages were removed and the ownership ledger was retained.'
    tail -n 24 "$simulation" >&2 || true
    rm -f -- "$simulation"
    return 0
  fi
  mapfile -t planned < <(
    awk '$1 == "Remv" || $1 == "Purg" { package = $2; sub(/:.*/, "", package); print package }' "$simulation" |
      LC_ALL=C sort -u
  )
  if (( ${#planned[@]} == 0 )); then
    warn 'APT proposed no package removals; the ownership ledger was retained for review.'
    rm -f -- "$simulation"
    prune_apt_package_manifest
    return 0
  fi
  for package in "${planned[@]}"; do
    if [[ -z "${candidate_set[$package]+present}" ]]; then
      warn "APT proposed removing untracked package '$package'; refusing the entire purge plan."
      tail -n 24 "$simulation" >&2 || true
      rm -f -- "$simulation"
      return 0
    fi
  done
  rm -f -- "$simulation"

  log "Purging ${#planned[@]} verified FLASH-owned APT package(s) with root privileges..."
  if DEBIAN_FRONTEND=noninteractive apt-get -o 'DPkg::Lock::Timeout=300' \
      purge -y --no-auto-remove "${planned[@]}"; then
    log 'APT package purge completed without autoremove.'
  else
    status=$?
    warn "APT package purge returned exit $status; remaining installed packages stay recorded for retry."
  fi
  prune_apt_package_manifest
}

uninstall_all_users() {
  local purge_legacy_apt="${1:-0}"
  local username password uid gid gecos home shell user_count=0
  [[ "$(id -u)" -eq 0 ]] || fail 'The all-users cleanup helper must run as root.'
  [[ -r /etc/passwd ]] || fail 'Cannot enumerate local accounts (/etc/passwd is unreadable).'
  is_supported_system
  while IFS=: read -r username password uid gid gecos home shell; do
    [[ "$uid" =~ ^[0-9]+$ ]] || continue
    (( uid >= 1000 )) || continue
    [[ "$shell" != */nologin && "$shell" != */false ]] || continue
    [[ "$home" == /* && "$home" != "/" && "$home" != "/root" ]] || continue
    [[ -d "$home" && ! -L "$home" ]] || continue
    [[ "$(stat -c '%u' -- "$home" 2>/dev/null || true)" == "$uid" ]] || { warn "Skipping home not owned by account $username (UID $uid)."; continue; }
    uninstall_user_home "$username" "$uid" "$home"
    user_count=$((user_count + 1))
  done < /etc/passwd
  remove_system_level_widget_artifacts
  log "All-user cleanup completed for $user_count local login account(s)."
  purge_apt_dependencies "$purge_legacy_apt"
  log 'The system Python runtime is preserved; apt autoremove is never used.'
}

uninstall_widgets() {
  local purge=0 all_users=0 purge_apt_legacy=0 source_path
  while (( $# > 0 )); do
    case "$1" in
      --purge) purge=1 ;;
      --all-users) all_users=1 ;;
      --purge-apt) purge_apt_legacy=1 ;;
      *) fail 'Usage: uninstall [--purge] | uninstall --all-users --purge [--purge-apt]' ;;
    esac
    shift
  done
  if (( purge_apt_legacy )) && (( ! all_users || ! purge )); then
    fail 'uninstall --purge-apt requires --all-users --purge.'
  fi
  if (( all_users )); then
    (( purge )) || fail 'uninstall --all-users requires --purge because it removes every eligible local user profile.'
    if (( EUID != 0 )); then
      command -v sudo >/dev/null 2>&1 || fail 'sudo is required for all-users cleanup.'
      source_path="$(readlink -f -- "$0")"
      [[ -f "$source_path" ]] || fail 'Cannot locate installer source for privileged all-users cleanup.'
      sudo -v || fail 'Administrator authentication failed; no all-users cleanup was performed.'
      if (( purge_apt_legacy )); then
        sudo bash "$source_path" uninstall --all-users --purge --purge-apt
      else
        sudo bash "$source_path" uninstall --all-users --purge
      fi
      return $?
    fi
    uninstall_all_users "$purge_apt_legacy"
    return $?
  fi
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
