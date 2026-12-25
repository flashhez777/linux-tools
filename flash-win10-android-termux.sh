#!/data/data/com.termux/files/usr/bin/bash
# FLASH Windows 10-inspired Android appearance and conservative performance profile.
# Android system changes are allowlisted, backed up, root/Shizuku-gated and reversible.
# Wallpaper is applied through the official Termux:API WallpaperManager bridge.

set -uo pipefail

APP_NAME='FLASH Windows 10 Android Setup'
CONFIG_DIR="${HOME}/.config/flash-win10-android"
CACHE_DIR="${HOME}/.cache/flash-win10-android"
ANIMATION_BACKUP="${CONFIG_DIR}/animation-scales.tsv"
PROFILE_BACKUP="${CONFIG_DIR}/developer-profile.tsv"
WALLPAPER_FILE="${CACHE_DIR}/windows10-hero-android.png"
PORT_FILE="${CACHE_DIR}/wallpaper-server.port"
SERVER_LOG="${CACHE_DIR}/wallpaper-server.log"
PRIV_MODE='none'
SERVER_PID=''

mkdir -p "$CONFIG_DIR" "$CACHE_DIR" || exit 1

BLUE='\033[1;34m'
GREEN='\033[1;32m'
YELLOW='\033[1;33m'
RED='\033[1;31m'
RESET='\033[0m'
say()  { printf '%b\n' "$*"; }
ok()   { say "${GREEN}[ OK ]${RESET} $*"; }
warn() { say "${YELLOW}[WARN]${RESET} $*"; }
err()  { say "${RED}[ERROR]${RESET} $*" >&2; }
info() { say "${BLUE}[INFO]${RESET} $*"; }

usage() {
  cat <<'USAGE'
FLASH Windows 10 Android Setup

Usage:
  bash flash-win10-android-termux.sh --auto       Apply wallpaper + safe Android profile
  bash flash-win10-android-termux.sh --wallpaper  Generate and set Home + Lock screen wallpaper
  bash flash-win10-android-termux.sh --tune       Apply the reversible Developer Options profile
  bash flash-win10-android-termux.sh --apply      Alias for --auto
  bash flash-win10-android-termux.sh --launcher   Open the Square Home Play Store listing
  bash flash-win10-android-termux.sh --restore    Restore saved Android settings
  bash flash-win10-android-termux.sh --report     Show Android, resolution and privilege status
  bash flash-win10-android-termux.sh --magisk-prepare Download/verify Magisk, open Android's installer, and verify installation
  bash flash-win10-android-termux.sh --magisk-resume  Verify an approved install and open the Magisk app
  bash flash-win10-android-termux.sh --reboot     Reboot only after Magisk/root is installed (requires UID 0 and typed confirmation)
  bash flash-win10-android-termux.sh --help       Show this help

Wallpaper:
  The script generates a Windows 10-inspired PNG and applies it with termux-wallpaper.
  It uses a short-lived localhost HTTP server so the Termux:API companion can read the
  image without broad shared-storage access. Install the Termux:API Android app from the
  same signing source as Termux, plus the termux-api package inside Termux.

Privileges:
  Root (su/Magisk): settings writes run through an explicitly authorized UID-0 shell.
  Shizuku (rish): settings writes run through the authorized Android shell (UID 2000).
  No privilege: wallpaper can still be set, but protected Android settings are not changed.
  A script cannot create root access, bypass a Magisk denial, or unlock the bootloader.
  Initial Magisk installation still requires an unlocked bootloader, the exact matching stock image,
  image patching in Magisk, and a device-specific flash step. Bootloader unlocking may erase all data.
  This script never guesses a partition, unlocks the bootloader, flashes an image, or auto-reboots after APK installation.

The profile changes only a conservative, allowlisted set of performance/debug controls.
It does not disable security, ADB authentication, thermal limits, services, or apps.
USAGE
}

is_android() {
  command -v getprop >/dev/null 2>&1 &&
    [ -n "$(getprop ro.build.version.release 2>/dev/null || true)" ]
}

getprop_value() {
  getprop "$1" 2>/dev/null | tr -d '\r' | tail -n 1
}

run_privileged() {
  local command_text="$1"
  case "$PRIV_MODE" in
    root)
      if [ "$(id -u 2>/dev/null || echo 99999)" = '0' ]; then
        bash -c "$command_text"
      else
        su -c "$command_text"
      fi
      ;;
    shizuku)
      rish -c "$command_text"
      ;;
    *)
      return 126
      ;;
  esac
}

