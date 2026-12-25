#!/usr/bin/env bash
# FLASH_GFN_GAMEPAD_KERNEL_INSTALLER_V1
set -Eeuo pipefail

RAW_BRANCH="${FLASH_GFN_GAMEPAD_REF:-main}"
case "$RAW_BRANCH" in
    ""|/*|*/../*|../*|*/..|*[!A-Za-z0-9._/-]*) printf '[FLASH][GAMEPAD-KERNEL][ERROR] Invalid source ref.\\n' >&2; exit 2 ;;
esac
RAW_BASE="${FLASH_GFN_RAW_BASE:-https://raw.githubusercontent.com/flashhez777/linux-tools/$RAW_BRANCH}"
RAW_BASE="${RAW_BASE%/}"
case "$RAW_BASE" in
    https://raw.githubusercontent.com/flashhez777/linux-tools/*) ;;
    *) printf '[FLASH][GAMEPAD-KERNEL][ERROR] Raw base must use this repository over HTTPS.\\n' >&2; exit 2 ;;
esac
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
MODULE_NAME="flash_gfn_gamepad"
PACKAGE_NAME="flash-gfn-gamepad"
PACKAGE_VERSION="1.0.0"
SOURCE_DIR="/usr/src/${PACKAGE_NAME}-${PACKAGE_VERSION}"
MODULES_LOAD_FILE="/etc/modules-load.d/flash-gfn-gamepad.conf"
UDEV_RULE_FILE="/etc/udev/rules.d/72-flash-gfn-gamepad.rules"
LEGACY_BRIDGE_SERVICE="flash-geforce-now-controller-bridge.service"
LEGACY_UHID_SERVICE="flash-geforce-now-controller.service"
PROFILE_CONFIG_DIR="/etc/flash-geforce-now-gamepad"
PROFILE_CONFIG_FILE="$PROFILE_CONFIG_DIR/profiles.json"
PROFILE_MANAGER_DIR="/usr/local/lib/flash-geforce-now-gamepad"
PROFILE_MANAGER_FILE="$PROFILE_MANAGER_DIR/flash_gfn_gamepad_profiles.py"
HID_MANAGER_DIR="/usr/local/lib/flash-geforce-now-kali"
HID_MANAGER_FILE="$HID_MANAGER_DIR/flash_hid_kernel_manager.py"
HID_MANAGER_SERVICE_NAME="flash-hid-kernel-manager.service"
HID_MANAGER_SERVICE_FILE="/etc/systemd/system/$HID_MANAGER_SERVICE_NAME"
HID_MANAGER_UDEV_FILE="/etc/udev/rules.d/71-flash-hid-kernel.rules"
SOURCE_REF_DIR="/etc/flash-geforce-now-kali"
SOURCE_REF_FILE="$SOURCE_REF_DIR/source-ref"
TEMP_DIR=""

log() { printf '[FLASH][GAMEPAD-KERNEL][INFO] %s\n' "$*"; }
warn() { printf '[FLASH][GAMEPAD-KERNEL][WARN] %s\n' "$*" >&2; }
fail() { printf '[FLASH][GAMEPAD-KERNEL][ERROR] %s\n' "$*" >&2; exit 1; }
cleanup() { if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then rm -rf -- "$TEMP_DIR"; fi; }
trap cleanup EXIT

fetch_repo_file() {
    local relative_path="$1"
    local destination="$2"
    local local_source="$SCRIPT_DIR/$relative_path"

    if [ -f "$local_source" ] && [ ! -L "$local_source" ]; then
        install -m 0644 "$local_source" "$destination"
        return 0
    fi

    curl --fail --location --silent --show-error --retry 3 --connect-timeout 15 --max-time 120 \
        --proto '=https' --tlsv1.2 "$RAW_BASE/$relative_path" -o "$destination"
}

