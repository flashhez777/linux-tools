#!/usr/bin/env bash
# FLASH_KALI_DISPLAY_DPI_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="${RAW_BASE%/}"
APP_BASE="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="$HOME/.local/bin"
APP_DIR="$APP_BASE/flash-kali-display-dpi"
COMMAND_PATH="$BIN_DIR/flash-kali-display-dpi"
COMMAND_MARKER="# FLASH_KALI_DISPLAY_DPI_COMMAND_V1"

DPI=96
UNINSTALL=0
TMP_DIR=""

log() { printf '[FLASH][DPI][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][DPI][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][DPI][ERROR] %s\n' "$*" >&2; exit 1; }

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
        rm -rf -- "$TMP_DIR"
    fi
}
trap cleanup EXIT

usage() {
    cat <<'USAGE'
FLASH // Kali Display DPI Override

Install persistent 96-DPI / 100% scaling and disable supported HiDPI controls:
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 \
    https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-display-dpi.sh | bash

Options:
  --dpi N      Set DPI from 72 through 240 (default: 96).
  --uninstall  Restore saved settings and remove the standalone DPI command.
  --help       Show this help.

No packages, root daemon, kernel settings, display mode or refresh rate are changed.
Run this from the desktop user, or from the FLASH root-default terminal opened via sudo.
Direct root logins without an identifiable desktop user are refused.
USAGE
}

validate_raw_base() {
    case "$RAW_BASE" in
        https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
        *) fail "FLASH_RAW_BASE must use the official raw.githubusercontent.com/flashhez777/linux-tools repository path." ;;
    esac
}

fetch_file() {
    local relative_path="$1"
    local destination="$2"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
        --proto '=https' --tlsv1.2 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        "$RAW_BASE/$relative_path?flash-installer=20261225-1" \
        --output "$destination"
    [[ -s "$destination" ]] || fail "Downloaded file is empty: $relative_path"
}

parse_args() {
    while (($#)); do
        case "$1" in
            --dpi)
                (($# >= 2)) || fail "--dpi needs a value."
                [[ "$2" =~ ^[0-9]+$ ]] || fail "DPI must be an integer from 72 through 240."
                DPI="$2"
                shift
                ;;
            --uninstall)
                UNINSTALL=1
                ;;
            --help|-h)
                usage
                exit 0
                ;;
            *)
                fail "Unknown option: $1 (use --help)."
                ;;
        esac
        shift
    done
    (( DPI >= 72 && DPI <= 240 )) || fail "DPI must be an integer from 72 through 240."
    (( UNINSTALL == 0 )) || (( DPI == 96 )) || fail "--uninstall cannot be combined with --dpi."
}

