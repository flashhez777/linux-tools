#!/usr/bin/env bash
# FLASH_GEFORCE_NOW_KALI_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="${FLASH_GFN_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
RAW_BASE="${RAW_BASE%/}"
case "$RAW_BASE" in
    https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
    *) printf "[FLASH][ERROR] FLASH_GFN_RAW_BASE must use this repository over HTTPS.\n" >&2; exit 2 ;;
esac
RAW_REF="${RAW_BASE#https://raw.githubusercontent.com/flashhez777/linux-tools/}"
if [ -n "${FLASH_GFN_GAMEPAD_REF:-}" ] && [ "$FLASH_GFN_GAMEPAD_REF" != "$RAW_REF" ]; then
    printf "[FLASH][ERROR] FLASH_GFN_GAMEPAD_REF must exactly match the RAW_BASE revision.\\n" >&2
    exit 2
fi
FLASH_GFN_GAMEPAD_REF="$RAW_REF"
case "$FLASH_GFN_GAMEPAD_REF" in
    ""|/*|*/../*|../*|*/..|*[!A-Za-z0-9._/-]*) printf "[FLASH][ERROR] Invalid FLASH_GFN_GAMEPAD_REF.\n" >&2; exit 2 ;;
esac
export FLASH_GFN_RAW_BASE="$RAW_BASE" FLASH_GFN_GAMEPAD_REF
APP_ID="com.nvidia.geforcenow"
DATA_HOME="$HOME/.local/share"
if printenv XDG_DATA_HOME >/dev/null 2>&1; then DATA_HOME="$(printenv XDG_DATA_HOME)"; fi
APP_DIR="$DATA_HOME/flash-geforce-now-kali"
APP_FILE="$APP_DIR/flash-geforcenow-kali.py"
BRIDGE_INSTALLER_FILE="$APP_DIR/install-flash-geforce-now-controller-bridge.sh"
KERNEL_GAMEPAD_INSTALLER_FILE="$APP_DIR/install-flash-gfn-gamepad-kernel.sh"
NATIVE_INTEGRATION_FILE="$APP_DIR/flash_gfn_native_integration.py"
BRIDGE_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
HID_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller.service"
PROFILE_SERVICE="/etc/systemd/system/flash-gfn-input-profiles.service"
BRIDGE_SYSTEM_INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
HID_HELPER_SYSTEM_FILE="$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_hid_service.py"
SOURCE_REF_DIR="/etc/flash-geforce-now-kali"
SOURCE_REF_FILE="$SOURCE_REF_DIR/source-ref"
BIN_DIR="$HOME/.local/bin"
BIN_FILE="$BIN_DIR/flash-geforce-now-kali"
APPS_DIR="$DATA_HOME/applications"
MENU_FILE="$APPS_DIR/flash-geforce-now-kali.desktop"
DESKTOP_DIR="$HOME/Desktop"
DESKTOP_FILE="$DESKTOP_DIR/FLASH GeForce NOW.desktop"
NO_NATIVE=0
INSTALL_CONTROLLER_BRIDGE=1
UNINSTALL=0
REMOVE_NATIVE=0
INSTALL_UPSCALING=0
INSTALL_GAMEMODE=0
TEMP_DIR=""
MISSING=""
INSTALL_LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/flash-geforce-now-kali"
INSTALL_LOG_FILE="$INSTALL_LOG_DIR/installer.log"
FAILURE_PROMPTED=0

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
pause_on_failure() {
    # File-manager launched terminals commonly close as soon as the script
    # exits. Keep an interactive terminal open; never block non-TTY automation.
    if [ "${FLASH_INSTALL_NO_PAUSE:-0}" != "1" ] && [ -r /dev/tty ] && [ -w /dev/tty ]; then
        FAILURE_PROMPTED=1
        printf '[FLASH] Press Enter to close this error message.\n' > /dev/tty
        IFS= read -r _FLASH_INSTALL_ACK </dev/tty || true
    fi
}
fail() {
    printf '[FLASH][ERROR] %s\n' "$*" >&2
    pause_on_failure
    exit 1
}
cleanup() {
    local status=$?
    if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then rm -rf -- "$TEMP_DIR"; fi
    if [ "$status" -ne 0 ] && [ "$FAILURE_PROMPTED" -eq 0 ]; then
        printf '[FLASH][ERROR] Installer exited unexpectedly with status %s.\n' "$status" >&2
        pause_on_failure
    fi
    return "$status"
}
download_file() {
    local url="$1"
    local destination="$2"
    local max_time="$3"
    local description="$4"
    log "Downloading $description..."
    if ! curl --fail --location --show-error --progress-bar --retry 3 --retry-delay 2 \
        --connect-timeout 15 --max-time "$max_time" --proto '=https' --tlsv1.2 \
        "$url" -o "$destination"; then
        fail "Download failed for $description: $url"
    fi
    [ -s "$destination" ] || fail "Downloaded file is empty: $description"
}
add_missing() { if [ -z "$MISSING" ]; then MISSING="$1"; else MISSING="$MISSING $1"; fi; }
trap cleanup EXIT

