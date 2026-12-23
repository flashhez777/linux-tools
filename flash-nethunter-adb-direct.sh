#!/usr/bin/env bash
# FLASH NetHunter Direct ADB — no SSH and no Termux.
set -Eeuo pipefail

VERSION="1.0.0"
RAW_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-nethunter-adb-direct.sh"
INSTALL_PATH="$HOME/.local/bin/nethunter-adb"
APP_DIR="$HOME/.local/share/flash-nethunter-adb"

info() { printf '[FLASH NetHunter ADB] %s\n' "$*"; }
fail() { printf '[FLASH NetHunter ADB][ERROR] %s\n' "$*" >&2; exit 1; }

ensure_adb() {
  if ! command -v adb >/dev/null 2>&1; then
    local -a sudo_cmd=()
    if (( EUID != 0 )); then
      command -v sudo >/dev/null 2>&1 || fail "sudo is required to install adb."
      sudo_cmd=(sudo)
    fi
    info "Installing Android platform-tools..."
    "${sudo_cmd[@]}" apt-get -o DPkg::Lock::Timeout=180 update
    "${sudo_cmd[@]}" apt-get -o DPkg::Lock::Timeout=180 install -y adb
  fi
  command -v adb >/dev/null 2>&1 || fail "ADB installation failed."
}

bootstrap_self() {
  mkdir -p "$HOME/.local/bin" "$APP_DIR"
  chmod 0700 "$APP_DIR"
  local tmp
  tmp="$(mktemp "$APP_DIR/bridge.XXXXXX")"
  curl --proto '=https' --tlsv1.2 --fail --location --silent --show-error --retry 3 "$RAW_URL" -o "$tmp" || {
    rm -f "$tmp"
    fail "Could not download the current bridge script."
  }
  bash -n "$tmp" || { rm -f "$tmp"; fail "Downloaded script has invalid Bash syntax."; }
  install -m 0755 "$tmp" "$INSTALL_PATH"
  rm -f "$tmp"
  info "Installed CLI: $INSTALL_PATH"
}

adb_device_ready() {
  adb start-server >/dev/null
  local listing
  listing="$(adb devices -l 2>&1)" || fail "ADB could not start."
  local count
  count="$(awk 'NR > 1 && $2 == "device" { n++ } END { print n+0 }' <<<"$listing")"
  [[ "$count" == "1" ]] && return 0
  printf '%s\n' "$listing"
  grep -q $'\tunauthorized' <<<"$listing" && fail "Unlock Android and accept the USB debugging prompt."
  grep -q $'\toffline' <<<"$listing" && fail "The phone is offline in ADB. Reconnect USB."
  (( count > 1 )) && fail "More than one device is connected. Set ANDROID_SERIAL to select one."
  fail "No authorized device found. Enable Developer options > USB debugging."
}

root_check() {
  local result
  if ! result="$(adb shell su -c 'id -u' 2>&1 | tr -d '\r')"; then
    printf '%s\n' "$result" >&2
    fail "Android root access failed. This requires a rooted NetHunter Lite/Full device."
  fi
  [[ "$result" == "0" ]] || {
    printf '%s\n' "$result" >&2
    fail "Root was not granted. Approve the Magisk/su request on the phone and retry."
  }
}

find_launcher() {
  local result
  if ! result="$(adb shell su -c 'p="$(command -v bootkali_login 2>/dev/null || true)"; if [ -n "$p" ]; then echo "$p"; elif [ -x /system/bin/bootkali_login ]; then echo /system/bin/bootkali_login; elif [ -x /system/xbin/bootkali_login ]; then echo /system/xbin/bootkali_login; else exit 42; fi' 2>&1 | tr -d '\r')"; then
    printf '%s\n' "$result" >&2
    fail "bootkali_login was not found. Open the NetHunter app and install/mount the Kali chroot in Chroot Manager. Rootless edition is not supported."
  fi
  [[ "$result" == /*bootkali_login ]] || fail "Unexpected launcher path: $result"
  printf '%s\n' "$result"
}

do_check() {
  ensure_adb
  adb_device_ready
  info "Connected Android device:"
  adb shell getprop ro.product.model | tr -d '\r'
  info "Checking root access..."
  root_check
  info "Checking NetHunter chroot..."
  local launcher
  launcher="$(find_launcher)"
  info "Ready: $launcher"
  info "No SSH, Termux, password, key, or phone-side network service required."
}

do_connect() {
  ensure_adb
  adb_device_ready
  info "Requesting Android root access. Approve the Magisk prompt on the phone if it appears."
  root_check
  local launcher
  launcher="$(find_launcher)"
  info "Starting NetHunter directly over ADB: $launcher"
  info "Type exit to disconnect."
  exec adb shell -tt su -c "$launcher"
}

show_help() {
  cat <<HELP
FLASH NetHunter Direct ADB $VERSION

  curl -fsSL $RAW_URL | bash    Install/update CLI and connect
  nethunter-adb                 Open interactive NetHunter shell
  nethunter-adb check           Verify USB, root, and NetHunter chroot
  nethunter-adb status          List ADB devices
  nethunter-adb update          Update this CLI
  nethunter-adb help            Show help

Requirements: rooted Android with NetHunter Lite/Full, working su/Magisk,
NetHunter chroot installed, USB debugging enabled and authorized.

No SSH server, Termux, password, key, or phone-side network service is used.
Rootless NetHunter is not supported by this direct ADB/chroot method.
HELP
}

MODE="${1:-connect}"
if [[ "${BASH_SOURCE[0]}" != "$INSTALL_PATH" ]]; then
  ensure_adb
  bootstrap_self
  exec bash "$INSTALL_PATH" "$MODE"
fi

case "$MODE" in
  connect|--connect) do_connect ;;
  check|--check) do_check ;;
  status|--status) ensure_adb; adb start-server >/dev/null; adb devices -l ;;
  update|--update) ensure_adb; bootstrap_self ;;
  install|--install) ensure_adb; bootstrap_self; info "Run nethunter-adb to connect." ;;
  help|-h|--help) show_help ;;
  *) show_help >&2; fail "Unknown command: $MODE" ;;
esac