usage() {
    cat <<'EOF'
FLASH GeForce NOW kernel gamepad driver

Usage:
  sudo bash install-flash-gfn-gamepad-kernel.sh
  sudo bash install-flash-gfn-gamepad-kernel.sh --uninstall

Options:
  --uninstall  Unload and remove the DKMS module and FLASH-owned udev/module-load rules.
  --help       Show this help.

The driver normalizes Xbox 360/xpad, DualShock 4 and DualSense input devices into
a browser-facing Xbox 360-compatible virtual gamepad. It does not install Steam
or modify Steam's userspace controller configuration.
EOF
}

UNINSTALL=0
while [ "$#" -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1 ;;
        --help|-h) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
    shift
done

[ "${EUID}" -eq 0 ] || fail "Run as root: sudo bash install-flash-gfn-gamepad-kernel.sh"
command -v systemctl >/dev/null 2>&1 || fail "systemctl is required to safely replace the legacy FLASH userspace controller bridge."

legacy_services_changed=0
for legacy_service in "$LEGACY_BRIDGE_SERVICE" "$LEGACY_UHID_SERVICE"; do
    if systemctl is-active --quiet "$legacy_service" 2>/dev/null \
       || systemctl is-enabled --quiet "$legacy_service" 2>/dev/null; then
        log "Stopping legacy controller service: $legacy_service"
        systemctl disable --now "$legacy_service" \
            || fail "Could not stop $legacy_service; refusing competing physical-input owners."
        legacy_services_changed=1
    fi
done
if [ "$legacy_services_changed" -eq 1 ]; then
    systemctl daemon-reload || fail "Could not reload systemd after disabling legacy controller services."
fi

if [ "$UNINSTALL" -eq 0 ]; then
    MISSING_PACKAGES=()

    command -v dkms >/dev/null 2>&1 || MISSING_PACKAGES+=(dkms)
    if ! command -v make >/dev/null 2>&1 || ! command -v gcc >/dev/null 2>&1; then
        MISSING_PACKAGES+=(build-essential)
    fi
    if ! [ -e "/lib/modules/$(uname -r)/build" ]; then
        MISSING_PACKAGES+=("linux-headers-$(uname -r)")
    fi
    command -v modprobe >/dev/null 2>&1 || MISSING_PACKAGES+=(kmod)

    if [ "${#MISSING_PACKAGES[@]}" -gt 0 ]; then
        command -v apt-get >/dev/null 2>&1 || fail "DKMS, build tools or matching kernel headers are missing and apt-get is unavailable."
        log "Installing missing build dependencies: ${MISSING_PACKAGES[*]}"
        apt-get update || fail "APT update failed."
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${MISSING_PACKAGES[@]}" \
            || fail "Could not install DKMS/build dependencies and matching kernel headers."
    fi
fi

