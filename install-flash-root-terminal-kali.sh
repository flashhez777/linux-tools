#!/usr/bin/env bash
# FLASH_ROOT_TERMINAL_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="${RAW_BASE%/}"
BIN_DIR="${HOME:-}/.local/bin"
COMMAND_PATH="$BIN_DIR/flash-root-terminal"
UNINSTALL=0
STATUS=0
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\\n' "$*"; }
fail() { printf '[FLASH][ERROR] %s\\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Root Terminal Profile for Kali XFCE

Install (run as your normal desktop user):
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \\
    https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-root-terminal-kali.sh | bash

Options:
  --status      Show whether the root-terminal profile is active.
  --uninstall   Restore the previous XFCE Terminal settings.
  --help        Show this help.

For an unpublished branch, set FLASH_RAW_BASE to that branch's raw GitHub URL.
This changes only the current user's XFCE Terminal profile. Each new terminal
runs `sudo -i` and requests normal sudo authentication; /etc/sudoers, system
ownership and system-wide file permissions are not changed.
USAGE
}

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then rm -rf -- "$TMP_DIR"; fi
}
trap cleanup EXIT

parse_args() {
    while (($#)); do
        case "$1" in
            --uninstall) UNINSTALL=1 ;;
            --status) STATUS=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown option: $1 (use --help)." ;;
        esac
        shift
    done
    (( UNINSTALL + STATUS <= 1 )) || fail "--uninstall and --status cannot be combined."
}

require_user() {
    [[ $EUID -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "${HOME:-}" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
    # shellcheck disable=SC1091
    . /etc/os-release
    local distro=" ${ID:-} ${ID_LIKE:-} "
    case "$distro" in
        *kali*|*debian*|*ubuntu*) ;;
        *) fail "Kali Linux and Debian-family distributions are supported. Detected: ${PRETTY_NAME:-unknown}." ;;
    esac
    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    command -v install >/dev/null 2>&1 || fail "GNU install is required."
    command -v mktemp >/dev/null 2>&1 || fail "mktemp is required."
    if (( ! UNINSTALL && ! STATUS )); then
        command -v sudo >/dev/null 2>&1 || fail "sudo is required for root terminal sessions."
        command -v xfce4-terminal >/dev/null 2>&1 || fail "xfce4-terminal is not installed; this installer targets Kali XFCE."
    fi
}

validate_raw_base() {
    [[ "$RAW_BASE" =~ ^https://raw\\.githubusercontent\\.com/flashhez777/linux-tools/[A-Za-z0-9._/-]+$ ]] ||
        fail "FLASH_RAW_BASE must be a branch path under raw.githubusercontent.com/flashhez777/linux-tools/."
    [[ "$RAW_BASE" != *"/../"* && "$RAW_BASE" != */.. ]] || fail "FLASH_RAW_BASE may not contain parent-directory segments."
}

fetch_cli() {
    local destination="$1"
    curl --fail --location --silent --show-error \\
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \\
        --proto '=https' --tlsv1.2 \\
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \\
        "$RAW_BASE/flash-root-terminal.py?flash-installer=20261225-1" \\
        --output "$destination"
    [[ -s "$destination" ]] || fail "Downloaded root-terminal CLI is empty."
    grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"' "$destination" || 
        fail "Root-terminal CLI identity check failed."
    python3 -m py_compile "$destination" || fail "Root-terminal CLI Python validation failed."
    python3 "$destination" --help >/dev/null || fail "Root-terminal CLI argument validation failed."
}

main() {
    parse_args "$@"
    require_user
    validate_raw_base
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-root-terminal.XXXXXX")"
    fetch_cli "$TMP_DIR/flash-root-terminal.py"

    if (( STATUS )); then
        if [[ -f "$COMMAND_PATH" && ! -L "$COMMAND_PATH" ]] &&
           grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"' "$COMMAND_PATH"; then
            python3 "$COMMAND_PATH" status
        else
            python3 "$TMP_DIR/flash-root-terminal.py" status
        fi
        return
    fi

    if (( UNINSTALL )); then
        python3 "$TMP_DIR/flash-root-terminal.py" uninstall
        if [[ -e "$COMMAND_PATH" || -L "$COMMAND_PATH" ]]; then
            [[ ! -L "$COMMAND_PATH" ]] || fail "Refusing to remove a symbolic-link command: $COMMAND_PATH"
            grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"' "$COMMAND_PATH" ||
                fail "Existing command is not FLASH-owned; preserving it: $COMMAND_PATH"
            rm -f -- "$COMMAND_PATH"
            log "Removed FLASH root-terminal command."
        fi
        log "Root-terminal profile uninstalled."
        return
    fi

    [[ ! -L "$BIN_DIR" ]] || fail "Refusing to install through symbolic-link directory: $BIN_DIR"
    install -d -m 0755 "$BIN_DIR"
    if [[ -e "$COMMAND_PATH" || -L "$COMMAND_PATH" ]]; then
        [[ ! -L "$COMMAND_PATH" ]] || fail "Refusing to replace symbolic-link command: $COMMAND_PATH"
        grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V1"' "$COMMAND_PATH" ||
            fail "A non-FLASH command already exists at $COMMAND_PATH; preserving it."
    fi
    install -m 0755 "$TMP_DIR/flash-root-terminal.py" "$COMMAND_PATH.new"
    mv -f -- "$COMMAND_PATH.new" "$COMMAND_PATH"
    "$COMMAND_PATH" install
    log "Installed command: $COMMAND_PATH"
    log "Open a new XFCE Terminal window; it will start a root login shell."
    log "To restore the previous profile: $COMMAND_PATH uninstall"
}

main "$@"
