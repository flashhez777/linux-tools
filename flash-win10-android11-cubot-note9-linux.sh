#!/usr/bin/env bash
# FLASH Windows 10-style Android deployment for CUBOT Note 9 / Android 11.
# Runs on a Linux host using ADB; does not require Termux or Android root.

set -Eeuo pipefail

APP_NAME="FLASH Windows 10 Android"
PACKAGE="com.flashhez777.win10launcher"
APK_NAME="FLASH-Windows10-AndroidLauncher.apk"
RELEASE_TAG="win10-android-launcher-v1"
RELEASE_BASE="https://github.com/flashhez777/linux-tools/releases/download/$RELEASE_TAG"
APK_URL="$RELEASE_BASE/$APK_NAME"
SHA_URL="$RELEASE_BASE/$APK_NAME.sha256"

CONFIG_ROOT="$HOME/.config"
CACHE_ROOT="$HOME/.cache"
if printenv XDG_CONFIG_HOME >/dev/null 2>&1; then CONFIG_ROOT="$(printenv XDG_CONFIG_HOME)"; fi
if printenv XDG_CACHE_HOME >/dev/null 2>&1; then CACHE_ROOT="$(printenv XDG_CACHE_HOME)"; fi
CONFIG_ROOT="$CONFIG_ROOT/flash-win10-android11-cubot-note9"
CACHE_ROOT="$CACHE_ROOT/flash-win10-android11-cubot-note9"
mkdir -p "$CONFIG_ROOT" "$CACHE_ROOT"
SERIAL=""
BACKUP=""