if [ "$UNINSTALL" -eq 1 ]; then
    [ ! -L "$SOURCE_DIR" ] || fail "DKMS source directory is a symbolic link; refusing removal."
    preserve_manager=0
    for legacy_service_file in /etc/systemd/system/flash-geforce-now-controller.service /etc/systemd/system/flash-geforce-now-controller-bridge.service; do
        if [ -e "$legacy_service_file" ]; then preserve_manager=1; fi
    done
    if [ "$preserve_manager" -eq 0 ]; then
        systemctl disable --now "$HID_MANAGER_SERVICE_NAME" 2>/dev/null || true
        if [ -f "$HID_MANAGER_SERVICE_FILE" ] && grep -Fq '# FLASH_HID_KERNEL_MANAGER_SERVICE_V1' "$HID_MANAGER_SERVICE_FILE"; then rm -f -- "$HID_MANAGER_SERVICE_FILE"; fi
        if [ -f "$HID_MANAGER_UDEV_FILE" ] && grep -Fq '# FLASH_HID_KERNEL_MANAGER_UDEV_V1' "$HID_MANAGER_UDEV_FILE"; then rm -f -- "$HID_MANAGER_UDEV_FILE"; fi
        if [ -f "$HID_MANAGER_FILE" ] && grep -Fq 'FLASH_HID_KERNEL_MANAGER_V1' "$HID_MANAGER_FILE"; then rm -f -- "$HID_MANAGER_FILE"; fi
        if [ -f "$SOURCE_REF_FILE" ]; then rm -f -- "$SOURCE_REF_FILE"; fi
    fi
    if lsmod | awk '{print $1}' | grep -Fxq "$MODULE_NAME"; then
        log "Unloading the FLASH gamepad module."
        modprobe -r "$MODULE_NAME" || fail "Module is busy; close games/browser sessions using the virtual controller, then retry."
    fi
    if command -v dkms >/dev/null 2>&1 && dkms status 2>/dev/null | grep -Fq "$PACKAGE_NAME/$PACKAGE_VERSION"; then
        dkms remove -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" --all || fail "DKMS could not remove the FLASH gamepad module."
    fi
    if [ -f "$UDEV_RULE_FILE" ] && grep -Fq '# FLASH_GFN_GAMEPAD_UDEV_V1' "$UDEV_RULE_FILE"; then
        rm -f -- "$UDEV_RULE_FILE"
    fi
    if [ -f "$PROFILE_MANAGER_FILE" ] && grep -Fq '# FLASH_GFN_GAMEPAD_PROFILES_V1' "$PROFILE_MANAGER_FILE"; then
        rm -f -- "$PROFILE_MANAGER_FILE"
    fi
    if [ -f "$MODULES_LOAD_FILE" ] && grep -Fq '# FLASH_GFN_GAMEPAD_MODULES_V1' "$MODULES_LOAD_FILE"; then
        rm -f -- "$MODULES_LOAD_FILE"
    fi
    if [ -d "$SOURCE_DIR" ]; then
        [ -f "$SOURCE_DIR/flash_gfn_gamepad.c" ] && grep -Fq 'FLASH_GFN_VERSION' "$SOURCE_DIR/flash_gfn_gamepad.c" || fail "DKMS source path does not contain FLASH's ownership marker; refusing to remove it."
        rm -rf -- "$SOURCE_DIR"
    fi
    if command -v udevadm >/dev/null 2>&1; then
        udevadm control --reload-rules || warn "Could not reload udev rules."
        udevadm trigger --subsystem-match=input >/dev/null 2>&1 || true
    fi
    depmod -a "$(uname -r)" 2>/dev/null || true
    log "FLASH kernel gamepad module removed. Saved per-controller profiles remain at $PROFILE_CONFIG_FILE for a future reinstall."
    log "Shared DKMS, kernel headers, profile JSON and other input drivers were left installed."
    exit 0
fi

command -v dkms >/dev/null 2>&1 || fail "DKMS is required."
command -v make >/dev/null 2>&1 || fail "make is required."
command -v gcc >/dev/null 2>&1 || fail "gcc is required."
command -v modprobe >/dev/null 2>&1 || fail "kmod/modprobe is required."
[ -e "/lib/modules/$(uname -r)/build" ] || fail "Matching kernel headers are missing for $(uname -r). Install linux-headers-$(uname -r) and retry."
command -v udevadm >/dev/null 2>&1 || fail "udevadm is required to set virtual gamepad access permissions."

if lsmod | awk '{print $1}' | grep -Fxq "$MODULE_NAME"; then
    log "Reloading the existing FLASH gamepad module before upgrading."
    modprobe -r "$MODULE_NAME" || fail "Close games/browser sessions using the virtual controller before upgrading."
fi

TEMP_DIR="$(mktemp -d)"
for file in flash_gfn_gamepad.c flash_gfn_gamepad_map.h Makefile dkms.conf; do
    fetch_repo_file "drivers/flash-gfn-gamepad/$file" "$TEMP_DIR/$file" \
        || fail "Could not read $file from the local checkout or download it from ref $RAW_BRANCH."
    [ -s "$TEMP_DIR/$file" ] || fail "Source file $file is empty."
