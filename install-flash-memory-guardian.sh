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
readonly ADAPTIVE_APP="${APP_DIR}/flash_memory_adaptive.py"
readonly ADAPTIVE_UNIT="/etc/systemd/system/flash-memory-adaptive.service"
readonly ADAPTIVE_TIMER="/etc/systemd/system/flash-memory-adaptive.timer"
readonly ADAPTIVE_UNIT_NAME="flash-memory-adaptive.service"
readonly ADAPTIVE_TIMER_NAME="flash-memory-adaptive.timer"
readonly ENGINE_SHA256="54140b7f350d5319636154f9b3b22bbe37177e46eaff6c656f5796dba4a70814"
readonly SERVICE_SHA256="07d5eec0d225411a445d204c7f70b0a15d17682473a4687709aadf2655fe3899"
readonly ADAPTIVE_SHA256="f57ed9b91da5d0a2b3456dc256b539ae29990ce868d8f393463a398748b79795"
readonly ADAPTIVE_SERVICE_SHA256="eb59db93fb050077b5ff0d8eaee6ead7192cffbc07b35ce92833d0c899fb763f"
readonly ADAPTIVE_TIMER_SHA256="ef0f7f79d4c8a5338d41ed4a6536f65855b1def4955b3075cfdb0f80e44e2ee4"
readonly BUNDLE_SHA256="646913864f33eb8d6fcbd47589ac189c539eabdf576d05aa4acbaf27b2c661b1"
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { [[ -z "$TMP_DIR" || ! -d "$TMP_DIR" ]] || rm -rf -- "$TMP_DIR"; }

list_active_zram() {
    awk 'NR > 1 && $1 ~ /^\/dev\/zram[0-9]+$/ { sub("^/dev/", "", $1); print $1 }' /proc/swaps | sort -u
}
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
    [[ ! -e "$ADAPTIVE_APP" ]] || grep -Fqx '# FLASH_MEMORY_ADAPTIVE_V1' "$ADAPTIVE_APP" || fail "Refusing to replace non-FLASH file: $ADAPTIVE_APP"
    [[ ! -e "$ADAPTIVE_UNIT" ]] || grep -Fqx '# FLASH_MEMORY_ADAPTIVE_SERVICE_V1' "$ADAPTIVE_UNIT" || fail "Refusing to replace non-FLASH unit: $ADAPTIVE_UNIT"
    [[ ! -e "$ADAPTIVE_TIMER" ]] || grep -Fqx '# FLASH_MEMORY_ADAPTIVE_TIMER_V1' "$ADAPTIVE_TIMER" || fail "Refusing to replace non-FLASH timer: $ADAPTIVE_TIMER"
}

require_system() {
    [[ "$EUID" -eq 0 ]] || fail "Run with sudo: sudo bash $0"
    [[ -r /etc/os-release ]] || fail "Cannot identify operating system."
    . /etc/os-release
    case " ${ID:-} ${ID_LIKE:-} " in *kali*|*debian*|*ubuntu*) ;; *) fail "Kali, Debian and Ubuntu are supported." ;; esac
    for cmd in systemctl systemd-analyze python3 curl tar xz sha256sum modprobe mkswap swapon install findmnt fallocate awk sort comm; do
        command -v "$cmd" >/dev/null 2>&1 || fail "Required command not found: $cmd"
    done
    systemctl is-system-running >/dev/null 2>&1 || [[ "$(systemctl is-system-running 2>/dev/null || true)" == degraded ]] || fail "systemd is not running."
}