log()  { printf '[INFO] %s\n' "$*"; }
ok()   { printf '[ OK ] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
die()  { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
FLASH Windows 10 Android setup — Linux host, no Termux

Usage:
  ./flash-win10-android11-cubot-note9-linux.sh [--apply|--status|--restore]
  ./flash-win10-android11-cubot-note9-linux.sh --serial DEVICE_ID --apply

Modes:
  --apply     Download, verify, install and configure the Windows 10 launcher.
  --status    Show the connected device and active launcher state.
  --restore   Restore backed-up settings, original Home app and wallpaper.
  --serial    Select a specific device when more than one ADB device is connected.

On the phone, enable Developer options > USB debugging and accept this PC's
RSA authorization prompt. This profile refuses devices other than CUBOT Note 9
running Android 11 / API 30.
EOF
}

MODE="apply"
while (($#)); do
  case "$1" in
    --apply) MODE="apply" ;;
    --status) MODE="status" ;;
    --restore) MODE="restore" ;;
    --serial)
      (($# >= 2)) || die "--serial requires a device identifier"
      SERIAL="$2"; shift
      ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

install_host_dependencies() {
  command -v curl >/dev/null 2>&1 || die "curl is required. Install curl on the Linux host and rerun."
  if command -v adb >/dev/null 2>&1; then return; fi

  log "ADB is missing. Installing Android Platform Tools using the host package manager..."
  if command -v apt-get >/dev/null 2>&1; then
    if [[ "$(id -u)" -eq 0 ]]; then
      apt-get update
      DEBIAN_FRONTEND=noninteractive apt-get install -y adb
    elif command -v sudo >/dev/null 2>&1; then
      sudo apt-get update
      sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y adb
    else
      die "ADB is missing. Install it with: sudo apt-get install adb"
    fi
  elif command -v pacman >/dev/null 2>&1; then
    if [[ "$(id -u)" -eq 0 ]]; then
      pacman -Sy --noconfirm android-tools
    elif command -v sudo >/dev/null 2>&1; then
      sudo pacman -Sy --noconfirm android-tools
    else
      die "ADB is missing. Install android-tools with your package manager."
    fi
  elif command -v dnf >/dev/null 2>&1; then
    if [[ "$(id -u)" -eq 0 ]]; then
      dnf install -y android-tools
    elif command -v sudo >/dev/null 2>&1; then
      sudo dnf install -y android-tools
    else
      die "ADB is missing. Install android-tools with your package manager."
    fi
  else
    die "Unsupported package manager. Install Android Platform-Tools (adb) and rerun."
  fi
  command -v adb >/dev/null 2>&1 || die "ADB installation did not produce an adb executable."
}

adb_cmd() {
  if [[ -n "$SERIAL" ]]; then adb -s "$SERIAL" "$@"; else adb "$@"; fi
}

connect_device() {
  adb start-server >/dev/null
  local output count
  output="$(adb devices -l)"
  count="$(awk '$2=="device" { n++ } END { print n+0 }' <<< "$output")"

  if [[ -n "$SERIAL" ]]; then
    if ! awk -v serial="$SERIAL" '$1==serial && $2=="device" { found=1 } END { exit !found }' <<< "$output"; then
      die "Selected serial '$SERIAL' is not an authorized ADB device. Output: $output"
    fi
  else
    if [[ "$count" -gt 1 ]]; then
      die "Multiple authorized devices found. Rerun with --serial DEVICE_ID."
    elif [[ "$count" -eq 0 ]]; then
      if grep -q 'unauthorized' <<< "$output"; then
        die "ADB sees the phone but it is unauthorized. Unlock it and accept the USB debugging RSA prompt."
      fi
      die "No authorized ADB device. Connect the phone with a data cable and enable USB debugging."
    fi
    SERIAL="$(awk '$2=="device" { print $1; exit }' <<< "$output")"
  fi

  adb_cmd get-state | grep -qx device || die "ADB device state is not 'device'."
  local safe_serial
  safe_serial="$(printf '%s' "$SERIAL" | tr -c 'A-Za-z0-9._-' '_')"
  BACKUP="$CONFIG_ROOT/$safe_serial.tsv"
  ok "ADB connected: $SERIAL"
}

getprop() {
  adb_cmd shell getprop "$1" | tr -d '\r'
}

verify_target() {
  local manufacturer model device product release api identity
  manufacturer="$(getprop ro.product.manufacturer)"
  model="$(getprop ro.product.model)"
  device="$(getprop ro.product.device)"
  product="$(getprop ro.build.product)"
  release="$(getprop ro.build.version.release)"
  api="$(getprop ro.build.version.sdk)"
  identity="$manufacturer $model $device $product"

  [[ "$identity" =~ [Cc][Uu][Bb][Oo][Tt] ]] || die "Expected CUBOT identity; detected: $identity. No changes were made."
  [[ "$identity" =~ [Nn][Oo][Tt][Ee][_-]?[[:space:]]?9 ]] || die "Expected CUBOT Note 9; detected: $identity. No changes were made."
  [[ "$api" == "30" && "$release" == 11* ]] || die "Expected Android 11 / API 30; detected Android $release / API $api. No changes were made."

  ok "Verified target: $identity — Android $release / API $api"
}

get_setting() {
  local value
  value="$(adb_cmd shell settings get "$1" "$2" | tr -d '\r')"
  [[ -n "$value" ]] || value="null"
  printf '%s' "$value"
}

get_home_activity() {
  adb_cmd shell cmd package resolve-activity --brief \
    -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null \
    | tr -d '\r' | grep -E '^[A-Za-z0-9._]+/[A-Za-z0-9.$_]+' | tail -n 1 || true
}

save_backup() {
  [[ -f "$BACKUP" ]] && {
    log "Keeping original first-run backup: $BACKUP"
    return
  }
  local home
  home="$(get_home_activity)"
  {
    printf 'HOME\t%s\n' "$home"
    printf 'SETTING\tglobal\twindow_animation_scale\t%s\n' "$(get_setting global window_animation_scale)"
    printf 'SETTING\tglobal\ttransition_animation_scale\t%s\n' "$(get_setting global transition_animation_scale)"
    printf 'SETTING\tglobal\tanimator_duration_scale\t%s\n' "$(get_setting global animator_duration_scale)"
    printf 'SETTING\tsystem\tshow_touches\t%s\n' "$(get_setting system show_touches)"
    printf 'SETTING\tsystem\tpointer_location\t%s\n' "$(get_setting system pointer_location)"
    printf 'SETTING\tsystem\tshow_key_presses\t%s\n' "$(get_setting system show_key_presses)"
    printf 'SETTING\tsecure\tui_night_mode\t%s\n' "$(get_setting secure ui_night_mode)"
    printf 'SERIAL\t%s\n' "$SERIAL"
  } > "$BACKUP.tmp"
  chmod 600 "$BACKUP.tmp"
  mv "$BACKUP.tmp" "$BACKUP"
  ok "First-run backup saved: $BACKUP"
}

set_verified_setting() {
  local namespace="$1" key="$2" value="$3" actual
  adb_cmd shell settings put "$namespace" "$key" "$value" >/dev/null
  actual="$(get_setting "$namespace" "$key")"
  [[ "$actual" == "$value" ]] || die "Read-back failed for $namespace.$key: expected '$value', got '$actual'."
  ok "$namespace.$key=$value"
}

download_launcher() {
  local apk="$1"
  local checksum="$apk.sha256"
  local expected actual
  log "Downloading the FLASH Windows 10 launcher APK..." >&2
  curl -fL --retry 3 --proto '=https' --tlsv1.2 "$APK_URL" -o "$apk"
  curl -fL --retry 3 --proto '=https' --tlsv1.2 "$SHA_URL" -o "$checksum"
  expected="$(awk 'NR==1 {print $1}' "$checksum")"
  [[ "$expected" =~ ^[a-fA-F0-9]{64}$ ]] || die "Release checksum sidecar is malformed."
  actual="$(sha256sum "$apk" | awk '{print $1}')"
  [[ "$(printf '%s' "$actual" | tr '[:upper:]' '[:lower:]')" == \
     "$(printf '%s' "$expected" | tr '[:upper:]' '[:lower:]')" ]] || die "APK SHA-256 verification failed. Refusing installation."
  ok "Verified official release APK: $actual" >&2
}

install_launcher() {
  local apk home_result resolved log_output
  apk="$CACHE_ROOT/$APK_NAME"
  download_launcher "$apk"
  log "Installing launcher through the authorized ADB transport..."
  adb_cmd install -r "$apk"
  adb_cmd shell pm path "$PACKAGE" | grep -q '^package:' || die "Android Package Manager did not report $PACKAGE installed."

  # Android 11 requires READ_EXTERNAL_STORAGE to read and back up the existing wallpaper.
  adb_cmd shell pm grant "$PACKAGE" android.permission.READ_EXTERNAL_STORAGE
  local wallpaper_permission
  wallpaper_permission="$(adb_cmd shell pm check-permission android.permission.READ_EXTERNAL_STORAGE "$PACKAGE" | tr -d '\r')"
  [[ "$wallpaper_permission" == "granted" ]] || die "Android did not grant READ_EXTERNAL_STORAGE for wallpaper backup (reported: $wallpaper_permission)."
  ok "Android 11 wallpaper backup permission granted and verified."

  local home_component
  home_component="$(adb_cmd shell cmd package resolve-activity --brief \
    -a android.intent.action.MAIN -c android.intent.category.HOME -p "$PACKAGE" 2>/dev/null \
    | tr -d '\r' | grep -E '^[A-Za-z0-9._]+/[A-Za-z0-9.$_]+' | tail -n 1 || true)"
  [[ -n "$home_component" ]] || die "Android did not expose a HOME activity for $PACKAGE."
  home_result="$(adb_cmd shell cmd package set-home-activity "$home_component" 2>&1 | tr -d '\r')"
  grep -qi 'success' <<< "$home_result" || die "Android did not set the launcher as default Home: $home_result"

  resolved="$(get_home_activity)"
  [[ "$resolved" == *"$PACKAGE"* ]] || die "Home role read-back mismatch: $resolved"

  adb_cmd shell am force-stop "$PACKAGE" >/dev/null 2>&1 || true
  adb_cmd shell am start -n "$PACKAGE/.MainActivity" -a android.intent.action.MAIN -c android.intent.category.HOME
  sleep 3

  log_output="$(adb_cmd logcat -d -s FLASHWin10Launcher:I '*:S' 2>/dev/null || true)"
  if grep -q 'WALLPAPER_APPLIED_HOME_AND_LOCK' <<< "$log_output"; then
    ok "Windows 10 wallpaper applied to Home and Lock screens."
  elif grep -q 'WALLPAPER_APPLY_FAILED\|WALLPAPER_NOT_ALLOWED\|WALLPAPER_SET_RETURNED_ZERO' <<< "$log_output"; then
    warn "Launcher opened, but Android reported a wallpaper application problem. Inspect: adb logcat -d -s FLASHWin10Launcher:I '*:S'"
  else
    warn "Launcher is installed and Home is configured. Wallpaper result was not present in the current log buffer."
  fi
  ok "Windows 10 Android launcher installed and selected."
}

restore_profile() {
  [[ -f "$BACKUP" ]] || die "No first-run backup exists at $BACKUP. Nothing was changed."
  local saved_serial
  saved_serial="$(awk -F '\t' '$1=="SERIAL"{print $2}' "$BACKUP")"
  [[ "$saved_serial" == "$SERIAL" ]] || die "Backup belongs to a different device."

  if adb_cmd shell pm path "$PACKAGE" 2>/dev/null | grep -q '^package:'; then
    adb_cmd shell am start -n "$PACKAGE/.MainActivity" -a com.flashhez777.win10launcher.RESTORE_WALLPAPER >/dev/null
    sleep 2
    warn "Saved original Home wallpaper restore command sent to both Home and Lock screens."
  else
    warn "Launcher app is not installed; its private wallpaper backup is unavailable."
  fi

  while IFS=$'\t' read -r kind namespace key value; do
    [[ "$kind" == "SETTING" ]] || continue
    if [[ "$value" == "null" ]]; then
      adb_cmd shell settings delete "$namespace" "$key" >/dev/null
      [[ "$(get_setting "$namespace" "$key")" == "null" ]] || die "Restore failed for $namespace.$key"
    else
      adb_cmd shell settings put "$namespace" "$key" "$value" >/dev/null
      [[ "$(get_setting "$namespace" "$key")" == "$value" ]] || die "Restore failed for $namespace.$key"
    fi
    ok "Restored $namespace.$key"
  done < "$BACKUP"

  local old_home
  old_home="$(awk -F '\t' '$1=="HOME"{print $2}' "$BACKUP")"
  if [[ -n "$old_home" && "$old_home" != *FallbackHome* ]]; then
    adb_cmd shell cmd package set-home-activity "$old_home" >/dev/null || warn "Could not restore previous Home app automatically."
  fi
  ok "Original supported settings and Home app restored."
}

show_status() {
  printf 'Device: %s %s (%s)\n' "$(getprop ro.product.manufacturer)" "$(getprop ro.product.model)" "$SERIAL"
  printf 'Android: %s / API %s\n' "$(getprop ro.build.version.release)" "$(getprop ro.build.version.sdk)"
  printf 'Home: %s\n' "$(get_home_activity)"
  printf 'Window animation: %s\n' "$(get_setting global window_animation_scale)"
  printf 'Transition animation: %s\n' "$(get_setting global transition_animation_scale)"
  printf 'Animator duration: %s\n' "$(get_setting global animator_duration_scale)"
}

main() {
  install_host_dependencies
  connect_device
  verify_target
  case "$MODE" in
    status) show_status ;;
    restore) restore_profile ;;
    apply)
      save_backup
      set_verified_setting global window_animation_scale 0
      set_verified_setting global transition_animation_scale 0
      set_verified_setting global animator_duration_scale 0
      set_verified_setting system show_touches 0
      set_verified_setting system pointer_location 0
      set_verified_setting system show_key_presses 0
      adb_cmd shell cmd uimode night no >/dev/null
      install_launcher
      ;;
  esac
}

main "$@"