detect_privileges() {
  local uid='99999' result=''
  uid="$(id -u 2>/dev/null || echo 99999)"
  if [ "$uid" = '0' ]; then
    PRIV_MODE='root'
    ok 'Running with root UID 0.'
    return 0
  fi

  # Magisk/SuperSU may display its normal authorization prompt here.
  if command -v su >/dev/null 2>&1; then
    result="$(su -c 'id -u' 2>/dev/null | tail -n 1 || true)"
    if [ "$result" = '0' ]; then
      PRIV_MODE='root'
      ok 'Root access was authorized; protected settings will use su.'
      return 0
    fi
  fi

  # Shizuku provides Android shell permissions, but it is not root.
  if command -v rish >/dev/null 2>&1; then
    result="$(rish -c 'id -u' 2>/dev/null | tail -n 1 || true)"
    if [ "$result" = '2000' ] || [ "$result" = '0' ]; then
      PRIV_MODE='shizuku'
      ok "Authorized Shizuku shell detected (UID $result; not full root unless UID 0)."
      return 0
    fi
  fi

  PRIV_MODE='none'
  warn 'No authorized root or Shizuku shell detected.'
  warn 'Termux cannot grant itself full root or bypass Android protected-settings permissions.'
  return 1
}

settings_get() {
  local namespace="$1" key="$2"
  run_privileged "settings get $namespace $key" 2>/dev/null | tr -d '\r' | tail -n 1
}

settings_put() {
  local namespace="$1" key="$2" value="$3"
  run_privileged "settings put $namespace $key $value" >/dev/null 2>&1
}

settings_delete() {
  local namespace="$1" key="$2"
  run_privileged "settings delete $namespace $key" >/dev/null 2>&1
}

is_allowed_setting() {
  case "$1:$2" in
    global:development_settings_enabled|\
    global:window_animation_scale|\
    global:transition_animation_scale|\
    global:animator_duration_scale|\
    global:always_finish_activities|\
    global:background_process_limit|\
    global:force_gpu_rendering|\
    global:force_msaa|\
    global:disable_overlays|\
    system:show_touches|\
    system:pointer_location|\
    system:show_key_presses)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

backup_animation_settings() {
  local key value tmp
  if [ -s "$ANIMATION_BACKUP" ]; then
    info 'Keeping the first-run animation backup.'
    return 0
  fi
  tmp="${ANIMATION_BACKUP}.tmp.$$"
  : > "$tmp" || return 1
  chmod 600 "$tmp" 2>/dev/null || true
  for key in window_animation_scale transition_animation_scale animator_duration_scale; do
    value="$(settings_get global "$key" || true)"
    [ -n "$value" ] || value='null'
    printf '%s\t%s\n' "$key" "$value" >> "$tmp"
  done
  mv -f -- "$tmp" "$ANIMATION_BACKUP" || return 1
  ok 'Original animation values backed up.'
}

backup_developer_settings() {
  local namespace key desired value tmp spec
  if [ -s "$PROFILE_BACKUP" ]; then
    info 'Keeping the first-run Developer Options backup.'
    return 0
  fi
  tmp="${PROFILE_BACKUP}.tmp.$$"
  : > "$tmp" || return 1
  chmod 600 "$tmp" 2>/dev/null || true
  for spec in \
    'global:development_settings_enabled:1' \
    'global:always_finish_activities:0' \
    'global:background_process_limit:-1' \
    'global:force_gpu_rendering:0' \
    'global:force_msaa:0' \
    'global:disable_overlays:0' \
    'system:show_touches:0' \
    'system:pointer_location:0' \
    'system:show_key_presses:0'; do
    IFS=':' read -r namespace key desired <<< "$spec"
    value="$(settings_get "$namespace" "$key" || true)"
    [ -n "$value" ] || value='null'
    printf '%s\t%s\t%s\n' "$namespace" "$key" "$value" >> "$tmp"
  done
  mv -f -- "$tmp" "$PROFILE_BACKUP" || return 1
  ok 'Original Developer Options values backed up.'
}

apply_one_setting() {
  local namespace="$1" key="$2" desired="$3" current
  if ! settings_put "$namespace" "$key" "$desired"; then
    warn "Android denied $namespace.$key (privilege or OEM restriction)."
    return 1
  fi
  current="$(settings_get "$namespace" "$key" || true)"
  if [ "$current" = "$desired" ] || { [ "$desired" = '0' ] && [ "$current" = '0.0' ]; }; then
    ok "$namespace.$key = $desired"
    return 0
  fi
  warn "$namespace.$key read-back was '${current:-empty}', expected '$desired'."
  return 1
}