done

fetch_repo_file "flash_gfn_gamepad_profiles.py" "$TEMP_DIR/flash_gfn_gamepad_profiles.py" \
    || fail "Could not read the per-controller profile manager from the local checkout or ref $RAW_BRANCH."
fetch_repo_file "udev/72-flash-gfn-gamepad.rules" "$TEMP_DIR/72-flash-gfn-gamepad.rules" \
    || fail "Could not read the gamepad profile udev rule from the local checkout or ref $RAW_BRANCH."
fetch_repo_file "config/flash-gfn-gamepad-profiles.json" "$TEMP_DIR/profiles.json" \
    || fail "Could not read the default gamepad profile config from the local checkout or ref $RAW_BRANCH."
fetch_repo_file "flash_hid_kernel_manager.py" "$TEMP_DIR/flash_hid_kernel_manager.py" \
    || fail "Could not read the USB/HID kernel manager from the local checkout or ref $RAW_BRANCH."
fetch_repo_file "systemd/flash-hid-kernel-manager.service" "$TEMP_DIR/flash-hid-kernel-manager.service" \
    || fail "Could not read the USB/HID manager systemd service from the local checkout or ref $RAW_BRANCH."
fetch_repo_file "udev/71-flash-hid-kernel.rules" "$TEMP_DIR/71-flash-hid-kernel.rules" \
    || fail "Could not read the USB/HID manager udev rule from the local checkout or ref $RAW_BRANCH."

[ -s "$TEMP_DIR/flash_gfn_gamepad_profiles.py" ] || fail "Controller profile manager download is empty."
[ -s "$TEMP_DIR/72-flash-gfn-gamepad.rules" ] || fail "Controller profile udev rule download is empty."
[ -s "$TEMP_DIR/profiles.json" ] || fail "Controller profile config template download is empty."
[ -s "$TEMP_DIR/flash_hid_kernel_manager.py" ] || fail "USB/HID kernel manager source is empty."
[ -s "$TEMP_DIR/flash-hid-kernel-manager.service" ] || fail "USB/HID manager systemd unit is empty."
[ -s "$TEMP_DIR/71-flash-hid-kernel.rules" ] || fail "USB/HID manager udev rule is empty."
grep -Fq 'FLASH_HID_KERNEL_MANAGER_V1' "$TEMP_DIR/flash_hid_kernel_manager.py" || fail "USB/HID kernel manager identity marker missing."
grep -Fq '# FLASH_HID_KERNEL_MANAGER_SERVICE_V1' "$TEMP_DIR/flash-hid-kernel-manager.service" || fail "USB/HID manager service ownership marker missing."
grep -Fq '# FLASH_HID_KERNEL_MANAGER_UDEV_V1' "$TEMP_DIR/71-flash-hid-kernel.rules" || fail "USB/HID manager udev ownership marker missing."
grep -Fq 'BTN_TRIGGER_HAPPY40' "$TEMP_DIR/flash_gfn_gamepad.c" || fail "Extended gamepad button mapping marker missing."
grep -Fq 'auto_button_map' "$TEMP_DIR/flash_gfn_gamepad.c" || fail "Automatic extended button mapping marker missing."
grep -Fq '# FLASH_GFN_GAMEPAD_PROFILES_V1' "$TEMP_DIR/flash_gfn_gamepad_profiles.py" || fail "Controller profile manager identity marker missing."
grep -Fq '# FLASH_GFN_GAMEPAD_UDEV_V1' "$TEMP_DIR/72-flash-gfn-gamepad.rules" || fail "Controller profile udev rule identity marker missing."
python3 -m py_compile "$TEMP_DIR/flash_gfn_gamepad_profiles.py" "$TEMP_DIR/flash_hid_kernel_manager.py" || fail "Controller profile or USB/HID manager failed Python syntax validation."
python3 "$TEMP_DIR/flash_hid_kernel_manager.py" --self-test || fail "USB/HID kernel manager self-test failed."
if command -v systemd-analyze >/dev/null 2>&1; then
    systemd-analyze verify "$TEMP_DIR/flash-hid-kernel-manager.service" || fail "USB/HID manager systemd unit validation failed."
