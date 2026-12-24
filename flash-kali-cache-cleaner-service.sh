#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner systemd user Storage Sense installer
# FLASH_KALI_CACHE_CLEANER_SERVICE_INSTALLER_V3

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly LIB_DIR="$HOME/.local/lib/flash-kali-cache-cleaner"
readonly BIN_DIR="$HOME/.local/bin"
readonly APP_DIR="$HOME/.local/share/flash-kali-cache-cleaner"
readonly LAUNCHER_DIR="$HOME/.local/share/applications"
readonly UNIT_DIR="$HOME/.config/systemd/user"
readonly CLI_MODULE="flash_kali_cache_cleaner_cli.py"
readonly CORE_MODULE="flash_kali_cache_cleaner_core.py"
readonly SYSTEM_MODULE="flash_kali_cache_cleaner_system.py"
readonly SERVICE_NAME="flash-kali-cache-cleaner.service"
readonly STARTUP_SERVICE_NAME="flash-kali-cache-cleaner-startup.service"
readonly SYSTEM_SERVICE_NAME="flash-kali-cache-cleaner-system.service"
readonly TIMER_NAME="flash-kali-cache-cleaner.timer"
readonly SYSTEM_LIB_DIR="/usr/libexec"
readonly SYSTEM_UNIT_DIR="/etc/systemd/system"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Cache Cleaner — continuous systemd user service

Install and enable continuous low-space Storage Sense monitoring (one-second checks):
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash

Remove the service unit and installed Python cleaner:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall

This is a service-only installation: it removes the legacy FLASH GUI menu entry,
Desktop shortcut and managed GUI files, and installs no desktop application or
Tk dependency. The CLI remains available in ~/.local/bin.
At user-manager startup, a one-shot service clears all discovered application caches, including supported browser caches when browsers are closed. The persistent user service checks home-filesystem free space every second, performs low-space cleanup when thresholds are reached, and runs a full all-cache plus expired-log sweep every 24 hours. It discovers hidden XDG, Flatpak, Snap, desktop-app and common developer/package-cache locations; removes only .log and rotated .log files older than 30 days; and preserves open cache/log files, active browser caches, symlinks, settings, profiles and personal data. Low-space passes are limited to one every five minutes. A separate persistent root-owned systemd service performs startup and daily OS maintenance, checks / and /var free space every second, and may repeat sooner when space is low subject to the five-minute cooldown. It uses age-based system temporary-file cleanup, APT archive cleanup only when package management is idle, and bounded system-journal retention. Installed packages and APT indexes are never removed.
USAGE
}

require_user_session() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    command -v systemctl >/dev/null 2>&1 || fail "systemctl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    systemctl --user show-environment >/dev/null 2>&1 || fail "The systemd user manager is unavailable. Log into your Kali desktop session and retry."
}

ensure_user_linger() {
    command -v loginctl >/dev/null 2>&1 || fail "loginctl is required for continuous operation across logout and reboot."
    local account linger_state
    account="$(id -un)"
    linger_state="$(loginctl show-user "$account" --property=Linger --value 2>/dev/null || true)"
    if [[ "$linger_state" == "yes" ]]; then
        log "User lingering is already enabled."
        return
    fi
    command -v sudo >/dev/null 2>&1 || fail "sudo is required once to enable systemd user lingering for 24/7 operation."
    log "Enabling systemd user lingering so the cleaner stays active after logout and starts after reboot..."
    sudo loginctl enable-linger "$account" || fail "Could not enable user lingering. Run: sudo loginctl enable-linger $account"
}