apply_profile() {
  local failed=0 spec namespace key desired
  if [ "$PRIV_MODE" = 'none' ]; then
    warn 'Android-wide tuning skipped: root or authorized Shizuku is required.'
    info 'Enable Developer options manually for the three animation scales if needed.'
    open_developer_options || true
    return 1
  fi
  command -v settings >/dev/null 2>&1 || { err 'Android settings command is unavailable.'; return 1; }

  backup_animation_settings || { err 'Could not back up animation settings; no tuning was applied.'; return 1; }
  backup_developer_settings || { err 'Could not back up Developer Options; no tuning was applied.'; return 1; }

  info 'Applying the reversible Android performance profile...'
  for key in window_animation_scale transition_animation_scale animator_duration_scale; do
    apply_one_setting global "$key" 0 || failed=1
  done

  for spec in \
    'global:development_settings_enabled:1' \
    'global:always_finish_activities:0' \
    'global:background_process_limit:-1' \
    'global:force_gpu_rendering:0' \
    'global:force_msaa:0' \
    'global:disable_overlays:0' \
    'system:show_touches:0' \
    'system:pointer_location:0' \
    'system:show_key_presses:0'; do
    IFS=':' read -r namespace key desired <<< "$spec"
    apply_one_setting "$namespace" "$key" "$desired" || failed=1
  done

  if [ "$failed" -eq 0 ]; then
    ok 'Safe Android settings profile applied and verified.'
    return 0
  fi
  warn 'Some settings were rejected or unsupported by this Android/OEM build; backups were retained.'
  return 1
}

restore_saved_value() {
  local namespace="$1" key="$2" value="$3"
  if ! is_allowed_setting "$namespace" "$key"; then
    warn "Ignoring non-allowlisted backup entry: $namespace.$key"
    return 1
  fi
  if [ "$value" = 'null' ] || [ -z "$value" ]; then
    settings_delete "$namespace" "$key"
  elif [[ "$value" =~ ^-?[0-9]+([.][0-9]+)?$ ]]; then
    settings_put "$namespace" "$key" "$value"
  else
    warn "Ignoring invalid saved value for $namespace.$key"
    return 1
  fi
}

restore_settings() {
  local key value namespace failed=0
  if [ "$PRIV_MODE" = 'none' ]; then
    err 'Restoring protected Android settings requires root or authorized Shizuku.'
    return 1
  fi
  if [ -s "$ANIMATION_BACKUP" ]; then
    while IFS=$'\t' read -r key value; do
      case "$key" in
        window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
        *) warn "Skipping unexpected animation key: $key"; failed=1; continue ;;
      esac
      restore_saved_value global "$key" "$value" || failed=1
    done < "$ANIMATION_BACKUP"
  fi
  if [ -s "$PROFILE_BACKUP" ]; then
    while IFS=$'\t' read -r namespace key value; do
      restore_saved_value "$namespace" "$key" "$value" || failed=1
    done < "$PROFILE_BACKUP"
  fi

  if [ "$failed" -eq 0 ]; then
    rm -f -- "$ANIMATION_BACKUP" "$PROFILE_BACKUP"
    ok 'Original Android animation and Developer Options values restored.'
    return 0
  fi
  err 'Some values could not be restored; backup files were retained.'
  return 1
}

detect_resolution() {
  local size=''
  if command -v wm >/dev/null 2>&1; then
    size="$(wm size 2>/dev/null | sed -n 's/^Override size: //p' | tail -n 1)"
    [ -n "$size" ] || size="$(wm size 2>/dev/null | sed -n 's/^Physical size: //p' | tail -n 1)"
  fi
  if [[ "$size" =~ ^[0-9]+x[0-9]+$ ]]; then
    printf '%s' "$size"
  else
    printf '%s' '720x1600'
  fi
}