fi
python3 "$TEMP_DIR/flash_gfn_gamepad_profiles.py" --validate --config "$TEMP_DIR/profiles.json" || fail "Downloaded controller profile config is invalid."

grep -Fq '#define FLASH_GFN_VERSION' "$TEMP_DIR/flash_gfn_gamepad.c" || fail "Kernel module identity marker missing."
grep -Fq 'flash_gfn_normalize_axis' "$TEMP_DIR/flash_gfn_gamepad_map.h" || fail "Controller mapping implementation marker missing."
grep -Fq 'obj-m += flash_gfn_gamepad.o' "$TEMP_DIR/Makefile" || fail "Kernel module Makefile marker missing."
grep -Fq 'PACKAGE_NAME="flash-gfn-gamepad"' "$TEMP_DIR/dkms.conf" || fail "DKMS package marker missing."

[ ! -L "$SOURCE_DIR" ] || fail "DKMS source directory is a symbolic link; refusing to write through it."
[ ! -L "$PROFILE_CONFIG_DIR" ] || fail "Controller profile config directory is a symbolic link; refusing to write through it."
[ ! -L "$PROFILE_MANAGER_DIR" ] || fail "Controller profile manager directory is a symbolic link; refusing to write through it."
[ ! -L "$PROFILE_MANAGER_FILE" ] || fail "Controller profile manager is a symbolic link; refusing to overwrite it."
[ ! -L "$PROFILE_CONFIG_FILE" ] || fail "Controller profile config is a symbolic link; refusing to overwrite it."
[ ! -L "$HID_MANAGER_DIR" ] || fail "USB/HID manager directory is a symbolic link; refusing to write through it."
[ ! -L "$HID_MANAGER_FILE" ] || fail "USB/HID manager script is a symbolic link; refusing to overwrite it."
[ ! -L "$HID_MANAGER_SERVICE_FILE" ] || fail "USB/HID manager service is a symbolic link; refusing to overwrite it."
[ ! -L "$HID_MANAGER_UDEV_FILE" ] || fail "USB/HID manager udev rule is a symbolic link; refusing to overwrite it."
[ ! -L "$SOURCE_REF_DIR" ] || fail "Source ref directory is a symbolic link; refusing to write through it."
[ ! -L "$SOURCE_REF_FILE" ] || fail "Source ref file is a symbolic link; refusing to overwrite it."
install -d -m 0755 "$SOURCE_DIR" "$PROFILE_CONFIG_DIR" "$PROFILE_MANAGER_DIR" "$HID_MANAGER_DIR" "$SOURCE_REF_DIR"
install -m 0644 "$TEMP_DIR/flash_gfn_gamepad.c" "$SOURCE_DIR/flash_gfn_gamepad.c"
install -m 0644 "$TEMP_DIR/flash_gfn_gamepad_map.h" "$SOURCE_DIR/flash_gfn_gamepad_map.h"
install -m 0644 "$TEMP_DIR/Makefile" "$SOURCE_DIR/Makefile"
install -m 0644 "$TEMP_DIR/dkms.conf" "$SOURCE_DIR/dkms.conf"
install -m 0755 "$TEMP_DIR/flash_gfn_gamepad_profiles.py" "$PROFILE_MANAGER_FILE"
install -m 0644 "$TEMP_DIR/flash_hid_kernel_manager.py" "$HID_MANAGER_FILE"
install -m 0644 "$TEMP_DIR/flash-hid-kernel-manager.service" "$HID_MANAGER_SERVICE_FILE"
install -m 0644 "$TEMP_DIR/71-flash-hid-kernel.rules" "$HID_MANAGER_UDEV_FILE"
install -m 0644 "$TEMP_DIR/72-flash-gfn-gamepad.rules" "$UDEV_RULE_FILE"
printf '%s\n' "$RAW_BRANCH" > "$TEMP_DIR/source-ref"
install -o root -g root -m 0644 "$TEMP_DIR/source-ref" "$SOURCE_REF_FILE"
if [ ! -e "$PROFILE_CONFIG_FILE" ]; then
    install -o root -g root -m 0644 "$TEMP_DIR/profiles.json" "$PROFILE_CONFIG_FILE"
