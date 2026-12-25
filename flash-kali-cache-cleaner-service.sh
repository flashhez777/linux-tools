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
readonly MAINTENANCE_MODULE="flash_kali_maintenance.py"
readonly TOOLS_MODULE="flash_kali_cache_cleaner_tools.py"
readonly TOOLS_LAUNCHER_NAME="flash-kali-cache-cleaner-tools"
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

Run the integrated maintenance suite:
  flash-kali-cache-cleaner-tools --help
  flash-kali-cache-cleaner-tools health
  flash-kali-cache-cleaner-tools disk-analyze
  flash-kali-cache-cleaner-tools apps list

This is a service-only installation: it removes the legacy FLASH GUI menu entry,
Desktop shortcut and managed GUI files, and installs no desktop application or
Tk dependency. The CLI remains available in ~/.local/bin.
A single persistent root-owned systemd service performs startup, daily and low-space
maintenance across root and local interactive-user home directories. It visits every
named cache category in the shared allowlist (XDG, Flatpak, Snap, Discord Stable/Canary/PTB, desktop, browser, Mesa/Vulkan/NVIDIA/Steam
shader, developer/package download and AI-client caches), while preserving any cache tree with
open files or unverifiable process state. Discord caches are skipped while any Discord variant
is running; Steam shader caches are skipped while Steam is running. It removes only closed application .log and
rotated .log files older than 30 days; browser cache cleanup is skipped while supported
browsers are running or when process/file-handle checks cannot be verified. system-range UID or nologin/false-shell accounts, symlinked
homes, application settings, browser profiles, game installs, projects, the personal Downloads directory
and other user files are not cleanup targets. Rebuildable application/package download caches
are included; the personal Downloads directory is never treated as cache. Low-space passes are throttled to at
least five minutes. The root service checks system and managed home
filesystems every second. The previous per-user automatic cleaner units are disabled to
avoid duplicate concurrent sweeps; the normal-user CLI remains available. System
maintenance also applies age-based tmpfiles cleanup, idle-only APT archive cleanup
and bounded system-journal retention. Installed packages and APT indexes are never removed.
USAGE
}

require_user_session() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    command -v systemctl >/dev/null 2>&1 || fail "systemctl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    systemctl --user show-environment >/dev/null 2>&1 || fail "The systemd user manager is unavailable. Log into your Kali desktop session and retry."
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

write_tools_launcher() {
    local destination temporary
    install -d -m 0755 "$BIN_DIR"
    destination="$BIN_DIR/$TOOLS_LAUNCHER_NAME"
    [[ ! -d "$destination" ]] || fail "Tools launcher path is a directory; refusing to replace it."

    temporary="$(mktemp "$BIN_DIR/.flash-kali-cache-cleaner-tools.XXXXXX")"
    if ! cat > "$temporary" <<LAUNCHER
#!/bin/sh
exec /usr/bin/python3 "$LIB_DIR/$TOOLS_MODULE" "\$@"
LAUNCHER
    then
        rm -f -- "$temporary"
        fail "Could not write the maintenance tools launcher."
    fi
    chmod 0755 "$temporary"
    if ! mv -fT -- "$temporary" "$destination"; then
        rm -f -- "$temporary"
        fail "Could not install the maintenance tools launcher."
    fi
}

