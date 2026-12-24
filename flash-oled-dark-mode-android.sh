#!/usr/bin/env bash
# FLASH Elliot OLED Pitch-Black profile for CUBOT NOTE 9 / Android 11.
# ADB host-side helper; no root, package installs, bootloader unlock, or overlays.
set -Eeuo pipefail

WALLPAPER_GENERATOR_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/generate_elliot_android_wallpaper.py"
STATE_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode-android"
ANIMATION_KEYS=(window_animation_scale transition_animation_scale animator_duration_scale)
ADB_BIN="${ADB:-adb}"
SERIAL=""
COMMAND="apply"
NO_WALLPAPER=0
TARGET_ANDROID_API=30
DEVICE_MANUFACTURER=""
DEVICE_BRAND=""
DEVICE_PRODUCT=""
DEVICE_NAME=""
DEVICE_MARKET_NAME=""
SERIAL_SAFE=""
DEVICE_STATE_DIR=""
SNAPSHOT_DIR=""
ANDROID_SDK=""
ANDROID_RELEASE=""
DEVICE_MODEL=""

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
error() { printf '[FLASH][ERROR] %s\n' "$*" >&2; }
die() { error "$*"; exit 1; }

usage() {
  cat <<'HELP'
FLASH Elliot OLED Pitch-Black — CUBOT NOTE 9 / Android 11

Usage:
  flash-oled-dark-mode-android.sh [--serial SERIAL] [--no-wallpaper] [apply|status|restore]

Commands:
  apply       Back up settings, enable dark mode, disable three system animation scales,
              generate/push the OLED wallpaper, and open Android's Set Wallpaper flow.
  status      Show the selected device, current settings, and backup state.
  restore     Restore the original dark-mode setting and three animation scales.
  help        Show this help.

Options:
  --serial SERIAL   Select one ADB device explicitly (recommended with multiple devices).
  --no-wallpaper    Apply settings only; do not generate or stage the wallpaper.

Requirements:
  - Run this script on your Linux PC, not in an unprivileged Android app shell.
  - The installer automatically installs missing adb, curl, Python 3, and Android USB udev rules via APT (Ubuntu/Debian/Kali). Sudo authorization is required only when host tools are missing.
  - CUBOT NOTE 9 running Android 11/API 30, USB debugging enabled, and this PC authorized.
  - No Android root, Shizuku, Termux, phone-side package installation, or bootloader changes. Host APT packages may be installed with sudo.

The wallpaper is staged in /sdcard/Pictures and Android's own image attachment
flow is opened. Confirm Set wallpaper and choose Home screen, Lock screen, or both.
Android 11 stock firmware does not expose a universal, supported ADB control for
system accent colours. If your firmware offers an Accent colour option in Developer
options, select teal manually; otherwise the profile leaves accent overlays untouched.

Backup:
  PC: ${STATE_ROOT}/<device-serial>/first-run
  Restore settings with: flash-oled-dark-mode-android.sh --serial SERIAL restore

Wallpaper limitation:
  Android does not expose a supported ADB operation to export and restore every
  OEM wallpaper. The generated wallpaper is kept in Pictures; select the prior
  wallpaper again using the phone's wallpaper settings. Android settings are restored from the saved snapshot.
HELP
}

parse_args() {
  local command_seen=0
  while (($#)); do
    case "$1" in
      --serial)
        (($# >= 2)) || die "--serial requires a device serial."
        SERIAL="$2"
        shift 2
        ;;
      --no-wallpaper)
        NO_WALLPAPER=1
        shift
        ;;
      apply|status|restore|help|-h|--help)
        ((command_seen == 0)) || die "Specify only one command."
        COMMAND="$1"
        command_seen=1
        shift
        ;;
      *)
        die "Unknown argument: $1 (run '$0 help')."
        ;;
    esac
  done
}

