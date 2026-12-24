#!/data/data/com.termux/files/usr/bin/bash
# Windows 10-style Android launcher setup and reversible animation tuning.
# No package removal, background service, bootloader change, or hardware overclock.

set -u

APP_NAME='FLASH Windows 10 Android Setup'
CONFIG_DIR="${HOME}/.config/flash-win10-android"
BACKUP_FILE="${CONFIG_DIR}/animation-scales.tsv"
AUTO_MODE=0
ROOT=0

mkdir -p "$CONFIG_DIR" || exit 1

BLUE='\033[1;34m'
GREEN='\033[1;32m'
YELLOW='\033[1;33m'
RED='\033[1;31m'
RESET='\033[0m'
say()  { printf '%b\n' "$*"; }
ok()   { say "${GREEN}[OK]${RESET} $*"; }
warn() { say "${YELLOW}[!] ${RESET} $*"; }
err()  { say "${RED}[ERROR]${RESET} $*" >&2; }

usage() {
  cat <<'USAGE'
FLASH Windows 10 Android Setup

Usage:
  bash flash-win10-android-termux.sh --auto      Non-interactive setup
  bash flash-win10-android-termux.sh --apply     Apply animation scales only
  bash flash-win10-android-termux.sh --launcher  Open the Square Home listing
  bash flash-win10-android-termux.sh --restore   Restore saved animation scales
  bash flash-win10-android-termux.sh --help      Show this help

Root is used only when already installed and approved. Without root or an
authorized ADB shell, Android requires manual changes in Developer options.
You must install Square Home and select it as the default launcher yourself.
USAGE
}

is_android() {
  command -v getprop >/dev/null 2>&1 &&
    [ -n "$(getprop ro.build.version.release 2>/dev/null || true)" ]
}

if command -v su >/dev/null 2>&1 && su -c 'id -u' 2>/dev/null | grep -qx '0'; then
  ROOT=1
fi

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
    [ -n "$value" ] || value='null'
    printf '%s|%s\n' "$key" "$value" >> "$BACKUP_FILE"
  done
  chmod 600 "$BACKUP_FILE" 2>/dev/null || true
  ok "Saved original animation values to $BACKUP_FILE"
}

apply_animations() {
  local key current failed=0
  if [ ! -f "$BACKUP_FILE" ]; then
    backup_settings || return 1
  else
    warn 'Keeping the first-run backup; use --restore to revert it.'
  fi

  for key in window_animation_scale transition_animation_scale animator_duration_scale; do
    if settings_cmd put global "$key" 0 >/dev/null 2>&1; then
      current="$(read_setting "$key" || true)"
      if [ "$current" = '0' ] || [ "$current" = '0.0' ]; then
        ok "$key = 0"
      else
        warn "$key read-back was '$current', not zero."
        failed=1
      fi
    else
      warn "Android denied writing $key."
      failed=1
    fi
  done

  if [ "$failed" -eq 0 ]; then
    ok 'All three Android framework animation scales are zero.'
    return 0
  fi

  warn 'Set these three controls to 0 in Settings > Developer options:'
  say '  Window animation scale'
  say '  Transition animation scale'
  say '  Animator duration scale'
  say 'If Developer options are hidden, tap Build number seven times in About phone.'
  am start -a android.settings.APPLICATION_DEVELOPMENT_SETTINGS >/dev/null 2>&1 || true
  return 2
}

restore_settings() {
  local key value failed=0
  if [ ! -f "$BACKUP_FILE" ]; then
    err "No backup found: $BACKUP_FILE"
    return 1
  fi
  while IFS='|' read -r key value; do
    case "$key" in
      window_animation_scale|transition_animation_scale|animator_duration_scale) ;;
      *) warn "Skipping unexpected key: $key"; continue ;;
    esac
    if [ "$value" = 'null' ] || [ -z "$value" ]; then
      if settings_cmd delete global "$key" >/dev/null 2>&1; then
        ok "Restored $key to its previously unset state."
      else
        warn "Could not restore $key."
        failed=1
      fi
    elif [[ "$value" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
      if settings_cmd put global "$key" "$value" >/dev/null 2>&1; then
        ok "Restored $key = $value"
      else
        warn "Could not restore $key."
        failed=1
      fi
    else
      warn "Skipping invalid saved value for $key."
      failed=1
    fi
  done < "$BACKUP_FILE"
  [ "$failed" -eq 0 ]
}

open_launcher_page() {
  local url='https://play.google.com/store/apps/details?id=com.ss.squarehome2'
  if am start -a android.intent.action.VIEW -d "$url" >/dev/null 2>&1; then
    ok 'Opened Square Home in Google Play. Install it, then choose it as Home app.'
    return 0
  fi
  warn "Open this URL to install Square Home: $url"
  return 1
}

open_home_settings() {
  if am start -a android.settings.HOME_SETTINGS >/dev/null 2>&1; then
    ok 'Opened Android Home-app settings. Select Square Home after installing it.'
  else
    warn 'Open Settings > Apps > Default apps > Home app and select Square Home.'
  fi
}

if ! is_android; then
  err 'Run this script inside Termux on Android.'
  exit 1
fi

case "${1:-}" in
  --help|-h) usage; exit 0 ;;
  --restore) restore_settings; exit $? ;;
  --apply) apply_animations; exit $? ;;
  --launcher) open_launcher_page; exit $? ;;
  --auto) AUTO_MODE=1 ;;
  '') ;;
  *) err "Unknown option: $1"; usage; exit 2 ;;
esac

say "${BLUE}${APP_NAME}${RESET}"
say "Android: $(getprop ro.build.version.release 2>/dev/null || echo unknown) | Root: $([ "$ROOT" -eq 1 ] && echo yes || echo no)"
say ''
apply_status=0
apply_animations || apply_status=$?

say ''
say 'Windows 10-style home screen: Square Home provides a Metro/tile launcher.'
say 'Install it, select it as the default Home app, and disable launcher-specific tile effects in its settings.'
say 'Android status bar, Settings, lock screen, and other protected system UI are not replaced.'

if [ "$AUTO_MODE" -eq 1 ]; then
  say ''
  say 'Opening the launcher listing and Home-app settings.'
  open_launcher_page || true
  open_home_settings
elif [ "${1:-}" = '' ]; then
  read -r -p 'Open Square Home in Google Play now? [Y/n] ' answer
  case "${answer:-Y}" in n|N|no|NO) ;; *) open_launcher_page || true ;; esac
  read -r -p 'Open Android Home-app settings now? [Y/n] ' answer
  case "${answer:-Y}" in n|N|no|NO) ;; *) open_home_settings ;; esac
fi

say ''
if [ "$apply_status" -eq 0 ]; then
  ok 'Setup commands completed. Zero framework animation scales make navigation feel immediate; they do not overclock the phone.'
else
  warn 'Launcher setup is available; protected animation settings need root or manual Developer options changes.'
fi
say "Rollback: bash $0 --restore"
exit 0
