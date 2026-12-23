#!/usr/bin/env bash
# FLASH // Kali Cache Cleaner Desktop installer
# FLASH_KALI_CACHE_CLEANER_GUI_INSTALLER_V1

set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly APP_DIR="$HOME/.local/share/flash-kali-cache-cleaner"
readonly LAUNCHER_DIR="$HOME/.local/share/applications"
readonly DESKTOP_FILE="$LAUNCHER_DIR/flash-kali-cache-cleaner.desktop"

log()  { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali Cache Cleaner Desktop

Install the desktop application and add it to the application menu:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh | bash

Uninstall only the desktop application and its menu entry:
  curl -fsSL https://raw.githubusercontent.com/flashhez777/linux-tools/main/flash-kali-cache-cleaner-ui.sh | bash -s -- --uninstall

The weekly systemd cache-cleaner timer is a separate component and is not
removed by this UI uninstaller.
USAGE
}

require_user() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or invalid."
}

uninstall_ui() {
    require_user
    rm -f -- "$DESKTOP_FILE"
    rm -rf -- "$APP_DIR"
    log "Removed the FLASH desktop application and its application-menu entry."
    log "The weekly cache-cleaner systemd timer and its settings were left untouched."
}

ensure_tkinter() {
    if /usr/bin//usr/bin/python3 -c 'import tkinter' >/dev/null 2>&1; then
        return 0
    fi

    warn "Python Tk is missing. The graphical interface requires the python3-tk package."
    command -v apt-get >/dev/null 2>&1 || fail "APT is unavailable. Install python3-tk for your system Python, then rerun this installer."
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
    python3 -c 'import tkinter' >/dev/null 2>&1 || fail "python3-tk installation completed, but Python still cannot import tkinter. Check which Python interpreter is first in PATH."
}

main() {
    require_user
    case "${1:-}" in
        "") ;;
        --help|-h) usage; exit 0 ;;
        --uninstall)
            [[ "$#" -eq 1 ]] || fail "--uninstall accepts no extra arguments."
            uninstall_ui
            exit 0
            ;;
        *) fail "Unknown option: $1 (use --help)." ;;
    esac

    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v install >/dev/null 2>&1 || fail "install is required."
    [[ -x /usr/bin/python3 ]] || fail "/usr/bin/python3 is required."

    local temp_dir
    temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/flash-cache-cleaner-ui.XXXXXX")"
    trap 'rm -rf -- "$temp_dir"' EXIT

    fetch() {
        local remote="$1" destination="$2"
        curl --fail --location --silent --show-error \
            --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
            --proto '=https' --tlsv1.2 "$RAW_BASE/$remote" --output "$destination"
        [[ -s "$destination" ]] || fail "Downloaded file is empty: $remote"
    }

    log "Downloading the FLASH desktop interface and safe cleanup engine..."
    fetch "flash-kali-cache-cleaner-ui.py" "$temp_dir/flash-kali-cache-cleaner-ui.py"
    fetch "flash_kali_cache_cleaner_core.py" "$temp_dir/flash_kali_cache_cleaner_core.py"

    grep -Fq "FLASH_KALI_CACHE_CLEANER_GUI_V1" "$temp_dir/flash-kali-cache-cleaner-ui.py" || fail "Desktop application identity check failed."
    grep -Fq "FLASH_KALI_CACHE_CLEANER_CORE_V1" "$temp_dir/flash_kali_cache_cleaner_core.py" || fail "Cleanup engine identity check failed."
    /usr/bin/python3 -m py_compile "$temp_dir/flash-kali-cache-cleaner-ui.py" "$temp_dir/flash_kali_cache_cleaner_core.py" || fail "Downloaded Python files failed compilation."

    ensure_tkinter

    install -d -m 0755 "$APP_DIR" "$LAUNCHER_DIR"
    install -m 0644 "$temp_dir/flash-kali-cache-cleaner-ui.py" "$APP_DIR/flash-kali-cache-cleaner-ui.py"
    install -m 0644 "$temp_dir/flash_kali_cache_cleaner_core.py" "$APP_DIR/flash_kali_cache_cleaner_core.py"

    local escaped_app
    escaped_app="${APP_DIR//\\/\\\\}"
    escaped_app="${escaped_app//\"/\\\"}"

    cat > "$DESKTOP_FILE" <<DESKTOP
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
    chmod 0644 "$DESKTOP_FILE"

    log "Installed the FLASH Cache Cleaner desktop application."
    printf '\nApplication menu : FLASH Cache Cleaner\n'
    printf 'Launcher         : %s\n' "$DESKTOP_FILE"
    printf 'App directory    : %s\n' "$APP_DIR"
    printf '\n'
    printf 'To open from a terminal:\n'
    printf '  /usr/bin/python3 "%s/flash-kali-cache-cleaner-ui.py"\n' "$APP_DIR"
    printf '\n'
    log "The GUI performs an analysis first. Cleanup always requires a separate confirmation."
}

main "$@"