install_host_dependencies() {
  local -a packages=()

  if ! command -v "$ADB_BIN" >/dev/null 2>&1; then
    [[ -z "${ADB:-}" ]] ||
      die "ADB was explicitly set to '$ADB_BIN' but was not found. Unset ADB to allow automatic installation."
    packages+=(adb android-sdk-platform-tools-common)
  fi
  command -v curl >/dev/null 2>&1 || packages+=(curl)
  command -v python3 >/dev/null 2>&1 || packages+=(python3)

  (("${#packages[@]}" > 0)) || return 0

  command -v apt-get >/dev/null 2>&1 ||
    die "Missing host tools: ${packages[*]}. Automatic installation currently supports APT-based Ubuntu, Debian, and Kali hosts."
  command -v sudo >/dev/null 2>&1 ||
    die "Missing host tools: ${packages[*]}. Install sudo or install these packages manually; no Android settings were changed."

  info "Missing host dependencies detected: ${packages[*]}."
  info "Installing Android Platform Tools and required wallpaper utilities from the configured APT repositories."
  sudo -v ||
    die "Administrator authorization failed. Approve the sudo prompt and rerun; no Android settings were changed."

  sudo apt-get -o DPkg::Lock::Timeout=120 -o Acquire::Retries=3 update ||
    die "APT index refresh failed. Fix the package-manager/network issue and rerun; no Android settings were changed."
  sudo apt-get -o DPkg::Lock::Timeout=120 install -y --no-install-recommends "${packages[@]}" ||
    die "Host dependency installation failed. Resolve the APT error and rerun; no Android settings were changed."

  if command -v udevadm >/dev/null 2>&1 &&
     printf '%s\n' "${packages[@]}" | grep -qx 'android-sdk-platform-tools-common'; then
    sudo udevadm control --reload-rules ||
      warn "Could not reload udev rules. Replug the phone after installation."
    sudo udevadm trigger --subsystem-match=usb ||
      warn "Could not trigger USB udev rules. Replug the phone after installation."
    info "Android USB udev rules installed. Replug the phone if it was already connected."
  fi

  command -v "$ADB_BIN" >/dev/null 2>&1 ||
    die "ADB is still unavailable after package installation. Check your APT repositories and PATH."
  command -v curl >/dev/null 2>&1 ||
    die "curl is still unavailable after package installation."
  command -v python3 >/dev/null 2>&1 ||
    die "Python 3 is still unavailable after package installation."
  info "Host dependencies installed and verified."
}

check_host() {
  (( EUID != 0 )) || die "Run as your normal Linux user, not root or sudo."
  install_host_dependencies
  command -v "$ADB_BIN" >/dev/null 2>&1 || die "ADB not found after host dependency setup."
}

select_device() {
  local devices_output
  local -a connected=()
  "$ADB_BIN" start-server >/dev/null 2>&1 || die "Could not start the ADB server."
  devices_output="$("$ADB_BIN" devices -l 2>&1)" || die "Could not query ADB devices: $devices_output"
  mapfile -t connected < <(printf '%s\n' "$devices_output" | awk 'NR > 1 && $2 == "device" { print $1 }')

  if [[ -n "$SERIAL" ]]; then
    local match=0 device
    for device in "${connected[@]}"; do
      [[ "$device" == "$SERIAL" ]] && match=1
    done
    (( match == 1 )) || die "ADB device '$SERIAL' is not connected and authorized. Check 'adb devices -l'."
  else
    case "${#connected[@]}" in
      0)
        die "No authorized ADB device found. Connect the phone, enable USB debugging, and authorize this PC."
        ;;
      1)
        SERIAL="${connected[0]}"
        ;;
      *)
        printf '%s\n' "${connected[@]}" >&2
        die "Multiple ADB devices are connected. Re-run with --serial SERIAL."
        ;;
    esac
  fi

  SERIAL_SAFE="$(printf '%s' "$SERIAL" | tr -c '[:alnum:]._-' '_')"
  DEVICE_STATE_DIR="$STATE_ROOT/$SERIAL_SAFE"
  SNAPSHOT_DIR="$DEVICE_STATE_DIR/first-run"
  adb_device get-state >/dev/null 2>&1 || die "ADB cannot communicate with '$SERIAL'."
}