generate_wallpaper() {
  local dimensions width height
  if ! command -v python3 >/dev/null 2>&1; then
    if command -v pkg >/dev/null 2>&1; then
      info 'Installing the small Python runtime required to generate the wallpaper...'
      pkg install -y python || return 1
    else
      err 'Python 3 is missing and the Termux pkg installer is unavailable.'
      return 1
    fi
  fi
  dimensions="$(detect_resolution)"
  width="${dimensions%x*}"
  height="${dimensions#*x}"
  python3 - "$WALLPAPER_FILE" "$width" "$height" <<'PY'
import math
import struct
import sys
import zlib

path = sys.argv[1]
width = max(240, min(1440, int(sys.argv[2])))
height = max(480, min(3200, int(sys.argv[3])))
# Keep full device aspect ratio if the source dimensions exceed safe pixel bounds.
source_w, source_h = width, height
scale = min(1.0, 1440.0 / max(source_w, source_h))
width = max(240, int(source_w * scale))
height = max(480, int(source_h * scale))

def chunk(kind, data):
    return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data) & 0xffffffff)

raw = bytearray()
cx, cy = width * 0.50, height * 0.515
for y in range(height):
    raw.append(0)  # PNG filter: None
    fy = y / max(1, height - 1)
    for x in range(width):
        fx = x / max(1, width - 1)
        radial = max(0.0, 1.0 - (((fx - 0.50) / 0.66) ** 2 + ((fy - 0.515) / 0.30) ** 2))
        # Deep Windows-blue gradient with a cyan glow behind the window mark.
        r = 3 + int(10 * fy + 5 * radial)
        g = 11 + int(30 * fy + 42 * radial)
        b = 31 + int(93 * fy + 110 * radial)

        # Four bright, slightly perspective-skewed panes forming a Windows-style mark.
        nx = fx - 0.18 - (fy - 0.515) * 0.055
        ny = (fy - 0.415) / 0.20
        nx /= 0.64
        gap_x, gap_y = 0.035, 0.045
        left = 0.0 <= nx <= 0.5 - gap_x / 2
        right = 0.5 + gap_x / 2 <= nx <= 1.0
        top = 0.0 <= ny <= 0.5 - gap_y / 2
        bottom = 0.5 + gap_y / 2 <= ny <= 1.0
        if (left or right) and (top or bottom):
            pane_glow = max(0.0, 1.0 - abs(nx - 0.5) * 0.25 - abs(ny - 0.5) * 0.20)
            r = int(75 + 24 * pane_glow)
            g = int(174 + 43 * pane_glow)
            b = 245 + int(10 * pane_glow)
        raw.extend((min(255, r), min(255, g), min(255, b)))

png = bytearray(b'\x89PNG\r\n\x1a\n')
png.extend(chunk(b'IHDR', struct.pack('!2I5B', width, height, 8, 2, 0, 0, 0)))
png.extend(chunk(b'IDAT', zlib.compress(bytes(raw), 6)))
png.extend(chunk(b'IEND', b''))
with open(path, 'wb') as output:
    output.write(png)
print(f'Generated Windows 10-inspired wallpaper: {width}x{height} ({len(png)} bytes)')
PY
}

start_wallpaper_server() {
  rm -f -- "$PORT_FILE"
  python3 - "$WALLPAPER_FILE" "$PORT_FILE" >"$SERVER_LOG" 2>&1 <<'PY' &
import http.server
import os
import sys

image_path, port_path = sys.argv[1:3]
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/wallpaper.png':
            self.send_error(404)
            return
        try:
            with open(image_path, 'rb') as image:
                payload = image.read()
        except OSError:
            self.send_error(500)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'image/png')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self, *_args):
        pass

server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
with open(port_path, 'w', encoding='ascii') as handle:
    handle.write(str(server.server_address[1]))
server.serve_forever()
PY
  SERVER_PID=$!
  local attempt=0
  while [ "$attempt" -lt 50 ] && [ ! -s "$PORT_FILE" ]; do
    sleep 0.1
    attempt=$((attempt + 1))
  done
  if [ ! -s "$PORT_FILE" ]; then
    err 'Could not start the temporary local wallpaper server.'
    stop_wallpaper_server
    return 1
  fi
  return 0
}

stop_wallpaper_server() {
  if [ -n "$SERVER_PID" ]; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    SERVER_PID=''
  fi
  rm -f -- "$PORT_FILE"
}

open_termux_api_page() {
  local url='https://f-droid.org/packages/com.termux.api/'
  warn 'Install the Termux:API Android companion app from the same source/signing channel as Termux.'
  warn 'The termux-api command-line package is separate from the Android companion app.'
  if command -v termux-open-url >/dev/null 2>&1; then
    termux-open-url "$url" >/dev/null 2>&1 || true
  else
    say "Open this installation page manually: $url"
  fi
}

