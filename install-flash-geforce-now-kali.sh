#!/usr/bin/env bash
# FLASH_GEFORCE_NOW_KALI_INSTALLER_V1
set -Eeuo pipefail

RAW_BASE="https://raw.githubusercontent.com/flashhez777/linux-tools/main"
APP_ID="com.nvidia.geforcenow"
DATA_HOME="$HOME/.local/share"
if printenv XDG_DATA_HOME >/dev/null 2>&1; then DATA_HOME="$(printenv XDG_DATA_HOME)"; fi
APP_DIR="$DATA_HOME/flash-geforce-now-kali"
APP_FILE="$APP_DIR/flash-geforcenow-kali.py"
BRIDGE_INSTALLER_FILE="$APP_DIR/install-flash-geforce-now-controller-bridge.sh"
KERNEL_GAMEPAD_INSTALLER_FILE="$APP_DIR/install-flash-gfn-gamepad-kernel.sh"
NATIVE_INTEGRATION_FILE="$APP_DIR/flash_gfn_native_integration.py"
BRIDGE_SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
BRIDGE_SYSTEM_INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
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
TEMP_DIR=""
MISSING=""

log() { printf '[FLASH][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then rm -rf -- "$TEMP_DIR"; fi; }
add_missing() { if [ -z "$MISSING" ]; then MISSING="$1"; else MISSING="$MISSING $1"; fi; }
trap cleanup EXIT

usage() {
cat <<'HELP'
FLASH // GeForce NOW for Kali Linux

Install as your normal desktop user (not with sudo):
  curl -fsSL --retry 3 https://raw.githubusercontent.com/flashhez777/linux-tools/main/install-flash-geforce-now-kali.sh | bash

Options:
  --no-native       Install FLASH only; skip NVIDIA's native Flatpak.
  --no-controller-bridge  Skip automatic kernel gamepad driver/DKMS installation.
  --uninstall       Remove the FLASH app, kernel gamepad DKMS module, legacy controller service, command and shortcuts.
  --remove-native   With --uninstall, also remove NVIDIA's user Flatpak and app data.
  --help            Show help.

The installer creates a desktop shortcut, installs the FLASH kernel gamepad
driver through DKMS by default, and installs NVIDIA's native Flatpak only when its
published Freedesktop runtime is still supported. If the native app is present,
its own desktop-menu entry is routed through FLASH's reversible network tuning
and Gamescope FSR pipeline. The original NVIDIA export is preserved; uninstall
restores any prior user override. EOL runtimes are skipped.
The kernel input driver normalizes each supported physical gamepad into a
browser-facing Xbox-compatible device and grabs the source input by default.
Use --no-controller-bridge to skip DKMS driver installation.
The installer does not spoof location, rewrite DNS, or change routes.
HELP
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --no-native) NO_NATIVE=1 ;;
        --no-controller-bridge) INSTALL_CONTROLLER_BRIDGE=0 ;;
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
for cmd in curl install mktemp; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."; done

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
    if [ -f "$KERNEL_GAMEPAD_INSTALLER_FILE" ] && grep -Fq '# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1' "$KERNEL_GAMEPAD_INSTALLER_FILE"; then
        command -v sudo >/dev/null 2>&1 || fail "sudo is required to remove the FLASH kernel gamepad driver safely."
        log "Removing the FLASH kernel gamepad driver and its DKMS registration."
        sudo bash "$KERNEL_GAMEPAD_INSTALLER_FILE" --uninstall || fail "Kernel gamepad driver removal failed; refusing to delete the installer and source files."
    fi
    if [ -e "$BRIDGE_SERVICE_FILE" ] || [ -e "$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_controller_bridge.py" ]; then
        if [ -f "$BRIDGE_INSTALLER_FILE" ] && grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1' "$BRIDGE_INSTALLER_FILE"; then
            log "Removing the legacy FLASH userspace controller bridge service."
            bash "$BRIDGE_INSTALLER_FILE" --uninstall || fail "Legacy controller bridge cleanup failed; refusing to remove its bundled uninstaller."
        else
            warn "Legacy controller bridge service exists but its bundled uninstaller is missing; remove it using the standalone bridge installer."
        fi
    fi
    if [ -f "$APP_FILE" ] && grep -Fq '# FLASH_GEFORCE_NOW_KALI_V1' "$APP_FILE"; then rm -rf -- "$APP_DIR"; fi
    if [ -f "$BIN_FILE" ] && grep -Fq 'flash-geforcenow-kali.py' "$BIN_FILE"; then rm -f -- "$BIN_FILE"; fi
    if [ "$REMOVE_NATIVE" -eq 1 ] && command -v flatpak >/dev/null 2>&1 && flatpak info "$APP_ID" >/dev/null 2>&1; then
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
# Gamescope is an optional low-latency compositor upscaling path (FSR/NIS).
# Install it only when the configured Debian/Kali repositories publish the package.
if ! command -v gamescope >/dev/null 2>&1; then
    if command -v apt-cache >/dev/null 2>&1 && apt-cache show gamescope >/dev/null 2>&1; then
        add_missing gamescope
        log "Gamescope is available; adding the optional FSR/NIS upscaling runtime."
    else
        warn "Gamescope is not available in the configured APT repositories; direct GeForce NOW launch remains available."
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