run_as_original_desktop_user() {
    (( EUID == 0 )) || return 0

    local target_uid="${SUDO_UID:-}" target_record target_user target_gid target_home resolved_uid
    local runtime_dir candidate display_value result=0
    [[ "$target_uid" =~ ^[1-9][0-9]*$ ]] ||
        fail "Direct root logins without an identifiable desktop user are refused. Run as the desktop user, or enter root with sudo -i from that user."
    target_record="$(getent passwd "$target_uid" 2>/dev/null)" ||
        fail "Could not resolve the original desktop account for SUDO_UID=$target_uid."
    IFS=: read -r target_user _ resolved_uid target_gid _ target_home _ <<< "$target_record"
    [[ "$resolved_uid" == "$target_uid" && "$target_uid" != 0 && -n "$target_home" && -d "$target_home" ]] ||
        fail "SUDO_UID does not identify a valid non-root desktop account."
    command -v runuser >/dev/null 2>&1 ||
        fail "runuser is required to hand installation back to the desktop user."

    validate_raw_base
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-display-dpi-user.XXXXXX")" ||
        fail "Could not create a temporary directory for the user-context installer."
    local installer_copy="$TMP_DIR/install-flash-kali-display-dpi.sh"
    fetch_file "install-flash-kali-display-dpi.sh" "$installer_copy"
    grep -Fqx '# FLASH_KALI_DISPLAY_DPI_INSTALLER_V1' "$installer_copy" ||
        fail "Re-downloaded DPI installer identity check failed."
    bash -n "$installer_copy" ||
        fail "Re-downloaded DPI installer failed Bash syntax validation."
    chown -R "$target_uid:$target_gid" "$TMP_DIR" ||
        fail "Could not grant the desktop user access to the validated temporary installer."

    local -a target_environment=(
        "HOME=$target_home"
        "USER=$target_user"
        "LOGNAME=$target_user"
        "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$target_home/.local/bin"
        "FLASH_RAW_BASE=$RAW_BASE"
    )
    local variable
    for variable in DISPLAY WAYLAND_DISPLAY XDG_SESSION_TYPE XDG_CURRENT_DESKTOP DESKTOP_SESSION; do
        if [[ -n "${!variable:-}" ]]; then
            target_environment+=("$variable=${!variable}")
        fi
    done

    runtime_dir="/run/user/$target_uid"
    if [[ -d "$runtime_dir" && "$(stat -c '%u' "$runtime_dir" 2>/dev/null || true)" == "$target_uid" ]]; then
        target_environment+=("XDG_RUNTIME_DIR=$runtime_dir")
        if [[ -S "$runtime_dir/bus" ]]; then
            target_environment+=("DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime_dir/bus")
        fi
        if [[ -z "${WAYLAND_DISPLAY:-}" ]]; then
            for candidate in "$runtime_dir"/wayland-*; do
                if [[ -S "$candidate" ]]; then
                    target_environment+=("WAYLAND_DISPLAY=${candidate##*/}")
                    break
                fi
            done
        fi
    fi

    if [[ -n "${XAUTHORITY:-}" && -f "$XAUTHORITY" &&
          "$(stat -c '%u' "$XAUTHORITY" 2>/dev/null || true)" == "$target_uid" ]]; then
        target_environment+=("XAUTHORITY=$XAUTHORITY")
    elif [[ -f "$target_home/.Xauthority" ]]; then
        target_environment+=("XAUTHORITY=$target_home/.Xauthority")
    fi
    if [[ -z "${DISPLAY:-}" ]] && command -v loginctl >/dev/null 2>&1; then
        display_value="$(loginctl show-user "$target_uid" -p Display --value 2>/dev/null || true)"
        [[ "$display_value" =~ ^:[0-9]+([.][0-9]+)?$ ]] &&
            target_environment+=("DISPLAY=$display_value")
    fi

    log "Root terminal detected; re-running the validated installer as $target_user (UID $target_uid)."
    if runuser -u "$target_user" -- env "${target_environment[@]}" bash "$installer_copy" "$@"; then
        result=0
    else
        result=$?
    fi
    exit "$result"
}

require_user() {
    [[ $EUID -ne 0 ]] || fail "Run as your desktop user, not as root."
    [[ -n "$HOME" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
    # shellcheck disable=SC1091
    . /etc/os-release
    local id="${ID:-unknown}" id_like="${ID_LIKE:-}"
    case " $id $id_like " in
        *kali*|*debian*|*ubuntu*) ;;
        *) fail "Kali Linux and Debian-family distributions are supported. Detected: ${PRETTY_NAME:-$id}." ;;
    esac
    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    command -v install >/dev/null 2>&1 || fail "GNU install is required."
}

safe_existing_file() {
    local path="$1" marker="$2" description="$3"
    [[ ! -L "$path" ]] || fail "Refusing to replace a symbolic-link $description: $path"
    if [[ -e "$path" ]] && ! grep -Fqx "$marker" "$path" 2>/dev/null; then
        fail "Existing $description is not FLASH-managed; preserving it: $path"
    fi
}