apply_wallpaper() {
  local install_output port url output rc home_ok=0 lock_ok=0
  if ! command -v termux-wallpaper >/dev/null 2>&1; then
    if command -v pkg >/dev/null 2>&1; then
      info 'Installing the Termux:API command-line package...'
      pkg install -y termux-api || true
    fi
  fi
  if ! command -v termux-wallpaper >/dev/null 2>&1; then
    err 'termux-wallpaper command is unavailable.'
    open_termux_api_page
    return 1
  fi
  if ! generate_wallpaper; then
    err 'Wallpaper generation failed.'
    return 1
  fi
  if ! start_wallpaper_server; then
    return 1
  fi
  trap 'stop_wallpaper_server' EXIT INT TERM
  port="$(cat "$PORT_FILE" 2>/dev/null || true)"
  url="http://127.0.0.1:${port}/wallpaper.png"

  output="$(termux-wallpaper -u "$url" 2>&1)"
  rc=$?
  say "$output"
  if [ "$rc" -eq 0 ] && [[ "$output" == *'Wallpaper set successfully!'* ]]; then
    home_ok=1
    ok 'Home-screen wallpaper applied and confirmed by Android WallpaperManager.'
  else
    warn 'Home-screen wallpaper was not confirmed by Termux:API.'
  fi

  output="$(termux-wallpaper -l -u "$url" 2>&1)"
  rc=$?
  say "$output"
  if [ "$rc" -eq 0 ] && [[ "$output" == *'Wallpaper set successfully!'* ]]; then
    lock_ok=1
    ok 'Lock-screen wallpaper applied and confirmed by Android WallpaperManager.'
  else
    warn 'Lock-screen wallpaper was not confirmed; this OEM may not expose lock-screen wallpaper support.'
  fi
  stop_wallpaper_server
  trap - EXIT INT TERM

  if [ "$home_ok" -eq 1 ] && [ "$lock_ok" -eq 1 ]; then
    return 0
  fi
  if [ "$home_ok" -eq 1 ] || [ "$lock_ok" -eq 1 ]; then
    warn 'Wallpaper was only partially applied; inspect the Android result above.'
    return 1
  fi
  err 'Wallpaper was not applied. Check that the Termux:API app is installed, matches the Termux signing source, and is allowed to run.'
  open_termux_api_page
  return 1
}

open_developer_options() {
  if [ "$PRIV_MODE" != 'none' ]; then
    run_privileged 'am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS' >/dev/null 2>&1 && return 0
  fi
  if command -v am >/dev/null 2>&1; then
    am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS >/dev/null 2>&1 && return 0
  fi
  warn 'Open Settings > System > Developer options manually (OEM menu names may differ).'
  return 1
}

open_launcher_page() {
  local url='https://play.google.com/store/apps/details?id=com.ss.squarehome2'
  if command -v termux-open-url >/dev/null 2>&1; then
    termux-open-url "$url" >/dev/null 2>&1 && { ok 'Opened Square Home in Google Play.'; return 0; }
  fi
  warn "Open Square Home manually: $url"
  return 1
}

open_home_settings() {
  if [ "$PRIV_MODE" != 'none' ] && run_privileged 'am start -a android.settings.HOME_SETTINGS' >/dev/null 2>&1; then
    ok 'Opened Android Home-app settings.'
    return 0
  fi
  if command -v am >/dev/null 2>&1 && am start -a android.settings.HOME_SETTINGS >/dev/null 2>&1; then
    ok 'Opened Android Home-app settings.'
    return 0
  fi
  warn 'Open Settings > Apps > Default apps > Home app and select Square Home manually.'
  return 1
}


