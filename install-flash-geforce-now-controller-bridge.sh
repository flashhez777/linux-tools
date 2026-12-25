#!/usr/bin/env bash
# FLASH_GFN_CONTROLLER_BRIDGE_INSTALLER_V1
# FLASH_GFN_UNIFIED_UHID_INSTALLER_V1
# One root service owns physical evdev grabs and kernel UHID virtual controllers.
set -Eeuo pipefail

RAW_BASE="${FLASH_GFN_INPUT_RAW_BASE:-${FLASH_GFN_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/main}}"
DRIVER_NAME="flash-gfn-input"
DRIVER_VERSION="1.0.0"
MODULE_NAME="flash_gfn_input"
INSTALL_DIR="/usr/local/lib/flash-geforce-now-kali"
SERVICE_FILE="/etc/systemd/system/flash-geforce-now-controller.service"
SERVICE_NAME="flash-geforce-now-controller.service"
KERNEL_MANAGER="$INSTALL_DIR/flash_hid_kernel_manager.py"
KERNEL_SERVICE_FILE="/etc/systemd/system/flash-hid-kernel-manager.service"
KERNEL_SERVICE_NAME="flash-hid-kernel-manager.service"
KERNEL_UDEV_RULE="/etc/udev/rules.d/71-flash-hid-kernel.rules"
PROFILE_CONFIG_DIR="/etc/flash-geforce-now-controller-bridge"
PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"
UDEV_RULE="/etc/udev/rules.d/72-flash-gfn-hid.rules"
LEGACY_UDEV_RULE="/etc/udev/rules.d/72-flash-gfn-input.rules"
MODULES_LOAD_FILE="/etc/modules-load.d/flash-gfn-uhid.conf"
LEGACY_MODULES_LOAD_FILE="/etc/modules-load.d/flash-gfn-input.conf"
LEGACY_PROFILE_SERVICE="/etc/systemd/system/flash-gfn-input-profiles.service"
LEGACY_BRIDGE_SERVICE="/etc/systemd/system/flash-geforce-now-controller-bridge.service"
HELPER="$INSTALL_DIR/flash_gfn_hid_service.py"
LEGACY_HELPER="$INSTALL_DIR/flash_gfn_controller_bridge.py"
ACTION="install"
TMP_DIR=""

log() { printf '[FLASH][HID][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][HID][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][HID][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then rm -rf -- "$TMP_DIR"; fi; }
trap cleanup EXIT

case "${1:-}" in
    "") ;;
    --uninstall) ACTION="uninstall" ;;
    --status) ACTION="status" ;;
    --list) ACTION="list" ;;
    --self-test) ACTION="self-test" ;;
    --help|-h)
        cat <<'HELP'
FLASH // Unified GeForce NOW controller HID service

Install/upgrade:
  bash install-flash-geforce-now-controller-bridge.sh

Inspect:
  bash install-flash-geforce-now-controller-bridge.sh --status
  bash install-flash-geforce-now-controller-bridge.sh --list
  bash install-flash-geforce-now-controller-bridge.sh --self-test
  sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_hid_kernel_manager.py --status

Kernel HID manager:
  systemctl status flash-hid-kernel-manager.service
  journalctl -u flash-hid-kernel-manager.service -f

Per-controller preset/mode (use the 16-character ID printed by --list):
  sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_gfn_hid_service.py --set-preset PROFILE_ID auto
  sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_gfn_hid_service.py --set-preset PROFILE_ID xbox|ps4|ps5|generic
  sudo /usr/bin/python3 /usr/local/lib/flash-geforce-now-kali/flash_gfn_hid_service.py --set-mode PROFILE_ID auto|xinput|directinput

Uninstall:
  bash install-flash-geforce-now-controller-bridge.sh --uninstall

The service exclusively grabs each supported physical gamepad and creates
one real kernel HID device through /dev/uhid. The kernel HID/input stack then
publishes the virtual controller to the OS, evdev, joydev and Chromium's
Gamepad API. Xbox, DualShock 4, DualSense and DualSense Edge family profiles,
per-controller remaps, analog calibration, hotplug and output reports are
managed in the same service. Existing profiles.json is preserved.
A separate privileged kernel manager loads UHID/evdev/joydev and available
USB HID vendor modules, inventories USB IDs and the actual bound kernel driver,
and rescans USB/HID/input hot-plug events. Linux modalias matching still selects
and binds the driver; FLASH never force-binds a device. No custom DKMS module
or matching kernel-header package is required. Secure Boot settings are untouched.
HELP
        exit 0 ;;
    *) fail "Unknown option: $1" ;;
esac

[ "$(id -u)" -ne 0 ] || fail "Run as your normal desktop user, not with sudo."
for cmd in sudo systemctl; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."; done
sudo -v || fail "Administrator authorization was not granted."