TEMP_DIR="$(mktemp -d)"
DOWNLOADED="$TEMP_DIR/flash-geforcenow-kali.py"
BRIDGE_INSTALLER_DOWNLOADED="$TEMP_DIR/install-flash-geforce-now-controller-bridge.sh"
NATIVE_INTEGRATION_DOWNLOADED="$TEMP_DIR/flash_gfn_native_integration.py"
KERNEL_GAMEPAD_INSTALLER_DOWNLOADED="$TEMP_DIR/install-flash-gfn-gamepad-kernel.sh"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$RAW_BASE/flash-geforcenow-kali.py" -o "$DOWNLOADED"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 --proto '=https' --tlsv1.2 "$RAW_BASE/install-flash-geforce-now-controller-bridge.sh" -o "$BRIDGE_INSTALLER_DOWNLOADED"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 120 --proto '=https' --tlsv1.2 "$RAW_BASE/flash_gfn_native_integration.py" -o "$NATIVE_INTEGRATION_DOWNLOADED"
curl --fail --location --silent --show-error --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 "$RAW_BASE/install-flash-gfn-gamepad-kernel.sh" -o "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED"
[ -s "$DOWNLOADED" ] || fail "Downloaded Python app is empty."
[ -s "$BRIDGE_INSTALLER_DOWNLOADED" ] || fail "Downloaded optional controller bridge installer is empty."
[ -s "$NATIVE_INTEGRATION_DOWNLOADED" ] || fail "Downloaded native GeForce NOW integration helper is empty."
[ -s "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" ] || fail "Downloaded FLASH kernel gamepad installer is empty."
grep -Fq '# FLASH_GEFORCE_NOW_KALI_V1' "$DOWNLOADED" || fail "Application identity marker missing."
grep -Fq '# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1' "$BRIDGE_INSTALLER_DOWNLOADED" || fail "Controller bridge installer identity marker missing."
grep -Fq '# FLASH_GFN_NATIVE_INTEGRATION_V1' "$NATIVE_INTEGRATION_DOWNLOADED" || fail "Native integration helper identity marker missing."
grep -Fq '# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1' "$KERNEL_GAMEPAD_INSTALLER_DOWNLOADED" || fail "Kernel gamepad installer identity marker missing."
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
    command -v sudo >/dev/null 2>&1 || fail "sudo is required to install the FLASH kernel gamepad driver."
    sudo -v || fail "Administrator authorization was not granted for the kernel gamepad driver."
    if systemctl is-active --quiet flash-geforce-now-controller-bridge.service 2>/dev/null \
       || systemctl is-enabled --quiet flash-geforce-now-controller-bridge.service 2>/dev/null \
       || [ -e "$BRIDGE_SERVICE_FILE" ] \
       || [ -e "$BRIDGE_SYSTEM_INSTALL_DIR/flash_gfn_controller_bridge.py" ]; then
        log "Stopping the legacy userspace controller bridge before enabling the kernel input driver."
        bash "$BRIDGE_INSTALLER_FILE" --uninstall || fail "Legacy controller bridge could not be removed; refusing to run two competing input owners."
    fi
    log "Installing the FLASH kernel gamepad driver with DKMS for the running kernel."
    sudo bash "$KERNEL_GAMEPAD_INSTALLER_FILE" || fail "Kernel gamepad driver installation failed. Check matching kernel headers, DKMS build logs and Secure Boot signing."
    grep -q '^flash_gfn_gamepad ' /proc/modules || fail "Kernel gamepad driver installer returned, but flash_gfn_gamepad is not loaded."
    log "FLASH kernel gamepad driver is installed and loaded."
else
    log "Skipped kernel gamepad driver installation because --no-controller-bridge was selected."
fi

if [ "$NO_NATIVE" -eq 0 ]; then
    log "Inspecting NVIDIA's published Flatpak runtime requirement before installing the native client."
    if NATIVE_INSTALL_OUTPUT="$(python3 "$APP_FILE" --install-native 2>&1)"; then
        printf '%s\n' "$NATIVE_INSTALL_OUTPUT"
        if [[ "$NATIVE_INSTALL_OUTPUT" == *"Native NVIDIA Flatpak skipped:"* ]]; then
            warn "NVIDIA's native client was not installed or updated because its declared runtime is end-of-life; the FLASH browser and kernel gamepad driver remain available."
        else
            log "NVIDIA's official GeForce NOW Flatpak installation completed."
        fi
    else
        printf '%s\n' "$NATIVE_INSTALL_OUTPUT" >&2
        warn "NVIDIA's native Flatpak could not be installed; the FLASH browser remains available."
    fi
else
    log "Skipped NVIDIA's Flatpak because --no-native was selected."
fi

if [ "$NO_NATIVE" -eq 0 ] && command -v flatpak >/dev/null 2>&1 && flatpak info "$APP_ID" >/dev/null 2>&1; then
    log "Integrating NVIDIA's own GeForce NOW menu entry with automatic FLASH network tuning and Gamescope FSR."
    if NATIVE_MENU_OUTPUT="$(python3 "$NATIVE_INTEGRATION_FILE" --install --launcher "$BIN_FILE" 2>&1)"; then
        printf '%s\n' "$NATIVE_MENU_OUTPUT"
    else
        printf '%s\n' "$NATIVE_MENU_OUTPUT" >&2
        warn "The native GeForce NOW app-menu entry was left unchanged; inspect the reported integration error."
    fi
fi

log "Installation complete. The FLASH kernel gamepad driver normalizes Xbox/PlayStation input for Chromium; Steam is not required."
log "NVIDIA lists Ubuntu 24.04 LTS, not Kali, in its current Linux OS requirements; Kali support is best-effort."
log "Run: $BIN_FILE"
