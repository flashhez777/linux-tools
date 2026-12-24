#!/data/data/com.termux/files/usr/bin/bash
# FLASH Elliott Alderson pitch-black profile — CUBOT NOTE 9 / Android 11.
# Runs directly in Termux. No ADB or computer required.
set -Eeuo pipefail

GENERATOR_URL="https://raw.githubusercontent.com/flashhez777/linux-tools/main/assets/generate_elliot_android_wallpaper.py"
STATE_ROOT="\${XDG_STATE_HOME:-$HOME/.local/state}/flash-oled-dark-mode-termux"
BACKUP_DIR="$STATE_ROOT/first-run"
ANIMATION_KEYS=(window_animation_scale transition_animation_scale animator_duration_scale)
COMMAND=apply
ROOT_MODE=0
NO_WALLPAPER=0
API=
RELEASE=
MANUFACTURER=
BRAND=
MODEL=
PRODUCT=
PRODUCT_NAME=
MARKET_NAME=

info() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
die() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'HELP'
FLASH Elliott OLED — Termux / CUBOT NOTE 9 / Android 11

Usage:
  bash flash-oled-dark-mode-termux.sh [--root] [--no-wallpaper] [apply|status|restore|help]

Default (non-root) mode:
  Generates/stages the wallpaper, opens Display settings, and gives the
  manual steps for Dark theme and the three animation scales. It does not
  try to write protected Android settings.

Explicit --root mode:
  Uses su (with root-manager approval) to enable system dark mode and set
  window, transition, and animator scales to 0.0. Saves a first-run snapshot
  and supports restore.

Commands:
  apply       Apply the visual profile (default).
  status      Show device and profile status.
  restore     Restore settings from a previous --root apply.
Options:
  --root          Explicitly opt in to privileged Android settings changes.
  --no-wallpaper  Skip wallpaper generation and staging.

Run inside the Termux app. This edition does not use ADB, a PC, Shizuku,
Termux:API, private overlays, bootloader changes, or system-file edits.
HELP
}

parse_args() {
  local command_seen=0
  while (($#)); do
    case "$1" in
      --root) ROOT_MODE=1; shift ;;
      --no-wallpaper) NO_WALLPAPER=1; shift ;;
      apply|status|restore|help|-h|--help)
        ((command_seen == 0)) || die "Specify only one command."
        COMMAND="$1"; command_seen=1; shift ;;
      *) die "Unknown argument: $1 (run '$0 help')." ;;
    esac
  done
}

check_termux() {
  [[ -n "\${PREFIX:-}" && "$PREFIX" == *"/com.termux/files/usr" ]] ||
    die "Run this Termux-native script inside the Termux app."
  command -v pkg >/dev/null 2>&1 || die "Termux package manager 'pkg' is unavailable."
}

install_dependencies() {
  local -a packages=()
  command -v curl >/dev/null 2>&1 || packages+=(curl)
  command -v python3 >/dev/null 2>&1 || packages+=(python)
  (("\${#packages[@]}" == 0)) && return 0
  info "Installing missing Termux packages: \${packages[*]}"
  pkg update -y || die "Termux package index update failed. Check the network or run termux-change-repo."
  pkg install -y "\${packages[@]}" || die "Could not install required Termux packages."
  command -v curl >/dev/null 2>&1 || die "curl remains unavailable."
  command -v python3 >/dev/null 2>&1 || die "Python 3 remains unavailable."
}

prop() {
  if command -v getprop >/dev/null 2>&1; then
    getprop "$1" 2>/dev/null || true
  elif [[ -x /system/bin/getprop ]]; then
    /system/bin/getprop "$1" 2>/dev/null || true
  fi
}

read_device() {
  MANUFACTURER="$(prop ro.product.manufacturer)"
  BRAND="$(prop ro.product.brand)"
  MODEL="$(prop ro.product.model)"
  PRODUCT="$(prop ro.product.product)"
  PRODUCT_NAME="$(prop ro.product.name)"
  MARKET_NAME="$(prop ro.product.marketname)"
  API="$(prop ro.build.version.sdk)"
  RELEASE="$(prop ro.build.version.release)"
}

normalize() { printf '%s' "$*" | tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]'; }

target_matches() {
  local vendor model
  vendor="$(normalize "$MANUFACTURER $BRAND")"
  model="$(normalize "$MODEL $PRODUCT $PRODUCT_NAME $MARKET_NAME")"
  [[ "$vendor" == *cubot* && "$model" == *note9* ]]
}

validate_target() {
  [[ "$API" == 30 ]] || die "This profile targets Android 11/API 30; detected Android $RELEASE/API $API."
  target_matches || die "This profile targets CUBOT NOTE 9; detected $MANUFACTURER / $BRAND / $MODEL."
}

