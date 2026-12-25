#!/usr/bin/env bash
# FLASH_ROOT_TERMINAL_INSTALLER_V2
set -Eeuo pipefail

RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="${RAW_BASE%/}"
INSTALL_DIR="/usr/local/libexec/flash-root-terminal"
CLI_PATH="$INSTALL_DIR/flash-root-terminal.py"
WRAPPER_SOURCE="$INSTALL_DIR/flash-root-login-shell.py"
LAUNCHER_PATH="/usr/local/bin/flash-root-terminal"
STATUS=0
UNINSTALL=0
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Universal Root Terminal Default

Install (run as your normal desktop user):
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
    https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-root-terminal-kali.sh | bash

Options:
  --status      Inspect the current account's root-terminal default.
  --uninstall   Restore the account's original login shell.
  --help        Show this help.

The installer changes the selected account's default login shell to a FLASH
adapter. New interactive terminal sessions using that account shell run sudo -i
across terminal emulators; non-interactive shell commands use the original
shell. Interactive SSH and local TTY logins for this account also elevate.
Use 'flash-root-terminal user-shell' from the root terminal for a normal shell.

The adapter keeps normal sudo authentication enabled. It does not edit sudoers,
grant passwordless sudo, modify other accounts, or change system-wide ownership
or permissions. The manager remains installed after --uninstall for status and
future re-installation.
USAGE
}

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then rm -rf -- "$TMP_DIR"; fi
}
trap cleanup EXIT

parse_args() {
    while (($#)); do
        case "$1" in
            --status) STATUS=1 ;;
            --uninstall) UNINSTALL=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown option: $1 (use --help)." ;;
        esac
        shift
    done
    (( STATUS + UNINSTALL <= 1 )) || fail "--status and --uninstall cannot be combined."
}

resolve_target_uid() {
    if [[ $EUID -eq 0 ]]; then
        [[ "${SUDO_UID:-}" =~ ^[1-9][0-9]*$ ]] ||
            fail "Run as the target user or through sudo with SUDO_UID set; do not target the root account."
        TARGET_UID="$SUDO_UID"
    else
        TARGET_UID="$EUID"
    fi
    [[ "$TARGET_UID" =~ ^[1-9][0-9]*$ ]] || fail "Could not resolve a non-root target account."
    command -v getent >/dev/null 2>&1 || fail "getent is required."
    getent passwd "$TARGET_UID" >/dev/null || fail "No account exists for UID $TARGET_UID."
}

require_os() {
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
    command -v sudo >/dev/null 2>&1 || [[ $EUID -eq 0 ]] || fail "sudo is required."
}

validate_raw_base() {
    [[ "$RAW_BASE" =~ ^https://raw\.githubusercontent\.com/flashhez777/linux-tools/[A-Za-z0-9._/-]+$ ]] ||
        fail "FLASH_RAW_BASE must be a branch path under raw.githubusercontent.com/flashhez777/linux-tools/."
    [[ "$RAW_BASE" != *"/../"* && "$RAW_BASE" != */.. ]] ||
        fail "FLASH_RAW_BASE may not contain parent-directory segments."
}

fetch_component() {
    local relative_path="$1"
    local destination="$2"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 \
        --proto '=https' --tlsv1.2 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        "$RAW_BASE/$relative_path?flash-installer=20261225-2" \
        --output "$destination"
    [[ -s "$destination" ]] || fail "Downloaded component is empty: $relative_path"
}

root_run() {
    if [[ $EUID -eq 0 ]]; then "$@"; else sudo "$@"; fi
}

run_manager() {
    if [[ $EUID -eq 0 ]]; then
        python3 "$CLI_PATH" "$1" --uid "$TARGET_UID"
    else
        sudo python3 "$CLI_PATH" "$1" --uid "$TARGET_UID"
    fi
}

main() {
    parse_args "$@"
    resolve_target_uid
    require_os
    validate_raw_base

    if (( STATUS || UNINSTALL )); then
        [[ -x "$CLI_PATH" && -f "$CLI_PATH" ]] ||
            fail "FLASH manager is not installed at $CLI_PATH. Run the installer without --status/--uninstall first."
        if (( STATUS )); then run_manager status; else run_manager uninstall; fi
        return
    fi

    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-root-terminal.XXXXXX")"
    fetch_component "flash-root-terminal.py" "$TMP_DIR/flash-root-terminal.py"
    fetch_component "flash-root-login-shell.py" "$TMP_DIR/flash-root-login-shell.py"

    grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V2"' "$TMP_DIR/flash-root-terminal.py" ||
        fail "Root-terminal manager identity check failed."
    grep -Fq 'INSTALL_ID = "FLASH_ROOT_TERMINAL_V2"' "$TMP_DIR/flash-root-login-shell.py" ||
        fail "Root login-shell adapter identity check failed."
    python3 -m py_compile "$TMP_DIR/flash-root-terminal.py" "$TMP_DIR/flash-root-login-shell.py" ||
        fail "Downloaded Python validation failed."
    python3 "$TMP_DIR/flash-root-terminal.py" --help >/dev/null ||
        fail "Root-terminal manager argument validation failed."
    python3 - "$TMP_DIR" <<'PY'
import ast
import pathlib
import sys
root = pathlib.Path(sys.argv[1])
for name in ("flash-root-terminal.py", "flash-root-login-shell.py"):
    ast.parse((root / name).read_text(encoding="utf-8"), filename=name)
PY

    if [[ $EUID -ne 0 ]]; then sudo -v || fail "Administrator authorization was not granted."; fi
    [[ ! -L "$INSTALL_DIR" ]] || fail "Refusing to install through symbolic-link directory: $INSTALL_DIR"
    if [[ -e "$LAUNCHER_PATH" || -L "$LAUNCHER_PATH" ]]; then
        [[ ! -L "$LAUNCHER_PATH" ]] || fail "Refusing to replace symbolic-link command: $LAUNCHER_PATH"
        grep -Fq 'FLASH_ROOT_TERMINAL_LAUNCHER_V2' "$LAUNCHER_PATH" ||
            fail "A non-FLASH command already exists at $LAUNCHER_PATH; preserving it."
    fi

    root_run install -d -o root -g root -m 0755 "$INSTALL_DIR"
    root_run install -o root -g root -m 0755 "$TMP_DIR/flash-root-terminal.py" "$CLI_PATH.new"
    root_run install -o root -g root -m 0755 "$TMP_DIR/flash-root-login-shell.py" "$WRAPPER_SOURCE.new"
    root_run mv -f -- "$CLI_PATH.new" "$CLI_PATH"
    root_run mv -f -- "$WRAPPER_SOURCE.new" "$WRAPPER_SOURCE"

    cat > "$TMP_DIR/flash-root-terminal-launcher" <<'LAUNCHER'
#!/usr/bin/env bash
# FLASH_ROOT_TERMINAL_LAUNCHER_V2
exec /usr/bin/python3 /usr/local/libexec/flash-root-terminal/flash-root-terminal.py "$@"
LAUNCHER
    root_run install -o root -g root -m 0755 "$TMP_DIR/flash-root-terminal-launcher" "$LAUNCHER_PATH.new"
    root_run mv -f -- "$LAUNCHER_PATH.new" "$LAUNCHER_PATH"

    run_manager install
    log "Universal root-terminal default is installed for UID $TARGET_UID."
    log "Log out of the desktop and log back in so every terminal launcher receives the new account shell; then reopen terminal windows."
    log "Status: flash-root-terminal status"
    log "Normal user shell: flash-root-terminal user-shell"
    log "Uninstall: flash-root-terminal uninstall"
}

main "$@"
