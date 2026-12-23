#!/usr/bin/env bash
# FLASH NetHunter PC Bridge — Install/manage the USB ADB + SSH client on Kali/Linux.
set -Eeuo pipefail

VERSION="1.0.0"
RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/flash-nethunter-bridge"
BIN_DIR="$HOME/.local/bin"
SELF_PATH="$APP_DIR/flash-nethunter-pc-bridge.sh"
PHONE_PATH="$APP_DIR/flash-nethunter-phone-ssh.sh"
REMOTE_PORT="${NH_REMOTE_PORT:-2222}"
LOCAL_PORT="${NH_LOCAL_PORT:-22222}"
SSH_USER="${NH_SSH_USER:-kali}"

info() { printf '[FLASH NetHunter] %s\n' "$*"; }
warn() { printf '[FLASH NetHunter][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH NetHunter][ERROR] %s\n' "$*" >&2; exit 1; }

valid_port() { [[ "$1" =~ ^[0-9]+$ ]] && (( 10#$1 >= 1024 && 10#$1 <= 65535 )); }
valid_port "$REMOTE_PORT" || fail "NH_REMOTE_PORT must be between 1024 and 65535."
valid_port "$LOCAL_PORT" || fail "NH_LOCAL_PORT must be between 1024 and 65535."
[[ "$SSH_USER" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || fail "Invalid SSH username: $SSH_USER"

apt_install() {
  local -a sudo_cmd=()
  if (( EUID != 0 )); then
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install adb and OpenSSH client."
    sudo_cmd=(sudo)
  fi
  info "Installing missing PC dependencies (ADB, OpenSSH client, curl)..."
  "${sudo_cmd[@]}" apt-get -o DPkg::Timeout=180 update
  "${sudo_cmd[@]}" apt-get -o DPkg::Lock::Timeout=180 install -y adb openssh-client curl
}

ensure_deps() {
  if ! command -v adb >/dev/null 2>&1 || ! command -v ssh >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
    command -v apt-get >/dev/null 2>&1 || fail "This installer targets Kali/Debian/Ubuntu Linux (apt-get required)."
    apt_install
  fi
}

show_help() {
  cat <<HELP
FLASH NetHunter PC Bridge $VERSION

Usage:
  nethunter-connect                 Open the live NetHunter SSH terminal
  nethunter-connect status          Show ADB devices and bridge forwarding
  nethunter-connect stop            Remove this bridge's ADB port forward
  nethunter-connect install         Install/update the PC client

Environment overrides:
  NH_SSH_USER=kali                  NetHunter SSH account (default: kali)
  NH_REMOTE_PORT=2222               SSH port inside NetHunter
  NH_LOCAL_PORT=22222                Local PC port forwarded to NetHunter
HELP
}

adb_device_ready() {
  adb start-server >/dev/null
  local listing
  listing="$(adb devices -l 2>&1)" || fail "ADB could not start. Check the Android platform-tools installation."
  if awk 'NR > 1 && $2 == "device" { found=1 } END { exit !found }' <<<"$listing"; then
    return 0
  fi
  printf '%s\n' "$listing"
  if grep -q $'\tunauthorized' <<<"$listing"; then
    fail "Phone is unauthorized. Unlock Android and accept the USB debugging RSA prompt."
  fi
  if grep -q $'\toffline' <<<"$listing"; then
    fail "Phone is offline in ADB. Reconnect USB and retry."
  fi
  fail "No authorized Android device found. Enable USB debugging and connect the phone by USB."
}

install_client() {
  ensure_deps
  mkdir -p "$APP_DIR" "$BIN_DIR"
  chmod 700 "$APP_DIR"
  info "Downloading the current PC bridge and phone-side helper..."
  curl --fail --location --silent --show-error --retry 3 \
    "$RAW_BASE/flash-nethunter-pc-bridge.sh" -o "$SELF_PATH"
  curl --fail --location --silent --show-error --retry 3 \
    "$RAW_BASE/flash-nethunter-phone-ssh.sh" -o "$PHONE_PATH"
  chmod 700 "$SELF_PATH" "$PHONE_PATH"

  cat > "$BIN_DIR/nethunter-connect" <<'LAUNCHER'
#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/flash-nethunter-bridge"
exec bash "$APP_DIR/flash-nethunter-pc-bridge.sh" "${1:-connect}" "${@:2}"
LAUNCHER
  chmod 755 "$BIN_DIR/nethunter-connect"

  info "Installed: $BIN_DIR/nethunter-connect"
  info "Phone helper saved to: $PHONE_PATH"
  cat <<INSTRUCTIONS

NEXT — ONE-TIME PHONE SETUP
1. Unlock the phone, enable Developer options > USB debugging, and connect USB.
2. Open the NetHunter/Termux terminal and enter:

   nh -r
   passwd $SSH_USER
   curl -fsSL "$RAW_BASE/flash-nethunter-phone-ssh.sh" -o /tmp/flash-nethunter-phone-ssh.sh
   bash /tmp/flash-nethunter-phone-ssh.sh

   The phone helper installs OpenSSH server if needed and starts a localhost-only SSH service.
3. On this PC, connect with:

   $BIN_DIR/nethunter-connect

The SSH service must be started inside NetHunter after each phone reboot unless you
configure a separate phone-side startup mechanism. USB debugging authorization is
always controlled by Android and must be approved on the phone.
INSTRUCTIONS
}

show_status() {
  ensure_deps
  adb start-server >/dev/null
  info "ADB devices:"
  adb devices -l
  info "ADB forwards:"
  adb forward --list || true
}

stop_bridge() {
  ensure_deps
  adb forward --remove "tcp:$LOCAL_PORT" >/dev/null 2>&1 || true
  info "Removed local forward tcp:$LOCAL_PORT [if it existed)."
}

connect_bridge() {
  ensure_deps
  adb_device_ready
  adb forward --remove "tcp:$LOCAL_PORT" >/dev/null 2>&1 || true
  adb forward "tcp:$LOCAL_PORT" "tcp:$REMOTE_PORT" >/dev/null
  info "USB tunnel active: PC 127.0.0.1:$LOCAL_PORT -> NetHunter 127.0.0.1:$REMOTE_PORT."
  info "Opening live SSH terminal as '$SSH_USER'. Type exit to disconnect."
  exec ssh \
    -p "$LOCAL_PORT" \
    -o ConnectTimeout=10 \
    -o ServerAliveInterval=30 \
    -o ServerAliveCountMax=3 \
    -o StrictHostKeyChecking=accept-new \
    "$SSH_USER@127.0.0.1"
}

MODE="${1:-install}"
case "$MODE" in
  install|--install) install_client ;;
  connect|--connect) connect_bridge ;;
  status|--status) show_status ;;
  stop|--stop) stop_bridge ;;
  help|-h|--help) show_help ;;
  *) show_help >&2; fail "Unknown command: $MODE" ;;
esac