else
    log "Preserving existing per-controller keybind profiles in $PROFILE_CONFIG_FILE."
fi
python3 "$PROFILE_MANAGER_FILE" --validate --config "$PROFILE_CONFIG_FILE" || fail "Existing per-controller profile config is invalid; refusing to overwrite it."

if dkms status 2>/dev/null | grep -Fq "$PACKAGE_NAME/$PACKAGE_VERSION"; then
    log "Removing the previously registered FLASH DKMS build before rebuilding this source revision."
    dkms remove -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" --all || fail "Could not replace the previous DKMS registration."
fi

dkms add -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" || fail "DKMS could not register the FLASH gamepad source."
dkms build -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" -k "$(uname -r)" || fail "Kernel module build failed for $(uname -r)."
dkms install -m "$PACKAGE_NAME" -v "$PACKAGE_VERSION" -k "$(uname -r)" || fail "DKMS could not install the FLASH gamepad module."
depmod -a "$(uname -r)" || fail "depmod failed."

cat > "$MODULES_LOAD_FILE" <<'EOF'
# FLASH_GFN_GAMEPAD_MODULES_V1
flash_gfn_gamepad
EOF

udevadm control --reload-rules || fail "Could not reload udev rules before registering kernel gamepads."
systemctl daemon-reload || fail "systemd could not reload the FLASH HID manager unit."

modprobe "$MODULE_NAME" || {
    if command -v mokutil >/dev/null 2>&1 && mokutil --sb-state 2>/dev/null | grep -qi 'SecureBoot enabled'; then
        fail "Secure Boot rejected the unsigned external module. Enroll a signing key and sign the DKMS module; FLASH will not disable Secure Boot."
    fi
    fail "Could not load $MODULE_NAME. Check dmesg and DKMS build logs."
}

systemctl enable --now "$HID_MANAGER_SERVICE_NAME" || fail "USB/HID kernel manager could not start; inspect journalctl -u $HID_MANAGER_SERVICE_NAME."
systemctl is-active --quiet "$HID_MANAGER_SERVICE_NAME" || fail "USB/HID kernel manager did not remain active."
python3 "$HID_MANAGER_FILE" --status || fail "USB/HID kernel manager reports that the input path is not ready."
udevadm trigger --subsystem-match=input >/dev/null 2>&1 || warn "udevadm trigger failed; profile ACL/application will run when the controller is next connected."
python3 "$PROFILE_MANAGER_FILE" --apply-all --config "$PROFILE_CONFIG_FILE" || warn "Some saved per-controller profiles could not be applied; inspect the profile manager output."

log "FLASH kernel gamepad driver is installed and loaded."
log "Detected Xbox/PlayStation controllers are exposed as normalized Xbox 360-compatible virtual input devices."
log "Per-device controls: /sys/class/input/inputN/flash_gfn/{profile,profile_id,deadzone,invert_axes,button_map}"
log "Persistent per-controller profiles: $PROFILE_CONFIG_FILE (automatically applied on hot-plug)."
log "Exclusive input grabbing prevents duplicate physical and virtual events."
log "Steam client and Steam library shortcuts are not required."
log "Reboot persistence is enabled with $MODULES_LOAD_FILE."