if [ "$ACTION" = "status" ]; then
    printf 'Kernel HID manager service: '
    systemctl is-active "$KERNEL_SERVICE_NAME" 2>/dev/null || true
    if [ -x "$KERNEL_MANAGER" ]; then
        sudo /usr/bin/python3 "$KERNEL_MANAGER" --status || true
    fi
    printf 'Controller service: '
    systemctl is-active "$SERVICE_NAME" 2>/dev/null || true
    printf 'UHID transport: '
    if [ -c /dev/uhid ]; then printf 'available\\n'; else printf 'not available\\n'; fi
    printf 'evdev handler: '
    if grep -Fq 'evdev' /proc/bus/input/handlers 2>/dev/null; then printf 'registered\\n'; else printf 'not registered\\n'; fi
    printf 'joydev handler: '
    if grep -Fq 'joydev' /proc/bus/input/handlers 2>/dev/null; then printf 'registered\\n'; else printf 'not registered\\n'; fi
    if [ -x "$HELPER" ]; then sudo /usr/bin/python3 "$HELPER" --list || true; fi
    exit 0
fi
if [ "$ACTION" = "list" ]; then
    [ -x "$HELPER" ] || fail "The unified HID service is not installed."
    exec sudo /usr/bin/python3 "$HELPER" --list
fi
if [ "$ACTION" = "self-test" ]; then
    [ -x "$HELPER" ] || fail "The unified HID service is not installed."
    [ -x "$KERNEL_MANAGER" ] || fail "The kernel HID manager is not installed."
    /usr/bin/python3 "$KERNEL_MANAGER" --self-test
    exec /usr/bin/python3 "$HELPER" --self-test
fi

if [ "$ACTION" = "uninstall" ]; then
    log "Stopping the unified controller HID service."
    sudo systemctl disable --now "$SERVICE_NAME" >/dev/null 2>&1 || true
    sudo systemctl disable --now "$KERNEL_SERVICE_NAME" >/dev/null 2>&1 || true
    sudo systemctl disable --now flash-gfn-input-profiles.service >/dev/null 2>&1 || true
    sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
    if grep -q "^$MODULE_NAME " /proc/modules 2>/dev/null; then
        sudo modprobe -r "$MODULE_NAME" || fail "The legacy FLASH input module is busy; close controller applications and retry."
    fi
    if command -v dkms >/dev/null 2>&1; then
        sudo dkms remove -m "$DRIVER_NAME" -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
    fi
    sudo rm -f -- "$SERVICE_FILE" "$KERNEL_SERVICE_FILE" "$LEGACY_PROFILE_SERVICE" "$LEGACY_BRIDGE_SERVICE" "$UDEV_RULE" "$KERNEL_UDEV_RULE" "$LEGACY_UDEV_RULE" "$MODULES_LOAD_FILE" "$LEGACY_MODULES_LOAD_FILE"
    sudo rm -f -- "$INSTALL_DIR/flash_gfn_input_profiles.py" "$LEGACY_HELPER" "$HELPER" "$KERNEL_MANAGER"
    sudo rm -rf -- "/usr/src/$DRIVER_NAME-$DRIVER_VERSION"
    sudo systemctl daemon-reload
    if command -v udevadm >/dev/null 2>&1; then
        sudo udevadm control --reload-rules || warn "Could not reload udev rules."
        sudo udevadm trigger --subsystem-match=input >/dev/null 2>&1 || true
    fi
    log "Unified controller service removed; physical controller ownership is released."
    log "Saved controller profiles were preserved at $PROFILE_CONFIG_FILE."
    log "The shared kernel uhid module was left loaded for other HID clients."
    exit 0
fi

[ -r /etc/os-release ] || fail "Cannot identify the operating system."
# shellcheck disable=SC1091
. /etc/os-release
case "$ID $ID_LIKE" in
    *kali*|*debian*|*ubuntu*) ;;
    *) fail "Kali/Debian-family distribution required; detected $PRETTY_NAME." ;;
esac
for cmd in curl python3 modprobe udevadm; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd is required."; done

log "Loading the kernel UHID transport; no custom module build or matching kernel headers are needed."
sudo modprobe uhid || fail "The running kernel does not expose the uhid module. Check CONFIG_UHID in the kernel configuration."
sudo modprobe evdev || fail "The running kernel does not expose evdev. Check CONFIG_INPUT_EVDEV; physical controller event nodes are required."
grep -Fq 'evdev' /proc/bus/input/handlers 2>/dev/null || fail "evdev did not register; enable CONFIG_INPUT_EVDEV in the running kernel."
sudo modprobe joydev || fail "The running kernel does not expose joydev. Chromium's Linux Gamepad API mapping needs CONFIG_INPUT_JOYDEV."
grep -Fq 'joydev' /proc/bus/input/handlers 2>/dev/null || fail "joydev did not register; enable CONFIG_INPUT_JOYDEV in the running kernel."
for _ in 1 2 3 4 5; do
    [ -c /dev/uhid ] && break
    sleep 1
