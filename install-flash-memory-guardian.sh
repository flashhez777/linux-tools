#!/usr/bin/env bash
# FLASH_MEMORY_GUARDIAN_INSTALLER_V1
set -Eeuo pipefail

readonly RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
readonly APP_DIR="/usr/local/lib/flash-memory-guardian"
readonly APP="${APP_DIR}/flash_memory_guardian.py"
readonly BIN="/usr/local/bin/flash-memory-guardian"
readonly UNIT="/etc/systemd/system/flash-memory-guardian.service"
readonly STATE_DIR="/var/lib/flash-memory-guardian"
readonly UNIT_NAME="flash-memory-guardian.service"
readonly ENGINE_SHA256="54140b7f350d5319636154f9b3b22bbe37177e46eaff6c656f5796dba4a70814"
readonly SERVICE_SHA256="07d5eec0d225411a445d204c7f70b0a15d17682473a4687709aadf2655fe3899"
readonly BUNDLE_SHA256="646913864f33eb8d6fcbd47589ac189c539eabdf576d05aa4acbaf27b2c661b1"
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"; }
resolve_bundle_component() {
    local relative_path="$1"
    local filename="${relative_path##*/}"
    local expected="$TMP_DIR/$relative_path"

    if [[ -f "$expected" && ! -L "$expected" && -s "$expected" ]]; then
        printf '%s\n' "$expected"
        return 0
    fi

    local -a candidates=()
    mapfile -d '' -t candidates < <(
        find "$TMP_DIR" -type f -name "$filename" -size +0c -print0
    )

    if (("${#candidates[@]}" == 1)); then
        printf '%s\n' "${candidates[0]}"
        return 0
    fi
    if (("${#candidates[@]}" == 0)); then
        fail "Bundle is missing required file '$relative_path' after extraction."
    fi
    fail "Bundle contains ambiguous '$filename' files (${#candidates[@]} matches); refusing to choose one."
}

usage() {
    echo "Usage: sudo bash $0 [--uninstall]"
    echo "Inspect: flash-memory-guardian status"
    echo "Restore: sudo flash-memory-guardian restore"
}

check_owned() {
    [[ ! -e "$APP" ]] || grep -Fqx '# FLASH_MEMORY_GUARDIAN_V1' "$APP" || fail "Refusing to replace non-FLASH file: $APP"
    [[ ! -e "$UNIT" ]] || grep -Fqx '# FLASH_MEMORY_GUARDIAN_SERVICE_V1' "$UNIT" || fail "Refusing to replace non-FLASH unit: $UNIT"
}

require_system() {
    [[ "$EUID" -eq 0 ]] || fail "Run with sudo: sudo bash $0"
    [[ -r /etc/os-release ]] || fail "Cannot identify operating system."
    . /etc/os-release
    case " ${ID:-} ${ID_LIKE:-} " in *kali*|*debian*|*ubuntu*) ;; *) fail "Kali, Debian and Ubuntu are supported." ;; esac
    for cmd in systemctl systemd-analyze python3 curl tar xz sha256sum modprobe mkswap swapon install; do
        command -v "$cmd" >/dev/null 2>&1 || fail "Required command not found: $cmd"
    done
    systemctl is-system-running >/dev/null 2>&1 || [[ "$(systemctl is-system-running 2>/dev/null || true)" == degraded ]] || fail "systemd is not running."
}

uninstall() {
    check_owned
    systemctl disable --now "$UNIT_NAME" >/dev/null 2>&1 || true
    if [[ -f "$APP" ]]; then python3 "$APP" restore || fail "Rollback failed; preserving service and recovery state."; fi
    [[ ! -L "$BIN" || "$(readlink -f "$BIN" 2>/dev/null || true)" != "$APP" ]] || rm -f -- "$BIN"
    rm -f -- "$UNIT"
    rm -rf -- "$APP_DIR"
    rmdir "$STATE_DIR" 2>/dev/null || true
    systemctl daemon-reload
    log "Removed FLASH Memory Guardian; foreign swap devices were not touched."
}

install_service() {
    check_owned
    TMP_DIR="$(mktemp -d)"
    local bundle="$TMP_DIR/flash-memory-guardian.tar.xz"
    local nonce="$(date +%s)-$$-${RANDOM}"
    curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 120 \
        --proto '=https' --tlsv1.2 -H 'Cache-Control: no-cache' \
        "${RAW_BASE}/assets/flash-memory-guardian.tar.xz?build=${nonce}" -o "$bundle" || fail "Bundle download failed."
    printf '%s  %s\n' "$BUNDLE_SHA256" "$bundle" | sha256sum --check --status || fail "Bundle SHA-256 mismatch."
    tar -xJf "$bundle" -C "$TMP_DIR" || fail "Bundle extraction failed."
    local engine service
    engine="$(resolve_bundle_component "flash_memory_guardian.py")"
    service="$(resolve_bundle_component "systemd/$UNIT_NAME")"
    printf '%s  %s\n' "$ENGINE_SHA256" "$engine" | sha256sum --check --status || fail "Engine SHA-256 mismatch."
    printf '%s  %s\n' "$SERVICE_SHA256" "$service" | sha256sum --check --status || fail "Service SHA-256 mismatch."
    grep -Fqx '# FLASH_MEMORY_GUARDIAN_V1' "$engine" || fail "Engine identity check failed."
    grep -Fqx '# FLASH_MEMORY_GUARDIAN_SERVICE_V1' "$service" || fail "Service identity check failed."
    python3 -m py_compile "$engine" || fail "Python syntax check failed."
    systemd-analyze verify "$service" >/dev/null || fail "systemd unit validation failed."
    install -d -m 0755 "$APP_DIR" /usr/local/bin
    install -o root -g root -m 0755 "$engine" "$APP"
    install -o root -g root -m 0644 "$service" "$UNIT"
    ln -sfn "$APP" "$BIN"
    install -d -o root -g root -m 0700 "$STATE_DIR"
    systemctl daemon-reload
    systemctl enable "$UNIT_NAME" || fail "Could not enable boot service."
    systemctl restart "$UNIT_NAME" || { journalctl -u "$UNIT_NAME" -n 40 --no-pager >&2 || true; fail "Service activation failed; files preserved for diagnosis."; }
    systemctl is-active --quiet "$UNIT_NAME" || fail "One-shot service did not reach active state."
    python3 "$APP" status
    log "Installed and enabled. No resident monitoring daemon was added."
}

main() {
    case "${1:-}" in
        "") ;;
        --uninstall) require_system; uninstall; return ;;
        --help|-h) usage; return ;;
        *) fail "Unknown argument: $1" ;;
    esac
    require_system
    install_service
}
# BASH_SOURCE[0] is unset when this installer is read from stdin (for example, curl | sudo bash).
if [[ -z "${BASH_SOURCE[0]-}" || "${BASH_SOURCE[0]-}" == "$0" ]]; then
    trap cleanup EXIT
    main "$@"
fi
