#!/usr/bin/env bash
# FLASH_KALI_SYSTEM_TUNER_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="${FLASH_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="${RAW_BASE%/}"
APP_BASE="$HOME/.local/share"
BIN_DIR="$HOME/.local/bin"
STATE_BASE="$HOME/.local/state"
if [[ -v XDG_DATA_HOME && -n "$XDG_DATA_HOME" ]]; then APP_BASE="$XDG_DATA_HOME"; fi
if [[ -v XDG_STATE_HOME && -n "$XDG_STATE_HOME" ]]; then STATE_BASE="$XDG_STATE_HOME"; fi
APP_DIR="$APP_BASE/flash-kali-system-tuner"
DPI_APP_DIR="$APP_BASE/flash-kali-display-dpi"
DPI_MODULE_PATH="$DPI_APP_DIR/flash-kali-display-dpi.py"
COMMAND_PATH="$BIN_DIR/flash-kali-system-tuner"
DESKTOP_COMMAND_PATH="$BIN_DIR/flash-kali-desktop-tuner"
DISPLAY_DPI_COMMAND_PATH="$BIN_DIR/flash-kali-display-dpi"
DISPLAY_DPI_COMMAND_MARKER="# FLASH_KALI_DISPLAY_DPI_COMMAND_V1"
OLED_THEME_COMMAND_PATH="$BIN_DIR/flash-oled-dark-mode-kali.sh"
WALLPAPER_COMMAND_PATH="$BIN_DIR/flash-kali-animated-wallpaper.sh"
STATE_DIR="$STATE_BASE/flash-kali-system-tuner"
CPU_SERVICE_MARKER="$STATE_DIR/cpu-service-installed-by-flash"
SYSTEM_SERVICE="flash-performance-tuner.service"
USER_UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
DWM_USER_SERVICE="$USER_UNIT_DIR/flash-kali-dwm-tuner.service"
DWM_USER_SERVICE_MARKER="# FLASH_KALI_DWM_TUNER_SERVICE_V1"
OS_HARDWARE_INSTALLER="$APP_DIR/install-flash-os-hardware-tuner.sh"

NO_CPU_SERVICE=0
NO_PICOM=0
NO_ANIMATED_WALLPAPER=0
UNINSTALL=0
TMP_DIR=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'USAGE'
FLASH // Kali System & DWM Tuner installer

Install automatically (run as your normal desktop user):
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-kali-system-tuner.sh | bash

When started from the FLASH root-default terminal opened via sudo, the installer validates a fresh copy and re-runs as the original desktop user identified by SUDO_UID. Direct root logins without an identifiable desktop user are refused.

Options:
  --no-cpu-service  Install the CLI but do not install/enable the CPU tuning service.
  --no-picom        Do not install Picom utilities or start the DWM Picom profile.
  --no-animated-wallpaper  Keep the static wallpaper and skip video/rendering dependencies.
  --uninstall       Restore and remove FLASH-owned desktop, CPU and full-OS hardware tuning.
  --help            Show this help.

For an unpublished branch, set FLASH_RAW_BASE to that branch's URL under
https://raw.githubusercontent.com/flashhez777/linux-tools/ before piping this
installer into bash. Only the official repository host/path is accepted.
The installer validates downloaded Python/Bash files before installation.
It uses sudo only for the optional system CPU service and missing DWM APT
dependencies. Existing CPU power managers and existing Picom/compositor
processes are not disabled or replaced.
USAGE
}

cleanup() {
    if [[ -n "$TMP_DIR" && -d "$TMP_DIR" ]]; then
        rm -rf -- "$TMP_DIR"
    fi
}
trap cleanup EXIT

validate_raw_base() {
    case "$RAW_BASE" in
        https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
        *) fail "FLASH_RAW_BASE must use the official raw.githubusercontent.com/flashhez777/linux-tools repository path." ;;
    esac
}

parse_args() {
    while (($#)); do
        case "$1" in
            --no-cpu-service) NO_CPU_SERVICE=1 ;;
            --no-picom) NO_PICOM=1 ;;
            --no-animated-wallpaper) NO_ANIMATED_WALLPAPER=1 ;;
            --uninstall) UNINSTALL=1 ;;
            --help|-h) usage; exit 0 ;;
            *) fail "Unknown option: $1 (use --help)." ;;
        esac
        shift
    done
    if (( UNINSTALL && (NO_CPU_SERVICE || NO_PICOM || NO_ANIMATED_WALLPAPER) )); then
        fail "--uninstall cannot be combined with install options."
    fi
}

require_user() {
    [[ $EUID -ne 0 ]] || fail "Run this installer as your normal desktop user, not with sudo."
    [[ -n "$HOME" && -d "$HOME" ]] || fail "HOME is missing or invalid."
    [[ -r /etc/os-release ]] || fail "Cannot identify the operating system."
    # shellcheck disable=SC1091
    . /etc/os-release
    ID="${ID:-unknown}"
    ID_LIKE="${ID_LIKE:-}"
    PRETTY_NAME="${PRETTY_NAME:-$ID}"
    case " $ID $ID_LIKE " in
        *kali*|*debian*|*ubuntu*) ;;
        *) fail "Kali Linux and Debian-family distributions are supported. Detected: $PRETTY_NAME." ;;
    esac
    command -v curl >/dev/null 2>&1 || fail "curl is required."
    command -v python3 >/dev/null 2>&1 || fail "Python 3 is required."
    command -v install >/dev/null 2>&1 || fail "GNU install is required."
    command -v mktemp >/dev/null 2>&1 || fail "mktemp is required."
}