magisk_device_report() {
  local key value tmp model locked vbmeta
  tmp="${CONFIG_DIR}/magisk-device-report.txt.tmp.$$"
  {
    printf 'FLASH MAGISK PREPARATION REPORT\n'
    printf 'Collected: %s\n' "$(date -Iseconds 2>/dev/null || date)"
    for key in \
      ro.product.manufacturer \
      ro.product.model \
      ro.product.device \
      ro.build.version.release \
      ro.build.version.sdk \
      ro.build.display.id \
      ro.build.fingerprint \
      ro.boot.flash.locked \
      ro.boot.vbmeta.device_state \
      ro.boot.verifiedbootstate \
      ro.oem_unlock_supported \
      sys.oem_unlock_allowed; do
      value="$(getprop_value "$key")"
      [ -n "$value" ] || value='unknown'
      printf '%s=%s\n' "$key" "$value"
    done
  } > "$tmp" || return 1
  chmod 600 "$tmp" 2>/dev/null || true
  mv -f -- "$tmp" "${CONFIG_DIR}/magisk-device-report.txt" || return 1

  model="$(getprop_value ro.product.model)"
  locked="$(getprop_value ro.boot.flash.locked)"
  vbmeta="$(getprop_value ro.boot.vbmeta.device_state)"
  info "Device: ${model:-unknown}; Android $(getprop_value ro.build.version.release), API $(getprop_value ro.build.version.sdk)"
  info "Build: $(getprop_value ro.build.display.id)"
  info "Bootloader locked property: ${locked:-unknown}; vbmeta state: ${vbmeta:-unknown}"
  if [ "$locked" = '1' ] || [ "$vbmeta" = 'locked' ]; then
    warn 'The device reports a locked bootloader. Magisk cannot be flashed until the bootloader is unlocked.'
    warn 'OEM bootloader unlocking normally factory-resets the phone. Back up your data first.'
    warn 'This script will not silently unlock it or trigger a wipe.'
  elif [ "$locked" = '0' ] || [ "$vbmeta" = 'unlocked' ]; then
    ok 'The bootloader reports an unlocked state.'
  else
    warn 'Bootloader state is unknown; verify it with the device-specific OEM/fastboot method.'
  fi

  if [[ "$(printf '%s' "$model" | tr '[:upper:]' '[:lower:]')" == *'note 9'* ]]; then
    info 'CUBOT Note 9 detected. Its official support page lists multiple firmware revisions.'
    info 'Use only the firmware image matching this exact installed build:'
    say 'https://cubot.net/Support/id/68/cid/18?l=en-us'
  fi
  ok "Device report saved: ${CONFIG_DIR}/magisk-device-report.txt"
}

download_official_magisk_apk() {
  local release_json metadata tag url digest size expected actual apk_tmp
  local release_api='https://api.github.com/repos/topjohnwu/Magisk/releases/latest'

  command -v curl >/dev/null 2>&1 || {
    command -v pkg >/dev/null 2>&1 || { err 'curl and the Termux pkg manager are unavailable.'; return 1; }
    pkg install -y curl || return 1
  }
  command -v python3 >/dev/null 2>&1 || {
    command -v pkg >/dev/null 2>&1 || { err 'Python 3 is required to parse official release metadata.'; return 1; }
    pkg install -y python || return 1
  }
  command -v sha256sum >/dev/null 2>&1 || {
    command -v pkg >/dev/null 2>&1 || { err 'sha256sum is unavailable.'; return 1; }
    pkg install -y coreutils || return 1
  }

  release_json="${CACHE_DIR}/magisk-release-latest.json"
  metadata="${CACHE_DIR}/magisk-release-metadata.tsv"
  if ! curl -fsSL --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
      -H 'Accept: application/vnd.github+json' "$release_api" -o "$release_json"; then
    err 'Could not retrieve the official Magisk release metadata from GitHub.'
    return 1
  fi

  if ! python3 - "$release_json" > "$metadata" <<'PY'
import json
import re
import sys

try:
    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        release = json.load(handle)
    tag = release["tag_name"]
    assets = release.get("assets", [])
    matches = [
        item for item in assets
        if re.fullmatch(r"Magisk-v[0-9][A-Za-z0-9._-]*\.apk", item.get("name", ""))
    ]
    if len(matches) != 1:
        raise ValueError("Expected exactly one official Magisk-v*.apk release asset")
    asset = matches[0]
    digest = asset.get("digest") or ""
    url = asset.get("browser_download_url") or ""
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise ValueError("GitHub release asset has no valid SHA-256 digest")
    if not re.fullmatch(r"https://github\.com/topjohnwu/Magisk/releases/download/[^/]+/Magisk-v[^/]+\.apk", url):
        raise ValueError("Unexpected Magisk release asset URL")
    if not re.fullmatch(r"v[0-9][A-Za-z0-9._-]*", tag):
        raise ValueError("Unexpected Magisk release tag")
    print(tag, url, digest.lower(), int(asset.get("size", 0)), sep="\t")
except Exception as exc:
    print("Magisk release metadata rejected: " + str(exc), file=sys.stderr)
    sys.exit(1)
PY
  then
    err 'Official Magisk release metadata failed validation.'
    rm -f -- "$metadata"
    return 1
  fi

  IFS=$'\t' read -r tag url digest size < "$metadata"
  rm -f -- "$metadata"
  expected="${digest#sha256:}"
  apk_tmp="${CACHE_DIR}/Magisk-${tag}.apk.part"
  MAGISK_APK="${CACHE_DIR}/Magisk-${tag}.apk"
  rm -f -- "$apk_tmp"

  info "Downloading official Magisk ${tag} APK..."
  if ! curl -fsSL --retry 3 --connect-timeout 15 --proto '=https' --tlsv1.2 \
      "$url" -o "$apk_tmp"; then
    err 'Official Magisk APK download failed.'
    rm -f -- "$apk_tmp"
    return 1
  fi

  actual="$(sha256sum "$apk_tmp")"
  actual="${actual%% *}"
  if [ "$actual" != "$expected" ]; then
    err 'Magisk APK SHA-256 mismatch; refusing to open or install this file.'
    rm -f -- "$apk_tmp"
    return 1
  fi
  mv -f -- "$apk_tmp" "$MAGISK_APK" || return 1
  chmod 600 "$MAGISK_APK" 2>/dev/null || true
  ok "Official Magisk ${tag} APK downloaded and SHA-256 verified."
  info "APK: $MAGISK_APK"
  info "SHA-256: $actual"
}