done
[ -c /dev/uhid ] || fail "/dev/uhid was not created after loading uhid. Check CONFIG_UHID and the kernel log."

TMP_DIR="$(mktemp -d)"
download() {
    local relative="$1" destination="$2"
    curl --fail --location --silent --show-error --retry 3 --retry-delay 2 \
        --connect-timeout 15 --max-time 180 --proto '=https' --tlsv1.2 \
        "$RAW_BASE/$relative" -o "$destination" || fail "Download failed: $relative"
    [ -s "$destination" ] || fail "Downloaded file is empty: $relative"
}
download "flash_gfn_hid_service.py" "$TMP_DIR/flash_gfn_hid_service.py"
download "flash_hid_kernel_manager.py" "$TMP_DIR/flash_hid_kernel_manager.py"
download "systemd/flash-geforce-now-controller.service" "$TMP_DIR/flash-geforce-now-controller.service"
download "systemd/flash-hid-kernel-manager.service" "$TMP_DIR/flash-hid-kernel-manager.service"
download "udev/71-flash-hid-kernel.rules" "$TMP_DIR/71-flash-hid-kernel.rules"
download "udev/72-flash-gfn-hid.rules" "$TMP_DIR/72-flash-gfn-hid.rules"

grep -Fq 'FLASH_GFN_UNIFIED_UHID_SERVICE_V1' "$TMP_DIR/flash_gfn_hid_service.py" || fail "Unified HID service identity marker is missing."
grep -Fq 'FLASH_HID_KERNEL_MANAGER_V1' "$TMP_DIR/flash_hid_kernel_manager.py" || fail "Kernel HID manager identity marker is missing."
grep -Fq 'flash_hid_kernel_manager.py --service' "$TMP_DIR/flash-hid-kernel-manager.service" || fail "systemd unit does not start the kernel HID manager."
grep -Fq 'Requires=flash-hid-kernel-manager.service' "$TMP_DIR/flash-geforce-now-controller.service" || fail "Controller bridge does not require the kernel HID manager."
grep -Fq 'FLASH_HID_KERNEL_MANAGER_UDEV_V1' "$TMP_DIR/71-flash-hid-kernel.rules" || fail "Kernel HID hot-plug udev rule identity marker is missing."
grep -Fq 'FLASH_GFN_UNIFIED_UHID_V1' "$TMP_DIR/72-flash-gfn-hid.rules" || fail "Virtual HID udev rule identity marker is missing."
grep -Fq 'ENV{ID_INPUT_JOYSTICK}="1"' "$TMP_DIR/72-flash-gfn-hid.rules" || fail "Virtual HID udev rule does not mark the gamepad as ID_INPUT_JOYSTICK for Chromium."
/usr/bin/python3 -m py_compile "$TMP_DIR/flash_gfn_hid_service.py" "$TMP_DIR/flash_hid_kernel_manager.py" || fail "HID services failed Python syntax validation."
/usr/bin/python3 "$TMP_DIR/flash_gfn_hid_service.py" --self-test || fail "Unified HID report self-test failed."
/usr/bin/python3 "$TMP_DIR/flash_hid_kernel_manager.py" --self-test || fail "Kernel HID manager self-test failed."

# Validate old profile content before changing or stopping the existing input path.
if [ -e "$PROFILE_CONFIG_FILE" ]; then
    [ ! -L "$PROFILE_CONFIG_FILE" ] || fail "Controller profile file is a symbolic link; refusing to read or replace it."
    # profiles.json is root:root 0640 by design. Validate it as root too;
    # the installer has already authenticated via sudo -v above.
    sudo /usr/bin/python3 - "$TMP_DIR/flash_gfn_hid_service.py" "$PROFILE_CONFIG_FILE" <<'PY'
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("flash_gfn_hid_service", sys.argv[1])
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)
module._load_profiles(pathlib.Path(sys.argv[2]))
print("Existing per-controller profiles validated and will be preserved.")
PY
fi

# Retire the older userspace bridge and DKMS handler first. Running two input
# owners would duplicate or suppress physical input, so both legacy paths stop.
sudo systemctl stop "$SERVICE_NAME" >/dev/null 2>&1 || true
sudo systemctl stop "$KERNEL_SERVICE_NAME" >/dev/null 2>&1 || true
sudo systemctl disable --now flash-gfn-input-profiles.service >/dev/null 2>&1 || true
sudo systemctl disable --now flash-geforce-now-controller-bridge.service >/dev/null 2>&1 || true
sudo rm -f -- "$LEGACY_HELPER"
if grep -q "^$MODULE_NAME " /proc/modules 2>/dev/null; then
    sudo modprobe -r "$MODULE_NAME" || fail "The legacy kernel mapper is busy; close controller applications and rerun the installer."
