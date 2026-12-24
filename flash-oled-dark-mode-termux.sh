#!/data/data/com.termux/files/usr/bin/bash
# FLASH Elliot pitch-black appearance profile for CUBOT NOTE 9 / Android 11.
# Runs in Termux on the phone; no ADB, PC, bootloader unlock, or private overlays.
set -Eeuo pipefail

GENERATOR_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/generate_elliot_android_wallpaper.py"
STATE_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode-termux"
BACKUP_DIR="$STATE_ROOT/first-run"
ANIMATION_KEYS=(window_animation_scale transition_animation_scale animator_duration_scale)
COMMAND="apply"
ROOT_MODE=0
NO_WALLPAPER=0
TARGET_API=30
DEVICE_MANUFACTURER=""
DEVICE_BRAND=""
DEVICE_MODEL=""
DEVICE_PRODUCT=""
DEVICE_NAME=""
DEVICE_MARKET=""
ANDROID_API=""
ANDROID_RELEASE=""
WALLPAPER_PATH=""

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
error() { printf '[FLASH][ERROR] %s\n' "$*" >&2; }
die() { error "$*"; exit 1; }

usage() {
  cat <<'HELP'
FLASH Elliot OLED appearance profile — Termux / CUBOT NOTE 9 / Android 11

Usage:
  bash flash-oled-dark-mode-termux.sh [--root] [--no-wallpaper] [apply|status|restore|help]

Runs directly inside Termux on the phone. ADB and a computer are not used.

Modes:
  Default (no root): stages the wallpaper and opens Android Display and
                     Developer options. You manually enable Dark theme and
                     set the three animation scales to Animation off.
  --root:            explicitly use su to enable system dark mode and set the
                     three global animation scales to 0.0. Requires a rooted
                     phone and a root-manager approval prompt. Saves a first-run
                     backup and supports restoring those settings.

Options:
  --no-wallpaper     Skip wallpaper generation and staging.
  status             Report device, mode, backup, and wallpaper information.
  restore            Restore settings changed by a previous --root apply.

Safety:
  - Targets CUBOT NOTE 9 / Android 11 (API 30), and refuses mismatches.
  - Default mode never"navailable after package installation."
  info "Termux dependencies are installed."
}

getprop_value() {
  local value=""
  if command -v getprop >/dev/null 2>&1; then
    value="$(getprop "$1" 2>/dev/null || true)"
  elif [[ -x /system/bin/getprop ]]; then
    value="$(/system/bin/getprop "$1" 2>/dev/null || true)"
  fi
  printf '%s' "$value"
}

read_device_info() {
  DEVICE_MANUFACTURER="$(getprop_value ro.product.manufacturer)"
  DEVICE_BRAND="$(getprop_value ro.product.brand)"
  DEVICE_MODEL="$(getprop_value ro.product.model)"
  DEVICE_PRODUCT="$(getprop_value ro.product.product)"
  DEVICE_NAME="$(getprop_value ro.product.name)"
  DEVICE_MARKET="$(getprop_value ro.product.marketname)"
  ANDROID_API="$(getprop_value ro.build.version.sdk)"
  ANDROID_RELEASE="$(getprop_value ro.build.version.release)"
  [[ -n "$DEVICE_MODEL" ]] || DEVICE_MODEL="unknown"
  [[ -n "$ANDROID_API" ]] || ANDROID_API="unknown"
  [[ -n "$ANDROID_RELEASE" ]] || ANDROID_RELEASE="unknown"
}

normalize() { printf '%s' "$*" | tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]'; }
target_device_matches() {
  local vendor model
  vendor="$(normalize "$DEVICE_MANUFACTURER $DEVICE_BRAND")"
  model="$(normalize "$DEVICE_MODEL $DEVICE_PRODUCT $DEVICE_NAME $DEVICE_MARKET")"
  [[ "$vendor" == *cubot* && "$model" == *note9* ]]
}

validate_target() {
  [[ "$ANDROID_API" == "$TARGET_API" ]] ||
    die "This profile targets Android 11/API 30. Detected Android $ANDROID_RELEASE/API $ANDROID_API; no settings were changed."
  target_device_matches ||
    die "This profile targets CUBOT NOTE 9. Detected manufacturer='$DEVICE_MANUFACTURER', brand='$DEVICE_BRAND', model='$DEVICE_MODEL'; no settings were changed."
}

root_exec() {
  command -v su >/dev/null 2>&1 || die "--root was requested, but 'su' is unavailable. The phone must be rooted; no protected settings were changed."
  su -c "$1"
}

check_root() {
  local uid
  uid="$(root_exec 'id -u' 2>/dev/null | tr -d '\r' || true)"
  [[ "$uid" == "0" ]] || die "Root access was not granted. Approve the su request and rerun with --root; no protected settings were changed."
}

read_root_night_mode() {
  local output mode
  output="$(root_exec 'cmd uimode night' 2>/dev/null | tr -d '\r')" || return 1
  mode="$(printf '%s\n' "$output" | sed -nE 's/.*(custom_schedule|custom_bedtime|custom|auto|yes|no).*/\1/p' | tail -n 1)"
  [[ -n "$mode" ]] || return 1
  printf '%s\n' "$mode"
}

read_root_setting() {
  local key="$1" value
  case "$key" in
    window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
    *) return 1 ;;
  esac
  value="$(root_exec "settings get global $key" 2>/dev/null | tr -d '\r')" || return 1
  [[ -n "$value" ]] || value="null"
  printf '%s\n' "$value"
}
