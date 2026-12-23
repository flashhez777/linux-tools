#!/usr/bin/env bash
# FLASH NetHunter PC Bridge — ADB USB tunnel + Termux key-authenticated SSH.
set -Eeuo pipefail

VERSION="2.0.0"
RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/flash-nethunter-bridge"
BIN_DIR="$HOME/.local/bin"
SELF_PATH="$APP_DIR/flash-nethunter-rootless-ssh-legacy.sh"
PHONE_PATH="$APP_DIR/flash-nethunter-phone-ssh.sh"
KEY_PATH="$HOME/.ssh/flash-nethunter-bridge_ed25519"
PUB_PATH="$KEY_PATH.pub"
TERMUX_USER_FILE="$APP_DIR/termux-user"
REMOTE_PORT="${NH_REMOTE_PORT:-8022}"
LOCAL_PORT="${NH_LOCAL_PORT:-22222}"

info() { printf '[FLASH NetHunter] %s\n' "$*"; }
warn() { printf '[FLASH NetHunter][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH NetHunter][ERROR] %s\n' "$*" >&2; exit 1; }

valid_port() { [[ "$1" =~ ^[0-9]+$ ]] && (( 10#$1 >= 1024 && 10#$1 <= 65535 )); }
valid_port "$REMOTE_PORT" || fail "NH_REMOTE_PORT must be between 1024 and 65535."
valid_port "$LOCAL_PORT" || fail "NH_LOCAL_PORT must be between 1024 and 65535."

apt_install() {
  local -a sudo_cmd=()
  if (( EUID != 0 )); then
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install adb and OpenSSH client."
    sudo_cmd=(sudo)
  fi
  info "Installing PC dependencies (ADB, OpenSSH client, curl)..."
  "${sudo_cmd[@]}" apt-get -o DPkg::Lock::Timeout=180 update
  "${sudo_cmd[@]}" apt-get -o DPkg::Lock::Timeout=180 install -y adb openssh-client curl
}

ensure_deps() {
  if ! command -v adb >/dev/null 2>&1 || ! command -v ssh >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
    command -v apt-get >/dev/null 2>&1 || fail "This installer targets Kali/Debian/Ubuntu Linux (apt-get required)."
    apt_install
  fi
}

ensure_key() {
  mkdir -p "$HOME/.ssh"
  chmod 0700 "$HOME/.ssh"
  if [[ ! -s "$KEY_PATH" || ! -s "$PUB_PATH" ]]; then
    rm -f "$KEY_PATH" "$PUB_PATH"
    ssh-keygen -q -t ed25519 -N '' -f "$KEY_PATH" -C "FLASH-NetHunter-PC"
  fi
  chmod 0600 "$KEY_PATH"
  chmod 0644 "$PUB_PATH"
}

adb_device_ready() {
  adb start-server >/dev/null
  local listing
  listing="$(adb devices -l 2>&1)" || fail "ADB could not start."
  if awk 'NR > 1 && $2 == "device" { found=1 } END { exit !found }' <<<"$listing"; then
    return 0
  fi
  printf '%s\n' "$listing"
  if grep -q $'\tunauthorized' <<<"$listing"; then
    fail "Unlock Android and accept the USB debugging RSA prompt."
  fi
  if grep -q $'\toffline' <<<"$listing"; then
    fail "The phone is offline in ADB. Reconnect USB and retry."
  fi
  fail "No authorized Android device found. Enable USB debugging and connect the phone."
}

push_phone_key() {
  adb_device_ready
  adb shell mkdir -p /sdcard/Download
  adb push "$PUB_PATH" /sdcard/Download/flash-nethunter-bridge.pub >/dev/null
  info "PC public key copied to Android Downloads."
}

install_client() {
  ensure_deps
  mkdir -p "$APP_DIR" "$BIN_DIR"
  chmod 0700 "$APP_DIR"
  ensure_key
  info "Downloading the latest FLASH bridge scripts..."
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --retry 3 "$RAW_BASE/flash-nethunter-rootless-ssh-legacy.sh" -o "$SELF_PATH"
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --retry 3 "$RAW_BASE/flash-nethunter-phone-ssh.sh" -o "$PHONE_PATH"
  bash -n "$SELF_PATH"
  bash -n "$PHONE_PATH"
  chmod 0700 "$SELF_PATH" "$PHONE_PATH"

  cat > "$BIN_DIR/nethunter-connect" <<'LAUNCHER'
#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/flash-nethunter-bridge"
exec bash "$APP_DIR/flash-nethunter-rootless-ssh-legacy.sh" "${1:-connect}" "${@:2}"
LAUNCHER
  chmod 0755 "$BIN_DIR/nethunter-connect"

  push_phone_key
  cat <<INSTRUCTIONS

PC setup complete.

ONE-TIME PHONE SETUP
1. Open Termux (not the Kali nh terminal).
2. Run this command in Termux:

   curl -fsSL "$RAW_BASE/flash-nethunter-phone-ssh.sh" | bash

3. Approve Android's Termux storage permission prompt if shown.
4. Return to this PC and run:

   $BIN_DIR/nethunter-connect

The phone script installs Termux OpenSSH, installs your PC's public key,
disables SSH password login, and binds SSH to phone localhost only.
The PC uses ADB USB forwarding and opens 'nh -r' after key authentication.
INSTRUCTIONS
}

load_termux_user() {
  adb_device_ready
  if adb pull /sdcard/Download/flash-nethunter-bridge.user "$TERMUX_USER_FILE" >/dev/null 2>&1; then
    TERMUX_USER="$(tr -d '\r\n' < "$TERMUX_USER_FILE")"
    [[ "$TERMUX_USER" =~ ^[a-z_][a-z0-9_-]*\$?$ ]] || fail "Invalid Termux account identity stored on phone."
  else
    fail "Phone setup is not complete. Run the mobile curl command in Termux first."
  fi
}

ssh_base_options() {
  SSH_OPTIONS=(
    -p "$LOCAL_PORT"
    -i "$KEY_PATH"
    -o IdentitiesOnly=yes
    -o PreferredAuthentications=publickey
    -o PasswordAuthentication=no
    -o KbdInteractiveAuthentication=no
    -o BatchMode=yes
    -o ConnectTimeout=8
    -o ServerAliveInterval=30
    -o ServerAliveCountMax=3
    -o UserKnownHostsFile="$APP_DIR/known_hosts"
    -o StrictHostKeyChecking=accept-new
  )
}

show_status() {
  ensure_deps
  adb_device_ready
  info "ADB devices:"
  adb devices -l
  info "ADB forwards:"
  adb forward --list || true
  if adb pull /sdcard/Download/flash-nethunter-bridge.user "$TERMUX_USER_FILE" >/dev/null 2>&1; then
    info "Termux account: $(tr -d '\r\n' < "$TERMUX_USER_FILE")"
  else
    warn "Termux phone helper has not completed setup yet."
  fi
}

stop_bridge() {
  ensure_deps
  adb forward --remove "tcp:$LOCAL_PORT" >/dev/null 2>&1 || true
  info "Removed local ADB forward tcp:$LOCAL_PORT."
}

connect_bridge() {
  ensure_deps
  ensure_key
  load_termux_user
  adb forward --remove "tcp:$LOCAL_PORT" >/dev/null 2>&1 || true
  adb forward "tcp:$LOCAL_PORT" "tcp:$REMOTE_PORT" >/dev/null
  ssh_base_options
  info "Checking key authentication to Termux user '$TERMUX_USER'..."
  if ! ssh "${SSH_OPTIONS[@]}" "$TERMUX_USER@127.0.0.1" true 2>/dev/null; then
    adb forward --remove "tcp:$LOCAL_PORT" >/dev/null 2>&1 || true
    fail "SSH key authentication failed. Re-run the mobile curl command in Termux, then retry. Check that the PC and phone use the same public key."
  fi
  info "USB tunnel active. Opening the Kali NetHunter root terminal; type exit to disconnect."
  exec ssh -tt "${SSH_OPTIONS[@]}" "$TERMUX_USER@127.0.0.1" "nh -r"
}

MODE="${1:-install}"
case "$MODE" in
  install|--install) install_client ;;
  connect|--connect) connect_bridge ;;
  status|--status) show_status ;;
  stop|--stop) stop_bridge ;;
  help|-h|--help)
    cat <<HELP
FLASH NetHunter PC Bridge $VERSION

  nethunter-connect          Connect to Kali NetHunter root shell
  nethunter-connect status   Show ADB and phone setup status
  nethunter-connect stop     Remove ADB port forwarding

The phone requires Termux + Kali NetHunter Rootless.
HELP
    ;;
  *) fail "Unknown command: $MODE" ;;
esac