fi
if command -v dkms >/dev/null 2>&1; then
    sudo dkms remove -m "$DRIVER_NAME" -v "$DRIVER_VERSION" --all >/dev/null 2>&1 || true
fi
sudo rm -rf -- "/usr/src/$DRIVER_NAME-$DRIVER_VERSION"

sudo install -d -o root -g root -m 0755 "$INSTALL_DIR" "$PROFILE_CONFIG_DIR" /etc/systemd/system /etc/udev/rules.d /etc/modules-load.d
if ! sudo test -e "$PROFILE_CONFIG_FILE"; then
    printf '{\n  "version": 1,\n  "controllers": {}\n}\n' | sudo tee "$PROFILE_CONFIG_FILE" >/dev/null
    sudo chmod 0640 "$PROFILE_CONFIG_FILE"
    sudo chown root:root "$PROFILE_CONFIG_FILE"
    log "Created the per-controller profile store."
else
    log "Preserving existing per-controller keybind and calibration profiles."
fi

sudo install -o root -g root -m 0755 "$TMP_DIR/flash_gfn_hid_service.py" "$HELPER"
sudo install -o root -g root -m 0755 "$TMP_DIR/flash_hid_kernel_manager.py" "$KERNEL_MANAGER"
sudo install -o root -g root -m 0644 "$TMP_DIR/flash-geforce-now-controller.service" "$SERVICE_FILE"
sudo install -o root -g root -m 0644 "$TMP_DIR/flash-hid-kernel-manager.service" "$KERNEL_SERVICE_FILE"
sudo install -o root -g root -m 0644 "$TMP_DIR/71-flash-hid-kernel.rules" "$KERNEL_UDEV_RULE"
sudo install -o root -g root -m 0644 "$TMP_DIR/72-flash-gfn-hid.rules" "$UDEV_RULE"
sudo rm -f -- "$LEGACY_UDEV_RULE"
printf 'uhid\nevdev\njoydev\n' | sudo tee "$MODULES_LOAD_FILE" >/dev/null
sudo chmod 0644 "$MODULES_LOAD_FILE"
sudo rm -f -- "$LEGACY_PROFILE_SERVICE" "$LEGACY_BRIDGE_SERVICE" "$LEGACY_MODULES_LOAD_FILE"

sudo systemctl daemon-reload || fail "systemd daemon-reload failed."
sudo udevadm control --reload-rules || fail "udev rule reload failed."
sudo systemctl enable --now "$KERNEL_SERVICE_NAME" || fail "Kernel HID manager could not start."
systemctl is-active --quiet "$KERNEL_SERVICE_NAME" || fail "Kernel HID manager is not active; inspect journalctl -u $KERNEL_SERVICE_NAME."
sudo /usr/bin/python3 "$KERNEL_MANAGER" --status >/dev/null || fail "Kernel HID manager is not ready; inspect its status report and kernel configuration."
sudo systemctl enable --now "$SERVICE_NAME" || fail "Unified controller HID service could not start."
systemctl is-active --quiet "$SERVICE_NAME" || fail "Unified controller HID service is not active; inspect journalctl -u $SERVICE_NAME."
grep -Fq 'evdev' /proc/bus/input/handlers 2>/dev/null || fail "Controller HID service started but evdev is missing; the OS cannot enumerate the virtual controller."
grep -Fq 'joydev' /proc/bus/input/handlers 2>/dev/null || fail "Controller HID service started but joydev is missing; Chromium's Linux Gamepad API mapping may be unavailable."

log "Linux HID kernel manager is active and monitoring USB/HID/input hot-plug events."
log "USB IDs, controller family and the actual bound kernel driver are inventoried in /run/flash-hid-kernel-manager/status.json."
log "Unified evdev-to-UHID service is active."
log "Each physical controller now has one kernel HID device shared by the OS and GeForce NOW."
log "evdev and joydev are loaded for the OS and Chromium's Linux Gamepad API."
log "Xbox, DualShock 4, DualSense and DualSense Edge layouts use the same normalized XInput-compatible report."
log "Per-controller keybinds/deadzones/axis maps: $PROFILE_CONFIG_FILE"
log "Detected controllers: /usr/bin/python3 $HELPER --list"
log "Service logs: journalctl -u $SERVICE_NAME -f"
log "The old DKMS controller module was retired; Secure Boot and kernel settings were not changed."