usage() {
cat <<'HELP'
FLASH // GeForce NOW for Kali Linux

Install as your normal desktop user (not with sudo):
  curl -fL --retry 3 --progress-bar https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh | bash

Options:
  --no-native       Install FLASH only; skip NVIDIA's native Flatpak.
  --no-controller-bridge  Skip the FLASH unified UHID gamepad bridge.
  --with-upscaling  Install optional Gamescope for explicitly requested FSR/NIS launches.
  --with-gamemode   Install optional Feral GameMode scheduling integration.
  --uninstall       Remove the FLASH app, kernel gamepad driver, legacy controller service, command and shortcuts.
  --remove-native   With --uninstall, also remove NVIDIA's user Flatpak and app data.
  --help            Show help.

The installer creates a desktop shortcut, installs the unified FLASH UHID controller
service with evdev/joydev support by default, and installs NVIDIA's native Flatpak
using NVIDIA's official Flatpak remote. The USB/HID manager identifies connected
controllers and loads only allowlisted kernel drivers. Chromium is launched with
--enable-gamepad, and FLASH's virtual gamepad udev rule marks its nodes as
ID_INPUT_JOYSTICK=1 with seat access. Download progress is streamed to the console.
If the native app is present,
its own desktop-menu entry is routed through FLASH's reversible network tuning
and direct native-client launch. Gamescope FSR/NIS is opt-in, not part of the
default path. The original NVIDIA export is preserved; uninstall restores any
prior user override. Native installation is verified after Flatpak reports success.
The UHID service exclusively grabs each supported physical gamepad and publishes a
virtual Xbox-compatible HID device through Linux HID, evdev and joydev. A legacy DKMS
module from an earlier installation is removed before the unified service is enabled.
Use --no-controller-bridge to skip it.
The installer does not spoof location, rewrite DNS, or change routes.
HELP
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --no-native) NO_NATIVE=1 ;;
        --no-controller-bridge) INSTALL_CONTROLLER_BRIDGE=0 ;;
        --with-upscaling) INSTALL_UPSCALING=1 ;;
        --with-gamemode) INSTALL_GAMEMODE=1 ;;
        --uninstall) UNINSTALL=1 ;;
        --remove-native) REMOVE_NATIVE=1 ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
    shift
done
if [ "$UNINSTALL" -eq 0 ] && [ "$REMOVE_NATIVE" -eq 1 ]; then fail "--remove-native requires --uninstall."; fi
if [ "$UNINSTALL" -eq 1 ] && [ "$NO_NATIVE" -eq 1 ]; then fail "--no-native cannot be combined with --uninstall."; fi
[ "$(id -u)" -ne 0 ] || fail "Run as your normal desktop user, not with sudo."
[ -r /etc/os-release ] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "$ID $ID_LIKE" in
    *kali*|*debian*|*ubuntu*) ;;
    *) fail "Kali or a Debian-family distribution is required. Detected: $PRETTY_NAME" ;;