fetch_file() {
    local relative_path="$1"
    local destination="$2"
    curl --fail --location --silent --show-error \
        --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 \
        --proto '=https' --tlsv1.2 \
        -H 'Cache-Control: no-cache' -H 'Pragma: no-cache' \
        "$RAW_BASE/$relative_path?flash-installer=20261224-3" \
        --output "$destination"
    [[ -s "$destination" ]] || fail "Downloaded file is empty: $relative_path"
}


run_as_original_desktop_user() {
    (( EUID == 0 )) || return 0

    local target_uid="${SUDO_UID:-}" target_record target_user target_gid target_home resolved_uid
    local runtime_dir candidate display_value result=0
    [[ "$target_uid" =~ ^[1-9][0-9]*$ ]] ||
        fail "Root terminal detected without a non-root SUDO_UID. Run this installer as the desktop user, or enter root with sudo -i from that user."
    target_record="$(getent passwd "$target_uid" 2>/dev/null)" ||
        fail "Could not resolve the original desktop account for SUDO_UID=$target_uid."
    IFS=: read -r target_user _ resolved_uid target_gid _ target_home _ <<< "$target_record"
    [[ "$resolved_uid" == "$target_uid" && "$target_uid" != 0 && -n "$target_home" && -d "$target_home" ]] ||
        fail "SUDO_UID does not identify a valid non-root desktop account."
    command -v runuser >/dev/null 2>&1 || fail "runuser is required to hand installation back to the desktop user."

    validate_raw_base
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-installer-user.XXXXXX")" ||
        fail "Could not create a temporary directory for the user-context installer."
    local installer_copy="$TMP_DIR/install-flash-kali-system-tuner.sh"
    fetch_file "install-flash-kali-system-tuner.sh" "$installer_copy"
    grep -Fqx '# FLASH_KALI_SYSTEM_TUNER_INSTALLER_V1' "$installer_copy" ||
        fail "Re-downloaded installer identity check failed."
    bash -n "$installer_copy" || fail "Re-downloaded installer failed Bash syntax validation."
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
        [[ "$display_value" =~ ^:[0-9]+([.][0-9]+)?$ ]] && target_environment+=("DISPLAY=$display_value")
    fi

    log "Root terminal detected; re-running the validated installer as $target_user (UID $target_uid)."
    if runuser -u "$target_user" -- env "${target_environment[@]}" bash "$installer_copy" "$@"; then
        result=0
    else
        result=$?
    fi
    exit "$result"
}


service_unit_exists() {
    [[ -f "/etc/systemd/system/$SYSTEM_SERVICE" ]] ||
    [[ -f "/lib/systemd/system/$SYSTEM_SERVICE" ]] ||
    [[ -f "/usr/lib/systemd/system/$SYSTEM_SERVICE" ]]
}

is_package_installed() {
    command -v dpkg-query >/dev/null 2>&1 || return 1
    [[ "$(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null || true)" == "installed" ]]
}

is_dwm_session() {
    local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
    [[ "$desktop" == *dwm* || "$desktop" == *DWM* ]] || pgrep -x dwm >/dev/null 2>&1
}