uninstall_service() {
    require_user_session
    log "Stopping the FLASH system-wide root cleaner and removing its user CLI..."
    remove_legacy_gui
    rm -f -- "$BIN_DIR/flash-kali-cache-cleaner" "$BIN_DIR/$TOOLS_LAUNCHER_NAME"
    systemctl --user disable --now "$SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$STARTUP_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$TIMER_NAME" >/dev/null 2>&1 || true
    rm -f -- \
        "$UNIT_DIR/$TIMER_NAME" \
        "$UNIT_DIR/$SERVICE_NAME" \
        "$UNIT_DIR/$STARTUP_SERVICE_NAME" \
        "$LIB_DIR/$CLI_MODULE" \
        "$LIB_DIR/$CORE_MODULE" \
        "$LIB_DIR/$MAINTENANCE_MODULE" \
        "$LIB_DIR/$TOOLS_MODULE"
    systemctl --user daemon-reload
    systemctl --user reset-failed "$SERVICE_NAME" "$STARTUP_SERVICE_NAME" "$TIMER_NAME" >/dev/null 2>&1 || true
    log "Removed the FLASH continuous service, legacy timer, CLI launcher, and installed Python engine."
    if command -v sudo >/dev/null 2>&1; then
        sudo systemctl disable --now "$SYSTEM_SERVICE_NAME" >/dev/null 2>&1 || true
        sudo rm -f -- "$SYSTEM_UNIT_DIR/$SYSTEM_SERVICE_NAME" "$SYSTEM_LIB_DIR/$SYSTEM_MODULE" "$SYSTEM_LIB_DIR/$CORE_MODULE"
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

    log "Downloading the CLI, shared cache engine, root helper and system unit..."
    fetch "$CLI_MODULE" "$temp_dir/$CLI_MODULE"
    fetch "$CORE_MODULE" "$temp_dir/$CORE_MODULE"
    fetch "$SYSTEM_MODULE" "$temp_dir/$SYSTEM_MODULE"
    fetch "$MAINTENANCE_MODULE" "$temp_dir/$MAINTENANCE_MODULE"
    fetch "$TOOLS_MODULE" "$temp_dir/$TOOLS_MODULE"
    fetch "systemd/$SYSTEM_SERVICE_NAME" "$temp_dir/$SYSTEM_SERVICE_NAME"

    grep -Fq "FLASH_KALI_CACHE_CLEANER_CLI_V1" "$temp_dir/$CLI_MODULE" || fail "Python CLI identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_CORE_V1" "$temp_dir/$CORE_MODULE" || fail "Python core identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_SYSTEM_V1" "$temp_dir/$SYSTEM_MODULE" || fail "System maintenance helper identity check failed."
    grep -Fq "FLASH_KALI_MAINTENANCE_V1" "$temp_dir/$MAINTENANCE_MODULE" || fail "Maintenance engine identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_TOOLS_V1" "$temp_dir/$TOOLS_MODULE" || fail "Maintenance tools identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_SYSTEM_SERVICE_V1" "$temp_dir/$SYSTEM_SERVICE_NAME" || fail "System maintenance service identity check failed."
    python3 -m py_compile "$temp_dir/$CLI_MODULE" "$temp_dir/$CORE_MODULE" "$temp_dir/$SYSTEM_MODULE" "$temp_dir/$MAINTENANCE_MODULE" "$temp_dir/$TOOLS_MODULE" || fail "Python cleaner modules failed compilation."

    install -d -m 0755 "$LIB_DIR" "$UNIT_DIR"
    install -m 0644 "$temp_dir/$CLI_MODULE" "$LIB_DIR/$CLI_MODULE"
    install -m 0644 "$temp_dir/$CORE_MODULE" "$LIB_DIR/$CORE_MODULE"
    install -m 0644 "$temp_dir/$MAINTENANCE_MODULE" "$LIB_DIR/$MAINTENANCE_MODULE"
    install -m 0644 "$temp_dir/$TOOLS_MODULE" "$LIB_DIR/$TOOLS_MODULE"

    remove_legacy_gui
    write_cli_launcher
    write_tools_launcher

    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install the root-owned OS maintenance service."
    log "Installing the restricted root-owned OS maintenance helper and system unit..."
    sudo -v || fail "Administrator authentication is required to install system maintenance."
    sudo install -d -m 0755 "$SYSTEM_LIB_DIR" "$SYSTEM_UNIT_DIR"
    sudo install -o root -g root -m 0644 "$temp_dir/$SYSTEM_MODULE" "$SYSTEM_LIB_DIR/$SYSTEM_MODULE"
    sudo install -o root -g root -m 0644 "$temp_dir/$CORE_MODULE" "$SYSTEM_LIB_DIR/$CORE_MODULE"
    sudo install -o root -g root -m 0644 "$temp_dir/$SYSTEM_SERVICE_NAME" "$SYSTEM_UNIT_DIR/$SYSTEM_SERVICE_NAME"
    sudo systemctl daemon-reload
    sudo systemctl enable "$SYSTEM_SERVICE_NAME"

    # The root service now owns automatic sweeps for every managed account.
    # Retire prior per-user daemons before starting it to avoid cleanup races.
    log "Disabling previous per-user automatic cleaners; the root service now handles all managed homes..."
    systemctl --user daemon-reload
    systemctl --user disable --now "$SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$STARTUP_SERVICE_NAME" >/dev/null 2>&1 || true
    systemctl --user disable --now "$TIMER_NAME" >/dev/null 2>&1 || true
    rm -f -- "$UNIT_DIR/$SERVICE_NAME" "$UNIT_DIR/$STARTUP_SERVICE_NAME" "$UNIT_DIR/$TIMER_NAME"
    systemctl --user daemon-reload

    # Restart rather than relying on enable --now: upgrades must reload the
    # updated helper and ExecStart even when the previous unit is already active.
    sudo systemctl restart "$SYSTEM_SERVICE_NAME"

    log "Per-user automatic cleaner units remain disabled; the root service handles all managed homes."

    printf '\n============================================================\n'
    printf ' FLASH // AUTOMATIC CACHE CLEANUP ENABLED\n'
    printf '============================================================\n'
    printf 'Engine   : Shared Python cache engine (user CLI + root system service)\n'
    printf 'Scope    : Root and interactive account homes; safe cache allowlist only\n'
    printf 'Startup  : All managed home caches/logs; browsers only when closed and verified\n'
    printf 'Daily    : Full allowlisted cache sweep every 24 hours; age-based log/temp retention\n'
    printf 'Monitor  : Analyzes system/home filesystem capacity every 1 second\n'
    printf 'Cooldown : At least 300 seconds between low-space cleanup passes\n'
    printf 'Mode     : Automatic daily maintenance plus reactive Storage Sense cleanup\n'
    printf 'GUI      : Removed; no desktop shortcut or menu entry\n'
    printf 'CLI      : %s/flash-kali-cache-cleaner\n' "$BIN_DIR"
    printf 'Tools    : %s/%s (health, disk, duplicates, startup, updates, apps, browser, cloud, AI)\n' "$BIN_DIR" "$TOOLS_LAUNCHER_NAME"
    printf 'Threshold: 15% free space or 10 GiB free space (whichever is reached first)\n'
    printf 'Escalate : Full safe cache/log sweep after the configured low-space threshold\n'
    printf 'OS       : Root background monitor; all-user maintenance; every cache group; 300-second cooldown\n'
    printf 'Recovery : 1-second watchdog heartbeat; restart delay 1 second after failure\n'
    printf 'Resources: low CPU/I/O scheduling weights; 64 MiB soft memory.high threshold\n'
    printf 'OS data  : Age-expired tmpfiles, idle-only APT archives, journal capped at 14 days / 200 MiB\n'
    printf 'Logs     : App logs retained 30 days; journals retained 14 days / 200 MiB\n'
    printf 'Packages : Installed packages and APT indexes are preserved\n'
    printf 'Accounts : UID 0 and UID >= 1000 with interactive shells; system-range/nologin excluded\n'
    printf 'Kernel   : No custom module, module loading, or kernel security relaxation\n'
    printf '\nSystem maintenance status:\n'
    sudo systemctl status "$SYSTEM_SERVICE_NAME" --no-pager --full || true
    printf '\nUseful commands:\n'
    printf '  sudo systemctl status flash-kali-cache-cleaner-system.service\n'
    printf '  sudo journalctl -u flash-kali-cache-cleaner-system.service -f\n'
    printf '  systemctl --user status flash-kali-cache-cleaner.service  # disabled; root owns automation\n'
    printf '  /usr/bin/python3 "%s/%s" --dry-run --user-only\n' "$LIB_DIR" "$CLI_MODULE"
    printf '  curl -fsSL %s/flash-kali-cache-cleaner-service.sh | bash -s -- --uninstall\n' "$RAW_BASE"
    log "The all-user root Storage Sense service is enabled and running. It will poll once per second."
}

main "$@"