adb_device() {
  "$ADB_BIN" -s "$SERIAL" "$@"
}

read_device_info() {
  ANDROID_SDK="$(adb_device shell getprop ro.build.version.sdk 2>/dev/null | tr -d '\r')"
  ANDROID_RELEASE="$(adb_device shell getprop ro.build.version.release 2>/dev/null | tr -d '\r')"
  DEVICE_MODEL="$(adb_device shell getprop ro.product.model 2>/dev/null | tr -d '\r')"
  DEVICE_MANUFACTURER="$(adb_device shell getprop ro.product.manufacturer 2>/dev/null | tr -d '\r')"
  DEVICE_BRAND="$(adb_device shell getprop ro.product.brand 2>/dev/null | tr -d '\r')"
  DEVICE_PRODUCT="$(adb_device shell getprop ro.product.product 2>/dev/null | tr -d '\r')"
  DEVICE_NAME="$(adb_device shell getprop ro.product.name 2>/dev/null | tr -d '\r')"
  DEVICE_MARKET_NAME="$(adb_device shell getprop ro.product.marketname 2>/dev/null | tr -d '\r')"
  [[ -n "$ANDROID_SDK" ]] || ANDROID_SDK="unknown"
  [[ -n "$ANDROID_RELEASE" ]] || ANDROID_RELEASE="unknown"
  [[ -n "$DEVICE_MODEL" ]] || DEVICE_MODEL="unknown"
}

target_device_matches() {
  local vendor_identity model_identity
  vendor_identity="$(printf '%s' "$DEVICE_MANUFACTURER $DEVICE_BRAND" | tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]')"
  model_identity="$(printf '%s' "$DEVICE_MODEL $DEVICE_PRODUCT $DEVICE_NAME $DEVICE_MARKET_NAME" | tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]')"
  [[ "$vendor_identity" == *cubot* && "$model_identity" == *note9* ]]
}

validate_target_device() {
  [[ "$ANDROID_SDK" == "$TARGET_ANDROID_API" ]] ||
    die "This profile targets CUBOT NOTE 9 / Android 11 (API 30); detected Android $ANDROID_RELEASE/API $ANDROID_SDK. No device settings were changed."
  target_device_matches ||
    die "This profile is specifically for CUBOT NOTE 9. Detected manufacturer='$DEVICE_MANUFACTURER', brand='$DEVICE_BRAND', model='$DEVICE_MODEL'. No device settings were changed."
}

read_night_mode() {
  local output
  output="$(adb_device shell cmd uimode night 2>/dev/null | tr -d '\r')" || return 1
  if [[ "$output" =~ (custom_schedule|custom_bedtime|custom|auto|yes|no) ]]; then
    printf '%s\n' "${BASH_REMATCH[1]}"
    return 0
  fi
  return 1
}

