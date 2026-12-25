#!/usr/bin/env bash
# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1
# Installs the FLASH kernel-resident controller mapper through DKMS.
set -Eeuo pipefail

RAW_BASE="${FLASH_GFN_INPUT_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}"
DRIVER_VERSION="1.0.0"
DRIVER_NAME="flash-gfn-input"
DRIVER_SOURCE="/usr/src/${DRIVER_NAME}-${DRIVER_VERSION}"
MODULE_NAME="flash_gfn_input"
INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
PROFILE_HELPER="$INSTALL_DIR/flash_gfn_input_profiles.py"
PROFILE_CONFIG_DIR="/etc/flash-geforce-now-controller-bridge"
PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"
PROFILE_SERVICE="/etc/systemd/system/flash-gfn-input-profiles.service"
UDEV_RULE="/etc/udev/rules.d/72-flash-gfn-input.rules"
MODULES_LOAD_FILE="/etc/modules-load.d/flash-gfn-input.conf"
LEGACY_SERVICE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
UNINSTALL=0
STATUS=0
LIST=0
TMP_DIR=""

log() { printf '[FLASH][KERNEL-INPUT][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][KERNEL-INPUT][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][KERNEL-INPUT][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then rm -rf -- "$TMP_DIR"; fi; }
trap cleanup EXIT

case "${1:-}" in
    "") ;;
    --uninstall) UNINSTALL=1 ;;
    --status) STATUS=1 ;;
    --list) LIST=1 ;;
    --help|-h)
        cat <<'HELP'
Install the FLASH kernel-side Steam Input-style controller mapper on Kali/Debian.

Install or upgrade:
  bash install-flash-geforce-now-controller-bridge.sh

Inspect kernel-mapped controllers:
  bash install-flash-geforce-now-controller-bridge.sh --list
  bash install-flash-geforce-now-controller-bridge.sh --status

Remove the kernel module (saved profiles are preserved):
  bash install-flash-geforce-now-controller-bridge.sh --uninstall

The module detects Xbox 360/xpad, DualShock 4 and DualSense devices, grabs
supported physical gamepads, and exposes a canonical virtual Xbox 360-compatible
input device. Mapping is performed in the kernel input event path. No Steam
client, evdev Python grabber, uinput module or Steam shortcut is required.
HELP
        exit 0 ;;
    *) fail "Unknown option: $1" ;;
esac

for cmd in sudo curl apt-get systemctl udevadm; do
    command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."
done
sudo -v || fail "Administrator authorization was not granted."

if [ "$STATUS" -eq 1 ]; then
    printf 'Kernel module: '
    if grep -q "^${MODULE_NAME} " /proc/modules 2>/dev/null; then
        printf 'loaded\n'
    else
        printf 'not loaded\n'
    fi
    printf 'DKMS: '
    if command -v dkms >/dev/null 2>&1; then
        dkms status -m "$DRIVER_NAME" -v "$DRIVER_VERSION" 2>/dev/null || true
    else
        printf 'not installed\n'
    fi
    printf 'Profile service: '
    systemctl is-active flash-gfn-input-profiles.service 2>/dev/null || true
    printf 'FLASH input handler: '
    if grep -Fq 'flash-gfn-input' /proc/bus/input/handlers 2>/dev/null; then
        printf 'registered\n'
    else
        printf 'not registered\n'
    fi
    printf 'Chromium joydev interface: '
    if grep -Fq 'joydev' /proc/bus/input/handlers 2>/dev/null; then
        printf 'registered\n'
    else
        printf 'not registered\n'
    fi
    printf 'Joystick nodes: '
    find /dev/input -maxdepth 1 -type c -name 'js*' -printf '%f ' 2>/dev/null || true
    printf '\\n'
    printf 'Configured profiles: %s\n' "$PROFILE_CONFIG_FILE"
    exit 0
fi

if [ "$LIST" -eq 1 ]; then
    [ -x "$PROFILE_HELPER" ] || fail "The profile helper is missing. Run the installer first."
    exec /usr/bin/python3 "$PROFILE_HELPER" --list
fi

if [ "$UNINSTALL" -eq 1 ]; then
    sudo systemctl disable --now flash-gfn-input-profiles.service >/dev/null 2>&1 || true
    sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    if grep -q "^${MODULE_NAME} " /proc/modules 2>/dev/null; then
        sudo modprobe -r "$MODULE_NAME" || fail "The kernel input module is busy; disconnect controller applications and retry."
    fi
    if command -v dkms >/dev/null 2>&1; then
        sudo dkms remove -m "$DRIVER_NAME" -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
    fi
    sudo rm -f -- "$MODULES_LOAD_FILE" "$UDEV_RULE" "$PROFILE_SERVICE" "$LEGACY_SERVICE"
    sudo rm -rf -- "$DRIVER_SOURCE"
    sudo rm -f -- "$PROFILE_HELPER"
    sudo systemctl daemon-reload
    sudo udevadm control --reload-rules || warn "Could not reload udev rules."
    sudo depmod -a "$(uname -r)" || true
    log "Kernel controller mapper and profile service removed."
    log "Saved per-controller profiles were preserved at $PROFILE_CONFIG_FILE."
    log "Secure Boot policy, kernel signing settings and shared packages were not changed."
    exit 0