install_app() {
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-display-dpi.XXXXXX")"
    local downloaded="$TMP_DIR/flash-kali-display-dpi.py"
    fetch_file "flash-kali-display-dpi.py" "$downloaded"

    grep -Fqx 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$downloaded" ||
        fail "Downloaded DPI controller identity check failed."
    python3 -m py_compile "$downloaded" ||
        fail "Downloaded DPI controller failed Python compilation."

    [[ ! -L "$APP_DIR" ]] || fail "Refusing to install through a symbolic-link application directory: $APP_DIR"
    [[ ! -e "$APP_DIR" || -d "$APP_DIR" ]] || fail "Application path is not a directory: $APP_DIR"
    if [[ -d "$APP_DIR" && "$(stat -c '%u' "$APP_DIR")" != "$EUID" ]]; then
        fail "Application directory is not owned by the current user: $APP_DIR"
    fi
    safe_existing_file "$APP_DIR/flash-kali-display-dpi.py" 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "DPI controller"
    safe_existing_file "$APP_DIR/flash-kali-display-dpi.py.new" 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "DPI controller staging file"
    safe_existing_file "$COMMAND_PATH" "$COMMAND_MARKER" "DPI command"
    safe_existing_file "$COMMAND_PATH.new" "$COMMAND_MARKER" "DPI command staging file"

    install -d -m 0755 "$APP_DIR" "$BIN_DIR"
    install -m 0755 "$downloaded" "$APP_DIR/flash-kali-display-dpi.py.new"
    mv -f -- "$APP_DIR/flash-kali-display-dpi.py.new" "$APP_DIR/flash-kali-display-dpi.py"

    printf '#!/usr/bin/env bash\n%s\nset -Eeuo pipefail\nexec python3 %q "$@"\n' \
        "$COMMAND_MARKER" "$APP_DIR/flash-kali-display-dpi.py" > "$TMP_DIR/flash-kali-display-dpi"
    install -m 0755 "$TMP_DIR/flash-kali-display-dpi" "$COMMAND_PATH.new"
    mv -f -- "$COMMAND_PATH.new" "$COMMAND_PATH"

    log "Installed the standalone display DPI command: $COMMAND_PATH"
    "$COMMAND_PATH" install --dpi "$DPI"
    log "Persistent override active: $DPI DPI / 100% (1x) / automatic HiDPI disabled."
    log "Native display resolution and refresh rate were not modified."
}

uninstall_app() {
    local controller="$APP_DIR/flash-kali-display-dpi.py"
    if [[ -L "$COMMAND_PATH" ]]; then
        fail "DPI command is a symbolic link; preserving it: $COMMAND_PATH"
    fi
    if [[ -L "$controller" ]]; then
        fail "DPI controller is a symbolic link; preserving it: $controller"
    fi
    if [[ -f "$COMMAND_PATH" ]] && grep -Fqx "$COMMAND_MARKER" "$COMMAND_PATH"; then
        "$COMMAND_PATH" restore ||
            fail "DPI restore failed; command and controller were preserved."
    elif [[ -f "$controller" ]] && grep -Fqx 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$controller"; then
        python3 "$controller" restore ||
            fail "DPI restore failed; controller was preserved."
    fi

    if [[ -f "$controller" ]] &&
       grep -Fqx 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$controller"; then
        rm -f -- "$controller"
    elif [[ -e "$controller" ]]; then
        warn "Unrecognized DPI controller was preserved: $controller"
    fi
    if [[ -f "$COMMAND_PATH" ]] && grep -Fqx "$COMMAND_MARKER" "$COMMAND_PATH"; then
        rm -f -- "$COMMAND_PATH"
    elif [[ -e "$COMMAND_PATH" ]]; then
        warn "Unrecognized command file was preserved: $COMMAND_PATH"
    fi
    rmdir "$APP_DIR" 2>/dev/null || true
    log "Standalone FLASH display DPI installer removed."
}

main() {
    parse_args "$@"
    run_as_original_desktop_user "$@"
    require_user
    validate_raw_base
    if (( UNINSTALL )); then
        uninstall_app
    else
        install_app
    fi
}

main "$@"