magisk_app_installed() {
  local package_path=''
  if command -v pm >/dev/null 2>&1; then
    package_path="$(pm path com.topjohnwu.magisk 2>/dev/null || true)"
  fi
  case "$package_path" in
    package:*) return 0 ;;
  esac
  if command -v cmd >/dev/null 2>&1; then
    package_path="$(cmd package path com.topjohnwu.magisk 2>/dev/null || true)"
  fi
  case "$package_path" in
    package:*) return 0 ;;
    *) return 1 ;;
  esac
}
wait_for_magisk_installation() {
  local timeout="${FLASH_MAGISK_INSTALL_TIMEOUT:-120}" elapsed=0
  if ! [[ "$timeout" =~ ^[0-9]+$ ]]; then
    timeout=120
  fi
  while [ "$elapsed" -lt "$timeout" ]; do
    if magisk_app_installed; then
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  magisk_app_installed
}

launch_magisk_app() {
  local output=''
  if command -v am >/dev/null 2>&1; then
    if output="$(am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p com.topjohnwu.magisk 2>&1)"; then
      case "$output" in
        *'Error:'*|*'Exception'*|*'unable to resolve'*)
          warn "Android could not launch Magisk: $output"
          ;;
        *)
          ok 'Magisk app opened through Android Activity Manager.'
          return 0
          ;;
      esac
    fi
  fi
  if command -v monkey >/dev/null 2>&1 &&
     monkey -p com.topjohnwu.magisk 1 >/dev/null 2>&1; then
    ok 'Magisk app opened through Android launcher.'
    return 0
  fi
  err 'Magisk is installed, but Android did not expose a launchable activity to Termux.'
  warn 'Open Magisk from the Android app drawer.'
  return 1
}

resume_magisk_app() {
  if ! magisk_app_installed; then
    err 'Magisk app is not installed or Android did not expose its package to Termux.'
    info 'Approve the Android package-installer prompt, then run this command again:'
    say "bash $0 --magisk-resume"
    return 1
  fi
  ok 'Magisk package installation was detected.'
  launch_magisk_app
}

prepare_magisk_app() {
  magisk_device_report || { err 'Could not save the device report.'; return 1; }
  download_official_magisk_apk || return 1

  if magisk_app_installed; then
    info 'Magisk app is already installed; skipping the APK update prompt.'
    launch_magisk_app
    return $?
  fi

  if ! command -v termux-open >/dev/null 2>&1; then
    if command -v pkg >/dev/null 2>&1; then
      pkg install -y termux-tools || true
    fi
  fi
  if ! command -v termux-open >/dev/null 2>&1; then
    err 'termux-open is unavailable; cannot launch Android Package Installer.'
    say "Open this APK in Android Files: $MAGISK_APK"
    return 1
  fi
  if ! termux-open --view --content-type application/vnd.android.package-archive "$MAGISK_APK"; then
    err 'Could not open the APK installer automatically.'
    say "Open this file manually in Android Files: $MAGISK_APK"
    return 1
  fi

  ok 'Android Package Installer opened for the verified Magisk APK.'
  info 'Approve Install in Android. The installer may first ask you to allow Termux to install unknown apps.'
  info "Waiting up to ${FLASH_MAGISK_INSTALL_TIMEOUT:-120} seconds for Android to report the installed package..."

  if wait_for_magisk_installation; then
    ok 'Magisk app installation was detected by Android Package Manager.'
    launch_magisk_app
  else
    warn 'The installer was opened but Android has not confirmed installation.'
    say 'Approve the install prompt on the device, return to Termux, then run:'
    say "bash $0 --magisk-resume"
  fi

  say ''
  say 'ROOT SETUP STATUS:'
  say 'Opening Android Package Installer is not proof of installation; the Magisk manager APK and device root are separate.'
  warn 'Installing the APK alone does NOT install root and does NOT justify an automatic reboot.'
  say 'Initial root still requires an unlocked bootloader, the exact matching stock firmware image, Magisk image patching, and a device-specific flash procedure.'
  say 'The script will not silently grant unknown-app permission, unlock the bootloader, erase user data, guess a partition, flash an image, or reboot.'
  say 'After a matching image is safely patched and flashed by the documented device-specific method, reopen Magisk and complete its requested environment setup.'
  warn "Only after root is installed and verified should you run: bash \"$0\" --reboot."
  return 0
}