esac
for cmd in curl install mktemp tee; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."; done

# Persist the complete installer transcript with restrictive permissions.
[ ! -L "$INSTALL_LOG_DIR" ] || fail "Installer log directory is a symbolic link; refusing to write through it."
install -d -m 0700 -- "$INSTALL_LOG_DIR" || fail "Could not create installer log directory: $INSTALL_LOG_DIR"
[ ! -L "$INSTALL_LOG_FILE" ] || fail "Installer log is a symbolic link; refusing to write through it."
touch "$INSTALL_LOG_FILE" || fail "Could not create installer log: $INSTALL_LOG_FILE"
chmod 0600 "$INSTALL_LOG_FILE" || fail "Could not restrict installer log permissions."
exec > >(tee -a "$INSTALL_LOG_FILE") 2>&1
log "Installer log: $INSTALL_LOG_FILE"

if [ "$UNINSTALL" -eq 1 ]; then
    [ ! -L "$APP_DIR" ] || fail "Application directory is a symbolic link; refusing removal."
    [ ! -L "$BIN_FILE" ] || fail "Launcher is a symbolic link; refusing removal."
    [ ! -L "$NATIVE_INTEGRATION_FILE" ] || fail "Native integration helper is a symbolic link; refusing removal."
    [ ! -L "$KERNEL_GAMEPAD_INSTALLER_FILE" ] || fail "Kernel gamepad installer is a symbolic link; refusing removal."
    [ ! -L "$MENU_FILE" ] || fail "Application entry is a symbolic link; refusing removal."
    [ ! -L "$DESKTOP_FILE" ] || fail "Desktop shortcut is a symbolic link; refusing removal."
    if [ -f "$MENU_FILE" ] && grep -Fq 'X-FLASH-GFN-Managed=true' "$MENU_FILE"; then rm -f -- "$MENU_FILE"; fi
    if [ -f "$DESKTOP_FILE" ] && grep -Fq 'X-FLASH-GFN-Managed=true' "$DESKTOP_FILE"; then rm -f -- "$DESKTOP_FILE"; fi
    if [ -f "$NATIVE_INTEGRATION_FILE" ] && grep -Fq '# FLASH_GFN_NATIVE_INTEGRATION_V1' "$NATIVE_INTEGRATION_FILE"; then
        command -v python3 >/dev/null 2>&1 || fail "python3 is required to restore the NVIDIA menu entry safely."
        log "Restoring the original NVIDIA GeForce NOW application-menu entry."
        python3 "$NATIVE_INTEGRATION_FILE" --remove || fail "Native GeForce NOW menu restoration failed; refusing to remove the FLASH application files."
    fi
    if [ -e "$HID_SERVICE_FILE" ] || [ -f "$HID_HELPER_SYSTEM_FILE" ] || [ -d /sys/module/flash_gfn_input ] || [ -e "$PROFILE_SERVICE" ] || [ -f "$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_input_profiles.py" ] || [ -f "$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_controller_bridge.py" ] || [ -e "$BRIDGE_SERVICE_FILE" ]; then
        if [ -f "$BRIDGE_INSTALLER_FILE" ] && grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1' "$BRIDGE_INSTALLER_FILE"; then
            log "Removing the FLASH unified UHID controller service and releasing physical input ownership."
            bash "$BRIDGE_INSTALLER_FILE" --uninstall || fail "Could not safely remove the FLASH controller service; application files were retained."
        else
            fail "FLASH controller service files exist but the bundled uninstaller is missing; refusing to remove services or kernel registrations blindly."
        fi
    fi
    if [ -f "$KERNEL_GAMEPAD_INSTALLER_FILE" ] && grep -Fq '# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1' "$KERNEL_GAMEPAD_INSTALLER_FILE"; then
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to remove a legacy FLASH DKMS gamepad installation safely."
        sudo env FLASH_GFN_GAMEPAD_REF="$FLASH_GFN_GAMEPAD_REF" FLASH_GFN_RAW_BASE="$RAW_BASE" bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall || fail "Legacy DKMS gamepad cleanup failed; application files were retained."
    fi
    if [ -f "$APP_FILE" ] && grep -Fq '# FLASH_GEFORCE_NOW_KALI_V1' "$APP_FILE"; then rm -rf -- "$APP_DIR"; fi
    if [ -f "$BIN_FILE" ] && grep -Fq 'flash-geforcenow-kali.py' "$BIN_FILE"; then rm -f -- "$BIN_FILE"; fi
    if [ "$REMOVE_NATIVE" -eq 1 ] && command -v flatpak >/dev/null 2>&1 && flatpak info --user "$APP_ID" >/dev/null 2>&1; then
        flatpak uninstall --user --noninteractive --assumeyes --delete-data "$APP_ID" || warn "Could not remove the NVIDIA Flatpak."
    else
        log "NVIDIA's Flatpak was left installed."
    fi
    log "FLASH GeForce NOW removed."
    exit 0
