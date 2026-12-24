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
  --restore|--tune|--auto|--apply|'')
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