reboot_device() {
  local answer=''
  if [ "$PRIV_MODE" != 'root' ]; then
    err 'A verified UID-0 root shell is required for a controlled Android reboot from Termux.'
    return 1
  fi
  say 'This will immediately reboot Android and interrupt running apps.'
  read -r -p 'Type REBOOT to continue: ' answer
  if [ "$answer" != 'REBOOT' ]; then
    warn 'Reboot cancelled.'
    return 1
  fi
  run_privileged 'reboot'
}

show_report() {
  say 'ANDROID DEVICE REPORT'
  say "Manufacturer : $(getprop_value ro.product.manufacturer)"
  say "Model        : $(getprop_value ro.product.model)"
  say "Android      : $(getprop_value ro.build.version.release) (API $(getprop_value ro.build.version.sdk))"
  say "Resolution   : $(detect_resolution)"
  say "Privileges   : $PRIV_MODE"
  say "Wallpaper    : $WALLPAPER_FILE"
  say "Backups      : $ANIMATION_BACKUP ; $PROFILE_BACKUP"
}

if [ "${1:-}" = '--help' ] || [ "${1:-}" = '-h' ]; then
  usage
  exit 0
fi
if ! is_android; then
  err 'Run this script inside Termux on Android.'
  exit 1
fi

# Actions that do not need Android-wide privileges must not trigger a Magisk prompt.
case "${1:-}" in
  --magisk-prepare)
    prepare_magisk_app
    exit $?
    ;;
  --magisk-resume)
    resume_magisk_app
    exit $?
    ;;
  --wallpaper)
    apply_wallpaper
    exit $?
    ;;
  --launcher)
    open_launcher_page
    exit $?
    ;;
  --report)
    PRIV_MODE='not-probed'
    show_report
    exit 0
    ;;
  --restore|--tune|--auto|--apply|--reboot|'')
    detect_privileges || true
    ;;
  *)
    err "Unknown option: $1"
    usage
    exit 2
    ;;
esac

case "${1:-}" in
  --restore)
    restore_settings
    exit $?
    ;;
  --tune)
    apply_profile
    exit $?
    ;;
  --reboot)
    reboot_device
    exit $?
    ;;
esac

say "${BLUE}${APP_NAME}${RESET}"
say "Android: $(getprop_value ro.build.version.release) | Privilege mode: $PRIV_MODE"
say ''
tune_status=0
wallpaper_status=0
apply_profile || tune_status=$?
apply_wallpaper || wallpaper_status=$?
say ''
say 'Windows 10-style launcher: Square Home provides the Metro/tile home screen.'
say 'Install it and select it as the default Home app; Android does not allow silent launcher replacement.'
open_launcher_page || true
open_home_settings || true
say ''
if [ "$tune_status" -eq 0 ]; then
  ok 'Android safe performance/Developer Options profile applied.'
else
  warn 'Wallpaper may be applied, but Android settings tuning needs authorized root or Shizuku.'
fi
if [ "$wallpaper_status" -eq 0 ]; then
  ok 'Windows 10-inspired Home and Lock screen wallpapers applied.'
else
  warn 'Wallpaper application needs a working Termux:API companion app; see the instructions above.'
fi
say "Restore Android settings: bash $0 --restore"
# Return nonzero only when the wallpaper path failed; lack of root is a clearly reported optional gate.
[ "$wallpaper_status" -eq 0 ]