fi

command -v python3 >/dev/null 2>&1 || add_missing python3
python3 -c 'import tkinter' >/dev/null 2>&1 || add_missing python3-tk
command -v ip >/dev/null 2>&1 || add_missing iproute2
command -v ping >/dev/null 2>&1 || add_missing iputils-ping
command -v lspci >/dev/null 2>&1 || add_missing pciutils
command -v iw >/dev/null 2>&1 || add_missing iw
if ! command -v chromium >/dev/null 2>&1 && ! command -v chromium-browser >/dev/null 2>&1 && ! command -v google-chrome-stable >/dev/null 2>&1 && ! command -v google-chrome >/dev/null 2>&1; then add_missing chromium; fi
command -v xdg-user-dir >/dev/null 2>&1 || add_missing xdg-user-dirs
command -v xdg-open >/dev/null 2>&1 || add_missing xdg-utils
if [ "$NO_NATIVE" -eq 0 ]; then command -v flatpak >/dev/null 2>&1 || add_missing flatpak; fi
# Optional host integrations are never installed as a side effect of the base
# GeForce NOW installer. In particular, Gamescope can conflict with some display
# drivers/compositors, so it is only installed after an explicit --with-upscaling.
if [ "$INSTALL_GAMEMODE" -eq 1 ] && ! command -v gamemoderun >/dev/null 2>&1; then
    if command -v apt-cache >/dev/null 2>&1 && apt-cache show gamemode >/dev/null 2>&1; then
        add_missing gamemode
        log "Feral GameMode requested; adding optional scheduling integration."
    else
        warn "Feral GameMode was requested but is unavailable in the configured APT repositories."
    fi
fi

if [ "$INSTALL_UPSCALING" -eq 1 ] && ! command -v gamescope >/dev/null 2>&1; then
    if command -v apt-cache >/dev/null 2>&1 && apt-cache show gamescope >/dev/null 2>&1; then
        add_missing gamescope
        log "Gamescope explicitly requested; adding optional FSR/NIS upscaling support."
    else
        warn "Gamescope was requested but is unavailable in the configured APT repositories; direct native launch remains enabled."
    fi
fi
if [ -n "$MISSING" ]; then
    command -v sudo >/dev/null 2>&1 || fail "Missing packages and sudo is unavailable: $MISSING"
    log "Installing missing Kali packages: $MISSING"
    sudo -v || fail "Administrator authorization was not granted."
    sudo env DEBIAN_FRONTEND=noninteractive apt-get update || fail "APT update failed."
    # MISSING is composed only of fixed Debian package names above.
    # shellcheck disable=SC2086
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $MISSING || fail "Dependency installation failed."
fi