root_exec() {
  command -v su >/dev/null 2>&1 || die "--root requested but su is unavailable. The device must be rooted."
  su -c "$1"
}

check_root() {
  local uid
  uid="$(root_exec 'id -u' 2>/dev/null | tr -d '\r' || true)"
  [[ "$uid" == 0 ]] || die "Root was not granted. Approve the su prompt; no settings were changed."
}

read_night() {
  local output
  output="$(root_exec 'cmd uimode night' 2>/dev/null | tr -d '\r')" || return 1
  printf '%s\n' "$output" | sed -nE 's/.*(custom_schedule|custom_bedtime|custom|auto|yes|no).*/\1/p' | tail -n 1
}

read_setting() {
  local key="$1" value
  case "$key" in
    window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
    *) return 1 ;;
  esac
  value="$(root_exec "settings get global $key" 2>/dev/null | tr -d '\r')" || return 1
  [[ -n "$value" ]] || value=null
  printf '%s\n' "$value"
}

save_backup() {
  local night key value temp
  [[ -f "$BACKUP_DIR/.complete" ]] && { info "Original first-run backup already exists; preserving it."; return 0; }
  [[ ! -e "$BACKUP_DIR" ]] || die "Incomplete backup exists at $BACKUP_DIR; inspect it before retrying."
  night="$(read_night)" || die "Cannot read original night mode; refusing changes without a rollback value."
  install -d -m 0700 "$STATE_ROOT"
  temp="$(mktemp -d "$STATE_ROOT/.backup.XXXXXX")" || die "Cannot create settings backup."
  for key in "\${ANIMATION_KEYS[@]}"; do
    value="$(read_setting "$key")" || { rm -rf -- "$temp"; die "Cannot read original setting $key."; }
    [[ "$value" == null || "$value" =~ ^[0-9]+([.][0-9]+)?$ ]] ||
      { rm -rf -- "$temp"; die "Unexpected original value for $key; refusing unsafe backup."; }
    printf '%s' "$value" > "$temp/$key"
  done
  printf '%s' "$night" > "$temp/night-mode"
  printf 'model=%s\napi=%s\n' "$MODEL" "$API" > "$temp/device-info"
  touch "$temp/.complete"
  chmod 0600 "$temp"/*
  mv -- "$temp" "$BACKUP_DIR"
  chmod 0700 "$BACKUP_DIR"
  info "Saved first-run settings backup: $BACKUP_DIR"
}

restore_backup() {
  local night key value
  [[ -f "$BACKUP_DIR/.complete" ]] || die "No complete root-mode backup exists at $BACKUP_DIR."
  night="$(cat "$BACKUP_DIR/night-mode")"
  case "$night" in
    yes|no|auto|custom|custom_schedule|custom_bedtime)
      root_exec "cmd uimode night $night" >/dev/null || warn "Could not restore night mode $night." ;;
    *) warn "Unknown saved night-mode value; left unchanged." ;;
  esac
  for key in "\${ANIMATION_KEYS[@]}"; do
    value="$(cat "$BACKUP_DIR/$key")"
    if [[ "$value" == null ]]; then
      root_exec "settings delete global $key" >/dev/null || warn "Could not restore the absent $key setting."
    elif [[ "$value" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
      root_exec "settings put global $key $value" >/dev/null || warn "Could not restore $key."
    else
      warn "Unsafe saved value for $key; skipped."
    fi
  done
}

apply_root() {
  local key value
  root_exec 'cmd uimode night yes' >/dev/null || { restore_backup; die "Dark mode command failed; rollback attempted."; }
  [[ "$(read_night || true)" == yes ]] || { restore_backup; die "Dark mode did not verify; rollback attempted."; }
  for key in "\${ANIMATION_KEYS[@]}"; do
    root_exec "settings put global $key 0.0" >/dev/null || { restore_backup; die "Could not set $key; rollback attempted."; }
    value="$(read_setting "$key" || true)"
    [[ "$value" == 0.0 || "$value" == 0 ]] || { restore_backup; die "$key did not verify; rollback attempted."; }
  done
  info "Dark mode enabled; all three global animation scales verified at 0.0."
}

open_display() {
  if command -v am >/dev/null 2>&1; then
    am start -a android.settings.DISPLAY_SETTINGS >/dev/null 2>&1 || warn "Could not open Display settings automatically."
  elif [[ -x /system/bin/am ]]; then
    /system/bin/am start -a android.settings.DISPLAY_SETTINGS >/dev/null 2>&1 || warn "Could not open Display settings automatically."
  else
    warn "Open Android Settings > Display manually."
  fi
}

apply_nonroot() {
  info "Non-root mode: no protected Android settings are written."
  info "Enable Settings > Display > Dark theme manually."
  info "Developer options > Drawing: set Window, Transition and Animator duration scales to Animation off."
  info "If the firmware offers accent colours, select teal in Wallpaper & style / Colours."
  open_display
}

stage_wallpaper() {
  local temp generator png filename destination shared
  temp="$(mktemp -d "\${TMPDIR:-$PREFIX/tmp}/flash-elliot.XXXXXX")" || { warn "Could not create temporary directory."; return 0; }
  generator="$temp/generator.py"
  png="$temp/elliot-note9.png"
  if ! curl -fsSL --retry 3 --connect-timeout 8 --max-time 60 "$GENERATOR_URL" -o "$generator"; then
    warn "Wallpaper generator download failed; settings flow remains available."
    rm -rf -- "$temp"; return 0
  fi
  if ! python3 "$generator" "$png" >/dev/null 2>&1 || [[ ! -s "$png" ]] ||
     [[ "$(od -An -tx1 -N8 "$png" | tr -d ' \n')" != 89504e470d0a1a0a ]]; then
    warn "Wallpaper generation/PNG validation failed."
    rm -rf -- "$temp"; return 0
  fi
  filename="FLASH_Elliot_OLED_CUBOT_NOTE9_$(date +%Y%m%d_%H%M%S).png"
  destination="$HOME/$filename"
  if command -v termux-setup-storage >/dev/null 2>&1 && [[ ! -d "$HOME/storage/shared/Pictures" ]]; then
    info "Requesting shared-storage permission; approve the Android prompt."
    termux-setup-storage >/dev/null 2>&1 || true
  fi
  shared="$HOME/storage/shared/Pictures"
  [[ -d "$shared" && -w "$shared" ]] && destination="$shared/$filename"
  cp -- "$png" "$destination" || { warn "Could not copy wallpaper to $destination."; rm -rf -- "$temp"; return 0; }
  install -d -m 0700 "$STATE_ROOT"
  printf '%s\n' "$destination" > "$STATE_ROOT/wallpaper-path"
  if command -v termux-open >/dev/null 2>&1; then
    termux-open "$destination" >/dev/null 2>&1 || warn "Open this image manually: $destination"
  else
    warn "termux-open unavailable; open this image manually: $destination"
  fi
  info "Generated 720x1600 black/teal wallpaper: $destination"
  info "In the image viewer, choose Set as wallpaper and select Home, Lock, or both."
  rm -rf -- "$temp"
}

show_status() {
  printf 'FLASH Elliott OLED — Termux / CUBOT NOTE 9\n'
  printf '  Device: %s %s\n  Android: %s / API %s\n' "$MANUFACTURER" "$MODEL" "$RELEASE" "$API"
  if [[ "$API" == 30 ]] && target_matches; then printf '  Target profile: matched\n'; else printf '  Target profile: not matched (read-only)\n'; fi
  if ((ROOT_MODE)); then
    check_root
    printf '  Dark mode: %s\n' "$(read_night || printf unknown)"
    local key
    for key in "\${ANIMATION_KEYS[@]}"; do printf '  %-27s %s\n' "$key:" "$(read_setting "$key" || printf unknown)"; done
  else
    printf '  Root writes: disabled\n  Protected settings: not queried\n'
  fi
  [[ -f "$BACKUP_DIR/.complete" ]] && printf '  Backup: %s\n' "$BACKUP_DIR" || printf '  Backup: not created\n'
  [[ -f "$STATE_ROOT/wallpaper-path" ]] && printf '  Wallpaper: %s\n' "$(cat "$STATE_ROOT/wallpaper-path")"
}

main() {
  parse_args "$@"
  case "$COMMAND" in help|-h|--help) usage; return 0 ;; esac
  check_termux
  install_dependencies
  read_device
  info "Detected $MANUFACTURER $MODEL (Android $RELEASE/API $API)."
  case "$COMMAND" in
    apply)
      validate_target
      if ((ROOT_MODE)); then check_root; save_backup; apply_root; else apply_nonroot; fi
      ((NO_WALLPAPER)) || stage_wallpaper
      info "Apply flow complete. No ADB or PC connection was used."
      ;;
    status) show_status ;;
    restore)
      ((ROOT_MODE)) || die "Restore requires --root: bash $0 --root restore. Non-root mode did not change protected settings."
      check_root
      restore_backup
      info "Original system dark-mode and animation-scale settings restored."
      info "Wallpaper is not reverted; select the previous image in Android Wallpaper settings."
      ;;
    *) die "Unknown command: $COMMAND." ;;
  esac
}

main "$@"