install_dwm_dependencies() {
    if (( NO_PICOM )); then
        log "Picom dependency installation was disabled by --no-picom."
        return 0
    fi
    if ! is_dwm_session; then
        log "DWM/Picom packages are skipped because this is not a DWM session."
        return 0
    fi

    local missing=()
    local package
    for package in picom mesa-utils wmctrl procps; do
        if ! is_package_installed "$package"; then
            missing+=("$package")
        fi
    done
    if ((${#missing[@]} == 0)); then
        log "DWM and process-detection utilities are already installed."
        return 0
    fi

    command -v sudo >/dev/null 2>&1 || {
        warn "sudo is unavailable; skipping optional DWM packages: ${missing[*]}"
        return 0
    }
    log "Installing missing DWM utilities: ${missing[*]}"
    sudo -v || {
        warn "Administrator authorization was not granted; skipping optional DWM packages."
        return 0
    }
    if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get update; then
        warn "APT index refresh failed; skipping optional DWM packages."
        return 0
    fi
    if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"; then
        warn "DWM dependency installation failed; the FLASH CLI remains installed."
        return 0
    fi
}
is_xfce_session() {
    local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
    [[ "$desktop" == *XFCE* || "$desktop" == *xfce* ]] ||
        { command -v pgrep >/dev/null 2>&1 && { pgrep -x xfce4-panel >/dev/null 2>&1 || pgrep -x xfdesktop >/dev/null 2>&1; }; }
}

restart_xfce_shell_clean() {
    is_xfce_session || return 0
    command -v xfdesktop >/dev/null 2>&1 || {
        warn "xfdesktop is unavailable; the Xfce session may need a logout/login."
        return 0
    }
    xfdesktop --quit >/dev/null 2>&1 || true
    for _ in {1..30}; do
        pgrep -x xfdesktop >/dev/null 2>&1 || break
        sleep 0.1
    done
    env -u LD_PRELOAD setsid xfdesktop </dev/null >/dev/null 2>&1 9>&- &
    log "Restarted xfdesktop without the FLASH transparency preload."
}

install_animated_wallpaper_dependencies() {
    if (( NO_ANIMATED_WALLPAPER )); then
        log "Animated wallpaper dependencies skipped by --no-animated-wallpaper."
        return 0
    fi
    if is_xfce_session; then
        log "Xfce uses its native static wallpaper; video-overlay dependencies are not installed."
        return 0
    fi
    local desktop="${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_DESKTOP:-} ${DESKTOP_SESSION:-}"
    if [[ -n "${WAYLAND_DISPLAY:-}" && ( "$desktop" == *GNOME* || "$desktop" == *gnome* ) ]]; then
        log "GNOME Wayland uses its native static wallpaper; layer-shell video dependencies are not installed."
        return 0
    fi
    local missing=()
    local package
    for package in mpv libmpv2 ffmpeg gcc python3 x11-utils x11-xserver-utils librsvg2-bin libwayland-egl1; do
        if ! is_package_installed "$package"; then missing+=("$package"); fi
    done
    if [[ -z "${missing[*]}" ]]; then
        log "Animated wallpaper dependencies are already installed."
        return 0
    fi
    command -v sudo >/dev/null 2>&1 || {
        warn "sudo is unavailable; skipping animated wallpaper packages: ${missing[*]}"
        return 0
    }
    log "Installing animated wallpaper dependencies: ${missing[*]}"
    sudo -v || {
        warn "Administrator authorization was not granted; skipping animated wallpaper packages."
        return 0
    }
    if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get update; then
        warn "APT index refresh failed; animated wallpaper dependencies were not installed."
        return 0
    fi
    if ! sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"; then
        warn "Animated wallpaper dependency installation failed; the static OLED wallpaper remains available."
        return 0
    fi
}
disable_animated_wallpaper_if_requested() {
    (( NO_ANIMATED_WALLPAPER )) || return 0
    if [[ -f "$WALLPAPER_COMMAND_PATH" && ! -L "$WALLPAPER_COMMAND_PATH" ]] &&
       grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$WALLPAPER_COMMAND_PATH"; then
        "$WALLPAPER_COMMAND_PATH" stop || warn "Could not stop the existing FLASH animated wallpaper."
        rm -f -- "$WALLPAPER_COMMAND_PATH" "$WALLPAPER_COMMAND_PATH.new"
    elif [[ -e "$WALLPAPER_COMMAND_PATH" || -L "$WALLPAPER_COMMAND_PATH" ]]; then
        log "Non-FLASH animated wallpaper command was preserved."
    fi
    # The previous renderer could leave xfdesktop running with an injected
    # LD_PRELOAD library. Restore the stock shell before removing its backend.
    restart_xfce_shell_clean
    if [[ -f "$APP_DIR/flash-kali-animated-wallpaper.sh" ]] &&
       grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$APP_DIR/flash-kali-animated-wallpaper.sh"; then
        rm -f -- "$APP_DIR/flash-kali-animated-wallpaper.sh" "$APP_DIR/flash-kali-animated-wallpaper.sh.new"
    fi
    if [[ -f "$APP_DIR/lowpaper" ]] &&
       grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$APP_DIR/lowpaper"; then
        rm -f -- "$APP_DIR/lowpaper" "$APP_DIR/third_party/lowpaper/LICENSE"
        rmdir "$APP_DIR/third_party/lowpaper" "$APP_DIR/third_party" 2>/dev/null || true
    fi
    log "FLASH animated wallpaper disabled; static wallpaper retained."
}

install_dwm_user_service() {
    if (( NO_PICOM )); then
        log "Automatic DWM/Picom user service skipped by --no-picom."
        return 0
    fi
    if ! is_dwm_session; then
        log "Automatic DWM/Picom user service skipped because this is not a DWM session."
        return 0
    fi
    [[ ! -L "$USER_UNIT_DIR" ]] || fail "User systemd unit directory is a symbolic link."
    install -d -m 0755 "$USER_UNIT_DIR"
    if [[ -L "$DWM_USER_SERVICE" ]]; then
        warn "DWM user service path is a symbolic link; preserving it and skipping service installation."
        return 0
    fi
    if [[ -e "$DWM_USER_SERVICE" ]] && ! grep -Fqx "$DWM_USER_SERVICE_MARKER" "$DWM_USER_SERVICE"; then
        warn "A custom flash-kali-dwm-tuner.service exists without the FLASH marker; it was preserved."
        return 0
    fi

    cat > "$TMP_DIR/flash-kali-dwm-tuner.service" <<'UNIT'
# FLASH_KALI_DWM_TUNER_SERVICE_V1
[Unit]
Description=FLASH automatic DWM session and Picom tuner
Documentation=https://github.com/flashhez777/linux-tools

[Service]
Type=simple
ExecStart=/usr/bin/env bash %h/.local/bin/flash-kali-system-tuner daemon --interval 10
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
UMask=0077
NoNewPrivileges=true
ProtectSystem=full
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictSUIDSGID=true
LockPersonality=true

[Install]
WantedBy=default.target
UNIT
    grep -Fqx "$DWM_USER_SERVICE_MARKER" "$TMP_DIR/flash-kali-dwm-tuner.service" || fail "DWM user service identity check failed."
    install -m 0644 "$TMP_DIR/flash-kali-dwm-tuner.service" "$DWM_USER_SERVICE.new"
    mv -f -- "$DWM_USER_SERVICE.new" "$DWM_USER_SERVICE"
    log "Installed automatic DWM user service: $DWM_USER_SERVICE"

    if ! command -v systemctl >/dev/null 2>&1 || ! systemctl --user show-environment >/dev/null 2>&1; then
        warn "systemd user manager is not available now. The unit is installed; enable it after login with: systemctl --user enable --now flash-kali-dwm-tuner.service"
        return 0
    fi
    local import_vars=()
    local name
    for name in DISPLAY XAUTHORITY XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS XDG_SESSION_TYPE; do
        [[ -n "${!name:-}" ]] && import_vars+=("$name")
    done
    if ((${#import_vars[@]})); then
        systemctl --user import-environment "${import_vars[@]}" >/dev/null 2>&1 || true
    fi
    systemctl --user daemon-reload
    if systemctl --user is-active --quiet flash-kali-dwm-tuner.service; then
        systemctl --user restart flash-kali-dwm-tuner.service || warn "Could not restart the existing DWM service with the updated tuner."
    elif ! systemctl --user enable --now flash-kali-dwm-tuner.service; then
        warn "Could not enable the DWM user service. Inspect systemd --user availability and retry."
        return 0
    fi
    if systemctl --user is-active --quiet flash-kali-dwm-tuner.service; then
        log "Automatic DWM session service is enabled and running."
    else
        warn "DWM service is not active. Inspect: journalctl --user -u flash-kali-dwm-tuner.service -n 80 --no-pager"
    fi
}

disable_dwm_user_service() {
    if [[ -L "$DWM_USER_SERVICE" ]]; then
        warn "DWM user service is a symbolic link; preserving it."
        return 0
    fi
    if [[ -f "$DWM_USER_SERVICE" ]] && ! grep -Fqx "$DWM_USER_SERVICE_MARKER" "$DWM_USER_SERVICE"; then
        warn "The DWM user service is not FLASH-owned; leaving it untouched."
        return 0
    fi
    if [[ -f "$DWM_USER_SERVICE" ]]; then
        if command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
            systemctl --user disable --now flash-kali-dwm-tuner.service >/dev/null 2>&1 || warn "Could not stop the DWM user service cleanly."
        fi
        rm -f -- "$DWM_USER_SERVICE"
        if command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
            systemctl --user daemon-reload >/dev/null 2>&1 || true
        fi
        log "Removed FLASH automatic DWM user service."
    fi
}
install_app() {
    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/flash-kali-system-tuner.XXXXXX")"
    log "Downloading FLASH Kali System Tuner, OLED theme and CPU tuning dependency..."
    fetch_file "flash-kali-system-tuner.py" "$TMP_DIR/flash-kali-system-tuner.py"
    fetch_file "flash-kali-desktop-tuner.py" "$TMP_DIR/flash-kali-desktop-tuner.py"
    fetch_file "flash-kali-display-dpi.py" "$TMP_DIR/flash-kali-display-dpi.py"
    fetch_file "flash-oled-dark-mode-kali.sh" "$TMP_DIR/flash-oled-dark-mode-kali.sh"
    fetch_file "flash-performance-tuner.py" "$TMP_DIR/flash-performance-tuner.py"
    fetch_file "install-flash-os-hardware-tuner.sh" "$TMP_DIR/install-flash-os-hardware-tuner.sh"
    if (( ! NO_ANIMATED_WALLPAPER )); then
        fetch_file "flash-kali-animated-wallpaper.sh" "$TMP_DIR/flash-kali-animated-wallpaper.sh"
        fetch_file "third_party/lowpaper/lowpaper" "$TMP_DIR/lowpaper"
        fetch_file "third_party/lowpaper/LICENSE" "$TMP_DIR/lowpaper-LICENSE"
    fi

    grep -Fq 'INSTALL_ID = "FLASH_KALI_SYSTEM_TUNER_V1"' "$TMP_DIR/flash-kali-system-tuner.py" ||
        fail "System tuner identity check failed."
    grep -Fq 'INSTALL_ID = "FLASH_KALI_DESKTOP_TUNER_V1"' "$TMP_DIR/flash-kali-desktop-tuner.py" ||
        fail "Desktop tuner identity check failed."
    grep -Fq 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$TMP_DIR/flash-kali-display-dpi.py" ||
        fail "Display DPI controller identity check failed."
    grep -Fq 'INSTALL_ID = "FLASH_PERFORMANCE_TUNER_V1"' "$TMP_DIR/flash-performance-tuner.py" ||
        fail "CPU tuner identity check failed."
    grep -Fq '# FLASH_OS_HARDWARE_TUNER_INSTALLER_V1' "$TMP_DIR/install-flash-os-hardware-tuner.sh" ||
        fail "Full-OS hardware tuner installer identity check failed."
    bash -n "$TMP_DIR/install-flash-os-hardware-tuner.sh" ||
        fail "Full-OS hardware tuner installer Bash syntax check failed."
    grep -Fq '# FLASH_OLED_DARK_MODE_KALI_V1' "$TMP_DIR/flash-oled-dark-mode-kali.sh" ||
        fail "OLED appearance engine identity check failed."
    bash -n "$TMP_DIR/flash-oled-dark-mode-kali.sh" ||
        fail "OLED appearance engine Bash syntax check failed."
    if (( ! NO_ANIMATED_WALLPAPER )); then
        grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$TMP_DIR/flash-kali-animated-wallpaper.sh" ||
            fail "Animated wallpaper controller identity check failed."
        grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$TMP_DIR/lowpaper" ||
            fail "Vendored lowpaper renderer identity check failed."
        grep -Fq 'Pinned commit: b1f780329fa9b9b658df646f6b69a3391d6764fa' "$TMP_DIR/lowpaper" ||
            fail "Vendored lowpaper renderer pin check failed."
        grep -Fq 'MIT License' "$TMP_DIR/lowpaper-LICENSE" ||
            fail "Vendored lowpaper license check failed."
        bash -n "$TMP_DIR/flash-kali-animated-wallpaper.sh" "$TMP_DIR/lowpaper" ||
            fail "Animated wallpaper Bash syntax validation failed."
    fi

    python3 -m py_compile \
        "$TMP_DIR/flash-kali-system-tuner.py" \
        "$TMP_DIR/flash-kali-desktop-tuner.py" \
        "$TMP_DIR/flash-kali-display-dpi.py" \
        "$TMP_DIR/flash-performance-tuner.py" ||
        fail "Downloaded Python validation failed."
    python3 "$TMP_DIR/flash-kali-system-tuner.py" --help >/dev/null ||
        fail "System tuner command-line validation failed."
    python3 "$TMP_DIR/flash-kali-display-dpi.py" --help >/dev/null ||
        fail "Display DPI controller command-line validation failed."

    if (( ! NO_CPU_SERVICE )); then
        fetch_file "flash-performance-tuner-install.sh" "$TMP_DIR/flash-performance-tuner-install.sh"
        grep -Fq '# FLASH_PERFORMANCE_TUNER_INSTALLER_V1' "$TMP_DIR/flash-performance-tuner-install.sh" ||
            fail "CPU service installer identity check failed."
        bash -n "$TMP_DIR/flash-performance-tuner-install.sh" ||
            fail "CPU service installer Bash syntax check failed."
    fi

    if [[ -L "$APP_DIR" ]]; then
        fail "Refusing to install through a symbolic-link application directory: $APP_DIR"
    fi
    if [[ -e "$APP_DIR" && ! -d "$APP_DIR" ]]; then
        fail "Application path exists and is not a directory: $APP_DIR"
    fi
    if [[ -d "$APP_DIR" ]] && [[ "$(stat -c '%u' "$APP_DIR")" != "$EUID" ]]; then
        fail "Application directory is not owned by the current user: $APP_DIR"
    fi
    [[ ! -L "$DPI_APP_DIR" ]] || fail "Refusing a symbolic-link display DPI application directory: $DPI_APP_DIR"
    [[ ! -e "$DPI_APP_DIR" || -d "$DPI_APP_DIR" ]] || fail "Display DPI application path is not a directory: $DPI_APP_DIR"
    if [[ -d "$DPI_APP_DIR" ]] && [[ "$(stat -c '%u' "$DPI_APP_DIR")" != "$EUID" ]]; then
        fail "Display DPI application directory is not owned by the current user: $DPI_APP_DIR"
    fi
    [[ ! -L "$DPI_MODULE_PATH" ]] || fail "Display DPI controller is a symbolic link; preserving it: $DPI_MODULE_PATH"
    [[ ! -L "$DPI_MODULE_PATH.new" ]] || fail "Display DPI staging path is a symbolic link; preserving it: $DPI_MODULE_PATH.new"
    if [[ -e "$DPI_MODULE_PATH" ]] && [[ "$(stat -c '%u' "$DPI_MODULE_PATH")" != "$EUID" ]]; then
        fail "Display DPI controller is not owned by the current user: $DPI_MODULE_PATH"
    fi
    if [[ -e "$DPI_MODULE_PATH" || -L "$DPI_MODULE_PATH" ]] &&
       ! grep -Fq 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$DPI_MODULE_PATH" 2>/dev/null; then
        fail "A non-FLASH display DPI controller already exists at $DPI_MODULE_PATH; preserving it."
    fi

    install -d -m 0755 "$APP_DIR" "$BIN_DIR" "$DPI_APP_DIR"
    [[ ! -L "$DISPLAY_DPI_COMMAND_PATH" ]] || fail "Display DPI command is a symbolic link; preserving it: $DISPLAY_DPI_COMMAND_PATH"
    [[ ! -L "$DISPLAY_DPI_COMMAND_PATH.new" ]] || fail "Display DPI command staging path is a symbolic link; preserving it: $DISPLAY_DPI_COMMAND_PATH.new"
    if [[ -e "$DISPLAY_DPI_COMMAND_PATH" || -L "$DISPLAY_DPI_COMMAND_PATH" ]] &&
       ! grep -Fq "$DISPLAY_DPI_COMMAND_MARKER" "$DISPLAY_DPI_COMMAND_PATH" 2>/dev/null; then
        fail "A non-FLASH display DPI command already exists at $DISPLAY_DPI_COMMAND_PATH; preserving it."
    fi
    if (( ! NO_ANIMATED_WALLPAPER )) &&
       { [[ -e "$WALLPAPER_COMMAND_PATH" || -L "$WALLPAPER_COMMAND_PATH" ]] &&
         ! grep -Fq '# FLASH_KALI_ANIMATED_WALLPAPER_V1' "$WALLPAPER_COMMAND_PATH" 2>/dev/null; }; then
        fail "A non-FLASH wallpaper command already exists at $WALLPAPER_COMMAND_PATH; preserving it. Use --no-animated-wallpaper."
    fi
    if (( ! NO_ANIMATED_WALLPAPER )) && [[ -e "$APP_DIR/lowpaper" ]] &&
       ! grep -Fq '# FLASH_LOWPPAPER_VENDOR_V1' "$APP_DIR/lowpaper" 2>/dev/null; then
        fail "A non-FLASH renderer exists at $APP_DIR/lowpaper; preserving it."
    fi
    local file
    for file in flash-kali-system-tuner.py flash-kali-desktop-tuner.py flash-performance-tuner.py; do
        install -m 0644 "$TMP_DIR/$file" "$APP_DIR/$file.new"
        chmod 0755 "$APP_DIR/$file.new"
        mv -f -- "$APP_DIR/$file.new" "$APP_DIR/$file"
    done
    install -m 0755 "$TMP_DIR/flash-kali-display-dpi.py" "$DPI_MODULE_PATH.new"
    mv -f -- "$DPI_MODULE_PATH.new" "$DPI_MODULE_PATH"

    install -m 0755 "$TMP_DIR/flash-oled-dark-mode-kali.sh" "$APP_DIR/flash-oled-dark-mode-kali.sh.new"
    mv -f -- "$APP_DIR/flash-oled-dark-mode-kali.sh.new" "$APP_DIR/flash-oled-dark-mode-kali.sh"

    if (( ! NO_ANIMATED_WALLPAPER )); then
        install -d -m 0755 "$APP_DIR/third_party/lowpaper"
        install -m 0755 "$TMP_DIR/lowpaper" "$APP_DIR/lowpaper.new"
        mv -f -- "$APP_DIR/lowpaper.new" "$APP_DIR/lowpaper"
        install -m 0644 "$TMP_DIR/lowpaper-LICENSE" "$APP_DIR/third_party/lowpaper/LICENSE.new"
        mv -f -- "$APP_DIR/third_party/lowpaper/LICENSE.new" "$APP_DIR/third_party/lowpaper/LICENSE"
        install -m 0755 "$TMP_DIR/flash-kali-animated-wallpaper.sh" "$APP_DIR/flash-kali-animated-wallpaper.sh.new"
        mv -f -- "$APP_DIR/flash-kali-animated-wallpaper.sh.new" "$APP_DIR/flash-kali-animated-wallpaper.sh"
        install -m 0755 "$APP_DIR/flash-kali-animated-wallpaper.sh" "$WALLPAPER_COMMAND_PATH.new"
        mv -f -- "$WALLPAPER_COMMAND_PATH.new" "$WALLPAPER_COMMAND_PATH"
        log "Installed the pinned lowpaper renderer and FLASH animated wallpaper controller."
    fi

    if [[ -f "$TMP_DIR/flash-performance-tuner-install.sh" ]]; then
        install -m 0644 "$TMP_DIR/flash-performance-tuner-install.sh" "$APP_DIR/flash-performance-tuner-install.sh.new"
        mv -f -- "$APP_DIR/flash-performance-tuner-install.sh.new" "$APP_DIR/flash-performance-tuner-install.sh"
    fi
    install -m 0755 "$TMP_DIR/install-flash-os-hardware-tuner.sh" "$OS_HARDWARE_INSTALLER.new"
    mv -f -- "$OS_HARDWARE_INSTALLER.new" "$OS_HARDWARE_INSTALLER"

    printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexec python3 %q "$@"\n' \
        "$APP_DIR/flash-kali-system-tuner.py" > "$TMP_DIR/flash-kali-system-tuner"
    install -m 0755 "$TMP_DIR/flash-kali-system-tuner" "$COMMAND_PATH.new"
    mv -f -- "$COMMAND_PATH.new" "$COMMAND_PATH"

    printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexec python3 %q "$@"\n' \
        "$APP_DIR/flash-kali-desktop-tuner.py" > "$TMP_DIR/flash-kali-desktop-tuner"
    install -m 0755 "$TMP_DIR/flash-kali-desktop-tuner" "$DESKTOP_COMMAND_PATH.new"
    mv -f -- "$DESKTOP_COMMAND_PATH.new" "$DESKTOP_COMMAND_PATH"

    printf '#!/usr/bin/env bash\n%s\nset -Eeuo pipefail\nexec python3 %q "$@"\n' \
        "$DISPLAY_DPI_COMMAND_MARKER" "$DPI_MODULE_PATH" > "$TMP_DIR/flash-kali-display-dpi"
    install -m 0755 "$TMP_DIR/flash-kali-display-dpi" "$DISPLAY_DPI_COMMAND_PATH.new"
    mv -f -- "$DISPLAY_DPI_COMMAND_PATH.new" "$DISPLAY_DPI_COMMAND_PATH"

    log "Installed CLI: $COMMAND_PATH"
    log "Installed desktop CLI: $DESKTOP_COMMAND_PATH"
    log "Installed display DPI CLI: $DISPLAY_DPI_COMMAND_PATH"
    if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
        warn "$BIN_DIR is not currently in PATH. Run: export PATH=\"$BIN_DIR:\$PATH\""
    fi

    if (( NO_CPU_SERVICE )); then
        log "CPU service installation skipped by request. CPU tuner remains available from the CLI."
    elif service_unit_exists; then
        command -v systemctl >/dev/null 2>&1 || fail "systemctl is required to activate the existing CPU service."
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to activate the existing CPU service."
        sudo -v || fail "Administrator authorization is required to activate the CPU service."
        local existing_unit=""
        for candidate in "/etc/systemd/system/$SYSTEM_SERVICE" "/lib/systemd/system/$SYSTEM_SERVICE" "/usr/lib/systemd/system/$SYSTEM_SERVICE"; do
            if [[ -f "$candidate" ]]; then existing_unit="$candidate"; break; fi
        done
        if [[ -n "$existing_unit" ]] &&
           grep -Fqx 'Description=FLASH Adaptive CPU and Memory Performance Tuner' "$existing_unit" &&
           grep -Fq '/usr/local/lib/flash-performance-tuner/flash-performance-tuner.py daemon' "$existing_unit"; then
            log "Refreshing the existing FLASH CPU service and its installed engine..."
            sudo env FLASH_RAW_BASE="$RAW_BASE" bash "$APP_DIR/flash-performance-tuner-install.sh" ||
                fail "Could not refresh the existing FLASH CPU service."
            log "Existing FLASH CPU service refreshed and running."
        else
            sudo systemctl enable --now "$SYSTEM_SERVICE" || fail "Could not enable/start the existing CPU service."
            warn "Existing CPU unit is not a recognized FLASH unit; it was preserved and its engine was not overwritten."
        fi
    else
        command -v systemctl >/dev/null 2>&1 || fail "systemctl is required to install the automatic CPU service."
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to install the automatic CPU service."
        log "Installing and enabling the existing FLASH Adaptive Performance Tuner service..."
        sudo -v || fail "Administrator authorization is required for the CPU service."
        sudo env FLASH_RAW_BASE="$RAW_BASE" bash "$APP_DIR/flash-performance-tuner-install.sh" ||
            fail "CPU service installation failed. The user-level FLASH CLI remains installed."
        install -d -m 0700 "$STATE_DIR"
        printf 'installed-by=install-flash-kali-system-tuner.sh\n' > "$CPU_SERVICE_MARKER"
        chmod 0600 "$CPU_SERVICE_MARKER"
    fi

    log "Installing the root-owned full-OS hardware control plane..."
    FLASH_RAW_BASE="$RAW_BASE" bash "$OS_HARDWARE_INSTALLER" ||
        fail "Full-OS hardware tuner installation failed; existing FLASH tools were retained."

    install_dwm_dependencies
    install_animated_wallpaper_dependencies
    disable_animated_wallpaper_if_requested

    install_dwm_user_service

    log "The DWM user service monitors future/current DWM sessions and applies the FLASH Picom profile automatically."

    log "Applying the Fallen Angelcore Mono application appearance profile..."
    if bash "$APP_DIR/flash-oled-dark-mode-kali.sh" install --desktop auto --motion full; then
        log "OLED appearance profile is installed and applied; user-login auto-apply is enabled."
    else
        warn "The OLED appearance engine could not fully apply. Its CLI remains available when installed."
    fi

    log "Applying the detected Kali desktop profile automatically..."
    if "$DESKTOP_COMMAND_PATH" apply --desktop auto --motion full --vblank auto; then
        log "Automatic desktop tuning completed for the detected session."
    else
        warn "Installation completed, but automatic desktop tuning could not be fully applied. Run: flash-kali-desktop-tuner apply"
    fi
    log "Disabling automatic HiDPI scaling and enforcing a persistent 96-DPI desktop override..."
    if "$DISPLAY_DPI_COMMAND_PATH" install --dpi 96; then
        log "Persistent 96-DPI / 100% display override installed and applied."
    else
        warn "Display DPI override could not be fully applied. Run: flash-kali-display-dpi install --dpi 96"
    fi
    if (( ! NO_ANIMATED_WALLPAPER )) && [[ -x "$WALLPAPER_COMMAND_PATH" ]]; then
        "$WALLPAPER_COMMAND_PATH" start || warn "Animated wallpaper did not start; the static OLED wallpaper remains active."
    fi

    log "Installation completed."
    printf '\nCommands:\n'
    printf '  flash-kali-system-tuner status\n'
    printf '  flash-kali-desktop-tuner status\n'
    printf '  flash-kali-animated-wallpaper.sh status\n'
    printf '  flash-kali-animated-wallpaper.sh pause|resume|stop\n'
    printf '  flash-oled-dark-mode-kali.sh status\n'
    printf '  flash-kali-desktop-tuner apply\n'
    printf '  flash-kali-desktop-tuner restore\n'
    printf '  flash-kali-display-dpi status\n'
    printf '  flash-kali-display-dpi apply\n'
    printf '  flash-kali-display-dpi restore\n'
    printf '  flash-kali-system-tuner apply\n'
    printf '  flash-kali-system-tuner hardware status\n'
    printf '  flash-kali-system-tuner hardware plan --profile gaming\n'
    printf '  flash-kali-system-tuner hardware apply --profile gaming\n'
    printf '  flash-os-hardware-tuner status\n'
    printf '  flash-os-hardware-tuner plan --profile gaming\n'
    printf '  flash-os-hardware-tuner apply --profile gaming\n'
printf '  flash-kali-system-tuner autotune\n'
printf '  flash-kali-system-tuner windows11 status\n'
printf '  flash-kali-system-tuner windows11 plan --role game\n'
printf '  flash-kali-system-tuner windows11 run --role game -- steam\n'
printf '  flash-kali-system-tuner scheduler hardware\n'
printf '  flash-kali-system-tuner cpu-engine detect\n'
printf '  flash-kali-system-tuner mmcss status\n'
printf '  flash-kali-system-tuner runtime csrss sessions\n'
    printf '  flash-kali-system-tuner game inspect --pid 1234\n'
    printf '  flash-kali-system-tuner hardware restore\n'
    printf '  flash-kali-system-tuner dwm --backend auto --start\n'
    printf '  flash-kali-system-tuner restore --hardware\n'
    printf '  curl -fsSL %s/install-flash-kali-system-tuner.sh | bash -s -- --uninstall\n' "$RAW_BASE"
    printf '\n'
    "$COMMAND_PATH" status || warn "Installed, but the initial status report could not be completed."
}

uninstall_app() {
    [[ -d "$APP_DIR" && ! -L "$APP_DIR" ]] || {
        log "FLASH Kali System Tuner is not installed in $APP_DIR."
        return 0
    }
    disable_dwm_user_service
    if [[ -f "$OS_HARDWARE_INSTALLER" ]]; then
        FLASH_RAW_BASE="$RAW_BASE" bash "$OS_HARDWARE_INSTALLER" --uninstall ||
            fail "Full-OS hardware rollback/removal failed; preserving the remaining FLASH installation."
    fi
    if [[ -x "$DESKTOP_COMMAND_PATH" ]]; then
        "$DESKTOP_COMMAND_PATH" restore || warn "Some FLASH desktop settings could not be restored."
    elif [[ -x "$OLED_THEME_COMMAND_PATH" ]]; then
        "$OLED_THEME_COMMAND_PATH" restore || warn "Some FLASH OLED appearance settings could not be restored."
    fi
    if [[ -x "$DISPLAY_DPI_COMMAND_PATH" && ! -L "$DISPLAY_DPI_COMMAND_PATH" ]] &&
       grep -Fqx "$DISPLAY_DPI_COMMAND_MARKER" "$DISPLAY_DPI_COMMAND_PATH"; then
        "$DISPLAY_DPI_COMMAND_PATH" restore || warn "Some FLASH display DPI settings could not be restored."
    elif [[ -f "$DPI_MODULE_PATH" && ! -L "$DPI_MODULE_PATH" ]] &&
         grep -Fq 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$DPI_MODULE_PATH"; then
        python3 "$DPI_MODULE_PATH" restore || warn "Some FLASH display DPI settings could not be restored."
    fi
    if [[ -f "$DPI_MODULE_PATH" && ! -L "$DPI_MODULE_PATH" ]] && grep -Fq 'INSTALL_ID = "FLASH_KALI_DISPLAY_DPI_V1"' "$DPI_MODULE_PATH"; then
        rm -f -- "$DPI_MODULE_PATH"
    elif [[ -e "$DPI_MODULE_PATH" || -L "$DPI_MODULE_PATH" ]]; then
        warn "Unrecognized or symlinked display DPI controller was preserved: $DPI_MODULE_PATH"
    fi
    if [[ -f "$DISPLAY_DPI_COMMAND_PATH" && ! -L "$DISPLAY_DPI_COMMAND_PATH" ]] && grep -Fqx "$DISPLAY_DPI_COMMAND_MARKER" "$DISPLAY_DPI_COMMAND_PATH"; then
        rm -f -- "$DISPLAY_DPI_COMMAND_PATH"
    elif [[ -e "$DISPLAY_DPI_COMMAND_PATH" || -L "$DISPLAY_DPI_COMMAND_PATH" ]]; then
        warn "Unrecognized or symlinked display DPI command was preserved: $DISPLAY_DPI_COMMAND_PATH"
    fi
    if [[ -x "$COMMAND_PATH" ]]; then
        "$COMMAND_PATH" restore --hardware || fail "Could not restore the native hardware profile; keeping the FLASH CLI installed."
    fi

    if [[ -f "$CPU_SERVICE_MARKER" ]]; then
        if [[ -f "$APP_DIR/flash-performance-tuner-install.sh" ]]; then
            command -v sudo >/dev/null 2>&1 || fail "sudo is required to remove the CPU service installed by FLASH."
            sudo -v || fail "Administrator authorization is required to remove the CPU service."
            sudo bash "$APP_DIR/flash-performance-tuner-install.sh" --uninstall ||
                fail "CPU service uninstallation failed; user CLI was retained."
        else
            warn "CPU service ownership marker exists, but its installer is missing; service was not removed."
        fi
    else
        log "CPU service was not installed by this installer; leaving it untouched."
    fi

    rm -f -- \
        "$APP_DIR/flash-kali-system-tuner.py" \
        "$APP_DIR/flash-kali-desktop-tuner.py" \
        "$APP_DIR/flash-oled-dark-mode-kali.sh" \
        "$APP_DIR/flash-kali-animated-wallpaper.sh" \
        "$APP_DIR/lowpaper" \
        "$APP_DIR/third_party/lowpaper/LICENSE" \
        "$APP_DIR/flash-performance-tuner.py" \
        "$DESKTOP_COMMAND_PATH" \
        "$DESKTOP_COMMAND_PATH.new" \
        "$OLED_THEME_COMMAND_PATH" \
        "$OLED_THEME_COMMAND_PATH.new" \
        "$APP_DIR/flash-performance-tuner-install.sh" \
        "$OS_HARDWARE_INSTALLER" \
        "$OS_HARDWARE_INSTALLER.new" \
        "$COMMAND_PATH" \
        "$COMMAND_PATH.new"
    rmdir "$DPI_APP_DIR" 2>/dev/null || true
    rmdir "$APP_DIR/third_party/lowpaper" "$APP_DIR/third_party" 2>/dev/null || true
    rmdir "$APP_DIR" 2>/dev/null || warn "Kept $APP_DIR because it contains files not owned by this installer."
    rm -f -- "$CPU_SERVICE_MARKER"
    rmdir "$STATE_DIR" 2>/dev/null || true
    log "FLASH Kali System Tuner CLI removed."
}

main() {
    parse_args "$@"
    run_as_original_desktop_user "$@"
    require_user
    validate_raw_base
    if (( UNINSTALL )); then
        uninstall_app
        return 0
    fi
    install_app
}

main "$@"