TEMP_DIR="$(mktemp -d)" || fail "Could not create a temporary download directory."
DOWNLOADED="$TEMP_DIR/flash-geforcenow-kali.py"
BRIDGE_INSTALLER_DOWNLOADED="$TEMP_DIR/install-flash-geforce-now-controller-bridge.sh"
KERNEL_GAMEPAD_INSTALLER_DOWNLOADED="$TEMP_DIR/install-flash-gfn-gamepad-kernel.sh"
NATIVE_INTEGRATION_DOWNLOADED="$TEMP_DIR/flash_gfn_native_integration.py"
download_file "$RAW_BASE/flash-geforcenow-kali.py" "$DOWNLOADED" 180 "FLASH GeForce NOW application"
download_file "$RAW_BASE/install-flash-geforce-now-controller-bridge.sh" "$BRIDGE_INSTALLER_DOWNLOADED" 120 "FLASH unified UHID controller installer"
download_file "$RAW_BASE/install-flash-gfn-gamepad-kernel.sh" "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" 180 "FLASH kernel gamepad DKMS installer"
download_file "$RAW_BASE/flash_gfn_native_integration.py" "$NATIVE_INTEGRATION_DOWNLOADED" 120 "NVIDIA desktop integration helper"
[ -s "$DOWNLOADED" ] || fail "Downloaded Python app is empty."
[ -s "$BRIDGE_INSTALLER_DOWNLOADED" ] || fail "Downloaded legacy controller bridge installer is empty."
[ -s "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" ] || fail "Downloaded kernel gamepad DKMS installer is empty."
[ -s "$NATIVE_INTEGRATION_DOWNLOADED" ] || fail "Downloaded native GeForce NOW integration helper is empty."
grep -Fq '# FLASH_GEFORCE_NOW_KALI_V1' "$DOWNLOADED" || fail "Application identity marker missing."
grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1' "$BRIDGE_INSTALLER_DOWNLOADED" || fail "Legacy controller bridge installer identity marker missing."
grep -Fq '# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1' "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" || fail "Kernel gamepad installer identity marker missing."
grep -Fq '# FLASH_GFN_NATIVE_INTEGRATION_V1' "$NATIVE_INTEGRATION_DOWNLOADED" || fail "Native integration helper identity marker missing."
python3 -m py_compile "$DOWNLOADED" "$NATIVE_INTEGRATION_DOWNLOADED" || fail "Python syntax validation failed."
bash -n "$BRIDGE_INSTALLER_DOWNLOADED" || fail "Legacy controller bridge installer syntax validation failed."
bash -n "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" || fail "Kernel gamepad installer syntax validation failed."
install -d -m 0755 "$APP_DIR" "$BIN_DIR" "$APPS_DIR"
install -m 0755 "$DOWNLOADED" "$APP_FILE"
install -m 0644 "$NATIVE_INTEGRATION_DOWNLOADED" "$NATIVE_INTEGRATION_FILE"
install -m 0755 "$BRIDGE_INSTALLER_DOWNLOADED" "$BRIDGE_INSTALLER_FILE"
install -m 0755 "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" "$KERNEL_GAMEPAD_INSTALLER_FILE"
printf '#!/usr/bin/env bash\nexec /usr/bin/python3 "%s" "$@"\n' "$APP_FILE" > "$BIN_FILE"
chmod 0755 "$BIN_FILE"

if command -v xdg-user-dir >/dev/null 2>&1; then
    FOUND_DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
    [ -z "$FOUND_DESKTOP" ] || DESKTOP_DIR="$FOUND_DESKTOP"
fi
mkdir -p -- "$DESKTOP_DIR"
cat > "$MENU_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=FLASH GeForce NOW
Comment=Official NVIDIA GeForce NOW client, controller diagnostics and network checks
Exec="$BIN_FILE" --browser
TryExec=$BIN_FILE
Icon=applications-games
Terminal=false
Categories=Game;Network;
StartupNotify=true
X-FLASH-GFN-Managed=true
EOF
install -m 0755 "$MENU_FILE" "$DESKTOP_FILE"
chmod 0755 "$MENU_FILE" "$DESKTOP_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true; fi
log "Created application menu entry: $MENU_FILE"
log "Created desktop shortcut: $DESKTOP_FILE"
log "Desktop shortcut launches the dedicated FLASH Chromium app profile, not the system default browser."