resolve_desktop_dir() {
    local candidate=""
    if command -v xdg-user-dir >/dev/null 2>&1; then
        candidate="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    fi
    case "$candidate" in
        "$HOME"/*) ;;
        *) candidate="$HOME/Desktop" ;;
    esac
    printf '%s\n' "$candidate"
}

remove_legacy_gui() {
    local desktop_dir desktop_shortcut
    desktop_dir="$(resolve_desktop_dir)"
    desktop_shortcut="$desktop_dir/flash-kali-cache-cleaner.desktop"

    # Remove the exact menu and Desktop launchers created by the former GUI installer.
    rm -f -- \
        "$LAUNCHER_DIR/flash-kali-cache-cleaner.desktop" \
        "$desktop_shortcut" \
        "$HOME/Desktop/flash-kali-cache-cleaner.desktop"

    # Never traverse an app-directory symlink; remove only known GUI-managed paths.
    if [[ -L "$APP_DIR" ]]; then
        warn "Legacy GUI app path is a symbolic link; preserving it."
    elif [[ -d "$APP_DIR" ]]; then
        rm -f -- \
            "$APP_DIR/flash-kali-cache-cleaner-ui.py" \
            "$APP_DIR/flash_kali_cache_cleaner_core.py" \
            "$APP_DIR/flash_kali_cache_cleaner_cli.py" \
            "$APP_DIR/flash_kali_maintenance.py"

        if [[ -L "$APP_DIR/__pycache__" ]]; then
            warn "Legacy GUI bytecode path is a symbolic link; preserving it."
        elif [[ -d "$APP_DIR/__pycache__" ]]; then
            rm -f -- \
                "$APP_DIR/__pycache__/flash-kali-cache-cleaner-ui."*.pyc \
                "$APP_DIR/__pycache__/flash_kali_cache_cleaner_core."*.pyc \
                "$APP_DIR/__pycache__/flash_kali_cache_cleaner_cli."*.pyc \
                "$APP_DIR/__pycache__/flash_kali_maintenance."*.pyc
            rmdir -- "$APP_DIR/__pycache__" 2>/dev/null || true
        fi
        rmdir -- "$APP_DIR" 2>/dev/null || true
    fi

    log "Removed legacy FLASH GUI launchers and managed GUI modules (where present)."
}

write_cli_launcher() {
    local destination temporary
    install -d -m 0755 "$BIN_DIR"
    destination="$BIN_DIR/flash-kali-cache-cleaner"
    [[ ! -d "$destination" ]] || fail "CLI launcher path is a directory; refusing to replace it."

    temporary="$(mktemp "$BIN_DIR/.flash-kali-cache-cleaner.XXXXXX")"
    if ! cat > "$temporary" <<LAUNCHER
#!/bin/sh
exec /usr/bin/python3 "$LIB_DIR/$CLI_MODULE" "\$@"
LAUNCHER
    then
        rm -f -- "$temporary"
        fail "Could not write the CLI launcher."
    fi
    chmod 0755 "$temporary"
    if ! mv -fT -- "$temporary" "$destination"; then
        rm -f -- "$temporary"
        fail "Could not install the CLI launcher."
    fi
}

uninstall_service() {
    require_user_session
    log "Stopping the continuous FLASH cache-cleaner service and removing the legacy timer..."
    remove_legacy_gui
    rm -f -- "$BIN_DIR/flash-kali-cache-cleaner"
    systemctl --user disable --now "$SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$STARTUP_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$TIMER_NAME" >/dev/null 2>&1 || true
    rm -f -- \
        "$UNIT_DIR/$TIMER_NAME" \
        "$UNIT_DIR/$SERVICE_NAME" \
        "$UNIT_DIR/$STARTUP_SERVICE_NAME" \
        "$LIB_DIR/$CLI_MODULE" \
        "$LIB_DIR/$CORE_MODULE"
    systemctl --user daemon-reload
    systemctl --user reset-failed "$SERVICE_NAME" "$STARTUP_SERVICE_NAME" "$TIMER_NAME" >/dev/null 2>&1 || true
    log "Removed the FLASH continuous service, legacy timer, CLI launcher, and installed Python engine."
    if command -v sudo >/dev/null 2>&1; then
        sudo systemctl disable --now "$SYSTEM_SERVICE_NAME" >/dev/null 2>&1 || true
        sudo rm -f -- "$SYSTEM_UNIT_DIR/$SYSTEM_SERVICE_NAME" "$SYSTEM_LIB_DIR/$SYSTEM_MODULE"
        sudo systemctl daemon-reload
        sudo systemctl reset-failed "$SYSTEM_SERVICE_NAME" >/dev/null 2>&1 || true
        log "Removed the root-owned OS maintenance service and helper."
    else
        warn "sudo is unavailable; the root-owned OS maintenance service was not removed."
    fi
    log "Systemd user lingering is left unchanged because other user services may rely on it."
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
    local temp_dir build_nonce
    temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-cache-service.XXXXXX")"
    build_nonce="$(date +%s)-${BASHPID}"
    trap 'rm -rf -- "$temp_dir"' EXIT

    fetch() {
        local remote="$1" destination="$2"
        curl --fail --location --silent --show-error \
            --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
            -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
            --proto '=https' --tlsv1.2 \
            "$RAW_BASE/$remote?build=$build_nonce" --output "$destination"
        [[ -s "$destination" ]] || fail "Downloaded file is empty: $remote"
    }

    log "Downloading the user cleaner, root maintenance helper, and systemd units..."
    fetch "$CLI_MODULE" "$temp_dir/$CLI_MODULE"
    fetch "$CORE_MODULE" "$temp_dir/$CORE_MODULE"
    fetch "$SYSTEM_MODULE" "$temp_dir/$SYSTEM_MODULE"
    fetch "systemd/user/$SERVICE_NAME" "$temp_dir/$SERVICE_NAME"
    fetch "systemd/user/$STARTUP_SERVICE_NAME" "$temp_dir/$STARTUP_SERVICE_NAME"
    fetch "systemd/$SYSTEM_SERVICE_NAME" "$temp_dir/$SYSTEM_SERVICE_NAME"

    grep -Fq "FLASH_KALI_CACHE_CLEANER_CLI_V1" "$temp_dir/$CLI_MODULE" || fail "Python CLI identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_CORE_V1" "$temp_dir/$CORE_MODULE" || fail "Python core identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_SYSTEM_V1" "$temp_dir/$SYSTEM_MODULE" || fail "System maintenance helper identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_STARTUP_SERVICE_V1" "$temp_dir/$STARTUP_SERVICE_NAME" || fail "Startup service identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_SYSTEM_SERVICE_V1" "$temp_dir/$SYSTEM_SERVICE_NAME" || fail "System maintenance service identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_SERVICE_V1" "$temp_dir/$SERVICE_NAME" || {
        warn "Downloaded service unit failed its identity marker check; received header:"
        sed -n '1,8p' "$temp_dir/$SERVICE_NAME" >&2
        fail "Service unit identity check failed. The downloaded unit may be stale or incomplete."
    }
    python3 -m py_compile "$temp_dir/$CLI_MODULE" "$temp_dir/$CORE_MODULE" "$temp_dir/$SYSTEM_MODULE" || fail "Python cleaner modules failed compilation."

    install -d -m 0755 "$LIB_DIR" "$UNIT_DIR"
    install -m 0644 "$temp_dir/$CLI_MODULE" "$LIB_DIR/$CLI_MODULE"
    install -m 0644 "$temp_dir/$CORE_MODULE" "$LIB_DIR/$CORE_MODULE"
    install -m 0644 "$temp_dir/$SERVICE_NAME" "$UNIT_DIR/$SERVICE_NAME"
    install -m 0644 "$temp_dir/$STARTUP_SERVICE_NAME" "$UNIT_DIR/$STARTUP_SERVICE_NAME"
    # Retire the older timer so it cannot launch duplicate cleanup passes.
    systemctl --user disable --now "$TIMER_NAME" >/dev/null 2>&1 || true
    rm -f -- "$UNIT_DIR/$TIMER_NAME"

    remove_legacy_gui
    write_cli_launcher
    ensure_user_linger

    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install the root-owned OS maintenance service."
    log "Installing the restricted root-owned OS maintenance helper and system unit..."
    sudo -v || fail "Administrator authentication is required to install system maintenance."
    sudo install -d -m 0755 "$SYSTEM_LIB_DIR" "$SYSTEM_UNIT_DIR"
    sudo install -o root -g root -m 0644 "$temp_dir/$SYSTEM_MODULE" "$SYSTEM_LIB_DIR/$SYSTEM_MODULE"
    sudo install -o root -g root -m 0644 "$temp_dir/$SYSTEM_SERVICE_NAME" "$SYSTEM_UNIT_DIR/$SYSTEM_SERVICE_NAME"
    sudo systemctl daemon-reload
    sudo systemctl enable "$SYSTEM_SERVICE_NAME"
    # Restart rather than relying on enable --now: upgrades must reload the
    # updated helper and ExecStart even when the previous unit is already active.
    sudo systemctl restart "$SYSTEM_SERVICE_NAME"

    log "Reloading the systemd user manager..."
    systemctl --user daemon-reload
    systemctl --user enable --now "$STARTUP_SERVICE_NAME"
    systemctl --user enable "$SERVICE_NAME"
    systemctl --user restart "$SERVICE_NAME"

    printf '\n============================================================\n'
    printf ' FLASH // AUTOMATIC CACHE CLEANUP ENABLED\n'
    printf '============================================================\n'
    printf 'Engine   : Shared Python CLI and cache core (service-only)\n'
    printf 'Startup  : All discovered app caches; browser caches only when browsers are closed\n'
    printf 'Daily    : Full app-cache sweep + hidden application logs older than 30 days (every 24 hours)\n'
    printf 'Monitor  : Continuous; checks free space every 1 second\n'
    printf 'Cooldown : At least 300 seconds between low-space cleanup passes\n'
    printf 'Mode     : Automatic daily maintenance plus reactive Storage Sense cleanup\n'
    printf 'GUI      : Removed; no desktop shortcut or menu entry\n'
    printf 'CLI      : %s/flash-kali-cache-cleaner\n' "$BIN_DIR"
    printf 'Threshold: 15% free space or 10 GiB free space (whichever is reached first)\n'
    printf 'Escalate : Additional non-browser caches only at 5% or 3 GiB free space\n'
    printf 'OS       : Root background monitor; daily cleanup plus low-space response; 300-second cooldown\n'
    printf 'Recovery : systemd watchdog 45-second heartbeat; automatic restart on failure\n'
    printf 'Resources: low CPU/I/O scheduling weights; 64 MiB soft memory.high threshold\n'
    printf 'OS data  : Age-expired tmpfiles, idle-only APT archives, journal capped at 14 days / 200 MiB\n'
    printf 'Logs     : App .log files retained 30 days; system journals retained 14 days / 200 MiB\n'
    printf 'Packages : Installed packages and APT indexes are preserved\n'
    printf '\nSystem maintenance status:\n'
    sudo systemctl status "$SYSTEM_SERVICE_NAME" --no-pager --full || true
    printf '\nUser service status:\n'
    systemctl --user status "$SERVICE_NAME" --no-pager --full || true
    printf '\nUseful commands:\n'
    printf '  journalctl --user -u flash-kali-cache-cleaner.service -f\n'
    printf '  systemctl --user disable --now flash-kali-cache-cleaner.service\n'
    printf '  /usr/bin/python3 "%s/%s" --dry-run --user-only\n' "$LIB_DIR" "$CLI_MODULE"
    printf '  curl -fsSL %s/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall\n' "$RAW_BASE"
    log "The continuous Storage Sense service is enabled and running. It will poll once per second."
}

main "$@"
