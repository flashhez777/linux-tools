#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner systemd user-timer installer
# FLASH_KALI_CACHE_CLEANER_SERVICE_INSTALLER_V1

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly BIN_DIR="$HOME/.local/bin"
readonly UNIT_DIR="$HOME/.config/systemd/user"
readonly CLEANER_NAME="flash-kali-cache-cleaner.sh"
readonly SERVICE_NAME="flash-kali-cache-cleaner.service"
readonly TIMER_NAME="flash-kali-cache-cleaner.timer"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Cache Cleaner — systemd user timer

Install and enable the weekly automatic cache cleanup:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash

Remove the timer, service unit, and installed cleaner:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall

The timer runs weekly on Sunday at 04:15 local time, with up to 30 minutes
of randomized delay. Missed runs are started after the next user-manager
activation. Cleanup is limited to the allowlisted user caches; APT is not
touched by the background service.
USAGE
}

require_user_session() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    command -v systemctl >/dev/null 2>&1 || fail "systemctl is required."
    systemctl --user show-environment >/dev/null 2>&1 || fail "The systemd user manager is unavailable. Log into your Kali desktop session and retry."
}

uninstall_service() {
    require_user_session
    log "Disabling the FLASH cache-cleaner timer..."
    systemctl --user disable --now "$TIMER_NAME" >/dev/null 2>&1 || true
    rm -f -- "$UNIT_DIR/$TIMER_NAME" "$UNIT_DIR/$SERVICE_NAME" "$BIN_DIR/$CLEANER_NAME"
    systemctl --user daemon-reload
    systemctl --user reset-failed "$SERVICE_NAME" "$TIMER_NAME" >/dev/null 2>&1 || true
    log "Removed the FLASH cache-cleaner user timer, service, and installed cleaner."
    log "No cache files were deleted by the uninstaller."
}

main() {
    case "${1:-}" in
        "") ;;
        --help|-h) usage; exit 0 ;;
        --uninstall)
            [[ "$#" -eq 1 ]] || fail "--uninstall does not accept additional arguments."
            uninstall_service
            exit 0
            ;;
        *) fail "Unknown option: $1 (use --help)." ;;
    esac

    require_user_session
    [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
    # shellcheck disable=SC1091
    . /etc/os-release
    case "${ID:-}" in
        kali|debian|ubuntu) ;;
        *)
            case " ${ID_LIKE:-} " in
                *" debian "*) ;;
                *) fail "This installer supports Kali Linux and Debian-family distributions. Detected: ${PRETTY_NAME:-unknown}." ;;
            esac
            ;;
    esac

    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v install >/dev/null 2>&1 || fail "install is required."
    local temp_dir
    temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-cache-service.XXXXXX")"
    trap 'rm -rf -- "$temp_dir"' EXIT

    fetch() {
        local remote="$1" destination="$2"
        curl --fail --location --silent --show-error \
            --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
            --proto '=https' --tlsv1.2 "$RAW_BASE/$remote" --output "$destination"
        [[ -s "$destination" ]] || fail "Downloaded file is empty: $remote"
    }

    log "Downloading the latest cleaner and systemd user units..."
    fetch "flash-kali-cache-cleaner.sh" "$temp_dir/$CLEANER_NAME"
    fetch "systemd/user/$SERVICE_NAME" "$temp_dir/$SERVICE_NAME"
    fetch "systemd/user/$TIMER_NAME" "$temp_dir/$TIMER_NAME"

    grep -Fq "FLASH_KALI_CACHE_CLEANER_V1" "$temp_dir/$CLEANER_NAME" || fail "Cleaner identity check failed."
    grep -Fq "FLASH Kali Cache Cleaner" "$temp_dir/$SERVICE_NAME" || fail "Service unit identity check failed."
    grep -Fq "Run FLASH Kali Cache Cleaner weekly" "$temp_dir/$TIMER_NAME" || fail "Timer unit identity check failed."
    bash -n "$temp_dir/$CLEANER_NAME" || fail "The cleaner failed Bash syntax validation."

    install -d -m 0755 "$BIN_DIR" "$UNIT_DIR"
    install -m 0755 "$temp_dir/$CLEANER_NAME" "$BIN_DIR/$CLEANER_NAME"
    install -m 0644 "$temp_dir/$SERVICE_NAME" "$UNIT_DIR/$SERVICE_NAME"
    install -m 0644 "$temp_dir/$TIMER_NAME" "$UNIT_DIR/$TIMER_NAME"

    log "Reloading the systemd user manager..."
    systemctl --user daemon-reload
    systemctl --user enable --now "$TIMER_NAME"

    printf '\n============================================================\n'
    printf ' FLASH // AUTOMATIC CACHE CLEANUP ENABLED\n'
    printf '============================================================\n'
    printf 'Schedule : Every Sunday at 04:15 local time\n'
    printf 'Delay    : Randomized up to 30 minutes\n'
    printf 'Scope    : Allowlisted user caches only\n'
    printf 'APT      : Not touched by the background service\n'
    printf '\nStatus:\n'
    systemctl --user status "$TIMER_NAME" --no-pager --full || true
    printf '\nUseful commands:\n'
    printf '  systemctl --user list-timers flash-kali-cache-cleaner.timer\n'
    printf '  systemctl --user start flash-kali-cache-cleaner.service  # run now\n'
    printf '  journalctl --user -u flash-kali-cache-cleaner.service -n 50 --no-pager\n'
    printf '  systemctl --user disable --now flash-kali-cache-cleaner.timer\n'
    printf '  curl -fsSL %s/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall\n' "$RAW_BASE"
    log "The weekly timer is enabled. It will run at the next scheduled time."
}

main "$@"