fi

[ -r /etc/os-release ] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "$ID $ID_LIKE" in
    *kali*|*debian*|*ubuntu*) ;;
    *) fail "Kali/Debian-family distribution required; detected $PRETTY_NAME." ;;
esac

[ "$(uname -s)" = "Linux" ] || fail "A Linux kernel is required."
KERNEL_RELEASE="$(uname -r)"
[ -d "/lib/modules/$KERNEL_RELEASE" ] || fail "No module directory exists for running kernel $KERNEL_RELEASE."

MISSING=""
for package in dkms build-essential kmod curl python3; do
    if ! dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -q "install ok installed"; then
        MISSING="${MISSING:+$MISSING }$package"
    fi
done
if [ ! -e "/lib/modules/$KERNEL_RELEASE/build" ]; then
    HEADER_PACKAGE="linux-headers-$KERNEL_RELEASE"
    if apt-cache show "$HEADER_PACKAGE" >/dev/null 2>&1; then
        MISSING="${MISSING:+$MISSING }$HEADER_PACKAGE"
    else
        fail "Matching kernel headers for $KERNEL_RELEASE are unavailable from configured APT sources. Install the exact headers and rerun this installer."
    fi
fi
if [ -n "$MISSING" ]; then
    log "Installing kernel build prerequisites: $MISSING"
    sudo env DEBIAN_FRONTEND=noninteractive apt-get update || fail "APT metadata refresh failed."
    # MISSING is composed only of fixed package names above.
    # shellcheck disable=SC2086
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $MISSING || fail "Kernel build prerequisites could not be installed."
fi
[ -e "/lib/modules/$KERNEL_RELEASE/build" ] || fail "Matching kernel headers for $KERNEL_RELEASE are still missing."

TMP_DIR="$(mktemp -d)"
download() {
    local relative="$1"
    local destination="$2"
    curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        "$RAW_BASE/$relative" -o "$destination" || fail "Download failed: $relative"
    [ -s "$destination" ] || fail "Downloaded file is empty: $relative"
}
download "drivers/flash-gfn-input/flash_gfn_input.c" "$TMP_DIR/flash_gfn_input.c"
download "drivers/flash-gfn-input/Makefile" "$TMP_DIR/Makefile"
download "drivers/flash-gfn-input/dkms.conf" "$TMP_DIR/dkms.conf"
download "flash_gfn_input_profiles.py" "$TMP_DIR/flash_gfn_input_profiles.py"
download "systemd/flash-gfn-input-profiles.service" "$TMP_DIR/flash-gfn-input-profiles.service"
download "udev/72-flash-gfn-input.rules" "$TMP_DIR/72-flash-gfn-input.rules"

grep -Fq 'FLASH GeForce NOW Kernel Gamepad' "$TMP_DIR/flash_gfn_input.c" || fail "Kernel driver identity validation failed."
grep -Fq 'PACKAGE_NAME="flash-gfn-input"' "$TMP_DIR/dkms.conf" || fail "DKMS package identity validation failed."
grep -Fq 'FLASH_GFN_CONTROLLER_PROFILE_MANAGER' "$TMP_DIR/flash_gfn_input_profiles.py" || warn "Profile helper source marker is absent; the helper will still be syntax-checked."
grep -Fq 'FLASH_GFN_KERNEL_INPUT_UDEV_V1' "$TMP_DIR/72-flash-gfn-input.rules" || fail "udev rule identity validation failed."
/usr/bin/python3 -m py_compile "$TMP_DIR/flash_gfn_input_profiles.py" || fail "Controller profile manager failed Python syntax validation."

sudo install -d -o root -g root -m 0755 "$DRIVER_SOURCE" "$INSTALL_DIR" "$PROFILE_CONFIG_DIR" /etc/udev/rules.d /etc/modules-load.d
[ ! -L "$PROFILE_CONFIG_FILE" ] || fail "Controller profile file is a symbolic link; refusing to overwrite it."
sudo install -o root -g root -m 0644 "$TMP_DIR/flash_gfn_input.c" "$DRIVER_SOURCE/flash_gfn_input.c"
sudo install -o root -g root -m 0644 "$TMP_DIR/Makefile" "$DRIVER_SOURCE/Makefile"
sudo install -o root -g root -m 0644 "$TMP_DIR/dkms.conf" "$DRIVER_SOURCE/dkms.conf"
sudo install -o root -g root -m 0755 "$TMP_DIR/flash_gfn_input_profiles.py" "$PROFILE_HELPER"
sudo install -o root -g root -m 0644 "$TMP_DIR/flash-gfn-input-profiles.service" "$PROFILE_SERVICE"
sudo install -o root -g root -m 0644 "$TMP_DIR/72-flash-gfn-input.rules" "$UDEV_RULE"

if ! sudo test -e "$PROFILE_CONFIG_FILE"; then
    printf '{\n  "version": 1,\n  "controllers": {}\n}\n' | sudo tee "$PROFILE_CONFIG_FILE" >/dev/null
    sudo chmod 0640 "$PROFILE_CONFIG_FILE"
    log "Created the per-controller profile store at $PROFILE_CONFIG_FILE."
