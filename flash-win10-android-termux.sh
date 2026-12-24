#!/data/data/com.termux/files/usr/bin/bash
# Windows 10-style Android setup + animation reduction for Termux.
# No packages are installed, no data is deleted, and no background services are added.

set -u

APP_NAME="Win10 Android Setup"
CONFIG_DIR="${HOME}/.config/win10-android"
BACKUP_FILE="${CONFIG_DIR}/settings.backup"
mkdir -p "$CONFIG_DIR" || exit 1

BLUE='\033[1;34m'
GREEN='\033[1;32m'
YELLOW='\033[1;33m'
RED='\033[1;31m'
RESET='\033[0m'

say()  { printf '%b\n' "$*"; }
ok()   { say "${GREEN}[OK]${RESET} $*"; }
warn() { say "${YELLOW}[!]${RESET} $*"; }
err()  { say "${RED}[ERROR]${RESET} $*" >&2; }

usage() {
  cat <<'USAGE'
Usage:
  bash flash-win10-android-termux.sh            Interactive setup
  bash flash-win10-android-termux.sh --apply    Apply animation settings only
  bash flash-win10-android-termux.sh --auto     Run without prompts and open setup screens
  bash flash-win10-android-termux.sh --launcher Open the Square Home Play Store page
  bash flash-win10-android-termux.sh --restore  Restore animation settings saved by this script
  bash flash-win10-android-termux.sh --help     Show this help

Notes:
  - Android normally blocks ordinary Termux apps from changing protected Global settings.
  - Root access is used automatically when available. Without root, set animation scales
    manually in Developer options or run equivalent commands from an authorized ADB shell.
  - The launcher is installed and selected manually by you; Android does not allow this
script to silently replace your default launcher.
USAGE
}

is_android() {
  command -v getprop >/dev/null 2>&1 && [ -n "$(getprop ro.build.version.release 2>/dev/null || true)" ]
}

AUTO_MODE=0
ROOT=0
if command -v su >/dev/null 2>&1 && su -c 'id -u' 2>/dev/null | grep -qx '0'; then
  ROOT=1
fi

# Execute Android settings commands through root when available.
settings_cmd() {
  if [ "$ROOT" -eq 1 ]; then
    su -c "settings $*"
  else
    settings "$@"
  fi
}

read_setting() {
  settings_cmd get global "$1" 2>/dev/null | tr -d '\r' | tail -n 1
}

backup_settings() {
  local key value
  : > "$BACKUP_FILE" || { err "Cannot write backup: $BACKUP_FILE"; return 1; }
  for key in window_animation_scale transition_animation_scale animator_duration_scale; do
    value="$(read_setting "$key" || true)"
    [ -n "$value" ] || value="null"
    printf '%s|%s\n' "$key" "$value" >> "$BACKUP_FILE"
  done
  chmod 600 "$BACKUP_FILE" 2>/dev/null || true
  ok "Original animation settings saved to $BACKUP_FILE"
}

apply_animations() {
  local key current failed=0
  local keys=(window_animation_scale transition_animation_scale animator_duration_scale)

  if [ ! -f "$BACKUP_FILE" ]; then
    backup_settings || return 1
  else
    warn "Keeping the original backup; use --restore to revert it."
  fi

  for key in "${keys[@]}"; do
    if settings_cmd put global "$key" 0 >/dev/null 2>&1; then
      current="$(read_setting "$key" || true)"
      if [ "$current" = "0" ] || [ "$current" = "0.0" ]; then
        ok "$key = 0"
      else
        warn "$ìÙ^_H