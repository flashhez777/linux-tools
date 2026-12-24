#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner Desktop installer
# FLASH_KALI_CACHE_CLEANER_GUI_INSTALLER_V1

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly INSTALLER_VERSION="2026.12.24.1"
readonly GUI_MODULE="flash-kali-cache-cleaner-ui.py"
readonly CORE_MODULE="flash_kali_cache_cleaner_core.py"
readonly MAINTENANCE_MODULE="flash_kali_maintenance.py"
readonly CLI_MODULE="flash_kali_cache_cleaner_cli.py"
readonly BIN_DIR="$HOME/.local/bin"
readonly APP_DIR="$HOME/.local/share/flash-kali-cache-cleaner"
readonly LAUNCHER_DIR="$HOME/.local/share/applications"
readonly DESKTOP_FILE="$LAUNCHER_DIR/flash-kali-cache-cleaner.desktop"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Cache Cleaner Desktop

Install the desktop application, application-menu entry, and Desktop shortcut:
  curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' 'https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh?v=20261224-quick1' | bash

Uninstall the desktop application and both launchers:
  curl -fsSL -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' 'https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh?v=20261224-quick1' | bash -s -- --uninstall

The weekly systemd cache-cleaner timer is a separate component and is not
removed by this UI uninstaller.
USAGE
}

require_user() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "$HOME" && -d "$HOME" ]] || fail "HOME is missing or invalid."
}