else
    log "Preserving existing per-controller keybind/calibration profiles."
fi

# Validate saved keybinds before touching an active input path or replacing the
# previous driver/service. Bad profiles must fail before physical controllers
# are grabbed by the kernel handler.
/usr/bin/python3 "$PROFILE_HELPER" --validate --config "$PROFILE_CONFIG_FILE" ||
    fail "Controller profile JSON is invalid; the existing controller stack was not stopped."

OLD_SERVICE_WAS_ACTIVE=0
if systemctl is-active --quiet flash-geforce-now-controller-bridge.service 2>/dev/null; then
    OLD_SERVICE_WAS_ACTIVE=1
fi
# Refusing to run both input grabbers: release the legacy evdev grab before
# the kernel input handler is registered.
sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
if systemctl is-active --quiet flash-geforce-now-controller-bridge.service 2>/dev/null; then
    fail "Refusing to run both controller input paths: the legacy userspace bridge is still active."
fi

if command -v dkms >/dev/null 2>&1; then
    if grep -q "^${MODULE_NAME} " /proc/modules 2>/dev/null; then
        sudo modprobe -r "$MODULE_NAME" || fail "Could not unload the previous flash_gfn_input module."
    fi
    sudo dkms remove -m "$DRIVER_NAME" -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
    if ! sudo dkms add -m "$DRIVER_NAME" -v "$DRIVER_VERSION" ||
       ! sudo dkms build -m "$DRIVER_NAME" -v "$DRIVER_VERSION" -k "$KERNEL_RELEASE" ||
       ! sudo dkms install -m "$DRIVER_NAME" -v "$DRIVER_VERSION" -k "$KERNEL_RELEASE"; then
        if [ "$OLD_SERVICE_WAS_ACTIVE" -eq 1 ]; then
            sudo systemctl enable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
        fi
        fail "DKMS could not build/install flash_gfn_input for $KERNEL_RELEASE. The previous userspace bridge was restored when it had been active."
    fi
else
    fail "DKMS is unavailable after prerequisite installation."
fi

sudo depmod -a "$KERNEL_RELEASE" || fail "depmod failed for $KERNEL_RELEASE."
if ! sudo modprobe "$MODULE_NAME"; then
    if [ "$OLD_SERVICE_WAS_ACTIVE" -eq 1 ]; then
        sudo systemctl enable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    fi
    if command -v mokutil >/dev/null 2>&1 && mokutil --sb-state 2>/dev/null | grep -qi enabled; then
        fail "Kernel rejected flash_gfn_input. Secure Boot is enabled: enroll a trusted DKMS signing key using your distribution's MOK workflow, then rerun the installer. Secure Boot was not disabled."
    fi
    fail "Kernel rejected flash_gfn_input. Check: journalctl -k -b | tail -n 80"
fi

if ! sudo modprobe joydev; then
    sudo rm -f -- "$MODULES_LOAD_FILE"
    sudo modprobe -r "$MODULE_NAME" >/dev/null 2>&1 || warn "Could not unload the FLASH handler after joydev failed."
    if [ "$OLD_SERVICE_WAS_ACTIVE" -eq 1 ]; then
        sudo systemctl enable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    fi
    fail "Could not load joydev, which Chromium requires for Linux Gamepad API enumeration. Check CONFIG_INPUT_JOYDEV; the prior userspace bridge was restored when active."
fi
printf '%s\n%s\n' "$MODULE_NAME" "joydev" | sudo tee "$MODULES_LOAD_FILE" >/dev/null
sudo chmod 0644 "$MODULES_LOAD_FILE"
sudo udevadm control --reload-rules || fail "udev rule reload failed."
sudo udevadm trigger --subsystem-match=input >/dev/null 2>&1 || warn "Existing input devices were not retriggered; reconnect the controller once."
sudo systemctl daemon-reload
sudo systemctl enable --now flash-gfn-input-profiles.service || fail "Controller profile manager could not start."
sudo systemctl restart flash-gfn-input-profiles.service || fail "Controller profile manager could not restart."

sudo rm -f -- "$LEGACY_SERVICE"
sudo systemctl daemon-reload

grep -Fq 'flash-gfn-input' /proc/bus/input/handlers 2>/dev/null || fail "Kernel module loaded but its input handler is not registered."
grep -Fq 'joydev' /proc/bus/input/handlers 2>/dev/null || fail "The joydev handler is not registered; Chromium cannot enumerate Linux gamepads without CONFIG_INPUT_JOYDEV."
log "FLASH kernel input mapper is loaded for $KERNEL_RELEASE."
log "Xbox 360/xpad, DualShock 4, DualSense and DualSense Edge family profiles are enabled."
log "Controller remapping runs in the kernel; Steam is not required."
log "Per-device profile controls: $PROFILE_CONFIG_FILE"
log "List detected virtual controllers with: $PROFILE_HELPER --list"
log "If no controller is attached, the handler waits for gamepad hot-plug events."
log "Uninstall with: bash $0 --uninstall"