uninstall() {
    check_owned
    systemctl disable --now "$ADAPTIVE_TIMER_NAME" >/dev/null 2>&1 || true
    systemctl stop "$ADAPTIVE_UNIT_NAME" >/dev/null 2>&1 || true
    if [[ -f "$ADAPTIVE_APP" ]]; then
        python3 "$ADAPTIVE_APP" --restore || fail "Adaptive memory rollback failed; preserving state."
    fi
    systemctl disable --now "$UNIT_NAME" >/dev/null 2>&1 || true
    if [[ -f "$APP" ]]; then python3 "$APP" restore || fail "Rollback failed; preserving service and recovery state."; fi
    [[ ! -L "$BIN" || "$(readlink -f "$BIN" 2>/dev/null || true)" != "$APP" ]] || rm -f -- "$BIN"
    rm -f -- "$UNIT" "$ADAPTIVE_UNIT" "$ADAPTIVE_TIMER"
    rm -rf -- "$APP_DIR"
    rmdir "$STATE_DIR" 2>/dev/null || true
    systemctl daemon-reload
    log "Removed FLASH Memory Guardian and adaptive controller; foreign swap devices were not touched."
}

install_service() {
    check_owned
    local prior_guardian_installed=false
    if [[ -f "$APP" && -f "$UNIT" ]] &&
       grep -Fqx '# FLASH_MEMORY_GUARDIAN_V1' "$APP" &&
       grep -Fqx '# FLASH_MEMORY_GUARDIAN_SERVICE_V1' "$UNIT" &&
       systemctl is-enabled --quiet "$UNIT_NAME"; then
        prior_guardian_installed=true
    fi
    TMP_DIR="$(mktemp -d)"
    local bundle="$TMP_DIR/flash-memory-guardian.tar.xz"
    local adaptive="$TMP_DIR/flash_memory_adaptive.py"
    local adaptive_unit="$TMP_DIR/flash-memory-adaptive.service"
    local adaptive_timer="$TMP_DIR/flash-memory-adaptive.timer"
    local before_zram="$TMP_DIR/preexisting-zram.txt"
    local after_zram="$TMP_DIR/active-zram.txt"
    local -a preexisting_zram=()
    local -a newly_created_zram=()
    local nonce="$(date +%s)-$-$RANDOM"
    curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 120 \
        --proto '=https' --tlsv1.2 -H 'Cache-Control: no-cache' \
        "${RAW_BASE}/assets/flash-memory-guardian.tar.xz?build=${nonce}" -o "$bundle" || fail "Bundle download failed."
    fetch_verified_component() {
        local relative_path="$1" destination="$2" expected_sha="$3"
        curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 120 \
            --proto '=https' --tlsv1.2 -H 'Cache-Control: no-cache' \
            "${RAW_BASE}/${relative_path}?build=${nonce}" -o "$destination" || fail "Download failed: $relative_path"
        printf '%s  %s\n' "$expected_sha" "$destination" | sha256sum --check --status || fail "SHA-256 mismatch: $relative_path"
    }
    fetch_verified_component "flash_memory_adaptive.py" "$adaptive" "$ADAPTIVE_SHA256"
    fetch_verified_component "systemd/flash-memory-adaptive.service" "$adaptive_unit" "$ADAPTIVE_SERVICE_SHA256"
    fetch_verified_component "systemd/flash-memory-adaptive.timer" "$adaptive_timer" "$ADAPTIVE_TIMER_SHA256"
    printf '%s  %s\n' "$BUNDLE_SHA256" "$bundle" | sha256sum --check --status || fail "Bundle SHA-256 mismatch."
    tar -xJf "$bundle" -C "$TMP_DIR" || fail "Bundle extraction failed."
    local engine service
    engine="$(resolve_bundle_component "flash_memory_guardian.py")"
    service="$(resolve_bundle_component "systemd/$UNIT_NAME")"
    printf '%s  %s\n' "$ENGINE_SHA256" "$engine" | sha256sum --check --status || fail "Engine SHA-256 mismatch."
    printf '%s  %s\n' "$SERVICE_SHA256" "$service" | sha256sum --check --status || fail "Service SHA-256 mismatch."
    grep -Fqx '# FLASH_MEMORY_GUARDIAN_V1' "$engine" || fail "Engine identity check failed."
    grep -Fqx '# FLASH_MEMORY_GUARDIAN_SERVICE_V1' "$service" || fail "Service identity check failed."
    grep -Fqx '# FLASH_MEMORY_ADAPTIVE_V1' "$adaptive" || fail "Adaptive engine identity check failed."
    grep -Fqx '# FLASH_MEMORY_ADAPTIVE_SERVICE_V1' "$adaptive_unit" || fail "Adaptive service identity check failed."
    grep -Fqx '# FLASH_MEMORY_ADAPTIVE_TIMER_V1' "$adaptive_timer" || fail "Adaptive timer identity check failed."
    python3 -m py_compile "$engine" "$adaptive" || fail "Python syntax check failed."
    systemd-analyze verify "$service" "$adaptive_unit" "$adaptive_timer" >/dev/null || fail "systemd unit validation failed."
    install -d -m 0755 "$APP_DIR" /usr/local/bin
    install -o root -g root -m 0755 "$engine" "$APP"
    install -o root -g root -m 0755 "$adaptive" "$ADAPTIVE_APP"
    install -o root -g root -m 0644 "$service" "$UNIT"
    install -o root -g root -m 0644 "$adaptive_unit" "$ADAPTIVE_UNIT"
    install -o root -g root -m 0644 "$adaptive_timer" "$ADAPTIVE_TIMER"
    ln -sfn "$APP" "$BIN"
    install -d -o root -g root -m 0700 "$STATE_DIR"
    systemctl daemon-reload
    systemctl enable "$UNIT_NAME" || fail "Could not enable boot service."
    # Snapshot active zram before the FLASH guardian starts so only a device
    # newly activated by this install can enter the adaptive ownership allowlist.
    list_active_zram > "$before_zram"
    mapfile -t preexisting_zram < "$before_zram"
    systemctl restart "$UNIT_NAME" || { journalctl -u "$UNIT_NAME" -n 40 --no-pager >&2 || true; fail "Service activation failed; files preserved for diagnosis."; }
    systemctl is-active --quiet "$UNIT_NAME" || fail "One-shot service did not reach active state."
    list_active_zram > "$after_zram"
    mapfile -t newly_created_zram < <(comm -13 "$before_zram" "$after_zram")
    python3 "$ADAPTIVE_APP" --provision-swapfile
    if (("${#newly_created_zram[@]}" == 1)); then
        python3 "$ADAPTIVE_APP" --register-zram "${newly_created_zram[0]}" || fail "Could not register the newly created FLASH zram device for adaptive root tuning."
    elif (("${#newly_created_zram[@]}" > 1)); then
        log "Multiple new zram devices detected; leaving all unregistered rather than guessing ownership."
    elif [[ "$prior_guardian_installed" == true ]] && (("${#preexisting_zram[@]}" == 1)); then
        # On an upgrade, the previous FLASH Guardian may already have its
        # single zram swap active. Adopt only when the old FLASH engine/unit
        # markers and enabled systemd unit prove this is an existing install.
        python3 "$ADAPTIVE_APP" --register-zram "${preexisting_zram[0]}" || fail "Could not register the single existing zram device from the prior FLASH Guardian installation."
        log "Adopted the single active zram device from the prior enabled FLASH Guardian installation."
    elif [[ "$prior_guardian_installed" == true ]] && (("${#preexisting_zram[@]}" > 1)); then
        log "Multiple existing zram devices detected during upgrade; leaving all unregistered rather than guessing ownership."
    else
        log "No newly created FLASH zram device detected; existing zram devices remain outside adaptive write control."
    fi
    systemctl enable --now "$ADAPTIVE_TIMER_NAME" || fail "Could not enable adaptive memory timer."
    systemctl start "$ADAPTIVE_UNIT_NAME" || { journalctl -u "$ADAPTIVE_UNIT_NAME" -n 40 --no-pager >&2 || true; fail "Adaptive memory controller failed; files preserved for diagnosis."; }
    systemctl is-active --quiet "$ADAPTIVE_TIMER_NAME" || fail "Adaptive memory timer is not active."
    python3 "$APP" status
    python3 "$ADAPTIVE_APP" --status
    log "Installed as root. Adaptive memory and FLASH-owned zram tuning run every 30 seconds; foreign zram devices are read-only to the controller."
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
