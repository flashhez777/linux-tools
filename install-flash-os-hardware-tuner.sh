#!/usr/bin/env bash
# FLASH_OS_HARDWARE_TUNER_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="\${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="\${RAW_BASE%/}"
APP_DIR="\${HOME}/.local/share/flash-os-hardware-tuner"
USER_BIN="\${HOME}/.local/bin"
LIB_DIR="/usr/local/lib/flash-os-hardware-tuner"
BIN_PATH="/usr/local/sbin/flash-os-hardware-tuner"
UNIT_PATH="/etc/systemd/system/flash-os-hardware-tuner.service"
STATE_DIR="/var/lib/flash-os-hardware-tuner"
UNIT_MARKER="# FLASH_OS_HARDWARE_TUNER_SERVICE_V1"
TMP_DIR=""
UNINSTALL=0

log() { printf '[FLASH][OS-HW][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][OS-HW][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][OS-HW][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"; }
trap cleanup EXIT

usage() {
    cat <<'USAGE'
FLASH OS Hardware Tuner installer

Install:
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
    https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-os-hardware-tuner.sh | bash

Options:
  --uninstall  Restore FLASH-owned storage settings and remove the marked service/tool.
  --help       Show this help.

The installer runs as the normal desktop user and requests sudo only for installation.
It installs a root-owned, bounded Linux sysfs controller and a boot reconciliation unit.
No tuning profile is applied during installation; select one explicitly with:
  flash-os-hardware-tuner apply --profile gaming
USAGE
}

parse_args() {
    while (($#)); do
        case "$1" in
            --uninstall) UNINSTALL=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown argument: $1" ;;
        esac
        shift
    done
}

validate_base() {
    case "$RAW_BASE" in
        https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
        *) fail "FLASH_RAW_BASE must point to the official flashhez777/linux-tools raw GitHub path." ;;
    esac
}

require_user() {
    [[ "$EUID" -ne 0 ]] || fail "Run this installer as your normal user, not with sudo."
    [[ -n "$HOME" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    [[ -r /etc/os-release ]] || fail "Cannot identify this operating system."
    # shellcheck disable=SC1091
    . /etc/os-release
    case " \${ID:-} \${ID_LIKE:-} " in
        *kali*|*debian*|*ubuntu*) ;;
        *) fail "Kali, Debian and Ubuntu family systems are supported." ;;
    esac
    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    command -v sudo >/dev/null 2>&1 || fail "sudo is required for system installation."
    command -v systemctl >/dev/null 2>&1 || fail "systemd is required for persistent boot reconciliation."
}

fetch() {
    local relative="$1" destination="$2"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
        --proto '=https' --tlsv1.2 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        "$RAW_BASE/$relative?flash-os-hardware-tuner=1" -o "$destination"
    [[ -s "$destination" ]] || fail "Downloaded file is empty: $relative"
}

check_owned_unit() {
    if [[ -L "$UNIT_PATH" ]]; then
        fail "Service path is a symlink; refusing to follow it: $UNIT_PATH"
    fi
    if [[ -e "$UNIT_PATH" ]] && ! grep -Fqx "$UNIT_MARKER" "$UNIT_PATH"; then
        fail "A non-FLASH service already exists at $UNIT_PATH; it was preserved."
    fi
}

install_app() {
    TMP_DIR="$(mktemp -d "\${TMPDIR:-/tmp}/flash-os-hardware-tuner.XXXXXX")"
    fetch "flash_os_hardware_tuner.py" "$TMP_DIR/flash_os_hardware_tuner.py"
    fetch "systemd/flash-os-hardware-tuner.service" "$TMP_DIR/flash-os-hardware-tuner.service"
    grep -Fq 'INSTALL_ID = "FLASH_OS_HARDWARE_TUNER_V1"' "$TMP_DIR/flash_os_hardware_tuner.py" || fail "Tuner identity validation failed."
    grep -Fq "$UNIT_MARKER" "$TMP_DIR/flash-os-hardware-tuner.service" || fail "Service identity validation failed."
    python3 -m py_compile "$TMP_DIR/flash_os_hardware_tuner.py" || fail "Python syntax validation failed."
    python3 "$TMP_DIR/flash_os_hardware_tuner.py" --help >/dev/null || fail "CLI validation failed."
    check_owned_unit

    sudo -v || fail "Administrator authorization was not granted."
    sudo install -d -o root -g root -m 0755 "$LIB_DIR" /usr/local/sbin
    sudo install -o root -g root -m 0755 "$TMP_DIR/flash_os_hardware_tuner.py" "$LIB_DIR/flash_os_hardware_tuner.py.new"
    sudo mv -f -- "$LIB_DIR/flash_os_hardware_tuner.py.new" "$LIB_DIR/flash_os_hardware_tuner.py"
    sudo install -o root -g root -m 0644 "$TMP_DIR/flash-os-hardware-tuner.service" "$UNIT_PATH.new"
    sudo mv -f -- "$UNIT_PATH.new" "$UNIT_PATH"
    sudo install -d -o root -g root -m 0700 "$STATE_DIR"

    cat > "$TMP_DIR/flash-os-hardware-tuner" <<'WRAPPER'
#!/usr/bin/env bash
set -Eeuo pipefail
exec /usr/bin/python3 /usr/local/lib/flash-os-hardware-tuner/flash_os_hardware_tuner.py "$@"
WRAPPER
    sudo install -o root -g root -m 0755 "$TMP_DIR/flash-os-hardware-tuner" "$BIN_PATH.new"
    sudo mv -f -- "$BIN_PATH.new" "$BIN_PATH"

    install -d -m 0755 "$APP_DIR" "$USER_BIN"
    cat > "$TMP_DIR/user-wrapper" <<WRAPPER
#!/usr/bin/env bash
set -Eeuo pipefail
exec "$BIN_PATH" "\$@"
WRAPPER
    install -m 0755 "$TMP_DIR/user-wrapper" "$USER_BIN/flash-os-hardware-tuner"

    sudo systemctl daemon-reload
    sudo systemctl enable --now flash-os-hardware-tuner.service
    log "Installed root-owned OS hardware controller and enabled boot reconciliation."
    log "No profile was applied automatically. Preview first: flash-os-hardware-tuner plan --profile gaming"
    log "Apply explicitly: flash-os-hardware-tuner apply --profile gaming"
    log "Inspect full host: flash-os-hardware-tuner status"
}

uninstall_app() {
    if [[ ! -x "$BIN_PATH" ]]; then
        log "FLASH OS Hardware Tuner is not installed."
        return 0
    fi
    if [[ -L "$UNIT_PATH" ]]; then fail "Service path is a symlink; preserving installation."; fi
    if [[ -f "$UNIT_PATH" ]] && ! grep -Fqx "$UNIT_MARKER" "$UNIT_PATH"; then
        fail "Service is no longer FLASH-owned; preserving installation."
    fi
    sudo -v || fail "Administrator authorization is required to uninstall."
    sudo systemctl disable --now flash-os-hardware-tuner.service || warn "Service could not be disabled cleanly."
    if ! "$BIN_PATH" restore; then
        fail "Hardware rollback did not complete cleanly. The tool and recovery journal were retained; resolve reported conflicts, then rerun --uninstall."
    fi
    if [[ -f "$UNIT_PATH" ]] && grep -Fqx "$UNIT_MARKER" "$UNIT_PATH"; then sudo rm -f -- "$UNIT_PATH"; fi
    sudo rm -f -- "$BIN_PATH"
    sudo rm -rf -- "$LIB_DIR"
    sudo systemctl daemon-reload
    rm -f -- "$USER_BIN/flash-os-hardware-tuner"
    rmdir "$APP_DIR" 2>/dev/null || true
    sudo rmdir "$STATE_DIR" 2>/dev/null || true
    log "FLASH OS Hardware Tuner removed after successful rollback."
}

main() {
    parse_args "$@"
    validate_base
    require_user
    if (( UNINSTALL )); then uninstall_app; else install_app; fi
}
main "$@"