if [ "$INSTALL_CONTROLLER_BRIDGE" -eq 1 ]; then
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to configure the FLASH kernel HID controller service."

    log "Removing the legacy FLASH DKMS gamepad module before activating the unified UHID controller path."
    sudo env FLASH_GFN_GAMEPAD_REF="$FLASH_GFN_GAMEPAD_REF" FLASH_GFN_RAW_BASE="$RAW_BASE" \
        bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall \
        || fail "Legacy DKMS gamepad cleanup failed; refusing to run two competing virtual-controller implementations."

    log "Installing the unified FLASH UHID gamepad service with evdev/joydev support for Chromium."
    FLASH_GFN_INPUT_RAW_BASE="$RAW_BASE" FLASH_GFN_RAW_BASE="$RAW_BASE" \
        bash "$BRIDGE_INSTALLER_FILE" \
        || fail "Unified UHID controller installation failed. Inspect journalctl -u flash-geforce-now-controller.service and journalctl -u flash-hid-kernel-manager.service."

    systemctl is-active --quiet flash-geforce-now-controller.service \
        || fail "Unified FLASH UHID controller service is not active."
    systemctl is-active --quiet flash-hid-kernel-manager.service \
        || fail "FLASH USB/HID kernel manager is not active."
    grep -Fq 'evdev' /proc/bus/input/handlers \
        || fail "Linux evdev handler is missing; Chromium cannot enumerate the controller event node."
    grep -Fq 'joydev' /proc/bus/input/handlers \
        || fail "Linux joydev handler is missing; Chromium's Linux Gamepad API joystick path is unavailable."

    sudo install -d -o root -g root -m 0755 "$SOURCE_REF_DIR"
    printf '%s\\n' "$RAW_REF" | sudo tee "$SOURCE_REF_FILE" >/dev/null
    sudo chown root:root "$SOURCE_REF_FILE"
    sudo chmod 0644 "$SOURCE_REF_FILE"
    log "Unified FLASH UHID controller, evdev, joydev and pinned source reference are installed."
else
    log "Skipped the unified FLASH UHID gamepad bridge because --no-controller-bridge was selected."

fi
if [ "$NO_NATIVE" -eq 0 ]; then
    log "Installing NVIDIA's official GeForce NOW Flatpak. Download progress will remain visible in this console."
    if ! python3 "$APP_FILE" --install-native; then
        fail "NVIDIA's native GeForce NOW installation failed. The error above is the actual Flatpak failure; rerun after fixing the reported network/remote/dependency issue."
    fi
    flatpak info --user "$APP_ID" >/dev/null 2>&1 || fail "NVIDIA's native GeForce NOW Flatpak is not installed for this user after the install command."
    log "NVIDIA's official GeForce NOW Flatpak installation and read-back verification completed."
else
    log "Skipped NVIDIA's Flatpak because --no-native was selected."
fi

if [ "$NO_NATIVE" -eq 0 ] && command -v flatpak >/dev/null 2>&1 && flatpak info "$APP_ID" >/dev/null 2>&1; then
    log "Integrating NVIDIA's own GeForce NOW menu entry with automatic FLASH network tuning and direct native launch."
    if NATIVE_MENU_OUTPUT="$(python3 "$NATIVE_INTEGRATION_FILE" --install --launcher "$BIN_FILE" 2>&1)"; then
        printf '%s\n' "$NATIVE_MENU_OUTPUT"
    else
        printf '%s\n' "$NATIVE_MENU_OUTPUT" >&2
        warn "The native GeForce NOW app-menu entry was left unchanged; inspect the reported integration error."
    fi
fi


log "Installation complete. The FLASH unified UHID service exposes one normalized virtual HID controller per physical pad; Steam is not required."
log "NVIDIA lists Ubuntu 24.04 LTS, not Kali, in its current Linux OS requirements; Kali support is best-effort."
log "Run: $BIN_FILE"