save_first_run_backup() {
  local key value night_mode temp_dir
  install -d -m 0700 "$STATE_ROOT" "$DEVICE_STATE_DIR"
  if [[ -f "$SNAPSHOT_DIR/.complete" ]]; then
    info "Preserving the original first-run Android settings backup."
    return 0
  fi
  [[ ! -e "$SNAPSHOT_DIR" ]] || die "An incomplete backup exists at $SNAPSHOT_DIR. Inspect it before retrying."

  night_mode="$(read_night_mode)" ||
    die "This Android build does not expose a readable uimode night setting; refusing to change dark mode without a rollback value."

  temp_dir="$(mktemp -d "$DEVICE_STATE_DIR/.snapshot.XXXXXX")" || die "Could not create a settings backup."
  for key in "${ANIMATION_KEYS[@]}"; do
    value="$(adb_device shell settings get global "$key" 2>/dev/null | tr -d '\r')" ||
      { rm -rf -- "$temp_dir"; die "Could not read the original '$key' setting."; }
    [[ -n "$value" ]] || value="null"
    printf '%s' "$value" > "$temp_dir/$key"
  done
  printf '%s' "$night_mode" > "$temp_dir/night-mode"
  {
    printf 'serial=%s\n' "$SERIAL"
    printf 'model=%s\n' "$DEVICE_MODEL"
    printf 'android_release=%s\n' "$ANDROID_RELEASE"
    printf 'android_api=%s\n' "$ANDROID_SDK"
  } > "$temp_dir/device-info"
  touch "$temp_dir/.complete"
  chmod 0600 "$temp_dir"/* "$temp_dir/.complete"
  mv -- "$temp_dir" "$SNAPSHOT_DIR"
  chmod 0700 "$SNAPSHOT_DIR"
  info "Saved original dark-mode and animation settings to $SNAPSHOT_DIR."
}

restore_snapshot() {
  local key value original_night
  [[ -f "$SNAPSHOT_DIR/.complete" ]] || die "No complete backup exists for '$SERIAL'."
  original_night="$(cat "$SNAPSHOT_DIR/night-mode")"
  case "$original_night" in
    yes|no|auto|custom|custom_schedule|custom_bedtime)
      adb_device shell cmd uimode night "$original_night" >/dev/null ||
        warn "Could not restore the previous Android night mode ($original_night)."
      ;;
    *)
      warn "Saved night-mode value is not recognized; leaving the current dark-mode setting unchanged."
      ;;
  esac

  for key in "${ANIMATION_KEYS[@]}"; do
    value="$(cat "$SNAPSHOT_DIR/$key")"
    if [[ "$value" == "null" ]]; then
      adb_device shell settings delete global "$key" >/dev/null ||
        warn "Could not delete the originally-absent setting '$key'."
    else
      adb_device shell settings put global "$key" "$value" >/dev/null ||
        warn "Could not restore '$key' to '$value'."
    fi
  done
}

apply_settings() {
  local key current_mode
  adb_device shell cmd uimode night yes >/dev/null ||
    { restore_snapshot; die "Android rejected the dark-mode change; original settings were restored where possible."; }

  current_mode="$(read_night_mode || true)"
  [[ "$current_mode" == "yes" ]] ||
    { restore_snapshot; die "Dark mode did not verify as enabled; original settings were restored where possible."; }

  for key in "${ANIMATION_KEYS[@]}"; do
    adb_device shell settings put global "$key" 0.0 >/dev/null ||
      { restore_snapshot; die "Could not set '$key'; original settings were restored where possible."; }
    current_mode="$(adb_device shell settings get global "$key" 2>/dev/null | tr -d '\r')"
    [[ "$current_mode" == "0.0" || "$current_mode" == "0" ]] ||
      { restore_snapshot; die "The '$key' value did not verify as disabled; original settings were restored where possible."; }
  done
  info "Android dark mode is enabled."
  info "Window, transition, and animator duration scales are set to 0.0."
}

stage_wallpaper() {
  local temp_dir generator image filename remote_path uri
  command -v curl >/dev/null 2>&1 || { warn "curl is unavailable; skipping wallpaper staging."; return 0; }
  command -v python3 >/dev/null 2>&1 || { warn "Python 3 is unavailable; skipping wallpaper staging."; return 0; }

  temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-android-wallpaper.XXXXXX")" ||
    { warn "Could not create a temporary wallpaper directory."; return 0; }
  generator="$temp_dir/generate_wallpaper.py"
  image="$temp_dir/flash-elliot-android-oled.png"
  if ! curl -fsSL --retry 3 --connect-timeout 8 --max-time 45 \
       "$WALLPAPER_GENERATOR_URL" -o "$generator"; then
    warn "Could not retrieve the wallpaper generator; Android settings were applied without a wallpaper."
    rm -rf -- "$temp_dir"
    return 0
  fi
  if ! python3 "$generator" "$image" >/dev/null 2>&1 ||
     [[ ! -s "$image" ]] ||
     [[ "$(od -An -tx1 -N8 "$image" | tr -d ' \n')" != "89504e470d0a1a0a" ]]; then
    warn "Wallpaper generation or PNG validation failed; the existing wallpaper was left untouched."
    rm -rf -- "$temp_dir"
    return 0
  fi

  adb_device shell mkdir -p /sdcard/Pictures >/dev/null 2>&1 || true
  filename="FLASH_Elliot_OLED_Android_${SERIAL_SAFE}_$(date +%Y%m%d_%H%M%S).png"
  remote_path="/sdcard/Pictures/$filename"
  if ! adb_device push "$image" "$remote_path"; then
    warn "Could not copy the wallpaper to the phone. The original wallpaper remains unchanged."
    rm -rf -- "$temp_dir"
    return 0
  fi
  printf '%s' "$remote_path" > "$DEVICE_STATE_DIR/wallpaper-path"
  uri="file://$remote_path"
  adb_device shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE \
    -d "$uri" >/dev/null 2>&1 || true

  if adb_device shell am start -a android.intent.action.ATTACH_DATA \
       -d "$uri" -t image/png -e mimeType image/png >/dev/null 2>&1; then
    info "Wallpaper copied to $remote_path."
    info "Android's image attachment flow was opened. Confirm Set wallpaper and choose Home screen, Lock screen, or both."
  else
    warn "Wallpaper copied to $remote_path, but Android did not open its Set Wallpaper flow."
    info "Open the image in Photos and choose Set as wallpaper."
  fi
  rm -rf -- "$temp_dir"
}

show_status() {
  local key mode
  mode="$(read_night_mode || printf unknown)"
  printf 'FLASH Elliot OLED — CUBOT NOTE 9 profile\n'
  printf '  Device: %s %s (%s)\n' "$DEVICE_MANUFACTURER" "$DEVICE_MODEL" "$SERIAL"
  printf '  Android: %s / API %s\n' "$ANDROID_RELEASE" "$ANDROID_SDK"
  if [[ "$ANDROID_SDK" == "$TARGET_ANDROID_API" ]] && target_device_matches; then
    printf '  Target profile: matched\n'
  else
    printf '  Target profile: not matched (read-only status)\n'
  fi
  printf '  Dark mode: %s\n' "$mode"
  for key in "${ANIMATION_KEYS[@]}"; do
    printf '  %-27s %s\n' "$key:" "$(adb_device shell settings get global "$key" 2>/dev/null | tr -d '\r')"
  done
  if [[ -f "$SNAPSHOT_DIR/.complete" ]]; then
    printf '  Backup: %s\n' "$SNAPSHOT_DIR"
  else
    printf '  Backup: not created\n'
  fi
  if [[ -f "$DEVICE_STATE_DIR/wallpaper-path" ]]; then
    printf '  Wallpaper copy: %s\n' "$(cat "$DEVICE_STATE_DIR/wallpaper-path")"
  fi
}

main() {
  parse_args "$@"
  case "$COMMAND" in
    help|-h|--help) usage; return 0 ;;
  esac

  check_host
  select_device
  read_device_info
  info "Detected $DEVICE_MANUFACTURER $DEVICE_MODEL (serial $SERIAL; Android $ANDROID_RELEASE/API $ANDROID_SDK)."

  case "$COMMAND" in
    apply)
      validate_target_device
      info "CUBOT NOTE 9 / Android 11 target verified."
      save_first_run_backup
      apply_settings
      if (( NO_WALLPAPER == 0 )); then
        stage_wallpaper
        info "Wallpaper is sized for the CUBOT NOTE 9 720x1600 portrait display. Set it in the phone's image viewer."
        info "Android 11 accent colour, when exposed by this firmware, must be selected manually in Developer options."
      fi
      info "Apply complete. No Android root access, phone-side packages, or system overlays were used."
      ;;
    status)
      show_status
      ;;
    restore)
      restore_snapshot
      info "Original Android dark-mode and animation settings restored."
      info "The generated image remains in Pictures. Re-select your previous wallpaper manually in the phone's wallpaper settings."
      ;;
    *)
      usage
      die "Unknown command: $COMMAND."
      ;;
  esac
}

main "$@"