resolve_desktop_dir() {
    local candidate=""
    if command -v xdg-user-dir >/dev/null 2>&1; then
        candidate="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    fi

    # Honor the configured XDG Desktop folder when it remains inside HOME.
    # Otherwise use the conventional Kali/Xfce path.
    case "$candidate" in
        "$HOME"/*) ;;
        *) candidate="$HOME/Desktop" ;;
    esac
    printf '%s\n' "$candidate"
}

uninstall_ui() {
    require_user
    local desktop_dir desktop_shortcut
    desktop_dir="$(resolve_desktop_dir)"
    desktop_shortcut="$desktop_dir/flash-kali-cache-cleaner.desktop"

    rm -f -- "$DESKTOP_FILE" "$desktop_shortcut" "$BIN_DIR/flash-kali-cache-cleaner"
    rm -rf -- "$APP_DIR"
    log "Removed the FLASH desktop application, Desktop shortcut, and application-menu entry."
    log "User startup recovery backups are preserved under ~/.local/state/flash-kali-cache-cleaner/startup-backups."
    log "The weekly cache-cleaner systemd timer and its settings were left untouched."
}

ensure_tkinter() {
    if /usr/bin/python3 -c 'import tkinter' >/dev/null 2>&1; then
        return 0
    fi

    warn "Python Tk is missing. The graphical interface requires the python3-tk package."
    command -v apt-get >/dev/null 2>&1 || fail "APT is unavailable. Install python3-tk for /usr/bin/python3, then rerun this installer."
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install python3-tk. Install it manually and retry."

    if command -v pgrep >/dev/null 2>&1; then
        for process_name in apt apt-get dpkg unattended-upgrade packagekitd; do
            if pgrep -x "$process_name" >/dev/null 2>&1; then
                fail "A package manager is already running ($process_name). Let it finish, then rerun this installer. Do not remove dpkg lock files."
            fi
        done
    else
        fail "Cannot safely check for an active package manager because pgrep is missing. Install python3-tk manually or install procps first."
    fi

    log "Requesting administrator authorization to install only python3-tk..."
    sudo -v
    sudo apt-get -o DPkg::Lock::Timeout=300 install -y --no-install-recommends python3-tk
    /usr/bin/python3 -c 'import tkinter' >/dev/null 2>&1 || fail "python3-tk installation completed, but /usr/bin/python3 still cannot import tkinter."
}

write_cli_launcher() {
    cat > "$BIN_DIR/flash-kali-cache-cleaner" <<'LAUNCHER'
#!/bin/sh
APP_DIR="$HOME/.local/share/flash-kali-cache-cleaner"
exec /usr/bin/python3 "$APP_DIR/flash_kali_cache_cleaner_cli.py" "$@"
LAUNCHER
    chmod 0755 "$BIN_DIR/flash-kali-cache-cleaner"
}

write_launcher() {
    local destination="$1"
    local mode="$2"
    local escaped_app
    escaped_app="$(/usr/bin/python3 -c 'import sys; print(sys.argv[1].replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34)))' "$APP_DIR")"

    cat > "$destination" <<DESKTOP
[Desktop Entry]
Type=Application
Name=FLASH Cache Cleaner
GenericName=Cache Cleaner
Comment=Analyze and safely clear regenerable user caches
Exec=/usr/bin/python3 "$escaped_app/flash-kali-cache-cleaner-ui.py"
Icon=applications-system
Terminal=false
Categories=System;Utility;
StartupNotify=true
DESKTOP
    chmod "$mode" "$destination"
}

main() {
    require_user
    local action=""
    if (( $# > 0 )); then action="$1"; fi
    case "$action" in
        "") ;;
        --help|-h) usage; exit 0 ;;
        --uninstall)
            [[ "$#" -eq 1 ]] || fail "--uninstall accepts no extra arguments."
            uninstall_ui
            exit 0
            ;;
        *) fail "Unknown option: $action (use --help)." ;;
    esac

    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v install >/dev/null 2>&1 || fail "install is required."
    [[ -x /usr/bin/python3 ]] || fail "/usr/bin/python3 is required."

    local temp_dir
    temp_dir="$(mktemp -d "/tmp/flash-cache-cleaner-ui.XXXXXX")"
    trap 'rm -rf -- "$temp_dir"' EXIT

    fetch() {
        local remote="$1" destination="$2"
        curl --fail --location --silent --show-error \
            --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
            -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
            --proto '=https' --tlsv1.2 "$RAW_BASE/$remote?v=$INSTALLER_VERSION" --output "$destination"
        [[ -s "$destination" ]] || fail "Downloaded file is empty: $remote"
    }

    log "Installer version: $INSTALLER_VERSION"
    log "Downloading FLASH desktop, cleanup, and maintenance modules..."
    fetch "$GUI_MODULE" "$temp_dir/$GUI_MODULE"
    fetch "$CORE_MODULE" "$temp_dir/$CORE_MODULE"
    fetch "$MAINTENANCE_MODULE" "$temp_dir/$MAINTENANCE_MODULE"
    fetch "$CLI_MODULE" "$temp_dir/$CLI_MODULE"

    verify_identity() {
        local module_path="$1" expected_marker="$2" module_label="$3"
        if [[ ! -s "$module_path" ]]; then
            fail "$module_label module download is missing or empty: ${module_path##*/}. Check the network and retry the versioned installer command."
        fi
        if ! grep -Fq -- "$expected_marker" "$module_path"; then
            fail "$module_label identity check failed for ${module_path##*/} (installer $INSTALLER_VERSION). The downloaded file is not the expected FLASH module."
        fi
    }

    verify_identity "$temp_dir/$GUI_MODULE" "FLASH_KALI_CACHE_CLEANER_GUI_V1" "Desktop application"
    verify_identity "$temp_dir/$CORE_MODULE" "FLASH_KALI_CACHE_CLEANER_CORE_V1" "Cleanup engine"
    verify_identity "$temp_dir/$MAINTENANCE_MODULE" "FLASH_KALI_MAINTENANCE_V1" "Maintenance module"
    verify_identity "$temp_dir/$CLI_MODULE" "FLASH_KALI_CACHE_CLEANER_CLI_V1" "Python CLI"

    /usr/bin/python3 -m py_compile \
        "$temp_dir/$GUI_MODULE" "$temp_dir/$CORE_MODULE" "$temp_dir/$MAINTENANCE_MODULE" "$temp_dir/$CLI_MODULE" \
        || fail "Downloaded Python files failed compilation."

    ensure_tkinter

    local desktop_dir desktop_shortcut
    desktop_dir="$(resolve_desktop_dir)"
    desktop_shortcut="$desktop_dir/flash-kali-cache-cleaner.desktop"

    install -d -m 0755 "$APP_DIR" "$LAUNCHER_DIR" "$BIN_DIR" "$desktop_dir"
    install -m 0644 "$temp_dir/$GUI_MODULE" "$APP_DIR/$GUI_MODULE"
    install -m 0644 "$temp_dir/$CORE_MODULE" "$APP_DIR/$CORE_MODULE"
    install -m 0644 "$temp_dir/$MAINTENANCE_MODULE" "$APP_DIR/$MAINTENANCE_MODULE"
    install -m 0644 "$temp_dir/$CLI_MODULE" "$APP_DIR/$CLI_MODULE"

    write_cli_launcher

    # The menu launcher is a standard non-executable .desktop entry.
    write_launcher "$DESKTOP_FILE" 0644

    # Desktop environments require an executable/trusted desktop file.
    write_launcher "$desktop_shortcut" 0755
    if command -v gio >/dev/null 2>&1; then
        if ! gio set --type=string "$desktop_shortcut" metadata::trusted true >/dev/null 2>&1; then
            warn "Could not set the desktop trust metadata; the executable shortcut was still created."
        fi
    fi

    log "Installed the FLASH Cache Cleaner desktop application."
    printf '\nApplication menu : FLASH Cache Cleaner\n'
    printf 'Desktop shortcut : %s\n' "$desktop_shortcut"
    printf 'Menu launcher    : %s\n' "$DESKTOP_FILE"
    printf 'App directory    : %s\n' "$APP_DIR"
    printf '\n'
    printf 'To open from a terminal:\n'
    printf '  /usr/bin/python3 "%s/flash-kali-cache-cleaner-ui.py"\n' "$APP_DIR"
    printf '\n'
    log "The GUI performs an analysis first. Cleanup always requires a separate confirmation."
}

main "$@"
